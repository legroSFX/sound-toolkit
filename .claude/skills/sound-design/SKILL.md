---
name: sound-design
description: Design a game sound effect by layering sounds from the user's packs like a sound designer - decide roles (transient, body, sub, whoosh, tail...), materials, size and element, then draft and compose a template. Use when a game event has no ready sound or no shipped compose template, or when the user asks which sounds make up a sound.
---

# Sound design with the LegroSFX toolkit

You are acting as a game sound designer who cannot hear. You decide **which sounds to layer** from knowledge, choose files by
name and measured features, and hand the user a short listening list. Never fill a role with an unrelated sound.

Read once per session: `docs/SOUND_DESIGN_FUNDAMENTALS.md` (the craft) and `docs/SOUND_DESIGN.md` (the compose tool).

## Procedure for one event

1. **Shipped template?** `python tools/soundlab.py compose --list`. If one fits, use it (`compose <template> --as <event>`). Done.
2. **Find the nearest known design:** `python tools/sound_map.py find "<event words>"` then `python tools/sound_map.py show <id>`.
   It prints the roles, timing (delay), levels (dB) and search words of that design, plus notes (loop? priority? split into engine events?).
3. **Reason before searching** - write these five answers in your reply or notes:
   material, size, speed/force, energy source (physical / mechanical / element / creature), meaning for the player (reward / punish /
   threat / info) and its priority. Then list the roles in time: before / moment / after.
4. **Draft the template** with the modifiers your answers imply:
   ```
   python tools/sound_map.py draft <id> [--material metal|wood|stone|glass|ice|...] [--element fire|ice|lightning|holy|dark|...]
                                         [--size tiny|small|medium|large|huge] --as <game_event_name>
   ```
   It writes `recipes/custom/<game_event_name>.json` (large/huge add a sub layer, small/tiny drop it, pitch and tail follow size).
   Edit the JSON when the event needs a role the draft lacks (e.g. add a `debris` layer for a breaking object, a `sweetener` for a reward).
   No close event at all: write the template from the role table in the fundamentals doc.
5. **Verify by data, not by hope:**
   - `python tools/soundlab.py capacity <event>`: every layer must find a pool. `MISSING <role>` -> loosen synonyms, try the UCS category word,
     or report the missing sound. Do not substitute something unrelated.
   - `python tools/soundlab.py compose <event> --dry`: read every chosen file name. Wrong family (gore for a clean hit, magic whoosh for a sword,
     UI ping in a world sound)? add `avoid` words or tighten `dur`, run again.
   - Render: `python tools/soundlab.py compose <event> --out <game audio folder> --preview`.
6. **Report:** event -> layers used (by role) -> what to listen for (timing of transient vs whoosh, muddy low end, a layer that sounds like a
   different event). High-priority sounds (player attacks, damage taken, rewards) first.

## Rules of thumb you must apply

- Fewest layers that tell the story; 2-4 is normal. Each layer one job, one band (low = weight, mid = identity, high = detail/air).
- Layer 1 carries the sound; other layers are quieter (`db` < 0) and timed from it. Contact layers within 10-20 ms of each other.
- The body layer must be the real material; sub, whoosh and sweetener may be borrowed.
- Bigger = lower, slower, longer tail, sub. Smaller = higher, shorter, no sub.
- Rewards rise and are tonal; failures fall and are duller; threats are low and announced before they hit.
- Frequent sounds (footsteps, UI, coins, gunfire) are short, soft, many variations. UI comes from one sonic family.
- Dry sounds with natural tails; no reverb unless the user asks. One style per game; prefer one pack's family per game.
- Loops (ambience, engines, charge, shields) are not composed: search, export and `loopcheck` them.

## Quick reference
```
python tools/sound_map.py list [--category combat_melee|combat_ranged|magic|ui|reward|movement|destruction|damage|creature|environment|items|scifi|vehicle|cinematic]
python tools/sound_map.py roles | materials | elements | sizes | styles
```
