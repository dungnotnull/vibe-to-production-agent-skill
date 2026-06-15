# Sub-Skill: Cost Explosion Preventer

## Purpose
Identify every pattern that generates surprise cloud bills. Vibe coders routinely get
$500-$50,000 bills they didn't expect. This phase prevents that.

---

## The Cost Explosion Taxonomy

### Type 1: API Cost Explosions (Most Common for AI Apps)

#### C1.1 Unbounded LLM Usage
**The scenario**: No limits on how much a user can call your AI endpoint.
One viral Reddit post → thousands of users → $3,000 OpenAI bill in 24 hours.

**Detection**: LLM API calls without any of:
- Per-user request limits
- Per-user token limits
- Global daily/monthly spend limit
- Cost alerts configured

**Fix**:
```javascript
// Hard spend limit using OpenAI usage tiers
// 1. Set a monthly budget limit in OpenAI dashboard → enables auto-cutoff
// 2. Track usage per user in your database
// 3. Soft limit users before they hit the hard limit

async function callAI(userId, prompt) {
  // Check user's monthly usage
  const usage = await db.getUserMonthlyTokens(userId)
  if (usage > 100_000) { // 100k tokens per user per month
    throw new Error('Monthly AI limit reached. Upgrade to continue.')
  }

  const response = await openai.chat.completions.create({
    model: 'gpt-4o-mini', // NOT gpt-4 unless necessary - 30x cheaper
    messages: [{ role: 'user', content: prompt }],
    max_tokens: 1000, // Hard cap per request
  })

  // Track usage
  await db.addTokenUsage(userId, response.usage.total_tokens)
  return response
}
```

#### C1.2 Model Selection Mismatch
Cost comparison (per 1M tokens, approximate):
```
gpt-4o:           $5 input  / $15 output
gpt-4o-mini:      $0.15 / $0.60          → 30-100x cheaper, adequate for most tasks
gpt-3.5-turbo:    $0.50 / $1.50
claude-3-opus:    $15 / $75
claude-3-haiku:   $0.25 / $1.25         → cheapest Anthropic, very capable
claude-sonnet-4:  $3 / $15
```

**Flag**: Using `gpt-4` or `claude-opus` for tasks that `gpt-4o-mini` or `claude-haiku` handles fine
(simple Q&A, formatting, classification, summarization).

#### C1.3 Prompt Token Waste
**Detection**:
```javascript
// 🔴 Sending entire conversation history every time
const messages = [...allPreviousMessages, newMessage] // grows unbounded
// After 50 messages: sending 10,000+ tokens per request

// ✅ Sliding window + summarization
const recentMessages = allMessages.slice(-10) // keep last 10 messages
// Or summarize old context:
const summary = await summarizeConversation(oldMessages)
const messages = [{ role: 'system', content: summary }, ...recentMessages, newMessage]
```

#### C1.4 Missing Response Streaming Cache
**The problem**: Same question asked 1000 times = 1000 LLM calls.
For deterministic responses, cache them.

```javascript
import { createHash } from 'crypto'

async function getCachedAIResponse(prompt, systemPrompt) {
  const cacheKey = createHash('md5')
    .update(systemPrompt + prompt)
    .digest('hex')

  const cached = await redis.get(`ai:${cacheKey}`)
  if (cached) return JSON.parse(cached)

  const response = await callOpenAI(prompt, systemPrompt)
  await redis.setex(`ai:${cacheKey}`, 3600, JSON.stringify(response)) // 1hr cache
  return response
}
```

---

### Type 2: Database Cost Explosions

#### C2.1 Query Amplification
**The scenario**: One user action triggers thousands of database queries.
At $0.05/million queries (PlanetScale), this can still add up.
At Supabase, it eats your row limit.

**Detection patterns**:
- Loops with database calls inside
- Recursive queries without depth limits
- Unindexed columns causing full table scans (reads entire table for each query)

#### C2.2 Uncontrolled Data Growth
**The scenario**: App stores data forever with no cleanup strategy.
Your $25/month database plan supports 10GB. 6 months later it's 50GB.

**Fix**: Identify what data can be:
- Archived after 90 days (move to cheaper storage)
- Deleted after 1 year (if not legally required to keep)
- Aggregated (keep summary stats, delete raw events)

```sql
-- Automatic cleanup job (run daily)
DELETE FROM user_sessions WHERE created_at < NOW() - INTERVAL '30 days';
DELETE FROM logs WHERE created_at < NOW() - INTERVAL '90 days';
DELETE FROM temp_uploads WHERE created_at < NOW() - INTERVAL '24 hours';
```

---

### Type 3: Compute Cost Explosions

