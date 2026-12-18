"""Acrescenta cada view aud_* à lista de acessos do dataset de origem e devolve o ETag lido.

Entrada: JSON de `bq show --format=prettyjson`. Saída: corpo do PATCH ({"access": [...]}),
com entradas de view individuais; nunca uma entrada de dataset inteiro.
"""
import json
import sys

caminho, saida, projeto, ds, *views = sys.argv[1:]
d = json.load(open(caminho, encoding="utf-8"))
acesso = d.get("access", [])
existentes = {(a["view"]["datasetId"], a["view"]["tableId"]) for a in acesso if "view" in a}
for v in views:
    if (ds, v) not in existentes:
        acesso.append({"view": {"projectId": projeto, "datasetId": ds, "tableId": v}})
json.dump({"access": acesso}, open(saida, "w", encoding="utf-8"))
print(d["etag"])
