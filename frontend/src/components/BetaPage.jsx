// How to join the Android beta (Google Play closed test). Linked from the app and from tester posts.
const GROUP_URL = 'https://groups.google.com/g/lifecompanion-testers'
const PACKAGE = 'com.maginfosystems.lifecompanion'
const OPT_IN_URL = `https://play.google.com/apps/testing/${PACKAGE}`
const STORE_URL = `https://play.google.com/store/apps/details?id=${PACKAGE}`
const CONTACT = 'lifecompanion.maginfosystems@gmail.com'

export default function BetaPage() {
  return (
    <div className="app">
      <header className="topbar">
        <a className="brand" href="/">Life Companion</a>
        <a className="link" href="/">Open the app</a>
      </header>

      <main className="policy beta">
        <h1>Try the Android beta</h1>
        <p>
          Life Companion is a one-minute daily check-in for mood, sleep and exercise, with gentle AI
          reflections. The Android app is in a closed test on Google Play, and we'd love your help to get it
          ready for everyone. It's free, with no ads.
        </p>

        <h2>How to join (2 minutes)</h2>
        <ol className="beta-steps">
          <li>
            <strong>Join the testers group</strong> with the Google account you use on your Android phone.
            <a className="primary small" href={GROUP_URL} target="_blank" rel="noreferrer">Join the group</a>
          </li>
          <li>
            <strong>Become a tester</strong> on Google Play, using the same Google account.
            <a className="primary small" href={OPT_IN_URL} target="_blank" rel="noreferrer">Become a tester</a>
          </li>
          <li>
            <strong>Install the app</strong> from Google Play.
            <a className="primary small" href={STORE_URL} target="_blank" rel="noreferrer">Open in Google Play</a>
          </li>
        </ol>
        <p className="muted">
          If step 2 or 3 says the app isn't available, give it a few minutes after joining the group and try
          again.
        </p>

        <h2>What helps most</h2>
        <ul>
          <li>Keep the app installed for 14 days. Google needs this before the app can go public.</li>
          <li>Do a check-in when you remember. Once a day is perfect.</li>
          <li>
            Tell us what's confusing, broken or missing:
            {' '}<a href={`mailto:${CONTACT}?subject=Life%20Companion%20beta%20feedback`}>{CONTACT}</a>.
          </li>
        </ul>

        <h2>On an iPhone or computer?</h2>
        <p>
          The beta is Android only, but you can use the same app in your browser at
          {' '}<a href="/">life-companion-web.vercel.app</a>. On an iPhone, tap Share → Add to Home Screen to
          install it.
        </p>

        <p className="muted">
          Life Companion is not medical advice. See our <a href="/privacy">privacy policy</a> and
          {' '}<a href="/terms">terms of use</a>.
        </p>
      </main>
    </div>
  )
}
