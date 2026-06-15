# PROJECT-detail.md — Vibe-to-Production

## 1. Problem Statement

### The Market Gap

The developer landscape has shifted dramatically. Tools like Cursor, ChatGPT, Lovable, Bolt, and v0 have enabled a new class of developers — "vibe coders" — to build functional, complex applications without formal engineering training.

**The problem**: These tools are excellent at generating working code for the happy path. They are systematically bad at production concerns:

```
What AI coding tools generate:          What production needs:
─────────────────────────────           ─────────────────────────
Feature that works with test data   ←→  Feature that survives 10k users
Simple db.query('...')              ←→  Connection pool with retry logic
process.env.API_KEY                 ←→  Validated env with startup fail-fast
console.log('error:', err)          ←→  Structured logging + Sentry
app.post('/api/chat', handler)      ←→  Rate-limited, auth-checked, cost-tracked
npm run dev                         ←→  Zero-downtime deploy with rollback
```

**Existing tools don't close this gap**:
- Snyk, Sonarqube → security scanners, not production readiness
- Vercel/Railway docs → platform-specific, not holistic
- AWS Well-Architected → enterprise-level, not "I just want to ship"
- Stack Overflow → answers one question at a time, not systematic

### Target User Profile

**Primary**: Solo developer or small team who:
- Used AI tools to build something real (Next.js app, FastAPI backend, etc.)
- Has it working locally or on a staging URL
- Knows it's "not production ready" but doesn't know specifically what to fix
- Doesn't have a DevOps engineer or senior engineer to review

**Secondary**: Junior developers joining teams with existing codebases who need to understand what production means before touching anything.

---

## 2. Design Principles

### Principle 1: Specific Over General
Never say "add error handling." Say exactly which file, which function, and paste the code.

### Principle 2: Consequences First
Before every fix, explain: "Without this, here's exactly what happens when..."
This motivates action and helps vibe coders prioritize independently.

### Principle 3: Stack-Aware
The same concept (connection pooling) requires completely different code in Express vs FastAPI vs Next.js. The skill detects the stack and gives the right code.

### Principle 4: Cost is a First-Class Concern
AI-powered apps have a unique risk: a single viral moment or bot attack can generate enormous bills within hours. This is not mentioned in most production guides because it's new. This skill treats it as a primary concern.

### Principle 5: Smallest Viable Fix
A vibe coder launching a product doesn't need enterprise architecture. They need the minimum change that prevents the specific failure mode. Over-engineering recommendations waste their time and delay shipping.

---

## 3. Phase Design

### Phase 1: App Archaeologist
**Why it exists**: You can't prescribe fixes without understanding what you're fixing.
**Key insight**: Vibe coders often don't know exactly what stack they're running. The AI-generated code may use patterns they don't fully understand. This phase creates shared understanding.
**Output**: App Profile Card — a single-glance summary of the app's architecture and immediate red flags.

### Phase 2: Production Gap Detector
**Why it exists**: The highest-value phase. Catches the 80% of issues that cause 95% of outages.
**Key insight**: Production failures cluster around 6 categories (env config, security, reliability, database, scalability, deployment). Systematically checking all 6 catches almost everything.
**Output**: Gap report categorized by type and severity.

### Phase 3: Cost Explosion Preventer
**Why it exists**: Unique to vibe coders' era. Traditional production guides don't address AI API cost risks.
**Key insight**: A $0 fix (adding rate limiting + max_tokens) prevents a $10,000 bill. This is the highest ROI phase for AI-powered apps.
**Output**: Cost risk matrix with estimated exposure and specific mitigations.

### Phase 4: Zero-Downtime Deployer
**Why it exists**: Most vibe coders deploy by stopping the old app and starting the new one. This causes downtime and makes rollback hard.
**Key insight**: Every major platform has a built-in zero-downtime mechanism. They just need to know how to use it.
**Output**: Step-by-step deployment plan with rollback procedure for their specific platform.

### Phase 5: Observability Bootstrapper
**Why it exists**: You can't fix what you can't see. Vibe coders routinely find out their app is broken from user complaints, not from monitoring.
**Key insight**: Minimum viable observability (Sentry + UptimeRobot + structured logging) takes 2 hours and costs $0/month.
**Output**: Specific setup instructions for the free tier monitoring stack.

