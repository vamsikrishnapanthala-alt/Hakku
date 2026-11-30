"""APERC Standards of Performance rules and the deadline / compensation maths.

The rules live in data/rules.json so they can be checked and corrected without
touching code. The model never decides what someone is owed: this file does.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

RULES_PATH = Path(__file__).parent / "data" / "rules.json"
IST = timezone(timedelta(hours=5, minutes=30))


@lru_cache(maxsize=1)
def load() -> dict:
    with RULES_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def get_rule(problem_type: str) -> dict | None:
    return next((r for r in load()["rules"] if r["id"] == problem_type), None)


def limit_hours(rule: dict, area: str) -> float:
    """Time allowed to fix the problem, in clock hours.

    Prototype simplification: 'working hours' and 'working days' are counted as
    clock hours and calendar days.
    """
    lim = rule["limit"]["town" if area == "town" else "rural"]
    value, unit = lim["value"], lim["unit"]
    if unit in ("hours", "working_hours"):
        hours = value
    else:  # days or working_days
        hours = value * 24
    return hours + lim.get("plus_days", 0) * 24


def limit_text(rule: dict, area: str) -> dict:
    lim = rule["limit"]["town" if area == "town" else "rural"]
    v, unit = lim["value"], lim["unit"]
    en = {"hours": f"{v} hours", "working_hours": f"{v} working hours", "days": f"{v} days",
          "working_days": f"{v} working days"}[unit]
    te = {"hours": f"{v} గంటల", "working_hours": f"{v} పని గంటల", "days": f"{v} రోజుల",
          "working_days": f"{v} పని దినాల"}[unit]
    if lim.get("plus_days"):
        en += f" (inspection), then {lim['plus_days']} days to replace"
        te += f" (తనిఖీ), తర్వాత {lim['plus_days']} రోజుల"
    return {"en": en, "te": te}


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=IST)


def assess(problem_type: str, area: str, registered_at: str, affected: str | None,
           now: str | None = None) -> dict:
    """Deadline, current status and the money owed for one complaint."""
    rule = get_rule(problem_type)
    if rule is None:
        raise ValueError(f"unknown problem type: {problem_type}")
    area = "town" if area == "town" else "rural"
    start = parse_time(registered_at)
    current = parse_time(now) or datetime.now(IST)
    deadline = start + timedelta(hours=limit_hours(rule, area))
    comp = rule["compensation"]
    many = affected == "many" and comp.get("each")
    rate = comp["each"] if many else comp["single"]

    overdue_hours = max(0.0, (current - deadline).total_seconds() / 3600)
    missed = overdue_hours > 0
    if comp["per_day"]:
        days_late = math.ceil(overdue_hours / 24) if missed else 0
        amount = rate * days_late
    else:
        amount = rate if missed else 0

    data = load()
    claim_by = deadline + timedelta(days=data["claim_window_days"])
    pay_by = deadline + timedelta(days=data["payment_window_days"])
    return {
        "rule": rule,
        "area": area,
        "registered_at": start.isoformat(),
        "deadline": deadline.isoformat(),
        "claim_by": claim_by.isoformat(),
        "pay_by": pay_by.isoformat(),
        "missed": missed,
        "hours_left": round(max(0.0, (deadline - current).total_seconds() / 3600), 2),
        "rate": rate,
        "per_day": comp["per_day"],
        "amount_due": amount,
        "mode": rule["mode"],
        "limit_text": limit_text(rule, area),
        "claim_to": {"en": data["claim_to_en"], "te": data["claim_to_te"]},
        "escalation": data["escalation"],
        "source": data["source"],
    }
