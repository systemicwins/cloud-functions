#!/bin/bash

# Deploy Market Scanner Cloud Function
# This script deploys the function and sets up the scheduler

PROJECT_ID="booming-market"
REGION="us-east1"
FUNCTION_NAME="market-scanner"
TOPIC_NAME="market-scanner-trigger"
SCHEDULE_NAME="market-scanner-schedule"

echo "🚀 Deploying Market Scanner Cloud Function..."

# Set the project
gcloud config set project $PROJECT_ID

# Create Pub/Sub topic if it doesn't exist
echo "Creating Pub/Sub topic..."
gcloud pubsub topics create $TOPIC_NAME 2>/dev/null || echo "Topic already exists"

# Deploy the Cloud Function
echo "Deploying Cloud Function..."
gcloud functions deploy $FUNCTION_NAME \
  --gen2 \
  --runtime=nodejs20 \
  --region=$REGION \
  --source=. \
  --entry-point=marketScanner \
  --trigger-topic=$TOPIC_NAME \
  --memory=512MB \
  --timeout=540s \
  --max-instances=10 \
  --min-instances=0 \
  --env-vars-file=.env.yaml \
  --service-account=market-scanner@$PROJECT_ID.iam.gserviceaccount.com

# Create Cloud Scheduler job
echo "Setting up Cloud Scheduler..."
gcloud scheduler jobs create pubsub $SCHEDULE_NAME \
  --location=$REGION \
  --schedule="0 4 * * 1-5" \
  --time-zone="America/New_York" \
  --topic=$TOPIC_NAME \
  --message-body='{"trigger":"scheduled"}' \
  --description="Trigger market scanner at 4 AM EST on weekdays" \
  2>/dev/null || \
gcloud scheduler jobs update pubsub $SCHEDULE_NAME \
  --location=$REGION \
  --schedule="0 4 * * 1-5" \
  --time-zone="America/New_York" \
  --topic=$TOPIC_NAME \
  --message-body='{"trigger":"scheduled"}'

echo "✅ Deployment complete!"
echo ""
echo "📊 Function Details:"
echo "  - Name: $FUNCTION_NAME"
echo "  - Region: $REGION"
echo "  - Schedule: 4:00 AM EST, Monday-Friday"
echo "  - Topic: $TOPIC_NAME"
echo ""
echo "🔧 Useful commands:"
echo "  - View logs: gcloud functions logs read $FUNCTION_NAME --region=$REGION"
echo "  - Test function: gcloud pubsub topics publish $TOPIC_NAME --message='{}'"
echo "  - Run scheduler job: gcloud scheduler jobs run $SCHEDULE_NAME --location=$REGION"
echo "  - View scheduler: gcloud scheduler jobs describe $SCHEDULE_NAME --location=$REGION"