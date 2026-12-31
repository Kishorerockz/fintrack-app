import { useState, useEffect, useRef } from 'react';
import api from '../services/api';
import { useLanguage } from '../context/LanguageContext';
import { useToast } from './Toast';
import { usePreferences } from '../context/PreferencesContext';
import ChatPageLink from './ChatPageLink';
import { useBackToClose } from '../hooks/useBackToClose';
import './AIChatPanel.css';

function AIChatPanel({ isOpen, onClose }) {
  const { t, language } = useLanguage();
  const { showToast } = useToast();
  const { preferences } = usePreferences();
  const [message, setMessage] = useState('');
  const [chatHistory, setChatHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [initialSuggestion, setInitialSuggestion] = useState('');
  const [historyLoaded, setHistoryLoaded] = useState(false);
  const [canClose, setCanClose] = useState(false);
  const chatEndRef = useRef(null);
  const panelRef = useRef(null);
  useBackToClose(isOpen, onClose);

  useEffect(() => {
    if (!isOpen) return;
    const opener = document.activeElement;
    panelRef.current.focus();
    const handleKey = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', handleKey);
    return () => {
      document.removeEventListener('keydown', handleKey);
      opener?.focus?.();
    };
  }, [isOpen]);

  useEffect(() => {
    if (isOpen) {
      setCanClose(false);
      // Prevent immediate closing from ghost clicks (e.g. double tap or event bubbling)
      const timer = setTimeout(() => setCanClose(true), 300);
      return () => clearTimeout(timer);
    }
  }, [isOpen]);

  useEffect(() => {
    if (isOpen && !historyLoaded) {
      // Load chat history when panel opens
      loadChatHistory();
    }
  }, [isOpen]);

  useEffect(() => {
    // Auto-scroll to bottom when new messages arrive
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatHistory]);

  // Scroll to bottom when panel opens and has messages
  useEffect(() => {
    if (isOpen && chatHistory.length > 0) {
      // Use setTimeout to ensure DOM is fully rendered
      setTimeout(() => {
        chatEndRef.current?.scrollIntoView({ behavior: 'instant' });
      }, 100);
    }
  }, [isOpen]);

  const loadChatHistory = async () => {
    try {
      const res = await api.get('/api/chat/history?limit=50');
      if (res.data.success && res.data.messages.length > 0) {
        // Convert to chat format
        const messages = res.data.messages.map(msg => ({
          role: msg.role,
          content: msg.content,
          timestamp: new Date(msg.timestamp)
        }));
        setChatHistory(messages);
        setHistoryLoaded(true);
      } else {
        // No history, get initial suggestion
        getInitialSuggestion();
      }
    } catch (error) {
      console.error('Error loading chat history:', error);
      // If loading history fails, get initial suggestion
      getInitialSuggestion();
    }
  };

  const getInitialSuggestion = async () => {
    setHistoryLoaded(true); // Mark as loaded
    if (preferences?.ai_suggestions_enabled === false) {
      setChatHistory([{ role: 'assistant', content: t("Hello! Ask me anything about your budget, savings or debts."), timestamp: new Date(), failed: true }]);
      return;
    }
    setLoading(true);
    try {
      const res = await api.post('/api/chat', {
        message: 'Analyze my current financial situation and provide a comprehensive overview with actionable recommendations.',
        history: []
      });

      if (res.data.success) {
        const aiMessage = {
          role: 'assistant',
          content: res.data.response,
          timestamp: new Date(),
          page: res.data.redirect_url
        };
        setChatHistory([aiMessage]);
        setInitialSuggestion(res.data.response);
      } else if (res.data.needs_api_key) {
        const errorMessage = {
          failed: true, // Not part of the conversation the AI sees
          role: 'assistant',
          content: t('Welcome to your AI Financial Advisor! Add your Google Gemini key in Settings, under AI assistant, and ask me anything about your money.'),
          timestamp: new Date()
        };
        setChatHistory([errorMessage]);
      }
    } catch (error) {
      console.error('Error getting initial suggestion:', error);
      const errorContent = error.response?.data?.needs_api_key
        ? 'Welcome! Add your Google Gemini key in Settings, under AI assistant, and ask me anything about your money.'
        : 'Hello! I\'m your AI Financial Advisor. I can help you analyze your spending patterns, create budgets, manage debt, optimize savings, and provide personalized financial recommendations based on your actual financial data.';

      const errorMessage = {
        failed: true, // Not part of the conversation the AI sees
        role: 'assistant',
        content: errorContent,
        timestamp: new Date()
      };
      setChatHistory([errorMessage]);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!message.trim() || loading) return;

    const userMessage = {
      role: 'user',
      content: message,
      timestamp: new Date()
    };
    const newHistory = [...chatHistory, userMessage];
    setChatHistory(newHistory);
    setMessage('');
    setLoading(true);

    try {
      // Send chat history for context
      const historyForBackend = chatHistory.filter(msg => !msg.failed).map(msg => ({
        role: msg.role,
        content: msg.content
      }));

      const res = await api.post('/api/chat', {
        message: message,
        history: historyForBackend
      });

      if (res.data.success) {
        const aiMessage = {
          role: 'assistant',
          content: res.data.response,
          timestamp: new Date(),
          page: res.data.redirect_url
        };
        setChatHistory([...newHistory, aiMessage]);
      } else if (res.data.needs_api_key) {
        const errorMessage = {
          failed: true, // Not part of the conversation the AI sees
          role: 'assistant',
          content: t('AI features require a Gemini API key. Please configure it in Settings → AI assistant to continue.'),
          timestamp: new Date()
        };
        setChatHistory([...newHistory, errorMessage]);
      } else {
        throw new Error(res.data.error || 'Failed to get response');
      }
    } catch (error) {
      console.error('Error:', error);
      const errorContent = error.response?.data?.needs_api_key
        ? 'Add your Google Gemini key in Settings, under AI assistant, to use the chat.'
        : error.response?.data?.error || 'I encountered an error processing your request. Please try again or contact support if the issue persists.';

      const errorMessage = {
        failed: true, // Not part of the conversation the AI sees
        role: 'assistant',
        content: errorContent,
        timestamp: new Date()
      };
      setChatHistory([...newHistory, errorMessage]);
    } finally {
      setLoading(false);
    }
  };

  const handleQuickQuestion = (question) => {
    setMessage(question);
  };

  const quickQuestions = [
    'Analyze my current budget and spending patterns',
    'How can I increase my monthly savings?',
    'What should I do about my debt and EMIs?',
    'Show me where I can reduce expenses'
  ];

  const handleClearHistory = async () => {
    if (!window.confirm(t('Are you sure you want to clear all chat history?'))) return;

    try {
      await api.delete('/api/chat/history');
      setChatHistory([]);
      setHistoryLoaded(false);
      getInitialSuggestion();
    } catch (error) {
      console.error('Error clearing history:', error);
      showToast('Failed to clear history. Please try again.', 'error');
    }
  };

  const toggleListen = (e) => {
    e.preventDefault();
    if (isListening) return; // Prevent multiple instances

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      showToast('Speech recognition is not supported in this browser.', 'error');
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = language === 'en' ? 'en-US' : language === 'hi' ? 'hi-IN' : 'ta-IN';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => {
      setIsListening(true);
      showToast('Listening...', 'info');
    };

    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      setMessage((prev) => prev ? `${prev} ${transcript}` : transcript);
    };

    recognition.onerror = (event) => {
      console.error('Speech recognition error', event.error);
      showToast('Microphone error or permission denied.', 'error');
      setIsListening(false);
    };

    recognition.onend = () => {
      setIsListening(false);
    };

    recognition.start();
  };

  if (!isOpen) return null;

  return (
    <div className="ai-chat-overlay" onClick={() => canClose && onClose()}>
      <div ref={panelRef} tabIndex={-1} className="ai-chat-panel" role="dialog" aria-modal="true" aria-label={t('AI Financial Advisor')} onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="ai-chat-header">
          <div className="ai-chat-title">
            <div>
              <h2>{t('AI Financial Advisor')}</h2>
              <p>{t('Answers by Google Gemini')}</p>
            </div>
          </div>
          <div className="ai-chat-tools">
            {chatHistory.length > 0 && (
              <button
                className="ai-clear-btn"
                onClick={handleClearHistory}
                aria-label={t('Clear chat history')}
              >
                <i className="fas fa-trash-alt"></i>
              </button>
            )}
            <button className="ai-close-btn" onClick={onClose} aria-label={t('Close chat')}>
              <i className="fas fa-times"></i>
            </button>
          </div>
        </div>

        {/* Chat Messages */}
        <div className="ai-chat-messages">
          {chatHistory.length === 0 && loading ? (
            <div className="ai-loading-initial">
              <div className="spinner-large"></div>
              <p>{t('Analyzing your financial data and preparing insights...')}</p>
            </div>
          ) : (
            <>
              {chatHistory.map((msg, index) => (
                <div key={index} className={`ai-message ${msg.role}`}>
                  <div className="ai-message-avatar">
                    <i className={msg.role === 'user' ? 'fas fa-user' : 'fas fa-robot'}></i>
                  </div>
                  <div className="ai-message-content">
                    <div className="ai-message-text">{msg.failed ? t(msg.content) : msg.content}</div>
                    <ChatPageLink to={msg.page} onClick={onClose} replace />

                    <div className="ai-message-time">
                      {msg.timestamp?.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </div>
                  </div>
                </div>
              ))}
              <div ref={chatEndRef} />
            </>
          )}
        </div>

        {/* Quick Questions (show only if no user messages yet) */}
        {chatHistory.filter(m => m.role === 'user').length === 0 && !loading && (
          <div className="ai-quick-questions">
            <p className="quick-q-title">{t('Suggested questions')}</p>
            <div className="quick-q-grid">
              {quickQuestions.map((q, idx) => (
                <button
                  key={idx}
                  className="quick-q-btn"
                  onClick={() => handleQuickQuestion(q)}
                >
                  {t(q)}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Input Form */}
        <form className="ai-chat-input" onSubmit={handleSubmit}>
          <div className="ai-input-box">
            <input
              type="text"
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder={t('Ask about budgets, expenses, savings...')}
              aria-label={t('Your question')}
              disabled={loading}
              className="ai-input-field"
            />
            <button
              type="button"
              onClick={toggleListen}
              className={`ai-mic-btn ${isListening ? 'listening' : ''}`}
              aria-label={isListening ? t('Stop listening') : t('Speak your question')}
            >
              <i className={isListening ? "fas fa-microphone-slash fades" : "fas fa-microphone"}></i>
            </button>
          </div>
          <button
            type="submit"
            disabled={loading || !message.trim()}
            className="ai-send-btn"
            aria-label={t('Send')}
          >
            {loading ? (
              <div className="spinner-small"></div>
            ) : (
              <i className="fas fa-paper-plane"></i>
            )}
          </button>
        </form>

        {/* Footer Info */}
        <div className="ai-chat-footer">
          <i className="fas fa-lock"></i>
          <span>{t('Your question and a summary of your finances are sent to Google Gemini to write the answer.')}</span>
        </div>
      </div>
    </div>
  );
}

export default AIChatPanel;
