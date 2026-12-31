<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useQueryClient } from '@tanstack/vue-query'
import {
  Check,
  ChevronRight,
  Dumbbell,
  Moon,
  Pause,
  Play,
  RotateCcw,
  SkipBack,
  SkipForward,
  Sparkles,
  Timer,
  X,
} from '@lucide/vue'

import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import {
  abandonGuidedSession,
  controlGuidedSession,
  fetchActiveSession,
  fetchWorkoutToday,
  finishGuidedSession,
  logGuidedSet,
  startGuidedSession,
} from '../services/coach'
import { coachKeys } from '../composables/useCoach'
import type { GuidedFinishResult, GuidedSessionState, WorkoutTodayResponse } from '../types'
import { formatTimer } from '../ui'

const { t } = useI18n()
const queryClient = useQueryClient()

const loading = ref(true)
const busy = ref(false)
const workoutToday = ref<WorkoutTodayResponse | null>(null)
const session = ref<GuidedSessionState | null>(null)
const result = ref<GuidedFinishResult | null>(null)
const coachLine = ref('')
const confirmFinish = ref(false)

const weight = ref('')
const reps = ref('')

// Local 1 s tick drives the smooth timers; the server remains the source of
// truth after every action (state is replaced by the response).
const tick = ref(0)
let timer: ReturnType<typeof setInterval> | null = null
const baseAt = ref(Date.now())
const restBaseSec = ref<number | null>(null)
const restBaseAt = ref(Date.now())

const currentExercise = computed(() => session.value?.current_exercise ?? null)
const totalExercises = computed(() => session.value?.exercises_count ?? 0)
const currentNumber = computed(() => (session.value?.current_index ?? 0) + 1)

const elapsedDisplay = computed(() => {
  void tick.value
  const state = session.value
  if (!state) return '00:00'
  if (state.status === 'paused') return formatTimer(state.elapsed_sec)
  const extra = Math.max(0, Math.floor((Date.now() - baseAt.value) / 1000))
  return formatTimer(state.elapsed_sec + extra)
})

const restLeft = computed<number | null>(() => {
  void tick.value
  if (restBaseSec.value === null) return null
  const elapsed = Math.max(0, Math.floor((Date.now() - restBaseAt.value) / 1000))
  return Math.max(0, restBaseSec.value - elapsed)
})

const restPercent = computed(() => {
  const total = session.value?.rest_s ?? 0
  const left = restLeft.value ?? 0
  if (!total) return 0
  return Math.max(0, Math.min(100, (left / total) * 100))
})

function startTicker(): void {
  if (timer) return
  timer = setInterval(() => {
    tick.value += 1
  }, 1000)
}

