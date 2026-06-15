# CLAUDE.md — Vibe-to-Production

## Project Identity

**Name:** `vibe-to-production`
**Type:** Claude Agent Skill — 7-Phase Production Readiness Workflow
**Version:** 1.0.0
**Category:** Developer Tooling / DevOps for Non-DevOps Engineers
**Target User:** Vibe coders — developers who built real apps with AI assistance and need to ship them safely

---

## The Problem This Solves

> "My app works on my machine. How do I make it work for real users without it breaking?"

This is the #1 question from vibe coders, and no existing tool answers it comprehensively. Most tools either:
- Assume deep DevOps knowledge (Kubernetes docs, AWS guides)
- Only fix one part of the problem (security scanners, linters)
- Don't explain WHY things matter

This skill bridges the gap between "vibe-coded app that works locally" and "production system that survives real users."

---

## What Makes This Skill Unique

1. **Vibe-coder vocabulary**: Speaks plain English, not DevOps jargon
2. **Why-first explanations**: Every issue explains the real-world consequence before the fix
3. **Smallest viable fix**: Always recommends the minimum change that solves the problem
4. **Cost awareness**: AI app billing disasters are a real, specific concern — addressed directly
5. **Emergency mode**: If app is down RIGHT NOW, skip everything and get to the fix

---

## Architecture

```
vibe-to-production/
│
├── SKILL.md                              ← Entry point: 7-phase harness
│
├── sub-skills/
│   ├── app-archaeologist.md              ← Phase 1: Understand the app
│   ├── production-gap-detector.md        ← Phase 2: Find what will break
│   ├── cost-explosion-preventer.md       ← Phase 3: Prevent bill shock
│   ├── zero-downtime-deployer.md         ← Phase 4: Deploy safely
│   ├── observability-bootstrapper.md     ← Phase 5: Add monitoring
│   ├── incident-first-responder.md       ← Phase 6: Handle outages
│   └── technical-debt-negotiator.md      ← Phase 7: Prioritize debt
│
├── scripts/
│   ├── scan_codebase.py                  ← Auto-scan for production gaps
│   └── generate_report.py                ← Generate 5 output documents
│
├── hooks/
│   ├── pre_launch_gate.py                ← Go/no-go before deploy
│   └── post_incident_review.py           ← Post-mortem template generator
│
├── references/
│   ├── platform-guides.md               ← Vercel/Railway/Render/Fly.io guides
│   └── common-mistakes.md               ← Top 10 vibe coder mistakes + fixes
│
├── checklists/
│   └── production-readiness-by-type.md  ← Per-app-type checklists
│
├── templates/
│   └── production-essentials.md         ← Copy-paste production code
│
├── assets/
│   └── sample-production-report.md      ← Sample output
│
├── CLAUDE.md                             ← This file
├── PROJECT-detail.md
├── PROJECT-DEVELOPMENT-PHASE-TRACKING.md
└── README.md
```

---

## Quick Start

### Pure AI Mode
```
User uploads code or describes app →
"Check this app for production readiness"
```

### Script-Assisted Mode
```bash
# Scan codebase
python3 scripts/scan_codebase.py --path ./my-app --output scan.json --report

# Pre-launch gate
python3 hooks/pre_launch_gate.py --path ./my-app --platform vercel

# Generate all reports
python3 scripts/generate_report.py --scan scan.json --title "My App" --platform vercel
```

### Emergency Mode (app is down now)
```
"My app is down, help!" →
AI immediately runs Phase 6 (Incident First Responder)
```

---

## Production Readiness Score

| Score | Label |
|-------|-------|
| 90–100 | 🟢 Production Ready |
| 70–89 | 🟡 Nearly There |
| 50–69 | 🟠 Needs Work |
| 30–49 | 🔴 Not Ready |
| 0–29 | 💀 Danger Zone |

---

## Output Documents

| File | Contents |
|------|---------|
| `PRODUCTION_READINESS_REPORT.md` | Full assessment with all phases |
| `CRITICAL_FIXES.md` | Must-fix items with exact code |
| `LAUNCH_CHECKLIST.md` | Go/no-go before deployment |
| `RUNBOOK.md` | Incident response playbook |
| `COST_MONITOR.md` | Cost risks and monitoring |

---

## Supported Stacks

**Frontend Frameworks:** Next.js, Remix, SvelteKit, Nuxt, React/Vite
**Backend Frameworks:** Express, FastAPI, Django, Flask, Hono, Elysia, NestJS
**Databases:** PostgreSQL, MySQL, SQLite (flagged), MongoDB, Supabase, PlanetScale
**AI APIs:** OpenAI, Anthropic, Replicate, Hugging Face, LangChain
**Platforms:** Vercel, Railway, Render, Fly.io, Docker/VPS, Cloudflare

---

## Core Principles

1. **Smallest viable fix first** — don't recommend rewrites
2. **Explain the why** — not just what, but what goes wrong without it
3. **Stack-specific code** — exact implementation for the detected stack
4. **Cost-first for AI apps** — billing disasters are real and preventable
5. **Rollback-ready** — every deployment advice includes how to undo it
