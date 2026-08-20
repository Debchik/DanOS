"""Stable ID generation by scanning canonical Markdown files."""

from __future__ import annotations

import re
from datetime import date


PREFIXES = {
    "area": "AREA",
    "project": "PRJ",
    "ticket": "T",
    "inbox": "IN",
    "knowledge": "NOTE",
    "agent-worklog": "WORKLOG",
    "inbox-review": "IR",
}


def next_numeric_id(existing: set[str], prefix: str, width: int = 4) -> str:
    pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$", re.IGNORECASE)
    used = [int(match.group(1)) for value in existing if (match := pattern.match(value))]
    number = max(used, default=0) + 1
    return f"{prefix}-{number:0{width}d}"


def review_id(review_type: str, on: date) -> str:
    if review_type == "daily-review":
        return f"REV-D-{on.isoformat()}"
    iso_year, iso_week, _ = on.isocalendar()
    return f"REV-W-{iso_year}-W{iso_week:02d}"
