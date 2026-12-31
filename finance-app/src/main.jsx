import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import '@fortawesome/fontawesome-free/css/fontawesome.min.css'
import '@fortawesome/fontawesome-free/css/solid.min.css'
import './styles/fonts.css'
import './index.css'
import './styles/glassmorphism.css'

// Earlier versions kept copies of private data here
window.caches?.delete('api-cache').catch(() => {})
// The icons came from another website, now they are part of this one
window.caches?.delete('icons').catch(() => {})

ReactDOM.createRoot(document.getElementById('root')).render(
  <App />
)

// UpdateNotification registers the service worker
