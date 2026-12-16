"""Diagnóstico de uma execução da coleta (somente leitura).

Gera diagnosticos/AAAA-MM-DD-HHMM.md com: tabelas e linhas, manifesto por fonte,
falhas, cobertura do WDI, anos por tabela da ANTAQ, colunas das tabelas brutas,
views, ocupação do bucket por pasta e bytes processados pela conta da coleta.
Não publica dados de terceiros: só contagens, nomes de colunas e metadados.
"""
from __future__ import annotations

import datetime as dt
import os
import sys
from pathlib import Path

import yaml
from google.cloud import bigquery, storage

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "coleta"))
from seguro import config_consulta, ident, validar_cfg  # noqa: E402

# Identificadores validados no carregamento; nomes vindos do INFORMATION_SCHEMA
# também passam por ident() antes de entrar em consultas.
CFG = validar_cfg(yaml.safe_load(open(RAIZ / "config.yaml", encoding="utf-8")))
P, D, L = CFG["gcp"]["projeto"], CFG["gcp"]["dataset"], CFG["gcp"]["regiao"]
BQ = bigquery.Client(project=P, location=L)


def tabela_md(linhas: list[dict]) -> str:
    if not linhas:
        return "_(sem linhas)_\n"
    cols = list(linhas[0].keys())
    out = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    for r in linhas:
        out += "| " + " | ".join("" if r[c] is None else str(r[c]).replace("|", "/") for c in cols) + " |\n"
    return out


def consulta(sql: str) -> list[dict]:
    return [dict(r) for r in BQ.query(sql, job_config=config_consulta()).result()]


def secao(titulo: str, func) -> str:
    try:
        return f"## {titulo}\n\n{func()}\n"
    except Exception as e:  # noqa: BLE001
        return f"## {titulo}\n\nERRO: `{str(e)[:400]}`\n"


def tabelas() -> str:
    return tabela_md(consulta(
        f"SELECT table_id, row_count, ROUND(size_bytes/1e6,1) AS mb, "  # nosec B608
        f"TIMESTAMP_MILLIS(last_modified_time) AS modificada FROM `{P}.{D}.__TABLES__` ORDER BY table_id"))


# C05: estados vêm do campo `estado`; registros antigos (sem o campo) são inferidos e marcados como legado.
ESTADO = "COALESCE(estado, IF(sha256 IS NULL, 'FALHA (legado)', 'BAIXADO'))"


def manifesto() -> str:
    return tabela_md(consulta(
        f"SELECT execucao, fonte, {ESTADO} AS estado, COUNT(*) AS registros, "  # nosec B608
        f"ROUND(SUM(SAFE_CAST(bytes AS INT64))/1e6,1) AS mb FROM `{P}.{D}.manifesto` "
        f"GROUP BY 1, 2, 3 ORDER BY 1, 2, 3"))


def falhas() -> str:
    """Só FALHA, PARCIAL e REJEITADA da última execução (SUCESSO e IGNORADA ficam fora)."""
    return tabela_md(consulta(
        f"SELECT fonte, estado_ AS estado, SUBSTR(url,1,100) AS url, SUBSTR(obs,1,200) AS obs FROM ("  # nosec B608
        f"SELECT *, {ESTADO} AS estado_ FROM `{P}.{D}.manifesto` "
        f"WHERE execucao = (SELECT MAX(execucao) FROM `{P}.{D}.manifesto`)) "
        f"WHERE STARTS_WITH(estado_, 'FALHA') OR estado_ IN ('PARCIAL', 'REJEITADA')"))


def estados_ultima() -> str:
    return tabela_md(consulta(
        f"SELECT {ESTADO} AS estado, COUNT(*) AS registros FROM `{P}.{D}.manifesto` "  # nosec B608
        f"WHERE execucao = (SELECT MAX(execucao) FROM `{P}.{D}.manifesto`) GROUP BY 1 ORDER BY 1"))


def arquivos_ok() -> str:
    return tabela_md(consulta(
        f"SELECT fonte, arquivo, ROUND(SAFE_CAST(bytes AS INT64)/1e6,2) AS mb, SUBSTR(obs,1,40) AS obs "  # nosec B608
        f"FROM `{P}.{D}.manifesto` WHERE {ESTADO} = 'BAIXADO' "
        f"AND execucao = (SELECT MAX(execucao) FROM `{P}.{D}.manifesto`) ORDER BY fonte, arquivo"))


