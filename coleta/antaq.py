"""Estatístico Aquaviário da ANTAQ: tabelas anuais (2010 em diante).

- Carga: tipo de navegação (longo curso, cabotagem, interior, apoio) e peso bruto.
- Atracacao: porto, terminal e data de cada atracação.
- TemposAtracacao: tempos de espera, operação e estadia de cada atracação,
  que medem os gargalos portuários (base de um futuro comparador de modais).

Os arquivos anuais são grandes; o script lê em fluxo, acrescenta a coluna `ano`
e normaliza o cabeçalho. Os endereços são lidos da página oficial de download,
para não depender de nomes fixos.
"""
from __future__ import annotations

import gzip
import io
import re
import zipfile
from urllib.parse import urljoin

import requests

from comum import (TMP, USER_AGENT, baixar, carregar_tabela, colunas_unicas,
                   enviar_bucket, log, nome_coluna)

LICENCA = "Dados abertos do governo federal (ANTAQ, Estatístico Aquaviário)"


def links_arquivos(html: str, base: str, tipo: str) -> dict[int, str]:
    """Extrai da página de download os links anuais de um tipo (ex.: Carga)."""
    links = {}
    for href in re.findall(r'href=["\']([^"\']+\.zip)["\']', html, flags=re.I):
        nome = href.rsplit("/", 1)[-1]
        m = re.fullmatch(rf"(\d{{4}}){re.escape(tipo)}\.zip", nome, flags=re.I)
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


def coletar_tipo(cfg: dict, manifesto, html: str, tipo: str) -> None:
    fonte = cfg["fontes"]["antaq"]
    pagina = fonte["pagina_download"]
    ini, fim = fonte["anos"]
    tabela = "antaq_" + nome_coluna(tipo)  # Carga -> antaq_carga
    links = links_arquivos(html, pagina, tipo)
    if not links:
        # Fallback: padrão de nome observado no portal (a confirmar).
        log.warning("nenhum link de %s na página; usando padrão de nome", tipo)
        links = {a: urljoin(pagina, f"../txt/{a}{tipo}.zip") for a in range(ini, fim + 1)}
    uris, colunas = [], None
    for ano in range(ini, fim + 1):
        url = links.get(ano)
        if not url:
            manifesto.falha("antaq", pagina, f"sem arquivo {tipo} para {ano}")
            continue
        try:
            z = baixar(url, TMP / "antaq" / f"{ano}{tipo}.zip")
            manifesto.registrar("antaq", url, z, LICENCA, obs=tipo)
            saida = TMP / "antaq" / f"{tabela}_{ano}.csv.gz"
            cols = reescrever(z, ano, saida)
            z.unlink()  # libera disco no runner
            if colunas and cols != colunas:
                log.warning("%s: cabeçalho de %d difere do primeiro ano; carregado à parte", tipo, ano)
                u = enviar_bucket(cfg, saida, f"tratado/antaq/{tabela}_divergente")
                carregar_tabela(cfg, [u], f"{tabela}_{ano}", esquema=cols, delimitador=";")
                continue
            colunas = colunas or cols
            uris.append(enviar_bucket(cfg, saida, f"tratado/antaq/{tabela}"))
            saida.unlink()
        except Exception as e:  # noqa: BLE001
            log.error("ANTAQ %s %d falhou: %s", tipo, ano, e)
            manifesto.falha("antaq", url, str(e))
    if uris:
        carregar_tabela(cfg, uris, tabela, esquema=colunas, delimitador=";")


def coletar(cfg: dict, manifesto) -> None:
    pagina = cfg["fontes"]["antaq"]["pagina_download"]
    html = requests.get(pagina, timeout=60, headers={"User-Agent": USER_AGENT}).text
    for tipo in cfg["fontes"]["antaq"].get("tabelas", ["Carga"]):
        log.info("--- ANTAQ: %s ---", tipo)
        coletar_tipo(cfg, manifesto, html, tipo)
