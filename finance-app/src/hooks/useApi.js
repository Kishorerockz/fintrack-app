import { canNotify } from '../services/notificationService'
/**
 * Custom React Query hooks for API calls
 * Replaces manual API calls with cached, optimized queries
 */

import { format } from 'date-fns'
import { useQuery, useInfiniteQuery, useMutation, useQueryClient, keepPreviousData } from '@tanstack/react-query'
import api, { renewLogin } from '../services/api'
import { queryKeys, refreshMoney } from '../lib/queryClient'

// ===== AUTHENTICATION =====

export const useAuthCheck = () => {
  return useQuery({
    queryKey: queryKeys.authCheck,
    queryFn: async () => {
      let { data } = await api.get('/api/check_auth')
      if (!data.authenticated && await renewLogin()) ({ data } = await api.get('/api/check_auth'))
      return data
    },
    staleTime: Infinity, // Auth state rarely changes
    networkMode: 'always', // Offline, it must fail instead of waiting, so the page can say so
    refetchOnReconnect: true,
  })
}

// ===== DASHBOARD =====

export const useDashboard = (filter = 'all') => {
  return useQuery({
    queryKey: queryKeys.dashboard(filter),
    refetchOnMount: 'always', // Totals change whenever an expense, budget or income is saved
    queryFn: async () => {
      const { data } = await api.get(`/api/dashboard?filter=${filter}`)
      return data
    },
    staleTime: 120000,        // Data fresh for 2 minutes (was 5 seconds)
    cacheTime: 600000,        // Cache for 10 minutes
    refetchOnWindowFocus: false, // Don't refetch on every tab switch
  })
}

// ===== EXPENSES =====

export const useExpenses = () => {
  return useQuery({
    queryKey: queryKeys.expenses,
    queryFn: async () => {
      const { data } = await api.get('/api/expenses')
      return data.expenses || []
    },
    staleTime: 120000,
    cacheTime: 600000,
    refetchOnWindowFocus: false,
  })
}

export const useExpense = (id) => {
  return useQuery({
    queryKey: queryKeys.expense(id),
    queryFn: async () => {
      const { data } = await api.get(`/api/expenses/${id}`)
      return data
    },
    enabled: !!id, // Only fetch if ID exists
  })
}

export const useAddExpense = () => {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: async (expenseData) => {
      const { data } = await api.post('/api/expenses', expenseData)
      return data
    },
    onMutate: async (expenseData) => {
      // Cancel any outgoing refetches so they don't overwrite our optimistic update
      await queryClient.cancelQueries({ queryKey: queryKeys.expenses })

      // Snapshot the previous value for rollback
      const previousExpenses = queryClient.getQueryData(queryKeys.expenses)

      // Optimistically add the new expense at the top of the list
      const tempExpense = {
        id: `temp_${Date.now()}`,
        ...expenseData,
        date: expenseData.date || format(new Date(), 'yyyy-MM-dd'),
        created_at: new Date().toISOString(),
        _optimistic: true,
      }
      queryClient.setQueryData(queryKeys.expenses, (old) =>
        old ? [tempExpense, ...old] : [tempExpense]
      )

      return { previousExpenses }
    },
    onError: (_err, _variables, context) => {
      // Roll back to the snapshot on error
      if (context?.previousExpenses !== undefined) {
        queryClient.setQueryData(queryKeys.expenses, context.previousExpenses)
      }
    },
    onSettled: () => {
      // Always refetch after settle to sync with server
      refreshMoney(queryClient)
    },
  })
}

export const useUpdateExpense = () => {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: async ({ id, ...expenseData }) => {
      const { data } = await api.put(`/api/expenses/${id}`, expenseData)
      return data
    },
    onSuccess: () => { refreshMoney(queryClient) },
  })
}

export const useDeleteExpense = () => {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: async (id) => {
      const { data } = await api.delete(`/api/expenses/${id}`)
      return data
    },
    onSuccess: () => { refreshMoney(queryClient) },
  })
}

// ===== BUDGET =====

export const useBudget = () => {
  return useQuery({
    queryKey: queryKeys.budget,
    queryFn: async () => {
      const { data } = await api.get('/api/budget')
      return data
    },
    staleTime: 120000,
    cacheTime: 600000,
    refetchOnWindowFocus: false,
  })
}

export const useSetBudget = () => {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: async (budgetData) => {
      const { data } = await api.post('/api/set_budget', budgetData)
      return data
    },
    onSuccess: () => {
      queryClient.refetchQueries({ queryKey: queryKeys.budget })
      queryClient.refetchQueries({ predicate: (query) => query.queryKey[0] === 'dashboard' })
    },
  })
}

// ===== ALERTS =====


export const useFinancials = () => {
  return useQuery({
    queryKey: ['financials'],
    queryFn: async () => {
      const res = await api.get('/api/financials')
      return res.data
    }
  })
}

