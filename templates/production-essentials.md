# Templates: Copy-Paste Production Essentials

Ready-to-use code templates for the most critical production patterns.
These are the exact fixes for the most common vibe coder gaps.

---

## Template 1: Environment Variable Validator

### Node.js / TypeScript
```typescript
// lib/env.ts — Run at app startup
const required = [
  'DATABASE_URL',
  'JWT_SECRET',
  // Add all your required env vars here
] as const

type RequiredEnv = typeof required[number]

function validateEnv() {
  const missing = required.filter(key => !process.env[key])
  if (missing.length > 0) {
    console.error('❌ Missing required environment variables:')
    missing.forEach(key => console.error(`   - ${key}`))
    process.exit(1)
  }
  console.log('✅ Environment variables validated')
}

validateEnv()

// Type-safe access
export const env = Object.fromEntries(
  required.map(key => [key, process.env[key] as string])
) as Record<RequiredEnv, string>
```

### Python
```python
# config.py
import os
import sys

REQUIRED_ENV_VARS = [
    'DATABASE_URL',
    'SECRET_KEY',
    # Add yours
]

def validate_env():
    missing = [var for var in REQUIRED_ENV_VARS if not os.environ.get(var)]
    if missing:
        print('❌ Missing required environment variables:')
        for var in missing:
            print(f'   - {var}')
        sys.exit(1)
    print('✅ Environment variables validated')

validate_env()

# Usage
DATABASE_URL = os.environ['DATABASE_URL']  # Now safe to access
```

---

## Template 2: Health Check Endpoint

### Express.js
```javascript
// routes/health.js
import { pool } from '../db/pool.js'
import { redis } from '../lib/redis.js'  // optional

export async function healthCheck(req, res) {
  const checks = {}
  let healthy = true

  // Database check
  try {
    const result = await pool.query('SELECT 1 as ok')
    checks.database = result.rows[0].ok === 1 ? 'ok' : 'error'
  } catch (err) {
    checks.database = `error: ${err.message}`
    healthy = false
  }

  // Redis check (if using)
  if (redis) {
    try {
      await redis.ping()
      checks.redis = 'ok'
    } catch (err) {
      checks.redis = `error: ${err.message}`
      healthy = false
    }
  }

  res.status(healthy ? 200 : 503).json({
    status: healthy ? 'ok' : 'degraded',
    checks,
    uptime_seconds: Math.floor(process.uptime()),
    timestamp: new Date().toISOString(),
    version: process.env.npm_package_version || 'unknown',
  })
}

// In app.js:
app.get('/health', healthCheck)
app.get('/api/health', healthCheck)  // Add both paths
```

### FastAPI (Python)
```python
# routes/health.py
from fastapi import APIRouter
from sqlalchemy import text
from app.database import get_db

router = APIRouter()

@router.get("/health")
async def health_check(db = Depends(get_db)):
    checks = {}
    healthy = True

    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as e:
        checks["database"] = f"error: {str(e)}"
        healthy = False

    return JSONResponse(
        status_code=200 if healthy else 503,
        content={
            "status": "ok" if healthy else "degraded",
            "checks": checks,
            "timestamp": datetime.utcnow().isoformat(),
        }
    )
```

---

## Template 3: Global Error Handler

### Express.js
```javascript
// middleware/errorHandler.js

// Global error handling middleware (MUST be last app.use() call)
export function errorHandler(err, req, res, next) {
  // Log the error with context
  console.error(JSON.stringify({
    level: 'error',
    message: err.message,
    stack: err.stack,
    method: req.method,
    path: req.path,
    userId: req.user?.id,
    timestamp: new Date().toISOString(),
  }))

  // Don't leak internal errors to clients
  if (res.headersSent) return next(err)

  const statusCode = err.statusCode || err.status || 500
  const message = statusCode < 500 ? err.message : 'Internal server error'

  res.status(statusCode).json({ error: message })
}

// Process-level error handlers
process.on('unhandledRejection', (reason, promise) => {
  console.error('Unhandled Promise Rejection:', reason)
  // Don't exit — let the request fail naturally
})

process.on('uncaughtException', (error) => {
  console.error('Uncaught Exception — exiting:', error)
  process.exit(1)  // Process manager will restart
})

// In app.js (LAST middleware):
app.use(errorHandler)
```

