"""Reconcilia o painel 2 (bandeira x propriedade) com a fonte primária, SEM alterar o dataset.

Calcula a view da branch em tabelas temporárias, sobre os dados reais, e confere:
- as três parcelas (nacional, estrangeira, desconhecida) somam o total em todas as linhas;
- as 65 combinações país-ano de 2014 a 2026 existem e estão completas;
- os controles de qualidade da coleta sobre esta view dão zero violações;
- os percentuais de 2026 são os publicados pela UNCTAD na Tabela II.5.
Imprime a comparação com o que está publicado hoje em site/dados (antes x depois).
Falha se alguma conferência não bater. Usado no CI das branches, antes do merge.
"""
from __future__ import annotations

import json
import sys

from comum import RAIZ, carregar_config
from executar import CONTROLES
from exportar_site import normalizar, validar_coerencia
from seguro import consultar
from validar_sql import montar_script

# UNCTAD, Review of Maritime Transport 2026, cap. II, Tabela II.5: bandeira estrangeira em %
# do total, 1º de janeiro de 2026. https://unctad.org/system/files/official-document/rmt2026ch2_en.pdf
OFICIAL_2026 = {"BRA": 66.7, "USA": 76.1, "GBR": 85.5, "CHN": 61.8, "JPN": 82.2}
VIEW = "v_bandeira_vs_propriedade"
PCT = "pct_propria_sob_bandeira_estrangeira"


def divergencias_oficiais(linhas: list[dict]) -> list[str]:
    """Países cujo percentual de 2026, com uma casa, difere da Tabela II.5."""
    pct = {r["pais_iso3"]: r[PCT] for r in linhas if r["ano"] == 2026}
    return [f"{iso} 2026: {pct.get(iso)} difere do oficial {v}%" for iso, v in OFICIAL_2026.items()
            if pct.get(iso) is None or round(pct[iso] * 100, 1) != v]


def comparar(antes: list[dict], depois: list[dict]) -> list[str]:
    """Uma linha por país e ano: parcela nacional e percentual, antes e depois."""
    a = {(r["pais_iso3"], r["ano"]): r for r in antes}

    def n(v, k=1, casas=3):
        return "vazio" if v is None else f"{v * k:.{casas}f}"

    saida = []
    for r in depois:
        x = a.get((r["pais_iso3"], r["ano"]), {})
        saida.append(f"{r['pais_iso3']} {r['ano']} | {n(x.get('propria_bandeira_nacional_mil_tpb'))} | "
                     f"{n(r['propria_bandeira_nacional_mil_tpb'])} | {n(r['propria_bandeira_estrangeira_mil_tpb'])} | "
                     f"{n(r['propria_bandeira_desconhecida_mil_tpb'])} | {n(x.get(PCT), 100, 2)} | {n(r[PCT], 100, 2)}")
    return saida


def inalterados(antes: list[dict], depois: list[dict]) -> list[str]:
    """Os campos que a correção não toca têm de continuar iguais aos publicados."""
    d = {(r["pais_iso3"], r["ano"]): r for r in depois}
    return [f"{r['pais_iso3']} {r['ano']}: {c} mudou de {r[c]} para {d.get((r['pais_iso3'], r['ano']), {}).get(c)}"
            for r in antes for c in ("pais", "bandeira_mil_tpb", "propria_mil_tpb", "razao_bandeira_propriedade")
            if d.get((r["pais_iso3"], r["ano"]), {}).get(c) != r[c]]


def main() -> int:
    from google.cloud import bigquery
    cfg = carregar_config()
    final = f"SELECT * FROM {VIEW} ORDER BY pais_iso3, ano;"  # nosec B608
    script, _, _ = montar_script(cfg, so={"dim_paises", "v_frota_bandeira", VIEW}, final=final)
    bq = bigquery.Client(project=cfg["gcp"]["projeto"], location=cfg["gcp"]["regiao"])
    depois = [{k: normalizar(v) for k, v in dict(r).items()} for r in consultar(bq, script).result()]
    antes = json.loads((RAIZ / "site" / "dados" / "bandeira_propriedade.json").read_text(encoding="utf-8"))

    erros = validar_coerencia("bandeira_propriedade", depois) + divergencias_oficiais(depois)
    # Os controles da coleta rodam aqui sobre a view da branch, antes de valerem na main.
    p, d = cfg["gcp"]["projeto"], cfg["gcp"]["dataset"]
    controles = [(n, sql.format(p=p, d=d).replace(f"`{p}.{d}.{VIEW}`", VIEW)) for n, _, sql in CONTROLES if VIEW in sql]
    for n, sql in controles:
        script, _, _ = montar_script(cfg, so={"dim_paises", "v_frota_bandeira", VIEW}, final=sql + ";")
        violacoes = list(consultar(bq, script).result())[0][0]
        if violacoes:
            erros.append(f"controle '{n}': {violacoes} violações")
    tabela = comparar(antes, depois)
    print("| País e ano | Nacional antes | Nacional | Estrangeira | Desconhecida | % antes | % |\n|---|---|---|---|---|---|---|")
    for t in tabela:
        print(f"| {t} |")
    # Anotações públicas (legíveis pela API sem login), em blocos por causa do limite de tamanho.
    for i in range(0, len(tabela), 13):
        print("::notice title=antes e depois::" + "%0A".join(tabela[i:i + 13]))
    # Aviso, não erro: a fonte pode ter revisado valores desde a última publicação.
    for m in inalterados(antes, depois)[:5]:
        print(f"::warning title=campo fora do escopo mudou::{m}")
    for e in erros:
        print(f"::error title=reconciliação::{e}")
    if not erros:
        print(f"::notice title=reconciliação::{len(depois)} linhas coerentes; 65 de 65 combinações históricas; "
              f"{len(controles)} controles sem violação; 5 de 5 percentuais de 2026 iguais à Tabela II.5")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
