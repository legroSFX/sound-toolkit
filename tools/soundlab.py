#!/usr/bin/env python3
"""soundlab - search purchased sound packs and build layered sounds from them.

Customer commands
  python tools/soundlab.py pack add "<folder of a purchased sound pack>"
  python tools/soundlab.py pack list | remove "<folder>"
  python tools/soundlab.py search "bite chew" [-n 10] [--pack farm]
  python tools/soundlab.py info <sound-or-family-id>
  python tools/soundlab.py export <family-id> --as <event> --out <folder>     (copies 3 variants as <event>_01..03)
  python tools/soundlab.py build recipes/feed.json [--out out] [--engine auto|reaper|ffmpeg] [--dry]
  python tools/soundlab.py compose --list                      (sound-design templates: arrow_shot, potion_drink, ...)
  python tools/soundlab.py compose arrow_shot --as arrow_shoot --out <game audio folder> [--count 3] [--k 3] [--seed N] [--tail SEC] [--wet DB] [--dry]
  python tools/soundlab.py capacity [template|all]             (how many distinct sounds can be composed from the registered packs)
  python tools/soundlab.py doctor

Pack author command (writes legros_pack.json into the pack folder before you ship it)
  python tools/soundlab.py pack-manifest "<pack folder>" [--exclude NAME ...] [--pack-id ID]
"""
import argparse
import glob
import json
import os
import random
import re
import shutil
import statistics
import subprocess
import tempfile
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONFIG = os.path.join(ROOT, "soundbank.config.json")      # local: list of registered pack folders
INDEX = os.path.join(ROOT, ".soundbank", "index.json")    # local: merged search index
PACK_FILE = "legros_pack.json"                            # optional curated metadata shipped inside a pack
AUDIO_EXT = (".wav", ".ogg", ".flac", ".mp3")
STOP = {"sound", "sounds", "pack", "game", "sfx", "effect", "effects", "the", "and", "wav", "ogg", "flac", "mp3", "of", "a"}


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def tokens(s):
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)
    return [t for t in re.split(r"[^a-zA-Z0-9]+", s.lower()) if len(t) > 1 and not t.isdigit() and t not in STOP]


def family_of(stem):
    f = stem
    for _ in range(3):
        f2 = re.sub(r"[\s_\-]*\d+$", "", f)
        if f2 == f or not f2:
            break
        f = f2
    return f


def ucs_parse(stem):
    """UCS file name (CatID_FXName_CreatorID_SourceID) -> dict, or None. Imported lazily; plain names stay untouched."""
    if "_" not in stem:
        return None
    try:
        import ucs
        return ucs.parse(stem)
    except Exception:
        return None


def ucs_cats():
    import ucs
    return ucs.load()


# ---------------------------------------------------------------- pack scanning
def scan_pack(folder, pack_id=None, exclude=()):
    """Scan one pack folder -> {sound_id: {path (relative to folder), pack, family, name_tokens, tags, dur}}."""
    folder = os.path.abspath(folder)
    pack = slug(pack_id or os.path.basename(folder))
    exclude = {e.lower() for e in exclude}
    sounds, seen = {}, set()
    for dp, dn, fn in os.walk(folder):
        dn[:] = sorted(d for d in dn if d.lower() not in exclude and not d.startswith("."))
        for f in sorted(fn):
            if not f.lower().endswith(AUDIO_EXT):
                continue
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, folder).replace("\\", "/")
            stem = os.path.splitext(f)[0]
            key = (os.path.getsize(full), stem.lower())
            if key in seen:
                continue
            seen.add(key)
            sid = pack + "__" + slug(stem)
            n = 2
            while sid in sounds:
                sid = "%s__%s_%d" % (pack, slug(stem), n)
                n += 1
            dur = None
            if f.lower().endswith(".wav"):
                try:
                    with wave.open(full, "rb") as w:
                        dur = round(w.getnframes() / w.getframerate(), 2)
                except Exception:
                    pass
            fam_name = family_of(stem)
            extra = []
            u = ucs_parse(stem)
            if u:                                   # UCS name: CatID_FXName_CreatorID_SourceID -> search the FXName plus the category words
                fam_name = family_of(u["fx"])
                cat = ucs_cats()[u["catid"]]
                extra = tokens(cat["category"] + " " + cat["subcategory"]) + [u["catid"].lower()]
            ntok = tokens(fam_name)
            tags = list(dict.fromkeys(ntok + extra + [t for p in rel.split("/")[:-1] for t in tokens(p)]))
            fam_key = (u["catid"] + "_" + fam_name) if u else fam_name
            sounds[sid] = {"path": rel, "pack": pack, "family": pack + "__" + slug(fam_key),
                           "name_tokens": ntok,                     # category words stay in tags only (weaker match), so they cannot outrank the FXName
                           "tags": tags, "dur": dur}
    return sounds


def load_pack(folder):
    """Use the pack's own legros_pack.json when it ships one, otherwise scan the folder."""
    pf = os.path.join(folder, PACK_FILE)
    if os.path.exists(pf):
        with open(pf, encoding="utf8") as f:
            return json.load(f)["sounds"], "metadata"
    return scan_pack(folder), "scan"


# ---------------------------------------------------------------- config / index
def read_config():
    if os.path.exists(CONFIG):
        with open(CONFIG, encoding="utf8") as f:
            return json.load(f)
    return {"packs": []}


def write_config(c):
    with open(CONFIG, "w", encoding="utf8") as f:
        json.dump(c, f, indent=2)


def reindex(verbose=True):
    sounds = {}
    for p in read_config()["packs"]:
        if not os.path.isdir(p):
            print("  warning: pack folder missing, skipped:", p)
            continue
        s, how = load_pack(p)
        for sid, v in s.items():
            sid2, n = sid, 2
            while sid2 in sounds:
                sid2 = "%s_p%d" % (sid, n)
                n += 1
            sounds[sid2] = dict(v, root=p)
        if verbose:
            print("  %-50s %6d sounds (%s)" % (os.path.basename(p), len(s), how))
    os.makedirs(os.path.dirname(INDEX), exist_ok=True)
    with open(INDEX, "w", encoding="utf8") as f:
        json.dump({"version": 1, "count": len(sounds), "sounds": sounds}, f, ensure_ascii=False, separators=(",", ":"))
    return len(sounds)


# ---------------------------------------------------------------- library
class Library:
    def __init__(self):
        cfg = read_config()
        if not cfg["packs"]:
            sys.exit("No sound packs registered yet. Run: python tools/soundlab.py pack add \"<folder of your purchased pack>\"")
        if not os.path.exists(INDEX) or os.path.getmtime(CONFIG) > os.path.getmtime(INDEX):
            reindex(verbose=False)
        with open(INDEX, encoding="utf8") as f:
            self.sounds = json.load(f)["sounds"]
        self.families = {}
        for sid, s in self.sounds.items():
            self.families.setdefault(s["family"], []).append(sid)
        for v in self.families.values():
            v.sort()

    def abs(self, sid):
        s = self.sounds[sid]
        return os.path.join(s["root"], s["path"])

    def path_of(self, ident, pick=0):
        if ident in self.sounds:
            return self.abs(ident)
        if ident in self.families:
            v = self.families[ident]
            return self.abs(v[pick % len(v)])
        return None

    def search(self, query, limit=10, pack=None):
        q = tokens(query)
        out = []
        for fam, ids in self.families.items():
            s = self.sounds[ids[0]]
            if pack and pack.lower() not in s["pack"]:
                continue
            ftoks, ttoks = set(s["name_tokens"]), set(s["tags"])
            score = 0
            for t in q:
                if t in ftoks:
                    score += 3
                elif any(x.startswith(t) or t.startswith(x) for x in ftoks if len(x) > 2):
                    score += 2
                elif t in ttoks:
                    score += 1
            if score:
                out.append((score + min(len(ids), 3) * 0.1, fam, ids))
        out.sort(key=lambda r: (-r[0], r[1]))
        return out[:limit]


