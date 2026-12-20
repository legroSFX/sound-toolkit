# Composed-sounds demo scene (60 s pixel-art RPG)

A small scripted scene used to **listen to composed sounds in context**: arrow shot, fireball and frostbolt casts, heal, buff,
teleport, summon, an ogre fight, explosion, coins, chest, level up, quest complete. Each caption shows which layer roles
were mixed for the sound that plays at that moment. No audio is stored in this repo.

## Make it
1. Register your packs, then compose each event of the timeline (`EV` list in `scene.py`) into one folder, 3 variations each, with `--preview`
   so the layer names are written to `<folder>/_layers/*.json`:
   ```
   python tools/soundlab.py compose fireball_cast --as fireball_cast --out scene_audio --count 3 --preview
   ```
   (repeat for every event name used in `EV`; add `footsteps_forest_01..05.wav` and `ambience_night_forest_loop_01.wav` to the same folder)
2. From this folder (needs numpy, Pillow, ffmpeg):
   ```
   set SCENE_AUDIO=<path of scene_audio>        (default: ./scene_audio)
   python scene.py scene_video.mp4              # silent video, 960x540, 30 fps
   python mix.py                                # writes mix.wav
   ffmpeg -i scene_video.mp4 -i mix.wav -c:v copy -c:a aac -shortest demo.mp4
   ```
`python scene.py <folder> 1` renders still check frames instead of the full video.

The quiet ambience loop is scaled up **only inside this mix** (see `mix.py`); the pack file itself is unchanged.