### Graceful Shutdown (all Node.js frameworks)
```javascript
// lib/shutdown.js
export function setupGracefulShutdown(server, db) {
  let isShuttingDown = false

  async function shutdown(signal) {
    if (isShuttingDown) return
    isShuttingDown = true

    console.log(`\n${signal} received — shutting down gracefully`)

    // Stop accepting new connections
    server.close(async () => {
      console.log('HTTP server closed')

      // Close database pool
      try {
        await db.end()
        console.log('Database pool closed')
      } catch (err) {
        console.error('Error closing database:', err)
      }

      process.exit(0)
    })

    // Force shutdown after 30 seconds
    setTimeout(() => {
      console.error('Forced shutdown after timeout')
      process.exit(1)
    }, 30_000)
  }

  process.on('SIGTERM', () => shutdown('SIGTERM'))
  process.on('SIGINT', () => shutdown('SIGINT'))
}

// In server.js:
const server = app.listen(PORT, () => console.log(`Running on ${PORT}`))
setupGracefulShutdown(server, pool)
```

---

## Template 4: Rate Limiting

### Express.js (express-rate-limit)
```javascript
// middleware/rateLimits.js
import rateLimit from 'express-rate-limit'
import { RedisStore } from 'rate-limit-redis'  // Optional: for multi-instance
import redis from '../lib/redis.js'

const createLimiter = (options) => rateLimit({
  standardHeaders: true,   // Return rate limit info in headers
  legacyHeaders: false,
  handler: (req, res) => {
    res.status(429).json({
      error: 'Too many requests',
      retryAfter: Math.ceil(options.windowMs / 1000),
    })
  },
  // Optional: use Redis for multi-instance apps
  // store: new RedisStore({ sendCommand: (...args) => redis.sendCommand(args) }),
  ...options,
})

// Different limits for different endpoint types
export const generalLimit = createLimiter({
  windowMs: 15 * 60 * 1000,  // 15 minutes
  max: 200,                    // 200 req per 15 min per IP
})

export const authLimit = createLimiter({
  windowMs: 15 * 60 * 1000,
  max: 10,                     // Only 10 login attempts per 15 min
  message: 'Too many login attempts. Please try again in 15 minutes.',
})

export const aiLimit = createLimiter({
  windowMs: 60 * 1000,         // 1 minute window
  max: 5,                      // 5 AI requests per minute per IP
})

export const uploadLimit = createLimiter({
  windowMs: 60 * 60 * 1000,    // 1 hour
  max: 20,                     // 20 uploads per hour
})

// In app.js:
app.use('/api/', generalLimit)
app.use('/api/auth/login', authLimit)
app.use('/api/chat', aiLimit)
app.use('/api/upload', uploadLimit)
```

---

## Template 5: Database Connection Pool

### PostgreSQL (Node.js)
```javascript
// db/pool.js
import pg from 'pg'

const { Pool } = pg

export const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: process.env.NODE_ENV === 'production' ? 10 : 3,
  idleTimeoutMillis: 30_000,        // Close idle connections after 30s
  connectionTimeoutMillis: 10_000,  // Timeout if can't connect in 10s
  ssl: process.env.DATABASE_URL?.includes('localhost') ? false : {
    rejectUnauthorized: false,       // Required for most cloud DBs
  },
})

// Log pool errors (don't crash — just log)
pool.on('error', (err) => {
  console.error('Database pool error:', err.message)
})

// Verify connection at startup
pool.query('SELECT 1')
  .then(() => console.log('✅ Database connected'))
  .catch((err) => {
    console.error('❌ Database connection failed:', err.message)
    process.exit(1)
  })

// Helper for transactions
export async function withTransaction(callback) {
  const client = await pool.connect()
  try {
    await client.query('BEGIN')
    const result = await callback(client)
    await client.query('COMMIT')
    return result
  } catch (err) {
    await client.query('ROLLBACK')
    throw err
  } finally {
    client.release()
  }
}
```

