# Sub-Skill: Production Gap Detector

## Purpose
Systematically find every gap between "works on my machine" and "survives real users".
This is the highest-value phase — it prevents the majority of production disasters.

---

## Gap Category 1: The "Works On My Machine" Gaps

### G1.1 Environment Configuration
**The problem**: Local uses .env file. Production uses actual env vars.
Most vibe coders forget to set them.

Check for:
- [ ] All env vars documented somewhere (README, .env.example)
- [ ] App validates required env vars on startup (crashes clearly if missing)
- [ ] No difference between local and production config that isn't intentional
- [ ] NODE_ENV / APP_ENV properly set to "production" in production

**Common disaster**: App deploys, appears to work, but silently uses undefined
for DATABASE_URL and connects to nothing. Fails only when first real request hits DB.

**Fix pattern**:
```javascript
// Add to app startup (Node.js)
const required = ['DATABASE_URL', 'JWT_SECRET', 'OPENAI_API_KEY']
const missing = required.filter(k => !process.env[k])
if (missing.length) {
  console.error('❌ Missing env vars:', missing.join(', '))
  process.exit(1) // Fail loudly at startup, not silently mid-request
}
```

### G1.2 Database Connection Management
**The problem**: Local dev uses 1 connection. Production needs a connection pool.
Without a pool, each request opens a new DB connection → DB runs out of connections → everything dies.

Check for:
- [ ] Connection pooling configured (not just raw connection)
- [ ] Pool size appropriate for platform (Vercel: max 1-3, dedicated server: 10-20)
- [ ] Connection timeout set (not waiting forever)
- [ ] Idle connection cleanup
- [ ] Database URL in environment variable (not hardcoded)

**Severity by platform**:
- Serverless (Vercel/Netlify): 🔴 CRITICAL — each function invocation is a new process
- Long-running server: 🟠 HIGH — pool exhaustion under load

**Fix pattern**:
```javascript
// PostgreSQL with pg pool (Node.js)
import { Pool } from 'pg'
const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: process.env.NODE_ENV === 'production' ? 5 : 2,
  idleTimeoutMillis: 30000,
  connectionTimeoutMillis: 5000,
  ssl: process.env.NODE_ENV === 'production' ? { rejectUnauthorized: false } : false
})
// Test connection on startup
pool.query('SELECT 1').catch(err => {
  console.error('Database connection failed:', err)
  process.exit(1)
})
```

```python
# SQLAlchemy with connection pool (Python)
from sqlalchemy import create_engine
engine = create_engine(
    os.environ['DATABASE_URL'],
    pool_size=5,
    max_overflow=10,
    pool_timeout=30,
    pool_recycle=3600  # Prevents stale connections
)
```

---

## Gap Category 2: The Security Gaps

### G2.1 Missing Authentication on Sensitive Routes
**The problem**: Vibe-coded apps often add auth to frontend routes but forget
to protect the actual API endpoints.

Check for:
- [ ] Every API route that modifies data requires authentication
- [ ] Admin/internal routes not publicly accessible
- [ ] User A cannot access User B's data (authorization, not just authentication)
- [ ] File upload endpoints don't allow arbitrary file execution

**Most common miss**: `/api/admin/*` endpoints accessible without auth because
the auth check is only in the frontend navigation, not the API.

### G2.2 SQL Injection / NoSQL Injection
**The problem**: String concatenation in queries.

Scan for patterns like:
```javascript
// 🔴 CRITICAL - SQL injection vulnerability
const query = `SELECT * FROM users WHERE email = '${email}'`
db.query(query)

// ✅ Safe - parameterized query
db.query('SELECT * FROM users WHERE email = $1', [email])
```

```python
# 🔴 CRITICAL
cursor.execute(f"SELECT * FROM users WHERE email = '{email}'")

# ✅ Safe
cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
```

### G2.3 Missing Input Validation
**The problem**: App trusts user input completely.

