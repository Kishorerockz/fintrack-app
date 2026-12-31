import { Suspense, memo, useCallback, useEffect, useRef, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import DashboardSidebar from './DashboardSidebar'
import EmptyState from './EmptyState'
import ErrorBoundary from './ErrorBoundary'
import NotificationsPanel from './NotificationsPanel'
import TopBar from './TopBar'
import { DashboardSkeleton } from './LoadingSkeleton'
import { useScrollMemory } from '../hooks/useScrollMemory'
import { usePullToRefresh } from '../hooks/usePullToRefresh'
import { forgetProblems, useLoadProblem } from '../lib/loadProblems'
import '../styles/PullToRefresh.css'
import '../styles/layout.css'
import '../styles/app-shell.css'
import { useLanguage } from '../context/LanguageContext'
import { pageMove } from '../navigation'

const MemoizedSidebar = memo(DashboardSidebar)

const PageProblem = ({ description, onRetry }) => (
    <div className="dashboard-content page-problem" role="alert">
        <EmptyState icon="fas fa-triangle-exclamation" title="Could not load this page" description={description} actionLabel="Try again" onAction={onRetry} />
    </div>
)

const MainLayout = () => {
    const { t } = useLanguage()
    const [attempt, setAttempt] = useState(0)
    const { pathname } = useLocation()
    const queryClient = useQueryClient()
    const hasProblem = useLoadProblem()

    // Which side the page slides in from
    const trail = useRef({ pathname: null, move: 'none' })
    if (trail.current.pathname !== pathname) trail.current = { pathname, move: pageMove(trail.current.pathname, pathname) }

    const handleRefresh = useCallback(async () => {
        await queryClient.refetchQueries({ type: 'active' })
    }, [queryClient])

    const { pullProgress, isRefreshing } = usePullToRefresh(handleRefresh)

    useScrollMemory()
    useEffect(() => forgetProblems, [pathname]) // They belong to the page that was open

    const retry = () => {
        forgetProblems()
        queryClient.removeQueries({ predicate: ({ state, queryKey }) => state.status === 'error' && queryKey[0] !== 'auth' })
        setAttempt(count => count + 1) // Opens the page afresh, so it loads everything again
    }

    return (
        <div className="dashboard-layout">
            {(pullProgress > 0 || isRefreshing) && (
                <div
                    className={`ptr-indicator${isRefreshing ? ' ptr-refreshing' : ''}`}
                    style={{ opacity: isRefreshing ? 1 : pullProgress }}
                >
                    <i className="fas fa-sync-alt"></i>
                    <span>{isRefreshing ? t('Refreshing...') : t('Release to refresh')}</span>
                </div>
            )}
            <MemoizedSidebar />
            <div className={`dashboard-main${hasProblem ? ' has-problem' : ''}`}>
                <TopBar />
                {/* A new key per page. The movement is only CSS: a script that is interrupted would leave the page invisible. */}
                <div key={`${pathname} ${attempt}`} className="page-enter" data-move={trail.current.move}>
                    <ErrorBoundary fallback={<PageProblem description="Something went wrong here. Your data is safe." onRetry={() => window.location.reload()} />}>
                        <Suspense fallback={<div className="page-loader-inner"><DashboardSkeleton /></div>}>
                            <Outlet />
                        </Suspense>
                    </ErrorBoundary>
                </div>
                {hasProblem && <PageProblem description="Your data is safe, but FinTrack can't reach it right now. Check your internet connection and try again." onRetry={retry} />}
            </div>
            <NotificationsPanel />
        </div>
    )
}

export default MainLayout
