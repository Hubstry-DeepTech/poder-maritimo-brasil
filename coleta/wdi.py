"""Indicadores do Banco Mundial (World Development Indicators, WDI) via API v2.

Saída: tabela `wdi` em formato longo (pais, indicador, ano, valor).
Licença dos dados: CC BY 4.0, com atribuição ao Banco Mundial e à fonte primária.
"""
from __future__ import annotations

import json

from comum import TMP, baixar, carregar_tabela, enviar_bucket, gravar_jsonl_gz, log

API = "https://api.worldbank.org/v2/country/{paises}/indicator/{ind}?format=json&per_page=20000&date={ini}:2100"
LICENCA = "CC BY 4.0 (Banco Mundial, WDI)"


def registros_wdi(pagina: list, indicador: str, nome: str):
    """Converte a resposta da API em linhas da tabela longa."""
    if not isinstance(pagina, list) or len(pagina) < 2 or pagina[1] is None:
        return
    for item in pagina[1]:
        if item.get("value") is None:
            continue
        yield {
            "pais_iso3": item.get("countryiso3code") or item["country"]["id"],
            "pais": item["country"]["value"],
            "indicador": indicador,
            "nome_indicador": nome,
            "ano": int(item["date"]),
            "valor": float(item["value"]),
        }


def coletar(cfg: dict, manifesto) -> None:
    paises = ";".join(cfg["paises"])
    linhas = []
    for ind, nome in cfg["fontes"]["wdi"]["indicadores"].items():
        url = API.format(paises=paises, ind=ind, ini=cfg["ano_inicial"])
        destino = TMP / "wdi" / f"{ind}.json"
        try:
            baixar(url, destino)
            manifesto.registrar("wdi", url, destino, LICENCA)
            pagina = json.loads(destino.read_text(encoding="utf-8"))
            novas = list(registros_wdi(pagina, ind, nome))
            log.info("WDI %s: %d valores", ind, len(novas))
            linhas.extend(novas)
        except Exception as e:  # noqa: BLE001
            log.error("WDI %s falhou: %s", ind, e)
            manifesto.falha("wdi", url, str(e))
    if not linhas:
        raise RuntimeError("WDI sem dados")
    arq = gravar_jsonl_gz(linhas, TMP / "wdi.jsonl.gz")
    uri = enviar_bucket(cfg, arq, "tratado/wdi")
    carregar_tabela(cfg, [uri], "wdi", formato="NEWLINE_DELIMITED_JSON")
