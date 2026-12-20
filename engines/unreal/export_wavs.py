"""Export every SoundWave asset below /Game/Imported to .wav files (UE 4.27 .. 5.x). Used by `soundlab unreal-export`.

Environment: SOUNDBANK_OUT = output folder (must exist). Run through UnrealEditor-Cmd.exe (-run=pythonscript -script=<path without spaces>).
Output names keep the asset name (coin_pickup_01.uasset -> coin_pickup_01.wav); a name that appears twice gets its folder as a prefix.
"""
import os
import unreal

OUT = os.environ.get("SOUNDBANK_OUT")
ROOT = os.environ.get("SOUNDBANK_ROOT", "/Game/Imported")
if not OUT or not os.path.isdir(OUT):
    raise SystemExit("set SOUNDBANK_OUT to an existing folder")

reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous([ROOT], True)


def class_name(ad):
    try:
        return str(ad.asset_class_path.asset_name)        # UE 5.1+
    except Exception:
        return str(ad.asset_class)                        # UE 4.27 .. 5.0


waves = [ad for ad in reg.get_assets_by_path(ROOT, recursive=True) if class_name(ad) == "SoundWave"]
used, ok, failed = set(), 0, []
for ad in sorted(waves, key=lambda a: str(a.package_name)):
    name = str(ad.asset_name)
    if name.lower() in used:
        name = str(ad.package_path).replace(ROOT, "").strip("/").replace("/", "_") + "_" + name
    used.add(name.lower())
    path = os.path.join(OUT, name + ".wav")
    try:
        wave = ad.get_asset()
        task = unreal.AssetExportTask()
        task.object = wave
        task.filename = path
        task.automated = True
        task.prompt = False
        task.replace_identical = True
        good = bool(unreal.Exporter.run_asset_export_task(task)) and os.path.exists(path) and os.path.getsize(path) > 100
    except Exception as e:
        unreal.log_warning("SOUNDBANK export error %s: %s" % (name, e))
        good = False
    if good:
        ok += 1
    else:
        failed.append(name)
unreal.log("SOUNDBANK EXPORTED %d of %d SoundWave assets" % (ok, len(waves)))
if failed:
    unreal.log_warning("SOUNDBANK FAILED: " + ", ".join(failed[:40]))
unreal.log("SOUNDBANK EXPORT PASS" if waves and not failed else "SOUNDBANK EXPORT FAIL")
