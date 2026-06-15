# Reference: Platform-Specific Production Guides

Quick reference for the most common vibe coder deployment platforms.

---

## Vercel

### What it's good for
- Next.js (native support)
- Static sites + serverless functions
- Anything that fits in serverless (< 50MB, < 10s execution)

### What it's NOT good for
- Long-running processes (background jobs, WebSockets)
- Heavy compute (video processing, ML inference)
- Apps that need persistent local state

### Critical gotchas
```
1. Serverless = new DB connection per request
   → MUST use connection pooling (PgBouncer, Prisma Accelerate, Supabase connection pooler)

2. Function timeout: 10s (hobby) / 15s (pro) / 300s (enterprise)
   → Long-running operations will fail silently at the limit

3. File system is read-only (except /tmp)
   → No saving files to disk; use S3/Cloudflare R2/Supabase Storage

4. Environment variables require redeploy to take effect

5. Edge runtime ≠ Node.js runtime
   → Not all npm packages work in Edge runtime
```

### Essential vercel.json
```json
{
  "buildCommand": "npm run build",
  "outputDirectory": ".next",
  "framework": "nextjs",
  "functions": {
    "api/**/*.js": {
      "maxDuration": 30
    }
  },
  "headers": [
    {
      "source": "/(.*)",
      "headers": [
        { "key": "X-Content-Type-Options", "value": "nosniff" },
        { "key": "X-Frame-Options", "value": "DENY" },
        { "key": "X-XSS-Protection", "value": "1; mode=block" }
      ]
    }
  ]
}
```

### Free tier limits to know
- 100GB bandwidth/month
- 100 deployments/day
- 12 serverless functions per project
- No always-on compute (functions spin down)

---

## Railway

### What it's good for
- Long-running servers (Express, FastAPI, Django)
- Background jobs (workers, cron)
- WebSockets
- Apps that need persistent state

### What it's NOT good for
- Ultra-high traffic (gets expensive fast)
- Static sites (use Vercel/Netlify instead)

### Critical gotchas
```
1. Deploys restart the app — implement graceful shutdown

2. Each service has its own network — use internal networking between services
   (not public URLs) for DB, Redis: they're faster and don't count against bandwidth

3. Volumes (persistent disk) are available but expensive
   → For user uploads, use cloud storage instead

4. railway.json / railway.toml required for custom start commands
```

### Essential railway.toml
```toml
[build]
  builder = "NIXPACKS"
  buildCommand = "npm run build"

[deploy]
  startCommand = "npm start"
  healthcheckPath = "/health"
  healthcheckTimeout = 300
  restartPolicyType = "ON_FAILURE"
  restartPolicyMaxRetries = 3
```

### Cost management
- Set usage limits: Project Settings → Usage Limits
- ~$5-20/month for a small app
- Scales with memory/CPU usage

---

## Render

### What it's good for
- Web services (long-running)
- Background workers
- Static sites
- Cron jobs (native support)

### Critical gotchas
```
1. Free tier spins down after 15 minutes of inactivity
   → First request after spin-down takes ~30 seconds (cold start)
   → For production: use paid tier ($7/month for web service)

2. Deploys are zero-downtime on paid tier only

3. Persistent disk is available ($0.25/GB/month)
   → For user uploads, still prefer cloud storage

4. Environment variables in render.yaml are NOT secrets
   → Use dashboard for actual secrets
```

### Essential render.yaml
```yaml
services:
  - type: web
    name: myapp
    env: node
    plan: starter  # $7/month - never spins down
    buildCommand: npm run build
    startCommand: npm start
    healthCheckPath: /health
    autoDeploy: true
    envVars:
      - key: NODE_ENV
        value: production
      - key: DATABASE_URL
        fromDatabase:
          name: mydb
          property: connectionString

databases:
  - name: mydb
    plan: starter  # $7/month - 1GB PostgreSQL
```

---

## Fly.io

### What it's good for
- Docker-based deployments
- Global deployment (multiple regions)
- WebSockets
- Long-running processes
- More control than Railway/Render

### Critical gotchas
```
1. Requires Dockerfile (or detected buildpack)

2. Machines can be paused to save cost → set min_machines_running = 1 to prevent cold starts

3. Volumes are per-region — don't store user files here

4. IPv6 by default — some services don't support it
   → Add dedicated IPv4 address if needed ($2/month)

5. fly.toml is required
```

