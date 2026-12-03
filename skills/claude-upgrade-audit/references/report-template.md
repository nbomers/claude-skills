# Report template (chat answer)

Write the report in the user's language. Translate the headings; keep code,
file contents, keys and model IDs as they are. Lead with what matters most,
especially bad news (a retired model ID that will break, a removed setting).

```markdown
## Upgrade audit: <from model> → <to model>
Checked <date> · Claude Code <version> · sources up to <newest source date>

**Bottom line**
- <most important finding, with a number>
- <2–4 more, most important first>
- <N proposals: x remove, y rewrite, z update, w add · ≈T tokens less in every session>

### What changed that affects you
| Change | Source | Affects |
|---|---|---|
| <one line> | [<page title>](<url>) (<date>) | `<file>` / setting |

### Proposals
Hygiene findings (secrets, broad or redundant permissions, missing commands or
paths) are proposals too, marked "(not model-related)". Order all proposals by
risk: a committed secret is always P1.

#### P1 · <Remove|Rewrite|Update|Add|Fix> · `<path>:<line>`
- **Now:** `<current text or setting>`
- **Proposed:** `<new text>` (or "delete")
- **Why:** <one or two sentences>
- **Source:** [<title>](<url>) — "<short quote>"
- **Confidence:** <high|medium|low> — <what would change it>
- **Impact:** <tokens / cost / behavior>
- **Check:** <how to verify, if behavior-related>

#### P2 · ...

### Proposed files
For each file with at least one accepted-by-default proposal, the complete new
file, ready to paste:

`<path>`
~~~<lang>
<full new content>
~~~
(For files over ~150 lines: a unified diff, then the changed sections in full.)

For instructions that are not files (org instructions, user preferences,
project instructions in claude.ai): the replacement text, and where to change it.

### Unconfirmed (YouTube / community)
- <claim> — [<video title>](<url>) (<channel>, <date>) — not in official docs as of <date>; how to test: <...>

### Checked and kept
- `<path>`: <what> — <why it stays, one line>

### Sources
1. [<title>](<url>) — <date or "accessed <date>">
2. ...

### Search list updated
<what changed in .claude/upgrade-audit.md: new search terms, channels; or "unchanged">

### Next step
<one recommendation, e.g. "Say which proposals to apply and I'll write the files."
If transcripts were blocked or a source was unreachable, say so here.>
```

Keep each proposal short. The user should be able to accept or reject it in a
few seconds. Ten precise proposals beat thirty vague ones; if there are many
small ones of the same kind (e.g. a model ID in eight files), group them into one.
