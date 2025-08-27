/**
 * Google Cloud Function for Market Scanner
 * Runs at 4 AM EST on weekdays via Cloud Scheduler
 */

import axios from 'axios';
import { Logging } from '@google-cloud/logging';

// Initialize logging
const logging = new Logging();
const log = logging.log('market-scanner');

// Configuration
const API_URL = process.env.API_URL || 'https://api.relentless.market';
const API_KEY = process.env.API_KEY || '';
const WEBHOOK_URL = process.env.WEBHOOK_URL || '';

/**
 * Main Cloud Function entry point
 * Triggered by Cloud Scheduler via Pub/Sub at 4 AM EST on weekdays
 */
export const marketScanner = async (pubsubMessage, context) => {
  const startTime = Date.now();
  
  // Log to Cloud Logging
  const metadata = {
    resource: { type: 'cloud_function', labels: { function_name: 'market-scanner' } },
    severity: 'INFO'
  };
  
  await log.write(log.entry(metadata, {
    message: 'Starting market scanner',
    eventId: context.eventId,
    timestamp: context.timestamp
  }));
  
  console.log('Starting pre-market scanner Cloud Function');
  console.log('Event:', JSON.stringify(context));
  
  try {
    // Step 1: Trigger cache refresh
    console.log('Triggering cache refresh...');
    const refreshResponse = await axios.post(
      `${API_URL}/scanner/refresh`,
      {
        trigger: 'cloud_function',
        eventId: context.eventId,
        timestamp: new Date().toISOString()
      },
      {
        headers: {
          'Authorization': `Bearer ${API_KEY}`,
          'Content-Type': 'application/json'
        },
        timeout: 30000
      }
    );
    
    console.log('Cache refresh initiated:', refreshResponse.data);
    
    // Step 2: Wait for cache to populate (with status checks)
    let attempts = 0;
    const maxAttempts = 180; // 30 minutes max
    let cacheReady = false;
    
    while (!cacheReady && attempts < maxAttempts) {
      await delay(10000); // Wait 10 seconds
      
      try {
        const healthResponse = await axios.get(
          `${API_URL}/scanner/health`,
          {
            headers: {
              'Authorization': `Bearer ${API_KEY}`
            },
            timeout: 5000
          }
        );
        
        const health = healthResponse.data;
        console.log(`Cache health check ${attempts + 1}:`, health.message);
        
        if (health.healthy && !health.isPopulating) {
          cacheReady = true;
          console.log('Cache is ready');
        }
      } catch (error) {
        console.warn(`Health check failed (attempt ${attempts + 1}):`, error.message);
      }
      
      attempts++;
    }
    
    if (!cacheReady) {
      throw new Error('Cache population timeout after 30 minutes');
    }
    
    // Step 3: Get scanner results
    console.log('Fetching scanner results...');
    const [filteredResponse, summaryResponse] = await Promise.all([
      axios.get(`${API_URL}/scanner/filtered`, {
        headers: { 'Authorization': `Bearer ${API_KEY}` },
        timeout: 10000
      }),
      axios.get(`${API_URL}/scanner/summary`, {
        headers: { 'Authorization': `Bearer ${API_KEY}` },
        timeout: 10000
      })
    ]);
    
    const filtered = filteredResponse.data;
    const summary = summaryResponse.data;
    
    console.log(`Found ${filtered.count} stocks meeting criteria`);
    console.log(`Top movers: ${summary.data.topMovers?.length || 0}`);
    
    // Step 4: Send notification if configured
    if (WEBHOOK_URL && filtered.count > 0) {
      await sendNotification(filtered, summary);
    }
    
    // Step 5: Log results
    const duration = ((Date.now() - startTime) / 1000).toFixed(2);
    
    await log.write(log.entry({ ...metadata, severity: 'INFO' }, {
      message: 'Market scanner completed',
      duration,
      filteredCount: filtered.count,
      topMoversCount: summary.data.topMovers?.length || 0,
      marketStatus: summary.data.marketStatus
    }));
    
    console.log(`✅ Market scanner completed in ${duration}s`);
    
    return {
      success: true,
      duration,
      filteredCount: filtered.count,
      topMovers: summary.data.topMovers?.slice(0, 5),
      timestamp: new Date().toISOString()
    };
    
  } catch (error) {
    console.error('❌ Error in market scanner:', error);
    
    await log.write(log.entry({ ...metadata, severity: 'ERROR' }, {
      message: 'Market scanner failed',
      error: error.message,
      stack: error.stack
    }));
    
    // Try to send error notification
    if (WEBHOOK_URL) {
      try {
        await sendErrorNotification(error);
      } catch (notifyError) {
        console.error('Failed to send error notification:', notifyError);
      }
    }
    
    throw error;
  }
};

