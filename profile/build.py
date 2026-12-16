#!/usr/bin/env python3
"""Build wide terminal-style profile cards (dark + light SVG).

Style matches the reference profile Boss chose: full-width cards with
thin borders, red square portrait cutout + giant pixel name header,
git-log about card, logo-tile stack card, mono section headers.
Animation plays ONCE on load, then still (no loop, no fade-out).
Numbers from GitHub API when GITHUB_TOKEN set, else placeholders.
Only dependency: Pillow.
"""
import colorsys
import json
import os
import urllib.request
from collections import deque
from datetime import date, timedelta
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
W = 900
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
RED = "#f43f5e"
LOOP = 6.0
STAGGER = 2.2
FADE_IN = 0.25
BUCKETS = 24
SHADES = ["#7f1d2d", "#be123c", "#f43f5e", "#fb7185", "#fda4af"]

THEMES = {
    "dark": {
        "bg": "#11161d", "border": "#21262d", "tile": "#161b22",
        "text": "#f0f6fc", "muted": "#8b949e", "empty": "#1c2128",
        "levels": ["#7f1d2d", "#be123c", "#f43f5e", "#fb7185", "#fda4af"],
    },
    "light": {
        "bg": "#ffffff", "border": "#d0d7de", "tile": "#f6f8fa",
        "text": "#1f2328", "muted": "#57606a", "empty": "#ebedf0",
        "levels": ["#be123c", "#f43f5e", "#fb7185", "#fda4af", "#ffe4e6"],
    },
}

GLYPHS = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    " ": ["....."] * 7,
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    "&": [".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#"],
    "'": ["..#..", "..#..", ".#...", ".....", ".....", ".....", "....."],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    "/": ["....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
}


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def style_block():
    css = [f"text{{font-family:{FONT}}}.mono{{font-family:{MONO}}}"]
    for b in range(BUCKETS):
        delay = (b / (BUCKETS - 1)) * STAGGER
        start = delay / LOOP * 100
        done = (delay + FADE_IN) / LOOP * 100
        css.append(
            f"@keyframes b{b}{{0%,{start:.1f}%{{opacity:0}}"
            f"{done:.1f}%,100%{{opacity:1}}}}"
            f".b{b}{{opacity:0;animation:b{b} {LOOP}s ease-out 1 forwards}}")
    css.append("@keyframes fade{0%,38%{opacity:0}48%,100%{opacity:1}}"
               f".fade{{opacity:0;animation:fade {LOOP}s ease-out 1 forwards}}"
               ".pulse{opacity:1}")
    return "<style>" + "".join(css) + "</style>"


def bucket(progress):
    return round(max(0.0, min(1.0, progress)) * (BUCKETS - 1))


def square(x, y, size, radius, fill, progress):
    return (f'<rect class="b{bucket(progress)}" x="{x:.1f}" y="{y:.1f}" '
            f'width="{size}" height="{size}" rx="{radius}" fill="{fill}"/>')


def svg_doc(height, theme, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" '
            f'height="{height}" viewBox="0 0 {W} {height}" role="img">'
            f"{style_block()}"
            f'<rect x="0.5" y="0.5" width="{W - 1}" height="{height - 1}" '
            f'rx="10" fill="{theme["bg"]}" stroke="{theme["border"]}"/>'
            f'{"".join(body)}</svg>\n')


def text(x, y, s, theme, size=15, fill=None, weight=400, anchor="start",
         mono=False, spacing=0):
    cls = "fade mono" if mono else "fade"
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'<text class="{cls}" x="{x}" y="{y}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}"{ls} '
            f'fill="{fill or theme["text"]}">{esc(s)}</text>')


def header(title, cmd, theme):
    """Reference-style section header: red dot, name, mono command."""
    return [
        f'<circle class="fade" cx="38" cy="36" r="5" fill="{RED}"/>',
        text(54, 41, title, theme, 15, weight=700, mono=True),
        text(54 + len(title) * 9.5 + 14, 41, cmd, theme, 13,
             theme["muted"], mono=True),
    ]


def sample_tag(theme):
    return text(W - 32, 41, "Sample data", theme, 12, RED,
                anchor="end", mono=True)


