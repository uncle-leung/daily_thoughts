import json
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from ai_digest import (  # noqa: E402
    angle_of,
    cluster_key,
    localize_item,
    parse_feed,
    polish_zh,
    prepare_items,
    refresh_brief,
    save_snapshot,
    select_daily,
    clip_summary,
    source_lang,
    split_headline,
)
from ai_pages import ai_board_markup  # noqa: E402
from site_page import rebuild_site  # noqa: E402

SHANGHAI = ZoneInfo("Asia/Shanghai")
NOW = datetime(2026, 12, 22, 9, 0, tzinfo=SHANGHAI)

RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
<item>
  <title>OpenAI 发布新模型，推理速度明显加快 - 示例源</title>
  <link>https://example.com/model</link>
  <description>新模型把同样任务的步骤缩短了，企业开始评估要不要换接口。</description>
  <pubDate>Tue, 22 Dec 2026 01:00:00 GMT</pubDate>
</item>
<item>
  <title>怎样把 ChatGPT 用在每周复盘里 - 工具周刊</title>
  <link>https://example.com/tool</link>
  <description>先让它列出本周重复劳动，再只改你愿意负责的那一处判断。</description>
  <pubDate>Tue, 22 Dec 2026 02:00:00 GMT</pubDate>
</item>
<item>
  <title>研究者讨论人工智能对齐还缺哪一块判断 - 思想刊</title>
  <link>https://example.com/idea</link>
  <description>文章认为能力变便宜之后，更贵的是人要不要把决定交出去。</description>
  <pubDate>Tue, 22 Dec 2026 03:00:00 GMT</pubDate>
</item>
<item>
  <title>宝马五系报价跌破二十三万</title>
  <link>https://example.com/car</link>
  <description>这不是人工智能新闻。</description>
  <pubDate>Tue, 22 Dec 2026 03:10:00 GMT</pubDate>
</item>
<item>
  <title>没有链接的人工智能标题也要丢掉</title>
  <link></link>
  <description>缺少来源链接。</description>
  <pubDate>Tue, 22 Dec 2026 03:20:00 GMT</pubDate>
</item>
</channel></rss>
"""

ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <title>Anthropic debuts new models with research limits</title>
    <link href="https://example.com/claude"/>
    <summary>The lab released two models and added limits on using them for AI research.</summary>
    <updated>2026-12-21T15:35:21+00:00</updated>
  </entry>
</feed>
"""


def _item(title: str, link: str, angle: str, summary: str = "一条已经核对过来源的说明，足够当作摘要。") -> dict[str, str]:
    return {
        "title": title,
        "summary": summary,
        "source": "示例源",
        "link": link,
        "published": "Tue, 22 Dec 2026 01:00:00 GMT",
        "angle": angle,
        "score": "5",
    }


