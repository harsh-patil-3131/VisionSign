import { AlertTriangle } from 'lucide-react'
import { Component, type ErrorInfo, type ReactNode } from 'react'

interface State {
  error: Error | null
}

/**
 * Catches rendering errors in a page so one broken component shows a message instead of a blank screen.
 * `resetKey` (the current URL) clears the error when the user navigates elsewhere.
 */
export default class ErrorBoundary extends Component<{ children: ReactNode; resetKey?: string }, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Page error:', error, info.componentStack)
  }

  componentDidUpdate(prev: { resetKey?: string }) {
    if (this.state.error && prev.resetKey !== this.props.resetKey) this.setState({ error: null })
  }

  render() {
    if (!this.state.error) return this.props.children
    return (
      <div role="alert" className="card mx-auto max-w-md p-8 text-center">
        <AlertTriangle className="mx-auto h-10 w-10 text-red-500" />
        <p className="mt-3 text-xl font-black">Something went wrong on this page</p>
        <p className="mt-1 text-sm font-semibold text-ink-500">Try again, or go back to another page.</p>
        <button type="button" className="btn btn-primary mt-6" onClick={() => this.setState({ error: null })}>
          Try again
        </button>
      </div>
    )
  }
}
