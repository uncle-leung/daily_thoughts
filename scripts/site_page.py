#!/usr/bin/env python3
"""Keep a public page of letters that were actually sent.

The page lists only Shanghai calendar today and yesterday. Each channel
shows the single newest letter in that window.
"""

from __future__ import annotations

import html
import json
import re
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from bilingual import annotate_study_letter

SHANGHAI = ZoneInfo("Asia/Shanghai")
KIND_TITLE = {
    "trending": "GitHub 热门项目",
    "events": "国内外大事",
    "ideas": "每日想法",
    "classics": "中国古代文学",
    "ai": "人工智能",
}
KIND_TAB_LABEL = {
    "trending": "GITHUB TRENDING",
    "events": "MAJOR EVENTS",
    "ideas": "DAILY THOUGHTS",
    "classics": "中国古代文学",
    "ai": "人工智能",
}
LETTER_KINDS = ("trending", "events", "ideas", "classics")
KIND_ORDER = ("trending", "events", "ideas", "classics", "ai")
BOARD_KINDS = {"classics", "ai"}
STEM_RE = re.compile(r"^(trending|events|ideas|classics)-(\d{4})$")
TITLE_RE = re.compile(r"<title>(.*?)</title>", re.I | re.S)
ANCHOR_RE = re.compile(r"<a\b([^>]*)>", re.I)
RANK_SECTION_RE = re.compile(
    r"<h2\b[^>]*>\s*(今日热门|本周热门|本月热门|中文社区今日热门)\s*</h2>\s*"
    r"(?:<div class=\"rank-scroll\"[^>]*>\s*)?(?:<table\b.*?</table>|<p\b.*?</p>)(?:\s*</div>)?",
    re.S,
)
RANK_LABEL = {
    "今日热门": "今日",
    "本周热门": "本周",
    "本月热门": "本月",
    "中文社区今日热门": "中文社区",
}
RANK_TAB_STYLE = """
.rank-tabs { gap: 6px; flex-wrap: wrap; margin: 0 0 16px; }
.rank-tabs button {
  appearance: none; border: 1px solid #b7c7d6; background: rgba(255,255,255,0.7); color: #163041;
  border-radius: 8px; padding: 7px 12px; font: inherit; font-size: 13px; line-height: 1.2; cursor: pointer;
  letter-spacing: 0.04em; transition: background .18s ease, border-color .18s ease, color .18s ease;
}
.rank-tabs button[aria-selected="true"] {
  background: #0c2430; border-color: #0c2430; color: #e8fbff;
  box-shadow: inset 0 -2px 0 #14b8a6;
}
.rank-scroll { overflow-x: auto; -webkit-overflow-scrolling: touch; }
.rank-panel table { min-width: 680px; }
""".strip()
LETTER_PUBLISH_STYLE = """
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;700&display=swap');
html, body {
  background: transparent !important;
  color: #102433 !important;
  font-family: "IBM Plex Sans", "PingFang SC", "Noto Sans SC", sans-serif !important;
}
table[role="presentation"] { background: transparent !important; }
td[style*="background:#1f2328"], td[style*="background: #1f2328"] {
  background: linear-gradient(135deg, #0c2430 0%, #123a48 55%, #0f2f3c 100%) !important;
  border-bottom: 2px solid #14b8a6 !important;
}
a { color: #0f766e !important; }
.rank-tabs button { border-radius: 8px !important; }
""".strip()
RANK_TAB_SCRIPT = """
(function () {
  var script = document.currentScript;
  var block = script && script.previousElementSibling;
  if (!block || block.getAttribute("data-ranks") == null) return;
  var bar = block.querySelector(".rank-tabs");
  var panels = block.querySelectorAll(".rank-panel");
  if (!bar || !panels.length) return;
  function show(id) {
    for (var i = 0; i < panels.length; i++) panels[i].hidden = panels[i].id !== id;
    var tabs = bar.querySelectorAll("[role='tab']");
    for (var j = 0; j < tabs.length; j++) {
      tabs[j].setAttribute("aria-selected", tabs[j].getAttribute("aria-controls") === id ? "true" : "false");
    }
    if (window.parent && window.parent !== window) {
      window.parent.postMessage({ source: "daily-letter", height: document.documentElement.scrollHeight }, "*");
    }
  }
  bar.style.display = "flex";
  show(panels[0].id);
  bar.addEventListener("click", function (event) {
    var tab = event.target.closest ? event.target.closest("[role='tab']") : null;
    if (!tab || !bar.contains(tab)) return;
    show(tab.getAttribute("aria-controls"));
  });
})();
""".strip()


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _day_key(when: datetime) -> str:
    current = when if when.tzinfo else when.replace(tzinfo=SHANGHAI)
    return current.astimezone(SHANGHAI).date().isoformat()


