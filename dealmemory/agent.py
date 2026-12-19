"""DealMemory agent: turns Hindsight recall into pre-call briefs, follow-ups and answers."""
from __future__ import annotations

from dataclasses import dataclass, field

from . import llm
from .memory import DealMemory, Recalled, bank_for

SELLER = ("You work for Ledgerline, which sells Ledgerline AP Automation (invoice capture, "
          "3-way matching, approval workflows, ERP sync) to mid-market finance teams.")


@dataclass
class AgentAnswer:
    text: str
    deal_memories: list[Recalled] = field(default_factory=list)
    playbook_memories: list[Recalled] = field(default_factory=list)


def _fmt(mems: list[Recalled]) -> str:
    return "\n".join(f"- {m.text}" for m in mems) or "(nothing recalled)"


class DealAgent:
    def __init__(self, memory: DealMemory):
        self.memory = memory

    # ------------------------------------------------------------------ brief
    def brief(self, account_id: str, account_name: str, upcoming: str,
              use_memory: bool = True) -> AgentAnswer:
        if not use_memory:
            text = llm.chat(
                f"You are a sales assistant. {SELLER}",
                f"I have a call with {account_name} coming up: {upcoming}. "
                "Write me a pre-call brief with stakeholders, open objections, competitors, "
                "commitments I made, risks and recommended talk track. Keep it under 250 words.",
            )
            return AgentAnswer(text)

        deal = self.memory.recall_account(
            account_id,
            f"stakeholders, objections, competitors, pricing, risks and commitments for {account_name}",
        )
        promises = self.memory.recall_account(
            account_id, "what did the rep promise, commit to send, or owe the customer and by when")
        deal = _dedupe(deal + promises)
        playbook = self.memory.recall_playbook(
            f"tactics that won or lost deals similar to {account_name}: " + _fmt(deal[:6]))

        text = llm.chat(
            "You are DealMemory, a sales intelligence agent with long-term memory of every "
            f"customer conversation. {SELLER} Only state facts that appear in the recalled "
            "memories; if something is unknown, say so. Cite dates where available.",
            f"Upcoming call with {account_name}: {upcoming}\n\n"
            f"RECALLED DEAL MEMORY:\n{_fmt(deal)}\n\n"
            f"RECALLED PLAYBOOK (lessons from other won/lost deals):\n{_fmt(playbook)}\n\n"
            "Write a pre-call brief in markdown with these sections:\n"
            "**Where the deal stands** (2 lines)\n**Stakeholders** (name - role - stance)\n"
            "**Open objections & how to handle them**\n**Competitors**\n"
            "**Commitments we owe them** (flag anything overdue)\n**Risks**\n"
            "**Playbook: what worked/failed on similar deals** (cite the deal name)\n"
            "**Recommended talk track** (3 bullets).\nKeep it tight: under 350 words.",
        )
        return AgentAnswer(text, deal, playbook)

    # -------------------------------------------------------------- follow-up
    def follow_up_email(self, account_id: str, account_name: str,
                        use_memory: bool = True) -> AgentAnswer:
        if not use_memory:
            return AgentAnswer(llm.chat(
                f"You are a sales assistant. {SELLER}",
                f"Draft a follow-up email to {account_name} after our latest call. Under 180 words."))
        mems = self.memory.recall_account(
            account_id, f"most recent call with {account_name}, open items, next steps, "
                        "who is the champion and what we promised")
        text = llm.chat(
            f"You are DealMemory, a sales agent with memory of every call. {SELLER} "
            "Use only facts from memory. Address the right person by name.",
            f"MEMORY:\n{_fmt(mems)}\n\nDraft a follow-up email to {account_name} after the most "
            "recent call. Reference specific open items and our commitments with dates. "
            "Subject line first. Under 180 words.")
        return AgentAnswer(text, mems)

    # ------------------------------------------------------------------- ask
    def ask(self, account_id: str | None, question: str) -> AgentAnswer:
        """Free-form question, answered from the deal bank (or playbook if no account)."""
        if account_id:
            bank = bank_for(account_id)
            mems = self.memory.recall_account(account_id, question)
        else:
            bank = None
            mems = self.memory.recall_playbook(question)
        play = self.memory.recall_playbook(question) if account_id else []
        text = llm.chat(
            f"You are DealMemory, a sales intelligence agent with long-term memory. {SELLER} "
            "Answer from the recalled memories only; say 'I don't have that in memory' if absent.",
            f"QUESTION: {question}\n\nDEAL MEMORY:\n{_fmt(mems)}\n\nPLAYBOOK:\n{_fmt(play)}")
        return AgentAnswer(text, mems if bank else [], play if bank else mems)

    # ------------------------------------------------------------- log a call
    def log_call(self, account_id: str, account_name: str, call_type: str,
                 date: str, notes: str) -> str:
        self.memory.retain_call(account_id, account_name, call_type, date, notes)
        return llm.chat(
            "Extract structured CRM updates from sales call notes. Be terse.",
            f"Notes from {call_type} with {account_name} on {date}:\n{notes}\n\n"
            "Return markdown bullets for: New stakeholders, Objections, Competitors, "
            "Commitments (owner + due date), Next step.")

    # ------------------------------------------------------------ close a deal
    def close_deal(self, account_id: str, account_name: str, outcome: str,
                   date: str, notes: str) -> str:
        """Record the outcome, distil the lesson, and write it to the shared playbook
        so every future brief can learn from it."""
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


def _dedupe(mems: list[Recalled]) -> list[Recalled]:
    seen, out = set(), []
    for m in mems:
        if m.text not in seen:
            seen.add(m.text)
            out.append(m)
    return out
