import { GoogleLogin } from '@react-oauth/google'
import { useQuery } from '@tanstack/react-query'
import api from '../services/api'
import { useLanguage } from '../context/LanguageContext'

/** For users who log in with Google and have no password they know: confirm with Google instead */
const GoogleConfirm = ({ onConfirm, onError }) => {
    const { t } = useLanguage()
    const { data: profile } = useQuery({
        queryKey: ['user', 'googleLinked'],
        queryFn: async () => (await api.get('/api/profile')).data,
    })
    if (!profile?.google_linked) return null

    return (
        <div style={{ margin: '12px 0' }}>
            <p style={{ margin: '0 0 8px', color: 'var(--muted-foreground)', fontSize: '0.9rem' }}>
                {t('Or confirm with the Google account you log in with:')}
            </p>
            <GoogleLogin onSuccess={(response) => onConfirm(response.credential)} onError={onError} text="continue_with" />
        </div>
    )
}

export default GoogleConfirm
