#!/usr/bin/env python3
"""Ink-wash illustrations for one classical piece. Original drawings, not scans."""

from __future__ import annotations

import hashlib

MOTIFS = (
    "pavilion",
    "wine",
    "cliff",
    "tower",
    "moonriver",
    "moon",
    "palace",
    "road",
    "river",
    "gorge",
    "boat",
    "snow",
    "battle",
    "stream",
    "autumn",
    "rain",
    "battlefield",
    "feast",
    "lantern",
    "peaks",
    "autumnwind",
    "sea",
    "camp",
    "cottage",
    "platform",
    "bridge",
    "goddess",
    "orchard",
    "jinling",
    "orchid",
    "pipa",
    "drizzle",
    "hall",
    "reed",
    "stars",
    "frontier",
    "terrace",
)


def seed_of(piece_id: str) -> int:
    return int(hashlib.sha256(piece_id.encode("utf-8")).hexdigest()[:8], 16)


def _lcg(seed: int):
    value = seed & 0xFFFFFFFF
    while True:
        value = (1664525 * value + 1013904223) & 0xFFFFFFFF
        yield value


def _unit(rng) -> float:
    return next(rng) / 0xFFFFFFFF


def ink_svg(piece_id: str, motif: str, seal: str, label: str) -> str:
    """One rice-paper scene. ``label`` is the accessible name."""
    if motif not in MOTIFS:
        raise ValueError(f"unknown motif {motif}")
    rng = _lcg(seed_of(piece_id))
    palette = _palette(motif)
    sid = f"c{seed_of(piece_id):08x}"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 460" role="img" aria-label="{_xml(label)}">',
        "<defs>",
        f'<linearGradient id="{sid}-sky" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{palette["sky0"]}"/>'
        f'<stop offset="1" stop-color="{palette["sky1"]}"/></linearGradient>',
        f'<linearGradient id="{sid}-paper" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="#f7f0e2"/><stop offset="1" stop-color="#e7d8c0"/></linearGradient>',
        f'<filter id="{sid}-wash"><feGaussianBlur stdDeviation="8"/></filter>',
        "</defs>",
        f'<rect width="800" height="460" fill="url(#{sid}-paper)"/>',
        f'<rect width="800" height="300" fill="url(#{sid}-sky)" opacity="0.88"/>',
    ]
    parts.append(_wash(sid, palette, rng))
    parts.append(_mountains(motif, palette, rng))
    parts.append(_water(motif, palette))
    parts.append(_extras(motif, palette, rng))
    parts.append(_grain(rng))
    parts.append(_seal(seal, palette))
    parts.append("</svg>")
    return "".join(parts)


