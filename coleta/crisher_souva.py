"""Poder naval: Crisher & Souva, "Power at Sea 2.0" (1865-2025), Harvard Dataverse.

Lista os arquivos do conjunto pela API do Dataverse e baixa os tabulares.
A tonelagem de navios de guerra por país e ano permite comparar, no longo
prazo, Brasil, Reino Unido, Estados Unidos, Japão e China.
Citação obrigatória: Crisher, B. B.; Souva, M. Power at Sea 2.0: Naval Power
Data 1865-2025. International Interactions, 2026.
"""
from __future__ import annotations

import requests

from comum import TMP, USER_AGENT, baixar, carregar_tabela, enviar_bucket, log
from unctad import normalizar_csv

DV = "https://dataverse.harvard.edu"
LICENCA = "Termos do Harvard Dataverse (ver página do DOI); citação obrigatória"


def coletar(cfg: dict, manifesto) -> None:
    doi = cfg["fontes"]["crisher_souva"]["doi"]
    meta_url = f"{DV}/api/datasets/:persistentId/?persistentId={doi}"
    meta = requests.get(meta_url, timeout=60, headers={"User-Agent": USER_AGENT}).json()
    versao = meta["data"]["latestVersion"]
    log.info("Dataverse %s, licença declarada: %s", doi, versao.get("license", {}))
    for f in versao["files"]:
        df = f["dataFile"]
        nome = df.get("filename", "")
        if not nome.lower().endswith((".csv", ".tab", ".tsv")):
            continue
        # format=original devolve o arquivo como o autor depositou.
        url = f"{DV}/api/access/datafile/{df['id']}?format=original"
        try:
            arq = baixar(url, TMP / "crisher_souva" / df.get("originalFileName", nome))
            manifesto.registrar("crisher_souva", url, arq, LICENCA, obs=nome)
            enviar_bucket(cfg, arq, "bruto/crisher_souva")
            if arq.suffix.lower() != ".csv":
                log.info("%s não é CSV; fica só no bucket", arq.name)
                continue
            saida = TMP / "crisher_souva" / (arq.stem + ".csv.gz")
            colunas = normalizar_csv(arq, saida)
            uri = enviar_bucket(cfg, saida, "tratado/crisher_souva")
            tabela = "naval_" + "".join(ch if ch.isalnum() else "_" for ch in arq.stem.lower())
            carregar_tabela(cfg, [uri], tabela, esquema=colunas)
        except Exception as e:  # noqa: BLE001
            log.error("Crisher-Souva %s falhou: %s", nome, e)
            manifesto.falha("crisher_souva", url, str(e))
