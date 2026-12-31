/**
 * The app's sections. The side menu shows one entry per section; pages that belong
 * together are tabs at the top of the page (see SectionTabs).
 */
export const SECTIONS = [
  { key: 'dashboard', icon: 'fa-house', tabs: [{ to: '/dashboard', key: 'dashboard' }] },
  {
    key: 'transactions',
    icon: 'fa-receipt',
    tabs: [
      { to: '/transactions', key: 'all_transactions' },
      { to: '/subscriptions', key: 'bills_and_subscriptions' },
      { to: '/phone-payments', key: 'phone_payments' },
      { to: '/csv-import', key: 'csv_import' }
    ]
  },
  { key: 'income', icon: 'fa-money-bill-wave', tabs: [{ to: '/income', key: 'income' }] },
  {
    key: 'budgets_and_goals',
    icon: 'fa-bullseye',
    tabs: [
      { to: '/budget', key: 'monthly_budget' },
      { to: '/category-budgets', key: 'category_budgets' },
      { to: '/budget-goals', key: 'budget_goals' },
      { to: '/savings', key: 'savings_label' }
    ]
  },
  {
    key: 'accounts_and_debts',
    icon: 'fa-wallet',
    tabs: [
      { to: '/accounts', key: 'accounts' },
      { to: '/investments', key: 'investments' },
      { to: '/debt-manager', key: 'debt_manager' },
      { to: '/net-worth', key: 'net_worth' }
    ]
  },
  {
    key: 'insights_label',
    icon: 'fa-chart-line',
    tabs: [
      { to: '/analytics', key: 'statistics' },
      { to: '/ai-insights', key: 'ai_insights' },
      { to: '/achievements', key: 'achievements' }
    ]
  },
  {
    key: 'shared',
    icon: 'fa-users',
    tabs: [
      { to: '/shared-workspaces', key: 'shared_workspaces' },
      { to: '/splits', key: 'bill_splits' }
    ]
  }
]

/** The tab a page belongs to. Sub-pages such as /shared-workspaces/5 belong to their parent's tab. */
export const isTabActive = (tab, pathname) => pathname === tab.to || pathname.startsWith(`${tab.to}/`)

export const findSection = (pathname) => SECTIONS.find(section => section.tabs.some(tab => isTabActive(tab, pathname)))

/** The five places at the bottom of the screen on phones. Everything else is on the More page. */
export const MAIN_TABS = [
  { to: '/dashboard', icon: 'fa-house', label: 'Home' },
  { to: '/transactions', icon: 'fa-receipt', label: 'Transactions' },
  { to: '/add_expense', icon: 'fa-plus', label: 'add_expense', isAdd: true },
  { to: '/budget', icon: 'fa-bullseye', label: 'budget' },
  { to: '/more', icon: 'fa-table-cells-large', label: 'More' }
]

/** The main tab a page belongs to */
export const findMainTab = (pathname) => {
  const section = findSection(pathname)
  return MAIN_TABS.find(tab => section && findSection(tab.to) === section) || MAIN_TABS.at(-1)
}

/** What the More page shows, in groups */
export const MORE = [
  {
    title: 'Money',
    items: [
      { to: '/income', icon: 'fa-money-bill-wave', key: 'income' },
      { to: '/accounts', icon: 'fa-building-columns', key: 'accounts' },
      { to: '/investments', icon: 'fa-seedling', key: 'investments' },
      { to: '/debt-manager', icon: 'fa-hand-holding-dollar', key: 'debt_manager' },
      { to: '/net-worth', icon: 'fa-scale-balanced', key: 'net_worth' },
      { to: '/subscriptions', icon: 'fa-calendar-check', key: 'bills_and_subscriptions' }
    ]
  },
  {
    title: 'insights_label',
    items: [
      { to: '/analytics', icon: 'fa-chart-line', key: 'statistics' },
      { to: '/ai-insights', icon: 'fa-robot', key: 'ai_insights' },
      { to: '/achievements', icon: 'fa-medal', key: 'achievements' }
    ]
  },
  {
    title: 'shared',
    items: [
      { to: '/shared-workspaces', icon: 'fa-users', key: 'shared_workspaces' },
      { to: '/splits', icon: 'fa-people-arrows', key: 'bill_splits' }
    ]
  }
]

const isForm = (pathname) => pathname === '/add_expense' || pathname.startsWith('/edit_expense/')

/** Pages with their own task: on phones the bottom menu makes room for the save button */
export const isTaskPage = isForm

const ORDER = [...SECTIONS.slice(0, 2), SECTIONS[3]].flatMap(section => section.tabs.map(tab => tab.to))
const place = (pathname) => {
  const index = ORDER.findIndex(to => isTabActive({ to }, pathname))
  if (index >= 0) return index
  if (pathname === '/more') return ORDER.length
  const later = SECTIONS.flatMap(section => section.tabs).findIndex(tab => isTabActive(tab, pathname))
  // Pages opened from More lie to the right of it, and sub-pages to the right of their parent
  return ORDER.length + 1 + (later < 0 ? 100 : later) + (pathname.split('/').length > 2 ? 0.5 : 0)
}

/** The side a page comes in from: 'next' from the right, 'back' from the left, 'up' from below */
export const pageMove = (from, to) => {
  if (!from || from === to) return 'none'
  if (isForm(to)) return 'up'
  if (isForm(from)) return 'none'
  return place(to) > place(from) ? 'next' : 'back'
}
