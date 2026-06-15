#!/usr/bin/env python3
"""
Vibe-to-Production — Report Generator
Generates all 5 output documents from scan results.

Usage:
    python scripts/generate_report.py --scan scan.json --output-dir ./prod-report
    python scripts/generate_report.py --scan scan.json --title "My App" --platform vercel
"""

import argparse
import json
from pathlib import Path
from datetime import datetime


SEVERITY_ICONS = {'CRITICAL': '🔴', 'HIGH': '🟠', 'MEDIUM': '🟡', 'LOW': '🟢'}
SEVERITY_ORDER = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']


def load_scan(path: str) -> dict:
    return json.loads(Path(path).read_text())


def score_bar(score: int) -> str:
    filled = score // 10
    return '█' * filled + '░' * (10 - filled)


# ─── Document 1: Production Readiness Report ─────────────────────────────────

def generate_production_report(scan: dict, meta: dict, output_dir: Path):
    stack = scan.get('stack', {})
    summary = scan.get('summary', {})
    issues = scan.get('issues', [])
    score = summary.get('score', 0)
    label = summary.get('label', 'Unknown')

    by_sev = summary.get('by_severity', {})
    by_cat = summary.get('by_category', {})

    lines = [
        f"# Production Readiness Report\n",
        f"**App:** {meta.get('title', scan.get('path', 'Unknown'))}  ",
        f"**Scan Date:** {datetime.now().strftime('%Y-%m-%d %H:%M')}  ",
        f"**Platform:** {meta.get('platform', 'Not specified')}  \n",
        "---\n",
        f"## Production Readiness Score\n",
        f"```",
        f"Score: {score}/100  [{score_bar(score)}]",
        f"Label: {label}",
        f"```\n",
        "## Issue Summary\n",
        "| Severity | Count | Impact |",
        "|----------|-------|--------|",
        f"| 🔴 CRITICAL | {by_sev.get('CRITICAL', 0)} | Must fix before launch |",
        f"| 🟠 HIGH | {by_sev.get('HIGH', 0)} | Fix before first users |",
        f"| 🟡 MEDIUM | {by_sev.get('MEDIUM', 0)} | Fix before growth |",
        f"| 🟢 LOW | {by_sev.get('LOW', 0)} | Fix when convenient |",
        f"| **Total** | **{summary.get('total_issues', 0)}** | |",
        "\n## Stack Profile\n",
        f"- **Language:** {stack.get('language', 'Unknown')}",
        f"- **Framework:** {stack.get('framework', 'Unknown')}",
        f"- **Database:** {', '.join(stack.get('database', ['Not detected']))}",
        f"- **Auth:** {', '.join(stack.get('auth', ['Not detected']))}",
        f"- **TypeScript:** {'Yes ✅' if stack.get('has_typescript') else 'No'}",
        f"- **Tests:** {'Yes ✅' if stack.get('has_tests') else 'No ⚠️'}",
        f"- **Docker:** {'Yes ✅' if stack.get('has_docker') else 'No'}",
        f"- **AI APIs:** {', '.join(stack.get('ai_apis', ['None'])) + ' ⚠️ cost risk' if stack.get('ai_apis') else 'None'}",
    ]

    if stack.get('hosting_signals'):
        lines.append(f"- **Hosting Signals:** {', '.join(stack['hosting_signals'])}")

    lines.append("\n---\n")
    lines.append("## Detailed Issues\n")

    for severity in SEVERITY_ORDER:
        sev_issues = [i for i in issues if i.get('severity') == severity]
        if not sev_issues:
            continue
        lines.append(f"### {SEVERITY_ICONS[severity]} {severity} Issues ({len(sev_issues)})\n")
        for i, issue in enumerate(sev_issues, 1):
            loc = f" — `{issue.get('file')}:{issue.get('line')}`" if issue.get('file') and issue.get('line') else (
                  f" — `{issue.get('file')}`" if issue.get('file') else "")
            lines.append(f"#### [{issue.get('code', '?')}] {issue.get('title', 'Unknown')}{loc}\n")
            lines.append(f"**Category:** {issue.get('category', 'unknown').title()}  ")
            lines.append(f"**Description:** {issue.get('description', '—')}  ")
            if issue.get('fix'):
                lines.append(f"**Fix:** {issue.get('fix')}  ")
            lines.append("")

    lines += [
        "---\n",
        "## Next Steps\n",
        "1. Start with all 🔴 CRITICAL issues — these are blocking",
        "2. Address 🟠 HIGH issues before any marketing/growth",
        "3. Work through 🟡 MEDIUM issues over the next month",
        "4. Tackle 🟢 LOW issues opportunistically",
        f"\n*See `CRITICAL_FIXES.md` for exact code to copy-paste for each critical issue.*",
    ]

    (output_dir / 'PRODUCTION_READINESS_REPORT.md').write_text('\n'.join(lines))
    print("✅ PRODUCTION_READINESS_REPORT.md")


