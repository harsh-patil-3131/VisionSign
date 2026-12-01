import { ArrowLeft, ArrowRight, Lock } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import PracticeChecker from '../components/PracticeChecker'
import SignInstructions from '../components/SignCard'
import { ErrorBox, PageLoader } from '../components/ui'
import { ApiError, api } from '../lib/api'
import type { LessonDetail, PracticeResultEvent } from '../lib/types'

export default function LessonPage() {
  const { id } = useParams()
  const lessonId = Number(id)
  const [lesson, setLesson] = useState<LessonDetail | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      let detail = await api.get<LessonDetail>(`/api/lessons/${lessonId}`)
      // Opening an available lesson starts it (available -> in progress, Figure 4.2)
      if (detail.state === 'available') detail = await api.post<LessonDetail>(`/api/lessons/${lessonId}/start`)
      setLesson(detail)
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(0, 'unknown', 'Could not load the lesson'))
    } finally {
      setLoading(false)
    }
  }, [lessonId])

  useEffect(() => {
    if (Number.isFinite(lessonId)) load()
  }, [lessonId, load])

  const onResult = useCallback(
    (r: PracticeResultEvent) => {
      if (r.correct) {
        api.get<LessonDetail>(`/api/lessons/${lessonId}`).then(setLesson).catch(() => undefined)
      }
    },
    [lessonId],
  )

  if (!Number.isFinite(lessonId)) return <ErrorBox message="Invalid lesson" />
  if (loading && !lesson) return <PageLoader />
  if (error) {
    if (error.code === 'lesson_locked') {
      return (
        <div className="card mx-auto max-w-md p-8 text-center">
          <Lock className="mx-auto h-12 w-12 text-ink-300" />
          <h1 className="mt-3 text-2xl font-black">Lesson locked</h1>
          <p className="mt-1 font-semibold text-ink-500">{error.message}</p>
          <Link to="/learn" className="btn btn-primary mt-6">
            Back to roadmap
          </Link>
        </div>
      )
    }
    return <ErrorBox message={error.message} onRetry={load} />
  }
  if (!lesson) return null
  const sign = lesson.signs[0]

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-3">
        <Link to="/learn" className="flex items-center gap-1 font-extrabold text-ink-500 hover:text-ink-900">
          <ArrowLeft className="h-5 w-5" /> Roadmap
        </Link>
        <span className="text-xs font-extrabold uppercase tracking-wider text-ink-500">
          {lesson.unit_title} - Lesson {lesson.order}
        </span>
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_1.3fr] [&>*]:min-w-0">
        <div className="card h-fit p-6">
          {sign ? <SignInstructions sign={sign} /> : <p>No sign in this lesson.</p>}
          <div className="mt-6 grid grid-cols-3 gap-2 text-center">
            <div className="rounded-2xl bg-gray-50 p-3">
              <p className="text-xl font-black">{lesson.attempts}</p>
              <p className="text-[10px] font-extrabold uppercase tracking-wider text-ink-500">Attempts</p>
            </div>
            <div className="rounded-2xl bg-gray-50 p-3">
              <p className="text-xl font-black">{lesson.correct_attempts}</p>
              <p className="text-[10px] font-extrabold uppercase tracking-wider text-ink-500">Correct</p>
            </div>
            <div className="rounded-2xl bg-gray-50 p-3">
              <p className="text-xl font-black">{Math.round(lesson.best_confidence * 100)}%</p>
              <p className="text-[10px] font-extrabold uppercase tracking-wider text-ink-500">Best</p>
            </div>
          </div>
          {lesson.state === 'completed' && (
            <div className="mt-6 rounded-2xl bg-green-50 p-4 text-center font-extrabold text-green-700">
              Lesson completed!
              {lesson.next_lesson_id ? (
                <Link to={`/lessons/${lesson.next_lesson_id}`} className="btn btn-success mt-3 w-full">
                  Next lesson <ArrowRight className="h-4 w-4" />
                </Link>
              ) : (
                <Link to="/tests" className="btn btn-success mt-3 w-full">
                  Take a sign test <ArrowRight className="h-4 w-4" />
                </Link>
              )}
            </div>
          )}
        </div>
        <div className="card p-6">{sign && <PracticeChecker sign={sign} mode="lesson" onResult={onResult} />}</div>
      </div>
    </div>
  )
}
