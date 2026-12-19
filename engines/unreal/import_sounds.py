"""Import all .wav files of a folder into the Unreal project as SoundWave assets (UE 4.27 .. 5.x).

Run from the project root (needs plugins PythonScriptPlugin + EditorScriptingUtilities enabled in the .uproject):

  set SOUNDBANK_SRC=C:\path\to\game_audio_folder
  set SOUNDBANK_DEST=/Game/Audio
  UE4Editor-Cmd.exe "<Project>.uproject" -run=pythonscript -script=<path WITHOUT spaces>\import_sounds.py -unattended -nullrhi

Notes: the -script path must not contain spaces (copy this file to e.g. C:\sbtest\ first). Use UnrealEditor-Cmd.exe on UE5.
Files are named <event>_01.wav .. _03.wav; the asset names stay the same (/Game/Audio/<event>_01).
"""
import os
import unreal

SRC = os.environ.get("SOUNDBANK_SRC")
DEST = os.environ.get("SOUNDBANK_DEST", "/Game/Audio")
if not SRC or not os.path.isdir(SRC):
    raise SystemExit("set SOUNDBANK_SRC to the folder with the .wav files")

tasks = []
for f in sorted(os.listdir(SRC)):
    if f.lower().endswith(".wav"):
        t = unreal.AssetImportTask()
        t.filename = os.path.join(SRC, f)
        t.destination_path = DEST
        t.replace_existing = True
        t.automated = True
        t.save = True
        tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

events = {}
for t in tasks:
    name = os.path.splitext(os.path.basename(t.filename))[0]
    asset = unreal.EditorAssetLibrary.load_asset("%s/%s" % (DEST, name))
    ok = asset is not None and asset.get_editor_property("duration") > 0.05
    events.setdefault(name.rsplit("_", 1)[0], []).append(ok)
bad = [e for e, v in events.items() if not all(v)]
for e, v in sorted(events.items()):
    unreal.log("SOUNDBANK %s: %d/%d assets OK" % (e, sum(v), len(v)))
unreal.log("SOUNDBANK IMPORT PASS" if not bad else "SOUNDBANK IMPORT FAIL: " + ", ".join(bad))
