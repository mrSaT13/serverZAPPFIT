<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { Check, ChevronRight, Droplets, Dumbbell, Moon, Sparkles, X } from '@lucide/vue'

import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { useCoachFeedback, useCoachToday } from '../composables/useCoach'
import { factorDotClass, levelTextClass, ratioPercent, severityBadgeClass } from '../ui'
import ReadinessRing from './ReadinessRing.vue'

const { t } = useI18n()
const router = useRouter()

const todayQuery = useCoachToday()
const today = computed(() => todayQuery.data.value ?? null)
const isPending = computed(() => todayQuery.isPending.value)

const feedback = useCoachFeedback()
const feedbackSent = ref<null | 'done' | 'skipped'>(null)

const readiness = computed(() => today.value?.readiness ?? null)
const training = computed(() => today.value?.training ?? null)
const nutrition = computed(() => today.value?.nutrition ?? null)
const workout = computed(() => training.value?.workout ?? null)

const caloriesPct = computed(() =>
  ratioPercent(nutrition.value?.totals.calories ?? 0, nutrition.value?.targets.calories ?? 0),
)
const proteinPct = computed(() =>
  ratioPercent(nutrition.value?.totals.protein_g ?? 0, nutrition.value?.targets.protein_g ?? 0),
)
const waterPct = computed(() =>
  ratioPercent(nutrition.value?.totals.water_ml ?? 0, nutrition.value?.targets.water_ml ?? 0),
)

const topFactors = computed(() => (readiness.value?.factors ?? []).slice(0, 2))
const insights = computed(() => (today.value?.insights ?? []).slice(0, 2))

function openCoach(target?: 'workout' | 'nutrition'): void {
  if (target === 'nutrition') {
    void router.push({ name: 'health-nutrition' })
    return
  }
  // The guided player lives inside the existing Workouts section as its Coach tab.
  void router.push({ name: 'workouts', query: { coach: '1' } })
}

function sendFeedback(event: 'completed' | 'skipped'): void {
  if (!today.value?.recommendation_id || feedbackSent.value) return
  feedbackSent.value = event === 'completed' ? 'done' : 'skipped'
  feedback.mutate({
    recommendation_id: today.value.recommendation_id,
    event,
    kind: 'today',
  })
}
</script>