### Phase 6: Incident First Responder
**Why it exists**: When production is broken, panic leads to bad decisions. Having a script to follow prevents "I deleted the database while trying to fix the outage."
**Key insight**: 90% of outages are caused by 5 scenarios. Decision tree + specific commands for each scenario.
**Output**: Step-by-step recovery procedures for the most common outage types.

### Phase 7: Technical Debt Negotiator
**Why it exists**: After fixing critical issues, vibe coders need guidance on what to fix next vs. what to accept. Without guidance, they either ignore all debt (dangerous) or try to fix everything at once (paralyzing).
**Key insight**: Technical debt has compounding vs. non-compounding categories. Only compounding debt requires proactive fixing.
**Output**: Prioritized debt roadmap appropriate to the app's current user scale.

---

## 4. Script Design

### scan_codebase.py
**Purpose**: Automated detection of the most automatable production issues.
**Input**: Path to codebase root directory.
**Output**: JSON with stack detection, issue list, and score.

**What it detects automatically**:
- Hardcoded secrets (7 patterns including OpenAI keys, AWS keys, DB credentials)
- SQL injection (4 patterns across JS/Python)
- Missing health check endpoint
- Missing rate limiting
- Missing env var validation
- Missing error handling
- Missing graceful shutdown
- Missing structured logging
- Missing Sentry
- Missing input validation
- SQLite in production
- AI APIs without rate limiting (most dangerous combination)
- Local file writes (lost on redeploy)
- In-memory state (not shared across instances)
- .env not in .gitignore
- Expensive AI model selection
- N+1 query patterns

**Scoring**: Deductions per severity — CRITICAL: -20, HIGH: -8, MEDIUM: -3, LOW: -1.
Score is 0-100 with labeled tiers.

### generate_report.py
**Purpose**: Transform scan results into 5 actionable documents.
**Input**: scan.json from scan_codebase.py + metadata (title, platform).
**Output**: 5 Markdown files ready to commit to the repo.

### hooks/pre_launch_gate.py
**Purpose**: Hard binary go/no-go check before any production deployment.
**Input**: Codebase path + platform.
**Output**: Exit code 0 (safe to deploy) or 1 (blockers found).
**Use case**: Add to CI/CD pipeline to prevent deploying with critical issues.

### hooks/post_incident_review.py
**Purpose**: Generate a structured post-mortem template immediately after an incident.
**Input**: Incident title + duration.
**Output**: Populated Markdown template ready to fill in while details are fresh.

---

## 5. Reference Architecture

### platform-guides.md
Per-platform critical gotchas that aren't in the official documentation:
- Vercel: serverless DB connection problem + workarounds
- Railway: internal networking for DB/Redis
- Render: free tier spin-down problem
- Fly.io: IPv6 default + machine pause behavior
- Supabase: RLS must be enabled (the #1 security miss)
- Cloudflare Workers: 50ms CPU limit + different runtime

### common-mistakes.md
Top 10 vibe coder production mistakes with:
- The scenario (what triggers it)
- The pattern (what the code looks like)
- The fix (exact code replacement)

### production-readiness-by-type.md
7 checklists for 7 app types:
- Next.js full-stack
- FastAPI backend
- Express.js API
- AI-powered app (LLM integration)
- App with payments (Stripe)
- App with user authentication
- Background jobs / queue workers

### templates/production-essentials.md
10 copy-paste templates:
1. Env var validator
2. Health check endpoint
3. Global error handler + graceful shutdown
4. Rate limiting setup
5. Database connection pool
6. Structured logging (pino)
7. Sentry setup
8. GitHub Actions CI/CD
9. Security headers (Next.js)
10. Per-user AI usage tracking

---

## 6. Limitations

- **Cannot run the app**: Static analysis only; dynamic issues (race conditions, specific query plans) require runtime analysis
- **Language coverage**: Primary support for Node.js and Python; Go/Ruby/PHP have partial pattern coverage
- **Platform-specific issues**: Some issues only manifest on specific platforms and may not be detectable from code alone
- **Business logic**: Cannot assess whether the app's business logic is correct, only its production infrastructure
- **Third-party services**: Cannot check if external services (Stripe, SendGrid, etc.) are configured correctly — only that they're integrated safely
