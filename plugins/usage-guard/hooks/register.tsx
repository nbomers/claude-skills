import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, SessionContextUsage, SessionRateLimit } from 'claude-code'

import type { Meter, StepCost, Window } from '../types'

// The account's rate-limit windows, as the status line has them: a band above the prompt for the person, a tool the
// agent reads them with, and stages that steer a long job through the limit instead of letting it be cut off at 100 %
// with nothing saved and nobody to resume it (overnight runs):
//   careful (80 %): no new big work, running jobs first, save at natural points
//   pause   (90 %): nothing new; wait for running background jobs, then save, schedule a wake-up, stop
//   stop  (measured): save now and stop – while the steps saving takes still fit under 100 % at what a step costs
//                     in this session (a long Opus session pays far more per step than a short Sonnet one)
// Running background processes cost no usage while they run; only the agent's own requests do. So a job that is
// nearly done is waited for, not killed. The figures arrive with every response (session.measure): reading them is free.
// And: every step sends the whole context, so a context compacted earlier makes each step cheaper (compact_at_k).
const meter = atom({ plugin: 'usage-guard', key: 'meter' } as const, null)
const warned = atom({ plugin: 'usage-guard', key: 'warned' } as const, {})
const step = atom({ plugin: 'usage-guard', key: 'step' } as const, null)

const NAMES: Record<string, string> = { five_hour: '5h', seven_day: 'Woche', spend_limit: 'Ausgabelimit' }
const TOOL = 'usage'
const WARN_AT = [90, 80]
const GUESS = 0.5                                        // % a step costs before anything was measured
type Stage = 'careful' | 'pause' | 'stop'
const RANK: Record<Stage, number> = { careful: 1, pause: 2, stop: 3 }
const REMIND: Record<Stage, number> = { careful: 25, pause: 8, stop: 1 }   // tool calls between two reminders

const name = (w: Window) => NAMES[w.kind] ?? w.kind
const resets = (w: Window) => {
  if (!w.resetsAt) return ''
  const d = new Date(w.resetsAt)
  return Number.isNaN(d.getTime()) ? '' : ` (zurück ${d.toLocaleString('de-DE', { weekday: 'short', hour: '2-digit', minute: '2-digit' })})`
}
const line = (m: Meter) =>
  m.windows.length
    ? m.windows.map((w) => `${name(w)} ${w.percentUsed} %${resets(w)}`).join(' · ')
    : 'keine Limit-Fenster gemeldet (kein Abo, oder noch keine Antwort in dieser Sitzung)'
const meterOf = (rateLimits: SessionRateLimit[], usd: number | undefined, c: SessionContextUsage): Meter => ({
  windows: rateLimits.map((r) => ({ kind: r.kind, percentUsed: r.percentUsed, resetsAt: r.resetsAt })),
  usd,
  contextPercent: c.percent ?? undefined,
  contextTokens: c.tokens ?? undefined,
})
const num = (v: unknown, d: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, Number.isFinite(Number(v)) && v !== undefined && v !== null ? Number(v) : d))
const busiest = (m: Meter) => m.windows.reduce((x, w) => Math.max(x, w.percentUsed), 0)

async function measure($: EngineInterface): Promise<Meter> {
  const u = await $.session.usage()
  const m = meterOf(u.rateLimits, u.cost?.usd, u.context)
  await update($, meter, () => m)
  return m
}

/** One more model request: every tool result goes back to the model, and so does every prompt. */
async function stepped($: EngineInterface): Promise<void> {
  await update($, step, (s) => (s ? { ...s, stepsSince: s.stepsSince + 1 } : s))
}

type Limits = { careful: number; pause: number; latest: number; saveSteps: number }
type Due = { stage: Stage; over: Window[]; until: string | null; stopAt: number }

/** Where the stop lies now: room for `saveSteps` steps at the measured cost of a step, never later than `latest`. */
const stopOf = (at: Limits, s: StepCost | null) => {
  const perStep = s && s.samples > 0 ? s.perStep : GUESS
  return Math.round(Math.min(at.latest, Math.max(at.careful, 100 - Math.max(1, at.saveSteps * perStep))) * 10) / 10
}

/** The highest stage any window has reached, the windows that reached it and the latest of their resets (+2 min). */
function stageOf(m: Meter | null, at: Limits, s: StepCost | null): Due | null {
  if (!m) return null
  const stopAt = stopOf(at, s)
  const of = (w: Window): Stage | null =>
    at.latest < 100 && w.percentUsed >= stopAt ? 'stop' : at.pause < 100 && w.percentUsed >= at.pause ? 'pause' : at.careful < 100 && w.percentUsed >= at.careful ? 'careful' : null
  let stage: Stage | null = null
  for (const w of m.windows) { const st = of(w); if (st && (!stage || RANK[st] > RANK[stage])) stage = st }
  if (!stage) return null
  const over = m.windows.filter((w) => of(w) === stage)
  const times = over.map((w) => (w.resetsAt ? Date.parse(w.resetsAt) : NaN)).filter((t) => !Number.isNaN(t))
  return { stage, over, stopAt, until: times.length ? new Date(Math.max(...times) + 120_000).toISOString() : null }
}

