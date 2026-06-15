# Sub-Skill: Observability Bootstrapper

## Purpose
Install the minimum viable monitoring so you know when your app is broken
BEFORE your users tell you. Designed for vibe coders — no Datadog, no Grafana,
no DevOps PhD required.

---

## The Three Pillars (Simplified)

```
LOGS    → What happened? (event record)
METRICS → How is it performing? (numbers over time)
ALERTS  → Wake me up when it's broken (notification)
```

For a vibe-coded app, you need all three but in their simplest form.

---

## Tier 1: Minimum Viable Logging (Day 1)

### 1.1 Structured Logging

Replace `console.log('user logged in')` with structured JSON logs:

```javascript
// logging.js — simple structured logger
const log = {
  info: (event, data = {}) => {
    console.log(JSON.stringify({
      level: 'info',
      event,
      timestamp: new Date().toISOString(),
      ...data
    }))
  },
  error: (event, error, data = {}) => {
    console.error(JSON.stringify({
      level: 'error',
      event,
      message: error.message,
      stack: error.stack,
      timestamp: new Date().toISOString(),
      ...data
    }))
  },
  warn: (event, data = {}) => {
    console.warn(JSON.stringify({
      level: 'warn',
      event,
      timestamp: new Date().toISOString(),
      ...data
    }))
  }
}

export default log
```

```javascript
// Usage — meaningful events, not noise
log.info('user.signup', { userId: user.id, email: user.email, plan: 'free' })
log.info('payment.completed', { userId, amount, currency, plan })
log.error('database.query_failed', error, { query: 'getUserById', userId })
log.warn('rate_limit.exceeded', { ip, endpoint, requestCount })
```

### 1.2 Request Logging Middleware

```javascript
// Log every request with timing
app.use((req, res, next) => {
  const start = Date.now()
  res.on('finish', () => {
    const duration = Date.now() - start
    const level = res.statusCode >= 500 ? 'error' : 'info'
    log[level]('http.request', {
      method: req.method,
      path: req.path,
      status: res.statusCode,
      duration_ms: duration,
      user_agent: req.headers['user-agent']?.substring(0, 100),
      ip: req.ip,
    })
  })
  next()
})
```

### 1.3 Error Tracking with Sentry (Free Tier is Enough)

Sentry catches unhandled errors, groups duplicates, shows the stack trace.
Free tier: 5,000 errors/month — enough for most apps.

```bash
npm install @sentry/node @sentry/profiling-node
```

```javascript
// sentry.js — initialize before anything else
import * as Sentry from '@sentry/node'

Sentry.init({
  dsn: process.env.SENTRY_DSN,
  environment: process.env.NODE_ENV,
  tracesSampleRate: 0.1, // Only trace 10% of requests (keeps quota down)
})

// In Express:
app.use(Sentry.expressErrorHandler()) // Put AFTER all routes

// Manual capture when needed:
try {
  await riskyOperation()
} catch (error) {
  Sentry.captureException(error, { extra: { userId, context } })
  throw error
}
```

Python equivalent:
```python
import sentry_sdk
sentry_sdk.init(
    dsn=os.environ["SENTRY_DSN"],
    environment=os.environ.get("APP_ENV", "production"),
    traces_sample_rate=0.1,
)
```

---

## Tier 2: Uptime Monitoring (Day 1)

### 2.1 External Uptime Check

Your app cannot monitor itself if it's down. Use an external service.

**Free options**:
- **Better Uptime** (free: 10 monitors, 3-min intervals)
- **UptimeRobot** (free: 50 monitors, 5-min intervals)
- **Freshping** (free: 50 monitors, 1-min intervals)

Setup:
1. Create account at one of the above
2. Add monitor: your domain + `/health` endpoint
3. Add alert: email + optionally Slack/Discord
4. Set alert threshold: 2 consecutive failures before alerting

**What to monitor**:
```
https://yourdomain.com/health        ← Main app
https://api.yourdomain.com/health    ← API if separate
https://yourdomain.com/api/auth/...  ← Most critical user flow
```

### 2.2 Health Check Endpoint (Required for Monitoring)

```javascript
// /health endpoint — the single most important endpoint in production
app.get('/health', async (req, res) => {
  const checks = {}
  let allHealthy = true

  // Check database
  try {
    await db.query('SELECT 1')
    checks.database = 'ok'
  } catch (e) {
    checks.database = 'error: ' + e.message
    allHealthy = false
  }

  // Check Redis (if using)
  if (redis) {
    try {
      await redis.ping()
      checks.redis = 'ok'
    } catch (e) {
      checks.redis = 'error: ' + e.message
      allHealthy = false
    }
  }

  // Check external API dependency (if critical)
  // Note: Only check if your app cannot function without it

  const status = allHealthy ? 200 : 503
  res.status(status).json({
    status: allHealthy ? 'ok' : 'degraded',
    checks,
    uptime: process.uptime(),
    timestamp: new Date().toISOString(),
  })
})
```

