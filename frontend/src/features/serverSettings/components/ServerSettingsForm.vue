<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { LoaderCircle } from '@lucide/vue'

import type {
  ServerSettings,
  ServerSettingsFormValues,
  TileMapsTemplate,
} from '@/features/serverSettings/types'
import type { Validator } from '@/utils/validators'

import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { FormField } from '@/components/ui/form-field'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { useForm } from '@/composables/useForm'
import { useToasts } from '@/composables/useToasts'
import {
  useTestAiMutation,
  useTestEmailMutation,
  useUpdateServerSettingsMutation,
} from '@/features/serverSettings/composables/useServerSettings'

const props = defineProps<{
  /** The loaded server settings; seeds the form (the parent mounts this only after load). */
  settings: ServerSettings
  /** Available tile-server presets for the maps section. */
  templates: TileMapsTemplate[]
}>()

const { t } = useI18n()
const toasts = useToasts()
const updateMutation = useUpdateServerSettingsMutation()
const testEmailMutation = useTestEmailMutation()
const testEmailTo = ref('')
const testAiMutation = useTestAiMutation()

/** Records-per-page options offered in the list (mirrors v1). */
const NUM_RECORDS_OPTIONS = [5, 10, 25, 50, 100] as const
/** Minimum-length options for regular users: 8–20 (mirrors v1). */
const PASSWORD_REGULAR_LENGTHS = Array.from({ length: 13 }, (_, index) => index + 8)
/** Minimum-length options for admin users: 8–25 (mirrors v1). */
const PASSWORD_ADMIN_LENGTHS = Array.from({ length: 18 }, (_, index) => index + 8)
/** Sentinel id for the "custom" (manually edited) tile server. */
const CUSTOM_TEMPLATE = 'custom'
/** Placeholders every valid tile URL template must contain. */
const TILE_PLACEHOLDERS = ['{z}', '{x}', '{y}'] as const

const AI_PROVIDER_PRESETS = [
  { id: 'lmstudio', label: 'LM Studio (локально)', baseUrl: 'http://localhost:1234/v1', model: '', needsKey: false },
  { id: 'ollama', label: 'Ollama (локально)', baseUrl: 'http://localhost:11434/v1', model: '', needsKey: false },
  { id: 'openai', label: 'OpenAI', baseUrl: 'https://api.openai.com/v1', model: 'gpt-4o-mini', needsKey: true },
  { id: 'openrouter', label: 'OpenRouter', baseUrl: 'https://openrouter.ai/api/v1', model: 'openai/gpt-4o-mini', needsKey: true },
  { id: 'groq', label: 'Groq', baseUrl: 'https://api.groq.com/openai/v1', model: 'llama-3.3-70b-versatile', needsKey: true },
  { id: 'mistral', label: 'Mistral', baseUrl: 'https://api.mistral.ai/v1', model: 'mistral-small-latest', needsKey: true },
  { id: 'deepseek', label: 'DeepSeek', baseUrl: 'https://api.deepseek.com/v1', model: 'deepseek-chat', needsKey: true },
  { id: 'together', label: 'Together AI', baseUrl: 'https://api.together.xyz/v1', model: 'meta-llama/Llama-3.3-70B-Instruct-Turbo', needsKey: true },
  { id: 'custom', label: 'Другой (OpenAI-compatible)', baseUrl: '', model: '', needsKey: true },
] as const

/**
 * Projects the loaded settings onto the form-editable subset. `id` and
 * `loginPhotoSet` are intentionally excluded: they round-trip from the freshest
 * server state at save time, never from a stale form value.
 *
 * @param settings - The loaded server settings.
 * @returns The editable form values.
 */
