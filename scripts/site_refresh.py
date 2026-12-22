#!/usr/bin/env python3
"""Refresh every public tab twice a day, without sending mail.

Shanghai 08:00 opens the morning edition and stays open until 17:00.
Shanghai 17:00 opens the evening edition and stays open until midnight.
Nothing is published between midnight and 08:00. GitHub often starts late,
so a delayed runner still refreshes the open edition.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SHANGHAI = ZoneInfo("Asia/Shanghai")
MORNING = "08:00"
EVENING = "17:00"
COMMANDS = {
    "trending": [
        "scripts/github_trending_digest.py",
        "--publish",
        "--html-out",
        "digests/latest.html",
        "--text-out",
        "digests/latest.txt",
    ],
    "events": [
        "scripts/major_events.py",
        "--publish",
        "--html-out",
        "digests/events.html",
        "--text-out",
        "digests/events.txt",
    ],
    "ideas": [
        "scripts/daily_ideas.py",
        "--publish",
        "--html-out",
        "digests/ideas.html",
        "--text-out",
        "digests/ideas.txt",
    ],
    "classics": [
        "scripts/classics_digest.py",
        "--publish",
        "--html-out",
        "digests/classics.html",
        "--text-out",
        "digests/classics.txt",
    ],
}


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _stamp(now: datetime | None = None) -> datetime:
    current = now or datetime.now(SHANGHAI)
    if current.tzinfo is None:
        return current.replace(tzinfo=SHANGHAI)
    return current.astimezone(SHANGHAI)


def _minutes(value: datetime | str) -> int:
    if isinstance(value, datetime):
        return value.hour * 60 + value.minute
    return int(value[:2]) * 60 + int(value[3:])


def due_site_slot(now: datetime | None = None) -> tuple[date, str] | None:
    current = _stamp(now)
    mins = _minutes(current)
    if mins >= _minutes(EVENING):
        return current.date(), EVENING
    if _minutes(MORNING) <= mins < _minutes(EVENING):
        return current.date(), MORNING
    return None


def site_clock(now: datetime, slot: str) -> datetime:
    current = _stamp(now)
    hour, minute = int(slot[:2]), int(slot[3:])
    return datetime(current.year, current.month, current.day, hour, minute, tzinfo=SHANGHAI)


def state_root() -> Path:
    override = os.environ.get("SITE_STATE_DIR", "").strip()
    if override:
        return Path(override)
    return repo_root() / "site-state"


def marker_path(day: date, slot: str) -> Path:
    return state_root() / day.isoformat() / slot.replace(":", "")


def slot_done(day: date, slot: str) -> bool:
    return marker_path(day, slot).is_file()


def mark_slot(day: date, slot: str, now: datetime) -> None:
    path = marker_path(day, slot)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_stamp(now).isoformat() + "\n", encoding="utf-8")


def publish_clock(now: datetime | None = None) -> tuple[datetime, str] | None:
    """Clock and slot for a --publish run. SITE_SLOT pins the edition."""
    current = _stamp(now)
    forced = os.environ.get("SITE_SLOT", "").strip()
    if forced in {MORNING, EVENING}:
        return site_clock(current, forced), forced
    found = due_site_slot(current)
    if found is None:
        return None
    _day, slot = found
    return site_clock(current, slot), slot


def refresh_all(now: datetime | None = None, *, force: bool | None = None) -> int:
    current = _stamp(now)
    if force is None:
        force = os.environ.get("SITE_FORCE", "").strip() == "1"
    found = due_site_slot(current)
    if found is None and not force:
        print("skip site: waiting for 08:00 or 17:00")
        return 0
    if found is None:
        slot = EVENING if current.hour >= 12 else MORNING
        day = current.date()
    else:
        day, slot = found
    if not force and slot_done(day, slot):
        print(f"already refreshed {day.isoformat()} {slot}")
        return 0

    root = repo_root()
    env = os.environ.copy()
    env["SITE_SLOT"] = slot
    env["SITE_REFRESH"] = "1"
    failed = 0
    for kind, command in COMMANDS.items():
        print("publish " + kind, flush=True)
        result = subprocess.run([sys.executable, *command], cwd=root, env=env)
        if result.returncode != 0:
            failed += 1
            print(f"publish failed: {kind}", file=sys.stderr)

    try:
        from ai_digest import refresh_brief

        refresh_brief(root, site_clock(current, slot))
    except Exception as exc:  # noqa: BLE001
        failed += 1
        print(f"ai brief refresh failed: {exc}", file=sys.stderr)

    from site_page import rebuild_site

    rebuild_site(root, site_clock(current, slot))
    if failed:
        return 1
    mark_slot(day, slot, current)
    print(f"site refreshed for {day.isoformat()} {slot}")
    return 0


def main(argv: list[str] | None = None) -> int:
    del argv
    return refresh_all()


if __name__ == "__main__":
    raise SystemExit(main())