# ─── Document 2: Critical Fixes ───────────────────────────────────────────────

def generate_critical_fixes(scan: dict, meta: dict, output_dir: Path):
    issues = scan.get('issues', [])
    critical = [i for i in issues if i.get('severity') == 'CRITICAL']
    high = [i for i in issues if i.get('severity') == 'HIGH']

    lines = [
        f"# Critical Fixes — Action Required Now\n",
        f"**App:** {meta.get('title', 'My App')}  ",
        f"**Date:** {datetime.now().strftime('%Y-%m-%d')}  ",
        f"**Critical issues:** {len(critical)}  ",
        f"**High issues:** {len(high)}  \n",
        "---\n",
    ]

    if critical:
        lines.append("## 🔴 CRITICAL — Fix Before Any Launch\n")
        lines.append("*These issues represent security holes, data loss risks, or complete failure scenarios.*\n")
        for i, issue in enumerate(critical, 1):
            lines += [
                f"### {i}. {issue.get('title', 'Issue')} `[{issue.get('code')}]`\n",
                f"**Location:** {issue.get('file', 'Across codebase')}  ",
                f"**Problem:** {issue.get('description', '—')}  \n",
                f"**Fix:**  ",
                f"{issue.get('fix', 'See AI agent for specific fix')}  \n",
                "---\n",
            ]
    else:
        lines.append("## 🔴 CRITICAL Issues\n\n✅ No critical issues detected!\n\n---\n")

    if high:
        lines.append("## 🟠 HIGH — Fix Before First Real Users\n")
        for i, issue in enumerate(high, 1):
            lines += [
                f"### {i}. {issue.get('title', 'Issue')} `[{issue.get('code')}]`\n",
                f"**Location:** {issue.get('file', 'Across codebase')}  ",
                f"**Problem:** {issue.get('description', '—')}  ",
                f"**Fix:** {issue.get('fix', 'See AI agent for specific fix')}  \n",
            ]

    (output_dir / 'CRITICAL_FIXES.md').write_text('\n'.join(lines))
    print("✅ CRITICAL_FIXES.md")


# ─── Document 3: Launch Checklist ─────────────────────────────────────────────