# ---------------------------------------------------------------- commands
def cmd_pack(a):
    cfg = read_config()
    if a.action == "list":
        if not cfg["packs"]:
            print("No packs registered.")
        for p in cfg["packs"]:
            print(("ok       " if os.path.isdir(p) else "MISSING  ") + p)
        return
    if not a.folder:
        sys.exit("folder required")
    p = os.path.abspath(a.folder)
    if a.action == "add":
        if not os.path.isdir(p):
            sys.exit("not a folder: " + p)
        if folder_has_uassets_only(p):
            print("WARNING: this folder has Unreal .uasset files and no .wav. Fab/Unreal packs store sounds inside the assets.\n"
                  "Export them first:  python tools/soundlab.py unreal-export \"%s\" --out <new folder>   then register that folder." % p)
        if p not in cfg["packs"]:
            cfg["packs"].append(p)
        write_config(cfg)
    elif a.action == "remove":
        cfg["packs"] = [x for x in cfg["packs"] if x != p]
        write_config(cfg)
    n = reindex()
    print("index: %d sounds in %d pack(s)" % (n, len(cfg["packs"])))


def cmd_reindex(a):
    print("index: %d sounds" % reindex())


def cmd_pack_manifest(a):
    folder = os.path.abspath(a.folder)
    sounds = scan_pack(folder, a.pack_id, a.exclude or [])
    pid = slug(a.pack_id or os.path.basename(folder))
    with open(os.path.join(folder, PACK_FILE), "w", encoding="utf8") as f:
        json.dump({"version": 1, "pack_id": pid, "count": len(sounds), "sounds": sounds}, f, ensure_ascii=False, separators=(",", ":"))
    print("%s: %d sounds -> %s" % (pid, len(sounds), os.path.join(folder, PACK_FILE)))


def cmd_search(a):
    lib = Library()
    res = lib.search(a.query, a.n, a.pack)
    if not res:
        print("No match. Try other words, or compose the sound from layers (see CLAUDE.md).")
        return
    for score, fam, ids in res:
        s = lib.sounds[ids[0]]
        d = s.get("dur")
        print("%-52s pack=%-28s variants=%-3d %s" % (fam, s["pack"], len(ids), ("%.2fs" % d) if d else ""))


def cmd_info(a):
    lib = Library()
    ids = lib.families.get(a.id) or ([a.id] if a.id in lib.sounds else None)
    if not ids:
        sys.exit("unknown id: " + a.id)
    for sid in ids:
        s = lib.sounds[sid]
        print("%-58s %s  dur=%s  tags=%s" % (sid, s["path"], s.get("dur"), ",".join(s["tags"][:8])))


def cmd_export(a):
    """Copy 3 variants of a family into the game as <event>_01.<ext> ... (different takes, evenly spread)."""
    lib = Library()
    ids = lib.families.get(a.family) or ([a.family] if a.family in lib.sounds else None)
    if not ids:
        sys.exit("unknown id: " + a.family)
    k = min(a.count, len(ids))
    picks = [ids[int(i * len(ids) / k)] for i in range(k)]
    os.makedirs(a.out, exist_ok=True)
    for i, sid in enumerate(picks, 1):
        src = lib.abs(sid)
        dst = os.path.join(a.out, "%s_%02d%s" % (a.event, i, os.path.splitext(src)[1].lower()))
        shutil.copy2(src, dst)
        print(dst)
    if k < a.count:
        print("warning: only %d variant(s) in this family; add more from a similar family or compose (build)" % k)


def run_build(recipe, out, engine_name="auto", dry=False):
    """Render a recipe dict (name + variations) into <out>/<name>-001.wav ...; returns the written files."""
    import engine
    if not engine.find_ffmpeg():
        sys.exit("ffmpeg is required (analysis + decoding). Install it and retry.")
    lib = Library()
    items, report = engine.plan(recipe, lib)
    run_build.last_items = items
    for n, f_, x in report:
        print("  %-28s %-44s src %.2fs  use %.2fs  peak %.1f dB" % (n, f_[:44], x["src_dur"], x["len"], x["peak_db"]))
    if dry:
        return []
    out = os.path.abspath(out)
    work = os.path.join(ROOT, ".work", recipe["name"])
    os.makedirs(out, exist_ok=True)
    os.makedirs(work, exist_ok=True)
    stage = os.path.join(work, "out")
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    reaper = engine.find_reaper() if engine_name in ("auto", "reaper") else None
    if engine_name == "reaper" and not reaper:
        sys.exit("REAPER not found. Set REAPER_PATH or use --engine ffmpeg.")
    if reaper:
        print("render: REAPER (%s)" % reaper)
        engine.render_reaper(items, work, stage, reaper)
    else:
        print("render: ffmpeg")
        engine.render_ffmpeg(items, stage)
    if recipe.get("tail"):
        names = list(dict.fromkeys(it["name"] for it in items))
        engine.add_tails(names, stage, recipe["tail"])                 # only with "wet" (opt-in reverb)
        engine.smooth_end(names, stage, recipe["tail"].get("time", 0.0))
    engine.finalize(items, stage, recipe.get("peak_db", -3.0), recipe.get("match_rms", False))
    bad = engine.verify_render(items, stage)
    if bad:
        sys.exit("RENDER PROBLEMS:\n  " + "\n  ".join(bad))
    written = []
    for p in sorted(glob.glob(os.path.join(stage, "*.wav"))):
        dst = os.path.join(out, os.path.basename(p))
        shutil.copy2(p, dst)
        written.append(dst)
    return written


def cmd_build(a):
    with open(a.recipe, encoding="utf8") as f:
        recipe = json.load(f)
    written = run_build(recipe, a.out, a.engine, a.dry)
    if written:
        print("done -> %s" % os.path.abspath(a.out))


# ---------------------------------------------------------------- sound-design templates (compose)
TEMPLATE_DIRS = [os.path.join(ROOT, "recipes", "templates"), os.path.join(ROOT, "recipes", "custom")]


def list_templates():
    out = {}
    for d in TEMPLATE_DIRS:
        for p in sorted(glob.glob(os.path.join(d, "*.json"))):
            out[os.path.splitext(os.path.basename(p))[0]] = p
    return out


def load_template(name):
    if os.path.exists(name):
        path = name
    else:
        path = list_templates().get(name)
    if not path:
        sys.exit("unknown template %r. List them with: python tools/soundlab.py compose --list" % name)
    with open(path, encoding="utf8") as f:
        return json.load(f)


def load_feedback():
    p = os.path.join(ROOT, "recipes", "feedback.json")
    return json.load(open(p, encoding="utf8")) if os.path.exists(p) else {}


