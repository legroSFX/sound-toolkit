# sound-toolkit – AI sound effects for your game (by LegroSFX)

Tell **Claude Code** "add sound effects to my game" and it will find fitting sounds in the sound packs you bought,
**build the ones that do not exist by layering existing sounds**, make 3 variations of every effect and wire them into
your Unity, Unreal or Godot project.

**This repository contains no audio.** It is a toolkit that works on sound packs you own (LegroSFX packs from Fab, Unity Asset Store
or GameDevMarket, or any other pack of `.wav` files).

[![Composed sounds demo](docs/media/demo-poster.jpg)](docs/media/composed-sounds-demo.mp4)

*Demo (66 s, click to play): a small RPG scene where every sound effect is composed by the toolkit from layers of an existing pack
(arrow shot, fireball and frostbolt casts, heal, teleport, boss fight, explosion, coins, chest, level up, quest complete).
The caption at the bottom names the layers mixed for each sound.*

## How it works
1. **Understand the game.** `suggest <game folder>` scans your code for event-like names (attack, hit, pickup, door, death...) and maps them to templates.
2. **Search your packs.** Every pack is indexed into *families* (takes of the same sound). `search "sword hit"` finds ready sounds.
3. **Compose what is missing.** 45 recipes layer existing sounds like a sound designer does, for example
   *bow draw + whoosh + release = arrow shot*, *heal + whoosh + shimmer = heal cast*. Layers are chosen by measured sound features
   (transient, body, tail), and every variation uses different source takes. Sounds get a natural tail, never a baked reverb.
4. **Wire it in.** Playback code for your engine picks a random take (a shuffle bag, so all takes play before any repeats),
   adds ±3 % pitch and ±1 dB volume jitter, uses one audio source per simultaneous sound and writes a `SOUNDS.md` (event → files → trigger).

