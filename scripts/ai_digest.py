#!/usr/bin/env python3
"""Collect the day's AI brief from public feeds. No API key is required.

The public page lists up to ten real items: industry and model changes,
practical tool use, and ideas about AI. Missing sources are skipped.
The list is never padded with invented stories.
"""

from __future__ import annotations

import html
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SHANGHAI = ZoneInfo("Asia/Shanghai")
USER_AGENT = (
    "Mozilla/5.0 (compatible; daily-thoughts-trending-digest/1.0; "
    "+https://github.com/uncle-leung/daily_thoughts)"
)
DAILY_COUNT = 10
MAX_AGE = timedelta(hours=48)
FALLBACK_AGE = timedelta(days=4)
ATOM = "{http://www.w3.org/2005/Atom}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}"
TAG_RE = re.compile(r"<[^>]+>")
AI_RE = re.compile(
    r"人工智能|大模型|生成式|智能体|机器学习|深度学习|对齐|提示词|"
    r"OpenAI|Anthropic|Claude|ChatGPT|Gemini|GPT|LLM|Copilot|Cursor|"
    r"Hugging\s*Face|英伟达|NVIDIA|机器人|世界模型|"
    r"(?<![A-Za-z])AI(?![A-Za-z])",
    re.I,
)
SKIP_RE = re.compile(
    r"大赛|总决赛|颁奖|学子|我校举行|挑战赛|宝马|降价|迷你主机|充电器|"
    r"赞助|sponsored|webinar|公开课报名|podcast|Decoder|mailbag|"
    r"福利社|限时抢购|先领福利|优惠券|专题圆桌|圆桌：|"
    r"谢谢主持人|各位嘉宾|技术生态大会|下午好，很荣幸|"
    r"预售|典藏版|耳机预售|婚外情|播客|商学院|教学案例",
    re.I,
)
TOOL_RE = re.compile(
    r"用法|提示词|提示和|prompts?|教程|怎么用|如何用|插件|"
    r"工作流|技巧|tips?|Notebook|怎么写|如何写|办公助手|实用技巧|"
    r"自动登录|加载项|浏览器扩展|输密码|聊天记录",
    re.I,
)
IDEA_RE = re.compile(
    r"思想|思考|对齐|安全限制|伦理|准则|监管|人类|未来|意识|失控|越界|"
    r"价值观|风险|治理|责任|判断|哲学|社会|年度汉字|reckoning|"
    r"不能让人工智能|决定我们|监视|隐私|争议|安全限制|模型安全|研究限制|"
    r"先审后做|安全论证|失控|入侵",
    re.I,
)
ORG_RE = re.compile(
    r"anthropic|openai|google|meta|nvidia|英伟达|微软|microsoft|"
    r"minimax|苹果|apple|amazon|亚马逊|deepseek|月之暗面|智谱",
    re.I,
)
MODEL_RE = re.compile(
    r"claude|chatgpt|gpt-?\d(?:\.\d+)?|gemini|grok|llama|muse|"
    r"大模型|世界模型",
    re.I,
)
VERSION_RE = re.compile(r"\b\d+\.\d+\b")
TITLE_POLISH = (
    (re.compile(r"^当然AI无法制作"), "AI 做不出 "),
    (re.compile(r"感觉到人工智能正在前方思考"), "意识到人工智能变革已经逼近"),
    (re.compile(r"声称已经解决了另一个享有盛誉的数学千年奖问题"), "称又解决了一道数学千禧年大奖难题"),
    (re.compile(r"推出新模型，对人工智能研究有争议的限制"), "发布新模型，并对 AI 研究加上有争议的限制"),
)
CHINESE_SOURCES = {"量子位", "IT之家", "雷锋网", "Solidot", "Google 新闻"}
BOILERPLATE_RE = re.compile(
    r"newsletter|收件箱|在此处注册|sign up|subscribe|最初出现在我们|"
    r"每周通讯|点击 Activate",
    re.I,
)
CONFERENCE_RE = re.compile(r"GAIR|丨GAIR|大会开幕|年度盛会|联合主办", re.I)
EVENT_BLURB_RE = re.compile(r"开幕|盛会|汇聚百余位|联合主办|年度盛会", re.I)
SOURCE_CAP = 3
ANGLE_LABEL = {
    "industry": "产业变化",
    "tools": "工具用法",
    "ideas": "思想判断",
}
ANGLE_QUOTA = (("industry", 4), ("tools", 3), ("ideas", 3))
DEDICATED_SOURCES = {
    "OpenAI",
    "Hugging Face",
    "Google AI",
    "MIT Technology Review",
    "The Verge",
}


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def snapshot_path(root: Path | None = None) -> Path:
    return (root or repo_root()) / "data" / "ai-daily.json"


