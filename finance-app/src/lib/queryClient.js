/**
 * React Query Configuration
 * Provides data fetching, caching, and synchronization
 */

import { QueryClient } from '@tanstack/react-query'

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // Cache data for 30 seconds by default
      staleTime: 30 * 1000,
      // Keep unused data in cache for 5 minutes (gcTime replaces cacheTime in v5)
      gcTime: 5 * 60 * 1000,
      // services/api.js already tries again
      retry: false,
      // Don't refetch on window focus to reduce requests
      refetchOnWindowFocus: false,
      // Refetch on reconnect
      refetchOnReconnect: true,
      // Data older than staleTime is loaded again when its page opens
      refetchOnMount: true,
    },
    mutations: {
      // Retry failed mutations 0 times (user-initiated actions)
      retry: 0,
    },
  },
})

/** Reload everything that can depend on money: lists, totals, charts and account balances */
export const refreshMoney = (client) => client.invalidateQueries({
  predicate: ({ queryKey }) => queryKey[0] !== 'auth' && queryKey[0] !== 'ui',
  refetchType: 'all',
})

// Query keys for consistent cache management
export const queryKeys = {
  // Authentication
  authCheck: ['auth', 'check'],

  // Dashboard
  dashboard: (filter = 'all') => ['dashboard', filter],
  dashboardWeek: ['dashboard', 'week'],

  // Expenses
  expenses: ['expenses'],
  expense: (id) => ['expense', id],

  // Budget
  budget: ['budget'],

  // Insurance
  insurance: ['insurance'],
  insuranceItem: (id) => ['insurance', id],

  // Savings
  savings: ['savings'],
  savingsGoal: ['savingsGoal'],

  // Todos
  todos: ['todos'],
  todo: (id) => ['todo', id],

  // Loans & EMIs
  loans: ['loans'],
  loan: (id) => ['loan', id],
  emis: ['emis'],
  emi: (id) => ['emi', id],
  recurringBills: ['recurringBills'],

  // Accounts
  accounts: ['accounts'],
  account: (id) => ['account', id],

  // Income
  income: ['income'],

  // Transactions
  transactions: ['transactions'],

  // User
  userProfile: ['user', 'profile'],
  userPreferences: ['user', 'preferences'],
  alerts: ['alerts'],
}
