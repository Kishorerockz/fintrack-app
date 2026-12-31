import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useLanguage } from '../context/LanguageContext'
import PageHeader from '../components/PageHeader'
import '../styles/dashboard-redesign.css'
import { useToast } from '../components/Toast'
import { useCurrency } from '../hooks/useCurrency'
import api from '../services/api'
import { useAuth } from '../context/AuthContext'

const EditProfile = () => {
  const { user, updateUser } = useAuth()
  const [formData, setFormData] = useState({
    full_name: '',
    email: '',
    age: '',
    occupation: '',
    monthly_income: ''
  })
  const [profilePic, setProfilePic] = useState(null)
  const [previewUrl, setPreviewUrl] = useState(null)
  const fileInputRef = useRef(null)

  const navigate = useNavigate()
  const { showToast } = useToast()
  const { symbol, toInput, toBase } = useCurrency()
  const { t } = useLanguage()
  const [savedIncome, setSavedIncome] = useState('')

  // Runs again once the exchange rate has loaded
  useEffect(() => {
    setFormData(prev => ({ ...prev, monthly_income: toInput(savedIncome) }))
  }, [savedIncome, toInput])

  useEffect(() => {
    fetchProfile()
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl)
    }
  }, [])

  const fetchProfile = async () => {
    try {
      const response = await api.get('/api/profile')
      setFormData({
        full_name: response.data.full_name || '',
        email: response.data.email || '',
        age: response.data.age || '',
        occupation: response.data.occupation || '',
        monthly_income: toInput(response.data.monthly_income || '')
      })
      setSavedIncome(response.data.monthly_income || '')
      if (response.data.profile_pic) {
        setProfilePic(response.data.profile_pic)
      }
    } catch (error) {
      console.error('Failed to fetch profile:', error)
      showToast('Failed to load profile data', 'error')
    }
  }

  const handleFileChange = async (e) => {
    const file = e.target.files[0]
    if (!file) return

    // Show preview immediately
    const objectUrl = URL.createObjectURL(file)
    setPreviewUrl(objectUrl)

    // Upload
    const data = new FormData()
    data.append('file', file)

    try {
      const res = await api.post('/api/user/profile-pic', data, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
      setProfilePic(res.data.profile_pic)
      updateUser({ profile_pic: res.data.profile_pic })
      showToast('Profile picture updated!', 'success')

      // Update global user context if possible, or force reload/refetch in other components
      // Ideally we should update AuthContext. For now, simple state is enough.
    } catch (err) {
      console.error(err)
      showToast(err.response?.data?.message || 'Failed to upload picture', 'error')
      setPreviewUrl(null)
    }
  }

  const handleRemovePhoto = async () => {
    if (!window.confirm(t('Are you sure you want to remove your profile picture?'))) return;

    try {
      await api.delete('/api/user/profile-pic')
      setProfilePic(null)
      setPreviewUrl(null)
      updateUser({ profile_pic: null })
      showToast('Profile picture removed', 'success')
    } catch (err) {
      console.error(err)
      showToast('Failed to remove picture', 'error')
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    try {
      await api.put('/api/profile', {
        ...formData,
        monthly_income: toBase(formData.monthly_income, savedIncome)
      })
      updateUser({ full_name: formData.full_name })
      showToast('Profile updated successfully!', 'success')
      navigate('/profile')
    } catch (error) {
      console.error('Failed to update profile:', error)
      showToast(error.response?.data?.message || 'Failed to update profile', 'error')
    }
  }

  const handleChange = (e) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value
    })
  }

  const getInitials = () => {
    const name = formData.full_name || user?.full_name || 'User';
    return name.charAt(0).toUpperCase();
  }

  return (
    <>
      <div className="dashboard-content edit-profile-page">
        <PageHeader title={t('edit_profile')} />

        <div className="form-card">
          <div className="profile-pic-section" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', marginBottom: '24px' }}>
            <span className="profile-photo">
              {previewUrl || profilePic ? (
                <img
                  src={previewUrl || profilePic}
                  alt=""
                />
              ) : (
                getInitials()
              )}
            </span>
            <div className="pic-actions" style={{ display: 'flex', gap: '12px' }}>
              <button
                type="button"
                className="btn-quiet"
                onClick={() => fileInputRef.current.click()}
              >
                {t('Change Photo')}
              </button>
              {(profilePic || previewUrl) && (
                <button
                  type="button"
                  className="btn-quiet"
                  onClick={handleRemovePhoto}
                >
                  {t('Remove')}
                </button>
              )}
            </div>
            <input type="file" ref={fileInputRef} hidden onChange={handleFileChange} accept="image/*" />
          </div>

          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label htmlFor="full_name">{t('Full Name')}</label>
              <input
                type="text"
                id="full_name"
                name="full_name"
                value={formData.full_name}
                onChange={handleChange}
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="email">{t('Email')}</label>
              <input
                type="email"
                id="email"
                name="email"
                value={formData.email}
                readOnly
                className="disabled-input"
              />
            </div>

            <div className="form-group">
              <label htmlFor="age">{t('Age')}</label>
              <input
                type="number"
                id="age"
                name="age"
                min="1"
                max="120"
                value={formData.age}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label htmlFor="occupation">{t('Occupation')}</label>
              <input
                type="text"
                id="occupation"
                name="occupation"
                value={formData.occupation}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label htmlFor="monthly_income">{t('Monthly Income (')}{symbol})</label>
              <input
                type="number"
                step="0.01"
                min="0"
                id="monthly_income"
                name="monthly_income"
                value={formData.monthly_income}
                onChange={handleChange}
              />
            </div>

            <div className="form-actions">
              <button type="submit" className="btn-primary">{t('Save Changes')}</button>
              <button type="button" onClick={() => navigate('/profile')} className="btn-secondary">
                {t('Cancel')}
              </button>
            </div>
          </form>
        </div>
      </div>
    </>
  );
}

export default EditProfile
