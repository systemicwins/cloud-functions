#!/bin/bash

# CORRECT DEPLOYMENT SCRIPT - Using booming-market (the actual project)
# This is where relentless.market is actually hosted!

set -e

echo "🚀 DEPLOYING IMPROVED SCANNER TO BOOMING-MARKET"
echo "================================================"
echo ""

# CORRECT Configuration - booming-market is the actual project
PROJECT_ID="booming-market"
FUNCTION_NAME="improved-tradeable-float-scanner"
REGION="us-east1"
REDIS_HOST="10.202.184.27"  # This is booming-market-cache
REDIS_PORT="6379"

# API Keys
POLYGON_API_KEY="xLT9scAyFeMIgNXLW6KNVl4jJNmzH9Pz"
FMP_API_KEY="BiNbCLiPPz7LmMkDuMAfB6Bdj0AJTMxO"

echo "📋 Setting project to $PROJECT_ID (the ACTUAL project hosting relentless.market)..."
gcloud config set project $PROJECT_ID

echo ""
echo "📋 Deploying Cloud Function with Redis support..."
cd /Users/alex/relentless/cloud-functions/improved-scanner

gcloud functions deploy $FUNCTION_NAME \
    --gen2 \
    --runtime python311 \
    --region $REGION \
    --source . \
    --entry-point scanner_function \
    --trigger-http \
    --allow-unauthenticated \
    --memory 1GB \
    --timeout 300s \
    --max-instances 10 \
    --min-instances 0 \
    --set-env-vars "POLYGON_API_KEY=$POLYGON_API_KEY" \
    --set-env-vars "FMP_API_KEY=$FMP_API_KEY" \
    --set-env-vars "REDIS_HOST=$REDIS_HOST" \
    --set-env-vars "REDIS_PORT=$REDIS_PORT" \
    --set-env-vars "GCP_PROJECT=$PROJECT_ID" \
    --project $PROJECT_ID

echo ""
echo "📋 Setting up Cloud Scheduler..."

# Delete existing scheduler if it exists
gcloud scheduler jobs delete improved-scanner-schedule \
    --location $REGION \
    --project $PROJECT_ID \
    --quiet 2>/dev/null || true

# Create new scheduler job
FUNCTION_URL="https://$REGION-$PROJECT_ID.cloudfunctions.net/$FUNCTION_NAME"

gcloud scheduler jobs create http improved-scanner-schedule \
    --location $REGION \
    --schedule "*/5 4-9 * * 1-5" \
    --time-zone "America/New_York" \
    --uri "$FUNCTION_URL" \
    --http-method GET \
    --attempt-deadline 300s \
    --project $PROJECT_ID

echo ""
echo "📋 Testing the deployment..."
echo "Function URL: $FUNCTION_URL"
curl -X GET "$FUNCTION_URL" -H "Content-Type: application/json" | python3 -m json.tool || true

echo ""
echo "✅ DEPLOYMENT COMPLETE TO BOOMING-MARKET!"
echo "=========================================="
echo ""
echo "📊 Deployment Summary:"
echo "  • Project: $PROJECT_ID (correct project!)"
echo "  • Region: $REGION"
echo "  • Function: $FUNCTION_NAME"
echo "  • Redis: $REDIS_HOST (booming-market-cache)"
echo "  • API Service: relentless-trading-api"
echo ""
echo "🎯 This is the CORRECT project where relentless.market is hosted!"
echo ""
echo "📡 Monitor at:"
echo "  • Logs: gcloud functions logs read $FUNCTION_NAME --region $REGION --project $PROJECT_ID"
echo "  • URL: $FUNCTION_URL"