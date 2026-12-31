const level = (max, share, status) => ({ max, score: Math.round(max * share), status })

/**
 * A score from 0 to 100. Savings and debts are measured against what this person spends and earns,
 * so the same amount can be a lot for one and little for another.
 */
export const healthScore = ({ budget, spent, income, monthlySpending, savings, debt, avgDaily, highest }) => {
  const used = budget > 0 ? spent / budget : null
  const monthsSaved = monthlySpending > 0 ? savings / monthlySpending : savings > 0 ? 3 : 0
  const monthsOwed = debt / (income || monthlySpending || 1)
  const steadiness = highest > 0 ? avgDaily / highest : null

  const factors = [
    { name: 'factor_budget_control', ...(used === null ? level(30, 1 / 3, 'none')
      : used <= 0.8 ? level(30, 1, 'excellent') : used <= 1 ? level(30, 2 / 3, 'good') : level(30, Math.max(0, 1 - (used - 1) * 2) / 2, 'poor')) },
    { name: 'factor_savings', ...(monthsSaved >= 3 ? level(25, 1, 'excellent') : monthsSaved >= 1 ? level(25, 0.7, 'good')
      : monthsSaved > 0 ? level(25, 0.4, 'fair') : level(25, 0, 'poor')) },
    { name: 'factor_debt', ...(debt <= 0 ? level(25, 1, 'excellent') : monthsOwed <= 3 ? level(25, 0.7, 'good')
      : monthsOwed <= 12 ? level(25, 0.4, 'fair') : level(25, 0.2, 'poor')) },
    { name: 'factor_consistency', ...(steadiness === null ? level(20, 0.75, 'good') : steadiness > 0.5 ? level(20, 1, 'excellent')
      : steadiness > 0.3 ? level(20, 0.75, 'good') : level(20, 0.5, 'fair')) }
  ]
  return { score: factors.reduce((sum, factor) => sum + factor.score, 0), factors }
}

/** The share of this month's income that wasn't spent, in percent. Null when no income was added. */
export const savingsRate = (income, spent) => income > 0 ? ((income - spent) / income) * 100 : null

/** Days until the budget is used up at the usual daily spending. Null without a budget or spending. */
export const budgetDays = (budget, spent, perDay) => budget > 0 && perDay > 0 ? Math.max(0, Math.floor((budget - spent) / perDay)) : null
