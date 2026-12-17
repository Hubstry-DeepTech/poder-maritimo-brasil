"""Testes de regressão offline (sem rede e sem nuvem).

Cada teste cita o achado da auditoria que cobre (ver docs/rastreabilidade.md).
"""
import gzip
import json
import re
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "coleta"))

import antaq  # noqa: E402
import comum  # noqa: E402
import crisher_souva  # noqa: E402
import executar  # noqa: E402
import unctad  # noqa: E402
import wdi  # noqa: E402
from comum import FALHA, IGNORADA, PARCIAL, SUCESSO, Cobertura, Resultado  # noqa: E402

CFG = yaml.safe_load(open(RAIZ / "config.yaml", encoding="utf-8"))
SQL = {p.name: p.read_text(encoding="utf-8") for p in (RAIZ / "sql").glob("*.sql")}


# ------------------------------------------------ ENG-01: falso sucesso

def test_eng01_falha_de_uma_fonte_faz_a_execucao_falhar():
    rs = [Resultado("wdi", SUCESSO), Resultado("antaq", FALHA)]
    assert executar.codigo_saida(rs, [], falhar_em_parcial=False) == 1


def test_eng01_parcial_avisa_e_so_falha_se_configurado():
    rs = [Resultado("wdi", SUCESSO), Resultado("unctad", PARCIAL)]
    assert executar.codigo_saida(rs, [], falhar_em_parcial=False) == 0
    assert executar.codigo_saida(rs, [], falhar_em_parcial=True) == 1


def test_eng01_fonte_ignorada_nao_derruba_execucao():
    rs = [Resultado("wdi", SUCESSO), Resultado("antaq", IGNORADA, ["bloqueada"])]
    assert executar.codigo_saida(rs, [], falhar_em_parcial=True) == 0


def test_eng01_estado_por_contagem():
    assert comum.estado_por_contagem(11, 11) == SUCESSO
    assert comum.estado_por_contagem(5, 11) == PARCIAL
    assert comum.estado_por_contagem(0, 11) == FALHA
    assert comum.estado_por_contagem(0, 0) == FALHA


def test_eng01_rebaixar_nunca_melhora_o_estado():
    r = Resultado("x", FALHA)
    r.rebaixar(SUCESSO, "tentativa de promover")
    assert r.estado == FALHA


# ------------------------------------------------ ENG-02: views que falham

class _BQFalso:
    """Cliente BigQuery falso: falha nas consultas que contêm `quebra`; COUNT devolve n."""
    def __init__(self, n=5, quebra="v_quebrada"):
        self.n, self.quebra, self.consultas = n, quebra, []

    def query(self, sql, job_config=None):
        self.consultas.append(sql)
        if self.quebra and self.quebra in sql and "CREATE" in sql:
            raise RuntimeError("erro de SQL simulado")
        bq = self

        class _Job:
            def result(self_inner):
                return [{"n": bq.n, 0: 0}]
        return _Job()


@pytest.fixture
def sql_temporario(tmp_path, monkeypatch):
    (tmp_path / "sql").mkdir()
    monkeypatch.setattr(executar, "RAIZ", tmp_path)
    monkeypatch.setattr(comum, "modo_local", lambda: False)
    monkeypatch.setattr(executar, "modo_local", lambda: False)
    return tmp_path / "sql"


def test_eng02_view_obrigatoria_que_falha_bloqueia(sql_temporario, monkeypatch):
    (sql_temporario / "01_ok.sql").write_text(
        "-- requer: wdi\nCREATE OR REPLACE VIEW `${projeto}.${dataset}.v_ok` AS SELECT 1", encoding="utf-8")
    (sql_temporario / "02_ruim.sql").write_text(
        "-- requer: wdi\nCREATE OR REPLACE VIEW `${projeto}.${dataset}.v_quebrada` AS SELECT x", encoding="utf-8")
    monkeypatch.setattr(comum, "_bq", lambda cfg: _BQFalso())
    problemas = executar.aplicar_views(CFG, comum.Manifesto())
    assert problemas == ["view 02_ruim.sql falhou"]


def test_eng02_view_vazia_bloqueia(sql_temporario, monkeypatch):
    (sql_temporario / "01_vazia.sql").write_text(
        "-- requer: wdi\nCREATE OR REPLACE VIEW `${projeto}.${dataset}.v_vazia` AS SELECT 1", encoding="utf-8")
    monkeypatch.setattr(comum, "_bq", lambda cfg: _BQFalso(n=0))
    assert executar.aplicar_views(CFG, comum.Manifesto()) == ["view 01_vazia.sql vazia"]


