# Sound design guide: composing sounds that no pack contains

A pack never has every sound a game asks for. A sound designer solves that by **layering** a few existing sounds.
`python tools/soundlab.py compose` does the same: it finds the layers in the registered packs, offsets them in time,
varies the takes, and renders 3 variations that all differ from each other.

```
python tools/soundlab.py compose --list                 # the ready-made recipes (templates)
python tools/soundlab.py capacity [arrow_shot|all]      # what the registered packs can make, and how many variations
python tools/soundlab.py compose arrow_shot --as arrow_shoot --out <game audio folder>
```
Output is `<event>_01.wav, _02.wav, _03.wav`: the naming the engine integrations in `engines/` expect.

## 1. Anatomy of a composed sound
Almost every game sound is 2-4 of these roles. Name your layers with them.

| Role | What it is | Typical source query | Level (dB vs layer 1) | Starts |
|---|---|---|---|---|
| **anticipation** | wind-up: bow draw, charge, ignite | `bow pull`, `fire magic ignite`, `teleport charge` | 0 (layer 1) | 0 |
| **whoosh / travel** | air movement of the action | `whoosh short`, `weapon swing`, `swoosh air` | -3 .. -8 | at the moment of release |
| **transient / impact** | the hit itself, short and bright | `metal impact`, `bow release hit`, `punch` | -2 .. 0 | with or 10-30 ms after the whoosh |
| **body** | weight: boom, body hit, low thump | `explosion deep long`, `body impact`, `sub impact` | -5 .. -9 | same moment as the transient |
| **foley** | small texture: cloth, coins, bottle, debris | `cloth movement`, `coin drop`, `explosion stone debris` | -7 .. -10 | 0-100 ms after the transient |
| **tail / sweetener** | magic shimmer, ring, tonal reward | `holy heal`, `level up exp gain`, `metal ring` | -6 .. -10 | right after the transient |

Rules that make layers sound like one sound:
1. **Layer 1 carries the sound**, the others only colour it (`db` is negative relative to layer 1).
2. **Align the transients.** A hit layered 80 ms late sounds like two events. Delays are measured from layer 1's onset.
3. **Different spectra.** Pick layers that fill different ranges (dull body + bright transient + airy whoosh). Two similar
   whooshes only get muddy.
4. **Keep it short.** Game sounds are 0.2-2 s. Use `max` to cut layers and `fade` so they do not end abruptly.
5. **Small random offsets** (`pitch_jitter`, `delay_jitter`) make each variation different. Large ones sound wrong.
6. **Levels of the 3 variations are matched** automatically (compose renders with `match_rms`).
7. **Never end abruptly.** A bare mix stops in a cliff because layers are cut with `max`. Compose gives every sound a *natural tail*:
   the layer that ends last keeps its own decay (sources are read down to -48 dB instead of being cut at -30 dB), and the file ends with a
   raised-cosine fade plus a few ms of silence. **No reverb is added**: the game engine or FMOD owns the room sound. Length is set per
   template (`"tail": {"time": 0.6}`): UI/foley 0.25-0.4 s, weapons 0.4-0.7 s, magic 0.8-1.2 s, explosions 1.2-1.6 s.
   Override with `--tail SECONDS` (0 = none). The tail can only be as long as the source's own decay: a very dry source ends sooner.
   Reverb exists only as an explicit option (`--wet DB`) for users who ask for it.

## 2. How compose picks sounds
Each layer of a template has `query` (a list of search phrases, best first), optional `avoid` (words that must not appear in the
family name) and `dur` (allowed median length of the source file). The best `--k` families (default 3) per layer form the
pool. Variation *n* takes family *n* of each layer (rotating) and a take that no earlier variation used, so the three
renders never share a source file when the pool allows it. `--seed` changes the take choice: run it again for new sounds.

`capacity` multiplies the takes of the pool of every layer. With the author's packs, `arrow_shot` (draw x whoosh x release) can be
built from 3,600 different source combinations; 45 templates give about 136,000, each also re-pitchable and re-timeable.

