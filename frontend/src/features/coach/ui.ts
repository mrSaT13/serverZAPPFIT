/** Shared presentational helpers for coach components (no JSX). */

export function clampPercent(value: number | null | undefined): number {
  if (!value || !Number.isFinite(value)) return 0
  return Math.max(0, Math.min(100, Math.round(value)))
}

/** Progress bar width as a percentage of consumed vs target. */
export function ratioPercent(consumed: number, target: number): number {
  if (!target || target <= 0) return 0
  return clampPercent((consumed / target) * 100)
}

export function levelTextClass(level?: string | null): string {
  switch (level) {
    case 'high':
      return 'text-emerald-600 dark:text-emerald-400'
    case 'good':
      return 'text-primary'
    case 'moderate':
      return 'text-amber-600 dark:text-amber-400'
    case 'low':
      return 'text-rose-600 dark:text-rose-400'
    default:
      return 'text-muted-foreground'
  }
}

export function levelStrokeClass(level?: string | null): string {
  switch (level) {
    case 'high':
      return 'stroke-emerald-500'
    case 'good':
      return 'stroke-primary'
    case 'moderate':
      return 'stroke-amber-500'
    case 'low':
      return 'stroke-rose-500'
    default:
      return 'stroke-muted-foreground'
  }
}

export function factorDotClass(status?: string | null): string {
  switch (status) {
    case 'good':
      return 'bg-emerald-500'
    case 'ok':
      return 'bg-primary'
    case 'warn':
      return 'bg-amber-500'
    case 'bad':
      return 'bg-rose-500'
    default:
      return 'bg-muted-foreground'
  }
}

export function severityBadgeClass(severity?: string | null): string {
  switch (severity) {
    case 'critical':
      return 'bg-rose-500/10 text-rose-700 dark:text-rose-300'
    case 'warning':
      return 'bg-amber-500/10 text-amber-700 dark:text-amber-300'
    case 'success':
      return 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
    default:
      return 'bg-primary/10 text-primary'
  }
}

/** mm:ss, or h:mm:ss past one hour. */
export function formatTimer(totalSeconds: number | null | undefined): string {
  const total = Math.max(0, Math.floor(totalSeconds ?? 0))
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  const mm = h > 0 ? String(m).padStart(2, '0') : String(m)
  const ss = String(s).padStart(2, '0')
  return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`
}

/** Compact human duration for summaries, e.g. "75 min" / "1 h 15". */
export function formatDurationMinutes(minutes: number | null | undefined): string {
  const value = Math.max(0, Math.round(minutes ?? 0))
  if (value < 60) return `${value} min`
  const h = Math.floor(value / 60)
  const m = value % 60
  return m ? `${h} h ${m} min` : `${h} h`
}