def test_eng02_view_de_fonte_inativa_e_ignorada(sql_temporario, monkeypatch):
    (sql_temporario / "03_antaq.sql").write_text(
        "-- requer: antaq\nCREATE OR REPLACE VIEW `${projeto}.${dataset}.v_quebrada` AS SELECT x", encoding="utf-8")
    bq = _BQFalso()
    monkeypatch.setattr(comum, "_bq", lambda cfg: bq)
    m = comum.Manifesto()
    assert executar.aplicar_views(CFG, m) == []
    assert bq.consultas == []
    assert m.itens[-1]["estado"] == IGNORADA


def test_eng02_cabecalho_das_views():
    assert executar.ler_cabecalho_view("-- requer: wdi, unctad\n-- obrigatoria: nao\n") == (["wdi", "unctad"], False)
    assert executar.ler_cabecalho_view("-- requer:\nSELECT 1") == ([], True)


# ------------------------------------------------ ENG-03: proteção contra cargas incompletas

def test_eng03_tabela_nova_e_promovida():
    assert comum.decidir_promocao(Cobertura(10, {2020}), None)[0] is True


def test_eng03_carga_que_perde_anos_nao_substitui():
    ok, motivo = comum.decidir_promocao(Cobertura(500, {2020, 2021}), Cobertura(800, set(range(2010, 2022))))
    assert ok is False and "anos perdidos" in motivo


def test_eng03_carga_menor_nao_substitui():
    ok, _ = comum.decidir_promocao(Cobertura(50, {2020}), Cobertura(100, {2020}))
    assert ok is False


def test_eng03_carga_vazia_nao_substitui():
    assert comum.decidir_promocao(Cobertura(0, set()), None)[0] is False


def test_eng03_carga_igual_ou_maior_substitui():
    assert comum.decidir_promocao(Cobertura(120, {2020, 2021}), Cobertura(100, {2020}))[0] is True


# ------------------------------------------------ ENG-04: caminhos imutáveis por execução

def test_eng04_caminho_no_bucket_inclui_run_id():
    assert comum.caminho_bucket("bruto/wdi", "x.json") == f"bruto/wdi/{comum.RUN_ID}/x.json"


def test_eng04_envio_proibe_sobrescrita():
    fonte = (RAIZ / "coleta" / "comum.py").read_text(encoding="utf-8")
    assert "if_generation_match=0" in fonte


# ------------------------------------------------ ENG-05: preservação dos brutos

def test_eng05_wdi_envia_json_original_ao_bucket(tmp_path, monkeypatch):
    enviados = []
    resposta = [{"page": 1, "pages": 1}, [
        {"countryiso3code": "BRA", "country": {"id": "BR", "value": "Brazil"}, "date": "2020", "value": 1.0}]]

    def baixar_falso(url, destino, **kw):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(resposta))
        return destino

    monkeypatch.setattr(wdi, "TMP", tmp_path)
    monkeypatch.setattr(wdi, "baixar", baixar_falso)
    monkeypatch.setattr(wdi, "enviar_bucket", lambda cfg, a, p: enviados.append(p) or f"gs://b/{p}/{a.name}")
    monkeypatch.setattr(wdi, "carregar_protegido", lambda *a, **k: (True, "ok", None))
    cfg = {**CFG, "fontes": {**CFG["fontes"], "wdi": {"indicadores": {"X.Y": "teste"}}}}
    r = wdi.coletar(cfg, comum.Manifesto())
    assert r.estado == SUCESSO
    assert enviados[0] == "bruto/wdi" and "tratado/wdi" in enviados


# ------------------------------------------------ ENG-06 e Gemini: ANTAQ por ano, CSV correto

def _zip_antaq(caminho: Path, conteudo: bytes):
    with zipfile.ZipFile(caminho, "w") as f:
        f.writestr("2023Carga.txt", conteudo)


def test_eng06_view_curinga_junta_os_anos():
    sql = antaq.view_curinga(CFG, "antaq_carga")
    assert "antaq_carga_*" in sql and "_TABLE_SUFFIX" in sql


def test_gemini_csv_com_ponto_e_virgula_entre_aspas(tmp_path):
    z = tmp_path / "2023Carga.zip"
    _zip_antaq(z, 'IDCarga;Tipo Navegação;Obs\r\n1;Cabotagem;"texto; com separador"\r\n'.encode("utf-8"))
    cols, n, _ = antaq.reescrever(z, 2023, tmp_path / "o.csv.gz")
    assert cols == ["idcarga", "tipo_navegacao", "obs", "ano"] and n == 1
    linhas = gzip.open(tmp_path / "o.csv.gz", "rt", encoding="utf-8").read().splitlines()
    assert linhas[1] == '1;Cabotagem;"texto; com separador";2023'


