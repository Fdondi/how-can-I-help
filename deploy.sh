#!/usr/bin/env bash
# Idempotent-ish setup of everything on Azure. Run from the repo root after `az login`.
set -euo pipefail
export MSYS_NO_PATHCONV=1  # Git Bash on Windows would mangle /subscriptions/... ids

RG=rg-how-can-i-help
LOC=${LOC:-switzerlandnorth}
FOUNDRY=${FOUNDRY:-fdondi-foundry}
PROJECT=how-can-i-help
MODEL=${MODEL:-gpt-5.6-luna}
MODEL_VERSION=${MODEL_VERSION:-2026-07-09}
SKU=${SKU:-DataZoneStandard}
CAPACITY=${CAPACITY:-100}    # thousand tokens/minute: also a hard cost cap
APP=${APP:-fdondi-how-can-i-help}
PLAN_SKU=${PLAN_SKU:-F1}     # F1 is free but sleeps; B1 (~CHF 12/month) stays warm
APP_LOC=${APP_LOC:-westeurope}  # this subscription has no App Service quota in switzerlandnorth

az group create -n $RG -l $LOC -o none

# Foundry resource + project + model
az cognitiveservices account create -n $FOUNDRY -g $RG -l $LOC --kind AIServices --sku S0 \
  --custom-domain $FOUNDRY --allow-project-management true --assign-identity --yes -o none
az cognitiveservices account project create -n $FOUNDRY -g $RG --project-name $PROJECT -l $LOC -o none
az cognitiveservices account deployment create -n $FOUNDRY -g $RG --deployment-name $MODEL \
  --model-name $MODEL --model-version $MODEL_VERSION --model-format OpenAI --sku-name $SKU --sku-capacity $CAPACITY -o none

export FOUNDRY_PROJECT_ENDPOINT="https://$FOUNDRY.services.ai.azure.com/api/projects/$PROJECT"
export MODEL_DEPLOYMENT=$MODEL
FOUNDRY_ID=$(az cognitiveservices account show -n $FOUNDRY -g $RG --query id -o tsv)

# You (for scripts and the portal) need "Foundry User" on the Foundry resource
ME=$(az ad signed-in-user show --query id -o tsv)
az role assignment create --assignee-object-id $ME --assignee-principal-type User --role "Foundry User" --scope $FOUNDRY_ID -o none || true

# Web app with managed identity. Calling an agent via the Responses API needs agents/write, so the narrower "Foundry Project Runtime User" is not enough.
az appservice plan create -n $APP-plan -g $RG -l $APP_LOC --is-linux --sku $PLAN_SKU -o none
az webapp show -n $APP -g $RG -o none 2>/dev/null || az webapp create -n $APP -g $RG -p $APP-plan --runtime PYTHON:3.12 -o none
az webapp config set -n $APP -g $RG --startup-file "python -m uvicorn app:app --host 0.0.0.0 --port 8000" -o none
az webapp config appsettings set -n $APP -g $RG -o none --settings \
  FOUNDRY_PROJECT_ENDPOINT=$FOUNDRY_PROJECT_ENDPOINT AGENT_NAME=how-can-i-help SCM_DO_BUILD_DURING_DEPLOYMENT=true
APP_MI=$(az webapp identity assign -n $APP -g $RG --query principalId -o tsv)
az role assignment create --assignee-object-id $APP_MI --assignee-principal-type ServicePrincipal --role "Foundry User" --scope $FOUNDRY_ID -o none || true

echo "FOUNDRY_PROJECT_ENDPOINT=$FOUNDRY_PROJECT_ENDPOINT"
echo "Next: uv run scripts/push_agent.py && uv run scripts/demos.py && APP=$APP RG=$RG ./ship.sh"