function toFormValues(settings: ServerSettings): ServerSettingsFormValues {
  return {
    units: settings.units,
    currency: settings.currency,
    numRecordsPerPage: settings.numRecordsPerPage,
    publicShareableLinks: settings.publicShareableLinks,
    publicShareableLinksUserInfo: settings.publicShareableLinksUserInfo,
    signupEnabled: settings.signupEnabled,
    signupRequireAdminApproval: settings.signupRequireAdminApproval,
    signupRequireEmailVerification: settings.signupRequireEmailVerification,
    ssoEnabled: settings.ssoEnabled,
    localLoginEnabled: settings.localLoginEnabled,
    ssoAutoRedirect: settings.ssoAutoRedirect,
    tileserverUrl: settings.tileserverUrl,
    tileserverAttribution: settings.tileserverAttribution,
    tileserverApiKey: settings.tileserverApiKey,
    tileserverRegenerateThumbnailsOnChange: settings.tileserverRegenerateThumbnailsOnChange,
    mapBackgroundColor: settings.mapBackgroundColor,
    passwordType: settings.passwordType,
    passwordLengthRegularUsers: settings.passwordLengthRegularUsers,
    passwordLengthAdminUsers: settings.passwordLengthAdminUsers,
    setupCompleted: settings.setupCompleted,
    defaultTheme: settings.defaultTheme,
    defaultLanguage: settings.defaultLanguage,
    brandName: settings.brandName,
    smtpHost: settings.smtpHost,
    smtpPort: settings.smtpPort,
    smtpUsername: settings.smtpUsername,
    smtpPassword: settings.smtpPassword,
    smtpFrom: settings.smtpFrom,
    smtpSecure: settings.smtpSecure,
    smtpSecureType: settings.smtpSecureType,
    aiEnabled: settings.aiEnabled,
    aiBaseUrl: settings.aiBaseUrl,
    aiModel: settings.aiModel,
    aiApiKey: settings.aiApiKey,
  }
}

async function sendTestEmail(): Promise<void> {
  const to = testEmailTo.value.trim()
  if (!to) {
    toasts.error(t('settings.server.email.testNeedEmail'))
    return
  }
  try {
    await testEmailMutation.mutateAsync(to)
    toasts.success(t('settings.server.email.testSuccess'))
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err)
    toasts.error(`${t('settings.server.email.testError')}: ${msg}`)
  }
}

/**
 * Probes the AI provider with the values currently in the form. The key field
 * is sent only when non-empty so a saved key can be re-tested without
 * re-entering it; empty string would clear the stored key.
 */
async function testAi(): Promise<void> {
  try {
    await testAiMutation.mutateAsync({
      ai_base_url: values.aiBaseUrl ?? undefined,
      ai_model: values.aiModel ?? undefined,
      ai_api_key: values.aiApiKey || undefined,
    })
    toasts.success(t('settings.server.ai.testSuccess'))
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err)
    toasts.error(`${t('settings.server.ai.testError')}: ${msg}`)
  }
}

/**
 * Validates the tile URL template: non-empty and containing the `{z}/{x}/{y}`
 * placeholders. The backend enforces the full rule set (HTTPS, blocked
 * schemes) authoritatively; this is fast client feedback for the common case.
 *
 * @param requiredMessage - Error when the field is empty.
 * @param placeholderMessage - Error when a coordinate placeholder is missing.
 * @returns A validator for the tile URL field.
 */
function tileUrlValidator(requiredMessage: string, placeholderMessage: string): Validator<string> {
  return (value) => {
    const trimmed = value.trim()
    if (!trimmed) {
      return requiredMessage
    }
    return TILE_PLACEHOLDERS.every((placeholder) => trimmed.includes(placeholder))
      ? null
      : placeholderMessage
  }
}

/**
 * Finds the preset whose URL matches the given template, or the `custom`
 * sentinel when none does.
 *
 * @param url - The current tile URL template.
 * @returns The matching preset id, or `custom`.
 */
function detectTemplate(url: string): string {
  return (
    props.templates.find((template) => template.urlTemplate === url)?.templateId ?? CUSTOM_TEMPLATE
  )
}

/**
 * Persists the whole settings record, merging the form edits over the freshest
 * server state so `id` and `loginPhotoSet` round-trip untouched. Outcomes are
 * surfaced as toasts; the error is not rethrown, so no inline submit error
 * banner appears.
 *
 * @param formValues - The validated form values.
 */
async function submitForm(formValues: ServerSettingsFormValues): Promise<void> {
  try {
    await updateMutation.mutateAsync({ ...props.settings, ...formValues })
    toasts.success(t('settings.server.saveSuccess'))
  } catch {
    toasts.error(t('settings.server.saveError'))
  }
}

const { values, errors, isValid, isSubmitting, handleSubmit, handleBlur } =
  useForm<ServerSettingsFormValues>({
    initialValues: toFormValues(props.settings),
    validators: {
      tileserverUrl: tileUrlValidator(
        t('settings.server.maps.urlRequired'),
        t('settings.server.maps.urlInvalid'),
      ),
    },
    onSubmit: submitForm,
  })