def _slot_text(hhmm: str) -> str:
    return f"{hhmm[:2]}:{hhmm[2:]}"


def _parse_sent_at(value: str) -> datetime | None:
    line = ""
    for item in value.splitlines():
        item = item.strip()
        if item and not item.startswith("to "):
            line = item
            break
    if not line:
        return None
    try:
        parsed = datetime.fromisoformat(line)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=SHANGHAI)
    return parsed.astimezone(SHANGHAI)


def _html_title(page: str) -> str:
    match = TITLE_RE.search(page)
    if not match:
        return ""
    return re.sub(r"\s+", " ", match.group(1)).strip()


def remember_letter(
    root: Path,
    kind: str,
    slot: str,
    sent_at: datetime,
    subject: str,
    html_body: str,
    text: str,
) -> None:
    """Store one sent letter. The page is rebuilt from this folder and mail-state."""
    if kind not in LETTER_KINDS or not re.fullmatch(r"\d{2}:\d{2}", slot):
        raise ValueError(f"unknown letter slot {kind} {slot}")
    from mail_schedule import slot_day

    day = slot_day(sent_at, slot).isoformat()
    folder = root / "archive" / day
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"{kind}-{slot.replace(':', '')}"
    (folder / f"{stem}.html").write_text(html_body, encoding="utf-8")
    (folder / f"{stem}.txt").write_text(text, encoding="utf-8")
    meta = {
        "kind": kind,
        "slot": slot,
        "subject": subject.strip(),
        "sentAt": sent_at.astimezone(SHANGHAI).isoformat(),
    }
    (folder / f"{stem}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def publish_sent_letter(kind: str, sent_at: datetime, slot: str, subject: str, html_body: str, text: str) -> None:
    try:
        root = repo_root()
        remember_letter(root, kind, slot, sent_at, subject, html_body, text)
        rebuild_site(root, sent_at)
    except OSError as exc:
        print(f"site update failed: {exc}")
    else:
        print(f"site updated for {kind} {slot}")


def publish_generated_letter(kind: str, sent_at: datetime, slot: str, subject: str, html_body: str, text: str) -> None:
    """Keep a generated letter on the site. Mail is not sent."""
    import os

    root = repo_root()
    remember_letter(root, kind, slot, sent_at, subject, html_body, text)
    if os.environ.get("SITE_REFRESH", "").strip() != "1":
        rebuild_site(root, sent_at)
    print(f"published {kind} {slot}")


def _blank(kind: str, slot: str) -> dict[str, str]:
    return {
        "kind": kind,
        "slot": slot,
        "subject": "",
        "sentAt": "",
        "html": "",
        "text": "",
    }


def collect_day(root: Path, day: str) -> list[dict[str, str]]:
    found: dict[str, dict[str, str]] = {}
    state = root / "mail-state" / day
    if state.is_dir():
        for path in sorted(state.iterdir()):
            parsed = STEM_RE.match(path.name)
            if parsed is None or not path.is_file():
                continue
            kind, hhmm = parsed.group(1), parsed.group(2)
            row = _blank(kind, _slot_text(hhmm))
            sent = _parse_sent_at(path.read_text(encoding="utf-8"))
            if sent is not None:
                row["sentAt"] = sent.isoformat()
            found[path.name] = row
    folder = root / "archive" / day
    if folder.is_dir():
        for path in sorted(folder.glob("*.json")):
            parsed = STEM_RE.match(path.stem)
            if parsed is None:
                continue
            kind, hhmm = parsed.group(1), parsed.group(2)
            row = found.get(path.stem) or _blank(kind, _slot_text(hhmm))
            try:
                meta = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                meta = {}
            if isinstance(meta, dict):
                subject = str(meta.get("subject") or "").strip()
                sent = _parse_sent_at(str(meta.get("sentAt") or ""))
                if subject:
                    row["subject"] = subject
                if sent is not None:
                    row["sentAt"] = sent.isoformat()
            html_path = path.with_suffix(".html")
            text_path = path.with_suffix(".txt")
            if html_path.is_file():
                row["html"] = html_path.read_text(encoding="utf-8")
                if not row["subject"]:
                    row["subject"] = _html_title(row["html"])
            elif text_path.is_file():
                row["text"] = text_path.read_text(encoding="utf-8")
            found[path.stem] = row
    rows = list(found.values())
    rows.sort(key=lambda item: (item["sentAt"] or "9999", item["kind"], item["slot"]))
    return rows


def rank_tabs_markup(items: list[tuple[str, str, str]]) -> str:
    """Tab shell for one trending letter. Without JavaScript every board stays visible."""
    if not items:
        return ""
    buttons: list[str] = []
    panels: list[str] = []
    for index, (key, label, inner) in enumerate(items):
        selected = "true" if index == 0 else "false"
        buttons.append(
            f'<button type="button" role="tab" id="tab-{key}" aria-controls="rank-{key}" '
            f'aria-selected="{selected}">{html.escape(label)}</button>'
        )
        panels.append(
            f'<div class="rank-panel" id="rank-{key}" role="tabpanel" aria-labelledby="tab-{key}">'
            f"{inner}</div>"
        )
    return (
        f"<style>{RANK_TAB_STYLE}</style>"
        '<div class="ranks" data-ranks>'
        f'<div class="rank-tabs" role="tablist" style="display:none">{"".join(buttons)}</div>'
        f'{"".join(panels)}</div>'
        f"<script>{RANK_TAB_SCRIPT}</script>"
    )


def with_rank_tabs(page: str) -> str:
    """Add ranking tabs to a letter that was saved before the tab layout existed."""
    if "data-ranks" in page:
        return page
    matches = list(RANK_SECTION_RE.finditer(page))
    if len(matches) < 2:
        return page
    items: list[tuple[str, str, str]] = []
    for index, match in enumerate(matches):
        title = match.group(1)
        inner = match.group(0)
        if "<table" in inner and "rank-scroll" not in inner:
            inner = inner.replace(
                "<table",
                '<div class="rank-scroll" style="overflow-x:auto;"><table',
                1,
            )
            inner = inner.replace("</table>", "</table></div>", 1)
        items.append((f"board-{index}", RANK_LABEL.get(title, title), inner))
    block = rank_tabs_markup(items)
    start, end = matches[0].start(), matches[-1].end()
    return page[:start] + block + page[end:]


def _clock(sent_at: str) -> str:
    parsed = _parse_sent_at(sent_at)
    if parsed is None:
        return ""
    return parsed.strftime("%H:%M")


def open_links_in_new_tab(page: str) -> str:
    """Make every anchor open in a new browser tab."""

    def rewrite(match: re.Match[str]) -> str:
        attrs = match.group(1)
        if re.search(r"\btarget\s*=", attrs, re.I):
            attrs = re.sub(
                r"\btarget\s*=\s*(['\"]).*?\1",
                'target="_blank"',
                attrs,
                count=1,
                flags=re.I,
            )
        else:
            attrs = f'{attrs} target="_blank"'
        if not re.search(r"\brel\s*=", attrs, re.I):
            attrs = f'{attrs} rel="noopener noreferrer"'
        elif "noopener" not in attrs.casefold():
            attrs = re.sub(
                r"\brel\s*=\s*(['\"])(.*?)\1",
                lambda found: f'rel="{found.group(2)} noopener noreferrer"',
                attrs,
                count=1,
                flags=re.I,
            )
        return f"<a{attrs}>"

    return ANCHOR_RE.sub(rewrite, page)


def theme_published_letter(page: str) -> str:
    """Restyle archived letter HTML for the public page without changing the mail archive."""
    themed = page
    themed = re.sub(r"background:\s*#f6f8fa", "background:transparent", themed, flags=re.I)
    themed = re.sub(
        r"background:\s*#1f2328",
        "background:linear-gradient(135deg,#0c2430 0%,#123a48 55%,#0f2f3c 100%)",
        themed,
        flags=re.I,
    )
    themed = re.sub(r"color:\s*#c9d1d9", "color:#9ad7d0", themed, flags=re.I)
    themed = re.sub(r"color:\s*#0969da", "color:#0f766e", themed, flags=re.I)
    themed = re.sub(r"border-radius:\s*999px", "border-radius:8px", themed, flags=re.I)
    style_tag = f"<style data-daily-theme>{LETTER_PUBLISH_STYLE}</style>"
    if re.search(r"</head>", themed, re.I):
        return re.sub(r"</head>", style_tag + "</head>", themed, count=1, flags=re.I)
    return style_tag + themed


def _shift_day(day: str, delta: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=delta)).isoformat()


