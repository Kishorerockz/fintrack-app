import { useState, useEffect } from 'react';
import api from '../services/api';
import { useToast } from './Toast';
import GoogleConfirm from './GoogleConfirm';
import BackupCodes from './BackupCodes';
import { useLanguage } from '../context/LanguageContext'

const TwoFactorSetup = () => {
    const { t } = useLanguage()
    const [is2FAEnabled, setIs2FAEnabled] = useState(false);
    const [loading, setLoading] = useState(true);
    const [setupData, setSetupData] = useState(null);
    const [verificationCode, setVerificationCode] = useState('');
    const [verifying, setVerifying] = useState(false);
    const [confirming, setConfirming] = useState(false);
    const [codes, setCodes] = useState(null); // New backup codes, until the user has saved them
    const [codesLeft, setCodesLeft] = useState(0);
    const [password, setPassword] = useState('');
    const [asking, setAsking] = useState(null); // What to confirm with a password: 'disable' or 'codes'
    const { showToast } = useToast();

    useEffect(() => {
        check2FAStatus();
    }, []);

    const check2FAStatus = async () => {
        try {
            const response = await api.get('/api/profile');
            setIs2FAEnabled(response.data.is_2fa_enabled);
            setCodesLeft(response.data.backup_codes_left);
        } catch (error) {
            console.error('Failed to get profile data', error);
        } finally {
            setLoading(false);
        }
    };

    const handleSetupSTART = async () => {
        setLoading(true);
        try {
            const response = await api.post('/api/auth/setup-2fa');
            if (response.data.success) {
                setSetupData({
                    secret: response.data.secret,
                    qrCode: response.data.qr_code
                });
            }
        } catch (error) {
            showToast('Failed to start 2FA setup', 'error');
        } finally {
            setLoading(false);
        }
    };

    const handleVerifyAndEnable = async (e) => {
        e.preventDefault();
        setVerifying(true);
        try {
            const response = await api.post('/api/auth/enable-2fa', { code: verificationCode });
            if (response.data.success) {
                showToast('Two-Factor Authentication enabled successfully!', 'success');
                setIs2FAEnabled(true);
                showCodes(response.data.backup_codes);
                setSetupData(null);
                setVerificationCode('');
            }
        } catch (error) {
            showToast(error.response?.data?.message || 'Invalid verification code', 'error');
        } finally {
            setVerifying(false);
        }
    };

    const showCodes = (list) => {
        setCodes(list);
        setCodesLeft(list.length);
    };

    const stopAsking = () => {
        setAsking(null);
        setPassword('');
    };

    /** proof is { password } or { google_token } */
    const handleConfirm = async (proof) => {
        setConfirming(true);
        try {
            if (asking === 'codes') {
                const { data } = await api.post('/api/auth/backup-codes', proof);
                showCodes(data.backup_codes);
            } else {
                await api.post('/api/auth/disable-2fa', proof);
                showToast('Two-Factor Authentication disabled', 'success');
                setIs2FAEnabled(false);
            }
            stopAsking();
        } catch (error) {
            showToast(error.response?.data?.message || 'Something went wrong. Please try again.', 'error');
        } finally {
            setConfirming(false);
        }
    };

    if (loading && !setupData) {
        return (
            <div className="two-factor-setup loading" style={{ padding: '20px', textAlign: 'center' }}>
                <i className="fas fa-spinner fa-spin"></i> {t('Loading security settings...')}
            </div>
        );
    }

    return (
        <div className="two-factor-container">
            <div style={{ display: 'flex', alignItems: 'center', marginBottom: '15px' }}>
                <div>
                    <h3 style={{ margin: 0 }}>{t('Two-Factor Authentication (2FA)')}</h3>
                    <p style={{ margin: '5px 0 0 0', color: 'var(--muted-foreground)', fontSize: '14px' }}>
                        {is2FAEnabled
                            ? t('2FA is active. Your account is secured with an extra layer of protection.')
                            : t('Add an extra layer of security to your account by enabling 2FA.')}
                    </p>
                </div>
            </div>

            {!is2FAEnabled && !setupData && (
                <button className="btn-primary" onClick={handleSetupSTART}>
                    <i className="fas fa-qrcode"></i> {t('Set up 2FA')}
                </button>
            )}

            {setupData && !is2FAEnabled && (
                <div className="setup-steps" style={{ marginTop: '20px', padding: '15px', backgroundColor: 'rgba(0,0,0,0.05)', borderRadius: '8px' }}>
                    <h4 style={{ marginTop: 0 }}>{t('Setup Instructions:')}</h4>
                    <ol style={{ paddingLeft: '20px', marginBottom: '20px' }}>
                        <li>{t('Install an Authenticator app like Google Authenticator or Authy on your mobile device.')}</li>
                        <li>{t('Scan the QR code below or enter the secret key manually.')}</li>
                        <li>{t('Enter the 6-digit code generated by your app to verify setup.')}</li>
                    </ol>

                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '20px', marginBottom: '20px' }}>
                        <div style={{ background: 'white', padding: '10px', borderRadius: '8px', display: 'inline-block' }}>
                            <img src={setupData.qrCode} alt={t('2FA QR Code')} style={{ width: '150px', height: '150px' }} />
                        </div>
                        <div style={{ display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
                            <p style={{ margin: '0 0 5px 0', fontSize: '12px', color: 'var(--muted-foreground)' }}>{t('Secret Key (if you can\'t scan)')}</p>
                            <code style={{ padding: '8px 12px', background: 'var(--background)', borderRadius: '6px', fontSize: '14px', letterSpacing: '1px', userSelect: 'all' }}>
                                {setupData.secret}
                            </code>
                        </div>
                    </div>

                    <form onSubmit={handleVerifyAndEnable} style={{ display: 'flex', gap: '10px', alignItems: 'flex-start' }}>
                        <div style={{ flex: 1 }}>
                            <input
                                type="text"
                                value={verificationCode}
                                onChange={(e) => setVerificationCode(e.target.value.replace(/\D/g, '').substring(0, 6))}
                                placeholder={t('Enter 6-digit code')}
                                aria-label={t('6-digit code')}
                                required
                                className="form-control"
                                style={{ letterSpacing: '4px', textAlign: 'center', fontSize: '18px' }}
                            />
                        </div>
                        <button type="submit" className="btn-primary" disabled={verifying || verificationCode.length !== 6}>
                            {verifying ? <i className="fas fa-spinner fa-spin"></i> : t('Verify & Enable')}
                        </button>
                        <button type="button" className="btn-secondary" onClick={() => setSetupData(null)}>{t('Cancel')}</button>
                    </form>
                </div>
            )}

            {is2FAEnabled && codes && <BackupCodes codes={codes} onDone={() => setCodes(null)} />}

            {is2FAEnabled && !codes && !asking && (
                <>
                    <p className={codesLeft < 3 ? 'bad' : ''}>
                        {codesLeft === 0
                            ? t('You have no backup codes. Without them, you are locked out if you lose your phone.')
                            : t('Backup codes left: {0}', [codesLeft])}
                    </p>
                    <div className="record-form-actions">
                        <button className={codesLeft === 0 ? 'btn-primary' : 'btn-secondary'} onClick={() => setAsking('codes')}>
                            {codesLeft === 0 ? t('Get backup codes') : t('Get new codes')}
                        </button>
                        <button className="btn-danger" onClick={() => setAsking('disable')}>{t('Disable 2FA')}</button>
                    </div>
                </>
            )}

            {is2FAEnabled && asking && (
                <form className="confirm-box" onSubmit={(e) => { e.preventDefault(); handleConfirm({ password }); }}>
                    <p>
                        {asking === 'disable'
                            ? t('Disabling 2FA will make your account less secure.')
                            : t('You get 10 new codes. The old ones stop working.')}
                    </p>
                    <div className="form-group">
                        <label htmlFor="confirm-2fa-password">{t('Enter password to confirm:')}</label>
                        <input
                            id="confirm-2fa-password"
                            type="password"
                            autoComplete="current-password"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            required
                            className="form-control"
                            placeholder={t('Your current password')}
                        />
                    </div>
                    <GoogleConfirm
                        onConfirm={(google_token) => handleConfirm({ google_token })}
                        onError={() => showToast('Google sign-in failed', 'error')}
                    />
                    <div className="record-form-actions">
                        <button type="submit" className={asking === 'disable' ? 'btn-danger' : 'btn-primary'} disabled={confirming || !password}>
                            {asking === 'disable' ? t('Confirm Disable') : t('Get new codes')}
                        </button>
                        <button type="button" className="btn-secondary" onClick={stopAsking}>{t('Cancel')}</button>
                    </div>
                </form>
            )}
        </div>
    );
};

export default TwoFactorSetup;
