import { BookOpen, Camera, Flame, Trophy } from 'lucide-react'
import { Link } from 'react-router-dom'

const FEATURES = [
  { icon: BookOpen, title: 'Learning roadmap', text: '3 units, 15 lessons and 15 everyday ASL signs, unlocked one step at a time.', tint: 'bg-brand-50 text-brand-500' },
  { icon: Camera, title: 'Webcam feedback', text: 'Sign in front of your camera and get instant feedback with a confidence score.', tint: 'bg-sun-100 text-sun-600' },
  { icon: Flame, title: 'Streaks & quests', text: 'Earn XP, keep your daily streak alive and complete daily quests.', tint: 'bg-flame-100 text-flame-500' },
  { icon: Trophy, title: 'Weekly leaderboard', text: 'Compete with other learners on the weekly XP ranking.', tint: 'bg-purple-100 text-purple-600' },
]

export default function LandingPage() {
  return (
    <div className="space-y-12">
      <section className="grid items-center gap-8 md:grid-cols-2">
        <div>
          <p className="eyebrow text-brand-500">American Sign Language</p>
          <h1 className="mt-2 text-4xl font-black leading-tight text-ink-900 sm:text-5xl">
            Learn ASL with <span className="text-brand-500">real-time</span> feedback.
          </h1>
          <p className="mt-4 text-lg font-semibold text-ink-500">
            VisionSign combines a gamified learning path with live sign-to-text translation from your webcam.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link to="/register" className="btn btn-primary">
              Get started
            </Link>
            <Link to="/login" className="btn btn-ghost">
              I already have an account
            </Link>
          </div>
        </div>
        <div className="card flex flex-col items-center gap-4 p-8 text-center">
          <div className="flex h-24 w-24 items-center justify-center rounded-3xl border-b-8 border-brand-600 bg-brand-500 text-5xl font-black text-white">V</div>
          <p className="text-xl font-black">HELLO + FRIEND</p>
          <p className="rounded-2xl bg-brand-50 px-4 py-2 font-bold text-brand-700">"Hello, my friend."</p>
          <p className="text-xs font-semibold text-ink-500">Signs are recognised, smoothed and turned into an English sentence.</p>
        </div>
      </section>
      <section className="grid gap-4 sm:grid-cols-2">
        {FEATURES.map(({ icon: Icon, title, text, tint }) => (
          <div key={title} className="card flex gap-4 p-5">
            <div className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl ${tint}`}>
              <Icon className="h-6 w-6" />
            </div>
            <div>
              <h2 className="text-lg font-black">{title}</h2>
              <p className="font-semibold text-ink-500">{text}</p>
            </div>
          </div>
        ))}
      </section>
    </div>
  )
}
