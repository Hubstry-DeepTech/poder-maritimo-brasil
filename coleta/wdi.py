"""Indicadores do Banco Mundial (World Development Indicators, WDI) via API v2.

Saída: tabela `wdi` em formato longo (pais, indicador, ano, valor).
Licença dos dados: CC BY 4.0, com atribuição ao Banco Mundial e à fonte primária, exceto
os indicadores de gasto militar, sujeitos aos termos do SIPRI (ver LICENCAS_DE_TERCEIROS).
Valores ausentes não viram zero: simplesmente não geram linha.
"""
from __future__ import annotations

import json

from comum import (FALHA, PARCIAL, TMP, Resultado, baixar, carregar_protegido, enviar_bucket,
                   estado_por_contagem, gravar_jsonl_gz, log)

API = "https://api.worldbank.org/v2/country/{paises}/indicator/{ind}?format=json&per_page=20000&date={ini}:2100"
LICENCA = "CC BY 4.0 (Banco Mundial, WDI)"
LICENCA_SIPRI = ("Termos do SIPRI (Stockholm International Peace Research Institute); citação obrigatória; "
                 "uso comercial exige licença: https://www.sipri.org/about/terms-and-conditions")
# Indicadores que o Banco Mundial republica sob os termos de terceiros, não sob CC BY 4.0.
LICENCAS_DE_TERCEIROS = {"MS.MIL.XPND.GD.ZS": LICENCA_SIPRI, "MS.MIL.XPND.CD": LICENCA_SIPRI}


def licenca_do_indicador(indicador: str) -> str:
    """Licença registrada no manifesto para cada indicador do WDI."""
    return LICENCAS_DE_TERCEIROS.get(indicador, LICENCA)


def validar_pagina(pagina) -> None:
    """Falha se a resposta não tiver o formato esperado ou vier paginada (dados incompletos)."""
    if not isinstance(pagina, list) or len(pagina) < 2:
        raise ValueError(f"resposta inesperada da API: {str(pagina)[:200]}")
    meta = pagina[0] or {}
    if int(meta.get("pages", 1) or 1) > 1:
        raise ValueError(f"resposta paginada ({meta.get('pages')} páginas): coleta incompleta")


def registros_wdi(pagina: list, indicador: str, nome: str):
    """Converte a resposta da API em linhas da tabela longa (ignora valores ausentes)."""
    if pagina[1] is None:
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


def coletar(cfg: dict, manifesto) -> Resultado:
    res = Resultado("wdi")
    paises = ";".join(cfg["paises"])
    indicadores = cfg["fontes"]["wdi"]["indicadores"]
    linhas, ok = [], 0
    for ind, nome in indicadores.items():
        url = API.format(paises=paises, ind=ind, ini=cfg["ano_inicial"])
        destino = TMP / "wdi" / f"{ind}.json"
        try:
            baixar(url, destino)
            uri = enviar_bucket(cfg, destino, "bruto/wdi")
            pagina = json.loads(destino.read_text(encoding="utf-8"))
            validar_pagina(pagina)
            novas = list(registros_wdi(pagina, ind, nome))
            if not novas:
                raise ValueError("resposta sem nenhum valor")
            anos = [r["ano"] for r in novas]
            manifesto.registrar("wdi", url, destino, licenca_do_indicador(ind), uri_bruto=uri, tabela="wdi", linhas=len(novas),
                                cobertura_ini=min(anos), cobertura_fim=max(anos), codificacao="utf-8")
            log.info("WDI %s: %d valores", ind, len(novas))
            linhas.extend(novas)
            ok += 1
        except Exception as e:  # noqa: BLE001
            log.error("WDI %s falhou: %s", ind, e)
            manifesto.falha("wdi", url, str(e))
            res.detalhes.append(f"{ind}: {e}")
    res.estado = estado_por_contagem(ok, len(indicadores))
    if res.estado == FALHA:
        return res
    arq = gravar_jsonl_gz(linhas, TMP / "wdi.jsonl.gz")
    uri = enviar_bucket(cfg, arq, "tratado/wdi")
    promovida, motivo, _ = carregar_protegido(cfg, [uri], "wdi", formato="NEWLINE_DELIMITED_JSON",
                                              coluna_ano="ano",
            manifesto=manifesto, fonte="wdi")
    if not promovida:
        res.rebaixar(PARCIAL, f"tabela wdi mantida: {motivo}")
    return res
