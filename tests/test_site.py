"""Testes do site estático e da exportação (PMB-DASHBOARD-01, M06). Offline: sem rede e sem nuvem."""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
SITE = RAIZ / "site"
sys.path.insert(0, str(RAIZ / "coleta"))

import exportar_site as ex  # noqa: E402

PAGINAS = {p.name: p.read_text(encoding="utf-8") for p in SITE.glob("*.html")}
SCRIPTS = {p.name: p.read_text(encoding="utf-8") for p in (SITE / "assets").glob("*.js")}
TEXTOS_PUBLICOS = {**PAGINAS, **SCRIPTS, "README.md": (RAIZ / "README.md").read_text(encoding="utf-8")}


# ------------------------------------------------ exportação (M04)

def linha(nome, **valores):
    return {c: valores.get(c) for c in ex.CONJUNTOS[nome][1]}


def test_m04_exportacao_le_so_views_com_identificadores_validados():
    for nome, (view, *_rest) in ex.CONJUNTOS.items():
        assert view.startswith("v_"), nome
        sql = ex.sql_conjunto("innate-gizmo-464917-m6", "poder_maritimo", nome)
        assert f"`innate-gizmo-464917-m6.poder_maritimo.{view}`" in sql
        assert sql.lstrip().upper().startswith("SELECT")
        assert not re.search(r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|MERGE)\b", sql, re.I)
    with pytest.raises(ValueError):
        ex.sql_conjunto("projeto inválido", "poder_maritimo", "poder_naval")


def test_m04_ausencia_permanece_nula_nunca_zero():
    assert ex.normalizar(None) is None
    assert ex.normalizar(float("nan")) is None
    assert ex.normalizar(0.0) == 0.0
    assert ex.normalizar(1.23456789) == 1.234568


def test_m04_csv_grava_ausencia_como_vazio(tmp_path):
    linhas = [linha("mahan_cobertura", ordem=1, elemento="I", indicadores=None, situacao="qualitativa")]
    ex.gravar(tmp_path, "mahan_cobertura", linhas)
    r = list(csv.DictReader(open(tmp_path / "mahan_cobertura.csv", encoding="utf-8")))
    assert r[0]["indicadores"] == "" and json.loads((tmp_path / "mahan_cobertura.json").read_text())[0]["indicadores"] is None


def test_m04_validacao_rejeita_poucas_linhas_colunas_e_chaves_duplicadas():
    assert ex.validar_conjunto("mahan_cobertura", [])  # mínimo de linhas
    boas = [linha("poder_naval", pais_iso3="BRA", ano=a) for a in range(1900, 1900 + 700)]
    assert ex.validar_conjunto("poder_naval", boas) == []
    assert any("duplicada" in e for e in ex.validar_conjunto("poder_naval", boas + [boas[0]]))
    tortas = [dict(r, extra=1) for r in boas]
    assert any("colunas" in e for e in ex.validar_conjunto("poder_naval", tortas))


def test_m04_dados_inalterados_nao_republicam_e_falha_preserva_publicacao(tmp_path, monkeypatch):
    destino = tmp_path / "dados"
    monkeypatch.setattr(ex, "DESTINO", destino)
    linhas = [linha("mahan_cobertura", ordem=i, elemento=str(i), situacao="q") for i in range(1, 7)]

    def exportar_para(dir_):
        dir_.mkdir(exist_ok=True)
        return {"mahan_cobertura": ex.gravar(dir_, "mahan_cobertura", linhas)}

    assert ex.publicar(tmp_path / "t1", exportar_para(tmp_path / "t1"), "2026-12-16") is True
    meta = json.loads((destino / "metadados.json").read_text(encoding="utf-8"))
    assert ex.publicar(tmp_path / "t2", exportar_para(tmp_path / "t2"), "2026-12-16") is False
    assert json.loads((destino / "metadados.json").read_text(encoding="utf-8")) == meta  # nada regravado
    assert ex.validar_publicado() == []
    # Adulteração detectada pelo hash.
    (destino / "mahan_cobertura.json").write_text("[]", encoding="utf-8")
    assert any("hash" in e for e in ex.validar_publicado())


def test_m04_metadados_registram_licencas_conferidas_nas_fontes():
    assert ex.FONTES["wdi"]["licenca"] == "CC BY 4.0"
    assert ex.FONTES["unctad"]["licenca"] == "CC BY 3.0 IGO"
    assert ex.FONTES["crisher_souva"]["licenca"] == "CC0 1.0"


# ------------------------------------------------ site estático (M01, M02, M03, M06)

def test_m01_site_estatico_sem_recursos_externos_nem_cdn():
    for nome, html in PAGINAS.items():
        for src in re.findall(r'<(?:script|link)[^>]+(?:src|href)="([^"]+)"', html):
            assert not src.startswith(("http:", "https:", "//")), f"{nome}: recurso externo {src}"
        assert "Content-Security-Policy" in html and "script-src 'self'" in html, nome
        assert 'style="' not in html and "<style" not in html, f"{nome}: estilo inline bloqueado pela CSP"
        assert "<script>" not in html, f"{nome}: script inline bloqueado pela CSP"
        assert 'lang="pt-BR"' in html
    assert (SITE / "vendor" / "chart.umd.min.js").stat().st_size > 100_000
    assert "MIT" in (SITE / "vendor" / "CHARTJS-LICENSE.md").read_text(encoding="utf-8")


def test_m01_links_locais_apontam_para_arquivos_existentes():
    for nome, html in PAGINAS.items():
        for href in re.findall(r'(?:href|src)="([^"#:]+)(?:#[^"]*)?"', html):
            if href in ("./",) or href.startswith("dados/"):
                continue
            assert (SITE / href).exists(), f"{nome}: link quebrado {href}"


def test_m02_cinco_paineis_e_controles_referenciados_existem():
    html = PAGINAS["index.html"]
    for secao in ("frota", "propriedade", "naval", "indicadores", "mahan", "downloads"):
        assert f'id="{secao}"' in html
    ids_js = set(re.findall(r'\$\("([a-z0-9-]+)"\)', SCRIPTS["app.js"]))
    ids_js |= set(re.findall(r'(?:grafico|tabela)\("([a-z0-9-]+)"', SCRIPTS["app.js"]))
    faltando = {i for i in ids_js if f'id="{i}"' not in html}
    assert not faltando, faltando


def test_m02_sem_indice_sintetico_e_sem_eixo_duplo():
    js = SCRIPTS["app.js"]
    assert "yAxisID" not in js and "y1" not in js
    assert not re.search(r"indice_poder_maritimo|índice sintético calculado", js, re.I)
    assert "não calcula um índice sintético" in PAGINAS["index.html"]


def test_m02_texto_de_dados_nunca_entra_por_innerhtml():
    for nome, js in SCRIPTS.items():
        assert "innerHTML" not in js and "insertAdjacentHTML" not in js and "eval(" not in js, nome