def cobertura_wdi() -> str:
    return tabela_md(consulta(
        f"SELECT nome_indicador, COUNT(DISTINCT pais_iso3) AS paises, MIN(ano) AS ini, MAX(ano) AS fim, "  # nosec B608
        f"COUNT(*) AS n, COUNT(*) - COUNT(DISTINCT CONCAT(pais_iso3, CAST(ano AS STRING))) AS duplicatas "
        f"FROM `{P}.{D}.wdi` GROUP BY 1 ORDER BY 1"))


def anos_antaq() -> str:
    tabs = [ident(r["table_name"]) for r in consulta(
        f"SELECT table_name FROM `{P}.{D}.INFORMATION_SCHEMA.COLUMNS` "  # nosec B608
        f"WHERE STARTS_WITH(table_name, 'antaq') AND column_name = 'ano' ORDER BY 1")]
    out = ""
    for t in tabs:
        out += f"### {t}\n\n" + tabela_md(consulta(
            f"SELECT ano, COUNT(*) AS linhas FROM `{P}.{D}.{t}` GROUP BY ano ORDER BY ano")) + "\n"  # nosec B608
    return out or "_(nenhuma tabela da ANTAQ com coluna ano)_\n"


def amostra_categorias() -> str:
    out = ""
    for t, c in [("antaq_carga", "tipo_navegacao"), ("antaq_carga", "sentido")]:
        try:
            out += f"### {t}.{c}\n\n" + tabela_md(consulta(
                f"SELECT {c} AS valor, COUNT(*) AS linhas FROM `{P}.{D}.{t}` GROUP BY 1 ORDER BY 2 DESC LIMIT 20")) + "\n"  # nosec B608
        except Exception as e:  # noqa: BLE001
            out += f"### {t}.{c}\n\nERRO: `{str(e)[:200]}`\n\n"
    try:
        out += "### antaq_carga.vlpesocargabruta (formato dos valores)\n\n" + tabela_md(consulta(
            f"SELECT REGEXP_REPLACE(vlpesocargabruta, r'[0-9]', '9') AS padrao, COUNT(*) AS linhas "  # nosec B608
            f"FROM `{P}.{D}.antaq_carga` GROUP BY 1 ORDER BY 2 DESC LIMIT 15")) + "\n"
    except Exception as e:  # noqa: BLE001
        out += f"ERRO: `{str(e)[:200]}`\n"
    return out


def colunas() -> str:
    linhas = consulta(
        f"SELECT table_name, STRING_AGG(column_name, ', ' ORDER BY ordinal_position) AS colunas "  # nosec B608
        f"FROM `{P}.{D}.INFORMATION_SCHEMA.COLUMNS` "
        f"WHERE REGEXP_CONTAINS(table_name, r'^(unctad|naval|antaq)') GROUP BY 1 ORDER BY 1")
    return "".join(f"- **{r['table_name']}**: {r['colunas']}\n" for r in linhas) or "_(nenhuma)_\n"


def views() -> str:
    return tabela_md(consulta(f"SELECT table_name FROM `{P}.{D}.INFORMATION_SCHEMA.VIEWS` ORDER BY 1"))  # nosec B608


def bucket() -> str:
    cli = storage.Client(project=P)
    tot: dict[str, list[int]] = {}
    for b in cli.list_blobs(CFG["gcp"]["bucket"]):
        partes = b.name.split("/")
        chave = "/".join(partes[:2]) if len(partes) > 2 else partes[0]
        t = tot.setdefault(chave, [0, 0])
        t[0] += 1
        t[1] += b.size or 0
    return tabela_md([{"pasta": k, "objetos": v[0], "mb": round(v[1] / 1e6, 1)} for k, v in sorted(tot.items())])


def custo() -> str:
    return tabela_md(consulta(
        f"SELECT job_type, COUNT(*) AS jobs, ROUND(SUM(total_bytes_processed)/1e9,3) AS gb_processados, "  # nosec B608
        f"ROUND(SUM(total_bytes_billed)/1e9,3) AS gb_faturados FROM `region-{L}`.INFORMATION_SCHEMA.JOBS_BY_USER "
        f"WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY) GROUP BY 1"))


