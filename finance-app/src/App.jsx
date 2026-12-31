import { BrowserRouter as Router, Routes, Route, Navigate, useLocation } from 'react-router-dom'
import { Suspense, useState, useEffect } from 'react'
import { QueryClientProvider } from '@tanstack/react-query'
import { queryClient } from './lib/queryClient'
import { lazyPage } from './lib/lazyPage'
import { GoogleOAuthProvider } from '@react-oauth/google'
import { AuthProvider, useAuth } from './context/AuthContext'
import { LanguageProvider } from './context/LanguageContext'
import { ThemeProvider } from './context/ThemeContext'
import { PreferencesProvider } from './context/PreferencesContext'
import { ExchangeRateProvider } from './context/ExchangeRateContext'
import './styles.css'
import ErrorBoundary from './components/ErrorBoundary'

import LoadingOverlay from './components/LoadingOverlay'
import ProtectedRoute from './components/ProtectedRoute'
import AIChatPanel from './components/AIChatPanel'

import MobileBottomNav from './components/MobileBottomNav'
import OfflineIndicator from './components/OfflineIndicator'
import PWAInstallPrompt from './components/PWAInstallPrompt'
import UpdateNotification from './components/UpdateNotification'
import { ToastProvider } from './components/Toast'
import { useAutoLogout } from './hooks/useAutoLogout'
import { useBrowserNotifications } from './hooks/useBrowserNotifications'
import SessionTimeoutModal from './components/SessionTimeoutModal'
import MainLayout from './components/MainLayout'

const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || "754539334497-b6nuc63vu1r47u7h2rpoqsdkqijvmfji.apps.googleusercontent.com";

// Lazy load pages for code splitting
const Login = lazyPage(() => import('./pages/Login'))
const Register = lazyPage(() => import('./pages/Register'))
const ForgotPassword = lazyPage(() => import('./pages/ForgotPassword'))
const Dashboard = lazyPage(() => import('./pages/Dashboard'))
const AddExpense = lazyPage(() => import('./pages/AddExpense'))
const EditExpense = lazyPage(() => import('./pages/EditExpense'))
const SetBudget = lazyPage(() => import('./pages/SetBudget'))

const Profile = lazyPage(() => import('./pages/Profile'))
const EditProfile = lazyPage(() => import('./pages/EditProfile'))
const Settings = lazyPage(() => import('./pages/Settings'))
const DebtManager = lazyPage(() => import('./pages/DebtManager'))

const AIInsights = lazyPage(() => import('./pages/AIInsights'))
const Analytics = lazyPage(() => import('./pages/Analytics'))
const CategoryBudgets = lazyPage(() => import('./pages/CategoryBudgets'))
const VerifyEmail = lazyPage(() => import('./pages/VerifyEmail'))
const ResetPassword = lazyPage(() => import('./pages/ResetPassword'))

const BudgetGoals = lazyPage(() => import('./pages/BudgetGoals'))
const Savings = lazyPage(() => import('./pages/Savings'))
const HelpCenter = lazyPage(() => import('./pages/HelpCenter'))
const CSVUploader = lazyPage(() => import('./pages/CSVUploader'))
const Achievements = lazyPage(() => import('./pages/Achievements'))
const Investments = lazyPage(() => import('./pages/Investments'))
const SharedWorkspaces = lazyPage(() => import('./pages/SharedWorkspaces'))
const WorkspaceExpenses = lazyPage(() => import('./pages/WorkspaceExpenses'))
const Splits = lazyPage(() => import('./pages/Splits'))
const PhonePayments = lazyPage(() => import('./pages/PhonePayments'))

const Accounts = lazyPage(() => import('./pages/Accounts'))
const Transactions = lazyPage(() => import('./pages/Transactions'))
const Income = lazyPage(() => import('./pages/Income'))
const More = lazyPage(() => import('./pages/More'))

const NetWorth = lazyPage(() => import('./pages/NetWorth'))
const Subscriptions = lazyPage(() => import('./pages/Subscriptions'))

const Privacy = lazyPage(() => import('./pages/Legal').then(m => ({ default: m.Privacy })))
const Terms = lazyPage(() => import('./pages/Legal').then(m => ({ default: m.Terms })))
const GetApp = lazyPage(() => import('./pages/GetApp'))
const Contact = lazyPage(() => import('./pages/Contact'))
const NotFound = lazyPage(() => import('./pages/NotFound'))

const PUBLIC_PAGES = ['/', '/login', '/register', '/forgot-password', '/verify-email', '/privacy', '/terms', '/contact', '/get-app']

/** Pages for visitors, where the app's own navigation and chat don't belong */
const isPublicPage = (pathname) => PUBLIC_PAGES.includes(pathname) || pathname.startsWith('/reset-password')

// AI chat, opened from the top bar
function ChatPanel() {
  const [isChatOpen, setIsChatOpen] = useState(false);
  const { isAuthenticated } = useAuth();
  const location = useLocation();

  // The top bar opens the chat too
  useEffect(() => {
    const openChat = () => setIsChatOpen(true);
    window.addEventListener('open-ai-chat', openChat);
    return () => window.removeEventListener('open-ai-chat', openChat);
  }, []);

  if (!isAuthenticated || isPublicPage(location.pathname)) return null;

  return <AIChatPanel isOpen={isChatOpen} onClose={() => setIsChatOpen(false)} />;
}