def test_m03_metodologia_tem_as_secoes_exigidas():
    html = PAGINAS["metodologia.html"]
    for secao in ("objetivos", "fundamentacao", "fontes", "dicionario", "cobertura", "tratamento",
                  "limitacoes", "antaq", "proveniencia", "licencas"):
        assert f'id="{secao}"' in html, secao
    assert "em investigação" in html.lower() or "em teste" in html.lower()
    assert "1946" in html and "1947" in html  # Richmond: 1ª edição e reimpressão corrigida


def test_m05_sem_mencao_institucional_nao_autorizada_nem_dados_pessoais():
    proibidos = re.compile(r"AQUASEG|AQUALAB|UFSC|Lebre|Universidade Federal de Santa Catarina", re.I)
    cpf = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")
    for nome, texto in TEXTOS_PUBLICOS.items():
        assert not proibidos.search(texto), nome
        assert not cpf.search(texto), nome


def test_m06_nenhuma_credencial_no_site():
    padroes = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY|\"private_key\"|AIza[0-9A-Za-z_-]{20,}|ghp_[0-9A-Za-z]{20,}"
                         r"|github_pat_|\"client_email\"|ya29\.|bigquery\.googleapis\.com", re.I)
    for p in SITE.rglob("*"):
        if p.is_file() and p.suffix in {".html", ".js", ".css", ".json", ".csv", ".md"} and p.parent.name != "vendor":
            assert not padroes.search(p.read_text(encoding="utf-8", errors="ignore")), p


# ------------------------------------------------ dados publicados (quando existirem)

DADOS = SITE / "dados"


@pytest.mark.skipif(not (DADOS / "metadados.json").exists(), reason="site/dados ainda não exportado")
def test_m06_dados_publicados_conferem_com_hashes_e_csv():
    assert ex.validar_publicado() == []
    meta = json.loads((DADOS / "metadados.json").read_text(encoding="utf-8"))
    assert set(meta["arquivos"]) == set(ex.CONJUNTOS)
    for nome, info in meta["arquivos"].items():
        js = json.loads((DADOS / f"{nome}.json").read_text(encoding="utf-8"))
        cs = list(csv.DictReader(open(DADOS / f"{nome}.csv", encoding="utf-8")))
        assert len(js) == len(cs) == info["linhas"], nome
        assert hashlib.sha256((DADOS / f"{nome}.csv").read_bytes()).hexdigest() == info["sha256_csv"]


# ------------------------------------------------ correções da auditoria do PR #13

def test_r01_exportacao_autenticada_so_na_main():
    import yaml
    wf = yaml.safe_load(open(RAIZ / ".github/workflows/site.yml", encoding="utf-8"))
    gatilhos = wf.get("on", wf.get(True))
    assert gatilhos["push"]["branches"] == ["main"]
    for nome, job in wf["jobs"].items():
        usa_gcp = any("google-github-actions/auth" in str(p.get("uses", "")) for p in job.get("steps", []))
        if usa_gcp or nome in ("exportar", "publicar"):
            assert job.get("if") == "github.ref == 'refs/heads/main'", nome


def test_r02_diferenca_de_participacoes_nao_e_apresentada_como_dependencia_maritima():
    textos = SCRIPTS["app.js"] + PAGINAS["index.html"] + PAGINAS["metodologia.html"]
    assert not re.search(r"depend[eê]ncia mar[ií]tima", textos, re.I)
    assert "Diferença entre as participações do transporte" in SCRIPTS["app.js"]


# ------------------------------------------------ PMB-AUDITORIA-PUBLICA-01

def test_a01_navios_acima_10mil_t_publica_os_dois_universos_rotulados():
    sql = (RAIZ / "sql/07_poder_naval.sql").read_text(encoding="utf-8")
    assert "TRIM(b.bigship10k)" in sql
    assert "AS navios_acima_10mil_t," in sql
    assert "TRIM(b.bigships10k_grandtotal)" in sql and "AS navios_acima_10mil_t_com_anfibios" in sql
    assert "navios_acima_10mil_t_com_anfibios" in ex.CONJUNTOS["poder_naval"][1]
    js, html = SCRIPTS["app.js"], PAGINAS["index.html"]
    assert "contagem-base, sem anfíbios" in js and "base + anfíbios" in js
    assert 'value="navios_acima_10mil_t_com_anfibios"' in html
    assert not re.search(r'>Navios acima de 10 mil t<', html)  # rótulo sem universo


def test_a02_comentario_sql_de_fretes_nao_fala_em_dependencia_estrangeira():
    sql = (RAIZ / "sql/04_dependencia_fretes.sql").read_text(encoding="utf-8")
    assert "Proxy de dependência" not in sql and "Valor positivo e alto" not in sql
    assert "Não é medida de dependência" in sql


def test_a03_fracao_estrangeira_nunca_inferida_como_complemento():
    assert "não são inferidas como complemento" in SCRIPTS["app.js"]
    assert "nunca inferida como complemento" in PAGINAS["metodologia.html"]


@pytest.mark.skipif(not (DADOS / "poder_naval.json").exists(), reason="site/dados ainda não exportado")
def test_a01b_universo_com_anfibios_contem_a_contagem_base_nos_dados_publicados():
    linhas = json.loads((DADOS / "poder_naval.json").read_text(encoding="utf-8"))
    if "navios_acima_10mil_t_com_anfibios" not in linhas[0]:
        pytest.skip("publicação anterior à coluna com anfíbios")
    for r in linhas:
        b, t = r["navios_acima_10mil_t"], r["navios_acima_10mil_t_com_anfibios"]
        if b is not None and t is not None:
            assert t >= b, (r["pais_iso3"], r["ano"])


def test_a01c_verificador_da_fonte_naval_detecta_quebra_da_identidade():
    import pandas as pd
    import verificar_fonte_naval as vf
    df = pd.DataFrame({"bigship10k": [0, 3], "bigships10k_amph": [2, 1], "bigships10k_grandtotal": [2, 4]})
    rot = {"bigships10k_amph": "Amphibious ships >10k"}
    assert vf.verificar(df, rot) == ("bigships10k_amph", [])
    df.loc[1, "bigships10k_grandtotal"] = 5
    assert "base + anfíbios != total" in vf.verificar(df, rot)[1][0]
    assert "ambígua" in vf.verificar(df.drop(columns="bigships10k_amph"), {})[1][0]


# ------------------------------------------------ PMB-PACOTE-AUDITORIA-01 (pacote privado)

AUD_SQL = {p.name: p.read_text(encoding="utf-8") for p in (RAIZ / "sql" / "auditoria").glob("*.sql")}
ORIGEM_APROVADA = {"wdi", "unctad_merchantfleet", "unctad_fleetbeneficialowners",
                   "naval_poweratsea_v2_data_1865_2025", "manifesto", "dim_paises", "v_painel_paises",
                   "v_elementos_mahan", "v_mahan_cobertura", "v_dependencia_fretes", "v_frota_bandeira",
                   "v_bandeira_vs_propriedade", "v_poder_naval"}