def layer_pool(lib, layer, k, fb=None):
    """Best k families for one template layer: [(family, [sound ids])]. Earlier queries win over later ones."""
    queries = layer["query"] if isinstance(layer["query"], list) else [layer["query"]]
    avoid = [x.lower() for x in layer.get("avoid", [])]
    fb = fb or {}
    bad = {x.lower() for x in fb.get("avoid", [])}
    good = {x.lower() for x in fb.get("prefer", [])}
    dmin, dmax = layer.get("dur", [0.0, 99.0])
    best = {}
    for qi, q in enumerate(queries):
        for score, fam, ids in lib.search(q, 60):
            if any(re.search(r"(?<![a-z])" + re.escape(x), fam.split("__", 1)[-1]) for x in avoid):
                continue
            durs = [lib.sounds[i]["dur"] for i in ids if lib.sounds[i].get("dur")]
            if durs and not (dmin <= statistics.median(durs) <= dmax):
                continue
            short = fam.split("__", 1)[-1]
            if any(not re.search(r"(?<![a-z])" + re.escape(x.lower()), short) for x in layer.get("require", [])):
                continue
            if short in bad:
                continue
            sc = score - 0.6 * qi + (3.0 if short in good else 0.0)
            if fam not in best or sc > best[fam][0]:
                best[fam] = (sc, ids)
    ranked = sorted(best.items(), key=lambda kv: (-kv[1][0], -len(kv[1][1]), kv[0]))
    kind = layer.get("kind")
    if kind:                                   # re-rank the best candidates by how well they measure like a `kind`
        import features
        rescored = []
        for fam, (sc, ids) in ranked[:30]:
            ft = features.features_of(lib.abs(ids[len(ids) // 2]), ROOT)
            nk = features.name_kind(lib.sounds[ids[0]]["name_tokens"])
            rescored.append((fam, (sc + features.kind_bonus(kind, ft) + (0.8 if nk == kind else 0.0), ids)))
        features.save_cache()
        ranked = sorted(rescored, key=lambda kv: (-kv[1][0], -len(kv[1][1]), kv[0])) + ranked[30:]
    top = ranked[:k]
    hi = max([sc for _, (sc, _) in top] or [1.0])
    lo = min([sc for _, (sc, _) in top] or [0.0])
    out = []
    for fam, (sc, ids) in top:
        out.append(Cand(fam, ids, candidate_parts(lib, layer, fam, ids, (sc - lo) / (hi - lo) if hi > lo else 1.0)))
    return out


# ---------------------------------------------------------------- candidate scoring (starting weights, to calibrate with feedback)
WEIGHTS = {"role": 30, "timbre": 25, "envelope": 15, "frequency": 15, "source": 10, "style": 5}


class Cand(tuple):
    """(family, ids) that also carries the measured score parts (0..1) of the family for its layer."""
    def __new__(cls, fam, ids, parts):
        o = super().__new__(cls, (fam, ids))
        o.parts = parts
        return o


def candidate_parts(lib, layer, fam, ids, timbre):
    """Static criteria for one family in one layer: role fit, timbre/texture (search match), envelope fit, source/material words."""
    import features
    ft = features.features_of(lib.abs(ids[len(ids) // 2]), ROOT)
    kind = layer.get("kind")
    role = 0.5 if not kind or not ft else min(1.0, max(0.0, (features.kind_bonus(kind, ft) + 1.5) / 4.5))
    env = 0.5
    if ft:
        dmin, dmax = layer.get("dur", [0.0, 99.0])
        env = 1.0 if dmin <= ft["dur"] <= dmax else 0.3
        if layer.get("role") in ("transient", "impact"):
            env = 0.5 * env + 0.5 * (1.0 if ft["attack_ms"] <= 30 else 0.2)
        elif layer.get("role") in ("tail", "debris"):
            env = 0.5 * env + 0.5 * (1.0 if ft["decay30_s"] >= 0.3 else 0.3)
    q = layer["query"] if isinstance(layer["query"], list) else [layer["query"]]
    want = {t for x in q for t in tokens(x)}
    have = set(lib.sounds[ids[0]]["name_tokens"])
    source = len(want & have) / float(len(want)) if want else 0.5
    return {"role": role, "timbre": timbre, "envelope": env, "source": min(1.0, source * 2.0), "ft": ft,
            "pack": lib.sounds[ids[0]]["pack"]}


def freq_complement(ft, others):
    """0..1: how different this layer's energy is (centroid in octaves, low/mid/high shares) from the layers already chosen."""
    if not ft or not others:
        return 0.5
    best = 1.0
    for o in others:
        if not o:
            continue
        octs = abs(np.log2(max(ft["centroid"], 50.0) / max(o["centroid"], 50.0)))
        a = np.array([ft["low"], 1 - ft["low"] - ft["high"], ft["high"]])
        b = np.array([o["low"], 1 - o["low"] - o["high"], o["high"]])
        best = min(best, 0.5 * min(octs / 1.5, 1.0) + 0.5 * float(np.abs(a - b).sum()) / 2.0)
    return best


def score_candidate(c, chosen):
    """Weighted 0..100 score of one candidate given the layers already chosen in this variation. -> (score, parts)."""
    p = c.parts
    parts = {"role": p["role"], "timbre": p["timbre"], "envelope": p["envelope"], "source": p["source"],
             "frequency": freq_complement(p["ft"], [x["ft"] for x in chosen]),
             "style": 0.5 if not chosen else (1.0 if p["pack"] == chosen[0]["pack"] else 0.0)}
    return sum(WEIGHTS[k] * parts[k] for k in WEIGHTS) / float(sum(WEIGHTS.values())) * 100.0, parts


def prune_optional(tpl, lib, k):
    """Drop layers marked "optional": true when the registered packs have nothing for them (the template still builds)."""
    if not any(L.get("optional") for L in tpl["layers"]):
        return tpl
    fb = load_feedback().get(tpl.get("event"), {})
    keep = [L for L in tpl["layers"] if not (L.get("optional") and not layer_pool(lib, L, 1, fb.get(L["role"])))]
    return dict(tpl, layers=keep)


def template_pools(lib, tpl, k):
    fb = load_feedback().get(tpl.get("event"), {})
    return [layer_pool(lib, L, k, fb.get(L["role"])) for L in tpl["layers"]]


DEFAULT_TAIL = {"time": 0.5}


def expand_template(tpl, lib, event, count, k, seed, tail=None, select="score"):
    """Template -> recipe dict: every variation uses different takes (and, when possible, different families)."""
    tpl = prune_optional(tpl, lib, k)
    pools = template_pools(lib, tpl, k)
    for L, pool in zip(tpl["layers"], pools):
        if not pool:
            sys.exit("template %r: nothing in your packs matches layer %r (queries: %s). "
                     "Add a pack that has it, or edit the template." % (tpl.get("event"), L.get("role"), L["query"]))
    rnd = random.Random(seed)
    used = [set() for _ in pools]
    used_fam = [set() for _ in pools]
    variations = []
    for v in range(count):
        layers = []
        chosen = []
        for li, (L, pool) in enumerate(zip(tpl["layers"], pools)):
            why = None
            if select == "score":                     # best weighted score; a family is reused only when the pool has no other
                fresh_c = [c for c in pool if c[0] not in used_fam[li]] or list(pool)
                scored = [(score_candidate(c, chosen), c) for c in fresh_c]
                (sc, why), cand = max(scored, key=lambda t: t[0][0])
                fam, ids = cand
                why = dict({k_: round(x, 2) for k_, x in why.items()}, score=round(sc, 1))
                chosen.append(cand.parts)
                used_fam[li].add(fam)
            else:
                fam, ids = pool[(v + li) % len(pool)]
            fresh = [i for i in ids if i not in used[li]] or ids
            sid = fresh[rnd.randrange(len(fresh))]
            used[li].add(sid)
            lay = {"file": lib.abs(sid), "_from": sid, "_why": why}
            for key in ("max", "fade", "rms", "db", "full", "sync"):
                if key in L:
                    lay[key] = L[key]
            lay["pitch"] = round(L.get("pitch", 0.0) + rnd.uniform(-1, 1) * L.get("pitch_jitter", 0.0), 3)
            lay["delay"] = 0.0 if li == 0 else round(max(0.0, L.get("delay", 0.0) + rnd.uniform(-1, 1) * L.get("delay_jitter", 0.0)), 3)
            layers.append(lay)
        variations.append({"layers": layers})
    return {"name": event, "peak_db": tpl.get("peak_db", -3.0), "match_rms": True,
            "tail": tail if tail is not None else tpl.get("tail", DEFAULT_TAIL), "variations": variations}


def render_solos(items, event, tpl, lib, recipe_sources, out_dir):
    """Write every layer of every variation as its own WAV (placed on the same timeline as the mix) + a meta json."""
    import engine
    solo_dir = os.path.join(out_dir, "_layers")
    os.makedirs(solo_dir, exist_ok=True)
    meta = {"event": event, "variations": []}
    for n in dict.fromkeys(it["name"] for it in items):
        num = int(n.rsplit("-", 1)[1])
        mine = [it for it in items if it["name"] == n]
        total = int(max(it["len"] + it["delay"] for it in mine) * engine.SR) + 8
        layers = []
        for it in mine:
            role = tpl["layers"][it["track"] - 1]["role"]
            a = engine._layer_audio(it)
            buf = np.zeros((total, 2), dtype=np.float32)
            o = int(it["delay"] * engine.SR)
            m = min(len(a), total - o)
            buf[o:o + m] = a[:m]
            fn = "%s_%02d_%s.wav" % (event, num, role)
            with wave.open(os.path.join(solo_dir, fn), "wb") as w:
                w.setnchannels(2); w.setsampwidth(2); w.setframerate(engine.SR)
                w.writeframes((np.clip(buf, -1, 1) * 32767.0).astype("<i2").tobytes())
            sid = recipe_sources[num - 1][it["track"] - 1]
            layers.append({"role": role, "file": "_layers/" + fn, "family": lib.sounds[sid]["family"].split("__", 1)[-1],
                           "source": os.path.basename(it["src"]), "delay": round(it["delay"], 3)})
        meta["variations"].append({"file": "%s_%02d.wav" % (event, num), "layers": layers})
    with open(os.path.join(solo_dir, event + ".json"), "w", encoding="utf8") as f:
        json.dump(meta, f, indent=1)


def write_gallery(folder):
    """folder/index.html: play every composed variation and each of its layers, mark layers you dislike, export feedback."""
    metas = []
    for p in sorted(glob.glob(os.path.join(folder, "_layers", "*.json"))):
        metas.append(json.load(open(p, encoding="utf8")))
    html = GALLERY_HTML.replace("__DATA__", json.dumps(metas))
    with open(os.path.join(folder, "index.html"), "w", encoding="utf8") as f:
        f.write(html)
    return os.path.join(folder, "index.html")


GALLERY_HTML = """<!doctype html><meta charset=utf-8><title>Compose preview</title>
<style>body{font:14px system-ui;margin:24px;background:#16181d;color:#e6e6e6}h2{margin:28px 0 6px}.v{border:1px solid #333;border-radius:8px;padding:10px;margin:8px 0;background:#1e2128}
.l{display:flex;align-items:center;gap:8px;margin:4px 0 4px 18px;font-size:13px;color:#b9c0cc}audio{height:30px}button{cursor:pointer;border:1px solid #555;background:#2a2f3a;color:#eee;border-radius:5px;padding:2px 8px}
button.on{background:#7a2b2b}button.good.on{background:#2b6a3a}pre{background:#0e1014;padding:10px;border-radius:6px;white-space:pre-wrap}.note{color:#8a93a3}</style>
<h1>Compose preview</h1><p class=note>Play the full mix and every layer. Mark a layer 👎 (avoid this sound) or 👍 (prefer it), then press
<b>Export feedback</b> and save the text as <code>recipes/feedback.json</code>; the next compose will respect it.</p>
<button onclick="exp()">Export feedback</button><pre id=out></pre><div id=root></div>
<script>const D=__DATA__;const fb=JSON.parse(localStorage.getItem('fb')||'{}');
function key(e,r,f){return e+'|'+r+'|'+f}
function mark(e,r,f,v,btn){const k=key(e,r,f);fb[k]=fb[k]===v?0:v;localStorage.setItem('fb',JSON.stringify(fb));render()}
function render(){const root=document.getElementById('root');root.innerHTML='';for(const m of D){const h=document.createElement('h2');h.textContent=m.event;root.appendChild(h);
for(const v of m.variations){const d=document.createElement('div');d.className='v';d.innerHTML='<b>'+v.file+'</b> <audio controls src="'+v.file+'"></audio>';
for(const l of v.layers){const k=key(m.event,l.role,l.family);const r=document.createElement('div');r.className='l';
r.innerHTML=l.role+' <audio controls src="'+l.file+'"></audio> '+l.family+' <button class="good '+(fb[k]===1?'on':'')+'">👍</button><button class="'+(fb[k]===-1?'on':'')+'">👎</button>';
const b=r.querySelectorAll('button');b[0].onclick=()=>mark(m.event,l.role,l.family,1);b[1].onclick=()=>mark(m.event,l.role,l.family,-1);d.appendChild(r)}
root.appendChild(d)}}}
function exp(){const o={};for(const k in fb){if(!fb[k])continue;const [e,r,f]=k.split('|');o[e]=o[e]||{};o[e][r]=o[e][r]||{avoid:[],prefer:[]};o[e][r][fb[k]===1?'prefer':'avoid'].push(f)}
document.getElementById('out').textContent=JSON.stringify(o,null,1)}
render()</script>"""


SYNONYMS = {
    "arrow_shot": "arrow bow shoot fire_arrow archer crossbow", "sword_swing": "swing slash melee attack sword whoosh",
    "sword_slash_hit": "sword_hit slash_hit melee_hit blade", "sword_clash": "clash parry sword_block",
    "punch_hit": "punch kick fist hit_player hurt_enemy", "heavy_weapon_hit": "hammer axe smash heavy",
    "shield_block": "block shield guard", "fireball_cast": "fireball fire_cast cast_fire flame", "fireball_impact": "fire_hit burn explode_fire",
    "frostbolt_cast": "frost ice_cast frostbolt freeze cast_ice", "frostbolt_impact": "ice_hit shatter_ice freeze_hit",
    "lightning_zap": "lightning zap shock electric", "lightning_strike": "thunder_strike bolt", "heal_cast": "heal healing regen restore cure",
    "buff_apply": "buff powerup power_up boost shield_up", "debuff_apply": "debuff curse slow weaken", "level_up": "levelup level_up rank_up",
    "quest_complete": "quest_complete victory win mission_complete achievement", "coin_pickup": "coin gold money cash pickup_coin",
    "item_pickup": "pickup collect loot item_get grab", "chest_open": "chest treasure open_chest loot_box", "potion_drink": "potion drink consume elixir",
    "feed": "feed eat food hunger pet_feed", "door_open_creaky": "door open_door gate", "jump": "jump leap hop", "land": "land landing ground_hit",
    "dash": "dash dodge roll sprint evade", "teleport": "teleport warp blink portal", "summon": "summon spawn conjure call_ally",
    "trap_trigger": "trap spike_trap snare", "explosion_big": "explosion explode bomb blast grenade", "crate_break": "crate barrel box_break destructible",
    "glass_break": "glass window_break shatter", "monster_death": "death die enemy_die kill dead", "monster_hurt": "hurt damage pain enemy_hit hit_react",
    "zombie_attack": "zombie bite claw monster_attack", "ui_confirm": "confirm click ok button select accept", "ui_error": "denied invalid cancel fail_ui",
    "upgrade_craft": "upgrade craft forge anvil enchant", "cannon_fire": "cannon artillery fire_cannon mortar", "slime_attack": "slime blob",
    "poison_cast": "poison toxic venom acid", "magic_projectile": "magic_bolt spell projectile orb missile", "water_splash_big": "splash water_hit dive",
    "rock_smash": "rock boulder stone_break rubble",
}
CODE_EXT = (".cs", ".gd", ".cpp", ".h", ".hpp", ".js", ".ts", ".tsx", ".jsx", ".py", ".lua", ".java", ".kt", ".gml", ".bp", ".json")


def split_words(ident):
    ident = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", ident)
    return [w for w in re.split(r"[^A-Za-z0-9]+", ident.lower()) if w]


def _read_wav_float(path):
    import engine
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "2", "-ar", str(engine.SR), "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).astype(np.float64)


def _write_wav16(path, x, sr):
    with wave.open(path, "wb") as w:
        w.setnchannels(x.shape[1]); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767.0).astype("<i2").tobytes())


FMOD_JS = """// Generated by soundlab fmod. Run in FMOD Studio: File > Scripts > (put this file in the project's Scripts folder), or
//   fmodstudiocl.exe -script <this file> <project.fspro>
var P = studio.project;
var EVENTS = __EVENTS__;
var LOG = [];
function log(s) { LOG.push(String(s)); }
function folderFor(name) {
    var parts = name.split("/"), cur = P.workspace.masterEventFolder, i, found, j;
    for (i = 0; i < parts.length; i++) {
        found = null;
        for (j = 0; j < cur.items.length; j++) if (cur.items[j].isOfType("EventFolder") && cur.items[j].name === parts[i]) found = cur.items[j];
        if (!found) { found = P.create("EventFolder"); found.name = parts[i]; found.folder = cur; }
        cur = found;
    }
    return cur;
}
function masterBank() {
    var b = P.workspace.masterBank; if (b) return b;
    var all = P.model.Bank.findInstances(); return all.length ? all[0] : null;
}
EVENTS.forEach(function (e) {
    var ev = P.create("Event");
    ev.name = e.name;
    ev.folder = folderFor(e.folder);
    var bank = masterBank();
    if (bank) ev.relationships.banks.add(bank);
    var track = ev.addGroupTrack();
    var multi = track.addSound(ev.timeline, "MultiSound", 0, e.length);
    // playlist mode stays at its default (Shuffle): never the same take twice in a row
    e.files.forEach(function (f) {
        var s = P.create("SingleSound");
        s.audioFile = P.importAudioFile(f);
        multi.relationships.sounds.add(s);
    });
    var vol = multi.addModulator("RandomizerModulator", "volume"); vol.amount = e.volume_db;
    var pit = multi.addModulator("RandomizerModulator", "pitch");  pit.amount = e.pitch_semitones;
    ev.timeline.isLooping = false;
    log("event:/" + e.folder + "/" + e.name + "  takes=" + e.files.length);
});
P.save();
var f = studio.system.getFile(__LOG__);
f.open(studio.system.openMode.WriteOnly); f.writeText(LOG.join("\\n")); f.close();
"""


def cmd_fmod(a):
    """Write an FMOD Studio script that creates one event per composed/exported sound (3+ takes, shuffle, random pitch/volume)."""
    groups = {}
    for p in sorted(glob.glob(os.path.join(a.folder, "*.wav"))):
        m = re.match(r"(.+)_(\d\d)\.wav$", os.path.basename(p))
        if m:
            groups.setdefault(m.group(1), []).append(os.path.abspath(p).replace("\\", "/"))
    if not groups:
        sys.exit("no <event>_NN.wav files in %s" % a.folder)
    events = []
    for name, files in groups.items():
        dur = 0.0
        for f in files:
            with wave.open(f, "rb") as w:
                dur = max(dur, w.getnframes() / float(w.getframerate()))
        events.append({"name": name, "folder": a.folder_name, "files": files, "length": round(dur + 0.05, 3),
                       "volume_db": a.volume_db, "pitch_semitones": a.pitch})
    js = FMOD_JS.replace("__EVENTS__", json.dumps(events, indent=1)).replace("__LOG__", json.dumps(a.log.replace("\\", "/")))
    with open(a.out, "w", encoding="utf8") as f:
        f.write(js)
    print("%d events -> %s" % (len(events), a.out))
    print("run: fmodstudiocl.exe -script %s <project.fspro>   (or copy it to the project's Scripts folder and run it from the Scripts menu)" % a.out)


UASSET_EXT = (".uasset", ".uexp", ".ubulk", ".uptnl")


def find_unreal():
    """UnrealEditor-Cmd (or UE4Editor-Cmd) of the newest installed engine: returns (exe, 'major.minor') or None."""
    cands = []
    env = os.environ.get("UE_ROOT")
    roots = [env] if env else []
    for base in (os.path.join(os.environ.get("ProgramFiles", "C:/Program Files"), "Epic Games"),
                 os.path.join(os.path.expanduser("~"), "Epic Games"), "D:/Epic Games", "/Users/Shared/Epic Games"):
        roots += sorted(glob.glob(os.path.join(base, "UE_*")))
    for r in roots:
        m = re.search(r"UE_(\d+)\.(\d+)", r)
        for exe in ("Engine/Binaries/Win64/UnrealEditor-Cmd.exe", "Engine/Binaries/Win64/UE4Editor-Cmd.exe",
                    "Engine/Binaries/Mac/UnrealEditor-Cmd", "Engine/Binaries/Linux/UnrealEditor-Cmd"):
            f = os.path.join(r, exe)
            if os.path.exists(f):
                ver = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
                cands.append((ver, f, "%d.%d" % ver))
    return max(cands)[1:] if cands else None


def folder_has_uassets_only(folder):
    uas = 0
    for dp, dn, fn in os.walk(folder):
        for f in fn:
            fl = f.lower()
            if fl.endswith((".wav", ".ogg", ".flac", ".mp3")):
                return False
            uas += fl.endswith(".uasset")
    return uas > 0


def cmd_unreal_export(a):
    """Fab / Unreal packs ship sounds as .uasset (SoundWave). Let Unreal itself export them to .wav, then register the result."""
    src = os.path.abspath(a.source)
    if src.lower().endswith(".uproject"):
        src = os.path.join(os.path.dirname(src), "Content")
    if not os.path.isdir(src):
        sys.exit("not a folder: " + src)
    found = find_unreal()
    if not found:
        sys.exit("Unreal Engine not found. Install it from the Epic launcher, or set UE_ROOT to e.g. C:/Program Files/Epic Games/UE_5.4")
    exe, ver = found
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    work = a.work or ("C:/soundbank_unreal_work" if os.name == "nt" else os.path.join(tempfile.gettempdir(), "soundbank_unreal_work"))
    if " " in work:
        sys.exit("--work must be a path without spaces (Unreal -script limitation)")
    shutil.rmtree(work, ignore_errors=True)
    dest = os.path.join(work, "Content", "Imported")
    n = 0
    for dp, dn, fn in os.walk(src):
        for f in fn:
            if f.lower().endswith(UASSET_EXT):
                rel = os.path.relpath(os.path.join(dp, f), src)
                d = os.path.join(dest, rel)
                os.makedirs(os.path.dirname(d), exist_ok=True)
                shutil.copy2(os.path.join(dp, f), d)
                n += f.lower().endswith(".uasset")
    if not n:
        sys.exit("no .uasset files under " + src)
    print("copied %d assets to a scratch project (your files are not modified)" % n)
    with open(os.path.join(work, "Scratch.uproject"), "w", encoding="utf8") as f:
        json.dump({"FileVersion": 3, "EngineAssociation": ver, "Category": "", "Description": "",
                   "Plugins": [{"Name": "PythonScriptPlugin", "Enabled": True}, {"Name": "EditorScriptingUtilities", "Enabled": True}]}, f)
    script = os.path.join(work, "export_wavs.py")
    shutil.copy2(os.path.join(ROOT, "engines", "unreal", "export_wavs.py"), script)
    env = dict(os.environ, SOUNDBANK_OUT=out)
    cmd = [exe, os.path.join(work, "Scratch.uproject"), "-run=pythonscript", "-script=" + script, "-unattended", "-nullrhi", "-nosplash", "-stdout", "-FullStdOutLogOutput"]
    print("running", os.path.basename(exe), "(first start can take a few minutes: shaders and assets load)")
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, errors="replace")
    log = r.stdout + r.stderr
    for line in log.splitlines():
        if "SOUNDBANK" in line:
            print("  " + line.split("LogPython:")[-1].strip())
    wavs = len(glob.glob(os.path.join(out, "*.wav")))
    shutil.rmtree(work, ignore_errors=True)
    if "SOUNDBANK EXPORT PASS" not in log:
        print("export did not fully succeed (%d wav written). Typical causes: assets saved with a newer Unreal version than %s, or the asset is not a SoundWave." % (wavs, ver))
        if wavs == 0:
            sys.exit(1)
    print("%d wav files in %s" % (wavs, out))
    print("next: python tools/soundlab.py pack add \"%s\"" % out)


AUDIO_EXT = (".wav", ".ogg", ".mp3", ".flac")


def download_locations():
    """Where purchased packs usually land on this computer: [(kind, folder)]. Only folders that exist are returned."""
    home = os.path.expanduser("~")
    appdata = os.environ.get("APPDATA", os.path.join(home, "AppData", "Roaming"))
    local = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
    prog = os.environ.get("ProgramData", "C:/ProgramData")
    cands = [("unity", os.path.join(appdata, "Unity", "Asset Store-5.x")),                       # Windows
             ("unity", os.path.join(home, "Library", "Unity", "Asset Store-5.x")),               # macOS
             ("unity", os.path.join(home, ".local", "share", "unity3d", "Asset Store-5.x")),     # Linux
             ("epic", os.path.join(prog, "Epic", "EpicGamesLauncher", "VaultCache")),
             ("epic", "C:/Program Files/Epic Games/Launcher/VaultCache"),
             ("epic", "C:/Program Files (x86)/Epic Games/Launcher/VaultCache"),
             ("epic", os.path.join(home, "Library", "Application Support", "Epic", "EpicGamesLauncher", "VaultCache")),
             # Fab pack added with "Create project" in the Epic launcher (Develop > Projects) lands here
             ("unreal", os.path.join(home, "Documents", "Unreal Projects")),
             ("unreal", os.path.join(home, "OneDrive", "Documents", "Unreal Projects")),
             ("unreal", os.path.join(home, "Library", "Unreal Projects"))]
    ini = os.path.join(local, "EpicGamesLauncher", "Saved", "Config", "Windows", "GameUserSettings.ini")
    if os.path.exists(ini):                                    # the user may have moved the vault cache
        for line in open(ini, encoding="utf8", errors="ignore"):
            m = re.match(r"\s*VaultCacheDirectories\s*=\s*(.+)", line, re.I)
            if m:
                cands += [("epic", x.strip().strip('"')) for x in re.split(r"[;,]", m.group(1)) if x.strip()]
    seen, out = set(), []
    for kind, d in cands:
        d = os.path.normpath(d)
        if os.path.isdir(d) and d.lower() not in seen:
            seen.add(d.lower())
            out.append((kind, d))
    return out


def audio_in_unitypackage(path):
    """[(tar member prefix, pathname inside the Unity project)] for audio assets of a .unitypackage."""
    import tarfile
    found = []
    with tarfile.open(path, "r:gz") as tf:
        for m in tf:
            if m.name.endswith("/pathname"):
                name = tf.extractfile(m).read().decode("utf8", "ignore").splitlines()[0]
                if name.lower().endswith(AUDIO_EXT):
                    found.append((m.name.rsplit("/", 1)[0], name))
    return found


def extract_unitypackage(path, out):
    import tarfile
    items = dict(audio_in_unitypackage(path))
    os.makedirs(out, exist_ok=True)
    n = 0
    used = set()
    with tarfile.open(path, "r:gz") as tf:
        for m in tf:
            if m.name.endswith("/asset") and m.name.rsplit("/", 1)[0] in items:
                base = os.path.basename(items[m.name.rsplit("/", 1)[0]])
                if base.lower() in used:
                    base = items[m.name.rsplit("/", 1)[0]].replace("/", "_")
                used.add(base.lower())
                with open(os.path.join(out, base), "wb") as f:
                    shutil.copyfileobj(tf.extractfile(m), f)
                n += 1
    return n


def cmd_find_packs(a):
    """Show where purchased Unity / Fab packs are stored on this computer."""
    locs = download_locations()
    if not locs:
        print("Nothing found at the usual places. Unity: <AppData>/Unity/Asset Store-5.x. Fab/Epic: Epic Games Launcher vault cache (Settings > Download Options > vault cache).")
        print("If you know the folder, use: python tools/soundlab.py import <folder or file>")
        return
    for kind, d in locs:
        if kind == "unity":
            pk = sorted(glob.glob(os.path.join(d, "**", "*.unitypackage"), recursive=True))
            print("[Unity Asset Store cache] %s  (%d packages)" % (d, len(pk)))
            for p in pk:
                audio = ""
                if a.scan:
                    try:
                        audio = "  audio files: %d" % len(audio_in_unitypackage(p))
                    except Exception:
                        audio = "  (unreadable)"
                print("   %s%s" % (p, audio))
        elif kind == "unreal":
            ups = sorted(glob.glob(os.path.join(d, "*", "*.uproject")))
            print("[Unreal projects (Epic launcher > Develop > Projects)] %s  (%d projects)" % (d, len(ups)))
            for u in ups:
                print("   " + u)
        else:
            subs = [x for x in sorted(os.listdir(d)) if os.path.isdir(os.path.join(d, x))]
            print("[Epic / Fab vault cache] %s  (%d items)" % (d, len(subs)))
            for x in subs:
                print("   " + os.path.join(d, x))
    print("\nImport one with: python tools/soundlab.py import <path>   (extracts/exports the audio and registers it)")


def cmd_import(a):
    """One command for any purchased pack: .unitypackage, .zip, Unreal/Fab folder or project, or a folder of audio."""
    src = os.path.abspath(a.source)
    name = slug(os.path.splitext(os.path.basename(src.rstrip("/\\")))[0])
    out = os.path.abspath(a.out) if a.out else os.path.join(os.path.expanduser("~"), "SoundBankPacks", name)
    if os.path.isfile(src) and src.lower().endswith(".unitypackage"):
        n = extract_unitypackage(src, out)
        if not n:
            sys.exit("no audio files inside this Unity package")
        print("extracted %d audio files -> %s" % (n, out))
    elif os.path.isfile(src) and src.lower().endswith(".zip"):
        import zipfile
        tmp = tempfile.mkdtemp(prefix="sb_zip_")
        try:
            with zipfile.ZipFile(src) as z:
                z.extractall(tmp)
            return _import_folder(tmp, out, a, name)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    elif src.lower().endswith(".uproject") or os.path.isdir(src):
        return _import_folder(src, out, a, name)
    else:
        sys.exit("unsupported: " + src)
    _register(out)


def _import_folder(folder, out, a, name):
    if folder.lower().endswith(".uproject"):
        folder = os.path.dirname(folder)
    has_audio = any(f.lower().endswith(AUDIO_EXT) for _, _, fs in os.walk(folder) for f in fs)
    unitypk = sorted(glob.glob(os.path.join(folder, "**", "*.unitypackage"), recursive=True))
    if has_audio and not folder_has_uassets_only(folder):
        print("folder already contains audio files, registering it as it is")
        return _register(folder)
    if unitypk:
        total = 0
        for p in unitypk:
            total += extract_unitypackage(p, out)
        print("extracted %d audio files from %d Unity packages -> %s" % (total, len(unitypk), out))
        return _register(out)
    if folder_has_uassets_only(folder):
        a2 = argparse.Namespace(source=folder, out=out, work=None)
        cmd_unreal_export(a2)
        return _register(out)
    sys.exit("no audio and no .uasset / .unitypackage found in " + folder)


def _register(folder):
    cfg = read_config()
    if folder not in cfg["packs"]:
        cfg["packs"].append(folder)
        write_config(cfg)
    print("registered; index: %d sounds in %d pack(s)" % (reindex(), len(cfg["packs"])))


def cmd_loopcheck(a):
    """Is a loop seamless? Compares the last and first 20 ms (level step and sample jump). --fix writes <name>_loop.wav with a crossfade."""
    import engine
    paths = [a.path] if os.path.isfile(a.path) else sorted(glob.glob(os.path.join(a.path, "*.wav")))
    bad = 0
    for p in paths:
        x = _read_wav_float(p)
        if len(x) < engine.SR:
            continue
        n = int(0.2 * engine.SR)
        head, tail = x[:n], x[-n:]
        rh, rt = np.sqrt(np.mean(head ** 2)) + 1e-9, np.sqrt(np.mean(tail ** 2)) + 1e-9
        step = 20 * np.log10(rh / rt)
        d = np.abs(np.diff(x[:n], axis=0)).mean() + 1e-6          # normal sample-to-sample movement near the start
        jump = float(np.abs(x[0] - x[-1]).max() / (6.0 * d + 0.002))
        ok = abs(step) < 4.0 and jump < 1.0
        bad += 0 if ok else 1
        print("%-44s level step %+5.1f dB  edge jump x%.2f  %s" % (os.path.basename(p), step, jump, "seamless" if ok else "CLICK/STEP"))
        if a.fix and not ok:
            xf = min(int(a.xfade * engine.SR), len(x) // 3)
            ramp = np.linspace(0.0, 1.0, xf)[:, None]
            body = x[:-xf].copy()
            body[:xf] = body[:xf] * ramp + x[-xf:] * (1.0 - ramp)       # tail fades into the start, loop point becomes continuous
            out = os.path.splitext(p)[0] + "_loop.wav"
            _write_wav16(out, body, engine.SR)
            print("   fixed ->", out)
    print("%d of %d files need work" % (bad, len(paths)))


def cmd_convert(a):
    """Convert a folder of WAVs for a game engine: --ogg, --mono, --lufs N (loudness), into --out."""
    os.makedirs(a.out, exist_ok=True)
    n = 0
    for p in sorted(glob.glob(os.path.join(a.folder, "*.wav"))):
        af = []
        if a.lufs is not None:
            af.append("loudnorm=I=%g:TP=-1.5:LRA=11" % a.lufs)
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", p]
        if af:
            cmd += ["-af", ",".join(af), "-ar", "48000"]
        if a.mono:
            cmd += ["-ac", "1"]
        ext = ".ogg" if a.ogg else ".wav"
        cmd += (["-c:a", "libvorbis", "-q:a", "5"] if a.ogg else ["-c:a", "pcm_s16le"])
        out = os.path.join(a.out, os.path.splitext(os.path.basename(p))[0] + ext)
        r = subprocess.run(cmd + [out], capture_output=True, text=True)
        if r.returncode:
            print("FAIL", os.path.basename(p), r.stderr.strip()[:120])
        else:
            n += 1
    print("converted %d files -> %s" % (n, a.out))


def cmd_gaps(a):
    """Which template layers are weakly served by the registered packs? Output doubles as a recording shopping list."""
    import features
    lib = Library()
    rows = []
    for name in sorted(list_templates()):
        tpl = load_template(name)
        for L in tpl["layers"]:
            pool = layer_pool(lib, L, 6)
            kind = L.get("kind")
            fits = 0
            for fam, ids in pool:
                ft = features.features_of(lib.abs(ids[len(ids) // 2]), ROOT)
                if not kind or features.kind_bonus(kind, ft) >= 1.0:
                    fits += 1
            features.save_cache()
            if len(pool) < 3 or fits < 2:
                rows.append((name, L["role"], kind or "-", len(pool), fits, (L["query"] if isinstance(L["query"], list) else [L["query"]])[0]))
    if not rows:
        print("every template layer has at least 2 well-fitting families")
        return
    print("%-20s %-12s %-8s %-6s %-5s %s" % ("template", "layer", "kind", "found", "fit", "main query"))
    for r in rows:
        print("%-20s %-12s %-8s %-6d %-5d %s" % r)
    print("\n%d weak layers. 'fit' = families whose measured features match the layer kind." % len(rows))


def cmd_suggest(a):
    """Scan a game project for event-like identifiers and map them to compose templates (a starting list, not a verdict)."""
    keys = {}
    for name in list_templates():
        for phrase in (name + " " + SYNONYMS.get(name, "")).split():
            keys.setdefault(phrase, set()).add(name)
    hits = {}
    skip = {"node_modules", "library", "intermediate", "binaries", "saved", ".git", ".godot", "obj", "build", "temp", "x64"}
    for root, dirs, files in os.walk(a.game):
        dirs[:] = [d for d in dirs if d.lower() not in skip]
        for fn in files:
            if not fn.lower().endswith(CODE_EXT):
                continue
            path = os.path.join(root, fn)
            try:
                lines = open(path, encoding="utf8", errors="ignore").read().splitlines()
            except OSError:
                continue
            for ln, line in enumerate(lines, 1):
                for ident in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", line):
                    words = split_words(ident)
                    if not words:
                        continue
                    for i in range(len(words)):
                        for j in (3, 2, 1):
                            ph = "_".join(words[i:i + j])
                            if len(words[i:i + j]) == j and ph in keys and (j > 1 or len(ph) >= 4):
                                for tname in keys[ph]:
                                    h = hits.setdefault(tname, {"idents": {}, "where": None})
                                    h["idents"][ident] = h["idents"].get(ident, 0) + 1
                                    h["where"] = h["where"] or "%s:%d" % (os.path.relpath(path, a.game), ln)
    if not hits:
        print("no event-like identifiers found; read the game code and list the events by hand")
        return
    print("%-20s %-34s %s" % ("template", "identifiers found", "first seen"))
    for tname, h in sorted(hits.items(), key=lambda kv: -sum(kv[1]["idents"].values())):
        ids = ", ".join(sorted(h["idents"], key=lambda k: -h["idents"][k])[:3])
        print("%-20s %-34s %s" % (tname, ids[:34], h["where"]))
    print("\nThese are guesses from names only. Check each one in the code, then: compose <template> --as <your_event_name> --out <audio folder>")


def cmd_gallery(a):
    print(write_gallery(os.path.abspath(a.folder)))


def qa_report(final, items, tpl, lib, recipe_sources, event):
    """Measured checks on composed files (no listening): peak, clipping, mono-sum loss, abrupt end, repeated source. -> manifest dict."""
    import engine
    man = {"event": event, "variations": []}
    for n in dict.fromkeys(it["name"] for it in items):
        num = int(n.rsplit("-", 1)[1])
        path = [p for p in final if p.endswith("_%02d.wav" % num)][0]
        with wave.open(path, "rb") as w:
            ch, nf, sr = w.getnchannels(), w.getnframes(), w.getframerate()
            x = np.frombuffer(w.readframes(nf), dtype="<i2").astype(np.float32).reshape(-1, ch) / 32768.0
        peak = float(np.max(np.abs(x))) + 1e-9
        rms = lambda v: float(np.sqrt(np.mean(v ** 2))) + 1e-9
        mono_loss = 0.0
        if ch == 2:                                  # level lost when L+R are summed: phase cancellation between layers
            mono_loss = round(20 * np.log10(rms((x[:, 0] + x[:, 1]) / 2.0) / rms(x)), 1)
        tail = x[-int(0.01 * sr):]
        end_db = round(20 * np.log10(float(np.max(np.abs(tail))) / peak), 1) if len(tail) else 0.0
        warns = []
        if int(np.sum(np.abs(x) >= 0.999)):
            warns.append("clipping")
        if mono_loss < -3.0:
            warns.append("mono sum loses %.1f dB (phase cancellation between layers?)" % -mono_loss)
        if end_db > -40:
            warns.append("ends abruptly (last 10 ms only %.0f dB below peak)" % -end_db)
        mine = [it for it in items if it["name"] == n]
        srcs = [it["src"] for it in mine]
        if len(set(srcs)) < len(srcs):
            warns.append("the same source file is used by two layers (comb-filter risk)")
        layers = [{"role": tpl["layers"][it["track"] - 1]["role"], "family": lib.sounds[recipe_sources[num - 1][it["track"] - 1]]["family"].split("__", 1)[-1],
                   "source": os.path.basename(it["src"]), "delay_s": round(it["delay"], 3), "pitch_st": it["pitch"],
                   "target_db": round(it["target"], 1)} for it in mine]
        man["variations"].append({"file": os.path.basename(path), "duration_s": round(nf / sr, 2), "peak_db": round(20 * np.log10(peak), 1),
                                  "mono_loss_db": mono_loss, "end_db": end_db, "layers": layers, "warnings": warns,
                                  "verified_by_ear": False})
        print("   qa %-28s %s" % (os.path.basename(path), "; ".join(warns) if warns else "ok (measured: peak, clipping, mono sum, end)"))
    return man


def cmd_compose(a):
    if a.list:
        for name, p in list_templates().items():
            t = json.load(open(p, encoding="utf8"))
            print("%-24s %-44s %s" % (name, " + ".join(L["role"] for L in t["layers"]), t.get("description", "")[:70]))
        return
    if not a.template:
        sys.exit("template name required (or --list)")
    tpl = load_template(a.template)
    lib = Library()
    tpl = prune_optional(tpl, lib, a.k)
    event = a.event or tpl.get("event") or a.template
    tail = None
    if a.tail is not None:
        tail = {"time": a.tail}
        if a.wet is not None:
            tail["wet"] = a.wet
    elif a.wet is not None:
        tail = dict(tpl.get("tail", DEFAULT_TAIL), wet=a.wet)
    recipe = expand_template(tpl, lib, event, a.count, a.k, a.seed, tail, a.select)
    for i, var in enumerate(recipe["variations"], 1):
        print("variation %d: %s" % (i, "  +  ".join("%s(%s)" % (L["role"], lay["_from"].split("__", 1)[-1])
                                                   for L, lay in zip(tpl["layers"], var["layers"]))))
    recipe_sources = [[lay["_from"] for lay in var["layers"]] for var in recipe["variations"]]
    recipe_why = [[lay.get("_why") for lay in var["layers"]] for var in recipe["variations"]]
    if a.explain:
        for i, var in enumerate(recipe_why, 1):
            for L, w in zip(tpl["layers"], var):
                if w:
                    print("   v%d %-11s score %5.1f  role %.2f timbre %.2f envelope %.2f frequency %.2f source %.2f style %.2f" % (
                        i, L["role"], w["score"], w["role"], w["timbre"], w["envelope"], w["frequency"], w["source"], w["style"]))
    for var in recipe["variations"]:
        for lay in var["layers"]:
            lay.pop("_from", None)
            lay.pop("_why", None)
    if a.save_recipe:
        with open(a.save_recipe, "w", encoding="utf8") as f:
            json.dump(recipe, f, indent=1)
    written = run_build(recipe, a.out or "out", a.engine, a.dry)
    final = []
    for p in written:                      # <event>-001.wav -> <event>_01.wav (the naming the game engines expect)
        m = re.match(r"(.*)-(\d{3})\.wav$", os.path.basename(p))
        dst = os.path.join(os.path.dirname(p), "%s_%02d.wav" % (m.group(1), int(m.group(2))))
        os.replace(p, dst)
        final.append(dst)
    for p in final:
        print(p)
    if final:
        man = qa_report(final, run_build.last_items, tpl, lib, recipe_sources, event)
        for v, wl in zip(man["variations"], recipe_why):
            for ly, w in zip(v["layers"], wl):
                ly["score"] = w
        if a.manifest:
            mp = os.path.join(os.path.dirname(final[0]), event + "_manifest.json")
            with open(mp, "w", encoding="utf8") as f:
                json.dump(man, f, indent=1)
            print("manifest:", mp)
    if a.preview and final:
        import engine
        render_solos(run_build.last_items, event, tpl, lib, recipe_sources, os.path.dirname(final[0]))
        print("preview:", write_gallery(os.path.dirname(final[0])))


def cmd_capacity(a):
    lib = Library()
    names = list_templates() if a.template in (None, "all") else {a.template: None}
    total_combos, built, rows = 0, 0, []
    for name in names:
        tpl = prune_optional(load_template(name), lib, a.k)
        pools = template_pools(lib, tpl, a.k)
        if all(pools):
            takes = [sum(len(ids) for _, ids in p) for p in pools]
            combos = 1
            for t in takes:
                combos *= t
            built += 1
            total_combos += combos
            rows.append((name, "ok", combos, " x ".join(str(t) for t in takes)))
        else:
            miss = ", ".join(L["role"] for L, p in zip(tpl["layers"], pools) if not p)
            rows.append((name, "MISSING " + miss, 0, ""))
    print("%-26s %-22s %12s   %s" % ("template", "status", "combinations", "takes per layer (top %d families each)" % a.k))
    for r in rows:
        print("%-26s %-22s %12s   %s" % (r[0], r[1][:22], format(r[2], ",") if r[2] else "-", r[3]))
    print("\n%d/%d templates buildable; %s distinct source combinations in total "
          "(each combination can also be re-pitched/re-timed with --seed)" % (built, len(rows), format(total_combos, ",")))


def cmd_doctor(a):
    import engine
    print("python  :", sys.version.split()[0])
    try:
        import numpy
        print("numpy   :", numpy.__version__)
    except ImportError:
        print("numpy   : MISSING (pip install numpy)")
    print("ffmpeg  :", engine.find_ffmpeg() or "MISSING (required)")
    print("REAPER  :", engine.find_reaper() or "not found (ffmpeg fallback will be used)")
    packs = read_config()["packs"]
    print("packs   :", ("%d registered" % len(packs)) if packs else "none - run: pack add \"<folder>\"")


def main():
    sys.path.insert(0, HERE)
    ap = argparse.ArgumentParser(prog="soundlab")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("pack"); s.add_argument("action", choices=["add", "list", "remove"]); s.add_argument("folder", nargs="?"); s.set_defaults(fn=cmd_pack)
    s = sub.add_parser("reindex"); s.set_defaults(fn=cmd_reindex)
    s = sub.add_parser("pack-manifest"); s.add_argument("folder"); s.add_argument("--exclude", nargs="*"); s.add_argument("--pack-id"); s.set_defaults(fn=cmd_pack_manifest)
    s = sub.add_parser("search"); s.add_argument("query"); s.add_argument("-n", type=int, default=10); s.add_argument("--pack"); s.set_defaults(fn=cmd_search)
    s = sub.add_parser("info"); s.add_argument("id"); s.set_defaults(fn=cmd_info)
    s = sub.add_parser("export"); s.add_argument("family"); s.add_argument("--as", dest="event", required=True)
    s.add_argument("--out", required=True); s.add_argument("--count", type=int, default=3); s.set_defaults(fn=cmd_export)
    s = sub.add_parser("build"); s.add_argument("recipe"); s.add_argument("--out", default="out")
    s.add_argument("--engine", choices=["auto", "reaper", "ffmpeg"], default="auto"); s.add_argument("--dry", action="store_true"); s.set_defaults(fn=cmd_build)
    s = sub.add_parser("compose"); s.add_argument("template", nargs="?"); s.add_argument("--list", action="store_true")
    s.add_argument("--as", dest="event"); s.add_argument("--out"); s.add_argument("--count", type=int, default=3)
    s.add_argument("--k", type=int, default=3, help="candidate families per layer"); s.add_argument("--seed", type=int, default=1)
    s.add_argument("--engine", choices=["auto", "reaper", "ffmpeg"], default="auto"); s.add_argument("--dry", action="store_true")
    s.add_argument("--tail", type=float, help="tail length in seconds (0 = none); default comes from the template")
    s.add_argument("--wet", type=float, help="optional: also add reverb at this level in dB (off by default)")
    s.add_argument("--preview", action="store_true", help="also write each layer as a WAV and an index.html to listen and give feedback")
    s.add_argument("--select", choices=["score", "rotate"], default="score", help="score = weighted candidate scoring (default); rotate = old order")
    s.add_argument("--explain", action="store_true", help="print the score parts of every chosen layer")
    s.add_argument("--manifest", action="store_true", help="write <event>_manifest.json: layers, sources, delays, measured QA (traceability)")
    s.add_argument("--save-recipe"); s.set_defaults(fn=cmd_compose)
    s = sub.add_parser("gallery"); s.add_argument("folder"); s.set_defaults(fn=cmd_gallery)
    s = sub.add_parser("fmod", help="write an FMOD Studio script that creates events from a folder of <event>_NN.wav")
    s.add_argument("folder"); s.add_argument("--out", required=True); s.add_argument("--folder-name", default="SoundBank")
    s.add_argument("--volume-db", type=float, default=1.0); s.add_argument("--pitch", type=float, default=0.5, help="random pitch +- semitones (0.5 = about 3 percent)")
    s.add_argument("--log", default="fmod_script_log.txt"); s.set_defaults(fn=cmd_fmod)
    s = sub.add_parser("unreal-export", help="export SoundWave .uasset files (Fab/Unreal packs) to .wav through the installed Unreal Engine")
    s.add_argument("source", help="folder with .uasset files, a project Content folder, or a .uproject"); s.add_argument("--out", required=True)
    s.add_argument("--work", help="scratch folder without spaces"); s.set_defaults(fn=cmd_unreal_export)
    s = sub.add_parser("find-packs", help="show where purchased Unity / Fab packs are stored on this computer")
    s.add_argument("--scan", action="store_true", help="also count audio files inside each .unitypackage"); s.set_defaults(fn=cmd_find_packs)
    s = sub.add_parser("import", help="import a purchased pack (.unitypackage, .zip, Fab/Unreal folder or .uproject, audio folder) and register it")
    s.add_argument("source"); s.add_argument("--out", help="where to put the audio (default: ~/SoundBankPacks/<name>)"); s.set_defaults(fn=cmd_import)
    s = sub.add_parser("loopcheck", help="check (and with --fix repair) seamless loops"); s.add_argument("path"); s.add_argument("--fix", action="store_true"); s.add_argument("--xfade", type=float, default=0.5); s.set_defaults(fn=cmd_loopcheck)
    s = sub.add_parser("convert", help="convert WAVs: --ogg --mono --lufs -16"); s.add_argument("folder"); s.add_argument("--out", required=True); s.add_argument("--ogg", action="store_true"); s.add_argument("--mono", action="store_true"); s.add_argument("--lufs", type=float); s.set_defaults(fn=cmd_convert)
    s = sub.add_parser("gaps", help="list template layers the registered packs serve poorly"); s.set_defaults(fn=cmd_gaps)
    s = sub.add_parser("suggest", help="scan a game project and map its events to compose templates"); s.add_argument("game"); s.set_defaults(fn=cmd_suggest)
    s = sub.add_parser("capacity"); s.add_argument("template", nargs="?"); s.add_argument("--k", type=int, default=3); s.set_defaults(fn=cmd_capacity)
    s = sub.add_parser("doctor"); s.set_defaults(fn=cmd_doctor)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
