"""Sound-design knowledge for the agent: which layers make which game sound.

Reads recipes/knowledge/sound_map.json (roles, materials, elements, sizes, 136 common game events) and turns an event into a
compose template, so a sound that has no shipped template can still be designed by role instead of guessed.

  python tools/sound_map.py list [--category magic]           events by category (* = has a shipped template)
  python tools/sound_map.py find "rocket launch"              best matching events for a game event name
  python tools/sound_map.py show gunshot_pistol               layers, timing, levels and notes of one event
  python tools/sound_map.py roles | materials | elements | sizes
  python tools/sound_map.py draft bullet_impact --material metal --size small --as bullet_hit_metal
        writes recipes/custom/bullet_hit_metal.json; then: soundlab.py capacity bullet_hit_metal / compose bullet_hit_metal --dry
  python tools/sound_map.py lint                              checks the knowledge file
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP = os.path.join(ROOT, "recipes", "knowledge", "sound_map.json")
CUSTOM = os.path.join(ROOT, "recipes", "custom")
KINDS = {"whoosh", "impact", "body", "foley", "tonal"}
NON_MAGIC_AVOID = ["fire", "ice", "frost", "magic", "holy", "dark", "poison", "lightning", "electric", "slime", "ui_", "druid",
                   "priest", "shadow", "paladin", "retro"]
MAX_BY_ROLE = {"anticipation": 0.6, "whoosh": 0.5, "transient": 0.4, "body": 0.8, "sub": 1.0, "mech": 0.6, "foley": 0.4,
               "debris": 1.2, "tail": 1.2, "sweetener": 1.0, "vocal": 1.5, "loop": 4.0}
DUR_BY_KIND = {"whoosh": [0.1, 4.0], "impact": [0.05, 3.0], "body": [0.2, 8.0], "foley": [0.05, 4.0], "tonal": [0.1, 6.0]}


def load():
    with open(MAP, encoding="utf8") as f:
        return json.load(f)


def words(s):
    return [w for w in re.split(r"[^a-z0-9]+", s.lower().replace("-", " ")) if w]


def find(km, text, n=5):
    """Rank events by word overlap with id + aliases (an exact id or alias wins)."""
    q = text.lower().strip().replace(" ", "_")
    for e in km["events"]:
        if q == e["id"] or text.lower().strip() in e["aliases"]:
            return [(99.0, e)]
    qw = set(words(text))
    if not qw:
        return []
    out = []
    for e in km["events"]:
        best = 0.0
        for name in [e["id"]] + e["aliases"]:
            nw = set(words(name))
            hit = len(qw & nw) + 0.5 * len({w for w in qw for x in nw if len(w) > 3 and (w in x or x in w)} - (qw & nw))
            best = max(best, hit / (len(nw) ** 0.5 + 0.5))
        if best > 0:
            out.append((round(best, 2), e))
    out.sort(key=lambda t: -t[0])
    return out[:n]


def resolve(km, name):
    r = find(km, name, 1)
    if not r:
        sys.exit("no event matches %r. Try: python tools/sound_map.py find \"%s\"" % (name, name))
    return r[0][1]


def queries_for(km, layer, material, element):
    q = list(layer["query"])
    m = layer.get("material")
    if m and material:
        mat = km["materials"].get(material)
        if not mat:
            sys.exit("unknown material %r (see: sound_map.py materials)" % material)
        key = "query" if m is True else m
        q = mat.get(key, []) + q
    el = layer.get("element")
    if el and element:
        ed = km["elements"].get(element)
        if not ed:
            sys.exit("unknown element %r (see: sound_map.py elements)" % element)
        q = [element + " " + x if element not in x else x for x in ed.get(el, [])] + q
    seen, out = set(), []
    for x in q:
        if x not in seen:
            seen.add(x); out.append(x)
    return out


def draft(km, e, material=None, element=None, size=None, name=None):
    sz = km["sizes"][size or e.get("size", "medium")]
    base = km["sizes"][e.get("size", "medium")]
    dpitch = sz["pitch"] - base["pitch"] if size else 0.0
    magic = e["category"] in ("magic",) or bool(element)
    layers = [L for L in e["layers"] if L["role"] not in sz["drop_roles"] or not size]
    if size in ("large", "huge") and not any(L["role"] == "sub" for L in layers) and e["category"] not in ("ui", "reward") and not e.get("loop"):
        hit = max([L.get("delay", 0.0) for L in layers if L["role"] in ("body", "transient")] or [0.0])
        layers = layers + [{"role": "sub", "query": ["sub impact", "rumble", "cinematic boom hit"], "kind": "body",
                            "delay": hit, "db": -5 if size == "huge" else -7}]   # bigger needs weight
    out = []   # layer order is kept: layer 1 carries the sound and every delay is measured from its onset
    for i, L in enumerate(layers):
        role = L["role"]
        rdef = km["roles"].get(role, {})
        kind = L.get("kind", rdef.get("kind"))
        lay = {"role": role, "query": queries_for(km, L, material, element),
               "max": L.get("max", MAX_BY_ROLE.get(role, 0.8)),
               "fade": 0.3 if role in ("tail", "debris", "sweetener", "loop", "vocal") else 0.1}
        if i == 0:
            lay["rms"] = -19
        else:
            lo, hi = rdef.get("db", [-8, -4])
            lay["db"] = L.get("db", round((lo + hi) / 2.0, 1))
            lay["delay"] = L.get("delay", 0.0)
            if lay["delay"] > 0:
                lay["delay_jitter"] = 0.01
        pitch = L.get("pitch", 0.0) + dpitch
        if pitch:
            lay["pitch"] = round(pitch, 2)
        lay["pitch_jitter"] = 0.3 if kind == "tonal" else 0.6
        if kind in KINDS:
            lay["kind"] = kind
            lay["dur"] = DUR_BY_KIND[kind]
        for k in ("sync", "optional", "require"):
            if k in L:
                lay[k] = L[k]
        if not magic and e["category"] not in ("scifi", "cinematic", "ui", "reward"):
            used = " ".join(lay["query"])   # never avoid a word the layer itself searches for (ice material, metal debris...)
            lay["avoid"] = [w for w in NON_MAGIC_AVOID if not re.search(r"(?<![a-z])" + re.escape(w.rstrip("_")), used)]
        if role in ("tail", "debris", "loop"):
            lay["full"] = True
        out.append(lay)
    tail = round(e["tail"] * (sz["tail_mul"] / base["tail_mul"] if size else 1.0), 2)
    desc = "Drafted from sound_map event %s" % e["id"]
    mods = [x for x in (material and "material=" + material, element and "element=" + element, size and "size=" + size) if x]
    if mods:
        desc += " (" + ", ".join(mods) + ")"
    if e.get("note"):
        desc += ". " + e["note"]
    return {"event": name or e["id"], "description": desc, "layers": out, "tail": {"time": tail}}


def cmd_list(a):
    km = load()
    cats = {}
    for e in km["events"]:
        if a.category and e["category"] != a.category:
            continue
        cats.setdefault(e["category"], []).append(e)
    for c, es in cats.items():
        print("%s (%d)" % (c, len(es)))
        print("  " + ", ".join(e["id"] + ("*" if e.get("template") else "") + (" [loop]" if e.get("loop") else "") for e in es))
    print("\n* = shipped compose template. Categories: " + ", ".join(sorted({e['category'] for e in km['events']})))


def cmd_find(a):
    km = load()
    for sc, e in find(km, a.text, a.n):
        print("%-24s %-14s score %-5s %s" % (e["id"], e["category"], sc, ("template " + e["template"]) if e.get("template") else ""))


def cmd_show(a):
    km = load()
    e = resolve(km, a.event)
    print("%s   category=%s  ucs=%s  size=%s  priority=%s%s" % (e["id"], e["category"], e["ucs"], e["size"], e["priority"],
                                                             "  LOOP" if e.get("loop") else ""))
    if e["aliases"]:
        print("aliases: " + ", ".join(e["aliases"]))
    if e.get("template"):
        print("shipped template: python tools/soundlab.py compose %s --as <event> --out <folder>" % e["template"])
    print("\n%-12s %-7s %-6s %-6s %s" % ("role", "kind", "delay", "dB", "search"))
    for i, L in enumerate(e["layers"]):
        kind = L.get("kind", km["roles"].get(L["role"], {}).get("kind")) or "-"
        flags = (" [material]" if L.get("material") else "") + (" [element]" if L.get("element") else "") + (" (optional)" if L.get("optional") else "")
        print("%-12s %-7s %-6s %-6s %s%s" % (L["role"], kind, L.get("delay", 0.0), "0" if i == 0 else L.get("db", "role"),
                                            " | ".join(L["query"]), flags))
    print("tail %.2f s" % e["tail"])
    if e.get("note"):
        print("note: " + e["note"])


def cmd_table(a):
    km = load()
    for k, v in km[a.what].items():
        print("%-13s %s" % (k, json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v))


def cmd_draft(a):
    km = load()
    e = resolve(km, a.event)
    if e.get("loop"):
        print("note: %s is a loop. compose builds one-shots; search and export a loop family instead "
              "(soundlab.py search \"%s\"), then loopcheck it." % (e["id"], e["layers"][0]["query"][0]))
    if e.get("template") and not (a.material or a.element or a.size) and not a.force:
        print("%s already has a shipped template: python tools/soundlab.py compose %s --as %s --out <folder>\n"
              "(use --material/--element/--size for a variant, or --force to copy it as a draft)" % (e["id"], e["template"], a.as_ or e["id"]))
        return
    tpl = draft(km, e, a.material, a.element, a.size, a.as_)
    if a.print:
        print(json.dumps(tpl, indent=1))
        return
    path = a.out or os.path.join(CUSTOM, tpl["event"] + ".json")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if os.path.exists(path) and not a.force:
        sys.exit("%s exists (use --force to overwrite)" % path)
    with open(path, "w", encoding="utf8") as f:
        json.dump(tpl, f, indent=1)
    print("wrote %s (%d layers: %s)" % (path, len(tpl["layers"]), ", ".join(L["role"] for L in tpl["layers"])))
    print("next: python tools/soundlab.py capacity %s\n      python tools/soundlab.py compose %s --dry" % (tpl["event"], tpl["event"]))


def lint(km):
    errs = []
    for k in ("roles", "materials", "elements", "sizes", "styles", "events"):
        if k not in km:
            errs.append("missing section " + k)
    tpl_dir = os.path.join(ROOT, "recipes", "templates")
    ids = set()
    for e in km.get("events", []):
        p = e.get("id", "?")
        if p in ids:
            errs.append("duplicate id " + p)
        ids.add(p)
        for f in ("category", "ucs", "aliases", "layers", "tail", "size", "priority"):
            if f not in e:
                errs.append("%s: missing %s" % (p, f))
        if e.get("size") not in km["sizes"]:
            errs.append("%s: unknown size %s" % (p, e.get("size")))
        if e.get("template") and not os.path.exists(os.path.join(tpl_dir, e["template"] + ".json")):
            errs.append("%s: template %s not found" % (p, e["template"]))
        if not e.get("layers"):
            errs.append("%s: no layers" % p)
        elif e["layers"][0].get("optional"):
            errs.append("%s: first layer is optional" % p)
        for L in e.get("layers", []):
            if L.get("role") not in km["roles"]:
                errs.append("%s: unknown role %s" % (p, L.get("role")))
            if L.get("kind") and L["kind"] not in KINDS:
                errs.append("%s: unknown kind %s" % (p, L["kind"]))
            if not L.get("query"):
                errs.append("%s/%s: empty query" % (p, L.get("role")))
            m = L.get("material")
            if m not in (None, True, "query", "tail", "debris"):
                errs.append("%s: bad material key %s" % (p, m))
            el = L.get("element")
            if el not in (None, "cast", "body", "tail"):
                errs.append("%s: bad element key %s" % (p, el))
    return errs


def cmd_lint(a):
    errs = lint(load())
    for x in errs:
        print("ERROR " + x)
    print("ok" if not errs else "%d errors" % len(errs))
    sys.exit(1 if errs else 0)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list"); s.add_argument("--category"); s.set_defaults(fn=cmd_list)
    s = sub.add_parser("find"); s.add_argument("text"); s.add_argument("-n", type=int, default=5); s.set_defaults(fn=cmd_find)
    s = sub.add_parser("show"); s.add_argument("event"); s.set_defaults(fn=cmd_show)
    for w in ("roles", "materials", "elements", "sizes", "styles"):
        s = sub.add_parser(w); s.set_defaults(fn=cmd_table, what=w)
    s = sub.add_parser("draft", help="write a compose template for an event into recipes/custom/")
    s.add_argument("event"); s.add_argument("--material"); s.add_argument("--element"); s.add_argument("--size", choices=["tiny", "small", "medium", "large", "huge"])
    s.add_argument("--as", dest="as_", help="event name of the new template (default: the sound_map id)")
    s.add_argument("--out"); s.add_argument("--print", action="store_true"); s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_draft)
    s = sub.add_parser("lint"); s.set_defaults(fn=cmd_lint)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