## Setup
1. `pip install -r requirements.txt` and install [ffmpeg](https://ffmpeg.org/) (must be on PATH).
   Optional: [REAPER](https://www.reaper.fm/) for the highest-quality layering (ffmpeg is used automatically otherwise).
2. Find and register your purchased packs:
   ```
   python tools/soundlab.py find-packs                 # where Unity / Fab downloads are on this computer
   python tools/soundlab.py import <path>              # .unitypackage, .zip, Unreal project, or a folder of audio
   python tools/soundlab.py pack add "<pack folder>"   # a folder that already has .wav files
   ```
3. Open your game project with Claude Code (this repo next to it or inside it) and say:

> Add fitting sound effects to my game using the LegroSFX sound-toolkit.

Check your setup any time: `python tools/soundlab.py doctor`

## Supported engines
| Engine | Playback code | Status |
|---|---|---|
| Unity 2022.3 / Unity 6 | `engines/unity/SoundManager.cs` (pool of audio sources, optional mixer group) | batch-mode test passes |
| Unreal 4.27 / 5.9 | `engines/unreal/SoundBankLibrary.*`, `import_sounds.py` | compiled and run in the demo project |
| Godot 4 | `engines/godot/SoundBank.gd` (autoload) | headless test passes on 4.7.2 |
| FMOD Studio | `soundlab.py fmod` writes an event script | verified on FMOD Studio 2.02.15 |

Fab packs store sounds as `.uasset`; `unreal-export` converts them to `.wav` with your installed Unreal Engine. See `engines/README.md` and `docs/AUDIO_PRACTICES.md`.

## Composing sounds that no pack has
```
python tools/soundlab.py compose --list           # the 45 templates
python tools/soundlab.py capacity                 # which ones your packs can build, and how many variations
python tools/soundlab.py compose arrow_shot --as arrow_shoot --out <game audio folder> --preview
```
`--preview` also writes every layer as its own file plus a small web page where you can listen to the mix and mark layers 👍 / 👎;
later composes respect that feedback. Missing a layer in your packs? `capacity` says which sound is missing instead of using an unrelated one,
and `gaps` lists the layers your packs serve poorly. New recipes are plain JSON, see `docs/SOUND_DESIGN.md`.

## UCS file names (Universal Category System)
Packs named in the industry standard `CatID_FXName_CreatorID_SourceID.wav` (UCS 8.2.1, for example `WEAPSwrd_Sword Hit 01_LegroSFX_Combat.wav`) are
read natively: search also matches the category and subcategory words (`weapons`, `sword`) and the CatID. For a pack with plain names:
```
python tools/ucs.py rename "<pack folder>" --out "<new folder>" --creator LegroSFX     # copies, never touches the originals; writes a mapping CSV
python tools/ucs.py find "wooden door open"                                              # which CatID fits these words
```
The match is made from file names and `recipes/knowledge/ucs_rules.csv` (not by listening): check `needs_review` in the mapping CSV.
The category list is in `recipes/knowledge/ucs-8.2.1.csv` (public domain, source in `UCS_SOURCE.md`).

## Sound design knowledge
Claude does not only follow the 45 templates: `docs/SOUND_DESIGN_FUNDAMENTALS.md` teaches it the craft (layer roles, frequency bands, timing,
materials, size, magic elements, reward/punish language, game-audio rules), and `recipes/knowledge/sound_map.json` describes how 136 common
game sounds are built (gunshots, bullet impacts per material, footsteps per surface, UI family, creature roars, doors, sci-fi, cinematic hits...).
```
python tools/sound_map.py find "portcullis slam"                                  # nearest known designs
python tools/sound_map.py draft door_close --material metal --size huge --as gate_slam   # writes a compose template
python tools/soundlab.py capacity gate_slam && python tools/soundlab.py compose gate_slam --dry
```

Templates: arrow_shot, buff_apply, cannon_fire, chest_open, coin_pickup, crate_break, dash, debuff_apply, door_open_creaky, explosion_big, feed,
fireball_cast, fireball_impact, frostbolt_cast, frostbolt_impact, glass_break, heal_cast, heavy_weapon_hit, item_pickup, jump, land, level_up,
lightning_strike, lightning_zap, magic_projectile, monster_death, monster_hurt, poison_cast, potion_drink, punch_hit, quest_complete, rock_smash,
shield_block, slime_attack, summon, sword_clash, sword_slash_hit, sword_swing, teleport, trap_trigger, ui_confirm, ui_error, upgrade_craft, water_splash_big, zombie_attack.

## All commands
`search`, `info`, `export`, `compose`, `capacity`, `gaps`, `suggest`, `find-packs`, `import`, `unreal-export`, `fmod`, `convert` (engine-ready copies, loudness),
`loopcheck` (finds clicking loops, `--fix` crossfades them), `build` (fixed recipes), `pack add|list|remove`, `reindex`, `doctor`.
Tests: `python -W ignore -m unittest discover tests` (synthetic pack, touches nothing of yours).

## Honest limits
- The effects are verified by measurement and by the engine tests, not by ear: **listen to composed sounds** (`--preview`) before you ship them.
- `suggest` only guesses event names from code; Claude checks each one in your code.
- Very quiet ambience loops in some packs are left as recorded (raising them 25-30 dB adds noise): Claude asks before boosting one.
- Epic Games Launcher's vault cache location is not verified. Add Fab packs to a project with "Create project" (they are then found in `Documents/Unreal Projects`) or point `import` at their folder.
- Tested on Windows with demo projects, not yet across many real games.

## For pack authors
`python tools/soundlab.py pack-manifest "<pack folder>"` writes `legros_pack.json` into the pack, so customers get curated search metadata instead of an automatic scan.

## Examples
`examples/composed-scene-demo` (the video above), `examples/unity-skeleton-mage`, `examples/unreal-skeleton-mage`, `examples/godot-test`.

## Licence
Code, scripts and docs: MIT, see `LICENSE.md`. Sound files are licensed separately by the marketplace where you bought them: use them in your own game,
do not republish them as a standalone library or use them to train AI models.
