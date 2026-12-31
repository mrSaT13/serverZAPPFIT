/**
 * TanStack Query bindings for the coach feature.
 *
 * Query keys are feature-local (the global `queryKeys` registry is generated
 * around older domains); invalidation still goes through the shared
 * `useQueryClient`, so every coach surface stays in sync after mutations.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import type { MaybeRefOrGetter } from 'vue'
import { toValue } from 'vue'

import {
  fetchActiveSession,
  fetchCoachToday,
  fetchNutritionToday,
  postCoachFeedback,
  quickLogMeal,
} from '../services/coach'
import type { FeedbackPayload, QuickMealPayload } from '../types'

export const coachKeys = {
  all: ['coach'] as const,
  today: () => ['coach', 'today'] as const,
  nutrition: () => ['coach', 'nutrition', 'today'] as const,
  activeSession: () => ['coach', 'sessions', 'active'] as const,
  activeActivity: () => ['coach', 'activities', 'active'] as const,
}

/** Daily bundle (readiness + training + nutrition + insights). */
export function useCoachToday(enabled: MaybeRefOrGetter<boolean> = true) {
  return useQuery({
    queryKey: coachKeys.today(),
    queryFn: ({ signal }) => fetchCoachToday(signal),
    enabled: () => toValue(enabled),
    // A missing scope / older backend must not spam retries on the home page.
    retry: false,
    staleTime: 60_000,
  })
}

/** Nutrition card on its own tab. */
export function useCoachNutrition(enabled: MaybeRefOrGetter<boolean> = true) {
  return useQuery({
    queryKey: coachKeys.nutrition(),
    queryFn: ({ signal }) => fetchNutritionToday(signal),
    enabled: () => toValue(enabled),
    retry: false,
    staleTime: 30_000,
  })
}

/** Resume an in-flight guided strength session when opening the coach. */
export function useActiveGuidedSession(enabled: MaybeRefOrGetter<boolean> = true) {
  return useQuery({
    queryKey: coachKeys.activeSession(),
    queryFn: ({ signal }) => fetchActiveSession(signal),
    enabled: () => toValue(enabled),
    retry: false,
    staleTime: 5_000,
  })
}

/** Persist an explicit/implicit recommendation outcome. */
export function useCoachFeedback() {
  return useMutation({
    mutationFn: (payload: FeedbackPayload) => postCoachFeedback(payload),
  })
}

/** Quick/voice meal logging; refreshes every nutrition surface. */
export function useQuickMeal() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: QuickMealPayload) => quickLogMeal(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: coachKeys.nutrition() })
      void queryClient.invalidateQueries({ queryKey: coachKeys.today() })
    },
  })
}
