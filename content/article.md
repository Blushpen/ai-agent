# I Gave My Sales Agent Hindsight Memory and It Stopped Discounting

Before I gave my sales agent memory, I asked it to prep me for a CFO decision call. It confidently listed the stakeholders by name, and none of them existed. Then it reminded me of a "$10K discount" I had committed to. I never offered one. Two months earlier, discounting early is exactly what lost us a near-identical deal.

The model wasn't broken. It just didn't remember anything, so it filled the gaps with plausible fiction. Every prompt started from zero.

This is the story of DealMemory, the sales intelligence agent I built for B2B account executives, and of why the most important design decision wasn't the model or the prompt. It was giving the agent a real memory with [Hindsight](https://github.com/vectorize-io/hindsight).

## The problem: reps forget, and so do LLMs

If you've ever worked near a sales team, you know the ritual. Fifteen minutes before a call, the rep opens the CRM, scrolls through six weeks of notes, and tries to reconstruct who the stakeholders are, what they objected to, which competitor is in the mix, and, most dangerously, what they promised to send and forgot.

The obvious fix is to "put an LLM on it." I tried that first. I dumped CRM notes into a prompt and asked for a pre-call brief. It works for one account with three calls. It falls apart quickly:

- **Context windows aren't memory.** Stuffing every note into every prompt is slow and expensive, and the model gets worse at finding the one sentence that matters ("Helen doesn't want to hear about replacing her team").
- **Nothing compounds.** The lesson from a deal we lost in September has no path into a brief for a different account in November.
- **Time is invisible.** "I promised the SOC 2 report by Oct 27" means nothing unless the system knows what day it is now and when that was said.

What I actually wanted was an agent that behaves like a great sales manager: it remembers every conversation, and it learns from the deals you won and lost.

## What DealMemory does

DealMemory is a Python agent with a Streamlit front end. A rep can:

1. **Log a call.** Paste raw call notes. They get retained into memory with the real call date.
2. **Get a pre-call brief.** Stakeholders and their stance, open objections, competitors, commitments we owe (with overdue flags), risks, and a talk track.
3. **Draft a follow-up email** grounded in what was actually said and promised.
4. **Ask questions** like "who is the economic buyer and what do they care about?"
5. **Close a deal.** Record a win or loss, and the agent distils the lesson into a shared playbook.

That last step is what turns a note-taker into something that improves over time.

## Memory design: one bank per account, one shared playbook

