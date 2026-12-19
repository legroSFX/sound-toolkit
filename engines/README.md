# Engine integration notes (for Claude)

Sound files are named `<event>_01.wav .. <event>_03.wav` in every engine. Playback = random variant (never the same
twice in a row) + small pitch/volume jitter. Verified status:

| Engine | Import / assets | Playback code | Verified |
|---|---|---|---|
| Unity 2022.3 and Unity 6 (6000.3) | `Assets/Resources/Audio/` | `engines/unity/SoundManager.cs` (`SoundManager.Play("event")`) | yes, batchmode test `engines/unity/SoundBankTest.cs` (`-executeMethod SoundBankTest.Run`) |
| Unreal 4.27 and 5.9 (verified on both; 5.9 uses `UnrealEditor-Cmd.exe` and VS 2022 Build Tools; its `*.Target.cs` need `DefaultBuildSettings = BuildSettingsVersion.Latest; IncludeOrderVersion = EngineIncludeOrderVersion.Latest;`) | `engines/unreal/import_sounds.py` -> `/Game/Audio/<event>_NN` | `engines/unreal/SoundBankLibrary.h/.cpp` (`USoundBankLibrary::PlayEvent`, also a Blueprint node) | yes: import test, plus the C++ compiled (VS 2019 Build Tools) and ran in the demo `examples/unreal-skeleton-mage` |
| Godot 4 | copy to `res://audio/`, autoload `engines/godot/SoundBank.gd` (`SoundBank.play("event")`) | write GDScript with a random pick | tested by the author in a real project; `examples/godot-test` passes headless on Godot 4.7.2 (3 takes, no repeats, jitter in range) |

Demo projects (pixel-art game using these sounds, each with a video): `examples/unity-skeleton-mage`, `examples/unreal-skeleton-mage`.

Always report to the user what you could and could not verify.

## FMOD
`python tools/soundlab.py fmod <folder> --out make_events.js` writes an FMOD Studio script: per event a Multi instrument (default Shuffle playlist,
no take twice in a row for 3+ takes) with Randomizer modulators on volume (+-1 dB) and pitch (+-0.5 semitone). Verified by running it with
`fmodstudiocl.exe -script` on a copy of the FMOD example project (2.02.15): events created with 3 sounds + 2 modulators, `-build` succeeded.
FMOD Studio 2.03 refuses projects saved by older versions in command-line mode: open and migrate the project in the Studio UI first.
