import { useState, useEffect, useRef, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import api from '../services/api'
import '../styles/GlobalSearch.css'
import { useLanguage } from '../context/LanguageContext'

const GlobalSearch = ({ onSelect }) => {
    const { t } = useLanguage()
    const [query, setQuery] = useState('')
    const [results, setResults] = useState([])
    const [isOpen, setIsOpen] = useState(false)
    const [loading, setLoading] = useState(false)
    const [activeIndex, setActiveIndex] = useState(-1)
    const searchRef = useRef(null)
    const inputRef = useRef(null)
    const navigate = useNavigate()

    const handleSearch = useCallback(async (searchTerm) => {
        if (searchTerm.length < 2) {
            setResults([])
            setLoading(false)
            return
        }

        setLoading(true)
        try {
            const response = await api.get(`/api/search?q=${encodeURIComponent(searchTerm)}`)
            let fetchedResults = response.data.results || []

            // Local settings injection
            const lowerQuery = searchTerm.toLowerCase()
            const localResults = []

            if ('settings account profile password language currency'.includes(lowerQuery)) {
                localResults.push({ id: 'set-gen', type: 'setting', title: 'General Settings', url: '/settings?tab=general' })
            }
            if ('features notifications alerts'.includes(lowerQuery)) {
                localResults.push({ id: 'set-feat', type: 'setting', title: 'Notifications', url: '/settings?tab=notifications' })
            }
            if ('ai assistant bot gemini prompt'.includes(lowerQuery)) {
                localResults.push({ id: 'set-ai', type: 'setting', title: 'AI Assistant Settings', url: '/settings?tab=ai' })
            }
            if ('preferences budget chart date format regional'.includes(lowerQuery)) {
                localResults.push({ id: 'set-pref', type: 'setting', title: 'Preferences & Regional', url: '/settings?tab=regional' })
            }

            setResults([...localResults, ...fetchedResults])
        } catch (error) {
            console.error('Search error:', error)
        } finally {
            setLoading(false)
        }
    }, [])

    useEffect(() => {
        const timer = setTimeout(() => {
            if (query) handleSearch(query)
        }, 300)

        return () => clearTimeout(timer)
    }, [query, handleSearch])

    useEffect(() => {
        const handleKeyDown = (e) => {
            // Cmd+K or Ctrl+K to focus
            if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
                e.preventDefault()
                inputRef.current?.focus()
                setIsOpen(true)
            }

            // Esc to close
            if (e.key === 'Escape') {
                setIsOpen(false)
                inputRef.current?.blur()
            }

            // Arrow keys for navigation
            if (isOpen && results.length > 0) {
                if (e.key === 'ArrowDown') {
                    e.preventDefault()
                    setActiveIndex(prev => (prev < results.length - 1 ? prev + 1 : prev))
                } else if (e.key === 'ArrowUp') {
                    e.preventDefault()
                    setActiveIndex(prev => (prev > 0 ? prev - 1 : prev))
                } else if (e.key === 'Enter' && activeIndex >= 0) {
                    handleSelect(results[activeIndex])
                }
            }
        }

        window.addEventListener('keydown', handleKeyDown)
        return () => window.removeEventListener('keydown', handleKeyDown)
    }, [isOpen, results, activeIndex])

    useEffect(() => {
        const handleClickOutside = (e) => {
            if (searchRef.current && !searchRef.current.contains(e.target)) {
                setIsOpen(false)
            }
        }

        document.addEventListener('mousedown', handleClickOutside)
        return () => document.removeEventListener('mousedown', handleClickOutside)
    }, [])

    const handleSelect = (result) => {
        setIsOpen(false)
        setQuery('')
        navigate(result.url)
        onSelect?.()
    }

    const getTypeIcon = (type) => {
        switch (type) {
            case 'expense': return 'fa-receipt'
            case 'goal': return 'fa-bullseye'
            case 'recurring': return 'fa-sync'
            case 'investment': return 'fa-chart-line'
            case 'loan': return 'fa-hand-holding-usd'
            case 'setting': return 'fa-cog'
            default: return 'fa-search'
        }
    }

    const groupedResults = results.reduce((acc, curr) => {
        if (!acc[curr.type]) acc[curr.type] = []
        acc[curr.type].push(curr)
        return acc
    }, {})

    return (
        <div className="global-search-container" ref={searchRef}>
            <div className="search-input-wrapper">
                <input
                    ref={inputRef}
                    type="text"
                    className="search-input"
                    placeholder={t('Search...')}
                    aria-label={t('Search')}
                    value={query}
                    onChange={(e) => {
                        setQuery(e.target.value)
                        setIsOpen(true)
                        setActiveIndex(-1)
                    }}
                    onFocus={() => setIsOpen(true)}
                />
                <i className="fas fa-search search-icon"></i>
                <span className="search-shortcut">⌘K</span>
            </div>

            {isOpen && (query.length >= 2 || loading) && (
                <div className="search-results-dropdown">
                    {loading ? (
                        <div className="search-empty">
                            <i className="fas fa-circle-notch fa-spin"></i>
                            <p>{t('Searching...')}</p>
                        </div>
                    ) : results.length > 0 ? (
                        Object.entries(groupedResults).map(([type, items]) => (
                            <div key={type} className="search-group">
                                <div className="search-group-title">{type}s</div>
                                {items.map((result, idx) => {
                                    const globalIdx = results.indexOf(result)
                                    return (
                                        <div
                                            key={result.id || globalIdx}
                                            className={`search-result-item ${activeIndex === globalIdx ? 'active' : ''}`}
                                            onClick={() => handleSelect(result)}
                                            onMouseEnter={() => setActiveIndex(globalIdx)}
                                        >
                                            <div className="result-icon">
                                                <i className={`fas ${getTypeIcon(result.type)}`}></i>
                                            </div>
                                            <div className="result-info">
                                                <div className="result-title">{result.title}</div>
                                                <div className="result-subtitle">{result.subtitle}</div>
                                            </div>
                                            {result.date && <div className="result-meta">{result.date}</div>}
                                        </div>
                                    )
                                })}
                            </div>
                        ))
                    ) : (
                        <div className="search-empty">
                            <i className="fas fa-search"></i>
                            <p>{t('No results found for "')}{query}"</p>
                        </div>
                    )}
                </div>
            )}
        </div>
    )
}

export default GlobalSearch