const selectedTemplate = ref(detectTemplate(props.settings.tileserverUrl))
const isCustomTemplate = computed(() => selectedTemplate.value === CUSTOM_TEMPLATE)
const selectedTemplateData = computed(
  () => props.templates.find((template) => template.templateId === selectedTemplate.value) ?? null,
)

// Applying a preset fills the URL/attribution/background and clears the API key
// (presets either embed it or need it configured elsewhere); the three fields
// are then read-only until the user switches back to "custom".
watch(selectedTemplate, (templateId) => {
  if (templateId === CUSTOM_TEMPLATE) {
    return
  }
  const template = props.templates.find((entry) => entry.templateId === templateId)
  if (!template) {
    return
  }
  values.tileserverUrl = template.urlTemplate
  values.tileserverAttribution = template.attribution
  values.tileserverApiKey = null
  values.mapBackgroundColor = template.mapBackgroundColor
})

function detectAiProvider(baseUrl: string | null | undefined): string {
  const normalized = (baseUrl ?? '').trim().replace(/\/+$/, '').toLowerCase()
  const preset = AI_PROVIDER_PRESETS.find((p) => p.baseUrl && normalized === p.baseUrl.replace(/\/+$/, '').toLowerCase())
  return preset?.id ?? (normalized ? 'custom' : 'lmstudio')
}

const selectedAiProvider = ref(detectAiProvider(props.settings.aiBaseUrl))
watch(selectedAiProvider, (id) => {
  const preset = AI_PROVIDER_PRESETS.find((p) => p.id === id)
  if (!preset || id === 'custom') return
  values.aiBaseUrl = preset.baseUrl
  if (preset.model) values.aiModel = preset.model
  if (!preset.needsKey) values.aiApiKey = null
})
</script>

