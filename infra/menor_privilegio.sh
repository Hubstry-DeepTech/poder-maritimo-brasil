#!/usr/bin/env bash
# Menor privilégio no Google Cloud (PMB-SECURITY-HARDENING-01, S06). Rodar no Cloud Shell.
#
# Sem variáveis: só VERIFICA (somente leitura) e imprime o estado atual.
# Com APLICAR=1: cria a conta exclusiva do CI (só leitura do dataset) e a vincula a
# este repositório. Nada é removido; a troca da conta no workflow de CI é um PR à parte.
#
#   bash infra/menor_privilegio.sh              # verificar
#   APLICAR=1 bash infra/menor_privilegio.sh    # aplicar (decisão do administrador)
set -euo pipefail

PROJETO="innate-gizmo-464917-m6"
DATASET="poder_maritimo"
REPO="Hubstry-DeepTech/poder-maritimo-brasil"
POOL="github"
SA_COLETA="poder-maritimo-coleta@${PROJETO}.iam.gserviceaccount.com"
SA_CI_NOME="poder-maritimo-ci"
SA_CI="${SA_CI_NOME}@${PROJETO}.iam.gserviceaccount.com"
SA_HEX="hex-leitor@${PROJETO}.iam.gserviceaccount.com"
NUM=$(gcloud projects describe "$PROJETO" --format="value(projectNumber)")

echo "== 1. Papéis no projeto das contas do pipeline e da Hex"
gcloud projects get-iam-policy "$PROJETO" --flatten="bindings[].members" \
  --filter="bindings.members:(${SA_COLETA} OR ${SA_CI} OR ${SA_HEX})" \
  --format="table(bindings.role, bindings.members)"

echo "== 2. Acesso ao dataset ${DATASET}"
bq show --format=prettyjson "${PROJETO}:${DATASET}" | python3 -c '
import json, sys
for a in json.load(sys.stdin).get("access", []):
    quem = a.get("userByEmail") or a.get("groupByEmail") or a.get("specialGroup") or a.get("view")
    print("  " + str(a.get("role")) + ": " + str(quem))'

echo "== 3. Quem pode assumir a conta da coleta (federação de identidade)"
gcloud iam service-accounts get-iam-policy "$SA_COLETA" --project "$PROJETO" --format="yaml(bindings)"

echo "== 4. Condição do provedor de identidade do GitHub"
gcloud iam workload-identity-pools providers describe github-oidc --workload-identity-pool "$POOL" \
  --location global --project "$PROJETO" --format="yaml(attributeCondition, attributeMapping)"

echo "== 5. Configuração de logs de auditoria (auditConfigs do projeto)"
gcloud projects get-iam-policy "$PROJETO" --format="yaml(auditConfigs)"

if [ "${APLICAR:-0}" != "1" ]; then
  echo
  echo "Somente verificação. Para criar a conta exclusiva do CI: APLICAR=1 bash infra/menor_privilegio.sh"
  exit 0
fi

echo "== APLICAR: conta exclusiva do CI, só leitura"
gcloud iam service-accounts describe "$SA_CI" --project "$PROJETO" >/dev/null 2>&1 || \
  gcloud iam service-accounts create "$SA_CI_NOME" --project "$PROJETO" \
    --display-name "CI poder marítimo (somente leitura)"

# Executar consultas (inclusive tabelas temporárias de sessão) exige jobUser no projeto.
gcloud projects add-iam-policy-binding "$PROJETO" \
  --member "serviceAccount:$SA_CI" --role roles/bigquery.jobUser --condition=None >/dev/null

# Leitura apenas do dataset do projeto.
TMP=$(mktemp); trap 'rm -f "$TMP"' EXIT
bq show --format=prettyjson "$PROJETO:$DATASET" > "$TMP"
python3 - "$SA_CI" "$TMP" <<'PY'
import json, sys
sa, caminho = sys.argv[1], sys.argv[2]
ds = json.load(open(caminho))
acesso = ds.setdefault("access", [])
if not any(a.get("userByEmail") == sa and a.get("role") == "READER" for a in acesso):
    acesso.append({"role": "READER", "userByEmail": sa})
json.dump(ds, open(caminho, "w"))
PY
bq update --source "$TMP" "$PROJETO:$DATASET" >/dev/null

# Só este repositório pode assumir a conta do CI.
gcloud iam service-accounts add-iam-policy-binding "$SA_CI" --project "$PROJETO" \
  --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/projects/$NUM/locations/global/workloadIdentityPools/$POOL/attribute.repository/$REPO" >/dev/null

echo
echo "Conta do CI criada: $SA_CI"
echo "Próximo passo (PR à parte): trocar GCP_SA_EMAIL do job views-sobre-dados-reais em ci.yml para essa conta."
