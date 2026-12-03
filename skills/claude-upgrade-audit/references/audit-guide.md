# Audit guide

How to judge each piece of configuration against a model or Claude Code
upgrade. These are *patterns to check*, not facts about any particular model:
confirm every specific claim against the current docs (see `sources.md`) before
you propose a change, because what was true for one model generation is often
reversed for the next.

## Contents
0. Hygiene checks (every run, independent of the model)
1. The core question
2. Verdicts
3. Instruction files (CLAUDE.md, AGENTS.md, rules, org/user instructions)
4. settings.json and environment
5. Subagents, skills, commands, output styles
6. Workflows, hooks, CI, scheduled tasks, cloud environments
7. Opportunities (new things worth adding)
8. Measuring impact
9. Validation before you show a proposal

## 0. Hygiene checks (every run, independent of the model)

`scripts/discover_config.py` reports these under "Findings". They are not about
the upgrade, but they are often the most valuable part of the audit, so they go
into the report as proposals like everything else, ranked by risk. Label them
"not model-related" so the user sees why they're there.

| Type | What to do | Source to cite |
|---|---|---|
| **secret** (credential-like value in a config file) | Always first in the report. Never repeat the value, not even partly. Propose removing it from the file and moving it out of the repo (shell env, user settings, `apiKeyHelper` or a secret store; check the settings docs for the current options). If `git_tracked` is true, say that deleting it is not enough: the key must be revoked/rotated by its owner. Rewriting git history is hard to undo and affects every clone: mention it as an option only, never do it without explicit approval. | settings docs (`env`, `apiKeyHelper`) |
| **broad** (allow rule approving every subcommand of a tool) | Name the destructive subcommands it lets through without a prompt (`drizzle-kit drop`, `git push --force`, `make deploy`, `docker system prune`, ...), as far as you can tell from the project. Propose narrower allow rules for what the project actually uses, or `ask`/`deny` rules for the dangerous subcommands. It's a trust decision: give the trade-off and a recommendation, don't just tighten. | permissions docs (rule syntax, deny/ask precedence) |
| **redundant** (allow rule for a built-in read-only command) | Propose removing it: those commands run without a prompt anyway, and the rules make the list look like it governs more than it does. Re-check the current read-only list in the permissions docs first; it can change. | `https://code.claude.com/docs/en/permissions.md` → "Read-only commands" |
| **missing** (command or path named in instructions/agents/allow rules/hooks that doesn't exist) | Report the mismatch and every place it occurs. Don't guess which side is wrong: either the script/target/path is missing or the instruction is stale. Ask, or offer both fixes. If many paths are missing at once (e.g. no `src/` at all), the checkout may be partial: say so instead of listing each. | the project files themselves |

## 1. The core question

For each line: **would the new model behave worse without it?**

Instructions fall into two groups, and the upgrade affects them very differently:

- **Knowledge** the model cannot see or infer: build/test commands, architecture,
  naming conventions, where things live, team rules, domain facts, gotchas in
  this codebase. An upgrade almost never makes these obsolete. Keep them (only
  flag them if they are plainly stale against the repo, and say that this is not
  model-related).
- **Behavior steering** written to correct a model's habits: "think step by
  step", "be thorough", "don't stop early", "read the file before editing",
  "don't over-engineer", "ALWAYS/NEVER" in caps, the same rule repeated three
  times, formatting nags, reminders to use a tool. These are the candidates.
  Each was a workaround for a specific model's behavior; a new model may already
  do it by default, may now over-apply it, or may need it phrased differently.

Most of the value of an upgrade audit is in the second group. Resist the urge to
rewrite the first.

## 2. Verdicts

Give each finding exactly one:

| Verdict | Meaning | Needs |
|---|---|---|
| **Remove** | The new model does this by default, or the setting/feature is gone | official source saying so |
| **Rewrite** | Still needed, but the phrasing now backfires (e.g. emphatic wording the new guide says causes overreaction) or should move elsewhere (hook, rule, skill) | source + the new text |
| **Update** | Outdated reference: model ID, renamed key, changed default, retired model | source (models overview, settings docs, changelog line) |
| **Add** | New setting, mode or feature that fits evidence in this project | source + evidence from the repo/config + validated syntax |
| **Keep** | Checked and still right | short reason (list these briefly; they show the audit was done) |

Confidence per finding: **high** (docs say it explicitly), **medium** (docs imply
it, or it follows from a documented default), **low** (inference or community
report only). Say what would change your mind, e.g. "low: only a YouTube demo
shows this; a quick A/B run of task X with and without the line would settle it".

## 3. Instruction files

Includes `CLAUDE.md` (root and nested), `CLAUDE.local.md`, `AGENTS.md`,
`.claude/rules/*`, `~/.claude/CLAUDE.md`, and any organization instructions,
user preferences or project instructions you can see in your own context.

Check against the new model's prompting guide:
- Emphatic language (CAPS, "CRITICAL", "you MUST") — newer guides have repeatedly
  warned this causes over-application. Check what the current guide says.
- Instructions that duplicate documented default behavior of the new model.
- Instructions that conflict with how the new model is documented to work
  (e.g. thinking/effort guidance, progress updates, verbosity, tool use).
- Rules the harness now enforces itself (check the changelog: a hook, permission
  mode or built-in check may have taken over).
- Rules that should be a **hook** instead (must happen every time, no judgment:
  formatting, a check before commit) or a **skill** (long procedure needed only
  sometimes) or a **path-scoped rule** (only relevant to one directory). Moving
  them saves tokens in every session; see `features-overview.md`.
- Size: report the always-loaded token count. Every token in a top-level
  CLAUDE.md is paid in every session and every subagent that loads it.

**Org instructions, user preferences, claude.ai project instructions** are
configuration too, but not files you can edit. Quote the affected sentence,
propose replacement text, and say where it is changed (organization settings by
an admin; personal preferences in the user's own settings). Don't copy them into
repo files.

## 4. settings.json and environment

Files: `.claude/settings.json`, `.claude/settings.local.json`,
`~/.claude/settings.json`, managed settings. Also env vars set there.

Check:
- `model` / per-agent `model:` / workflow and CI model arguments: pinned to an
  old or retiring ID? An alias (`opus`, `sonnet`) moves automatically — say so
  when a pin looks unintentional, and keep pins that look deliberate (cost,
  reproducibility), noting the trade-off.
- Effort: default effort can differ per model (see models overview). A setting
  that raised effort for the old model may now be the default, or too high/low.
- Thinking-related env vars and settings left from older models (e.g. fixed
  thinking budgets) when the new model uses adaptive thinking — verify in docs.
- Permission mode and allow/deny lists: new modes (check `permission-modes.md`)
  can replace long allowlists; a mode is a trust decision, so present the
  trade-off and let the user choose.
- Keys the changelog marks as renamed, removed, or changed in default.
- Context/compaction settings, fast mode, output style.

Never print secret values. Refer to env vars by name.

## 5. Subagents, skills, commands, output styles

- `model:` in subagent frontmatter: does the split still make sense with the new
  lineup and prices (models overview)?
- Skill descriptions written "pushy" to fight undertriggering may overtrigger on
  a model that follows instructions more closely — only flag with evidence.
- Workarounds inside skills/commands for old model or old harness limitations.
- Hardcoded model IDs, effort levels, or tool names that changed.

## 6. Workflows, hooks, CI, scheduled tasks, cloud environments

- `.claude/workflows/*` scripts: model/effort per agent, agent counts, turn
  limits written for a weaker model.
- Hooks: events renamed or added (changelog); hooks that re-inject reminders the
  new model no longer needs (each injection costs tokens every time it fires).
- `.github/workflows/*` running Claude: action version, model argument, max turns.
- Agent/API harness code in the repo: if the project calls the Claude API or
  Agent SDK itself, recommend `/claude-api harness-audit` (Claude Code ≥ 2.1.335)
  for that code instead of auditing it here.
- If your tools can read them: the cloud environment (setup script, network),
  scheduled tasks (their prompts are instructions too).

## 7. Opportunities

Only propose an **Add** when the repo or config shows a need:
- many permission prompts / long allowlists → a permission mode or
  `/fewer-permission-prompts`
- repeated manual instruction ("always run X after Y") → a hook
- large CLAUDE.md sections used for one task → a skill or path-scoped rule
- expensive model on cheap subagent tasks → per-agent model
- a new feature from the changelog that matches something the team does by hand

A new feature with no evidence of need is not a proposal; at most a one-line
"worth knowing" note.

## 8. Measuring impact

Use numbers wherever you can:
- tokens removed from always-loaded files (≈ characters / 4), and per day if the
  user mentions how many sessions they run
- number of lines/rules changed per file
- price differences from the models overview when proposing a model switch
- for behavior changes: what a quick A/B check would be (one representative task,
  with and without the line)

## 9. Validation before you show a proposal

- Every settings key you propose: grep it in the current `settings.md` (or the
  JSON schema the docs link). If you can't find it, don't propose it.
- Every model ID: from the models overview.
- Every proposed JSON file: parse it (`python3 -m json.tool`).
- Every proposed file: complete and ready to paste — the user asked for
  ready-to-use files, not fragments, unless the file is long (> ~150 lines);
  then give a unified diff plus the changed sections in full.
