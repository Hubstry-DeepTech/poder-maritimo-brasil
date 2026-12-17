"""Verificação da fonte naval sem credenciais (PMB-AUDITORIA-PUBLICA-01, achado 1).

Baixa o Stata original do Power at Sea 2.0 (Harvard Dataverse), confere o SHA-256 com os
manifestos de coleta do repositório e verifica, em todas as linhas, que
    bigship10k + (variável de anfíbios acima de 10 mil t) == bigships10k_grandtotal.
Isso sustenta os rótulos do painel: "contagem-base (sem anfíbios)" e "base + anfíbios".

Uso: python verificar_fonte_naval.py [arquivo.dta]   (sem argumento, baixa da fonte)
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
URL = "https://dataverse.harvard.edu/api/access/datafile/13663192?format=original"
BASE, TOTAL = "bigship10k", "bigships10k_grandtotal"


def hashes_dos_manifestos() -> set[str]:
    hs = set()
    for m in (RAIZ / "manifestos").glob("*.jsonl"):
        for linha in m.read_text(encoding="utf-8").splitlines():
            r = json.loads(linha)
            if "13663192" in (r.get("url") or "") and r.get("sha256"):
                hs.add(r["sha256"])
    return hs


def verificar(df: pd.DataFrame, rotulos: dict) -> tuple[str, list[str]]:
    """Devolve a variável de anfíbios encontrada e a lista de problemas."""
    candidatas = [c for c in df.columns if c not in (BASE, TOTAL) and "10k" in c.lower()
                  and ("amph" in c.lower() or "amph" in (rotulos.get(c) or "").lower())]
    if len(candidatas) != 1:
        return "", [f"variável de anfíbios ambígua ou ausente: {candidatas}"]
    anf = candidatas[0]
    num = df[[BASE, anf, TOTAL]].apply(pd.to_numeric, errors="coerce")
    completas = num.dropna()
    problemas = []
    if len(completas) != len(df):
        problemas.append(f"{len(df) - len(completas)} linhas com valor ausente nas três variáveis")
    diverg = completas[(completas[BASE] + completas[anf]) != completas[TOTAL]]
    if len(diverg):
        problemas.append(f"{len(diverg)} linhas em que base + anfíbios != total")
    return anf, problemas


def main(argv: list[str]) -> int:
    if argv:
        dados = Path(argv[0]).read_bytes()
    else:
        import requests
        r = requests.get(URL, timeout=180)
        r.raise_for_status()
        dados = r.content
    sha = hashlib.sha256(dados).hexdigest()
    problemas = []
    if sha not in hashes_dos_manifestos():
        problemas.append(f"SHA-256 {sha} não consta dos manifestos de coleta (nova edição da fonte?)")
    tmp = Path("_power_at_sea.dta")
    tmp.write_bytes(dados)
    try:
        with pd.io.stata.StataReader(tmp) as leitor:
            rotulos = leitor.variable_labels()
            df = leitor.read(convert_categoricals=False)
    finally:
        tmp.unlink()
    anf, p2 = verificar(df, rotulos)
    problemas += p2
    print(f"::notice title=fonte naval::sha256 {sha}; {len(df)} linhas")
    for v in (BASE, anf, TOTAL):
        if v:
            print(f"::notice title=rótulo Stata {v}::{rotulos.get(v) or '(sem rótulo)'}")
    if anf:
        bra = df[(pd.to_numeric(df['cowcode'], errors='coerce') == 140)
                 & (pd.to_numeric(df['year'], errors='coerce') == 2025)]
        for _, r in bra.iterrows():
            print(f"::notice title=Brasil 2025::{BASE}={r[BASE]} {anf}={r[anf]} {TOTAL}={r[TOTAL]}")
    for p in problemas:
        print(f"::error::{p}")
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
