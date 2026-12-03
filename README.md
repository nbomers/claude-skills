# claude-skills

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Claude Code](https://img.shields.io/badge/Claude_Code-skills_%26_plugins-D97757)](https://code.claude.com/docs)

Skills and plugins for [Claude Code](https://code.claude.com/docs) that I use in my own projects: keeping a Claude
setup current after model upgrades, merging pull requests safely, and getting long jobs through rate limits.

| Name | Type | In one line |
|---|---|---|
| [claude-upgrade-audit](skills/claude-upgrade-audit/) | skill | Checks your Claude config against the official docs after a model or Claude Code upgrade |
| [merge-train](skills/merge-train/) | skill | Merges several open PRs strictly one after another, each with its own green CI run |
| [usage-guard](plugins/usage-guard/) | plugin | Shows your rate-limit windows and steers long jobs through the limit |

## Skills

### claude-upgrade-audit

After a new model or Claude Code release, parts of a `CLAUDE.md` or `settings.json` are often obsolete workarounds,
and new settings go unused. The skill compares your configuration line by line with the official model docs, the
changelog and YouTube, flags leaked secrets and over-broad permissions on the way, and answers with sourced
proposals and ready-to-paste files. → [README](skills/claude-upgrade-audit/README.md)

### merge-train

Every merge makes the other open PRs stale, and parallel CI runs on few runners slow each other into timeouts. The
skill plans a logical order, asks once, then merges one PR at a time: wait for its CI, merge, only then the next,
keeping the runner free for the PR in front. → [SKILL.md](skills/merge-train/SKILL.md)

## Plugins

### usage-guard

A long job that hits 100 % of the usage limit stops with nothing saved. The plugin shows the rate-limit windows above
the prompt, gives Claude a `usage` tool, and has it slow down, save and schedule a wake-up before the limit is
reached. → [README](plugins/usage-guard/README.md)

## Installation

### Skills

Copy a skill's folder into `~/.claude/skills/` (for you, in every project) or `.claude/skills/` in a project (for
everyone in that repo):

```bash
git clone https://github.com/nbomers/claude-skills.git
cp -r claude-skills/skills/claude-upgrade-audit ~/.claude/skills/
cp -r claude-skills/skills/merge-train ~/.claude/skills/
```

Claude picks a skill up by its description; you can also call it by name, e.g. `/merge-train`.

### Plugins

This repository is a plugin marketplace. In a Claude Code session (v2.1.275 or later):

```
/plugin install usage-guard --marketplace nbomers/claude-skills
```

Or from your shell:

```bash
claude plugin marketplace add nbomers/claude-skills
claude plugin install usage-guard@claude-skills
```

## License

[MIT](LICENSE)
