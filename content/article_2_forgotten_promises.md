# My Agent Caught the Promises Our Sales Reps Forgot, Using Hindsight

"I'll send you our SOC 2 report under NDA by the 27th."

Every B2B sales rep has said a sentence like that on a call, meant it, and then lost it somewhere between the call notes, the CRM and the next twelve meetings. The customer doesn't forget. Three weeks later, in the pricing call, that missing report is the quiet reason the IT director isn't on your side.

I built a sales agent called DealMemory, and the feature I ended up caring about most wasn't the pre-call brief or the email drafting. It was the agent's ability to answer one boring question reliably: **what did we promise this customer, and is any of it late?**

This post is about how I got there with [Hindsight](https://github.com/vectorize-io/hindsight) agent memory, and the one case where it was confidently wrong.

## Why commitments are a memory problem, not a search problem

A commitment has three parts: *what* was promised, *to whom*, and *by when*. In real call notes, those three parts are scattered across a paragraph:

> Objection from Marcus: "implementation took 5 months last time, we can't do that before Q1 close." I promised a 6-week implementation plan and our SOC 2 report under NDA by Oct 27.

Keyword search finds "SOC 2." It doesn't know that this is an *obligation*, that it belongs to *us*, or that "Oct 27" is in the past relative to today. A vector search over raw notes has the same problem: it gives you similar text, not open tasks.

What I needed was a memory layer that pulls out facts as they're written, keeps them tied to people and dates, and lets me ask about them in plain language later. That's what [Hindsight](https://hindsight.vectorize.io/) does: you `retain` raw text into a memory bank, it extracts facts, entities and timestamps, and `recall` gets them back with semantic, keyword, graph and time-based retrieval combined.

## Step 1: tell the memory bank that promises matter

Hindsight banks take a *mission*, a plain-language description of what the bank is for, which steers how facts get extracted. Mine is explicit about commitments:

```python
ACCOUNT_MISSION = (
    "You are the deal memory for a B2B sales rep selling AP automation software. "
    "Track every stakeholder (name, role, attitude), objection, competitor mention, "
    "pricing discussion, risk, and every promise or commitment the rep made, with dates."
)
```

That last clause was a late addition. Before it, the extracted facts for the call above were about Marcus's objection and the SOC 2 topic. After it, the bank also held a standalone fact along the lines of "the rep committed to send the SOC 2 report under NDA by Oct 27." Same input text, different memory, because the bank knew what to listen for.

Each customer gets its own bank (`deal-northwind-logistics`, `deal-brightpath-health`, and so on). Promises made to one customer should never show up in another customer's follow-up email.

## Step 2: retain with the real date, not "now"

The second thing that made commitments work was boring and easy to skip: passing the actual call date.

```python
def retain_call(self, account_id, account_name, call_type, date, notes):
    bank = self.ensure_account(account_id, account_name)
    self._retain(
        bank_id=bank,
        content=f"[{date}] {call_type} with {account_name}: {notes}",
        context=f"sales call notes - {call_type}",
        timestamp=_parse_date(date),
        document_id=f"{account_id}-{date}-{_slug(call_type)}",
        metadata={"account": account_id, "call_type": call_type},
    )
```

The `timestamp` is what lets the agent reason about "overdue." A promise made on Oct 20 with a due date of Oct 27, recalled on Dec 19, is late. Without the timestamp, every memory looks like it happened today, and nothing is ever overdue.

The `document_id` makes retains idempotent. Re-importing a call replaces it instead of creating a second copy of every promise, which matters a lot when you're counting open commitments.

## Step 3: ask memory the question directly

The pre-call brief does more than one recall. One of them is just the question a sales manager would ask:

```python
promises = self.memory.recall_account(
    account_id, "what did the rep promise, commit to send, or owe the customer and by when")
```

Those results get merged with the general deal recall and handed to the LLM with a strict instruction: use only recalled facts, and put commitments in their own section with overdue items flagged.

Asking narrowly mattered more than I expected. With one broad "tell me about this account" recall, commitments competed with stakeholder facts, pricing and competitors for the same token budget, and some got dropped. With a dedicated recall, they reliably came back.

## What it looked like on a real deal

The test account is Northwind Logistics, a freight company evaluating our AP automation product across four calls from October to November. I asked for a brief ahead of a decision call with the CFO. The commitments section came back like this:

> **Commitments we owe them** *(flag overdue)*
> - **6-week implementation plan**: promised 2026-10-20, **overdue** (today 2026-12-19)
> - **SOC 2 report under NDA**: promised 2026-10-20, **overdue**
> - **ROI model based on discount capture**: requested 2026-11-10, pending
> - **Accuracy case study**: pending

Four promises across three calls, each with a date, none of which appear in the prompt as a list. The agent built that list from memory.

When I then logged the latest call ("I committed to connecting them with the Corvane Freight reference by Dec 2") and ran the brief again, the new commitment appeared with its date. No schema change and no new CRM field: just another `retain`.

The same recall feeds the follow-up email drafter, so the email to the customer leads with what we owe them instead of a generic "great chatting today."

## Where it was confidently wrong

That same brief also said, in the stakeholder section, that Raj (IT Director) "confirmed SOC 2 passed on 2026-11-10."

So the SOC 2 review had happened, which means we'd almost certainly sent the report. The commitments section still flagged it as overdue.

The agent wasn't hallucinating. It was faithfully reporting two true memories: a promise was made, and a review later passed. What it didn't have was a memory that said *"the promise was fulfilled."* Nobody wrote "sent the SOC 2 report" in any call note, because to the rep that was obvious.

This is the most useful thing I learned on the project: **memory is only as good as what you write back.** Agents are good at noticing what was said. They're bad at inferring that something was *done* when nobody said so. The fix isn't a smarter prompt; it's a write path. In DealMemory, "log a call" is the place to record "sent X," and the next version adds a one-click "mark as delivered" that retains a fulfillment fact against the same bank.

## Lessons for anyone building agents that track obligations

**1. Name obligations in the bank mission.** If commitments matter, say so in the mission. Extraction follows intent.

**2. Timestamps are the feature.** "Overdue" is a time-based question. Retain with the time the thing was *said*, not the time you imported it.

**3. Give important questions their own recall.** A dedicated "what do we owe them?" recall beats hoping commitments survive a broad query.

**4. Model completion, not just creation.** If your memory only ever hears about promises being made, every promise is open forever. Design a way to write "done" back to memory.

**5. Show the receipts.** Every brief in DealMemory has an expandable panel listing the exact memories it used. When the agent flagged the SOC 2 report, I could see both memories behind it in seconds. Without that panel I'd have assumed a hallucination and lost trust in the whole feature.

If you're new to this space, Vectorize has a good explainer on [what agent memory is and how it differs from RAG](https://vectorize.io/what-is-agent-memory). The [Hindsight documentation](https://hindsight.vectorize.io/) covers banks, missions, retain and recall in detail, and the [Hindsight GitHub repo](https://github.com/vectorize-io/hindsight) gets you a local instance in one Docker command.

The full DealMemory source is on GitHub: [github.com/Blushpen/ai-agent](https://github.com/Blushpen/ai-agent).

Customers remember every promise you make. Now the agent does too.