#### C3.1 Infinite Loop / Runaway Jobs
**The scenario**: Background job gets stuck in a retry loop.
Each retry calls external APIs. Runs for 72 hours. Costs $800.

**Fix**:
```javascript
// Always set max retries and backoff
const job = await queue.add('process-data', data, {
  attempts: 3,                    // Max 3 attempts, then fail
  backoff: {
    type: 'exponential',
    delay: 1000,                  // 1s, 2s, 4s between retries
  },
  timeout: 30000,                 // Kill job if it runs >30 seconds
})
```

#### C3.2 Memory Leaks Causing Constant Restarts
**The scenario**: App leaks memory, restarts every 2 hours.
Each restart triggers cold start charges on serverless platforms.
On PaaS, constant crashes can trigger auto-scaling.

**Detection**: Memory usage only goes up, never down. Process restarts on schedule.

**Common causes**:
- Event listeners added but never removed
- Closures holding references to large objects
- Caching without eviction policy

#### C3.3 Auto-scaling Without Limits
**The scenario**: Traffic spike → platform scales to 50 instances → $2,000 bill.

**Fix**: Always set maximum instance/concurrency limits on:
- AWS: Set max capacity on Auto Scaling Groups
- Railway: Set max replicas
- Fly.io: Set max machines in fly.toml
- Vercel: Understand concurrent function limits on your plan

---

### Type 4: Storage Cost Explosions

#### C4.1 Storing Without Lifecycle Policies
**The scenario**: Every user upload goes to S3. No cleanup. 1 year later: $500/month storage bill.

**Fix**:
```javascript
// S3 lifecycle policy (set via AWS console or IaC)
// - Move to S3 Infrequent Access after 30 days
// - Move to Glacier after 90 days
// - Delete after 1 year (or per your retention policy)

// When user deletes account, delete their files:
async function deleteUserData(userId) {
  const files = await db.getUserFiles(userId)
  await Promise.all(files.map(file =>
    s3.deleteObject({ Bucket: BUCKET, Key: file.s3Key }).promise()
  ))
}
```

#### C4.2 Logs Sent to Expensive Service
**The scenario**: Every request logs to Datadog/Splunk/Papertrail at $150/month.
Free tier only covers 500MB/day. App logs 5GB/day.

**Fix**: Log sampling for non-critical paths, structured logging to reduce volume.

---

### Type 5: Third-Party API Cost Explosions

#### C5.1 Stripe Webhooks Without Idempotency
**The scenario**: Stripe retries your webhook 3 times (your endpoint was slow).
You process the payment 3 times. Now you charged the user 3x and have a support nightmare.

**Fix**:
```javascript
app.post('/webhooks/stripe', async (req, res) => {
  const eventId = req.body.id

  // Check if already processed
  const processed = await redis.get(`stripe:${eventId}`)
  if (processed) {
    return res.json({ received: true }) // Idempotent response
  }

  // Process the event
  await handleStripeEvent(req.body)

  // Mark as processed
  await redis.setex(`stripe:${eventId}`, 86400, 'processed') // 24hr memory
  res.json({ received: true })
})
```

#### C5.2 Email API Abuse
**The scenario**: Bug in notification system sends 10,000 emails instead of 100.
At $0.001/email (SendGrid), that's $10 — but it gets your domain blacklisted.
More common: email loop (email triggers email triggers email).

**Fix**:
```javascript
// Always validate email send volume before sending
async function sendBulkEmail(recipients, template) {
  if (recipients.length > 1000) {
    throw new Error(`Refusing to send ${recipients.length} emails without explicit approval`)
  }
  // ... send
}
```

---

## Cost Risk Score Matrix

For each identified risk, estimate:
```
Monthly cost if exploited:
  < $10:    🟢 Acceptable risk
  $10-100:  🟡 Worth fixing soon
  $100-1k:  🟠 Fix before launch
  > $1k:    🔴 Fix before launch, add hard limits
```

## Phase 3 Output

```
═══════════════════════════════════════════════════
COST RISK REPORT
═══════════════════════════════════════════════════
RISK                          MONTHLY EXPOSURE    SEVERITY
───────────────────────────────────────────────────
Unbounded AI usage            $0 - $10,000+      🔴 CRITICAL
Missing LLM cache             $200-$2,000/mo     🟠 HIGH
No rate limiting              $50-$500/mo        🟠 HIGH
...
───────────────────────────────────────────────────
ESTIMATED MAX MONTHLY BILL WITHOUT FIXES: $X,XXX
ESTIMATED BILL AFTER FIXES:               $XX
═══════════════════════════════════════════════════
```