# ------------------------------------------------------------------ header
def portrait_grid(photo_path, cols=36):
    """Upper-body crop (head, suit, crossed arms), background removed.

    Returns (grid, cols, rows); None = transparent background cell.
    """
    img = Image.open(photo_path).convert("RGB")
    w, h = img.size
    # Keep the figure as given: full width of the man incl. crossed
    # arms; trim only empty margins (plant left, window right, floor).
    img = img.crop((int(w * 0.03), int(h * 0.035),
                    int(w * 0.99), int(h * 0.84)))
    cw, ch = img.size
    rows = max(1, round(cols * ch / cw))
    img = img.resize((cols, rows), Image.LANCZOS)
    px = [img.getpixel((x, y)) for y in range(rows) for x in range(cols)]

    def lum(rgb):
        r, g, b = (c / 255 for c in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    corners = [px[0], px[cols - 1], px[cols // 4], px[3 * cols // 4]]
    bg = tuple(sum(c[i] for c in corners) / 4 for i in range(3))

    def is_bg(rgb):
        dist = sum((a - b) ** 2 for a, b in zip(rgb, bg)) ** 0.5
        _, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
        if v < 0.38:      # hair / suit are never background
            return False
        return dist < 78 or (s < 0.32 and dist < 140)

    removed = [False] * (cols * rows)
    queue = deque()
    edges = (list(range(cols)) + list(range((rows - 1) * cols, rows * cols))
             + [y * cols for y in range(rows)]
             + [y * cols + cols - 1 for y in range(rows)])
    for i in edges:
        if is_bg(px[i]) and not removed[i]:
            removed[i] = True
            queue.append(i)
    while queue:
        i = queue.popleft()
        x, y = i % cols, i // cols
        for j in (i - 1 if x else -1, i + 1 if x < cols - 1 else -1,
                  i - cols if y else -1,
                  i + cols if y < rows - 1 else -1):
            if j >= 0 and not removed[j] and is_bg(px[j]):
                removed[j] = True
                queue.append(j)
    if sum(removed) > 0.62 * len(removed):
        removed = [False] * len(removed)
    # Keep only the largest connected figure; drop stray background
    # fragments (wall strips, window frame) disconnected from him.
    seen = [False] * len(removed)
    best = []
    for start in range(len(removed)):
        if removed[start] or seen[start]:
            continue
        comp, queue = [], deque([start])
        seen[start] = True
        while queue:
            i = queue.popleft()
            comp.append(i)
            x, y = i % cols, i // cols
            for j in (i - 1 if x else -1, i + 1 if x < cols - 1 else -1,
                      i - cols if y else -1,
                      i + cols if y < rows - 1 else -1):
                if j >= 0 and not removed[j] and not seen[j]:
                    seen[j] = True
                    queue.append(j)
        if len(comp) > len(best):
            best = comp
    keep = set(best)
    removed = [i not in keep for i in range(len(removed))]
    # Colour/zone cleanup: plant (green), window glass (teal) and the
    # dark window frame beside his head are never part of the figure.
    for i, (r, g, b) in enumerate(px):
        x, y = i % cols, i // cols
        if (g > r + 12 and g > b + 8) or (b > r + 10 and max(r, g, b) > 90):
            removed[i] = True
        if y < rows * 0.52 and (x > cols * 0.66 or x < cols * 0.20):
            removed[i] = True
    seen = [False] * len(removed)
    for start in range(len(removed)):
        if removed[start] or seen[start]:
            continue
        comp, queue = [], deque([start])
        seen[start] = True
        while queue:
            i = queue.popleft()
            comp.append(i)
            x, y = i % cols, i // cols
            for j in (i - 1 if x else -1, i + 1 if x < cols - 1 else -1,
                      i - cols if y else -1,
                      i + cols if y < rows - 1 else -1):
                if j >= 0 and not removed[j] and not seen[j]:
                    seen[j] = True
                    queue.append(j)
        if len(comp) < 0.03 * cols * rows:
            for i in comp:
                removed[i] = True
    # Fill interior holes (neck shadow, shirt gaps) inside the figure.
    outside = [False] * len(removed)
    queue = deque()
    for i in edges:
        if removed[i] and not outside[i]:
            outside[i] = True
            queue.append(i)
    while queue:
        i = queue.popleft()
        x, y = i % cols, i // cols
        for j in (i - 1 if x else -1, i + 1 if x < cols - 1 else -1,
                  i - cols if y else -1,
                  i + cols if y < rows - 1 else -1):
            if j >= 0 and removed[j] and not outside[j]:
                outside[j] = True
                queue.append(j)
    removed = [r and o for r, o in zip(removed, outside)]

    lums = [lum(c) for c in px]
    kept = [l for l, r in zip(lums, removed) if not r] or lums
    lo, hi = min(kept), max(kept)
    grid = []
    for l, r in zip(lums, removed):
        if r:
            grid.append(None)
        else:
            t = 0.5 if hi == lo else 0.22 + 0.78 * ((l - lo) / (hi - lo)) ** 0.85
            grid.append(min(4, int(t * 5)))
    return grid, cols, rows


def pixel_word(word, x0, y0, unit, fill=RED):
    """Giant dot-matrix word; unit = pitch, square = unit-2."""
    body = []
    size = unit - 2
    for ci, ch in enumerate(word.upper()):
        glyph = GLYPHS.get(ch, GLYPHS[" "])
        for ry, row in enumerate(glyph):
            for rx, cell in enumerate(row):
                if cell == "#":
                    progress = (ci + rx / 5) / max(1, len(word))
                    body.append(square(x0 + (ci * 6 + rx) * unit,
                                       y0 + ry * unit,
                                       size, 2, fill, progress))
    return body


def card_header(cfg, theme_name):
    theme = THEMES[theme_name]
    body = []
    # Portrait left, big and bright, filling the card height.
    cols = 56
    grid, cols, rows = portrait_grid(HERE / cfg["photo"], cols)
    pitch = 5.5
    size = pitch - 1.2
    grid_w, grid_h = cols * pitch, rows * pitch
    x0, y0 = 28, 24
    for i, level in enumerate(grid):
        if level is None:
            continue
        x, y = i % cols, i // cols
        body.append(square(x0 + x * pitch, y0 + y * pitch,
                           round(size, 2), 1.4, theme["levels"][level],
                           y / max(1, rows - 1)))
    height = int(y0 + grid_h + 24)
    # Right block: mono eyebrow, giant pixel name, role lines,
    # service chips, location — spread to fill the card height.
    name = cfg.get("display_name", "AHAMMAD")
    rx = x0 + grid_w + 36
    avail = W - rx - 40
    units = len(name) * 6 - 1
    unit = avail / units
    name_w = units * unit
    cx = rx + name_w / 2
    body.append(text(cx, 58, "KAZI AHAMMAD ULLAH",
                     theme, 13, theme["muted"], anchor="middle",
                     mono=True, spacing=5))
    ny = 76
    body += pixel_word(name, rx, ny, unit)
    ty = ny + 7 * unit + 44
    body.append(text(cx, ty, "Co-founder & CEO at Tectonic", theme, 23,
                     weight=700, anchor="middle"))
    body.append(text(cx, ty + 32, "Full-stack developer", theme, 17,
                     theme["muted"], anchor="middle"))
    # Service chips row.
    chips = ["Web Apps", "POS", "AI Automation", "IoT"]
    widths = [len(c) * 8.2 + 34 for c in chips]
    chip_y = ty + 56
    chip_x = cx - (sum(widths) + 10 * (len(chips) - 1)) / 2
    for chip, cw_ in zip(chips, widths):
        body.append(
            f'<rect class="fade" x="{chip_x:.0f}" y="{chip_y}" '
            f'width="{cw_:.0f}" height="34" rx="17" '
            f'fill="{theme["tile"]}" stroke="{theme["border"]}"/>')
        body.append(f'<circle class="fade" cx="{chip_x + 16:.0f}" '
                    f'cy="{chip_y + 17}" r="4" fill="{RED}"/>')
        body.append(text(chip_x + 27, chip_y + 22, chip, theme, 14,
                         weight=600))
        chip_x += cw_ + 10
    loc = cfg.get("location", "Chattogram, Bangladesh")
    lw = len(loc) * 8.6
    ly = chip_y + 68
    body.append(f'<circle class="fade" cx="{cx - lw / 2 - 14:.0f}" '
                f'cy="{ly - 5}" r="5" fill="{RED}"/>')
    body.append(text(cx + 6, ly, loc, theme, 15,
                     theme["muted"], anchor="middle"))
    return svg_doc(height, theme, body)


# ------------------------------------------------------------------- about
def card_about(cfg, theme_name):
    theme = THEMES[theme_name]
    lines = cfg["about_log"]
    body = header("about", "git log --graph", theme)
    y = 88
    for i, (hash_, msg, when) in enumerate(lines):
        cx = 44
        if i < len(lines) - 1:
            body.append(f'<rect class="fade" x="{cx - 1}" y="{y + 8}" '
                        f'width="2" height="30" fill="{theme["border"]}"/>')
        body.append(f'<circle class="b{bucket(i / max(1, len(lines) - 1))}" '
                    f'cx="{cx}" cy="{y}" r="6" fill="{RED}"/>')
        body.append(text(66, y + 5, hash_, theme, 14, RED, mono=True))
        mx = 66 + len(hash_) * 8.6 + 14
        if i == 0:
            tag = "(HEAD -> main)"
            body.append(text(mx, y + 5, tag, theme, 14, "#3fb950",
                             mono=True))
            mx += len(tag) * 8.6 + 12
        body.append(text(mx, y + 5, msg, theme, 15))
        body.append(text(W - 32, y + 5, when, theme, 13, theme["muted"],
                         anchor="end"))
        y += 38
    return svg_doc(y + 18, theme, body)


# ------------------------------------------------------------------- stack
def logo(name, cx, cy, theme):
    """Simple recognisable logo marks, centred at cx,cy (~44px box)."""
    g = []
    if name == "JavaScript":
        g.append(f'<rect x="{cx - 21}" y="{cy - 21}" width="42" height="42" rx="5" fill="#f7df1e"/>')
        g.append(f'<text x="{cx + 12}" y="{cy + 16}" font-size="19" font-weight="700" text-anchor="middle" fill="#000">JS</text>')
    elif name == "TypeScript":
        g.append(f'<rect x="{cx - 21}" y="{cy - 21}" width="42" height="42" rx="5" fill="#3178c6"/>')
        g.append(f'<text x="{cx + 10}" y="{cy + 16}" font-size="19" font-weight="700" text-anchor="middle" fill="#fff">TS</text>')
    elif name == "React":
        for ang in (0, 60, 120):
            g.append(f'<ellipse cx="{cx}" cy="{cy}" rx="22" ry="8.5" fill="none" stroke="#61dafb" stroke-width="2.4" transform="rotate({ang} {cx} {cy})"/>')
        g.append(f'<circle cx="{cx}" cy="{cy}" r="4.4" fill="#61dafb"/>')
    elif name == "Next.js":
        g.append(f'<circle cx="{cx}" cy="{cy}" r="21" fill="{theme["text"]}"/>')
        g.append(f'<text x="{cx}" y="{cy + 11}" font-size="30" font-weight="700" text-anchor="middle" fill="{theme["bg"]}">N</text>')
    elif name == "Node.js":
        pts = " ".join(f"{cx + 21 * __import__('math').cos(3.14159 / 3 * i - 1.5708):.1f},{cy + 21 * __import__('math').sin(3.14159 / 3 * i - 1.5708):.1f}" for i in range(6))
        g.append(f'<polygon points="{pts}" fill="#3c873a"/>')
        g.append(f'<text x="{cx}" y="{cy + 6}" font-size="15" font-weight="700" text-anchor="middle" fill="#fff">node</text>')
    elif name == "Python":
        g.append(f'<rect x="{cx - 17}" y="{cy - 21}" width="26" height="26" rx="8" fill="#3776ab"/>')
        g.append(f'<rect x="{cx - 9}" y="{cy - 5}" width="26" height="26" rx="8" fill="#ffd343"/>')
        g.append(f'<circle cx="{cx - 8}" cy="{cy - 13}" r="3" fill="#fff"/>')
        g.append(f'<circle cx="{cx + 8}" cy="{cy + 13}" r="3" fill="#1f2328"/>')
    elif name == "Django":
        g.append(f'<rect x="{cx - 21}" y="{cy - 21}" width="42" height="42" rx="6" fill="#092e20"/>')
        g.append(f'<text x="{cx}" y="{cy + 10}" font-size="24" font-weight="700" text-anchor="middle" fill="#44b78b">Dj</text>')
    elif name == "PostgreSQL":
        g.append(f'<circle cx="{cx}" cy="{cy}" r="21" fill="#336791"/>')
        g.append(f'<text x="{cx}" y="{cy + 8}" font-size="21" font-weight="700" text-anchor="middle" fill="#fff">Pg</text>')
    elif name == "Docker":
        for r in range(3):
            for c in range(4 - (1 if r == 2 else 0)):
                g.append(f'<rect x="{cx - 20 + c * 11}" y="{cy - 14 + r * 11}" width="9" height="9" rx="1.5" fill="#2496ed"/>')
        g.append(f'<path d="M{cx - 23} {cy + 20} q23 8 46 0 l-4 8 q-19 6 -38 0 z" fill="#2496ed"/>')
    elif name == "Tailwind":
        g.append(f'<path d="M{cx - 23} {cy - 4} q7 -15 17 -7 q7 5 12 5 q10 0 17 -7 q-3 14 -15 15 q-8 1 -14 -4 q-6 -5 -12 -4 q-5 1 -5 2z" fill="#38bdf8"/>')
        g.append(f'<path d="M{cx - 23} {cy + 14} q7 -15 17 -7 q7 5 12 5 q10 0 17 -7 q-3 14 -15 15 q-8 1 -14 -4 q-6 -5 -12 -4 q-5 1 -5 2z" fill="#0ea5e9"/>')
    else:
        g.append(f'<rect x="{cx - 21}" y="{cy - 21}" width="42" height="42" rx="8" fill="{RED}"/>')
        g.append(f'<text x="{cx}" y="{cy + 8}" font-size="19" font-weight="700" text-anchor="middle" fill="#fff">{esc(name[:2])}</text>')
    return f'<g class="fade">{"".join(g)}</g>'


def card_stack(cfg, theme_name):
    theme = THEMES[theme_name]
    items = cfg["stack"]
    body = header("stack", f"ls ~/stack | wc -l: {len(items)}", theme)
    tile, gap = 74, 11
    total = len(items) * tile + (len(items) - 1) * gap
    x0 = (W - total) / 2
    for i, name in enumerate(items):
        x = x0 + i * (tile + gap)
        body.append(
            f'<rect class="b{bucket(i / max(1, len(items) - 1))}" x="{x:.0f}" '
            f'y="64" width="{tile}" height="{tile}" rx="10" '
            f'fill="{theme["tile"]}" stroke="{theme["border"]}"/>')
        body.append(logo(name, x + tile / 2, 64 + tile / 2, theme))
        body.append(text(x + tile / 2, 64 + tile + 24, name, theme, 12.5,
                         theme["muted"], anchor="middle"))
    return svg_doc(64 + tile + 44, theme, body)


# --------------------------------------------------------------------- now
def pixel_lines(text_, max_units):
    lines, cur = [], ""
    for word in text_.upper().split():
        trial = f"{cur} {word}".strip()
        if len(trial) * 6 - 1 <= max_units or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def card_now(cfg, theme_name):
    theme = THEMES[theme_name]
    body = header("now", "cat ~/now.txt", theme)
    lines = pixel_lines(cfg["now"].upper(), 700 / 11)
    cols = max(len(line) * 6 - 1 for line in lines)
    unit = min(9.5, 700 / cols)
    total_h = (len(lines) * 7 + (len(lines) - 1) * 2) * unit
    y0 = 70
    for li, line in enumerate(lines):
        line_w = (len(line) * 6 - 1) * unit
        body += pixel_word(line, (W - line_w) / 2, y0 + li * 9 * unit, unit)
    return svg_doc(int(70 + total_h + 30), theme, body)


# ----------------------------------------------------------------- numbers
def fetch_numbers(username):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        return None
    headers = {"Authorization": f"Bearer {token}",
               "Accept": "application/vnd.github+json",
               "User-Agent": "profile-cards"}

    def call(url, payload=None):
        req = urllib.request.Request(
            url, headers=headers,
            data=json.dumps(payload).encode() if payload else None)
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)

    query = """
    query($login:String!){ user(login:$login){
      contributionsCollection{
        contributionCalendar{
          totalContributions
          weeks{ contributionDays{ date contributionCount } }
        } } } }"""
    data = call("https://api.github.com/graphql",
                {"query": query, "variables": {"login": username}})
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = {d["date"]: d["contributionCount"]
            for w in cal["weeks"] for d in w["contributionDays"]}
    streak, day = 0, date.today()
    if days.get(day.isoformat(), 0) == 0:
        day -= timedelta(days=1)
    while days.get(day.isoformat(), 0) > 0:
        streak += 1
        day -= timedelta(days=1)
    totals = {}
    repos = call(f"https://api.github.com/users/{username}/repos"
                 "?per_page=100&type=owner")
    for repo in repos:
        if repo.get("fork"):
            continue
        for lang, count in call(repo["languages_url"]).items():
            totals[lang] = totals.get(lang, 0) + count
    top = max(totals, key=totals.get) if totals else "—"
    user = call(f"https://api.github.com/users/{username}")
    grand = sum(totals.values()) or 1
    ranked = sorted(totals.items(), key=lambda kv: -kv[1])
    share = [[k, round(v / grand * 100)] for k, v in ranked[:5]]
    rest = 100 - sum(s for _, s in share)
    if rest > 0:
        share.append(["Other", rest])
    elif share:
        share[0][1] += rest
    return {"contributions": cal["totalContributions"],
            "streak": streak, "top_language": top, "sample": False,
            "repos": user.get("public_repos", 0),
            "followers": user.get("followers", 0),
            "following": user.get("following", 0),
            "language_share": share}


def gradient_color(t):
    stops = [(0x7F, 0x1D, 0x2D), (0xF4, 0x3F, 0x5E), (0xFB, 0x71, 0x85)]
    seg = min(1, int(t * 2))
    f = t * 2 - seg
    rgb = tuple(round(stops[seg][i] + (stops[seg + 1][i] - stops[seg][i]) * f)
                for i in range(3))
    return "#%02x%02x%02x" % rgb


def stat_card(title, cmd, cols, theme, sample):
    body = header(title, cmd, theme)
    if sample:
        body.append(sample_tag(theme))
    for i, (value, name) in enumerate(cols):
        cx = 44 + i * 292
        size = 40 if len(value) <= 7 else 30
        body.append(text(cx, 124, value, theme, size, weight=700))
        body.append(text(cx, 152, name.upper(), theme, 12,
                         theme["muted"], mono=True))
        for s in range(20):
            body.append(square(cx + s * 13, 170, 9, 2,
                               gradient_color(s / 19), (i * 20 + s) / 59))
    return svg_doc(212, theme, body)


def card_numbers(cfg, theme_name, numbers):
    return stat_card("numbers", "gh api user --jq .stats",
                     [(f"{numbers['contributions']:,}", "Contributions"),
                      (str(numbers["streak"]), "Day streak"),
                      (numbers["top_language"], "Top language")],
                     THEMES[theme_name], numbers["sample"])


def card_stats(cfg, theme_name, numbers):
    return stat_card("github", "gh api users/Ahammad204",
                     [(f"{numbers.get('repos', 125):,}", "Public repos"),
                      (f"{numbers.get('followers', 0):,}", "Followers"),
                      (f"{numbers.get('following', 0):,}", "Following")],
                     THEMES[theme_name], numbers["sample"])


def card_languages(cfg, theme_name, numbers):
    theme = THEMES[theme_name]
    share = numbers.get("language_share") or cfg["language_share"]
    body = header("languages", "100 squares = 100%", theme)
    if numbers["sample"]:
        body.append(sample_tag(theme))
    fills = []
    for i, (_, pct) in enumerate(share):
        fills += [SHADES[i % len(SHADES)]] * int(pct)
    fills = (fills + [theme["empty"]] * 100)[:100]
    for i, fill in enumerate(fills):
        body.append(square(44 + (i % 25) * 33, 66 + (i // 25) * 33,
                           26, 5, fill, i / 99))
    y = 66 + 4 * 33 + 34
    x = 44
    for i, (name, pct) in enumerate(share):
        body.append(square(x, y - 12, 12, 3, SHADES[i % len(SHADES)], 1))
        lab = f"{name} {pct}%"
        body.append(text(x + 19, y, lab, theme, 14, theme["muted"]))
        x += 30 + len(lab) * 8
    return svg_doc(y + 28, theme, body)


def card_skills(cfg, theme_name):
    theme = THEMES[theme_name]
    body = header("tools", "ls ~/tools", theme)
    y = 82
    groups = cfg["skills"]
    for gi, (group, items) in enumerate(groups):
        body.append(text(44, y, group.upper(), theme, 12, RED, mono=True))
        y += 16
        x = 44
        for i, item in enumerate(items):
            w = 30 + len(item) * 8
            if x + w > W - 44:
                x, y = 44, y + 44
            body.append(
                f'<rect class="b{bucket((gi + i / 10) / len(groups))}" '
                f'x="{x:.0f}" y="{y}" width="{w:.0f}" height="32" rx="8" '
                f'fill="{theme["tile"]}" stroke="{theme["border"]}"/>')
            body.append(square(x + 10, y + 11, 10, 3,
                               SHADES[(gi + i) % len(SHADES)], 1))
            body.append(text(x + 28, y + 21, item, theme, 14))
            x += w + 10
        y += 60
    return svg_doc(y + 4, theme, body)


def list_card(title, cmd, rows, theme):
    body = header(title, cmd, theme)
    y = 92
    for i, (name, desc) in enumerate(rows):
        body.append(square(44, y - 15, 17, 4, SHADES[i % len(SHADES)],
                           i / max(1, len(rows) - 1)))
        body.append(text(76, y, name, theme, 17, weight=700))
        body.append(text(76, y + 23, desc, theme, 14, theme["muted"]))
        y += 60
    return svg_doc(y + 4, theme, body)


def card_projects(cfg, theme_name):
    rows = [(n, d) for n, d, _u in cfg["projects"]]
    return list_card("projects", "ls ~/projects", rows, THEMES[theme_name])


def card_achievements(cfg, theme_name):
    return list_card("achievements", "cat ~/achievements.md",
                     cfg["achievements"], THEMES[theme_name])


def card_links(cfg, theme_name):
    theme = THEMES[theme_name]
    body = header("connect", "cat ~/links.txt", theme)
    y, x = 68, 44
    bw = 262
    for i, (name, handle, _u) in enumerate(cfg["links"]):
        if x + bw > W - 44:
            x, y = 44, y + 68
        body.append(
            f'<rect class="b{bucket(i / max(1, len(cfg["links"]) - 1))}" '
            f'x="{x}" y="{y}" width="{bw}" height="54" rx="10" '
            f'fill="{theme["tile"]}" stroke="{theme["border"]}"/>')
        body.append(square(x + 15, y + 18, 17, 4, SHADES[i % len(SHADES)], 1))
        body.append(text(x + 45, y + 25, name, theme, 15, weight=700))
        body.append(text(x + 45, y + 44, handle, theme, 12.5,
                         theme["muted"]))
        x += bw + 13
    return svg_doc(y + 82, theme, body)


def card_footer(cfg, theme_name):
    theme = THEMES[theme_name]
    body = [text(W / 2, 54, "$ git push origin main", theme, 16,
                 theme["muted"], anchor="middle", mono=True)]
    for i in range(36):
        body.append(square(162 + i * 16, 76, 12, 3,
                           gradient_color(i / 35), i / 35))
    body.append(text(W / 2, 126, "Everything up-to-date", theme, 15,
                     weight=600, anchor="middle"))
    return svg_doc(154, theme, body)


def main():
    cfg = json.loads((HERE / "config.json").read_text())
    ASSETS.mkdir(exist_ok=True)
    try:
        numbers = fetch_numbers(cfg["username"])
    except Exception as exc:
        print(f"numbers fetch failed ({exc}); using placeholders")
        numbers = None
    if numbers is None:
        numbers = {"contributions": 842, "streak": 9,
                   "top_language": cfg["languages"][0], "sample": True,
                   "repos": 125, "followers": 0, "following": 0,
                   "language_share": cfg["language_share"]}
    for theme_name in THEMES:
        cards = {
            "portrait": card_header(cfg, theme_name),
            "now": card_now(cfg, theme_name),
            "about": card_about(cfg, theme_name),
            "numbers": card_numbers(cfg, theme_name, numbers),
            "stats": card_stats(cfg, theme_name, numbers),
            "languages": card_languages(cfg, theme_name, numbers),
            "stack": card_stack(cfg, theme_name),
            "skills": card_skills(cfg, theme_name),
            "projects": card_projects(cfg, theme_name),
            "achievements": card_achievements(cfg, theme_name),
            "links": card_links(cfg, theme_name),
            "footer": card_footer(cfg, theme_name),
        }
        for name, svg in cards.items():
            path = ASSETS / f"{name}-{theme_name}.svg"
            path.write_text(svg)
            print(f"wrote {path.relative_to(HERE.parent)} ({len(svg)} bytes)")


if __name__ == "__main__":
    main()
