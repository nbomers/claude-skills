# Sources

Official sources first. Every proposal in the report needs at least one of these
behind it. Most doc pages are available as Markdown by appending `.md`, which is
much cheaper to read than the HTML page.

URLs move. If one 404s or redirects, look it up in the doc index
(`https://platform.claude.com/llms.txt`, `https://code.claude.com/docs/llms.txt`)
instead of guessing a new path.

## Contents
1. Model documentation (what the new model does differently)
2. Claude Code documentation (settings, modes, features)
3. Announcements
4. YouTube
5. Reading budget

## 1. Model documentation — platform.claude.com

| What | URL pattern | Read |
|---|---|---|
| Lineup, IDs, default effort, retirement dates | `https://platform.claude.com/docs/en/models/overview.md` | whole (≈20 KB) |
| Per-model page | `https://platform.claude.com/docs/en/models/<model-slug>/overview.md` | whole |
| **Prompting guide for the new model** | `https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-<model-slug>.md` | whole (≈30 KB). The most important source for CLAUDE.md and instruction changes. |
| General prompting best practices | `https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices.md` | the sections the per-model guide points to |
| Migration guide | `https://platform.claude.com/docs/en/models/<model-slug>/migration-guide.md` | **only** the "migration checklist" and the "from <old model>" section: the full page is ≈90 KB and mostly API details |
| System prompt release notes | `https://platform.claude.com/docs/en/release-notes/system-prompts/overview.md` | the entry for the new model, if it is a claude.ai model |
| Effort | `https://platform.claude.com/docs/en/build-with-claude/effort.md` | if effort defaults changed |
| Deprecations | `https://platform.claude.com/docs/en/about-claude/model-deprecations.md` | if config pins model IDs |

`<model-slug>` looks like `opus-5-5`, `sonnet-5-5`, `haiku-5-5`, `fable-5-2`. Take
the exact slug from the models overview rather than guessing.

## 2. Claude Code documentation — code.claude.com

| What | URL |
|---|---|
| Changelog (use the script, never read whole: ≈1.5 MB) | `scripts/changelog_slice.py` (raw source: `https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md`) |
| Latest version and release dates | `scripts/changelog_slice.py --latest` (npm registry) |
| Settings keys (validate every key you propose here) | `https://code.claude.com/docs/en/settings.md` |
| Model, effort, extended context, compaction | `https://code.claude.com/docs/en/model-config.md` |
| Permission modes (incl. auto mode) | `https://code.claude.com/docs/en/permission-modes.md`, `https://code.claude.com/docs/en/auto-mode-config.md` |
| CLAUDE.md, rules, auto memory | `https://code.claude.com/docs/en/memory.md` |
| What lives where in `.claude/` | `https://code.claude.com/docs/en/claude-directory.md` |
| Best practices | `https://code.claude.com/docs/en/best-practices.md` |
| CLAUDE.md vs skills vs hooks vs subagents | `https://code.claude.com/docs/en/features-overview.md` |
| Hooks, skills, subagents, workflows | `hooks-guide.md`, `skills.md`, `sub-agents.md`, `workflows.md` under `https://code.claude.com/docs/en/` |
| Costs, prompt caching | `costs.md`, `prompt-caching.md` |
| Env vars, CLI flags | `env-vars.md`, `cli-reference.md` |

Only open the feature pages that matter for what the inventory found or the
changelog changed. Reading all of them is ≈400 KB and buys nothing.

## 3. Announcements

- `https://www.anthropic.com/news` — the launch post for the model (benchmarks,
  headline behavior changes). Good for "what's new", weak for "what to change".
- `https://www.anthropic.com/engineering` — engineering posts, sometimes with
  concrete prompting or harness advice after a launch.
- `https://claude.com/blog` — product posts (Claude Code features, apps).
- The model's system card (linked from the launch post) — only for behavior
  questions the docs leave open.

Launch posts are marketing as well as information. Prefer the docs page when
both say something about the same behavior.

## 4. YouTube

Run `scripts/youtube_feed.py` with the channels from the state file. Defaults:

| Channel | Handle | Why |
|---|---|---|
| Anthropic | `@anthropic-ai` | company channel: launches, research, interviews |
| Claude | `@claude` | official product channel ("Built by Anthropic"): monthly "Everything new in Claude", developer talks, Claude Code features |

Plus the user's own / team channels from the state file.

What the script gives you: title, date, URL, and the video description. Official
descriptions often link the exact doc page or announcement — follow those links:
that turns a video hint into an official source.

Transcripts: `--transcripts` tries `youtube_transcript_api` (`pip install
youtube-transcript-api`). From cloud machines YouTube usually blocks this
("RequestBlocked"); locally it usually works. When blocked, say so in the report
and work from descriptions and linked pages — do not guess what a video says from
its title.

A claim found only on YouTube (no official page confirms it) is **unconfirmed**.
It goes into the "Unconfirmed" section of the report, never into a proposed file,
unless the user tests it and asks for it.

## 5. Reading budget

Rough sizes, so you can plan context:

| Source | Size | Tokens (≈ bytes/4) |
|---|---|---|
| Changelog, full | 1.5 MB | ≈ 380k — never |
| Changelog, 3 months, fixes dropped | ≈ 240 KB | ≈ 60k |
| Changelog, 3 months, `--config-relevant` | ≈ 125 KB | ≈ 31k — hand to a subagent |
| Changelog, 2 weeks, `--config-relevant` | ≈ 40 KB | ≈ 10k — fine inline |
| Prompting guide for one model | ≈ 30 KB | ≈ 7k |
| Migration guide, full | ≈ 90 KB | ≈ 23k — read one section |
| Settings reference | ≈ 45 KB | ≈ 11k — grep for the keys you need |

(Measured December 2026; re-measure if they look off.)
