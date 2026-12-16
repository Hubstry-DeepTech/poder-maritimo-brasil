"""Ponto de entrada: roda as fontes ativas, grava o manifesto e cria as views.

Uso:
    python coleta/executar.py                 # todas as fontes ativas
    python coleta/executar.py wdi antaq       # só algumas
    MODO_LOCAL=1 python coleta/executar.py wdi  # baixa e confere, sem nuvem
"""
from __future__ import annotations

import sys

import antaq
import crisher_souva
import unctad
import wdi
from comum import RAIZ, Manifesto, carregar_config, carregar_tabela, enviar_bucket, log, modo_local

FONTES = {"wdi": wdi, "unctad": unctad, "antaq": antaq, "crisher_souva": crisher_souva}


def criar_views(cfg: dict) -> None:
    if modo_local():
        return
    from google.cloud import bigquery
    bq = bigquery.Client(project=cfg["gcp"]["projeto"], location=cfg["gcp"]["regiao"])
    for arq in sorted((RAIZ / "sql").glob("*.sql")):
        sql = arq.read_text(encoding="utf-8").replace("${dataset}", cfg["gcp"]["dataset"]) \
                                             .replace("${projeto}", cfg["gcp"]["projeto"])
        try:
            bq.query(sql).result()
            log.info("view criada: %s", arq.name)
        except Exception as e:  # noqa: BLE001
            # Uma view pode depender de tabela que ainda não carregou; não derruba a execução.
            log.warning("view %s não criada: %s", arq.name, str(e)[:300])


def main(pedidas: list[str]) -> int:
    cfg = carregar_config()
    manifesto = Manifesto()
    escolhidas = pedidas or [n for n, m in FONTES.items() if cfg["fontes"][n]["ativo"]]
    erros = 0
    for nome in escolhidas:
        log.info("=== fonte: %s ===", nome)
        try:
            FONTES[nome].coletar(cfg, manifesto)
        except Exception as e:  # noqa: BLE001
            erros += 1
            log.error("fonte %s falhou: %s", nome, e)
            manifesto.falha(nome, "", str(e))
    caminho = manifesto.salvar()
    uri = enviar_bucket(cfg, caminho, f"manifestos/{manifesto.inicio[:19].replace(':', '')}")
    carregar_tabela(cfg, [uri], "manifesto", formato="NEWLINE_DELIMITED_JSON",
                    esquema=Manifesto.CAMPOS, anexar=True)
    criar_views(cfg)
    falhas = [i for i in manifesto.itens if i["sha256"] is None]
    log.info("concluído: %d arquivos, %d falhas", len(manifesto.itens) - len(falhas), len(falhas))
    for f in falhas:
        log.info("  falha: %s %s %s", f["fonte"], f["url"], f["obs"])
    return 1 if erros == len(escolhidas) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
