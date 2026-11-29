#!/usr/bin/env bash
# Deploy the API to Google Cloud Run (only the api/ folder is uploaded).
#
# Usage (Git Bash / WSL / Mac / Linux):
#   GCP_PROJECT=my-project ALLOWED_ORIGINS=https://my-site.netlify.app ./scripts/deploy_api.sh
#
# Optional variables:
#   GCP_REGION           default: europe-west1
#   CLOUD_RUN_SERVICE    default: nids-api
#   ALLOWED_ORIGIN_REGEX e.g. '^https://.*--my-site\.netlify\.app$'  (lets Netlify PR previews call the API)
set -euo pipefail
cd "$(dirname "$0")/.."

: "${GCP_PROJECT:?Set GCP_PROJECT}"
: "${ALLOWED_ORIGINS:?Set ALLOWED_ORIGINS (comma-separated, no spaces)}"
REGION="${GCP_REGION:-europe-west1}"
SERVICE="${CLOUD_RUN_SERVICE:-nids-api}"

echo "==> Fetching models listed in api/models/manifest.json"
python -m src.core fetch-models

# '^@^' makes '@' the separator between variables, so commas inside a value are safe.
ENV_VARS="^@^ALLOWED_ORIGINS=${ALLOWED_ORIGINS}"
if [ -n "${ALLOWED_ORIGIN_REGEX:-}" ]; then
  ENV_VARS="${ENV_VARS}@ALLOWED_ORIGIN_REGEX=${ALLOWED_ORIGIN_REGEX}"
fi

echo "==> Deploying ${SERVICE} to ${GCP_PROJECT} / ${REGION}"
gcloud run deploy "${SERVICE}" \
  --source api \
  --project "${GCP_PROJECT}" \
  --region "${REGION}" \
  --allow-unauthenticated \
  --memory 1Gi \
  --max-instances 2 \
  --timeout 60 \
  --set-env-vars "${ENV_VARS}"
