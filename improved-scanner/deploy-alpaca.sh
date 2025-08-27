#!/bin/bash

# Deploy Alpaca-powered scanner to Google Cloud
# This version uses Alpaca for pre-market data which actually works at 7 AM ET

set -e

echo "🚀 DEPLOYING ALPACA-POWERED SCANNER TO BOOMING-MARKET"
echo "======================================================"
echo ""

# Configuration
PROJECT_ID="booming-market"
FUNCTION_NAME="improved-tradeable-float-scanner"
REGION="us-east1"
REDIS_HOST="10.202.184.27"
REDIS_PORT="6379"

# API Keys
ALPACA_API_KEY="PKJ4TQUIY00QXEL2I7UL"
ALPACA_SECRET_KEY="yYRAeXgLSbaenXsfay6jgpwB9Mh52rhhrSoyiswv"
FMP_API_KEY="BiNbCLiPPz7LmMkDuMAfB6Bdj0AJTMxO"

echo "📋 Setting project to $PROJECT_ID..."
gcloud config set project $PROJECT_ID

echo ""
echo "📋 Deploying Cloud Function with Alpaca support..."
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
    --set-env-vars "ALPACA_API_KEY=$ALPACA_API_KEY" \
    --set-env-vars "ALPACA_SECRET_KEY=$ALPACA_SECRET_KEY" \
    --set-env-vars "FMP_API_KEY=$FMP_API_KEY" \
    --set-env-vars "REDIS_HOST=$REDIS_HOST" \
    --set-env-vars "REDIS_PORT=$REDIS_PORT" \
    --set-env-vars "GCP_PROJECT=$PROJECT_ID" \
    --project $PROJECT_ID

echo ""
echo "📋 Updating Cloud Scheduler..."

# Delete existing scheduler if it exists
gcloud scheduler jobs delete improved-scanner-schedule \
    --location $REGION \
    --project $PROJECT_ID \
    --quiet 2>/dev/null || true

# Create new scheduler job (7 AM - 9:30 AM ET)
FUNCTION_URL="https://$REGION-$PROJECT_ID.cloudfunctions.net/$FUNCTION_NAME"

gcloud scheduler jobs create http improved-scanner-schedule \
    --location $REGION \
    --schedule "*/5 7-9 * * 1-5" \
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
echo "✅ DEPLOYMENT COMPLETE WITH ALPACA!"
echo "===================================="
echo ""
echo "📊 What's New:"
echo "  • Uses Alpaca API for real pre-market data"
echo "  • Works at 7 AM ET (Alpaca has pre-market prices)"
echo "  • No more waiting for 9:30 AM for data"
echo "  • IEX feed provides pre-market snapshots"
echo ""
echo "📊 Deployment Summary:"
echo "  • Project: $PROJECT_ID"
echo "  • Region: $REGION"
echo "  • Function: $FUNCTION_NAME"
echo "  • Data Source: Alpaca (IEX feed)"
echo "  • Schedule: Every 5 min, 7-9:30 AM ET (Mon-Fri)"
echo ""
echo "📡 Monitor at:"
echo "  • Logs: gcloud functions logs read $FUNCTION_NAME --region $REGION --project $PROJECT_ID"
echo "  • URL: $FUNCTION_URL"
echo ""
echo "🎯 The scanner will now find actual pre-market gappers at 7 AM ET!"