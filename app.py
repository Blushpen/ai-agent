"""DealMemory - a sales intelligence agent that never forgets a customer conversation.

Run:  streamlit run app.py
"""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# On Streamlit Community Cloud, keys live in st.secrets; expose them as env vars
# so the Hindsight and LLM clients pick them up the same way as a local .env.
try:
    for _k, _v in st.secrets.items():
        if isinstance(_v, (str, int, float, bool)):
            os.environ.setdefault(_k, str(_v))
except Exception:  # no secrets file locally
    pass

# DEMO_MODE=1 makes the public deployment read-only: visitors can generate briefs,
# emails and answers, but cannot write to (or spam) the memory banks.
DEMO_MODE = os.getenv("DEMO_MODE", "").strip().lower() in {"1", "true", "yes"}
READ_ONLY_MSG = ("🔒 Read-only public demo: writing to memory is disabled here. "
                 "Clone the repo and run it locally to try this.")

from dealmemory.agent import DealAgent  # noqa: E402
from dealmemory.memory import DealMemory, Recalled  # noqa: E402

DATA = json.loads((Path(__file__).parent / "data" / "deals.json").read_text(encoding="utf-8"))
ACCOUNTS = {a["id"]: a for a in DATA["accounts"]}

st.set_page_config(page_title="DealMemory", page_icon="🧠", layout="wide")


@st.cache_resource
def get_agent() -> DealAgent:
    return DealAgent(DealMemory())


agent = get_agent()


def show_memories(title: str, mems: list[Recalled]) -> None:
    with st.expander(f"🔎 {title} ({len(mems)} memories recalled from Hindsight)"):
        if not mems:
            st.caption("Nothing recalled.")
        for m in mems:
            st.markdown(f"- `{m.type or 'memory'}` {m.text}")


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("🧠 DealMemory")
    st.caption("Sales intelligence agent with long-term memory, powered by Hindsight.")
    acct_id = st.selectbox("Account", list(ACCOUNTS), format_func=lambda k: ACCOUNTS[k]["name"])
    acct = ACCOUNTS[acct_id]
    st.markdown(f"**{acct['name']}**  \n{acct['industry']}  \n"
                f"Deal: **{acct['deal_value']}**  \nStage: **{acct['stage']}**")
    st.divider()
    st.markdown(f"Rep: **{DATA['seller']['rep']}** · {DATA['seller']['product']}")
    st.caption(f"Memory bank: `deal-{acct_id}` + shared `sales-playbook`")
    if DEMO_MODE:
        st.info("Public demo (read-only). Code: github.com/Blushpen/ai-agent")

tab_brief, tab_log, tab_email, tab_ask, tab_close = st.tabs(
    ["📋 Pre-call brief", "📝 Log a call", "✉️ Follow-up email", "💬 Ask memory", "🏁 Close deal"])

# ---------------------------------------------------------------- brief
with tab_brief:
    st.subheader(f"Pre-call brief: {acct['name']}")
    upcoming = st.text_input("What's the next call?", "Decision call with the CFO next week")
    compare = st.toggle("Compare with a memory-less agent (before / after)", value=True)
    if st.button("Generate brief", type="primary"):
        if compare:
            left, right = st.columns(2)
            with left:
                st.markdown("#### ❌ Without memory")
                with st.spinner("Stateless LLM..."):
                    st.markdown(agent.brief(acct_id, acct["name"], upcoming, use_memory=False).text)
            with right:
                st.markdown("#### ✅ With Hindsight memory")
                with st.spinner("Recalling deal history + playbook..."):
                    ans = agent.brief(acct_id, acct["name"], upcoming, use_memory=True)
                st.markdown(ans.text)
        else:
            with st.spinner("Recalling deal history + playbook..."):
                ans = agent.brief(acct_id, acct["name"], upcoming, use_memory=True)
            st.markdown(ans.text)
        show_memories("Deal memory", ans.deal_memories)
        show_memories("Playbook memory (other deals)", ans.playbook_memories)

# ---------------------------------------------------------------- log
with tab_log:
    st.subheader("Log a call → retained in Hindsight")
    c1, c2 = st.columns(2)
    call_type = c1.selectbox("Call type", ["Discovery call", "Demo", "Technical deep dive",
                                            "Pricing call", "Follow-up call", "Negotiation"])
    call_date = c2.date_input("Date", date.today())
    held = next((c for c in acct["calls"] if acct_id == "northwind-logistics"
                 and c["date"] == "2026-11-24"), None)
    notes = st.text_area("Call notes", height=180,
                         value=held["notes"] if held else "",
                         placeholder="Who attended, what they said, objections, competitors, what you promised...")
    if DEMO_MODE:
        st.info(READ_ONLY_MSG)
    if st.button("Retain call", type="primary", disabled=DEMO_MODE or not notes.strip()):
        with st.spinner("Retaining to Hindsight and extracting CRM updates..."):
            summary = agent.log_call(acct_id, acct["name"], call_type, call_date.isoformat(), notes)
        st.success(f"Stored in memory bank `deal-{acct_id}`.")
        st.markdown(summary)

# ---------------------------------------------------------------- email
with tab_email:
    st.subheader("Draft a follow-up from memory")
    cmp_email = st.toggle("Show memory-less version too", value=False, key="cmp_email")
    if st.button("Draft email", type="primary"):
        if cmp_email:
            l, r = st.columns(2)
            with l:
                st.markdown("#### ❌ Without memory")
                st.markdown(agent.follow_up_email(acct_id, acct["name"], use_memory=False).text)
            target = r
        else:
            target = st.container()
        with target:
            if cmp_email:
                st.markdown("#### ✅ With Hindsight memory")
            with st.spinner("Recalling..."):
                ans = agent.follow_up_email(acct_id, acct["name"])
            st.markdown(ans.text)
            show_memories("Deal memory", ans.deal_memories)

# ---------------------------------------------------------------- ask
with tab_ask:
    st.subheader("Ask the deal memory anything")
    scope = st.radio("Scope", ["This account", "All deals (playbook)"], horizontal=True)
    examples = ["Who is the economic buyer and what do they care about?",
                "What did I promise them and is anything overdue?",
                "How should I handle a competitor offering a 20% discount?"]
    q = st.text_input("Question", examples[0])
    st.caption("Try: " + " · ".join(examples))
    if st.button("Ask", type="primary"):
        with st.spinner("Recalling..."):
            ans = agent.ask(acct_id if scope == "This account" else None, q)
        st.markdown(ans.text)
        if ans.deal_memories:
            show_memories("Deal memory", ans.deal_memories)
        show_memories("Playbook memory", ans.playbook_memories)

# ---------------------------------------------------------------- close
with tab_close:
    st.subheader("Close the deal → teach the playbook")
    st.caption("Win/loss lessons are written to the shared `sales-playbook` bank, so every "
               "future brief on every account learns from this outcome.")
    outcome = st.radio("Outcome", ["won", "lost"], horizontal=True)
    why = st.text_area("Why did we win/lose?", height=120)
    if DEMO_MODE:
        st.info(READ_ONLY_MSG)
    if st.button("Record outcome", type="primary", disabled=DEMO_MODE or not why.strip()):
        with st.spinner("Distilling lesson and retaining to playbook..."):
            lesson = agent.close_deal(acct_id, acct["name"], outcome, date.today().isoformat(), why)
        st.success("Lesson added to `sales-playbook`.")
        st.markdown(lesson)