def validar_views() -> str:
    linhas = []
    for r in consulta(f"SELECT table_name FROM `{P}.{D}.INFORMATION_SCHEMA.VIEWS` ORDER BY 1"):  # nosec B608
        v = ident(r["table_name"])
        try:
            n = consulta(f"SELECT COUNT(*) AS n FROM `{P}.{D}.{v}`")[0]["n"]  # nosec B608
            linhas.append({"view": v, "linhas": n, "erro": ""})
        except Exception as e:  # noqa: BLE001
            linhas.append({"view": v, "linhas": None, "erro": str(e)[:150]})
    return tabela_md(linhas)


def categorias_unctad() -> str:
    out = ""
    pedidos = [
        ("unctad_merchantfleet", "shiptype, shiptype_label", "tipos de navio"),
        ("unctad_merchantfleet", "economy, economy_label", "economias (amostra com 'World', 'Total' ou países da comparação)"),
        ("unctad_fleetbeneficialowners", "flagofregistration, flagofregistration_label", "bandeiras (amostra)"),
        ("unctad_fleetbeneficialowners", "beneficialownership, beneficialownership_label", "proprietários (amostra)"),
    ]
    filtro = ("WHERE REGEXP_CONTAINS(LOWER(CONCAT({c})), r'world|total|brazil|united kingdom|united states|japan|china|"
              "other|unknown|developing|developed|europe|asia|america')")
    for t, cols, titulo in pedidos:
        c1 = cols.split(",")[1].strip()
        where = filtro.format(c=c1) if "amostra" in titulo else ""
        try:
            out += f"### {t}: {titulo}\n\n" + tabela_md(consulta(
                f"SELECT {cols}, COUNT(*) AS linhas, MIN(year) AS ini, MAX(year) AS fim "  # nosec B608
                f"FROM `{P}.{D}.{t}` {where} GROUP BY {cols} ORDER BY {cols.split(',')[0]} LIMIT 80")) + "\n"
        except Exception as e:  # noqa: BLE001
            out += f"### {t}: {titulo}\n\nERRO: `{str(e)[:200]}`\n\n"
    try:
        out += "### Unicidade da chave (ano, economia, tipo) na frota por bandeira\n\n" + tabela_md(consulta(
            f"SELECT COUNT(*) AS linhas, COUNT(DISTINCT CONCAT(year,'|',economy,'|',shiptype)) AS chaves "  # nosec B608
            f"FROM `{P}.{D}.unctad_merchantfleet`")) + "\n"
        out += "### Unicidade da chave (ano, bandeira, proprietário) na frota por propriedade\n\n" + tabela_md(consulta(
            f"SELECT COUNT(*) AS linhas, COUNT(DISTINCT CONCAT(year,'|',flagofregistration,'|',beneficialownership)) AS chaves "  # nosec B608
            f"FROM `{P}.{D}.unctad_fleetbeneficialowners`")) + "\n"
        out += "### Valores ausentes e notas (frota por bandeira)\n\n" + tabela_md(consulta(
            f"SELECT thousands_of_dead_weight_tons_missing_value AS ausente_dwt, "  # nosec B608
            f"thousands_of_dead_weight_tons_footnote AS nota_dwt, COUNT(*) AS linhas "
            f"FROM `{P}.{D}.unctad_merchantfleet` GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 15")) + "\n"
    except Exception as e:  # noqa: BLE001
        out += f"ERRO: `{str(e)[:200]}`\n"
    return out