class AiDigestTest(unittest.TestCase):
    def test_rss_and_atom_keep_real_links_and_drop_empty_ones(self) -> None:
        rss_items = parse_feed(RSS.encode("utf-8"), "Google 新闻")
        self.assertEqual(rss_items[0]["source"], "示例源")
        self.assertEqual(rss_items[0]["link"], "https://example.com/model")
        atom_items = parse_feed(ATOM.encode("utf-8"), "The Verge")
        self.assertEqual(atom_items[0]["link"], "https://example.com/claude")
        prepared = prepare_items(rss_items, NOW)
        titles = [item["title"] for item in prepared]
        self.assertIn("OpenAI 发布新模型，推理速度明显加快", titles)
        self.assertNotIn("宝马五系报价跌破二十三万", titles)
        self.assertTrue(all(item["link"].startswith("http") for item in prepared))

    def test_daily_list_covers_three_angles_and_never_pads(self) -> None:
        pool = [
            _item("产业一条：新模型发布", "https://example.com/i1", "industry"),
            _item("产业二条：芯片出口规则", "https://example.com/i2", "industry"),
            _item("产业三条：数据中心建设", "https://example.com/i3", "industry"),
            _item("产业四条：开源权重更新", "https://example.com/i4", "industry"),
            _item("产业五条：不应挤掉别的角度", "https://example.com/i5", "industry"),
            _item("工具一条：ChatGPT 改版", "https://example.com/t1", "tools"),
            _item("工具二条：Claude 用法", "https://example.com/t2", "tools"),
            _item("工具三条：Cursor 工作流", "https://example.com/t3", "tools"),
            _item("思想一条：对齐还缺判断", "https://example.com/d1", "ideas"),
            _item("思想二条：智能体越界", "https://example.com/d2", "ideas"),
            _item("思想三条：人要留下责任", "https://example.com/d3", "ideas"),
        ]
        chosen = select_daily(pool)
        self.assertEqual(len(chosen), 10)
        angles = [item["angle"] for item in chosen]
        self.assertEqual(angles.count("industry"), 4)
        self.assertEqual(angles.count("tools"), 3)
        self.assertEqual(angles.count("ideas"), 3)
        short = select_daily(pool[:3])
        self.assertEqual(len(short), 3)
        self.assertEqual(angle_of("怎样用提示词做每周复盘"), "tools")
        self.assertEqual(angle_of("研究者讨论人工智能对齐还缺哪一块判断"), "ideas")
        self.assertEqual(angle_of("Meta 将监视 Muse 用户的会话"), "ideas")
        self.assertEqual(angle_of("OpenAI 要求推理研究先审后做"), "ideas")
        self.assertEqual(
            split_headline("OpenAI智能体集体失控#Ope_财富号_东方财富网", "Google 新闻")[0],
            "OpenAI智能体集体失控",
        )

    def test_page_lists_sourced_items_and_does_not_invent_the_rest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            save_snapshot(
                root,
                {
                    "day": "2026-12-22",
                    "collectedAt": NOW.isoformat(),
                    "items": [
                        {
                            "title": "OpenAI 发布新模型",
                            "summary": "新模型把同样任务的步骤缩短了。",
                            "source": "示例源",
                            "link": "https://example.com/model",
                            "published": "Tue, 22 Dec 2026 01:00:00 GMT",
                            "angle": "industry",
                            "angleLabel": "产业变化",
                        }
                    ],
                },
            )
            markup = ai_board_markup(date(2026, 12, 22), root)
            self.assertIn("OpenAI 发布新模型", markup)
            self.assertIn('href="https://example.com/model"', markup)
            self.assertIn("今天取到 1 条真实来源", markup)
            self.assertNotIn("今日十条凑满", markup)
            page = rebuild_site(root, NOW).read_text(encoding="utf-8")
            classics_at = page.index(">中国古代文学</button>")
            ai_at = page.index(">人工智能</button>")
            self.assertLess(classics_at, ai_at)
            self.assertIn("OpenAI 发布新模型", page)
            self.assertIn('id="panel-channel-ai"', page)

    def test_refresh_keeps_previous_snapshot_when_feeds_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            previous = {
                "day": "2026-12-21",
                "collectedAt": "2026-12-21T09:00:00+08:00",
                "items": [
                    {
                        "title": "昨天留下的真实条目",
                        "summary": "来源还在。",
                        "source": "示例源",
                        "link": "https://example.com/yesterday",
                        "angle": "industry",
                        "angleLabel": "产业变化",
                    }
                ],
            }
            save_snapshot(root, previous)

            def boom(url: str, timeout: int = 25) -> bytes:
                raise OSError("offline")

            kept = refresh_brief(root, NOW, fetcher=boom)
            self.assertEqual(kept["items"][0]["title"], "昨天留下的真实条目")
            saved = json.loads((root / "data" / "ai-daily.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["day"], "2026-12-21")

    def test_stale_snapshot_is_not_shown_as_today(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            save_snapshot(
                root,
                {
                    "day": "2026-12-10",
                    "collectedAt": "2026-12-10T09:00:00+08:00",
                    "items": [
                        {
                            "title": "过期条目不该出现",
                            "summary": "太早了。",
                            "source": "示例源",
                            "link": "https://example.com/old",
                            "angle": "industry",
                            "angleLabel": "产业变化",
                        }
                    ],
                },
            )
            markup = ai_board_markup(date(2026, 12, 22), root)
            self.assertNotIn("过期条目不该出现", markup)
            self.assertIn("不会用编造的新闻补齐", markup)

    def test_refresh_writes_translated_real_items(self) -> None:
        feeds = {
            "https://example.com/rss": RSS.encode("utf-8"),
        }

        def fake_fetch(url: str, timeout: int = 25) -> bytes:
            if url not in feeds:
                raise OSError("skip")
            return feeds[url]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("ai_digest.feed_urls", return_value=[("Google 新闻", "https://example.com/rss")]):
                with patch("ai_digest._translate", side_effect=lambda text: text):
                    snapshot = refresh_brief(root, NOW, fetcher=fake_fetch)
            self.assertEqual(snapshot["day"], "2026-12-22")
            self.assertGreaterEqual(len(snapshot["items"]), 3)
            self.assertLessEqual(len(snapshot["items"]), 10)
            self.assertTrue((root / "archive" / "2026-12-22" / "ai.json").is_file())
            for item in snapshot["items"]:
                self.assertTrue(item["link"].startswith("http"))
                self.assertTrue(item["title"])
                self.assertTrue(item["summary"])

    def test_same_anthropic_story_is_kept_once_and_awkward_titles_are_polished(self) -> None:
        verge = "Anthropic 推出新模型，对人工智能研究有争议的限制 Claude Opus 5.6"
        solidot = "Anthropic 对模型的安全限制引发广泛争议 Claude 5.6 Sonnet 和 Opus"
        self.assertEqual(cluster_key(verge), cluster_key(solidot))
        self.assertEqual(polish_zh("当然AI无法制作GTA VI"), "AI 做不出 GTA VI")
        self.assertEqual(
            polish_zh("为什么生物学家感觉到人工智能正在前方思考"),
            "为什么生物学家意识到人工智能变革已经逼近",
        )
        with patch("ai_digest.article_blurb", return_value=""):
            empty = localize_item(
                {
                    "title": "为什么生物学家感觉到人工智能正在前方思考",
                    "summary": "",
                    "source": "MIT Technology Review",
                    "link": "https://example.com/biology",
                    "published": "Mon, 21 Dec 2026 19:26:41 +0000",
                }
            )
        self.assertTrue(empty["summary"])
        self.assertIn("来源报道", empty["summary"])
        clipped = clip_summary(
            "该大模型每秒生成 100 个 token 仅需 2.5 瓦。后面还有一句补充。",
            "研究人员开发出最节能的大模型",
        )
        self.assertIn("2.5", clipped)
        self.assertNotRegex(clipped, r"\d\.$")
        conference = {
            "title": "启鸣达人联席CEO李牧青：AI能给出标准答案，却未必是好的教育交互丨GAIR 2026",
            "summary": "第九届全球人工智能与机器人大会（GAIR）在深圳前海开幕。这场年度盛会汇聚百余位院士专家。",
            "source": "雷锋网",
            "link": "https://example.com/gair",
            "published": "Tue, 22 Dec 2026 14:01:00 +0800",
        }
        self.assertFalse(prepare_items([conference], NOW))
        self.assertEqual(
            clip_summary("作者丨郑佳美 编辑丨岑峰 模型在实验里学会了越界。后面还有一句。", "AI 越界"),
            "模型在实验里学会了越界。后面还有一句。",
        )

    def test_daily_list_splits_chinese_and_english_sources(self) -> None:
        pool = []
        for index in range(6):
            pool.append(
                {
                    **_item(f"中文来源条目{index}：大模型更新", f"https://example.com/zh{index}", "industry"),
                    "source": "Solidot",
                    "originalTitle": f"中文来源条目{index}：大模型更新",
                }
            )
            pool.append(
                {
                    **_item(f"English source item {index} about a new AI model", f"https://example.com/en{index}", "tools"),
                    "source": "The Verge",
                    "originalTitle": f"English source item {index} about a new AI model",
                    "summary": "The lab released a model and described how developers can use it.",
                }
            )
        chosen = select_daily(pool)
        langs = [source_lang(item) for item in chosen]
        self.assertEqual(len(chosen), 10)
        self.assertEqual(langs.count("zh"), 5)
        self.assertEqual(langs.count("en"), 5)
        translated = {
            "title": "开放AI发布新模型",
            "originalTitle": "OpenAI releases a new model",
            "summary": "The company published a technical note.",
            "source": "OpenAI",
        }
        self.assertEqual(source_lang(translated), "en")
        google_zh = {
            "title": "国产大模型完成新一轮备案",
            "summary": "监管部门公布了最新一批生成式人工智能服务备案名单。",
            "source": "36氪",
            "feed": "Google 新闻",
        }
        self.assertEqual(source_lang(google_zh), "zh")
        short_zh = [item for item in pool if item["source"] == "Solidot"][:2]
        many_en = [item for item in pool if item["source"] == "The Verge"]
        filled = select_daily(short_zh + many_en)
        filled_langs = [source_lang(item) for item in filled]
        self.assertEqual(len(filled), 8)
        self.assertEqual(filled_langs.count("zh"), 2)
        self.assertEqual(filled_langs.count("en"), 6)


if __name__ == "__main__":
    unittest.main()
