---
name: merge-train
description: Merge several open pull requests one after another without breaking each other - one PR at a time, keep the CI runner free for it, wait for its CI, merge, only then the next. Use whenever someone asks to merge the open PRs, to "land", "clean up" or "finish" several PRs, even if they don't say how.
---

# Merging several PRs: one train, one car at a time

Every merge moves the default branch (here `main`), so every other open PR is stale the moment one lands. With few
CI runners and long runs, the only order that works is strictly serial. Touching PR B while PR A still waits for CI
wastes B's run (A's merge makes it stale), starts parallel runs that slow each other into timeouts, and mixes
branches in one checkout.

Adapt the marked places (**adapt:**) to your repository before use.

## 1. Plan, then ask once

0. **One train at a time.** An open PR with the label `merge-train` means another train is running (someone else's
   session, an automation). Don't start a second one: two trains cancel each other's runs. Tell the person which PR
   carries it and stop. Label on a PR with no CI run and no activity for over 2 h → probably a train that died; ask
   the person before removing the label.
1. List the open PRs: draft or ready, author, last CI result and which commit it tested, mergeability, changed
   files. Leave out drafts the person didn't name and PRs with an unresolved review.
2. Work out the **logical order** (section 2), whether the person said "all" or named PRs. Named PRs in an order
   that breaks section 2, or depending on a PR not named → don't just follow it: say which PR should go first and
   why, and propose the corrected order. The person decides; if they keep their order after hearing the reason,
   take it.
3. Tell the person the order, the PRs left out and why, and an estimate of the time per PR (a run's length depends on
   what the PR changed if your CI uses path filters). Say that during the train other PRs' CI runs get cancelled
   (section 4), teammates' too.
   Ask **once** to confirm the list, and whether the other ready PRs go back to draft meanwhile (their runs go stale
   anyway). If merging deploys to production: no merge without this OK, and the OK covers only the PRs on the list.
   Other people's PRs only if the person put them on the list explicitly.
4. Keep the list as tasks, one per PR, so the order survives a long session.

## 2. Logical order

Each rule settles what the ones above leave open:

1. **Dependencies first.** A PR based on another PR's branch (base is not `main`), or whose body or commits say
   "needs", "after", "builds on #X", goes after X. A PR fixing a CI failure or flaky test the others hit goes first:
   after it, merging `main` makes them green instead of red twice.
2. **Free merges next:** green full run on a head that already contains the current `main` - no new run needed.
3. **Database migrations by number.** Two PRs adding migration files: lower number first; a later one with the same
   number renumbers after merging `main`.
4. **Small and disjoint before big and overlapping.** Of PRs touching the same files, the smaller one first, so the
   big one resolves conflicts once instead of the small one each time.
5. **Hotspots last:** files nearly every PR touches (**adapt:** e.g. translations, global stylesheet, main app file).
6. Ties: urgent/blocker labels, then your roadmap order, then the oldest PR.

Show the order as a table: PR, why at this place, needs a full run (yes/no).

## 3. One PR - never start the next before this one is merged or dropped

1. `git status` clean, then `git fetch origin main <branch>`, `git checkout <branch>`, `git merge origin/main`.
   Already up to date with a green full run on this head → go to step 5.
2. Conflicts: resolve only what is mechanical. Generated files (lockfiles, build output, generated code) are never
   merged by hand: take `main`'s version and rerun their generator. A conflict in logic someone else owns → drop the
   PR (step 6).
3. Run the local checks of the touched area. Red because of the merge → fix in this PR. Red on `main` too → drop the
   PR for now and report the failure on `main`.
4. Push, add the label `merge-train` (only this PR carries it), mark it *Ready for review*, start the runner guard
   (section 4), set the wake-ups (section 5) and **end the turn**. No `sleep`, no polling, no work on other PRs while
   waiting.
5. Green → merge. Prefer a merge commit if your CI can skip re-testing a tree the PR run already tested; otherwise
   use your repository's usual merge method. Then delete the branch and mark the task done.
6. Red: the PR's own failure that one small fix solves → fix, push, back to 4. Anything else (flaky test, foreign
   failure, second red) → set the PR back to draft, remove the train label, comment on it what failed and why it was
   dropped, go on with the next PR. Never skip or weaken a test to get green.

Before each new PR, read the state again from GitHub, not from memory: someone else may have merged or pushed.

## 4. Keep the runner for the train

Teammates and automations keep pushing while the train runs; each push queues a run that takes the runner before the
train's PR or runs beside it and slows both. Only needed if your CI capacity is small (e.g. one self-hosted runner).

Every few minutes while the train's PR waits for or runs CI, cancel:

- every other PR's queued or running run while this PR's run has not started yet, so the runner goes to this one first;
- once this PR's run is going: queued runs that would compete for the same runner.

Never cancel this PR's runs, runs of a push to `main`, or other workflows that don't use the shared runner. Keep every
cancelled run id for the report. With the GitHub CLI:

```bash
gh run list --status queued --json databaseId,headBranch,event
gh run cancel <run-id>
```

**adapt:** a small script that does this in a loop and exits when the train's PR run is done is the most reliable
form; run it in the background.

## 5. Sleep, and wake by trigger

A run can take up to an hour, a train hours. Don't stay awake for that: end the turn and let something wake you. Set
two wake-ups, so one missing doesn't strand the train:

1. **The end of the background guard or of the PR's CI run:** the main signal.
2. **A fallback** scheduled message after the expected run time plus a margin. Its text stands alone after a context
   reset: "merge-train: waiting for #N (run <id>); after it: #A, #B; cancelled so far: <ids>".

On waking - whichever comes first - read the state from GitHub, not from memory, cancel the fallback if it hasn't
fired, and go on with section 3. Waking without a result (fallback fired, run still going) → set a new fallback,
sleep again.

## 6. Report

Make sure no PR still carries the train label (a dropped one, a stopped train). Close with a table: PR, result
(merged / dropped + reason), CI runs used. Then list the runs that were cancelled (PR, branch, owner) and the drafts
set back in 1.3, and offer to start the cancelled runs again **one at a time** - re-running them all at once just
recreates the jam.
