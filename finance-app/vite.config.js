import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

// https://vitejs.dev/config/
export default defineConfig({
  base: '/',  // Use absolute paths for nested routing
  plugins: [
    react(),
    VitePWA({
      registerType: 'prompt', // UpdateNotification decides when, so nobody loses what they are typing
      injectRegister: false,
      includeAssets: ['favicon.svg', 'robots.txt', 'apple-touch-icon.png'],
      manifest: {
        name: 'FinTrack - Personal Finance Manager',
        short_name: 'FinTrack',
        description: 'Track your expenses, manage budgets, and get AI-powered financial insights',
        theme_color: '#7d1a2e',
        background_color: '#7d1a2e',
        display: 'standalone',
        orientation: 'portrait',
        scope: '/',
        id: '/',
        start_url: '/open',
        lang: 'en',
        categories: ['finance'],
        shortcuts: ['Add expense:/add_expense', 'Transactions:/transactions', 'Statistics:/analytics'].map(item => {
          const [name, url] = item.split(':')
          return { name, url, icons: [{ src: '/pwa-192x192.png', sizes: '192x192' }] }
        }),
        icons: [
          {
            src: '/pwa-192x192.png',
            sizes: '192x192',
            type: 'image/png'
          },
          {
            src: '/pwa-512x512.png',
            sizes: '512x512',
            type: 'image/png'
          },
          {
            src: '/pwa-512x512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'maskable'
          }
        ]
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,ico,png,svg,woff,woff2}'],
        // Scripts of the other languages are downloaded only when they are needed
        globIgnores: ['**/anek-{tamil,devanagari}-*', '**/*-{latin-ext,vietnamese}-*'],
        navigateFallbackDenylist: [/^\/api\//],
        importScripts: ['/notification-click.js']
      },
      devOptions: {
        enabled: false  // Disable PWA in development to prevent reload loops
      }
    })
  ],
  build: {
    assetsInlineLimit: (file) => file.endsWith('.woff2') ? false : undefined, // The security policy only allows fonts from files
    rollupOptions: {
      output: {
        // Libraries change less often than the site, so browsers can keep them between versions
        manualChunks: {
          react: ['react', 'react-dom', 'react-router-dom'],
          charts: ['chart.js', 'react-chartjs-2']
        }
      }
    }
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.js'
  },
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      '/profile_pics': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      }
    }
  }
})
