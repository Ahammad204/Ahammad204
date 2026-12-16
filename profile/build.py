#!/usr/bin/env python3
"""Build animated contribution-square profile cards (dark + light SVG).

Reads profile/config.json, draws four cards into profile/assets/:
portrait, now, numbers, stack. Each card builds itself from small
rounded squares once on load, then stays still (CSS keyframes in SVG,
single iteration, fill forwards — no fade-out, no loop).

Numbers come from the GitHub API when GITHUB_TOKEN is set (GitHub
Actions provides it); otherwise placeholders with a "Sample data" label.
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
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
RED = "#f43f5e"
LOOP = 6.0          # animation timeline seconds (plays once, then still)
STAGGER = 2.2       # delay = progress * STAGGER
FADE_IN = 0.25      # per-square fade duration
BUCKETS = 24        # quantised delay buckets -> shared @keyframes

THEMES = {
    "dark": {
        "bg": "#0d1117", "text": "#f0f6fc", "muted": "#8b949e",
        "empty": "#1c2128",
        "levels": ["#3d0a14", "#7f1d2d", "#be123c", "#f43f5e", "#fb7185"],
    },
    "light": {
        "bg": "#ffffff", "text": "#1f2328", "muted": "#57606a",
        "empty": "#ebedf0",
        "levels": ["#be123c", "#f43f5e", "#fb7185", "#fda4af", "#ffe4e6"],
    },
}

# 5x7 pixel font, rows top-to-bottom, '#' = lit square.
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
    """Shared CSS: one @keyframes per delay bucket + text fade.

    Build animation plays once on load (iteration-count 1, fill
    forwards): squares stagger in, then the card stays still.
    No fade-out, no loop. The NOW status dot is static.
    """
    css = [f"text{{font-family:{FONT}}}"]
    for b in range(BUCKETS):
        delay = (b / (BUCKETS - 1)) * STAGGER
        start = delay / LOOP * 100
        done = (delay + FADE_IN) / LOOP * 100
        css.append(
            f"@keyframes b{b}{{0%,{start:.1f}%{{opacity:0}}"
            f"{done:.1f}%,100%{{opacity:1}}}}"
            f".b{b}{{opacity:0;animation:b{b} {LOOP}s ease-out 1 forwards}}"
        )
    css.append(
        "@keyframes fade{0%,38%{opacity:0}48%,100%{opacity:1}}"
        f".fade{{opacity:0;animation:fade {LOOP}s ease-out 1 forwards}}"
        ".pulse{opacity:1}"
    )
    return "<style>" + "".join(css) + "</style>"


def bucket(progress):
    return round(max(0.0, min(1.0, progress)) * (BUCKETS - 1))


def square(x, y, size, radius, fill, progress):
    return (f'<rect class="b{bucket(progress)}" x="{x:.1f}" y="{y:.1f}" '
            f'width="{size}" height="{size}" rx="{radius}" fill="{fill}"/>')


def svg_doc(width, height, theme, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
            f'height="{height}" viewBox="0 0 {width} {height}" role="img">'
            f"{style_block()}"
            f'<rect width="{width}" height="{height}" rx="12" '
            f'fill="{theme["bg"]}"/>{"".join(body)}</svg>\n')


def label(x, y, text, theme, anchor="start", size=13, fill=None, cls="fade"):
    return (f'<text class="{cls}" x="{x}" y="{y}" font-size="{size}" '
            f'font-weight="600" letter-spacing="2.5" text-anchor="{anchor}" '
            f'fill="{fill or theme["muted"]}">{esc(text.upper())}</text>')


# ---------------------------------------------------------------- portrait
def portrait_grid(photo_path, cols=42):
    """Whole photo (no crop) -> cols x rows grid of levels 0-4.

    Rows follow the photo's aspect ratio so the full frame Boss gave
    (head, suit, crossed arms) is shown undistorted.
    Returns (grid, cols, rows); None = background.
    """
    img = Image.open(photo_path).convert("RGB")
    w, h = img.size
    rows = max(1, round(cols * h / w))
    # Mild gamma: darkens mid-tones so face separates from the wall
    # behind him once brightness is quantised to five red levels.
    gamma = [round(255 * (i / 255) ** 1.35) for i in range(256)]
    img = img.point(gamma * 3)
    img = img.resize((cols, rows), Image.LANCZOS)
    px = [img.getpixel((x, y)) for y in range(rows) for x in range(cols)]

    def lum(rgb):
        r, g, b = (c / 255 for c in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    corners = [px[0], px[cols - 1], px[(rows - 1) * cols],
               px[rows * cols - 1]]
    bg_lum = sum(lum(c) for c in corners) / 4

    def is_bg(rgb):
        l = lum(rgb)
        if abs(l - bg_lum) < 0.08:
            return True
        _, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
        return s < 0.12 and l > 0.75

    # Flood-fill background from the edges through bg-like cells.
    removed = [False] * (cols * rows)
    queue = deque()
    for i in list(range(cols)) + \
            list(range((rows - 1) * cols, rows * cols)) + \
            [y * cols for y in range(rows)] + \
            [y * cols + cols - 1 for y in range(rows)]:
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
    # Boss wants the photo as given, full frame: background removal left
    # empty corners and ate into the scene, so keep every square.
    removed = [False] * (cols * rows)

    lums = [lum(c) for c in px]
    kept = [l for l, r in zip(lums, removed) if not r] or lums
    lo, hi = min(kept), max(kept)
    grid = []
    for l, r in zip(lums, removed):
        if r:
            grid.append(None)
        else:
            t = 0.5 if hi == lo else (l - lo) / (hi - lo)
            grid.append(min(4, int(t * 5)))
    return grid, cols, rows


def card_portrait(cfg, theme_name):
    theme = THEMES[theme_name]
    cols, size, gap = 42, 9, 2
    grid, cols, rows = portrait_grid(HERE / cfg["photo"], cols)
    grid_w = cols * size + (cols - 1) * gap       # 460
    grid_h = rows * size + (rows - 1) * gap
    x0 = (520 - grid_w) / 2                       # 30 ~ 29px side padding
    y0 = 36
    body = []
    for i, level in enumerate(grid):
        x, y = i % cols, i // cols
        fill = theme["empty"] if level is None else theme["levels"][level]
        body.append(square(x0 + x * (size + gap), y0 + y * (size + gap),
                           size, 2.5, fill,
                           y / max(1, rows - 1)))  # top-to-bottom
    name_y = y0 + grid_h + 62
    body.append(
        f'<text class="fade" x="260" y="{name_y}" font-size="34" '
        f'font-weight="700" text-anchor="middle" fill="{theme["text"]}">'
        f'{esc(cfg["name"])}</text>')
    body.append(
        f'<text class="fade" x="260" y="{name_y + 34}" font-size="16" '
        f'text-anchor="middle" fill="{theme["muted"]}">'
        f'{esc(cfg["tagline"])}</text>')
    return svg_doc(520, name_y + 52, theme, body)


# --------------------------------------------------------------------- now
def pixel_lines(text, max_units):
    """Greedy word-wrap into lines of at most max_units pixel columns."""
    lines, cur = [], ""
    for word in text.upper().split():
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
    body = [f'<circle class="pulse" cx="40" cy="40" r="4" fill="{RED}"/>',
            label(56, 45, "Now", theme)]
    text = cfg["now"].upper()
    # Prefer 6px squares; wrap / shrink so the text fits 460x104.
    lines = pixel_lines(text, 460 / 7.5)
    if len(lines) > 2:
        lines = pixel_lines(text, 460 / 5.0)
    cols = max(len(line) * 6 - 1 for line in lines)
    unit = min(7.5, 460 / cols, 104 / (len(lines) * 7 + (len(lines) - 1) * 2))
    size = unit - 1.5
    radius = min(1.5, size / 3)
    total_h = (len(lines) * 7 + (len(lines) - 1) * 2) * unit
    y0 = 62 + (104 - total_h) / 2
    for li, line in enumerate(lines):
        line_w = (len(line) * 6 - 1) * unit
        x0 = (520 - line_w) / 2
        for ci, ch in enumerate(line):
            glyph = GLYPHS.get(ch, GLYPHS[" "])
            for ry, row in enumerate(glyph):
                for rx, cell in enumerate(row):
                    if cell == "#":
                        progress = (ci + rx / 5) / max(1, len(line))
                        body.append(square(
                            x0 + (ci * 6 + rx) * unit,
                            y0 + (li * 9 + ry) * unit,
                            round(size, 2), round(radius, 2), RED, progress))
    return svg_doc(520, 180, theme, body)


# ----------------------------------------------------------------- numbers
def fetch_numbers(username):
    """Real numbers via GitHub API, or None (placeholders) without token."""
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


def card_numbers(cfg, theme_name, numbers):
    theme = THEMES[theme_name]
    body = [label(32, 45, "Numbers", theme)]
    if numbers["sample"]:
        body.append(label(488, 45, "Sample data", theme, anchor="end",
                          size=11, fill=RED))
    cols = [(f"{numbers['contributions']:,}", "Contributions"),
            (str(numbers["streak"]), "Day streak"),
            (numbers["top_language"], "Top language")]
    for i, (value, name) in enumerate(cols):
        cx = 32 + i * 160
        size = 34 if len(value) <= 7 else 26
        body.append(
            f'<text class="fade" x="{cx}" y="108" font-size="{size}" '
            f'font-weight="700" fill="{theme["text"]}">{esc(value)}</text>')
        body.append(label(cx, 134, name, theme, size=11))
        for s in range(14):
            body.append(square(cx + s * 10, 152, 7, 2,
                               gradient_color(s / 13), (i * 14 + s) / 41))
    return svg_doc(520, 200, theme, body)


# ------------------------------------------------------------------- stack
INITIALS = {"TypeScript": "TS", "JavaScript": "JS", "Python": "Py",
            "Go": "Go", "PHP": "PHP", "Rust": "Rs", "Java": "Ja",
            "C++": "C++", "C#": "C#", "Ruby": "Rb", "Swift": "Sw",
            "Kotlin": "Kt", "Dart": "Da", "HTML": "HT", "CSS": "CS"}


def card_stack(cfg, theme_name):
    theme = THEMES[theme_name]
    langs = cfg["languages"]
    body = [label(32, 45, "Stack", theme)]
    tile, gap = 64, 24
    total = len(langs) * tile + (len(langs) - 1) * gap
    if total > 456:                       # shrink tiles to fit the row
        tile = (456 - (len(langs) - 1) * gap) / len(langs)
        total = 456
    x0 = (520 - total) / 2
    shades = ["#7f1d2d", "#be123c", "#f43f5e", "#fb7185", "#fda4af"]
    for i, lang in enumerate(langs):
        x = x0 + i * (tile + gap)
        progress = i / max(1, len(langs) - 1)
        body.append(
            f'<rect class="b{bucket(progress)}" x="{x:.1f}" y="66" '
            f'width="{tile:.1f}" height="{tile:.1f}" rx="14" '
            f'fill="{shades[i % len(shades)]}"/>')
        ink = "#1f2328" if i % len(shades) >= 3 else "#ffffff"
        body.append(
            f'<text class="fade" x="{x + tile / 2:.1f}" y="{66 + tile / 2 + 7:.1f}" '
            f'font-size="20" font-weight="700" text-anchor="middle" '
            f'fill="{ink}">{esc(INITIALS.get(lang, lang[:2]))}</text>')
        body.append(
            f'<text class="fade" x="{x + tile / 2:.1f}" y="{66 + tile + 24:.1f}" '
            f'font-size="12" text-anchor="middle" fill="{theme["muted"]}">'
            f'{esc(lang)}</text>')
    return svg_doc(520, 170, theme, body)

# ------------------------------------------------------------- extra cards
SHADES = ["#7f1d2d", "#be123c", "#f43f5e", "#fb7185", "#fda4af"]


def text(x, y, s, theme, size=15, fill=None, weight=400, anchor="start"):
    return (f'<text class="fade" x="{x}" y="{y}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}" '
            f'fill="{fill or theme["text"]}">{esc(s)}</text>')


def card_about(cfg, theme_name):
    theme = THEMES[theme_name]
    lines = cfg["about"]
    body = [label(32, 45, "About", theme),
            text(488, 45, "$ git log --oneline", theme, 12, theme["muted"],
                 anchor="end")]
    y = 84
    for i, line in enumerate(lines):
        body.append(square(36, y - 11, 11, 3, SHADES[i % len(SHADES)],
                           i / max(1, len(lines) - 1)))
        if i < len(lines) - 1:
            body.append(f'<rect class="fade" x="40.5" y="{y + 2}" width="2" '
                        f'height="24" fill="{theme["empty"]}"/>')
        body.append(text(62, y, line, theme, 15))
        y += 34
    return svg_doc(520, y + 6, theme, body)


def card_stats(cfg, theme_name, numbers):
    theme = THEMES[theme_name]
    body = [label(32, 45, "GitHub stats", theme)]
    if numbers["sample"]:
        body.append(label(488, 45, "Sample data", theme, anchor="end",
                          size=11, fill=RED))
    cols = [(f"{numbers.get('repos', 125):,}", "Public repos"),
            (f"{numbers.get('followers', 0):,}", "Followers"),
            (f"{numbers.get('following', 0):,}", "Following")]
    for i, (value, name) in enumerate(cols):
        cx = 32 + i * 160
        body.append(text(cx, 108, value, theme, 34, weight=700))
        body.append(label(cx, 134, name, theme, size=11))
        for s in range(14):
            body.append(square(cx + s * 10, 152, 7, 2,
                               gradient_color(s / 13), (i * 14 + s) / 41))
    return svg_doc(520, 200, theme, body)


def card_languages(cfg, theme_name, numbers):
    theme = THEMES[theme_name]
    share = numbers.get("language_share") or cfg["language_share"]
    body = [label(32, 45, "Languages", theme)]
    if numbers["sample"]:
        body.append(label(488, 45, "Sample data", theme, anchor="end",
                          size=11, fill=RED))
    # 100 squares, 20 x 5, each square = 1%
    fills = []
    for i, (_, pct) in enumerate(share):
        fills += [SHADES[i % len(SHADES)]] * int(pct)
    fills = (fills + [theme["empty"]] * 100)[:100]
    for i, fill in enumerate(fills):
        body.append(square(32 + (i % 20) * 23, 66 + (i // 20) * 23,
                           18, 4, fill, i / 99))
    y = 66 + 5 * 23 + 30
    x = 32
    for i, (name, pct) in enumerate(share):
        body.append(square(x, y - 11, 11, 3, SHADES[i % len(SHADES)], 1))
        lab = f"{name} {pct}%"
        body.append(text(x + 17, y, lab, theme, 13, theme["muted"]))
        x += 24 + len(lab) * 7.4
        if x > 400:
            x, y = 32, y + 26
    return svg_doc(520, y + 26, theme, body)


def card_skills(cfg, theme_name):
    theme = THEMES[theme_name]
    body = [label(32, 45, "Languages & tools", theme)]
    y = 78
    total_rows = sum(1 for _ in cfg["skills"])
    for gi, (group, items) in enumerate(cfg["skills"]):
        body.append(label(32, y, group, theme, size=11, fill=RED))
        y += 14
        x = 32
        for i, item in enumerate(items):
            w = 26 + len(item) * 7.6
            if x + w > 488:
                x, y = 32, y + 40
            body.append(
                f'<rect class="b{bucket((gi + i / 10) / total_rows)}" '
                f'x="{x:.0f}" y="{y}" width="{w:.0f}" height="30" rx="8" '
                f'fill="{theme["empty"]}"/>')
            body.append(square(x + 9, y + 10, 10, 3,
                               SHADES[(gi + i) % len(SHADES)], 1))
            body.append(text(x + 26, y + 20, item, theme, 13))
            x += w + 10
        y += 56
    return svg_doc(520, y + 2, theme, body)


def card_projects(cfg, theme_name):
    theme = THEMES[theme_name]
    body = [label(32, 45, "Projects", theme)]
    y = 84
    for i, (name, desc, _url) in enumerate(cfg["projects"]):
        body.append(square(32, y - 14, 16, 4, SHADES[i % len(SHADES)],
                           i / max(1, len(cfg["projects"]) - 1)))
        body.append(text(60, y, name, theme, 17, weight=700))
        body.append(text(60, y + 22, desc, theme, 13, theme["muted"]))
        y += 58
    return svg_doc(520, y + 2, theme, body)


def card_achievements(cfg, theme_name):
    theme = THEMES[theme_name]
    body = [label(32, 45, "Achievements", theme)]
    y = 84
    for i, (name, desc) in enumerate(cfg["achievements"]):
        body.append(square(32, y - 14, 16, 4, SHADES[i % len(SHADES)],
                           i / max(1, len(cfg["achievements"]) - 1)))
        body.append(text(60, y, name, theme, 16, weight=700))
        body.append(text(60, y + 22, desc, theme, 13, theme["muted"]))
        y += 58
    return svg_doc(520, y + 2, theme, body)


def card_links(cfg, theme_name):
    theme = THEMES[theme_name]
    body = [label(32, 45, "Connect with me", theme)]
    y = 70
    x = 32
    for i, (name, handle, _url) in enumerate(cfg["links"]):
        w = 218
        if x + w > 488:
            x, y = 32, y + 62
        body.append(
            f'<rect class="b{bucket(i / max(1, len(cfg["links"]) - 1))}" '
            f'x="{x}" y="{y}" width="{w}" height="50" rx="10" '
            f'fill="{theme["empty"]}"/>')
        body.append(square(x + 14, y + 17, 16, 4, SHADES[i % len(SHADES)], 1))
        body.append(text(x + 42, y + 23, name, theme, 15, weight=700))
        body.append(text(x + 42, y + 41, handle, theme, 12, theme["muted"]))
        x += w + 20
    return svg_doc(520, y + 76, theme, body)


def card_footer(cfg, theme_name):
    theme = THEMES[theme_name]
    body = [text(260, 52, "$ git push origin main", theme, 16,
                 theme["muted"], anchor="middle")]
    for i in range(24):
        body.append(square(76 + i * 16, 74, 12, 3,
                           gradient_color(i / 23), i / 23))
    body.append(text(260, 122, "Everything up-to-date", theme, 15,
                     weight=600, anchor="middle"))
    return svg_doc(520, 150, theme, body)


def main():
    cfg = json.loads((HERE / "config.json").read_text())
    ASSETS.mkdir(exist_ok=True)
    try:
        numbers = fetch_numbers(cfg["username"])
    except Exception as exc:              # never break the profile build
        print(f"numbers fetch failed ({exc}); using placeholders")
        numbers = None
    if numbers is None:
        numbers = {"contributions": 842, "streak": 9,
                   "top_language": cfg["languages"][0], "sample": True,
                   "repos": 125, "followers": 0, "following": 0,
                   "language_share": cfg["language_share"]}
    for theme_name in THEMES:
        cards = {
            "portrait": card_portrait(cfg, theme_name),
            "now": card_now(cfg, theme_name),
            "numbers": card_numbers(cfg, theme_name, numbers),
            "stack": card_stack(cfg, theme_name),
            "about": card_about(cfg, theme_name),
            "stats": card_stats(cfg, theme_name, numbers),
            "languages": card_languages(cfg, theme_name, numbers),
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
