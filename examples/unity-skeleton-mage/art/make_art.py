import math, random, os
from PIL import Image

OUT = os.path.dirname(os.path.abspath(__file__))
def hexc(h, a=255): h = h.lstrip("#"); return (int(h[0:2],16), int(h[2:4],16), int(h[4:6],16), a)

BONE, BONE_D = hexc("e8e4d0"), hexc("b0aa8e")
ROBE, ROBE_D, ROBE_L = hexc("6a35a0"), hexc("432066"), hexc("8a52c4")
EYE, STAFF, ORB = hexc("ff5a1e"), hexc("7a4a21"), hexc("ffa22e")
DARK = hexc("14101c")

def put(im, x, y, c):
    if 0 <= x < im.width and 0 <= y < im.height: im.putpixel((x, y), c)
def rect(im, x0, y0, x1, y1, c):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1): put(im, x, y, c)

def mage(state, f):
    W, H = 24, 28
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bob = 1 if (state == "idle" and f == 1) else 0
    step = f if state == "walk" else 0
    oy = bob
    # robe (trapezoid)
    for y in range(11, 26):
        t = (y - 11) / 14.0
        x0, x1 = round(7 - 3 * t), round(15 + 3 * t)
        for x in range(x0, x1 + 1):
            c = ROBE_L if x == x0 + 1 else (ROBE_D if x >= x1 - 1 else ROBE)
            put(im, x, y + oy, c)
        put(im, (x0 + x1) // 2, y + oy, ROBE_D)
    # hem / feet
    for x in range(4, 19):
        put(im, x, 25 + oy, ROBE_D)
    fx = (7, 14) if step == 0 else (9, 12)
    put(im, fx[0], 26, BONE_D); put(im, fx[0] + 1, 26, BONE_D); put(im, fx[1], 26, BONE_D); put(im, fx[1] + 1, 26, BONE_D)
    if state == "walk":
        put(im, 8 + 2 * step, 27, DARK); put(im, 13 - 2 * step, 27, DARK)
    # hood + skull
    rect(im, 6, 2 + oy, 16, 4 + oy, ROBE)
    rect(im, 6, 5 + oy, 7, 11 + oy, ROBE_D); rect(im, 15, 5 + oy, 16, 11 + oy, ROBE_D)
    rect(im, 8, 4 + oy, 14, 10 + oy, BONE)
    rect(im, 8, 10 + oy, 14, 10 + oy, BONE_D)
    for x in (9, 11, 13): put(im, x, 10 + oy, DARK)
    rect(im, 9, 6 + oy, 10, 7 + oy, DARK); rect(im, 12, 6 + oy, 13, 7 + oy, DARK)
    put(im, 10, 7 + oy, EYE); put(im, 13, 7 + oy, EYE)
    put(im, 11, 8 + oy, DARK)
    # staff + arm
    if state == "cast":
        raise_ = 0 if f == 0 else 1
        rect(im, 16, 14 + oy, 20, 15 + oy, BONE)
        for y in range(6 - raise_, 27):
            put(im, 21, y + oy, STAFF)
        rect(im, 20, 3 - raise_ + oy, 22, 5 - raise_ + oy, ORB)
        if f == 1:
            for dx, dy in ((-1, 0), (3, 0), (1, -2), (1, 2)):
                put(im, 21 + dx, 4 - raise_ + dy + oy, hexc("ffd66a"))
    else:
        rect(im, 16, 15 + oy, 18, 16 + oy, BONE)
        for y in range(6, 27):
            put(im, 19, y + oy, STAFF)
        rect(im, 18, 3 + oy, 20, 5 + oy, ORB)
        put(im, 19, 4 + oy, hexc("ffe9a0"))
    return im

def sheet(frames, name):
    w, h = frames[0].size
    s = Image.new("RGBA", (w * len(frames), h), (0, 0, 0, 0))
    for i, fr in enumerate(frames): s.paste(fr, (i * w, 0))
    s.save(os.path.join(OUT, name))

sheet([mage("idle", 0), mage("idle", 1), mage("walk", 0), mage("walk", 1), mage("cast", 0), mage("cast", 1)], "mage.png")

# ---- fireball (16x16, trail to the left)
def fireball(f):
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    r = random.Random(f * 7 + 1)
    cx, cy = 11, 8
    for y in range(16):
        for x in range(16):
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy)
            tail = x < cx
            reach = 4.2 + (abs(dx) * 0.0)
            if tail:
                width = max(0.0, 4.2 - (cx - x) * 0.45) + r.uniform(-0.6, 0.6)
                inside = abs(dy) <= width and (cx - x) <= 10
                d2 = abs(dy) + (cx - x) * 0.35
            else:
                inside = d <= 4.2
                d2 = d
            if not inside: continue
            if d2 < 1.8: c = hexc("fff3a0")
            elif d2 < 3.0: c = hexc("ffb02e")
            elif d2 < 4.4: c = hexc("e8531c")
            else: c = hexc("8a1f12")
            put(im, x, y, c)
    return im
