#!/bin/bash

# COMPLETE DEPLOYMENT SCRIPT FOR RELENTLESS-TRADING-PROD
# This includes Redis at 10.202.184.27 in us-east1

set -e  # Exit on error

echo "🚀 DEPLOYING IMPROVED SCANNER TO RELENTLESS-TRADING-PROD"
echo "=========================================================="
echo ""

# Configuration
PROJECT_ID="relentless-trading-prod"
FUNCTION_NAME="improved-tradeable-float-scanner"
REGION="us-east1"
REDIS_HOST="10.202.184.27"
REDIS_PORT="6379"

# API Keys
POLYGON_API_KEY="xLT9scAyFeMIgNXLW6KNVl4jJNmzH9Pz"
FMP_API_KEY="BiNbCLiPPz7LmMkDuMAfB6Bdj0AJTMxO"

# Step 1: Ensure you're authenticated with the right account
echo "📋 Step 1: Checking authentication..."
CURRENT_ACCOUNT=$(gcloud auth list --filter=status:ACTIVE --format="value(account)")
echo "Current account: $CURRENT_ACCOUNT"

# Check if we have access to the project
echo "Checking project access..."
if gcloud projects describe $PROJECT_ID &>/dev/null; then
    echo "✅ Access confirmed to $PROJECT_ID"
else
    echo "❌ ERROR: No access to $PROJECT_ID"
    echo ""
    echo "To fix this, you need someone with Owner/Editor access to run:"
    echo "  gcloud projects add-iam-policy-binding $PROJECT_ID \\"
    echo "    --member=\"user:$CURRENT_ACCOUNT\" \\"
    echo "    --role=\"roles/cloudfunctions.developer\""
    echo ""
    echo "  gcloud projects add-iam-policy-binding $PROJECT_ID \\"
    echo "    --member=\"user:$CURRENT_ACCOUNT\" \\"
    echo "    --role=\"roles/cloudscheduler.admin\""
    exit 1
fi

# Step 2: Set project
echo ""
echo "📋 Step 2: Setting project to $PROJECT_ID..."
gcloud config set project $PROJECT_ID

# Step 3: Deploy the Cloud Function with Redis
echo ""
echo "📋 Step 3: Deploying Cloud Function with Redis support..."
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
    --vpc-connector "projects/$PROJECT_ID/locations/$REGION/connectors/memorystore-connector" \
    --project $PROJECT_ID

if [ $? -ne 0 ]; then
    echo "⚠️  VPC connector might not exist. Trying without VPC connector..."
    echo "Note: Function will use public Redis endpoint"
    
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
fi

# Step 4: Create or update Cloud Scheduler
echo ""
echo "📋 Step 4: Setting up Cloud Scheduler..."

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

# Step 5: Test the function
echo ""
echo "📋 Step 5: Testing the deployment..."
echo "Function URL: $FUNCTION_URL"
echo ""

echo "Testing function (may show 'outside market hours' if not in pre-market)..."
curl -X GET "$FUNCTION_URL" -H "Content-Type: application/json" | python3 -m json.tool || true

# Step 6: Verify Redis connectivity
echo ""
echo "📋 Step 6: Checking logs for Redis connectivity..."
sleep 5
gcloud functions logs read $FUNCTION_NAME \
    --region $REGION \
    --limit 20 \
    --project $PROJECT_ID

echo ""
echo "✅ DEPLOYMENT COMPLETE!"
echo "======================="
echo ""
echo "📊 Deployment Summary:"
echo "  • Project: $PROJECT_ID"
echo "  • Region: $REGION"
echo "  • Function: $FUNCTION_NAME"
echo "  • Redis: $REDIS_HOST:$REDIS_PORT"
echo "  • Schedule: Every 5 min, 4-9:30 AM EST (Mon-Fri)"
echo ""
echo "🔍 What's New:"
echo "  • Formula: Tradeable Float = Polygon Outstanding - Institutional - Insider"
echo "  • No float estimation (direct calculation)"
echo "  • Uses Polygon's daily outstanding_shares"
echo "  • Stores results in Redis key: 'gappers:current'"
echo ""
echo "📡 Monitoring:"
echo "  • Logs: gcloud functions logs read $FUNCTION_NAME --region $REGION"
echo "  • URL: $FUNCTION_URL"
echo "  • Manually trigger: curl $FUNCTION_URL"
echo ""
echo "🔄 The scanner will:"
echo "  1. Run every 5 minutes during pre-market"
echo "  2. Store results in Redis at $REDIS_HOST"
echo "  3. API reads from Redis key 'gappers:current'"
echo "  4. Client displays improved tradeable float data"