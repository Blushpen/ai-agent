# DealMemory: demo video script (~3 min)

Before recording: run `streamlit run app.py`, zoom the browser to 125%, close notifications.
Have open: the app (localhost:8501), the Hindsight UI (localhost:9999), and `dealmemory/memory.py` in VS Code.

## 1. Intro (0:00–0:30)
**Screen:** you on camera (or the app's sidebar).
> "Hi, I'm [NAME]. I built DealMemory, a sales agent that remembers every customer conversation and learns from the deals you win and lose. Sales reps spend fifteen minutes before every call re-reading CRM notes, and still forget what they promised. I wanted an agent that just knows."

## 2. The problem (0:30–1:00)
**Screen:** Pre-call brief tab → Northwind Logistics → "Decision call with the CFO next week" → comparison toggle ON → Generate. Point at the LEFT column.
> "Here's the same LLM with no memory. It tells me to 'identify key stakeholders' and 'consider offering incentives.' Generic. And the incentives part is actively wrong for this deal, as you'll see."

## 3. Live demo (1:00–2:30)
**Screen:** RIGHT column.
> "Same model, but now it recalls from Hindsight. It knows Helen Zhao is the CFO and has final sign-off before the December 19 board. It knows she doesn't want to hear about headcount reduction. It knows Stampli offered 20% off. And look at the playbook section: it's telling me NOT to discount, because we lost Kestrel Manufacturing by discounting early, and we won Corvane Freight with a paid pilot instead."

**Screen:** expand "What Hindsight recalled".
> "Every claim is backed by a memory I can inspect. Nothing is invented."

**Screen:** VS Code → `memory.py`, the `retain_call` function.
> "Under the hood: one Hindsight bank per customer, plus a shared playbook bank. Every call is retained with its real date, so Hindsight knows Dana went from skeptic to champion."

**Screen:** Log a call tab → Retain the pre-filled Nov 24 notes → show the extracted CRM updates.
> "Let me log today's call. It's retained into Northwind's memory."

**Screen:** back to Pre-call brief → Generate again.
> "Now the brief knows Dana is our champion, and flags that I owe them a Corvane reference by December 2. That's the before/after."

**Screen:** Close deal tab → BrightPath → won → "3-year price lock instead of discount" → Record. Then Ask memory → All deals → "How should I handle a competitor offering a 20% discount?"
> "When a deal closes, the agent writes the lesson to the shared playbook, and every other deal learns from it immediately."

**Screen (optional):** Hindsight UI at localhost:9999 showing the banks and extracted facts.

## 4. Takeaway (2:30–3:00)
**Screen:** you on camera.
> "What surprised me: the biggest win wasn't retrieval, it was the write path. Deciding what to write back to memory, like turning a lost deal into a lesson, is what made the agent actually improve over time. The code's on GitHub, link below."

## Video titles
1. My Sales AI Remembered a Lost Deal and Stopped Me Repeating It
2. Same LLM, With and Without Memory: The Difference Is Wild
3. I Built a Sales Agent That Never Forgets a Customer (Hindsight)
4. Why Your AI Agent Gives Generic Advice (and the Fix)
5. Building an AI Sales Agent That Learns From Every Deal

## Thumbnail prompt (Nano Banana, attach your photo)
Generate a viral 16:9 YouTube thumbnail. Left half: a grey, faded chat bubble saying "Consider offering incentives" with a red X. Right half: a glowing green brief card listing "CFO: Helen Zhao", "DON'T discount: lost Kestrel", with a brain icon. Bold text across the top: "MY AI REMEMBERED". Put the attached person on the right edge with a surprised expression. High contrast, dark background.