def _window_days(today: str) -> set[str]:
    """Shanghai calendar today and yesterday. Not a rolling 48-hour span."""
    return {today, _shift_day(today, -1)}


def _recency_key(day: str, row: dict[str, str]) -> tuple[str, str, str]:
    slot = row.get("slot") or ""
    sent = row.get("sentAt") or f"{day}T{slot or '00:00'}:00+08:00"
    return (sent, day, slot)


def latest_letters(
    days: list[tuple[str, list[dict[str, str]]]], today: str
) -> dict[str, tuple[str, dict[str, str]] | None]:
    """Newest letter per channel inside today and yesterday."""
    allowed = _window_days(today)
    chosen: dict[str, tuple[str, dict[str, str]] | None] = {kind: None for kind in KIND_ORDER}
    for day, rows in days:
        if day not in allowed:
            continue
        for row in rows:
            kind = row["kind"]
            if kind not in chosen:
                continue
            current = chosen[kind]
            if current is None or _recency_key(day, row) > _recency_key(current[0], current[1]):
                chosen[kind] = (day, row)
    return chosen


def _shown_day(folder_day: str, row: dict[str, str]) -> str:
    """Shanghai date the letter was actually sent. The archive folder can be older."""
    sent = _parse_sent_at(row.get("sentAt") or "")
    if sent is None:
        return folder_day
    return sent.date().isoformat()


