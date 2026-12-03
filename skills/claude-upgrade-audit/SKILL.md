---
name: claude-upgrade-audit
description: Audit a project's Claude setup after a new Claude model or Claude Code release. Researches official Anthropic sources (model docs, prompting and migration guides, Claude Code changelog, announcements) and official plus team YouTube channels, then checks CLAUDE.md, settings.json, rules, subagents, skills, hooks, workflows and org/user instructions line by line, and answers in chat with sourced proposals and ready-to-paste new files. Also flags leaked secrets, over-broad or redundant permission rules and stale command/path references in that config. Use this whenever someone mentions a new Claude model (e.g. "Opus 5.6 is out", "we switched to Sonnet X"), asks whether their CLAUDE.md or settings are still needed or up to date, wants to know which new settings, modes or features are worth turning on after an update, or asks to "clean up" or "modernize" their Claude configuration, even if they don't say "audit".
---

# Claude upgrade audit

A new model or Claude Code release often makes parts of a setup pointless or
even harmful: workarounds for the old model's habits, emphatic rules the new
model over-applies, pinned model IDs, settings whose defaults changed. It also
brings new settings and modes worth using. This skill finds those, proves each
with an official source, and hands the user ready-to-paste files.

The value is the comparison with *this* project's configuration. A summary of
what's new is something Anthropic already publishes; don't stop there.

## Ground rules

- **Your memory is out of date by construction.** The model being audited is
  probably newer than your training data. Every statement about the new model or
  a Claude Code feature comes from a source you read in this run, with its URL.
- **Official sources decide.** YouTube and community claims without an official
  page behind them are reported as *unconfirmed* and never go into a proposed file.
- **Propose, don't apply.** The answer goes in chat. Change the user's config
  files only after they say which proposals to apply. The one file you write
  yourself is the skill's state file (step 7).
- **Knowledge stays, workarounds go.** Project knowledge (commands, architecture,
  conventions) is almost never made obsolete by a model upgrade. Behavior
  steering often is. See `references/audit-guide.md`.
- **Numbers over adjectives.** Token counts, line counts, prices, versions.
- Answer in the user's language.

## Workflow

### 1. Establish the jump

Work out *from* which model/version *to* which:
- Read the state file `.claude/upgrade-audit.md` in the project root, if present
  (last audit date, models, Claude Code version, channels, search terms,
  declined proposals). If it doesn't exist, copy `assets/upgrade-audit.template.md`
  there at the end of the run (step 7).
- **To:** what the user names; otherwise the model you are running as (your
  system prompt says); otherwise the newest in the models overview.
- **From:** what the user names; otherwise the state file; otherwise infer from
  config (pinned IDs, mentions in CLAUDE.md). If you can't tell, assume the
  previous model of the same family and say so in the report.
- Claude Code version now: `python3 <skill>/scripts/changelog_slice.py --latest`
  (and `claude --version` if available).
- Research range: if the state file has a `claude_code_version`, start the
  changelog **after that version** (`--since-version`), not after the audit date:
  teams often run a version older than the newest one on audit day, and a date
  filter would skip the versions in between. Otherwise use the release date of
  the "from" model, else 90 days ago. For announcements and YouTube use the
  last audit date.

Only ask the user if the "to" model is genuinely unclear. On a first run with no
team channels in the state file, ask once, briefly, whether they have own/team
YouTube channels to include. Don't block on the answer if they've already left.

### 2. Inventory the configuration

```bash
python3 <skill>/scripts/discover_config.py --root <project>
```

It lists every CLAUDE.md/AGENTS.md, `.claude/**` file, `.mcp.json`, CI workflow
that runs Claude, `~/.claude/**` config and managed settings, with lines, tokens,
model mentions, emphatic-wording counts, settings keys and hook events (env var
*names* only, never values). Then read the files that matter: all instruction
files, all settings files, subagents and skills that pin models or contain
workarounds.

The same run ends with **hygiene findings** that matter whatever the model:
credentials in config files (and whether git tracks them), allow rules that are
redundant or too broad, and commands or paths the instructions name that don't
exist. Treat these as first-class results, not a side note: a committed API key
outranks every model-related finding, and a `Bash(npx drizzle-kit:*)` that
quietly approves `drop` matters more than a token saving. How to judge each type
is in `references/audit-guide.md`, section 0. Verify each finding before you
report it (the script matches patterns; it can be wrong).

Also include configuration that is not in files:
- Organization instructions, user preferences or project instructions visible
  in your own context: audit them like CLAUDE.md (they're edited in settings,
  not files; see the audit guide).
- If you have tools for them: the cloud environment (setup script, network),
  scheduled tasks, workflow scripts.

### 2b. Built-in instruction audit — only when it pays

Claude Code (v2.1.283+) has its own audit of instruction files for patterns
written for older models, stale paths/commands and contradicting files:
`/doctor prompt-audit`, which runs through the bundled `claude-api` skill. It is
thorough but not cheap: in tests it added roughly 60–80k tokens per run, and on
a 10-line CLAUDE.md it found nothing that reading the file didn't.

