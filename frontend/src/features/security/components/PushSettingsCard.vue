<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { useIsAdmin } from '@/features/auth/composables/useCurrentUser'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { useToasts } from '@/composables/useToasts'
import {
  fetchPushCredentialStatus,
  savePushCredentials,
  sendTestPush,
  type PushTestResult,
} from '@/features/security/services/security'

const isAdmin = useIsAdmin()
const toasts = useToasts()

const configured = ref(false)
const updatedAt = ref<string | null>(null)
const credentialsJson = ref('')
const saving = ref(false)
const testing = ref(false)

async function loadStatus(): Promise<void> {
  if (!isAdmin.value) return
  try {
    const status = await fetchPushCredentialStatus()
    configured.value = status.configured
    updatedAt.value = status.updated_at
  } catch {
    configured.value = false
  }
}

async function save(): Promise<void> {
  if (!credentialsJson.value.trim()) return
  saving.value = true
  try {
    await savePushCredentials(credentialsJson.value.trim())
    credentialsJson.value = ''
    toasts.success('Ключ Firebase сохранён (обратно не отображается)')
    await loadStatus()
  } catch {
    toasts.error('Не удалось сохранить ключ Firebase')
  } finally {
    saving.value = false
  }
}

async function test(): Promise<void> {
  testing.value = true
  try {
    const result: PushTestResult = await sendTestPush()
    if (!result.configured) {
      toasts.error('Firebase не настроен: ' + (result.error || 'нет ключа/ошибка инициализации'))
    } else if (result.tokens === 0) {
      toasts.error('Нет зарегистрированных устройств (откройте приложение и войдите)')
    } else if (result.sent > 0) {
      toasts.success(`Отправлено: ${result.sent}` + (result.failed ? `, ошибок: ${result.failed}` : ''))
    } else {
      toasts.error('Не отправлено: ' + (result.error || 'неизвестная ошибка'))
    }
  } catch {
    toasts.error('Не удалось отправить тестовое уведомление')
  } finally {
    testing.value = false
  }
}

onMounted(loadStatus)
</script>

<template>
  <Card v-if="isAdmin" class="flex flex-col gap-3">
    <div class="flex flex-col gap-1">
      <h2 class="text-card-heading">Push-уведомления (Firebase)</h2>
      <p class="text-hint">
        Ключ сервисного аккаунта хранится в зашифрованном виде и нигде не
        показывается. После сохранения нажмите «Тестовый push» — уведомление
        придёт на все устройства, вошедшие в ваш аккаунт.
      </p>
      <p class="text-hint">
        Статус: {{ configured ? 'ключ загружен' : 'ключ не задан' }}
        <span v-if="updatedAt"> · {{ updatedAt }}</span>
      </p>
    </div>

    <textarea
      v-model="credentialsJson"
      rows="4"
      class="w-full rounded-input border border-border bg-background p-2 text-sm"
      placeholder="Вставьте JSON сервисного аккаунта Firebase"
    />

    <div class="flex flex-wrap gap-2">
      <Button :disabled="saving || !credentialsJson.trim()" @click="save">
        {{ saving ? 'Сохранение…' : 'Сохранить ключ' }}
      </Button>
      <Button variant="outline" :disabled="testing || !configured" @click="test">
        {{ testing ? 'Отправка…' : 'Тестовый push' }}
      </Button>
    </div>
  </Card>
</template>
