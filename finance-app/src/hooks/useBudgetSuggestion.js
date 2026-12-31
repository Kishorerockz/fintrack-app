import { useState } from 'react'
import api from '../services/api'
import { useToast } from '../components/Toast'

/** Asks the AI for a monthly budget based on the user's past spending */
export const useBudgetSuggestion = () => {
  const { showToast } = useToast()
  const [suggestion, setSuggestion] = useState(null)
  const [loading, setLoading] = useState(false)

  const ask = async () => {
    setLoading(true)
    setSuggestion(null)
    try {
      const { data } = await api.get('/api/ai/suggest-budget')
      setSuggestion(data.suggestion)
    } catch (error) {
      console.error('Budget suggestion failed:', error)
      showToast(error.response?.data?.error || error.response?.data?.message || 'Could not get a suggestion. Please try again.', 'error')
    } finally {
      setLoading(false)
    }
  }

  return { suggestion, setSuggestion, loading, ask }
}