So follow the `prompt-audit:` line at the top of the inventory output:
- **run** (enough project instructions, emphatic wording or instruction files to
  be worth it): if the `claude-api` skill is available to you, invoke it with the
  argument `prompt-audit` and take its findings as input for step 4. Don't redo
  that work by hand; your job on its findings is to check them against the new
  model's sources, add citations, and merge them with what it doesn't cover
  (settings, permissions, hooks, workflows, new features, YouTube, search list).
  If the skill isn't available (other harness, older version, bundled skills
  disabled), review the instructions yourself with the audit guide.
- **skip**: read the few instruction lines yourself with the audit guide; it
  takes seconds. Mention in one line that `/doctor prompt-audit` exists if the
  instructions grow.

The thresholds live at the top of `scripts/discover_config.py`. The user can
override either way ("run the full prompt audit", "keep it cheap").

### 3. Research

Read `references/sources.md` for URLs, what to read from each, and sizes.
Reading is the main cost of this skill. Fetch large pages to a file and read
the sections you need (`curl -s <url>.md > f; grep -n '^#' f; sed -n 'a,bp' f`)
instead of loading whole pages; a whole migration guide is ≈23k tokens, its
"from <old model>" section a fraction of that.
Four strands, independent of each other — if you can spawn subagents, run them in
parallel, and ask each for **facts with URL, date and a short quote**, not a
summary, so you can cite them:

1. **Model docs:** models overview, the new model's page, its prompting guide
   (most important for instructions), the migration guide's checklist and
   "from <old model>" section only.
2. **Claude Code:** `scripts/changelog_slice.py --since-version <v> --config-relevant`
   (or `--since-date <date>` when there is no recorded version)
   (≈10k tokens for two weeks, ≈30k for three months: hand larger ranges to a
   subagent); then only the docs pages for features the changelog or inventory
   point to (settings, model-config, permission-modes, memory, …).
3. **Announcements:** the launch post on anthropic.com/news and related
   engineering/blog posts.
4. **YouTube:** `scripts/youtube_feed.py --since <date> [--keywords '<terms>'] <channels from state file>`.
   Use the search terms as the keyword filter for non-official channels; for the
   official channels, list everything in range and pick by title. Follow official
   links in descriptions to the docs. Try `--transcripts` once; if it reports
   `RequestBlocked` (normal on cloud machines), say so in the report and don't
   infer video content from titles.

Use WebSearch for things the fixed sources don't cover (e.g. the launch post's
exact URL). Skip a strand that clearly has nothing for this jump, and say so.

### 4. Analyze

Go through the inventory with `references/audit-guide.md`. For each finding,
one verdict: Remove, Rewrite, Update, Add or Keep, with source, confidence and
impact. Check the state file's "Declined proposals" and don't propose those
again unless something new changes the picture (then say what).

If the repo contains Claude API / Agent SDK harness code, point to
`/claude-api harness-audit` for that code rather than auditing it here.

### 5. Validate

Before anything goes into the report:
- every proposed settings key exists in the current `settings.md`
  (`curl -s https://code.claude.com/docs/en/settings.md | grep -n '<key>'`);
- every model ID appears in the models overview;
- every proposed JSON file parses (`python3 -m json.tool`);
- every proposed file is complete, keeps everything you didn't propose to change,
  and is ready to paste.

Drop or downgrade anything that fails.

### 6. Report in chat

Use `references/report-template.md`. Most important first. Each proposal
cites its source. The complete new files go in the "Proposed files" section,
so the user can paste them directly or ask you to apply them.

### 7. Update the state file

Write `.claude/upgrade-audit.md` (from the template if new):
- last audit: date, from/to model, Claude Code version;
- search terms: add the new model names, new feature and setting names you met;
  drop model-name terms for models two or more generations older than the
  current lineup (they only match old videos), whoever added them; keep any
  other term. A term marked `(keep)` in the file always stays;
- channels: keep the official ones, add team channels the user named;
- declined proposals: add any the user rejects in follow-up messages.

Mention the update in the report's "Search list updated" section. Don't commit
it; tell the user it's there to commit so the team shares the list.

## Applying proposals

When the user picks proposals ("apply P1, P3, P5"), write exactly those changes,
re-validate JSON, show a short summary per file, and record rejected ones in the
state file. Don't commit or push unless asked.

## Files in this skill

- `scripts/discover_config.py`: configuration inventory with token counts, plus hygiene findings
- `scripts/changelog_slice.py`: Claude Code changelog entries for a version/date range, filtered
- `scripts/youtube_feed.py`: recent videos per channel via RSS, optional transcripts
- `references/sources.md`: source catalog, what to read, sizes
- `references/audit-guide.md`: how to judge each kind of config; verdicts; validation
- `references/report-template.md`: structure of the chat answer
- `assets/upgrade-audit.template.md`: state file template
