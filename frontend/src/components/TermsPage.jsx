// Plain-language terms of use. Keep in sync with what the app does.
const UPDATED = '10 December 2026'
const CONTACT = 'lifecompanion.maginfosystems@gmail.com'

export default function TermsPage() {
  return (
    <div className="app">
      <header className="topbar">
        <a className="brand" href="/">Life Companion</a>
        <a className="link" href="/">Back to the app</a>
      </header>

      <main className="policy">
        <h1>Terms of use</h1>
        <p className="muted">Last updated {UPDATED}</p>

        <p>
          Life Companion is a free personal journal run by <strong>MAG Infosystems</strong>. By creating an
          account you agree to these terms and to our <a href="/privacy">privacy policy</a>.
        </p>

        <h2>Not medical advice</h2>
        <p>
          Life Companion helps you notice patterns in your own check-ins. It is not a medical, psychological or
          emergency service, and its summaries and AI answers are not a diagnosis or treatment. For health
          concerns, talk to a qualified professional.
        </p>
        <p className="crisis">
          <strong>If you're in crisis or thinking about harming yourself</strong>, contact local emergency services
          now. In India you can call <strong>Tele-MANAS on 14416</strong> or <strong>1-800-891-4416</strong>,
          free and available 24/7.
        </p>

        <h2>Your account</h2>
        <ul>
          <li>You need to be 18 or older to use Life Companion.</li>
          <li>Keep your password private. You're responsible for what happens in your account.</li>
          <li>Use the app for your own journal only. Don't try to access other people's data, break the service, or overload it.</li>
          <li>You can delete your account at any time in Account → Delete my account.</li>
        </ul>

        <h2>Your data</h2>
        <p>
          What you write is yours. We only use it to run the app for you, as described in the
          {' '}<a href="/privacy">privacy policy</a>.
        </p>

        <h2>The service</h2>
        <ul>
          <li>Life Companion is provided free, as it is, without guarantees. Features may change, and the service may be unavailable at times.</li>
          <li>AI features have a daily limit, and AI answers can be wrong. Check anything important.</li>
          <li>We may suspend accounts that misuse the service.</li>
          <li>To the extent the law allows, MAG Infosystems isn't liable for losses from using the app.</li>
        </ul>

        <h2>Changes and contact</h2>
        <p>
          If these terms change, we'll update the date at the top of this page. Questions:
          {' '}<a href={`mailto:${CONTACT}`}>{CONTACT}</a>.
        </p>
      </main>
    </div>
  )
}
