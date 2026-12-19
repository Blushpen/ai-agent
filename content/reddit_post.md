# Reddit post

Suggested subreddits: r/AI_Agents, r/LocalLLaMA, r/SideProject, r/LangChain
(Read each subreddit's rules first. Some only allow self-promo on certain days or need a flair like "Project" / "Showcase".)

Post type: Text post (works better than a bare link post on most of these subs)

---

## Title

I gave my sales agent long-term memory and it stopped recommending discounts that lost us deals

## Body

I built DealMemory, an agent that writes pre-call briefs for B2B sales reps. Sharing what I learned, because the memory design mattered far more than the model or the prompt.

**The problem:** the first version just stuffed CRM notes into the prompt. On a freight deal it said "consider offering incentives." Reasonable in general, but two months earlier we lost a near-identical deal *because* we discounted early. The agent had no way to know that.

**With persistent memory (Hindsight), same LLM:** "Don't discount. We lost Kestrel by discounting early; we won Corvane with a paid pilot."

What actually made the difference:

- **One memory bank per customer.** Recall for one account can never pull another customer's pricing into an email.
- **Retain every call with its real date, not today's date.** Timestamps mattered more than embeddings: "SOC 2 report promised Oct 20" is only useful if the agent knows that's overdue.
- **Narrow recall queries** ("what did we promise, by when?") instead of one big "summarize everything."
- **A shared playbook bank.** When a deal closes, the agent writes the win/loss lesson there, and every future brief learns from it.
- **Write "done" back to memory.** Otherwise every promise stays open forever. That one bit us.

Stack: Python, Streamlit, Hindsight for memory, Groq free tier for the LLM.

Code: https://github.com/Blushpen/ai-agent

Happy to answer questions about the memory design. I'm also curious how others handle time and stale facts in agent memory.