### SQLAlchemy (Python)
```python
# database.py
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base
import os

engine = create_engine(
    os.environ['DATABASE_URL'],
    pool_size=5,
    max_overflow=10,
    pool_timeout=30,
    pool_recycle=3600,    # Prevent stale connections (important for cloud DBs)
    pool_pre_ping=True,   # Verify connection is alive before using
    echo=os.environ.get('SQL_DEBUG') == 'true',
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

---

## Template 6: Structured Logging

### Node.js (using pino — fastest logger)
```bash
npm install pino pino-pretty
```

```javascript
// lib/logger.js
import pino from 'pino'

const logger = pino({
  level: process.env.LOG_LEVEL || 'info',
  // Pretty print in development
  transport: process.env.NODE_ENV === 'development'
    ? { target: 'pino-pretty', options: { colorize: true } }
    : undefined,
  // Redact sensitive fields from logs
  redact: ['req.headers.authorization', 'req.body.password', 'req.body.token'],
  // Add app-wide fields to every log
  base: {
    env: process.env.NODE_ENV,
    version: process.env.npm_package_version,
  },
})

export default logger

// Usage:
// logger.info({ userId, action: 'signup' }, 'User signed up')
// logger.error({ err, userId }, 'Payment failed')
// logger.warn({ ip, endpoint }, 'Rate limit exceeded')
```

```javascript
// middleware/requestLogger.js
import logger from '../lib/logger.js'

export function requestLogger(req, res, next) {
  const start = Date.now()
  res.on('finish', () => {
    const ms = Date.now() - start
    const level = res.statusCode >= 500 ? 'error' : res.statusCode >= 400 ? 'warn' : 'info'
    logger[level]({
      method: req.method,
      url: req.url,
      status: res.statusCode,
      ms,
      userId: req.user?.id,
    }, 'Request')
  })
  next()
}
```

---

## Template 7: Sentry Error Tracking Setup

### Node.js
```bash
npm install @sentry/node
```

```javascript
// instrument.js — MUST be imported FIRST, before any other imports
import * as Sentry from '@sentry/node'

Sentry.init({
  dsn: process.env.SENTRY_DSN,
  environment: process.env.NODE_ENV || 'development',
  tracesSampleRate: process.env.NODE_ENV === 'production' ? 0.1 : 1.0,
  // Don't send errors in development (no quota waste)
  enabled: process.env.NODE_ENV === 'production',
  // Ignore certain errors
  ignoreErrors: [
    'Request failed with status code 404',
    'Network Error',
  ],
})

export { Sentry }
```

```javascript
// In app.js (order matters!):
import './instrument.js'  // Must be first import
import express from 'express'
import { Sentry } from './instrument.js'

const app = express()
// ... all your middleware and routes ...

// Sentry error handler MUST be after routes, before custom error handler
app.use(Sentry.expressErrorHandler())
app.use(errorHandler)  // Your custom error handler
```

---

## Template 8: Minimal CI/CD (GitHub Actions)

```yaml
# .github/workflows/deploy.yml
name: Test and Deploy

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: 'npm'
      - run: npm ci
      - run: npm run build
      - run: npm test --if-present  # Don't fail if no tests yet
      - name: Type check
        run: npx tsc --noEmit  # Catch TypeScript errors

  deploy:
    needs: test  # Only deploy if tests pass
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'  # Only deploy from main
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: 'npm'
      - run: npm ci
      - name: Deploy to Vercel
        run: npx vercel --prod --token=${{ secrets.VERCEL_TOKEN }}
        env:
          VERCEL_ORG_ID: ${{ secrets.VERCEL_ORG_ID }}
          VERCEL_PROJECT_ID: ${{ secrets.VERCEL_PROJECT_ID }}
