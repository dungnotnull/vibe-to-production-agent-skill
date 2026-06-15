# Sub-Skill: Technical Debt Negotiator

## Purpose
Give vibe coders a realistic, prioritized roadmap for improving their codebase
over time — without over-engineering or rewriting everything from scratch.
The answer is never "rewrite it in Rust."

---

## The Vibe Coder Technical Debt Reality

```
VIBE CODER'S CODEBASE AFTER 6 MONTHS IN PRODUCTION:

Things that MUST be addressed (debt that compounds):
  → Security vulnerabilities
  → No error handling in payment flows
  → No database backups
  → Missing indexes on critical tables

Things that are FINE for now (debt that doesn't compound much):
  → No TypeScript
  → Inconsistent code style
  → Some duplicated code
  → Manual deployment process

Things that are ACTUALLY fine forever for small apps:
  → No microservices
  → No GraphQL
  → No comprehensive test suite (yet)
  → Imperfect naming conventions
```

---

## Step 1: Debt Classification

### Class A: Security & Data Debt (Fix NOW regardless of roadmap)
These compound exponentially and can destroy the company.

| Debt Item | Why It Can't Wait |
|-----------|------------------|
| Plaintext passwords stored | One DB breach = all users compromised |
| SQL injection vulnerability | Anyone can read/delete your database |
| User data exposed to other users | Instant GDPR/legal liability |
| No database backups | One mistake = all data gone forever |
| Hardcoded API keys in git history | Anyone who clones your repo has them |

**Action**: Fix before any new features. Non-negotiable.

### Class B: Reliability Debt (Fix before scaling)
These are fine with 50 users, catastrophic with 5,000.

| Debt Item | When It Bites You |
|-----------|-----------------|
| No error handling | Grows from minor to outage as traffic increases |
| Connection pool not configured | First traffic spike takes down the DB |
| N+1 queries everywhere | Tables grow → queries slow → app dies |
| No rate limiting | First viral moment = huge bill or DDoS |
| Local file storage for uploads | First redeploy loses all user files |

**Action**: Fix before any growth/marketing push.

### Class C: Maintainability Debt (Fix when it slows you down)
These hurt developers, not users.

| Debt Item | When It's Worth Fixing |
|-----------|----------------------|
| No tests | When you're afraid to change code |
| Duplicated business logic | When you update one copy but forget another |
| Inconsistent error handling | When debugging takes > 2x longer than it should |
| Massive files (1000+ lines) | When PRs take forever to review |
| No TypeScript | When runtime type errors are common |

**Action**: Fix opportunistically when touching related code.

### Class D: Architecture Debt (Only fix if you're hitting real limits)
These are almost always premature optimization.

| Debt Item | When to Actually Address It |
|-----------|---------------------------|
| Monolith → microservices | When 2+ teams ship the same codebase independently |
| REST → GraphQL | When frontend teams are blocked waiting for API changes |
| PostgreSQL → specialized DB | When you've confirmed PostgreSQL is the actual bottleneck |
| Custom auth → auth provider | When auth bugs are frequent and costly to fix |
| No CI/CD pipeline | When deploys take > 30 min or break frequently |

**Action**: Only when you're hitting the actual limit. Most small apps never do.

---

## Step 2: The "Two Pizza Team" Prioritization

If you have 40 hours of debt to address and 4 hours per week to spend on it:

