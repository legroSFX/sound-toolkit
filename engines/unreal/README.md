# Unreal Engine

1. Enable plugins in the `.uproject`: `PythonScriptPlugin` and `EditorScriptingUtilities` (restart not needed for commandlets).
2. Copy the chosen files to a folder (`<event>_01..03.wav`), then import them with `import_sounds.py` (see its header).
   Do not hand-edit `.uasset` files. The script path passed to `-script=` must have no spaces.
3. Playback: copy `SoundBankLibrary.h/.cpp` into the project's game module (module needs `Core, CoreUObject, Engine`).
   `USoundBankLibrary::PlayEvent(this, TEXT("fireball_hit"))` (or the Blueprint node "Play Event") loads `/Game/Audio/<event>_NN`,
   picks a random variant (never the same twice in a row) with pitch 0.97..1.03 and volume -1..0 dB.
   C++ needs Visual Studio 2019 Build Tools (C++ workload + Windows 10 SDK 19041 + .NET 4.6.2 targeting pack).
   Blueprint-only project without a compiler: build the same logic with a Blueprint Function Library (Random Integer in Range, Play Sound 2D).
4. Tell the user to press Play and listen: tests check import and logic, not how it sounds.

## Fab packs (the other direction)
Fab/Unreal packs store sounds as `.uasset` SoundWave assets. `python tools/soundlab.py unreal-export <Content folder or .uproject> --out <folder>`
copies them to a scratch project and runs `export_wavs.py` in `UnrealEditor-Cmd`. Verified on UE 5.9: 21 of 21 assets of the demo project exported;
compared with the original sources they match sample for sample (worst difference 2.3 LSB: Unreal exports 16-bit, the sources were 24-bit).
Assets saved by a newer Unreal version than the installed one cannot be loaded. Only SoundWave assets are exported.
