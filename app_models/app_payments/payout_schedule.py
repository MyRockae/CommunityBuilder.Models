"""Platform payout cadence and eligibility (reporting now; future disbursement job later).

Env:
- ``PAYOUT_HOLD_DAYS`` — integer ≥ 1; default 14. Cadence and minimum age of a charge.
- ``PAYOUT_CYCLE_ANCHOR`` — ``YYYY-MM-DD`` (UTC date); default 2026-01-01.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from typing import Optional, Union

DEFAULT_HOLD_DAYS = 14
DEFAULT_CYCLE_ANCHOR = date(2026, 1, 1)


def hold_days() -> int:
    raw = (os.environ.get('PAYOUT_HOLD_DAYS') or '').strip()
    try:
        n = int(raw)
        if n >= 1:
            return n
    except ValueError:
        pass
    return DEFAULT_HOLD_DAYS


def cycle_anchor() -> date:
    raw = (os.environ.get('PAYOUT_CYCLE_ANCHOR') or '').strip()
    if raw:
        try:
            return datetime.strptime(raw, '%Y-%m-%d').date()
        except ValueError:
            pass
    return DEFAULT_CYCLE_ANCHOR


def next_payout_at(today: Optional[date] = None) -> date:
    """Next date on the N-day grid that is on or after ``today``."""
    today = today or date.today()
    days = hold_days()
    anchor = cycle_anchor()
    if today <= anchor:
        return anchor
    delta = (today - anchor).days
    steps = (delta + days - 1) // days
    candidate = anchor + timedelta(days=steps * days)
    if candidate < today:
        candidate = anchor + timedelta(days=(steps + 1) * days)
    return candidate


def eligibility_cutoff_date(payout_date: Optional[date] = None) -> date:
    """Latest charge date that is eligible on ``payout_date`` (inclusive)."""
    payout_date = payout_date or next_payout_at()
    return payout_date - timedelta(days=hold_days())


def eligible_as_of(
    completed_at: Optional[Union[date, datetime]],
    payout_date: Optional[date] = None,
) -> bool:
    if completed_at is None:
        return False
    d = completed_at.date() if hasattr(completed_at, 'date') else completed_at
    return d <= eligibility_cutoff_date(payout_date)
