import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import RecordRow from '../components/RecordRow'
import { categoryIcon } from '../lib/categories'
import PageHeader from '../components/PageHeader'
import EmptyState from '../components/EmptyState'
import WorkspaceMembers from '../components/WorkspaceMembers'
import { ListSkeleton } from '../components/LoadingSkeleton'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { useWorkspaceExpenses } from '../hooks/useApi'
import { formatDay } from '../lib/dates'
import '../styles/dashboard-redesign.css'

const WorkspaceExpenses = () => {
    const { id } = useParams()
    const navigate = useNavigate()
    const { t } = useLanguage()
    const { formatCurrency } = useCurrency()
    const { data, isLoading, isError } = useWorkspaceExpenses(id)
    const [showMembers, setShowMembers] = useState(false)

    const renderContent = () => {
        if (isLoading) return <div className="glass-card" style={{ padding: '24px' }}><ListSkeleton items={5} /></div>
        if (isError) {
            return (
                <EmptyState
                    icon="fas fa-users"
                    title="Workspace not available"
                    description="It may not exist, or you may not be a member."
                />
            )
        }

        return (
            <>
                <section className="panel">
                    <div className="panel-header">
                        <h2>{t('Total shared')}</h2>
                        <strong className="private">{formatCurrency(data.total)}</strong>
                    </div>
                    <dl className="figure-list">
                        {data.members.map(member => <div key={member.id}><dt>{member.name}</dt><dd className="private">{formatCurrency(member.total)}</dd></div>)}
                    </dl>
                </section>

                {data.expenses.length === 0 ? (
                    <EmptyState
                        icon="fas fa-receipt"
                        title="No shared expenses yet"
                        description="Add an expense here, or choose this workspace under “Share with” when you add or edit one."
                    />
                ) : (
                    <section className="panel record-list">
                        {data.expenses.map(expense => (
                            <RecordRow
                                key={expense.id}
                                icon={categoryIcon(expense.category)}
                                title={expense.note || expense.category}
                                detail={`${expense.is_mine ? 'You' : expense.added_by}, ${formatDay(expense.date)}`}
                                amount={formatCurrency(expense.amount)}
                                onEdit={expense.is_mine ? () => navigate(`/edit_expense/${expense.id}`) : undefined}
                            />
                        ))}
                    </section>
                )}
            </>
        )
    }

    return (
        <>
            <div className="dashboard-content">
                <PageHeader title={data?.workspace.name || t('shared_workspaces')} subtitle="Only expenses shared with this workspace appear here">
                    {data && (
                        <button className="dash-secondary-btn" onClick={() => setShowMembers(!showMembers)} aria-expanded={showMembers}>
                            <i className="fas fa-users-gear"></i> {t('members')}
                        </button>
                    )}
                    {data && (
                        <button className="dash-primary-btn" onClick={() => navigate(`/add_expense?workspace=${id}`)}>
                            <i className="fas fa-plus"></i> {t('add_expense')}
                        </button>
                    )}
                </PageHeader>
                {data && showMembers && <WorkspaceMembers workspace={data.workspace} />}
                {renderContent()}
            </div>
        </>
    )
}

export default WorkspaceExpenses
