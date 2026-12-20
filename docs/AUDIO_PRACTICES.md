# Audio practices (read before wiring sounds into a game)

Collected from the engines' own documentation and from community write-ups (Splice, Audiokinetic, Designing Sound, Unity/Godot forums).
Community points are marked **(opinion)** when they come from one source. Paraphrased; check the linked pages if a detail matters.

## Wiring rules (all engines)
1. **One player per simultaneous sound.** Pitch belongs to the audio source/player. A shared source re-pitches sounds that are still playing (fixed in `engines/unity/SoundManager.cs`: pool of 12 sources).
2. **Route SFX through a bus/mixer group** (Unity AudioMixerGroup, Godot bus `SFX`, Unreal Sound Class/Submix) so the player's volume setting works. Godot silently falls back to Master when a bus name is wrong: check that it exists.
3. **Limit voices.** Fast events (footsteps, gunfire, coins) must not stack without limit. Unity: pool size / `numRealVoices`; Godot: `max_polyphony` (default 1, the newest cuts the oldest); Unreal: a Sound Concurrency asset (Max Count, rule Stop Oldest or Stop Quietest, Retrigger Time for very fast repeats).
4. **No same take twice in a row**, and the order should not be a visible cycle. With only 3 takes, "not the previous one" leaves 2 choices; a shuffle bag (play all takes before any repeat) is less predictable. `SoundManager.cs`, `SoundBank.gd` and `SoundBankLibrary.cpp` use a shuffle bag (the first take of a new round is never the one just played). Godot: `AudioStreamRandomizer` with `PLAYBACK_RANDOM_NO_REPEATS`; Unreal Sound Cue Random node "Randomize Without Replacement".
5. **Jitter is small.** Our default is +-3 % pitch, +-1 dB. Examples in forums go to +-10 % for noisy sounds **(opinion)**; large shifts dull highs and sound wrong on tonal/metallic sounds, so keep tonal sounds (chimes, bells, level-up) at +-1-2 %.
6. **Do not randomise everything.** UI confirms and recognition cues should stay consistent **(opinion)**.
7. **No reverb baked into the sounds.** Long baked tails tire the ear when a sound repeats; let the engine's reverb bus add space (this is why composed sounds only get a dry natural tail).
8. **Number of variants:** 3 is the minimum, 4+ typical, 5+ for footsteps, 10+ for sounds that overlap a lot (rough consensus, no standard). Layering multiplies variety: 5 takes x 3 layers = 125 combinations, which is why `compose` picks different takes per layer.
9. **Footsteps:** surface-aware sets (one set per material), several movement types (walk, run, land), triggered from animation events, ~5-7 takes each.

## Import settings
- **Unity:** short SFX = *Decompress On Load*, format PCM (shortest/most important) or ADPCM (frequent noisy sounds, ~3.5x smaller). Long ambience/music = Compressed In Memory or Streaming. Keep *Preload Audio Data* on or the first play can stall.
- **Godot:** web exports need the *Stream* playback mode for bus effects to work. Keep Master at 0 dB or below.
- **Unreal:** assign a Sound Class and an Attenuation setting. A Sound Cue without Attenuation is not positioned in 3D and plays at the same level at any distance. Sound Cues are the older system, MetaSounds the newer one.
- `volumeScale` above 1 can clip in Unity: do not boost in code, fix the level in the file or the mixer.

## Levels
- Our composed sounds are peak-normalised to -3 dBFS, which matches the common advice of peaks at -3 dBFS or lower for SFX.
- Platform loudness numbers are for the whole mix, not per sound: about -24 LUFS integrated on console/TV, -16 to -18 LUFS on mobile/handheld. Test on headphones and on a small speaker.
- Very quiet ambience loops: ask the user before boosting (see CLAUDE.md).

## Common beginner mistakes
Adding audio late; clipping from bad level management; repetition fatigue; empty ambience; too many sounds at once (priority/ducking); never testing on headphones; delayed or missing feedback on input.

## Not verified / open
Unity per-call pitch with pooled sources and Unreal Sound Class/Submix defaults were not checked against the official pages; UI-sound practice and loop-click fixes were not researched (Reddit and GDC Vault pages did not surface). Treat those areas as open.

## Sources
Unity: docs.unity.com (AudioSource.PlayOneShot, AudioClip import settings, AudioMixer, AudioConfiguration). Godot: docs.godotengine.org (AudioStreamRandomizer, AudioStreamPlayer, Audio buses).
Unreal: dev.epicgames.com (Sound Concurrency reference, Sound Cue reference, MetaSounds). Community: splice.com weapon-sound design, audiokinetic.com blog (HDR, voice optimisation),
designingsound.org (loudness ranges), audiogang.org mix reference levels, discussions.unity.com (overlapping sounds, pitch randomisation).
