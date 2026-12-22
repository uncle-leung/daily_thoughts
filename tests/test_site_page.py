import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from site_page import (  # noqa: E402
    collect_day,
    latest_letters,
    open_links_in_new_tab,
    remember_letter,
    rebuild_site,
    theme_published_letter,
    with_rank_tabs,
)

SHANGHAI = ZoneInfo("Asia/Shanghai")
NOW = datetime(2026, 10, 28, 15, 0, tzinfo=SHANGHAI)
LETTER = "<!DOCTYPE html><html><head><title>每日想法 · 测试</title></head><body><p>三条已经发出的话。</p></body></html>"


class SitePageTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_sent_letter_is_on_the_page_and_marker_without_body_is_named(self) -> None:
        state = self.root / "mail-state" / "2026-10-28"
        state.mkdir(parents=True)
        (state / "trending-0900").write_text("2026-10-28T10:17:09+08:00\n", encoding="utf-8")
        remember_letter(
            self.root,
            "ideas",
            "12:01",
            datetime(2026, 10, 28, 12, 1, tzinfo=SHANGHAI),
            "每日想法 · <测试>",
            LETTER,
            "三条已经发出的话。\n",
        )
        index = rebuild_site(self.root, NOW)
        page = index.read_text(encoding="utf-8")
        self.assertIn("今日内容", page)
        self.assertIn("今天 · 2026-10-28", page)
        self.assertIn("data-letters", page)
        self.assertIn(">GITHUB TRENDING</button>", page)
        self.assertIn(">DAILY THOUGHTS</button>", page)
        self.assertIn("没有把正文留在页面上", page)
        self.assertIn("每日想法 · &lt;测试&gt;", page)
        self.assertNotIn("<测试>", page)
        self.assertIn('target="_blank"', page)
        letter = (self.root / "docs" / "letters" / "2026-10-28" / "ideas-1201.html").read_text(encoding="utf-8")
        self.assertIn("三条已经发出的话。", letter)
        rows = collect_day(self.root, "2026-10-28")
        self.assertEqual([row["kind"] for row in rows], ["trending", "ideas"])
        (state / "events-0815").write_text(
            "2026-10-28T08:20:00+08:00\nto abcdef\n",
            encoding="utf-8",
        )
        noted = collect_day(self.root, "2026-10-28")
        events = next(row for row in noted if row["kind"] == "events")
        self.assertEqual(events["sentAt"], "2026-10-28T08:20:00+08:00")

    def test_a_day_with_no_mail_says_so(self) -> None:
        page = rebuild_site(self.root, NOW).read_text(encoding="utf-8")
        self.assertIn("今天还没有更新的内容。", page)

    def test_index_page_uses_the_tech_theme(self) -> None:
        remember_letter(
            self.root,
            "trending",
            "08:00",
            datetime(2026, 10, 28, 8, 5, tzinfo=SHANGHAI),
            "GitHub 热门项目",
            "<!DOCTYPE html><html><head></head><body><a href='https://github.com/x'>x</a></body></html>",
            "x\n",
        )
        remember_letter(
            self.root,
            "classics",
            "08:45",
            datetime(2026, 10, 28, 8, 50, tzinfo=SHANGHAI),
            "中国古代文学",
            "<!DOCTYPE html><html><body><td style=\"background:#1f2328;color:#c9d1d9\">文</td></body></html>",
            "classics\n",
        )
        rebuild_site(self.root, NOW)
        index = (self.root / "docs" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Space Grotesk", index)
        self.assertIn("Daily Thoughts", index)
        self.assertIn("--accent: #14b8a6", index)
        self.assertIn(">中国古代文学</button>", index)
        self.assertIn(">人工智能</button>", index)
        self.assertNotIn("NBA LIVE", index)
        letter = (self.root / "docs" / "letters" / "2026-10-28" / "classics-0845.html").read_text(encoding="utf-8")
        self.assertIn("data-daily-theme", letter)
        self.assertIn("#0c2430", letter)

    def test_theme_published_letter_rewrites_flat_black_headers(self) -> None:
        page = theme_published_letter(
            '<html><head></head><body style="background:#f6f8fa">'
            '<td style="background:#1f2328;color:#c9d1d9">X</td></body></html>'
        )
        self.assertIn("data-daily-theme", page)
        self.assertIn("linear-gradient(135deg,#0c2430", page)
        self.assertNotIn('style="background:#1f2328', page)

    def test_letter_links_open_in_a_new_tab(self) -> None:
        source = '<p><a href="https://github.com/example/repo">示例</a></p>'
        rewritten = open_links_in_new_tab(source)
        self.assertIn('target="_blank"', rewritten)
        self.assertIn('rel="noopener noreferrer"', rewritten)
        remember_letter(
            self.root,
            "trending",
            "08:00",
            datetime(2026, 10, 28, 8, 5, tzinfo=SHANGHAI),
            "GitHub 热门项目",
            f"<!DOCTYPE html><html><body>{source}</body></html>",
            "示例\n",
        )
        remember_letter(
            self.root,
            "events",
            "08:15",
            datetime(2026, 10, 28, 8, 20, tzinfo=SHANGHAI),
            "国内外大事",
            "<!DOCTYPE html><html><body><a href='https://example.com'>新闻</a></body></html>",
            "新闻\n",
        )
        rebuild_site(self.root, NOW)
        published = (self.root / "docs" / "letters" / "2026-10-28" / "trending-0800.html").read_text(
            encoding="utf-8"
        )
        self.assertIn('target="_blank"', published)
        index = (self.root / "docs" / "index.html").read_text(encoding="utf-8")
        self.assertIn(">MAJOR EVENTS</button>", index)
        self.assertIn(">GITHUB TRENDING</button>", index)

    def test_trending_boards_become_tabs_on_the_page_only(self) -> None:
        letter = """<!DOCTYPE html><html><body>
        <h2>今日热门</h2><table><tr><td>1</td></tr></table>
        <h2>本周热门</h2><table><tr><td>2</td></tr></table>
        <h2>本月热门</h2><p>这一榜暂时没有取到数据。</p>
        <h2>中文社区今日热门</h2><table><tr><td>4</td></tr></table>
        </body></html>"""
        remember_letter(
            self.root,
            "trending",
            "18:00",
            datetime(2026, 10, 28, 18, 56, tzinfo=SHANGHAI),
            "GitHub 热门项目",
            letter,
            "今日热门\n",
        )
        rebuild_site(self.root, NOW)
        archived = (self.root / "archive" / "2026-10-28" / "trending-1800.html").read_text(encoding="utf-8")
        published = (self.root / "docs" / "letters" / "2026-10-28" / "trending-1800.html").read_text(encoding="utf-8")
        self.assertNotIn("data-ranks", archived)
        self.assertEqual(published.count("data-ranks>"), 1)
        self.assertIn(">今日</button>", published)
        self.assertIn(">本周</button>", published)
        self.assertIn(">本月</button>", published)
        self.assertIn(">中文社区</button>", published)
        self.assertIn('style="display:none"', published)
        self.assertNotIn('hidden', with_rank_tabs(letter).split("<script>")[0])

    def _store(self, kind: str, slot: str, when: datetime, subject: str | None = None) -> None:
        remember_letter(
            self.root,
            kind,
            slot,
            when,
            subject or f"{kind} {slot}",
            f"<!DOCTYPE html><html><body><p>{kind} {slot}</p></body></html>",
            f"{kind} {slot}\n",
        )

    def test_page_keeps_latest_letter_per_channel_inside_two_shanghai_days(self) -> None:
        self._store("trending", "18:00", datetime(2026, 10, 26, 18, 5, tzinfo=SHANGHAI))
        self._store("trending", "08:00", datetime(2026, 10, 27, 8, 5, tzinfo=SHANGHAI))
        self._store("trending", "18:00", datetime(2026, 10, 27, 18, 5, tzinfo=SHANGHAI))
        self._store("events", "08:15", datetime(2026, 10, 27, 8, 20, tzinfo=SHANGHAI))
        self._store("trending", "08:00", datetime(2026, 10, 28, 8, 5, tzinfo=SHANGHAI))
        self._store("ideas", "08:30", datetime(2026, 10, 28, 8, 35, tzinfo=SHANGHAI))
        self._store("ideas", "18:30", datetime(2026, 10, 28, 18, 35, tzinfo=SHANGHAI))
        page = rebuild_site(self.root, NOW).read_text(encoding="utf-8")
        self.assertIn(">GITHUB TRENDING</button>", page)
        self.assertIn(">MAJOR EVENTS</button>", page)
        self.assertIn(">DAILY THOUGHTS</button>", page)
        self.assertIn(">中国古代文学</button>", page)
        self.assertIn(">人工智能</button>", page)
        self.assertNotIn("NBA LIVE", page)
        self.assertNotIn("GITHUB TRENDING ·", page)
        self.assertNotIn("MAJOR EVENTS ·", page)
        self.assertNotIn("DAILY THOUGHTS ·", page)
        self.assertIn('src="letters/2026-10-28/trending-0800.html"', page)
        self.assertNotIn("letters/2026-10-27/trending-", page)
        self.assertNotIn("letters/2026-10-26/", page)
        self.assertIn('src="letters/2026-10-28/ideas-1830.html"', page)
        self.assertNotIn("ideas-0830.html", page)
        self.assertIn('src="letters/2026-10-27/events-0815.html"', page)
        self.assertIn('data-classics-root', page)
        self.assertIn("<b>表达</b>", page)
        self.assertIn("<b>意境</b>", page)
        self.assertIn("<b>好在</b>", page)
        self.assertNotIn('class="empty"', page)
        self.assertNotIn("更早的信", page)
        self.assertNotIn("下面是最近留下的内容", page)
        self.assertIn('id="pending" hidden', page)
        self.assertTrue((self.root / "docs" / "letters" / "2026-10-28" / "trending-0800.html").is_file())
        self.assertTrue((self.root / "docs" / "letters" / "2026-10-27" / "events-0815.html").is_file())
        self.assertFalse((self.root / "docs" / "letters" / "2026-10-26").exists())
        buttons = [part.split("</button>")[0] for part in page.split("<button ")[1:]]
        self.assertEqual(
            buttons,
            [
                'type="button" role="tab" id="tab-channel-trending" aria-controls="panel-channel-trending" aria-selected="true">GITHUB TRENDING',
                'type="button" role="tab" id="tab-channel-events" aria-controls="panel-channel-events" aria-selected="false">MAJOR EVENTS',
                'type="button" role="tab" id="tab-channel-ideas" aria-controls="panel-channel-ideas" aria-selected="false">DAILY THOUGHTS',
                'type="button" role="tab" id="tab-channel-classics" aria-controls="panel-channel-classics" aria-selected="false">中国古代文学',
                'type="button" role="tab" id="tab-channel-ai" aria-controls="panel-channel-ai" aria-selected="false">人工智能',
            ],
        )
        self.assertIn("data-ai-root", page)
        self.assertIn("今天还没有取到可核对的 AI 条目", page)

    def test_missing_today_shows_yesterday_and_not_older_days(self) -> None:
        self._store("ideas", "08:45", datetime(2026, 10, 27, 8, 50, tzinfo=SHANGHAI))
        self._store("ideas", "18:45", datetime(2026, 10, 27, 18, 50, tzinfo=SHANGHAI))
        self._store("ideas", "18:45", datetime(2026, 10, 26, 18, 50, tzinfo=SHANGHAI))
        self._store("trending", "18:00", datetime(2026, 10, 31, 18, 5, tzinfo=SHANGHAI))
        page = rebuild_site(self.root, NOW).read_text(encoding="utf-8")
        self.assertIn("今天还没有更新的内容。下面是昨天的内容。", page)
        self.assertNotIn('id="pending" hidden', page)
        self.assertIn('src="letters/2026-10-27/ideas-1845.html"', page)
        self.assertNotIn("ideas-0845.html", page)
        self.assertNotIn("letters/2026-10-26/", page)
        self.assertNotIn("letters/2026-10-31/", page)
        self.assertIn('data-day="2026-10-27"', page)

    def test_window_uses_shanghai_calendar_days_across_month_boundary(self) -> None:
        morning = datetime(2026, 11, 1, 9, 0, tzinfo=SHANGHAI)
        self._store("events", "18:15", datetime(2026, 10, 30, 18, 20, tzinfo=SHANGHAI))
        self._store("events", "08:15", datetime(2026, 10, 31, 8, 20, tzinfo=SHANGHAI))
        self._store("events", "18:15", datetime(2026, 10, 31, 18, 20, tzinfo=SHANGHAI))
        page = rebuild_site(self.root, morning).read_text(encoding="utf-8")
        self.assertIn("今天 · 2026-11-01", page)
        self.assertIn('src="letters/2026-10-31/events-1815.html"', page)
        self.assertNotIn("events-0815.html", page)
        self.assertNotIn("letters/2026-10-30/", page)
        self.assertIn("今天还没有更新的内容。下面是昨天的内容。", page)
        picked = latest_letters(
            [
                ("2026-10-30", [{"kind": "events", "slot": "18:15", "sentAt": "2026-10-30T18:20:00+08:00"}]),
                ("2026-10-31", [{"kind": "events", "slot": "08:15", "sentAt": "2026-10-31T08:20:00+08:00"}]),
                ("2026-10-31", [{"kind": "events", "slot": "18:15", "sentAt": "2026-10-31T18:20:00+08:00"}]),
            ],
            "2026-11-01",
        )
        self.assertEqual(picked["events"][0], "2026-10-31")
        self.assertEqual(picked["events"][1]["slot"], "18:15")
        self.assertIsNone(picked["classics"])
        self.assertIsNone(picked["ai"])
        self.assertNotIn("nba", picked)

    def test_a_letter_sent_today_is_shown_as_today_even_if_the_archive_folder_is_older(self) -> None:
        folder = self.root / "archive" / "2026-11-30"
        folder.mkdir(parents=True)
        (folder / "trending-1800.html").write_text(
            "<!DOCTYPE html><html><body><p>晚班</p></body></html>",
            encoding="utf-8",
        )
        (folder / "trending-1800.json").write_text(
            '{"kind":"trending","slot":"18:00","subject":"GitHub 热门项目 · 2026-12-01 07:01（上海）",'
            '"sentAt":"2026-12-01T07:01:25+08:00"}\n',
            encoding="utf-8",
        )
        page = rebuild_site(self.root, datetime(2026, 12, 1, 15, 30, tzinfo=SHANGHAI)).read_text(encoding="utf-8")
        self.assertIn('data-day="2026-12-01"', page)
        self.assertIn('src="letters/2026-11-30/trending-1800.html"', page)
        self.assertIn('id="pending" hidden', page)
        self.assertIn("2026-12-01 07:01 更新", page)


if __name__ == "__main__":
    unittest.main()
