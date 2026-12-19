"""Frost-themed variant of the demo art, derived from ../unity-skeleton-mage/art (run from this folder)."""
import math, os, random, sys
from PIL import Image
SRC = sys.argv[1] if len(sys.argv) > 1 else "../_demo_art"
OUT = os.path.dirname(os.path.abspath(__file__))
def hexc(h, a=255): h = h.lstrip("#"); return (int(h[0:2],16), int(h[2:4],16), int(h[4:6],16), a)
def put(im, x, y, c):
    if 0 <= x < im.width and 0 <= y < im.height: im.putpixel((x, y), c)
def recolor(im, m):
    im = im.copy(); px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a and (r, g, b) in m: px[x, y] = m[(r, g, b)] + (a,)
    return im
def rgb(h): return tuple(int(h.lstrip("#")[i:i+2], 16) for i in (0, 2, 4))

# mage: purple robe -> frost blue, orange orb/eyes -> cyan
mage = recolor(Image.open(os.path.join(SRC, "mage.png")).convert("RGBA"), {
    rgb("6a35a0"): rgb("2f5fa8"), rgb("432066"): rgb("1d3a70"), rgb("8a52c4"): rgb("5b8fd6"),
    rgb("ffa22e"): rgb("7fe8ff"), rgb("ff5a1e"): rgb("7fe8ff"), rgb("ffe9a0"): rgb("e8ffff"), rgb("ffd66a"): rgb("b8f4ff")})
mage.save(os.path.join(OUT, "mage.png"))

# frostbolt (16x16, pointing right, snow trail to the left)
def frostbolt(f):
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0)); r = random.Random(f * 11 + 3)
    for y in range(16):
        for x in range(16):
            dx, dy = x - 10, y - 8
            tip = dx >= 0 and abs(dy) <= (5 - dx) * 0.9
            body = -6 <= dx < 0 and abs(dy) <= 3.2 + dx * 0.35
            if not (tip or body): continue
            d = abs(dy) + max(0, -dx) * 0.4
            c = hexc("ffffff") if d < 1.2 else hexc("9ff0ff") if d < 2.4 else hexc("3a9ae0") if d < 3.6 else hexc("1d4f8a")
            put(im, x, y, c)
    for _ in range(7):
        put(im, r.randint(0, 6), r.randint(3, 12), hexc("d8fbff"))
    return im
# ice burst (32x32, 6 frames): spikes + shards
def burst(f):
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0)); r = random.Random(200 + f)
    L = [4, 8, 12, 15, 15, 15][f]; fade = f >= 4
    for k in range(12):
        a = k * math.pi / 6 + (0.15 if k % 2 else 0)
        ln = L * (1.0 if k % 2 == 0 else 0.62)
        for t in range(int(ln * 2)):
            d = t / 2.0
            c = hexc("ffffff") if d < ln * 0.4 else hexc("8fe9ff") if d < ln * 0.75 else hexc("3a8fd6")
            if fade: c = (c[0], c[1], c[2], 140)
            x, y = int(16 + math.cos(a) * d), int(16 + math.sin(a) * d)
            put(im, x, y, c); put(im, x + (1 if abs(math.cos(a)) < 0.7 else 0), y + (1 if abs(math.cos(a)) >= 0.7 else 0), c)
    for _ in range(4 + f * 2):
        a = r.uniform(0, 6.283); d = r.uniform(L * 0.5, L + 3)
        put(im, int(16 + math.cos(a) * d), int(16 + math.sin(a) * d), hexc("d8fbff"))
    if f < 3:
        for y in range(32):
            for x in range(32):
                if math.hypot(x - 16, y - 16) < 4 - f: put(im, x, y, hexc("ffffff"))
    return im
# slime: idle (green), frozen (ice coat), shattered
def slime(state):
    base = Image.open(os.path.join(SRC, "slime.png")).convert("RGBA")
    cell = lambda i: base.crop((i * 24, 0, i * 24 + 24, 16))
    if state in (0, 1): return cell(state)
    if state == 2:
        return recolor(cell(0), {rgb("5fcf4a"): rgb("a6ecff"), rgb("2f8a35"): rgb("5bb4e8"), rgb("b7f58f"): rgb("ffffff")})
    im = Image.new("RGBA", (24, 16), (0, 0, 0, 0)); r = random.Random(9)
    for _ in range(26):
        x, y = r.randint(2, 21), r.randint(8, 15); c = [hexc("a6ecff"), hexc("5bb4e8"), hexc("ffffff"), hexc("5fcf4a")][r.randint(0, 3)]
        put(im, x, y, c); put(im, x + 1, y, c)
        if r.random() < 0.4: put(im, x, y - 1, c)
    for x in range(3, 21): put(im, x, 15, hexc("2f8a35"))
    return im
def sheet(frames, name):
    w, h = frames[0].size; s = Image.new("RGBA", (w * len(frames), h), (0, 0, 0, 0))
    for i, fr in enumerate(frames): s.paste(fr, (i * w, 0))
    s.save(os.path.join(OUT, name))
sheet([frostbolt(i) for i in range(4)], "fireball.png")     # file names stay the same: the game loads the same sheet names
sheet([burst(i) for i in range(6)], "explosion.png")
sheet([slime(i) for i in range(4)], "slime.png")
Image.open(os.path.join(SRC, "coin.png")).save(os.path.join(OUT, "coin.png"))
# background: warm torch light/flames -> cold blue (R/B swap), purple stone -> steel blue
bg = Image.open(os.path.join(SRC, "bg.png")).convert("RGB"); px = bg.load()
for y in range(bg.height):
    for x in range(bg.width):
        r, g, b = px[x, y]
        px[x, y] = (b, g, r) if r > b + 12 else (int(r * 0.7), int(g * 0.95), min(255, int(b * 1.18)))
bg.save(os.path.join(OUT, "bg.png"))
print("frost art done")
