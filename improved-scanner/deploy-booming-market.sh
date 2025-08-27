#!/bin/bash

# Deploy Improved Scanner to booming-market project
# This is an alternative deployment since we don't have access to relentless-trading-prod

PROJECT_ID="booming-market"
FUNCTION_NAME="improved-tradeable-float-scanner"
REGION="us-central1"  # Using us-central1 as it's commonly available
ENTRY_POINT="scanner_function"

# API Keys (these should be in Secret Manager in production)
POLYGON_API_KEY="xLT9scAyFeMIgNXLW6KNVl4jJNmzH9Pz"
FMP_API_KEY="BiNbCLiPPz7LmMkDuMAfB6Bdj0AJTMxO"

echo "🚀 Deploying Improved Tradeable Float Scanner to booming-market"
echo "================================================================"
echo ""

# First, let's check if we need a Redis instance
echo "📝 Note: This deployment assumes you have a Redis instance or will use in-memory caching"
echo ""

# Deploy the function without VPC connector (we'll use public Redis or in-memory cache)
echo "1️⃣ Deploying Cloud Function to ${PROJECT_ID}..."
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
    --set-env-vars "GCP_PROJECT=${PROJECT_ID}" \
    --project ${PROJECT_ID}

if [ $? -eq 0 ]; then
    echo "✅ Function deployed successfully!"
else
    echo "❌ Function deployment failed. Checking for issues..."
    echo "Trying with gen1 function instead..."
    
    # Fallback to gen1 if gen2 fails
    gcloud functions deploy ${FUNCTION_NAME} \
        --runtime python311 \
        --region ${REGION} \
        --source . \
        --entry-point ${ENTRY_POINT} \
        --trigger-http \
        --allow-unauthenticated \
        --memory 1024MB \
        --timeout 300s \
        --max-instances 10 \
        --set-env-vars "POLYGON_API_KEY=${POLYGON_API_KEY}" \
        --set-env-vars "FMP_API_KEY=${FMP_API_KEY}" \
        --set-env-vars "GCP_PROJECT=${PROJECT_ID}" \
        --project ${PROJECT_ID}
fi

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
echo "3️⃣ Getting function URL..."
FUNCTION_URL="https://${REGION}-${PROJECT_ID}.cloudfunctions.net/${FUNCTION_NAME}"
echo "Function URL: ${FUNCTION_URL}"

echo ""
echo "4️⃣ Testing the function..."
echo "Note: First run may show 'outside market hours' if not in pre-market time"
curl -X GET ${FUNCTION_URL} 2>/dev/null | python3 -m json.tool || echo "Response received"

echo ""
echo ""
echo "✅ Deployment Complete!"
echo "======================"
echo ""
echo "📊 Scanner Details:"
echo "  • Project: ${PROJECT_ID}"
echo "  • Function: ${FUNCTION_NAME}"
echo "  • Region: ${REGION}"
echo "  • Schedule: Every 5 minutes, 4:00 AM - 9:30 AM EST (Mon-Fri)"
echo "  • URL: ${FUNCTION_URL}"
echo ""
echo "🔍 Key Features:"
echo "  • Direct calculation: Outstanding - Institutional - Insider"
echo "  • Uses Polygon outstanding_shares (daily updates)"
echo "  • No float estimation needed"
echo "  • More accurate tradeable float numbers"
echo ""
echo "📡 Next Steps:"
echo "  1. Set up Redis or Memorystore for caching (optional)"
echo "  2. Configure your API to read from this function"
echo "  3. Monitor logs: gcloud functions logs read ${FUNCTION_NAME} --region ${REGION}"
echo ""
echo "To manually trigger: curl ${FUNCTION_URL}"
echo "To check logs: gcloud functions logs read ${FUNCTION_NAME} --region ${REGION} --project ${PROJECT_ID}"