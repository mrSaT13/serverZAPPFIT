<script setup lang="ts">
import { computed } from 'vue'

import { levelStrokeClass } from '../ui'

const props = withDefaults(
  defineProps<{
    score: number
    level?: string | null
    size?: number
    stroke?: number
  }>(),
  { size: 64, stroke: 6, level: null },
)

const radius = computed(() => (props.size - props.stroke) / 2)
const circumference = computed(() => 2 * Math.PI * radius.value)
const offset = computed(() => {
  const clamped = Math.max(0, Math.min(100, props.score))
  return circumference.value * (1 - clamped / 100)
})
const center = computed(() => props.size / 2)
</script>

<template>
  <div
    class="relative inline-flex items-center justify-center"
    :style="{ width: `${size}px`, height: `${size}px` }"
  >
    <svg :width="size" :height="size" class="-rotate-90" aria-hidden="true">
      <circle
        :cx="center"
        :cy="center"
        :r="radius"
        fill="none"
        :stroke-width="stroke"
        class="stroke-black/10 dark:stroke-white/10"
      />
      <circle
        :cx="center"
        :cy="center"
        :r="radius"
        fill="none"
        :stroke-width="stroke"
        stroke-linecap="round"
        :stroke-dasharray="circumference"
        :stroke-dashoffset="offset"
        :class="levelStrokeClass(level)"
        style="transition: stroke-dashoffset 0.6s ease"
      />
    </svg>
    <span class="absolute text-base font-bold tabular-nums text-card-foreground">{{ score }}</span>
  </div>
</template>
