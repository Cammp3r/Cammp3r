"""Draws the campsite on my GitHub profile as a pixel-art SVG.

Every star is a day with commits, the moon has today's phase,
and the campfire grows with the number of active days this week.

    python camp.py OUT_DIR              needs TOKEN and LOGIN
    python camp.py OUT_DIR levels.json  offline: 7 rows x 53 weeks of levels 0-4
"""
import datetime as dt
import json
import math
import os
import random
import sys
import urllib.request

W, H = 220, 84
GROUND = 68
FIRE_X = 71

NIGHT = dict(
    sky=["#101a3c", "#16264f", "#1d3563", "#274a74", "#366382", "#4f7f8c"],
    far="#2b4a68", mid="#1b3350", pine="#10223a", grass="#1a3a3a", ground="#132b30",
    soil="#0e2027", stars=["#8fa6cf", "#c4d6f2", "#fff3cf", "#ffd98a"],
    moon="#f4ecd2", shade="#22365f", spot="#dccfae",
)
DUSK = dict(
    sky=["#3a3470", "#5b4283", "#85528d", "#b5668b", "#de8580", "#f6b07c"],
    far="#8a527f", mid="#5c3c6c", pine="#35294f", grass="#3f4452", ground="#2f3344",
    soil="#252837", stars=["#b9aee0", "#e6dcfa", "#fff3cf", "#ffe3a0"],
    moon="#fdf1d6", shade="#54417f", spot="#ead7b3",
)

FONT = {
    "C": [" ####", "##   ", "##   ", "##   ", "##   ", "##   ", " ####"],
    "A": [" ### ", "## ##", "## ##", "#####", "## ##", "## ##", "## ##"],
    "M": ["##   ##", "### ###", "#######", "## # ##", "##   ##", "##   ##", "##   ##"],
    "P": ["#### ", "## ##", "## ##", "#### ", "##   ", "##   ", "##   "],
    "3": ["#### ", "   ##", "   ##", " ### ", "   ##", "   ##", "#### "],
    "R": ["#### ", "## ##", "## ##", "#### ", "## ##", "## ##", "## ##"],
}

CAT = [
    [
        "..#.#.........",
        "..####........",
        ".#o#o##.......",
        ".w#####.......",
        "..####........",
        "..#####.......",
        "..w####d....#.",
        "..w#####d...##",
        "..w######d...#",
        "..#.#####d..##",
        "..#.########.",
    ],
    [
        "..#.#.........",
        "..####........",
        ".#o#o##.......",
        ".w#####.......",
        "..####........",
        "..#####.......",
        "..w####d......",
        "..w#####d.....",
        "..w######d....",
        "..#.#####d...#",
        "..#.#########.",
    ],
]