def _letter_html(day: str, row: dict[str, str], *, heading: bool = True) -> str:
    title = KIND_TITLE[row["kind"]]
    stem = f"{row['kind']}-{row['slot'].replace(':', '')}"
    shown = _shown_day(day, row)
    clock = _clock(row["sentAt"])
    when = f"{shown} {clock} 更新" if clock else f"{shown} 已更新"
    subject = row["subject"]
    head = f"<h2 id=\"letter-{stem}\">{html.escape(title)}</h2>" if heading else ""
    meta = f"<p class=\"meta\">{html.escape(when)}"
    if subject:
        meta += f" · {html.escape(subject)}"
    meta += "</p>"
    attrs = f' data-day="{html.escape(shown)}" data-channel="{html.escape(row["kind"])}"'
    if row["html"]:
        href = f"letters/{day}/{stem}.html"
        frame = (
            f"<iframe title=\"{html.escape(title)}\" src=\"{href}\" "
            "onload=\"fitLetter(this)\"></iframe>"
            f"<p class=\"open\"><a href=\"{href}\" target=\"_blank\" rel=\"noopener noreferrer\">单独打开这一栏</a></p>"
        )
        return f"<article class=\"letter\"{attrs}>{head}{meta}{frame}</article>"
    if row["text"]:
        body = f"<pre>{html.escape(row['text'])}</pre>"
        return f"<article class=\"letter\"{attrs}>{head}{meta}{body}</article>"
    note = "这一栏已经更新。当时没有把正文留在页面上，之后更新的内容会完整显示在这里。"
    return f"<article class=\"letter missing\"{attrs}>{head}{meta}<p>{note}</p></article>"


def channel_tabs_markup(
    chosen: dict[str, tuple[str, dict[str, str]] | None],
    today: str,
    root: Path | None = None,
) -> str:
    """One tab per channel, labeled with the channel name and no send time."""
    selected_index = 0
    for index, kind in enumerate(KIND_ORDER):
        if chosen.get(kind) is not None:
            selected_index = index
            break
    buttons: list[str] = []
    panels: list[str] = []
    for index, kind in enumerate(KIND_ORDER):
        key = f"channel-{kind}"
        label = KIND_TAB_LABEL.get(kind, KIND_TITLE[kind])
        selected = "true" if index == selected_index else "false"
        hidden = "" if index == selected_index else " hidden"
        buttons.append(
            f'<button type="button" role="tab" id="tab-{key}" '
            f'aria-controls="panel-{key}" aria-selected="{selected}">'
            f"{html.escape(label)}</button>"
        )
        item = chosen.get(kind)
        if kind == "classics":
            from classics_pages import classics_board_markup

            body = classics_board_markup(date.fromisoformat(today))
        elif kind == "ai":
            from ai_pages import ai_board_markup

            body = ai_board_markup(date.fromisoformat(today), root)
        elif item is None:
            body = (
                f'<p class="empty" data-channel="{html.escape(kind)}" data-empty="true">'
                "今天和昨天都还没有这一栏。</p>"
            )
        else:
            day, row = item
            body = _letter_html(day, row, heading=False)
        panels.append(
            f'<div class="letter-panel" id="panel-{key}" role="tabpanel" '
            f'aria-labelledby="tab-{key}"{hidden}>{body}</div>'
        )
    return (
        '<div class="letter-switch" data-letters data-prefix="channel">'
        f'<div class="letter-tabs" role="tablist">{"".join(buttons)}</div>'
        f'{"".join(panels)}</div>'
    )


def _pending_copy(today_sent: bool, yesterday_shown: bool) -> tuple[str, str]:
    if today_sent:
        return " hidden", "今天还没有更新的内容。"
    if yesterday_shown:
        return "", "今天还没有更新的内容。下面是昨天的内容。"
    return "", "今天还没有更新的内容。"