def test_p01_views_de_auditoria_enumeram_colunas_e_so_leem_origem_aprovada():
    assert len(AUD_SQL) == 13
    for nome, sql in AUD_SQL.items():
        assert "${dataset_auditoria}.aud_" in sql, nome
        assert not re.search(r"SELECT\s+(\w+\.)?\*", sql), f"{nome}: SELECT *"
        lidos = set(re.findall(r"\$\{dataset\}\.([a-z0-9_]+)", sql))
        assert lidos and lidos <= ORIGEM_APROVADA, (nome, lidos)


def test_p02_linhagem_reduzida_sem_caminhos_do_bucket_nem_texto_livre():
    sql = next(s for n, s in AUD_SQL.items() if "aud_linhagem" in n)
    saida = sql[sql.rindex("SELECT"):]
    assert "uri_bruto" not in saida and "obs" not in re.findall(r"\bm\.(\w+)", saida)
    assert "estado = 'PROMOVIDA'" in sql and "LIMIT 1" in sql
    # Linhagem por tabela aprovada: a auxiliar naval nunca entra, e a tabela sai na linha.
    assert "GROUP BY tabela" in sql and "m.run_id = v.run_id" in sql and "m.tabela = v.tabela" in sql
    assert "naval_poweratsea_surmodel_data" not in sql.split("--")[-1] and "surmodel" not in saida
    assert saida.startswith("SELECT v.tabela, v.criterio_vinculo,")
    aprovadas = set(re.findall(r"'([a-z0-9_]+)'", sql[sql.index("tabela IN"):sql.index("GROUP BY")]))
    assert aprovadas == {"wdi", "unctad_merchantfleet", "unctad_fleetbeneficialowners",
                         "naval_poweratsea_v2_data_1865_2025"}


def test_p03_iam_autoriza_views_individualmente_e_so_verifica_por_padrao():
    sh = (RAIZ / "infra" / "auditoria_iam.sh").read_text(encoding="utf-8")
    assert 'if [[ "${APLICAR:-0}" != "1" ]]' in sh
    ajudante = (RAIZ / "infra" / "acessos_views.py").read_text(encoding="utf-8")
    assert '{"view": {"projectId"' in ajudante and '"dataset": {' not in ajudante + sh
    assert "acessos_views.py" in sh
    assert "roles/bigquery.metadataViewer" in sh and '"${PROJETO}:${ORIGEM}.${o}"' in sh
    assert "roles/bigquery.dataViewer" in sh and '"${PROJETO}:${AUDITORIA}.${v}"' in sh
    assert "keys create" not in sh and "remove-iam-policy-binding" not in sh
    assert "workload-identity" not in sh  # federação fora desta rodada
    # Preflight (dry run) antes da primeira escrita; ACL por PATCH condicionado ao ETag.
    assert sh.index("preflight || {") < sh.index("services enable")
    assert "--dry_run" in sh and '--project_id="$PROJETO"' in sh and '--location="$REGIAO"' in sh
    assert 'If-Match: ${ETAG}' in sh and "412)" in sh and "bq update --source" not in sh


def test_p04_roteiro_privado_le_so_e_guarda_hash_do_zip_fora_dele():
    sys.path.insert(0, str(RAIZ / "coleta"))
    import pacote_auditoria as pa
    assert set(pa.OBJETOS_AUD) == {re.search(r"\.(aud_[a-z0-9_]+)`", s).group(1) for s in AUD_SQL.values()}
    assert pa.OBJETOS_AUD["aud_v_poder_naval"][-1] == "navios_acima_10mil_t_com_anfibios"
    src = (RAIZ / "coleta" / "pacote_auditoria.py").read_text(encoding="utf-8")
    assert not re.search(r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|MERGE)\b|load_table|delete_table|upload_from", src)
    assert "GITHUB_ACTIONS" in src and 'f"{nome}.zip.sha256"' in src
    assert pa.LIMITE_POR_CONSULTA == 5 * 1024**3 and pa.CONDICAO_INICIO_DRY_RUN == 1024**3
    assert "bytes_faturados_total" in src and "impressao_digital" in src
    # Homologação positiva com dados reais, não com a view de constantes.
    homolog = src[src.index("def homologar"):src.index("def _texto")]
    assert "aud_naval_poweratsea" in homolog and "aud_wdi" in homolog and "aud_v_mahan_cobertura" not in homolog
    assert f"{{PROJETO}}.{{ORIGEM}}" not in homolog or "Forbidden" in homolog
    # Custo: estimativa antes de qualquer leitura e as duas leituras de linhagem no total faturado.
    exp = src[src.index("def exportar"):]
    assert exp.index("dry=True") < exp.index("antes = impressao_digital")
    assert exp.count('impressao_digital(bq, faturado,') == 2
    assert not (RAIZ / ".github" / "workflows" / "auditoria.yml").exists()


