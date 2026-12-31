import { useRef, useState } from 'react'
import Sheet from './Sheet'
import { useLanguage } from '../context/LanguageContext'

const errorText = (error) => error.response?.data?.message || 'Could not save it. Please try again.'

/**
 * A sheet with a short form, used to add or edit one record.
 * Number fields accept any amount unless they set a step: with only a min, browsers refuse round amounts.
 * fields: { name, label, type, options, ...input attributes }. `saveLabel` replaces "Save". `extra(values, onChange)` adds custom fields.
 */
const RecordForm = ({ title, fields, initial, onSave, onClose, extra, saveLabel }) => {
    const { t } = useLanguage()
    const [values, setValues] = useState(initial)
    const initialValues = useRef(values)
    const [saving, setSaving] = useState(false)
    const [error, setError] = useState('')

    const handleChange = (e) => {
        const { name, value, type, checked } = e.target
        setValues(prev => ({ ...prev, [name]: type === 'checkbox' ? checked : value }))
    }

    const handleSubmit = async (e, close) => {
        e.preventDefault()
        setSaving(true)
        setError('')
        try {
            await onSave(values)
            close()
        } catch (err) {
            console.error('Save failed:', err)
            setError(errorText(err))
            setSaving(false)
        }
    }

    return (
        <Sheet title={title} onClose={onClose} keepOpen={values !== initialValues.current || saving}>
            {(close) => (
            <form className="record-form" onSubmit={(e) => handleSubmit(e, close)}>
                <div className="form-columns">
                    {fields.map(({ name, label, options, ...input }) => input.type === 'checkbox' ? (
                        <label className="form-check" key={name}>
                            <input name={name} checked={values[name]} onChange={handleChange} {...input} /> {t(label)}
                        </label>
                    ) : (
                        <div className="form-group" key={name}>
                            <label htmlFor={`record-${name}`}>{t(label)}</label>
                            {options ? (
                                <select id={`record-${name}`} name={name} value={values[name]} onChange={handleChange}>
                                    {options.map(o => <option key={o.value} value={o.value}>{t(o.label)}</option>)}
                                </select>
                            ) : (
                                <input id={`record-${name}`} name={name} value={values[name]} onChange={handleChange} step={input.type === 'number' ? 'any' : undefined} {...input} autoFocus={undefined} data-autofocus={input.autoFocus || undefined} placeholder={input.placeholder && t(input.placeholder)} />
                            )}
                        </div>
                    ))}
                    {extra?.(values, handleChange)}
                </div>
                {error && <p className="record-error" role="alert">{t(error)}</p>}
                <div className="record-form-actions">
                    <button type="submit" className="dash-primary-btn" disabled={saving}>{saveLabel || t('save_label')}</button>
                    <button type="button" className="dash-secondary-btn" onClick={close}>{t('cancel')}</button>
                </div>
            </form>
            )}
        </Sheet>
    )
}

export default RecordForm