sheet([fireball(i) for i in range(4)], "fireball.png")

# ---- explosion (32x32, 6 frames)
def explosion(f):
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    r = random.Random(100 + f)
    cx = cy = 16
    rad = [3, 7, 11, 14, 15, 15][f]
    inner = [0, 1, 4, 8, 11, 13][f]
    cols = [hexc("fff3a0"), hexc("ffd23a"), hexc("ff8a1e"), hexc("e8531c"), hexc("8a1f12"), hexc("3a1410")]
    for y in range(32):
        for x in range(32):
            d = math.hypot(x - cx, y - cy) + r.uniform(-1.2, 1.2)
            if inner <= d <= rad:
                t = (d - inner) / max(1, rad - inner)
                i = min(5, int(f * 0.6 + t * 3))
                a = 255 if f < 5 else 150
                c = cols[i]; put(im, x, y, (c[0], c[1], c[2], a))
    for _ in range(6 + f * 2):
        a = r.uniform(0, 6.283); d = r.uniform(rad - 2, rad + 4)
        put(im, int(cx + math.cos(a) * d), int(cy + math.sin(a) * d), hexc("ffb02e"))
    return im
sheet([explosion(i) for i in range(6)], "explosion.png")

# ---- slime (24x16): idle0, idle1, hurt(flash), dead(splat)
def slime(state):
    im = Image.new("RGBA", (24, 16), (0, 0, 0, 0))
    G, GD, GL = hexc("5fcf4a"), hexc("2f8a35"), hexc("b7f58f")
    if state == "flash": G, GD, GL = hexc("ffffff"), hexc("ffd0d0"), hexc("ffffff")
    if state == "dead":
        for y in range(10, 16):
            for x in range(2, 22):
                if ((x - 12) / 10.0) ** 2 + ((y - 15) / 5.0) ** 2 <= 1: put(im, x, y, G if y < 14 else GD)
        for x, y in ((5, 9), (18, 10), (12, 8)): put(im, x, y, G)
        return im
    h = 11 if state == "idle0" else 9
    wd = 9 if state == "idle0" else 11
    for y in range(16 - h, 16):
        for x in range(24):
            if ((x - 12) / wd) ** 2 + ((y - 15) / h) ** 2 <= 1.0:
                put(im, x, y, GD if y > 13 or abs(x - 12) > wd - 1.5 else G)
    put(im, 8, 16 - h + 3, GL); put(im, 9, 16 - h + 3, GL); put(im, 8, 16 - h + 4, GL)
    ey = 16 - h + 5
    rect(im, 8, ey, 9, ey + 2, DARK); rect(im, 14, ey, 15, ey + 2, DARK)
    put(im, 9, ey, hexc("ffffff")); put(im, 15, ey, hexc("ffffff"))
    return im
sheet([slime("idle0"), slime("idle1"), slime("flash"), slime("dead")], "slime.png")

# ---- coin (8x8)
def coin(f):
    im = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    w = [4, 3, 1, 3][f]
    for y in range(1, 7):
        for x in range(4 - w, 4 + w):
            put(im, x, y, hexc("ffd23a") if x < 4 else hexc("e0a21a"))
    if w > 1: put(im, 4 - w + 1, 2, hexc("fff3a0"))
    return im
sheet([coin(i) for i in range(4)], "coin.png")

# ---- background 320x180
bg = Image.new("RGBA", (320, 180), hexc("1b1424"))
r = random.Random(5)
for row in range(0, 15):
    y = row * 8
    off = 8 if row % 2 else 0
    for x in range(-16, 336, 16):
        c = hexc("2c2238") if (row + x // 16) % 3 else hexc("33283f")
        rect(bg, x + off, y, x + off + 14, y + 6, c)
        put(bg, x + off + 1, y + 1, hexc("3d3050"))
# floor
for y in range(120, 180):
    for x in range(320):
        c = hexc("4a3b5c") if ((x // 32) + ((y - 120) // 12)) % 2 == 0 else hexc("40324f")
        put(bg, x, y, c)
for x in range(320): put(bg, x, 120, hexc("14101c")); put(bg, x, 121, hexc("2a2038"))
for y in range(121, 180, 12):
    for x in range(320): put(bg, x, y, hexc("2a2038"))
# torches + glow
for tx in (60, 160, 260):
    for y in range(60, 100):
        for x in range(tx - 28, tx + 29):
            d = math.hypot(x - tx, y - 78)
            if d < 28:
                px = bg.getpixel((x, y)); k = (1 - d / 28) * 0.35
                bg.putpixel((x, y), (min(255, int(px[0] + 150 * k)), min(255, int(px[1] + 70 * k)), px[2], 255))
    rect(bg, tx - 1, 78, tx + 1, 92, hexc("5a3a1a"))
    rect(bg, tx - 3, 73, tx + 3, 77, hexc("ff8a1e")); rect(bg, tx - 2, 70, tx + 2, 73, hexc("ffd23a")); put(bg, tx, 68, hexc("ffd23a"))
bg.save(os.path.join(OUT, "bg.png"))
print("art done")
