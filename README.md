# 🚀 Vibe-to-Production

> *Your AI-generated app works locally. Now make it survive real users.*

A Claude Agent Skill that systematically closes every gap between "works on my machine" and a production-ready system. Designed specifically for vibe coders — developers who built real things with AI tools and now need to ship them safely.

---

## The Problem

AI coding tools (Cursor, ChatGPT, Lovable, Bolt, v0) are brilliant at generating code that works in the happy path. They consistently miss:

- Rate limiting → bot attacks your AI endpoint → $3,000 bill overnight
- Connection pooling → 10 real users → database crashes
- Error handling → one bad request → entire app goes down
- Environment variables → deploy → app crashes because DATABASE_URL is undefined
- File uploads to disk → redeploy → all user images gone
- Health checks → load balancer routes traffic to dead instance

This skill finds and fixes all of them — with exact code for your specific stack.

---

## Quick Start

### Option A: Describe your app
> "My Next.js app uses Supabase and OpenAI. Check it for production readiness."

### Option B: Paste your code
Share package.json + main server file + .env.example → full assessment

### Option C: Scan with the script
```bash
python3 scripts/scan_codebase.py --path ./my-app --report
python3 hooks/pre_launch_gate.py --path ./my-app --platform vercel
```

### Option D: Emergency (app is down NOW)
> "My app is down right now" → Immediate incident response, no preamble

---

## 7-Phase Workflow

| Phase | Name | What It Does |
|-------|------|-------------|
| 1 | App Archaeologist | Understand your stack without relying on docs |
| 2 | Production Gap Detector | Find everything that will break with real users |
| 3 | Cost Explosion Preventer | Stop AI bills, DB overages, surprise charges |
| 4 | Zero-Downtime Deployer | Deploy safely with rollback plan |
| 5 | Observability Bootstrapper | Free monitoring in 2 hours |
| 6 | Incident First Responder | Step-by-step recovery when things break |
| 7 | Technical Debt Negotiator | What to fix now vs. what can wait |

---

## Output Files

| File | Use It For |
|------|-----------|
| `PRODUCTION_READINESS_REPORT.md` | Full assessment — share with your team |
| `CRITICAL_FIXES.md` | Copy-paste fixes for urgent issues |
| `LAUNCH_CHECKLIST.md` | Go/no-go before any deployment |
| `RUNBOOK.md` | Paste in Notion/Confluence — use at 2am |
| `COST_MONITOR.md` | Monthly cost tracking + AI spend limits |

---

## Production Readiness Score

```
90-100  🟢 Production Ready    → Ship it
70-89   🟡 Nearly There        → Fix critical items, then ship
50-69   🟠 Needs Work          → Several issues to address
30-49   🔴 Not Ready           → Fundamental problems first
0-29    💀 Danger Zone         → Will fail quickly with real users
```

---

## Supported Stacks

**Frontend:** Next.js · Remix · SvelteKit · Nuxt · React/Vite
**Backend:** Express · FastAPI · Django · Flask · Hono · Elysia · NestJS
**Database:** PostgreSQL · MySQL · MongoDB · Supabase · SQLite (flagged)
**AI APIs:** OpenAI · Anthropic · Replicate · LangChain
**Platforms:** Vercel · Railway · Render · Fly.io · Docker · Cloudflare

---

## File Structure

```
vibe-to-production/
├── SKILL.md                    ← Agent entry point
├── sub-skills/                 ← 7 phase instruction files
├── scripts/                    ← scan_codebase.py, generate_report.py
├── hooks/                      ← pre_launch_gate.py, post_incident_review.py
├── references/                 ← Platform guides, common mistakes
├── checklists/                 ← Per-app-type checklists
└── templates/                  ← Copy-paste production code
```

---

*Part of the Claude Agent Skill ecosystem.*
