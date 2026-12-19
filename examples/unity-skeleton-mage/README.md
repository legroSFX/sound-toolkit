# Unity demo: skeleton mage vs slime (pixel art)

A tiny game used to test the sound workflow end to end. Every sound is a plain `SoundManager.Play("<event>")` call
(`footstep`, `fireball_cast`, `fireball_hit`, `slime_hurt`, `slime_die`, `coin_pickup`). The 3 variations of each event
were produced with the toolkit:

- ready families exported with `soundlab.py export` (`fireball_hit`, `slime_hurt`, `footstep`, `coin_pickup`)
- composed with recipes (`recipes/examples/fireball_cast.json`, `recipes/examples/slime_die.json`)

`demo.mp4` was made headless: Unity 6 renders the frames, the game logs which clip/pitch/volume it picked at each
event time, and `make_video.py` mixes exactly those clips into the audio track (a headless run cannot record
engine audio output).

## Re-run
1. New Unity 6 project. Copy `engines/unity/SoundManager.cs` and `DemoRunner.cs` to `Assets/Scripts`, `DemoBuilder.cs` to `Assets/Editor`,
   `art/*.png` to `Assets/DemoArt`, the event sounds (`<event>_01..03.wav`) to `Assets/Resources/Audio`.
2. `Unity.exe -batchmode -projectPath <proj> -executeMethod DemoBuilder.Run -demoOut <out>` (no `-nographics`)
3. `python make_video.py <out>/frames <out>/events.json <Assets/Resources/Audio> demo.mp4 "<title>" "<code line>"`
