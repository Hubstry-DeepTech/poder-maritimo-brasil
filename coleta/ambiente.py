"""Versões efetivamente instaladas (PMB-REPRODUCIBILITY-01, R01).

`python coleta/ambiente.py --verificar` compara o que está instalado com
requirements-lock.txt e falha se houver diferença. Imprime anotações públicas do
GitHub com a versão do Python e das dependências diretas, como evidência.
`versoes()` também alimenta o evento `ambiente` do manifesto de cada execução.
"""
from __future__ import annotations

import platform
import re
import sys
from importlib import metadata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LOCK = RAIZ / "coleta" / "requirements-lock.txt"
DIRETAS = RAIZ / "coleta" / "requirements.txt"
_FIXA = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s;#]+)")


def normalizar(nome: str) -> str:
    return re.sub(r"[-_.]+", "-", nome).lower()


def ler_fixadas(caminho: Path) -> dict[str, str]:
    """Lê `pacote==versão` de um arquivo de requisitos (ignora comentários)."""
    saida = {}
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        m = _FIXA.match(linha.strip())
        if m:
            saida[normalizar(m.group(1))] = m.group(2)
    return saida


def instaladas(nomes) -> dict[str, str | None]:
    saida = {}
    for n in nomes:
        try:
            saida[n] = metadata.version(n)
        except metadata.PackageNotFoundError:
            saida[n] = None
    return saida


def divergencias(esperadas: dict[str, str], reais: dict[str, str | None]) -> list[str]:
    return [f"{n}: esperado {v}, instalado {reais.get(n)}" for n, v in sorted(esperadas.items())
            if reais.get(n) != v]


def versoes() -> dict[str, str]:
    """Python e dependências diretas, para o manifesto."""
    diretas = ler_fixadas(DIRETAS)
    reais = instaladas(diretas)
    return {"python": platform.python_version(), "plataforma": platform.platform(),
            **{n: (reais[n] or "ausente") for n in diretas}}


def main(argv: list[str]) -> int:
    v = versoes()
    print(f"::notice title=ambiente::python {v['python']} | " +
          " | ".join(f"{k}=={val}" for k, val in v.items() if k not in ("python", "plataforma")))
    if "--verificar" in argv:
        lock = ler_fixadas(LOCK)
        erros = divergencias(lock, instaladas(lock))
        if erros:
            for e in erros:
                print(f"::error title=ambiente divergente do lock::{e}")
            return 1
        print(f"::notice title=ambiente::{len(lock)} pacotes conferem com requirements-lock.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
