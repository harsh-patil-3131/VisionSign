import { Crown, Medal, Trophy } from 'lucide-react'
import { ErrorBox, PageHeader, PageLoader } from '../components/ui'
import { useApi } from '../hooks/useApi'
import type { Leaderboard, LeaderboardEntry } from '../lib/types'

// week_end is exclusive (next Monday 00:00), so step back 1 ms to show Sunday
const fmt = (iso: string, exclusive = false) =>
  new Date(new Date(iso + 'Z').getTime() - (exclusive ? 1 : 0)).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })

function RankBadge({ rank }: { rank: number }) {
  if (rank === 1) return <Crown className="h-7 w-7 text-sun-500" aria-label="Rank 1" />
  if (rank === 2) return <Medal className="h-7 w-7 text-gray-400" aria-label="Rank 2" />
  if (rank === 3) return <Medal className="h-7 w-7 text-amber-700" aria-label="Rank 3" />
  return <span className="w-7 text-center text-lg font-black text-ink-500">{rank > 0 ? rank : '-'}</span>
}

function Row({ e }: { e: LeaderboardEntry }) {
  return (
    <li className={`flex items-center gap-4 px-5 py-3 ${e.is_current_user ? 'bg-brand-50' : ''}`}>
      <RankBadge rank={e.rank} />
      <span className="flex h-10 w-10 items-center justify-center rounded-full bg-brand-500 font-black text-white">{e.display_name.slice(0, 1).toUpperCase()}</span>
      <div className="min-w-0 flex-1">
        <p className="truncate font-black">
          {e.display_name} {e.is_current_user && <span className="text-xs font-extrabold text-brand-500">(you)</span>}
        </p>
        <p className="text-xs font-bold text-ink-500">
          @{e.username} - Level {e.level}
        </p>
      </div>
      <span className="font-black text-ink-700">{e.weekly_xp} XP</span>
    </li>
  )
}

export default function LeaderboardPage() {
  const { data, loading, error, reload } = useApi<Leaderboard>('/api/leaderboard/weekly')
  if (loading && !data) return <PageLoader />
  if (error) return <ErrorBox message={error.message} onRetry={reload} />
  if (!data) return null
  const meListed = data.entries.some((e) => e.is_current_user)
  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title="Weekly leaderboard" subtitle={`Ranked by XP earned ${fmt(data.week_start)} - ${fmt(data.week_end, true)}. Resets every Monday.`} />
      <div className="card overflow-hidden">
        {data.entries.length === 0 ? (
          <div className="p-10 text-center">
            <Trophy className="mx-auto h-12 w-12 text-ink-300" />
            <p className="mt-2 font-bold text-ink-500">No XP earned this week yet. Complete a lesson to take the lead!</p>
          </div>
        ) : (
          <ol className="divide-y-2 divide-line">
            {data.entries.map((e) => (
              <Row key={e.user_id} e={e} />
            ))}
          </ol>
        )}
      </div>
      {data.me && !meListed && (
        <div className="card mt-4 overflow-hidden">
          <ol>
            <Row e={data.me} />
          </ol>
          {data.me.weekly_xp === 0 && <p className="px-5 pb-3 text-sm font-semibold text-ink-500">Earn XP this week to join the ranking.</p>}
        </div>
      )}
    </div>
  )
}
