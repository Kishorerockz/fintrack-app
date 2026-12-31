import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import api from '../services/api'
import { useToast } from './Toast'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'
import { refreshMoney } from '../lib/queryClient'

/** Who is in the workspace. The owner can rename or delete it and remove people, everyone else can leave. */
const WorkspaceMembers = ({ workspace }) => {
    const { user } = useAuth()
    const { t } = useLanguage()
    const { showToast } = useToast()
    const navigate = useNavigate()
    const queryClient = useQueryClient()
    const [people, setPeople] = useState({ members: [], pending: [] })
    const [name, setName] = useState(workspace.name)
    const url = `/api/workspaces/${workspace.id}`

    const load = useCallback(() => (
        api.get(`${url}/members`)
            .then(({ data }) => setPeople({ members: data.members, pending: data.pending || [] }))
            .catch(() => showToast('Failed to load the members', 'error'))
    ), [url, showToast])

    useEffect(() => { load() }, [load])

    /** Returns true if it worked */
    const change = async (request) => {
        try {
            const { data } = await request()
            showToast(data.message, 'success')
            return true
        } catch (error) {
            showToast(error.response?.data?.message || 'Something went wrong. Please try again.', 'error')
            return false
        }
    }

    const rename = async (e) => {
        e.preventDefault()
        if (await change(() => api.put(url, { name }))) refreshMoney(queryClient)
    }

    const remove = async (person, question) => {
        if (!window.confirm(question)) return
        if (await change(() => api.delete(`${url}/members/${person.id}`))) {
            load()
            refreshMoney(queryClient)
        }
    }

    const leaveOrDelete = async (question, request) => {
        if (!window.confirm(question)) return
        if (await change(request)) {
            navigate('/shared-workspaces', { replace: true })
            queryClient.removeQueries({ queryKey: ['workspaceExpenses'] })
            refreshMoney(queryClient)
        }
    }

    return (
        <section className="panel record-list">
            <h2>{t('members')}</h2>
            {people.members.map(member => (
                <div className="record-row" key={member.id}>
                    <div className="record-text">
                        <strong>{member.username}{member.id === user?.id && ` (${t('you').toLowerCase()})`}</strong>
                        <span>{member.role === 'owner' ? t('owner') : t('member')}</span>
                    </div>
                    {workspace.is_owner && member.role !== 'owner' && (
                        <button className="btn-quiet" onClick={() => remove(member, `Remove ${member.username}? They keep their own expenses, but nobody here will see them any more.`)}>
                            {t('remove')}
                        </button>
                    )}
                </div>
            ))}
            {people.pending.map(person => (
                <div className="record-row" key={person.id}>
                    <div className="record-text">
                        <strong>{person.username}</strong>
                        <span>{t('invited')}</span>
                    </div>
                    <button className="btn-quiet" onClick={() => remove(person, `Cancel the invitation for ${person.username}?`)}>
                        {t('cancel_invitation')}
                    </button>
                </div>
            ))}
            {workspace.is_owner ? (
                <form className="workspace-manage" onSubmit={rename}>
                    <input
                        type="text" className="form-control" aria-label={t('workspace_name')} maxLength={100} required
                        value={name} onChange={(e) => setName(e.target.value)}
                    />
                    <button type="submit" className="dash-secondary-btn" disabled={!name.trim() || name.trim() === workspace.name}>{t('rename')}</button>
                    <button
                        type="button" className="btn-quiet danger"
                        onClick={() => leaveOrDelete(
                            `Delete "${workspace.name}"? Everyone keeps the expenses they added, as personal expenses.`,
                            () => api.delete(url))}
                    >
                        {t('delete_workspace')}
                    </button>
                </form>
            ) : (
                <div className="workspace-manage">
                    <button
                        className="btn-quiet danger"
                        onClick={() => leaveOrDelete(
                            `Leave "${workspace.name}"? Your expenses stay yours, but nobody here will see them any more.`,
                            () => api.delete(`${url}/members/${user.id}`))}
                    >
                        {t('leave_workspace')}
                    </button>
                </div>
            )}
        </section>
    )
}

export default WorkspaceMembers