// Alerts closed before the server remembered them
const moveClosedAlerts = async () => {
  const closed = localStorage.getItem('dismissedAlerts')
  if (!closed) return
  localStorage.removeItem('dismissedAlerts')
  await api.post('/api/alerts/dismiss', { ids: JSON.parse(closed) }).catch(() => {})
}

export const useAlerts = () => {
  return useQuery({
    queryKey: queryKeys.alerts,
    queryFn: async () => {
      await moveClosedAlerts()
      return (await api.get('/api/alerts')).data
    },
    refetchInterval: 300000, // 5 minutes
    refetchIntervalInBackground: canNotify(), // In another tab, only people with browser notifications need them
    staleTime: 60000, // 1 minute
  })
}

/** Reading or closing alerts. The screen changes at once, and the server remembers it for all devices. */
export const useAlertActions = () => {
  const queryClient = useQueryClient()
  const change = (action, ids, update) => {
    queryClient.setQueryData(queryKeys.alerts, data => data && { ...data, alerts: update(data.alerts) })
    api.post(`/api/alerts/${action}`, { ids }).catch(error => console.error('Could not update the alerts:', error))
  }
  return {
    markRead: (ids) => change('read', ids, alerts => alerts.map(alert => ids.includes(alert.id) ? { ...alert, read: true } : alert)),
    dismiss: (ids) => change('dismiss', ids, alerts => alerts.filter(alert => !ids.includes(alert.id)))
  }
}

export const useGenerateAudit = () => {
  return useMutation({
    mutationFn: async () => {
      const res = await api.get('/api/ai/audit')
      return res.data
    }
  })
}

export const useSavingsGoal = () => {
  return useQuery({
    queryKey: queryKeys.savingsGoal,
    queryFn: async () => {
      const { data } = await api.get('/api/savings_goal')
      return data
    },
  })
}

// ===== LOANS & EMIs =====

export const useLoans = () => {
  return useQuery({
    queryKey: queryKeys.loans,
    queryFn: async () => {
      const { data } = await api.get('/api/loans')
      return data.loans || []
    },
  })
}

export const useEMIs = () => {
  return useQuery({
    queryKey: queryKeys.emis,
    queryFn: async () => {
      const { data } = await api.get('/api/emis')
      return data.emis || []
    },
  })
}

// ===== USER =====

export const useUserProfile = () => {
  return useQuery({
    queryKey: queryKeys.userProfile,
    queryFn: async () => {
      const { data } = await api.get('/api/user/profile')
      return data.user
    },
  })
}

export const useUserPreferences = () => {
  return useQuery({
    queryKey: queryKeys.userPreferences,
    queryFn: async () => {
      const { data } = await api.get('/api/user/preferences')
      return data
    },
  })
}

export const useUpdatePreferences = () => {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: async (preferences) => {
      const { data } = await api.post('/api/user/preferences', preferences)
      return data
    },
    onSuccess: () => {
      queryClient.refetchQueries({ queryKey: queryKeys.userPreferences })
    },
  })
}

// ===== ALERTS =====


// ===== ACCOUNTS =====

export const useAccounts = () => {
  return useQuery({
    queryKey: queryKeys.accounts,
    queryFn: async () => {
      const { data } = await api.get('/api/accounts')
      return data.accounts || []
    },
  })
}

export const useAddAccount = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (accountData) => {
      const { data } = await api.post('/api/accounts', accountData)
      return data
    },
    onSuccess: () => { refreshMoney(queryClient) },
  })
}

export const useUpdateAccount = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, ...accountData }) => {
      const { data } = await api.put(`/api/accounts/${id}`, accountData)
      return data
    },
    onSuccess: () => { refreshMoney(queryClient) },
  })
}

export const useDeleteAccount = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (id) => {
      const { data } = await api.delete(`/api/accounts/${id}`)
      return data
    },
    onSuccess: () => { refreshMoney(queryClient) },
  })
}

// ===== INCOME =====

export const useIncome = () => {
  return useQuery({
    queryKey: queryKeys.income,
    queryFn: async () => {
      const { data } = await api.get('/api/income')
      return data.incomes || []
    },
  })
}

export const useAddIncome = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (incomeData) => {
      const { data } = await api.post('/api/income', incomeData)
      return data
    },
    onSuccess: () => { refreshMoney(queryClient) },
  })
}

export const useUpdateIncome = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, ...incomeData }) => {
      const { data } = await api.put(`/api/income/${id}`, incomeData)
      return data
    },
    onSuccess: () => { refreshMoney(queryClient) },
  })
}

export const useDeleteIncome = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (id) => {
      const { data } = await api.delete(`/api/income/${id}`)
      return data
    },
    onSuccess: () => { refreshMoney(queryClient) },
  })
}

// ===== TRANSACTIONS =====

