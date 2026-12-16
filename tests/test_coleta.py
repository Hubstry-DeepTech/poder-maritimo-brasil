"""Testes offline: rodam sem rede e sem nuvem, antes de cada coleta."""
import gzip
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "coleta"))

import antaq  # noqa: E402
import comum  # noqa: E402
import unctad  # noqa: E402
import wdi  # noqa: E402


def test_nome_coluna():
    assert comum.nome_coluna("Tipo Navegação") == "tipo_navegacao"
    assert comum.nome_coluna("VLPesoCargaBruta") == "vlpesocargabruta"
    assert comum.nome_coluna("2023 (DWT)") == "c_2023_dwt"
    assert comum.colunas_unicas(["Ano", "ano", "ANO"]) == ["ano", "ano_1", "ano_2"]


def test_registros_wdi():
    pagina = [{"page": 1}, [
        {"countryiso3code": "BRA", "country": {"id": "BR", "value": "Brazil"},
         "date": "2020", "value": 12.5},
        {"countryiso3code": "BRA", "country": {"id": "BR", "value": "Brazil"},
         "date": "2019", "value": None},
    ]]
    linhas = list(wdi.registros_wdi(pagina, "X.Y", "teste"))
    assert linhas == [{"pais_iso3": "BRA", "pais": "Brazil", "indicador": "X.Y",
                       "nome_indicador": "teste", "ano": 2020, "valor": 12.5}]
    assert list(wdi.registros_wdi([{"message": "erro"}], "X", "x")) == []


def test_links_arquivos():
    html = '<a href="../txt/2023Carga.zip">c</a><a href="../txt/2023Atracacao.zip">a</a>' \
           '<a href="../txt/2023TemposAtracacao.zip">t</a>' \
           "<a href='https://x.gov.br/ea/txt/2010Carga.zip'>c</a>"
    base = "https://web3.antaq.gov.br/ea/sense/download.html"
    assert antaq.links_arquivos(html, base, "Carga") == {
        2023: "https://web3.antaq.gov.br/ea/txt/2023Carga.zip",
        2010: "https://x.gov.br/ea/txt/2010Carga.zip"}
    # "Atracacao" não pode capturar "TemposAtracacao", e vice-versa
    assert antaq.links_arquivos(html, base, "Atracacao") == {
        2023: "https://web3.antaq.gov.br/ea/txt/2023Atracacao.zip"}
    assert antaq.links_arquivos(html, base, "TemposAtracacao") == {
        2023: "https://web3.antaq.gov.br/ea/txt/2023TemposAtracacao.zip"}
    assert "antaq_" + comum.nome_coluna("Carga") == "antaq_carga"


def test_reescrever_antaq(tmp_path):
    z = tmp_path / "2023Carga.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("2023Carga.txt", "﻿IDCarga;Tipo Navegação;VLPesoCargaBruta\r\n1;Cabotagem;10,5\r\n\r\n")
    saida = tmp_path / "out.csv.gz"
    cols = antaq.reescrever(z, 2023, saida)
    assert cols == ["idcarga", "tipo_navegacao", "vlpesocargabruta", "ano"]
    linhas = gzip.open(saida, "rt", encoding="utf-8").read().splitlines()
    assert linhas == ["idcarga;tipo_navegacao;vlpesocargabruta;ano", "1;Cabotagem;10,5;2023"]


def test_normalizar_csv(tmp_path):
    origem = tmp_path / "a.csv"
    origem.write_text('﻿Economy,"Ship type",Year\nBrazil,"Oil, tankers",2020\n', encoding="utf-8")
    saida = tmp_path / "a.csv.gz"
    assert unctad.normalizar_csv(origem, saida) == ["economy", "ship_type", "year"]
    assert '"Oil, tankers"' in gzip.open(saida, "rt", encoding="utf-8").read()


def test_manifesto(tmp_path, monkeypatch):
    monkeypatch.setattr(comum, "TMP", tmp_path)
    arq = tmp_path / "x.bin"
    arq.write_bytes(b"abc")
    m = comum.Manifesto()
    m.registrar("teste", "https://exemplo", arq, "CC0")
    m.falha("teste", "https://exemplo/2", "404")
    linhas = [json.loads(x) for x in m.salvar().read_text().splitlines()]
    assert linhas[0]["sha256"] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert linhas[0]["bytes"] == "3"
    assert linhas[1]["sha256"] is None and linhas[1]["obs"].startswith("FALHA")
    assert set(linhas[0]) == set(comum.Manifesto.CAMPOS)


def test_sql_placeholders():
    raiz = Path(__file__).resolve().parent.parent / "sql"
    for arq in raiz.glob("*.sql"):
        texto = arq.read_text(encoding="utf-8")
        assert "${projeto}.${dataset}" in texto, arq.name
