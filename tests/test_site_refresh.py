import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from site_refresh import due_site_slot, mark_slot, publish_clock, refresh_all, slot_done  # noqa: E402

SHANGHAI = ZoneInfo("Asia/Shanghai")


class SiteRefreshTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("SITE_STATE_DIR")
        os.environ["SITE_STATE_DIR"] = self._tmp.name
        os.environ.pop("SITE_FORCE", None)
        os.environ.pop("SITE_SLOT", None)

    def tearDown(self) -> None:
        if self._old is None:
            os.environ.pop("SITE_STATE_DIR", None)
        else:
            os.environ["SITE_STATE_DIR"] = self._old
        os.environ.pop("SITE_FORCE", None)
        os.environ.pop("SITE_SLOT", None)
        self._tmp.cleanup()

    def test_morning_opens_at_eight_and_evening_opens_at_seventeen(self) -> None:
        early = datetime(2026, 12, 22, 7, 50, tzinfo=SHANGHAI)
        morning = datetime(2026, 12, 22, 8, 0, tzinfo=SHANGHAI)
        late_morning = datetime(2026, 12, 22, 16, 40, tzinfo=SHANGHAI)
        delayed_morning = datetime(2026, 12, 23, 9, 58, tzinfo=SHANGHAI)
        evening = datetime(2026, 12, 22, 17, 0, tzinfo=SHANGHAI)
        night = datetime(2026, 12, 22, 23, 10, tzinfo=SHANGHAI)
        self.assertIsNone(due_site_slot(early))
        self.assertEqual(due_site_slot(morning), (morning.date(), "08:00"))
        self.assertEqual(due_site_slot(late_morning), (late_morning.date(), "08:00"))
        self.assertEqual(due_site_slot(delayed_morning), (delayed_morning.date(), "08:00"))
        self.assertEqual(due_site_slot(evening), (evening.date(), "17:00"))
        self.assertEqual(due_site_slot(night), (night.date(), "17:00"))
        clock, slot = publish_clock(late_morning)
        self.assertEqual(slot, "08:00")
        self.assertEqual(clock.strftime("%H:%M"), "08:00")

    def test_a_finished_edition_is_not_refreshed_again(self) -> None:
        now = datetime(2026, 12, 22, 8, 20, tzinfo=SHANGHAI)
        mark_slot(now.date(), "08:00", now)
        self.assertTrue(slot_done(now.date(), "08:00"))
        with patch("site_refresh.subprocess.run") as run:
            code = refresh_all(now)
        self.assertEqual(code, 0)
        run.assert_not_called()

    def test_an_open_edition_publishes_every_tab_without_sending_mail(self) -> None:
        now = datetime(2026, 12, 22, 17, 12, tzinfo=SHANGHAI)
        with patch("site_refresh.subprocess.run", return_value=type("Proc", (), {"returncode": 0})()) as run:
            with patch("ai_digest.refresh_brief", return_value={"day": "2026-12-22", "items": []}):
                with patch("site_page.rebuild_site"):
                    code = refresh_all(now)
        self.assertEqual(code, 0)
        self.assertEqual(run.call_count, 4)
        commands = [" ".join(call.args[0]) for call in run.call_args_list]
        self.assertTrue(all("--publish" in command for command in commands))
        self.assertTrue(all("--send" not in command for command in commands))
        self.assertTrue(slot_done(now.date(), "17:00"))

    def test_before_morning_does_not_refresh(self) -> None:
        now = datetime(2026, 12, 22, 7, 1, tzinfo=SHANGHAI)
        with patch("site_refresh.subprocess.run") as run:
            code = refresh_all(now)
        self.assertEqual(code, 0)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
