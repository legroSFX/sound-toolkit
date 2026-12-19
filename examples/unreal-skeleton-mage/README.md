# Unreal 4.27 demo: skeleton mage vs slime (C++)

Same game as `examples/unity-skeleton-mage`, written in C++ (`ADemoHUD` draws the pixel-art with the Canvas and runs the
story; every sound is `USoundBankLibrary::PlayEvent`). `demo.mp4`: Unreal renders the frames, the game logs which clip/pitch/volume
it picked at each event, and `make_video.py` mixes exactly those clips (a headless run cannot record engine audio).

## Re-run
1. Copy this folder to a path without spaces, copy `../unity-skeleton-mage/art/*.png` to `DemoArt/`.
2. Build: `Engine\Build\BatchFiles\Build.bat SkeletonMageEditor Win64 Development -Project=<path>\SkeletonMage.uproject`
3. Import sounds (`<event>_01..03.wav`): see `engines/unreal/import_sounds.py`, destination `/Game/Audio`.
4. `UE4Editor.exe <uproject> /Engine/Maps/Entry -game -windowed -ResX=1280 -ResY=720 -ForceRes -benchmark -fps=30 -nosound -demoOut=<folder>`
5. `python make_video.py <folder>/frames <folder>/events.json <wav folder> demo.mp4 "<title>" "<code line>"`

## Unreal 5.9
Verified: the same C++ sources compile unchanged on UE 5.9.0 (VS 2022 Build Tools), the sound import passes (21 assets) and the game
runs the same story (385 frames, 28 events). Changes needed: set `EngineAssociation` to `5.9` in the `.uproject`, and in both
`Source/*.Target.cs` use `DefaultBuildSettings = BuildSettingsVersion.Latest;` and
`IncludeOrderVersion = EngineIncludeOrderVersion.Latest;` (not available in 4.27). Use `UnrealEditor.exe` / `UnrealEditor-Cmd.exe`.

## Frost variant (`demo_frost.mp4`)
Same game, `-theme=frost`: 5 rapid frost bolts, the slime freezes on every hit and shatters on the last one. Art in `art_frost/`
(`-artDir=<folder>`), sounds composed with `recipes/examples/frostbolt_cast.json`, `frostbolt_release.json`, `slime_shatter.json`
plus ready families `ice_magic_impact` (frostbolt_hit) and `combat_ice_punch_kick` (slime_freeze).
Run: add `-theme=frost -artDir=<art_frost folder>` to the command in step 4.
