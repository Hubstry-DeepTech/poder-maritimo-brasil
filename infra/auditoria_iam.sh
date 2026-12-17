#!/usr/bin/env bash
# Acesso de leitura para o pacote privado de auditoria (PMB-PACOTE-AUDITORIA-01).
# Rodar no Cloud Shell, com a sessão do administrador.
#
# Sem variáveis: só VERIFICA (somente leitura): estado do ambiente e PREFLIGHT, um dry run
# (simulação sem custo e sem escrita) do SELECT de cada view aud_*, que confirma no BigQuery
# que todas as tabelas e colunas enumeradas existem.
# Com APLICAR=1: aplica, uma vez, o desenho aprovado:
#   1. dataset poder_maritimo_auditoria (mesma região da origem);
#   2. views aud_* criadas a partir de sql/auditoria/ (colunas de saída enumeradas);
#   0. preflight; qualquer falha aborta antes da primeira escrita;
#   3. cada view aud_* autorizada INDIVIDUALMENTE no dataset de origem (nada de dataset inteiro),
#      por PATCH condicionado ao ETag da lista de acessos (alteração paralela aborta);
#   4. conta pmb-auditoria-leitura, sem chave JSON;
#   5. bigquery.dataViewer na conta, por view aud_* (nível de tabela);
#   6. bigquery.jobUser no projeto (o BigQuery não oferece esse papel por dataset);
#   7. bigquery.metadataViewer só nos objetos de origem auditados (nível de tabela);
#   8. iam.serviceAccountTokenCreator para o administrador, só nessa conta (personificação).
# Nada é removido nem alterado nas contas de coleta, no bucket ou nas tabelas de origem.
# Federação com o GitHub Actions: fora desta rodada.
#
#   bash infra/auditoria_iam.sh              # verificar
#   APLICAR=1 bash infra/auditoria_iam.sh    # aplicar (decisão do administrador)
set -euo pipefail

