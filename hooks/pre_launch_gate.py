#!/usr/bin/env python3
"""
Vibe-to-Production — Pre-Launch Gate Hook
Hard go/no-go check before any production deployment.

Usage:
    python hooks/pre_launch_gate.py --path ./my-app --platform vercel
    Returns exit code 0 (GO) or 1 (NO-GO)
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path


BLOCKERS = []  # Issues that prevent launch
WARNINGS = []  # Issues that should be addressed but don't block


def check_env_files(root: Path):
    """Check environment configuration."""
    # .env must be in .gitignore
    gi = root / '.gitignore'
    if gi.exists():
        content = gi.read_text()
        if '.env' not in content:
            BLOCKERS.append("🔴 .env is NOT in .gitignore — secrets may be committed to git")
    else:
        BLOCKERS.append("🔴 No .gitignore found — .env may be committed to git")

    # .env.example should exist
    has_example = any((root / f).exists() for f in ['.env.example', '.env.sample', '.env.template'])
    if not has_example:
        WARNINGS.append("⚠️  No .env.example — deployment env vars are undocumented")

    # Check for actual .env being committed (if git repo)
    git_dir = root / '.git'
    if git_dir.exists():
        try:
            import subprocess
            result = subprocess.run(
                ['git', 'ls-files', '.env'],
                cwd=root, capture_output=True, text=True
            )
            if result.stdout.strip():
                BLOCKERS.append("🔴 CRITICAL: .env is tracked by git — secrets are exposed in git history")
        except Exception:
            pass


def check_hardcoded_secrets(root: Path):
    """Scan for hardcoded secrets."""
    secret_patterns = [
        (re.compile(r'sk-[a-zA-Z0-9]{20,}'), "OpenAI API key"),
        (re.compile(r'AKIA[A-Z0-9]{16}'), "AWS Access Key"),
        (re.compile(r'(?i)(password|secret|api_key)\s*=\s*["\'][^"\']{10,}["\']'), "Hardcoded credential"),
        (re.compile(r'mongodb\+srv://[^@\s]+:[^@\s]+@'), "MongoDB credentials"),
        (re.compile(r'postgres://[^@\s]+:[^@\s]+@'), "PostgreSQL credentials"),
    ]

    skip_dirs = {'node_modules', '.git', 'dist', 'build', '.next', '__pycache__', '.venv'}
    skip_files = {'.env.example', '.env.sample', '.env.template', 'pre_launch_gate.py', 'scan_codebase.py'}

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for filename in filenames:
            if filename in skip_files:
                continue
            filepath = Path(dirpath) / filename
            if filepath.suffix not in {'.js', '.ts', '.jsx', '.tsx', '.py', '.rb', '.go', '.env',
                                        '.mjs', '.cjs', '.json', '.yaml', '.yml', '.toml'}:
                continue
            try:
                content = filepath.read_text(encoding='utf-8', errors='replace')
                rel = str(filepath.relative_to(root))
                for pattern, label in secret_patterns:
                    if pattern.search(content):
                        BLOCKERS.append(f"🔴 {label} detected in {rel}")
                        break
            except Exception:
                pass


def check_build(root: Path):
    """Check if build configuration exists."""
    pkg = root / 'package.json'
    if pkg.exists():
        try:
            data = json.loads(pkg.read_text())
            scripts = data.get('scripts', {})
            if 'build' not in scripts and 'start' not in scripts:
                WARNINGS.append("⚠️  No 'build' or 'start' script in package.json")
            if 'start' not in scripts:
                WARNINGS.append("⚠️  No 'start' script — deployment platform needs this")
        except Exception:
            pass

    # Check for Dockerfile if claiming containerized deployment
    fly_toml = root / 'fly.toml'
    if fly_toml.exists() and not (root / 'Dockerfile').exists():
        BLOCKERS.append("🔴 fly.toml found but no Dockerfile — Fly.io deployment will fail")


def check_health_endpoint(root: Path):
    """Check for health check endpoint."""
    health_pattern = re.compile(r'["\'/]health["\'/]|/api/health|/healthz')
    found = False

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in {'node_modules', '.git', 'dist', 'build', '.next'}]
        for filename in filenames:
            if Path(filename).suffix in {'.js', '.ts', '.jsx', '.tsx', '.py'}:
                try:
                    content = (Path(dirpath) / filename).read_text(encoding='utf-8', errors='replace')
                    if health_pattern.search(content):
                        found = True
                        break
                except Exception:
                    pass
        if found:
            break

    if not found:
        WARNINGS.append("⚠️  No /health endpoint detected — monitoring won't work")


def check_sqlite_production(root: Path):
    """Warn about SQLite in production."""
    pkg = root / 'package.json'
    if pkg.exists():
        try:
            content = pkg.read_text()
            if 'better-sqlite3' in content or '"sqlite3"' in content:
                BLOCKERS.append("🔴 SQLite detected — not suitable for production (use PostgreSQL)")
        except Exception:
            pass

    req = root / 'requirements.txt'
    if req.exists():
        content = req.read_text().lower()
        if 'sqlite' in content and 'sqlalchemy' not in content:
            WARNINGS.append("⚠️  SQLite in requirements.txt — ensure this isn't used as primary DB")


def check_dependency_pins(root: Path):
    """Check for unpinned dependencies."""
    pkg = root / 'package.json'
    if pkg.exists():
        try:
            data = json.loads(pkg.read_text())
            all_deps = {**data.get('dependencies', {}), **data.get('devDependencies', {})}
            latest_count = sum(1 for v in all_deps.values() if v == 'latest' or v == '*')
            if latest_count > 0:
                WARNINGS.append(f"⚠️  {latest_count} package(s) pinned to 'latest' or '*' — can break on deploy")
        except Exception:
            pass


def main():
    parser = argparse.ArgumentParser(description='Vibe-to-Production Pre-Launch Gate')
    parser.add_argument('--path', required=True, help='Path to codebase')
    parser.add_argument('--platform', default='unknown')
    parser.add_argument('--strict', action='store_true', help='Treat warnings as blockers')
    args = parser.parse_args()

    root = Path(args.path)
    if not root.exists():
        print(f"❌ Path not found: {args.path}")
        sys.exit(1)

    use_color = sys.stdout.isatty()
    G = '\033[92m' if use_color else ''
    R = '\033[91m' if use_color else ''
    Y = '\033[93m' if use_color else ''
    B = '\033[1m' if use_color else ''
    X = '\033[0m' if use_color else ''

    print(f"\n🚀 Vibe-to-Production — Pre-Launch Gate")
    print(f"{'─' * 55}")
    print(f"Path: {root}")
    print(f"Platform: {args.platform}")
    print(f"{'─' * 55}\n")

    print("Running checks...")
    check_env_files(root)
    check_hardcoded_secrets(root)
    check_build(root)
    check_health_endpoint(root)
    check_sqlite_production(root)
    check_dependency_pins(root)

    # Print results
    if BLOCKERS:
        print(f"\n{R}{B}BLOCKERS — DO NOT DEPLOY:{X}")
        for b in BLOCKERS:
            print(f"  {b}")

    if WARNINGS:
        print(f"\n{Y}Warnings — Address Soon:{X}")
        for w in WARNINGS:
            print(f"  {w}")

    if not BLOCKERS and not WARNINGS:
        print(f"{G}✅ All checks passed!{X}")

    print(f"\n{'─' * 55}")

    effective_blockers = BLOCKERS + (WARNINGS if args.strict else [])

    if not effective_blockers:
        print(f"{G}{B}✅ GO — Safe to deploy{X}")
        print(f"   {len(WARNINGS)} warning(s) to address after launch")
        sys.exit(0)
    else:
        print(f"{R}{B}🚫 NO-GO — {len(BLOCKERS)} blocker(s) must be fixed first{X}")
        sys.exit(1)


if __name__ == '__main__':
    main()