def test_eng08_antaq_em_cp1252_nao_perde_acentos(tmp_path):
    z = tmp_path / "2023Carga.zip"
    _zip_antaq(z, "IDCarga;Navegação\r\n1;Cabotagem Ção\r\n".encode("cp1252"))
    cols, _, cod = antaq.reescrever(z, 2023, tmp_path / "o.csv.gz")
    assert cod == "cp1252" and cols[1] == "navegacao"
    assert "Ção" in gzip.open(tmp_path / "o.csv.gz", "rt", encoding="utf-8").read()


def test_gemini_modo_local_preserva_arquivos(tmp_path, monkeypatch):
    arq = tmp_path / "x.csv.gz"
    arq.write_text("a")
    monkeypatch.setenv("MODO_LOCAL", "1")
    comum.limpar(arq)
    assert arq.exists()
    monkeypatch.delenv("MODO_LOCAL")
    comum.limpar(arq)
    assert not arq.exists()


def test_antaq_links_por_tipo():
    html = ('<a href="../txt/2023Carga.zip">c</a><a href="../txt/2023Atracacao.zip">a</a>'
            '<a href="../txt/2023TemposAtracacao.zip">t</a>')
    base = "https://web3.antaq.gov.br/ea/sense/download.html"
    assert antaq.links_arquivos(html, base, "Atracacao") == {2023: "https://web3.antaq.gov.br/ea/txt/2023Atracacao.zip"}
    assert antaq.links_arquivos(html, base, "TemposAtracacao") == {
        2023: "https://web3.antaq.gov.br/ea/txt/2023TemposAtracacao.zip"}


def test_antaq_pagina_inacessivel_vira_falha_registrada(monkeypatch):
    def erro(*a, **k):
        raise ConnectionError("NameResolutionError")
    monkeypatch.setattr(antaq.requests, "get", erro)
    m = comum.Manifesto()
    r = antaq.coletar(CFG, m)
    assert r.estado == FALHA and m.itens[0]["estado"] == FALHA


# ------------------------------------------------ ENG-07: manifesto rastreável

def test_eng07_manifesto_tem_campos_de_proveniencia(tmp_path):
    arq = tmp_path / "x.bin"
    arq.write_bytes(b"abc")
    m = comum.Manifesto()
    m.registrar("t", "https://exemplo", arq, "CC0", uri_bruto="gs://b/x", linhas=3,
                cobertura_ini=2000, cobertura_fim=2001, codificacao="utf-8")
    m.falha("t", "https://exemplo/2", "404")
    linhas = [json.loads(x) for x in m.salvar(tmp_path / "m.jsonl").read_text().splitlines()]
    for campo in ["run_id", "git_commit", "estado", "uri_bruto", "linhas", "cobertura_ini", "cobertura_fim"]:
        assert campo in linhas[0]
    assert linhas[0]["sha256"] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert linhas[1]["estado"] == FALHA and linhas[1]["sha256"] is None


# ------------------------------------------------ ENG-08 e ENG-09

def test_eng08_detecta_codificacao(tmp_path):
    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    a.write_text("navegação", encoding="utf-8")
    b.write_bytes("navegação".encode("cp1252"))
    assert comum.detectar_codificacao(a) == "utf-8-sig"
    assert comum.detectar_codificacao(b) == "cp1252"


def test_eng09_nomes_de_coluna_sem_colisao():
    nomes = comum.colunas_unicas(["Porto", "Porto", "Porto_1", "Tipo Navegação"])
    assert len(set(nomes)) == len(nomes)
    assert nomes[0] == "porto" and nomes[3] == "tipo_navegacao"


# ------------------------------------------------ Crisher & Souva (.dta)

def test_crisher_dta_convertido_com_ausente_como_vazio(tmp_path):
    pd = pytest.importorskip("pandas")
    origem = tmp_path / "naval.dta"
    pd.DataFrame({"ccode": [140, 2], "year": [1900, 1900], "tonnage": [1000.5, float("nan")]}).to_stata(
        origem, write_index=False)
    cols, n, cod = crisher_souva.converter(origem, tmp_path / "naval.csv.gz")
    assert cols == ["ccode", "year", "tonnage"] and n == 2 and cod == "stata"
    linhas = gzip.open(tmp_path / "naval.csv.gz", "rt", encoding="utf-8").read().splitlines()
    assert linhas[2].split(",")[2] == ""  # ausente vira vazio (NULL), não zero


# ------------------------------------------------ WDI

def test_wdi_resposta_paginada_e_rejeitada():
    with pytest.raises(ValueError, match="paginada"):
        wdi.validar_pagina([{"page": 1, "pages": 2}, []])


def test_wdi_resposta_de_erro_e_rejeitada():
    with pytest.raises(ValueError):
        wdi.validar_pagina([{"message": "erro"}])


def test_wdi_valores_ausentes_nao_viram_zero():
    pagina = [{"pages": 1}, [
        {"countryiso3code": "BRA", "country": {"id": "BR", "value": "Brazil"}, "date": "2020", "value": None}]]
    assert list(wdi.registros_wdi(pagina, "X", "x")) == []


