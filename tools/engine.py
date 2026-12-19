"""Layering engine: recipe -> analyzed items -> rendered WAV variations.

Two render back-ends share one plan:
  * reaper : writes a .rpp project and renders it with `reaper -renderproject` (best quality, needs REAPER)
  * ffmpeg : mixes the same plan with ffmpeg + numpy (no REAPER needed)
"""
import hashlib
import os
import shutil
import subprocess
import sys
import uuid
import wave

import numpy as np

SR = 44100
PEAK_CEIL_DB = -2.0        # analysis target: layer peak ceiling
VERIFY_PEAK_DB = -0.5      # render verification: anything louder is rejected
BASE_HEADROOM = 0.85       # base layer gain trim when layers are stacked
LAYER_HEADROOM = 0.6       # extra layers trim so the sum stays below 0 dBFS


# ---------------------------------------------------------------- tools
def find_ffmpeg():
    return shutil.which("ffmpeg")


def find_reaper():
    env = os.environ.get("REAPER_PATH")
    if env and os.path.exists(env):
        return env
    for name in ("reaper", "reaper.exe"):
        p = shutil.which(name)
        if p:
            return p
    for p in (r"C:\Program Files\REAPER (x64)\reaper.exe", r"C:\Program Files\REAPER\reaper.exe",
              "/Applications/REAPER.app/Contents/MacOS/REAPER", os.path.expanduser("~/opt/REAPER/reaper")):
        if os.path.exists(p):
            return p
    return None


def decode_mono(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True)
    return np.frombuffer(r.stdout, dtype=np.float32)


# ---------------------------------------------------------------- analysis
def analyze(path, max_len, fade, target_db, full=False, floor=0.03):
    """Onset offset, usable length, fade and linear gain (target RMS, peak under -2 dBFS)."""
    x = decode_mono(path)
    if x.size < 2000:
        return None
    peak = float(np.max(np.abs(x)))
    if peak < 1e-4:
        return None
    on = int(np.argmax(np.abs(x) > peak * 0.08))
    start = max(0, on - int(0.008 * SR))
    fr = int(0.02 * SR)
    n = (x.size - start) // fr
    pk = np.array([np.max(np.abs(x[start + i * fr:start + (i + 1) * fr])) for i in range(max(n, 1))])
    act = pk > peak * floor
    gap, last = 0, 0
    for i, a in enumerate(act):          # end of the first "take": stop at a >120 ms gap
        if a:
            last, gap = i, 0
        else:
            gap += 1
            if gap * fr / SR > 0.12 and i > last:
                break
    end_s = (last + 1) * fr / SR
    ln = max(0.25, min(max_len, end_s + 0.04))
    if full:                              # one-shots with long tails: keep everything up to max_len
        ln = max(0.25, min(max_len, (x.size - start) / SR))
    f = min(fade, ln * 0.45)
    seg = x[start:start + int(ln * SR)]
    rms = float(np.sqrt(np.mean(seg ** 2))) + 1e-9
    gain = 10 ** (target_db / 20.0) / rms
    seg_peak = float(np.max(np.abs(seg))) + 1e-9
    gain = min(gain, 10 ** (PEAK_CEIL_DB / 20.0) / seg_peak)
    return {"start": start / SR, "len": ln, "fade": f, "gain": gain,
            "src_dur": x.size / SR, "peak_db": 20 * np.log10(seg_peak * gain),
            "peak_t": float(np.argmax(np.abs(seg))) / SR}


# ---------------------------------------------------------------- planning
def resolve_layer(layer, lib):
    """layer['sound'] is a manifest id (or family id: a variant is picked by the seed); layer['file'] a path."""
    if "file" in layer:
        p = layer["file"]
        return p if os.path.exists(p) else None
    return lib.path_of(layer["sound"], layer.get("pick", 0))


