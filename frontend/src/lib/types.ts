// Types mirroring the FastAPI Pydantic schemas.

export interface User {
  id: number
  email: string
  username: string
  display_name: string
  is_verified: boolean
  role: 'learner' | 'admin'
  created_at: string
}

export interface TokenPair {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface AuthResponse {
  user: User
  tokens: TokenPair
}

export type LessonState = 'locked' | 'available' | 'in_progress' | 'completed'

export interface Sign {
  id: number
  label: string
  gloss: string
  meaning: string
  how_to: string
  handshape: string
  movement: string
  tips: string
  lesson_id: number
}

export interface SignListItem extends Sign {
  unit_id: number
  unit_title: string
  lesson_title: string
}

export interface LessonSummary {
  id: number
  unit_id: number
  order: number
  title: string
  description: string
  xp_reward: number
  state: LessonState
  sign_labels: string[]
}

export interface Unit {
  id: number
  order: number
  title: string
  description: string
  lessons: LessonSummary[]
  completed_lessons: number
  total_lessons: number
  progress_percent: number
  state: LessonState
}

export interface LessonDetail extends LessonSummary {
  unit_title: string
  signs: Sign[]
  attempts: number
  correct_attempts: number
  best_confidence: number
  started_at: string | null
  completed_at: string | null
  next_lesson_id: number | null
  prev_lesson_id: number | null
}

export interface Quest {
  id: number
  quest_type: string
  title: string
  target: number
  progress: number
  xp_reward: number
  completed: boolean
  quest_date: string
}

export interface Stats {
  total_xp: number
  level: number
  xp_into_level: number
  xp_for_next_level: number
  current_streak: number
  longest_streak: number
  lessons_completed: number
  total_lessons: number
  weekly_xp: number
  weekly_rank: number | null
}

export interface HomeSummary {
  display_name: string
  stats: Stats
  continue_learning: {
    unit_id: number
    unit_title: string
    unit_description: string
    unit_progress_percent: number
    next_lesson_id: number | null
    next_lesson_title: string | null
    all_completed: boolean
  }
  quests: Quest[]
}

export interface Attempt {
  id: number
  sign_id: number
  sign_label: string
  mode: string
  predicted_label: string | null
  confidence: number
  votes: number
  is_correct: boolean
  provider: string
  created_at: string
}

export interface ProfileStats {
  stats: Stats
  units: { unit_id: number; title: string; completed_lessons: number; total_lessons: number; progress_percent: number }[]
  quests: Quest[]
  practice: { total_attempts: number; correct_attempts: number; accuracy_percent: number }
  tests: { tests_taken: number; most_recent_score: number | null; highest_score: number | null }
  recent_attempts: Attempt[]
}

export interface LeaderboardEntry {
  rank: number
  user_id: number
  username: string
  display_name: string
  level: number
  weekly_xp: number
  is_current_user: boolean
}

export interface Leaderboard {
  week_start: string
  week_end: string
  entries: LeaderboardEntry[]
  me: LeaderboardEntry | null
}

export interface TestSession {
  id: number
  status: 'in_progress' | 'completed'
  total: number
  correct: number
  score: number
  xp_awarded: number
  started_at: string
  finished_at: string | null
  signs: Sign[]
}

export interface TestItemResult {
  sign: Sign
  evaluated: boolean
  correct: boolean
  best_predicted_label: string | null
  best_confidence: number
  votes: number
  attempts: number
}

export interface TestReport extends TestSession {
  evaluated: TestItemResult[]
  not_evaluated: TestItemResult[]
}

export interface TestListItem {
  id: number
  status: 'in_progress' | 'completed'
  total: number
  correct: number
  score: number
  started_at: string
  finished_at: string | null
}

export interface Health {
  status: 'ok' | 'degraded' | 'down'
  database: { status: string }
  vision: { status: string; provider: string; description: string; detail?: string | null }
  text_model: { status: string; model: string; detail?: string | null }
}

// ---- WebSocket events
export interface RawPrediction {
  label: string | null
  confidence: number
  top_k: { label: string; confidence: number }[]
  status: string
  detail: string | null
}

export type RecognitionInput = 'frames' | 'keypoints'

export interface PredictionEvent {
  type: 'prediction'
  input?: RecognitionInput
  raw: RawPrediction
  sign: string | null
  leader: string | null
  votes: number
  confidence: number
  accepted?: boolean
  frame?: number
  max_frames?: number
  frames_dropped?: number
}

export interface PracticeResultEvent {
  type: 'practice_result'
  sign_id: number
  target: string
  predicted: string | null
  confidence: number
  votes: number
  mode: 'lesson' | 'test'
  test_id: number | null
  feedback: string
  correct: boolean
  lesson_completed: boolean
  xp_awarded: number
  streak: number
  streak_increased: boolean
  streak_bonus: number
  level: number
  level_up: boolean
  quests_completed: string[]
}

export interface ReadyEvent {
  type: 'ready'
  provider: string
  description: string
  /** What the recogniser needs: JPEG frames (Ollama llava) or live MediaPipe keypoints (LSTM, mock). */
  input?: RecognitionInput
  config?: {
    input?: RecognitionInput
    predict_every?: number
    window: number
    min_votes: number
    min_confidence: number
    cooldown_seconds: number
    auto_translate_length: number
  }
}

export interface TranslationEvent {
  type: 'translation'
  signs: string[]
  text: string
  model: string
  fallback: boolean
  trigger: 'auto' | 'manual'
}

export interface ErrorEvent {
  type: 'error'
  code: string
  message: string
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type ServerEvent = { type: string; [key: string]: any }

// ---- VisionSign 2.0
export type AssetKind = 'video' | 'animation' | 'image'

export interface Asset {
  id: number
  kind: AssetKind
  url: string
  mime_type: string
  size_bytes: number
  source: string
  license: string
  created_at: string
}

export interface Category {
  id: number
  slug: string
  name: string
  description: string
  sign_count: number
}

export interface VocabItem {
  id: number
  label: string
  gloss: string
  kind: 'word' | 'phrase' | 'letter'
  meaning: string
  category_slug: string | null
  category_name: string | null
  verified: boolean
  recognition_supported: boolean
  has_instructions: boolean
  has_video: boolean
  has_animation: boolean
  has_image: boolean
  is_favorite: boolean
  lesson_id: number | null
}

export interface VocabDetail extends VocabItem {
  aliases: string[]
  how_to: string
  handshape: string
  movement: string
  tips: string
  source: string
  content_license: string
  assets: Asset[]
  updated_at: string | null
}

export interface Paged<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface FingerspellLetter {
  char: string
  sign: VocabItem | null
  handshape: string
  how_to: string
  assets: Asset[]
}

export type TranslationToken =
  | { type: 'sign'; text: string; sign: VocabDetail }
  | { type: 'fingerspell'; text: string; letters: FingerspellLetter[] }
  | { type: 'skipped' | 'unsupported'; text: string; reason: string }

export interface TextToSignResult {
  input: string
  gloss: string
  tokens: TranslationToken[]
  coverage: { sign: number; fingerspell: number; skipped: number; unsupported: number }
  history_id?: number
}

export interface HistoryEntry {
  id: number
  direction: 'text_to_sign' | 'sign_to_text'
  input_text: string
  output_text: string
  details: Record<string, unknown>
  created_at: string
}

export interface Phrase {
  id: number
  text: string
  is_default: boolean
}

export interface ImportResult {
  dry_run: boolean
  created: number
  updated: number
  skipped: number
  errors: { row: number; label: string | null; message: string }[]
}

export interface AdminStats {
  content: {
    total_entries: number
    words: number
    phrases: number
    letters: number
    categories: number
    verified: number
    with_instructions: number
    with_video: number
    with_animation: number
    with_image: number
    with_any_asset: number
    recognition_supported: number
    fingerspelling_letters: number
    missing_any_asset: number
    missing_video: number
    missing_animation: number
    missing_image: number
    lesson_signs: number
  }
  usage: {
    users: number
    learners: number
    admins: number
    active_users: number
    practice_attempts: number
    translations_text_to_sign: number
    translations_sign_to_text: number
  }
}

export interface AdminUserRow {
  id: number
  email: string
  username: string
  display_name: string
  role: 'learner' | 'admin'
  is_active: boolean
  is_verified: boolean
  created_at: string
}

// visionsign-anim/1
export interface AnimHand {
  x: number
  y: number
  shape?: string
  rot?: number
}

export interface AnimKeyframe {
  t: number
  right: AnimHand | null
  left: AnimHand | null
}

export interface Animation {
  format: string
  sign?: string
  schematic?: boolean
  note?: string
  keyframes: AnimKeyframe[]
}
