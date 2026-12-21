# LegroSFX sound-toolkit – instructions for Claude

This repository is a toolkit (no audio inside). The user bought one or more LegroSFX sound packs (or any other sound packs) from a marketplace
(Fab, Unity Asset Store, GameDevMarket...) and keeps them in folders on their computer. You search those packs and
build/place sound effects into the user's game. When the user says things like "add sound effects to my game",
follow this workflow.

**Never read the index files directly** (`.soundbank/`, `legros_pack.json`): they are large. Always use `python tools/soundlab.py`.

## 0. Check the setup and the packs
```
python tools/soundlab.py doctor
python tools/soundlab.py pack list
```
Needs Python 3 + numpy + ffmpeg. REAPER is optional (better render quality); without it the ffmpeg engine is used.
If no pack is registered, first run `python tools/soundlab.py find-packs` (shows where Unity Asset Store downloads, Epic/Fab vault downloads and Unreal projects made from Fab packs (`Documents/Unreal Projects`, the Epic launcher's Develop > Projects list) are stored on this computer), then
`python tools/soundlab.py import <path>` does everything for a purchased pack: `.unitypackage` (audio extracted), `.zip`, Unreal/Fab folder or `.uproject` (exported to wav through Unreal), or a plain audio folder; it registers the result. Otherwise ask the user where the purchased pack folder is (the folder with the .wav files, e.g. the
Unity package import folder or the Fab download folder) and register it:
```
python tools/soundlab.py pack add "<pack folder>"
```
More packs can be added the same way; searches cover all registered packs.
**Fab / Unreal packs:** if the user added the pack in the Epic launcher with "Create project", it is in `Documents/Unreal Projects` and `find-packs` lists it. If the pack only sits in the Epic library (vault cache, path not verified), ask the user to add it to a project or give you its folder. Fab packs keep sounds inside `.uasset` files (SoundWave), not as .wav. If `pack add` warns about that, export them first with the installed Unreal Engine:
```
python tools/soundlab.py unreal-export "<Content folder, Fab vault folder or .uproject>" --out "<new folder>"
python tools/soundlab.py pack add "<new folder>"
```
(the original files are copied to a scratch project, never modified; needs Unreal of the same or a newer version than the pack). Unity packs already contain .wav.

UCS names: a pack whose files are named `CatID_FXName_CreatorID_SourceID.wav` (UCS 8.2.1) is searchable by category words too. To convert a plain-named pack, `python tools/ucs.py rename <folder> --out <new folder>` (copy + mapping CSV, check `needs_review`), then `pack add` the new folder.

## 1. Understand the game
Start with `python tools/soundlab.py suggest <game folder>`: it scans the code for event-like names and maps them to compose templates (guesses; verify each in the code).
Detect the engine (Unity / Godot / Unreal / web / Pygame / other) and find the game events that need sound:
attacks, hits, spells, pickups, UI clicks, footsteps, doors, deaths, level-up, ambience. List them as
`event_name -> trigger location in code`. Use the project's own event names where they exist.

## 2. Find a sound for every event
```
python tools/soundlab.py search "sword hit" -n 8      # words, English, singular
python tools/soundlab.py info <family_id>             # lists the variants of a family
```
- A **family** is a set of takes of the same sound (`..._01`, `_02`, `_03`). A family with 3+ variants is ready to use.
- If a family has fewer than 3 variants, add variants from a similar family, or compose them (step 3). Single-take loops (ambience, drones) are fine as they are.
- Prefer families whose pack matches the game's style. Use `--pack <part of pack name>` to restrict a search.
- Nothing matches? Try a template (step 3) before giving up; if `capacity` reports `MISSING <role>`, say which sound is missing from the user's packs instead of using an unrelated sound.

## 3. Compose a sound that does not exist ("arrow shot" = bow draw + whoosh + release)
Many events have no ready sound. Do not use an unrelated sound: **layer existing ones**, as a sound designer does.
Read `docs/SOUND_DESIGN.md` once (roles of layers, timing, levels, how to write a template) and `docs/SOUND_DESIGN_FUNDAMENTALS.md`
(the craft: which sounds to layer for which event, materials, size, elements, meaning, game-audio rules). The `sound-design` skill in
`.claude/skills/` walks through it step by step.

**Which layers make this sound?** `recipes/knowledge/sound_map.json` holds 136 common game events with their roles, timing, levels and search words:
```
python tools/sound_map.py find "spike trap"          # nearest known events (and their shipped template, if any)
python tools/sound_map.py show bullet_impact         # roles, delays, dB, queries, notes
python tools/sound_map.py draft bullet_impact --material metal --size small --as bullet_hit_metal   # -> recipes/custom/, then capacity / compose --dry
```
Before searching, answer: material, size, speed/force, energy source (physical/mechanical/element/creature), meaning for the player (reward/punish/threat/info).

1. See which recipes exist and whether the registered packs can build them:
```
python tools/soundlab.py compose --list
python tools/soundlab.py capacity            # buildable / MISSING <role>, plus how many source combinations each has
```
2. A template fits (arrow_shot, potion_drink, chest_open, explosion_big, ...): compose it. 3 variations, each from different takes:
```
python tools/soundlab.py compose arrow_shot --as arrow_shoot --out <game audio folder> [--count 3] [--k 3] [--seed N] [--dry]
```
`--dry` prints which source files were chosen: read the names, then render. Output is `<event>_01.wav .. _03.wav`, with a natural tail (the last layer's own decay, soft fade, no reverb) so sounds never stop abruptly (`--tail SEC` to change it; give new templates a `tail`). Do not add reverb unless the user asks (`--wet DB`).
   Compose prints measured QA per file (peak, clipping, mono-sum loss, abrupt end, a source used twice); `--manifest` also writes `<event>_manifest.json` (layers, sources, delays, QA) for traceability. Report any QA warning to the user.
   Add `--preview` to also write every layer as its own WAV plus an `index.html` where the user can listen to the mix and each layer and mark 👍/👎.
   The user saves the exported text as `recipes/feedback.json`; later composes respect it (`avoid`/`prefer` per event and layer). More than 3 variations: `--count 6 --k 5`.
   Layers with `"kind"` (whoosh, impact, body, foley, tonal) are chosen by measured sound features, not by name only; `"sync": "peak"` lines a layer's loudest moment up with its `delay`.
3. No template fits: write one in `recipes/custom/<event>.json` (roles -> search queries, see the guide), check it with
`capacity <event>` and `compose <event> --dry`, then render. Never invent file names: layers are searched in the user's packs.
4. A recipe with fixed sounds (`recipes/examples/feed.json`) still works: `python tools/soundlab.py build recipes/<event>.json --out <folder> [--engine auto|reaper|ffmpeg] [--dry]`.
Recipe rules for `build`:
- `name` is the event; `variations` has **3 entries**, each built from *different* source takes.
- A variation has 1-3 `layers`. Layer 1 is the body; later layers use `delay` (seconds) to follow it.
- Layer fields: `sound` (family or variant id; `pick` chooses the take), `max` (max seconds used),
  `fade` (fade-out seconds), `rms` (layer 1 loudness, default -18), `db` (later layers, relative to layer 1),
  `pitch` (semitones), `delay`, `full` (keep the whole tail).
- Build output files are `<name>-001.wav`, `-002.wav`, `-003.wav`, peak-normalized to -3 dBFS (compose renames them `<event>_01..03.wav`).
- You cannot listen to the result: tell the user which composed sounds to check by ear.

**Quiet ambience loops:** some ambience/drone loops are recorded very quietly (about 18 of 100, RMS below -45 dB; for example
`ambience_night_village_loop`, `ambience_night_forest_loop`, `ambience_night_owl_loop`, `ambience_light_buzz_loop`, `ambience_fireplace_loop`).
The author keeps them as they are, because raising the gain by 25-30 dB lowers the sound quality (noise floor). If you use one, do NOT boost it silently:
tell the user it is quiet and ask whether the level should be raised, or let them raise the volume in the engine/FMOD bus instead.

## 4. Put the files into the game
- Ready-made families: `python tools/soundlab.py export <family_id> --as <event> --out <game audio folder>` copies 3 different variants as `<event>_01.wav ... _03.wav`.
- Built sounds: use the files from `--out`.
- Do **not** copy whole packs, only the files the game uses.

## 4b. Other tools
- `python tools/soundlab.py fmod <folder of <event>_NN.wav> --out make_events.js`: FMOD Studio script (one event per sound, shuffle, random pitch/volume). Run with `fmodstudiocl.exe -script make_events.js <project.fspro>`.
- `python tools/soundlab.py convert <folder> --out <dir> [--ogg] [--mono] [--lufs -16]`: engine-ready copies.
- `python tools/soundlab.py loopcheck <folder> [--fix]`: finds loops that click or jump in level; `--fix` writes `*_loop.wav` with a crossfade.
- `python tools/soundlab.py gaps`: template layers the registered packs serve poorly.
- Tests: `python -W ignore -m unittest discover tests` (synthetic pack, touches nothing of yours).

## 5. Wire them up
Read `engines/README.md` and the folder of the detected engine first (reference code and verified status). Generate the playback code for the detected engine: pick a **random variant** each play (never the same one
twice in a row), add ±3% pitch and ±1 dB volume jitter for natural variation, and respect the engine's audio
bus conventions. Add one `SOUNDS.md` to the game listing event -> files -> trigger location.
Read `docs/AUDIO_PRACTICES.md` first: one audio source per simultaneous sound (pitch is per source), route through the game's SFX bus/mixer, limit voices for fast events (footsteps, coins, gunfire), keep jitter smaller on tonal sounds, and follow its import settings.

## Licence reminder
The sounds are licensed by the marketplace purchase. They may be used inside the user's game; do not republish
them as a standalone library or use them to train AI models.