def test_p05_ajudantes_do_iam(tmp_path):
    import subprocess
    ds = tmp_path / "ds.json"
    ds.write_text(json.dumps({"etag": "abc123", "access": [{"role": "OWNER", "userByEmail": "x@y"},
        {"view": {"projectId": "p", "datasetId": "poder_maritimo_auditoria", "tableId": "aud_wdi"}}]}))
    corpo = tmp_path / "corpo.json"
    out = subprocess.run([sys.executable, str(RAIZ / "infra/acessos_views.py"), str(ds), str(corpo), "p",
                          "poder_maritimo_auditoria", "aud_wdi", "aud_linhagem"], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "abc123"
    acesso = json.loads(corpo.read_text())["access"]
    assert len(acesso) == 3 and not any("dataset" in a for a in acesso)
    assert {"role": "OWNER", "userByEmail": "x@y"} in acesso
    sqlf = next((RAIZ / "sql/auditoria").glob("*aud_wdi.sql"))
    ok = subprocess.run([sys.executable, str(RAIZ / "infra/corpo_view.py"), str(sqlf), "proj-1", "orig", "aud"],
                        capture_output=True, text=True, check=True).stdout
    assert ok.startswith("SELECT pais_iso3") and "`proj-1.orig.wdi`" in ok and "CREATE" not in ok
    ruim = subprocess.run([sys.executable, str(RAIZ / "infra/corpo_view.py"), str(sqlf), "p;DROP", "orig", "aud"],
                          capture_output=True, text=True)
    assert ruim.returncode != 0


def test_p06_dry_run_nao_envia_limite_nulo():
    sys.path.insert(0, str(RAIZ / "coleta"))
    import pacote_auditoria as pa
    seca = pa.config_consulta(dry=True).to_api_repr()
    assert seca["dryRun"] is True and "maximumBytesBilled" not in seca["query"]
    real = pa.config_consulta(dry=False).to_api_repr()
    assert not real.get("dryRun") and int(real["query"]["maximumBytesBilled"]) == 5 * 1024**3


def test_p07_linhagem_wdi_vinculada_e_coberta():
    import yaml
    sys.path.insert(0, str(RAIZ / "coleta"))
    import pacote_auditoria as pa
    sql = next(s for n, s in AUD_SQL.items() if "aud_linhagem" in n)
    cfg = yaml.safe_load(open(RAIZ / "config.yaml", encoding="utf-8"))
    aprovados = list(cfg["fontes"]["wdi"]["indicadores"])
    assert pa.INDICADORES_WDI == aprovados
    lista = sql[sql.index("m.arquivo IN ("):]
    assert set(re.findall(r"'([A-Z0-9.]+)\.json'", lista)) == set(aprovados)
    assert "SELECT 'wdi', '49838291190-1', 'vinculo_historico_comprovado'" in sql
    assert "NOT EXISTS (SELECT 1 FROM promocao WHERE tabela = 'wdi')" in sql
    assert "inicio_eventos" not in sql and "legado_wdi" not in sql  # sem dedução por data de corte
    base = [{"tabela": t, "arquivo": "x", "run_id": "1"} for t in
            ("unctad_merchantfleet", "unctad_fleetbeneficialowners", "naval_poweratsea_v2_data_1865_2025")]
    wdi = [{"tabela": "wdi", "arquivo": f"{i}.json", "run_id": "49838291190-1"} for i in aprovados]
    assert pa.problema_linhagem(base + wdi) == ""
    assert pa.problema_linhagem(base + wdi[:-1])
    assert pa.problema_linhagem(base + wdi + [dict(wdi[0], run_id="2")])
    assert 'tabela="wdi"' in (RAIZ / "coleta/wdi.py").read_text(encoding="utf-8")
    src = (RAIZ / "coleta/pacote_auditoria.py").read_text(encoding="utf-8")
    assert "ABORTADO: linhagem incompleta" in src


# ------------------------------------------------ PMB-REVISAO-METODOLOGICA-01

def funcao_js(nome):
    """Extrai uma função do app.js (termina na primeira chave com o recuo da declaração)."""
    js = SCRIPTS["app.js"]
    i = js.index(f"  function {nome}(")
    return js[i:js.index("\n  }\n", i) + 4]


def rodar_js(corpo):
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        pytest.skip("node indisponível")
    return json.loads(subprocess.run([node, "-e", corpo], capture_output=True, text=True, check=True).stdout)


def test_rm01_cobertura_da_bandeira_e_avaliada_ano_a_ano():
    assert "some((l) => l.bandeira_detalhada)" not in SCRIPTS["app.js"]
    casos = [[], [False, False], [False, True, False], [True, True]]
    linhas = [[{"ano": 2016 + i, "bandeira_detalhada": b} for i, b in enumerate(c)] for c in casos]
    saida = rodar_js(funcao_js("coberturaBandeira")
                     + f"console.log(JSON.stringify({json.dumps(linhas)}.map(coberturaBandeira)))")
    assert [c["estado"] for c in saida] == ["nenhuma", "nenhuma", "parcial", "completa"]
    assert saida[2]["anos"] == [2017]


def test_rm02_faixas_sem_registro():
    chamada = "console.log(JSON.stringify([faixasSemRegistro([3,4,7],1,8), faixasSemRegistro([1,2],1,2)]))"
    assert rodar_js(funcao_js("faixasSemRegistro") + chamada) == ["1–2, 5–6, 8", ""]


def test_rm03_series_navais_declaram_exclusao_dos_submarinos_balisticos():
    js, html, met = SCRIPTS["app.js"], PAGINAS["index.html"], PAGINAS["metodologia.html"]
    assert "Tonelagem naval total" not in html and "adimensional" not in js + met
    for medida in ("participacao_tonelagem_mundial", "tonelagem_total", "navios_total"):
        # Rótulo curto (celular): a exclusão fica no aviso acima do gráfico e na nota.
        assert re.search(rf"{medida}: \{{[^}}]*universo: UNIVERSO_SEM_SSBN, nota: NOTA_SEM_SSBN", js), medida
    assert 'UNIVERSO_SEM_SSBN = "Não inclui submarinos de mísseis balísticos."' in js
    assert "Medida dos autores. Inclui submarinos de mísseis balísticos." in js
    assert '$("u-naval").textContent = m.universo' in js
    assert html.index('id="u-naval"') < html.index('id="g-naval"')
    assert "ballsub_ton" in met and "toneladas² por navio" in met


def test_rm04_lacuna_naval_informa_orientacao_dos_autores_sem_converter():
    js, met = SCRIPTS["app.js"], PAGINAS["metodologia.html"]
    assert "não zero.\";" not in js[js.index("function painelNaval"):js.index("function painelIndicadores")]
    assert "orientam ler ausência como zero" in js and "não converte para zero" in js
    assert "1945-1953" in met and "1949-1952" in met


def test_rm05_comparabilidade_da_frota_e_propriedade():
    js, html, met = SCRIPTS["app.js"], PAGINAS["index.html"], PAGINAS["metodologia.html"]
    assert "Em 2011, a fonte primária mudou para todos os países" in js and "em 2011 a fonte primária mudou" in met
    assert "1.000 GT" in js and "1.000 GT" in met
    assert "beneficiários finais" not in html and "responsabilidade comercial" in html


def test_rm06_gasto_militar_sob_termos_do_sipri():
    js, html, met = SCRIPTS["app.js"], PAGINAS["index.html"], PAGINAS["metodologia.html"]
    assert 'chave.startsWith("gasto_militar")' in js
    for texto in (js, html, met):
        assert "SIPRI" in texto
    assert "sipri.org/about/terms-and-conditions" in met
    assert "CC BY" not in ex.FONTES["sipri"]["licenca"]


def test_rm07_transporte_tem_como_denominador_os_servicos_comerciais():
    js = SCRIPTS["app.js"]
    assert "% das importações de serviços comerciais" in js and "% das exportações de serviços comerciais" in js


def test_rm08_porta_avioes_separa_fato_de_hipotese_e_citacao_de_2014():
    met = PAGINAS["metodologia.html"]
    assert "hipótese ainda não confirmada pelos autores" in met and "Portaria nº 328/MB" in met
    for texto in (met, (RAIZ / "docs/fontes.md").read_text(encoding="utf-8"), (RAIZ / "docs/hipotese.md").read_text(encoding="utf-8")):
        assert "p. 602-629, 2014" in texto


def test_c1_manifesto_do_wdi_registra_licenca_do_sipri_so_nos_dois_indicadores(tmp_path, monkeypatch):
    import comum
    import wdi
    import yaml
    cfg = yaml.safe_load(open(RAIZ / "config.yaml", encoding="utf-8"))
    sipri = {"MS.MIL.XPND.GD.ZS", "MS.MIL.XPND.CD"}
    assert sipri <= set(cfg["fontes"]["wdi"]["indicadores"])

    def baixar_falso(url, destino, **k):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps([{"pages": 1}, [
            {"countryiso3code": "BRA", "country": {"id": "BR", "value": "Brazil"}, "date": "2020", "value": 1.0}]]))
        return destino

    monkeypatch.setattr(wdi, "TMP", tmp_path)
    monkeypatch.setattr(wdi, "baixar", baixar_falso)
    monkeypatch.setattr(wdi, "enviar_bucket", lambda cfg, a, p: f"gs://b/{p}/{a.name}")
    monkeypatch.setattr(wdi, "carregar_protegido", lambda *a, **k: (True, "ok", None))
    manifesto = comum.Manifesto()
    wdi.coletar(cfg, manifesto)
    licencas = {i["arquivo"][:-5]: i["licenca"] for i in manifesto.itens if i["estado"] == "BAIXADO"}
    assert set(licencas) == set(cfg["fontes"]["wdi"]["indicadores"])
    for ind, lic in licencas.items():
        assert ("SIPRI" in lic) == (ind in sipri) and ("CC BY" in lic) == (ind not in sipri), ind