def _xml(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _palette(motif: str) -> dict[str, str]:
    table = {
        "pavilion": ("#f3c99a", "#f7e7cf", "#8f3b2a"),
        "wine": ("#1c3148", "#c9b69a", "#e8d7b0"),
        "cliff": ("#243246", "#d7c3a4", "#9c3b2e"),
        "tower": ("#d7e4ea", "#f4efe4", "#1f4a45"),
        "moonriver": ("#dfe7ef", "#f6f1e6", "#245468"),
        "moon": ("#15283d", "#d9cbb4", "#f0e2c4"),
        "palace": ("#e7b07a", "#f6e6cf", "#8d2f2a"),
        "road": ("#c9d0c2", "#efe6d4", "#3d4a38"),
        "river": ("#d5dee6", "#f4efe4", "#1e4660"),
        "gorge": ("#c5d0c8", "#efe6d2", "#1d3330"),
        "boat": ("#24344a", "#e4d5bc", "#d8c49a"),
        "snow": ("#e7eef2", "#f7f4ee", "#5d7380"),
        "battle": ("#cbb8a0", "#efe3d0", "#7d2c24"),
        "stream": ("#d5e2d4", "#f6f1e4", "#2d5a48"),
        "autumn": ("#e7c49a", "#f6ecdc", "#8a3e22"),
        "rain": ("#c5ced4", "#ece4d6", "#3e5360"),
        "battlefield": ("#d2c4ae", "#f3eadc", "#6e3428"),
        "feast": ("#24344c", "#e6d7bf", "#c9a36a"),
        "lantern": ("#3a241c", "#f0d7b0", "#c45a28"),
        "peaks": ("#d5e0dc", "#f4efe4", "#234840"),
        "autumnwind": ("#d9c8ae", "#f6efe2", "#6d4a32"),
        "sea": ("#9eb8c8", "#eef3f4", "#1a3e52"),
        "camp": ("#2a241c", "#e6d5b8", "#a33b24"),
        "cottage": ("#d7e0c8", "#f6f1e2", "#3d5334"),
        "platform": ("#c9d4de", "#f3eee4", "#243040"),
        "bridge": ("#c5d0d4", "#efe8da", "#2c4450"),
        "goddess": ("#e7d4e0", "#f7f1e8", "#7a3e55"),
        "orchard": ("#f0c9c0", "#f8f0e4", "#8a3d48"),
        "jinling": ("#d5c8b0", "#f4eee2", "#3d4038"),
        "orchid": ("#d5e4d4", "#f5f2e6", "#2f5a40"),
        "pipa": ("#1d3044", "#e5d6be", "#d7c39a"),
        "drizzle": ("#c9d0d2", "#f1ebe0", "#5c5348"),
        "hall": ("#d9d0c0", "#f6f1e6", "#3a342c"),
        "reed": ("#d5e0dc", "#f6f3ea", "#6d7a58"),
        "stars": ("#1a2740", "#e4d5c0", "#e8d7a8"),
        "frontier": ("#d2c2a4", "#f4ecdc", "#7a3a28"),
        "terrace": ("#d5ddd8", "#f5f0e4", "#2e463c"),
    }
    sky0, sky1, accent = table[motif]
    return {"sky0": sky0, "sky1": sky1, "accent": accent, "ink": "#1c2428"}


def _wash(sid: str, palette: dict[str, str], rng) -> str:
    blobs = []
    for _ in range(4):
        cx = 80 + _unit(rng) * 640
        cy = 40 + _unit(rng) * 180
        rx = 90 + _unit(rng) * 140
        blobs.append(
            f'<ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="{rx:.0f}" ry="36" '
            f'fill="{palette["sky0"]}" opacity="0.28" filter="url(#{sid}-wash)"/>'
        )
    return "".join(blobs)


def _mountains(motif: str, palette: dict[str, str], rng) -> str:
    if motif in {"palace", "sea", "battlefield", "hall"}:
        return ""
    ink = palette["ink"]
    shift = int(_unit(rng) * 24) - 12
    far = (
        f"M0 {250+shift} C 70 {180+shift} 120 {210+shift} 190 {190+shift} "
        f"C 280 {160+shift} 320 {200+shift} 410 {176+shift} "
        f"C 520 {150+shift} 560 {196+shift} 660 {170+shift} "
        f"C 730 {154+shift} 770 {190+shift} 800 {180+shift} L800 460 L0 460 Z"
    )
    mid = (
        f"M0 {300+shift//2} C 90 {240} 150 {270} 230 {246} "
        f"C 320 {214} 360 {268} 460 {236} C 560 {200} 620 {258} 720 {228} "
        f"C 760 {214} 790 {240} 800 {232} L800 460 L0 460 Z"
    )
    if motif == "gorge":
        return (
            f'<path d="M0 80 L210 80 L250 430 L0 460 Z" fill="{ink}" opacity="0.78"/>'
            f'<path d="M800 60 L560 70 L520 440 L800 460 Z" fill="{ink}" opacity="0.88"/>'
            f'<path d="M250 180 C 300 240 340 220 390 300" fill="none" stroke="#dfe8ea" stroke-width="6" opacity="0.8"/>'
        )
    if motif == "snow":
        return (
            f'<path d="{far}" fill="#f7f8f6" opacity="0.95"/>'
            f'<path d="{mid}" fill="#d5dee4" opacity="0.9"/>'
            f'<path d="M180 250 L260 150 L340 250 Z" fill="#f4f7f8"/>'
            f'<path d="M480 246 L560 132 L650 246 Z" fill="#e7eef2"/>'
        )
    if motif == "road":
        return (
            f'<path d="{far}" fill="{ink}" opacity="0.28"/>'
            f'<path d="M40 420 C 180 300 220 250 300 180 C 360 130 420 150 470 90" '
            f'fill="none" stroke="#6d5844" stroke-width="7"/>'
            f'<path d="M300 180 L250 168 M360 140 L330 150 M430 110 L400 128" stroke="#6d5844" stroke-width="4"/>'
            f'<path d="{mid}" fill="{ink}" opacity="0.45"/>'
        )
    opacity_far = "0.28" if motif not in {"cliff", "battle"} else "0.45"
    return (
        f'<path d="{far}" fill="{ink}" opacity="{opacity_far}"/>'
        f'<path d="{mid}" fill="{ink}" opacity="0.62"/>'
    )


def _water(motif: str, palette: dict[str, str]) -> str:
    if motif in {"palace", "hall", "camp", "orchard", "cottage"}:
        return ""
    color = "#f4f7f8" if motif == "snow" else "#7f97a3"
    if motif == "sea":
        return (
            '<path d="M0 250 C 80 220 140 280 220 250 C 320 210 380 290 480 246 '
            'C 580 200 660 280 760 240 C 780 230 800 236 800 236 L800 460 L0 460 Z" '
            f'fill="{palette["ink"]}" opacity="0.55"/>'
            '<path d="M0 300 C 100 270 180 330 280 300 C 400 260 480 340 600 300 '
            'C 700 270 760 320 800 300 L800 460 L0 460 Z" fill="#16384a" opacity="0.85"/>'
            '<path d="M40 330 C 90 310 120 340 170 324" fill="none" stroke="#d5e6ee" stroke-width="2" opacity="0.7"/>'
            '<path d="M260 360 C 320 340 360 372 430 350" fill="none" stroke="#d5e6ee" stroke-width="2" opacity="0.6"/>'
        )
    lines = []
    for index, y in enumerate((340, 362, 386, 410)):
        lines.append(
            f'<path d="M0 {y} C 80 {y-10} 140 {y+8} 220 {y} C 320 {y-12} 400 {y+10} 500 {y} '
            f'C 620 {y-8} 700 {y+8} 800 {y}" fill="none" stroke="{color}" stroke-width="{2 if index else 3}" opacity="0.55"/>'
        )
    return "".join(lines)


def _extras(motif: str, palette: dict[str, str], rng) -> str:
    accent = palette["accent"]
    ink = palette["ink"]
    chunks = []
    moon_x = 90 + int(_unit(rng) * 560)
    if motif in {
        "wine",
        "moon",
        "moonriver",
        "boat",
        "pipa",
        "stars",
        "bridge",
        "rain",
        "drizzle",
        "feast",
        "lantern",
        "camp",
    }:
        chunks.append(
            f'<circle cx="{moon_x}" cy="92" r="34" fill="#f7f1df" opacity="0.95"/>'
            f'<circle cx="{moon_x}" cy="92" r="52" fill="#f7f1df" opacity="0.18"/>'
        )
    if motif == "pavilion":
        chunks.append(_pavilion(520, 214, accent))
        chunks.append(_bird(250, 150, ink))
        chunks.append(f'<rect x="0" y="168" width="800" height="18" fill="{accent}" opacity="0.18"/>')
    elif motif == "tower":
        chunks.append(_pavilion(600, 196, accent))
        chunks.append('<path d="M80 300 C 200 260 360 280 520 250" fill="none" stroke="#9eb0b6" stroke-width="8" opacity="0.45"/>')
    elif motif == "wine":
        chunks.append(_cup(620, 300, accent))
        chunks.append(_bird(180, 160, "#e8dcc4"))
    elif motif == "cliff":
        chunks.append(
            f'<path d="M470 40 L560 40 L620 420 L430 420 Z" fill="{ink}"/>'
            f'<path d="M120 330 C 200 300 260 340 340 318" fill="none" stroke="#d5dde2" stroke-width="8"/>'
            '<path d="M150 348 L210 332 L230 356 Z" fill="#24323c"/>'
        )
    elif motif == "moonriver":
        chunks.append(_blossoms(rng, "#f7f4ee"))
        chunks.append(_bird(moon_x - 80, 150, ink))
    elif motif == "palace":
        chunks.append(_roofs(accent, ink))
    elif motif == "river":
        chunks.append(_bird(300, 140, ink))
        chunks.append('<path d="M0 250 C 200 230 400 270 800 240" fill="none" stroke="#8aa0ab" stroke-width="10" opacity="0.35"/>')
    elif motif == "boat":
        chunks.append(_boat(340, 318, "#e8dcc4"))
    elif motif == "snow":
        chunks.append(_snow(rng))
        chunks.append('<path d="M620 250 L660 210 L668 268 Z" fill="#9c3b2e"/>')
        chunks.append('<path d="M646 210 L646 280" stroke="#5c4736" stroke-width="3"/>')
    elif motif == "battle":
        chunks.append(_banners(accent))
    elif motif == "stream":
        chunks.append(
            '<path d="M80 120 C 160 200 140 280 220 360 C 260 400 300 390 340 430" '
            f'fill="none" stroke="{accent}" stroke-width="8" opacity="0.55"/>'
        )
        chunks.append(_bamboo(620, ink))
    elif motif == "autumn":
        chunks.append(_leaves(rng, accent))
        chunks.append(_pavilion(560, 200, ink))
    elif motif == "rain":
        chunks.append(_rain(rng))
        chunks.append(_willow(120, ink))
        chunks.append(_boat(480, 330, "#d7c7a4"))
    elif motif == "battlefield":
        chunks.append(_banners(accent))
        chunks.append('<path d="M0 300 L800 286" stroke="#b7a48c" stroke-width="16" opacity="0.5"/>')
    elif motif == "feast":
        chunks.append(_cup(180, 300, accent))
        chunks.append(_cup(250, 312, accent))
    elif motif == "lantern":
        chunks.append(_lanterns(accent, rng))
    elif motif == "peaks":
        chunks.append(_bird(200, 120, ink))
        chunks.append(_bird(240, 150, ink))
    elif motif == "autumnwind":
        chunks.append(_leaves(rng, accent))
        chunks.append(_rain(rng))
    elif motif == "sea":
        chunks.append(f'<circle cx="620" cy="84" r="26" fill="#f4efe4" opacity="0.8"/>')
    elif motif == "camp":
        chunks.append(_banners(accent))
        chunks.append(f'<circle cx="150" cy="300" r="10" fill="{accent}"/>')
        chunks.append('<path d="M150 300 L150 250" stroke="#c9a36a" stroke-width="2"/>')
    elif motif == "cottage":
        chunks.append(_cottage(480, 250, ink, accent))
    elif motif == "platform":
        chunks.append(
            f'<path d="M520 300 L560 180 L600 300 Z" fill="none" stroke="{ink}" stroke-width="3"/>'
            f'<path d="M500 300 L620 300" stroke="{ink}" stroke-width="4"/>'
        )
    elif motif == "bridge":
        chunks.append(
            f'<path d="M180 310 C 300 250 500 250 640 310" fill="none" stroke="{ink}" stroke-width="6"/>'
            f'<path d="M300 286 L300 250 M500 286 L500 250" stroke="{ink}" stroke-width="3"/>'
        )
    elif motif == "goddess":
        chunks.append(
            f'<path d="M300 120 C 360 180 340 240 420 220 C 500 200 520 280 600 260" '
            f'fill="none" stroke="{accent}" stroke-width="3" opacity="0.8"/>'
            f'<path d="M280 160 C 360 200 340 280 460 250 C 540 230 560 320 660 300" '
            f'fill="none" stroke="{accent}" stroke-width="2" opacity="0.55"/>'
        )
        chunks.append(_blossoms(rng, "#f4d5df"))
    elif motif == "orchard":
        chunks.append(_blossoms(rng, "#e7a0a8"))
        chunks.append(_cup(560, 310, accent))
    elif motif == "jinling":
        chunks.append(_boat(420, 300, "#efe6d4"))
        chunks.append('<path d="M0 240 C 200 220 600 250 800 210" fill="none" stroke="#f7f4ee" stroke-width="14" opacity="0.55"/>')
    elif motif == "orchid":
        chunks.append(_bamboo(140, ink))
        chunks.append(
            f'<path d="M200 360 C 280 300 360 340 460 280" fill="none" stroke="{accent}" stroke-width="4"/>'
        )
    elif motif == "pipa":
        chunks.append(_boat(360, 324, "#e6d3b0"))
        chunks.append(f'<circle cx="{moon_x}" cy="250" r="18" fill="#f7f1df" opacity="0.35"/>')
    elif motif == "drizzle":
        chunks.append(_rain(rng))
        chunks.append(_leaves(rng, "#c4a15a"))
    elif motif == "hall":
        chunks.append(_roofs(accent, ink))
    elif motif == "reed":
        chunks.append(_reeds(ink))
    elif motif == "stars":
        chunks.append(_stars(rng))
        chunks.append(
            f'<path d="M120 250 C 250 180 520 180 700 250" fill="none" stroke="{accent}" stroke-width="2" opacity="0.7"/>'
        )
    elif motif == "frontier":
        chunks.append(_banners(accent))
        chunks.append(f'<path d="M0 260 L180 260 L180 210 L0 210 Z" fill="{ink}" opacity="0.75"/>')
    elif motif == "terrace":
        chunks.append(_pavilion(250, 210, accent))
        chunks.append('<path d="M400 340 C 520 300 620 320 760 280" fill="none" stroke="#8aa097" stroke-width="6" opacity="0.6"/>')
        chunks.append('<path d="M460 360 C 600 330 700 350 800 320" fill="none" stroke="#6d8680" stroke-width="4" opacity="0.5"/>')
    return "".join(chunks)


def _pavilion(x: int, y: int, accent: str) -> str:
    return (
        f'<path d="M{x-46} {y+18} L{x} {y-8} L{x+46} {y+18} Z" fill="{accent}"/>'
        f'<path d="M{x-34} {y+34} L{x} {y+14} L{x+34} {y+34} Z" fill="{accent}" opacity="0.85"/>'
        f'<path d="M{x-8} {y+34} L{x-8} {y+78} M{x+8} {y+34} L{x+8} {y+78}" stroke="#3a2a22" stroke-width="3"/>'
        f'<path d="M{x-28} {y+78} L{x+28} {y+78}" stroke="#3a2a22" stroke-width="4"/>'
    )


def _bird(x: int, y: int, ink: str) -> str:
    return (
        f'<path d="M{x} {y} C {x-18} {y-12} {x-28} {y+4} {x-8} {y+2} '
        f'C {x+12} {y-14} {x+26} {y+2} {x} {y}" fill="none" stroke="{ink}" stroke-width="2"/>'
    )


def _cup(x: int, y: int, accent: str) -> str:
    return (
        f'<path d="M{x} {y} L{x+8} {y+28} L{x+28} {y+28} L{x+36} {y}" fill="none" stroke="{accent}" stroke-width="3"/>'
        f'<path d="M{x+36} {y+10} C {x+52} {y+10} {x+52} {y+24} {x+36} {y+22}" fill="none" stroke="{accent}" stroke-width="2"/>'
    )


def _roofs(accent: str, ink: str) -> str:
    rows = []
    for index, y in enumerate((150, 210, 270)):
        width = 520 - index * 70
        x = 140 + index * 30
        rows.append(
            f'<path d="M{x} {y+24} L{x+width/2:.0f} {y} L{x+width} {y+24} Z" fill="{accent if index == 0 else ink}" opacity="{0.9 if index else 0.75}"/>'
        )
    return "".join(rows)


def _blossoms(rng, color: str) -> str:
    dots = []
    for _ in range(18):
        x = 40 + _unit(rng) * 720
        y = 70 + _unit(rng) * 180
        dots.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="3.2" fill="{color}" opacity="0.85"/>')
    return "".join(dots)


def _snow(rng) -> str:
    dots = []
    for _ in range(40):
        x = _unit(rng) * 800
        y = _unit(rng) * 420
        dots.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="1.6" fill="#ffffff" opacity="0.85"/>')
    return "".join(dots)


def _banners(accent: str) -> str:
    return (
        f'<path d="M160 300 L160 150" stroke="#3a2a22" stroke-width="3"/>'
        f'<path d="M160 156 L230 176 L160 198 Z" fill="{accent}"/>'
        f'<path d="M420 310 L420 140" stroke="#3a2a22" stroke-width="3"/>'
        f'<path d="M420 146 L500 170 L420 196 Z" fill="{accent}" opacity="0.8"/>'
    )


def _bamboo(x: int, ink: str) -> str:
    return (
        f'<path d="M{x} 420 L{x} 150" stroke="{ink}" stroke-width="4"/>'
        f'<path d="M{x} 220 C {x+40} 200 {x+50} 240 {x+10} 250" fill="none" stroke="{ink}" stroke-width="2"/>'
        f'<path d="M{x} 280 C {x-36} 260 {x-46} 300 {x-8} 306" fill="none" stroke="{ink}" stroke-width="2"/>'
    )


def _leaves(rng, color: str) -> str:
    bits = []
    for _ in range(12):
        x = 60 + _unit(rng) * 680
        y = 60 + _unit(rng) * 220
        bits.append(
            f'<ellipse cx="{x:.0f}" cy="{y:.0f}" rx="7" ry="3" fill="{color}" opacity="0.75" '
            f'transform="rotate({int(_unit(rng)*80)} {x:.0f} {y:.0f})"/>'
        )
    return "".join(bits)


def _rain(rng) -> str:
    lines = []
    for _ in range(28):
        x = _unit(rng) * 800
        y = _unit(rng) * 280
        lines.append(
            f'<path d="M{x:.0f} {y:.0f} L{x-10:.0f} {y+22:.0f}" stroke="#6d7c86" stroke-width="1.3" opacity="0.55"/>'
        )
    return "".join(lines)


def _willow(x: int, ink: str) -> str:
    return (
        f'<path d="M{x} 420 L{x+10} 120" stroke="{ink}" stroke-width="4"/>'
        f'<path d="M{x+10} 160 C {x+70} 190 {x+40} 250 {x+20} 300" fill="none" stroke="{ink}" stroke-width="2"/>'
        f'<path d="M{x+10} 180 C {x-40} 210 {x-10} 270 {x+6} 320" fill="none" stroke="{ink}" stroke-width="2"/>'
        f'<path d="M{x+12} 150 C {x+80} 170 {x+90} 230 {x+30} 280" fill="none" stroke="{ink}" stroke-width="2"/>'
    )


def _boat(x: int, y: int, color: str) -> str:
    return (
        f'<path d="M{x} {y} C {x+40} {y+28} {x+120} {y+28} {x+160} {y}" fill="none" stroke="#3a2a22" stroke-width="3"/>'
        f'<path d="M{x+78} {y} L{x+78} {y-48}" stroke="#3a2a22" stroke-width="2"/>'
        f'<path d="M{x+78} {y-44} L{x+120} {y-10} L{x+78} {y-8} Z" fill="{color}"/>'
    )


def _lanterns(accent: str, rng) -> str:
    dots = []
    for _ in range(16):
        x = 80 + _unit(rng) * 640
        y = 70 + _unit(rng) * 160
        dots.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="5" fill="{accent}" opacity="0.85"/>')
        dots.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="10" fill="{accent}" opacity="0.18"/>')
    return "".join(dots)


def _cottage(x: int, y: int, ink: str, accent: str) -> str:
    return (
        f'<path d="M{x-50} {y+20} L{x} {y-20} L{x+70} {y+20} Z" fill="{ink}"/>'
        f'<rect x="{x-30}" y="{y+20}" width="70" height="48" fill="#f3ead8" stroke="{ink}"/>'
        f'<rect x="{x-4}" y="{y+40}" width="16" height="28" fill="{accent}"/>'
        f'<circle cx="{x+40}" cy="{y+70}" r="8" fill="{accent}" opacity="0.8"/>'
    )


def _reeds(ink: str) -> str:
    strokes = []
    for x in range(80, 760, 28):
        lean = 10 if x % 56 == 0 else -6
        strokes.append(
            f'<path d="M{x} 430 C {x+lean} 360 {x-lean} 320 {x+lean} 280" fill="none" stroke="{ink}" stroke-width="1.6" opacity="0.7"/>'
        )
    return "".join(strokes)


def _stars(rng) -> str:
    dots = []
    for _ in range(22):
        x = _unit(rng) * 800
        y = 20 + _unit(rng) * 160
        dots.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="1.5" fill="#f7f1df"/>')
    return "".join(dots)


def _grain(rng) -> str:
    bits = []
    for _ in range(18):
        x = _unit(rng) * 800
        y = _unit(rng) * 460
        bits.append(
            f'<ellipse cx="{x:.0f}" cy="{y:.0f}" rx="{8+_unit(rng)*20:.0f}" ry="1.2" '
            f'fill="#1c2428" opacity="0.045" transform="rotate({int(_unit(rng)*40)} {x:.0f} {y:.0f})"/>'
        )
    return "".join(bits)


def _seal(seal: str, palette: dict[str, str]) -> str:
    character = seal[:1] or "文"
    return (
        f'<rect x="706" y="28" width="52" height="52" fill="none" stroke="{palette["accent"]}" stroke-width="3"/>'
        f'<text x="732" y="64" text-anchor="middle" font-size="28" fill="{palette["accent"]}" '
        f'font-family="Songti SC, STSong, Noto Serif SC, serif">{_xml(character)}</text>'
    )
