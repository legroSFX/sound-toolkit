# Composer kit: what to record to make composed sounds better

`python tools/soundlab.py gaps` lists template layers that the registered packs serve poorly (fewer than 3 families found, or
fewer than 2 whose measured features match the layer kind). Checked against the LegroSFX library (3,545 files): 5 weak layers of 45 templates.

| Template | Layer | What is missing | Record / add |
|---|---|---|---|
| heal_cast | whoosh | only 1 soft airy swell | 8 soft airy swells, 0.6-1.2 s, no tonal pitch |
| lightning_strike | thunder | 1 usable thunder family | 6 close thunder cracks with a short tail |
| punch_hit | hit | only 1 dry body punch | 8 dry punch/slap hits, no gore wetness |
| quest_complete, upgrade_craft | sweet (tonal) | the same level-up tone is used by both | 10 bright shimmer/chime tails, 0.8-1.5 s |

General additions that lift many templates at once (dry, short, mono-compatible, 3+ takes each):
- 15-20 sparkles/chimes, 10 sub thumps (40-80 Hz, 0.4-1 s), 10 air whooshes of different length, 10 metal rings, 10 cloth movements
- 8 flesh/body hits (not gore), 8 glass shards, 6 thunder cracks
Every addition is picked up by all templates after `pack add` + `reindex`; no template needs editing.

## Findings with all 11 packs registered (not only LegroSFX)
`search chime`, `search shimmer`, `search sparkle` return nothing in any pack. Short thunder cracks exist only inside long thunder/rain loops
(`farm_game_sound_effect__thunder`, 12 takes of 7.9 s). Weak layers there: heal_cast (heal), lightning_strike (thunder), teleport (charge),
frostbolt_impact (body), slime_attack (slap). Chimes/sparkles/shimmers are the biggest missing group: record them, or add a small tonal pack.

Update: 94 `layer_*` files (chimes, shimmers, pads, drones, stingers) made from the author's raw synth recordings now fill the chime/shimmer gap
inside the LegroSFX folder. Packs without them still work: those layers are optional.

## Re-measured on the 4,052-file LegroSFX folder (after the `layer_*` and machine-loop additions)
`gaps` reports 8 weak layers of 45 templates:

| Template | Layer | Found / fit | To record |
|---|---|---|---|
| heal_cast | whoosh | 6 / 1 | soft airy swells, 0.6-1.2 s, no tonal pitch |
| lightning_strike | thunder | 1 / 1 | close thunder cracks with a short tail |
| punch_hit | hit | 6 / 1 | dry body punches/slaps |
| quest_complete, upgrade_craft | sweet / success (tonal) | 6 / 1 | more bright tonal tails (these two share one level-up tone) |
| level_up, quest_complete | chime | 2 / 2 | a few more short bright chimes (layer is optional) |
| magic_projectile | sparkle | 2 / 2 | more short sparkle stingers (layer is optional) |
