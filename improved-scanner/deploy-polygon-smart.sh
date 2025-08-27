#!/bin/bash

# Deploy Smart Polygon Scanner to Google Cloud
# Efficient pre-market scanner that actually works at 7 AM ET

set -e

echo "🚀 DEPLOYING SMART POLYGON SCANNER TO BOOMING-MARKET"
echo "===================================================="
echo ""

# Configuration
PROJECT_ID="booming-market"
FUNCTION_NAME="improved-tradeable-float-scanner"
REGION="us-east1"
REDIS_HOST="10.202.184.27"
REDIS_PORT="6379"

# API Keys
POLYGON_API_KEY="L9LXhpfjjRZKpWA_y6CIy_f0cpjvfuT3"
FMP_API_KEY="BiNbCLiPPz7LmMkDuMAfB6Bdj0AJTMxO"

echo "📋 Setting project to $PROJECT_ID..."
gcloud config set project $PROJECT_ID

echo ""
echo "📋 Deploying Cloud Function with Smart Polygon strategy..."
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
echo "✅ DEPLOYMENT COMPLETE - SMART POLYGON SCANNER!"
echo "=============================================="
echo ""
echo "📊 What's New:"
echo "  • Uses Polygon efficiently (checks ~200 stocks)"
echo "  • Focuses on likely movers (gainers + common gappers)"
echo "  • Gets real pre-market prices from minute bars"
echo "  • Caches ownership data in Redis for speed"
echo ""
echo "📊 Deployment Summary:"
echo "  • Project: $PROJECT_ID"
echo "  • Region: $REGION"
echo "  • Function: $FUNCTION_NAME"
echo "  • Data Source: Polygon (smart strategy)"
echo "  • Schedule: Every 5 min, 7-9:30 AM ET (Mon-Fri)"
echo ""
echo "🎯 The scanner will efficiently find pre-market gappers at 7 AM ET!"