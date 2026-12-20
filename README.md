# sound-toolkit – AI sound effects for your game (by LegroSFX)

Tools that let **Claude Code** use your purchased LegroSFX (or any) sound packs automatically: it finds fitting sounds,
**builds missing ones by layering existing sounds** (e.g. `feed` = eat + drink), creates 3 variations per event
and wires them into your game.

This repository contains no audio. Get the sound packs from Fab, Unity Asset Store or GameDevMarket.

## Setup
1. `pip install -r requirements.txt` and install [ffmpeg](https://ffmpeg.org/) (must be on PATH).
   Optional: [REAPER](https://www.reaper.fm/) for the highest-quality layering (ffmpeg is used automatically otherwise).
2. Register your purchased pack folder: `python tools/soundlab.py pack add "<pack folder>"`
3. Open your game project with Claude Code (this repo next to it or inside it) and say:

> Add fitting sound effects to my game using the LegroSFX sound-toolkit.

Check your setup any time: `python tools/soundlab.py doctor`

## Manual use
```
python tools/soundlab.py search "bite"
python tools/soundlab.py build recipes/examples/feed.json --out out
```

## Composing sounds that no pack has
The toolkit layers existing sounds like a sound designer (bow draw + whoosh + release = arrow shot). 45 ready recipes live in
`recipes/templates/`; each layer is a search query, so they work with whatever packs you registered.
```
python tools/soundlab.py compose --list
python tools/soundlab.py capacity                 # which recipes your packs can build, and how many variations
python tools/soundlab.py compose arrow_shot --as arrow_shoot --out <game audio folder>
```
Claude writes new recipes itself when none fits: see `docs/SOUND_DESIGN.md`.

## For pack authors
`python tools/soundlab.py pack-manifest "<pack folder>"` writes `legros_pack.json` into the pack, so customers get
curated search metadata instead of an automatic scan.


## Tools at a glance
`search`, `info`, `export`, `compose` (`--preview`, `--count`, `--tail`), `capacity`, `gaps`, `suggest <game>`, `find-packs`, `import` (any purchased pack), `unreal-export` (Fab packs), `fmod`, `convert`, `loopcheck`, `build`.
Tests: `python -W ignore -m unittest discover tests`. FMOD export verified with FMOD Studio 2.02.15 (script runs, banks build). Godot verified headless with 4.7.2.