### Week 1-2: Security & Data (8h)
- [ ] Audit and rotate all API keys that may have been exposed (1h)
- [ ] Add database backup (1h to set up, automated after)
- [ ] Fix any SQL injection vulnerabilities (2h)
- [ ] Validate bcrypt/proper password hashing (1h)
- [ ] Audit data access (can User A see User B's data?) (3h)

### Week 3-4: Reliability (8h)
- [ ] Add try/catch to all async route handlers (2h)
- [ ] Configure database connection pool (1h)
- [ ] Fix top 3 N+1 query patterns (3h)
- [ ] Add rate limiting to API endpoints (1h)
- [ ] Move file uploads to S3/cloud storage (1h)

### Month 2: Maintainability (as you go)
- [ ] Add tests to payment and auth flows (4h)
- [ ] Extract duplicated code into shared utilities (ongoing)
- [ ] Set up basic CI/CD (GitHub Actions) (2h)

### Month 3+: Architecture (only if needed)
- [ ] Evaluate if any bottlenecks are actually architecture issues
- [ ] Make changes based on real measured constraints, not assumed ones

---

## Step 3: The "Don't Rewrite" Heuristic

Before considering a rewrite of any component, verify:

```
Is the current code causing actual, measurable problems?
  NO → Don't rewrite it. Leave it alone.

Is it causing security, data loss, or user-facing reliability issues?
  YES → Fix the specific issue, not the whole thing

Is it slowing down development significantly?
  YES → Refactor incrementally, don't rewrite completely

Is it a fundamental architectural limitation (can't add the feature any other way)?
  YES → Consider a targeted replacement, not a full rewrite
```

**The rewrite death trap**: Most vibe coder rewrites:
1. Take 3-5x longer than estimated
2. Introduce new bugs while "fixing" old ones
3. Result in code that's different but not better
4. Delay shipping real features users want

---

## Step 4: Debt Tracking

Create a simple debt register:

```markdown
# TECH_DEBT.md

## CRITICAL (Block launch/growth)
- [ ] #001 No database backups configured | Owner: @me | Due: before launch
- [ ] #002 User session tokens stored in localStorage | Owner: @me | Due: before launch

## HIGH (Fix this sprint)
- [ ] #003 N+1 query in /api/posts endpoint | Owner: @me | Due: this sprint
- [ ] #004 Missing rate limiting on /api/search | Owner: @me | Due: this sprint

## MEDIUM (Fix this month)
- [ ] #005 Add try/catch to all async handlers | Owner: @me | Due: end of month

## LOW (Backlog)
- [ ] #006 Consolidate duplicate validation logic
- [ ] #007 Add TypeScript strict mode
- [ ] #008 Set up GitHub Actions CI
```

---

## Step 5: The Vibe Coder's "Good Enough" Thresholds

Help the user understand what "good enough" looks like at each stage:

### 0-100 users: Optimize for iteration speed
```
✅ Good enough:
  - Works reliably
  - No security holes
  - Can deploy without drama
  - Can debug when things break

❌ Don't need yet:
  - Tests (except for auth/payments)
  - Microservices
  - Redis caching
  - CDN
  - Load testing
```

### 100-10,000 users: Optimize for reliability
```
✅ Good enough:
  - All the 0-100 stuff
  - Basic monitoring and alerting
  - Automated backups
  - Rate limiting
  - Proper connection pooling

❌ Don't need yet:
  - Multi-region deployment
  - Horizontal scaling (usually)
  - GraphQL
  - Event sourcing
  - Comprehensive test coverage
```

### 10,000+ users: Optimize for scale
```
Now you actually need:
  - Load testing results (not guesses)
  - Performance benchmarks
  - Measured bottlenecks
  - Capacity planning
  - On-call rotation

But only fix what's actually measured as a problem.
```

---

## Phase 7 Output

```
TECHNICAL DEBT ROADMAP
═══════════════════════════════════════════════════
CURRENT STAGE: [0-100 / 100-10k / 10k+ users]

MUST FIX (blocking growth or safety):
  1. [issue] — ~[X]h — [why it can't wait]
  2. [issue] — ~[X]h — [why it can't wait]

FIX THIS MONTH:
  1. [issue] — ~[X]h
  2. [issue] — ~[X]h

BACKLOG (revisit when hitting real limits):
  1. [issue]
  2. [issue]

EXPLICITLY NOT DOING (and why):
  - Microservices: not needed until [condition]
  - Rewrite in [X]: current stack is fine for [Y] users
  - GraphQL: REST is working, no frontend bottleneck identified

ESTIMATED TOTAL DEBT REMEDIATION: ~[X]h
WEEKLY DEBT REDUCTION PACE: ~[Y]h/week
ESTIMATED CLEAN-UP TIME: [Z] weeks
═══════════════════════════════════════════════════
```
