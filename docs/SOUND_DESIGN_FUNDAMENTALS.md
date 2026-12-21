# Game sound design fundamentals (for the composing agent)

Read this before you design a sound that has no shipped template. `docs/SOUND_DESIGN.md` explains the compose *tool*;
this file explains the *craft*: how a sound designer decides which sounds to layer, and why.
The decisions below are also stored as data in `recipes/knowledge/sound_map.json` and are usable through
`python tools/sound_map.py` (136 common game events, roles, materials, elements, sizes).

You cannot hear. Everything here is meant to let you make the choices a sound designer makes by ear from names,
lengths and measured features, and then tell the user exactly what to check by listening.

---

## 1. What a sound is, in the terms you can control

| Property | What it means | How you control it in compose |
|---|---|---|
| **Envelope** (attack, sustain, decay) | How fast it starts, how long it holds, how it dies. Fast attack = hard, sudden, close. Slow attack = soft, distant, magical, swelling. | layer `kind` (impact = fast attack, whoosh = slow), `max`, `fade`, `tail` |
| **Frequency content** | Low (20-200 Hz) = weight and size. Mid (200 Hz-2 kHz) = identity, what the object is. High (2-20 kHz) = detail, air, sharpness, closeness. | layer roles (sub / body / transient), `pitch` |
| **Transient** | The first few milliseconds. The ear uses it to place the event in time and to recognise material. | a short `impact` layer, aligned to the visual hit |
| **Pitch** | Perceived size and speed. Lower = bigger, heavier, slower. Higher = smaller, lighter, faster. | `pitch` in semitones; sizes in sound_map |
| **Tonal vs noisy** | Tonal (a note) reads as designed, magical, UI, reward. Noisy reads as physical, real, air, debris. | `kind: tonal` vs `foley`/`whoosh` |
| **Loudness** | Importance. Players hear the loudest thing first. | `rms` (layer 1), `db` (others), engine bus |

**Psychoacoustics you must respect**
- *Masking:* two layers in the same frequency band hide each other and the result gets muddy. Pick layers from different bands.
- *Fusion:* layers starting within about 10-20 ms fuse into one event. Later than ~50 ms the ear hears two events (useful for
  "hit then debris", wrong for "transient + body").
- *Precedence:* the first transient wins. If a whoosh is louder than the impact at the moment of contact, the hit feels late.
- *Fatigue:* any sound played hundreds of times (footsteps, UI, coins, gunfire) must be short, not harsh, and have variations.

## 2. The layer roles (the vocabulary of every recipe)

Almost every game sound is 2-4 roles. Each role has one job. If two layers do the same job, remove one.

| Role | Job | Band | Level vs layer 1 | Time |
|---|---|---|---|---|
| **anticipation** | wind-up: draw, charge, ignite, inhale, servo spin-up | mid-high | it is layer 1 | before the action |
| **whoosh** | air moved; speed and direction | mid-high | -8 .. -3 dB | peaks *at* contact (`sync: peak`) |
| **transient** | the click/crack/snap that marks the exact moment | high | -2 .. 0 | at contact |
| **body** | identity: what object, which material, how hard | mid | -3 .. 0 | at contact |
| **sub** | weight, size; felt more than heard | low | -9 .. -5 | at contact, never before the transient |
| **mech** | moving parts: slide, latch, hammer, servo, chain | mid-high | -10 .. -6 | around the event |
| **foley** | small texture: cloth, leather, coins, bottle | mid-high | -10 .. -6 | 0-100 ms after |
| **debris** | aftermath: fragments, rubble, shards | mid-high | -9 .. -5 | 50-300 ms after, can run long |
| **tail** | natural end: ring, rumble, crackle, decay (never baked reverb) | full | -10 .. -4 | ends last |
| **sweetener** | stylistic colour: shimmer, chime, sparkle, tonal reward | high | -12 .. -6 | with or just after the transient; optional |
| **vocal** | creature or character voice | mid | 0 .. -3 | usually layer 1 for creatures |
| **loop** | a sustained bed: ambience, engine, charge, shield | full | single layer | loop-checked |

