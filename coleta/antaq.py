"""Estatístico Aquaviário da ANTAQ: tabela de carga por ano (2010 em diante).

Cada linha de carga traz o tipo de navegação (longo curso, cabotagem, interior,
apoio) e o peso bruto. É a base para medir o peso da cabotagem no transporte
brasileiro. Os arquivos anuais são grandes; o script lê em fluxo, acrescenta a
coluna `ano` e normaliza o cabeçalho.
Os endereços dos arquivos são lidos da página oficial de download, para não
depender de nomes fixos.
"""
from __future__ import annotations

import gzip
import io
import re
import zipfile
from urllib.parse import urljoin

import requests

from comum import (TMP, USER_AGENT, baixar, carregar_tabela, colunas_unicas,
                   enviar_bucket, log)

LICENCA = "Dados abertos do governo federal (ANTAQ, Estatístico Aquaviário)"


def links_carga(html: str, base: str) -> dict[int, str]:
    """Extrai da página de download os links dos arquivos anuais de carga."""
    links = {}
    for href in re.findall(r'href=["\']([^"\']+\.zip)["\']', html, flags=re.I):
        nome = href.rsplit("/", 1)[-1]
        m = re.fullmatch(r"(\d{4})Carga\.zip", nome, flags=re.I)
        if m:
            links[int(m.group(1))] = urljoin(base, href)
    return links


def reescrever(arq_zip, ano: int, destino) -> list[str]:
    """Lê o .txt (separador ;) dentro do zip e grava CSV gz com a coluna ano."""
    with zipfile.ZipFile(arq_zip) as z:
        membro = next(n for n in z.namelist() if n.lower().endswith(".txt"))
        with z.open(membro) as bruto:
            texto = io.TextIOWrapper(bruto, encoding="utf-8-sig", errors="replace", newline="")
            cab = texto.readline().rstrip("\r\n").split(";")
            colunas = colunas_unicas(cab) + ["ano"]
            with gzip.open(destino, "wt", encoding="utf-8", newline="") as out:
                out.write(";".join(colunas) + "\n")
                for linha in texto:
                    linha = linha.rstrip("\r\n")
                    if linha:
                        out.write(f"{linha};{ano}\n")
    return colunas


def coletar(cfg: dict, manifesto) -> None:
    fonte = cfg["fontes"]["antaq"]
    pagina = fonte["pagina_download"]
    ini, fim = fonte["anos"]
    html = requests.get(pagina, timeout=60, headers={"User-Agent": USER_AGENT}).text
    links = links_carga(html, pagina)
    if not links:
        # Fallback: padrão de nome observado no portal (a confirmar).
        log.warning("nenhum link de carga na página; usando padrão de nome")
        links = {a: urljoin(pagina, f"../txt/{a}Carga.zip") for a in range(ini, fim + 1)}
    uris, colunas = [], None
    for ano in range(ini, fim + 1):
        url = links.get(ano)
        if not url:
            manifesto.falha("antaq", pagina, f"sem arquivo de carga para {ano}")
            continue
        try:
            z = baixar(url, TMP / "antaq" / f"{ano}Carga.zip")
            manifesto.registrar("antaq", url, z, LICENCA)
            saida = TMP / "antaq" / f"carga_{ano}.csv.gz"
            cols = reescrever(z, ano, saida)
            z.unlink()  # libera disco no runner
            if colunas and cols != colunas:
                log.warning("cabeçalho de %d difere do primeiro ano; carregado à parte", ano)
                u = enviar_bucket(cfg, saida, "tratado/antaq/carga_divergente")
                carregar_tabela(cfg, [u], f"antaq_carga_{ano}", esquema=cols, delimitador=";")
                continue
            colunas = colunas or cols
            uris.append(enviar_bucket(cfg, saida, "tratado/antaq/carga"))
            saida.unlink()
        except Exception as e:  # noqa: BLE001
            log.error("ANTAQ %d falhou: %s", ano, e)
            manifesto.falha("antaq", url, str(e))
    if uris:
        carregar_tabela(cfg, uris, "antaq_carga", esquema=colunas, delimitador=";")