def test_unctad_normalizar_csv(tmp_path):
    origem = tmp_path / "a.csv"
    origem.write_text('﻿Economy,"Ship type",Year\nBrazil,"Oil, tankers",2020\n', encoding="utf-8")
    cols, n, cod = unctad.normalizar_csv(origem, tmp_path / "a.csv.gz")
    assert cols == ["economy", "ship_type", "year"] and n == 1 and cod == "utf-8-sig"


# ------------------------------------------------ SQL e configuração

def test_sql_usa_placeholders_e_declara_dependencias():
    for nome, texto in SQL.items():
        assert "${projeto}.${dataset}" in texto, nome
        assert re.search(r"^--\s*requer:", texto, flags=re.M), nome


def test_sci02_gasto_militar_nao_e_fracao_naval():
    assert "fração naval" not in SQL["02_elementos_mahan.sql"]


def test_sci01_elementos_de_mahan_so_os_seis_classicos():
    validos = {"I. Posição geográfica", "II. Conformação física", "III. Extensão do território",
               "IV. Número da população", "V. Caráter do povo", "VI. Caráter do governo"}
    usados = set(re.findall(r"'((?:I|II|III|IV|V|VI)\. [^']+)'", SQL["02_elementos_mahan.sql"]))
    assert usados and usados <= validos
    cobertos = set(re.findall(r"'((?:I|II|III|IV|V|VI)\. [^']+)'", SQL["02b_mahan_cobertura.sql"]))
    assert cobertos == validos


def test_todos_os_indicadores_do_config_estao_classificados():
    nomes = set(CFG["fontes"]["wdi"]["indicadores"].values())
    for n in nomes:
        assert f"'{n}'" in SQL["02_elementos_mahan.sql"], n


def test_cabotagem_sem_dupla_contagem_na_medida_de_transporte():
    s = SQL["03_brasil_navegacao.sql"]
    assert "'transporte'" in s and "EMBARC" in s and "LONGO CURSO" in s


def test_unctad_total_identificado_e_ausencia_nula():
    s = SQL["05_frota_bandeira.sql"]
    assert "shiptype = '0' AS total_frota" in s and "NULLIF(TRIM(" in s


def test_antaq_bloqueio_registrado_no_config():
    a = CFG["fontes"]["antaq"]
    assert a["ativo"] is False and "DNS" in a["bloqueio"]


# ------------------------------------------------ Validação das views em tabelas temporárias

def test_validar_sql_encadeia_views_em_tabelas_temporarias():
    import validar_sql
    script, definidas, ignoradas = validar_sql.montar_script(CFG)
    assert "CREATE OR REPLACE VIEW" not in script and "CREATE TEMP TABLE dim_paises" in script
    assert definidas.index("dim_paises") < definidas.index("v_frota_bandeira") < definidas.index("v_bandeira_vs_propriedade")
    assert "`innate-gizmo-464917-m6.poder_maritimo.v_frota_bandeira`" not in script
    assert "03_brasil_navegacao.sql" in ignoradas  # ANTAQ inativa


def test_r01_r08_resumo_distingue_escopos_em_coleta_seletiva():
    rs = [Resultado("wdi", SUCESSO)]
    esc = executar.escopo(CFG, ["wdi"], rs)
    md = executar.resumo_md(rs, [], 0, esc)
    assert "| escopo original | wdi, unctad, antaq, crisher_souva | 4 de 4 |" in md
    assert "| selecionadas nesta execução | wdi | 1 de 4 |" in md
    assert "Escopo original incompleto: 1 de 4" in md
    assert "antaq" not in esc["ativas no config"]


# ------------------------------------------------ R02 e R06: promoção pelas chaves analíticas

def test_r02_combinacao_de_chave_perdida_bloqueia_mesmo_com_poucas_linhas():
    # perder um país inteiro (menos de 5% das linhas) passava na regra antiga
    ok, motivo = comum.decidir_promocao(Cobertura(980, {2020}), Cobertura(1000, {2020}), chaves_perdidas=20)
    assert ok is False and "combinações de chave" in motivo


def test_r02_excecao_justificada_permite_e_fica_registrada():
    ok, motivo = comum.decidir_promocao(Cobertura(980, {2020}), Cobertura(1000, {2020}), chaves_perdidas=20,
                                        excecao="revisão da fonte em 2027-01, nota oficial X")
    assert ok is True and motivo.startswith("EXCEÇÃO JUSTIFICADA")


def test_r06_duplicatas_impedem_promocao_mesmo_sem_tabela_atual():
    ok, motivo = comum.decidir_promocao(Cobertura(10, {2020}), None, duplicatas=3)
    assert ok is False and "duplicatas" in motivo