Weapon sound designers usually split a gunshot into the same building blocks: transient, body, sub, mechanics and tail.
Explosions follow the same logic as crack, pressure/body, weight/sub, debris and tail. A crash is impact, debris, tail.
Once you see that every sound is a story of *before, moment, after*, any new sound becomes a list of roles.

## 3. How to decide which sounds to use (the procedure)

Do this for every event before you search anything.

1. **Say what physically happens** in one sentence with verbs: *"a heavy iron gate is pulled up by chains and slams at the top."*
2. **Answer the five questions**
   - **Material:** what touches what? (iron, chain, stone) -> body, tail and debris queries (sound_map `materials`).
   - **Size / weight:** tiny, small, medium, large, huge? -> pitch, sub yes/no, tail length (sound_map `sizes`).
   - **Speed / force:** slow push or violent hit? -> fast or slow attack, whoosh length, transient strength.
   - **Energy source:** physical, mechanical, magical (which element), electric, organic/creature? -> cast, body, tail queries (`elements`).
   - **Meaning for the player:** reward, punishment, threat, information, neutral? and how important (priority)? -> tonal sweetener or not,
     rising vs falling pitch, loudness.
3. **Split it in time:** before (anticipation, whoosh) / moment (transient + body + sub) / after (debris, tail, sweetener).
4. **Pick one layer per needed role, from different bands.** Start with the fewest layers that tell the story; add a layer only when you can
   name what is missing. Professional advice is consistent here: simple is usually better, and each layer should be its own "voice"
   in its own frequency range, like instruments in an orchestra.
5. **Layer 1 carries the sound.** Put the most identifying layer first (body or vocal, or anticipation if the sound starts with a wind-up).
   Everything else is quieter (`db` negative) and offset from it (`delay`).
6. **Align transients.** Contact layers start together (within 10-20 ms). Use `sync: peak` on whooshes so their loudest point lands on the hit.
7. **Apply modifiers:** size -> pitch/tail; material -> queries; style -> sweeteners and sources (section 6).
8. **Check, do not trust names:** `capacity` (every role found?), `compose --dry` (read the chosen file names: is any obviously wrong?),
   render, `--preview`, and tell the user which layers to listen to.

With the tool:
```
python tools/sound_map.py find "portcullis slam"          # nearest known events
python tools/sound_map.py show heavy_weapon_hit           # its roles, timing and levels
python tools/sound_map.py draft door_close --material metal --size huge --as gate_slam
python tools/soundlab.py capacity gate_slam
python tools/soundlab.py compose gate_slam --dry
```
If no event is close, write the template yourself with the role table above (`docs/SOUND_DESIGN.md` section 3).

## 4. Material language (what each material sounds like)

| Material | Transient | Body | Tail / debris | Search words |
|---|---|---|---|---|
| metal | bright, sharp | clang | long ring, rattle | metal impact, clang, ring, chain |
| wood | soft click | hollow mid knock | short creak, splinters | wood impact, knock, creak, wood break |
| stone / rock | dry crack | gritty low-mid | rumble, gravel debris | rock impact, rock smash, rock debris |
| glass | very bright | thin | shatter debris, ring | glass break, shatter, glass shard |
| flesh / body | dull | low-mid thud | none (wet only for gore styles) | body impact, punch, flesh hit |
| dirt / sand / snow / grass | soft crunch | none | grains | dirt, sand, snow crunch, grass |
| water | splash | none | bubbles, drips | water splash, bubble, drip |
| ice | sharp crack | glassy | crystalline tinkle | ice crack, ice shatter, crystal |
| cloth / leather | none | soft rustle / creak | none | cloth movement, leather |
| slime | squelch | wet low-mid | drips | slime, squelch, wet |
| energy | zap | synth body | hum, buzz, sparks | electric zap, laser, energy hum |

