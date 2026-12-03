# usage-guard

Keeps Claude Code aware of your subscription's usage limits and steers long jobs through them, so an overnight run
is not cut off at 100 % with nothing saved and nobody to resume it.

## Install

In a Claude Code session (v2.1.275 or later):

```
/plugin install usage-guard --marketplace nbomers/claude-skills
```

From your shell:

```bash
claude plugin marketplace add nbomers/claude-skills
claude plugin install usage-guard@claude-skills
```

## What it does

- **Band above the prompt:** each rate-limit window (5 hours, week) with the share used and when it resets, plus the
  stage that applies. A toast at 80 % and at 90 % per window.
- **`usage` tool for Claude:** the windows, the session's estimated cost (not a bill), the context size, what one step
  costs here and the stage. Cheap to call; the figures come with every response anyway.
- **Stages** (set in the plugin's options):
  - *Careful from* (80 %): no new big work (subagents, fan-outs, long screenshot series), running jobs first, save at
    natural points, check the usage tool before costly steps.
  - *Pause from* (90 %): start nothing new; wait for running background jobs (they cost no usage while they run, so a
    job that is nearly done is never stopped), then commit and push, schedule a wake-up for the reset and stop.
  - *Stop* (measured): the plugin learns what one step costs in this session (how far the busiest window moved per
    model request) and stops while *Steps kept for saving* (6) still fit under 100 %, never later than *Stop at the
    latest* (99 %). A short, cheap session stops near 99 %, a long, costly one earlier. Then Claude saves at once,
    notes the running jobs and their log files in the wake-up message and stops.
  The wake-up is `send_later` in a cloud session, a one-shot `CronCreate` or `ScheduleWakeup` locally. On waking
  Claude reads the usage tool and the jobs' logs first and continues only once the window has reset.
- **Compacting earlier:** every step sends the whole context, so a big context makes every step dear. At the end of a
  turn whose context holds more than *Compact from* (400k tokens), the conversation is compacted, keeping the task,
  the decisions, branches, PR numbers, running jobs and the next step. 0 turns it off.

Limits: off a subscription the windows are empty and nothing changes. The step cost is learned from whole percent
points, so it is rough for the first readings (it starts at 0.5 % a step). Other sessions of the same account use the
same windows and make steps look dearer. Waking up needs a scheduling tool in the session. A cloud container idle for
long may be reclaimed, which ends background jobs: their logs then end abruptly, and Claude runs them again. A turn
that runs for hours is only compacted at its end; the engine's own compaction still runs near the window's end.
