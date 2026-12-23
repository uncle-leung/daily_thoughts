#!/usr/bin/env python3
"""Render the AI brief that sits next to the classics tab."""

from __future__ import annotations

import html
from datetime import date, timedelta
from pathlib import Path

from ai_digest import DAILY_COUNT, load_snapshot

NUMERALS = ("1", "2", "3", "4", "5", "6", "7", "8", "9", "10")


def _shown_snapshot(today: date, root: Path | None = None) -> dict:
    snapshot = load_snapshot(root)
    day = snapshot.get("day") or ""
    items = snapshot.get("items") or []
    if not items or not day:
        return {"day": "", "collectedAt": "", "items": []}
    try:
        built = date.fromisoformat(day)
    except ValueError:
        return {"day": "", "collectedAt": "", "items": []}
    if built not in {today, today - timedelta(days=1)}:
        return {"day": "", "collectedAt": "", "items": []}
    return snapshot


def ai_board_markup(today: date, root: Path | None = None) -> str:
    snapshot = _shown_snapshot(today, root)
    items = list(snapshot.get("items") or [])[:DAILY_COUNT]
    day = snapshot.get("day") or today.isoformat()
    if not items:
        return (
            '<section class="ai-brief" data-ai-root>'
            '<div class="ai-head">'
            '<p class="ai-kicker">人工智能</p>'
            "<h2>今日十条</h2>"
            "<p>产业变化、工具用法、思想判断。只列已经核对过来源的条目。</p>"
            "</div>"
            '<p class="ai-empty" data-channel="ai" data-empty="true">'
            "今天还没有取到可核对的 AI 条目。有真实来源之后会列在这里，不会用编造的新闻补齐。</p>"
            "</section>"
        )
    cards = []
    for number, item in enumerate(items, start=1):
        title = html.escape(item.get("title") or "")
        summary = html.escape(item.get("summary") or "")
        source = html.escape(item.get("source") or "来源")
        link = html.escape(item.get("link") or "", quote=True)
        angle = html.escape(item.get("angleLabel") or "产业变化")
        lang = html.escape(item.get("langLabel") or "")
        meta = f"{angle} · {source}" + (f" · {lang}" if lang else "")
        summary_html = f'<span class="ai-summary">{summary}</span>' if summary else ""
        cards.append(
            "<li>"
            f'<a href="{link}" target="_blank" rel="noopener noreferrer">'
            f'<span class="ai-no">{NUMERALS[number - 1]}</span>'
            f'<span class="ai-meta">{meta}</span>'
            f"<strong>{title}</strong>"
            f"{summary_html}"
            '<span class="ai-open">打开来源</span>'
            "</a></li>"
        )
    note = f"{html.escape(day)} · 上海 · 当天最多 {DAILY_COUNT} 条"
    if len(items) < DAILY_COUNT:
        note += f" · 今天取到 {len(items)} 条真实来源"
    if day != today.isoformat():
        note += " · 这是昨天留下的条目"
    return (
        f'<section class="ai-brief" data-ai-root data-built="{html.escape(day)}">'
        '<div class="ai-head">'
        '<p class="ai-kicker">人工智能</p>'
        "<h2>今日十条</h2>"
        "<p>用来快速跟上模型与产业变化、常用工具怎么用，以及这场变革里值得留下的判断。每条都链到原文。</p>"
        f'<p class="meta" data-ai-date>{note}</p>'
        "</div>"
        f'<ol class="ai-cards">{"".join(cards)}</ol>'
        "</section>"
    )