Check for:
- [ ] Request body validation (not just TypeScript types — those don't run at runtime)
- [ ] File upload type and size limits
- [ ] Query parameter sanitization
- [ ] Numeric fields validated as numbers (not strings that become NaN)

**Fix pattern** (Zod for TypeScript):
```typescript
import { z } from 'zod'
const CreateUserSchema = z.object({
  email: z.string().email(),
  name: z.string().min(1).max(100),
  age: z.number().int().positive().max(150)
})

// In route handler:
const result = CreateUserSchema.safeParse(req.body)
if (!result.success) {
  return res.status(400).json({ error: result.error.issues })
}
const { email, name, age } = result.data // Type-safe AND runtime-validated
```

### G2.4 CORS Misconfiguration
**The problem**: Either too permissive (anyone can call your API) or too restrictive (your own frontend can't call it).

Check for:
```javascript
// 🔴 Too permissive - anyone on the internet can call your API
app.use(cors()) // no options = allow all origins

// ✅ Production-correct
app.use(cors({
  origin: process.env.ALLOWED_ORIGINS?.split(',') || ['https://yourdomain.com'],
  credentials: true,
  methods: ['GET', 'POST', 'PUT', 'DELETE', 'PATCH'],
}))
```

### G2.5 Exposed Internal Endpoints
Common accidentally-public routes in vibe-coded apps:
- `/api/debug` — shows internal state
- `/api/test` — test routes left in
- `/admin` — admin panel with no auth
- `/_internal/*` — meant to be private
- `/api/cron/*` — cron endpoints callable by anyone

---

## Gap Category 3: The Reliability Gaps

### G3.1 No Error Handling = One Error Kills Everything
**The problem**: An unhandled promise rejection or exception crashes the entire Node.js process.
Railway/Render will restart it (after ~30 seconds of downtime per crash).

Check for:
```javascript
// 🔴 Unhandled — one bad user crashes your app
app.get('/api/data', async (req, res) => {
  const data = await database.query(req.query.id) // throws if DB is down
  res.json(data)
})

// ✅ Handled
app.get('/api/data', async (req, res) => {
  try {
    const data = await database.query(req.query.id)
    res.json(data)
  } catch (error) {
    console.error('[/api/data]', error)
    res.status(500).json({ error: 'Internal server error' })
    // App keeps running for other users
  }
})
```

Add global error handlers:
```javascript
process.on('unhandledRejection', (reason, promise) => {
  console.error('Unhandled Rejection at:', promise, 'reason:', reason)
  // Don't exit — log and continue
})

process.on('uncaughtException', (error) => {
  console.error('Uncaught Exception:', error)
  process.exit(1) // This one IS fatal, exit cleanly for process manager to restart
})
```

### G3.2 No Health Check Endpoint
**The problem**: Load balancers and deployment platforms need to know if your app is actually working.
Without a health check, they route traffic to broken instances.

Required endpoint:
```javascript
// Minimum viable health check
app.get('/health', async (req, res) => {
  try {
    await db.query('SELECT 1') // Verify DB connection
    res.json({ status: 'ok', timestamp: new Date().toISOString() })
  } catch (error) {
    res.status(503).json({ status: 'unhealthy', error: error.message })
  }
})
```

### G3.3 Missing Request Timeouts
**The problem**: One slow request (slow DB query, external API hanging) holds a connection open forever.
Under load, all connections are held by slow requests → new requests queue forever → app appears frozen.

```javascript
// Set timeouts on server
const server = app.listen(PORT)
server.keepAliveTimeout = 65000 // Slightly higher than ALB's 60s
server.headersTimeout = 66000

// Set timeout on external API calls
const response = await fetch(externalApi, {
  signal: AbortSignal.timeout(10000) // 10 second max wait
})
```

### G3.4 No Graceful Shutdown
**The problem**: Platform restarts/deploys send SIGTERM. If app doesn't handle it,
in-flight requests are killed mid-execution (DB writes half-done, payments half-processed).

```javascript
// Handle graceful shutdown
const server = app.listen(PORT)

process.on('SIGTERM', () => {
  console.log('SIGTERM received, shutting down gracefully')
  server.close(async () => {
    await db.end() // Close DB connections
    console.log('Server closed')
    process.exit(0)
  })
  // Force exit after 30s if graceful shutdown hangs
  setTimeout(() => process.exit(1), 30000)
})
```

---

## Gap Category 4: The Database Gaps

### G4.1 No Database Migrations
**The problem**: Vibe coders often change the DB schema locally and forget that production
has the old schema. Deploying new code that expects new columns → immediate crash.

Check for:
- [ ] Migration system in place (Prisma migrate, Alembic, Flyway, custom SQL files)
- [ ] Migrations are version-controlled
- [ ] Migration runs automatically on deploy OR documented manual step
- [ ] Migrations are backward compatible (old code + new schema should still work)

**Most dangerous pattern**: Adding a NOT NULL column without a default value.
Old code tries to insert a row without that column → crash.

### G4.2 Missing Database Indexes
**The problem**: Works fine with 100 rows. Becomes unusable with 100,000 rows.

Auto-detect missing indexes by looking for:
- Queries filtering by non-primary-key columns
- Foreign key columns without indexes
- Columns used in ORDER BY without indexes
- Columns used in JOIN conditions without indexes

```sql
-- Add indexes for commonly filtered columns
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_posts_user_id ON posts(user_id);
CREATE INDEX idx_sessions_token ON sessions(token);
CREATE INDEX idx_logs_created_at ON logs(created_at);
```

### G4.3 N+1 Query Problem
**The problem**: Fetching a list of items, then fetching related data for each item separately.
1 query to get 100 posts + 100 queries to get author for each post = 101 queries.
Works locally, destroys DB in production.

Detection pattern:
```javascript
// 🔴 N+1 - this is a disaster at scale
const posts = await db.query('SELECT * FROM posts LIMIT 100')
for (const post of posts) {
  post.author = await db.query('SELECT * FROM users WHERE id = $1', [post.user_id])
  // ^ This runs 100 separate queries!
}

// ✅ Single JOIN query
const posts = await db.query(`
  SELECT posts.*, users.name as author_name, users.email as author_email
  FROM posts
  JOIN users ON posts.user_id = users.id
  LIMIT 100
`)
```

### G4.4 No Backup Strategy
**The problem**: One DROP TABLE, one misconfigured migration, one ransomware attack = all user data gone.

Minimum viable backup:
- Managed database services (Supabase, PlanetScale, Railway DB): automatic backups usually included — verify they're enabled
- Self-managed Postgres: pg_dump to S3 daily
- SQLite: copy file to remote storage daily (also: SQLite is not for multi-instance production)

---

## Gap Category 5: The Scalability Traps

### G5.1 In-Memory State
**The problem**: Using JavaScript/Python variables to store state that needs to persist or be shared.

```javascript
// 🔴 In-memory state — lost on every restart, broken with multiple instances
const activeSessions = new Map()
const jobQueue = []
const rateLimitCounters = {}

// ✅ Use Redis or database for shared state
import { redis } from './redis'
await redis.setex(`session:${id}`, 3600, JSON.stringify(session))
```

### G5.2 Synchronous Operations Blocking the Event Loop
**The problem**: CPU-intensive or blocking operations prevent handling other requests.

```javascript
// 🔴 Blocks entire Node.js process
app.get('/resize-image', (req, res) => {
  const resized = resizeImageSync(req.body.image) // blocks for 2 seconds
  res.json({ image: resized }) // every other request waits 2 seconds
})

// ✅ Use worker threads or offload to queue
app.post('/resize-image', async (req, res) => {
  const jobId = await imageQueue.add({ image: req.body.image })
  res.json({ jobId, status: 'processing' })
})
```

### G5.3 No Rate Limiting
**The problem**: A single person (or bot) can spam your API.
- Free tier API → scrapers call /search 10,000 times overnight → you pay for it
- Auth endpoints → brute force attacks on login
- LLM endpoints → one user calls /chat 1000 times = your entire monthly budget

```javascript
// Express rate limiting (express-rate-limit)
import rateLimit from 'express-rate-limit'

const apiLimiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15 minutes
  max: 100, // max 100 requests per window
  message: { error: 'Too many requests, please try again later' }
})

// Stricter limit for expensive endpoints
const aiLimiter = rateLimit({
  windowMs: 60 * 1000, // 1 minute
  max: 5, // only 5 AI requests per minute per IP
})

app.use('/api/', apiLimiter)
app.use('/api/chat', aiLimiter)
```

---

## Gap Category 6: The Deployment Gaps

### G6.1 Build vs Runtime Confusion
**The problem**: App works in development (uses ts-node or vite dev), but production build fails.

Check for:
- [ ] `npm run build` succeeds locally
- [ ] `npm start` uses the built output, not dev server
- [ ] TypeScript errors don't fail silently (tsconfig strict mode)
- [ ] Environment-specific imports work in both modes

### G6.2 Missing Dockerfile / Platform Config
For containerized deployments, check:
- [ ] Dockerfile uses multi-stage build (smaller image = faster deploys)
- [ ] Non-root user in Dockerfile (security)
- [ ] .dockerignore excludes node_modules, .env, .git
- [ ] Health check defined in Dockerfile

### G6.3 Static Files in Wrong Place
**The problem**: Uploaded user files stored locally → lost on every redeploy (Vercel/Railway replace the container).

Detection: Any `fs.writeFile` or `multer` saving to local disk.
Fix: Use S3, Cloudflare R2, Supabase Storage, or similar.

---

## Phase 2 Output

Categorized gap report:
```
═══════════════════════════════════════════════════
PRODUCTION GAP REPORT
═══════════════════════════════════════════════════
CATEGORY                    ISSUES    SEVERITY
──────────────────────────────────────────────────
Environment Config          X gaps    [severity]
Security                    X gaps    [severity]
Reliability                 X gaps    [severity]
Database                    X gaps    [severity]
Scalability Traps           X gaps    [severity]
Deployment                  X gaps    [severity]
──────────────────────────────────────────────────
TOTAL                       X gaps    → [score]
═══════════════════════════════════════════════════

IMMEDIATE ACTION REQUIRED:
[List all CRITICAL issues with location and fix]
```
