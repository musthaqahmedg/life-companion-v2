// Plain-language privacy policy. Keep it in sync with what the app actually does:
// if you add a new kind of stored data or a new outside service, update this page.

const UPDATED = '30 December 2026'
// Life Companion's own address (the parent company uses maginfosystems@gmail.com).
const CONTACT = 'lifecompanion.maginfosystems@gmail.com'

export default function PrivacyPage() {
  return (
    <div className="app">
      <header className="topbar">
        <a className="brand" href="/">Life Companion</a>
        <a className="link" href="/">Back to the app</a>
      </header>

      <main className="policy">
        <h1>Privacy policy</h1>
        <p className="muted">Last updated {UPDATED}</p>

        <p>
          Life Companion is run by <strong>MAG Infosystems</strong>. This page explains what we store,
          why, and how you can delete it. Questions: <a href={`mailto:${CONTACT}`}>{CONTACT}</a>.
        </p>

        <h2>What we store</h2>
        <ul>
          <li><strong>Your account:</strong> your email address and your password. The password is scrambled (hashed with bcrypt), so we can't read it.</li>
          <li><strong>Your name</strong>, only if you add one in Account: what the app calls you in its greeting. You can change or remove it anytime.</li>
          <li><strong>Your check-ins:</strong> the date, mood, sleep, exercise and any notes you write.</li>
          <li><strong>Claude connection tokens</strong>, if you create any: only a scrambled version (SHA-256 hash), a name you choose and the last 4 characters.</li>
          <li><strong>AI usage:</strong> a count of how many AI answers you used each day, to apply the daily limit.</li>
          <li><strong>Reminder settings</strong>, if you turn on daily reminders: on or off, your time zone, and the last day we reminded you.</li>
          <li><strong>Failed logins:</strong> when a wrong password is entered for an email, and when, to block password guessing. Cleared when you log in.</li>
          <li><strong>Password reset links</strong>, if you ask for one: a scrambled version of the link's code, when it was made and whether it was used. Each link expires after 30 minutes.</li>
          <li><strong>Email confirmation:</strong> whether you've confirmed your email address and when, and the times of the last few confirmation emails we sent (to limit resends). Reminder emails only go to confirmed addresses.</li>
          <li><strong>Error reports:</strong> if the app hits an unexpected error, we email ourselves the type of error, the page or action it happened on and where in our code. Email addresses are removed, and it never includes your check-ins, notes or password. The record is deleted after 7 days.</li>
        </ul>
        <p>We don't ask for your phone number, location or payment details, and your name is optional.</p>
        <p>To see how the app is used, we count totals once a week, such as how many people checked in and how many signed up. These counts come from our own database and never name or identify anyone. We don't use tracking scripts, advertising or analytics cookies.</p>

        <h2>Why we store it</h2>
        <p>Only to run the app for you: to log you in, show your check-ins, charts and reflections, and answer your questions about your own data.</p>
        <p>We don't sell your data, show ads, or use tracking or analytics tools.</p>

        <h2>AI features</h2>
        <p>
          When you ask for a reflection or use Ask, your recent check-ins (including notes) are sent to an
          AI service to write the answer. It's sent only when you press the button, and only your own data.
        </p>
        <p>
          We currently use <strong>Groq</strong>, which runs an open AI model (OpenAI's GPT-OSS). Groq's terms don't allow it
          to use what we send to train AI models. If we switch to <strong>Anthropic</strong> (Claude), the same
          rule applies there. If the AI isn't available, the app answers with a built-in summary instead and
          nothing is sent.
        </p>
        <p>AI answers are not medical advice.</p>

        <h2>Emails</h2>
        <p>
          We only email you when you ask to reset your password, to confirm your email, once a day if you turn on check-in
          reminders, and on Mondays if you turn on the weekly summary of your check-ins. Reminders and summaries are off
          unless you choose them, and every one has a one-click link to turn it off. These emails are sent from
          {' '}<strong>{CONTACT}</strong> through <strong>Gmail</strong> (Google), so Google handles the message on the way to you.
          We don't send newsletters or marketing.
        </p>

        <h2>Voice check-in</h2>
        <p>
          If you tap <strong>Say it instead</strong>, your browser's own speech-to-text turns your words into text.
          Depending on the browser, the audio may be processed by its maker (in Chrome, by Google). Life Companion
          never receives or stores audio, only the text, which goes into your notes so you can edit it before saving.
        </p>

        <h2>Android beta</h2>
        <p>
          If you join the Android beta, you join our <strong>Google Group</strong> and install the app through
          {' '}<strong>Google Play</strong>, so Google handles that under its own terms. As the group's owner we can see
          the email address you join with. We use it only to run the beta, and you can leave the group at any time.
        </p>

        <h2>Where it's kept</h2>
        <p>
          Your data is stored in a <strong>MongoDB Atlas</strong> database. The app runs on <strong>Vercel</strong>.
          Their servers may be outside India. Data travels over encrypted connections (HTTPS). Every night we
          make an encrypted backup of the database, stored with <strong>GitHub</strong> and deleted automatically
          after 14 days.
        </p>
        <p>
          Your browser keeps your login (access and refresh tokens) and email in its local storage so you stay
          logged in. Logging out removes them. The installable app version also stores the app's own files
          on your device so it opens quickly, but not your journal data.
        </p>

        <h2>Who can see your data</h2>
        <p>
          Only you, when logged in. Each account can only reach its own check-ins. MAG Infosystems
          doesn't look at your entries, except if needed to fix a problem you report or if required by law.
        </p>

        <h2>Your choices</h2>
        <ul>
          <li><strong>See and fix your data:</strong> everything you've entered is shown in the app, and you can edit any check-in.</li>
          <li><strong>Download your data:</strong> in Account, download your check-ins as a spreadsheet (CSV), or everything we store about you as a JSON file.</li>
          <li><strong>Delete a check-in:</strong> use Delete next to it.</li>
          <li><strong>Delete your account:</strong> go to Account → Delete my account. This removes your account, all check-ins, connection tokens, AI usage records, reset links and failed-login records right away. Copies remain only in our encrypted backups, which are deleted automatically within 14 days.</li>
          <li><strong>Anything else:</strong> email <a href={`mailto:${CONTACT}`}>{CONTACT}</a>.</li>
        </ul>

        <h2>Age</h2>
        <p>Life Companion is meant for people aged 18 and over.</p>

        <h2>Changes</h2>
        <p>If this policy changes, we'll update the date at the top of this page.</p>
      </main>
    </div>
  )
}