const WAKE = (until: string | null) =>
  `schedule your own wake-up for ${until ?? 'the reset (read it with the usage tool)'}: in a cloud session \`mcp__claude-code-remote__send_later\` with \`at\`; locally a one-shot \`CronCreate\` (recurring: false) or, in /loop, \`ScheduleWakeup\`. Its message names the task, the next concrete step, and every background job still running with the file its output goes to.`

function text(d: Due, at: Limits, s: StepCost | null, first: boolean): string {
  const which = d.over.map((w) => `${name(w)} ${w.percentUsed} %`).join(', ')
  if (!first) {
    return {
      careful: `usage-guard: careful mode still on (${which}): no new big work, running jobs first.`,
      pause: `usage-guard: pause still due (${which}): start nothing new; once the running jobs are done, save, schedule the wake-up and end the turn.`,
      stop: `usage-guard: STOP (${which}, stop at ${d.stopAt} %): save and schedule the wake-up now, then end the turn.`,
    }[d.stage]
  }
  const cost = s && s.samples > 0 ? `a step costs about ${s.perStep.toFixed(2)} % here` : 'step cost not measured yet'
  const head = `usage-guard: limit at ${which} (careful ${at.careful} %, pause ${at.pause} %, stop ${d.stopAt} %: ${cost}).`
  if (d.stage === 'careful') {
    return [head, 'Careful mode:',
      '- Start no new big work: no new subagents or workflows, no fan-outs, no long screenshot series, no optional extra checks.',
      '- Running background jobs go first: they cost no usage while they run. Let them finish; never stop a job that is nearly done to save usage.',
      '- Save at natural points (commit and push, or note where things stand), so a later pause loses nothing.',
      '- Keep steps few and lean: every step sends the whole context. Check the usage tool before each costly step.'].join('\n')
  }
  if (d.stage === 'pause') {
    return [head, 'Pause: start nothing new.',
      '- A background job still running: do not stop it. Wait for its completion notice; waiting costs no usage. If it will clearly not finish before the stop line, leave it running and note it in the wake-up message.',
      '- Finish only the step in hand (no file half edited), then save: commit and push, or write down where it stands.',
      `- Then ${WAKE(d.until)}`,
      '- Tell the person in one line that you paused for the limit and when you continue, and end the turn.',
      '- On waking: call the usage tool first, read the logs of jobs that ran on, and continue only if the window has reset.',
      'If no scheduling tool is available, say so and stop; the person resumes you.'].join('\n')
  }
  return [head, 'STOP now, while saving still fits under the limit:',
    '- Do not wait for anything any more and start nothing. Background jobs run on by themselves; leave them.',
    '- Save at once: commit and push what is there (a WIP commit is fine), or write down where it stands.',
    `- ${WAKE(d.until)}`,
    '- One line to the person, then end the turn. On waking: usage tool first, then the jobs\' logs; if a log ends abruptly (the container may have been reclaimed), run that job again.'].join('\n')
}