export const useTransactions = (filters) => {
  return useInfiniteQuery({
    queryKey: [...queryKeys.transactions, filters],
    refetchOnMount: 'always',
    initialPageParam: 0,
    placeholderData: keepPreviousData, // Keeps the list in place while a filter changes
    queryFn: async ({ pageParam }) => {
      const { data } = await api.get('/api/transactions', { params: { ...filters, offset: pageParam } })
      return data
    },
    getNextPageParam: (last) => {
      const loaded = last.offset + last.transactions.length
      return loaded < last.total ? loaded : undefined
    },
  })
}


// ===== WORKSPACES =====

export const useWorkspaces = () => {
  return useQuery({
    queryKey: queryKeys.workspaces || ['workspaces'],
    queryFn: async () => {
      const { data } = await api.get('/api/workspaces')
      return data.workspaces || []
    },
    staleTime: 600000, // 10 minutes - workspaces don't change often
    cacheTime: 1800000, // 30 minutes
  })
}

export const useWorkspaceExpenses = (id) => {
  return useQuery({
    queryKey: ['workspaceExpenses', id],
    refetchOnMount: 'always',
    queryFn: async () => {
      const { data } = await api.get(`/api/workspaces/${id}/expenses`)
      return data
    },
  })
}

// ===== SAVINGS, RECURRING BILLS =====

export const useSavings = () => {
  return useQuery({
    queryKey: queryKeys.savings,
    queryFn: async () => {
      const { data } = await api.get('/api/savings')
      return data.savings || []
    },
  })
}

export const useRecurringBills = () => {
  return useQuery({
    queryKey: queryKeys.recurringBills,
    queryFn: async () => {
      const { data } = await api.get('/api/recurring-expenses')
      return data.recurring_expenses || []
    },
  })
}

/** Add, change, pay or delete a savings entry, bill or EMI, then reload what depends on it */
export const useSaveRecord = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (request) => (await api.request(request)).data,
    onSuccess: () => { refreshMoney(queryClient) },
  })
}

// ===== UI STATE =====

export const useNotificationState = () => {
  const queryClient = useQueryClient()
  const { data: isOpen = false } = useQuery({
    queryKey: ['ui', 'notificationsOpen'],
    queryFn: () => false,
    initialData: false,
    staleTime: Infinity,
  })

  const toggle = () => queryClient.setQueryData(['ui', 'notificationsOpen'], old => !old)
  const setOpen = (val) => queryClient.setQueryData(['ui', 'notificationsOpen'], val)

  return { isOpen, toggle, setOpen }
}

// ===== CASH FLOW FORECAST =====

export const useForecast = () => {
  return useQuery({
    queryKey: ['forecast', 'cashflow'],
    refetchOnMount: 'always', // Totals change whenever an expense, budget or income is saved
    queryFn: async () => {
      const { data } = await api.get('/api/forecast/cashflow')
      return data
    },
    staleTime: 300000, // 5 minutes – forecast doesn't need to be live
    cacheTime: 600000,
    refetchOnWindowFocus: false,
  })
}

// ===== CATEGORY BUDGETS =====

export const useCategoryBudgets = () => {
  return useQuery({
    queryKey: ['categoryBudgets'],
    refetchOnMount: 'always', // Totals change whenever an expense, budget or income is saved
    queryFn: async () => {
      const { data } = await api.get('/api/category-budgets')
      // Sort by percentage usage desc, as the Dashboard expects
      return (data.budgets || []).sort((a, b) => b.percentage - a.percentage)
    },
    staleTime: 120000,
    cacheTime: 600000,
    refetchOnWindowFocus: false,
  })
}

export const useAddCategoryBudget = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (formData) => {
      const { data } = await api.post('/api/category-budgets', formData)
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['categoryBudgets'] })
      queryClient.refetchQueries({ predicate: (query) => query.queryKey[0] === 'dashboard' })
    },
  })
}

export const useDeleteCategoryBudget = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (budgetId) => {
      const { data } = await api.delete(`/api/category-budgets/${budgetId}`)
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['categoryBudgets'] })
      queryClient.refetchQueries({ predicate: (query) => query.queryKey[0] === 'dashboard' })
    },
  })
}

// ===== CATEGORIES =====

export const useCategories = () => {
  return useQuery({
    queryKey: ['categories'],
    queryFn: async () => {
      const { data } = await api.get('/api/user/categories')
      return data
    },
    staleTime: 300000, // 5 mins cache
  })
}

export const useAddCategory = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (categoryData) => {
      const { data } = await api.post('/api/user/categories', categoryData)
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['categories'] })
    },
  })
}

export const useDeleteCategory = () => {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (id) => {
      const { data } = await api.delete(`/api/user/categories/${id}`)
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['categories'] })
    },
  })
}

// ===== TEMPLATES =====

export const useExpenseTemplates = () => {
  return useQuery({
    queryKey: ['expenseTemplates'],
    queryFn: async () => {
      const { data } = await api.get('/api/expenses/templates')
      return data.templates || []
    },
    staleTime: 300000, // 5 mins cache
  })
}
