#!/usr/bin/env python3
"""Email today's ten classical pieces. The reading pages live on the site."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from classics_pages import (  # noqa: E402
    render_letter_html,
    render_letter_text,
    select_pieces,
    subject_for,
)
from mail_schedule import (  # noqa: E402
    _stamp,
    begin_send,
    half_day_slot,
    letter_clock,
    require_recipient,
    slot_day,
)


def slot_for(now: datetime | None = None) -> str:
    return half_day_slot(now, "08:45", "18:45")


def edition_day(now: datetime, slot: str | None) -> datetime.date:
    current = _stamp(now)
    if slot:
        return slot_day(current, slot)
    return current.date()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Email the day's ten classical Chinese pieces.")
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--html-out", default="")
    parser.add_argument("--text-out", default="")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    now = _stamp()
    slot = None
    if args.send:
        slot = begin_send("classics", now)
        if slot is None:
            return 0
        if require_recipient() is None:
            return 3
        now = letter_clock(now, slot)
    elif args.publish:
        from site_refresh import publish_clock

        found = publish_clock(now)
        if found is None:
            print("skip classics: waiting for 08:00 or 17:00")
            return 0
        now, slot = found
    day = edition_day(now, slot or slot_for(now))
    pieces = select_pieces(day)
    subject = subject_for(day, pieces)
    text = render_letter_text(day, pieces)
    html_body = render_letter_html(day, pieces)
    print(f"subject: {subject}")
    if args.text_out:
        os.makedirs(os.path.dirname(args.text_out) or ".", exist_ok=True)
        Path(args.text_out).write_text(text, encoding="utf-8")
        print(f"wrote {args.text_out}")
    if args.html_out:
        os.makedirs(os.path.dirname(args.html_out) or ".", exist_ok=True)
        Path(args.html_out).write_text(html_body, encoding="utf-8")
        print(f"wrote {args.html_out}")
    if args.publish:
        from site_page import publish_generated_letter

        publish_generated_letter("classics", now, slot or "08:00", subject, html_body, text)
        return 0
    if not args.send:
        sys.stdout.write(text)
        return 0
    from mail_delivery import finish_delivery

    return finish_delivery(
        "classics",
        now,
        slot or "08:45",
        subject,
        html_body,
        text,
        "中国古代文学",
    )


if __name__ == "__main__":
    raise SystemExit(main())
