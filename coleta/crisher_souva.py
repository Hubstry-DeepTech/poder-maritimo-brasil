"""Poder naval: Crisher & Souva, "Power at Sea 2.0" (1865-2025), Harvard Dataverse.

Lista os arquivos do conjunto pela API do Dataverse e baixa os originais.
Os autores depositaram arquivos Stata (.dta); o coletor converte .dta, .tab,
.tsv e .csv em CSV e carrega no BigQuery. A versão do conjunto fica no manifesto.
Citação obrigatória: Crisher, B. B.; Souva, M. Power at Sea 2.0: Naval Power
Data 1865-2025. International Interactions, 2026.
"""
from __future__ import annotations

import csv
import gzip
from pathlib import Path

import requests

from comum import (PARCIAL, TMP, USER_AGENT, Resultado, baixar, carregar_protegido, colunas_unicas,
                   enviar_bucket, estado_por_contagem, log)
from unctad import normalizar_csv

DV = "https://dataverse.harvard.edu"
FORMATOS = (".csv", ".tab", ".tsv", ".dta")


def dta_para_csv(origem: Path, destino: Path) -> tuple[list[str], int]:
    """Converte Stata em CSV gz. Valores ausentes viram campo vazio (NULL), nunca zero."""
    import pandas as pd
    df = pd.read_stata(origem, convert_categoricals=False, convert_missing=False)
    colunas = colunas_unicas([str(c) for c in df.columns])
    df.columns = colunas
    with gzip.open(destino, "wt", encoding="utf-8", newline="") as f:
        df.to_csv(f, index=False, na_rep="", quoting=csv.QUOTE_MINIMAL)
    return colunas, len(df)


def converter(arq: Path, destino: Path) -> tuple[list[str], int, str]:
    suf = arq.suffix.lower()
    if suf == ".dta":
        cols, n = dta_para_csv(arq, destino)
        return cols, n, "stata"
    delim = "\t" if suf in (".tab", ".tsv") else ","
    return normalizar_csv(arq, destino, delimitador=delim)


def coletar(cfg: dict, manifesto) -> Resultado:
    res = Resultado("crisher_souva")
    doi = cfg["fontes"]["crisher_souva"]["doi"]
    meta_url = f"{DV}/api/datasets/:persistentId/?persistentId={doi}"
    meta = requests.get(meta_url, timeout=60, headers={"User-Agent": USER_AGENT}).json()
    versao = meta["data"]["latestVersion"]
    rotulo = f"v{versao.get('versionNumber')}.{versao.get('versionMinorNumber')}"
    licenca = f"Harvard Dataverse {doi} {rotulo}; licença declarada: {versao.get('license', {}).get('name', 'não declarada')}"
    log.info("Dataverse %s %s", doi, licenca)
    arquivos = [f["dataFile"] for f in versao["files"]
                if Path(f["dataFile"].get("originalFileName") or f["dataFile"].get("filename", "")).suffix.lower() in FORMATOS
                or f["dataFile"].get("filename", "").lower().endswith(FORMATOS)]
    ok = 0
    for df in arquivos:
        nome = df.get("originalFileName") or df.get("filename", "")
        url = f"{DV}/api/access/datafile/{df['id']}?format=original"
        try:
            arq = baixar(url, TMP / "crisher_souva" / nome)
            uri_bruto = enviar_bucket(cfg, arq, "bruto/crisher_souva")
            saida = TMP / "crisher_souva" / (arq.stem + ".csv.gz")
            colunas, n, cod = converter(arq, saida)
            tabela = "naval_" + "".join(ch if ch.isalnum() else "_" for ch in arq.stem.lower())
            manifesto.registrar("crisher_souva", url, arq, licenca, obs=rotulo, uri_bruto=uri_bruto,
                                tabela=tabela, linhas=n, codificacao=cod)
            uri = enviar_bucket(cfg, saida, "tratado/crisher_souva")
            ano = "year" if "year" in colunas else None
            promovida, motivo, _ = carregar_protegido(cfg, [uri], tabela, esquema=colunas, coluna_ano=ano,
            manifesto=manifesto, fonte="crisher_souva")
            if promovida:
                ok += 1
            else:
                res.rebaixar(PARCIAL, f"{tabela} mantida: {motivo}")
        except Exception as e:  # noqa: BLE001
            log.error("Crisher-Souva %s falhou: %s", nome, e)
            manifesto.falha("crisher_souva", url, str(e))
            res.detalhes.append(f"{nome}: {e}")
    estado = estado_por_contagem(ok, len(arquivos))
    res.rebaixar(estado, f"{ok}/{len(arquivos)} arquivos carregados")
    return res
