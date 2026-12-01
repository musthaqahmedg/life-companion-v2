# Reddit post (r/SideProject)

Reddit dislikes ads and likes honesty: ask for feedback, add 2–3 screenshots, and reply to every comment. Read the subreddit's self-promotion rules first. Leave the app link out until the privacy policy and AI limits exist; if people ask for it, say "launching soon, I'll DM you."

---

**Title:**

I built a mood journal where you can ask AI questions about your own data. Looking for feedback before launch

**Body:**

Hi all! I've been building **Life Companion** as a side project: a one-minute daily check-in (mood 1–10, sleep, exercise, a short note).

**What's working so far:**

- A 4-week "mood ribbon" so you can see patterns at a glance
- An **Ask** box: type "does exercise help me the next day?" and an AI agent looks through *your* check-ins and answers with your actual numbers (e.g. "on days with 20+ min of exercise your mood averaged 7.4 vs 5.9")
- An MCP server, so you can connect Claude to your journal (read-only, with keys you can revoke)

**What I'm unsure about, and would love your take on:**

1. Would you actually check in daily? What would make you come back?
2. Is "ask questions about your own data" useful, or a gimmick?
3. Privacy: what would you need to see before trusting an app with mood data?

Stack for the curious: FastAPI, React, MongoDB, Claude API, on Vercel.

Not launched yet. I'm fixing things like data export and account deletion first. Brutal honesty welcome!