---

## Tier 3: Performance Monitoring

### 3.1 Slow Query Detection

```javascript
// PostgreSQL slow query logging
// In connection pool setup:
const pool = new Pool({
  ...connectionConfig,
  log: (msg) => {
    if (msg.duration > 1000) { // Queries taking > 1 second
      log.warn('database.slow_query', {
        query: msg.query,
        duration_ms: msg.duration,
      })
    }
  }
})
```

### 3.2 Response Time Tracking

```javascript
// Track slow requests
app.use((req, res, next) => {
  const start = Date.now()
  res.on('finish', () => {
    const duration = Date.now() - start
    if (duration > 3000) { // Requests taking > 3 seconds
      log.warn('http.slow_request', {
        method: req.method,
        path: req.path,
        duration_ms: duration,
      })
    }
  })
  next()
})
```

### 3.3 Memory Monitoring

```javascript
// Log memory usage every 5 minutes
setInterval(() => {
  const memUsage = process.memoryUsage()
  const heapUsedMB = Math.round(memUsage.heapUsed / 1024 / 1024)
  const heapTotalMB = Math.round(memUsage.heapTotal / 1024 / 1024)

  if (heapUsedMB > 400) { // Alert if using > 400MB
    log.warn('memory.high_usage', {
      heap_used_mb: heapUsedMB,
      heap_total_mb: heapTotalMB,
      rss_mb: Math.round(memUsage.rss / 1024 / 1024)
    })
  }
}, 5 * 60 * 1000)
```

---

## Tier 4: Alerting Strategy

### The Alerting Pyramid
```
              😱 PagerDuty / Phone call
             ════════════════════════
            "App is completely down"
           ───────────────────────────
          🔔 Slack / Discord / Email
         ════════════════════════════
        "Error rate spike / slow responses"
       ─────────────────────────────────────
      📊 Dashboard (check when you want)
     ════════════════════════════════════
    "CPU usage / memory trends / request volume"
```

### Practical Alert Setup (Free Stack)

**Option A: Sentry → Email/Slack**
- Sentry alerts on new error types
- Alert when error frequency exceeds threshold

```
Sentry settings:
- Alert on: New issue
- Alert on: Issue frequency > 10/hour
- Alert on: Issue affecting > 5% of sessions
- Notification: Email + Slack webhook
```

**Option B: Uptime Robot → Slack**
```
When monitor goes DOWN:
  POST to Slack webhook: "🚨 yourdomain.com is DOWN"

When monitor comes UP:
  POST to Slack webhook: "✅ yourdomain.com is back UP (was down Xm)"
```

**Slack Webhook Setup (5 minutes)**:
1. Go to api.slack.com/apps → Create App
2. Enable Incoming Webhooks
3. Copy webhook URL to env: `SLACK_WEBHOOK_URL=https://hooks.slack.com/...`

```javascript
// alerting.js
export async function sendAlert(message, severity = 'warning') {
  if (!process.env.SLACK_WEBHOOK_URL) return

  const emoji = severity === 'critical' ? '🚨' : '⚠️'
  await fetch(process.env.SLACK_WEBHOOK_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      text: `${emoji} *${severity.toUpperCase()}*: ${message}`
    })
  }).catch(err => console.error('Failed to send alert:', err))
}

// Usage:
await sendAlert('Payment webhook processing failed for userId: 123', 'critical')
await sendAlert('High error rate detected: 50 errors in last 5 minutes', 'warning')
```

---

## Observability Setup Checklist

```
MINIMUM VIABLE (Launch Day):
[ ] Structured logging in place
[ ] /health endpoint created and tested
[ ] Uptime monitor configured (UptimeRobot or similar)
[ ] Sentry configured for error tracking
[ ] Alert channel set up (email or Slack)
[ ] Unhandled exception logging

WEEK 1 (After Launch):
[ ] Slow query logging enabled
[ ] High memory usage alerts
[ ] Response time tracking
[ ] Business metrics logging (signups, payments, key user actions)

MONTH 1 (Growing App):
[ ] Dashboard (Grafana Cloud free tier or Datadog free trial)
[ ] Scheduled uptime report
[ ] Weekly error summary
```

---

## Phase 5 Output

```
OBSERVABILITY STATUS
═══════════════════════════════════════════════════
Component               Status    Action Needed
───────────────────────────────────────────────
Structured Logging      ❌/✅     [specific code to add]
Error Tracking          ❌/✅     [Sentry setup steps]
Uptime Monitoring       ❌/✅     [which service + setup]
Health Check            ❌/✅     [endpoint code]
Alerting                ❌/✅     [webhook setup]
═══════════════════════════════════════════════════
Time to implement: ~2 hours
Cost: $0/month (all free tiers)
```
