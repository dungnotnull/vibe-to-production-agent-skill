# Reference: The Vibe Coder's Most Common Production Mistakes

Real patterns found in AI-generated and vibe-coded apps, with specific fixes.

---

## Mistake #1: Trusting AI-Generated Code as Production-Ready

**The illusion**: Cursor/ChatGPT/Copilot generated code that works perfectly in testing.
**The reality**: AI tools optimize for "makes the test pass" not "survives production".

What AI tools commonly miss:
- Error handling (happy path only)
- Rate limiting (no one told it about abuse)
- Connection pooling (one user works fine)
- Cost limits (it's not paying your bill)
- Security validation (assumes well-behaved input)
- Graceful degradation (assumes all services are up)

**Fix**: Use this skill after every AI-generated feature before shipping.

---

## Mistake #2: The Environment Variable Disaster

**Scenario**: Works locally. Deploy. Crash immediately. Check logs: `undefined is not a function`.
Cause: `process.env.DATABASE_URL` is undefined because you forgot to set it in production.

**The pattern**:
```javascript
// What AI generates:
const db = new Pool({ connectionString: process.env.DATABASE_URL })

// What happens: Pool connects to undefined → silent failure or immediate crash
```

**The fix**:
```javascript
// Add this ONCE at app startup, before any imports use env vars:
const required = ['DATABASE_URL', 'JWT_SECRET', 'OPENAI_API_KEY']
const missing = required.filter(k => !process.env[k])
if (missing.length > 0) {
  console.error('❌ STARTUP FAILED: Missing env vars:', missing.join(', '))
  process.exit(1) // Fail loudly at startup, not silently in production
}
```

---

## Mistake #3: The Vercel + Database Disaster

**Scenario**: App works great locally. Deploy to Vercel. Gets 10 users. Database crashes.
**Cause**: Vercel serverless = new connection per request. 10 concurrent users = 10 connections.
PostgreSQL default max connections: 100. But this isn't the issue — the issue is no pooling.

**What happens without pooling**:
```
User 1 request → opens connection → closes connection (but not really)
User 2 request → opens new connection → ...
After 100 requests: "remaining connection slots are reserved for replication"
App is dead.
```

**The fix for Vercel**:
```javascript
// Option A: Prisma Accelerate (easiest)
// In Prisma schema: datasource db { url = env("DATABASE_URL") }
// In .env: DATABASE_URL="prisma://accelerate.prisma-data.net/?api_key=..."

// Option B: Supabase connection pooler (free)
// Use the "Transaction" connection string from Supabase dashboard
// It looks like: postgresql://postgres:...@aws-0-us-east-1.pooler.supabase.com:6543/postgres

// Option C: Manual with @neondatabase/serverless
import { neon } from '@neondatabase/serverless'
const sql = neon(process.env.DATABASE_URL) // Designed for serverless
```

---

## Mistake #4: The Midnight OpenAI Bill

**Scenario**: Launch app. Post on Twitter. Go to sleep. Wake up to $847 OpenAI charge.
**Cause**: No rate limiting. Bots found the `/api/chat` endpoint.

**The pattern**:
```javascript
// What AI generates:
app.post('/api/chat', async (req, res) => {
  const response = await openai.chat.completions.create({
    model: 'gpt-4',  // ← Most expensive model
    messages: req.body.messages,  // ← No length limit
    // No max_tokens limit → user can generate novels
  })
  res.json(response)
})
```

**The fix** (add ALL of these):
```javascript
import rateLimit from 'express-rate-limit'

// 1. Rate limit the endpoint
const chatLimit = rateLimit({
  windowMs: 60 * 1000,  // 1 minute
  max: 5,               // 5 requests per minute per IP
  message: { error: 'Too many requests. Please wait 1 minute.' }
})
app.post('/api/chat', chatLimit, async (req, res) => {

  // 2. Require authentication (bots can't easily get auth tokens)
  if (!req.user) return res.status(401).json({ error: 'Must be logged in' })

  // 3. Limit input size
  const userMessage = req.body.message?.slice(0, 2000)  // Max 2000 chars

  // 4. Use cheapest adequate model
  const response = await openai.chat.completions.create({
    model: 'gpt-4o-mini',  // Not gpt-4 — 30x cheaper
    messages: [{ role: 'user', content: userMessage }],
    max_tokens: 500,        // Hard limit on output size
  })

  // 5. Track usage for per-user limits
  await trackUserUsage(req.user.id, response.usage.total_tokens)
})
```

---

## Mistake #5: The Great Local File Upload Mystery

**Scenario**: Users upload profile pictures. Works perfectly. Next deploy: all images gone.
**Cause**: Files saved to `/uploads/` on the container. Deploy = new container = empty disk.

**The pattern**:
```javascript
// What multer generates by default:
const upload = multer({ dest: 'uploads/' })
app.post('/upload', upload.single('image'), (req, res) => {
  res.json({ url: `/uploads/${req.file.filename}` })  // Works once. Gone on redeploy.
})
```

**The fix** (Cloudflare R2 — cheapest option, S3-compatible):
```javascript
import { S3Client, PutObjectCommand } from '@aws-sdk/client-s3'
import { v4 as uuidv4 } from 'uuid'

const r2 = new S3Client({
  region: 'auto',
  endpoint: `https://${process.env.R2_ACCOUNT_ID}.r2.cloudflarestorage.com`,
  credentials: {
    accessKeyId: process.env.R2_ACCESS_KEY_ID,
    secretAccessKey: process.env.R2_SECRET_ACCESS_KEY,
  },
})

