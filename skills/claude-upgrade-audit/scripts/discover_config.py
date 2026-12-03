#!/usr/bin/env python3
"""Inventory every Claude configuration file that can shape a session.

Finds project files (CLAUDE.md, AGENTS.md, .claude/**, .mcp.json, CI workflows
that run Claude), user files (~/.claude/**) and managed settings, and measures
each one, so the audit can talk in numbers: lines, bytes, estimated tokens, and
whether the file is loaded into every session or only on demand.

It also runs hygiene checks that matter regardless of the model (see the
"findings" section of the output):
  secret     a value in a config file that looks like a credential, and whether
             the file is tracked by git (the value itself is never printed)
  redundant  allow rules for commands Claude Code already runs without a prompt
  broad      allow rules that approve every subcommand of a tool with
             destructive subcommands (npx, make, git, docker, ...)
  missing    commands (npm run X, make X, ...) or paths named in instructions,
             agents, hooks or allow rules that don't exist in the project

It never prints secret values: for settings files it lists the *names* of env
vars, not their values, and it does not read ~/.claude.json (credentials/state).

Usage: discover_config.py [--root PATH] [--no-home] [--json]
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", ".next", "__pycache__", "vendor"}
MODEL_RE = re.compile(r"\b(claude-[a-z]+-\d[\w.-]*|(?:opus|sonnet|haiku|fable|mythos)\s?\d(?:\.\d)?)\b", re.I)
SECRET_NAME_RE = re.compile(r"(API_?KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|PRIVATE_KEY)", re.I)
SECRET_VALUE_RE = re.compile(r"(sk-ant-[\w-]{8,}|sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|"
                             r"xox[abpr]-[\w-]{10,}|AKIA[0-9A-Z]{16}|AIza[\w-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")
# Claude Code runs these without a prompt in every mode (permissions docs, "Read-only commands").
READONLY_CMDS = {"ls", "cat", "echo", "pwd", "head", "tail", "grep", "find", "wc", "which", "diff", "stat", "du", "cd"}
READONLY_GIT = {"status", "diff", "log", "show", "branch", "blame", "rev-parse", "ls-files"}
# Tools whose blanket rule also approves destructive subcommands.
BROAD_TOOLS = {"npx", "npm", "pnpm", "yarn", "bunx", "make", "git", "docker", "kubectl", "terraform", "gh", "aws",
               "gcloud", "rm", "curl", "wget", "drizzle-kit", "prisma", "supabase", "firebase", "flutter", "dart",
               "go", "cargo", "pip", "python", "python3", "node", "bash", "sh"}
# When the built-in /doctor prompt-audit is worth its cost (it loads a large
# bundled skill, ~+60-80k tokens per run in tests). Below these, reading the few
# instruction lines directly is cheaper and finds the same things.
PROMPT_AUDIT_MIN_TOKENS = 300
PROMPT_AUDIT_MIN_EMPHATIC = 3
PROMPT_AUDIT_MIN_FILES = 3
EMPH_RE = re.compile(r"\b(MUST|NEVER|ALWAYS|IMPORTANT|CRITICAL|DO NOT|YOU MUST)\b")


def git_root(start):
    try:
        out = subprocess.run(["git", "-C", str(start), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=10)
        if out.returncode == 0:
            return Path(out.stdout.strip())
    except Exception:
        pass
    return Path(start).resolve()


def classify(path, scope):
    n, parts = path.name, path.parts
    if n in ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md"):
        return "instructions", "always (nested: when Claude works in that dir)"
    if n.startswith("settings") and n.endswith(".json"):
        return "settings", "config (not in context)"
    if n == "managed-settings.json":
        return "managed-settings", "config (not in context)"
    if n == ".mcp.json":
        return "mcp", "tool definitions (deferred/loaded per server)"
    if "rules" in parts:
        return "rule", "always or path-scoped (see frontmatter)"
    if "agents" in parts:
        return "subagent", "description always; body when spawned"
    if "commands" in parts:
        return "command", "on invocation"
    if "skills" in parts:
        return "skill" if n == "SKILL.md" else "skill-resource", "description always; body on use" if n == "SKILL.md" else "on demand"
    if "output-styles" in parts:
        return "output-style", "always when selected"
    if "workflows" in parts and ".claude" in parts:
        return "workflow", "on run"
    if "hooks" in parts:
        return "hook", "runs on events (output may enter context)"
    if ".github" in parts:
        return "ci", "CI only"
    return "other", "?"


def candidates(root, home):
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS and not (d.startswith(".") and d not in (".claude", ".github"))]
        p = Path(dp)
        rel = p.relative_to(root)
        for fn in fns:
            f = p / fn
            if fn in ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".mcp.json"):
                out.append((f, "project"))
            elif fn == "upgrade-audit.md":
                continue  # this skill's own state file
            elif ".claude" in rel.parts and f.suffix in (".md", ".json", ".js", ".mjs", ".ts", ".py", ".sh", ".yaml", ".yml"):
                out.append((f, "project"))
            elif ".github" in rel.parts and "workflows" in rel.parts:
                try:
                    if re.search(r"claude|anthropic", f.read_text(errors="replace"), re.I):
                        out.append((f, "project"))
                except Exception:
                    pass
    if home:
        h = Path.home() / ".claude"
        if h.is_dir():
            for dp, dns, fns in os.walk(h):
                rel = Path(dp).relative_to(h)
                # skip caches, transcripts, plugin installs, synced/remote copies
                if rel.parts and rel.parts[0] in ("projects", "plugins", "todos", "shell-snapshots", "statsig",
                                                  "ide", "logs", "cache", "sessions", "file-history", "debug"):
                    dns[:] = []
                    continue
                if "synced" in rel.parts:
                    dns[:] = []
                    continue
                for fn in fns:
                    f = Path(dp) / fn
                    if f.suffix in (".md", ".json") and fn not in ("credentials.json", ".credentials.json"):
                        out.append((f, "user"))
        for m in ("/etc/claude-code/managed-settings.json",
                  "/Library/Application Support/ClaudeCode/managed-settings.json"):
            if Path(m).is_file():
                out.append((Path(m), "managed"))
    return out


def inspect(f, scope):
    try:
        text = f.read_text(errors="replace")
    except Exception as e:
        return {"path": str(f), "scope": scope, "error": str(e)}
    kind, loading = classify(f, scope)
    info = {"path": str(f), "scope": scope, "kind": kind, "loading": loading,
            "lines": text.count("\n") + 1, "bytes": len(text.encode()),
            "est_tokens": round(len(text) / 4)}
    models = sorted({m.group(0) for m in MODEL_RE.finditer(text)})
    if models:
        info["model_mentions"] = models
    if kind in ("instructions", "rule", "subagent", "skill", "command", "output-style"):
        emph = EMPH_RE.findall(text)
        if emph:
            info["emphatic_markers"] = len(emph)
        imports = re.findall(r"(?m)^\s*@(\S+)", text)
        if imports:
            info["imports"] = imports
    if f.suffix == ".json" and kind in ("settings", "managed-settings", "mcp"):
        try:
            d = json.loads(text)
            info["keys"] = sorted(d.keys())
            if isinstance(d.get("env"), dict):
                info["env_var_names"] = sorted(d["env"].keys())  # names only, never values
            for k in ("model", "effortLevel", "outputStyle", "permissions"):
                if k in d and k != "permissions":
                    info[k] = d[k]
            if isinstance(d.get("permissions"), dict):
                pm = d["permissions"]
                info["permissions_summary"] = {k: (len(v) if isinstance(v, list) else v) for k, v in pm.items()}
            if isinstance(d.get("hooks"), dict):
                info["hook_events"] = sorted(d["hooks"].keys())
        except Exception as e:
            info["json_error"] = str(e)
    return info


def tracked(path, root):
    try:
        r = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", str(path)],
                           capture_output=True, text=True, timeout=10)
        return r.returncode == 0
    except Exception:
        return None


def walk_json(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_json(v, f"{prefix}.{k}" if prefix else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_json(v, f"{prefix}[{i}]")
    else:
        yield prefix, obj


def project_commands(root):
    """Script names from package.json and targets from a Makefile, if present."""
    out = {}
    pj = root / "package.json"
    if pj.is_file():
        try:
            out["npm"] = set(json.loads(pj.read_text()).get("scripts", {}).keys())
        except Exception:
            pass
    mk = root / "Makefile"
    if mk.is_file():
        out["make"] = set(re.findall(r"(?m)^([A-Za-z0-9_.-]+)\s*:(?!=)", mk.read_text(errors="replace")))
    return out


def findings_for(items, root):
    found = []
    cmds = project_commands(root)
    npm_builtin = {"test", "start", "stop", "restart", "install", "ci", "i", "run", "exec", "init", "publish", "version"}
    for i in items:
        if "error" in i:
            continue
        f = Path(i["path"])
        rel = i["path"].replace(str(root) + "/", "")
        text = f.read_text(errors="replace")
        is_tracked = tracked(f, root) if i["scope"] == "project" else None
        # --- secrets (never print values)
        if f.suffix == ".json":
            try:
                for key, val in walk_json(json.loads(text)):
                    if not isinstance(val, str) or not val:
                        continue
                    if SECRET_VALUE_RE.search(val) or (SECRET_NAME_RE.search(key.split(".")[-1]) and len(val) >= 12
                                                       and not val.startswith(("$", "${")) and " " not in val):
                        found.append({"type": "secret", "file": rel, "key": key, "git_tracked": is_tracked,
                                      "note": "value looks like a credential (not shown)"})
            except Exception:
                pass
        else:
            for m in SECRET_VALUE_RE.finditer(text):
                line = text[: m.start()].count("\n") + 1
                found.append({"type": "secret", "file": rel, "line": line, "git_tracked": is_tracked,
                              "note": "credential-like string (not shown)"})
        # --- permission rules
        if i.get("kind") in ("settings", "managed-settings"):
            try:
                perms = json.loads(text).get("permissions", {}) or {}
            except Exception:
                perms = {}
            for rule in perms.get("allow", []) or []:
                m = re.match(r"^Bash(?:\((.*)\))?$", rule.strip())
                if not m:
                    continue
                body = (m.group(1) or "*").strip()
                if body in ("*", ""):
                    found.append({"type": "broad", "file": rel, "rule": rule, "note": "approves every shell command"})
                    continue
                words = [w for w in re.split(r"[\s:]+", body.replace("*", " ")) if w]
                if words and words[0] in ("npx", "bunx", "pnpx") and len(words) > 1:
                    words = words[1:]  # the package run by npx is the real tool
                tool = words[0] if words else ""
                sub = words[1] if len(words) > 1 else ""
                blanket = body.endswith((":*", " *", "*"))
                if tool in READONLY_CMDS or (tool == "git" and sub in READONLY_GIT):
                    found.append({"type": "redundant", "file": rel, "rule": rule,
                                  "note": "built-in read-only command, runs without a prompt anyway"})
                elif tool in BROAD_TOOLS and blanket and len(words) == 1:
                    found.append({"type": "broad", "file": rel, "rule": rule,
                                  "note": f"approves every '{tool} ...' subcommand; check for destructive ones"})
        # --- command references that don't exist
        if i.get("kind") in ("instructions", "rule", "subagent", "skill", "command", "settings"):
            if "npm" in cmds:
                for m in re.finditer(r"\b(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?([A-Za-z0-9:_-]+)", text):
                    name = m.group(1)
                    if name in npm_builtin and not re.search(r"\brun\s+" + re.escape(name), m.group(0)):
                        continue
                    if name not in cmds["npm"]:
                        found.append({"type": "missing", "file": rel, "ref": m.group(0),
                                      "note": "script not in package.json"})
            if "make" in cmds:
                for m in re.finditer(r"\bmake\s+([A-Za-z0-9_.-]+)", text):
                    if m.group(1) not in cmds["make"]:
                        found.append({"type": "missing", "file": rel, "ref": m.group(0), "note": "target not in Makefile"})
        # --- paths named in instruction files that don't exist
        if i.get("kind") in ("instructions", "rule", "subagent") and i["scope"] == "project":
            for m in re.finditer(r"`((?:\.{0,2}/)?[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.*{}-]+)+/?)`", text):
                pth = m.group(1)
                if "{" in pth or "*" in pth or pth.startswith(("/v1", "http")):
                    continue
                if not (f.parent / pth).exists() and not (root / pth).exists():
                    found.append({"type": "missing", "file": rel, "ref": pth, "note": "path not found in project"})
    # de-duplicate
    seen, uniq = set(), []
    for x in found:
        k = json.dumps(x, sort_keys=True)
        if k not in seen:
            seen.add(k)
            uniq.append(x)
    if not cmds:
        uniq.append({"type": "info", "note": "no package.json or Makefile at the root: command references not checked"})
    return uniq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--no-home", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    # An explicit --root is taken as given; the default "." walks up to the git root.
    root = git_root(a.root) if a.root == "." else Path(a.root).resolve()
    items = [inspect(f, s) for f, s in candidates(root, not a.no_home)]
    # internal state files in ~/.claude (caches, policy stamps) are not configuration
    items = [i for i in items if not (i["scope"] == "user" and i.get("kind") == "other")]
    always = [i for i in items if i.get("kind") in ("instructions",) and i["scope"] in ("project", "user")
              and Path(i["path"]).parent in (root, Path.home() / ".claude")]
    findings = findings_for(items, root)
    instr_kinds = ("instructions", "rule", "subagent", "skill", "command", "output-style")
    proj_instr = [i for i in items if i["scope"] == "project" and i.get("kind") in instr_kinds]
    pi_tokens = sum(i.get("est_tokens", 0) for i in proj_instr)
    pi_emph = sum(i.get("emphatic_markers", 0) for i in proj_instr)
    reasons = []
    if pi_tokens >= PROMPT_AUDIT_MIN_TOKENS:
        reasons.append(f"{pi_tokens} tokens of project instructions")
    if pi_emph >= PROMPT_AUDIT_MIN_EMPHATIC:
        reasons.append(f"{pi_emph} emphatic markers")
    if len(proj_instr) >= PROMPT_AUDIT_MIN_FILES:
        reasons.append(f"{len(proj_instr)} instruction files")
    summary = {"root": str(root), "files": len(items),
               "always_loaded_instruction_tokens": sum(i.get("est_tokens", 0) for i in always),
               "project_instruction_files": len(proj_instr),
               "project_instruction_tokens": pi_tokens,
               "project_emphatic_markers": pi_emph,
               "prompt_audit": ("run: " + ", ".join(reasons)) if reasons else
                               f"skip: {len(proj_instr)} file(s), {pi_tokens} tokens, {pi_emph} emphatic markers "
                               f"(below {PROMPT_AUDIT_MIN_TOKENS} tokens / {PROMPT_AUDIT_MIN_EMPHATIC} markers / "
                               f"{PROMPT_AUDIT_MIN_FILES} files); review them directly"}
    if a.json:
        print(json.dumps({"summary": summary, "files": items, "findings": findings}, indent=1))
        return
    print(f"root: {root}\nfiles found: {len(items)}\n"
          f"top-level CLAUDE.md/AGENTS.md tokens loaded every session (est.): {summary['always_loaded_instruction_tokens']}\n"
          f"prompt-audit: {summary['prompt_audit']}\n")
    print("| scope | kind | path | lines | ~tokens | notes |\n|---|---|---|---|---|---|")
    for i in sorted(items, key=lambda x: (x["scope"], x.get("kind", ""), x["path"])):
        notes = []
        for k in ("model_mentions", "emphatic_markers", "imports", "model", "effortLevel", "outputStyle",
                  "hook_events", "env_var_names", "permissions_summary", "json_error", "error"):
            if k in i:
                notes.append(f"{k}={i[k]}")
        p = i["path"].replace(str(root) + "/", "").replace(str(Path.home()), "~")
        print(f"| {i['scope']} | {i.get('kind','?')} | {p} | {i.get('lines','')} | {i.get('est_tokens','')} | {'; '.join(notes)} |")
    print("\n## Findings (hygiene, independent of the model)")
    order = {"secret": 0, "broad": 1, "missing": 2, "redundant": 3, "info": 4}
    if not [x for x in findings if x["type"] != "info"]:
        print("- none")
    for x in sorted(findings, key=lambda x: order.get(x["type"], 9)):
        where = x.get("file", "")
        if "line" in x:
            where += f":{x['line']}"
        what = x.get("key") or x.get("rule") or x.get("ref") or ""
        extra = "" if x.get("git_tracked") is None else f" (git tracked: {x['git_tracked']})"
        print(f"- [{x['type']}] {where} {what} — {x['note']}{extra}".replace("  ", " "))


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        pass
