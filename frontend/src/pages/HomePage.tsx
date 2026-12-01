import { ArrowRight, BookMarked, BookOpen, Camera, CheckCircle2, Circle, Flame, Languages, MessagesSquare, Star, Target, Trophy } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useApi } from '../hooks/useApi'
import type { HomeSummary, Quest } from '../lib/types'
import { ErrorBox, PageLoader, ProgressBar, StatCard } from '../components/ui'
import LandingPage from './LandingPage'

export function QuestList({ quests }: { quests: Quest[] }) {
  return (
    <ul className="space-y-3">
      {quests.map((q) => (
        <li key={q.id} className="flex items-center gap-3">
          {q.completed ? <CheckCircle2 className="h-6 w-6 shrink-0 text-leaf-500" /> : <Circle className="h-6 w-6 shrink-0 text-ink-300" />}
          <div className="flex-1">
            <div className="flex justify-between text-sm font-extrabold">
              <span className={q.completed ? 'text-ink-500 line-through' : ''}>{q.title}</span>
              <span className="text-sun-600">+{q.xp_reward} XP</span>
            </div>
            <ProgressBar value={(100 * q.progress) / q.target} color={q.completed ? 'bg-leaf-500' : 'bg-sun-500'} label={q.title} />
            <p className="mt-0.5 text-xs font-bold text-ink-500">
              {q.progress} / {q.target}
            </p>
          </div>
        </li>
      ))}
    </ul>
  )
}

function Dashboard() {
  const { data, loading, error, reload } = useApi<HomeSummary>('/api/progress/summary')
  if (loading && !data) return <PageLoader />
  if (error) return <ErrorBox message={error.message} onRetry={reload} />
  if (!data) return null
  const { stats, continue_learning: cl } = data
  const levelPct = (100 * stats.xp_into_level) / stats.xp_for_next_level

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-black sm:text-4xl">
          Welcome back, <span className="text-brand-500">{data.display_name}</span>!
        </h1>
        <p className="mt-1 font-semibold text-ink-500">Ready to continue mastering American Sign Language?</p>
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        <div className="card flex flex-col p-6">
          <p className="eyebrow text-brand-500">
            <BookOpen className="h-4 w-4" /> Continue learning
          </p>
          <h2 className="mt-2 text-2xl font-black">{cl.unit_title}</h2>
          <p className="mt-1 font-semibold text-ink-500">{cl.unit_description}</p>
          <div className="mt-5 flex justify-between text-xs font-extrabold uppercase tracking-wider text-ink-500">
            <span>Unit progress</span>
            <span>{cl.unit_progress_percent}%</span>
          </div>
          <div className="mt-2">
            <ProgressBar value={cl.unit_progress_percent} label="Unit progress" />
          </div>
          <div className="mt-auto pt-6">
            {cl.all_completed ? (
              <Link to="/tests" className="btn btn-success w-full">
                All lessons done - take a test <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <Link to={cl.next_lesson_id ? `/lessons/${cl.next_lesson_id}` : '/learn'} className="btn btn-primary w-full">
                Continue {cl.next_lesson_title ? `- ${cl.next_lesson_title}` : ''} <ArrowRight className="h-4 w-4" />
              </Link>
            )}
          </div>
        </div>

        <div className="card flex flex-col p-6">
          <p className="eyebrow text-sun-600">
            <Camera className="h-4 w-4" /> Real-time translation
          </p>
          <h2 className="mt-2 text-2xl font-black">ASL Live Camera</h2>
          <p className="mt-1 font-semibold text-ink-500">Translate your sign language gestures into text using computer vision.</p>
          <div className="mt-5 flex flex-1 flex-col items-center justify-center rounded-2xl border-2 border-dashed border-line bg-canvas p-6 text-center">
            <Camera className="h-8 w-8 text-brand-500" />
            <p className="mt-2 text-xs font-extrabold uppercase tracking-wider text-ink-500">Live camera ready</p>
          </div>
          <div className="pt-6">
            <Link to="/translate" className="btn btn-sun w-full">
              Start translating <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </div>

      <section className="grid gap-3 sm:grid-cols-3" aria-label="Tools">
        {[
          { to: '/text-to-sign', icon: Languages, title: 'Text to Sign', text: 'Type or speak English and see the signs.' },
          { to: '/communicate', icon: MessagesSquare, title: 'Communication Mode', text: 'A two-way conversation screen.' },
          { to: '/dictionary', icon: BookMarked, title: 'Dictionary', text: 'Search signs by word or category.' },
        ].map(({ to, icon: Icon, title, text }) => (
          <Link key={to} to={to} className="card flex items-center gap-3 p-4 transition hover:border-brand-200">
            <Icon className="h-8 w-8 shrink-0 text-brand-500" />
            <span>
              <span className="block font-black">{title}</span>
              <span className="block text-sm font-semibold text-ink-500">{text}</span>
            </span>
          </Link>
        ))}
      </section>

      <section>
        <h2 className="mb-4 text-xl font-black">Your Progress</h2>
        <div className="grid gap-4 sm:grid-cols-3">
          <StatCard icon={<Flame className="h-7 w-7 text-flame-500" />} tint="bg-flame-100" label="Streak" value={`${stats.current_streak} ${stats.current_streak === 1 ? 'day' : 'days'}`} />
          <StatCard icon={<Star className="h-7 w-7 text-sun-500" />} tint="bg-sun-100" label="Total XP" value={`${stats.total_xp} XP`} />
          <StatCard icon={<Trophy className="h-7 w-7 text-brand-500" />} tint="bg-brand-100" label="League rank" value={stats.weekly_rank ? `#${stats.weekly_rank} Weekly` : 'Unranked'} />
        </div>
      </section>

      <div className="grid gap-5 md:grid-cols-2">
        <div className="card p-6">
          <p className="eyebrow text-brand-500">Level {stats.level}</p>
          <div className="mt-3">
            <ProgressBar value={levelPct} label="Level progress" />
          </div>
          <p className="mt-2 text-sm font-bold text-ink-500">
            {stats.xp_into_level} / {stats.xp_for_next_level} XP to level {stats.level + 1}
          </p>
          <p className="mt-4 text-sm font-bold text-ink-500">
            {stats.lessons_completed} of {stats.total_lessons} lessons completed - {stats.weekly_xp} XP this week
          </p>
        </div>
        <div className="card p-6">
          <p className="eyebrow mb-4 text-purple-600">
            <Target className="h-4 w-4" /> Daily quests
          </p>
          <QuestList quests={data.quests} />
        </div>
      </div>
    </div>
  )
}

export default function HomePage() {
  const { user } = useAuth()
  return user ? <Dashboard /> : <LandingPage />
}
