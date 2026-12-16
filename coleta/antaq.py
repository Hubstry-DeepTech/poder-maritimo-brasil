"""Estatístico Aquaviário da ANTAQ: tabelas anuais (2010 em diante).

- Carga: tipo de navegação, sentido (embarque/desembarque) e peso bruto.
- Atracacao: porto, terminal e data de cada atracação.
- TemposAtracacao: tempos de espera, operação e estadia de cada atracação.

Cada ano vira uma tabela própria (antaq_<tipo>_<ano>), protegida contra
substituição por carga menor. A view antaq_<tipo> junta os anos por curinga,
de modo que um ano que falha não apaga os outros e cabeçalhos diferentes
entre anos não excluem ninguém (colunas ausentes ficam NULL).
O ZIP original vai para o bucket antes de qualquer processamento.
"""
from __future__ import annotations

import csv
import gzip
import io
import re
import zipfile
from pathlib import Path
from urllib.parse import urljoin

import requests

from comum import (FALHA, PARCIAL, TMP, USER_AGENT, Resultado, baixar, carregar_protegido,
                   colunas_unicas, detectar_codificacao, enviar_bucket, estado_por_contagem,
                   limpar, log, modo_local, nome_coluna)

LICENCA = "Dados abertos do governo federal (ANTAQ, Estatístico Aquaviário); termos a confirmar"


def links_arquivos(html: str, base: str, tipo: str) -> dict[int, str]:
    """Extrai da página de download os links anuais de um tipo (ex.: Carga)."""
    links = {}
    for href in re.findall(r'href=["\']([^"\']+\.zip)["\']', html, flags=re.I):
        nome = href.rsplit("/", 1)[-1]
        m = re.fullmatch(rf"(\d{{4}}){re.escape(tipo)}\.zip", nome, flags=re.I)
        if m:
            links[int(m.group(1))] = urljoin(base, href)
    return links


def reescrever(arq_zip: Path, ano: int, destino: Path) -> tuple[list[str], int, str]:
    """Lê o .txt (separador ;) dentro do zip com o módulo csv e grava CSV gz (;) com a coluna ano.

    Devolve (colunas, linhas, codificação). Campos entre aspas com ; ou quebra de linha
    são preservados pelo csv.reader/csv.writer.
    """
    with zipfile.ZipFile(arq_zip) as z:
        membro = next(n for n in z.namelist() if n.lower().endswith(".txt"))
        tmp_txt = destino.with_suffix(".txt")
        with z.open(membro) as bruto, open(tmp_txt, "wb") as f:
            for bloco in iter(lambda: bruto.read(1 << 20), b""):
                f.write(bloco)
    cod = detectar_codificacao(tmp_txt)
    n = 0
    with open(tmp_txt, encoding=cod, newline="") as f_in, \
            gzip.open(destino, "wt", encoding="utf-8", newline="") as out:
        leitor = csv.reader(f_in, delimiter=";")
        colunas = colunas_unicas(next(leitor)) + ["ano"]
        escritor = csv.writer(out, delimiter=";")
        escritor.writerow(colunas)
        for linha in leitor:
            if not linha or all(not c.strip() for c in linha):
                continue
            escritor.writerow(linha + [str(ano)])
            n += 1
    tmp_txt.unlink(missing_ok=True)
    return colunas, n, cod


def view_curinga(cfg: dict, tabela: str) -> str:
    from seguro import ident, projeto
    p, d, t = projeto(cfg["gcp"]["projeto"]), ident(cfg["gcp"]["dataset"]), ident(tabela)
    return (f"CREATE OR REPLACE VIEW `{p}.{d}.{t}` AS "  # nosec B608
            f"SELECT * FROM `{p}.{d}.{t}_*` WHERE REGEXP_CONTAINS(_TABLE_SUFFIX, r'^[0-9]{{4}}$')")


def coletar_tipo(cfg: dict, manifesto, html: str, tipo: str) -> tuple[int, int]:
    """Coleta um tipo; devolve (anos_ok, anos_esperados)."""
    fonte = cfg["fontes"]["antaq"]
    pagina = fonte["pagina_download"]
    ini, fim = fonte["anos"]
    tabela = "antaq_" + nome_coluna(tipo)  # Carga -> antaq_carga
    links = links_arquivos(html, pagina, tipo)
    ok = 0
    for ano in range(ini, fim + 1):
        url = links.get(ano)
        if not url:
            manifesto.falha("antaq", pagina, f"sem arquivo {tipo} para {ano} na página de download")
            continue
        try:
            z = baixar(url, TMP / "antaq" / f"{ano}{tipo}.zip")
            uri_bruto = enviar_bucket(cfg, z, f"bruto/antaq/{tipo}")
            saida = TMP / "antaq" / f"{tabela}_{ano}.csv.gz"
            cols, n, cod = reescrever(z, ano, saida)
            manifesto.registrar("antaq", url, z, LICENCA, obs=tipo, uri_bruto=uri_bruto,
                                tabela=f"{tabela}_{ano}", linhas=n, cobertura_ini=ano,
                                cobertura_fim=ano, codificacao=cod)
            limpar(z)
            uri = enviar_bucket(cfg, saida, f"tratado/antaq/{tipo}")
            promovida, motivo, _ = carregar_protegido(cfg, [uri], f"{tabela}_{ano}", esquema=cols,
                                                      delimitador=";", coluna_ano="ano",
            manifesto=manifesto, fonte="antaq")
            limpar(saida)
            if promovida:
                ok += 1
            else:
                manifesto.evento("antaq", PARCIAL, f"{tabela}_{ano} mantida: {motivo}")
        except Exception as e:  # noqa: BLE001
            log.error("ANTAQ %s %d falhou: %s", tipo, ano, e)
            manifesto.falha("antaq", url, str(e))
    if ok and not modo_local():
        from comum import _bq
        from seguro import consultar
        consultar(_bq(cfg), view_curinga(cfg, tabela)).result()
    return ok, fim - ini + 1


def coletar(cfg: dict, manifesto) -> Resultado:
    res = Resultado("antaq")
    pagina = cfg["fontes"]["antaq"]["pagina_download"]
    try:
        html = requests.get(pagina, timeout=60, headers={"User-Agent": USER_AGENT}).text
    except Exception as e:  # noqa: BLE001
        manifesto.falha("antaq", pagina, f"página de download inacessível: {e}")
        res.estado = FALHA
        res.detalhes.append(f"página de download inacessível: {e}")
        return res
    total_ok = total = 0
    for tipo in cfg["fontes"]["antaq"].get("tabelas", ["Carga"]):
        log.info("--- ANTAQ: %s ---", tipo)
        ok, esperados = coletar_tipo(cfg, manifesto, html, tipo)
        total_ok += ok
        total += esperados
        res.detalhes.append(f"{tipo}: {ok}/{esperados} anos")
    res.estado = estado_por_contagem(total_ok, total)
    return res