class _BQPromocao:
    """BigQuery falso para carregar_protegido: registra a ordem das operações."""
    def __init__(self, duplicatas=0, perdidas=0, existe=True):
        self.ops, self.dup, self.perd, self.existe = [], duplicatas, perdidas, existe

    def load_table_from_uri(self, uris, destino, job_config=None):
        self.ops.append(("load", destino))
        return type("J", (), {"result": lambda s: None})()

    def get_table(self, nome):
        from google.api_core.exceptions import NotFound
        if "_staging_" not in nome and not self.existe:
            raise NotFound("x")
        return type("T", (), {"num_rows": 100, "schema": []})()

    def query(self, sql, job_config=None):
        self.ops.append(("query", "EXCEPT" if "EXCEPT" in sql else "dup"))
        n = self.perd if "EXCEPT" in sql else self.dup
        return type("J", (), {"result": lambda s: [{"n": n}]})()

    def copy_table(self, origem, destino, job_config=None):
        self.ops.append(("copy", destino))
        return type("J", (), {"result": lambda s: None})()

    def delete_table(self, nome, not_found_ok=False):
        self.ops.append(("delete", nome))


def _carregar(monkeypatch, bq):
    monkeypatch.setattr(comum, "modo_local", lambda: False)
    monkeypatch.setattr(comum, "_bq", lambda cfg: bq)
    return comum.carregar_protegido(CFG, ["gs://b/x"], "wdi", formato="NEWLINE_DELIMITED_JSON", coluna_ano="ano")


def test_r06_controle_de_duplicatas_roda_antes_da_promocao(monkeypatch):
    bq = _BQPromocao(duplicatas=5)
    promovida, motivo, _ = _carregar(monkeypatch, bq)
    assert promovida is False and "duplicatas" in motivo
    assert not any(op == "copy" for op, _ in bq.ops)
    assert bq.ops[-1][0] == "delete"  # provisória sempre apagada


def test_r02_chaves_perdidas_no_bigquery_impedem_promocao(monkeypatch):
    bq = _BQPromocao(perdidas=7)
    promovida, motivo, _ = _carregar(monkeypatch, bq)
    assert promovida is False and "7 combinações" in motivo


def test_r02_carga_integra_e_promovida_apos_os_controles(monkeypatch):
    bq = _BQPromocao()
    promovida, _, _ = _carregar(monkeypatch, bq)
    tipos = [op for op, _ in bq.ops]
    assert promovida is True and tipos.index("query") < tipos.index("copy")


def test_r02_chaves_configuradas_para_as_tabelas_principais():
    ch = CFG["promocao"]["chaves"]
    assert ch["wdi"] == ["pais_iso3", "indicador", "ano"]
    assert "year" in ch["unctad_merchantfleet"] and "year" in ch["unctad_fleetbeneficialowners"]


# ------------------------------------------------ R04, R05, R07, R09

def test_r04_sanitiza_credenciais_em_urls_e_mensagens():
    t = comum.sanitizar("erro em https://user:senha@host/x?a=1&token=abc123&key=zzz Bearer eyJhbGci.x")
    assert "senha" not in t and "abc123" not in t and "zzz" not in t and "eyJhbGci" not in t
    assert "a=1" in t


def test_r04_manifesto_publicado_sai_sanitizado(tmp_path):
    m = comum.Manifesto()
    m.falha("t", "https://api.exemplo/x?api_key=SEGREDO", "falhou com token=SEGREDO2")
    texto = m.salvar(tmp_path / "m.jsonl").read_text()
    assert "SEGREDO" not in texto


def test_r05_run_id_distingue_reexecucoes_e_sha_completo():
    import subprocess
    env = {**__import__("os").environ, "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2", "GITHUB_SHA": "a" * 40}
    out = subprocess.run([sys.executable, "-c", "import comum;print(comum.RUN_ID, comum.GIT_SHA)"],
                         cwd=RAIZ / "coleta", env=env, capture_output=True, text=True, check=True).stdout.split()
    assert out == ["123-2", "a" * 40]


def test_r07_tabela_provisoria_isolada_por_execucao():
    nome = comum.nome_provisoria("wdi")
    assert nome.startswith("_staging_wdi_") and re.sub(r"[^0-9A-Za-z_]", "_", comum.RUN_ID) in nome


def test_r09_coleta_qualificada_falha_em_parcial():
    assert CFG["falhar_em_parcial"] is True


# ------------------------------------------------ PMB-M10-CLOSURE-01

def test_c01_view_naval_rejeita_fracionarios_e_usa_tabela_principal():
    s = SQL["07_poder_naval.sql"]
    assert "naval_poweratsea_v2_data_1865_2025" in s and "surmodel" not in s.split("CREATE", 1)[1]
    assert "cow_f = TRUNC(cow_f)" in s and "ano_f = TRUNC(ano_f)" in s
    assert "d.cow = b.cow AND d.nacional" in s
    assert re.search(r"^--\s*requer:\s*crisher_souva", s, flags=re.M)


