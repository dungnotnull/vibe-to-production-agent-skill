# Sub-Skill: App Archaeologist

## Purpose
Understand any codebase without relying on documentation. Build a complete mental model
of what the app does, how it's built, and where the bodies are buried — before touching anything.

---

## Step 1: Input Collection

Ask the user for ONE of these (in order of preference):
1. Paste key files (package.json/requirements.txt + main entry file + .env.example)
2. Share repo URL (GitHub/GitLab/Bitbucket)
3. Describe the app in plain English
4. Share an error message / crash log

---

## Step 2: Stack Detection

From the input, identify:

### Language & Runtime
```
Node.js signals:    package.json, .js/.ts files, node_modules
Python signals:     requirements.txt, pyproject.toml, .py files
Go signals:         go.mod, .go files
Ruby signals:       Gemfile, .rb files
PHP signals:        composer.json, .php files
```

### Framework Detection
```
FRONTEND:
  Next.js:        next.config.js, "next" in package.json
  Remix:          remix.config.js
  SvelteKit:      svelte.config.js
  Nuxt:           nuxt.config.ts
  Vite + React:   vite.config.ts + React imports
  Plain React:    CRA or custom webpack

BACKEND:
  Express:        express in package.json
  FastAPI:        fastapi in requirements.txt, @app.get decorators
  Django:         django in requirements.txt, settings.py
  Flask:          flask in requirements.txt
  Hono:           hono in package.json
  Elysia:         elysia in package.json (Bun)
  Nest.js:        @nestjs/ packages

FULL-STACK FRAMEWORKS:
  Next.js API routes
  SvelteKit endpoints
  Remix loaders/actions
  Laravel (PHP)
  Rails (Ruby)
```

### Database Detection
```
PostgreSQL:      pg, postgres, psycopg2, prisma with postgresql
MySQL:           mysql2, mysql-connector-python, sequelize
SQLite:          better-sqlite3, sqlite3 (⚠️ not for production with multiple instances)
MongoDB:         mongoose, pymongo, motor
Redis:           ioredis, redis-py (cache or primary store?)
Supabase:        @supabase/supabase-js (Postgres under the hood)
Firebase:        firebase, @firebase/
PlanetScale:     planetscale driver
Turso:           @libsql/client
```

### AI/LLM Detection (COST RISK)
```
OpenAI:          openai package, OPENAI_API_KEY in .env
Anthropic:       @anthropic-ai/sdk, ANTHROPIC_API_KEY
Replicate:       replicate package
Hugging Face:    @huggingface/inference
LangChain:       langchain package
LlamaIndex:      llama-index package
Vercel AI SDK:   ai package from vercel
```

### Hosting/Deployment Signals
```
Vercel:          vercel.json, .vercel folder
Railway:         railway.json or railway.toml
Render:          render.yaml
Fly.io:          fly.toml
Docker:          Dockerfile, docker-compose.yml
AWS:             aws-cdk, serverless.yml, .aws folder
Cloudflare:      wrangler.toml
```

### Auth Detection
```
NextAuth/Auth.js:    next-auth package
Clerk:               @clerk/nextjs or @clerk/clerk-sdk-node
Lucia:               lucia package
Custom JWT:          jsonwebtoken, jose packages
Supabase Auth:       supabase.auth usage
Firebase Auth:       firebase/auth usage
Magic Link:          magic-sdk
```

---

## Step 3: Architecture Pattern Recognition

### Pattern: Monolith
Single codebase handles everything — routing, business logic, database, rendering.
Note: Simple to deploy, but single point of failure.

### Pattern: API + Frontend (separated)
Frontend (React/Vue/Svelte) calls a separate backend API.
Note: CORS configuration is usually broken; env vars often confused between frontend/backend.

### Pattern: Serverless Functions
Deployed as individual functions (Vercel functions, AWS Lambda, Cloudflare Workers).
Note: Cold starts, execution time limits, stateless (no in-memory cache between requests).

