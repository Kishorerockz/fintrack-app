import { useToast } from './Toast'
import { useLanguage } from '../context/LanguageContext'

/** The codes, shown once right after they are made */
const BackupCodes = ({ codes, onDone }) => {
    const { t } = useLanguage()
    const { showToast } = useToast()
    const text = codes.join('\n')

    const copy = async () => {
        try {
            await navigator.clipboard.writeText(text)
            showToast('Codes copied', 'success')
        } catch {
            showToast('Could not copy them. Please write them down.', 'error')
        }
    }

    const download = () => {
        const url = URL.createObjectURL(new Blob([`FinTrack\n${t('Backup codes')}\n\n${text}\n`], { type: 'text/plain' }))
        const link = Object.assign(document.createElement('a'), { href: url, download: 'fintrack-backup-codes.txt' })
        link.click()
        setTimeout(() => URL.revokeObjectURL(url), 1000)
    }

    return (
        <section className="backup-codes" aria-labelledby="backup-codes-title">
            <h4 id="backup-codes-title">{t('Save your backup codes')}</h4>
            <p>{t('If you lose your phone, each of these codes lets you log in once. Keep them somewhere safe, not only on your phone. They are not shown again.')}</p>
            <ul>{codes.map(code => <li key={code}><code>{code}</code></li>)}</ul>
            <div className="record-form-actions">
                <button type="button" className="btn-secondary" onClick={copy}><i className="fas fa-copy" aria-hidden="true"></i> {t('Copy')}</button>
                <button type="button" className="btn-secondary" onClick={download}><i className="fas fa-download" aria-hidden="true"></i> {t('Download')}</button>
                <button type="button" className="btn-primary" onClick={onDone}>{t("I've saved them")}</button>
            </div>
        </section>
    )
}

export default BackupCodes
