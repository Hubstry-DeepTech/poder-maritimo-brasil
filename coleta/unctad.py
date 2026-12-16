"""Frota mercante do UNCTADstat (bandeira de registro e propriedade efetiva).

O UNCTADstat entrega coleções em massa compactadas em 7z, com CSV dentro.
Todas as colunas entram como texto na tabela bruta; a tipagem fica nas views (sql/).
Licença dos dados: CC BY 3.0 IGO (Nações Unidas / UNCTAD; fonte primária Clarksons Research).
"""
from __future__ import annotations

import csv
import gzip
from pathlib import Path

from comum import (FALHA, PARCIAL, TMP, Resultado, baixar, carregar_protegido, colunas_unicas,
                   detectar_codificacao, enviar_bucket, estado_por_contagem, log)

BULK = "https://unctadstat-api.unctad.org/bulkdownload/{c}/{arq}"
LICENCA = "CC BY 3.0 IGO (UNCTADstat)"


def normalizar_csv(origem: Path, destino: Path, delimitador: str = ",",
                   codificacao: str | None = None) -> tuple[list[str], int, str]:
    """Reescreve em CSV UTF-8 (vírgula), cabeçalho normalizado. Devolve (colunas, linhas, codificação)."""
    cod = codificacao or detectar_codificacao(origem)
    n = 0
    with open(origem, encoding=cod, newline="") as f_in, \
            gzip.open(destino, "wt", encoding="utf-8", newline="") as f_out:
        leitor = csv.reader(f_in, delimiter=delimitador)
        cabecalho = colunas_unicas(next(leitor))
        escritor = csv.writer(f_out)
        escritor.writerow(cabecalho)
        for linha in leitor:
            escritor.writerow(linha)
            n += 1
    return cabecalho, n, cod


def coletar(cfg: dict, manifesto) -> Resultado:
    import py7zr

    res = Resultado("unctad")
    colecoes = cfg["fontes"]["unctad"]["colecoes"]
    ok = 0
    for colecao in colecoes:
        url = BULK.format(c=colecao, arq=colecao.replace(".", "_"))
        tabela = "unctad_" + colecao.split(".", 1)[1].lower()
        pasta = TMP / "unctad" / colecao
        try:
            arq7z = baixar(url, pasta / f"{colecao}.7z")
            uri_bruto = enviar_bucket(cfg, arq7z, f"bruto/unctad/{colecao}")
            with py7zr.SevenZipFile(arq7z) as z:
                z.extractall(pasta / "x")
            csvs = sorted((pasta / "x").rglob("*.csv"))
            if not csvs:
                raise RuntimeError("o arquivo 7z não contém CSV")
            uris, colunas, total = [], None, 0
            cods = set()
            for i, c in enumerate(csvs):
                saida = pasta / f"{tabela}_{i}.csv.gz"
                cols, n, cod = normalizar_csv(c, saida)
                cods.add(cod)
                if colunas and cols != colunas:
                    raise RuntimeError(f"{c.name} tem cabeçalho diferente do primeiro CSV")
                colunas = colunas or cols
                total += n
                uris.append(enviar_bucket(cfg, saida, f"tratado/unctad/{colecao}"))
            manifesto.registrar("unctad", url, arq7z, LICENCA, uri_bruto=uri_bruto, tabela=tabela,
                                linhas=total, codificacao=",".join(sorted(cods)))
            promovida, motivo, cob = carregar_protegido(cfg, uris, tabela, esquema=colunas,
                                                        coluna_ano="year",
            manifesto=manifesto, fonte="unctad")
            if not promovida:
                res.rebaixar(PARCIAL, f"{tabela} mantida: {motivo}")
            ok += 1
        except Exception as e:  # noqa: BLE001
            log.error("UNCTAD %s falhou: %s", colecao, e)
            manifesto.falha("unctad", url, str(e))
            res.detalhes.append(f"{colecao}: {e}")
    estado = estado_por_contagem(ok, len(colecoes))
    if estado != res.estado:
        res.rebaixar(estado, f"{ok}/{len(colecoes)} coleções")
    if ok == 0:
        res.estado = FALHA
    return res
