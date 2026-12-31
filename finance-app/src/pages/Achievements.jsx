import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import '../styles/dashboard-redesign.css'
import api from '../services/api'
import { useToast } from '../components/Toast'
import { DashboardSkeleton } from '../components/LoadingSkeleton'
import { useLanguage } from '../context/LanguageContext'
import { formatDay } from '../lib/dates'

const Achievements = () => {
    const [badges, setBadges] = useState([])
    const [loading, setLoading] = useState(true)
    const [newlyAwarded, setNewlyAwarded] = useState([])
    const { showToast } = useToast()
    const { t } = useLanguage()

    useEffect(() => {
        fetchBadges()
    }, [])

    const fetchBadges = async () => {
        try {
            const response = await api.get('/api/badges')
            if (response.data.success) {
                setBadges(response.data.badges)

                // If the user just earned new badges during this sync, let them know!
                if (response.data.newly_awarded && response.data.newly_awarded.length > 0) {
                    setNewlyAwarded(response.data.newly_awarded)
                    response.data.newly_awarded.forEach(badgeKey => {
                        const earnedBadge = response.data.badges.find(b => b.key === badgeKey)
                        if (earnedBadge) {
                            showToast(t('🎉 Achievement Unlocked: {0}!', [earnedBadge.name]), 'success')
                        }
                    })
                }
            }
        } catch (error) {
            console.error('Failed to fetch badges:', error)
            showToast('Failed to load achievements', 'error')
        } finally {
            setLoading(false)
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

    const earnedCount = badges.filter(b => b.earned).length;

    return (
        <>
            <div className="dashboard-content achievements-page">
                <PageHeader title={t('achievements')} subtitle={`${earnedCount} / ${badges.length} ${t('unlocked')}`} />

                <section className="panel badge-grid">
                    {badges.map((badge) => (
                        <div key={badge.key} className={`badge-item ${badge.earned ? 'earned' : ''}`}>
                            <span className="badge-medal" aria-hidden="true"><i className={badge.earned ? badge.icon : 'fas fa-lock'}></i></span>
                            <div>
                                <h2>{t(badge.name)}</h2>
                                <p>{t(badge.description)}</p>
                                <small>{badge.earned ? `${t('earned_on')} ${formatDay(badge.earned_at)}` : t('not_earned')}</small>
                            </div>
                        </div>
                    ))}
                </section>
            </div>
        </>
    )
}

export default Achievements
