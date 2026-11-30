import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { registerSW } from 'virtual:pwa-register'
import App from './App.jsx'
import { LangProvider } from './i18n/index.jsx'
import { startAutoSync } from './offline/queue.js'
import './styles.css'

registerSW({ immediate: true }) // service worker: caches the app shell for offline use (prod build only)
startAutoSync() // flush the offline queue on start, on "online", and every 10s

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <LangProvider>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </LangProvider>
  </React.StrictMode>
)
