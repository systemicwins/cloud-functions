# Market Scanner Cloud Function

A Google Cloud Function that runs pre-market stock scanning at 4 AM EST on weekdays.

## Features

- **Automated Scheduling**: Runs at 4 AM EST Monday-Friday via Cloud Scheduler
- **Pre-market Gap Detection**: Identifies stocks gapping 5% or more
- **Configurable Filters**: Price range, volume, and gap percentage filters
- **Redis Integration**: Stores results in Redis/Cloud Memorystore
- **Rate Limit Handling**: Respects Alpaca API rate limits
- **Optional Notifications**: Webhook support for Slack/Discord alerts

## Setup Instructions

### Prerequisites

1. Google Cloud Project with billing enabled
2. Alpaca API credentials (paper or live)
3. Redis instance (Cloud Memorystore or external)
4. gcloud CLI installed and authenticated

### 1. Enable Required APIs

```bash
gcloud services enable cloudfunctions.googleapis.com
gcloud services enable cloudscheduler.googleapis.com
gcloud services enable pubsub.googleapis.com
gcloud services enable cloudbuild.googleapis.com
```

### 2. Create Service Account (Optional)

```bash
gcloud iam service-accounts create market-scanner \
  --display-name="Market Scanner Function"

gcloud projects add-iam-policy-binding booming-market \
  --member="serviceAccount:market-scanner@booming-market.iam.gserviceaccount.com" \
  --role="roles/cloudfunctions.invoker"
```

### 3. Set Up Redis (Cloud Memorystore)

```bash
# Create a Memorystore instance
gcloud redis instances create market-scanner-cache \
  --size=1 \
  --region=us-east1 \
  --redis-version=redis_6_x \
  --tier=basic

# Get the IP address
gcloud redis instances describe market-scanner-cache --region=us-east1
```

### 4. Configure Environment Variables

Edit `.env.yaml` with your credentials:

```yaml
ALPACA_API_KEY: "your_api_key"
ALPACA_SECRET_KEY: "your_secret_key"
ALPACA_PAPER: "true"
REDIS_HOST: "10.x.x.x"  # Memorystore IP
REDIS_PORT: "6379"
WEBHOOK_URL: ""  # Optional
```

### 5. Deploy the Function

```bash
# Install dependencies
npm install

# Deploy using the script
./deploy.sh

# Or manually deploy
gcloud functions deploy market-scanner \
  --gen2 \
  --runtime=nodejs20 \
  --region=us-east1 \
  --source=. \
  --entry-point=marketScanner \
  --trigger-topic=market-scanner-trigger \
  --memory=512MB \
  --timeout=540s \
  --env-vars-file=.env.yaml
```

### 6. Set Up Scheduler

The deploy script automatically creates the scheduler, but you can also do it manually:

```bash
gcloud scheduler jobs create pubsub market-scanner-schedule \
  --location=us-east1 \
  --schedule="0 4 * * 1-5" \
  --time-zone="America/New_York" \
  --topic=market-scanner-trigger \
  --message-body='{}'
```

## Testing

### Test the Function Locally

```bash
# Set environment variables
export ALPACA_API_KEY="your_key"
export ALPACA_SECRET_KEY="your_secret"
export REDIS_HOST="localhost"

# Run locally
node index.js
```

### Test the Deployed Function

```bash
# Trigger manually via Pub/Sub
gcloud pubsub topics publish market-scanner-trigger --message='{}'

# Or run the scheduler job manually
gcloud scheduler jobs run market-scanner-schedule --location=us-east1

# View logs
gcloud functions logs read market-scanner --region=us-east1 --limit=50
```

## Monitoring

### View Logs

```bash
# Real-time logs
gcloud functions logs read market-scanner --region=us-east1 --follow

# Last 24 hours
gcloud functions logs read market-scanner \
  --region=us-east1 \
  --start-time="24h ago"
```

### Check Metrics

```bash
# View function metrics in Cloud Console
open https://console.cloud.google.com/functions/details/us-east1/market-scanner?project=booming-market
```

## API Integration

The scanner stores results in Redis with the following keys:

- `stocks:gappers` - Hash of gapping stocks
- `stocks:gappers:timestamp` - Last scan timestamp
- `stocks:gappers:count` - Number of gappers found
- `stocks:scanner:last_run` - Complete scan metadata

Your API can retrieve the results:

```javascript
// In your Node.js API
const gappers = await redis.hgetall('stocks:gappers');
const gappersArray = Object.values(gappers).map(JSON.parse);
```

## Webhook Notifications

To receive notifications, set the `WEBHOOK_URL` in `.env.yaml`:

### Slack Webhook Example
```yaml
WEBHOOK_URL: "https://hooks.slack.com/services/YOUR/WEBHOOK/URL"
```

### Discord Webhook Example
```yaml
WEBHOOK_URL: "https://discord.com/api/webhooks/YOUR/WEBHOOK/URL"
```

The function will send the top 10 gapping stocks when the scan completes.

## Cost Estimation

- **Cloud Functions**: ~$0.50/month (150 invocations × 512MB × 5min)
- **Cloud Scheduler**: Free (< 3 jobs)
- **Pub/Sub**: Free tier covers usage
- **Memorystore**: ~$35/month (1GB basic tier)
- **Total**: ~$35-40/month

## Troubleshooting

### Function Timeout
If the function times out, increase the timeout:
```bash
gcloud functions deploy market-scanner --timeout=900s
```

### Redis Connection Issues
Ensure the function and Memorystore are in the same VPC:
```bash
gcloud functions deploy market-scanner \
  --vpc-connector=projects/booming-market/locations/us-east1/connectors/redis-connector
```

### Rate Limit Errors
Adjust the batch size and delays in the code:
```javascript
const config = {
  batchSize: 50,  // Reduce batch size
  rateLimit: {
    delay: 200,    // Increase delay
    checkInterval: 250
  }
};
```

## Schedule Reference

The cron expression `0 4 * * 1-5` means:
- `0` - 0 minutes (top of the hour)
- `4` - 4 AM
- `*` - Every day of month
- `*` - Every month
- `1-5` - Monday through Friday

Time zone is set to `America/New_York` for EST/EDT.

## Support

For issues or questions:
1. Check Cloud Function logs
2. Verify Redis connectivity
3. Confirm Alpaca API credentials
4. Review rate limit settings