def plan(recipe, lib):
    """recipe -> list of items (one per source layer) + report lines."""
    items, report = [], []
    base_name = recipe["name"]
    for k, var in enumerate(recipe["variations"], 1):
        name = "%s-%03d" % (base_name, k)
        for li, layer in enumerate(var["layers"]):
            p = resolve_layer(layer, lib)
            if p is None:
                raise SystemExit("Sound not found: %r (variation %d)" % (layer.get("sound") or layer.get("file"), k))
            first = li == 0
            target = layer.get("rms", -18.0) if first else var["layers"][0].get("rms", -18.0) + layer.get("db", -6.0)
            a = analyze(p, layer.get("max", 1.0), layer.get("fade", 0.1), target, full=layer.get("full", False))
            if a is None:
                raise SystemExit("Source unreadable or silent: " + p)
            if len(var["layers"]) > 1:
                a["gain"] *= BASE_HEADROOM if first else LAYER_HEADROOM
            delay = layer.get("delay", 0.0)
            if not first and layer.get("sync") == "peak":      # land this layer's loudest moment at `delay`, not its start
                delay = max(0.0, delay - a["peak_t"] / (2 ** (layer.get("pitch", 0.0) / 12.0)))
            items.append({"name": name, "track": li + 1, "src": p, "pitch": layer.get("pitch", 0.0),
                          "delay": delay, "layer": layer, "first": first, "target": target, **a})
            report.append((name + ("" if first else " (layer %d)" % li), os.path.basename(p), a))
        T = float(recipe.get("tail", {}).get("time", 0.0))
        if T > 0:
            _natural_tail(items, name, T)
    for it in items:
        it.pop("layer", None)
    return items, report


def _natural_tail(items, name, T):
    """Let the layer that ends last keep its own decay (down to -48 dB instead of -30 dB) and fade out slowly, so the
    sound dies away instead of being cut. Only the closing layer is extended: earlier layers must not run on."""
    mine = [it for it in items if it["name"] == name]
    closing = max(mine, key=lambda it: it["delay"] + it["len"])
    lay = closing["layer"]
    a = analyze(closing["src"], lay.get("max", 1.0) + T, max(lay.get("fade", 0.1), T), closing["target"],
                full=True, floor=0.004)
    if a is None or a["len"] <= closing["len"]:
        return
    closing.update({k: a[k] for k in ("len", "fade")})   # same start and gain: only the ending is longer and softer


# ---------------------------------------------------------------- REAPER back-end
def _to_wav(items, work):
    """REAPER can read .ogg silently on some systems: feed it WAV only."""
    d = os.path.join(work, "src")
    os.makedirs(d, exist_ok=True)
    for it in items:
        if it["src"].lower().endswith(".wav"):
            continue
        out = os.path.join(d, hashlib.md5(it["src"].encode()).hexdigest()[:10] + "_" + os.path.basename(it["src"]) + ".wav")
        if not os.path.exists(out):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", it["src"], "-ar", str(SR), out], check=True)
        it["rsrc"] = out.replace("\\", "/")


