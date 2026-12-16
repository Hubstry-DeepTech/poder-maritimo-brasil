#!/usr/bin/env bash
# Configuração única no Google Cloud. Rodar no Cloud Shell, com a conta de administrador.
# Cria: bucket, dataset do BigQuery, conta de serviço da coleta e a federação de
# identidade com o GitHub (sem chave JSON). Dá leitura do dataset à conta da Hex.
# Pode ser rodado de novo sem estragar nada: cada passo verifica se já existe.
set -euo pipefail

PROJETO="innate-gizmo-464917-m6"
REGIAO="southamerica-east1"
BUCKET="hubstry-poder-maritimo-dados"
DATASET="poder_maritimo"
REPO="Hubstry-DeepTech/poder-maritimo-brasil"
SA_NOME="poder-maritimo-coleta"
SA="${SA_NOME}@${PROJETO}.iam.gserviceaccount.com"
SA_HEX="hex-leitor@${PROJETO}.iam.gserviceaccount.com"
POOL="github"
PROVEDOR="github-oidc"

gcloud config set project "$PROJETO" >/dev/null
NUM=$(gcloud projects describe "$PROJETO" --format="value(projectNumber)")

echo "== APIs (só ativa as que faltam; espera e tenta de novo se bater o limite por minuto)"
ATIVAS=$(gcloud services list --enabled --project "$PROJETO" --format="value(config.name)")
FALTAM=""
for api in storage.googleapis.com bigquery.googleapis.com iamcredentials.googleapis.com sts.googleapis.com; do
  grep -qx "$api" <<<"$ATIVAS" || FALTAM="$FALTAM $api"
done
if [ -n "$FALTAM" ]; then
  for tentativa in 1 2 3 4; do
    if gcloud services enable $FALTAM --project "$PROJETO"; then break; fi
    [ "$tentativa" = 4 ] && { echo "Falhou ao ativar:$FALTAM"; exit 1; }
    echo "Limite de requisições; nova tentativa em 70 s..."; sleep 70
  done
else
  echo "todas já ativas"
fi

echo "== Bucket (privado)"
gcloud storage buckets describe "gs://$BUCKET" >/dev/null 2>&1 || \
  gcloud storage buckets create "gs://$BUCKET" --project "$PROJETO" --location "$REGIAO" \
    --uniform-bucket-level-access --public-access-prevention

echo "== Dataset"
bq --location="$REGIAO" show --dataset "$PROJETO:$DATASET" >/dev/null 2>&1 || \
  bq --location="$REGIAO" mk --dataset \
    --description "Poder marítimo: Brasil comparado (Mahan x Richmond). Código: github.com/$REPO" \
    "$PROJETO:$DATASET"

echo "== Conta de serviço da coleta"
gcloud iam service-accounts describe "$SA" --project "$PROJETO" >/dev/null 2>&1 || \
  gcloud iam service-accounts create "$SA_NOME" --project "$PROJETO" \
    --display-name "Coleta poder marítimo (GitHub Actions)"

gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member "serviceAccount:$SA" --role roles/storage.objectAdmin >/dev/null
gcloud projects add-iam-policy-binding "$PROJETO" \
  --member "serviceAccount:$SA" --role roles/bigquery.jobUser --condition=None >/dev/null

# Permissões no dataset: a coleta edita; a Hex só lê.
bq show --format=prettyjson "$PROJETO:$DATASET" > /tmp/ds.json
python3 - "$SA" "$SA_HEX" <<'PY'
import json, sys
sa, hex_ = sys.argv[1], sys.argv[2]
ds = json.load(open("/tmp/ds.json"))
acesso = ds.setdefault("access", [])
def garantir(papel, email):
    if not any(a.get("userByEmail") == email and a.get("role") == papel for a in acesso):
        acesso.append({"role": papel, "userByEmail": email})
garantir("WRITER", sa)
garantir("READER", hex_)
json.dump(ds, open("/tmp/ds.json", "w"))
PY
bq update --source /tmp/ds.json "$PROJETO:$DATASET" >/dev/null

echo "== Federação de identidade com o GitHub (sem chave)"
gcloud iam workload-identity-pools describe "$POOL" --location global --project "$PROJETO" >/dev/null 2>&1 || \
  gcloud iam workload-identity-pools create "$POOL" --location global --project "$PROJETO" \
    --display-name "GitHub Actions"

gcloud iam workload-identity-pools providers describe "$PROVEDOR" --workload-identity-pool "$POOL" \
  --location global --project "$PROJETO" >/dev/null 2>&1 || \
  gcloud iam workload-identity-pools providers create-oidc "$PROVEDOR" \
    --workload-identity-pool "$POOL" --location global --project "$PROJETO" \
    --issuer-uri "https://token.actions.githubusercontent.com" \
    --attribute-mapping "google.subject=assertion.sub,attribute.repository=assertion.repository" \
    --attribute-condition "assertion.repository_owner == 'Hubstry-DeepTech'"

# Só este repositório pode assumir a conta de serviço.
gcloud iam service-accounts add-iam-policy-binding "$SA" --project "$PROJETO" \
  --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/projects/$NUM/locations/global/workloadIdentityPools/$POOL/attribute.repository/$REPO" >/dev/null

echo
echo "=================== COPIE AS DUAS LINHAS ABAIXO PARA O CLAUDE ==================="
echo "GCP_WIF_PROVIDER=projects/$NUM/locations/global/workloadIdentityPools/$POOL/providers/$PROVEDOR"
echo "GCP_SA_EMAIL=$SA"
echo "================================================================================="
