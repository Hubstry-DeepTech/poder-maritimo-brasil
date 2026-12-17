"""Pacote privado de auditoria (PMB-PACOTE-AUDITORIA-01).

Roda no Cloud Shell, com a sessão do responsável, PERSONIFICANDO a conta de leitura
pmb-auditoria-leitura (sem chave JSON). Lê só as views aud_* do dataset de auditoria.

Uso:
  python3 pacote_auditoria.py --homologar   # prova acesso à view aprovada e negação na origem
  python3 pacote_auditoria.py               # gera o ZIP privado e o .sha256 ao lado

Garantias:
- Lista fechada: só os objetos de OBJETOS_AUD; cada coluna recebida é conferida com a
  lista enumerada; divergência aborta.
- Reprodutibilidade: impressão digital da origem (tabelas, SQL das views, linhagem) antes e
  depois; qualquer mudança descarta o pacote.
- Custo: o dry run (simulação sem custo) somado abaixo de 1 GiB é só condição para
  começar. Cada consulta tem limite próprio de 5 GiB faturáveis. Os bytes faturados de
  cada consulta e o total vão para o manifesto do pacote.
- Entrega: ZIP local; o SHA-256 do ZIP fica num arquivo separado, fora do ZIP.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

PROJETO = "innate-gizmo-464917-m6"
ORIGEM = "poder_maritimo"
AUDITORIA = "poder_maritimo_auditoria"
CONTA = f"pmb-auditoria-leitura@{PROJETO}.iam.gserviceaccount.com"
LIMITE_POR_CONSULTA = 5 * 1024**3          # bytes faturáveis por consulta
CONDICAO_INICIO_DRY_RUN = 1 * 1024**3      # estimativa somada para começar (não é teto)
RAIZ = Path(__file__).resolve().parent.parent

# Identificadores interpolados nas consultas: só constantes deste módulo e nomes aud_*
# extraídos do SQL versionado e validados por regex ([a-z0-9_]+).
# Objetos de origem cujos metadados entram na impressão digital (tabelas e views).
TABELAS_ORIGEM = ["wdi", "unctad_merchantfleet", "unctad_fleetbeneficialowners",
                  "naval_poweratsea_v2_data_1865_2025", "manifesto"]
VIEWS_ORIGEM = ["dim_paises", "v_painel_paises", "v_elementos_mahan", "v_mahan_cobertura",
                "v_dependencia_fretes", "v_frota_bandeira", "v_bandeira_vs_propriedade", "v_poder_naval"]


def colunas_enumeradas() -> dict[str, list[str]]:
    """Lê as colunas de saída de cada view aud_* direto do SQL versionado."""
    out = {}
    for f in sorted((RAIZ / "sql" / "auditoria").glob("*.sql")):
        sql = f.read_text(encoding="utf-8")
        nome = re.search(r"\.(aud_[a-z0-9_]+)`", sql).group(1)
        sel = sql[sql.rindex("SELECT ") + 7: sql.index("\nFROM", sql.rindex("SELECT "))]
        cols = [c.strip().split(".")[-1] for c in sel.split(",")]
        assert all(re.fullmatch(r"[a-z0-9_]+", c) for c in cols), (f.name, cols)
        out[nome] = cols
    return out


OBJETOS_AUD = colunas_enumeradas()


def credenciais():
    import google.auth
    from google.auth import impersonated_credentials
    origem, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    return impersonated_credentials.Credentials(
        source_credentials=origem, target_principal=CONTA,
        target_scopes=["https://www.googleapis.com/auth/bigquery.readonly",
                       "https://www.googleapis.com/auth/cloud-platform"], lifetime=3600)


def cliente():
    from google.cloud import bigquery
    return bigquery.Client(project=PROJETO, credentials=credenciais(), location="southamerica-east1")


def consulta(bq, sql: str, dry: bool = False):
    from google.cloud import bigquery
    cfg = bigquery.QueryJobConfig(dry_run=dry, use_query_cache=False,
                                  maximum_bytes_billed=None if dry else LIMITE_POR_CONSULTA)
    return bq.query(sql, job_config=cfg)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def impressao_digital(bq) -> dict:
    d = {"tabelas": {}, "views_origem": {}, "views_auditoria": {}}
    for t in TABELAS_ORIGEM:
        ref = bq.get_table(f"{PROJETO}.{ORIGEM}.{t}")
        d["tabelas"][t] = {"modificada_em": ref.modified.isoformat(), "linhas": ref.num_rows}
    for v in VIEWS_ORIGEM:
        d["views_origem"][v] = sha(bq.get_table(f"{PROJETO}.{ORIGEM}.{v}").view_query.encode())
    for v in OBJETOS_AUD:
        d["views_auditoria"][v] = sha(bq.get_table(f"{PROJETO}.{AUDITORIA}.{v}").view_query.encode())
    linhas = sorted(json.dumps({k: str(x) for k, x in dict(r).items()}, sort_keys=True)
                    for r in consulta(bq, f"SELECT * FROM `{PROJETO}.{AUDITORIA}.aud_linhagem`").result())  # nosec B608 (identificadores: constantes e nomes validados por regex)
    d["linhagem_sha256"] = sha("\n".join(linhas).encode())
    return d


def homologar() -> int:
    """A conta lê uma view aprovada e é barrada na tabela e na view de origem."""
    from google.api_core.exceptions import Forbidden
    bq = cliente()
    n = list(consulta(bq, f"SELECT COUNT(*) AS n FROM `{PROJETO}.{AUDITORIA}.aud_v_mahan_cobertura`").result())[0]["n"]  # nosec B608 (identificadores: constantes e nomes validados por regex)
    print(f"OK: view aprovada aud_v_mahan_cobertura lida pela conta de auditoria ({n} linhas)")
    falhas = 0
    for alvo in (f"{ORIGEM}.wdi", f"{ORIGEM}.v_poder_naval"):
        try:
            list(consulta(bq, f"SELECT 1 FROM `{PROJETO}.{alvo}` LIMIT 1").result())  # nosec B608 (identificadores: constantes e nomes validados por regex)
            print(f"FALHA: a conta conseguiu ler {alvo}")
            falhas += 1
        except Forbidden as e:
            print(f"OK: acesso negado a {alvo} ({e.code})")
    return 1 if falhas else 0


def _texto(v) -> str:
    if v is None:
        return ""
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return repr(v) if isinstance(v, float) else str(v)


def exportar() -> int:
    bq = cliente()
    inicio = dt.datetime.now(dt.timezone.utc)
    antes = impressao_digital(bq)

    estimado = {v: consulta(bq, f"SELECT * FROM `{PROJETO}.{AUDITORIA}.{v}`", dry=True).total_bytes_processed  # nosec B608 (identificadores: constantes e nomes validados por regex)
                for v in OBJETOS_AUD}
    total_estimado = sum(estimado.values())
    print(f"estimativa (dry run) somada: {total_estimado / 1e6:.2f} MB")
    if total_estimado > CONDICAO_INICIO_DRY_RUN:
        print("ABORTADO: estimativa acima da condição de início (1 GiB)")
        return 1

    tmp = Path(tempfile.mkdtemp(prefix="pmb-auditoria-"))
    objetos, faturado = {}, {}
    try:
        for v, cols_esperadas in OBJETOS_AUD.items():
            job = consulta(bq, f"SELECT * FROM `{PROJETO}.{AUDITORIA}.{v}`")  # nosec B608 (identificadores: constantes e nomes validados por regex)
            res = job.result()
            cols = [f.name for f in res.schema]
            if cols != cols_esperadas:
                print(f"ABORTADO: {v} devolveu colunas fora da lista: {cols}")
                return 1
            linhas = sorted([_texto(r[c]) for c in cols] for r in res)
            buf = io.StringIO()
            w = csv.writer(buf, lineterminator="\n")
            w.writerow(cols)
            w.writerows(linhas)
            dados = buf.getvalue().encode("utf-8")
            (tmp / f"{v}.csv").write_bytes(dados)
            faturado[v] = job.total_bytes_billed or 0
            objetos[v] = {"linhas": len(linhas), "sha256_csv": sha(dados),
                          "esquema": [{"nome": f.name, "tipo": f.field_type, "modo": f.mode} for f in res.schema],
                          "job_id": job.job_id, "bytes_processados": job.total_bytes_processed,
                          "bytes_faturados": faturado[v]}
        for v in VIEWS_ORIGEM:
            (tmp / f"sql_origem__{v}.sql").write_text(bq.get_table(f"{PROJETO}.{ORIGEM}.{v}").view_query, encoding="utf-8")
        for v in OBJETOS_AUD:
            (tmp / f"sql_auditoria__{v}.sql").write_text(bq.get_table(f"{PROJETO}.{AUDITORIA}.{v}").view_query, encoding="utf-8")

        depois = impressao_digital(bq)
        if depois != antes:
            print("ABORTADO: a origem mudou durante a exportação; pacote descartado")
            return 1

        try:
            commit = subprocess.run(["git", "-C", str(RAIZ), "rev-parse", "HEAD"], capture_output=True,
                                    text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            commit = "desconhecido"
        manifesto = {
            "pacote": "PMB-PACOTE-AUDITORIA-01", "projeto": PROJETO, "dataset_auditoria": AUDITORIA,
            "conta": CONTA, "commit_repositorio": commit,
            "inicio": inicio.isoformat(), "fim": dt.datetime.now(dt.timezone.utc).isoformat(),
            "impressao_digital_origem": antes,
            "custo": {"estimativa_dry_run_bytes": estimado, "estimativa_total_bytes": total_estimado,
                      "condicao_de_inicio_bytes": CONDICAO_INICIO_DRY_RUN,
                      "limite_por_consulta_bytes": LIMITE_POR_CONSULTA,
                      "bytes_faturados_por_consulta": faturado,
                      "bytes_faturados_total": sum(faturado.values()),
                      "observacao": "Bytes das consultas de impressão digital (aud_linhagem, 2 vezes) "
                                    "não estão somados acima; ver o histórico de jobs da conta."},
            "objetos": objetos,
        }
        (tmp / "MANIFESTO-AUDITORIA.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=1),
                                                      encoding="utf-8")
        padrao = re.compile(rb"BEGIN [A-Z ]*PRIVATE KEY|\"private_key\"|ya29\.|ghp_[0-9A-Za-z]{20}|gs://", re.I)
        for f in tmp.iterdir():
            if padrao.search(f.read_bytes()):
                print(f"ABORTADO: padrão proibido (credencial ou caminho de bucket) em {f.name}")
                return 1
        nome = f"pmb-pacote-auditoria-{inicio.strftime('%Y%m%d-%H%M%S')}"
        zip_path = Path.cwd() / f"{nome}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(tmp.iterdir()):
                z.write(f, f.name)
        (Path.cwd() / f"{nome}.zip.sha256").write_text(f"{sha(zip_path.read_bytes())}  {zip_path.name}\n")
        print(f"OK: {zip_path.name} e {zip_path.name}.sha256 gerados; "
              f"{sum(faturado.values())} bytes faturados nas consultas de dados")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS"):
        sys.exit("Este roteiro é para execução privada no Cloud Shell, não no GitHub Actions.")
    sys.exit(homologar() if "--homologar" in sys.argv[1:] else exportar())
