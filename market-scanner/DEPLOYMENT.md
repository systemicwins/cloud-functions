# Market Scanner Cloud Function Deployment Guide

## Quick Start

1. **Configure environment variables**:
   ```bash
   cp .env.yaml.example .env.yaml
   # Edit .env.yaml with your API URL and optional webhook
   ```

2. **Deploy the function**:
   ```bash
   ./deploy.sh
   ```

That's it! The function will run at 4 AM EST on weekdays.

## Manual Deployment Steps

### 1. Enable Required APIs
```bash
gcloud services enable cloudfunctions.googleapis.com
gcloud services enable cloudscheduler.googleapis.com
gcloud services enable pubsub.googleapis.com
gcloud services enable logging.googleapis.com
```

### 2. Create Pub/Sub Topic
```bash
gcloud pubsub topics create market-scanner-trigger
```

### 3. Deploy Cloud Function
```bash
gcloud functions deploy market-scanner \
  --gen2 \
  --runtime=nodejs20 \
  --region=us-east1 \
  --source=. \
  --entry-point=marketScanner \
  --trigger-topic=market-scanner-trigger \
  --memory=256MB \
  --timeout=540s \
  --max-instances=3 \
  --env-vars-file=.env.yaml
```

### 4. Create Cloud Scheduler Job
```bash
gcloud scheduler jobs create pubsub market-scanner-schedule \
  --location=us-east1 \
  --schedule="0 4 * * 1-5" \
  --time-zone="America/New_York" \
  --topic=market-scanner-trigger \
  --message-body='{"trigger":"scheduled"}' \
  --description="Trigger market scanner at 4 AM EST on weekdays"
```

## Configuration

### Environment Variables (.env.yaml)

- `API_URL`: Your Node.js API endpoint (default: https://api.relentless.market)
- `API_KEY`: Optional API authentication key
- `WEBHOOK_URL`: Optional webhook for notifications (Slack/Discord)

### Schedule

The default schedule `0 4 * * 1-5` runs at:
- **4:00 AM EST/EDT**
- **Monday through Friday only**
- Automatically adjusts for daylight saving time

To change the schedule:
```bash
gcloud scheduler jobs update pubsub market-scanner-schedule \
  --location=us-east1 \
  --schedule="NEW_CRON_EXPRESSION"
```

## Testing

### Test Locally
```bash
npm install
node index.js
```

### Test Deployed Function
```bash
# Trigger manually
gcloud pubsub topics publish market-scanner-trigger --message='{}'

# Run scheduler job now
gcloud scheduler jobs run market-scanner-schedule --location=us-east1

# View logs
gcloud functions logs read market-scanner --region=us-east1 --limit=50
```

## Monitoring

### View Logs
```bash
# Stream logs
gcloud functions logs read market-scanner --region=us-east1 --follow

# View specific time range
gcloud functions logs read market-scanner \
  --region=us-east1 \
  --start-time="2024-01-10T04:00:00Z" \
  --end-time="2024-01-10T05:00:00Z"
```

### Cloud Console
- [Functions Dashboard](https://console.cloud.google.com/functions/list?project=relentless-market)
- [Scheduler Jobs](https://console.cloud.google.com/cloudscheduler?project=relentless-market)
- [Logs Explorer](https://console.cloud.google.com/logs/query?project=relentless-market)

## How It Works

1. **Cloud Scheduler** triggers at 4 AM EST on weekdays
2. **Pub/Sub** message sent to trigger topic
3. **Cloud Function** executes:
   - Calls API endpoint `/scanner/refresh` to update cache
   - Monitors cache health until ready
   - Fetches filtered results and summary
   - Sends webhook notification if configured
4. **Results** stored in API's Redis cache
5. **Dashboard** at relentless.market displays results

## Troubleshooting

### Function Not Triggering
- Check scheduler job status: `gcloud scheduler jobs list --location=us-east1`
- Verify Pub/Sub topic exists: `gcloud pubsub topics list`
- Check function deployment: `gcloud functions list --region=us-east1`

### API Connection Issues
- Verify API_URL in .env.yaml
- Check API is accessible: `curl https://api.relentless.market/health`
- Review function logs for errors

### Timeout Issues
- Default timeout is 9 minutes (540s)
- Increase if needed: `--timeout=900s` (max 15 minutes)

## Cost Optimization

Estimated monthly costs:
- **Cloud Functions**: ~$0.50 (22 invocations × 256MB × 5min)
- **Cloud Scheduler**: Free (< 3 jobs)
- **Pub/Sub**: Free tier covers usage
- **Logging**: ~$0.50 (depending on retention)
- **Total**: ~$1-2/month

## Security Notes

- API_KEY is optional but recommended for production
- Webhook URLs should be kept secret
- Function has minimal permissions (only Pub/Sub trigger)
- Logs are retained for 30 days by default