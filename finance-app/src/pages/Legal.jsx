import { Link } from 'react-router-dom'
import PublicPage from '../components/PublicPage'

const UPDATED = '24 December 2026'

export const Privacy = () => (
  <PublicPage title="Privacy policy">
    <p className="public-page-hint">Last updated {UPDATED}</p>

    <h2>What we store</h2>
    <ul>
      <li><strong>Your account:</strong> username, email address, a scrambled (hashed) version of your password, and any profile details you add. If you sign in with Google, we receive your name, email address and profile picture.</li>
      <li><strong>Your finances:</strong> what you enter or import, such as expenses, income, budgets, goals, loans, accounts and investments.</li>
      <li><strong>On your device:</strong> your login and a few settings, kept in your browser so you stay signed in.</li>
    </ul>

    <h2>What we use it for</h2>
    <p>To show you your own finances, send emails you ask for such as password resets, and answer your support messages.</p>

    <h2>Who else handles it</h2>
    <ul>
      <li><strong>Hosting:</strong> our website and database run on servers operated by hosting providers. The connection to the website is encrypted. We can technically access stored data, so it is not end-to-end encrypted.</li>
      <li><strong>AI features:</strong> when you use the AI chat, advice, receipt scanner or automatic categories, the text or picture and the figures needed for the answer are sent to Google's Gemini service. Nothing is sent to it if you don't use these features.</li>
      <li><strong>Phone payments:</strong> if you connect your phone, it sends us your bank's messages and the alerts of the apps you choose. We read them on our server, save the payment (amount, name, date and reference number) and don't keep the text. You can disconnect it at any time.</li>
      <li><strong>Email:</strong> messages are delivered by an email provider.</li>
    </ul>

    <h2>Sharing with other people</h2>
    <p>Other users only see expenses you share with a workspace or split with them. Everything else stays private to you.</p>

    <h2>Your choices</h2>
    <ul>
      <li>Download your data at any time in Settings, under Account and Data.</li>
      <li>Delete your account in the same place. This removes your account and your financial data from our database.</li>
      <li>For anything else, <Link to="/contact">contact us</Link>.</li>
    </ul>
  </PublicPage>
)

export const Terms = () => (
  <PublicPage title="Terms of use">
    <p className="public-page-hint">Last updated {UPDATED}</p>

    <h2>What FinTrack is</h2>
    <p>FinTrack helps you record and understand your personal finances. It does not hold money, make payments or trade for you.</p>

    <h2>Not financial advice</h2>
    <p>Predictions, scores and AI answers are automatic estimates and can be wrong. Check important figures yourself, and talk to a qualified adviser before making big decisions.</p>

    <h2>Your account</h2>
    <ul>
      <li>Give a working email address, and keep your password to yourself.</li>
      <li>You are responsible for what you enter, and for only sharing information you are allowed to share.</li>
      <li>Do not try to break the service, get into other people's accounts, or use it for anything illegal. We may close accounts that do.</li>
    </ul>

    <h2>Availability</h2>
    <p>We work to keep FinTrack running and your data safe, but we can't promise it will always be available or free of mistakes. Please download a copy of your data from time to time.</p>

    <h2>Changes and ending</h2>
    <p>We may change FinTrack or these terms, and will update the date above when we do. You can stop using FinTrack and delete your account at any time.</p>

    <h2>Questions</h2>
    <p><Link to="/contact">Contact us</Link>.</p>
  </PublicPage>
)