function stopTicker(): void {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

function prefillFromExercise(state: GuidedSessionState): void {
  const ex = state.current_exercise
  if (!ex) return
  const suggested = ex.suggested_weight_kg ?? ex.target_weight_kg
  weight.value = suggested ? String(Math.round(suggested * 10) / 10) : ''
  const match = String(ex.target_reps ?? '').match(/\d+/)
  reps.value = match ? match[0] : ''
}

function applyState(state: GuidedSessionState): void {
  session.value = state
  baseAt.value = Date.now()
  restBaseSec.value = state.rest_remaining_sec ?? null
  restBaseAt.value = Date.now()
  prefillFromExercise(state)
  startTicker()
}

async function load(): Promise<void> {
  loading.value = true
  try {
    const active = await fetchActiveSession()
    if (active && active.status !== 'finished' && active.status !== 'abandoned') {
      applyState(active)
      coachLine.value = active.speech ?? ''
    } else {
      workoutToday.value = await fetchWorkoutToday()
    }
  } finally {
    loading.value = false
  }
}

onMounted(load)
onBeforeUnmount(stopTicker)

async function start(): Promise<void> {
  const planId = workoutToday.value?.workout?.plan_id
  if (!planId || busy.value) return
  busy.value = true
  try {
    const state = await startGuidedSession({ plan_id: planId })
    applyState(state)
    coachLine.value = state.speech ?? ''
  } finally {
    busy.value = false
  }
}

async function logSet(): Promise<void> {
  if (!session.value || busy.value) return
  busy.value = true
  try {
    const res = await logGuidedSet(session.value.id, {
      weight_kg: weight.value === '' ? null : Number(weight.value),
      reps: reps.value === '' ? null : Number(reps.value),
    })
    applyState(res.state)
    coachLine.value = res.speech
  } finally {
    busy.value = false
  }
}

async function control(action: 'next' | 'previous' | 'pause' | 'resume'): Promise<void> {
  if (!session.value || busy.value) return
  busy.value = true
  try {
    const state = await controlGuidedSession(session.value.id, action)
    applyState(state)
    coachLine.value = state.speech ?? coachLine.value
  } finally {
    busy.value = false
  }
}

async function finish(): Promise<void> {
  if (!session.value || busy.value) return
  if (!confirmFinish.value) {
    confirmFinish.value = true
    return
  }
  busy.value = true
  try {
    const res = await finishGuidedSession(session.value.id, {})
    result.value = res
    coachLine.value = res.speech
    stopTicker()
    void queryClient.invalidateQueries({ queryKey: coachKeys.today() })
  } finally {
    busy.value = false
    confirmFinish.value = false
  }
}

async function abandon(): Promise<void> {
  if (!session.value || busy.value) return
  busy.value = true
  try {
    await abandonGuidedSession(session.value.id)
    session.value = null
    result.value = null
    coachLine.value = ''
    restBaseSec.value = null
    stopTicker()
    workoutToday.value = await fetchWorkoutToday()
  } finally {
    busy.value = false
  }
}

function resetAfterFinish(): void {
  result.value = null
  session.value = null
  coachLine.value = ''
  restBaseSec.value = null
  void load()
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <!-- Loading -->
    <Card v-if="loading" class="flex flex-col gap-3 p-5">
      <Skeleton class="h-6 w-1/2" />
      <Skeleton class="h-24 w-full" />
      <Skeleton class="h-10 w-full" />
    </Card>

    <!-- Finished summary -->
    <Card v-else-if="result" class="flex flex-col items-center gap-3 p-8 text-center">
      <span
        class="flex size-14 items-center justify-center rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
      >
        <Check class="size-7" aria-hidden="true" />
      </span>
      <h3 class="text-lg font-bold">{{ t('coach.workout.finish') }}</h3>
      <p class="max-w-md text-sm text-muted-foreground">{{ result.speech }}</p>
      <div class="flex flex-wrap justify-center gap-2 text-xs">
        <span class="rounded-badge bg-muted px-3 py-1.5 font-semibold tabular-nums">
          {{ result.sets_logged }} {{ t('coach.workout.setsDone') }}
        </span>
        <span class="rounded-badge bg-muted px-3 py-1.5 font-semibold tabular-nums">
          {{ result.duration_min }} {{ t('coach.workout.min') }}
        </span>
        <span class="rounded-badge bg-muted px-3 py-1.5 font-semibold tabular-nums">
          {{ Math.round(result.total_volume_kg) }} kg {{ t('coach.workout.volume') }}
        </span>
      </div>
      <Button class="mt-2 gap-1.5" @click="resetAfterFinish">
        <RotateCcw class="size-4" aria-hidden="true" />
        {{ t('coach.training.view') }}
      </Button>
    </Card>

    <!-- Active player -->
    <template v-else-if="session && currentExercise">
      <!-- Top status bar -->
      <Card class="flex flex-wrap items-center justify-between gap-3 p-4">
        <div class="flex items-center gap-3">
          <span
            class="flex size-10 items-center justify-center rounded-card bg-primary/10 text-primary"
          >
            <Dumbbell class="size-5" aria-hidden="true" />
          </span>
          <div>
            <p class="text-sm font-bold">
              {{ t('coach.workout.exercise') }} {{ currentNumber }} / {{ totalExercises }}
              <span v-if="session.day_label" class="ml-1 font-medium text-muted-foreground">
                · {{ session.day_label }}
              </span>
            </p>
            <p class="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Timer class="size-3.5" aria-hidden="true" />
              <span class="text-base font-bold tabular-nums text-card-foreground">{{
                elapsedDisplay
              }}</span>
              <span
                v-if="session.status === 'paused'"
                class="rounded-badge bg-amber-500/10 px-2 py-0.5 font-semibold text-amber-600 dark:text-amber-400"
              >
                {{ t('coach.workout.pause') }}
              </span>
            </p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <Button
            variant="outline"
            size="icon-sm"
            :disabled="busy"
            :aria-label="t('coach.workout.prev')"
            @click="control('previous')"
          >
            <SkipBack class="size-4" />
          </Button>
          <Button
            variant="outline"
            size="icon-sm"
            :disabled="busy"
            :aria-label="
              session.status === 'paused' ? t('coach.workout.resume') : t('coach.workout.pause')
            "
            @click="control(session.status === 'paused' ? 'resume' : 'pause')"
          >
            <component :is="session.status === 'paused' ? Play : Pause" class="size-4" />
          </Button>
          <Button
            variant="outline"
            size="icon-sm"
            :disabled="busy"
            :aria-label="t('coach.workout.next')"
            @click="control('next')"
          >
            <SkipForward class="size-4" />
          </Button>
          <Button
            :variant="confirmFinish ? 'destructive' : 'outline'"
            size="sm"
            class="gap-1"
            :disabled="busy"
            @click="finish"
          >
            <Check class="size-4" aria-hidden="true" />
            {{ confirmFinish ? t('coach.workout.finishConfirm') : t('coach.workout.finish') }}
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            class="text-muted-foreground"
            :aria-label="t('coach.workout.finish')"
            @click="abandon"
          >
            <X class="size-4" />
          </Button>
        </div>
      </Card>

      <!-- Exercise progress -->
      <div class="h-1.5 overflow-hidden rounded-full bg-muted dark:bg-white/10">
        <div
          class="h-full rounded-full bg-primary transition-all duration-500"
          :style="{ width: `${(currentNumber / Math.max(totalExercises, 1)) * 100}%` }"
        />
      </div>

      <!-- Rest countdown -->
      <Card
        v-if="restLeft !== null && restLeft > 0"
        class="flex items-center gap-3 border-sky-500/30 bg-sky-500/5 p-3"
      >
        <Timer class="size-5 shrink-0 text-sky-500" aria-hidden="true" />
        <div class="flex-1">
          <div class="mb-1 flex items-center justify-between text-xs">
            <span class="font-semibold text-sky-700 dark:text-sky-300">{{
              t('coach.workout.restLeft')
            }}</span>
            <span class="font-bold tabular-nums text-sky-700 dark:text-sky-300">{{
              formatTimer(restLeft)
            }}</span>
          </div>
          <div class="h-1.5 overflow-hidden rounded-full bg-sky-500/15">
            <div
              class="h-full rounded-full bg-sky-500 transition-all duration-1000"
              :style="{ width: `${restPercent}%` }"
            />
          </div>
        </div>
      </Card>

      <!-- Coach line -->
      <div
        v-if="coachLine"
        class="flex items-start gap-2.5 rounded-card border border-primary/20 bg-primary/5 p-3 text-sm"
      >
        <Sparkles class="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
        <p class="leading-snug text-card-foreground">{{ coachLine }}</p>
      </div>

      <!-- Exercise detail + logging -->
      <Card class="flex flex-col gap-4 p-4 sm:p-5">
        <div>
          <h3 class="text-lg font-bold leading-tight">{{ currentExercise.name }}</h3>
          <p class="mt-0.5 text-xs text-muted-foreground">
            <span v-if="currentExercise.muscle_group">{{ currentExercise.muscle_group }}</span>
            <template v-if="currentExercise.equipment.length">
              · {{ currentExercise.equipment.join(', ') }}
            </template>
          </p>
        </div>

        <div class="flex flex-wrap gap-1.5 text-[11px]">
          <span
            v-if="currentExercise.target_sets"
            class="rounded-badge bg-muted px-2.5 py-1 font-semibold"
          >
            {{ currentExercise.target_sets }} {{ t('coach.workout.sets') }}
          </span>
          <span
            v-if="currentExercise.target_reps"
            class="rounded-badge bg-muted px-2.5 py-1 font-semibold"
          >
            {{ currentExercise.target_reps }} {{ t('coach.workout.reps') }}
          </span>
          <span
            v-if="currentExercise.rest_s"
            class="rounded-badge bg-muted px-2.5 py-1 font-semibold"
          >
            {{ t('coach.workout.rest') }} {{ currentExercise.rest_s }}s
          </span>
          <span
            v-if="currentExercise.suggested_weight_kg"
            class="rounded-badge bg-primary/10 px-2.5 py-1 font-semibold text-primary"
          >
            {{ t('coach.workout.suggested') }} {{ currentExercise.suggested_weight_kg }} kg
          </span>
          <span
            v-if="currentExercise.last_performance?.weight_kg"
            class="rounded-badge bg-muted px-2.5 py-1"
          >
            {{ t('coach.workout.last') }}: {{ currentExercise.last_performance.weight_kg }} kg ×
            {{ currentExercise.last_performance.reps }}
          </span>
        </div>

        <ul v-if="currentExercise.instructions.length" class="space-y-1.5">
          <li
            v-for="(line, i) in currentExercise.instructions"
            :key="i"
            class="flex items-start gap-2 text-sm text-muted-foreground"
          >
            <Check class="mt-0.5 size-4 shrink-0 text-emerald-500" aria-hidden="true" />
            <span>{{ line }}</span>
          </li>
        </ul>
        <p v-else class="text-sm text-muted-foreground">
          {{ t('coach.workout.instructionsEmpty') }}
        </p>

        <!-- Set entry -->
        <div
          class="mt-1 flex flex-wrap items-end gap-3 rounded-card bg-muted/50 p-3 dark:bg-white/5"
        >
          <div class="flex flex-col gap-1">
            <label class="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              {{ t('coach.workout.set') }} {{ session.current_set_no }}
            </label>
            <span class="flex h-9 items-center px-1 text-sm font-bold tabular-nums"
              >#{{ session.current_set_no }}</span
            >
          </div>
          <label class="flex flex-col gap-1">
            <span class="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{{
              t('coach.workout.weightKg')
            }}</span>
            <input
              v-model="weight"
              type="number"
              inputmode="decimal"
              min="0"
              step="0.5"
              class="h-9 w-24 rounded-input border border-border bg-card px-3 text-sm tabular-nums outline-none focus:border-primary focus:ring-2 focus:ring-ring/40"
            />
          </label>
          <label class="flex flex-col gap-1">
            <span class="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{{
              t('coach.workout.repsValue')
            }}</span>
            <input
              v-model="reps"
              type="number"
              inputmode="numeric"
              min="0"
              class="h-9 w-20 rounded-input border border-border bg-card px-3 text-sm tabular-nums outline-none focus:border-primary focus:ring-2 focus:ring-ring/40"
            />
          </label>
          <Button class="h-9 gap-1.5" :disabled="busy" @click="logSet">
            <Check class="size-4" aria-hidden="true" />
            {{ t('coach.workout.logSet') }}
          </Button>
          <span class="ml-auto text-xs text-muted-foreground">
            {{ session.sets_logged }} {{ t('coach.workout.setsDone') }}
          </span>
        </div>
      </Card>
    </template>

    <!-- Plan preview / empty -->
    <Card v-else class="flex flex-col gap-4 p-5">
      <template v-if="workoutToday?.workout">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h3 class="text-lg font-bold">{{ workoutToday.workout.name }}</h3>
            <p class="text-xs text-muted-foreground">
              {{ workoutToday.workout.exercises.length }} {{ t('coach.training.exercises') }}
              <span v-if="workoutToday.workout.estimated_minutes">
                · ~{{ workoutToday.workout.estimated_minutes }} {{ t('coach.training.minutes') }}
              </span>
              · {{ workoutToday.workout.total_sets }} {{ t('coach.training.sets') }}
            </p>
          </div>
          <Button class="gap-1.5" :disabled="busy" @click="start">
            <Play class="size-4" aria-hidden="true" />
            {{ t('coach.training.start') }}
          </Button>
        </div>
        <ol class="flex flex-col divide-y divide-border">
          <li
            v-for="ex in workoutToday.workout.exercises"
            :key="ex.position"
            class="flex items-center gap-3 py-2.5"
          >
            <span
              class="flex size-7 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-bold tabular-nums"
            >
              {{ ex.position + 1 }}
            </span>
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-semibold">{{ ex.name }}</p>
              <p class="text-xs text-muted-foreground">
                <template v-if="ex.target_sets">{{ ex.target_sets }} × </template
                >{{ ex.target_reps }}
                <template v-if="ex.suggested_weight_kg">
                  · {{ ex.suggested_weight_kg }} kg</template
                >
              </p>
            </div>
            <ChevronRight class="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
          </li>
        </ol>
      </template>
      <div v-else class="flex flex-col items-center gap-3 py-10 text-center">
        <span
          class="flex size-14 items-center justify-center rounded-full bg-muted text-muted-foreground"
        >
          <Moon class="size-7" aria-hidden="true" />
        </span>
        <p class="text-sm font-semibold">{{ t('coach.training.noPlan') }}</p>
        <p class="max-w-sm text-xs text-muted-foreground">{{ t('coach.training.noPlanHint') }}</p>
      </div>
    </Card>
  </div>
</template>