Rule: the *body* layer must be the real material. You may cheat on sub, whoosh and sweetener, never on the body.

## 5. Size, weight and distance

| Size | Pitch | Sub | Tail | Whoosh | Debris |
|---|---|---|---|---|---|
| tiny | +4..+6 st | no | x0.6 | very short | none |
| small | +2..+3 | no | x0.8 | short | little |
| medium | 0 | optional | x1.0 | normal | normal |
| large | -2..-3 | yes | x1.3 | longer | more |
| huge | -4..-7 | required | x1.6 | slow, low | much, long |

Bigger means lower and slower; smaller means higher and faster. A boss roar is a normal roar pitched down several semitones with a sub layer;
a rat is a squeak pitched up with no sub. Distance (not sizable in compose): far sounds lose highs and transient, keep tail; leave
distance to the engine (attenuation, low-pass, reverb send) and deliver dry, close sounds.

## 6. Elements and styles

**Magic elements** (each spell = cast/anticipation + travel whoosh + impact body + element tail):

| Element | Cast | Impact body | Tail | Character |
|---|---|---|---|---|
| fire | ignite, fire whoosh | fire explosion | crackle, burn | warm, roaring, low-mid |
| ice | frost cast, cold wind | ice crack, shatter | crystalline shimmer | bright, glassy |
| lightning | electric charge | very sharp crack, zap | thunder, buzz | sharpest transient of all |
| water | water whoosh | splash | bubbles, drips | wet, mid |
| earth | rumble | rock smash | debris | heavy, low |
| wind | air whoosh | gust | wind | no hard transient |
| holy / light | holy whoosh | holy impact | chimes, shimmer pad | consonant, bright, rising |
| dark / shadow | reversed swell | dark impact | low drone | dissonant, low, reversed |
| poison / nature | hiss | acid, squelch | bubbling | organic, wet |
| arcane | synth charge | magic impact | sparkles | tonal, synthetic |

**Styles:** realistic (recorded sources only, no tonal sweeteners), stylized (exaggerated transient and whoosh, tonal sweeteners on rewards),
cartoon (pitched up, bouncy, short), retro/8-bit (only retro sources; never mix with realistic layers), sci-fi (synth, servo, energy instead of
organic foley), dark/horror (lower, dissonant, reversed, longer tails). **One game = one style.** Prefer families from one pack per game.

## 7. Meaning: reward, punishment, information

- Positive feedback (confirm, pickup, level up, heal, quest done): tonal, consonant, **rising** pitch, bright.
- Negative feedback (error, fail, debuff, low health, death): **falling**, lower, detuned or dissonant, duller.
- Threat (enemy wind-up, boss): low, sub, slow attack, rising tension; make it audible *before* the hit (anticipation layer).
- Information (UI navigation, ticks): neutral, short, quiet, no tonal resolution.
- Bigger reward = longer, more layers, more highs (coin < item < rare loot < level up < quest complete). Keep that ladder consistent.

## 8. Game-specific rules (what makes game audio different from film)

1. **Short and dry.** Most one-shots are 0.1-2 s. No baked reverb: the engine owns the room. Give a natural tail instead.
2. **Variations.** At least 3 per event, 8-10 for very frequent ones (footsteps, gunfire, coins, hits). Every variation from different takes.
3. **Randomise at playback.** ±3 % pitch and ±1 dB is the default; tonal sounds (UI, rewards) get less pitch jitter.
4. **Frequency of play decides loudness and harshness.** The more often it plays, the quieter, shorter and softer it must be (UI and footsteps).
5. **Priority (mix hierarchy):** dialogue > player feedback (own attacks, damage taken, pickups) > enemy threats > other SFX > music > ambience.
   Player sounds are fuller (more layers, sub); the same action by an NPC can be simpler and quieter.
