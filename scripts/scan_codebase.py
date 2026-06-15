#!/usr/bin/env python3
"""
Vibe-to-Production — Codebase Scanner
Automatically scans a codebase for common production-readiness issues.

Usage:
    python scripts/scan_codebase.py --path ./my-app --output scan.json
    python scripts/scan_codebase.py --path ./my-app --report
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional


# ─── Issue Registry ──────────────────────────────────────────────────────────

@dataclass
class Issue:
    severity: str       # CRITICAL / HIGH / MEDIUM / LOW
    category: str       # security / reliability / cost / database / deployment
    code: str           # e.g. SEC-001
    title: str
    description: str
    file: Optional[str] = None
    line: Optional[int] = None
    fix: Optional[str] = None


@dataclass
class ScanResult:
    path: str
    stack: dict = field(default_factory=dict)
    issues: list = field(default_factory=list)
    score: int = 0
    summary: dict = field(default_factory=dict)


# ─── Pattern Definitions ─────────────────────────────────────────────────────

HARDCODED_SECRET_PATTERNS = [
    (re.compile(r'(?i)(api[_-]?key|apikey|secret[_-]?key)\s*[=:]\s*["\'][a-zA-Z0-9_\-]{20,}["\']'), 'SEC-001', 'Hardcoded API key'),
    (re.compile(r'sk-[a-zA-Z0-9]{20,}'), 'SEC-002', 'OpenAI API key in code'),
    (re.compile(r'AKIA[A-Z0-9]{16}'), 'SEC-003', 'AWS Access Key ID in code'),
    (re.compile(r'(?i)password\s*[=:]\s*["\'][^"\']{8,}["\']'), 'SEC-004', 'Hardcoded password'),
    (re.compile(r'mongodb\+srv://[^@\s]+:[^@\s]+@'), 'SEC-005', 'MongoDB credentials in code'),
    (re.compile(r'postgres://[^@\s]+:[^@\s]+@'), 'SEC-006', 'PostgreSQL credentials in code'),
]

SQL_INJECTION_PATTERNS = [
    (re.compile(r'["\']SELECT.+WHERE.+["\'\+]\s*\+\s*[a-zA-Z_]'), 'SEC-010', 'Possible SQL injection (string concat)'),
    (re.compile(r'f["\']SELECT.+WHERE.+\{[a-zA-Z_]+\}'), 'SEC-011', 'Possible SQL injection (f-string)'),
    (re.compile(r'`SELECT.+\$\{[a-zA-Z_]+\}`'), 'SEC-012', 'Possible SQL injection (template literal)'),
    (re.compile(r'db\.query\s*\(\s*["`\'].*\$\{'), 'SEC-013', 'SQL query with template literal interpolation'),
]

MISSING_PATTERNS = {
    'health_check': re.compile(r'["\'/]health["\'/]|/api/health|/healthz|/ping'),
    'error_handler': re.compile(r'try\s*\{|except\s+Exception|\.catch\(|on\([\'"](error|uncaughtException)'),
    'rate_limit': re.compile(r'rateLimit|rate_limit|RateLimit|express-rate-limit|slowDown|throttle'),
    'cors_config': re.compile(r'cors\(|CORS\(|Access-Control-Allow-Origin'),
    'env_validation': re.compile(r'process\.env\.[A-Z_]+\s*\|\|\s*(throw|process\.exit)|required.*env|validateEnv|checkEnv'),
    'connection_pool': re.compile(r'pool\s*[:=]|Pool\(|pool_size|max_connections|connectionPool'),
    'auth_middleware': re.compile(r'authenticate|requireAuth|isAuthenticated|verifyToken|authMiddleware|protect'),
    'input_validation': re.compile(r'zod|joi|yup|ajv|validator|validateInput|sanitize'),
    'graceful_shutdown': re.compile(r'SIGTERM|gracefulShutdown|server\.close|beforeExit'),
    'structured_logging': re.compile(r'winston|pino|structuredLog|log\.info\(|log\.error\(|logger\.'),
    'sentry': re.compile(r'@sentry|Sentry\.init|sentry_sdk|SENTRY_DSN'),
    'backup_strategy': re.compile(r'pg_dump|backup|snapshot|S3.*backup|backup.*S3'),
}

COST_RISK_PATTERNS = [
    (re.compile(r'openai\.'), 'COST-001', 'OpenAI API usage detected — verify rate limits and spend caps'),
    (re.compile(r'anthropic'), 'COST-002', 'Anthropic API usage — verify rate limits'),
    (re.compile(r'replicate\.run'), 'COST-003', 'Replicate API — can be expensive without limits'),
    (re.compile(r'max_tokens.*=.*(?:4096|8192|16384|32768|(?:gpt-4))'), 'COST-004', 'High max_tokens setting on LLM call'),
    (re.compile(r'model.*=.*["\']gpt-4["\'](?!\-mini)'), 'COST-005', 'Using gpt-4 (expensive) — consider gpt-4o-mini'),
    (re.compile(r'model.*=.*["\']claude-3-opus'), 'COST-006', 'Using claude-3-opus (most expensive) — consider haiku'),
    (re.compile(r'for.+await.+\.(query|find|fetch|get)\('), 'COST-007', 'Possible N+1 query in loop'),
    (re.compile(r'setInterval|setTimeout.*\d{2,}[^}]*fetch|setInterval[^}]*api'), 'COST-008', 'Polling loop detected — verify interval is reasonable'),
]

FRAMEWORK_SIGNALS = {
    'nextjs': ['next.config.js', 'next.config.mjs', 'next.config.ts'],
    'remix': ['remix.config.js', 'app/root.tsx'],
    'sveltekit': ['svelte.config.js', 'svelte.config.ts'],
    'express': ['express'],  # checked in package.json
    'fastapi': ['fastapi'],  # checked in requirements.txt
    'django': ['django'],
    'flask': ['flask'],
    'rails': ['Gemfile'],
    'laravel': ['artisan'],
}

DANGEROUS_OPERATIONS = [
    (re.compile(r'fs\.writeFileSync|fs\.writeFile\((?!.*tmp)'), 'DEP-001', 'Writing to local disk — lost on redeploy'),
    (re.compile(r'multer.*dest.*(?:uploads|files|tmp)'), 'DEP-002', 'Multer saving to local disk — use cloud storage'),
    (re.compile(r'new Map\(\)|new Set\(\)|const cache\s*=\s*\{\}'), 'REL-001', 'In-memory state — not shared across instances'),
    (re.compile(r'Math\.random\(\).+(?:secret|token|session|key)'), 'SEC-020', 'Math.random() for cryptographic purpose — use crypto.randomBytes'),
    (re.compile(r'md5\(password|sha1\(password'), 'SEC-021', 'Weak password hashing (MD5/SHA1) — use bcrypt/argon2'),
    (re.compile(r'process\.env\.PORT\s*\|\|\s*3000|PORT\s*=\s*3000'), 'DEP-010', 'Hardcoded fallback port — ensure PORT env var is set in production'),
]


# ─── Stack Detection ──────────────────────────────────────────────────────────

def detect_stack(root: Path) -> dict:
    stack = {
        'language': 'unknown',
        'framework': 'unknown',
        'database': [],
        'ai_apis': [],
        'hosting_signals': [],
        'auth': [],
        'has_docker': False,
        'has_tests': False,
        'has_typescript': False,
        'has_env_example': False,
    }

    # Language detection
    if (root / 'package.json').exists():
        stack['language'] = 'javascript/typescript'
    elif (root / 'requirements.txt').exists() or (root / 'pyproject.toml').exists():
        stack['language'] = 'python'
    elif (root / 'go.mod').exists():
        stack['language'] = 'go'
    elif (root / 'Gemfile').exists():
        stack['language'] = 'ruby'

    # TypeScript
    if (root / 'tsconfig.json').exists():
        stack['has_typescript'] = True

    # Docker
    if (root / 'Dockerfile').exists() or (root / 'docker-compose.yml').exists():
        stack['has_docker'] = True

    # Tests
    for test_dir in ['tests', 'test', '__tests__', 'spec']:
        if (root / test_dir).exists():
            stack['has_tests'] = True
            break

    # .env.example
    for env_example in ['.env.example', '.env.sample', '.env.template']:
        if (root / env_example).exists():
            stack['has_env_example'] = True
            break

    # Framework detection from config files
    if (root / 'next.config.js').exists() or (root / 'next.config.mjs').exists():
        stack['framework'] = 'nextjs'
    elif (root / 'remix.config.js').exists():
        stack['framework'] = 'remix'
    elif (root / 'svelte.config.js').exists():
        stack['framework'] = 'sveltekit'
    elif (root / 'nuxt.config.ts').exists():
        stack['framework'] = 'nuxt'
    elif (root / 'fly.toml').exists():
        stack['hosting_signals'].append('fly.io')
    if (root / 'vercel.json').exists() or (root / '.vercel').exists():
        stack['hosting_signals'].append('vercel')
    if (root / 'railway.json').exists() or (root / 'railway.toml').exists():
        stack['hosting_signals'].append('railway')
    if (root / 'render.yaml').exists():
        stack['hosting_signals'].append('render')

    # Parse package.json
    pkg_path = root / 'package.json'
    if pkg_path.exists():
        try:
            pkg = json.loads(pkg_path.read_text())
            all_deps = {**pkg.get('dependencies', {}), **pkg.get('devDependencies', {})}

            # Framework detection from deps
            if 'next' in all_deps and stack['framework'] == 'unknown':
                stack['framework'] = 'nextjs'
            elif 'express' in all_deps:
                stack['framework'] = 'express'
            elif '@hono/node-server' in all_deps or 'hono' in all_deps:
                stack['framework'] = 'hono'
            elif 'fastify' in all_deps:
                stack['framework'] = 'fastify'
            elif 'elysia' in all_deps:
                stack['framework'] = 'elysia'
            elif '@nestjs/core' in all_deps:
                stack['framework'] = 'nestjs'

            # Database
            if 'pg' in all_deps or '@prisma/client' in all_deps:
                stack['database'].append('postgresql')
            if 'mysql2' in all_deps or 'mysql' in all_deps:
                stack['database'].append('mysql')
            if 'better-sqlite3' in all_deps or 'sqlite3' in all_deps:
                stack['database'].append('sqlite ⚠️')
            if 'mongoose' in all_deps or 'mongodb' in all_deps:
                stack['database'].append('mongodb')
            if '@supabase/supabase-js' in all_deps:
                stack['database'].append('supabase (postgres)')
            if 'ioredis' in all_deps or 'redis' in all_deps:
                stack['database'].append('redis')

            # AI APIs
            if 'openai' in all_deps:
                stack['ai_apis'].append('openai')
            if '@anthropic-ai/sdk' in all_deps:
                stack['ai_apis'].append('anthropic')
            if 'replicate' in all_deps:
                stack['ai_apis'].append('replicate')
            if 'langchain' in all_deps:
                stack['ai_apis'].append('langchain')

            # Auth
            if 'next-auth' in all_deps or '@auth/core' in all_deps:
                stack['auth'].append('next-auth')
            if '@clerk/nextjs' in all_deps or '@clerk/clerk-sdk-node' in all_deps:
                stack['auth'].append('clerk')
            if 'lucia' in all_deps:
                stack['auth'].append('lucia')
            if 'jsonwebtoken' in all_deps or 'jose' in all_deps:
                stack['auth'].append('custom-jwt')
        except Exception:
            pass

    # Parse requirements.txt for Python
    req_path = root / 'requirements.txt'
    if req_path.exists():
        reqs = req_path.read_text().lower()
        if 'fastapi' in reqs:
            stack['framework'] = 'fastapi'
        elif 'django' in reqs:
            stack['framework'] = 'django'
        elif 'flask' in reqs:
            stack['framework'] = 'flask'
        if 'psycopg2' in reqs or 'asyncpg' in reqs or 'sqlalchemy' in reqs:
            stack['database'].append('postgresql')
        if 'pymongo' in reqs or 'motor' in reqs:
            stack['database'].append('mongodb')
        if 'redis' in reqs:
            stack['database'].append('redis')
        if 'openai' in reqs:
            stack['ai_apis'].append('openai')
        if 'anthropic' in reqs:
            stack['ai_apis'].append('anthropic')

    return stack


# ─── File Scanner ─────────────────────────────────────────────────────────────

SKIP_DIRS = {
    'node_modules', '.git', '.next', '.nuxt', 'dist', 'build',
    '__pycache__', '.venv', 'venv', 'env', '.env', 'coverage',
    '.pytest_cache', '.mypy_cache', 'vendor',
}

SCAN_EXTENSIONS = {
    '.js', '.ts', '.jsx', '.tsx', '.mjs', '.cjs',
    '.py', '.rb', '.go', '.php',
}

ENV_EXTENSIONS = {'.env', '.env.local', '.env.development', '.env.production'}


def iter_source_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        # Skip irrelevant directories
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for filename in filenames:
            filepath = Path(dirpath) / filename
            if filepath.suffix in SCAN_EXTENSIONS:
                yield filepath
            elif filepath.name in ENV_EXTENSIONS or filepath.suffix in ENV_EXTENSIONS:
                yield filepath  # Scan .env files for hardcoded secrets


def scan_file(filepath: Path, root: Path) -> list:
    """Scan a single file for issues."""
    issues = []
    rel_path = str(filepath.relative_to(root))

    try:
        content = filepath.read_text(encoding='utf-8', errors='replace')
        lines = content.splitlines()
    except Exception:
        return []

    # Check for hardcoded secrets (extra important in .env files)
    for pattern, code, title in HARDCODED_SECRET_PATTERNS:
        for i, line in enumerate(lines, 1):
            if pattern.search(line):
                # Skip .env.example files
                if 'example' in str(filepath).lower() or 'sample' in str(filepath).lower():
                    continue
                issues.append(Issue(
                    severity='CRITICAL',
                    category='security',
                    code=code,
                    title=title,
                    description=f"Found in {rel_path}:{i}",
                    file=rel_path,
                    line=i,
                    fix='Move to environment variables immediately. Rotate the exposed key.'
                ))

    # SQL injection
    for pattern, code, title in SQL_INJECTION_PATTERNS:
        for i, line in enumerate(lines, 1):
            if pattern.search(line):
                issues.append(Issue(
                    severity='CRITICAL',
                    category='security',
                    code=code,
                    title=title,
                    description=f"Dynamic SQL construction detected at {rel_path}:{i}",
                    file=rel_path,
                    line=i,
                    fix='Use parameterized queries: db.query("SELECT * WHERE id = $1", [id])'
                ))

    # Dangerous operations
    for pattern, code, title in DANGEROUS_OPERATIONS:
        for i, line in enumerate(lines, 1):
            if pattern.search(line):
                issues.append(Issue(
                    severity='HIGH',
                    category='reliability',
                    code=code,
                    title=title,
                    description=f"Found at {rel_path}:{i}",
                    file=rel_path,
                    line=i,
                ))

    # Cost risks
    for pattern, code, title in COST_RISK_PATTERNS:
        if pattern.search(content):
            issues.append(Issue(
                severity='HIGH',
                category='cost',
                code=code,
                title=title,
                description=f"Found in {rel_path}",
                file=rel_path,
            ))

    return issues


def check_missing_patterns(root: Path, all_content: str) -> list:
    """Check for missing critical patterns across entire codebase."""
    issues = []

    if not MISSING_PATTERNS['health_check'].search(all_content):
        issues.append(Issue(
            severity='HIGH',
            category='reliability',
            code='REL-010',
            title='No health check endpoint detected',
            description='No /health or /api/health endpoint found',
            fix='Add: app.get("/health", (req, res) => res.json({ status: "ok" }))'
        ))

    if not MISSING_PATTERNS['rate_limit'].search(all_content):
        issues.append(Issue(
            severity='HIGH',
            category='security',
            code='SEC-030',
            title='No rate limiting detected',
            description='No rate limiting middleware found — API is unprotected from abuse',
            fix='Install express-rate-limit and add to API routes'
        ))

    if not MISSING_PATTERNS['env_validation'].search(all_content):
        issues.append(Issue(
            severity='MEDIUM',
            category='reliability',
            code='REL-011',
            title='No env var validation on startup',
            description='App may start silently with missing required env vars',
            fix='Add startup validation: required.forEach(k => { if (!process.env[k]) throw new Error(...) })'
        ))

    if not MISSING_PATTERNS['error_handler'].search(all_content):
        issues.append(Issue(
            severity='HIGH',
            category='reliability',
            code='REL-012',
            title='No global error handling detected',
            description='Unhandled errors may crash the entire app',
            fix='Add process.on("uncaughtException") and process.on("unhandledRejection") handlers'
        ))

    if not MISSING_PATTERNS['graceful_shutdown'].search(all_content):
        issues.append(Issue(
            severity='MEDIUM',
            category='reliability',
            code='REL-013',
            title='No graceful shutdown handler',
            description='App will be killed mid-request during deploys',
            fix='Add process.on("SIGTERM", () => server.close(...))'
        ))

    if not MISSING_PATTERNS['structured_logging'].search(all_content):
        issues.append(Issue(
            severity='MEDIUM',
            category='observability',
            code='OBS-001',
            title='No structured logging detected',
            description='Using console.log makes debugging in production very hard',
            fix='Install pino or winston for structured JSON logging'
        ))

    if not MISSING_PATTERNS['sentry'].search(all_content):
        issues.append(Issue(
            severity='MEDIUM',
            category='observability',
            code='OBS-002',
            title='No error tracking (Sentry) detected',
            description='Errors in production will be invisible',
            fix='Install @sentry/node and configure with SENTRY_DSN env var (free tier available)'
        ))

    if not MISSING_PATTERNS['input_validation'].search(all_content):
        issues.append(Issue(
            severity='HIGH',
            category='security',
            code='SEC-031',
            title='No input validation library detected',
            description='API accepts any input without validation',
            fix='Install zod (TypeScript) or pydantic (Python) for runtime validation'
        ))

    return issues


def check_env_files(root: Path) -> list:
    """Check .env files for issues."""
    issues = []

    # Check for .env committed (not in .gitignore)
    gitignore_path = root / '.gitignore'
    if gitignore_path.exists():
        gitignore_content = gitignore_path.read_text()
        if '.env' not in gitignore_content:
            issues.append(Issue(
                severity='CRITICAL',
                category='security',
                code='SEC-040',
                title='.env not in .gitignore',
                description='Your .env file with secrets may be committed to git',
                fix='Add ".env" to .gitignore immediately. Check git log for exposed secrets.'
            ))
    else:
        issues.append(Issue(
            severity='HIGH',
            category='security',
            code='SEC-041',
            title='No .gitignore found',
            description='Without .gitignore, your .env and other sensitive files may be committed',
            fix='Create .gitignore with at minimum: .env, node_modules/, .DS_Store'
        ))

    if not (root / '.env.example').exists() and not (root / '.env.sample').exists():
        issues.append(Issue(
            severity='LOW',
            category='deployment',
            code='DEP-020',
            title='No .env.example file',
            description='New developers and deployment environments have no reference for required env vars',
            fix='Create .env.example with all required keys (empty values): DATABASE_URL=\nJWT_SECRET='
        ))

    return issues


def calculate_score(issues: list) -> int:
    """Calculate production readiness score (0-100)."""
    deductions = {
        'CRITICAL': 20,
        'HIGH': 8,
        'MEDIUM': 3,
        'LOW': 1,
    }
    total_deduction = sum(deductions.get(i.severity, 0) for i in issues)
    return max(0, 100 - total_deduction)


def score_to_label(score: int) -> str:
    if score >= 90: return '🟢 Production Ready'
    if score >= 70: return '🟡 Nearly There'
    if score >= 50: return '🟠 Needs Work'
    if score >= 30: return '🔴 Not Ready'
    return '💀 Danger Zone'


# ─── Main Scanner ─────────────────────────────────────────────────────────────

def scan(root_path: str) -> ScanResult:
    root = Path(root_path)
    if not root.exists():
        print(f"❌ Path not found: {root_path}", file=sys.stderr)
        sys.exit(1)

    result = ScanResult(path=root_path)

    print(f"🔍 Detecting stack...")
    result.stack = detect_stack(root)

    print(f"📁 Scanning source files...")
    all_content_parts = []
    file_count = 0

    for filepath in iter_source_files(root):
        file_issues = scan_file(filepath, root)
        result.issues.extend(file_issues)
        try:
            all_content_parts.append(filepath.read_text(encoding='utf-8', errors='replace'))
        except Exception:
            pass
        file_count += 1

    all_content = '\n'.join(all_content_parts)
    print(f"   Scanned {file_count} source files")

    print(f"🔎 Checking for missing critical patterns...")
    result.issues.extend(check_missing_patterns(root, all_content))

    print(f"🔐 Checking environment configuration...")
    result.issues.extend(check_env_files(root))

    # SQLite in production warning
    if 'sqlite' in str(result.stack.get('database', [])):
        result.issues.append(Issue(
            severity='HIGH',
            category='database',
            code='DB-001',
            title='SQLite detected — not suitable for multi-instance production',
            description='SQLite does not support concurrent writes and is lost on redeploy',
            fix='Migrate to PostgreSQL (Railway, Supabase, or Neon are free options)'
        ))

    # AI app without rate limiting
    if result.stack.get('ai_apis') and not MISSING_PATTERNS['rate_limit'].search(all_content):
        result.issues.append(Issue(
            severity='CRITICAL',
            category='cost',
            code='COST-010',
            title='AI API used without rate limiting — extreme cost risk',
            description=f"AI APIs detected ({', '.join(result.stack['ai_apis'])}) but no rate limiting found",
            fix='Add per-user rate limits before launch. One viral moment = massive unexpected bill.'
        ))

    # Deduplicate issues (same code in multiple files → one issue)
    seen_codes = {}
    deduped = []
    for issue in result.issues:
        if issue.code not in seen_codes:
            seen_codes[issue.code] = issue
            deduped.append(issue)
        elif issue.file and not seen_codes[issue.code].file:
            seen_codes[issue.code] = issue
    result.issues = deduped

    result.score = calculate_score(result.issues)
    result.summary = {
        'score': result.score,
        'label': score_to_label(result.score),
        'total_issues': len(result.issues),
        'by_severity': {
            'CRITICAL': sum(1 for i in result.issues if i.severity == 'CRITICAL'),
            'HIGH': sum(1 for i in result.issues if i.severity == 'HIGH'),
            'MEDIUM': sum(1 for i in result.issues if i.severity == 'MEDIUM'),
            'LOW': sum(1 for i in result.issues if i.severity == 'LOW'),
        },
        'by_category': {},
    }
    for issue in result.issues:
        result.summary['by_category'][issue.category] = \
            result.summary['by_category'].get(issue.category, 0) + 1

    return result


def print_report(result: ScanResult):
    c = result.summary
    print(f"\n{'═' * 60}")
    print(f"  VIBE-TO-PRODUCTION SCAN REPORT")
    print(f"{'═' * 60}")
    print(f"\n📱 App: {result.path}")
    print(f"🔧 Stack: {result.stack.get('language')} + {result.stack.get('framework')}")
    if result.stack.get('database'):
        print(f"🗄️  Database: {', '.join(result.stack['database'])}")
    if result.stack.get('ai_apis'):
        print(f"🤖 AI APIs: {', '.join(result.stack['ai_apis'])} ⚠️  cost risk")
    if result.stack.get('hosting_signals'):
        print(f"☁️  Hosting: {', '.join(result.stack['hosting_signals'])}")
    print(f"\n{'─' * 60}")
    print(f"PRODUCTION READINESS SCORE: {c['score']}/100 — {c['label']}")
    print(f"{'─' * 60}")
    print(f"Issues: {c['by_severity']['CRITICAL']} CRITICAL  "
          f"{c['by_severity']['HIGH']} HIGH  "
          f"{c['by_severity']['MEDIUM']} MEDIUM  "
          f"{c['by_severity']['LOW']} LOW")

    ICONS = {'CRITICAL': '🔴', 'HIGH': '🟠', 'MEDIUM': '🟡', 'LOW': '🟢'}

    for severity in ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']:
        sev_issues = [i for i in result.issues if i.severity == severity]
        if not sev_issues:
            continue
        print(f"\n{ICONS[severity]} {severity} ({len(sev_issues)})")
        for issue in sev_issues:
            loc = f" [{issue.file}:{issue.line}]" if issue.file and issue.line else (
                  f" [{issue.file}]" if issue.file else "")
            print(f"  [{issue.code}] {issue.title}{loc}")
            if issue.fix:
                print(f"    → {issue.fix[:100]}")

    print(f"\n{'─' * 60}")
    print(f"Next step: Feed this report to the AI agent for full remediation plan.")
    print(f"{'═' * 60}\n")


def main():
    parser = argparse.ArgumentParser(description='Vibe-to-Production Codebase Scanner')
    parser.add_argument('--path', required=True, help='Path to codebase root')
    parser.add_argument('--output', default='scan.json', help='Output JSON file')
    parser.add_argument('--report', action='store_true', help='Print human-readable report')
    args = parser.parse_args()

    result = scan(args.path)

    # Serialize
    output = {
        'path': result.path,
        'stack': result.stack,
        'summary': result.summary,
        'issues': [asdict(i) for i in result.issues],
    }
    Path(args.output).write_text(json.dumps(output, indent=2))
    print(f"💾 Scan results saved to {args.output}")

    if args.report:
        print_report(result)


if __name__ == '__main__':
    main()