export const register: Register = (on, options) => {
  const careful = num(options?.careful_at, 80, 50, 100)
  const pause = Math.max(careful, num(options?.pause_at, 90, 50, 100))
  const at: Limits = { careful, pause, latest: Math.max(pause, num(options?.stop_latest, 99, 50, 100)), saveSteps: num(options?.save_steps, 6, 3, 20) }
  const compactAt = num(options?.compact_at_k, 400, 0, 2000) * 1000
  let told: Stage | null = null, toldAt = 0, calls = 0

  on('session.start', async ($, e, next) => {
    await $.tool.register({
      name: TOOL,
      description:
        `Reads the account's usage limits right now: each rate-limit window (5-hour, weekly) with percent used and when it resets, the session's estimated cost, the context fill, what one step costs here and which stage applies (careful from ${at.careful} %, pause from ${at.pause} %, a measured stop). Cheap to call. Call it before costly work (long test runs, several subagents, many screenshots), now and then during a long job, after waking from a limit pause, and when the person asks how much of their limit is left.`,
      inputSchema: { type: 'object', properties: {} },
      isDeferred: false,
    })
    await measure($)
    return next(e)
  })

  on('prompt.submit', async ($, e, next) => { await stepped($); return next(e) }).catch(($, e, next) => next(e))   // counting must never hold a prompt up

  on('tool.run', { tool: 'mcp__usage-guard__usage' }, async ($) => {
    const m = await measure($)
    const s = await read($, step)
    const parts = [`Limits: ${line(m)}`]
    if (m.usd !== undefined) parts.push(`Session cost (estimate, not a bill): $${m.usd.toFixed(2)}`)
    if (m.contextTokens !== undefined) parts.push(`Context: ${Math.round(m.contextTokens / 1000)}k tokens${m.contextPercent !== undefined ? ` (${Math.round(m.contextPercent)} % of the window)` : ''}`)
    parts.push(s && s.samples > 0 ? `One step costs about ${s.perStep.toFixed(2)} % of the busiest window (from ${s.samples} readings).` : 'Step cost: not measured yet.')
    const d = stageOf(m, at, s)
    parts.push(d ? text(d, at, s, true) : `Below careful mode (${at.careful} %): go on as usual. Stop would be at ${stopOf(at, s)} %.`)
    return { result: parts.join('\n') }
  }).catch(() => ({ deny: 'usage-guard: the usage figures could not be read right now.' }))

  // every other tool's result carries the stage once one is due: in full when it is new or higher, then a short
  // reminder now and then (every call at the stop line)
  on('tool.run', async ($, e, next) => {
    const r = await next(e)
    await stepped($)
    if (r.deny !== undefined || e.tool === 'mcp__usage-guard__usage') return r
    const s = await read($, step)
    const d = stageOf(await read($, meter), at, s)
    if (!d) { told = null; return r }
    calls += 1
    const fresh = !told || RANK[d.stage] > RANK[told]
    if (!fresh && calls - toldAt < REMIND[d.stage]) return r
    told = d.stage; toldAt = calls
    return { ...r, context: [...(r.context ?? []), text(d, at, s, fresh)] }
  }).catch(($, e, next) => next(e))

  // a window moved a whole point: learn what a step costs, redraw the band, warn once per window at 80 % and at 90 %
  on('session.measure', async ($, e, next) => {
    if (e.changed.includes('rateLimits') || e.changed.includes('cost') || e.changed.includes('context')) {
      const m = meterOf(e.rateLimits, e.cost?.usd, e.context)
      await update($, meter, () => m)
      const pct = busiest(m)
      await update($, step, (s) => {
        if (!s || pct < s.lastPct) return { perStep: GUESS, samples: 0, lastPct: pct, stepsSince: 0 }   // first reading, or a new window
        if (pct === s.lastPct || s.stepsSince === 0) return s
        // the share grew by (pct - lastPct) over stepsSince requests: smoothed, the newest counting a third
        const now = (pct - s.lastPct) / s.stepsSince
        return { perStep: s.samples ? s.perStep * (2 / 3) + now / 3 : now, samples: s.samples + 1, lastPct: pct, stepsSince: 0 }
      })
      const done = await read($, warned)
      for (const w of m.windows) {
        const st = WARN_AT.find((p) => w.percentUsed >= p)
        if (st && (done[w.kind] ?? 0) < st) {
          $.ui.toast(`Limit ${name(w)}: ${w.percentUsed} % verbraucht${resets(w)}`)
          await update($, warned, (x) => ({ ...x, [w.kind]: st }))
        }
        if (!st && done[w.kind]) await update($, warned, (x) => ({ ...x, [w.kind]: 0 }))   // a new window warns again
      }
    }
    return next(e)
  })

  // a big context makes every step dear: compact after a turn past compact_at_k, keeping the task's state. Compacting
  // runs between turns only (it rejects while one runs, and turn.complete still counts as inside it), so it is asked a
  // moment later; a turn that started meanwhile wins, and the next turn's end tries again.
  on('turn.complete', async ($, e, next) => {
    const r = await next(e)
    if (!compactAt) return r
    const m = await read($, meter)
    if (m?.contextTokens !== undefined && m.contextTokens > compactAt) {
      const k = Math.round(m.contextTokens / 1000)
      $.clock.after(1500, () => {
        $.session.compact({ instructions: 'Keep the task, every decision the person made, branches, issue and PR numbers, commits not yet pushed, background jobs still running with their log files, and the next concrete step. Drop tool output that is already acted on.' })
          .then((c) => { if (!('skip' in c && c.skip)) $.ui.toast(`Kontext war ${k}k Tokens: verdichtet`) })
          .catch(() => {})                                // a turn started first: the next turn's end tries again
      })
    }
    return r
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const m = await read($, meter)
    if (e.props.hasSurvey || !m || !m.windows.length) return next(e)
    const { Box, Text } = $.ui.resolve(e)
    const d = stageOf(m, at, await read($, step))
    const label = d ? { careful: ' · vorsichtig', pause: ' · Pause fällig', stop: ' · Stopp' }[d.stage] : ''
    return (
      <Box>
        <Text dimColor={!d} color={d ? 'yellow' : undefined}>
          Limit: {line(m)}{label}
        </Text>
      </Box>
    )
  })
}
