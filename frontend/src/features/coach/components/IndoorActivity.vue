<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useQueryClient } from '@tanstack/vue-query'
import {
  Activity as ActivityIcon,
  Bike,
  Check,
  Footprints,
  Pause,
  Play,
  RotateCcw,
  Timer,
  TrendingUp,
  X,
  Zap,
  type LucideIcon,
} from '@lucide/vue'

import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import {
  abandonActivity,
  controlActivity,
  fetchActiveActivity,
  finishActivity,
  reportActivityMetrics,
  startActivity,
} from '../services/coach'
import { coachKeys } from '../composables/useCoach'
import type { ActivityFinishResult, GuidedActivityState, IndoorActivityType } from '../types'
import { formatTimer } from '../ui'

const { t } = useI18n()
const queryClient = useQueryClient()

const TYPES: ReadonlyArray<{ value: IndoorActivityType; icon: LucideIcon }> = [
  { value: 'indoor_cycling', icon: Bike },
  { value: 'treadmill_running', icon: Footprints },
  { value: 'indoor_walking', icon: Footprints },
  { value: 'rowing', icon: ActivityIcon },
  { value: 'elliptical', icon: Zap },
  { value: 'stair_stepper', icon: TrendingUp },
  { value: 'jump_rope', icon: RotateCcw },
  { value: 'other_indoor', icon: ActivityIcon },
]

const activityType = ref<IndoorActivityType>('indoor_cycling')
const targetMinutes = ref<number | ''>('')
const state = ref<GuidedActivityState | null>(null)
const result = ref<ActivityFinishResult | null>(null)
const busy = ref(false)
const distance = ref<number | ''>('')
const calories = ref<number | ''>('')
const rpe = ref<number | ''>('')
const confirmFinish = ref(false)

const tick = ref(0)
let timer: ReturnType<typeof setInterval> | null = null
const baseAt = ref(Date.now())

const elapsedDisplay = computed(() => {
  void tick.value
  const s = state.value
  if (!s) return '00:00'
  if (s.status === 'paused') return formatTimer(s.elapsed_sec)
  return formatTimer(s.elapsed_sec + Math.max(0, Math.floor((Date.now() - baseAt.value) / 1000)))
})

const activeTypeIcon = computed<LucideIcon>(
  () => TYPES.find((x) => x.value === state.value?.activity_type)?.icon ?? ActivityIcon,
)

