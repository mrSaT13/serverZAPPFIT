/**
 * Wire DTOs for the backend `/api/v1/coach/*` endpoints.
 *
 * The coach API already returns clean, localised nested JSON, so these types
 * intentionally mirror the snake_case backend contract instead of adding a
 * second mapping layer. Components read these fields directly.
 */

export type CoachLevel = 'high' | 'good' | 'moderate' | 'low'

export interface CoachFactor {
  code: string
  status: 'good' | 'ok' | 'warn' | 'bad' | 'info'
  label: string
  value?: number | string | null
  detail?: string | null
}

export interface CoachReadiness {
  score: number
  level: CoachLevel
  label: string
  hint: string
  factors: CoachFactor[]
  ctl?: number | null
  atl?: number | null
  tsb?: number | null
  acwr?: number | null
  sleep_hours?: number | null
  hrv_rmssd?: number | null
  resting_hr?: number | null
}

export interface ExerciseLastPerformance {
  weight_kg?: number | null
  reps?: number | null
  rpe?: number | null
  est_1rm?: number | null
  performed_at?: string | null
}

export interface CoachExercise {
  position: number
  plan_exercise_id?: number | null
  wger_exercise_id?: number | null
  name: string
  muscle_group?: string | null
  muscles: string[]
  equipment: string[]
  category_id?: number | null
  day_label?: string | null
  target_sets?: number | null
  target_reps?: string | null
  target_weight_kg?: number | null
  rest_s?: number | null
  notes?: string | null
  instructions: string[]
  tips: string[]
  instructions_source: 'catalog' | 'generated' | 'none'
  last_performance?: ExerciseLastPerformance | null
  suggested_weight_kg?: number | null
  progression_reason?: string | null
  speech?: string | null
}

export interface CoachWorkout {
  plan_id?: number | null
  schedule_id?: number | null
  name: string
  description?: string | null
  day_label?: string | null
  day_index: number
  days_total: number
  scheduled_date?: string | null
  completed: boolean
  estimated_minutes?: number | null
  total_sets: number
  exercises: CoachExercise[]
  speech?: string | null
}

export type TrainingAction =
  | 'planned_workout'
  | 'suggested_workout'
  | 'guided_active'
  | 'rest'
  | 'easy_cardio'
  | 'no_plan'

export interface CoachTraining {
  action: TrainingAction
  title: string
  speech: string
  reasons: string[]
  workout?: CoachWorkout | null
  alternatives: string[]
}

export interface NutritionTargets {
  calories: number
  protein_g: number
  carbs_g: number
  fat_g: number
  water_ml: number
  bmr?: number | null
  tdee?: number | null
  goal: 'lose' | 'maintain' | 'gain'
  activity_factor?: number | null
}

export interface NutritionTotals {
  calories: number
  protein_g: number
  carbs_g: number
  fat_g: number
  water_ml: number
}

export interface MealItem {
  id: number
  meal_type: string
  product_name: string
  calories?: number | null
  protein?: number | null
  carbs?: number | null
  fat?: number | null
  portion_g?: number | null
  time?: string | null
}

export interface MealGroup {
  meal_type: string
  items: MealItem[]
  calories: number
  protein_g: number
  carbs_g: number
  fat_g: number
}

export interface FoodSuggestion {
  product_name: string
  reason: string
  portion_g: number
  calories: number
  protein_g: number
  carbs_g: number
  fat_g: number
  source: 'history' | 'common' | 'off'
  speech?: string | null
}

export interface CoachNutrition {
  date: string
  lang: string
  targets: NutritionTargets
  totals: NutritionTotals
  remaining: NutritionTotals
  progress: Record<string, number>
  meals: MealGroup[]
  suggestions: FoodSuggestion[]
  speech: string
  logged: boolean
}

export interface CoachInsight {
  code: string
  severity: 'info' | 'success' | 'warning' | 'critical'
  title: string
  message: string
  data: Record<string, unknown>
}