/**
 * Send success notification via webhook
 */
async function sendNotification(filtered, summary) {
  try {
    const topStocks = filtered.stocks.slice(0, 10);
    const topMovers = summary.data.topMovers?.slice(0, 5) || [];
    
    const message = {
      text: `📊 Pre-Market Scanner Results - ${new Date().toLocaleDateString()}`,
      blocks: [
        {
          type: 'section',
          text: {
            type: 'mrkdwn',
            text: `*Found ${filtered.count} stocks meeting criteria*\n` +
                  `Filters: ${filtered.criteria.price_range}, Min gain: ${filtered.criteria.min_gain}, Max float: ${filtered.criteria.max_float}`
          }
        }
      ]
    };
    
    if (topStocks.length > 0) {
      message.blocks.push({
        type: 'section',
        text: {
          type: 'mrkdwn',
          text: '*Top Filtered Stocks:*\n' + topStocks.slice(0, 5).map(s =>
            `• *${s.symbol}* (${s.name}): $${s.currentPrice.toFixed(2)} (${((s.currentPrice - s.previousClose) / s.previousClose * 100).toFixed(2)}%)`
          ).join('\n')
        }
      });
    }
    
    if (topMovers.length > 0) {
      message.blocks.push({
        type: 'section',
        text: {
          type: 'mrkdwn',
          text: '*Top Market Movers:*\n' + topMovers.map(m =>
            `• *${m.symbol}*: ${m.changePercent.toFixed(2)}% ($${m.currentPrice.toFixed(2)})`
          ).join('\n')
        }
      });
    }
    
    // Add link to dashboard
    message.blocks.push({
      type: 'section',
      text: {
        type: 'mrkdwn',
        text: `<https://relentless.market/scanner|View Full Results on Dashboard>`
      }
    });
    
    await axios.post(WEBHOOK_URL, message);
    console.log('Webhook notification sent successfully');
  } catch (error) {
    console.error('Failed to send webhook notification:', error.message);
  }
}

/**
 * Send error notification via webhook
 */
async function sendErrorNotification(error) {
  const message = {
    text: '❌ Market Scanner Error',
    blocks: [
      {
        type: 'section',
        text: {
          type: 'mrkdwn',
          text: `*Market scanner failed at ${new Date().toLocaleString()}*\n` +
                `Error: ${error.message}`
        }
      }
    ]
  };
  
  await axios.post(WEBHOOK_URL, message);
}

/**
 * Utility delay function
 */
function delay(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

// For local testing
if (import.meta.url === `file://${process.argv[1]}`) {
  // Load environment variables for local testing
  import('dotenv').then(dotenv => {
    dotenv.config();
    
    marketScanner(
      { data: Buffer.from('{}').toString('base64') },
      { eventId: 'test-' + Date.now(), timestamp: new Date().toISOString() }
    )
    .then(result => {
      console.log('Test completed:', result);
      process.exit(0);
    })
    .catch(error => {
      console.error('Test failed:', error);
      process.exit(1);
    });
  });
}