"""Universal Category System (UCS 8.2.1) helpers: category list, name -> CatID classifier, UCS file names.

  python tools/ucs.py find "sword hit"                  best CatIDs for some words
  python tools/ucs.py show WEAPSwrd                     one category
  python tools/ucs.py rename <folder> --out <new folder> [--creator LegroSFX] [--mapping map.csv] [--dry]
        copies every audio file as CatID_FXName_CreatorID_SourceID.wav (originals stay untouched) and writes a mapping CSV
  python tools/ucs.py parse "WEAPSwrd_Sword Hit Metal 01_LegroSFX_Combat.wav"

File name format: CatID[-UserCategory]_[VendorCategory-]FXName_CreatorID_SourceID[_UserData].wav (UCS 8.2.1).
Classification is rule + keyword based on the file NAME (nothing is listened to): check `needs_review` in the mapping CSV.
"""
import argparse
import csv
import math
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LIST = os.path.join(ROOT, "recipes", "knowledge", "ucs-8.2.1.csv")
OVERRIDES = os.path.join(ROOT, "recipes", "knowledge", "ucs_rules.csv")   # user/author rules: words -> CatID (win over the keyword scorer)
AUDIO_EXT = (".wav", ".ogg", ".flac", ".mp3")
STOPWORDS = {"the", "and", "of", "a", "an", "to", "in", "on", "with", "for", "from", "by", "or", "at", "is", "it", "sound", "sounds", "sfx",
             "effect", "effects", "pack", "game", "loop", "loops", "short", "long", "big", "small", "single", "double", "multi", "alt"}

ACRONYMS = {"ui", "rpg", "npc", "vo", "tv", "fx", "hvac", "xp", "dj", "atv", "3d", "2d"}
_cache = {}


def stem(w):
    w = w.lower()
    for suf, rep in (("ies", "y"), ("ing", ""), ("es", ""), ("s", "")):
        if len(w) > 4 and w.endswith(suf) and not w.endswith("ss"):
            return w[: -len(suf)] + rep
    return w


def words(s):
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)
    return [stem(t) for t in re.split(r"[^a-zA-Z]+", s) if len(t) > 1]


