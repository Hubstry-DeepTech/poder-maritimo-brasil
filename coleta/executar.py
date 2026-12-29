"""Ponto de entrada: roda as fontes, aplica as views, executa os controles de qualidade
e grava o manifesto (bucket, BigQuery e pasta manifestos/ do repositório).

Uso:
    python coleta/executar.py                   # todas as fontes ativas
    python coleta/executar.py wdi unctad        # só algumas
    python coleta/executar.py --so-views        # só recria as views e roda os controles
    MODO_LOCAL=1 python coleta/executar.py wdi  # baixa e confere, sem nuvem

Política de saída (documentada em docs/rastreabilidade.md):
    código 1 se alguma fonte pedida e ativa terminar em FALHA, se uma view obrigatória
    falhar ou vier vazia, ou se um controle de qualidade encontrar violação;
    PARCIAL gera aviso e, com `falhar_em_parcial: true` no config, também código 1.
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass

import antaq
import crisher_souva
import unctad
import wdi
from seguro import consultar, ident, tabela_fq, validar_argumentos
from comum import (FALHA, IGNORADA, PARCIAL, RAIZ, RUN_ID, SUCESSO, Manifesto, Resultado,
                   anexar_tabela, carregar_config, enviar_bucket, log, modo_local)

FONTES = {"wdi": wdi, "unctad": unctad, "antaq": antaq, "crisher_souva": crisher_souva}

# Controles de qualidade: cada consulta devolve o número de violações (0 = ok).
CONTROLES = [
    ("wdi: chave (país, indicador, ano) única", "wdi",
     "SELECT COUNT(*) - COUNT(DISTINCT CONCAT(pais_iso3,'|',indicador,'|',CAST(ano AS STRING))) "
     "FROM `{p}.{d}.wdi`"),
    ("unctad_merchantfleet: chave (ano, economia, tipo) única", "unctad",
     "SELECT COUNT(*) - COUNT(DISTINCT CONCAT(year,'|',economy,'|',shiptype)) FROM `{p}.{d}.unctad_merchantfleet`"),
    ("unctad_fleetbeneficialowners: chave (ano, bandeira, proprietário) única", "unctad",
     "SELECT COUNT(*) - COUNT(DISTINCT CONCAT(year,'|',flagofregistration,'|',beneficialownership)) "
     "FROM `{p}.{d}.unctad_fleetbeneficialowners`"),
    ("v_bandeira_vs_propriedade: parcelas presentes, não negativas e dentro do total", "unctad",
     "SELECT COUNTIF(propria_mil_tpb <= 0 OR propria_bandeira_nacional_mil_tpb < 0 "
     "OR propria_bandeira_estrangeira_mil_tpb < 0 OR propria_bandeira_desconhecida_mil_tpb IS NULL "
     "OR propria_bandeira_desconhecida_mil_tpb < -0.01) "
     "FROM `{p}.{d}.v_bandeira_vs_propriedade` WHERE propria_mil_tpb IS NOT NULL"),
    ("v_bandeira_vs_propriedade: frota por bandeira positiva e nenhuma linha vazia", "unctad",
     "SELECT COUNTIF(bandeira_mil_tpb <= 0 OR (bandeira_mil_tpb IS NULL AND propria_mil_tpb IS NULL)) "
     "FROM `{p}.{d}.v_bandeira_vs_propriedade`"),
    ("v_bandeira_vs_propriedade: 65 combinações país-ano de 2014 a 2026 completas", "unctad",
     "SELECT 65 - COUNT(DISTINCT IF(ano BETWEEN 2014 AND 2026 AND propria_bandeira_desconhecida_mil_tpb IS NOT NULL "
     "AND bandeira_mil_tpb IS NOT NULL, CONCAT(pais_iso3,'|',CAST(ano AS STRING)), NULL)) "
     "FROM `{p}.{d}.v_bandeira_vs_propriedade`"),
    ("v_poder_naval: chave (país, ano) única", "crisher_souva",
     "SELECT COUNT(*) - COUNT(DISTINCT CONCAT(pais_iso3,'|',CAST(ano AS STRING))) FROM `{p}.{d}.v_poder_naval`"),
    ("naval: códigos COW ou anos fracionários (rejeitados pela normalização)", "crisher_souva",
     "SELECT COUNTIF(SAFE_CAST(cowcode AS FLOAT64) != TRUNC(SAFE_CAST(cowcode AS FLOAT64)) "
     "OR SAFE_CAST(year AS FLOAT64) != TRUNC(SAFE_CAST(year AS FLOAT64))) "
     "FROM `{p}.{d}.naval_poweratsea_v2_data_1865_2025`"),
    ("v_brasil_navegacao: participações somam 1 por ano e medida", "antaq",
     "SELECT COUNT(*) FROM (SELECT ano, medida, ABS(SUM(participacao) - 1) AS d "
     "FROM `{p}.{d}.v_brasil_navegacao` GROUP BY 1, 2) WHERE d > 1e-6"),
]


@dataclass
class View:
    arquivo: str
    requer: list[str]
    obrigatoria: bool


def ler_cabecalho_view(texto: str) -> tuple[list[str], bool]:
    """Lê as linhas '-- requer: a, b' e '-- obrigatoria: sim|nao' do topo do SQL."""
    requer = []
    m = re.search(r"^--[ \t]*requer:[ \t]*(.*)$", texto, flags=re.M)
    if m:
        requer = [x.strip() for x in m.group(1).split(",") if x.strip()]
    m = re.search(r"^--[ \t]*obrigatoria:[ \t]*(\w+)", texto, flags=re.M)
    obrigatoria = not (m and m.group(1).lower() in ("nao", "não", "false"))
    return requer, obrigatoria


def fontes_ativas(cfg: dict) -> set[str]:
    return {n for n in FONTES if cfg["fontes"][n].get("ativo")}


def aplicar_views(cfg: dict, manifesto: Manifesto) -> list[str]:
    """Cria as views na ordem dos arquivos. Devolve a lista de problemas bloqueantes."""
    problemas = []
    ativas = fontes_ativas(cfg)
    if modo_local():
        return problemas
    from comum import _bq
    bq = _bq(cfg)
    p, d = cfg["gcp"]["projeto"], cfg["gcp"]["dataset"]
    for arq in sorted((RAIZ / "sql").glob("*.sql")):
        texto = arq.read_text(encoding="utf-8")
        requer, obrigatoria = ler_cabecalho_view(texto)
        faltam = [r for r in requer if r not in ativas]
        if faltam:
            manifesto.evento("views", IGNORADA, f"{arq.name}: depende de fonte inativa {faltam}")
            log.info("view %s ignorada (fonte inativa: %s)", arq.name, faltam)
            continue
        sql = texto.replace("${dataset}", d).replace("${projeto}", p)
        try:
            consultar(bq, sql).result()  # SQL versionado no repositório (revisado por PR)
            nome = re.search(r"VIEW\s+`[^`]*\.([^`.]+)`", sql)
            n = None
            if nome:
                n = list(consultar(bq, f"SELECT COUNT(*) AS n FROM {tabela_fq(p, d, nome.group(1))}").result())[0]["n"]  # nosec B608
            manifesto.evento("views", SUCESSO, f"{arq.name}: {n} linhas", linhas=n)
            if obrigatoria and n == 0:
                problemas.append(f"view {arq.name} vazia")
        except Exception as e:  # noqa: BLE001
            manifesto.evento("views", FALHA, f"{arq.name}: {e}")
            log.error("view %s falhou: %s", arq.name, str(e)[:300])
            if obrigatoria:
                problemas.append(f"view {arq.name} falhou")
    return problemas


def rodar_controles(cfg: dict, manifesto: Manifesto) -> list[str]:
    problemas = []
    if modo_local():
        return problemas
    from comum import _bq
    bq = _bq(cfg)
    ativas = fontes_ativas(cfg)
    p, d = cfg["gcp"]["projeto"], cfg["gcp"]["dataset"]
    for nome, requer, sql in CONTROLES:
        if requer not in ativas:
            manifesto.evento("controles", IGNORADA, f"{nome}: fonte {requer} inativa")
            continue
        try:
            v = list(consultar(bq, sql.format(p=p, d=d)).result())[0][0]
            estado = SUCESSO if v == 0 else FALHA
            manifesto.evento("controles", estado, f"{nome}: {v} violações")
            if v:
                problemas.append(f"controle '{nome}': {v} violações")
        except Exception as e:  # noqa: BLE001
            manifesto.evento("controles", FALHA, f"{nome}: {e}")
            problemas.append(f"controle '{nome}' não executou")
    return problemas


def codigo_saida(resultados: list[Resultado], problemas: list[str], falhar_em_parcial: bool) -> int:
    estados = {r.estado for r in resultados}
    if FALHA in estados or problemas:
        return 1
    if falhar_em_parcial and PARCIAL in estados:
        return 1
    return 0


def escopo(cfg: dict, selecionadas: list[str], resultados: list[Resultado]) -> dict[str, list[str]]:
    """R08: distingue escopo original, ativas no config, selecionadas, executadas e bem-sucedidas."""
    return {
        "escopo original": list(FONTES),
        "ativas no config": sorted(fontes_ativas(cfg)),
        "selecionadas nesta execução": selecionadas,
        "executadas": [r.fonte for r in resultados if r.estado != IGNORADA],
        "bem-sucedidas": [r.fonte for r in resultados if r.estado == SUCESSO],
    }


def resumo_md(resultados: list[Resultado], problemas: list[str], codigo: int,
              esc: dict[str, list[str]] | None = None) -> str:
    linhas = [f"## Coleta {RUN_ID}: {'FALHOU' if codigo else 'OK'}", "", "| Fonte | Estado | Detalhes |", "|---|---|---|"]
    for r in resultados:
        linhas.append(f"| {r.fonte} | {r.estado} | {'; '.join(r.detalhes)[:300]} |")
    if esc:
        total = len(esc["escopo original"])
        linhas += ["", "| Escopo | Fontes | Quantidade |", "|---|---|---|"]
        for nome, fontes in esc.items():
            linhas.append(f"| {nome} | {', '.join(fontes) or '-'} | {len(fontes)} de {total} |")
        if len(esc["bem-sucedidas"]) < total:
            linhas += ["", f"Escopo original incompleto: {len(esc['bem-sucedidas'])} de {total} fontes "
                       "bem-sucedidas. O sucesso desta execução não valida o escopo completo."]
    if problemas:
        linhas += ["", "**Problemas bloqueantes:**"] + [f"- {p}" for p in problemas]
    return "\n".join(linhas) + "\n"


def main(argv: list[str]) -> int:
    try:
        validar_argumentos(argv, set(FONTES))
    except ValueError as e:
        print(f"::error::{e}")
        return 2
    cfg = carregar_config()
    manifesto = Manifesto()
    from ambiente import versoes
    v = versoes()
    manifesto.evento("ambiente", SUCESSO, "; ".join(f"{k}={val}" for k, val in v.items()))
    resultados: list[Resultado] = []
    so_views = "--so-views" in argv
    pedidas = [a for a in argv if not a.startswith("--")]
    escolhidas = [] if so_views else (pedidas or list(FONTES))
    if not so_views:
        for nome in escolhidas:
            fonte = cfg["fontes"][nome]
            if not fonte.get("ativo"):
                motivo = fonte.get("bloqueio", "fonte desativada no config.yaml")
                r = Resultado(nome, IGNORADA, [motivo])
                manifesto.evento(nome, IGNORADA, motivo)
                resultados.append(r)
                log.info("fonte %s ignorada: %s", nome, motivo)
                continue
            log.info("=== fonte: %s ===", nome)
            try:
                r = FONTES[nome].coletar(cfg, manifesto)
            except Exception as e:  # noqa: BLE001
                r = Resultado(nome, FALHA, [f"exceção: {e}"])
                manifesto.falha(nome, "", str(e))
            manifesto.evento(nome, r.estado, "; ".join(r.detalhes) or "ok")
            resultados.append(r)
    problemas = aplicar_views(cfg, manifesto)
    problemas += rodar_controles(cfg, manifesto)
    codigo = codigo_saida(resultados, problemas, cfg.get("falhar_em_parcial", False))

    # Manifesto: pasta do repositório (público), bucket e BigQuery.
    caminho = manifesto.salvar(RAIZ / "manifestos" / f"{RUN_ID}.jsonl")
    try:
        uri = enviar_bucket(cfg, caminho, "manifestos")
        anexar_tabela(cfg, [uri], "manifesto", formato="NEWLINE_DELIMITED_JSON", esquema=Manifesto.CAMPOS)
    except Exception as e:  # noqa: BLE001
        log.error("manifesto não gravado na nuvem: %s", e)
        codigo = 1

    md = resumo_md(resultados, problemas, codigo, None if so_views else escopo(cfg, escolhidas, resultados))
    print(md)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(md)
    for r in resultados:
        if r.estado == PARCIAL:
            print(f"::warning::fonte {r.fonte} PARCIAL: {'; '.join(r.detalhes)[:200]}")
    return codigo


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
