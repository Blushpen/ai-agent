"""Load the deal history into Hindsight.

    python seed.py            # seed everything except the last Northwind call (logged live in the demo)
    python seed.py --all      # seed every call
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from dealmemory.memory import DealMemory  # noqa: E402

DATA = json.loads((Path(__file__).parent / "data" / "deals.json").read_text(encoding="utf-8"))
HOLD_BACK = None if "--all" in sys.argv else ("northwind-logistics", "2026-11-24")


def main() -> None:
    mem = DealMemory()
    only = [a.split("=",1)[1] for a in sys.argv if a.startswith("--only=")]
    for acct in DATA["accounts"]:
        if only and acct["id"] not in only[0].split(","):
            continue
        for call in acct["calls"]:
            if HOLD_BACK and (acct["id"], call["date"]) == HOLD_BACK:
                print(f"  (held back for live demo) {acct['name']} {call['date']}")
                continue
            mem.retain_call(acct["id"], acct["name"], call["type"], call["date"], call["notes"])
            time.sleep(12)  # stay under free-tier LLM tokens-per-minute
            print(f"  retained  {acct['name']:<22} {call['date']}  {call['type']}")
        if acct["stage"].startswith("Closed"):
            outcome = "won" if "Won" in acct["stage"] else "lost"
            last = acct["calls"][-1]
            mem.retain_lesson(acct["name"], outcome, last["date"],
                              f"{acct['industry']}, {acct['deal_value']}. {last['notes']}")
            print(f"  playbook  {acct['name']:<22} lesson ({outcome})")
    print("Done. Hindsight is now extracting facts in the background on some setups; "
          "give it ~30s before the first recall.")


if __name__ == "__main__":
    main()
