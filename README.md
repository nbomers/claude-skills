# claude-skills

Skills and plugins for [Claude Code](https://code.claude.com/docs).

| Name | Type | What it does |
|---|---|---|
| [`claude-upgrade-audit`](skills/claude-upgrade-audit/) | skill | After a new Claude model or Claude Code release: checks your CLAUDE.md, settings, agents, hooks and workflows against the official docs and proposes sourced changes |
| [`merge-train`](skills/merge-train/) | skill | Merges several open pull requests strictly one after another, each with its own green CI run |
| [`usage-guard`](plugins/usage-guard/) | plugin | Shows your rate-limit windows, gives Claude a usage tool and steers long jobs through the limit ([README](plugins/usage-guard/README.md)) |

## Installing a skill

Copy the skill's folder into one of the skill directories Claude Code reads:

- `.claude/skills/<name>/` in a project: for everyone working in that repo (commit it)
- `~/.claude/skills/<name>/`: for you, in every project

The folder must contain a `SKILL.md`. Claude picks the skill up by its description; you can also call it by name,
e.g. `/claude-upgrade-audit`.

## claude-upgrade-audit

A new model or Claude Code version often makes parts of a setup pointless or harmful: workarounds for the old model's
habits, emphatic rules the new model over-applies, pinned model IDs, settings whose defaults changed. It also brings
new settings and modes worth turning on. This skill finds those and backs each one with an official source.

**Run it** manually after an upgrade, for example:

> Opus 5.6 is out. Is our Claude setup still up to date?

**What it does**

1. Works out the jump (from which model/version to which), using the state file from the last run if there is one.
2. Inventories the configuration: `CLAUDE.md`, `AGENTS.md`, `.claude/**`, `.mcp.json`, CI workflows that run Claude,
   `~/.claude`, managed settings, and org/user instructions it can see. Token counts per file.
3. Hygiene checks that matter whatever the model: credentials in config files (value never shown), allow rules that
   are redundant or approve every subcommand of a tool, commands and paths in the instructions that don't exist.
4. Researches the change: model pages, prompting and migration guides, the Claude Code changelog for exactly the
   versions since the last audit, announcements, and YouTube (official channels plus your team's).
5. Runs Claude Code's built-in `/doctor prompt-audit` only when the instruction files are big enough to justify the
   cost.
6. Answers in chat: proposals ranked by risk (Remove / Rewrite / Update / Add / Fix, each with source, confidence and
   impact), complete proposed files ready to paste, what stays and why, unconfirmed YouTube claims, all sources.
7. Updates `.claude/upgrade-audit.md`: last audit, YouTube channels, search terms (new names added, model names two
   generations old dropped unless marked `(keep)`), declined proposals so they aren't suggested again. Commit it so
   the team shares one search list.

It changes your configuration only after you say which proposals to apply.

**Requirements:** Python 3 (standard library only), `curl`, network access to `code.claude.com`,
`platform.claude.com`, `anthropic.com`, `claude.com`, `registry.npmjs.org`, `raw.githubusercontent.com` and `youtube.com`.
Optional: `youtube-transcript-api` for transcripts (YouTube usually blocks them from cloud machines; the skill
then says so instead of guessing from titles).

**Cost:** a full run read 175k–275k tokens in tests, most of it official docs. It reads only the sections it needs
from large pages and hands long changelog ranges to a subagent where it can.

**Contents**

| Path | Purpose |
|---|---|
| `SKILL.md` | The workflow |
| `scripts/discover_config.py` | Configuration inventory and hygiene findings |
| `scripts/changelog_slice.py` | Claude Code changelog for a version or date range, with release dates, filtered |
| `scripts/youtube_feed.py` | Recent videos per channel via RSS, optional transcripts |
| `references/` | Source catalog, audit guide, report template |
| `assets/upgrade-audit.template.md` | State file template |
| `evals/` | Three test cases with graders (not needed to use the skill) |

The scripts also work on their own, e.g.
`python3 scripts/changelog_slice.py --since-version 2.1.300 --config-relevant`.