6. **Gameplay clarity beats realism.** A critical hit must sound different from a normal hit (add sub + bright sweetener); an empty gun must click.
7. **Split long actions into engine events** (reload steps, charge loop + release, shot + separate environment tail) so animation and code
   can trigger them. Compose makes one-shots; loops come from packs (`search`, `loopcheck`).
8. **UI is a family.** All UI sounds come from one source palette and processing; the rest of the set can be pitched or shortened versions of
   one confirm sound. Taps 30-150 ms, notifications up to ~500 ms, mixed below gameplay.
9. **Mono-compatible, peak-safe:** compose normalises; positional (3D) sounds should be mono.

## 9. The most common game sounds (what a typical game needs)

Grouped as checklists usually are (UI, player actions, combat, damage/health, items, environment, characters, sci-fi/magic, notifications).
`python tools/sound_map.py list` prints all 136 events; the ones every action/RPG game asks for first:

- **UI:** hover, click, confirm, back, error, open/close panel, tab, notification, purchase, text blip
- **Rewards:** coin, item pickup, rare loot, XP, level up, quest complete, chest open, achievement
- **Movement:** footsteps per surface, jump, land, dash/roll, armor/cloth movement, climb, swim
- **Melee:** swing, slash hit, clash/parry, block, punch, kick, heavy hit, critical hit, draw/sheathe
- **Ranged:** bow shot, arrow impact, gunshots (pistol/rifle/shotgun), reload, dry fire, bullet impact per material, whiz-by, throw, rocket
- **Destruction:** small/big explosion, crate, glass, rock, collapse, metal crash
- **Magic:** cast/impact per element, heal, buff, debuff, teleport, summon, projectile, shield, fizzle, charge loop
- **Damage/health:** player hurt/death, enemy hurt/death, potion, low-health heartbeat, armor break, respawn
- **Creatures:** growl, boss roar, zombie, slime, small critter, wings, heavy footsteps
- **World:** doors (open/close/locked), lever, mechanism loop, trap, splash, fire loop, ambience, rain, wind, thunder
- **Items:** equip armor/weapon, bag, eat, craft, key unlock, page turn, dig, chop
- **Sci-fi / cinematic:** laser, shield hit, power up/down, beep, servo, sci-fi door, stinger, riser, trailer hit, transition whoosh

## 10. Recipes in short (role: what to search)

| Sound | Layers |
|---|---|
| sword slash hit | whoosh (sync peak) + metal transient + body impact -8 dB |
| gunshot | transient crack + sub -8 + mech -10 (+ optional tail as separate event) |
| explosion | boom body + sub -7 + debris +250 ms -6 (rock explosion: + rock smash transient) |
| rock smash | rock impact + rock debris -5 + optional sub |
| arrow shot | bow pull (layer 1) + whoosh at release -4 + release snap -1 |
| fireball cast / impact | ignite + fire whoosh + crackle / fire explosion + crackle + sub |
| ice impact | ice crack + shatter debris + shimmer tail |
| lightning strike | electric crack + thunder sub + buzz tail |
| heal | holy tonal + soft whoosh + shimmer pad |
| level up | tonal jingle + tonal tail + bright chime |
| coin | collect ping + coin foley -6 |
| footstep | surface impact (heel) + cloth -12 (armor layer for armored characters) |
| door slam | handle/latch + door impact; huge gate: + sub + metal ring tail |
| boss roar | monster roar pitched down + sub + quiet explosion boom |
| UI confirm / error | click + rising tonal ping / click + falling or buzzy tone |
| shield block | metal/wood transient + sub -8 + armor rattle -10 |
| critical hit | normal hit + sub + bright sweetener |
| creature voice | real animal/human vocal as base, pitched for size, layered with a second animal for texture |

## 11. Tags and names (how to search a pack well)

Search matches words in file and folder names, so think like the person who named the files:
- Use the object and the action, singular, English: `door close`, `metal impact`, `bow release`. Add the material or element as a separate word.
- Many commercial libraries follow the **Universal Category System (UCS)**: file names start with a category code, then a short description
  (for example a footsteps file starts with a FOOTSTEPS code, a gun file with a GUNS code). The `ucs` field of each sound_map event names the
  UCS top-level category, so when a pack is UCS-named, add that category word or code to the query.
