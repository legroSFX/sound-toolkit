"""Audio features and layer 'kinds' (whoosh / impact / body / foley / tonal) used to choose layers that fit their role.

Features are measured on one representative take per family and cached in .soundbank/features.json (path + size + mtime)."""
import json
import os

import numpy as np

SR = 44100
CACHE = None
_cache = None

KIND_WORDS = {
    "whoosh": {"whoosh", "swoosh", "swing", "swooshes", "whooshes", "air", "wind", "dash"},
    "impact": {"impact", "hit", "smash", "punch", "crash", "slam", "clang", "slap", "strike", "thud", "release", "snap"},
    "body": {"boom", "explosion", "sub", "thump", "rumble", "low", "heavy", "deep"},
    "foley": {"cloth", "movement", "drop", "handle", "rustle", "zipper", "leather", "debris", "creak", "shake", "rattle"},
    "tonal": {"chime", "bell", "jingle", "level", "shimmer", "sparkle", "notification", "collect", "ding", "heal", "holy", "confirm",
              "victory", "quest", "buff", "aura", "reward", "ping"},
}


def _cache_path(root):
    return os.path.join(root, ".soundbank", "features.json")


def load_cache(root):
    global _cache, CACHE
    CACHE = _cache_path(root)
    if _cache is None:
        _cache = json.load(open(CACHE, encoding="utf8")) if os.path.exists(CACHE) else {}
    return _cache


def save_cache():
    if _cache is not None and CACHE:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w", encoding="utf8") as f:
            json.dump(_cache, f, separators=(",", ":"))


def measure(path):
    """Decode one file and return its features, or None when it cannot be read."""
    import engine
    x = engine.decode_mono(path)
    if x.size < 600:
        return None
    ax = np.abs(x)
    peak = float(ax.max())
    if peak < 1e-4:
        return None
    on = int(np.argmax(ax > peak * 0.08))
    ip = int(np.argmax(ax))
    seg = x[on:on + int(1.5 * SR)]
    n = len(seg)
    spec = np.abs(np.fft.rfft(seg * np.hanning(n))) + 1e-12
    f = np.fft.rfftfreq(n, 1.0 / SR)
    pw = spec ** 2
    tot = float(pw.sum())
    fr = int(0.02 * SR)
    env = np.array([ax[i:i + fr].max() for i in range(ip, len(ax), fr)]) if ip < len(ax) else np.array([peak])
    below = np.where(env < peak * 10 ** (-30 / 20.0))[0]
    return {
        "dur": round(x.size / SR, 3),
        "attack_ms": round((ip - on) / SR * 1000.0, 1),
        "decay30_s": round((below[0] if below.size else len(env)) * fr / SR, 3),
        "centroid": round(float((f * pw).sum() / tot), 0),
        "low": round(float(pw[f < 250].sum() / tot), 3),
        "high": round(float(pw[f > 3000].sum() / tot), 3),
        "flat": round(float(np.exp(np.mean(np.log(spec))) / np.mean(spec)), 4),
        "rms_db": round(20 * np.log10(float(np.sqrt(np.mean(x ** 2))) + 1e-9), 1),
    }


def features_of(path, root):
    cache = load_cache(root)
    try:
        st = os.stat(path)
        key = "%s|%d|%d" % (path, st.st_size, int(st.st_mtime))
    except OSError:
        return None
    if key not in cache:
        cache[key] = measure(path)
    return cache[key]


def name_kind(tokens):
    t = set(tokens)
    best, hits = None, 0
    for k, words in KIND_WORDS.items():
        h = len(t & words)
        if h > hits:
            best, hits = k, h
    return best


def kind_bonus(kind, ft):
    """-1.5 .. +3 : how well measured features fit the wanted layer kind."""
    if not kind or not ft:
        return 0.0
    b = 0.0
    if kind == "whoosh":
        b += 1.0 if ft["attack_ms"] >= 40 else -0.8
        b += 0.8 if ft["flat"] > 0.04 else -0.8          # noisy, not tonal
        b += 0.6 if 0.15 <= ft["dur"] <= 3.5 else -0.4
    elif kind == "impact":
        b += 1.4 if ft["attack_ms"] <= 30 else -0.8
        b += 0.6 if ft["dur"] <= 2.5 else -0.6
        b += 0.4 if ft["high"] > 0.02 else 0.0
    elif kind == "body":
        b += 1.6 if ft["low"] > 0.45 else (0.4 if ft["low"] > 0.25 else -0.8)
        b += 0.6 if ft["decay30_s"] >= 0.3 else 0.0
    elif kind == "foley":
        b += 0.8 if ft["dur"] <= 2.0 else -0.6
        b += 0.6 if ft["flat"] > 0.03 else -0.4
        b += -0.8 if ft["low"] > 0.7 else 0.0
    elif kind == "tonal":
        b += 1.5 if ft["flat"] < 0.06 else -0.5
        b += 0.8 if ft["centroid"] > 1200 else -0.4
    return b