def test_c2_mudanca_so_nas_fontes_atualiza_metadados_e_preserva_dados(tmp_path, monkeypatch):
    destino = tmp_path / "dados"
    monkeypatch.setattr(ex, "DESTINO", destino)
    linhas = [linha("mahan_cobertura", ordem=i, elemento=str(i), situacao="q") for i in range(1, 7)]

    def publicar(n, ultima):
        d = tmp_path / n
        d.mkdir()
        return ex.publicar(d, {"mahan_cobertura": ex.gravar(d, "mahan_cobertura", linhas)}, ultima)

    def ler():
        return {p.name: p.read_bytes() for p in destino.iterdir()}

    assert publicar("a", "2026-12-16") is True
    antes = ler()
    meta_antes = json.loads(antes["metadados.json"])
    novas = {**ex.FONTES, "wdi": {**ex.FONTES["wdi"], "licenca": "licença revista"}}
    monkeypatch.setattr(ex, "FONTES", novas)
    assert publicar("b", "2027-01-03") is True
    depois = ler()
    meta = json.loads(depois["metadados.json"])
    assert meta["fontes"] == novas and "fontes_atualizadas_em" in meta
    # Séries, hashes e dados da exportação original intactos.
    assert {k: v for k, v in antes.items() if k != "metadados.json"} == {k: v for k, v in depois.items() if k != "metadados.json"}
    for campo in ("hash_dados", "arquivos", "atualizado_em", "run_id", "git_commit"):
        assert meta[campo] == meta_antes[campo], campo
    assert meta["ultima_coleta"] == "2027-01-03"  # C12: a data acompanha a coleta
    assert ex.validar_publicado() == []
    # Idempotência: repetir sem mudança não regrava nada.
    assert publicar("c", "2027-01-03") is False
    assert ler() == depois


def test_c3_argus_e_o_primeiro_com_conves_de_voo_integral_com_fonte():
    for texto in (SCRIPTS["app.js"], PAGINAS["metodologia.html"]):
        assert "primeiro navio com convés de voo de comprimento integral" in texto
        assert "primeiros porta-aviões em serviço" not in texto
    assert "history.navy.mil" in PAGINAS["metodologia.html"]


# ------------------------------------------------ PMB-CELULAR-01

def test_cel01_rotulo_do_eixo_quebra_sem_perder_texto():
    texto = "navios acima de 10 mil t (contagem-base, sem anfíbios)"
    linhas = rodar_js(funcao_js("quebrarRotulo") + f"console.log(JSON.stringify(quebrarRotulo({json.dumps(texto)}, 28)))")
    assert " ".join(linhas) == texto and len(linhas) > 1 and max(map(len, linhas)) <= 28


# ------------------------------------------------ PMB-BANDEIRA-PROPRIEDADE-01

# Valores de 2026 lidos direto do arquivo oficial US.FleetBeneficialOwners (o mesmo SHA-256 do
# manifesto): total ('0000'), nacional ('C00001') e estrangeira ('0000u'), em mil TPB.
FONTE_2026 = {"BRA": (15333.338, 5112.445, 10220.893), "GBR": (61058.864, 7947.718, 52206.683),
              "USA": (45644.581, 10221.511, 34718.793), "CHN": (377047.235, 138886.654, 233122.821),
              "JPN": (243174.558, 43181.735, 199985.197)}