def build_rpp(items, work, out_dir):
    _to_wav(items, work)
    g = lambda: "{" + str(uuid.uuid4()).upper() + "}"
    L = ['<REAPER_PROJECT 0.1 "7.0" 1700000000', "  SAMPLERATE %d 0 0" % SR,
         '  RENDER_FILE "%s"' % out_dir.replace("\\", "/"), '  RENDER_PATTERN "$region"',
         "  RENDER_FMT 0 2 %d" % SR, "  RENDER_1X 0", "  RENDER_RANGE 3 0 0 18 1000", "  RENDER_RESAMPLE 3 0 1",
         "  RENDER_ADDTOPROJ 0", "  RENDER_STEMS 0", "  RENDER_DITHER 0", "  <RENDER_CFG", "    ZXZhdxAAAQ==", "  >"]
    names = []
    for it in items:
        if it["name"] not in names:
            names.append(it["name"])
    pos, regs, posmap = 1.0, [], {}
    for i, n in enumerate(names, 1):
        ln = max(it["len"] + it["delay"] for it in items if it["name"] == n)
        gid = g()
        regs.append('  MARKER %d %.4f "%s" 1 0 1 B %s 0' % (i, pos, n, gid))
        regs.append('  MARKER %d %.4f "" 1 0 1 B %s 0' % (i, pos + ln, gid))
        posmap[n] = pos
        pos += ln + 0.5
    tracks = {}
    for it in items:
        tracks.setdefault(it["track"], []).append(
            "    <ITEM\n      POSITION %.4f\n      SNAPOFFS 0\n      LENGTH %.4f\n      LOOP 0\n      FADEIN 1 0.004 0 1 0 0 0\n"
            "      FADEOUT 1 %.3f 0 1 0 0 0\n      IGUID %s\n      NAME \"%s\"\n      VOLPAN %.5f 0 1 -1\n      SOFFS %.5f\n"
            "      PLAYRATE 1 1 %.3f -1 0 0.0025\n      <SOURCE WAVE\n        FILE \"%s\"\n      >\n    >" % (
                posmap[it["name"]] + it["delay"], it["len"], it["fade"], g(), it["name"], it["gain"], it["start"],
                it["pitch"], it.get("rsrc", it["src"]).replace("\\", "/")))
    L += regs
    for t in sorted(tracks):
        L += ["  <TRACK", '    NAME "Layer %d"' % t, "    VOLPAN 1 0 -1 -1 1", "    NCHAN 2"] + tracks[t] + ["  >"]
    L.append(">")
    p = os.path.join(work, "build.rpp")
    with open(p, "w", encoding="utf8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    return p


def render_reaper(items, work, out_dir, reaper):
    rpp = build_rpp(items, work, out_dir)
    subprocess.run([reaper, "-nosplash", "-renderproject", rpp], timeout=900)


# ---------------------------------------------------------------- ffmpeg back-end
def _layer_audio(it):
    chain = ["atrim=start=%.5f:duration=%.5f" % (it["start"], it["len"]), "asetpts=PTS-STARTPTS"]
    if it["pitch"]:
        f = 2 ** (it["pitch"] / 12.0)
        chain += ["asetrate=%d" % round(SR * f), "aresample=%d" % SR, "atempo=%.6f" % (1.0 / f)]
    chain += ["volume=%.6f" % it["gain"], "afade=t=in:d=0.004",
              "afade=t=out:st=%.5f:d=%.5f" % (max(0.0, it["len"] - it["fade"]), it["fade"])]
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", it["src"], "-af", ",".join(chain), "-ac", "2",
                        "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2)


def render_ffmpeg(items, out_dir):
    for name in dict.fromkeys(it["name"] for it in items):
        mine = [it for it in items if it["name"] == name]
        total = int(max(it["len"] + it["delay"] for it in mine) * SR) + 8
        buf = np.zeros((total, 2), dtype=np.float32)
        for it in mine:
            a = _layer_audio(it)
            o = int(it["delay"] * SR)
            n = min(len(a), total - o)
            buf[o:o + n] += a[:n]
        pcm = (np.clip(buf, -1.0, 1.0) * 32767.0).astype("<i2")
        with wave.open(os.path.join(out_dir, name + ".wav"), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- tail (reverb)
def _tail_ir(rt60, sr, seed):
    """Synthetic room impulse response: decaying noise, darker over time, 8 ms pre-delay, unit energy. Stereo (n, 2)."""
    rnd = np.random.RandomState(seed)
    n = int((rt60 * 1.15 + 0.02) * sr)
    t = np.arange(n) / sr
    ir = np.zeros((n, 2))
    for ch in range(2):
        noise = rnd.randn(n)
        spec = np.fft.rfft(noise)
        f = np.fft.rfftfreq(n, 1.0 / sr)
        ir[:, ch] = np.fft.irfft(spec / (1.0 + (f / 5500.0) ** 2), n)          # damping: no harsh highs
        ir[:, ch] *= np.exp(-6.9 * t / rt60)                                       # -60 dB after rt60
        ir[:int(0.008 * sr), ch] = 0.0                                             # pre-delay
        ir[:, ch] *= np.minimum(1.0, (t - 0.008).clip(0) / 0.012)                  # soft onset
    return ir / (np.sqrt(np.sum(ir ** 2)) + 1e-12)


def smooth_end(names, out_dir, time_s, pad=0.05):
    """Soft ending without adding any sound: raised-cosine fade over the last `time_s` seconds (at most 55% of the
    file) and `pad` seconds of silence after it."""
    for n in names:
        p = os.path.join(out_dir, n + ".wav")
        if not os.path.exists(p):
            continue
        with wave.open(p, "rb") as w:
            params = w.getparams()
            sr, ch = w.getframerate(), w.getnchannels()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float64).reshape(-1, ch) / 32768.0
        nf = min(int(time_s * sr), int(len(x) * 0.55))
        if nf > 8:
            ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, nf)))            # 1 -> 0, smooth at both ends
            x[-nf:] *= ramp[:, None]
        x = np.vstack([x, np.zeros((int(pad * sr), ch))])
        with wave.open(p, "wb") as w:
            w.setparams(params._replace(nframes=len(x)))
            w.writeframes((np.clip(x, -1, 1) * 32767.0).astype("<i2").tobytes())


