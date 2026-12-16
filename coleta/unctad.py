"""Frota mercante do UNCTADstat (bandeira de registro e propriedade efetiva).

O UNCTADstat entrega coleções em massa compactadas em 7z, com CSV dentro.
Todas as colunas entram como texto na tabela bruta; a tipagem fica nas views
(sql/), depois de conferido o esquema real na primeira execução.
Licença dos dados: CC BY 3.0 IGO (Nações Unidas / UNCTAD; fonte primária Clarksons Research).
"""
from __future__ import annotations

import csv
import gzip
from pathlib import Path

from comum import TMP, baixar, carregar_tabela, colunas_unicas, enviar_bucket, log

BULK = "https://unctadstat-api.unctad.org/bulkdownload/{c}/{arq}"
LICENCA = "CC BY 3.0 IGO (UNCTADstat)"


def normalizar_csv(origem: Path, destino: Path) -> list[str]:
    """Reescreve o CSV em UTF-8 com cabeçalho normalizado; devolve as colunas."""
    with open(origem, encoding="utf-8-sig", errors="replace", newline="") as f_in, \
            gzip.open(destino, "wt", encoding="utf-8", newline="") as f_out:
        leitor = csv.reader(f_in)
        cabecalho = colunas_unicas(next(leitor))
        escritor = csv.writer(f_out)
        escritor.writerow(cabecalho)
        for linha in leitor:
            escritor.writerow(linha)
    return cabecalho


def coletar(cfg: dict, manifesto) -> None:
    import py7zr

    for colecao in cfg["fontes"]["unctad"]["colecoes"]:
        url = BULK.format(c=colecao, arq=colecao.replace(".", "_"))
        tabela = "unctad_" + colecao.split(".", 1)[1].lower()
        pasta = TMP / "unctad" / colecao
        try:
            arq7z = baixar(url, pasta / f"{colecao}.7z")
            manifesto.registrar("unctad", url, arq7z, LICENCA)
            enviar_bucket(cfg, arq7z, f"bruto/unctad/{colecao}")
            with py7zr.SevenZipFile(arq7z) as z:
                z.extractall(pasta / "x")
            csvs = sorted((pasta / "x").rglob("*.csv"))
            if not csvs:
                raise RuntimeError("o arquivo 7z não contém CSV")
            uris, colunas = [], None
            for i, c in enumerate(csvs):
                saida = pasta / f"{tabela}_{i}.csv.gz"
                cols = normalizar_csv(c, saida)
                colunas = colunas or cols
                if cols != colunas:
                    log.warning("%s tem cabeçalho diferente; ignorado", c.name)
                    continue
                uris.append(enviar_bucket(cfg, saida, f"tratado/unctad/{colecao}"))
            carregar_tabela(cfg, uris, tabela, esquema=colunas)
        except Exception as e:  # noqa: BLE001
            # Falha isolada: as outras fontes seguem, e o manifesto registra o motivo.
            log.error("UNCTAD %s falhou: %s", colecao, e)
            manifesto.falha("unctad", url, str(e))