def test_c01_view_naval_entra_na_validacao_encadeada():
    import validar_sql
    _, definidas, _ = validar_sql.montar_script(CFG)
    assert definidas.index("dim_paises") < definidas.index("v_poder_naval")


def test_c02_chave_da_base_naval_e_controles():
    assert CFG["promocao"]["chaves"]["naval_poweratsea_v2_data_1865_2025"] == ["cowcode", "year"]
    nomes = [c[0] for c in executar.CONTROLES]
    assert any("v_poder_naval" in n for n in nomes) and any("fracionários" in n for n in nomes)


def test_c03_decisao_de_promocao_vai_ao_manifesto(monkeypatch):
    bq = _BQPromocao(perdidas=2)
    monkeypatch.setattr(comum, "modo_local", lambda: False)
    monkeypatch.setattr(comum, "_bq", lambda cfg: bq)
    m = comum.Manifesto()
    comum.carregar_protegido(CFG, ["gs://b/x"], "wdi", formato="NEWLINE_DELIMITED_JSON",
                             coluna_ano="ano", manifesto=m, fonte="wdi")
    ev = m.itens[-1]
    assert ev["estado"] == "REJEITADA" and ev["tabela"] == "wdi"
    assert "duplicatas=0" in ev["obs"] and "chaves_perdidas=2" in ev["obs"] and "pais_iso3,indicador,ano" in ev["obs"]


def test_c03_todas_as_fontes_passam_o_manifesto_na_promocao():
    for f in ["wdi", "unctad", "antaq", "crisher_souva"]:
        texto = (RAIZ / "coleta" / f"{f}.py").read_text(encoding="utf-8")
        assert f'manifesto=manifesto, fonte="{f}"' in texto, f


def test_c04_diagnostico_e_etapa_final_da_coleta_sem_mascarar_saida():
    wf = yaml.safe_load(open(RAIZ / ".github/workflows/coleta.yml", encoding="utf-8"))
    passos = wf["jobs"]["coleta"]["steps"]
    i_col = next(i for i, p in enumerate(passos) if p.get("id") == "coleta")
    diag = next(p for p in passos if "diagnostico.py" in str(p.get("run", "")))
    assert passos.index(diag) > i_col
    assert diag.get("if") == "always()" and diag.get("continue-on-error") is True
    assert "continue-on-error" not in passos[i_col]


def test_c05_diagnostico_usa_o_campo_estado():
    texto = (RAIZ / "diagnostico" / "diagnostico.py").read_text(encoding="utf-8")
    assert "COALESCE(estado" in texto and "'PARCIAL', 'REJEITADA'" in texto
    assert "WHERE sha256 IS NULL AND execucao" not in texto  # critério antigo, que contava sucessos como falhas


