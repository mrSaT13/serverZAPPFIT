<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { Card } from '@/components/ui/card'
import { Switch } from '@/components/ui/switch'
import { useToasts } from '@/composables/useToasts'
import {
  fetchNotificationSettings,
  updateNotificationSettings,
  type NotificationSettings,
} from '@/features/profile/services/profile'

const { t } = useI18n()
const toasts = useToasts()

const loading = ref(true)
const saving = ref(false)
const settings = ref<NotificationSettings>({
  social_enabled: true,
  training_enabled: true,
  gear_enabled: true,
  service_enabled: true,
  security_enabled: true,
})

const items: Array<{ key: keyof NotificationSettings; label: string; hint: string }> = [
  { key: 'social_enabled', label: 'settings.profile.notificationSettings.social', hint: 'settings.profile.notificationSettings.socialHint' },
  { key: 'training_enabled', label: 'settings.profile.notificationSettings.training', hint: 'settings.profile.notificationSettings.trainingHint' },
  { key: 'gear_enabled', label: 'settings.profile.notificationSettings.gear', hint: 'settings.profile.notificationSettings.gearHint' },
  { key: 'service_enabled', label: 'settings.profile.notificationSettings.service', hint: 'settings.profile.notificationSettings.serviceHint' },
  { key: 'security_enabled', label: 'settings.profile.notificationSettings.security', hint: 'settings.profile.notificationSettings.securityHint' },
]

async function load() {
  try {
    settings.value = await fetchNotificationSettings()
  } catch {
    // defaults
  } finally {
    loading.value = false
  }
}

async function toggle(key: keyof NotificationSettings, value: boolean) {
  const prev = { ...settings.value }
  settings.value = { ...settings.value, [key]: value }
  saving.value = true
  try {
    settings.value = await updateNotificationSettings(settings.value)
  } catch {
    settings.value = prev
    toasts.error(t('settings.profile.notificationSettings.saveError'))
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <Card class="flex flex-col gap-3">
    <div class="flex flex-col gap-1">
      <h2 class="text-card-heading">{{ t('settings.profile.notificationSettings.title') }}</h2>
      <p class="text-body">{{ t('settings.profile.notificationSettings.subtitle') }}</p>
    </div>

    <div v-if="loading" class="text-sm text-muted-foreground">...</div>
    <div v-else class="flex flex-col divide-y divide-border">
      <label
        v-for="item in items"
        :key="item.key"
        class="flex items-center justify-between gap-4 py-3"
      >
        <div class="flex flex-col gap-0.5">
          <span class="text-sm font-medium">{{ t(item.label) }}</span>
          <span class="text-xs text-muted-foreground">{{ t(item.hint) }}</span>
        </div>
        <Switch
          :model-value="settings.value[item.key]"
          :disabled="saving"
          @update:model-value="(v: boolean) => toggle(item.key, v)"
        />
      </label>
    </div>
  </Card>
</template>
