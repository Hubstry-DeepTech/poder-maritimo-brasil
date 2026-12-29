"""Valida as views contra os dados reais SEM alterar o dataset.

Converte cada `CREATE OR REPLACE VIEW` em `CREATE TEMP TABLE` (existe só na sessão
do script e some ao final), encadeia as dependências e conta as linhas de cada uma.
Falha se alguma view der erro ou vier vazia. Usado no CI das branches, antes do merge.
"""
from __future__ import annotations

import re
import sys

from comum import RAIZ, carregar_config
from seguro import consultar, ident
from executar import fontes_ativas, ler_cabecalho_view

CRIA = re.compile(r"CREATE\s+OR\s+REPLACE\s+VIEW\s+`[^`]*\.([^`.]+)`\s+AS\s", re.I)


def montar_script(cfg: dict, so: set[str] | None = None, final: str | None = None) -> tuple[str, list[str], list[str]]:
    """Script com as views como tabelas temporárias. `so` restringe as views; `final` troca a
    contagem de linhas por outra consulta de leitura sobre elas."""
    p, d = cfg["gcp"]["projeto"], cfg["gcp"]["dataset"]
    ativas = fontes_ativas(cfg)
    definidas: list[str] = []
    ignoradas: list[str] = []
    partes = []
    for arq in sorted((RAIZ / "sql").glob("*.sql")):
        texto = arq.read_text(encoding="utf-8")
        requer, _ = ler_cabecalho_view(texto)
        if any(r not in ativas for r in requer):
            ignoradas.append(arq.name)
            continue
        sql = texto.replace("${projeto}", p).replace("${dataset}", d)
        m = CRIA.search(sql)
        if not m:
            raise ValueError(f"{arq.name}: CREATE OR REPLACE VIEW não encontrado")
        nome = ident(m.group(1))
        if so is not None and nome not in so:
            continue
        corpo = sql[m.end():].strip().rstrip(";")
        for anterior in definidas:
            corpo = corpo.replace(f"`{p}.{d}.{anterior}`", anterior)
        partes.append(f"CREATE TEMP TABLE {nome} AS\n{corpo};")
        definidas.append(nome)
    if final:
        return "\n\n".join(partes + [final]), definidas, ignoradas
    contagem = " UNION ALL ".join(f"SELECT '{n}' AS view, COUNT(*) AS linhas FROM {n}" for n in definidas)  # nosec B608
    partes.append(contagem + " ORDER BY view;")
    return "\n\n".join(partes), definidas, ignoradas


def main() -> int:
    from google.cloud import bigquery
    cfg = carregar_config()
    script, definidas, ignoradas = montar_script(cfg)
    bq = bigquery.Client(project=cfg["gcp"]["projeto"], location=cfg["gcp"]["regiao"])
    try:
        linhas = list(consultar(bq, script).result())
    except Exception as e:  # noqa: BLE001
        print(f"ERRO ao executar as views: {e}")
        return 1
    print("| view | linhas |\n|---|---|")
    vazias = []
    for r in linhas:
        print(f"| {r['view']} | {r['linhas']} |")
        # Anotação pública (legível pela API do GitHub sem login): evidência da contagem.
        print(f"::notice title=view {r['view']}::{r['view']}: {r['linhas']} linhas")
        if r["linhas"] == 0:
            vazias.append(r["view"])
    for i in ignoradas:
        print(f"| {i} | IGNORADA (fonte inativa) |")
    if vazias:
        print(f"Views vazias: {vazias}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