// Mobile Bottom Navigation Component
function MobileBottomNavWrapper() {
  const { isAuthenticated } = useAuth();
  const location = useLocation();

  // The pages people open most are fetched in advance, so they open at once
  useEffect(() => {
    if (!isAuthenticated) return;
    const timer = setTimeout(() => [Dashboard, Transactions, AddExpense, SetBudget, More].forEach(page => page.preload()), 1500);
    return () => clearTimeout(timer);
  }, [isAuthenticated]);

  if (!isAuthenticated || isPublicPage(location.pathname)) return null;

  return <MobileBottomNav />;
}

// Auto-logout wrapper component
function AutoLogoutWrapper({ children }) {
  const { isAuthenticated, logout } = useAuth() || {}
  const { showModal, dismissModal } = useAutoLogout() || {}

  return (
    <>
      {isAuthenticated && <NotificationController />}
      {isAuthenticated && showModal && (
        <SessionTimeoutModal onStay={dismissModal} onLogout={logout} />
      )}
      {children}
    </>
  )
}

// Inner component to safely run the hook only when authenticated
function NotificationController() {
  useBrowserNotifications()
  return null
}


/** Where the installed app starts: the page chosen in Settings, remembered by PreferencesContext */
const StartPage = () => <Navigate to={`/${localStorage.getItem('start-page') || 'dashboard'}`} replace />

function AppRoutes() {
  return (
    <Routes>
      {/* Auth Routes */}
      <Route path="/" element={<Login />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/verify-email" element={<VerifyEmail />} />
      <Route path="/reset-password/:token" element={<ResetPassword />} />

      <Route path="/privacy" element={<Privacy />} />
      <Route path="/terms" element={<Terms />} />
      <Route path="/contact" element={<Contact />} />
      <Route path="/get-app" element={<GetApp />} />

      {/* Protected Dashboard Routes with Persistent Layout */}
      <Route element={<ProtectedRoute><MainLayout /></ProtectedRoute>}>
        {/* Routes WITH Persistent Layout */}
        <Route path="/open" element={<StartPage />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/add_expense" element={<AddExpense />} />
        <Route path="/edit_expense/:id" element={<EditExpense />} />
        <Route path="/budget" element={<SetBudget />} />
        <Route path="/bank-sync" element={<Navigate to="/phone-payments" replace />} />
        <Route path="/phone-payments" element={<PhonePayments />} />

        <Route path="/profile" element={<Profile />} />
        <Route path="/edit_profile" element={<EditProfile />} />
        <Route path="/ai-insights" element={<AIInsights />} />
        <Route path="/help" element={<HelpCenter />} />
        <Route path="/debt-manager" element={<DebtManager />} />
        <Route path="/installments" element={<Navigate to="/debt-manager?view=emis" replace />} />
        <Route path="/recurring-expenses" element={<Navigate to="/subscriptions" replace />} />
        <Route path="/budget-goals" element={<BudgetGoals />} />
        <Route path="/achievements" element={<Achievements />} />
        <Route path="/investments" element={<Investments />} />
        <Route path="/shared-workspaces" element={<SharedWorkspaces />} />
        <Route path="/shared-workspaces/:id" element={<WorkspaceExpenses />} />
        <Route path="/splits" element={<Splits />} />
        <Route path="/net-worth" element={<NetWorth />} />
        <Route path="/subscriptions" element={<Subscriptions />} />
        {/* Existing routes that were directly under MainLayout, now under PersistentLayout */}
        <Route path="/savings" element={<Savings />} />
        <Route path="/category-budgets" element={<CategoryBudgets />} />
        <Route path="/csv-import" element={<CSVUploader />} />

        {/* New Essential Features */}
        <Route path="/accounts" element={<Accounts />} />
        <Route path="/transactions" element={<Transactions />} />
        <Route path="/income" element={<Income />} />
        <Route path="/more" element={<More />} />
      </Route>

      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}

function App() {
  return (
    <ErrorBoundary>
      <GoogleOAuthProvider clientId={GOOGLE_CLIENT_ID}>
        <QueryClientProvider client={queryClient}>
          <Router future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
            <AuthProvider>
              <ThemeProvider>
                <PreferencesProvider>
                  <ExchangeRateProvider>
                    <LanguageProvider>
                      <ToastProvider>
                        <AutoLogoutWrapper>
                          <Suspense fallback={<LoadingOverlay />}>
                            <AppRoutes />
                          </Suspense>
                          <ChatPanel />
                          <MobileBottomNavWrapper />
                          <OfflineIndicator />
                          <PWAInstallPrompt />
                          <UpdateNotification />
                        </AutoLogoutWrapper>
                      </ToastProvider>
                    </LanguageProvider>
                  </ExchangeRateProvider>
                </PreferencesProvider>
              </ThemeProvider>
            </AuthProvider>
          </Router>
        </QueryClientProvider>
      </GoogleOAuthProvider>
    </ErrorBoundary>
  )
}

export default App
