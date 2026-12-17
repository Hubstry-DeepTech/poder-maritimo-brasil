"""Pacote de leitura para auditoria independente (PMB-AUDITORIA-PUBLICA-01).

Gera, sem alterar nada no Google Cloud:
- CSV (gzip) de cada tabela tratada e de cada view analítica, com linhas ordenadas;
- esquema, contagem e SHA-256 (do CSV descompactado e do .gz) de cada objeto;
- SQL efetivamente aplicado em cada view (INFORMATION_SCHEMA.VIEWS);
- últimas execuções bem-sucedidas por fonte (tabela manifesto);
- rótulos de variáveis do arquivo Stata original do Power at Sea 2.0 (dicionário da fonte).

Tabelas são lidas por tabledata.list (sem custo de consulta). Views são consultadas com
estimativa prévia (dry run) e teto de bytes; se a soma estimada passar do teto, nada é lido.
O pacote vai para um artefato do GitHub Actions; nenhuma credencial entra nele.

Uso: python exportar_auditoria.py <diretório de saída>
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import sys
from pathlib import Path

import requests

from comum import GIT_SHA, RUN_ID, _bq, carregar_config, log
from seguro import MAX_BYTES_FATURAVEIS, config_consulta, consultar, ident, tabela_fq, validar_cfg

STATA_ORIGINAL = "https://dataverse.harvard.edu/api/access/datafile/13663192?format=original"
VARIAVEIS_DICIONARIO = ["bigship10k", "bigships10k_grandtotal", "grandtotal_ton", "base_ton",
                        "grandtotal_prop", "navy_strength", "grandtotal_count", "aircraftcarriers",
                        "battleships", "nukeattsubs", "dieselsubs", "cowcode", "year"]


def _texto(v) -> str:
    if v is None:
        return ""
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if isinstance(v, float):
        return repr(v)  # precisão integral, sem arredondamento
    return str(v)


def gravar_csv(destino: Path, nome: str, colunas: list[str], linhas) -> dict:
    """Ordena as linhas por todas as colunas (texto) para um CSV determinístico."""
    texto_linhas = sorted([_texto(r[c]) for c in colunas] for r in linhas)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(colunas)
    w.writerows(texto_linhas)
    dados = buf.getvalue().encode("utf-8")
    gz = gzip.compress(dados, mtime=0)
    (destino / f"{nome}.csv.gz").write_bytes(gz)
    return {"linhas": len(texto_linhas), "sha256_csv": hashlib.sha256(dados).hexdigest(),
            "sha256_gz": hashlib.sha256(gz).hexdigest()}


def esquema(campos) -> list[dict]:
    return [{"nome": f.name, "tipo": f.field_type, "modo": f.mode} for f in campos]


def dicionario_stata(destino: Path) -> dict:
    import pandas as pd
    r = requests.get(STATA_ORIGINAL, timeout=180)
    r.raise_for_status()
    caminho = destino / "_power_at_sea_original.dta"
    caminho.write_bytes(r.content)
    with pd.io.stata.StataReader(caminho) as leitor:
        rotulos = leitor.variable_labels()
    caminho.unlink()
    sel = {v: rotulos.get(v) for v in VARIAVEIS_DICIONARIO}
    for v, rot in sel.items():
        print(f"::notice title=Dicionário Power at Sea 2.0: {v}::{rot}")
    return {"fonte": STATA_ORIGINAL, "sha256_arquivo": hashlib.sha256(r.content).hexdigest(),
            "rotulos_selecionados": sel, "todos_os_rotulos": rotulos}


def main(argv: list[str]) -> int:
    destino = Path(argv[0]) if argv else Path("auditoria")
    destino.mkdir(parents=True, exist_ok=True)
    cfg = validar_cfg(carregar_config())
    p, d = cfg["gcp"]["projeto"], cfg["gcp"]["dataset"]
    bq = _bq(cfg)
    # p e d já passaram por validar_cfg (allowlist de identificadores).
    objetos = [(r["table_name"], r["table_type"]) for r in consultar(bq, (
        f"SELECT table_name, table_type FROM `{p}.{d}.INFORMATION_SCHEMA.TABLES` "  # nosec B608
        "WHERE NOT STARTS_WITH(table_name, '_staging_') ORDER BY table_name")).result()]
    objetos = [(ident(n), t) for n, t in objetos]
    tabelas = [n for n, t in objetos if t == "BASE TABLE"]
    views = [n for n, t in objetos if t == "VIEW"]

    # Estimativa prévia (dry run, sem custo) das views; aborta se a soma passar do teto.
    estimativas = {}
    from google.cloud import bigquery
    total = 0
    for v in views:
        j = bq.query(f"SELECT * FROM {tabela_fq(p, d, v)}",  # nosec B608
                     job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False))
        estimativas[v] = j.total_bytes_processed
        total += j.total_bytes_processed
    print(f"::notice title=estimativa::{len(views)} views, {total / 1e6:.1f} MB estimados no total")
    if total > MAX_BYTES_FATURAVEIS:
        print("::error::estimativa acima do teto; nada foi lido")
        return 1

    pacote = {"run_id": RUN_ID, "git_commit": GIT_SHA, "projeto": p, "dataset": d,
              "tabelas": {}, "views": {}, "estimativa_bytes_views": estimativas}
    for t in tabelas:
        ref = bq.get_table(f"{p}.{d}.{t}")
        linhas = list(bq.list_rows(ref))
        cols = [f.name for f in ref.schema]
        pacote["tabelas"][t] = {"esquema": esquema(ref.schema), "modificada_em": _texto(ref.modified),
                                **gravar_csv(destino, f"tabela__{t}", cols, linhas)}
        log.info("tabela %s: %s linhas", t, pacote["tabelas"][t]["linhas"])

    definicoes = {r["table_name"]: r["view_definition"] for r in consultar(
        bq, f"SELECT table_name, view_definition FROM `{p}.{d}.INFORMATION_SCHEMA.VIEWS`").result()}  # nosec B608
    for v in views:
        res = consultar(bq, f"SELECT * FROM {tabela_fq(p, d, v)}").result()  # nosec B608
        linhas = list(res)
        cols = [f.name for f in res.schema]
        (destino / f"view__{v}.sql").write_text(definicoes.get(v, ""), encoding="utf-8")
        pacote["views"][v] = {"esquema": esquema(res.schema),
                              "sha256_sql": hashlib.sha256(definicoes.get(v, "").encode()).hexdigest(),
                              **gravar_csv(destino, f"view__{v}", cols, linhas)}

    man = tabela_fq(p, d, "manifesto")
    pacote["ultimas_execucoes_bem_sucedidas"] = [
        {k: _texto(v) for k, v in dict(r).items()} for r in consultar(bq, (
            f"SELECT fonte, MAX(execucao) AS execucao, ANY_VALUE(run_id HAVING MAX execucao) AS run_id "  # nosec B608
            f"FROM {man} WHERE estado = 'SUCESSO' GROUP BY fonte ORDER BY fonte")).result()]
    pacote["dicionario_power_at_sea"] = dicionario_stata(destino)
    (destino / "MANIFESTO-AUDITORIA.json").write_text(
        json.dumps(pacote, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"::notice title=pacote de auditoria::{len(tabelas)} tabelas, {len(views)} views")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
