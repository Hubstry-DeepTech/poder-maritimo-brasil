"""Extrai o SELECT de uma view aud_* com projeto e datasets substituídos (preflight)."""
import re
import sys

caminho, projeto, origem, auditoria = sys.argv[1:]
sql = open(caminho, encoding="utf-8").read()
for nome, valor in (("projeto", projeto), ("dataset_auditoria", auditoria), ("dataset", origem)):
    if not re.fullmatch(r"[a-z0-9_-]+", valor):
        sys.exit(f"identificador inválido: {valor}")
    sql = sql.replace("${" + nome + "}", valor)
corpo = re.split(r"^CREATE OR REPLACE VIEW [^\n]* AS\n", sql, maxsplit=1, flags=re.M)[1]
print(corpo.strip().rstrip(";"))