def generate_launch_checklist(scan: dict, meta: dict, output_dir: Path):
    stack = scan.get('stack', {})
    issues = scan.get('issues', [])
    critical_codes = {i.get('code') for i in issues if i.get('severity') == 'CRITICAL'}
    high_codes = {i.get('code') for i in issues if i.get('severity') == 'HIGH'}

    def check(condition, label):
        icon = '✅' if condition else '❌'
        return f"- [{'' if condition else ' '}] {icon} {label}"

    lines = [
        f"# Launch Checklist\n",
        f"**App:** {meta.get('title', 'My App')}  ",
        f"**Platform:** {meta.get('platform', 'Unknown')}  ",
        f"**Date:** {datetime.now().strftime('%Y-%m-%d')}  \n",
        "> ✅ = Already done  ❌ = Must complete before launch\n",
        "---\n",
        "## 🔐 Security (All must be ✅ before launch)\n",
        check('SEC-001' not in critical_codes and 'SEC-002' not in critical_codes,
              "No hardcoded secrets or API keys in code"),
        check('SEC-010' not in critical_codes, "No SQL injection vulnerabilities"),
        check('SEC-030' not in high_codes, "Rate limiting configured on API endpoints"),
        check('SEC-031' not in high_codes, "Input validation on all user-facing endpoints"),
        "- [ ] All secrets stored in environment variables (not in code or .env in git)",
        "- [ ] .env is in .gitignore",
        "- [ ] Authentication required on all data-modification endpoints",
        "- [ ] CORS configured for production domain only",
        "\n## 🗄️  Database (All must be ✅ before launch)\n",
        check('sqlite' not in str(stack.get('database', [])), "Not using SQLite in production"),
        check('DB-001' not in {i.get('code') for i in issues}, "Production-grade database configured"),
        "- [ ] Database backups configured and tested",
        "- [ ] All migrations applied to production",
        "- [ ] Connection pooling configured",
        "- [ ] Database URL in environment variable",
        "\n## 🚦 Reliability (All must be ✅ before launch)\n",
        check('REL-010' not in {i.get('code') for i in issues}, "/health endpoint exists and returns 200"),
        check('REL-012' not in {i.get('code') for i in issues}, "Global error handling configured"),
        check('REL-011' not in {i.get('code') for i in issues}, "Env var validation on startup"),
        "- [ ] App restarts automatically on crash (process manager or platform handles this)",
        "- [ ] Graceful shutdown handler in place",
        "\n## 📊 Observability (Should be ✅ before launch)\n",
        check('OBS-002' not in {i.get('code') for i in issues}, "Error tracking (Sentry) configured"),
        check('OBS-001' not in {i.get('code') for i in issues}, "Structured logging in place"),
        "- [ ] Uptime monitoring configured (UptimeRobot or similar)",
        "- [ ] Alert channel set up (Slack/email) for downtime",
        "\n## 💰 Cost Protection (Must be ✅ if using AI APIs)\n",
    ]

    if stack.get('ai_apis'):
        lines += [
            check('COST-010' not in critical_codes, "Per-user rate limits on AI endpoints"),
            "- [ ] Monthly spend alert configured in AI provider dashboard",
            "- [ ] Hard spend limit configured (monthly cap)",
            "- [ ] Model selection reviewed (using cheapest adequate model)",
        ]
    else:
        lines.append("- [x] ✅ No AI APIs detected — skip this section")

    lines += [
        "\n## ☁️  Deployment\n",
        "- [ ] Environment variables set in production platform",
        "- [ ] Build succeeds (npm run build / equivalent) without errors",
        "- [ ] Health check passes after deploy",
        "- [ ] Rollback procedure documented and tested",
        "- [ ] Custom domain configured (if applicable)",
        "- [ ] SSL/HTTPS enabled",
        "\n---\n",
        "## Go/No-Go Decision\n",
        "```",
        "All 🔐 Security items: ___/8",
        "All 🗄️  Database items:  ___/5",
        "All 🚦 Reliability items: ___/5",
        "",
        "DECISION: GO ✅ / NO-GO ❌",
        "```",
    ]

    (output_dir / 'LAUNCH_CHECKLIST.md').write_text('\n'.join(lines))
    print("✅ LAUNCH_CHECKLIST.md")


# ─── Document 4: Runbook ─────────────────────────────────────────────────────