def render_index(
    days: list[tuple[str, list[dict[str, str]]]], today: str, root: Path | None = None
) -> str:
    chosen = latest_letters(days, today)
    yesterday = _shift_day(today, -1)
    mailed = {kind: item for kind, item in chosen.items() if kind not in BOARD_KINDS}
    today_sent = any(item is not None and _shown_day(item[0], item[1]) == today for item in mailed.values())
    yesterday_shown = any(
        item is not None and _shown_day(item[0], item[1]) == yesterday for item in mailed.values()
    )
    pending_attr, pending_text = _pending_copy(today_sent, yesterday_shown)
    lead = f"今天 · {today}"
    body = channel_tabs_markup(chosen, today, root)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>今日内容 · Daily Thoughts</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=Noto+Serif+SC:wght@500;700&family=Space+Grotesk:wght@500;700&display=swap" rel="stylesheet">
  <style>
    :root {{
      color-scheme: light;
      --ink: #071822;
      --panel: #0c2430;
      --panel-2: #123a48;
      --surface: #eef4f8;
      --card: rgba(255,255,255,0.78);
      --line: #b7c7d6;
      --accent: #14b8a6;
      --accent-ink: #0f766e;
      --text: #102433;
      --muted: #5b6f7e;
      --glow: rgba(20,184,166,0.18);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      color: var(--text);
      font-family: "IBM Plex Sans", "PingFang SC", "Noto Sans SC", sans-serif;
      background:
        radial-gradient(1100px 520px at 8% -8%, #c7e8ef 0%, transparent 58%),
        radial-gradient(900px 480px at 100% 0%, #d7e2f6 0%, transparent 52%),
        linear-gradient(180deg, #eef5f8 0%, #e5eef5 48%, #e8f1f4 100%);
    }}
    body::before {{
      content: "";
      position: fixed;
      inset: 0;
      pointer-events: none;
      z-index: 0;
      opacity: 0.55;
      background-image:
        linear-gradient(rgba(7,24,34,0.045) 1px, transparent 1px),
        linear-gradient(90deg, rgba(7,24,34,0.045) 1px, transparent 1px);
      background-size: 32px 32px;
      mask-image: radial-gradient(ellipse at center, #000 35%, transparent 85%);
    }}
    main {{
      position: relative;
      z-index: 1;
      max-width: 980px;
      margin: 0 auto;
      padding: 28px 16px 72px;
      animation: rise 0.55s ease both;
    }}
    @keyframes rise {{
      from {{ opacity: 0; transform: translateY(10px); }}
      to {{ opacity: 1; transform: none; }}
    }}
    @keyframes accent-in {{
      from {{ transform: scaleX(0); }}
      to {{ transform: scaleX(1); }}
    }}
    header.top {{
      position: relative;
      overflow: hidden;
      background:
        linear-gradient(135deg, var(--panel) 0%, var(--panel-2) 48%, #0f2f3c 100%);
      color: #eef8fb;
      border-radius: 18px;
      padding: 26px 26px 24px;
      border: 1px solid rgba(255,255,255,0.08);
      box-shadow: 0 18px 40px rgba(7,24,34,0.16);
    }}
    header.top::before {{
      content: "";
      position: absolute;
      left: 0; top: 0; bottom: 0;
      width: 4px;
      background: linear-gradient(180deg, #5eead4, #14b8a6 55%, #0ea5e9);
      animation: accent-in 0.7s ease both;
      transform-origin: top;
    }}
    header.top::after {{
      content: "";
      position: absolute;
      right: -40px; top: -60px;
      width: 220px; height: 220px;
      border-radius: 50%;
      background: radial-gradient(circle, var(--glow), transparent 68%);
      pointer-events: none;
    }}
    .brand {{
      position: relative;
      margin: 0;
      font-family: "Space Grotesk", "IBM Plex Sans", sans-serif;
      font-size: 12px;
      letter-spacing: 0.18em;
      text-transform: uppercase;
      color: #9ad7d0;
      font-weight: 700;
    }}
    h1 {{
      position: relative;
      margin: 10px 0 0;
      font-family: "Space Grotesk", "IBM Plex Sans", sans-serif;
      font-size: clamp(30px, 5vw, 40px);
      line-height: 1.1;
      letter-spacing: -0.03em;
      font-weight: 700;
    }}
    header.top p {{
      position: relative;
      margin: 10px 0 0;
      color: #b7ccd6;
      font-size: 14px;
      line-height: 1.65;
      max-width: 42rem;
    }}
    #lead {{
      margin-top: 12px;
      font-size: 15px;
      color: #dff7f3;
      font-weight: 500;
    }}
    .letter-switch {{ margin-top: 20px; }}
    .letter-tabs {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin: 0 0 14px;
      padding: 6px;
      border-radius: 12px;
      background: rgba(255,255,255,0.55);
      border: 1px solid rgba(183,199,214,0.9);
      backdrop-filter: blur(10px);
    }}
    .letter-tabs button {{
      appearance: none;
      border: 1px solid transparent;
      background: transparent;
      color: #2b4556;
      border-radius: 8px;
      padding: 10px 14px;
      font: inherit;
      font-family: "Space Grotesk", "IBM Plex Sans", sans-serif;
      font-size: 12px;
      font-weight: 700;
      line-height: 1.2;
      letter-spacing: 0.08em;
      cursor: pointer;
      transition: background .18s ease, color .18s ease, border-color .18s ease, transform .18s ease;
    }}
    .letter-tabs button:hover {{
      background: rgba(20,184,166,0.1);
      color: var(--ink);
    }}
    .letter-tabs button[aria-selected="true"] {{
      background: var(--panel);
      border-color: var(--panel);
      color: #e8fbff;
      box-shadow: inset 0 -2px 0 var(--accent);
    }}
    article.letter {{
      margin-top: 0;
      background: var(--card);
      border: 1px solid rgba(183,199,214,0.95);
      border-radius: 16px;
      padding: 16px 16px 12px;
      backdrop-filter: blur(12px);
      box-shadow: 0 10px 28px rgba(7,24,34,0.06);
      animation: rise 0.35s ease both;
    }}
    article.letter h2 {{
      margin: 0;
      font-family: "Space Grotesk", "IBM Plex Sans", sans-serif;
      font-size: 18px;
      letter-spacing: -0.02em;
    }}
    .meta {{ margin: 6px 0 12px; color: var(--muted); font-size: 13px; }}
    article.missing {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 16px 18px;
    }}
    article.missing p:last-child {{ margin: 0; color: var(--muted); line-height: 1.6; }}
    iframe {{
      width: 100%;
      min-height: 280px;
      border: 0;
      border-radius: 12px;
      background: rgba(243,247,251,0.9);
      display: block;
    }}
    .open {{ margin: 10px 0 0; font-size: 13px; }}
    .open a, a {{ color: var(--accent-ink); text-decoration-thickness: 1px; }}
    .open a:hover, a:hover {{ color: #0d9488; }}
    pre {{
      white-space: pre-wrap;
      background: rgba(255,255,255,0.9);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 16px;
    }}
    .empty {{
      background: var(--card);
      border: 1px dashed var(--line);
      border-radius: 14px;
      padding: 18px;
      color: var(--muted);
      backdrop-filter: blur(8px);
    }}
    details.earlier {{ margin-top: 36px; }}
    details.earlier summary {{
      cursor: pointer;
      color: var(--muted);
      font-family: "Space Grotesk", "IBM Plex Sans", sans-serif;
      letter-spacing: 0.04em;
    }}
    .day-label {{
      margin-top: 22px;
      font-size: 15px;
      color: var(--muted);
      font-family: "Space Grotesk", "IBM Plex Sans", sans-serif;
      letter-spacing: 0.06em;
    }}
    #pending {{ margin-top: 14px; color: #fde68a; }}
    #pending[hidden] {{ display: none; }}
    .classics-head {{
      background: rgba(255,255,255,0.78);
      border: 1px solid rgba(183,199,214,0.95);
      border-radius: 16px;
      padding: 18px 18px 14px;
    }}
    .classics-kicker {{
      margin: 0;
      color: #8f2d2d;
      font-family: "Noto Serif SC", "Songti SC", serif;
      letter-spacing: 0.18em;
      font-size: 12px;
    }}
    .classics-head h2 {{
      margin: 8px 0 0;
      font-family: "Noto Serif SC", "Songti SC", serif;
      font-size: 28px;
      letter-spacing: 0.08em;
    }}
    .classics-head p {{ margin: 8px 0 0; line-height: 1.7; }}
    .classic-cards {{
      list-style: none;
      margin: 12px 0 0;
      padding: 0;
      display: grid;
      gap: 10px;
    }}
    .classic-cards a {{
      display: block;
      position: relative;
      text-decoration: none;
      color: #1c140c;
      background: #f7f1e6;
      border: 1px solid #e0d3c0;
      border-radius: 14px;
      padding: 14px 16px 14px 58px;
    }}
    .classic-cards a:hover {{ border-color: #8f2d2d; }}
    .classic-no {{
      position: absolute;
      left: 14px;
      top: 16px;
      width: 32px;
      height: 32px;
      border: 1px solid #8f2d2d;
      color: #8f2d2d;
      display: flex;
      align-items: center;
      justify-content: center;
      font-family: "Noto Serif SC", "Songti SC", serif;
    }}
    .classic-meta {{
      display: block;
      color: #6d5c4a;
      font-size: 12px;
      letter-spacing: 0.08em;
    }}
    .classic-cards strong {{
      display: block;
      margin-top: 4px;
      font-family: "Noto Serif SC", "Songti SC", serif;
      font-size: 22px;
      letter-spacing: 0.04em;
    }}
    .classic-lead {{
      display: block;
      margin-top: 6px;
      font-size: 16px;
      line-height: 1.7;
    }}
    .classic-note {{
      display: block;
      margin-top: 6px;
      font-size: 13px;
      line-height: 1.65;
      color: #3d342b;
    }}
    .classic-note b {{
      color: #8f2d2d;
      margin-right: 6px;
    }}
    .ai-head {{
      background: rgba(255,255,255,0.78);
      border: 1px solid rgba(183,199,214,0.95);
      border-radius: 16px;
      padding: 18px 18px 14px;
    }}
    .ai-kicker {{
      margin: 0;
      color: #0f766e;
      font-family: "Space Grotesk", "IBM Plex Sans", sans-serif;
      letter-spacing: 0.18em;
      font-size: 12px;
      font-weight: 700;
    }}
    .ai-head h2 {{
      margin: 8px 0 0;
      font-family: "Space Grotesk", "IBM Plex Sans", sans-serif;
      font-size: 28px;
      letter-spacing: -0.03em;
    }}
    .ai-head p {{ margin: 8px 0 0; line-height: 1.7; }}
    .ai-cards {{
      list-style: none;
      margin: 12px 0 0;
      padding: 0;
      display: grid;
      gap: 10px;
    }}
    .ai-cards a {{
      display: block;
      position: relative;
      text-decoration: none;
      color: #102433;
      background: rgba(255,255,255,0.82);
      border: 1px solid #b7c7d6;
      border-radius: 14px;
      padding: 14px 16px 14px 58px;
    }}
    .ai-cards a:hover {{ border-color: #0f766e; }}
    .ai-no {{
      position: absolute;
      left: 14px;
      top: 16px;
      width: 32px;
      height: 32px;
      border: 1px solid #0f766e;
      color: #0f766e;
      display: flex;
      align-items: center;
      justify-content: center;
      font-family: "Space Grotesk", "IBM Plex Sans", sans-serif;
      font-weight: 700;
    }}
    .ai-meta {{
      display: block;
      color: #5b6f7e;
      font-size: 12px;
      letter-spacing: 0.08em;
    }}
    .ai-cards strong {{
      display: block;
      margin-top: 4px;
      font-size: 18px;
      line-height: 1.45;
    }}
    .ai-summary {{
      display: block;
      margin-top: 6px;
      font-size: 14px;
      line-height: 1.7;
      color: #2b4556;
    }}
    .ai-open {{
      display: block;
      margin-top: 8px;
      font-size: 13px;
      color: #0f766e;
    }}
    .ai-empty {{
      background: var(--card);
      border: 1px dashed var(--line);
      border-radius: 14px;
      padding: 18px;
      color: var(--muted);
      margin-top: 12px;
    }}
    @media (max-width: 640px) {{
      header.top {{ padding: 22px 18px; }}
      .letter-tabs button {{ padding: 9px 10px; letter-spacing: 0.04em; font-size: 11px; }}
    }}
  </style>
</head>
<body>
  <main>
    <header class="top">
      <p class="brand">Daily Thoughts</p>
      <h1>今日内容</h1>
      <p id="lead" data-date="{html.escape(today)}">{html.escape(lead)}</p>
      <p>这里显示今天和昨天的内容，每天上海时间 08:00 和 17:00 更新。中国古代文学每天换十篇，点进去能看原文、配图，以及它在表达什么、意境在哪、好在哪里。人工智能一栏列出当天最多十条，覆盖产业变化、工具用法和思想判断。</p>
      <p id="pending"{pending_attr}>{html.escape(pending_text)}</p>
    </header>
    {body}
  </main>
  <script>
    function fitLetter(frame) {{
      try {{
        frame.style.height = (frame.contentDocument.documentElement.scrollHeight + 12) + "px";
      }} catch (err) {{}}
    }}
    function showLetterPanel(root, id) {{
      if (!root) return;
      var panels = root.querySelectorAll(".letter-panel");
      for (var i = 0; i < panels.length; i++) panels[i].hidden = panels[i].id !== id;
      var bar = root.querySelector(".letter-tabs");
      if (!bar) return;
      var tabs = bar.querySelectorAll("[role='tab']");
      for (var j = 0; j < tabs.length; j++) {{
        tabs[j].setAttribute("aria-selected", tabs[j].getAttribute("aria-controls") === id ? "true" : "false");
      }}
      var active = document.getElementById(id);
      if (!active) return;
      var frame = active.querySelector("iframe");
      if (frame) fitLetter(frame);
    }}
    document.addEventListener("click", function (event) {{
      var tab = event.target.closest ? event.target.closest(".letter-tabs [role='tab']") : null;
      if (!tab) return;
      var root = tab.closest("[data-letters]");
      if (!root) return;
      var id = tab.getAttribute("aria-controls");
      showLetterPanel(root, id);
      if (id === "panel-channel-ai") history.replaceState(null, "", "#ai");
      else if (location.hash === "#ai") history.replaceState(null, "", location.pathname + location.search);
    }});
    if (location.hash === "#ai") {{
      showLetterPanel(document.querySelector("[data-letters]"), "panel-channel-ai");
    }}
    window.addEventListener("message", function (event) {{
      var data = event.data || {{}};
      if (data.source !== "daily-letter") return;
      var frames = document.querySelectorAll("iframe");
      for (var i = 0; i < frames.length; i++) {{
        if (frames[i].contentWindow === event.source) {{
          frames[i].style.height = (Number(data.height) + 12) + "px";
        }}
      }}
    }});
    (function () {{
      function pad(n) {{ return n < 10 ? "0" + n : String(n); }}
      function shanghaiDay(offset) {{
        var parts = new Intl.DateTimeFormat("en-US", {{
          timeZone: "Asia/Shanghai", year: "numeric", month: "2-digit", day: "2-digit"
        }}).formatToParts(new Date());
        var y = 0, m = 0, d = 0;
        for (var i = 0; i < parts.length; i++) {{
          if (parts[i].type === "year") y = Number(parts[i].value);
          if (parts[i].type === "month") m = Number(parts[i].value);
          if (parts[i].type === "day") d = Number(parts[i].value);
        }}
        var utc = new Date(Date.UTC(y, m - 1, d));
        utc.setUTCDate(utc.getUTCDate() - offset);
        return utc.getUTCFullYear() + "-" + pad(utc.getUTCMonth() + 1) + "-" + pad(utc.getUTCDate());
      }}
      var today = shanghaiDay(0);
      var yesterday = shanghaiDay(1);
      var lead = document.getElementById("lead");
      if (lead) {{
        lead.dataset.date = today;
        lead.textContent = "今天 · " + today;
      }}
      var letters = document.querySelectorAll("article.letter[data-day]");
      var todayCount = 0;
      for (var n = 0; n < letters.length; n++) {{
        var day = letters[n].getAttribute("data-day");
        if (day === today) {{
          todayCount++;
        }} else if (day !== yesterday) {{
          var note = document.createElement("p");
          note.className = "empty";
          note.setAttribute("data-empty", "true");
          note.textContent = "今天和昨天都还没有这一栏。";
          letters[n].replaceWith(note);
        }}
      }}
      var pending = document.getElementById("pending");
      if (pending) {{
        pending.hidden = todayCount > 0;
        if (todayCount === 0) {{
          var still = document.querySelectorAll("article.letter[data-day]");
          var yesterdayCount = 0;
          for (var k = 0; k < still.length; k++) {{
            if (still[k].getAttribute("data-day") === yesterday) yesterdayCount++;
          }}
          pending.textContent = yesterdayCount
            ? "今天还没有更新的内容。下面是昨天的内容。"
            : "今天还没有更新的内容。";
        }}
      }}
    }})();
  </script>
  <script src="classics/read.js"></script>
</body>
</html>
"""


def list_days(root: Path) -> list[str]:
    names: set[str] = set()
    for folder_name in ("mail-state", "archive"):
        folder = root / folder_name
        if not folder.is_dir():
            continue
        for child in folder.iterdir():
            if child.is_dir() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", child.name):
                names.add(child.name)
    return sorted(names, reverse=True)


def rebuild_site(root: Path, now: datetime | None = None) -> Path:
    current = now or datetime.now(SHANGHAI)
    today = _day_key(current)
    days = [(day, collect_day(root, day)) for day in list_days(root)]
    docs = root / "docs"
    letters = docs / "letters"
    if letters.exists():
        shutil.rmtree(letters)
    letters.mkdir(parents=True, exist_ok=True)
    # The index only links today and yesterday. Older letter HTML stays in
    # archive/ and is not published again.
    window = _window_days(today)
    for day, rows in days:
        if day not in window:
            continue
        for row in rows:
            if not row["html"]:
                continue
            stem = f"{row['kind']}-{row['slot'].replace(':', '')}"
            target = letters / day
            target.mkdir(parents=True, exist_ok=True)
            body = row["html"]
            if row["kind"] == "trending":
                body = with_rank_tabs(body)
            elif row["kind"] in {"events", "ideas"}:
                body = annotate_study_letter(body)
            (target / f"{stem}.html").write_text(
                theme_published_letter(open_links_in_new_tab(body)),
                encoding="utf-8",
            )
    from classics_pages import publish_classics

    publish_classics(docs)
    index = docs / "index.html"
    index.write_text(render_index(days, today, root), encoding="utf-8")
    (docs / ".nojekyll").write_text("", encoding="utf-8")
    return index


def main() -> None:
    path = rebuild_site(repo_root())
    print(path)


if __name__ == "__main__":
    main()