<template>
  <form class="flex flex-col gap-3" novalidate @submit.prevent="handleSubmit">
    <!-- General -->
    <Card class="flex flex-col gap-3">
      <h2 class="text-card-heading">{{ t('settings.server.general.title') }}</h2>
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <FormField :label="t('settings.server.general.units')">
          <template #default="{ fieldId }">
            <Select :id="fieldId" v-model="values.units" :disabled="isSubmitting">
              <option value="metric">{{ t('settings.server.general.unitsMetric') }}</option>
              <option value="imperial">{{ t('settings.server.general.unitsImperial') }}</option>
            </Select>
          </template>
        </FormField>

        <FormField :label="t('settings.server.general.currency')">
          <template #default="{ fieldId }">
            <Select :id="fieldId" v-model="values.currency" :disabled="isSubmitting">
              <option value="euro">{{ t('settings.server.general.currencyEuro') }}</option>
              <option value="dollar">{{ t('settings.server.general.currencyDollar') }}</option>
              <option value="pound">{{ t('settings.server.general.currencyPound') }}</option>
              <option value="ruble">{{ t('settings.server.general.currencyRuble') }}</option>
            </Select>
          </template>
        </FormField>

        <FormField :label="t('settings.server.general.numRecords')">
          <template #default="{ fieldId }">
            <Select :id="fieldId" v-model="values.numRecordsPerPage" :disabled="isSubmitting">
              <option v-for="size in NUM_RECORDS_OPTIONS" :key="size" :value="size">
                {{ size }}
              </option>
            </Select>
          </template>
        </FormField>
      </div>
    </Card>

    <!-- Password policy -->
    <Card class="flex flex-col gap-3">
      <h2 class="text-card-heading">{{ t('settings.server.password.title') }}</h2>
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <FormField :label="t('settings.server.password.type')">
          <template #default="{ fieldId }">
            <Select :id="fieldId" v-model="values.passwordType" :disabled="isSubmitting">
              <option value="strict">{{ t('settings.server.password.typeStrict') }}</option>
              <option value="length_only">
                {{ t('settings.server.password.typeLengthOnly') }}
              </option>
            </Select>
          </template>
        </FormField>

        <FormField :label="t('settings.server.password.lengthRegular')">
          <template #default="{ fieldId }">
            <Select
              :id="fieldId"
              v-model="values.passwordLengthRegularUsers"
              :disabled="isSubmitting"
            >
              <option v-for="length in PASSWORD_REGULAR_LENGTHS" :key="length" :value="length">
                {{ length }}
              </option>
            </Select>
          </template>
        </FormField>

        <FormField :label="t('settings.server.password.lengthAdmin')">
          <template #default="{ fieldId }">
            <Select
              :id="fieldId"
              v-model="values.passwordLengthAdminUsers"
              :disabled="isSubmitting"
            >
              <option v-for="length in PASSWORD_ADMIN_LENGTHS" :key="length" :value="length">
                {{ length }}
              </option>
            </Select>
          </template>
        </FormField>
      </div>
    </Card>

    <!-- Registration -->
    <Card class="flex flex-col gap-3">
      <h2 class="text-card-heading">{{ t('settings.server.signup.title') }}</h2>
      <Switch v-model="values.signupEnabled" :disabled="isSubmitting">
        {{ t('settings.server.signup.enabled') }}
      </Switch>
      <Switch v-model="values.signupRequireAdminApproval" :disabled="isSubmitting">
        {{ t('settings.server.signup.adminApproval') }}
      </Switch>
      <Switch v-model="values.signupRequireEmailVerification" :disabled="isSubmitting">
        {{ t('settings.server.signup.emailVerification') }}
      </Switch>
    </Card>

    <!-- Authentication -->
    <Card class="flex flex-col gap-3">
      <h2 class="text-card-heading">{{ t('settings.server.sso.title') }}</h2>
      <Switch v-model="values.ssoEnabled" :disabled="isSubmitting">
        {{ t('settings.server.sso.enabled') }}
      </Switch>
      <Alert kind="info">{{ t('settings.server.sso.enabledInfo') }}</Alert>
      <Switch v-model="values.localLoginEnabled" :disabled="isSubmitting">
        {{ t('settings.server.sso.localLogin') }}
      </Switch>
      <Alert v-if="!values.localLoginEnabled" kind="warning">
        {{ t('settings.server.sso.localLoginWarning') }}
      </Alert>
      <Switch v-model="values.ssoAutoRedirect" :disabled="isSubmitting">
        {{ t('settings.server.sso.autoRedirect') }}
      </Switch>
      <Alert kind="info">{{ t('settings.server.sso.autoRedirectInfo') }}</Alert>
    </Card>

    <!-- Public sharing -->
    <Card class="flex flex-col gap-3">
      <h2 class="text-card-heading">{{ t('settings.server.sharing.title') }}</h2>
      <Switch v-model="values.publicShareableLinks" :disabled="isSubmitting">
        {{ t('settings.server.sharing.enabled') }}
      </Switch>
      <Alert v-if="values.publicShareableLinks" kind="warning">
        {{ t('settings.server.sharing.enabledWarning') }}
      </Alert>
      <Switch
        v-model="values.publicShareableLinksUserInfo"
        :disabled="isSubmitting || !values.publicShareableLinks"
      >
        {{ t('settings.server.sharing.userInfo') }}
      </Switch>
      <Alert
        v-if="values.publicShareableLinks && values.publicShareableLinksUserInfo"
        kind="warning"
      >
        {{ t('settings.server.sharing.userInfoWarning') }}
      </Alert>
    </Card>

    <!-- Maps -->
    <Card class="flex flex-col gap-3">
      <h2 class="text-card-heading">{{ t('settings.server.maps.title') }}</h2>

      <FormField :label="t('settings.server.maps.template')">
        <template #default="{ fieldId }">
          <Select :id="fieldId" v-model="selectedTemplate" :disabled="isSubmitting">
            <option
              v-for="template in templates"
              :key="template.templateId"
              :value="template.templateId"
            >
              {{ template.name }}
            </option>
            <option :value="CUSTOM_TEMPLATE">{{ t('settings.server.maps.templateCustom') }}</option>
          </Select>
        </template>
      </FormField>

      <Alert v-if="!isCustomTemplate && selectedTemplateData?.requiresApiKeyBackend" kind="warning">
        {{ t('settings.server.maps.apiKeyBackendWarning') }}
      </Alert>
      <Alert v-if="!isCustomTemplate && selectedTemplateData?.requiresApiKeyFrontend" kind="info">
        {{ t('settings.server.maps.apiKeyFrontendWarning') }}
      </Alert>

      <FormField
        :label="t('settings.server.maps.url')"
        :hint="t('settings.server.maps.urlHint')"
        :error="errors.tileserverUrl"
      >
        <template #default="{ fieldId, describedBy, invalid }">
          <Input
            :id="fieldId"
            v-model="values.tileserverUrl"
            :aria-describedby="describedBy"
            :aria-invalid="invalid"
            type="text"
            inputmode="url"
            maxlength="2048"
            :disabled="isSubmitting || !isCustomTemplate"
            @blur="handleBlur('tileserverUrl')"
          />
        </template>
      </FormField>

      <FormField :label="t('settings.server.maps.attribution')">
        <template #default="{ fieldId }">
          <Input
            :id="fieldId"
            v-model="values.tileserverAttribution"
            type="text"
            maxlength="1024"
            :disabled="isSubmitting || !isCustomTemplate"
          />
        </template>
      </FormField>

      <FormField :label="t('settings.server.maps.apiKey')">
        <template #default="{ fieldId }">
          <Input
            :id="fieldId"
            :model-value="values.tileserverApiKey ?? ''"
            type="text"
            maxlength="512"
            autocomplete="off"
            :disabled="isSubmitting"
            @update:model-value="values.tileserverApiKey = String($event).trim() || null"
          />
        </template>
      </FormField>
      <Alert kind="warning">{{ t('settings.server.maps.apiKeyWarning') }}</Alert>

      <div class="flex flex-col gap-1">
        <Label for="server-map-bg-color">{{ t('settings.server.maps.backgroundColor') }}</Label>
        <div class="flex items-center gap-3">
          <input
            id="server-map-bg-color"
            v-model="values.mapBackgroundColor"
            type="color"
            class="h-9 w-16 cursor-pointer rounded-input border border-input bg-background p-1 disabled:cursor-not-allowed disabled:opacity-60"
            :disabled="isSubmitting || !isCustomTemplate"
          />
          <span class="text-body tabular-nums">{{ values.mapBackgroundColor }}</span>
        </div>
      </div>

      <Switch v-model="values.tileserverRegenerateThumbnailsOnChange" :disabled="isSubmitting">
        {{ t('settings.server.maps.regenerateThumbnails') }}
      </Switch>
    </Card>

    <!-- Email / SMTP -->
    <Card class="flex flex-col gap-3">
      <h2 class="text-card-heading">{{ t('settings.server.email.title') }}</h2>
      <p class="text-body">{{ t('settings.server.email.subtitle') }}</p>
      <Alert kind="info">{{ t('settings.server.email.info') }}</Alert>

      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <FormField :label="t('settings.server.email.host')">
          <template #default="{ fieldId }">
            <Input
              :id="fieldId"
              :model-value="values.smtpHost ?? ''"
              type="text"
              placeholder="smtp.mail.ru"
              maxlength="255"
              :disabled="isSubmitting"
              @update:model-value="values.smtpHost = String($event).trim() || null"
            />
          </template>
        </FormField>
        <FormField :label="t('settings.server.email.port')">
          <template #default="{ fieldId }">
            <Input
              :id="fieldId"
              :model-value="
                values.smtpPort !== null && values.smtpPort !== undefined
                  ? String(values.smtpPort)
                  : ''
              "
              type="number"
              placeholder="465"
              min="1"
              max="65535"
              :disabled="isSubmitting"
              @update:model-value="values.smtpPort = $event ? Number($event) : null"
            />
          </template>
        </FormField>
      </div>

      <FormField :label="t('settings.server.email.username')">
        <template #default="{ fieldId }">
          <Input
            :id="fieldId"
            :model-value="values.smtpUsername ?? ''"
            type="text"
            placeholder="your@mail.ru"
            maxlength="320"
            :disabled="isSubmitting"
            @update:model-value="values.smtpUsername = String($event).trim() || null"
          />
        </template>
      </FormField>

      <FormField :label="t('settings.server.email.password')">
        <template #default="{ fieldId }">
          <Input
            :id="fieldId"
            :model-value="values.smtpPassword ?? ''"
            type="password"
            autocomplete="off"
            maxlength="512"
            :disabled="isSubmitting"
            @update:model-value="values.smtpPassword = String($event) || null"
          />
        </template>
      </FormField>

      <FormField :label="t('settings.server.email.from')">
        <template #default="{ fieldId }">
          <Input
            :id="fieldId"
            :model-value="values.smtpFrom ?? ''"
            type="text"
            placeholder="your@mail.ru"
            maxlength="320"
            :disabled="isSubmitting"
            @update:model-value="values.smtpFrom = String($event).trim() || null"
          />
        </template>
      </FormField>

      <Switch
        :model-value="!!values.smtpSecure"
        :disabled="isSubmitting"
        @update:model-value="values.smtpSecure = Boolean($event)"
      >
        {{ t('settings.server.email.secure') }}
      </Switch>

      <FormField :label="t('settings.server.email.secureType')">
        <template #default="{ fieldId }">
          <Select
            :id="fieldId"
            :model-value="values.smtpSecureType ?? 'starttls'"
            :disabled="isSubmitting || !values.smtpSecure"
            @update:model-value="values.smtpSecureType = String($event) || null"
          >
            <option value="starttls">starttls (587)</option>
            <option value="ssl">ssl (465)</option>
          </Select>
        </template>
      </FormField>

      <Alert kind="warning">{{ t('settings.server.email.presetHint') }}</Alert>

      <div class="flex flex-col gap-2 rounded-input border p-3">
        <Label for="test-email-to">{{ t('settings.server.email.testTo') }}</Label>
        <div class="flex gap-2">
          <Input
            id="test-email-to"
            v-model="testEmailTo"
            type="email"
            placeholder="test@example.com"
            class="flex-1"
            :disabled="testEmailMutation.isPending.value"
          />
          <Button
            type="button"
            variant="secondary"
            :disabled="testEmailMutation.isPending.value || !testEmailTo.trim()"
            @click="sendTestEmail"
          >
            <LoaderCircle v-if="testEmailMutation.isPending.value" class="size-4 animate-spin" />
            {{ t('settings.server.email.testSend') }}
          </Button>
        </div>
      </div>
    </Card>

    <!-- AI assistant (OpenAI-compatible provider) -->
    <Card class="flex flex-col gap-3">
      <h2 class="text-card-heading">{{ t('settings.server.ai.title') }}</h2>
      <p class="text-body">{{ t('settings.server.ai.subtitle') }}</p>
      <Alert kind="info">{{ t('settings.server.ai.info') }}</Alert>

      <Switch
        :model-value="!!values.aiEnabled"
        :disabled="isSubmitting"
        @update:model-value="values.aiEnabled = Boolean($event)"
      >
        {{ t('settings.server.ai.enabled') }}
      </Switch>

      <FormField label="Провайдер">
        <template #default="{ fieldId }">
          <select
            :id="fieldId"
            v-model="selectedAiProvider"
            class="flex h-10 w-full rounded-input border border-input bg-background px-3 py-2 text-sm"
            :disabled="isSubmitting"
          >
            <option v-for="p in AI_PROVIDER_PRESETS" :key="p.id" :value="p.id">{{ p.label }}</option>
          </select>
        </template>
      </FormField>

      <FormField :label="t('settings.server.ai.baseUrl')">
        <template #default="{ fieldId }">
          <Input
            :id="fieldId"
            :model-value="values.aiBaseUrl ?? ''"
            type="text"
            placeholder="https://api.openai.com/v1"
            maxlength="500"
            :disabled="isSubmitting"
            @update:model-value="values.aiBaseUrl = String($event).trim() || null"
          />
        </template>
      </FormField>

      <FormField :label="t('settings.server.ai.model')">
        <template #default="{ fieldId }">
          <Input
            :id="fieldId"
            :model-value="values.aiModel ?? ''"
            type="text"
            placeholder="gpt-4o-mini"
            maxlength="100"
            :disabled="isSubmitting"
            @update:model-value="values.aiModel = String($event).trim() || null"
          />
        </template>
      </FormField>

      <FormField :label="t('settings.server.ai.apiKey')">
        <template #default="{ fieldId }">
          <Input
            :id="fieldId"
            :model-value="values.aiApiKey ?? ''"
            type="password"
            autocomplete="off"
            maxlength="512"
            :disabled="isSubmitting"
            @update:model-value="values.aiApiKey = String($event) || null"
          />
          <p class="text-xs text-muted-foreground mt-1">Для LM Studio и Ollama ключ обычно не нужен — оставьте пустым.</p>
        </template>
      </FormField>

      <div class="flex flex-col gap-2 rounded-input border p-3">
        <Label>{{ t('settings.server.ai.testTitle') }}</Label>
        <div class="flex gap-2">
          <Button
            type="button"
            variant="secondary"
            :disabled="testAiMutation.isPending.value"
            @click="testAi"
          >
            <LoaderCircle v-if="testAiMutation.isPending.value" class="size-4 animate-spin" />
            {{ t('settings.server.ai.testSend') }}
          </Button>
        </div>
      </div>
    </Card>

    <div class="flex justify-begin">
      <Button type="submit" class="w-full sm:w-auto" :disabled="!isValid || isSubmitting">
        <LoaderCircle v-if="isSubmitting" class="size-4 animate-spin" aria-hidden="true" />
        {{ isSubmitting ? t('settings.server.saving') : t('settings.server.save') }}
      </Button>
    </div>
  </form>
</template>
