# Reddit post (r/SideProject) — launch

Reddit dislikes ads and likes honesty: ask for feedback, add 2–3 screenshots, and reply to every comment. Read the subreddit's self-promotion rules first.

---

**Title:**

I built a free mood journal where you can ask AI questions about your own data. It's live, I'd love honest feedback

**Body:**

Hi all! I've been building **Life Companion**: a one-minute daily check-in (mood 1–10, sleep, exercise, a short note).

**Try it:** https://life-companion-web.vercel.app (free, works on your phone, no ads)

**What it does:**

- A 4-week "mood ribbon" and 30/90-day trend charts, so patterns jump out
- An **Ask** box: type "does exercise help me the next day?" and an AI agent looks through *your* check-ins and answers with your actual numbers
- An optional 8 PM email if you haven't checked in yet (one tap to turn off)
- Installable on your home screen
- Speak your check-in instead of typing, and dark mode that follows your phone
- An MCP server, so you can connect Claude to your journal (read-only, revocable keys)

**Privacy, since it's mood data:** the AI can only read the logged-in person's data, there are no ads or trackers, and "Delete my account" removes everything right away (encrypted backup copies are cleared within 14 days). The privacy page is short and in plain English.

**What I'd love your take on:**

1. Would you actually check in daily? What would bring you back?
2. Is "ask questions about your own data" useful, or a gimmick?
3. Anything that confused you or felt broken?

Stack for the curious: FastAPI, React, MongoDB, OpenAI's open GPT-OSS model on Groq for the AI (their terms don't allow training on inputs), on Vercel.

Brutal honesty welcome!