### Pattern: Background Jobs + Web
Web server + separate job processor (Bull, Celery, RQ, inngest).
Note: Queue connection management is often forgotten; jobs fail silently.

### Pattern: AI App
LLM calls are in the critical path of user requests.
Note: Timeout risks, streaming complexity, cost per request unpredictable.

---

## Step 4: Dependency Risk Scan

From package.json / requirements.txt, flag:

### 🔴 High-Risk Dependency Patterns
```
* pinned to exact version with no update strategy → security vulnerabilities pile up
* "latest" as version → breaks silently on deploy
* packages with known vulnerabilities (check npm audit / pip audit signals)
* abandoned packages (last update > 2 years, 0 recent PRs)
* packages that are wrappers for paid services (unexpected cost)
```

### 🟠 Medium-Risk Patterns
```
* Too many dependencies (>100 for simple app) → large bundle, slow cold starts
* Multiple packages doing the same thing (3 different HTTP clients)
* Dev dependencies in production bundle
```

---

## Step 5: Entry Point Analysis

Identify and document:

```
1. How does the app start?
   (npm start / python main.py / uvicorn app:app / node server.js)

2. What port does it listen on?
   (hardcoded? from env? PORT=3000 vs process.env.PORT)

3. How does it connect to the database?
   (connection string hardcoded? from env? connection pool configured?)

4. How does it handle environment configuration?
   (dotenv? process.env directly? config file?)

5. Does it have a health check endpoint?
   (GET /health or GET /api/health → critical for load balancers)
```

---

## Step 6: Secret & Configuration Audit

Scan for:

### 🔴 CRITICAL: Hardcoded Secrets
```python
# Patterns that indicate hardcoded secrets:
patterns = [
    r'api_key\s*=\s*["\'][a-zA-Z0-9_-]{20,}["\']',
    r'secret\s*=\s*["\'][a-zA-Z0-9_-]{20,}["\']',
    r'password\s*=\s*["\'][^\'"]{8,}["\']',
    r'sk-[a-zA-Z0-9]{20,}',   # OpenAI key pattern
    r'AKIA[A-Z0-9]{16}',        # AWS key pattern
    r'mongodb\+srv://[^@]+:[^@]+@',  # MongoDB with credentials
    r'postgres://[^@]+:[^@]+@',      # Postgres with credentials
]
```

### 🟠 HIGH: Missing Environment Variable Validation
Signs that the app doesn't validate required env vars on startup:
- No check that DATABASE_URL is set before connecting
- No check that API keys exist before making requests
- Will crash with confusing error instead of clear "Missing: DATABASE_URL"

### ✅ Good Pattern to Note
```javascript
// This is what good env validation looks like:
const requiredEnvVars = ['DATABASE_URL', 'OPENAI_API_KEY', 'JWT_SECRET']
requiredEnvVars.forEach(varName => {
  if (!process.env[varName]) {
    throw new Error(`Missing required environment variable: ${varName}`)
  }
})
```

---

## Phase 1 Output: App Profile Card

```
═══════════════════════════════════════════════════
APP PROFILE CARD
═══════════════════════════════════════════════════
App Type:        [description of what app does]
Tech Stack:      [language] + [framework] + [database]
Architecture:    [monolith / API+frontend / serverless / etc]
Deployment:      [current or planned platform]
Auth:            [auth method or "none detected"]
External APIs:   [list with cost risk flags]
AI/LLM Usage:    [yes/no + which providers]
Database:        [type + ORM/query builder]
Background Jobs: [yes/no + queue system]
─────────────────────────────────────────────────
IMMEDIATE RED FLAGS:
  🔴 [critical findings]
  🟠 [high risk findings]
  🟡 [medium risk findings]
═══════════════════════════════════════════════════
```

Then present Phase Summary before proceeding to Phase 2.
