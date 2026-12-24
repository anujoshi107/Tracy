import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { ClerkProvider } from '@clerk/react'
import './index.css'
import './App.css'
import App from './App.jsx'

const PUBLISHABLE_KEY = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY

createRoot(document.getElementById('root')).render(
  <StrictMode>
    {PUBLISHABLE_KEY ? (
      <ClerkProvider publishableKey={PUBLISHABLE_KEY} afterSignOutUrl="/">
        <App />
      </ClerkProvider>
    ) : (
      <main className="auth-shell">
        <section className="panel auth-config-card">
          <span className="eyebrow">Configuration required</span>
          <h1>Missing Clerk publishable key</h1>
          <p>
            Add <code>VITE_CLERK_PUBLISHABLE_KEY</code> to{' '}
            <code>frontend/.env</code> and restart the Vite dev server.
          </p>
        </section>
      </main>
    )}
  </StrictMode>,
)