def linhas_reais(pct=lambda t, n, e: e / t):
    """As 65 observações com os valores publicados pela UNCTAD (tests/dados), no formato da exportação."""
    saida = []
    with open(RAIZ / "tests/dados/bandeira_propriedade_unctad.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            b, t, n, e = (float(r[c]) for c in ("bandeira_mil_tpb", "propria_mil_tpb", "nacional", "estrangeira"))
            saida.append(linha("bandeira_propriedade", pais_iso3=r["pais_iso3"], ano=int(r["ano"]), bandeira_mil_tpb=b,
                               propria_mil_tpb=t, propria_bandeira_nacional_mil_tpb=n,
                               propria_bandeira_estrangeira_mil_tpb=e,
                               propria_bandeira_desconhecida_mil_tpb=round(t - n - e, 3),
                               bandeira_detalhada=True, razao_bandeira_propriedade=round(b / t, 6),
                               pct_propria_sob_bandeira_estrangeira=round(pct(t, n, e), 6)))
    return saida


def ano_novo_so_bandeira(**valores):
    """Ano novo em que a UNCTAD só publicou a frota por bandeira."""
    return linha("bandeira_propriedade", **{"pais_iso3": "BRA", "ano": 2027, "bandeira_mil_tpb": 6500.0,
                                            "bandeira_detalhada": False, **valores})


def erros_bp(linhas):
    return ex.validar_coerencia("bandeira_propriedade", linhas)


def test_bp01_view_le_os_codigos_oficiais_da_unctad():
    sql = (RAIZ / "sql/06_bandeira_vs_propriedade.sql").read_text(encoding="utf-8")
    corpo = sql[sql.index("CREATE OR REPLACE"):]
    assert set(re.findall(r"flagofregistration = ('\w+'|[\w.]+)", corpo)) == {"'0000'", "'C00001'", "'0000u'"}
    assert "SAFE_DIVIDE(o.propria_bandeira_estrangeira_mil_tpb, o.propria_mil_tpb)" in corpo
    assert "1 - SAFE_DIVIDE" not in corpo


def test_bp02_percentuais_reproduzem_a_tabela_ii5_e_as_formulas_erradas_nao():
    import reconciliar_bandeira as rb
    reais = linhas_reais()
    assert len(reais) == 65 and erros_bp(reais) == [] and ex.validar_conjunto("bandeira_propriedade", reais) == []
    assert {r["pais_iso3"]: (r["propria_mil_tpb"], r["propria_bandeira_nacional_mil_tpb"],
                             r["propria_bandeira_estrangeira_mil_tpb"]) for r in reais if r["ano"] == 2026} == FONTE_2026
    assert rb.divergencias_oficiais(reais) == []
    # Fórmula antiga (desconhecida contada como estrangeira) e base só de bandeira conhecida.
    for errada in (lambda t, n, e: 1 - n / t, lambda t, n, e: e / (n + e)):
        assert len(rb.divergencias_oficiais(linhas_reais(errada))) == 3
        assert erros_bp(linhas_reais(errada))
    assert len(rb.divergencias_oficiais([])) == 5


def test_bp03_c11_qualquer_perda_na_cobertura_historica_impede_a_exportacao():
    assert len(ex.COBERTURA_PAINEL_2) == 65 and ex.CONJUNTOS["bandeira_propriedade"][4] == 65
    for i in range(65):  # perda de qualquer uma das linhas
        reais = linhas_reais()
        r = reais.pop(i)
        assert erros_bp(reais) == [f"bandeira_propriedade: falta {r['pais_iso3']} {r['ano']}"]
    # Perda compensada por ano novo: a contagem continua 65, e a trava pega mesmo assim.
    reais = linhas_reais()[1:] + [ano_novo_so_bandeira()]
    assert ex.validar_conjunto("bandeira_propriedade", reais) == [] and len(erros_bp(reais)) == 1
    assert any("duplicada" in e for e in erros_bp(linhas_reais() + linhas_reais()[:1]))


@pytest.mark.parametrize("mudanca", [
    {"propria_mil_tpb": None},
    {"bandeira_mil_tpb": None},
    {"propria_bandeira_nacional_mil_tpb": None},
    {"propria_bandeira_estrangeira_mil_tpb": None},
    {"propria_bandeira_desconhecida_mil_tpb": None},
    {"pct_propria_sob_bandeira_estrangeira": None},
    # Frota própria inteira perdida: era o caso ignorado antes da C11.
    {"propria_mil_tpb": None, "propria_bandeira_nacional_mil_tpb": None, "propria_bandeira_estrangeira_mil_tpb": None,
     "propria_bandeira_desconhecida_mil_tpb": None, "pct_propria_sob_bandeira_estrangeira": None},
    {"propria_mil_tpb": 0.0},
    # Parcelas negativas que ainda somam o total.
    {"propria_mil_tpb": 100.0, "propria_bandeira_nacional_mil_tpb": -10.0, "propria_bandeira_estrangeira_mil_tpb": 100.0,
     "propria_bandeira_desconhecida_mil_tpb": 10.0, "pct_propria_sob_bandeira_estrangeira": 1.0},
    {"propria_mil_tpb": 100.0, "propria_bandeira_nacional_mil_tpb": 10.0, "propria_bandeira_estrangeira_mil_tpb": 110.0,
     "propria_bandeira_desconhecida_mil_tpb": -20.0, "pct_propria_sob_bandeira_estrangeira": 1.1},
    {"pct_propria_sob_bandeira_estrangeira": 1.2},
    {"pct_propria_sob_bandeira_estrangeira": -0.1},
])
def test_bp03b_c11_valor_ausente_ou_invalido_impede_a_exportacao(mudanca):
    reais = linhas_reais()
    reais[0].update(mudanca)
    erros = erros_bp(reais)
    assert erros and all("BRA 2014" in e for e in erros)


def test_bp03c_c11_anos_novos_entram_sem_afrouxar_o_historico():
    nova = dict(linhas_reais()[12], ano=2027)
    so_propriedade = dict(nova, bandeira_mil_tpb=None, razao_bandeira_propriedade=None)
    for legitima in (nova, so_propriedade, ano_novo_so_bandeira()):
        assert erros_bp(linhas_reais() + [legitima]) == []
    assert erros_bp(linhas_reais() + [dict(nova, propria_bandeira_nacional_mil_tpb=None)])


def test_bp03d_c11_exportacao_incompleta_mantem_a_publicacao(tmp_path, monkeypatch):
    """Percorre o main(): uma linha a menos na consulta e nada é gravado em site/dados."""
    import comum
    destino = tmp_path / "dados"
    monkeypatch.setattr(ex, "DESTINO", destino)
    monkeypatch.setattr(ex, "CONJUNTOS", {"bandeira_propriedade": ex.CONJUNTOS["bandeira_propriedade"]})
    monkeypatch.setattr(comum, "_bq", lambda cfg: None)
    dados = {"linhas": linhas_reais()}

    class R:
        def __init__(self, linhas):
            self.linhas = linhas

        def result(self):
            return self.linhas

    coletas = [{"fonte": "unctad", "e": "2026-12-16T19:03:38+00:00"}]
    monkeypatch.setattr(ex, "consultar", lambda bq, sql: R(coletas if "manifesto" in sql else dados["linhas"]))
    assert ex.main([]) == 0
    antes = {p.name: p.read_bytes() for p in destino.iterdir()}
    assert ex.validar_publicado() == []
    dados["linhas"] = linhas_reais()[1:] + [ano_novo_so_bandeira()]
    assert ex.main([]) == 1
    assert {p.name: p.read_bytes() for p in destino.iterdir()} == antes


def test_bp04_views_sao_recriadas_antes_da_exportacao():
    site = (RAIZ / ".github/workflows/site.yml").read_text(encoding="utf-8")
    assert site.index("executar.py --so-views") < site.index("run: python exportar_site.py") < site.index("deploy-pages")
    assert "python reconciliar_bandeira.py" in (RAIZ / ".github/workflows/ci.yml").read_text(encoding="utf-8")


def test_bp05_textos_nao_atribuem_a_lacuna_a_unctad_e_declaram_territorio():
    js, met = SCRIPTS["app.js"], PAGINAS["metodologia.html"]
    for texto in (js, met):
        assert "20 maiores registros" not in texto and "não detalha a bandeira" not in texto
        assert "Ilha de Man" in texto and "Porto Rico" in texto and "bandeira desconhecida" in texto
    for coluna in ex.CONJUNTOS["bandeira_propriedade"][1][3:]:
        assert f"<td>{coluna}</td>" in met, coluna


def test_bp06_nomes_de_paises_em_portugues_no_painel_de_indicadores():
    sql = (RAIZ / "sql/01_painel_paises.sql").read_text(encoding="utf-8")
    assert "COALESCE(d.nome, w.pais)" in sql and "LEFT JOIN" in sql


def test_bp07_data_de_coleta_por_fonte(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "DESTINO", tmp_path / "dados")
    d = tmp_path / "t"
    d.mkdir()
    linhas = [linha("mahan_cobertura", ordem=i, elemento=str(i), situacao="q") for i in range(1, 7)]
    coletas = {"unctad": "2026-12-16T19:03:38+00:00", "wdi": "2026-12-16T15:52:26+00:00"}
    ex.publicar(d, {"mahan_cobertura": ex.gravar(d, "mahan_cobertura", linhas)}, max(coletas.values()), coletas)
    meta = json.loads((tmp_path / "dados" / "metadados.json").read_text(encoding="utf-8"))
    assert meta["coleta_por_fonte"] == coletas and meta["ultima_coleta"] == coletas["unctad"]
    saida = rodar_js(funcao_js("coletaPorFonte")
                     + f"console.log(JSON.stringify([coletaPorFonte({json.dumps(coletas)}), coletaPorFonte(undefined)]))")
    assert saida == [" Por fonte: Banco Mundial em 16/12/2026; UNCTAD em 16/12/2026.", ""]


def test_bp08_reconciliacao_so_le_e_usa_tabelas_temporarias():
    import validar_sql
    import yaml
    cfg = yaml.safe_load(open(RAIZ / "config.yaml", encoding="utf-8"))
    script, definidas, _ = validar_sql.montar_script(
        cfg, so={"dim_paises", "v_frota_bandeira", "v_bandeira_vs_propriedade"}, final="SELECT 1;")
    assert definidas == ["dim_paises", "v_frota_bandeira", "v_bandeira_vs_propriedade"]
    assert script.endswith("SELECT 1;") and "COUNT(*) AS linhas" not in script
    assert not re.search(r"CREATE (?!TEMP TABLE)|INSERT|DELETE|DROP|MERGE", script)


def test_bp09_c12_data_de_coleta_avanca_com_valores_identicos(tmp_path, monkeypatch):
    destino = tmp_path / "dados"
    monkeypatch.setattr(ex, "DESTINO", destino)

    def publicar(n, coletas):
        d = tmp_path / n
        d.mkdir()
        arquivos = {"bandeira_propriedade": ex.gravar(d, "bandeira_propriedade", linhas_reais())}
        return ex.publicar(d, arquivos, max(coletas.values()), coletas)

    def ler():
        return {p.name: p.read_bytes() for p in destino.iterdir()}

    dezembro = {"unctad": "2026-12-16T19:03:38+00:00", "wdi": "2026-12-16T15:52:26+00:00"}
    janeiro = {"unctad": "2027-01-03T06:17:40+00:00", "wdi": "2027-01-03T06:17:40+00:00"}
    assert publicar("a", dezembro) is True
    antes = ler()
    assert publicar("b", janeiro) is True
    depois = ler()
    m0, m1 = json.loads(antes.pop("metadados.json")), json.loads(depois["metadados.json"])
    assert m1["coleta_por_fonte"] == janeiro and m1["ultima_coleta"] == janeiro["wdi"]
    # Só as datas de coleta mudam: séries, hashes e dados da exportação ficam iguais.
    assert {k for k in m1 if m1[k] != m0.get(k)} == {"coleta_por_fonte", "ultima_coleta"}
    assert antes == {k: v for k, v in depois.items() if k != "metadados.json"} and ex.validar_publicado() == []
    # Uma só fonte recoletada também atualiza; repetir sem mudança não grava nada.
    assert publicar("c", {**janeiro, "wdi": "2027-02-03T06:17:40+00:00"}) is True
    final = ler()
    assert publicar("d", {**janeiro, "wdi": "2027-02-03T06:17:40+00:00"}) is False
    assert ler() == final


# ------------------------------------------------ PMB-PUBLICACAO-COORDENADA-01

GRAVAR = RAIZ / ".github/scripts/gravar_main.sh"


def workflow(nome):
    import yaml
    dados = yaml.safe_load((RAIZ / ".github/workflows" / nome).read_text(encoding="utf-8"))
    return dados, dados.get("on", dados.get(True))  # YAML 1.1 lê a chave "on" como True


def test_pc01_c13_um_merge_aciona_um_so_workflow_que_recria_views_e_grava():
    gravadores = []
    for wf in (RAIZ / ".github/workflows").glob("*.yml"):
        dados, gatilhos = workflow(wf.name)
        texto = wf.read_text(encoding="utf-8")
        assert "git push" not in texto, f"{wf.name}: gravação fora do gravar_main.sh"
        for job in dados["jobs"].values():
            for passo in job.get("steps", []):
                if "gravar_main.sh" in str(passo.get("run", "")):
                    assert "refs/heads/main" in str(passo.get("if", "")), wf.name
        if "push" in gatilhos and "gravar_main.sh" in texto:
            gravadores.append(wf.name)
        if "push" in gatilhos and "executar.py --so-views" in texto:
            assert wf.name == "site.yml"
    # diagnostico.yml só reage a mudanças em diagnostico/ e não toca nas views nem no site.
    assert sorted(gravadores) == ["diagnostico.yml", "site.yml"]
    assert workflow("diagnostico.yml")[1]["push"]["paths"] == ["diagnostico/**", ".github/workflows/diagnostico.yml"]
    assert "sql/**" in workflow("site.yml")[1]["push"]["paths"]


def test_pc02_c14_coleta_agendada_e_execucoes_manuais_preservadas():
    dados, gatilhos = workflow("coleta.yml")
    assert gatilhos["schedule"] == [{"cron": "17 6 3 * *"}] and "fontes" in gatilhos["workflow_dispatch"]["inputs"]
    assert "push" not in gatilhos
    site = dados["jobs"]["site"]
    assert site["needs"] == "coleta" and site["uses"] == "./.github/workflows/site.yml"
    assert site["if"] == "success() && github.ref == 'refs/heads/main'"
    assert "workflow_call" in workflow("site.yml")[1]
    # Grupos diferentes: um workflow chamado não pode esperar pelo grupo de quem o chamou.
    assert dados["concurrency"]["group"] == "coleta" != workflow("site.yml")[0]["concurrency"]["group"]
    for nome in ("views.yml", "site.yml", "diagnostico.yml"):
        assert "workflow_dispatch" in workflow(nome)[1], nome
    passos = dados["jobs"]["coleta"]["steps"]
    ordem = ["teste_imutabilidade.py", "python executar.py", "diagnostico.py", "gravar_main.sh"]
    indices = [next(i for i, p in enumerate(passos) if t in str(p.get("run", ""))) for t in ordem]
    assert indices == sorted(indices)


def test_pc03_c17_pages_so_publica_se_a_gravacao_der_certo():
    jobs = workflow("site.yml")[0]["jobs"]
    assert jobs["publicar"]["needs"] == "exportar" and "always" not in jobs["publicar"]["if"]
    passos = jobs["exportar"]["steps"]
    gravar = [p for p in passos if "gravar_main.sh" in str(p.get("run", ""))]
    assert "site/dados" in gravar[0]["run"] and "failure()" not in gravar[0]["if"]
    # Quando algo falha antes, só o manifesto é gravado; os dados do site, nunca.
    assert "failure()" in gravar[1]["if"] and "site/dados" not in gravar[1]["run"]
    assert not any(p.get("continue-on-error") for p in passos)


@pytest.fixture
def repositorios(tmp_path):
    """Uma main remota e dois clones rasos, como os dos executores do GitHub."""
    import shutil
    import subprocess
    if not (shutil.which("git") and shutil.which("bash")):
        pytest.skip("git ou bash indisponível")

    def git(pasta, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=pasta,
                              capture_output=True, text=True, check=True).stdout.strip()

    origem, semente = tmp_path / "origem.git", tmp_path / "semente"
    git(tmp_path, "init", "-q", "--bare", "--initial-branch=main", str(origem))
    git(tmp_path, "clone", "-q", str(origem), str(semente))
    git(semente, "checkout", "-q", "-B", "main")
    (semente / "site/dados").mkdir(parents=True)
    (semente / "manifestos").mkdir()
    (semente / "site/dados/a.json").write_text("antigo")
    (semente / "manifestos/0.jsonl").write_text("0")
    git(semente, "add", ".")
    git(semente, "commit", "-q", "-m", "inicio")
    git(semente, "push", "-q", "origin", "main")
    for nome in ("um", "dois"):
        git(tmp_path, "clone", "-q", "--depth", "1", origem.as_uri(), nome)

    def gravar(nome, *caminhos, ref="refs/heads/main", **ambiente):
        import os
        return subprocess.run(["bash", str(GRAVAR), f"grava {nome}", *caminhos], cwd=tmp_path / nome,
                              capture_output=True, text=True,
                              env={**os.environ, "GITHUB_REF": ref, "ESPERA": "0", **ambiente})

    return {"git": git, "origem": origem, "um": tmp_path / "um", "dois": tmp_path / "dois", "gravar": gravar,
            "ler": lambda arq: git(origem, "show", f"main:{arq}"), "log": lambda: git(origem, "log", "--format=%s", "main")}


def recusar_pushes(r, vezes):
    """O servidor recusa os primeiros pushes, como quando outra gravação chega antes."""
    gancho = r["origem"] / "hooks/pre-receive"
    gancho.write_text(f'#!/bin/sh\nn=$(cat n 2>/dev/null || echo 0); echo $((n+1)) > n; [ "$n" -ge {vezes} ]\n')
    gancho.chmod(0o755)


def test_pc04_c17_gravacoes_simultaneas_ficam_as_duas(repositorios):
    r = repositorios
    (r["um"] / "manifestos/1.jsonl").write_text("1")
    (r["dois"] / "site/dados/a.json").write_text("novo")
    assert r["gravar"]("um", "manifestos").returncode == 0
    assert r["gravar"]("dois", "site/dados", "manifestos").returncode == 0  # a main avançou depois do clone
    assert r["ler"]("manifestos/1.jsonl") == "1" and r["ler"]("site/dados/a.json") == "novo"
    # Sem mudança: sucesso, sem commit novo.
    antes = r["log"]()
    assert "nada a gravar" in r["gravar"]("dois", "site/dados", "inexistente").stdout and r["log"]() == antes


def test_pc05_c17_push_recusado_se_recupera(repositorios):
    r = repositorios
    recusar_pushes(r, 2)
    (r["um"] / "site/dados/a.json").write_text("novo")
    s = r["gravar"]("um", "site/dados")
    assert s.returncode == 0 and "tentativa 3" in s.stdout and s.stdout.count("gravação recusada") == 2
    assert r["ler"]("site/dados/a.json") == "novo" and r["log"]().count("grava um") == 1


def test_pc06_c17_recusa_persistente_falha_e_preserva_a_publicacao(repositorios):
    r = repositorios
    recusar_pushes(r, 5)
    antes = r["log"]()
    (r["um"] / "site/dados/a.json").write_text("novo")
    (r["um"] / "manifestos/1.jsonl").write_text("1")
    assert r["gravar"]("um", "site/dados", "manifestos").returncode == 1
    assert r["log"]() == antes and r["ler"]("site/dados/a.json") == "antigo"
    # Etapa seguinte do site.yml: grava só o manifesto; os dados recusados não vão junto.
    assert r["gravar"]("um", "manifestos").returncode == 0
    assert r["ler"]("manifestos/1.jsonl") == "1" and r["ler"]("site/dados/a.json") == "antigo"


def test_pc07_c17_conflito_falha_sem_sobrescrever_e_fora_da_main_nao_grava(repositorios):
    r = repositorios
    (r["um"] / "site/dados/a.json").write_text("do um")
    (r["dois"] / "site/dados/a.json").write_text("do dois")
    assert r["gravar"]("um", "site/dados").returncode == 0
    s = r["gravar"]("dois", "site/dados")
    assert s.returncode == 1 and "conflito" in s.stdout and r["ler"]("site/dados/a.json") == "do um"
    assert not (r["dois"] / ".git/rebase-merge").exists()
    (r["um"] / "manifestos/2.jsonl").write_text("2")
    assert r["gravar"]("um", "manifestos", ref="refs/heads/outra").returncode == 2
    assert r["log"]().count("grava") == 1


@pytest.mark.parametrize("mudanca", [
    {"bandeira_mil_tpb": None},  # ano novo sem nenhum valor
    {"bandeira_mil_tpb": 0.0},
    {"bandeira_mil_tpb": -1.0},
    {"bandeira_mil_tpb": float("inf")},
    {"bandeira_detalhada": True},
    {"razao_bandeira_propriedade": 0.5},
    {"propria_bandeira_nacional_mil_tpb": 10.0},
])
def test_pc08_c15_ano_novo_vazio_ou_invalido_impede_a_exportacao(mudanca):
    assert erros_bp(linhas_reais() + [ano_novo_so_bandeira()]) == []
    erros = erros_bp(linhas_reais() + [ano_novo_so_bandeira(**mudanca)])
    assert erros and all("BRA 2027" in e for e in erros)


@pytest.mark.parametrize("mudanca", [{"bandeira_mil_tpb": 0.0}, {"razao_bandeira_propriedade": 0.9},
                                     {"razao_bandeira_propriedade": None}, {"bandeira_detalhada": False}])
def test_pc09_c15_campos_derivados_do_historico_conferem(mudanca):
    reais = linhas_reais()
    reais[0].update(mudanca)
    assert erros_bp(reais)


def test_pc10_c15_view_nao_cria_linha_sem_valor():
    sql = (RAIZ / "sql/06_bandeira_vs_propriedade.sql").read_text(encoding="utf-8")
    assert re.search(r"AND COALESCE\(b\.bandeira_mil_tpb, o\.propria_mil_tpb,.*?\) IS NOT NULL;", sql, re.S)


def test_pc11_c16_territorios_com_fonte_oficial():
    js, met = SCRIPTS["app.js"], PAGINAS["metodologia.html"]
    trecho = met[met.index("Territórios no painel 2"):met.index("Correção no painel 2")]
    for termo in ("reportInfo/US.FleetBeneficialOwners", "reportInfo/US.MerchantFleet", "Porto Rico (desde 2021)",
                  "Ilhas Virgens Americanas (desde 2017)", "não tem linha para Guernsey nem Jersey"):
        assert termo in trecho, termo
    assert "não tem linha para Guernsey nem Jersey" in js and "os conta em separado" in js
