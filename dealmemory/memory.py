"""Hindsight memory layer for DealMemory.

Memory design
-------------
* One bank per account  -> ``deal-<account_id>``
  Everything said on every call with that account: stakeholders, objections,
  competitors, promises we made. Isolating per account means a recall for
  Northwind never leaks BrightPath's pricing into a brief.
* One shared bank       -> ``sales-playbook``
  Cross-deal lessons: what we did on deals we WON and LOST. This is how the
  agent "learns" - a new deal's brief recalls tactics that worked (or blew up)
  on similar deals.
"""
from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from datetime import datetime

from hindsight_client import Hindsight

PLAYBOOK_BANK = "sales-playbook"

ACCOUNT_MISSION = (
    "You are the deal memory for a B2B sales rep selling AP automation software. "
    "Track every stakeholder (name, role, attitude), objection, competitor mention, "
    "pricing discussion, risk, and every promise or commitment the rep made, with dates."
)
PLAYBOOK_MISSION = (
    "You are a sales playbook that learns from won and lost deals. Track which "
    "objection-handling tactics, messaging angles and deal structures worked or failed, "
    "and in which kind of account (industry, buyer persona, competitor)."
)


def bank_for(account_id: str) -> str:
    return f"deal-{re.sub(r'[^a-z0-9-]', '-', account_id.lower())}"


@dataclass
class Recalled:
    text: str
    type: str


class DealMemory:
    def __init__(self, base_url: str | None = None, api_key: str | None = None):
        self.base_url = base_url or os.getenv("HINDSIGHT_BASE_URL", "http://localhost:8888")
        self.api_key = api_key or os.getenv("HINDSIGHT_API_KEY") or None
        self._known_banks: set[str] = set()

    def _call(self, method: str, **kwargs):
        """Run one Hindsight call on a fresh, short-lived client.

        The sync client drives an aiohttp session on an event loop bound to the
        calling thread. Web servers like Streamlit run each request on a different
        thread, so a long-lived shared client fails ("Timeout context manager should
        be used inside a task"). A client per call is cheap and thread-safe."""
        with Hindsight(base_url=self.base_url, api_key=self.api_key, timeout=120.0) as client:
            return getattr(client, method)(**kwargs)

    # ---------- banks ----------
    def ensure_bank(self, bank_id: str, name: str, mission: str) -> None:
        if bank_id in self._known_banks:
            return
        try:
            self._call("create_bank", bank_id=bank_id, name=name, mission=mission)
        except Exception as exc:  # already exists -> fine
            if "exist" not in str(exc).lower() and "409" not in str(exc):
                # Banks are also auto-created on first retain, so don't fail hard.
                print(f"[memory] create_bank({bank_id}) warning: {exc}")
        self._known_banks.add(bank_id)

    def ensure_account(self, account_id: str, account_name: str) -> str:
        bank = bank_for(account_id)
        self.ensure_bank(bank, f"Deal memory: {account_name}", ACCOUNT_MISSION)
        return bank

    # ---------- retain ----------
    def _retain(self, **kwargs) -> None:
        """retain() with backoff: Hindsight runs LLM fact extraction on every write,
        so free-tier LLM rate limits (HTTP 429) surface here. Wait and retry."""
        for attempt in range(6):
            try:
                self._call("retain", **kwargs)
                return
            except Exception as exc:
                msg = str(exc).lower()
                if attempt < 5 and ("429" in msg or "rate limit" in msg or "quota" in msg
                                  or "output tok" in msg or "extraction failed" in msg):
                    wait = 20 * (attempt + 1)
                    print(f"[memory] LLM rate-limited during retain; retrying in {wait}s")
                    time.sleep(wait)
                    continue
                raise

    def retain_call(self, account_id: str, account_name: str, call_type: str,
                    date: str, notes: str) -> None:
        """Store one sales call in the account's bank."""
        bank = self.ensure_account(account_id, account_name)
        self._retain(
            bank_id=bank,
            content=f"[{date}] {call_type} with {account_name}: {notes}",
            context=f"sales call notes - {call_type}",
            timestamp=_parse_date(date),
            document_id=f"{account_id}-{date}-{_slug(call_type)}",
            metadata={"account": account_id, "call_type": call_type},
        )

    def retain_lesson(self, account_name: str, outcome: str, date: str, lesson: str) -> None:
        """Store a cross-deal lesson (win/loss reasons, tactic outcomes) in the playbook."""
        self.ensure_bank(PLAYBOOK_BANK, "Sales playbook", PLAYBOOK_MISSION)
        self._retain(
            bank_id=PLAYBOOK_BANK,
            content=f"[{date}] Deal {outcome} - {account_name}: {lesson}",
            context=f"deal outcome lesson ({outcome})",
            timestamp=_parse_date(date),
            document_id=f"lesson-{_slug(account_name)}-{date}",
            metadata={"outcome": outcome},
        )

    # ---------- recall / reflect ----------
    def recall(self, bank_id: str, query: str, budget: str = "mid",
               max_tokens: int = 3000) -> list[Recalled]:
        try:
            resp = self._call("recall", bank_id=bank_id, query=query,
                                      budget=budget, max_tokens=max_tokens)
        except Exception as exc:
            print(f"[memory] recall({bank_id}) failed: {exc}")
            return []
        return [Recalled(text=r.text, type=getattr(r, "type", "") or "")
                for r in (resp.results or [])]

    def recall_account(self, account_id: str, query: str) -> list[Recalled]:
        return self.recall(bank_for(account_id), query)

    def recall_playbook(self, query: str) -> list[Recalled]:
        return self.recall(PLAYBOOK_BANK, query)

    def reflect(self, bank_id: str, query: str, context: str | None = None) -> str:
        resp = self._call("reflect", bank_id=bank_id, query=query, budget="mid",
                                   context=context)
        return resp.text


def _parse_date(date: str) -> datetime:
    try:
        return datetime.fromisoformat(date)
    except ValueError:
        return datetime.now()


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