def load():
    if "cats" in _cache:
        return _cache["cats"]
    cats = {}
    with open(LIST, encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            cats[r["catid"]] = r
    docs, df = {}, {}
    for cid, r in cats.items():
        d = {}
        def add(ws, w):
            for x in ws:
                if x not in STOPWORDS and d.get(x, 0) < w:
                    d[x] = w
        add(words(r["explanation"]), 0.5)
        for syn in r["synonyms"].split(","):
            add(words(syn), 1.5 if len(words(syn)) == 1 else 1.0)
        add(words(r["category"]), 2.0)
        add(words(r["subcategory"]), 5.0)
        docs[cid] = d
        for x in d:
            df[x] = df.get(x, 0) + 1
    n = float(len(cats))
    _cache["cats"], _cache["docs"] = cats, docs
    _cache["idf"] = {x: math.log(n / c) for x, c in df.items()}
    rules = []
    if os.path.exists(OVERRIDES):
        with open(OVERRIDES, encoding="utf8", newline="") as f:
            for r in csv.DictReader(r for r in f if not r.startswith("#")):
                need = {w for w in words(r["words"]) if w not in STOPWORDS}      # file names are matched without stop words
                if need:
                    rules.append((need, set(words(r.get("not", "") or "")), r["catid"].strip()))
    rules.sort(key=lambda t: (-len(t[0]), t[2].endswith("*")))   # the most specific rule (most words) wins; exact before group
    for _, _, cid in rules:
        if cid.rstrip("*") not in cats and not (cid.endswith("*") and any(c.startswith(cid[:-1]) for c in cats)):
            sys.exit("ucs_rules.csv: unknown CatID %s" % cid)
    _cache["rules"] = rules
    return cats


def classify(text, extra=""):
    """-> (catid, score, [(catid, score) runners-up], how). `text` = file or family name, `extra` = weak context (pack name)."""
    cats = load()
    toks = [t for t in words(text) if t not in STOPWORDS]
    tset = set(toks)
    prefix = None
    for need, notw, cid in _cache["rules"]:
        if need <= tset and not (notw & tset):
            if cid.endswith("*"):               # "AMB*": only score the CatIDs of that group (keeps the first such rule)
                prefix = prefix or cid[:-1]
                continue
            return cid, 99.0, [], "rule"
    docs, idf = _cache["docs"], _cache["idf"]
    ctx = [t for t in words(extra) if t not in STOPWORDS]
    scored = []
    for cid, d in docs.items():
        if prefix and not cid.startswith(prefix):
            continue
        s = 0.0
        hit = 0
        for t in toks:
            if t in d:
                s += d[t] * idf.get(t, 1.0)
                hit += 1
        for t in ctx:
            if t in d:
                s += 0.15 * d[t] * idf.get(t, 1.0)
        if hit > 1:
            s *= 1.0 + 0.25 * (hit - 1)
        if s > 0:
            scored.append((s, cid))
    if not scored or (prefix and max(scored)[0] < 4.0):
        if prefix:
            for c in (prefix + "Misc", prefix):
                if c in cats:
                    return c, 9.0, [], "group"
        return None, 0.0, [], "none"
    scored.sort(key=lambda t: (-t[0], t[1]))
    (s0, c0) = scored[0]
    runners = [(c, round(s, 1)) for s, c in scored[1:4]]
    return c0, round(s0, 1), runners, "score"


def misc_of(catid):
    """The MISC subcategory of the same category (a safe UCS CatID when no subcategory fits), or the CatID itself."""
    cats = load()
    cat = cats[catid]["category"]
    for cid, r in cats.items():
        if r["category"] == cat and r["subcategory"] == "MISC":
            return cid
    return catid


# ---------------------------------------------------------------- names
def fx_name(family, num=None):
    """Title Case words, no underscores (UCS fields are separated by _), optional take number."""
    ws = [w for w in re.split(r"[\s_\-]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", family)) if w and not w.isdigit()]
    out = " ".join(w if w.isupper() and len(w) > 1 else (w.upper() if w.lower() in ACRONYMS else w.capitalize()) for w in ws)
    out = re.sub(r'[\\/:*?"<>|]', "", out)
    return out + (" %02d" % num if num is not None else "")


def clean_field(s):
    return re.sub(r"[_\\/:*?\"<>|]", "", re.sub(r"\s+", " ", s)).strip().replace(" ", "")


PARSE = re.compile(r"^(?P<cat>[A-Z][A-Za-z]{2,})(?:-(?P<user>[^_]+))?_(?:(?P<vendor>[^_-]+)-)?(?P<fx>[^_]+)_(?P<creator>[^_]+)_(?P<source>[^_]+)(?:_(?P<data>.+))?$")


def parse(stem_):
    """UCS file stem -> dict(catid, user, vendor, fx, creator, source, data) when the first field is a known CatID, else None."""
    m = PARSE.match(os.path.splitext(stem_)[0])
    if not m:
        return None
    d = m.groupdict()
    cats = load()
    if d["cat"] not in cats:
        return None
    d["catid"] = d.pop("cat")
    return d


# ---------------------------------------------------------------- commands
def cmd_find(a):
    cid, sc, runners, how = classify(a.text)
    if not cid:
        print("no match")
        return
    r = load()[cid]
    print("%s  %s / %s   (%s, score %s)" % (cid, r["category"], r["subcategory"], how, sc))
    for c, s in runners:
        print("   also %-10s %s / %s  %s" % (c, _cache["cats"][c]["category"], _cache["cats"][c]["subcategory"], s))


def cmd_show(a):
    r = load().get(a.catid)
    if not r:
        sys.exit("unknown CatID")
    for k in ("catid", "category", "subcategory", "catshort", "explanation", "synonyms"):
        print("%-12s %s" % (k, r[k]))


def cmd_parse(a):
    print(parse(a.name) or "not a UCS name")


