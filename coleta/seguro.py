"""Controles de segurança do pipeline (PMB-SECURITY-HARDENING-01).

- Identificadores SQL (projeto, dataset, tabela, coluna) não podem ser parametrizados
  no BigQuery; por isso passam por uma lista de padrões permitidos (allowlist) antes
  de entrar em qualquer consulta. Valor fora do padrão levanta ValueError.
- Valores (países, anos, textos) vindos de fora entram só como parâmetros nativos
  do BigQuery (`@nome`), nunca por interpolação.
- Toda consulta tem teto de bytes faturáveis (maximum_bytes_billed).
- Argumentos de linha de comando só são aceitos se estiverem na lista de fontes.
"""
from __future__ import annotations

import re

# Teto por consulta: o dataset inteiro tem dezenas de MB; 5 GB é folga de ~100x
# e impede que um erro de consulta gere custo relevante.
MAX_BYTES_FATURAVEIS = 5 * 1024**3

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_PROJETO = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")
_REGIAO = re.compile(r"^[a-z]+(-[a-z0-9]+)*$")


def ident(nome: str) -> str:
    """Valida um identificador SQL simples (tabela, coluna, dataset)."""
    if not isinstance(nome, str) or not _IDENT.fullmatch(nome):
        raise ValueError(f"identificador SQL inválido: {nome!r}")
    return nome


def projeto(nome: str) -> str:
    if not isinstance(nome, str) or not _PROJETO.fullmatch(nome):
        raise ValueError(f"ID de projeto GCP inválido: {nome!r}")
    return nome


def regiao(nome: str) -> str:
    if not isinstance(nome, str) or not _REGIAO.fullmatch(nome):
        raise ValueError(f"região GCP inválida: {nome!r}")
    return nome


def tabela_fq(p: str, d: str, t: str) -> str:
    """Nome totalmente qualificado entre crases, com as três partes validadas."""
    return f"`{projeto(p)}.{ident(d)}.{ident(t)}`"


def validar_cfg(cfg: dict) -> dict:
    """Valida os identificadores do config.yaml no carregamento."""
    g = cfg["gcp"]
    projeto(g["projeto"])
    ident(g["dataset"])
    regiao(g["regiao"])
    if not re.fullmatch(r"^[a-z0-9][a-z0-9._-]{1,220}[a-z0-9]$", g["bucket"]):
        raise ValueError(f"nome de bucket inválido: {g['bucket']!r}")
    for tabela, chaves in cfg.get("promocao", {}).get("chaves", {}).items():
        ident(tabela)
        for c in chaves:
            ident(c)
    return cfg


def config_consulta(parametros: list | None = None):
    """QueryJobConfig com teto de bytes e parâmetros nativos opcionais."""
    from google.cloud import bigquery
    return bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_FATURAVEIS,
                                   query_parameters=parametros or [])


def consultar(bq, sql: str, parametros: list | None = None):
    """Executa uma consulta com teto de bytes. Usar sempre no lugar de bq.query(sql)."""
    return bq.query(sql, job_config=config_consulta(parametros))


def validar_argumentos(argv: list[str], fontes_permitidas: set[str],
                       opcoes_permitidas: set[str] = frozenset({"--so-views"})) -> list[str]:
    """Aceita só nomes de fonte e opções conhecidas. Levanta ValueError no resto."""
    invalidos = [a for a in argv if a not in fontes_permitidas and a not in opcoes_permitidas]
    if invalidos:
        raise ValueError(f"argumentos não autorizados: {invalidos}")
    return argv
