# 🧠 DealMemory: a sales agent that never forgets a customer conversation

Sales reps waste hours re-reading CRM notes before every call, and still walk in having forgotten that the CFO hates headcount-reduction pitches or that they promised a SOC 2 report two weeks ago.

**DealMemory** is a sales intelligence agent built on **[Hindsight](https://github.com/vectorize-io/hindsight)** agent memory. It remembers every stakeholder, objection, competitor mention, pricing discussion and promise across a deal cycle. It also **learns from won and lost deals**, so the next deal's brief includes tactics that actually worked.

## The before/after

| Without memory (stateless LLM) | With Hindsight memory |
|---|---|
| "Identify key stakeholders. Address pricing concerns. Highlight ROI." | "Helen Zhao (CFO) has final sign-off before the Dec 19 board. She does **not** want headcount-reduction talk; lead with the $240k early-pay discount capture. Stampli offered 20% off. Don't discount: on Kestrel, discounting early destroyed price credibility and we lost. Offer a paid pilot instead of a discount, like we did to win Corvane. ⚠️ You owe them the Corvane reference by Dec 2." |

## Features

- **📋 Pre-call brief:** recalls the deal history plus cross-deal playbook lessons and writes a brief. A toggle shows the memory-less answer side by side.
- **📝 Log a call:** paste call notes; they are `retain`ed into the account's memory bank and CRM updates are extracted.
- **✉️ Follow-up email:** drafted from what was actually said and promised.
- **💬 Ask memory:** questions like "what did I promise and is anything overdue?", against one account or all deals.
- **🏁 Close deal:** distils a win/loss lesson and retains it to the shared `sales-playbook` bank. **Every future brief, on every account, gets smarter.**

## How Hindsight memory is used

```
            ┌────────────── Streamlit UI ──────────────┐
            │ brief · log call · email · ask · close   │
            └───────────────────┬──────────────────────┘
                                │
                         DealAgent (Python)
            recall ▲            │ retain ▼            LLM (Groq gpt-oss-120b)
                   │            │                     writes from recalled facts only
    ┌──────────────┴────────────┴───────────────┐
    │                 Hindsight                 │
    │  deal-northwind-logistics   (per account) │
    │  deal-brightpath-health     (per account) │
    │  ...                                      │
    │  sales-playbook   (shared win/loss lessons)│
    └───────────────────────────────────────────┘
```

| Hindsight op | Where | Why |
|---|---|---|
| `create_bank(mission=...)` | [`memory.py`](dealmemory/memory.py) | One bank per account (no cross-customer leakage) plus a shared playbook bank, each with a mission that tells Hindsight what to extract |
| `retain(content, context, timestamp, document_id, metadata)` | `retain_call`, `retain_lesson` | Every call note is stored with its **real date**, so Hindsight can reason about time ("promised by Oct 27") |
| `recall(query, budget)` | `brief`, `follow_up_email`, `ask` | Multiple targeted recalls (deal facts, open commitments, similar-deal tactics) are merged into the prompt |
| Playbook loop | `close_deal` | Outcome → lesson → retained to `sales-playbook` → recalled in future briefs. **This is the learning loop.** |

The LLM is told to use **only recalled facts**. Every brief shows an expandable "What Hindsight recalled" panel, so the memory is visible and auditable.

## Run it

```bash
python -m venv .venv && .venv\Scripts\activate      # (source .venv/bin/activate on mac/linux)
pip install -r requirements.txt
cp .env.example .env       # add GROQ_API_KEY and Hindsight URL/key
```

Hindsight: either use [Hindsight Cloud](https://ui.hindsight.vectorize.io) (put the API URL and key in `.env`) or run it locally:

```bash
docker run -d --name hindsight -p 8888:8888 -p 9999:9999 \
  -e HINDSIGHT_API_LLM_PROVIDER=groq \
  -e HINDSIGHT_API_LLM_API_KEY=$GROQ_API_KEY \
  -e HINDSIGHT_API_LLM_MODEL=openai/gpt-oss-20b \
  -e HINDSIGHT_API_LLM_GROQ_SERVICE_TIER=on_demand \
  -e HINDSIGHT_API_RETAIN_CHUNK_SIZE=1500 \
  -e HINDSIGHT_API_RETAIN_MAX_COMPLETION_TOKENS=2500 \
  -e HINDSIGHT_API_LLM_MAX_CONCURRENT=1 \
  -v hindsight-data:/home/hindsight/.pg0 images.hindsight.ai/hindsight:latest
```

> **Groq free tier notes:** `GROQ_SERVICE_TIER=on_demand` is required (the default `auto` tier needs a paid plan). Smaller chunk and completion limits keep each fact-extraction call under the free tokens-per-minute cap. The memory UI is at http://localhost:9999.

Then:

```bash
python seed.py           # loads 4 accounts / 15 calls of realistic deal history
streamlit run app.py
```

## Deploy a public demo (free)

Streamlit apps need a long-running server, so they don't run on Vercel's serverless functions. Use **Streamlit Community Cloud**:

1. Create a Hindsight Cloud account at https://ui.hindsight.vectorize.io and get an API URL and key.
2. Seed it once from your machine: put the cloud URL/key in `.env`, then run `python seed.py`.
3. Go to https://share.streamlit.io, sign in with GitHub, click **Create app**, choose this repo, branch `main`, file `app.py`.
4. Under **Advanced settings → Secrets**, paste:
   ```toml
   GROQ_API_KEY = "gsk_..."
   HINDSIGHT_BASE_URL = "https://<your-hindsight-cloud-api-url>"
   HINDSIGHT_API_KEY = "hsk_..."
   DEMO_MODE = "1"
   ```
5. Click **Deploy**. You get a public `https://<name>.streamlit.app` link.

`DEMO_MODE=1` makes the public app read-only: visitors can generate briefs, emails and answers, but "Log a call" and "Close deal" are disabled so nobody can write junk into the memory banks.

## Demo script (60 seconds)

1. **Northwind Logistics → Pre-call brief** with the comparison on. The left side is generic; the right side names Helen the CFO, the Stampli 20% discount, the Dec 19 board deadline, and quotes the Kestrel loss and the Corvane win from the playbook.
2. **Log a call:** retain the Nov 24 follow-up (pre-filled). Regenerate the brief: it now knows Dana is the champion and flags the Corvane reference you owe by Dec 2.
3. **Close deal:** mark BrightPath as won ("3-year price lock instead of a discount"). Ask the playbook: *"How should I handle a competitor offering a 20% discount?"* The new lesson shows up.

## Data

`data/deals.json` contains synthetic but realistic deal history for an AP-automation vendor: 4 accounts (2 open, 1 won, 1 lost), with named stakeholders, ERP systems, competitors (Stampli, Coupa, BILL), pricing and commitments.

## Project layout

```
app.py                 Streamlit UI
seed.py                Loads deal history into Hindsight
dealmemory/memory.py   Hindsight wrapper: banks, retain, recall
dealmemory/agent.py    Agent logic: brief, email, ask, log, close→playbook
dealmemory/llm.py      Groq client with retry + model fallback
data/deals.json        Synthetic deal history
```
