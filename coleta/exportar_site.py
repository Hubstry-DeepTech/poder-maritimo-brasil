"""Exporta os agregados das views para o site estático (PMB-DASHBOARD-01, M04).

- Lê só as views analíticas (nunca tabelas brutas), com teto de bytes por consulta.
- Grava JSON e CSV num diretório temporário e valida antes de publicar.
- Só copia para site/dados/ se todos os conjuntos passarem na validação E o conteúdo
  tiver mudado (hash dos dados): evita exportações duplicadas. Se só as informações das
  fontes mudarem (licença ou data de coleta, por exemplo), regrava apenas o metadados.json.
- A cópia local é sequencial, não atômica. A integridade da publicação vem da ordem do
  workflow: o commit em site/dados/ e a implantação no Pages só rodam se todas as
  etapas anteriores (exportação, validação dos hashes, testes) tiverem sucesso.
- Valores ausentes ficam null (JSON) ou vazios (CSV), nunca zero.
- O site não recebe credenciais nem acesso ao BigQuery: só arquivos estáticos.

Uso:  python coleta/exportar_site.py            (exporta, se houver mudança)
      python coleta/exportar_site.py --validar  (valida site/dados existente, sem nuvem)
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path

from comum import GIT_SHA, RAIZ, RUN_ID, carregar_config, log
from seguro import consultar, ident, tabela_fq, validar_cfg

DESTINO = RAIZ / "site" / "dados"

# nome -> (view, colunas, ordem, filtro, mínimo de linhas)
CONJUNTOS = {
    "frota_bandeira": ("v_frota_bandeira",
                       ["pais_iso3", "pais", "ano", "tipo_navio_cod", "tipo_navio", "total_frota", "mil_tpb",
                        "mil_gt", "navios", "pct_mundo", "nota", "ausencia"],
                       "pais_iso3, ano, tipo_navio_cod", "total_frota OR pais_iso3 = 'BRA'", 200),
    "bandeira_propriedade": ("v_bandeira_vs_propriedade",
                             ["pais_iso3", "pais", "ano", "bandeira_mil_tpb", "propria_mil_tpb",
                              "propria_bandeira_nacional_mil_tpb", "propria_bandeira_estrangeira_mil_tpb",
                              "propria_bandeira_desconhecida_mil_tpb", "bandeira_detalhada",
                              "razao_bandeira_propriedade", "pct_propria_sob_bandeira_estrangeira"],
                             "pais_iso3, ano", None, 65),
    "poder_naval": ("v_poder_naval",
                    ["pais_iso3", "pais", "ano", "tonelagem_total", "participacao_tonelagem_mundial",
                     "navy_strength", "navios_total", "porta_avioes", "encouracados",
                     "submarinos_nucleares_ataque", "submarinos_diesel", "navios_acima_10mil_t",
                     "navios_acima_10mil_t_com_anfibios"],
                    "pais_iso3, ano", None, 700),
    "indicadores": ("v_painel_paises",
                    ["pais_iso3", "pais", "ano", "conectividade_linhas_regulares", "trafego_conteineres_teu",
                     "comercio_pct_pib", "exportacoes_usd", "pib_usd", "transporte_pct_importacoes_servicos",
                     "transporte_pct_exportacoes_servicos", "gasto_militar_pct_pib", "gasto_militar_usd",
                     "populacao", "area_terrestre_km2"],
                    "pais_iso3, ano", None, 300),
    "dependencia_fretes": ("v_dependencia_fretes",
                           ["pais_iso3", "pais", "ano", "transporte_pct_importacoes_servicos",
                            "transporte_pct_exportacoes_servicos", "indice_dependencia"],
                           "pais_iso3, ano", None, 100),
    "mahan_cobertura": ("v_mahan_cobertura", ["ordem", "elemento", "indicadores", "situacao"], "ordem", None, 6),
    "mahan_indicadores": ("v_elementos_mahan",
                          ["nome_indicador", "elemento_mahan", "categoria_complementar", "natureza", "justificativa"],
                          "nome_indicador", None, 5),
}

FONTES = {
    "wdi": {"nome": "Banco Mundial, World Development Indicators", "licenca": "CC BY 4.0",
            "url_licenca": "https://datacatalog.worldbank.org/search/dataset/0037712"},
    # Os indicadores de gasto militar do WDI são do SIPRI e não estão sob CC BY 4.0.
    "sipri": {"nome": "SIPRI Military Expenditure Database (indicadores de gasto militar, via WDI)",
              "licenca": "Termos do SIPRI; uso comercial exige licença",
              "url_licenca": "https://www.sipri.org/about/terms-and-conditions"},
    "unctad": {"nome": "UNCTADstat (Conferência das Nações Unidas sobre Comércio e Desenvolvimento)",
               "licenca": "CC BY 3.0 IGO", "url_licenca": "https://unctadstat.unctad.org/EN/About.html"},
    "crisher_souva": {"nome": "Crisher & Souva, Power at Sea 2.0 (Harvard Dataverse, doi:10.7910/DVN/CW50N0)",
                      "licenca": "CC0 1.0", "url_licenca": "https://doi.org/10.7910/DVN/CW50N0"},
}


AVISO_ANTAQ = "Fonte bloqueada desde 16/12/2026: servidor de download sem resolução de DNS."


def sql_conjunto(p: str, d: str, nome: str) -> str:
    view, colunas, ordem, filtro, _ = CONJUNTOS[nome]
    distinct = "DISTINCT " if nome == "mahan_indicadores" else ""
    where = f" WHERE {filtro}" if filtro else ""
    for c in colunas:
        ident(c)
    return f"SELECT {distinct}{', '.join(colunas)} FROM {tabela_fq(p, d, view)}{where} ORDER BY {ordem}"  # nosec B608


def normalizar(valor):
    """JSON aceita só tipos simples; ausência permanece None (null), nunca zero."""
    if valor is None or isinstance(valor, (bool, int, str)):
        return valor
    if isinstance(valor, float):
        return None if valor != valor else round(valor, 6)  # NaN vira null
    if hasattr(valor, "isoformat"):
        return valor.isoformat()
    return str(valor)


def validar_conjunto(nome: str, linhas: list[dict]) -> list[str]:
    """Erros de validação de um conjunto (lista vazia = válido)."""
    _, colunas, _, _, minimo = CONJUNTOS[nome]
    erros = []
    if len(linhas) < minimo:
        erros.append(f"{nome}: {len(linhas)} linhas, mínimo {minimo}")
    for i, r in enumerate(linhas[:5000]):
        if list(r.keys()) != colunas:
            erros.append(f"{nome}: colunas inesperadas na linha {i}")
            break
    if "pais_iso3" in colunas and "ano" in colunas and nome != "frota_bandeira":
        chaves = [(r["pais_iso3"], r["ano"]) for r in linhas]
        if len(chaves) != len(set(chaves)):
            erros.append(f"{nome}: chave (país, ano) duplicada")
    return erros


# Painel 2: combinações país-ano que a fonte já publicou e que nenhuma exportação pode perder.
# Anos novos entram sem estar aqui; ao fim de cada ano, o limite pode avançar.
COBERTURA_PAINEL_2 = {(iso, ano) for iso in ("BRA", "GBR", "USA", "JPN", "CHN") for ano in range(2014, 2027)}
PRECISAO_TPB = 0.01  # a fonte publica 3 casas; folga para o arredondamento das parcelas


def validar_coerencia(nome: str, linhas: list[dict]) -> list[str]:
    """Confere cobertura e aritmética do conjunto (lista vazia = coerente).

    Painel 2: as 65 combinações históricas têm de existir, sem repetição e com frota por
    bandeira, total e parcelas preenchidos. Em qualquer ano, as parcelas não são negativas e
    somam o total, e o percentual é estrangeira / total, entre 0 e 1. Num ano novo, uma das
    duas frotas pode faltar inteira (a UNCTAD publica as tabelas em datas diferentes), nunca
    as duas. bandeira_detalhada e a razão têm de corresponder aos valores da linha.
    """
    if nome != "bandeira_propriedade":
        return []
    chaves = [(r["pais_iso3"], r["ano"]) for r in linhas]
    erros = [f"{nome}: falta {iso} {ano}" for iso, ano in sorted(COBERTURA_PAINEL_2 - set(chaves))]
    if len(chaves) != len(set(chaves)):
        erros.append(f"{nome}: chave (país, ano) duplicada")
    for r in linhas:
        quem = f"{nome}: {r['pais_iso3']} {r['ano']}"
        historica = (r["pais_iso3"], r["ano"]) in COBERTURA_PAINEL_2
        total = r["propria_mil_tpb"]
        nacional, estrangeira, desconhecida = partes = [
            r[f"propria_bandeira_{c}_mil_tpb"] for c in ("nacional", "estrangeira", "desconhecida")]
        pct = r["pct_propria_sob_bandeira_estrangeira"]
        propria = [total, *partes, pct]
        bandeira, razao = r["bandeira_mil_tpb"], r["razao_bandeira_propriedade"]
        if any(v is not None and not math.isfinite(v) for v in [*propria, bandeira, razao]):
            erros.append(f"{quem}: valor não finito")
            continue
        if bandeira is None:
            if historica:
                erros.append(f"{quem}: frota por bandeira ausente")
        elif bandeira <= 0:
            erros.append(f"{quem}: frota por bandeira com valor inválido")
        if r["bandeira_detalhada"] is not (nacional is not None):
            erros.append(f"{quem}: bandeira_detalhada não corresponde à parcela nacional")
        esperada = bandeira / total if bandeira is not None and total else None
        if (razao is None) != (esperada is None) or (razao is not None and abs(razao - esperada) > 1e-5):
            erros.append(f"{quem}: razão difere de bandeira / total")
        if not historica and all(v is None for v in propria):
            if bandeira is None:
                erros.append(f"{quem}: linha sem nenhum valor")
            continue
        if None in propria:
            erros.append(f"{quem}: total, parcela ou percentual ausente")
        elif total <= 0 or nacional < 0 or estrangeira < 0 or desconhecida < -PRECISAO_TPB:
            erros.append(f"{quem}: total ou parcela com valor inválido")
        elif abs(sum(partes) - total) > PRECISAO_TPB:
            erros.append(f"{quem}: parcelas não fecham com o total")
        elif not 0 <= pct <= 1 or abs(pct - estrangeira / total) > 1e-5:
            erros.append(f"{quem}: percentual fora de 0 a 1 ou diferente de estrangeira / total")
    return erros


def gravar(dir_: Path, nome: str, linhas: list[dict]) -> dict:
    colunas = CONJUNTOS[nome][1]
    j, c = dir_ / f"{nome}.json", dir_ / f"{nome}.csv"
    j.write_text(json.dumps(linhas, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with open(c, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colunas)
        w.writeheader()
        w.writerows({k: ("" if v is None else v) for k, v in r.items()} for r in linhas)
    return {"linhas": len(linhas),
            "sha256_json": hashlib.sha256(j.read_bytes()).hexdigest(),
            "sha256_csv": hashlib.sha256(c.read_bytes()).hexdigest()}


def hash_dados(arquivos: dict[str, dict]) -> str:
    base = json.dumps({k: v["sha256_json"] for k, v in sorted(arquivos.items())}, sort_keys=True)
    return hashlib.sha256(base.encode()).hexdigest()


def publicar(tmp: Path, arquivos: dict, ultima_coleta: str | None,
             coleta_por_fonte: dict[str, str] | None = None) -> bool:
    """Atualiza site/dados se algo mudou. Devolve True se gravou.

    - Dados novos: substitui os conjuntos e os metadados.
    - Dados iguais, informações das fontes novas (licença, nome, aviso) ou coleta mais recente:
      regrava só o metadados.json. Séries, hashes, data e execução da exportação dos dados
      ficam como estão.
    - Nada mudou: não grava nada.
    """
    meta_atual = DESTINO / "metadados.json"
    novo_hash = hash_dados(arquivos)
    coletas = {"ultima_coleta": ultima_coleta, "coleta_por_fonte": coleta_por_fonte or {}}
    if meta_atual.exists():
        try:
            atual = json.loads(meta_atual.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            atual = {}
        if atual.get("hash_dados") == novo_hash:
            informacoes = {"fontes": FONTES, "antaq": AVISO_ANTAQ}
            fontes_iguais = all(atual.get(k) == v for k, v in informacoes.items())
            if fontes_iguais and all(atual.get(k) == v for k, v in coletas.items()):
                log.info("dados, fontes e coletas inalterados (hash %s): nada a publicar", novo_hash[:12])
                return False
            atual.update(coletas)
            if not fontes_iguais:
                atual.update(informacoes, fontes_atualizadas_em=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
            meta_atual.write_text(json.dumps(atual, ensure_ascii=False, indent=1), encoding="utf-8")
            log.info("dados inalterados (hash %s); informações das fontes ou datas de coleta atualizadas", novo_hash[:12])
            return True
    meta = {
        "atualizado_em": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        **coletas,
        "run_id": RUN_ID,
        "git_commit": GIT_SHA,
        "hash_dados": novo_hash,
        "arquivos": arquivos,
        "fontes": FONTES,
        "antaq": AVISO_ANTAQ,
    }
    (tmp / "metadados.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    DESTINO.mkdir(parents=True, exist_ok=True)
    for f in tmp.iterdir():
        shutil.copy2(f, DESTINO / f.name)
    log.info("site/dados atualizado (hash %s)", novo_hash[:12])
    return True


def validar_publicado() -> list[str]:
    """Valida o conteúdo já publicado em site/dados (sem nuvem)."""
    # Valida hashes, linhas mínimas e chaves. Colunas: estáveis entre linhas e contidas no
    # conjunto esperado; uma publicação anterior a uma coluna nova continua válida até a
    # próxima exportação (que exige todas as colunas, em validar_conjunto).
    erros = []
    meta = json.loads((DESTINO / "metadados.json").read_text(encoding="utf-8"))
    for nome, info in meta["arquivos"].items():
        j = DESTINO / f"{nome}.json"
        if hashlib.sha256(j.read_bytes()).hexdigest() != info["sha256_json"]:
            erros.append(f"{nome}.json não confere com o hash do metadados")
        linhas = json.loads(j.read_text(encoding="utf-8"))
        esperadas = CONJUNTOS[nome][1]
        cols = list(linhas[0].keys()) if linhas else []
        if any(list(r.keys()) != cols for r in linhas) or not set(cols) <= set(esperadas):
            erros.append(f"{nome}: colunas inconsistentes ou inesperadas")
        compat = [{c: r.get(c) for c in esperadas} for r in linhas]
        erros += [e for e in validar_conjunto(nome, compat) if "colunas" not in e]
        if set(cols) == set(esperadas):
            erros += validar_coerencia(nome, linhas)
    return erros


def main(argv: list[str]) -> int:
    if "--validar" in argv:
        erros = validar_publicado()
        for e in erros:
            print(f"::error::{e}")
        return 1 if erros else 0
    from comum import _bq
    cfg = validar_cfg(carregar_config())
    p, d = cfg["gcp"]["projeto"], cfg["gcp"]["dataset"]
    bq = _bq(cfg)
    arquivos, erros = {}, []
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        for nome in CONJUNTOS:
            linhas = [{k: normalizar(v) for k, v in dict(r).items()}
                      for r in consultar(bq, sql_conjunto(p, d, nome)).result()]
            e = validar_conjunto(nome, linhas) or validar_coerencia(nome, linhas)
            if e:
                erros += e
                continue
            arquivos[nome] = gravar(tmp, nome, linhas)
        if erros:
            for e in erros:
                print(f"::error title=exportação rejeitada::{e}")
            print("::warning::site/dados mantido na última publicação válida")
            return 1
        coletas = {r["fonte"]: normalizar(r["e"]) for r in consultar(
            bq, f"SELECT fonte, MAX(execucao) AS e FROM {tabela_fq(p, d, 'manifesto')} "  # nosec B608
                "WHERE fonte IN ('wdi','unctad','crisher_souva') AND estado = 'SUCESSO' GROUP BY fonte ORDER BY fonte").result()}
        publicado = publicar(tmp, arquivos, max(coletas.values(), default=None), coletas)
    print(f"::notice title=exportação::{'publicada' if publicado else 'sem mudanças'}; "
          + "; ".join(f"{k}: {v['linhas']} linhas" for k, v in arquivos.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