function startTicker(): void {
  if (timer) return
  timer = setInterval(() => (tick.value += 1), 1000)
}
function stopTicker(): void {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

function applyState(next: GuidedActivityState): void {
  state.value = next
  baseAt.value = Date.now()
  startTicker()
}

onMounted(async () => {
  try {
    const active = await fetchActiveActivity()
    if (active && active.status !== 'finished' && active.status !== 'abandoned') {
      applyState(active)
    }
  } catch {
    /* the start form stays available */
  }
})
onBeforeUnmount(stopTicker)

async function start(): Promise<void> {
  if (busy.value) return
  busy.value = true
  try {
    const target = targetMinutes.value === '' ? null : Number(targetMinutes.value) * 60
    applyState(
      await startActivity({ activity_type: activityType.value, target_duration_sec: target }),
    )
  } finally {
    busy.value = false
  }
}

async function pauseResume(): Promise<void> {
  if (!state.value || busy.value) return
  busy.value = true
  try {
    const action = state.value.status === 'paused' ? 'resume' : 'pause'
    applyState(await controlActivity(state.value.id, action))
  } finally {
    busy.value = false
  }
}

async function saveMetrics(): Promise<void> {
  if (!state.value || busy.value) return
  busy.value = true
  try {
    applyState(
      await reportActivityMetrics(state.value.id, {
        distance_m: distance.value === '' ? null : Number(distance.value),
        calories: calories.value === '' ? null : Number(calories.value),
      }),
    )
  } finally {
    busy.value = false
  }
}

async function finish(): Promise<void> {
  if (!state.value || busy.value) return
  if (!confirmFinish.value) {
    confirmFinish.value = true
    return
  }
  busy.value = true
  try {
    result.value = await finishActivity(state.value.id, {
      distance_m: distance.value === '' ? null : Number(distance.value),
      calories: calories.value === '' ? null : Number(calories.value),
      rpe: rpe.value === '' ? null : Number(rpe.value),
    })
    stopTicker()
    void queryClient.invalidateQueries({ queryKey: coachKeys.today() })
  } finally {
    busy.value = false
    confirmFinish.value = false
  }
}

async function abandon(): Promise<void> {
  if (!state.value || busy.value) return
  busy.value = true
  try {
    await abandonActivity(state.value.id)
    state.value = null
    stopTicker()
  } finally {
    busy.value = false
  }
}

function reset(): void {
  result.value = null
  state.value = null
  distance.value = ''
  calories.value = ''
  rpe.value = ''
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <!-- Result -->
    <Card v-if="result" class="flex flex-col items-center gap-3 p-8 text-center">
      <span
        class="flex size-14 items-center justify-center rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
      >
        <Check class="size-7" aria-hidden="true" />
      </span>
      <h3 class="text-lg font-bold">{{ t('coach.cardio.finish') }}</h3>
      <p class="max-w-md text-sm text-muted-foreground">{{ result.speech }}</p>
      <div class="flex flex-wrap justify-center gap-2 text-xs">
        <span class="rounded-badge bg-muted px-3 py-1.5 font-semibold tabular-nums">{{
          formatTimer(result.duration_sec)
        }}</span>
        <span
          v-if="result.distance_m"
          class="rounded-badge bg-muted px-3 py-1.5 font-semibold tabular-nums"
        >
          {{ Math.round(result.distance_m) }} m
        </span>
        <span
          v-if="result.calories"
          class="rounded-badge bg-muted px-3 py-1.5 font-semibold tabular-nums"
        >
          {{ result.calories }} kcal
        </span>
      </div>
      <Button class="mt-2 gap-1.5" @click="reset">
        <RotateCcw class="size-4" aria-hidden="true" />
        {{ t('coach.cardio.title') }}
      </Button>
    </Card>

    <!-- Active timer -->
    <Card v-else-if="state" class="flex flex-col gap-4 p-5">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex items-center gap-3">
          <span
            class="flex size-12 items-center justify-center rounded-card bg-primary/10 text-primary"
          >
            <component :is="activeTypeIcon" class="size-6" aria-hidden="true" />
          </span>
          <div>
            <p class="text-sm font-bold">{{ t(`coach.cardio.types.${state.activity_type}`) }}</p>
            <p class="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Timer class="size-3.5" aria-hidden="true" />
              <span class="text-2xl font-extrabold tabular-nums text-card-foreground">{{
                elapsedDisplay
              }}</span>
              <span
                v-if="state.status === 'paused'"
                class="rounded-badge bg-amber-500/10 px-2 py-0.5 font-semibold text-amber-600 dark:text-amber-400"
              >
                {{ t('coach.cardio.pause') }}
              </span>
            </p>
          </div>
        </div>
        <div class="flex items-center gap-2">
          <Button variant="outline" size="icon" :disabled="busy" @click="pauseResume">
            <component :is="state.status === 'paused' ? Play : Pause" class="size-4" />
          </Button>
          <Button
            :variant="confirmFinish ? 'destructive' : 'default'"
            size="sm"
            class="gap-1.5"
            :disabled="busy"
            @click="finish"
          >
            <Check class="size-4" aria-hidden="true" />
            {{ confirmFinish ? t('coach.workout.finishConfirm') : t('coach.cardio.finish') }}
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            class="text-muted-foreground"
            :disabled="busy"
            @click="abandon"
          >
            <X class="size-4" />
          </Button>
        </div>
      </div>

      <div
        v-if="state.target_duration_sec"
        class="h-1.5 overflow-hidden rounded-full bg-muted dark:bg-white/10"
      >
        <div
          class="h-full rounded-full bg-primary transition-all duration-1000"
          :style="{
            width: `${Math.min(100, (state.elapsed_sec / state.target_duration_sec) * 100)}%`,
          }"
        />
      </div>

      <!-- Optional metrics -->
      <div class="flex flex-wrap items-end gap-3 rounded-card bg-muted/50 p-3 dark:bg-white/5">
        <label class="flex flex-col gap-1">
          <span class="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{{
            t('coach.cardio.distance')
          }}</span>
          <input
            v-model.number="distance"
            type="number"
            min="0"
            class="h-9 w-28 rounded-input border border-border bg-card px-3 text-sm tabular-nums outline-none focus:border-primary"
          />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{{
            t('coach.cardio.calories')
          }}</span>
          <input
            v-model.number="calories"
            type="number"
            min="0"
            class="h-9 w-24 rounded-input border border-border bg-card px-3 text-sm tabular-nums outline-none focus:border-primary"
          />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{{
            t('coach.cardio.rpe')
          }}</span>
          <input
            v-model.number="rpe"
            type="number"
            min="1"
            max="10"
            class="h-9 w-20 rounded-input border border-border bg-card px-3 text-sm tabular-nums outline-none focus:border-primary"
          />
        </label>
        <Button variant="outline" class="h-9" :disabled="busy" @click="saveMetrics">
          {{ t('coach.nutrition.submit') }}
        </Button>
      </div>
    </Card>

    <!-- Start form -->
    <Card v-else class="flex flex-col gap-4 p-5">
      <div>
        <h3 class="text-base font-bold">{{ t('coach.cardio.title') }}</h3>
        <p class="text-xs text-muted-foreground">{{ t('coach.cardio.subtitle') }}</p>
      </div>

      <div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <button
          v-for="item in TYPES"
          :key="item.value"
          type="button"
          class="flex flex-col items-center gap-1.5 rounded-card border p-3 text-center transition-all hover:-translate-y-0.5 hover:border-primary/40"
          :class="
            activityType === item.value
              ? 'border-primary bg-primary/5 text-primary'
              : 'border-border bg-card text-muted-foreground'
          "
          @click="activityType = item.value"
        >
          <component :is="item.icon" class="size-5" aria-hidden="true" />
          <span class="text-[11px] font-semibold leading-tight">{{
            t(`coach.cardio.types.${item.value}`)
          }}</span>
        </button>
      </div>

      <div class="flex flex-wrap items-end gap-3">
        <label class="flex flex-col gap-1">
          <span class="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground"
            >{{ t('coach.cardio.elapsed') }} ({{ t('coach.training.minutes') }})</span
          >
          <input
            v-model.number="targetMinutes"
            type="number"
            min="1"
            placeholder="—"
            class="h-10 w-32 rounded-input border border-border bg-card px-3 text-sm tabular-nums outline-none focus:border-primary focus:ring-2 focus:ring-ring/40"
          />
        </label>
        <Button class="h-10 gap-2" :disabled="busy" @click="start">
          <Play class="size-4" aria-hidden="true" />
          {{ t('coach.cardio.start') }}
        </Button>
      </div>
    </Card>
  </div>
</template>