[Hindsight](https://hindsight.vectorize.io/) organises memory into *banks*. Each bank has a mission that tells Hindsight what to pay attention to when it extracts facts from what you retain. My first design question was how to slice the banks.

I landed on two kinds:

- **`deal-<account>`**: one bank per customer. Everything said on every call with Northwind Logistics lives here and nowhere else. This is a hard isolation boundary: a recall for Northwind can never pull BrightPath's pricing into a brief, which matters a lot when an LLM is writing customer-facing emails.
- **`sales-playbook`**: one shared bank holding win/loss lessons across all deals.

```python
ACCOUNT_MISSION = (
    "You are the deal memory for a B2B sales rep selling AP automation software. "
    "Track every stakeholder (name, role, attitude), objection, competitor mention, "
    "pricing discussion, risk, and every promise or commitment the rep made, with dates."
)

def ensure_account(self, account_id: str, account_name: str) -> str:
    bank = bank_for(account_id)
    self.ensure_bank(bank, f"Deal memory: {account_name}", ACCOUNT_MISSION)
    return bank
```

The mission does real work. Because I told the bank to track *commitments with dates*, a call note like "I promised a 6-week implementation plan and our SOC 2 report under NDA by Oct 27" becomes a retrievable fact about an obligation, not just a sentence buried in a paragraph.

## Retain: timestamps are not optional

Every call is retained with its actual date, a stable document ID and some metadata:

```python
self._retain(
    bank_id=bank,
    content=f"[{date}] {call_type} with {account_name}: {notes}",
    context=f"sales call notes - {call_type}",
    timestamp=_parse_date(date),
    document_id=f"{account_id}-{date}-{_slug(call_type)}",
    metadata={"account": account_id, "call_type": call_type},
)
```

I initially skipped the `timestamp` and let everything default to "now." The briefs immediately got worse: the agent couldn't tell the difference between an objection raised in discovery and one that had since been resolved. Passing real dates lets Hindsight's temporal retrieval order the story correctly, so "Dana was skeptical" (Oct 6) is superseded by "Dana is now our internal champion" (Nov 24).

The `document_id` makes retains idempotent. Re-importing the same call updates it instead of duplicating it, which I hit the hard way after running my seed script twice.

## Recall: several narrow questions beat one broad one

My first brief did a single recall with the query "everything about this account." The results were fine but shallow. What worked much better was asking memory the same questions a sales manager would ask, separately, and merging the results:

```python
deal = self.memory.recall_account(
    account_id,
    f"stakeholders, objections, competitors, pricing, risks and commitments for {account_name}",
)
promises = self.memory.recall_account(
    account_id, "what did the rep promise, commit to send, or owe the customer and by when")
deal = _dedupe(deal + promises)
playbook = self.memory.recall_playbook(
    f"tactics that won or lost deals similar to {account_name}: " + _fmt(deal[:6]))
```

Notice the third query. The playbook recall is *seeded with what we just recalled about this deal*: freight company, NetSuite, Stampli as competitor, CFO focused on early-payment discounts. That's how a Northwind brief surfaces the Corvane Freight win (also freight, also NetSuite, also Stampli) without me writing any "similar account" matching logic. Hindsight's semantic and entity retrieval does the matching.

The LLM is then told to use only what was recalled, and the UI shows every recalled memory in an expandable panel under the brief. If the agent says "Helen Zhao has final sign-off before the Dec 19 board meeting," you can click and see exactly which memory that came from. For a tool reps will paste into customer emails, that auditability matters more than eloquence.

## The learning loop: closing a deal teaches every other deal

This is the part I'm proudest of, and it's about twenty lines of code:

```python
def close_deal(self, account_id, account_name, outcome, date, notes):
    self.memory.retain_call(account_id, account_name, f"Closed {outcome}", date, notes)
    history = self.memory.recall_account(account_id, "full deal history, tactics used, objections")
    lesson = llm.chat(
        f"You are a sales coach. {SELLER}",
        f"The {account_name} deal was {outcome.upper()}.\nOutcome notes: {notes}\n"
        f"Deal history:\n{_fmt(history)}\n\nWrite 3-4 sentences: the account profile "
        "(industry, buyer, competitor), what tactics worked or failed, and the reusable "
        "lesson for future deals.")
    self.memory.retain_lesson(account_name, outcome, date, lesson)
    return lesson
```

When a deal closes, the agent recalls that deal's whole history, writes a short lesson with the account profile attached, and retains it into `sales-playbook`. From then on, every brief on every account can recall it.

## Before and after

Same model, same prompt scaffold, same upcoming call: "Decision call with the CFO next week" for Northwind Logistics.

**Without memory**, the brief looked professional and was mostly invented: a stakeholder table with made-up names, objections nobody raised, and a "Commitments You Made" section listing a $10K discount and a free data-migration sprint that were never discussed. For a rep walking into a CFO call, that's worse than no brief at all.

**With Hindsight memory**, it read like a sales manager had been on every call:

> **Stakeholders:** Helen Zhao (CFO) has final sign-off, decision before the Dec 19 board meeting. Priority is early-payment discount capture, *not* headcount; she explicitly said she doesn't want to hear about replacing her team. Dana Okafor (AP Manager) moved from skeptic to champion and is drafting the business case.
>
> **Competitors:** Stampli has offered 20% off.
>
> **Commitments we owe:** Corvane Freight reference by Dec 2.
>
> **Playbook:** Kestrel Manufacturing was lost after discounting 25% early and leading with headcount reduction. Corvane Freight was won with a live demo on their own invoices, ROI framed around discount capture, and a 60-day paid pilot instead of a discount.
>
> **Talk track:** Don't match Stampli's discount; trade price for term or pilot structure.

The memory-less agent invented a discount we'd supposedly promised. The memory-backed agent told the rep not to discount, and why, citing a deal the rep might never have worked on.

## Lessons learned

**1. Design your banks around trust boundaries, not convenience.** One bank per customer felt like overkill at first. It isn't. Cross-customer leakage in an LLM-written email is a career-ending bug, and bank isolation makes it structurally impossible rather than something you hope the prompt prevents.

**2. Retain with real timestamps from day one.** Sales is a story that changes over time. Without timestamps, memory is a pile of contradictions; with them, Hindsight can tell you who changed their mind and when.

**3. Ask memory narrow questions.** Three targeted recalls beat one "tell me everything" query. Write recall queries the way an expert would interrogate the record.

**4. The compounding is in the write path.** It's tempting to think memory is about retrieval. The real leverage was deciding *what to write back*: distilling a closed deal into a lesson and retaining it where every future brief can find it.

**5. Free-tier rate limits are a design constraint.** Hindsight runs LLM-based fact extraction on every retain, so on a free LLM tier the write path is where you hit tokens-per-minute limits. I added backoff to retains and gave memory extraction its own model so it doesn't compete with the user-facing calls.

## Where this goes next

The obvious next step is wiring retain directly to call transcripts from Gong or Zoom, so reps never paste notes at all, and to CRM stage changes so close-won and close-lost lessons get written automatically. The memory layer doesn't change. That's the point.

If you're building agents that work with the same people more than once, read up on [what agent memory actually is](https://vectorize.io/what-is-agent-memory) before reaching for a bigger context window. And if you want to try the setup I used, the [Hindsight open-source repo](https://github.com/vectorize-io/hindsight) runs locally in Docker, and the [Hindsight documentation](https://hindsight.vectorize.io/) covers banks, retain, recall and reflect in detail.

The full source for DealMemory is on GitHub: [github.com/Blushpen/ai-agent](https://github.com/Blushpen/ai-agent).

My agent got better at sales not because the model got smarter, but because it finally remembered what happened.