def naval() -> str:
    """Esquema, cobertura e candidatas a chave das tabelas naval_* (carga exploratória)."""
    tabs = consulta(
        f"SELECT table_name, ARRAY_AGG(column_name ORDER BY ordinal_position) AS cols "  # nosec B608
        f"FROM `{P}.{D}.INFORMATION_SCHEMA.COLUMNS` WHERE STARTS_WITH(table_name, 'naval_') "
        f"AND NOT STARTS_WITH(table_name, '_staging') GROUP BY 1 ORDER BY 1")
    out = ""
    for t in tabs:
        nome, cols = ident(t["table_name"]), [ident(c) for c in t["cols"]]
        out += f"### {nome}\n\nColunas ({len(cols)}): {', '.join(cols)}\n\n"
        ano = "year" if "year" in cols else None
        pais = next((c for c in ("ccode", "cowcode", "country_code", "stateabb", "country") if c in cols), None)
        partes = ["COUNT(*) AS linhas"]
        if ano:
            partes += [f"MIN(SAFE_CAST({ano} AS INT64)) AS ano_ini", f"MAX(SAFE_CAST({ano} AS INT64)) AS ano_fim"]
        if pais:
            partes.append(f"COUNT(DISTINCT {pais}) AS paises")
        if ano and pais:
            partes.append(f"COUNT(*) - COUNT(DISTINCT CONCAT({pais}, '|', {ano})) AS duplicatas_pais_ano")
        out += tabela_md(consulta(f"SELECT {', '.join(partes)} FROM `{P}.{D}.{nome}`")) + "\n"  # nosec B608
        if ano and pais in ("ccode", "cowcode"):
            out += "Formato do código de país (amostra):\n\n" + tabela_md(consulta(
                f"SELECT {pais} AS valor, COUNT(*) AS linhas FROM `{P}.{D}.{nome}` GROUP BY 1 ORDER BY 2 DESC LIMIT 5")) + "\n"  # nosec B608
            out += "Países da comparação (COW: 140 Brasil, 200 Reino Unido, 2 EUA, 740 Japão, 710 China):\n\n"
            out += tabela_md(consulta(
                f"SELECT {pais} AS cow, ANY_VALUE(country) AS nome, COUNT(*) AS linhas, "  # nosec B608
                f"MIN(SAFE_CAST(year AS INT64)) AS ini, MAX(SAFE_CAST(year AS INT64)) AS fim, "
                f"COUNTIF(SAFE_CAST(grandtotal_ton AS FLOAT64) = 0) AS anos_tonelagem_zero "
                f"FROM `{P}.{D}.{nome}` WHERE SAFE_CAST(SAFE_CAST({pais} AS FLOAT64) AS INT64) IN (140, 200, 2, 740, 710) "
                f"GROUP BY 1 ORDER BY 1")) + "\n"
        vazios = ", ".join(f"COUNTIF({c} IS NULL OR {c} = '') AS `{c}`" for c in cols[:40])
        out += "Campos vazios (NULL) por coluna:\n\n" + tabela_md(consulta(
            f"SELECT {vazios} FROM `{P}.{D}.{nome}`")) + "\n"  # nosec B608
    return out or "_(nenhuma tabela naval_*)_\n"


def main() -> None:
    agora = dt.datetime.now(dt.timezone.utc)
    corpo = (
        f"# Diagnóstico da coleta — {agora:%Y-%m-%d %H:%M} UTC\n\n"
        f"Gerado pelo workflow `diagnostico.yml` (commit `{os.environ.get('GITHUB_SHA', 'local')[:7]}`). "
        f"Somente leitura; não contém dados de terceiros, só contagens e metadados.\n\n"
        + secao("1. Tabelas", tabelas)
        + secao("2. Manifesto por execução e fonte", manifesto)
        + secao("3. Estados da última execução (contagem)", estados_ultima)
        + secao("3b. Falhas, parciais e rejeições da última execução", falhas)
        + secao("4. Arquivos baixados na última execução", arquivos_ok)
        + secao("5. Cobertura do WDI", cobertura_wdi)
        + secao("6. ANTAQ: linhas por ano", anos_antaq)
        + secao("7. ANTAQ: categorias e formato numérico", amostra_categorias)
        + secao("8. Colunas das tabelas brutas", colunas)
        + secao("9. Views: validação por consulta", validar_views)
        + secao("9b. UNCTAD: categorias, totais e unicidade", categorias_unctad)
        + secao("9c. Base naval (Crisher & Souva): esquema e cobertura", naval)
        + secao("10. Bucket por pasta", bucket)
        + secao("11. BigQuery: jobs da conta da coleta (7 dias)", custo)
    )
    destino = RAIZ / "diagnosticos" / f"{agora:%Y-%m-%d-%H%M}.md"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(corpo, encoding="utf-8")
    print(corpo)


if __name__ == "__main__":
    main()
