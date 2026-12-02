# X (Twitter) thread

Five posts, each under 280 characters. Attach the Ask box screenshot to post 1 and the mood ribbon screenshot to post 2.

---

**1/**

I'm building Life Companion: a 1-minute daily check-in for mood, sleep and exercise.

This week I gave it an AI agent that answers questions about *your own* data.

Here's how it works 🧵

---

**2/**

Ask "does sleep affect my mood?" and Claude doesn't guess. It calls small tools on your check-ins:

• compare days above/below a threshold
• correlate two habits
• search your notes

Then it answers with your real numbers.

---

**3/**

The key design choice: the tools are locked to the logged-in user on the server.

The AI never chooses whose data to read, and every tool is read-only. Safer AND more accurate than dumping everything into a prompt.

---

**4/**

Then I turned it into an MCP server.

Make a key in the app, run one command, and Claude Code can read your journal. Keys are hashed, revocable and read-only.

---

**5/**

Stack: FastAPI, React, MongoDB, Claude, MCP Python SDK v2. All on Vercel.

Still in testing, public launch soon.

What would you ask your own mood data? 👇

#buildinpublic