app.post('/upload', upload.single('image'), async (req, res) => {
  const key = `uploads/${uuidv4()}-${req.file.originalname}`
  await r2.send(new PutObjectCommand({
    Bucket: process.env.R2_BUCKET_NAME,
    Key: key,
    Body: req.file.buffer,
    ContentType: req.file.mimetype,
  }))
  const url = `https://your-domain.com/${key}`  // via R2 public URL
  res.json({ url })
})
// Cost: R2 is free for first 10GB + 10M operations/month
```

---

## Mistake #6: The Missing Database Migration

**Scenario**: Add a new column to your schema locally. Push new code. Production crashes immediately.
**Cause**: Production database still has the old schema. New code expects the new column.

**What happens**:
```
New code: SELECT id, email, new_column FROM users
Production DB: "column new_column does not exist"
App: 500 error on every request that touches users table
```

**The fix** (run migrations BEFORE deploying code):
```bash
# Option A: Run from local machine targeting production DB
DATABASE_URL=$PROD_DATABASE_URL npx prisma migrate deploy

# Option B: Make it part of your deploy script
# Add to package.json:
{
  "scripts": {
    "deploy": "npm run db:migrate && npm run build && vercel --prod"
  }
}

# Option C: Vercel build command (careful — this runs in Vercel's build env)
# vercel.json:
{
  "buildCommand": "npx prisma migrate deploy && next build"
}
```

**Always write backward-compatible migrations**:
```sql
-- ✅ Safe: adding nullable column (old code works, new code works)
ALTER TABLE users ADD COLUMN bio TEXT;

-- ✅ Safe: adding column with default (old code works because default fills it)
ALTER TABLE users ADD COLUMN is_verified BOOLEAN DEFAULT false;

-- ❌ Dangerous: adding NOT NULL without default
ALTER TABLE users ADD COLUMN phone_number TEXT NOT NULL;
-- Old code inserting users without phone_number → crash
```

---

## Mistake #7: The N+1 Query That Kills Your Database

**Scenario**: Posts list page works perfectly. You add 500 posts as test data. Page takes 8 seconds to load.
**Cause**: Loading each post's author separately.

**The pattern** (generated by AI because it's simple and logical):
```javascript
// AI writes this naturally:
const posts = await prisma.post.findMany({ take: 50 })
for (const post of posts) {
  post.author = await prisma.user.findUnique({ where: { id: post.userId } })
}
// 50 posts = 51 database queries
// At 1ms per query: 51ms. Fine.
// At 10ms per query: 510ms. Slow.
// At 50ms per query (DB under load): 2.55 SECONDS just for this list.
```

**The fix** (always):
```javascript
// Option A: Prisma include (automatic JOIN)
const posts = await prisma.post.findMany({
  take: 50,
  include: { author: true }  // ← 1 query with JOIN
})