def family_key(stem_):
    f = stem_
    for _ in range(3):
        f2 = re.sub(r"[\s_\-]*\d+$", "", f)
        if f2 == f or not f2:
            break
        f = f2
    return f


def cmd_rename(a):
    load()
    src = os.path.abspath(a.folder)
    mapping_in = {}
    if a.source_csv:                                   # optional: original pack per file (LegroSFX_mapping.csv: new_name, source_pack)
        with open(a.source_csv, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                mapping_in[r["new_name"].lower()] = r["source_pack"]
    files = []
    for dp, dn, fn in os.walk(src):
        dn[:] = sorted(d for d in dn if not d.startswith("."))
        for f in sorted(fn):
            if f.lower().endswith(AUDIO_EXT):
                files.append(os.path.join(dp, f))
    fams = {}
    for p in files:
        stem_ = os.path.splitext(os.path.basename(p))[0]
        fams.setdefault(family_key(stem_), []).append(p)
    rows, used = [], set()
    cls = {}
    for fam, ps in sorted(fams.items()):
        pack = mapping_in.get(os.path.basename(ps[0]).lower(), os.path.basename(src))
        cid, sc, runners, how = classify(fam, pack)
        cls[fam] = (cid, sc, runners, how, pack)
    for fam, ps in sorted(fams.items()):
        cid, sc, runners, how, pack = cls[fam]
        review = how != "rule" and sc < a.min_score
        if not cid:
            cid, review = a.fallback, True
        elif review:                                  # weak match: stay inside the best category but use its MISC subcategory
            cid = misc_of(cid)
        source = clean_field(re.sub(r"\b(sound|pack|effects?|game)\b", "", pack, flags=re.I)) or "Pack"
        for i, p in enumerate(sorted(ps), 1):
            name = "%s_%s_%s_%s.wav" % (cid, fx_name(fam, i if len(ps) > 1 else None), clean_field(a.creator), source)
            n = 2
            while name.lower() in used:
                name = "%s_%s_%s_%s.wav" % (cid, fx_name(fam, 100 * n + i), clean_field(a.creator), source)
                n += 1
            used.add(name.lower())
            rows.append({"old_name": os.path.relpath(p, src).replace("\\", "/"), "new_name": name, "catid": cid,
                         "category": load()[cid]["category"], "subcategory": load()[cid]["subcategory"], "how": how, "score": sc,
                         "needs_review": "yes" if review else "", "alternatives": " ".join(c for c, _ in runners),
                         "source_pack": pack})
    csv_path = a.mapping or os.path.join(os.path.dirname(os.path.abspath(a.out)), os.path.basename(a.out.rstrip("/\\")) + "_mapping.csv")
    os.makedirs(os.path.dirname(csv_path) or ".", exist_ok=True)
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    nrev = sum(1 for r in rows if r["needs_review"])
    print("%d files, %d families, %d CatIDs used, %d files need review" % (len(rows), len(fams), len({r["catid"] for r in rows}), nrev))
    print("mapping:", csv_path)
    if a.dry:
        return
    os.makedirs(a.out, exist_ok=True)
    for r in rows:
        shutil.copy2(os.path.join(src, r["old_name"]), os.path.join(a.out, r["new_name"]))
    print("copied to", os.path.abspath(a.out))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("find"); s.add_argument("text"); s.set_defaults(fn=cmd_find)
    s = sub.add_parser("show"); s.add_argument("catid"); s.set_defaults(fn=cmd_show)
    s = sub.add_parser("parse"); s.add_argument("name"); s.set_defaults(fn=cmd_parse)
    s = sub.add_parser("rename"); s.add_argument("folder"); s.add_argument("--out", required=True)
    s.add_argument("--creator", default="LegroSFX"); s.add_argument("--mapping"); s.add_argument("--source-csv")
    s.add_argument("--min-score", type=float, default=8.0, help="below this score a family is marked needs_review")
    s.add_argument("--fallback", default="DSGNMisc", help="CatID when nothing matches"); s.add_argument("--dry", action="store_true")
    s.set_defaults(fn=cmd_rename)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
