import { useNavigate } from 'react-router-dom'
import { formatDay } from '../lib/dates'
import { useLanguage } from '../context/LanguageContext'
import PageHeader from '../components/PageHeader'
import '../styles/dashboard-redesign.css'
import api from '../services/api'
import { useCurrency } from '../hooks/useCurrency'
import { FormSkeleton } from '../components/LoadingSkeleton'
import { useState, useEffect } from 'react'

const Profile = () => {
  const [profileData, setProfileData] = useState(null)
  const navigate = useNavigate()
  const { formatCurrency } = useCurrency()
  const { t } = useLanguage()


  useEffect(() => {
    fetchProfile()
  }, [])

  const fetchProfile = async () => {
    try {
      const response = await api.get('/api/profile')
      setProfileData(response.data)
    } catch (error) {
      console.error('Failed to fetch profile:', error)
    }
  }

  if (!profileData) {
    return (
      <>
        <div className="dashboard-content" style={{ padding: '20px' }}>
          <FormSkeleton />
        </div>
      </>
    )
  }

  const details = [
    [t('email'), profileData.email],
    [t('age'), profileData.age],
    [t('occupation'), profileData.occupation],
    [t('monthly_income_label'), profileData.monthly_income > 0 && <span className="private">{formatCurrency(profileData.monthly_income)}</span>],
    [t('member_since'), profileData.profile_created && formatDay(profileData.profile_created)]
  ]

  return (
    <>
      <div className="dashboard-content">
        <PageHeader title={t('profile')}>
          <button className="dash-primary-btn" onClick={() => navigate('/edit_profile')}>
            <i className="fas fa-edit"></i> {t('edit_profile')}
          </button>
        </PageHeader>

        <section className="panel profile-panel">
          <div className="profile-head">
            <span className="profile-photo">
              {profileData.profile_pic ? <img src={profileData.profile_pic} alt="" /> : (profileData.full_name || profileData.username || 'U')[0].toUpperCase()}
            </span>
            <div>
              <h2>{profileData.full_name || profileData.username}</h2>
              <p>@{profileData.username}</p>
            </div>
          </div>
          <dl className="figure-list">
            {details.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value || t('not_set')}</dd></div>)}
          </dl>
        </section>
      </div>
    </>
  )
}

export default Profile
