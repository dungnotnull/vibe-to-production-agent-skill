# Production Readiness Checklists by App Type

Use the checklist matching your app type alongside the full 7-phase workflow.

---

## Checklist A: Next.js Full-Stack App

### Environment
- [ ] `DATABASE_URL` set in Vercel/Railway env vars (not in code)
- [ ] `NEXTAUTH_SECRET` / `JWT_SECRET` is a 32+ char random string
- [ ] `NEXTAUTH_URL` set to production domain (https://yourdomain.com)
- [ ] All API keys in env vars, not in `next.config.js` or client code
- [ ] `NEXT_PUBLIC_` prefix only on vars that are SAFE to expose to browser

### Security
- [ ] `NEXT_PUBLIC_SUPABASE_ANON_KEY` used on client (not service role key)
- [ ] API routes validate auth with `getServerSession()` before any data mutation
- [ ] Input validation with zod on all API route `req.body` objects
- [ ] Rate limiting on `/api/auth/*` and AI endpoints
- [ ] No sensitive data in `getStaticProps` / `getServerSideProps` responses

### Database (Vercel + PostgreSQL)
- [ ] Using connection pooler (Prisma Accelerate, Supabase pooler, or pgBouncer)
- [ ] Pool mode: Transaction (for serverless) not Session
- [ ] `DATABASE_URL` points to pooler URL, not direct DB URL

### Performance
- [ ] Images using `next/image` (automatic optimization)
- [ ] Static pages using `getStaticProps` where content doesn't change per user
- [ ] `next/font` for fonts (no layout shift)
- [ ] No large client-side imports without dynamic `import()` + `ssr: false`

### Deployment
- [ ] `next build` succeeds without TypeScript/ESLint errors
- [ ] Health check: `/api/health` returns 200 with DB check
- [ ] `vercel.json` with security headers configured
- [ ] Custom domain + SSL enabled

---

## Checklist B: FastAPI / Python Backend

### Environment
- [ ] `DATABASE_URL` from env (not hardcoded)
- [ ] `SECRET_KEY` is at least 32 random chars (for JWT signing)
- [ ] `.env` in `.gitignore`
- [ ] `pydantic_settings` or `python-dotenv` for env var management

### Security
- [ ] All routes that modify data require `Depends(get_current_user)`
- [ ] Pydantic models validate ALL request bodies (not just `dict` or `Any`)
- [ ] Passwords hashed with `passlib[bcrypt]` (not MD5/SHA1)
- [ ] CORS configured for production domain only
- [ ] Rate limiting with `slowapi` on API endpoints

### Database (SQLAlchemy)
- [ ] Connection pool configured: `pool_size=5, max_overflow=10, pool_pre_ping=True`
- [ ] `pool_recycle=3600` to prevent stale connections
- [ ] Alembic migrations committed to repo
- [ ] Migrations run before deploying new code

### Reliability
- [ ] Pydantic validation errors return 422 (not 500)
- [ ] Try/except on all external API calls (OpenAI, Stripe, etc.)
- [ ] `/health` endpoint checks DB connection
- [ ] `uvicorn` with `--workers 2` (not single-threaded dev mode)
- [ ] `gunicorn` with `uvicorn` workers for production

### Deployment (Railway/Render/Fly)
- [ ] `Procfile` or `Dockerfile` with production start command
- [ ] `requirements.txt` pinned with `pip freeze > requirements.txt`
- [ ] `PORT` env var respected: `uvicorn app:app --host 0.0.0.0 --port $PORT`

---

## Checklist C: Express.js API

### Environment
- [ ] `dotenv` only in development (`if (process.env.NODE_ENV !== 'production')`)
- [ ] All env vars validated on startup
- [ ] `NODE_ENV=production` set in production

### Security
- [ ] `helmet()` middleware installed and active
- [ ] `cors()` configured with explicit `origin` allowlist
- [ ] `express-rate-limit` on all API routes
- [ ] Stricter rate limit on `/auth/login`, `/auth/register`
- [ ] Body parser limits: `express.json({ limit: '1mb' })` (not unlimited)
- [ ] Input validation with `zod` or `joi` on all endpoints

### Database
- [ ] `pg.Pool` with `max: 5-10` (not raw `pg.Client`)
- [ ] Connection error handling: pool emits `'error'` event
- [ ] Parameterized queries everywhere (no string concatenation)
- [ ] All queries wrapped in try/catch

### Reliability
- [ ] `process.on('uncaughtException')` logs and exits cleanly
- [ ] `process.on('unhandledRejection')` logs (doesn't exit)
- [ ] `process.on('SIGTERM')` closes server gracefully
- [ ] Global error handler middleware (last `app.use()`)
- [ ] Request timeout middleware (kills requests >30s)
- [ ] `/health` endpoint with DB check

### Performance
- [ ] Response compression: `compression()` middleware
- [ ] Async operations not blocking event loop
- [ ] No `setTimeout`/`setInterval` loops hitting DB or external APIs

---

## Checklist D: AI-Powered App (LLM Integration)

### Cost Protection (CRITICAL)
- [ ] `max_tokens` set on every API call (never unlimited)
- [ ] Using cheapest adequate model (`gpt-4o-mini` or `claude-3-haiku` for most tasks)
- [ ] Per-user monthly token/cost limit tracked in database
- [ ] Hard rate limit on AI endpoints (max 5-10 req/min/user)
- [ ] Monthly spend alert configured in AI provider dashboard
- [ ] Hard monthly budget cap configured in AI provider dashboard

### Security
- [ ] API keys only in server-side code (never in browser/client)
- [ ] User input sanitized before sending to LLM (prompt injection prevention)
- [ ] System prompt not exposed to users (it's not secret, but don't display it)
- [ ] File uploads scanned for malicious content before processing

### Reliability
- [ ] Timeout set on all LLM calls (30-60 seconds max)
- [ ] Fallback behavior when AI provider is down (cached response or graceful error)
- [ ] Streaming implemented correctly (half-received responses don't crash)
- [ ] LLM responses validated before use (don't blindly trust JSON from LLM)

### User Experience
- [ ] Loading state during AI calls (users know it's working)
- [ ] Clear error messages when AI call fails ("AI service temporarily unavailable")
- [ ] Response caching for identical/similar prompts
- [ ] Streaming enabled for long responses (don't make users wait)

---

## Checklist E: App with Payments (Stripe)

### Security (CRITICAL)
- [ ] `STRIPE_SECRET_KEY` only in server-side code (never client)
- [ ] Webhook endpoint validates `stripe-signature` header
- [ ] Idempotency keys on all payment creation requests
- [ ] Amount calculated server-side (never trust client-sent price)

### Reliability
- [ ] Webhook handler is idempotent (re-processing same event is safe)
- [ ] Failed webhook processing retried (Stripe retries 3x — your handler must be safe)
- [ ] Payment success updates DB atomically with charge creation
- [ ] Test with Stripe test mode AND test webhook events before going live

### Compliance
- [ ] PCI compliance: never log card numbers, CVV, or full card data
- [ ] Stripe.js handles card input (Stripe's iframe, not your server)
- [ ] Subscription cancellation flow exists
- [ ] Refund flow exists (even if manual)
- [ ] Terms of service and refund policy pages exist

### Testing
- [ ] Test all Stripe webhook events with `stripe trigger`
- [ ] Test payment failure scenarios (declined card, insufficient funds)
- [ ] Test subscription lifecycle (create, cancel, renew)

---

## Checklist F: App with User Authentication

### Security (CRITICAL)
- [ ] Passwords hashed with bcrypt/argon2 (min cost factor 10)
- [ ] JWT secret is 32+ random characters
- [ ] JWT expiry set (max 7 days for access token)
- [ ] Refresh token rotation implemented (or use short-lived access tokens)
- [ ] Session invalidation possible (Redis session store or DB tracking)

### Account Security
- [ ] Email verification before first login
- [ ] Password reset via email (time-limited token, single-use)
- [ ] Account lockout after N failed login attempts (prevent brute force)
- [ ] Login rate limiting: max 10 attempts per 15 minutes per IP

### Data Protection
- [ ] User can delete their account (GDPR/compliance)
- [ ] User can export their data (GDPR right to portability)
- [ ] User A cannot access User B's data (test this explicitly)
- [ ] Admin endpoints protected from regular users

### OAuth (if using)
- [ ] State parameter validation (prevents CSRF)
- [ ] `redirect_uri` whitelist configured at provider
- [ ] Access tokens stored securely (not in localStorage)

---

## Checklist G: Background Jobs / Queue Workers

### Reliability
- [ ] Job queue persisted to Redis or database (not in-memory)
- [ ] Max retries configured (3-5 is typical)
- [ ] Exponential backoff between retries
- [ ] Job timeout set (kills stuck jobs)
- [ ] Failed jobs stored for inspection (dead letter queue)

### Observability
- [ ] Job start/complete/fail logged with job ID
- [ ] Bull Board or similar dashboard for job monitoring
- [ ] Alert on job failure rate spike
- [ ] Alert on queue depth growing (jobs piling up = workers behind)

### Safety
- [ ] Jobs are idempotent (re-running same job is safe)
- [ ] No money/critical operations without idempotency check
- [ ] Batch size limited (don't process 100k records in one job)
- [ ] Memory usage monitored (long-running workers leak memory)