<template>
  <Card v-if="today" class="overflow-hidden p-4 sm:p-5">
    <!-- Header -->
    <div class="mb-4 flex items-center justify-between gap-3">
      <div class="flex min-w-0 items-center gap-3">
        <span
          class="flex size-10 shrink-0 items-center justify-center rounded-card bg-primary/10 text-primary"
        >
          <Sparkles class="size-5" aria-hidden="true" />
        </span>
        <div class="min-w-0">
          <h2 class="truncate text-base font-bold text-card-foreground">
            {{ t('coach.title') }} · {{ training?.title }}
          </h2>
          <p class="truncate text-xs text-muted-foreground">{{ today.speech_brief }}</p>
        </div>
      </div>
      <Button variant="outline" size="sm" class="shrink-0 gap-1" @click="openCoach()">
        {{ t('coach.open') }}
        <ChevronRight class="size-4" aria-hidden="true" />
      </Button>
    </div>

    <div class="grid grid-cols-1 gap-4 md:grid-cols-3">
      <!-- Readiness -->
      <div class="flex items-center gap-3 rounded-card bg-muted/50 p-3 dark:bg-white/5">
        <ReadinessRing :score="readiness?.score ?? 0" :level="readiness?.level" />
        <div class="min-w-0">
          <p class="text-sm font-semibold" :class="levelTextClass(readiness?.level)">
            {{ readiness?.label }}
          </p>
          <p class="mb-1.5 line-clamp-2 text-xs text-muted-foreground">{{ readiness?.hint }}</p>
          <div class="flex flex-wrap gap-1.5">
            <span
              v-for="factor in topFactors"
              :key="factor.code"
              class="inline-flex items-center gap-1 rounded-badge bg-card px-2 py-0.5 text-[11px] text-muted-foreground ring-1 ring-border"
            >
              <span class="size-1.5 rounded-full" :class="factorDotClass(factor.status)" />
              {{ factor.label }}
            </span>
          </div>
        </div>
      </div>

      <!-- Training -->
      <button
        type="button"
        class="group flex flex-col items-start gap-2 rounded-card border border-border bg-card p-3 text-left transition-all hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        @click="openCoach('workout')"
      >
        <div class="flex w-full items-center gap-2">
          <span
            class="flex size-8 items-center justify-center rounded-input bg-primary/10 text-primary"
          >
            <Dumbbell class="size-4" aria-hidden="true" />
          </span>
          <span class="truncate text-sm font-semibold text-card-foreground">
            {{ workout ? workout.name : training?.title }}
          </span>
        </div>

        <template v-if="workout">
          <p class="line-clamp-2 text-xs text-muted-foreground">
            {{ training?.reasons?.[0] ?? workout.speech }}
          </p>
          <div
            class="mt-auto flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted-foreground"
          >
            <span>{{ workout.exercises.length }} {{ t('coach.training.exercises') }}</span>
            <span v-if="workout.estimated_minutes">
              ~{{ workout.estimated_minutes }} {{ t('coach.training.minutes') }}
            </span>
            <span>{{ workout.total_sets }} {{ t('coach.training.sets') }}</span>
          </div>
          <span
            class="inline-flex items-center gap-1 rounded-input bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground transition-colors group-hover:bg-primary/90"
          >
            {{ t('coach.training.start') }}
            <ChevronRight class="size-3.5" aria-hidden="true" />
          </span>
        </template>

        <template v-else>
          <p class="flex items-center gap-1.5 text-xs text-muted-foreground">
            <Moon class="size-3.5" aria-hidden="true" />
            {{ training?.reasons?.[0] ?? t('coach.training.rest') }}
          </p>
          <span class="mt-auto inline-flex items-center gap-1 text-xs font-semibold text-primary">
            {{ t('coach.training.view') }}
            <ChevronRight class="size-3.5" aria-hidden="true" />
          </span>
        </template>
      </button>

      <!-- Nutrition -->
      <button
        type="button"
        class="flex flex-col gap-2 rounded-card border border-border bg-card p-3 text-left transition-all hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        @click="openCoach('nutrition')"
      >
        <div class="flex items-center justify-between">
          <span class="text-sm font-semibold text-card-foreground">{{
            t('coach.nutrition.title')
          }}</span>
          <span class="text-xs text-muted-foreground">
            <b class="text-base font-bold tabular-nums text-card-foreground">
              {{ Math.round(nutrition?.totals.calories ?? 0) }}
            </b>
            / {{ Math.round(nutrition?.targets.calories ?? 0) }} {{ t('coach.nutrition.kcal') }}
          </span>
        </div>

        <div class="h-2 overflow-hidden rounded-full bg-muted dark:bg-white/10">
          <div
            class="h-full rounded-full bg-primary transition-all duration-500"
            :style="{ width: `${caloriesPct}%` }"
          />
        </div>

        <div class="space-y-1.5 text-[11px]">
          <div class="flex items-center justify-between gap-2">
            <span class="text-muted-foreground">{{ t('coach.nutrition.protein') }}</span>
            <span class="tabular-nums">
              {{ Math.round(nutrition?.totals.protein_g ?? 0) }} /
              {{ Math.round(nutrition?.targets.protein_g ?? 0) }} g
            </span>
          </div>
          <div class="h-1.5 overflow-hidden rounded-full bg-muted dark:bg-white/10">
            <div
              class="h-full rounded-full bg-emerald-500 transition-all duration-500"
              :style="{ width: `${proteinPct}%` }"
            />
          </div>
          <div class="flex items-center justify-between gap-2 pt-0.5 text-muted-foreground">
            <span class="inline-flex items-center gap-1">
              <Droplets class="size-3.5 text-sky-500" aria-hidden="true" />
              {{ Math.round(nutrition?.totals.water_ml ?? 0) }} /
              {{ nutrition?.targets.water_ml ?? 0 }} ml
            </span>
            <span class="tabular-nums">{{ waterPct }}%</span>
          </div>
        </div>
      </button>
    </div>

    <!-- Insights -->
    <div v-if="insights.length" class="mt-3 flex flex-wrap gap-1.5">
      <span
        v-for="insight in insights"
        :key="insight.code"
        class="inline-flex items-center gap-1.5 rounded-badge px-2.5 py-1 text-[11px] font-medium"
        :class="severityBadgeClass(insight.severity)"
      >
        <span class="font-semibold">{{ insight.title }}:</span>
        {{ insight.message }}
      </span>
    </div>

    <!-- Feedback -->
    <div class="mt-3 flex items-center gap-2 border-t border-border pt-3">
      <span class="text-[11px] text-muted-foreground">{{ t('coach.feedback.thanks') }}?</span>
      <Button
        variant="outline"
        size="sm"
        class="h-7 gap-1 text-xs"
        :disabled="feedback.isPending.value || feedbackSent !== null"
        @click="sendFeedback('completed')"
      >
        <Check class="size-3.5" aria-hidden="true" />
        {{ t('coach.feedback.done') }}
      </Button>
      <Button
        variant="outline"
        size="sm"
        class="h-7 gap-1 text-xs"
        :disabled="feedback.isPending.value || feedbackSent !== null"
        @click="sendFeedback('skipped')"
      >
        <X class="size-3.5" aria-hidden="true" />
        {{ t('coach.feedback.skipped') }}
      </Button>
      <Check
        v-if="feedbackSent"
        class="size-4 text-emerald-600 dark:text-emerald-400"
        aria-hidden="true"
      />
    </div>
  </Card>

  <!-- Compact skeleton while the bundle loads -->
  <Card v-else-if="isPending" class="p-5">
    <div class="flex items-center gap-3">
      <Skeleton class="size-10 rounded-card" />
      <div class="flex-1 space-y-2">
        <Skeleton class="h-4 w-1/3" />
        <Skeleton class="h-3 w-2/3" />
      </div>
    </div>
    <div class="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
      <Skeleton class="h-24 rounded-card" />
      <Skeleton class="h-24 rounded-card" />
      <Skeleton class="h-24 rounded-card" />
    </div>
  </Card>
</template>
