export type Window = { kind: string; percentUsed: number; resetsAt?: string }
export type Meter = { windows: Window[]; usd?: number; contextPercent?: number; contextTokens?: number }
/** What one step (one model request) costs of the busiest window, in percent: measured, smoothed. */
export type StepCost = { perStep: number; samples: number; lastPct: number; stepsSince: number }

declare module 'claude-code' {
  interface PluginState {
    'usage-guard': { meter: Meter | null; warned: Record<string, number>; step: StepCost | null }
  }
}
