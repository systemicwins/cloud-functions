#!/bin/bash

# Deploy Improved Scanner to Google Cloud Functions
# This scanner uses Polygon outstanding_shares directly for accurate tradeable float

PROJECT_ID="relentless-trading-prod"
FUNCTION_NAME="improved-tradeable-float-scanner"
REGION="us-east1"
ENTRY_POINT="scanner_function"

# API Keys (these should be in Secret Manager in production)
POLYGON_API_KEY="xLT9scAyFeMIgNXLW6KNVl4jJNmzH9Pz"
FMP_API_KEY="BiNbCLiPPz7LmMkDuMAfB6Bdj0AJTMxO"
REDIS_HOST="10.202.184.27"

echo "🚀 Deploying Improved Tradeable Float Scanner"
echo "=============================================="
echo ""

# Deploy the function
echo "1️⃣ Deploying Cloud Function..."
gcloud functions deploy ${FUNCTION_NAME} \
    --gen2 \
    --runtime python311 \
    --region ${REGION} \
    --source . \
    --entry-point ${ENTRY_POINT} \
    --trigger-http \
    --allow-unauthenticated \
    --memory 1GB \
    --timeout 300s \
    --max-instances 10 \
    --set-env-vars "POLYGON_API_KEY=${POLYGON_API_KEY}" \
    --set-env-vars "FMP_API_KEY=${FMP_API_KEY}" \
    --set-env-vars "REDIS_HOST=${REDIS_HOST}" \
    --set-env-vars "GCP_PROJECT=${PROJECT_ID}" \
    --vpc-connector "projects/${PROJECT_ID}/locations/${REGION}/connectors/memorystore-connector" \
    --project ${PROJECT_ID}

echo ""
echo "2️⃣ Creating Cloud Scheduler job..."

# Create scheduler to run every 5 minutes during pre-market (4 AM - 9:30 AM EST)
gcloud scheduler jobs create http improved-scanner-schedule \
    --location ${REGION} \
    --schedule "*/5 4-9 * * 1-5" \
    --time-zone "America/New_York" \
    --uri "https://${REGION}-${PROJECT_ID}.cloudfunctions.net/${FUNCTION_NAME}" \
    --http-method GET \
    --project ${PROJECT_ID} \
    2>/dev/null || \
gcloud scheduler jobs update http improved-scanner-schedule \
    --location ${REGION} \
    --schedule "*/5 4-9 * * 1-5" \
    --time-zone "America/New_York" \
    --uri "https://${REGION}-${PROJECT_ID}.cloudfunctions.net/${FUNCTION_NAME}" \
    --http-method GET \
    --project ${PROJECT_ID}

echo ""
echo "3️⃣ Testing the function..."
FUNCTION_URL="https://${REGION}-${PROJECT_ID}.cloudfunctions.net/${FUNCTION_NAME}"
echo "Function URL: ${FUNCTION_URL}"

# Test the function
curl -X GET ${FUNCTION_URL}

echo ""
echo ""
echo "✅ Deployment Complete!"
echo "======================"
echo ""
echo "📊 Scanner Details:"
echo "  • Function: ${FUNCTION_NAME}"
echo "  • Schedule: Every 5 minutes, 4:00 AM - 9:30 AM EST (Mon-Fri)"
echo "  • URL: ${FUNCTION_URL}"
echo ""
echo "🔍 Key Improvements:"
echo "  • Uses Polygon outstanding_shares (daily updates)"
echo "  • Direct calculation: Outstanding - Institutional - Insider"
echo "  • No float estimation needed"
echo "  • More accurate tradeable float numbers"
echo ""
echo "📡 Data Flow:"
echo "  1. Scanner runs every 5 minutes during pre-market"
echo "  2. Stores results in Redis (key: 'gappers:current')"
echo "  3. API serves data from Redis at /gappers endpoint"
echo ""
echo "To manually trigger: curl ${FUNCTION_URL}"
echo "To check logs: gcloud functions logs read ${FUNCTION_NAME} --region ${REGION}"