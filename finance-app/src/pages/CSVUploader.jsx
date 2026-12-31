import { useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import Papa from 'papaparse';
import api from '../services/api';
import { useToast } from '../components/Toast';
import { useLanguage } from '../context/LanguageContext'
import PageHeader from '../components/PageHeader'
import { useCurrency } from '../hooks/useCurrency';
import { guessColumns, markAlreadySaved, readStatement, statementToExpenses } from '../lib/statement';
import { useCategories } from '../hooks/useApi';
import { useQueryClient } from '@tanstack/react-query';
import { refreshMoney } from '../lib/queryClient';
import '../styles/dashboard-redesign.css';

export default function CSVUploader() {
    const [step, setStep] = useState(1); // 1: Upload, 2: Match the columns, 3: Review & Categorize, 4: Done
    const [file, setFile] = useState(null);
    const [csvData, setCsvData] = useState([]);
    const [headers, setHeaders] = useState([]);
    const [mapping, setMapping] = useState({ date: '', description: '', amount: '', type: '' });
    const [expenses, setExpenses] = useState([]);
    const [loading, setLoading] = useState(false);
    const [categorizing, setCategorizing] = useState(false);
    const { showToast } = useToast();
    const { symbol, toBase } = useCurrency();
    const { t } = useLanguage()
    const navigate = useNavigate();
    const queryClient = useQueryClient();
    const { data: categories } = useCategories();
    const fileInputRef = useRef(null);
    const categoryNames = [...(categories?.standard || []), ...(categories?.custom || []).map(c => c.name || c)];
    const savedCount = expenses.filter(e => e.isSaved).length;

    const handleFileUpload = (e) => {
        const uploadedFile = e.target.files[0];
        if (uploadedFile) {
            if (uploadedFile.type !== 'text/csv' && !uploadedFile.name.endsWith('.csv')) {
                showToast('Please upload a valid CSV file.', 'error');
                return;
            }
            setFile(uploadedFile);

            Papa.parse(uploadedFile, {
                skipEmptyLines: true,
                complete: (results) => {
                    const { headers, rows } = readStatement(results.data);
                    if (rows.length > 0) {
                        setHeaders(headers);
                        setCsvData(rows);
                        setMapping(guessColumns(headers));
                        setStep(2);
                    } else {
                        showToast('There are no transactions in this file.', 'error');
                    }
                },
                error: (error) => {
                    showToast(t('We couldn\'t read this file: {0}', [error.message]), 'error');
                }
            });
        }
    };

    const handleMappingSubmit = async () => {
        if (!mapping.date || !mapping.description || !mapping.amount) {
            showToast('Choose the date, description and amount columns.', 'error');
            return;
        }

        const found = statementToExpenses(csvData, mapping);
        if (found.length === 0) {
            showToast('No spending found with these columns. Check the amount column.', 'error');
            return;
        }

        setLoading(true);
        let saved = [];
        try {
            const start_date = found.map(e => e.date).filter(Boolean).sort()[0];
            saved = (await api.get('/api/expenses', { params: { start_date, per_page: 10000 } })).data.expenses;
        } catch {
            showToast("We couldn't check which expenses you already have. Look out for doubles.", 'warning');
        }
        const list = markAlreadySaved(found, saved, toBase).map((expense, index) => ({
            ...expense,
            id: index,
            category: 'Other', // Until the AI answers
            selected: !expense.isSaved && Boolean(expense.date)
        }));
        setExpenses(list);
        setStep(3);
        setLoading(false);
        autoCategorize(list);
    };

    // The import does not wait for this. Rows the person already changed keep their category.
    const autoCategorize = async (list) => {
        setCategorizing(true);
        try {
            const { data } = await api.post('/api/ai/categorize-bulk', { descriptions: list.map(e => e.note) });
            if (data.success) {
                setExpenses(prev => prev.map((exp, index) => (
                    exp.category === 'Other' && data.categories[index] ? { ...exp, category: data.categories[index] } : exp
                )));
            }
        } catch {
            showToast("We couldn't pick categories for you. You can choose them in the list.", 'warning');
        } finally {
            setCategorizing(false);
        }
    };

    const handleCategoryChange = (id, newCategory) => {
        setExpenses(prev => prev.map(exp => exp.id === id ? { ...exp, category: newCategory } : exp));
    };

    const handleDateChange = (id, newDate) => {
        setExpenses(prev => prev.map(exp => exp.id === id ? { ...exp, date: newDate } : exp));
    };

    const toggleSelect = (id) => {
        setExpenses(prev => prev.map(exp => exp.id === id ? { ...exp, selected: !exp.selected } : exp));
    };

    const handleSaveBulk = async () => {
        const toSave = expenses.filter(e => e.selected);
        if (toSave.length === 0) {
            showToast('No expenses selected to import.', 'warning');
            return;
        }

        const missingDates = toSave.filter(e => !e.date).length;
        if (missingDates > 0) {
            showToast(t('{0} selected row(s) have no valid date. Fill in the date or untick them.', [missingDates]), 'error');
            return;
        }

        setLoading(true);
        try {
            await api.post('/api/expenses/bulk', {
                expenses: toSave.map(e => ({ ...e, amount: toBase(e.amount) }))
            });
            showToast(t('{0} expenses imported successfully!', [toSave.length]), 'success');
            refreshMoney(queryClient);
            setStep(4);
        } catch (err) {
            showToast(err.response?.data?.error || 'Failed to import expenses. Please try again.', 'error');
        } finally {
            setLoading(false);
        }
    };

    return (
        <>
            <div className="dashboard-content">
                <PageHeader title={t('csv_import')} subtitle="Add expenses from a bank statement in CSV format" />

                <div className="panel">
                    {step === 1 && (
                        <div style={{ textAlign: 'center', padding: '40px 0' }}>
                            <i className="fas fa-file-import" style={{ fontSize: '32px', color: 'var(--accent)', marginBottom: '16px' }}></i>
                            <h2>{t('Upload Bank Statement')}</h2>
                            <p className="panel-empty" style={{ padding: '4px 0 24px', fontSize: '1rem', fontWeight: 400, letterSpacing: 0 }}>{t('Choose the CSV file from your bank. You can check every expense before it is saved.')}</p>

                            <input
                                type="file"
                                accept=".csv"
                                ref={fileInputRef}
                                style={{ display: 'none' }}
                                onChange={handleFileUpload}
                            />
                            <button className="dash-primary-btn" style={{ margin: "0 auto" }} onClick={() => fileInputRef.current.click()}>
                                {t('Select CSV File')}
                            </button>
                        </div>
                    )}

                    {step === 2 && (
                        <div>
                            <h3>{t('Match the columns')}</h3>
                            <p style={{ color: 'var(--muted-foreground)', marginBottom: '20px' }}>{t('Choose which column in your file holds what.')}</p>

                            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px', marginBottom: '30px' }}>
                                <div className="form-group">
                                    <label htmlFor="csv-date">{t('Date Column *')}</label>
                                    <select id="csv-date" className="form-control" value={mapping.date} onChange={(e) => setMapping({ ...mapping, date: e.target.value })}>
                                        <option value="">{t('Select column...')}</option>
                                        {headers.map(h => <option key={h} value={h}>{h}</option>)}
                                    </select>
                                </div>
                                <div className="form-group">
                                    <label htmlFor="csv-description">{t('Description (Merchant) *')}</label>
                                    <select id="csv-description" className="form-control" value={mapping.description} onChange={(e) => setMapping({ ...mapping, description: e.target.value })}>
                                        <option value="">{t('Select column...')}</option>
                                        {headers.map(h => <option key={h} value={h}>{h}</option>)}
                                    </select>
                                </div>
                                <div className="form-group">
                                    <label htmlFor="csv-amount">{t('Amount or Withdrawal Column *')}</label>
                                    <select id="csv-amount" className="form-control" value={mapping.amount} onChange={(e) => setMapping({ ...mapping, amount: e.target.value })}>
                                        <option value="">{t('Select column...')}</option>
                                        {headers.map(h => <option key={h} value={h}>{h}</option>)}
                                    </select>
                                </div>
                                <div className="form-group">
                                    <label htmlFor="csv-type">{t('Type (Cr/Dr) (Optional)')}</label>
                                    <select id="csv-type" className="form-control" value={mapping.type} onChange={(e) => setMapping({ ...mapping, type: e.target.value })}>
                                        <option value="">{t('None')}</option>
                                        {headers.map(h => <option key={h} value={h}>{h}</option>)}
                                    </select>
                                </div>
                            </div>

                            <div style={{ display: 'flex', gap: '15px' }}>
                                <button className="btn-quiet" onClick={() => setStep(1)}>{t('Back')}</button>
                                <button className="dash-primary-btn" onClick={handleMappingSubmit} disabled={loading}>{t('Check the expenses')}</button>
                            </div>
                        </div>
                    )}

                    {step === 3 && (
                        <div>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
                                <h3>{t('Review Expenses')}</h3>
                                <button className="dash-primary-btn" onClick={handleSaveBulk} disabled={loading}>
                                    {loading ? <i className="fas fa-spinner fa-spin"></i> : <i className="fas fa-save"></i>} {t('Import Selected')}
                                </button>
                            </div>

                            {savedCount > 0 && <p className="notice">{savedCount} {t('of these are already in your expenses, so they are not ticked.')}</p>}
                            {categorizing && <p role="status" style={{ color: 'var(--muted-foreground)' }}><i className="fas fa-spinner fa-spin" aria-hidden="true"></i> {t('Choosing categories. You can import without waiting.')}</p>}

                            <div style={{ overflowX: 'auto' }}>
                                <table style={{ width: '100%', textAlign: 'left', borderCollapse: 'collapse' }}>
                                    <thead>
                                        <tr style={{ borderBottom: '1px solid var(--border)' }}>
                                            <th style={{ padding: '12px 8px' }}>{t('Import')}</th>
                                            <th style={{ padding: '12px 8px' }}>{t('Date')}</th>
                                            <th style={{ padding: '12px 8px' }}>{t('Description')}</th>
                                            <th style={{ padding: '12px 8px' }}>{t('Amount (')}{symbol})</th>
                                            <th style={{ padding: '12px 8px' }}>{t('Category')}</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {expenses.map((exp) => (
                                            <tr key={exp.id} style={{ borderBottom: '1px solid var(--border)', opacity: exp.selected ? 1 : 0.5 }}>
                                                <td style={{ padding: '12px 8px' }}>
                                                    <input type="checkbox" aria-label={t('Import {0}', [exp.note])} checked={exp.selected} onChange={() => toggleSelect(exp.id)} style={{ accentColor: 'var(--primary)' }} />
                                                </td>
                                                <td style={{ padding: '12px 8px' }}>
                                                    <input
                                                        type="date"
                                                        className="form-control"
                                                        aria-label={t('Date for {0}', [exp.note])}
                                                        value={exp.date}
                                                        onChange={(e) => handleDateChange(exp.id, e.target.value)}
                                                        style={{ padding: '6px', borderColor: exp.date ? undefined : 'var(--danger)' }}
                                                    />
                                                </td>
                                                <td style={{ padding: '12px 8px', maxWidth: '300px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{exp.note}</td>
                                                <td style={{ padding: '12px 8px', fontWeight: 'bold' }}>{exp.amount.toFixed(2)}</td>
                                                <td style={{ padding: '12px 8px' }}>
                                                    <select
                                                        className="form-control"
                                                        aria-label={t('Category for {0}', [exp.note])}
                                                        value={exp.category}
                                                        onChange={(e) => handleCategoryChange(exp.id, e.target.value)}
                                                        style={{ padding: '6px' }}
                                                    >
                                                        {[...new Set([...categoryNames, exp.category])].map(c => <option key={c} value={c}>{t(c)}</option>)}
                                                    </select>
                                                </td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    )}

                    {step === 4 && (
                        <div style={{ textAlign: 'center', padding: '40px 0' }}>
                            <i className="fas fa-check-circle" style={{ fontSize: '40px', color: 'var(--good)', marginBottom: '20px' }}></i>
                            <h2>{t('Your expenses are imported')}</h2>
                            <p style={{ color: 'var(--muted-foreground)', marginBottom: '30px' }}>{t('You can find them under Transactions.')}</p>
                            <button className="dash-primary-btn" onClick={() => navigate('/dashboard')}>{t('Go to Dashboard')}</button>
                        </div>
                    )}
                </div>
            </div>
        </>
    );
}