## 3. Writing a new template (when none fits)
Create `recipes/custom/<event>.json` (the folder is for recipes of this game; `recipes/templates/` ships with the repo):
```json
{
 "event": "arrow_shot",
 "description": "Bow string draw, then release snap and arrow whoosh.",
 "layers": [
  {"role": "draw",    "query": ["bow pull", "leather bow stress pull"], "max": 0.5, "fade": 0.08, "rms": -20, "pitch_jitter": 1.0, "dur": [0.3, 6]},
  {"role": "whoosh",  "query": ["whoosh short", "swoosh air"], "delay": 0.5, "db": -4, "max": 0.4, "avoid": ["fire", "magic", "ui_"], "dur": [0.1, 4.5]},
  {"role": "release", "query": ["bow release hit", "bow shot"], "delay": 0.5, "db": -1, "max": 0.35, "delay_jitter": 0.01}
 ],
 "tail": {"time": 0.45}
}
```
Fields: `query`, `avoid`, `dur`, `delay` (s from layer 1), `db` (vs layer 1), `rms` (layer 1 only), `max` (s used from the source),
`fade` (fade-out s), `pitch` / `pitch_jitter` (semitones), `delay_jitter` (s), `full` (keep a long source tail). Top level: `peak_db`, `tail` (`time`; `wet` only for opt-in reverb).

Procedure:
1. **Think in roles first**, then write 2-3 synonyms per role in `query` (the search matches words in file and folder names,
   in English, singular).
2. `python tools/soundlab.py capacity <event>`: every layer must find a pool. A `MISSING <role>` means the packs have no such
   sound: loosen the query, or tell the user which sound the packs lack. Never fill a role with an unrelated sound.
3. `compose <event> --dry` prints the chosen files. Read the names. If a layer picked something wrong (a gore impact for a
   sword hit), add `avoid` words or tighten `dur` and run again.
4. Render it, then **check the three variations differ** and the durations make sense. Say clearly that you cannot listen,
   and which layers the user should check by ear.
5. Keep the template in `recipes/custom/` so the next event can reuse it.

## 4. Event cookbook (events without a shipped template)
| Event | Layers (role: what to search) |
|---|---|
| spear throw | draw: `bow pull`, whoosh: `whoosh fast`, impact: `weapon wood hit` |
| ghost appear | tail: `holy whoosh` + body: `drone` low + transient: `ice magic zap out` |
| key pickup | `collect` + `metal` ring + `cloth movement` |
| rocket launch | `explosion` (quiet) + `whoosh long` + `sub impact` delayed 0.2 s |
| boss roar | `monster scream` + `sub impact` + `explosion deep long` at -10 dB |
| armor equip | `cloth movement` + `footsteps armored metal` + `metal impact` quiet |
| mana potion | `bottle open` + `water bubble` + `holy whoosh` |
| spawn | `teleport` charge + `explosion debris` + `slime` wet |
Run it through section 3: roles -> queries -> `capacity` -> `--dry` -> render.

## 5. What this cannot do
It layers recorded sounds. It cannot invent a tone that is not in any pack (a bell, a sparkle, a laser). If `capacity`
says `MISSING`, report it. The agent cannot hear the result: always list what the user should listen to.


## Layer kind, sync and feedback (quality tools)
- `"kind"` on a layer (`whoosh`, `impact`, `body`, `foley`, `tonal`) re-ranks the top candidates by measured features (attack time, brightness,
  low-frequency share, noisiness; cached in `.soundbank/features.json`). Without it only the name decides. Always set it for whooshes and impacts.
- `"sync": "peak"` on a later layer moves it earlier so that its loudest moment lands on `delay` (a whoosh peaks at the hit, not starts there).
- `avoid` words are matched at the start of a name word (`ice` does not match `dice`). Non-magic templates avoid element names (fire, frost, poison, holy...).
- Listening loop: `compose <event> --preview` then open `index.html`; mark layers, export, save as `recipes/feedback.json`:
  `{"arrow_shot": {"whoosh": {"avoid": ["combat_whoosh"], "prefer": ["swoosh_air"]}}}`.
- `python tools/soundlab.py gaps` and `docs/COMPOSER_KIT.md` tell what to record to improve weak layers.


## Layer-only sounds (`layer_*`) and optional layers
Some files are not meant to be played alone: pads, shimmers, chimes, sparkles, dark drones, horn swells (family names start with `layer_`).
They are sweeteners for composed sounds. A template uses them through layers marked `"optional": true` with `"require": ["layer"]`:
`require` words must appear in the family name, and an optional layer is dropped (the template still builds) when no registered pack has a match.
Names carry the character: `_wet` = reverb is baked into the recording (use in big magic tails, not in dry UI or foley), `_pad`/`_drone` = sustained bed,
`layer_chime_bright` = single chime hits, `layer_sparkle_stinger` = short bright flourishes.
Used by heal_cast, level_up, quest_complete, buff_apply, upgrade_craft, teleport, summon, debuff_apply, magic_projectile, frostbolt_impact.
