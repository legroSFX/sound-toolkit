# Engine integration notes (for Claude)

Sound files are named `<event>_01.wav .. <event>_03.wav` in every engine. Playback = random variant (never the same
twice in a row) + small pitch/volume jitter. Verified status:

| Engine | Import / assets | Playback code | Verified |
|---|---|---|---|
| Unity 2022.3 and Unity 6 (6000.3) | `Assets/Resources/Audio/` | `engines/unity/SoundManager.cs` (`SoundManager.Play("event")`) | yes, batchmode test `engines/unity/SoundBankTest.cs` (`-executeMethod SoundBankTest.Run`) |
| Unreal 4.27 and 5.9 (verified on both; 5.9 uses `UnrealEditor-Cmd.exe` and VS 2022 Build Tools; its `*.Target.cs` need `DefaultBuildSettings = BuildSettingsVersion.Latest; IncludeOrderVersion = EngineIncludeOrderVersion.Latest;`) | `engines/unreal/import_sounds.py` -> `/Game/Audio/<event>_NN` | `engines/unreal/SoundBankLibrary.h/.cpp` (`USoundBankLibrary::PlayEvent`, also a Blueprint node) | yes: import test, plus the C++ compiled (VS 2019 Build Tools) and ran in the demo `examples/unreal-skeleton-mage` |
| Godot 4 | copy to `res://audio/`, autoload `engines/godot/SoundBank.gd` (`SoundBank.play("event")`) | write GDScript with a random pick | tested by the author in a real project; `examples/godot-test` passes headless on Godot 4.7.2 (3 takes, no repeats, jitter in range) |

Demo projects (pixel-art game using these sounds, each with a video): `examples/unity-skeleton-mage`, `examples/unreal-skeleton-mage`.

Always report to the user what you could and could not verify. Best practices for wiring (pools, buses, voice limits, import settings): `docs/AUDIO_PRACTICES.md`.
Shuffle-bag take picking (all takes play once before any repeats) is in all three engines: Unity and Godot tests pass; Unreal 5.9 compiled and ran the demo (15 footstep plays = 5 complete rounds of 3, no repeat in a row).
Unity `SoundManager` uses a pool of 12 AudioSources (compiled and batch-tested in Unity 6000.3; the test covers variant picking, not actual audio output).

## FMOD
`python tools/soundlab.py fmod <folder> --out make_events.js` writes an FMOD Studio script: per event a Multi instrument (default Shuffle playlist,
no take twice in a row for 3+ takes) with Randomizer modulators on volume (+-1 dB) and pitch (+-0.5 semitone). Verified by running it with
`fmodstudiocl.exe -script` on a copy of the FMOD example project (2.02.15): events created with 3 sounds + 2 modulators, `-build` succeeded.
FMOD Studio 2.03 refuses projects saved by older versions in command-line mode: open and migrate the project in the Studio UI first.

## Where purchased packs live (`soundlab find-packs`)
- **Unity Asset Store:** downloads are `.unitypackage` files in `%APPDATA%\Unity\Asset Store-5.x\<publisher>\<category>\` (macOS `~/Library/Unity/Asset Store-5.x`). After "Import" the audio is a normal `.wav` in the project's `Assets` folder.
  `import <file>.unitypackage` extracts only the audio (verified on a real cached package: 17 files).
- **Fab / Unreal:** the Epic Games Launcher keeps downloads in its vault cache (default `C:\ProgramData\Epic\EpicGamesLauncher\VaultCache`, configurable in launcher settings; `find-packs` also reads the configured path).
  This location is from documentation and memory: the launcher is not installed on the development machine, so it is NOT verified. If `find-packs` shows nothing, ask the user for the folder (or the project they added the pack to) and use `import`.
  `import` of a `.zip` or project containing Unreal assets was verified end to end with a real UE 4.27 pack (380 files, identical to the original wavs).
