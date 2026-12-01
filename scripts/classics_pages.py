#!/usr/bin/env python3
"""Choose the day's ten pieces and render the reading pages."""

from __future__ import annotations

import html
import json
from datetime import date
from pathlib import Path

from classics_art import ink_svg
from classics_bank import PIECES

DAILY_COUNT = 10
NUMERALS = ("壹", "贰", "叁", "肆", "伍", "陆", "柒", "捌", "玖", "拾")
SITE = "https://uncle-leung.github.io/daily_thoughts"

REQUIRED = (
    "id",
    "title",
    "author",
    "dynasty",
    "genre",
    "source",
    "motif",
    "seal",
    "lead",
    "express",
    "mood",
    "why_short",
    "caption",
    "text",
    "vernacular",
    "saying",
    "yijing",
    "craft",
    "reading",
    "notes",
)


def to_ordinal(year: int, month: int, day: int) -> int:
    """Match datetime.date.toordinal: 1 January of year 1 is day 1."""
    months = (0, 0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    before_year = (year - 1) * 365 + (year - 1) // 4 - (year - 1) // 100 + (year - 1) // 400
    extra = 1 if month > 2 and leap else 0
    return before_year + months[month] + extra + day


def selection_window(total: int, count: int = DAILY_COUNT) -> int:
    usable = (total // count) * count
    return max(1, usable // count)


def select_pieces(day: date, pieces: list[dict] | None = None, count: int = DAILY_COUNT) -> list[dict]:
    bank = list(pieces if pieces is not None else PIECES)
    if not bank:
        return []
    usable = (len(bank) // count) * count or len(bank)
    pool = bank[:usable]
    windows = max(1, usable // count) if usable >= count else 1
    start = (day.toordinal() % windows) * count
    return pool[start : start + min(count, len(pool))]


def validate_bank(pieces: list[dict] | None = None) -> None:
    bank = pieces if pieces is not None else PIECES
    if len(bank) < DAILY_COUNT or len(bank) % DAILY_COUNT:
        raise ValueError("the classics bank must be a positive multiple of 10")
    seen: set[str] = set()
    for piece in bank:
        missing = [key for key in REQUIRED if not piece.get(key)]
        if missing:
            raise ValueError(f"{piece.get('id')} missing {missing}")
        piece_id = str(piece["id"])
        if piece_id in seen:
            raise ValueError(f"duplicate id {piece_id}")
        seen.add(piece_id)
        if len(piece["notes"]) < 3:
            raise ValueError(f"{piece_id} needs at least three line notes")
        for note in piece["notes"]:
            if not note.get("quote") or not note.get("gloss") or not note.get("craft"):
                raise ValueError(f"{piece_id} has an empty note")


def card_payload(pieces: list[dict] | None = None) -> list[dict[str, str]]:
    bank = pieces if pieces is not None else PIECES
    return [
        {
            "id": piece["id"],
            "title": piece["title"],
            "author": piece["author"],
            "dynasty": piece["dynasty"],
            "genre": piece["genre"],
            "lead": piece["lead"],
            "express": piece["express"],
            "mood": piece["mood"],
            "why_short": piece["why_short"],
        }
        for piece in bank
    ]


def classics_board_markup(day: date) -> str:
    pieces = select_pieces(day)
    windows = selection_window(len(PIECES))
    index = day.toordinal() % windows
    cards = []
    for number, piece in enumerate(pieces):
        cards.append(
            "<li>"
            f'<a href="classics/{html.escape(piece["id"])}.html">'
            f'<span class="classic-no">{NUMERALS[number]}</span>'
            f'<span class="classic-meta">{html.escape(piece["dynasty"])} · {html.escape(piece["author"])} · {html.escape(piece["genre"])}</span>'
            f'<strong>{html.escape(piece["title"])}</strong>'
            f'<span class="classic-lead">{html.escape(piece["lead"])}</span>'
            f'<span class="classic-note"><b>表达</b>{html.escape(piece["express"])}</span>'
            f'<span class="classic-note"><b>意境</b>{html.escape(piece["mood"])}</span>'
            f'<span class="classic-note"><b>好在</b>{html.escape(piece["why_short"])}</span>'
            "</a></li>"
        )
    return (
        f'<section class="classics" data-classics-root data-built="{day.isoformat()}">'
        '<div class="classics-head">'
        '<p class="classics-kicker">中国古代文学</p>'
        "<h2>今日十篇</h2>"
        "<p>挑文采华丽、气势铺得开、意境站得住、读出来顺口的。每篇先看三句话：它在表达什么，意境在哪里，好在哪。</p>"
        f'<p class="meta" data-classics-date>{html.escape(day.isoformat())} · 上海 · 第 {index + 1} 组 / 共 {windows} 组 · 明天换十篇</p>'
        "</div>"
        f'<ol class="classic-cards" data-classics-list>{"".join(cards)}</ol>'
        "</section>"
        f'<script type="application/json" id="classics-catalog">{json.dumps(card_payload(), ensure_ascii=False)}</script>'
    )


def render_letter_html(day: date, pieces: list[dict] | None = None) -> str:
    chosen = pieces if pieces is not None else select_pieces(day)
    blocks = []
    for number, piece in enumerate(chosen, start=1):
        url = f"{SITE}/classics/{piece['id']}.html"
        blocks.append(
            "<div style=\"padding:18px 0;border-bottom:1px solid #e6e0d4;\">"
            f"<div style=\"font-size:12px;letter-spacing:0.08em;color:#8f3b2a;\">{number:02d} · {html.escape(piece['dynasty'])} · {html.escape(piece['author'])} · {html.escape(piece['genre'])}</div>"
            f"<div style=\"margin-top:6px;font-size:20px;font-weight:700;color:#1c140c;\">{html.escape(piece['title'])}</div>"
            f"<p style=\"margin:10px 0 0;font-size:17px;line-height:1.8;color:#1c140c;\">{html.escape(piece['lead'])}</p>"
            f"<p style=\"margin:8px 0 0;font-size:14px;line-height:1.7;color:#3d342b;\"><b style=\"color:#8f3b2a;\">表达</b> {html.escape(piece['express'])}</p>"
            f"<p style=\"margin:4px 0 0;font-size:14px;line-height:1.7;color:#3d342b;\"><b style=\"color:#8f3b2a;\">意境</b> {html.escape(piece['mood'])}</p>"
            f"<p style=\"margin:4px 0 0;font-size:14px;line-height:1.7;color:#3d342b;\"><b style=\"color:#8f3b2a;\">好在</b> {html.escape(piece['why_short'])}</p>"
            f"<p style=\"margin:8px 0 0;font-size:14px;\"><a href=\"{html.escape(url, quote=True)}\" style=\"color:#8f3b2a;\">打开这一篇：图、原文、逐句</a></p>"
            "</div>"
        )
    title = subject_for(day, chosen)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>{html.escape(title)}</title></head>
<body style="margin:0;padding:0;background:#f6f8fa;color:#1f2328;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Songti SC',serif;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f6f8fa;">
    <tr><td align="center" style="padding:24px 12px;">
      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:680px;">
        <tr><td style="background:#1f2328;color:#ffffff;padding:22px 24px;border-radius:12px 12px 0 0;">
          <div style="font-size:13px;letter-spacing:0.12em;color:#e7c7b2;">中国古代文学</div>
          <div style="font-size:22px;font-weight:700;margin-top:6px;">今日十篇</div>
          <div style="font-size:13px;color:#d9c7b8;margin-top:8px;">{html.escape(day.isoformat())} · 上海 · 每天换十篇</div>
        </td></tr>
        <tr><td style="background:#fffaf3;padding:8px 24px 22px;border:1px solid #e6e0d4;border-top:0;border-radius:0 0 12px 12px;">
          <p style="margin:16px 0 0;font-size:14px;line-height:1.75;color:#5c5146;">这十篇挑的是文采、气势、意境，和读出来顺不顺。点开可以看到配图、原文、白话，以及每一句在表达什么、意境在哪、好在哪里。</p>
          {''.join(blocks)}
        </td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>
"""


def render_letter_text(day: date, pieces: list[dict] | None = None) -> str:
    chosen = pieces if pieces is not None else select_pieces(day)
    lines = [
        f"中国古代文学 · 今日十篇 · {day.isoformat()}",
        "文采、气势、意境。点开链接可以看图和逐句说明。",
        "",
    ]
    for number, piece in enumerate(chosen, start=1):
        lines.extend(
            [
                f"{number}. {piece['title']} · {piece['dynasty']} · {piece['author']}",
                piece["lead"],
                f"表达：{piece['express']}",
                f"意境：{piece['mood']}",
                f"好在：{piece['why_short']}",
                f"{SITE}/classics/{piece['id']}.html",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def subject_for(day: date, pieces: list[dict] | None = None) -> str:
    chosen = pieces if pieces is not None else select_pieces(day)
    lead = chosen[0]["lead"] if chosen else "今日十篇"
    if len(lead) > 18:
        lead = lead[:18] + "…"
    return f"中国古代文学 · {day.month}月{day.day}日 · {lead}"


def _blocks(text: str) -> str:
    chunks = []
    for block in text.strip().split("\n\n"):
        rows = [line.strip() for line in block.splitlines() if line.strip()]
        if not rows:
            continue
        if rows == ["……"]:
            chunks.append('<p class="ellipsis">……</p>')
            continue
        inner = "".join(f"<span>{html.escape(line)}</span>" for line in rows)
        chunks.append(f'<div class="verse">{inner}</div>')
    return "".join(chunks)


def _notes(piece: dict) -> str:
    items = []
    for note in piece["notes"]:
        items.append(
            "<article class=\"note\">"
            f"<blockquote>{html.escape(note['quote'])}</blockquote>"
            f"<p><b>表达</b>{html.escape(note['gloss'])}</p>"
            f"<p><b>好在</b>{html.escape(note['craft'])}</p>"
            "</article>"
        )
    return "".join(items)


def render_detail(piece: dict) -> str:
    image = ink_svg(piece["id"], piece["motif"], piece["seal"], f"{piece['title']}：{piece['caption']}")
    return DETAIL_HTML.replace("@@TITLE@@", html.escape(piece["title"])).replace(
        "@@AUTHOR@@", html.escape(piece["author"])
    ).replace("@@DYNASTY@@", html.escape(piece["dynasty"])).replace(
        "@@GENRE@@", html.escape(piece["genre"])
    ).replace("@@SOURCE@@", html.escape(piece["source"])).replace(
        "@@LEAD@@", html.escape(piece["lead"])
    ).replace("@@EXPRESS@@", html.escape(piece["express"])).replace(
        "@@MOOD@@", html.escape(piece["mood"])
    ).replace("@@WHY@@", html.escape(piece["why_short"])).replace(
        "@@CAPTION@@", html.escape(piece["caption"])
    ).replace("@@SVG@@", image).replace("@@TEXT@@", _blocks(piece["text"])).replace(
        "@@VERNACULAR@@", html.escape(piece["vernacular"])
    ).replace("@@SAYING@@", html.escape(piece["saying"])).replace(
        "@@YIJING@@", html.escape(piece["yijing"])
    ).replace("@@CRAFT@@", html.escape(piece["craft"])).replace(
        "@@READING@@", html.escape(piece["reading"])
    ).replace("@@NOTES@@", _notes(piece)).replace("@@ID@@", html.escape(piece["id"]))


DETAIL_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>@@TITLE@@ · @@AUTHOR@@ · 中国古代文学</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@500;700&display=swap" rel="stylesheet">
  <style>
    :root { color-scheme: light; --ink:#1c140c; --cinnabar:#8f2d2d; --pine:#1f4a45; --muted:#6d5c4a; --line:#e0d3c0; --paper:#f6f0e4; }
    * { box-sizing: border-box; }
    body { margin:0; color:var(--ink); background:
      radial-gradient(900px 420px at 0% 0%, #f8e7d2 0%, transparent 55%),
      linear-gradient(180deg, #f8f3ea 0%, #f3ecdf 100%);
      font-family:"Noto Serif SC","Songti SC","STSong","PMingLiU",serif; }
    main { max-width: 760px; margin: 0 auto; padding: 22px 18px 72px; }
    .back { color: var(--cinnabar); text-decoration: none; font-size: 14px; letter-spacing: 0.08em; }
    figure { margin: 16px 0 8px; }
    figure svg { width: 100%; height: auto; display: block; border-radius: 16px; box-shadow: 0 16px 40px rgba(60,40,20,0.12); }
    figcaption { margin-top: 8px; color: var(--muted); font-size: 13px; line-height: 1.7; }
    .meta { margin: 18px 0 0; letter-spacing: 0.14em; font-size: 12px; color: var(--cinnabar); }
    h1 { margin: 8px 0 0; font-size: clamp(34px, 6vw, 48px); font-weight: 700; letter-spacing: 0.06em; }
    .source { margin: 8px 0 0; color: var(--muted); font-size: 14px; }
    .lead { margin: 18px 0 0; font-size: 22px; line-height: 1.85; }
    .trio { display: grid; gap: 8px; margin-top: 16px; }
    .trio p { margin: 0; padding: 10px 12px; background: rgba(255,255,255,0.55); border-left: 3px solid var(--cinnabar); line-height: 1.75; font-size: 15px; }
    .trio b { color: var(--cinnabar); margin-right: 6px; }
    h2 { margin: 32px 0 10px; font-size: 18px; letter-spacing: 0.16em; font-weight: 700; }
    .verse { margin: 0 0 14px; padding: 8px 0; }
    .verse span { display: block; font-size: 20px; line-height: 2; }
    .ellipsis { margin: 8px 0; letter-spacing: 0.4em; color: var(--muted); }
    .plain, .essay { font-size: 16px; line-height: 1.9; margin: 0; }
    .note { margin: 0 0 14px; padding: 12px 14px; background: rgba(255,255,255,0.62); border-radius: 12px; }
    .note blockquote { margin: 0; font-size: 18px; line-height: 1.7; }
    .note p { margin: 8px 0 0; font-size: 15px; line-height: 1.8; }
    .note b { color: var(--pine); margin-right: 6px; }
    .siblings { list-style: none; padding: 0; margin: 8px 0 0; }
    .siblings a { color: var(--pine); text-decoration: none; line-height: 1.9; }
    .siblings .current { color: var(--muted); }
  </style>
</head>
<body>
  <main data-piece="@@ID@@">
    <a class="back" href="../index.html#classics">返回今日十篇</a>
    <figure>
      @@SVG@@
      <figcaption>@@CAPTION@@ 配图是按这一篇的景物重画的水墨，不是古画原件。</figcaption>
    </figure>
    <p class="meta">@@DYNASTY@@ · @@AUTHOR@@ · @@GENRE@@</p>
    <h1>@@TITLE@@</h1>
    <p class="source">@@SOURCE@@</p>
    <p class="lead">@@LEAD@@</p>
    <div class="trio">
      <p><b>表达</b>@@EXPRESS@@</p>
      <p><b>意境</b>@@MOOD@@</p>
      <p><b>好在</b>@@WHY@@</p>
    </div>
    <h2>原文</h2>
    @@TEXT@@
    <h2>白话</h2>
    <p class="plain">@@VERNACULAR@@</p>
    <h2>这一篇在说什么</h2>
    <p class="essay">@@SAYING@@</p>
    <h2>逐句看</h2>
    @@NOTES@@
    <h2>意境</h2>
    <p class="essay">@@YIJING@@</p>
    <h2>好在哪里</h2>
    <p class="essay">@@CRAFT@@</p>
    <h2>怎样出声读</h2>
    <p class="essay">@@READING@@</p>
    <h2>今日另外几篇</h2>
    <ol class="siblings" data-classics-siblings></ol>
  </main>
  <script src="read.js"></script>
</body>
</html>
"""


READ_JS = r"""
function shanghaiYmd(offset) {
  var parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "Asia/Shanghai", year: "numeric", month: "2-digit", day: "2-digit"
  }).formatToParts(new Date());
  var y = 0, m = 0, d = 0;
  for (var i = 0; i < parts.length; i++) {
    if (parts[i].type === "year") y = Number(parts[i].value);
    if (parts[i].type === "month") m = Number(parts[i].value);
    if (parts[i].type === "day") d = Number(parts[i].value);
  }
  var utc = new Date(Date.UTC(y, m - 1, d));
  utc.setUTCDate(utc.getUTCDate() - (offset || 0));
  function pad(n) { return n < 10 ? "0" + n : String(n); }
  return {
    y: utc.getUTCFullYear(),
    m: utc.getUTCMonth() + 1,
    d: utc.getUTCDate(),
    text: utc.getUTCFullYear() + "-" + pad(utc.getUTCMonth() + 1) + "-" + pad(utc.getUTCDate())
  };
}

function toOrdinal(year, month, day) {
  var months = [0, 0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334];
  var leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  var before = (year - 1) * 365 + Math.floor((year - 1) / 4) - Math.floor((year - 1) / 100) + Math.floor((year - 1) / 400);
  return before + months[month] + (month > 2 && leap ? 1 : 0) + day;
}

function selectSlice(ordinal, total, count) {
  var usable = Math.floor(total / count) * count;
  var windows = Math.max(1, Math.floor(usable / count));
  var index = ((ordinal % windows) + windows) % windows;
  return { start: index * count, count: count, windows: windows, index: index };
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

var NUMERALS = ["壹", "贰", "叁", "肆", "伍", "陆", "柒", "捌", "玖", "拾"];

function cardHtml(piece, number) {
  return '<li><a href="classics/' + encodeURIComponent(piece.id) + '.html">' +
    '<span class="classic-no">' + NUMERALS[number] + '</span>' +
    '<span class="classic-meta">' + escapeHtml(piece.dynasty) + ' · ' + escapeHtml(piece.author) + ' · ' + escapeHtml(piece.genre) + '</span>' +
    '<strong>' + escapeHtml(piece.title) + '</strong>' +
    '<span class="classic-lead">' + escapeHtml(piece.lead) + '</span>' +
    '<span class="classic-note"><b>表达</b>' + escapeHtml(piece.express) + '</span>' +
    '<span class="classic-note"><b>意境</b>' + escapeHtml(piece.mood) + '</span>' +
    '<span class="classic-note"><b>好在</b>' + escapeHtml(piece.why_short) + '</span>' +
    '</a></li>';
}

function loadCatalog(done) {
  var node = document.getElementById("classics-catalog");
  if (node) {
    done(JSON.parse(node.textContent || "[]"));
    return;
  }
  var request = new XMLHttpRequest();
  request.open("GET", "catalog.json", true);
  request.onload = function () {
    if (request.status >= 200 && request.status < 300) done(JSON.parse(request.responseText));
  };
  request.send();
}

function bootIndex(catalog) {
  var root = document.querySelector("[data-classics-root]");
  if (!root) return;
  var today = shanghaiYmd(0);
  var slice = selectSlice(toOrdinal(today.y, today.m, today.d), catalog.length, 10);
  var dateNode = root.querySelector("[data-classics-date]");
  if (dateNode) {
    dateNode.textContent = today.text + " · 上海 · 第 " + (slice.index + 1) + " 组 / 共 " + slice.windows + " 组 · 明天换十篇";
  }
  if (root.getAttribute("data-built") !== today.text) {
    var list = root.querySelector("[data-classics-list]");
    var html = "";
    for (var i = 0; i < slice.count; i++) html += cardHtml(catalog[slice.start + i], i);
    if (list) list.innerHTML = html;
    root.setAttribute("data-built", today.text);
  }
  if (location.hash === "#classics" && typeof showLetterPanel === "function") {
    var host = document.querySelector("[data-letters]");
    showLetterPanel(host, "panel-channel-classics");
  }
}

function bootDetail(catalog) {
  var main = document.querySelector("main[data-piece]");
  var list = document.querySelector("[data-classics-siblings]");
  if (!main || !list) return;
  var today = shanghaiYmd(0);
  var slice = selectSlice(toOrdinal(today.y, today.m, today.d), catalog.length, 10);
  var current = main.getAttribute("data-piece");
  var html = "";
  for (var i = 0; i < slice.count; i++) {
    var piece = catalog[slice.start + i];
    if (piece.id === current) {
      html += '<li class="current">' + escapeHtml(piece.title) + ' · 正在读</li>';
    } else {
      html += '<li><a href="' + encodeURIComponent(piece.id) + '.html">' + escapeHtml(piece.title) + '</a></li>';
    }
  }
  list.innerHTML = html;
}

function boot() {
  loadCatalog(function (catalog) {
    bootIndex(catalog);
    bootDetail(catalog);
  });
  document.addEventListener("click", function (event) {
    var tab = event.target.closest ? event.target.closest(".letter-tabs [role='tab']") : null;
    if (!tab) return;
    var id = tab.getAttribute("aria-controls") || "";
    if (id === "panel-channel-classics") history.replaceState(null, "", "#classics");
    else if (location.hash === "#classics") history.replaceState(null, "", location.pathname + location.search);
  });
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
}
"""


def publish_classics(docs: Path) -> None:
    validate_bank()
    folder = docs / "classics"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "read.js").write_text(READ_JS.strip() + "\n", encoding="utf-8")
    (folder / "catalog.json").write_text(
        json.dumps(card_payload(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    for piece in PIECES:
        (folder / f"{piece['id']}.html").write_text(render_detail(piece), encoding="utf-8")