def mix(a, b, t):
    a, b = (([int(c[i:i + 2], 16) for i in (1, 3, 5)]) for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


class Layer:
    """A sparse pixel grid that becomes one <path> per colour."""

    def __init__(self):
        self.px = {}

    def put(self, x, y, color):
        if 0 <= x < W and 0 <= y < H:
            self.px[int(x), int(y)] = color

    def rect(self, x, y, w, h, color):
        for j in range(h):
            for i in range(w):
                self.put(x + i, y + j, color)

    def poly(self, pts, color):
        for y in range(H):
            for x in range(W):
                inside, cx, cy = False, x + .5, y + .5
                for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
                    if (y1 > cy) != (y2 > cy) and cx < (x2 - x1) * (cy - y1) / (y2 - y1) + x1:
                        inside = not inside
                if inside:
                    self.put(x, y, color)

    def svg(self):
        runs, used = {}, set()
        for x, y in sorted(self.px, key=lambda p: (p[1], p[0])):
            if (x, y) in used:
                continue
            c, w, h = self.px[x, y], 1, 1
            while self.px.get((x + w, y)) == c and (x + w, y) not in used:
                w += 1
            while all(self.px.get((x + i, y + h)) == c for i in range(w)):
                h += 1
            used.update((x + i, y + j) for i in range(w) for j in range(h))
            runs.setdefault(c, []).append(f"M{x} {y}h{w}v{h}h-{w}z")
        return "".join(f'<path fill="{c}" d="{"".join(r)}"/>' for c, r in runs.items())


def sky(p):
    layer, bands, size = Layer(), p["sky"], 10
    for y in range(GROUND):
        i, r = min(y // size, len(bands) - 1), y % size
        for x in range(W):
            up = i + 1 < len(bands) and (
                (r == size - 1 and (x + y) % 2) or (r == size - 2 and (x + 2 * (y // 2 % 2)) % 4 == 0))
            layer.put(x, y, bands[i + 1] if up else bands[i])
    return layer.svg()


def moon(p, today):
    age = (dt.datetime(today.year, today.month, today.day, 12)
           - dt.datetime(2000, 1, 6, 18, 14)).total_seconds() / 86400 % 29.530588
    turn, r, cx, cy, layer = age / 29.530588, 7, 196, 13, Layer()
    for y in range(-r, r + 1):
        half = math.sqrt((r + .3) ** 2 - y * y)
        for x in range(-r, r + 1):
            if abs(x) > half:
                continue
            edge = math.cos(2 * math.pi * turn) * half
            lit = x > edge if turn < .5 else x < -edge
            spot = (x, y) in {(-3, -2), (-2, -2), (-3, -1), (2, 1), (3, 1), (2, 2), (-1, 4), (1, -4)}
            layer.put(cx + x, cy + y, (p["spot"] if spot else p["moon"]) if lit else p["shade"])
    return layer.svg()


def stars(p, levels):
    groups = [Layer() for _ in range(4)]
    for week in range(53):
        for day in range(7):
            level = levels[day][week]
            if not level:
                continue
            rnd = random.Random(week * 7 + day)
            x, y = 4 + week * 4 + rnd.randint(0, 2), 3 + day * 4 + rnd.randint(0, 3)
            if math.hypot(x - 196, y - 13) < 13:      # keep the moon clear
                y = 25 + day
            layer, c = groups[rnd.randrange(4)], p["stars"][level - 1]
            layer.put(x, y, p["stars"][1] if level == 1 and rnd.random() < .4 else c)
            if level > 1:
                for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    layer.put(x + i, y + j, p["stars"][0] if level == 2 else p["stars"][1])
            if level > 2:
                for i, j in ((2, 0), (-2, 0), (0, 2), (0, -2)):
                    layer.put(x + i, y + j, p["stars"][0])
    return "".join(f'<g class="s s{i}">{g.svg()}</g>' for i, g in enumerate(groups))


def land(p):
    layer, rnd = Layer(), random.Random(5)
    for x in range(W):
        far = 47 - 7 * abs(math.sin(x / 23 + .6)) - 4 * abs(math.sin(x / 9)) - 2 * abs(math.sin(x / 4))
        mid = 56 - 5 * abs(math.sin(x / 31 + 2)) - 3 * abs(math.sin(x / 13 + 1))
        for y in range(round(far), GROUND):
            layer.put(x, y, p["far"])
        for y in range(round(mid), GROUND):
            layer.put(x, y, p["mid"])
    x = -2
    while x < W + 3:
        h = rnd.randint(8, 16) if 86 < x < 208 else rnd.randint(13, 24)
        for j in range(h):
            half = (j % 5) // 2 + j // 5
            for i in range(-half, half + 1):
                layer.put(x + i, GROUND - h + j, p["pine"])
        x += rnd.randint(4, 7)
    layer.rect(0, GROUND, W, 1, p["grass"])
    layer.rect(0, GROUND + 1, W, H - GROUND - 1, p["ground"])
    for x in range(W):
        if rnd.random() < .3:
            layer.put(x, GROUND - 1, p["grass"])
        for y in range(76, H):
            if y > 78 or (x + y) % 2 and y > 76:
                layer.put(x, y, p["soil"])
    for _ in range(60):
        layer.put(rnd.randrange(W), rnd.randint(GROUND + 2, 76), p["grass"])
    return layer.svg()


def tent():
    layer, base = Layer(), GROUND + 3
    layer.poly([(9, base), (24, base - 26), (41, base - 26), (26, base)], "#7c4a3a")
    layer.poly([(9, base), (12, base - 5), (29, base - 5), (26, base)], "#6a3d33")
    layer.poly([(24, base), (41, base - 27), (58, base)], "#d98a4e")
    layer.poly([(41, base - 27), (58, base), (54, base)], "#f3b06a")
    layer.poly([(31, base), (41, base - 19), (51, base)], "#1c3640")
    layer.rect(41, base - 30, 1, 4, "#4a2c28")
    for i, x in enumerate(range(3, 9)):
        layer.put(x, base - i, "#b8a78c")
    layer.rect(3, base, 1, 2, "#4a2c28")
    screen = Layer()
    screen.poly([(35, base), (41, base - 12), (47, base)], "#2f7276")
    body = Layer()
    body.rect(38, base - 9, 4, 4, "#0c1a22")
    body.rect(37, base - 5, 6, 5, "#0c1a22")
    body.put(42, base - 7, "#8fe3d6")
    body.put(42, base - 8, "#8fe3d6")
    body.rect(43, base - 1, 4, 1, "#5c7480")
    body.rect(46, base - 4, 1, 3, "#8fe3d6")
    body.put(43, base - 2, "#0c1a22")
    return layer.svg() + f'<g class="screen">{screen.svg()}</g>' + body.svg()


def name(p):
    layer, scale, x0, base = Layer(), 3, 98, GROUND + 3
    for ch in "CAMMP3R":
        rows = FONT[ch]
        cells = {(i, j) for j, row in enumerate(rows) for i, c in enumerate(row) if c == "#"}
        # thin glyph pixels: 2 wide so the word keeps its proportions
        px = {(i * 2 + a, j * scale + b) for i, j in cells for a in range(2) for b in range(scale)}
        w = len(rows[0]) * 2
        top = base - len(rows) * scale
        near = max(0, 1 - (x0 - 98) / 112)
        face = mix("#6f8fa6", "#ffc27a", near)
        edge = mix("#93b3c4", "#fff0c4", near)
        side = mix("#22394f", "#8a4632", near)
        for i, j in px:
            for d in (1, 2):
                layer.put(x0 + i + d, top + j, side)
        for i, j in px:
            layer.put(x0 + i, top + j, edge if (i - 1, j) not in px or (i, j - 1) not in px else face)
        x0 += w + 4
    return layer.svg()


def cat():
    colors, out = {"#": "#e08a45", "d": "#9c5433", "w": "#ffe3b0", "o": "#2a1c22"}, []
    for n, frame in enumerate(CAT):
        layer = Layer()
        for j, row in enumerate(frame):
            for i, c in enumerate(row):
                if c != ".":
                    layer.put(80 + i, GROUND - 7 + j, colors[c])
        out.append(f'<g class="c c{n}">{layer.svg()}</g>')
    return "".join(out)


def fire(active_days):
    size = 11 + active_days                     # 11 px on a quiet week, 18 px on a full one
    base, out = GROUND + 4, []
    logs = Layer()
    logs.rect(FIRE_X - 6, base, 13, 2, "#5a3527")
    logs.rect(FIRE_X - 4, base - 1, 9, 1, "#7a4a30")
    for x in (-7, 7):
        logs.rect(FIRE_X + x, base, 1, 2, "#a87449")
    for f in range(4):
        rnd, layer = random.Random(f * 7 + 1), Layer()
        for scale, color in ((1, "#e2562f"), (.72, "#ff9a3c"), (.42, "#ffe08a")):
            half = max(1, round(5 * scale))
            lean = (-1, 0, 1, 0)[f]
            for dx in range(-half, half + 1):
                h = size * scale * (1 - (abs(dx) / (half + 1)) ** 1.4) + rnd.choice((-2, -1, 0, 1)) * scale
                for j in range(max(1, round(h))):
                    layer.put(FIRE_X + dx + (lean if j > size * .55 else 0), base - 1 - j, color)
        out.append(f'<g class="f f{f}">{layer.svg()}</g>')
    sparks = "".join(
        f'<rect class="k" style="animation-delay:-{d}s" x="{FIRE_X + x}" y="{base - size}" width="1" height="1" fill="#ffc45e"/>'
        for x, d in ((-2, 0), (1, 1.1), (3, 2.3), (-4, 3.2)))
    glow = ""
    for r, o in ((14, .16), (22, .12), (32, .09)):
        disc = Layer()
        for y in range(base - 5 - r, base - 4 + r):
            for x in range(FIRE_X - r, FIRE_X + r + 1):
                d = math.hypot(x - FIRE_X, (y - base + 5) * 1.25)
                if d < r - 2 or d < r and (x + y) % 2:
                    disc.put(x, y, "#ff8a3a")
        glow += f'<g opacity="{o}">{disc.svg()}</g>'
    return f'<g class="glow">{glow}</g>', logs.svg() + "".join(out) + sparks


CSS = """
.s{animation:tw 5s steps(5) infinite alternate}.s1{animation-delay:-1.3s}.s2{animation-delay:-2.9s}.s3{animation-delay:-4.1s}
@keyframes tw{0%,55%{opacity:1}100%{opacity:.35}}
.f{opacity:0;animation:fr .56s steps(1) infinite}.f1{animation-delay:-.42s}.f2{animation-delay:-.28s}.f3{animation-delay:-.14s}
@keyframes fr{0%{opacity:1}25%,100%{opacity:0}}
.c{opacity:0;animation:tail 3s steps(1) infinite}.c1{animation-delay:-1.5s}
@keyframes tail{0%{opacity:1}50%,100%{opacity:0}}
.k{opacity:0;animation:up 4s steps(14) infinite}
@keyframes up{0%{opacity:1;transform:none}60%{opacity:.8}100%{opacity:0;transform:translate(5px,-26px)}}
.glow{animation:gl 1.1s steps(3) infinite alternate}@keyframes gl{to{opacity:.65}}
.screen{animation:sc 7s steps(1) infinite}@keyframes sc{0%,100%{opacity:1}40%{opacity:.75}44%{opacity:1}71%{opacity:.8}}
@media(prefers-reduced-motion:reduce){.s,.f,.c,.k,.glow,.screen{animation:none}.f0,.c0{opacity:1}}
""".replace("\n", "")


def draw(p, levels, active_days, today):
    glow, flames = fire(active_days)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W * 4}" height="{H * 4}" '
        f'shape-rendering="crispEdges" role="img" aria-label="Cammp3r: a campsite at night">'
        f'<style>{CSS}</style><clipPath id="r"><rect width="{W}" height="{H}" rx="3"/></clipPath><g clip-path="url(#r)">'
        + sky(p) + stars(p, levels) + moon(p, today) + land(p) + glow + tent() + name(p) + cat() + flames
        + "</g></svg>")


def fetch(login, token):
    query = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
        weeks{contributionDays{weekday contributionLevel}}}}}}"""
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": query, "variables": {"login": login}}).encode(),
        {"Authorization": f"Bearer {token}", "User-Agent": login})
    with urllib.request.urlopen(request, timeout=30) as response:
        weeks = json.load(response)["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    names = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
    levels = [[0] * 53 for _ in range(7)]
    days = []
    for w, week in enumerate(weeks[-53:]):
        for day in week["contributionDays"]:
            level = names.index(day["contributionLevel"])
            levels[day["weekday"]][w] = level
            days.append(level)
    return levels, sum(1 for level in days[-7:] if level)


def main():
    out, today = sys.argv[1], dt.datetime.now(dt.timezone.utc).date()
    if len(sys.argv) > 2:
        with open(sys.argv[2]) as f:
            levels = json.load(f)
        flat = [levels[d][w] for w in range(53) for d in range(7)][:52 * 7 + (today.weekday() + 1) % 7 + 1]
        active = sum(1 for level in flat[-7:] if level)
    else:
        levels, active = fetch(os.environ["LOGIN"], os.environ["TOKEN"])
    os.makedirs(out, exist_ok=True)
    for file, palette in (("camp-night.svg", NIGHT), ("camp-dusk.svg", DUSK)):
        with open(os.path.join(out, file), "w", encoding="utf-8") as f:
            f.write(draw(palette, levels, active, today))


if __name__ == "__main__":
    main()
