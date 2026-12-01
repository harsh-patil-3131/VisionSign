import { Check, Lock, Play, User } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useApi } from '../hooks/useApi'
import type { LessonState, LessonSummary, Unit } from '../lib/types'
import { ErrorBox, PageHeader, PageLoader, ProgressBar } from '../components/ui'

// Figure 4.2: locked (padlock), available (play), in progress (person), completed (checkmark)
const STATE_STYLE: Record<LessonState, { icon: typeof Lock; circle: string; label: string }> = {
  locked: { icon: Lock, circle: 'bg-gray-200 border-gray-300 text-ink-300', label: 'Locked' },
  available: { icon: Play, circle: 'bg-brand-500 border-brand-600 text-white', label: 'Available' },
  in_progress: { icon: User, circle: 'bg-sun-500 border-sun-600 text-ink-900', label: 'In progress' },
  completed: { icon: Check, circle: 'bg-leaf-500 border-leaf-600 text-white', label: 'Completed' },
}

function LessonNode({ lesson, index }: { lesson: LessonSummary; index: number }) {
  const s = STATE_STYLE[lesson.state]
  const Icon = s.icon
  const offset = ['md:ml-0', 'md:ml-16', 'md:ml-28', 'md:ml-16', 'md:ml-0'][index % 5]
  const content = (
    <>
      <span className={`flex h-16 w-16 shrink-0 items-center justify-center rounded-full border-b-[6px] ${s.circle}`}>
        <Icon className="h-7 w-7" strokeWidth={3} />
      </span>
      <span>
        <span className="block text-lg font-black">{lesson.title}</span>
        <span className="block text-xs font-extrabold uppercase tracking-wider text-ink-500">
          {s.label} - {lesson.xp_reward} XP
        </span>
      </span>
    </>
  )
  if (lesson.state === 'locked') {
    return (
      <div className={`flex items-center gap-4 opacity-70 ${offset}`} title="Complete the previous lesson to unlock" aria-disabled>
        {content}
      </div>
    )
  }
  return (
    <Link to={`/lessons/${lesson.id}`} className={`flex items-center gap-4 rounded-2xl transition hover:scale-[1.02] focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-200 ${offset}`}>
      {content}
    </Link>
  )
}

export default function LearnPage() {
  const { data, loading, error, reload } = useApi<Unit[]>('/api/units')
  if (loading && !data) return <PageLoader />
  if (error) return <ErrorBox message={error.message} onRetry={reload} />
  return (
    <div>
      <PageHeader title="Learning roadmap" subtitle="Complete each lesson to unlock the next one." />
      <div className="space-y-8">
        {data?.map((unit) => (
          <section key={unit.id} className="card overflow-hidden">
            <div className={`p-5 ${unit.state === 'locked' ? 'bg-gray-400' : unit.state === 'completed' ? 'bg-leaf-500' : 'bg-brand-500'} text-white`}>
              <p className="text-xs font-extrabold uppercase tracking-wider opacity-90">Unit {unit.order}</p>
              <h2 className="text-2xl font-black">{unit.title}</h2>
              <p className="font-semibold opacity-90">{unit.description}</p>
              <div className="mt-3 flex items-center gap-3">
                <div className="flex-1 [&>div]:bg-white/30">
                  <ProgressBar value={unit.progress_percent} color="bg-white" label={`${unit.title} progress`} />
                </div>
                <span className="text-sm font-black">
                  {unit.completed_lessons}/{unit.total_lessons}
                </span>
              </div>
            </div>
            <div className="flex flex-col gap-5 p-6">
              {unit.lessons.map((lesson, i) => (
                <LessonNode key={lesson.id} lesson={lesson} index={i} />
              ))}
            </div>
          </section>
        ))}
      </div>
    </div>
  )
}