PROJETO="innate-gizmo-464917-m6"
REGIAO="southamerica-east1"
ORIGEM="poder_maritimo"
AUDITORIA="poder_maritimo_auditoria"
SA_NOME="pmb-auditoria-leitura"
SA="${SA_NOME}@${PROJETO}.iam.gserviceaccount.com"
ADMIN="$(gcloud config get-value account 2>/dev/null)"
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
TABELAS_ORIGEM=(wdi unctad_merchantfleet unctad_fleetbeneficialowners naval_poweratsea_v2_data_1865_2025 manifesto)
VIEWS_ORIGEM=(dim_paises v_painel_paises v_elementos_mahan v_mahan_cobertura v_dependencia_fretes v_frota_bandeira v_bandeira_vs_propriedade v_poder_naval)
mapfile -t VIEWS_AUD < <(grep -ho '\.aud_[a-z0-9_]*`' "$RAIZ"/sql/auditoria/*.sql | tr -d '.`')

preflight() {
  echo "== Preflight: dry run do SELECT de cada view aud_* (projeto ${PROJETO}, região ${REGIAO})"
  local falhas=0 f corpo saida
  for f in "$RAIZ"/sql/auditoria/*.sql; do
    corpo="$(python3 "$RAIZ/infra/corpo_view.py" "$f" "$PROJETO" "$ORIGEM" "$AUDITORIA")"
    if saida="$(bq query --dry_run --use_legacy_sql=false --location="$REGIAO" --project_id="$PROJETO" "$corpo" 2>&1)"; then
      echo "   OK    $(basename "$f"): ${saida##*running this query will process }"
    else
      echo "   FALHA $(basename "$f"): $saida"
      falhas=$((falhas + 1))
    fi
  done
  return "$falhas"
}

echo "== Views aud_* no repositório (${#VIEWS_AUD[@]}): ${VIEWS_AUD[*]}"
echo "== Administrador: ${ADMIN}"

if [[ "${APLICAR:-0}" != "1" ]]; then
  echo "== Verificação (nada é alterado)"
  bq show "${PROJETO}:${AUDITORIA}" >/dev/null 2>&1 && echo "dataset ${AUDITORIA}: existe" || echo "dataset ${AUDITORIA}: não existe"
  gcloud iam service-accounts describe "$SA" --project "$PROJETO" >/dev/null 2>&1 \
    && echo "conta ${SA}: existe" || echo "conta ${SA}: não existe"
  echo "-- views autorizadas no dataset ${ORIGEM}:"
  bq show --format=prettyjson "${PROJETO}:${ORIGEM}" | python3 -c '
import json, sys
for a in json.load(sys.stdin).get("access", []):
    if "view" in a: print("   ", a["view"]["datasetId"] + "." + a["view"]["tableId"])
    if "dataset" in a: print("    DATASET INTEIRO AUTORIZADO:", a["dataset"])'
  if preflight; then echo "Preflight sem falhas."; else echo "Preflight com falhas: corrigir antes de aplicar."; exit 1; fi
  echo "Para aplicar: APLICAR=1 bash infra/auditoria_iam.sh"
  exit 0
fi

preflight || { echo "ABORTADO: preflight com falhas; nada foi escrito."; exit 1; }

echo "== 0. API de credenciais (personificação)"
gcloud services enable iamcredentials.googleapis.com --project "$PROJETO"

echo "== 1. Dataset ${AUDITORIA}"
bq show "${PROJETO}:${AUDITORIA}" >/dev/null 2>&1 || \
  bq --location="$REGIAO" mk --dataset --description "Views autorizadas do pacote de auditoria (somente leitura)" "${PROJETO}:${AUDITORIA}"

echo "== 2. Views aud_* (colunas enumeradas)"
for f in "$RAIZ"/sql/auditoria/*.sql; do
  sed -e "s/\${projeto}/${PROJETO}/g" -e "s/\${dataset}/${ORIGEM}/g" -e "s/\${dataset_auditoria}/${AUDITORIA}/g" "$f" \
    | bq query --use_legacy_sql=false --location="$REGIAO" --quiet >/dev/null
  echo "   $(basename "$f")"
done

echo "== 3. Autorizar cada view aud_* individualmente no dataset ${ORIGEM} (PATCH com If-Match/ETag)"
TMP="$(mktemp -d)"
bq show --format=prettyjson "${PROJETO}:${ORIGEM}" > "$TMP/dataset.json"
ETAG="$(python3 "$RAIZ/infra/acessos_views.py" "$TMP/dataset.json" "$TMP/corpo.json" "$PROJETO" "$AUDITORIA" "${VIEWS_AUD[@]}")"
CODIGO="$(curl -sS -o "$TMP/resposta.json" -w '%{http_code}' -X PATCH \
  -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  -H "If-Match: ${ETAG}" -H "Content-Type: application/json" \
  --data @"$TMP/corpo.json" \
  "https://bigquery.googleapis.com/bigquery/v2/projects/${PROJETO}/datasets/${ORIGEM}")"
rm -rf "$TMP"
case "$CODIGO" in
  200) echo "   lista de acessos atualizada (ETag ${ETAG})" ;;
  412) echo "ABORTADO: a lista de acessos de ${ORIGEM} mudou em paralelo; nada foi sobrescrito. Rode de novo."; exit 1 ;;
  *)   echo "ABORTADO: PATCH devolveu HTTP ${CODIGO}"; exit 1 ;;
esac

echo "== 4. Conta ${SA} (sem chave)"
gcloud iam service-accounts describe "$SA" --project "$PROJETO" >/dev/null 2>&1 || \
  gcloud iam service-accounts create "$SA_NOME" --project "$PROJETO" \
    --display-name "PMB auditoria (somente leitura)"

echo "== 5. Leitura só das views aud_*"
for v in "${VIEWS_AUD[@]}"; do
  bq add-iam-policy-binding --member="serviceAccount:${SA}" --role="roles/bigquery.dataViewer" \
    "${PROJETO}:${AUDITORIA}.${v}" >/dev/null
done

echo "== 6. Executar consultas no projeto"
gcloud projects add-iam-policy-binding "$PROJETO" --member "serviceAccount:${SA}" \
  --role roles/bigquery.jobUser --condition=None >/dev/null

echo "== 7. Metadados só dos objetos de origem auditados"
for o in "${TABELAS_ORIGEM[@]}" "${VIEWS_ORIGEM[@]}"; do
  bq add-iam-policy-binding --member="serviceAccount:${SA}" --role="roles/bigquery.metadataViewer" \
    "${PROJETO}:${ORIGEM}.${o}" >/dev/null
done

echo "== 8. Personificação pelo administrador (${ADMIN})"
gcloud iam service-accounts add-iam-policy-binding "$SA" --project "$PROJETO" \
  --member "user:${ADMIN}" --role roles/iam.serviceAccountTokenCreator >/dev/null

echo "== Pronto. Homologação (alguns minutos depois, para a propagação do IAM):"
echo "   python3 coleta/pacote_auditoria.py --homologar"