export interface CoachToday {
  date: string
  lang: string
  generated_at: string
  model: string
  ttl_sec: number
  recommendation_id?: number | null
  readiness: CoachReadiness
  training: CoachTraining
  nutrition: CoachNutrition
  insights: CoachInsight[]
  speech_brief: string
}

export interface WorkoutTodayResponse {
  date: string
  lang: string
  action: string
  workout?: CoachWorkout | null
  speech: string
  recommendation_id?: number | null
}

export interface GuidedSetResult {
  state: GuidedSessionState
  logged_set: Record<string, unknown>
  exercise_completed: boolean
  next_action: 'another_set' | 'next_exercise' | 'finish'
  speech: string
}

export interface GuidedSessionState {
  id: number
  status: 'active' | 'paused' | 'finished' | 'abandoned'
  plan_id?: number | null
  workout_session_id?: number | null
  schedule_id?: number | null
  day_label?: string | null
  server_time: string
  started_at: string
  elapsed_sec: number
  step_elapsed_sec: number
  pause_total_sec: number
  current_index: number
  exercises_count: number
  current_set_no: number
  rest_s?: number | null
  rest_ends_at?: string | null
  rest_remaining_sec?: number | null
  current_exercise?: CoachExercise | null
  next_exercise?: CoachExercise | null
  completed_sets: Array<Record<string, unknown>>
  sets_logged: number
  speech?: string | null
  lang: string
}

export interface GuidedTiming {
  guided_session_id: number
  status: string
  server_time: string
  started_at: string
  elapsed_sec: number
  step_started_at?: string | null
  step_elapsed_sec: number
  current_index: number
  current_set_no: number
  rest_s?: number | null
  rest_ends_at?: string | null
  rest_remaining_sec?: number | null
}

export interface GuidedFinishResult {
  guided_session_id: number
  workout_session_id?: number | null
  duration_min: number
  sets_logged: number
  total_volume_kg: number
  speech: string
}

export type IndoorActivityType =
  | 'indoor_cycling'
  | 'treadmill_running'
  | 'indoor_walking'
  | 'rowing'
  | 'elliptical'
  | 'stair_stepper'
  | 'jump_rope'
  | 'other_indoor'

export interface ActivityInterval {
  name?: string | null
  duration_sec: number
  intensity?: 'easy' | 'moderate' | 'hard' | 'max' | null
}

export interface GuidedActivityState {
  id: number
  status: 'active' | 'paused' | 'finished' | 'abandoned'
  activity_type: IndoorActivityType
  name?: string | null
  server_time: string
  started_at: string
  elapsed_sec: number
  pause_total_sec: number
  target_duration_sec?: number | null
  remaining_sec?: number | null
  intervals: ActivityInterval[]
  interval_index: number
  interval_elapsed_sec: number
  interval_remaining_sec?: number | null
  current_interval?: ActivityInterval | null
  metrics: Record<string, number>
  laps: Array<Record<string, unknown>>
  activity_id?: number | null
  speech?: string | null
  lang: string
}

export interface ActivityFinishResult {
  guided_activity_id: number
  activity_id?: number | null
  duration_sec: number
  distance_m?: number | null
  calories?: number | null
  speech: string
}

export interface FeedbackPayload {
  recommendation_id?: number | null
  client_event_id?: string | null
  client?: string
  event:
    | 'impression'
    | 'accepted'
    | 'started'
    | 'completed'
    | 'partial'
    | 'skipped'
    | 'snoozed'
    | 'dismissed'
    | 'rated'
  kind?: string | null
  rating?: number | null
  payload?: Record<string, unknown>
  context?: Record<string, unknown>
}

export interface QuickMealPayload {
  product_name: string
  meal_type?: 'breakfast' | 'lunch' | 'dinner' | 'snack'
  portion_g?: number | null
  calories?: number | null
  protein?: number | null
  carbs?: number | null
  fat?: number | null
  barcode?: string | null
  date?: string | null
}

export interface QuickMealResult {
  meal: MealItem
  matched: boolean
  source: 'provided' | 'common' | 'off' | 'none'
  nutrition: CoachNutrition
  speech: string
}
