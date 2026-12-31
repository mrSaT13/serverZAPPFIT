/**
 * Typed access to the backend coach API (`/api/v1/coach/*`).
 *
 * The web client uses cookie/bearer auth through the shared {@link apiFetch};
 * every method here is a thin wrapper so components never build URLs.
 */

import { apiFetch } from '@/services/http'

import type {
  ActivityFinishResult,
  CoachInsight,
  CoachNutrition,
  CoachToday,
  FeedbackPayload,
  GuidedActivityState,
  GuidedFinishResult,
  GuidedSessionState,
  GuidedTiming,
  GuidedSetResult,
  QuickMealPayload,
  QuickMealResult,
  WorkoutTodayResponse,
} from '../types'

const BASE = '/coach'

// --- Daily guidance -------------------------------------------------------

export function fetchCoachToday(signal?: AbortSignal): Promise<CoachToday> {
  return apiFetch<CoachToday>(`${BASE}/today`, { signal })
}

export function fetchCoachInsights(signal?: AbortSignal): Promise<CoachInsight[]> {
  return apiFetch<CoachInsight[]>(`${BASE}/insights`, { signal })
}

export function fetchWorkoutToday(signal?: AbortSignal): Promise<WorkoutTodayResponse> {
  return apiFetch<WorkoutTodayResponse>(`${BASE}/workout/today`, { signal })
}

// --- Guided strength workout ---------------------------------------------

export function startGuidedSession(payload: {
  plan_id?: number | null
  schedule_id?: number | null
  day_label?: string | null
}): Promise<GuidedSessionState> {
  return apiFetch<GuidedSessionState>(`${BASE}/sessions/start`, {
    method: 'POST',
    body: JSON.stringify({ client: 'web', ...payload }),
  })
}

export function fetchActiveSession(signal?: AbortSignal): Promise<GuidedSessionState | null> {
  return apiFetch<GuidedSessionState | null>(`${BASE}/sessions/active`, { signal })
}

export function fetchSession(id: number, signal?: AbortSignal): Promise<GuidedSessionState> {
  return apiFetch<GuidedSessionState>(`${BASE}/sessions/${id}`, { signal })
}

export function fetchSessionTiming(id: number): Promise<GuidedTiming> {
  return apiFetch<GuidedTiming>(`${BASE}/sessions/${id}/timing`)
}

export function logGuidedSet(
  id: number,
  payload: {
    exercise_position?: number
    set_no?: number
    weight_kg?: number | null
    reps?: number | null
    rpe?: number | null
    completed?: boolean
  },
): Promise<GuidedSetResult> {
  return apiFetch<GuidedSetResult>(`${BASE}/sessions/${id}/sets`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function controlGuidedSession(
  id: number,
  action: 'next' | 'previous' | 'repeat' | 'pause' | 'resume',
): Promise<GuidedSessionState> {
  return apiFetch<GuidedSessionState>(`${BASE}/sessions/${id}/control`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
}

export function finishGuidedSession(
  id: number,
  payload: { comment?: string; calories?: number; rpe?: number } = {},
): Promise<GuidedFinishResult> {
  return apiFetch<GuidedFinishResult>(`${BASE}/sessions/${id}/finish`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function abandonGuidedSession(id: number): Promise<{ ok: boolean; status: string }> {
  return apiFetch(`${BASE}/sessions/${id}/abandon`, { method: 'POST' })
}

// --- Guided indoor activity ----------------------------------------------

export function startActivity(payload: {
  activity_type: string
  target_duration_sec?: number | null
  intervals?: Array<Record<string, unknown>> | null
}): Promise<GuidedActivityState> {
  return apiFetch<GuidedActivityState>(`${BASE}/activities/start`, {
    method: 'POST',
    body: JSON.stringify({ client: 'web', ...payload }),
  })
}

export function fetchActiveActivity(signal?: AbortSignal): Promise<GuidedActivityState | null> {
  return apiFetch<GuidedActivityState | null>(`${BASE}/activities/active`, { signal })
}

export function reportActivityMetrics(
  id: number,
  payload: {
    distance_m?: number | null
    calories?: number | null
    avg_hr?: number | null
    cadence?: number | null
    lap?: boolean
  },
): Promise<GuidedActivityState> {
  return apiFetch<GuidedActivityState>(`${BASE}/activities/${id}/metrics`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function controlActivity(
  id: number,
  action: 'pause' | 'resume' | 'next_interval' | 'previous_interval' | 'repeat_interval',
): Promise<GuidedActivityState> {
  return apiFetch<GuidedActivityState>(`${BASE}/activities/${id}/control`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
}

export function finishActivity(
  id: number,
  payload: {
    distance_m?: number | null
    calories?: number | null
    avg_hr?: number | null
    rpe?: number | null
  } = {},
): Promise<ActivityFinishResult> {
  return apiFetch<ActivityFinishResult>(`${BASE}/activities/${id}/finish`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function abandonActivity(id: number): Promise<{ ok: boolean; status: string }> {
  return apiFetch(`${BASE}/activities/${id}/abandon`, { method: 'POST' })
}

// --- Nutrition ------------------------------------------------------------

export function fetchNutritionToday(signal?: AbortSignal): Promise<CoachNutrition> {
  return apiFetch<CoachNutrition>(`${BASE}/nutrition/today`, { signal })
}

export function quickLogMeal(payload: QuickMealPayload): Promise<QuickMealResult> {
  return apiFetch<QuickMealResult>(`${BASE}/nutrition/quick-log`, {
    method: 'POST',
    body: JSON.stringify({ client: 'web', ...payload }),
  })
}

// --- Feedback -------------------------------------------------------------

export function postCoachFeedback(payload: FeedbackPayload): Promise<{ received: number }> {
  return apiFetch(`${BASE}/feedback`, {
    method: 'POST',
    body: JSON.stringify({ client: 'web', ...payload }),
  })
}
