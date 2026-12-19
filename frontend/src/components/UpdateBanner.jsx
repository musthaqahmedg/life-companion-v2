import { useRegisterSW } from 'virtual:pwa-register/react'

// How often an open app checks for a newly deployed version (1 hour).
const CHECK_EVERY_MS = 60 * 60 * 1000

// Shows "New version available" when a new deploy is ready, so an installed app
// doesn't keep running old code until it is fully closed.
export default function UpdateBanner() {
  const {
    needRefresh: [needRefresh, setNeedRefresh],
    updateServiceWorker,
  } = useRegisterSW({
    onRegisteredSW(_url, registration) {
      if (registration) setInterval(() => registration.update(), CHECK_EVERY_MS)
    },
  })

  if (!needRefresh) return null

  return (
    <div className="update-banner" role="status">
      <span>A new version of Life Companion is available.</span>
      <div className="update-banner-actions">
        <button type="button" className="primary small" onClick={() => updateServiceWorker(true)}>
          Refresh
        </button>
        <button type="button" className="secondary small" onClick={() => setNeedRefresh(false)}>
          Later
        </button>
      </div>
    </div>
  )
}
