# Sub-Skill: Incident First Responder

## Purpose
When production is broken RIGHT NOW, cut through panic with a clear step-by-step recovery process.
This phase can be activated immediately when the user says "my app is down" without running prior phases.

---

## Emergency Triage (First 2 Minutes)

Ask ONLY these 3 questions:

```
1. What exactly is broken? (site down / errors / slow / specific feature)
2. When did it start? (after deploy / randomly / gradually)
3. What platform? (Vercel / Railway / Render / VPS / etc)
```

Then go to the matching scenario below.

---

## Scenario A: "Site Is Completely Down" (5xx or no response)

### If it broke right after a deploy:
```bash
# Step 1: ROLLBACK IMMEDIATELY (don't investigate first)
# Vercel:
vercel rollback

# Railway:
railway rollback

# Render:
# Dashboard → Manual Deploy → Previous deploy → Deploy

# Fly.io:
fly releases list
fly deploy --image registry.fly.io/app:v[previous_version]

# If rolling back fixes it:
# ✅ Crisis over. Now investigate the bad deploy safely.

# If rolling back doesn't fix it:
# → Something changed in the infrastructure, not just code
# → Continue to Step 2
```

### If it broke randomly (no deploy):
```bash
# Step 1: Check platform status page
# Vercel:  vercel.statuspage.io
# Railway: status.railway.app
# Render:  status.render.com
# AWS:     status.aws.amazon.com

# If platform is down: wait. Nothing you can do.
# Tweet about it and make coffee.

# If platform is fine, Step 2:
# Check your app logs for the error
```

### Step 2: Read the logs
```bash
# Vercel:
vercel logs --limit 50

# Railway:
railway logs --tail

# Fly.io:
fly logs

# Docker/VPS:
docker logs <container_id> --tail 100
# or:
journalctl -u myapp --since "1 hour ago" -f

# What to look for:
# - Last log before silence (what was the last thing it did?)
# - "Error:" or "FATAL" or "Connection refused"
# - "Cannot find module" (bad dependency)
# - "ENOMEM" (out of memory)
# - "ECONNREFUSED" to database/redis URL
```

### Step 3: Check resources
```bash
# VPS:
df -h      # Disk full?
free -m    # Out of memory?
top        # CPU maxed?

# Railway/Render/Fly:
# Check metrics tab in dashboard

# Common: disk 100% full → app can't write logs/temp files → crashes
# Fix: delete logs, increase disk, or clear temp files
```

---

## Scenario B: "Getting 500 Errors" (App Running But Broken)

### Step 1: Find the error
```bash
# Most important: find the actual error message
# Check Sentry first (if configured)
# Then check logs

# Common 500 causes:
DATABASE_ERRORS = [
  'connection refused',           # DB is down or connection string wrong
  'connection pool exhausted',    # Too many concurrent requests
  'relation does not exist',      # Missing migration
  'column does not exist',        # Missing migration
]

CODE_ERRORS = [
  'Cannot read property of undefined',
  'is not a function',
  'Maximum call stack exceeded',
]

CONFIG_ERRORS = [
  'Missing required env var',
  'Invalid API key',
  'Unauthorized',
]
```

### Step 2: Based on error type

**"Connection refused" to database**:
```bash
# Verify database is running
# Check DATABASE_URL in env vars is correct
# Check if database has max connections exceeded

# Quick test (from your machine):
psql $DATABASE_URL -c "SELECT 1"

# If you can't connect: DB is down or URL is wrong
# If you can connect: pool exhaustion issue
# Fix pool exhaustion:
# Reduce pool size or add pgBouncer
```

**"Relation does not exist" (missing DB migration)**:
```bash
# Run migrations against production (carefully!)
# Backup database FIRST if you can

DATABASE_URL=prod_url npx prisma migrate deploy
# or:
DATABASE_URL=prod_url npm run db:migrate

# ⚠️ Only do this if you understand what the migration does
# ⚠️ If unsure, rollback the deploy first, then run migration
```

**"Missing env var"**:
```bash
# Add the missing variable immediately
vercel env add MISSING_VAR_NAME production

# Redeploy (env vars require redeploy to take effect)
vercel --prod
```

---

## Scenario C: "App Is Extremely Slow" (But Not Down)

### The 4 most common causes:

**Cause 1: Database query taking forever**
```bash
# Check slow query logs
# Look for queries > 1000ms

# Quick fix: kill long-running queries
SELECT pid, now() - query_start as duration, query
FROM pg_stat_activity
WHERE state = 'active' AND duration > interval '30 seconds';

SELECT pg_terminate_backend(pid) FROM pg_stat_activity
WHERE duration > interval '5 minutes' AND state = 'active';
```

**Cause 2: External API hanging**
```bash
# Check logs for requests waiting on external APIs
# Look for: OpenAI, Stripe, email providers, etc.

# Quick fix: add timeouts to external calls
# Long fix: add circuit breaker pattern
```

**Cause 3: Memory exhausted, garbage collection thrashing**
```bash
# Check memory usage
# If Node.js: heap usage near limit = constant GC pauses

# Quick fix: restart app (clears memory leak temporarily)
fly scale count 1  # Fly.io: force restart
railway restart    # Railway

# Real fix: find and fix the memory leak (Phase 7 issue)
```

**Cause 4: Traffic spike hitting unoptimized code**
```bash
# Check request rate in logs
# If traffic spike: scale horizontally if possible

# Fly.io:
fly scale count 3   # Scale to 3 instances

# Railway: add more replicas in dashboard

# Vercel/Netlify: auto-scales, look elsewhere for the problem

# Emergency rate limiting (add to app immediately):
# This buys time while you fix the real issue
```

---

## Scenario D: "Payments / Critical Feature Broken"

```
NEVER GUESS. VERIFY.
1. Can you reproduce it yourself?
2. Is it ALL users or some users?
3. Is it all payment methods or specific ones?

If payments are broken:
1. Check Stripe dashboard for errors
2. Check your webhook endpoint logs
3. Check your Stripe API keys haven't expired
4. Check Stripe status page: status.stripe.com

If it's a billing emergency (charging users incorrectly):
1. Pause the payment flow IMMEDIATELY (add maintenance mode to that feature)
2. Then debug
3. Manually refund any double-charges

Maintenance mode for a specific feature:
const MAINTENANCE_MODE = process.env.MAINTENANCE_PAYMENTS === 'true'
if (MAINTENANCE_MODE) {
  return res.status(503).json({
    error: 'Payment processing temporarily unavailable. We apologize for the inconvenience.'
  })
}
// Set MAINTENANCE_PAYMENTS=true in env vars while you fix
```

---

## Post-Incident Checklist (After Recovery)

```
[ ] Document what happened (even just Slack message to yourself)
[ ] Identify the root cause (what change caused this?)
[ ] Add a test that would have caught it
[ ] Add alerting for this specific failure mode
[ ] If it took > 30min to detect: improve monitoring
[ ] If rollback was needed: improve deployment process
```

---

## Incident Communication Templates

### To users (status page or email):
```
Subject: Service disruption - [date]

We experienced a disruption to [feature] from [time] to [time].

Impact: [What was affected - be specific but not technical]
Root cause: [Plain English explanation - e.g., "a database configuration change caused connection failures"]
Resolution: [What you did to fix it]
Prevention: [What you're doing to prevent recurrence]

We apologize for any inconvenience. If you have questions, reply to this email.
```

### To team (Slack):
```
🚨 INCIDENT: [service] is [down/degraded]
Started: [time]
Impact: [# users affected / features broken]
Current status: Investigating / Mitigation in progress / Resolved
Next update: in [X] minutes
Owner: @you
```
