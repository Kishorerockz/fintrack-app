import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import PageHeader from '../components/PageHeader'
import '../styles/dashboard-redesign.css'
import styles from '../styles/AIInsights.module.css'
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';

import { useGenerateAudit } from '../hooks/useApi';
import { useToast } from '../components/Toast';
import ChatPageLink from '../components/ChatPageLink';

function AIInsights() {
  const { token } = useAuth();
  const { t } = useLanguage();
  const navigate = useNavigate();
  const chatEndRef = useRef(null);

  const [message, setMessage] = useState('');
  const [response, setResponse] = useState('');
  const [loading, setLoading] = useState(false);
  const [chatHistory, setChatHistory] = useState([]);
  const [suggestedActions, setSuggestedActions] = useState([]);
  const [insights, setInsights] = useState(null);
  const [auditResult, setAuditResult] = useState(null);
  const generateAudit = useGenerateAudit();
  const { showToast } = useToast();

  // Auto-scroll to the latest message
  useEffect(() => {
    if (chatEndRef.current) {
      chatEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [chatHistory, loading]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!message.trim()) return;

    setLoading(true);
    const userMessage = { role: 'user', content: message };
    const newHistory = [...chatHistory, userMessage];
    setChatHistory(newHistory);

    try {
      const res = await api.post('/api/chat', {
        message,
        history: chatHistory.filter(m => !m.failed).map(({ role, content }) => ({ role, content }))
      });

      if (res.data.success) {
        const aiMessage = { role: 'assistant', content: res.data.response, page: res.data.redirect_url };
        setChatHistory([...newHistory, aiMessage]);
        setResponse(res.data.response);
        setMessage('');

        if (res.data.suggested_actions) {
          setSuggestedActions(res.data.suggested_actions);
        }
        if (res.data.insights) {
          setInsights(res.data.insights);
        }
      } else {
        const errorMessage = {
          role: 'assistant',
          failed: true,
          content: res.data.error || 'Sorry, I encountered an error. Please try again.'
        };
        setChatHistory([...newHistory, errorMessage]);
      }
    } catch (error) {
      console.error('Error getting AI advice:', error);
      const errorMessage = {
        role: 'assistant',
        failed: true,
        content: error.response?.data?.error || 'Sorry, something went wrong. Please try again.'
      };
      setChatHistory([...newHistory, errorMessage]);
    } finally {
      setLoading(false);
    }
  };

  const quickQuestions = [
    {
      key: 'budget_analysis',
      icon: 'fas fa-chart-pie',
      question: 'How am I doing with my budget?'
    },
    {
      key: 'savings_advice',
      icon: 'fas fa-piggy-bank',
      question: 'How can I save more money?'
    },
    {
      key: 'debt_strategy',
      icon: 'fas fa-hand-holding-usd',
      question: 'What should I do about my loans?'
    },
    {
      key: 'expense_reduction',
      icon: 'fas fa-cut',
      question: 'Where can I cut my expenses?'
    }
  ];

  const handleQuickQuestion = (question) => {
    setMessage(question);
  };

  const clearChat = () => {
    setChatHistory([]);
    setResponse('');
    setMessage('');
    setSuggestedActions([]);
    setInsights(null);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <>
      <div className="dashboard-content">
        <div className={styles.container}>

          {/* ===== HERO ===== */}
          <PageHeader title={t('ai_insights')} subtitle="Ask about your budget, savings or debts">
            <button
              className="dash-primary-btn"
              onClick={() => generateAudit.mutate(undefined, {
                onSuccess: (data) => {
                  setAuditResult(data.audit);
                  setChatHistory(prev => [...prev, { role: 'assistant', content: "Your check-up is ready. You can see it above." }]);
                },
                onError: (error) => showToast(error.response?.data?.error || "The check-up didn't work this time. Please try again.", 'error')
              })}
              disabled={generateAudit.isPending}
            >
              <i className={`fas ${generateAudit.isPending ? 'fa-spinner fa-spin' : 'fa-clipboard-check'}`}></i> {generateAudit.isPending ? t('Checking...') : t('Monthly Check-up')}
            </button>
          </PageHeader>

          {/* ===== AUDIT RESULT PANEL ===== */}
          {auditResult && (
            <div className={`${styles.auditPanel}`}>
              <div className={styles.auditHeader}>
                <div className={styles.scoreCircle}>
                  <svg viewBox="0 0 36 36" className={styles.circularChart}>
                    <path className={styles.circleBg} d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" />
                    <path className={styles.circle} strokeDasharray={`${auditResult.audit_score}, 100`} d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" />
                  </svg>
                  <div className={styles.scoreText}>{auditResult.audit_score}</div>
                </div>
                <div>
                  <h3>{t('Monthly Check-up')}</h3>
                  <p className={styles.auditSummary}>{auditResult.summary}</p>
                </div>
              </div>

              <div className={styles.auditGrid}>
                <div className={styles.auditSection}>
                  <h4><i className="fas fa-check-circle"></i> {t('Strengths')}</h4>
                  <ul>
                    {(auditResult.strengths || []).map((s, i) => <li key={i}>{s}</li>)}
                  </ul>
                </div>
                <div className={styles.auditSection}>
                  <h4><i className="fas fa-exclamation-triangle"></i> {t('Risks')}</h4>
                  <ul>
                    {(auditResult.risks || []).map((r, i) => <li key={i}>{r}</li>)}
                  </ul>
                </div>
              </div>

              {auditResult.recommendations && auditResult.recommendations.length > 0 && (
                <div className={styles.recommendations}>
                  <h4>{t('What to do next')}</h4>
                  <div className={styles.recList}>
                    {auditResult.recommendations.map((rec, i) => (
                      <div key={i} className={styles.recItem}>
                        <div className={`${styles.priority} ${styles[rec.priority]}`}>{{ high: 'Do first', medium: 'Worth doing', low: 'When you can' }[rec.priority] || rec.priority}</div>
                        <strong>{rec.action}</strong>
                        <p>{rec.impact}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {auditResult.subscription_audit && auditResult.subscription_audit.length > 0 && (
                <div className={styles.subAudit}>
                  <h4><i className="fas fa-sync-alt"></i> {t('Subscriptions to look at')}</h4>
                  <div className={styles.subList}>
                    {auditResult.subscription_audit.map((sub, i) => (
                      <div key={i} className={styles.subItem}>
                        <span>{sub.name}</span>
                        <span className={styles.subReason}>{sub.reason}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* ===== QUICK QUESTIONS (only when no chat) ===== */}
          {chatHistory.length === 0 && (
            <div className={styles.quickSection}>
              <h3>{t('quick_questions')}</h3>
              <div className={styles.quickGrid}>
                {quickQuestions.map((q) => (
                  <button
                    key={q.key}
                    className={styles.quickBtn}
                    onClick={() => handleQuickQuestion(q.question)}
                  >
                    <i className={q.icon}></i>
                    {t(q.question)}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* ===== CHAT AREA ===== */}
          {chatHistory.length > 0 && (
            <>
              <button className={styles.clearBtn} onClick={clearChat}>
                <i className="fas fa-trash-alt"></i> {t('Clear Chat')}
              </button>

              <div className={styles.chatArea}>
                {chatHistory.map((msg, index) => (
                  <div
                    key={index}
                    className={`${styles.bubble} ${msg.role === 'user' ? styles.user : styles.assistant}`}
                  >
                    <div className={`${styles.avatar} ${msg.role === 'user' ? styles.userAvatar : styles.aiAvatar}`}>
                      <i className={msg.role === 'user' ? 'fas fa-user' : 'fas fa-robot'} style={{ color: '#fff', fontSize: '0.85rem' }}></i>
                    </div>
                    <div className={styles.bubbleContent}>
                      <span className={styles.roleLabel}>
                        {msg.role === 'user' ? t('you') : t('ai_advisor')}
                      </span>
                      {msg.content}
                      <ChatPageLink to={msg.page} />
                    </div>
                  </div>
                ))}

                {/* Typing indicator while loading */}
                {loading && (
                  <div className={`${styles.bubble} ${styles.assistant}`}>
                    <div className={`${styles.avatar} ${styles.aiAvatar}`}>
                      <i className="fas fa-robot" style={{ color: '#fff', fontSize: '0.85rem' }}></i>
                    </div>
                    <div className={`${styles.bubbleContent} ${styles.typingDots}`}>
                      <span></span><span></span><span></span>
                    </div>
                  </div>
                )}

                <div ref={chatEndRef} />
              </div>

              {/* Where to go next */}
              {suggestedActions.length > 0 && (
                <div className={styles.suggestedActions}>
                  <h4><i className="fas fa-lightbulb"></i> {t('Where to go next')}</h4>
                  <div className={styles.actionChips}>
                    {suggestedActions.map((action, idx) => (
                      <button
                        key={idx}
                        className={`${styles.chip} ${action.priority ? styles[action.priority] : ''}`}
                        onClick={() => navigate(action.route)}
                      >
                        {t(action.label)}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Financial Insights */}
              {insights && (
                <div className={styles.insightsPanel}>
                  <h4><i className="fas fa-chart-bar"></i> {t('Your numbers')}</h4>
                  <div className={styles.insightsGrid}>
                    {insights.spending_trend && (
                      <div className={styles.insightCard}>
                        <span className={styles.insightLabel}>{t('Spending Trend')}</span>
                        <span className={`${styles.insightVal} ${insights.trend_percentage > 10 ? styles.warning : insights.trend_percentage < -10 ? styles.success : styles.neutral}`}>
                          {insights.spending_trend} ({insights.trend_percentage > 0 ? '+' : ''}{insights.trend_percentage}%)
                        </span>
                      </div>
                    )}
                    {insights.budget_status && (
                      <div className={styles.insightCard}>
                        <span className={styles.insightLabel}>{t('Budget Status')}</span>
                        <span className={`${styles.insightVal} ${insights.budget_status === 'over' ? styles.danger : styles.success}`}>
                          {insights.budget_status === 'over' ? t('Over Budget') : t('Within Budget')}
                        </span>
                      </div>
                    )}
                    {insights.top_category && (
                      <div className={styles.insightCard}>
                        <span className={styles.insightLabel}>{t('Top Spending')}</span>
                        <span className={styles.insightVal}>{insights.top_category}</span>
                      </div>
                    )}
                    {insights.savings_rate !== undefined && (
                      <div className={styles.insightCard}>
                        <span className={styles.insightLabel}>{t('Savings Rate')}</span>
                        <span className={`${styles.insightVal} ${insights.savings_rate < 10 ? styles.warning : insights.savings_rate > 20 ? styles.success : styles.neutral}`}>
                          {insights.savings_rate}% {insights.savings_rate < 20 ? t('(aim for 20%)') : ''}
                        </span>
                      </div>
                    )}
                    {insights.debt_to_income_ratio !== undefined && (
                      <div className={styles.insightCard}>
                        <span className={styles.insightLabel}>{t('Debt-to-Income')}</span>
                        <span className={`${styles.insightVal} ${insights.debt_to_income_ratio > 40 ? styles.danger : insights.debt_to_income_ratio > 30 ? styles.warning : styles.success}`}>
                          {insights.debt_to_income_ratio}%
                        </span>
                      </div>
                    )}
                    {insights.has_anomalies && (
                      <div className={`${styles.insightCard} ${styles.fullWidth}`}>
                        <span className={styles.insightAlert}>{t('Some recent spending looks unusual. Check your recent transactions.')}</span>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </>
          )}

          {/* ===== INPUT BOX ===== */}
          <form onSubmit={handleSubmit} className={styles.inputBox}>
            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={t('ask_ai_placeholder')}
              aria-label={t('ask_ai_placeholder')}
              className={styles.textarea}
              rows="2"
              disabled={loading}
            />
            <div className={styles.inputActions}>
              <button
                type="submit"
                className={styles.sendBtn}
                disabled={loading || !message.trim()}
              >
                {loading ? (
                  <>
                    <span className={styles.spinner}></span>
                    {t('analyzing')}
                  </>
                ) : (
                  <>
                    <i className="fas fa-paper-plane"></i>
                    {t('get_advice')}
                  </>
                )}
              </button>
            </div>
          </form>

          {/* ===== INFO FOOTER ===== */}
          <div className={styles.infoFooter}>
            <i className="fas fa-lock"></i>
            <span>{t('ai_privacy_note')}</span>
          </div>

        </div>
      </div>
    </>
  );
}

export default AIInsights;
