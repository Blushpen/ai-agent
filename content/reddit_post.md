# Reddit post

Post to (pick 1-2, a few days apart, never the same day):
- r/AI_Agents: flair "Discussion" or "Resource Request"/"Tutorial", whichever fits their current flair list
- r/LocalLLaMA: flair "Discussion" (uses gpt-oss via Groq, so it's on-topic but not local; lead with the memory design, not the product)
- r/SideProject: flair "Showcase" (self-promo is fine here)

Read each subreddit's rules first. Post as a Text post, not a link post. Stay in the thread for the first hour and answer comments: that's what keeps it from looking like an ad.

---

## Title

Same LLM, with and without long-term memory: what changed when I gave a sales agent per-customer memory banks

## Body

I built DealMemory, a side project that writes pre-call briefs for B2B sales reps. The demo runs on synthetic data (4 made-up accounts, 15 calls), but the memory design lessons were real, and they mattered far more than the model or the prompt.

**Without memory**, asked for a brief before a pricing decision call on a freight deal, the model said what you'd expect: "Identify key stakeholders. Address pricing concerns. Consider offering incentives."

**With persistent memory (Hindsight), same model, same question:** the CFO signs off before the Dec 19 board and doesn't want to hear about headcount cuts. A competitor offered 20% off. Don't match it: a previous deal was lost partly because we discounted early, and another freight deal was won with a paid pilot instead. Also, you still owe them a customer reference by Dec 2.

What actually made the difference:

- **One memory bank per customer.** Recall for one account can never pull another customer's pricing into an email.
- **Retain every call with its real date, not the date you ingested it.** Timestamps mattered more than embeddings: "send the reference by Dec 2" is only useful if the agent can tell whether Dec 2 has passed.
- **Several narrow recall queries** ("what did we promise, by when?", "what objections came up?") merged into the prompt, instead of one big "summarize everything".
- **A shared playbook bank.** When a deal closes, the agent distils a win/loss lesson and writes it there, so every future brief on every account can recall it.
- **The LLM may only use recalled facts**, and the UI shows exactly what was recalled, so you can audit every claim in the brief.

What I haven't solved: stale facts. Once a promise is fulfilled, memory still holds "we promised X". Right now the fix is to retain a newer call that says it's done and rely on timestamps, which works but feels fragile.

Stack: Python, Streamlit, Hindsight for memory, Groq (gpt-oss-120b) for the LLM. All free tier.

Code: https://github.com/Blushpen/ai-agent

How do you handle time and stale facts in agent memory? Explicit "resolved" records, expiry, something else?