- Synonyms matter more than adjectives: give 2-3 nouns per role (`whoosh`, `swoosh`, `swing`) before adding style words.
- `avoid` keeps wrong families out (element words for non-magic sounds, `gore` for clean hits, `ui_` for world sounds).

## 12. What to tell the user after composing

- which events were composed and from which layers (the role names make this readable),
- which layers are the riskiest by name (e.g. a "body impact" that might be gore, a whoosh that might be magic),
- which sounds to audition first (high priority ones: player attacks, damage, rewards),
- which roles were `MISSING` and what to record or buy (see `docs/COMPOSER_KIT.md`).

## 13. Behaviours to refuse, and how to tag feedback

Refuse these (they produce muddy, unreadable sounds):
- using every file named "sword" for every sword event; a swing and an impact are different events with different layers;
- adding a layer before you can name the missing role; two layers that do the same job (same transient, band or material) are masking each other;
- assuming a sub layer always adds power (it only helps size and weight, and eats headroom on small speakers);
- using a UI click as a sword transient, or any file whose family does not match the role (check the name, `kind` and `compose --dry`);
- claiming you listened to or measured something you did not: report confidence, and say what the user should check by ear.

When the user reacts to a result, ask for a tag instead of good/bad, and write it to `recipes/feedback.json` (`avoid` / `prefer`):
wrong material, transient too soft, body too boomy, tail too long, repeated variation, UI too loud, layer is a different event.
Mute-test advice for the user: listen to the mix, then each layer alone (`--preview`), then the mix without the suspect layer.

In the final report also list **rejected candidates and why**, when you rejected any (wrong family, duplicate role, too long).

## Sources

The rules above are distilled from these, plus the existing toolkit docs:
- Game Audio Learning, learning roadmap "Sound Design Basics" and "Sound Design Techniques (Audio Editing, Processing & Layering)":
  https://www.gameaudiolearning.com/learningroadmap#sounddesign , https://www.gameaudiolearning.com/knowledgebase/how-to-process-and-edit-audio-for-games
- Free Audio Resources sheet (learning resources: Marshall McGee, Tonebenders, Randy Thom, Sound Designer's Pokedex):
  https://docs.google.com/spreadsheets/d/1UEY8T8ClI2XHDnALzWf_x4MZGKoHPNYHlf2CqStSGWQ
- Chuck Russom, using sound libraries (rock explosion recipe, fewest layers, orchestra voices): https://designingsound.org/2010/04/chuck-russom-special-using-sound-libraries/
- Splice, how to design a weapon sound for video games: https://splice.com/blog/design-weapon-sound-video-games/
- Lior Tega, FPS gun sound design (transient/body/sub/mech/tail) and types of sound effects: https://www.liortega.com/post/first-person-shooter-gun-sound-design , https://www.liortega.com/post/types-of-sound-effects
- Explosion layering: https://reaper.blog/2019/06/explosion-sound-design-in-reaper , https://sonilo.com/ai-music/explosion-sound-effect-guide
- Creature design: https://violetrecording.com/how-to-design-a-creature-sound/ , https://sound-ideas.com/blogs/sound-ideas/designing-creature-voices-part-2
- UI audio: https://www.audiokinetic.com/en/blog/approaching-ui-audio-ui-design-perspective-1 , https://violetrecording.com/how-to-design-ui-sounds/ , https://bugnet.io/blog/ui-sound-design-for-indie-games
- Whooshes (weight: bigger = lower and slower): https://www.krotosaudio.com/?p=1006981
- Footsteps (heel + scuff, variations): https://violetrecording.com/how-to-make-footstep-sounds/
- Universal Category System (UCS 8.2.1, the industry taxonomy; the `ucs` field holds its top-level category name): https://universalcategorysystem.com/