def generate_runbook(scan: dict, meta: dict, output_dir: Path):
    stack = scan.get('stack', {})
    platform = meta.get('platform', 'unknown')

    # Platform-specific rollback commands
    rollback_cmd = {
        'vercel': 'vercel rollback',
        'railway': 'railway rollback',
        'render': 'Dashboard → Deployments → Previous → Redeploy',
        'fly': 'fly releases list && fly deploy --image registry.fly.io/app:v[N-1]',
        'docker': 'docker run <previous-image> && update nginx upstream',
    }.get(platform.lower(), 'Check your platform dashboard → Deployments → Previous version')

    log_cmd = {
        'vercel': 'vercel logs --limit 100',
        'railway': 'railway logs --tail',
        'render': 'render logs (from dashboard)',
        'fly': 'fly logs',
        'docker': 'docker logs <container_id> --tail 100',
    }.get(platform.lower(), 'Check your platform dashboard → Logs')

    lines = [
        f"# Production Runbook\n",
        f"**App:** {meta.get('title', 'My App')}  ",
        f"**Platform:** {platform}  ",
        f"**Last updated:** {datetime.now().strftime('%Y-%m-%d')}  \n",
        "> Keep this document where you can find it at 2am.\n",
        "---\n",
        "## 🚨 App Is Down — First 2 Minutes\n",
        "1. **Don't panic.** Check platform status page first.",
        f"2. **Check logs:** `{log_cmd}`",
        "3. **If broke after deploy → rollback immediately:**",
        f"   ```\n   {rollback_cmd}\n   ```",
        "4. **If not after deploy → check database connection**",
        "5. **Communicate to users** if down > 5 minutes (status page or Twitter)\n",
        "---\n",
        "## 📋 Platform Status Pages\n",
        "- Vercel: https://vercel.statuspage.io",
        "- Railway: https://status.railway.app",
        "- Render: https://status.render.com",
        "- Fly.io: https://status.fly.io",
        "- Supabase: https://status.supabase.com",
        "- Stripe: https://status.stripe.com",
        "- OpenAI: https://status.openai.com\n",
        "---\n",
        "## 🔍 Diagnostic Commands\n",
        "```bash",
        f"# View recent logs",
        f"{log_cmd}",
        "",
        "# Check app is responding",
        f"curl -I https://{'yourdomain.com'}/health",
        "",
        "# Rollback to previous version",
        f"{rollback_cmd}",
        "```\n",
        "---\n",
        "## 🗄️  Database Emergency Commands\n",
        "```sql",
        "-- Check active connections",
        "SELECT count(*) FROM pg_stat_activity;",
        "",
        "-- Find slow queries (> 30 seconds)",
        "SELECT pid, now() - query_start as duration, state, query",
        "FROM pg_stat_activity",
        "WHERE state = 'active' AND now() - query_start > interval '30 seconds';",
        "",
        "-- Kill a stuck query (replace PID)",
        "SELECT pg_terminate_backend(PID);",
        "",
        "-- Check table sizes",
        "SELECT relname, pg_size_pretty(pg_relation_size(relid))",
        "FROM pg_catalog.pg_statio_user_tables ORDER BY pg_relation_size(relid) DESC;",
        "```\n",
        "---\n",
        "## 📱 Incident Communication Templates\n",
        "### Status page / Twitter:\n",
        "```",
        "🔧 We're aware of issues affecting [service]. Our team is investigating.",
        "ETA for update: 30 minutes. Apologies for the inconvenience.",
        "```\n",
        "### After resolution:\n",
        "```",
        "✅ Service has been restored. [brief plain-English cause].",
        "We'll share a post-mortem within 24 hours.",
        "```\n",
        "---\n",
        "## 🔑 Key Contacts & Resources\n",
        "```",
        "Platform support: [URL]",
        "Database admin URL: [URL]",
        "Error tracking (Sentry): [URL]",
        "Uptime monitor: [URL]",
        "Deployment pipeline: [URL]",
        "On-call: [your contact]",
        "```\n",
    ]

    (output_dir / 'RUNBOOK.md').write_text('\n'.join(lines))
    print("✅ RUNBOOK.md")


# ─── Document 5: Cost Monitor ────────────────────────────────────────────────