def test_c05_contagem_do_manifesto_m10():
    linhas = (RAIZ / "manifestos" / "49838291190-1.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(linhas) == 31
    assert "31 registros" in (RAIZ / "docs" / "relatorio-m10.md").read_text(encoding="utf-8")



# ------------------------------------------------ PMB-SECURITY-HARDENING-01 (S05)

import seguro  # noqa: E402

INJECOES = ["wdi`; DROP TABLE x; --", "x OR 1=1", "a b", "tabela;", "../x", "`x`", "", "1abc", "a" * 200]


@pytest.mark.parametrize("valor", INJECOES)
def test_s02_identificador_malicioso_e_rejeitado(valor):
    with pytest.raises(ValueError):
        seguro.ident(valor)


def test_s02_identificadores_legitimos_passam():
    for v in ["wdi", "unctad_merchantfleet", "naval_poweratsea_v2_data_1865_2025", "_staging_wdi_123_1"]:
        assert seguro.ident(v) == v
    assert seguro.tabela_fq("innate-gizmo-464917-m6", "poder_maritimo", "wdi") == \
        "`innate-gizmo-464917-m6.poder_maritimo.wdi`"


def test_s02_config_malicioso_e_rejeitado_no_carregamento():
    import copy
    for campo, valor in [("dataset", "poder_maritimo`; DROP TABLE wdi; --"),
                         ("projeto", "proj`.x"), ("regiao", "us; rm -rf /"), ("bucket", "b/../x")]:
        cfg = copy.deepcopy(CFG)
        cfg["gcp"][campo] = valor
        with pytest.raises(ValueError):
            seguro.validar_cfg(cfg)


def test_s02_chave_de_promocao_maliciosa_e_rejeitada():
    with pytest.raises(ValueError):
        comum.sql_chave(["year", "economy) OR (1=1"])
    import copy
    cfg = copy.deepcopy(CFG)
    cfg["promocao"]["chaves"]["wdi"] = ["pais_iso3; --"]
    with pytest.raises(ValueError):
        seguro.validar_cfg(cfg)


def test_s02_view_curinga_rejeita_tabela_maliciosa():
    with pytest.raises(ValueError):
        antaq.view_curinga(CFG, "antaq_carga` AS SELECT 1; --")


def test_s02_consultas_tem_teto_de_bytes():
    jc = seguro.config_consulta()
    assert jc.maximum_bytes_billed == seguro.MAX_BYTES_FATURAVEIS <= 10 * 1024**3


def test_s02_parametros_nativos_para_valores():
    from google.cloud import bigquery
    jc = seguro.config_consulta([bigquery.ScalarQueryParameter("pais", "STRING", "BRA' OR '1'='1")])
    assert jc.query_parameters[0].value == "BRA' OR '1'='1"  # vai como valor, nunca como SQL


@pytest.mark.parametrize("argv", [["wdi; rm -rf /"], ["$(id)"], ["--apagar"], ["wdi", "x"]])
def test_s03_argumentos_nao_autorizados_sao_rejeitados_antes_de_tudo(argv, monkeypatch):
    monkeypatch.setattr(executar, "carregar_config", lambda: pytest.fail("não deveria carregar config"))
    assert executar.main(argv) == 2


def test_s03_argumentos_legitimos_passam_na_validacao():
    assert seguro.validar_argumentos(["wdi", "unctad", "--so-views"], set(executar.FONTES)) == \
        ["wdi", "unctad", "--so-views"]


def test_s03_workflows_sem_entrada_de_usuario_no_shell_e_publicacao_so_na_main():
    for wf in (RAIZ / ".github" / "workflows").glob("*.yml"):
        dados = yaml.safe_load(open(wf, encoding="utf-8"))
        for job in dados.get("jobs", {}).values():
            for passo in job.get("steps", []):
                run = str(passo.get("run", ""))
                assert "github.event.inputs" not in run, f"{wf.name}: {passo.get('name')}"
                if "git push" in run:
                    cond = str(passo.get("if", ""))
                    if "refs/heads/main" in cond:
                        continue
                    # Única exceção (PMB-DASHBOARD-01): site.yml grava só site/dados/ na
                    # própria branch site/** que disparou o push, para a revisão do PR.
                    assert wf.name == "site.yml", f"{wf.name}: publicação fora da main"
                    assert "startsWith(github.ref, 'refs/heads/site/')" in cond
                    assert "git add site/dados/" in run and run.count("git add") == 1
                    assert '"HEAD:refs/heads/$BRANCH"' in run and passo["env"]["BRANCH"] == "${{ github.ref_name }}"


def test_s03_coleta_valida_fontes_por_allowlist_no_shell():
    wf = yaml.safe_load(open(RAIZ / ".github/workflows/coleta.yml", encoding="utf-8"))
    passo = next(p for p in wf["jobs"]["coleta"]["steps"] if p.get("id") == "coleta")
    assert passo["env"]["FONTES"] == "${{ github.event.inputs.fontes }}"
    assert "wdi|unctad|antaq|crisher_souva" in passo["run"] and '"${args[@]}"' in passo["run"]


def test_s04_ferramentas_de_seguranca_configuradas():
    ci = yaml.safe_load(open(RAIZ / ".github/workflows/ci.yml", encoding="utf-8"))
    assert any("bandit" in str(p.get("run", "")) for p in ci["jobs"]["seguranca"]["steps"])
    assert (RAIZ / ".github/dependabot.yml").exists()
    # CodeQL roda pela configuração padrão do GitHub (default setup), já ativa no repositório.
    # Um workflow avançado em paralelo é rejeitado pelo GitHub; por isso não existe.
    assert not (RAIZ / ".github/workflows/codeql.yml").exists()


def test_s02_diagnostico_usa_teto_e_valida_nomes_do_information_schema():
    texto = (RAIZ / "diagnostico" / "diagnostico.py").read_text(encoding="utf-8")
    assert "job_config=config_consulta()" in texto and "validar_cfg(" in texto
    assert 'ident(t["table_name"])' in texto and 'ident(r["table_name"])' in texto


def test_s06_script_de_menor_privilegio_so_verifica_por_padrao():
    texto = (RAIZ / "infra" / "menor_privilegio.sh").read_text(encoding="utf-8")
    i_guarda = texto.index('if [ "${APLICAR:-0}" != "1" ]')
    assert "add-iam-policy-binding" not in texto[:i_guarda]  # nada é alterado antes da guarda
    assert "remove-iam-policy-binding" not in texto  # o script não remove permissões


# ------------------------------------------------ PMB-REPRODUCIBILITY-01

import ambiente  # noqa: E402
import teste_imutabilidade  # noqa: E402


def test_r01_dependencias_diretas_fixadas_e_iguais_ao_lock():
    texto = (RAIZ / "coleta" / "requirements.txt").read_text(encoding="utf-8")
    linhas = [l for l in texto.splitlines() if l.strip() and not l.startswith("#")]
    assert linhas and all("==" in l and ">=" not in l for l in linhas)
    diretas = ambiente.ler_fixadas(RAIZ / "coleta" / "requirements.txt")
    lock = ambiente.ler_fixadas(RAIZ / "coleta" / "requirements-lock.txt")
    for nome, versao in diretas.items():
        assert lock.get(nome) == versao, f"{nome}: requirements.txt {versao} x lock {lock.get(nome)}"
    assert len(lock) > len(diretas)  # o lock inclui as transitivas


def test_r01_lock_declara_alvo_do_ci():
    cab = (RAIZ / "coleta" / "requirements-lock.txt").read_text(encoding="utf-8")[:500]
    assert "--python-version 3.12" in cab and "x86_64-manylinux_2_28" in cab


def test_r01_workflows_instalam_do_lock_e_conferem_versoes():
    for wf in (RAIZ / ".github" / "workflows").glob("*.yml"):
        texto = wf.read_text(encoding="utf-8")
        assert "pip install -r coleta/requirements.txt" not in texto, wf.name
        assert not re.search(r"pip install (?!-r )(?!bandit==)\S", texto), f"{wf.name}: instalação sem versão fixa"
        if "requirements-lock.txt" in texto and wf.name != "diagnostico.yml":
            assert "ambiente.py --verificar" in texto, wf.name


def test_r01_divergencia_de_versao_e_detectada():
    assert ambiente.divergencias({"pandas": "3.1.2"}, {"pandas": "3.1.2"}) == []
    assert ambiente.divergencias({"pandas": "3.1.2"}, {"pandas": "2.2.3"}) == ["pandas: esperado 3.1.2, instalado 2.2.3"]
    assert ambiente.divergencias({"py7zr": "1.1.4"}, {"py7zr": None}) == ["py7zr: esperado 1.1.4, instalado None"]


def test_r01_ambiente_registrado_no_manifesto():
    v = ambiente.versoes()
    assert "python" in v and "pandas" in v and "google-cloud-storage" in v
    assert 'manifesto.evento("ambiente"' in (RAIZ / "coleta" / "executar.py").read_text(encoding="utf-8")


class _BlobFalso:
    def __init__(self, bucket, nome):
        self.bucket, self.nome = bucket, nome

    def upload_from_string(self, dados, if_generation_match=None):
        from google.api_core.exceptions import PreconditionFailed
        if self.nome in self.bucket.objetos and if_generation_match == 0 and self.bucket.protege:
            raise PreconditionFailed("412")
        self.bucket.objetos[self.nome] = dados

    def delete(self):
        self.bucket.objetos.pop(self.nome, None)
        self.bucket.apagados.append(self.nome)


class _BucketFalso:
    def __init__(self, protege=True):
        self.objetos, self.apagados, self.protege = {}, [], protege

    def blob(self, nome):
        return _BlobFalso(self, nome)


def test_r02_sobrescrita_rejeitada_e_objeto_de_teste_apagado():
    b = _BucketFalso(protege=True)
    ok, desc = teste_imutabilidade.executar_teste(b)
    assert ok is True and "412" in desc
    assert b.objetos == {} and b.apagados and b.apagados[0].startswith("testes/imutabilidade/")


def test_r02_sobrescrita_aceita_e_reportada_como_falha():
    b = _BucketFalso(protege=False)
    ok, desc = teste_imutabilidade.executar_teste(b)
    assert ok is False and desc.startswith("FALHA")
    assert b.objetos == {}  # mesmo na falha, o objeto de teste é apagado


def test_r02_teste_nunca_toca_pastas_cientificas():
    texto = (RAIZ / "coleta" / "teste_imutabilidade.py").read_text(encoding="utf-8")
    assert 'caminho_bucket("testes/imutabilidade"' in texto
    for pasta in ('"bruto', '"tratado', '"manifestos'):
        assert pasta not in texto


def test_r02_teste_de_imutabilidade_roda_antes_da_coleta():
    wf = yaml.safe_load(open(RAIZ / ".github/workflows/coleta.yml", encoding="utf-8"))
    passos = wf["jobs"]["coleta"]["steps"]
    i_teste = next(i for i, p in enumerate(passos) if "teste_imutabilidade.py" in str(p.get("run", "")))
    i_coleta = next(i for i, p in enumerate(passos) if p.get("id") == "coleta")
    assert i_teste < i_coleta and "continue-on-error" not in passos[i_teste]