def _google(query: str) -> str:
    return (
        "https://news.google.com/rss/search?q="
        + urllib.parse.quote(query)
        + "&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
    )


def feed_urls() -> list[tuple[str, str]]:
    return [
        ("Google 新闻", _google("人工智能 OR 大模型 OR OpenAI OR Anthropic when:2d")),
        ("Google 新闻", _google("ChatGPT OR Claude OR Cursor OR AI工具 when:2d")),
        ("Google 新闻", _google("人工智能 (对齐 OR 智能体 OR 未来 OR 准则 OR 治理) when:3d")),
        ("Google 新闻", _google("AI (思考 OR 安全 OR 伦理 OR 失控) when:3d")),
        ("量子位", "https://www.qbitai.com/feed"),
        ("IT之家", "https://www.ithome.com/rss/"),
        ("雷锋网", "https://www.leiphone.com/feed"),
        ("Solidot", "https://www.solidot.org/index.rss"),
        ("OpenAI", "https://openai.com/news/rss.xml"),
        ("Hugging Face", "https://huggingface.co/blog/feed.xml"),
        ("Google AI", "https://blog.google/technology/ai/rss/"),
        ("MIT Technology Review", "https://www.technologyreview.com/topic/artificial-intelligence/feed"),
        ("The Verge", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
    ]


def clean_fragment(value: str) -> str:
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", value or "")
    text = TAG_RE.sub(" ", text)
    text = html.unescape(text).replace("\u3000", " ")
    return re.sub(r"\s+", " ", text).strip()


def split_headline(title: str, default_source: str) -> tuple[str, str]:
    title = re.sub(r"#\S+", "", title).strip()
    title = re.sub(r"[_|].{0,20}(财富号|东方财富网|新浪网|搜狐|网易)$", "", title).strip()
    half = len(title) // 2
    if half >= 8 and title[:half] in title[half:]:
        title = title[:half].strip()
    if " - " in title:
        head, tail = title.rsplit(" - ", 1)
        tail = tail.strip()
        if 1 < len(tail) <= 40 and not tail.startswith("http"):
            return head.strip(), tail
    return title, default_source


def _published_at(value: str) -> datetime | None:
    text = (value or "").strip()
    if not text:
        return None
    try:
        parsed = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        parsed = None
    if parsed is None:
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _item_link(item: ET.Element) -> str:
    link = (item.findtext("link") or "").strip()
    if link.startswith("http"):
        return link
    for child in list(item):
        if child.tag in {"link", f"{ATOM}link"}:
            href = (child.get("href") or (child.text or "")).strip()
            if href.startswith("http"):
                return href
    return ""


def parse_feed(xml_bytes: bytes, default_source: str) -> list[dict[str, str]]:
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return []
    found: list[dict[str, str]] = []
    rows = list(root.findall(".//item"))
    atom_rows = list(root.findall(f"{ATOM}entry"))
    for item in rows:
        raw_title = clean_fragment(item.findtext("title") or "")
        if not raw_title:
            continue
        title, source = split_headline(raw_title, default_source)
        summary = clean_fragment(
            item.findtext("description")
            or item.findtext(f"{CONTENT}encoded")
            or ""
        )
        found.append(
            {
                "title": title,
                "summary": summary,
                "source": source,
                "link": _item_link(item),
                "published": (item.findtext("pubDate") or item.findtext("updated") or "").strip(),
            }
        )
    for item in atom_rows:
        raw_title = clean_fragment(item.findtext(f"{ATOM}title") or "")
        if not raw_title:
            continue
        title, source = split_headline(raw_title, default_source)
        summary = clean_fragment(
            item.findtext(f"{ATOM}summary")
            or item.findtext(f"{ATOM}content")
            or ""
        )
        published = (
            item.findtext(f"{ATOM}updated")
            or item.findtext(f"{ATOM}published")
            or ""
        ).strip()
        found.append(
            {
                "title": title,
                "summary": summary,
                "source": source,
                "link": _item_link(item),
                "published": published,
            }
        )
    return found


def angle_of(title: str, summary: str = "") -> str:
    text = f"{title} {summary}"
    if IDEA_RE.search(text):
        return "ideas"
    if TOOL_RE.search(text):
        return "tools"
    if re.search(r"ChatGPT|Claude|Cursor|Gemini|Copilot", text, re.I) and re.search(
        r"支持|上线|登录|加载|用法|技巧|怎么|Office|办公",
        text,
        re.I,
    ):
        return "tools"
    return "industry"


def cjk_ratio(text: str) -> float:
    chars = [char for char in text if not char.isspace()]
    if not chars:
        return 0.0
    return sum(1 for char in chars if "\u4e00" <= char <= "\u9fff") / len(chars)


def polish_zh(text: str) -> str:
    polished = text.strip()
    for pattern, replacement in TITLE_POLISH:
        polished = pattern.sub(replacement, polished)
    polished = polished.replace("新型号", "新模型")
    return polished


def looks_ai(item: dict[str, str]) -> bool:
    if item.get("source") in {"财富号", "东方财富网"}:
        return False
    if item.get("source") in DEDICATED_SOURCES:
        return True
    return bool(AI_RE.search(item.get("title") or ""))


def accept_item(item: dict[str, str], now: datetime, max_age: timedelta) -> bool:
    title = item.get("title") or ""
    link = item.get("link") or ""
    if len(title) < 8 or not link.startswith("http"):
        return False
    if SKIP_RE.search(title) or SKIP_RE.search(item.get("summary") or "") or "/podcast/" in link:
        return False
    summary = item.get("summary") or ""
    if CONFERENCE_RE.search(title) and EVENT_BLURB_RE.search(summary) and not _summary_has_point(title, summary):
        return False
    if not looks_ai(item):
        return False
    published = _published_at(item.get("published", ""))
    if published is not None and now.astimezone(timezone.utc) - published > max_age:
        return False
    return True


def cluster_key(title: str, summary: str = "") -> str:
    text = f"{title} {summary}"
    orgs = sorted({match.group(0).casefold() for match in ORG_RE.finditer(text)})
    models = sorted({match.group(0).casefold() for match in MODEL_RE.finditer(text)})
    versions = sorted(set(VERSION_RE.findall(text)))
    if orgs and (models or versions):
        return "story:" + "+".join(orgs) + ":" + "+".join(models) + ":" + "+".join(versions)
    folded = re.sub(r"[\s，。、“”\"'：:？?！!|·\-—]", "", title.casefold())
    return folded[:36]


def score_item(item: dict[str, str], now: datetime) -> int:
    score = 0
    summary = item.get("summary") or ""
    if len(summary) >= 80:
        score += 5
    elif len(summary) >= 30:
        score += 2
    published = _published_at(item.get("published", ""))
    if published is not None:
        age_hours = (now.astimezone(timezone.utc) - published).total_seconds() / 3600
        if age_hours <= 18:
            score += 4
        elif age_hours <= 36:
            score += 2
    if item.get("source") in DEDICATED_SOURCES | {"量子位", "Solidot", "雷锋网"}:
        score += 2
    if item.get("source") in CHINESE_SOURCES or cjk_ratio(item.get("title") or "") >= 0.35:
        score += 4
    if len(summary) >= 12 and not summary.startswith("来源报道："):
        score += 3
    link = item.get("link") or ""
    if "news.google.com" not in link:
        score += 2
    return score


def prepare_items(
    items: list[dict[str, str]], now: datetime, max_age: timedelta = MAX_AGE
) -> list[dict[str, str]]:
    best: dict[str, dict[str, str]] = {}
    for item in items:
        if not accept_item(item, now, max_age):
            continue
        ranked = dict(item)
        ranked["angle"] = angle_of(item["title"], item.get("summary", ""))
        ranked["score"] = str(score_item(item, now))
        key = cluster_key(item["title"], item.get("summary", ""))
        previous = best.get(key)
        if previous is None or int(ranked["score"]) > int(previous["score"]):
            best[key] = ranked
    ordered = list(best.values())
    ordered.sort(key=lambda row: (-int(row["score"]), row["title"]))
    return ordered


def _source_count(chosen: list[dict[str, str]], source: str) -> int:
    return sum(1 for row in chosen if (row.get("source") or "") == source)


def select_daily(items: list[dict[str, str]], count: int = DAILY_COUNT) -> list[dict[str, str]]:
    """Pick up to `count` real items, covering the three angles when they exist."""
    chosen: list[dict[str, str]] = []
    used: set[str] = set()

    def take(item: dict[str, str], *, cap: bool) -> bool:
        key = cluster_key(item["title"], item.get("summary", ""))
        if key in used:
            return False
        source = item.get("source") or ""
        if cap and source and _source_count(chosen, source) >= SOURCE_CAP:
            return False
        chosen.append(item)
        used.add(key)
        return True

    by_angle: dict[str, list[dict[str, str]]] = {key: [] for key, _quota in ANGLE_QUOTA}
    for item in items:
        by_angle.setdefault(item.get("angle") or "industry", []).append(item)
    for angle, quota in ANGLE_QUOTA:
        taken = 0
        for item in by_angle.get(angle, []):
            if take(item, cap=False):
                taken += 1
            if taken >= quota:
                break
    if len(chosen) < count:
        for item in items:
            take(item, cap=True)
            if len(chosen) >= count:
                break
    if len(chosen) < count:
        for item in items:
            take(item, cap=False)
            if len(chosen) >= count:
                break
    return chosen[:count]


def _summary_has_point(title: str, summary: str) -> bool:
    point = title.split("：", 1)[-1] if "：" in title else title
    point = re.sub(r"[丨|].*$", "", point)
    keys = [part for part in re.split(r"[，。、“”\s]+", point) if len(part) >= 2]
    return any(key in summary for key in keys[:4])


def _split_sentences(text: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    chars = list(text)
    for index, char in enumerate(chars):
        buf.append(char)
        nxt = chars[index + 1] if index + 1 < len(chars) else ""
        prev = chars[index - 1] if index else ""
        decimal = char == "." and prev.isdigit() and nxt.isdigit()
        if char in "。！？!?" or (char == "." and not decimal):
            piece = "".join(buf).strip()
            if piece:
                parts.append(piece)
            buf = []
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def clip_summary(text: str, title: str) -> str:
    cleaned = clean_fragment(text)
    if not cleaned or cleaned == title or cleaned.startswith("http"):
        return ""
    if BOILERPLATE_RE.search(cleaned) or cleaned.startswith("#"):
        return ""
    if title and cleaned.startswith(title):
        cleaned = cleaned[len(title) :].strip(" -|:：")
    if len(cleaned) < 12:
        return ""
    parts = _split_sentences(cleaned)
    clipped = "".join(parts[:2]) if parts else cleaned
    if len(clipped) > 160:
        clipped = clipped[:157].rstrip()
        clipped = re.sub(r"\d+\.$", "", clipped).rstrip(" ，,;；") + "…"
    clipped = re.sub(r"\d+\.$", "", clipped).rstrip()
    if clipped and clipped[-1] not in "。！？…":
        clipped += "。"
    return clipped


def _translate(text: str) -> str:
    from github_trending_digest import translate_to_zh

    prepared = re.sub(r"\btips and prompts\b", "practical tips", text, flags=re.I)
    prepared = re.sub(r"\bprompts\b", "prompt examples", prepared, flags=re.I)
    return translate_to_zh(prepared)


def localize_item(item: dict[str, str]) -> dict[str, str]:
    copied = dict(item)
    title = item.get("title") or ""
    summary = clip_summary(item.get("summary") or "", title)
    try:
        copied["title"] = polish_zh(split_headline(_translate(title) or title, item.get("source") or "")[0])
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError):
        copied["title"] = polish_zh(title)
    if summary:
        try:
            copied["summary"] = polish_zh(_translate(summary) or summary)
        except (OSError, RuntimeError, ValueError, json.JSONDecodeError):
            copied["summary"] = polish_zh(summary)
    else:
        copied["summary"] = ""
    if not copied["summary"]:
        copied["summary"] = f"来源报道：{copied['title']}"
    copied["angle"] = angle_of(copied.get("title") or title, copied.get("summary") or summary)
    copied["angleLabel"] = ANGLE_LABEL.get(copied["angle"], "产业变化")
    copied.pop("score", None)
    return copied


def fetch_feed(url: str, timeout: int = 25) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def load_feeds(now: datetime, fetcher=fetch_feed) -> list[dict[str, str]]:
    collected: list[dict[str, str]] = []
    feeds = feed_urls()
    with ThreadPoolExecutor(max_workers=6) as pool:
        pending = {pool.submit(fetcher, url): source for source, url in feeds}
        for future in as_completed(pending):
            source = pending[future]
            try:
                collected.extend(parse_feed(future.result(), source))
            except (OSError, ET.ParseError, ValueError) as exc:
                print(f"ai source skipped ({source}): {exc}")
    prepared = prepare_items(collected, now, MAX_AGE)
    if len(prepared) < DAILY_COUNT:
        prepared = prepare_items(collected, now, FALLBACK_AGE)
    print(f"ai brief: {len(prepared)} candidates from {len(collected)} headlines")
    return prepared


def shanghai_day(now: datetime | None = None) -> str:
    current = now or datetime.now(SHANGHAI)
    if current.tzinfo is None:
        current = current.replace(tzinfo=SHANGHAI)
    return current.astimezone(SHANGHAI).date().isoformat()


def empty_snapshot(day: str) -> dict:
    return {"day": day, "collectedAt": "", "items": []}


def load_snapshot(root: Path | None = None) -> dict:
    path = snapshot_path(root)
    if not path.is_file():
        return empty_snapshot("")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty_snapshot("")
    if not isinstance(payload, dict):
        return empty_snapshot("")
    items = payload.get("items")
    if not isinstance(items, list):
        items = []
    clean: list[dict[str, str]] = []
    for row in items:
        if not isinstance(row, dict):
            continue
        title = str(row.get("title") or "").strip()
        link = str(row.get("link") or "").strip()
        if not title or not link.startswith("http"):
            continue
        clean.append(
            {
                "title": title,
                "summary": str(row.get("summary") or "").strip(),
                "source": str(row.get("source") or "").strip(),
                "link": link,
                "published": str(row.get("published") or "").strip(),
                "angle": str(row.get("angle") or "industry"),
                "angleLabel": str(row.get("angleLabel") or ANGLE_LABEL.get(str(row.get("angle") or ""), "产业变化")),
            }
        )
    return {
        "day": str(payload.get("day") or ""),
        "collectedAt": str(payload.get("collectedAt") or ""),
        "items": clean[:DAILY_COUNT],
    }


def save_snapshot(root: Path, snapshot: dict) -> Path:
    path = snapshot_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    day = str(snapshot.get("day") or "")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        folder = root / "archive" / day
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "ai.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def collect_snapshot(now: datetime | None = None, fetcher=fetch_feed) -> dict:
    current = now or datetime.now(SHANGHAI)
    if current.tzinfo is None:
        current = current.replace(tzinfo=SHANGHAI)
    current = current.astimezone(SHANGHAI)
    prepared = load_feeds(current, fetcher=fetcher)
    localized = [localize_item(item) for item in select_daily(prepared, count=16)]
    items = select_daily(localized)
    return {
        "day": current.date().isoformat(),
        "collectedAt": current.isoformat(),
        "items": items,
    }


def refresh_brief(root: Path | None = None, now: datetime | None = None, fetcher=fetch_feed) -> dict:
    base = root or repo_root()
    current = now or datetime.now(SHANGHAI)
    previous = load_snapshot(base)
    try:
        snapshot = collect_snapshot(current, fetcher=fetcher)
    except Exception as exc:  # noqa: BLE001 — keep the last real brief if collection blows up
        print(f"ai brief refresh failed: {exc}")
        return previous
    if not snapshot["items"] and previous.get("items"):
        print("ai brief: no fresh items, keeping the previous snapshot")
        return previous
    save_snapshot(base, snapshot)
    print(f"ai brief saved: {len(snapshot['items'])} items for {snapshot['day']}")
    return snapshot


def main(argv: list[str] | None = None) -> int:
    del argv
    root = repo_root()
    refresh_brief(root)
    from site_page import rebuild_site

    rebuild_site(root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
