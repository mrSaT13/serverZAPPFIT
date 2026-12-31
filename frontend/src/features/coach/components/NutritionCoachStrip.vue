<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { Check, Droplets, Plus, Sparkles } from '@lucide/vue'

import { useCoachNutrition, useQuickMeal } from '../composables/useCoach'

/**
 * Compact coach layer for the existing Nutrition page. The page already owns
 * the diary, add form and totals; this strip adds personalised targets,
 * remaining macros/water and one-tap food suggestions. A successful quick add
 * emits `logged` so the host page reloads its own summary/meal list.
 */
const emit = defineEmits<{ logged: [] }>()

const { t } = useI18n()
const nutritionQuery = useCoachNutrition()
const nutrition = computed(() => nutritionQuery.data.value ?? null)
const quickMeal = useQuickMeal()
const flash = ref('')

async function addSuggestion(name: string, portion: number): Promise<void> {
  if (quickMeal.isPending.value) return
  flash.value = ''
  try {
    const result = await quickMeal.mutateAsync({
      product_name: name,
      meal_type: 'snack',
      portion_g: portion,
    })
    flash.value = result.speech
    emit('logged')
  } catch {
    /* the diary form remains the fallback input path */
  }
}
</script>

<template>
  <div
    v-if="nutrition"
    class="flex flex-col gap-2.5 rounded-card border border-primary/20 bg-primary/5 p-3 sm:p-4"
  >
    <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
      <span class="inline-flex items-center gap-1.5 text-sm font-bold text-primary">
        <Sparkles class="size-4" aria-hidden="true" />
        {{ t('coach.nutrition.title') }}
      </span>

      <span class="text-xs text-muted-foreground">
        {{ t('coach.nutrition.remaining') }}:
        <b class="text-sm font-bold tabular-nums text-card-foreground">
          {{ Math.round(nutrition.remaining.calories) }}
        </b>
        / {{ Math.round(nutrition.targets.calories) }} {{ t('coach.nutrition.kcal') }}
      </span>

      <span class="text-xs text-muted-foreground">
        {{ t('coach.nutrition.protein') }}:
        <b class="font-bold tabular-nums text-card-foreground"
          >{{ Math.round(nutrition.remaining.protein_g) }} g</b
        >
      </span>

      <span class="inline-flex items-center gap-1 text-xs text-muted-foreground">
        <Droplets class="size-3.5 text-sky-500" aria-hidden="true" />
        <b class="font-bold tabular-nums text-card-foreground">{{
          Math.round(nutrition.totals.water_ml)
        }}</b>
        / {{ nutrition.targets.water_ml }} ml
      </span>

      <span
        v-if="flash"
        class="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-600 dark:text-emerald-400"
      >
        <Check class="size-3.5" aria-hidden="true" />
        <span class="max-w-[260px] truncate">{{ flash }}</span>
      </span>
    </div>

    <div v-if="nutrition.suggestions.length" class="flex flex-wrap items-center gap-1.5">
      <button
        v-for="s in nutrition.suggestions"
        :key="s.product_name"
        type="button"
        class="group inline-flex items-center gap-1.5 rounded-badge border border-border bg-card px-2.5 py-1 text-[11px] font-medium transition-all hover:border-primary/40 hover:bg-primary/10 disabled:opacity-50"
        :disabled="quickMeal.isPending.value"
        :title="s.speech ?? undefined"
        @click="addSuggestion(s.product_name, s.portion_g)"
      >
        <Plus class="size-3 text-primary" aria-hidden="true" />
        <span>{{ s.product_name }}</span>
        <span class="tabular-nums text-muted-foreground"
          >{{ Math.round(s.portion_g) }} g · {{ Math.round(s.calories) }} kcal</span
        >
      </button>
    </div>
  </div>
</template>
