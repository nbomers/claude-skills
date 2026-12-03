#!/usr/bin/env python3
"""Print the Claude Code changelog entries released since a version or date.

The full CHANGELOG.md is ~1.5 MB (hundreds of thousands of tokens), so never
read it whole. This script fetches it plus the npm release dates, keeps only
the versions in range and, by default, drops "Fixed" lines (bug fixes rarely
change what belongs in CLAUDE.md or settings.json).

Usage:
  changelog_slice.py --since-version 2.1.300 [--until-version 2.1.335]
  changelog_slice.py --since-date 2026-10-01
  changelog_slice.py --since-date 2026-10-01 --grep 'model|effort|setting|hook|CLAUDE.md'
  changelog_slice.py --latest            # just print latest version + date
Options:
  --include-fixes   keep "Fixed ..." lines
  --config-relevant preset filter for config-related lines (recommended)
  --max-chars N     truncate output (default 60000, ~15k tokens; 0 = no limit,
                    then redirect to a file and hand it to a subagent)
"""
import argparse, json, re, sys, urllib.request

CHANGELOG = "https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md"
NPM = "https://registry.npmjs.org/@anthropic-ai/claude-code"
CONFIG_RE = (r"setting|CLAUDE\.md|AGENTS\.md|\bmodel\b|effort|\bmode\b|deprecat|removed|renamed|"
             r"default|no longer|hook|memory|output style|permission|skill|subagent|agent|workflow|"
             r"env var|environment variable|context|compact|plugin|mcp")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "changelog-slice"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def vkey(v):
    return tuple(int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", v))


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--since-version")
    g.add_argument("--since-date", help="YYYY-MM-DD (inclusive)")
    g.add_argument("--latest", action="store_true")
    ap.add_argument("--until-version")
    ap.add_argument("--grep", help="regex; keep only matching bullet lines (case-insensitive)")
    ap.add_argument("--config-relevant", action="store_true",
                    help="preset --grep for lines that can affect CLAUDE.md, settings, hooks, skills, workflows")
    ap.add_argument("--include-fixes", action="store_true")
    ap.add_argument("--max-chars", type=int, default=60000)
    a = ap.parse_args()

    times = {}
    try:
        meta = json.loads(fetch(NPM))
        times = {k: v for k, v in meta.get("time", {}).items() if k[:1].isdigit()}
    except Exception as e:  # dates are a nice-to-have unless --since-date
        if a.since_date:
            sys.exit(f"Could not read npm release dates: {e}")
        print(f"(note: npm release dates unavailable: {e})", file=sys.stderr)

    if a.latest:
        latest = max(times, key=vkey) if times else "?"
        print(f"latest {latest} released {times.get(latest, '?')[:10]}")
        return

    text = fetch(CHANGELOG)
    parts = re.split(r"^## (\S+)\s*$", text, flags=re.M)
    sections = [(parts[i], parts[i + 1]) for i in range(1, len(parts) - 1, 2)]

    def in_range(v):
        if a.until_version and vkey(v) > vkey(a.until_version):
            return False
        if a.since_version:
            return vkey(v) > vkey(a.since_version)
        d = times.get(v, "")[:10]
        return bool(d) and d >= a.since_date

    if a.config_relevant and not a.grep:
        a.grep = CONFIG_RE
    pat = re.compile(a.grep, re.I) if a.grep else None
    out, kept_versions, dropped = [], 0, 0
    for v, body in sections:
        if not in_range(v):
            continue
        lines = []
        for ln in body.strip().splitlines():
            s = ln.strip()
            if not s:
                continue
            if not a.include_fixes and re.match(r"^- (\[[^\]]+\] )?(\w+: )?(Fixed|Improved)\b", s):
                dropped += 1
                continue
            if pat and not pat.search(s):
                dropped += 1
                continue
            lines.append(s)
        if lines:
            kept_versions += 1
            out.append(f"## {v} ({times.get(v, '?')[:10]})\n" + "\n".join(lines))
    res = "\n\n".join(out)
    if a.max_chars and len(res) > a.max_chars:
        res = res[: a.max_chars] + f"\n\n[... truncated at {a.max_chars} chars; narrow with --grep or a later --since-*]"
    print(res or "(no matching entries)")
    print(f"\n[{kept_versions} versions shown, {dropped} lines filtered out]", file=sys.stderr)


if __name__ == "__main__":
    main()