// Option B: Manual with SQL JOIN
const posts = await db.query(`
  SELECT posts.*, users.name as author_name, users.avatar_url
  FROM posts
  JOIN users ON posts.user_id = users.id
  ORDER BY posts.created_at DESC
  LIMIT 50
`)

// Option C: DataLoader (for GraphQL or complex cases)
const userLoader = new DataLoader(async (userIds) => {
  const users = await prisma.user.findMany({
    where: { id: { in: userIds } }
  })
  return userIds.map(id => users.find(u => u.id === id))
})
```

---

## Mistake #8: The "Works in Dev" WebSocket

**Scenario**: Beautiful realtime feature. Works perfectly with localhost:3000. Deploy to Vercel. Broken.
**Cause**: Vercel doesn't support WebSockets (serverless functions are stateless).

**Detection**: Using `ws`, `socket.io`, or `Server-Sent Events` on Vercel.

**Fix options**:
1. **Supabase Realtime** (easiest): Realtime subscriptions via Postgres
2. **Pusher/Ably** (simplest): Hosted WebSocket service (~$50/mo)
3. **Move to Railway/Render/Fly.io**: Support true WebSocket servers
4. **Polling** (last resort): Client polls every N seconds (add rate limit!)

---

## Mistake #9: The JWT Secret That Never Changes

**Scenario**: User's JWT is compromised. You want to invalidate it. You can't.
**Second scenario**: You rotate your JWT_SECRET. Everyone is logged out instantly. Users angry.

**The fix** (JWT + Redis session invalidation):
```javascript
// When signing JWT, add a session ID:
const token = jwt.sign({
  userId: user.id,
  sessionId: uuidv4()  // Track individual sessions
}, process.env.JWT_SECRET, { expiresIn: '7d' })

// Store session ID in Redis with TTL:
await redis.setex(`session:${sessionId}`, 7 * 24 * 60 * 60, user.id)

// When verifying JWT, check session is still valid:
const decoded = jwt.verify(token, process.env.JWT_SECRET)
const valid = await redis.exists(`session:${decoded.sessionId}`)
if (!valid) throw new Error('Session invalidated')

// To log out user everywhere:
await redis.del(`session:${sessionId}`)

// To rotate JWT secret without mass logout:
// 1. Add JWT_SECRET_OLD = old secret
// 2. Try verifying with new secret, fall back to old secret
// 3. Re-sign with new secret on successful old-secret verify
// 4. After 7 days, remove JWT_SECRET_OLD
```

---

## Mistake #10: Deploying from Local Machine

**Scenario**: You're the only one who can deploy. Laptop dies → site is down until you fix it.
**Second scenario**: You deploy, forget what changes were in it, something breaks.

**The fix** (GitHub Actions, 1 hour to set up):
```yaml
# .github/workflows/deploy.yml
name: Deploy to Production

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: 'npm'

      - name: Install dependencies
        run: npm ci

      - name: Run tests
        run: npm test  # Even if minimal tests

      - name: Build
        run: npm run build

      - name: Deploy to Vercel
        run: npx vercel --prod --token=${{ secrets.VERCEL_TOKEN }}
        env:
          VERCEL_ORG_ID: ${{ secrets.VERCEL_ORG_ID }}
          VERCEL_PROJECT_ID: ${{ secrets.VERCEL_PROJECT_ID }}
```

Benefits:
- Every deploy is from a clean environment
- Tests run before deploy (catches obvious breaks)
- Deploy history in GitHub Actions
- Anyone can trigger a deploy (not just you)
