# Sub-Skill: Zero-Downtime Deployer

## Purpose
Guide any app through its first real production deployment without killing existing users.
Includes rollback strategy for every step.

---

## Step 1: Pre-Deployment Checklist

Before touching anything in production, verify:

```
PRE-DEPLOYMENT CHECKLIST
─────────────────────────────────────────────
[ ] Build succeeds locally (npm run build / python -m pytest)
[ ] All tests pass (even if minimal)
[ ] .env.example up to date with all required vars
[ ] Database migrations are backward-compatible
[ ] Feature flags off for unfinished features
[ ] Static file storage is cloud-based (not local disk)
[ ] Health check endpoint returns 200
[ ] Secrets are in environment variables, not code
[ ] Dependencies pinned to specific versions
[ ] Git tag on the commit being deployed
─────────────────────────────────────────────
```

---

## Step 2: Deployment Strategy by Platform

### 2.1 Vercel / Netlify
**Natural zero-downtime**: These platforms handle this automatically.
- New deployment builds in parallel with live deployment
- Traffic switches atomically when build succeeds
- Instant rollback via dashboard

**Vibe coder must-dos**:
```bash
# 1. Link project
vercel link

# 2. Add env vars (one-time, not in code)
vercel env add DATABASE_URL production
vercel env add JWT_SECRET production
vercel env add OPENAI_API_KEY production

# 3. Deploy
vercel --prod

# If broken: instant rollback from dashboard
# Or: vercel rollback
```

**Database migration for Vercel** (the tricky part):
```bash
# Option A: Run migration before deploying (safe but requires DB access from local)
DATABASE_URL=prod_url npx prisma migrate deploy

# Option B: Use Vercel build command
# In vercel.json:
{
  "buildCommand": "npx prisma migrate deploy && npm run build"
}
# ⚠️ This runs migrations in Vercel's build environment
# ✅ Only works if your DB is accessible from Vercel's build network
```

### 2.2 Railway
**Strategy**: Railway deploys with health checks — traffic waits for new instance to pass health check.

```bash
# railway.toml
[deploy]
  startCommand = "npm start"
  healthcheckPath = "/health"
  healthcheckTimeout = 300

# Run migration as a one-off job before deploying new code:
railway run npx prisma migrate deploy
railway up
```

**Rollback on Railway**:
```bash
# From CLI:
railway rollback

# Or: in Railway dashboard → Deployments → select previous → Redeploy
```

### 2.3 Render
**Strategy**: Blue-green deployment built-in.

```yaml
# render.yaml
services:
  - type: web
    name: myapp
    env: node
    buildCommand: npm run build
    startCommand: npm start
    healthCheckPath: /health
    envVars:
      - key: DATABASE_URL
        fromDatabase:
          name: mydb
          property: connectionString
```

### 2.4 Fly.io
**Strategy**: Rolling deployment across instances.

```bash
# fly.toml
[[http_service]]
  internal_port = 3000

[deploy]
  strategy = "rolling"   # or "canary" for extra safety

# Deploy with health check:
fly deploy --wait-timeout 120

# Rollback:
fly releases
fly deploy --image registry.fly.io/myapp:v42  # deploy specific version
```

### 2.5 Docker + VPS (Hetzner, DigitalOcean, etc.)
**Strategy**: Manual blue-green with nginx.

```bash
# Current: nginx routes to port 3000 (v1)
# New version runs on port 3001 (v2)

# Step 1: Build and start new version
docker build -t myapp:v2 .
docker run -d -p 3001:3000 --env-file .env myapp:v2

# Step 2: Verify new version works
curl http://localhost:3001/health

# Step 3: Switch nginx
# /etc/nginx/sites-available/myapp
upstream myapp {
    server localhost:3001;  # Changed from 3000 to 3001
}

nginx -t && systemctl reload nginx

# Step 4: Stop old version
docker stop <old_container_id>

# If step 3 failed: just change nginx back to 3000
```

---

## Step 3: Database Migration Safety

### The Golden Rule
**Always migrate BEFORE deploying new code. Never after.**

Why: If migration runs after deploy, there's a window where new code runs against old schema → crashes.

### Safe Migration Patterns

#### Adding a column (safe):
```sql
-- Always add with a default or nullable
ALTER TABLE users ADD COLUMN preferences JSONB DEFAULT '{}';
-- Not: ALTER TABLE users ADD COLUMN preferences JSONB NOT NULL;
-- (^ crashes existing code that doesn't include this column in inserts)
```

#### Renaming a column (dangerous — do it in 3 deploys):
```
Deploy 1: Add new column (keep old column)
Deploy 2: Migrate data to new column, update code to use new column
Deploy 3: Remove old column
```

#### Removing a column (dangerous — do it in 2 deploys):
```
Deploy 1: Remove all references to column from code
Deploy 2: DROP COLUMN
```

---

## Step 4: Environment Variable Synchronization

Before every deployment, verify:
```bash
# Get what's currently set in production:
vercel env ls
# or: railway variables
# or: fly secrets list

# Compare with .env.example
# Every key in .env.example must be set in production
```

**Most common deployment failure**: New code requires a new env var that wasn't added to production.
App deploys, crashes on first request, rollback required.

**Prevention**:
```javascript
// validate-env.js — run this as first step of npm start
const required = Object.keys(
  JSON.parse(fs.readFileSync('.env.example', 'utf8')
    .split('\n')
    .filter(line => line && !line.startsWith('#'))
    .reduce((acc, line) => {
      const [key] = line.split('=')
      acc[key] = true
      return acc
    }, {}))
)

const missing = required.filter(k => !process.env[k])
if (missing.length > 0) {
  console.error('❌ Missing required env vars:', missing)
  process.exit(1)
}
```

---

## Step 5: Rollback Procedures

Every deployment must have a clear rollback that takes < 2 minutes.

```
ROLLBACK DECISION TREE
─────────────────────────────────────────────────
Is it < 30 minutes since deploy?
  YES → Roll back immediately, investigate on old version
  NO  → Assess: is it affecting all users or some?

All users affected?
  YES → Rollback immediately
  NO  → Hotfix may be faster than rollback

Rollback procedure by platform:
  Vercel:  vercel rollback
  Railway: railway rollback
  Render:  Dashboard → Manual Deploy → Previous deploy
  Fly.io:  fly deploy --image <previous-image>
  Docker:  docker run <previous-image> → update nginx
  K8s:     kubectl rollout undo deployment/myapp
─────────────────────────────────────────────────
```

---

## Phase 4 Output

Deployment plan specific to the user's platform:
```
DEPLOYMENT PLAN
═══════════════════════════════════════════════════
Platform: [detected platform]
Strategy: [rolling / blue-green / atomic]
Migration plan: [specific commands in order]
Rollback time: ~X minutes
─────────────────────────────────────────────────
STEP-BY-STEP COMMANDS:
1. [exact command]
2. [exact command]
3. [exact command]
...
─────────────────────────────────────────────────
IF SOMETHING BREAKS:
[exact rollback steps]
═══════════════════════════════════════════════════
```
