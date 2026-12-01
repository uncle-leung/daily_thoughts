import json
import os
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import classics_digest  # noqa: E402
from classics_art import ink_svg  # noqa: E402
from classics_bank import PIECES  # noqa: E402
from classics_pages import (  # noqa: E402
    publish_classics,
    render_detail,
    select_pieces,
    to_ordinal,
    validate_bank,
)

SHANGHAI = ZoneInfo("Asia/Shanghai")


class ClassicsDigestTest(unittest.TestCase):
    def test_bank_is_forty_readable_pieces(self) -> None:
        validate_bank()
        self.assertEqual(len(PIECES), 40)
        ids = [piece["id"] for piece in PIECES]
        self.assertEqual(len(ids), len(set(ids)))
        for piece in PIECES:
            self.assertGreaterEqual(len(piece["text"]), 20)
            self.assertIn("表达", render_detail(piece))
            self.assertIn("意境", render_detail(piece))
            self.assertIn("好在哪里", render_detail(piece))
            self.assertIn("<svg", render_detail(piece))
            self.assertIn("不是古画原件", render_detail(piece))

    def test_each_day_picks_ten_and_the_next_day_moves_on(self) -> None:
        first = date(2026, 12, 1)
        second = date(2026, 12, 2)
        later = date(2026, 12, 5)
        self.assertEqual(to_ordinal(first.year, first.month, first.day), first.toordinal())
        opening = select_pieces(first)
        following = select_pieces(second)
        self.assertEqual(len(opening), 10)
        self.assertEqual([piece["id"] for piece in opening], [piece["id"] for piece in select_pieces(later)])
        self.assertNotEqual([piece["id"] for piece in opening], [piece["id"] for piece in following])
        morning = datetime(2026, 12, 1, 8, 50, tzinfo=SHANGHAI)
        evening = datetime(2026, 12, 1, 18, 50, tzinfo=SHANGHAI)
        self.assertEqual(
            classics_digest.edition_day(morning, "08:45"),
            classics_digest.edition_day(evening, "18:45"),
        )
        after_midnight = datetime(2026, 12, 2, 0, 40, tzinfo=SHANGHAI)
        self.assertEqual(classics_digest.edition_day(after_midnight, "18:45"), date(2026, 12, 2))
        from mail_schedule import letter_clock

        late_runner = datetime(2026, 12, 1, 15, 40, tzinfo=SHANGHAI)
        self.assertEqual(letter_clock(late_runner, "08:45").strftime("%Y-%m-%d %H:%M"), "2026-12-01 08:45")

    def test_drawings_are_stable_and_not_copies_of_each_other(self) -> None:
        one = ink_svg(PIECES[0]["id"], PIECES[0]["motif"], PIECES[0]["seal"], "甲")
        again = ink_svg(PIECES[0]["id"], PIECES[0]["motif"], PIECES[0]["seal"], "甲")
        other = ink_svg(PIECES[1]["id"], PIECES[1]["motif"], PIECES[1]["seal"], "乙")
        self.assertEqual(one, again)
        self.assertNotEqual(one, other)
        self.assertIn("aria-label", one)

    def test_pages_publish_a_catalog_the_browser_can_rotate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            docs = Path(tmp)
            publish_classics(docs)
            catalog = json.loads((docs / "classics" / "catalog.json").read_text(encoding="utf-8"))
            self.assertEqual(len(catalog), 40)
            script = (docs / "classics" / "read.js").read_text(encoding="utf-8")
            self.assertIn("function toOrdinal", script)
            page = (docs / "classics" / f"{PIECES[0]['id']}.html").read_text(encoding="utf-8")
            self.assertIn("../index.html#classics", page)
            self.assertIn("逐句看", page)

    def test_missing_mailbox_returns_before_delivery(self) -> None:
        os.environ.pop("DIGEST_TO", None)
        os.environ.pop("MAIL_FORCE", None)
        now = datetime(2026, 12, 1, 9, 10, tzinfo=SHANGHAI)
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["MAIL_STATE_DIR"] = tmp
            with patch.object(classics_digest, "_stamp", return_value=now):
                with patch("github_trending_digest.finish_delivery") as finish:
                    self.assertEqual(classics_digest.main(["--send"]), 3)
                    finish.assert_not_called()
        os.environ.pop("MAIL_STATE_DIR", None)


if __name__ == "__main__":
    unittest.main()