```

---

## Template 9: Security Headers (Next.js)

```javascript
// next.config.mjs
const securityHeaders = [
  { key: 'X-DNS-Prefetch-Control', value: 'on' },
  {
    key: 'Strict-Transport-Security',
    value: 'max-age=63072000; includeSubDomains; preload',
  },
  { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
  {
    key: 'Permissions-Policy',
    value: 'camera=(), microphone=(), geolocation=()',
  },
]

/** @type {import('next').NextConfig} */
const nextConfig = {
  async headers() {
    return [
      {
        source: '/(.*)',
        headers: securityHeaders,
      },
    ]
  },
  // Fail build on TypeScript errors
  typescript: { ignoreBuildErrors: false },
  // Fail build on ESLint errors
  eslint: { ignoreDuringBuilds: false },
}

export default nextConfig
```

---

## Template 10: Per-User AI Usage Tracking

```typescript
// lib/ai-usage.ts
import { pool } from './db/pool'

interface UsageRecord {
  userId: string
  model: string
  inputTokens: number
  outputTokens: number
  costUsd: number
}

// Cost per 1M tokens (approximate, check provider for current rates)
const COST_PER_MILLION_TOKENS: Record<string, { input: number; output: number }> = {
  'gpt-4o-mini': { input: 0.15, output: 0.60 },
  'gpt-4o': { input: 5.00, output: 15.00 },
  'claude-3-haiku-20240307': { input: 0.25, output: 1.25 },
  'claude-sonnet-4-5': { input: 3.00, output: 15.00 },
}

function calculateCost(model: string, inputTokens: number, outputTokens: number): number {
  const rates = COST_PER_MILLION_TOKENS[model] || { input: 0.01, output: 0.03 }
  return (inputTokens * rates.input + outputTokens * rates.output) / 1_000_000
}

export async function trackUsage(record: UsageRecord) {
  await pool.query(
    `INSERT INTO ai_usage (user_id, model, input_tokens, output_tokens, cost_usd, created_at)
     VALUES ($1, $2, $3, $4, $5, NOW())`,
    [record.userId, record.model, record.inputTokens, record.outputTokens, record.costUsd]
  )
}

export async function checkUserLimit(
  userId: string,
  monthlyLimitUsd = 5.00
): Promise<{ allowed: boolean; usedUsd: number; remainingUsd: number }> {
  const result = await pool.query(
    `SELECT COALESCE(SUM(cost_usd), 0) as total
     FROM ai_usage
     WHERE user_id = $1 AND created_at > NOW() - INTERVAL '30 days'`,
    [userId]
  )
  const usedUsd = parseFloat(result.rows[0].total)
  return {
    allowed: usedUsd < monthlyLimitUsd,
    usedUsd,
    remainingUsd: Math.max(0, monthlyLimitUsd - usedUsd),
  }
}

// Usage in AI endpoint:
export async function callAI(userId: string, prompt: string) {
  const { allowed, remainingUsd } = await checkUserLimit(userId)
  if (!allowed) {
    throw new Error(`Monthly AI limit reached. Resets in ${daysUntilMonthEnd()} days.`)
  }

  const response = await openai.chat.completions.create({
    model: 'gpt-4o-mini',
    messages: [{ role: 'user', content: prompt }],
    max_tokens: 1000,
  })

  await trackUsage({
    userId,
    model: 'gpt-4o-mini',
    inputTokens: response.usage!.prompt_tokens,
    outputTokens: response.usage!.completion_tokens,
    costUsd: calculateCost('gpt-4o-mini',
      response.usage!.prompt_tokens,
      response.usage!.completion_tokens
    ),
  })

  return response.choices[0].message.content
}
```