def generate_cost_monitor(scan: dict, meta: dict, output_dir: Path):
    stack = scan.get('stack', {})
    issues = scan.get('issues', [])
    cost_issues = [i for i in issues if i.get('category') == 'cost']
    ai_apis = stack.get('ai_apis', [])

    lines = [
        f"# Cost Monitor\n",
        f"**App:** {meta.get('title', 'My App')}  ",
        f"**Date:** {datetime.now().strftime('%Y-%m-%d')}  \n",
        "---\n",
        "## Cost Risk Summary\n",
    ]

    if not ai_apis and not cost_issues:
        lines.append("✅ No significant cost risks detected.\n")
    else:
        lines += [
            "| Risk | Potential Monthly Cost | Status |",
            "|------|----------------------|--------|",
        ]
        if ai_apis:
            lines.append(f"| Unbounded AI usage ({', '.join(ai_apis)}) | $0 – $10,000+ | ⚠️ Review |")
        if any(i.get('code') == 'COST-007' for i in cost_issues):
            lines.append("| N+1 queries (DB amplification) | $0 – $500/mo | ⚠️ Fix |")
        if any(i.get('code') == 'COST-008' for i in cost_issues):
            lines.append("| Polling loop hitting external APIs | $50 – $1,000/mo | ⚠️ Review |")

    lines += [
        "\n---\n",
        "## AI API Cost Tracking\n",
    ]

    if ai_apis:
        lines += [
            "### Model Cost Reference\n",
            "| Model | Input | Output | Use For |",
            "|-------|-------|--------|---------|",
            "| gpt-4o-mini | $0.15/1M | $0.60/1M | Most tasks |",
            "| gpt-4o | $5/1M | $15/1M | Complex reasoning only |",
            "| claude-3-haiku | $0.25/1M | $1.25/1M | Most tasks |",
            "| claude-sonnet-4 | $3/1M | $15/1M | Complex tasks |",
            "| claude-3-opus | $15/1M | $75/1M | Only if necessary |\n",
            "### Spend Caps to Configure NOW\n",
            "- [ ] Set monthly budget limit in OpenAI dashboard → https://platform.openai.com/usage",
            "- [ ] Set email alert at 50% of budget",
            "- [ ] Set hard cutoff at 100% of budget",
            "- [ ] Add per-user rate limiting in application code\n",
            "### Cost Tracking Code (add to your app)\n",
            "```javascript",
            "// Track AI spend per user",
            "async function trackAIUsage(userId, tokens, model) {",
            "  const cost = calculateCost(tokens, model)",
            "  await db.query(",
            "    'INSERT INTO ai_usage (user_id, tokens, cost, model, created_at) VALUES ($1,$2,$3,$4,NOW())',",
            "    [userId, tokens, cost, model]",
            "  )",
            "}",
            "",
            "// Monthly limit check",
            "async function checkUserLimit(userId) {",
            "  const { total_cost } = await db.query(",
            "    'SELECT SUM(cost) as total_cost FROM ai_usage WHERE user_id = $1 AND created_at > NOW() - INTERVAL \\'30 days\\'',",
            "    [userId]",
            "  )",
            "  return total_cost < 5.00 // $5 per user per month limit",
            "}",
            "```\n",
        ]
    else:
        lines.append("No AI APIs detected — no AI cost risks.\n")

    lines += [
        "---\n",
        "## Monthly Cost Tracker\n",
        "```",
        "Month     | Compute | Database | AI APIs | Storage | Other | TOTAL",
        "----------|---------|----------|---------|---------|-------|------",
        "Launch    |         |          |         |         |       |",
        "Month 2   |         |          |         |         |       |",
        "Month 3   |         |          |         |         |       |",
        "```\n",
        "> Update this monthly. If any line item doubles unexpectedly, investigate immediately.\n",
    ]

    (output_dir / 'COST_MONITOR.md').write_text('\n'.join(lines))
    print("✅ COST_MONITOR.md")


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='Vibe-to-Production Report Generator')
    parser.add_argument('--scan', required=True, help='Scan JSON from scan_codebase.py')
    parser.add_argument('--output-dir', default='./prod-report')
    parser.add_argument('--title', default='My App')
    parser.add_argument('--platform', default='unknown',
                        choices=['vercel', 'railway', 'render', 'fly', 'docker', 'unknown'])
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    scan = load_scan(args.scan)
    meta = {'title': args.title, 'platform': args.platform}
    score = scan.get('summary', {}).get('score', 0)

    print(f"\n🚀 Vibe-to-Production Report Generator")
    print(f"{'─' * 50}")
    print(f"App: {args.title}")
    print(f"Score: {score}/100 — {scan.get('summary', {}).get('label', 'Unknown')}")
    print(f"Output: {output_dir}\n")

    generate_production_report(scan, meta, output_dir)
    generate_critical_fixes(scan, meta, output_dir)
    generate_launch_checklist(scan, meta, output_dir)
    generate_runbook(scan, meta, output_dir)
    generate_cost_monitor(scan, meta, output_dir)

    print(f"\n✅ All 5 documents generated in: {output_dir}/")
    print(f"   Start with CRITICAL_FIXES.md → LAUNCH_CHECKLIST.md → RUNBOOK.md")


if __name__ == '__main__':
    main()