def add_tails(names, out_dir, tail):
    """Give every rendered variation a natural ending: append `time` seconds and mix in a short reverb (`wet` dB vs dry).
    tail = {"time": 0.6, "wet": -14}. The decay reaches silence at the end, so a sound never stops abruptly."""
    time_s = float(tail.get("time", 0.0))
    if time_s <= 0 or tail.get("wet") is None:
        return                                       # reverb is opt-in (--wet); the default tail is natural
    wet = 10 ** (float(tail.get("wet", -14.0)) / 20.0)
    for k, n in enumerate(names):
        p = os.path.join(out_dir, n + ".wav")
        if not os.path.exists(p):
            continue
        with wave.open(p, "rb") as w:
            params = w.getparams()
            sr, ch = w.getframerate(), w.getnchannels()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float64).reshape(-1, ch) / 32768.0
        if ch == 1:
            x = np.repeat(x, 2, axis=1)
        pad = int((time_s + 0.1) * sr)
        dry = np.vstack([x, np.zeros((pad, 2))])
        ir = _tail_ir(time_s, sr, 1234 + k)
        L = 1 << int(np.ceil(np.log2(len(dry) + len(ir))))
        wetsig = np.stack([np.fft.irfft(np.fft.rfft(dry[:, c], L) * np.fft.rfft(ir[:, c], L), L)[:len(dry)] for c in range(2)], axis=1)
        # the reverb must be audible relative to the sound itself: match its energy to the dry active part
        e_dry = np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2)) if np.any(np.abs(x) > 0.01) else 0.0
        e_wet = np.sqrt(np.mean(wetsig[np.abs(wetsig) > 1e-4] ** 2)) if np.any(np.abs(wetsig) > 1e-4) else 1.0
        y = dry + wetsig * (wet * e_dry / (e_wet + 1e-12))
        nf = int(0.04 * sr)
        y[-nf:] *= np.linspace(1.0, 0.0, nf)[:, None]                              # final safety fade
        y = np.clip(y, -1.0, 1.0)
        with wave.open(p, "wb") as w:
            params = params._replace(nchannels=2, nframes=len(y))
            w.setparams(params)
            w.writeframes((y * 32767.0).astype("<i2").tobytes())


# ---------------------------------------------------------------- finalize
def finalize(items, out_dir, peak_db=-3.0, match_rms=False):
    """Peak-normalize every rendered variation to peak_db (mono sources lose ~3 dB in the stereo mix).

    match_rms: afterwards even out the loudness of the variations of one event. The loudest ones are lowered to the
    level of the quietest one (which may be raised by at most 2 dB), so that the game never plays a variation that
    is 6-9 dB louder than its siblings."""
    stats = {}
    for n in dict.fromkeys(it["name"] for it in items):
        p = os.path.join(out_dir, n + ".wav")
        if not os.path.exists(p):
            continue
        with wave.open(p, "rb") as w:
            params = w.getparams()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        pk = float(np.max(np.abs(x))) if x.size else 0.0
        if pk < 1e-4:
            continue
        x = np.clip(x * (10 ** (peak_db / 20.0) / pk), -1.0, 1.0)
        stats[n] = (p, params, x)
    if match_rms and len(stats) > 1:
        def active_rms_db(x):
            act = x[np.abs(x) > 10 ** (-40 / 20.0)]
            return 20 * np.log10(float(np.sqrt(np.mean(act ** 2))) + 1e-9) if act.size else -90.0
        lv = {n: active_rms_db(v[2]) for n, v in stats.items()}
        target = min(float(np.median(list(lv.values()))), min(lv.values()) + 2.0)
        for n, (p, params, x) in stats.items():
            g = 10 ** ((target - lv[n]) / 20.0)
            stats[n] = (p, params, np.clip(x * g, -1.0, 1.0))
    for n, (p, params, x) in stats.items():
        with wave.open(p, "wb") as w:
            w.setparams(params)
            w.writeframes((x * 32767.0).astype("<i2").tobytes())


# ---------------------------------------------------------------- verification
def verify_render(items, out_dir):
    bad = []
    for n in dict.fromkeys(it["name"] for it in items):
        p = os.path.join(out_dir, n + ".wav")
        if not os.path.exists(p):
            bad.append("missing: " + n)
            continue
        with wave.open(p, "rb") as w:
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
            dur = w.getnframes() / w.getframerate()
        if x.size == 0 or float(np.max(np.abs(x))) < 0.02:
            bad.append("silent: " + n)
            continue
        pk = 20 * np.log10(float(np.max(np.abs(x))))
        rms = 20 * np.log10(float(np.sqrt(np.mean(x ** 2))) + 1e-9)
        if pk > VERIFY_PEAK_DB:
            bad.append("peak too high (%.1f dB): %s" % (pk, n))
        print("   %-26s %.2fs  peak %.1f dB  rms %.1f dB" % (n, dur, pk, rms))
    return bad
