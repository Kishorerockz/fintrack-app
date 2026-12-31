import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import PageHeader from '../components/PageHeader'
import EmptyState from '../components/EmptyState'
import RecordForm from '../components/RecordForm'
import RecordRow from '../components/RecordRow'
import api from '../services/api'
import { useToast } from '../components/Toast'
import { DashboardSkeleton } from '../components/LoadingSkeleton'
import { useLanguage } from '../context/LanguageContext'

const SharedWorkspaces = () => {
    const [workspaces, setWorkspaces] = useState([])
    const [invitations, setInvitations] = useState([])
    const [loading, setLoading] = useState(true)
    const [showCreate, setShowCreate] = useState(false)
    const [invitingTo, setInvitingTo] = useState(null)
    const { showToast } = useToast()
    const { t } = useLanguage()
    const queryClient = useQueryClient()

    // Reload this page and the workspace list used by the menu and the expense forms
    const refreshWorkspaces = () => {
        fetchData()
        queryClient.invalidateQueries({ queryKey: ['workspaces'] })
    }

    useEffect(() => {
        fetchData()
    }, [])

    const fetchData = async () => {
        try {
            const [wsRes, invRes] = await Promise.allSettled([
                api.get('/api/workspaces'),
                api.get('/api/workspaces/invitations')
            ])

            if (wsRes.status === 'fulfilled' && wsRes.value.data.success) {
                setWorkspaces(wsRes.value.data.workspaces)
            }
            if (invRes.status === 'fulfilled' && invRes.value.data.success) {
                setInvitations(invRes.value.data.invitations)
            }
        } catch (error) {
            showToast('Failed to load workspaces', 'error')
        } finally {
            setLoading(false)
        }
    }

    const handleCreate = async ({ name }) => {
        await api.post('/api/workspaces', { name })
        showToast('Workspace created', 'success')
        refreshWorkspaces()
    }

    const handleInvite = async ({ identifier }) => {
        await api.post(`/api/workspaces/${invitingTo.id}/invite`, { identifier })
        showToast('Invitation sent', 'success')
    }

    const handleAcceptInvitation = async (workspaceId) => {
        try {
            const response = await api.post(`/api/workspaces/${workspaceId}/accept`)
            if (response.data.success) {
                showToast('Invitation accepted! You are now a member.', 'success')
                refreshWorkspaces()
            }
        } catch (error) {
            showToast(error.response?.data?.message || 'Failed to accept invitation', 'error')
        }
    }

    const handleDeclineInvitation = async (workspaceId) => {
        try {
            const response = await api.post(`/api/workspaces/${workspaceId}/decline`)
            if (response.data.success) {
                showToast('Invitation declined.', 'info')
                fetchData()
            }
        } catch (error) {
            showToast(error.response?.data?.message || 'Failed to decline invitation', 'error')
        }
    }

    if (loading) {
        return (
            <>
                <div className="dashboard-content" style={{ padding: '20px' }}>
                    <DashboardSkeleton />
                </div>
            </>
        )
    }

    return (
        <>
            <div className="dashboard-content">
                <PageHeader title={t('shared_workspaces')} subtitle="Track expenses with family or friends. Members only see what you choose to share.">
                    {!showCreate && (
                        <button className="dash-primary-btn" onClick={() => setShowCreate(true)}>
                            <i className="fas fa-plus"></i> {t('new_workspace')}
                        </button>
                    )}
                </PageHeader>

                {invitations.length > 0 && (
                    <section className="panel record-list">
                        <h2>{t('pending_invitations')}</h2>
                        {invitations.map(inv => (
                            <RecordRow
                                key={inv.workspace_id}
                                icon="fa-envelope"
                                title={inv.workspace_name}
                                detail={`Invited by ${inv.invited_by || 'a member'}`}
                                action={(
                                    <>
                                        <button className="dash-primary-btn" onClick={() => handleAcceptInvitation(inv.workspace_id)}>{t('accept')}</button>
                                        <button className="btn-quiet" onClick={() => handleDeclineInvitation(inv.workspace_id)}>{t('decline')}</button>
                                    </>
                                )}
                            />
                        ))}
                    </section>
                )}

                {showCreate && (
                    <RecordForm
                        title={t('new_workspace')}
                        saveLabel={t('create')}
                        fields={[{ name: 'name', label: t('workspace_name'), type: 'text', required: true, maxLength: 100, placeholder: 'Family, Goa trip...', autoFocus: true }]}
                        initial={{ name: '' }}
                        onSave={handleCreate}
                        onClose={() => setShowCreate(false)}
                    />
                )}

                {invitingTo && (
                    <RecordForm
                        key={invitingTo.id}
                        title={`${t('invite')}: ${invitingTo.name}`}
                        saveLabel={t('invite')}
                        fields={[{ name: 'identifier', label: 'Username or email', type: 'text', required: true, autoFocus: true }]}
                        initial={{ identifier: '' }}
                        onSave={handleInvite}
                        onClose={() => setInvitingTo(null)}
                    />
                )}

                {workspaces.length > 0 ? (
                    <section className="panel record-list">
                        {workspaces.map(workspace => (
                            <RecordRow
                                key={workspace.id}
                                icon="fa-users"
                                title={<Link to={`/shared-workspaces/${workspace.id}`}>{workspace.name}</Link>}
                                detail={t(workspace.is_owner ? 'owner' : 'member')}
                                action={(
                                    <>
                                        {workspace.is_owner && (
                                            <button className="btn-quiet" onClick={() => setInvitingTo(workspace)} aria-label={`${t('invite')}: ${workspace.name}`}>
                                                <i className="fas fa-user-plus" aria-hidden="true"></i> {t('invite')}
                                            </button>
                                        )}
                                        <Link className="btn-quiet" to={`/shared-workspaces/${workspace.id}`} aria-label={`${t('open_page')} ${workspace.name}`}>{t('open_page')}</Link>
                                    </>
                                )}
                            />
                        ))}
                    </section>
                ) : invitations.length === 0 && !showCreate && (
                    <EmptyState icon="fas fa-users" title="No shared workspaces yet" description="Create one for your family, flat or trip, invite the others, and add expenses together."
                        actionLabel={t('create_first_workspace')} onAction={() => setShowCreate(true)} />
                )}
            </div>
        </>
    )
}

export default SharedWorkspaces