### Essential fly.toml
```toml
app = "myapp"
primary_region = "sjc"

[build]
  # Dockerfile is auto-detected

[[services]]
  http_checks = []
  internal_port = 3000
  protocol = "tcp"
  script_checks = []

  [[services.ports]]
    handlers = ["http"]
    port = 80
    force_https = true

  [[services.ports]]
    handlers = ["tls", "http"]
    port = 443

  [services.concurrency]
    hard_limit = 25
    soft_limit = 20
    type = "connections"

  [[services.tcp_checks]]
    grace_period = "1s"
    interval = "15s"
    restart_limit = 0
    timeout = "2s"

  [[services.http_checks]]
    interval = 10000
    grace_period = "5s"
    method = "get"
    path = "/health"
    protocol = "http"
    timeout = 2000
    tls_skip_verify = false

[deploy]
  strategy = "rolling"

[metrics]
  port = 9091
  path = "/metrics"
```

### Essential Dockerfile for Node.js
```dockerfile
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production
COPY . .
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
RUN addgroup --system --gid 1001 nodejs
RUN adduser --system --uid 1001 nextjs
COPY --from=builder --chown=nextjs:nodejs /app .
USER nextjs
EXPOSE 3000
ENV PORT 3000
ENV NODE_ENV production
CMD ["npm", "start"]
```

---

## Supabase (Backend-as-a-Service)

### What it's good for
- PostgreSQL database (managed)
- Authentication (built-in)
- File storage
- Realtime subscriptions
- Edge functions (Deno-based)

### Critical gotchas
```
1. Free tier: 500MB database, pauses after 1 week of inactivity
   → Pro plan ($25/month) for production

2. Row Level Security (RLS) MUST be enabled
   → Without RLS, any authenticated user can read ALL data
   → This is the #1 security mistake with Supabase

3. Anon key is public — don't put service role key in client-side code
   → anon key: in client (limited by RLS)
   → service_role key: only in server (bypasses RLS)

4. Connection pooling: use Transaction mode for serverless
   → Project Settings → Database → Connection Pooling → Mode: Transaction

5. Edge functions have different runtime than Node.js (Deno)
```

### RLS Example (REQUIRED for multi-user apps)
```sql
-- Enable RLS on all user tables
ALTER TABLE posts ENABLE ROW LEVEL SECURITY;

-- Users can only read their own posts
CREATE POLICY "Users see own posts" ON posts
  FOR SELECT USING (auth.uid() = user_id);

-- Users can only create posts for themselves
CREATE POLICY "Users create own posts" ON posts
  FOR INSERT WITH CHECK (auth.uid() = user_id);
```

---

## Cloudflare Workers

### What it's good for
- Ultra-low latency (global edge)
- Rate limiting at edge
- Authentication middleware
- Simple API endpoints
- Image optimization

### What it's NOT good for
- Stateful applications
- Node.js-specific packages (different runtime)
- Long-running operations (50ms CPU limit on free tier)

### Critical gotchas
```
1. Workers runtime ≠ Node.js — many npm packages don't work
   → Use Workers-compatible packages

2. 50ms CPU limit on free tier (not wall clock time)

3. No file system access

4. KV (key-value store) has eventual consistency
   → Don't use for financial transactions

5. D1 (SQLite at edge) is available but limited
```

---

## Database Platform Reference

| Platform | Type | Free Tier | Starts At | Best For |
|----------|------|-----------|-----------|---------|
| Supabase | PostgreSQL | 500MB, pauses | $25/mo | Full-stack with auth |
| Neon | PostgreSQL | 512MB, auto-suspend | $19/mo | Serverless apps |
| PlanetScale | MySQL | Deprecated free | $39/mo | High-scale MySQL |
| Railway (DB) | PostgreSQL | 100MB | ~$5/mo | Railway apps |
| Render (DB) | PostgreSQL | 90 days free | $7/mo | Render apps |
| Turso | SQLite (edge) | 8GB | $29/mo | Edge/low-latency |
| MongoDB Atlas | MongoDB | 512MB | $9/mo | Document workloads |
| Redis Cloud | Redis | 30MB | $7/mo | Caching/queues |
| Upstash | Redis/Kafka | 10k cmds/day | $0.2/100k | Serverless Redis |

---

## Security Headers Cheat Sheet

Add to any Node.js app:
```javascript
// Install: npm install helmet
import helmet from 'helmet'
app.use(helmet()) // Adds all security headers automatically

// Or manually (Next.js next.config.js):
const securityHeaders = [
  { key: 'X-DNS-Prefetch-Control', value: 'on' },
  { key: 'Strict-Transport-Security', value: 'max-age=63072000; includeSubDomains; preload' },
  { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'Referrer-Policy', value: 'origin-when-cross-origin' },
  { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
]
```
