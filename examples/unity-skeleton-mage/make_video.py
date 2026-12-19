"""Build a demo video from captured frames + the sound-event log (events.json).

Audio is mixed offline from the exact clips/pitch/volume the game picked at each event time, because a headless
engine run cannot record its audio output. Usage:
  python make_video.py <frames_dir> <events.json> <audio_dir> <out.mp4> "<title line>" "<code line>"
"""
import json, os, subprocess, sys, wave
import numpy as np

frames, events_json, audio_dir, out, title, codeline = sys.argv[1:7]
d = json.load(open(events_json))
fps, dur = d["fps"], d["duration"]
SR = 44100

def load(path):
    # Decode with ffmpeg: source WAVs may be 16/24/32-bit or float (reading them as 16-bit gives white noise).
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2), SR

tail = 1.5
buf = np.zeros((int((dur + tail) * SR), 2), dtype=np.float32)
for e in d["events"]:
    x, sr = load(os.path.join(audio_dir, e["clip"] + ".wav"))
    n = int(len(x) / e["pitch"])
    idx = np.linspace(0, len(x) - 1, n)
    y = np.stack([np.interp(idx, np.arange(len(x)), x[:, c]) for c in (0, 1)], axis=1) * (10 ** (e["db"] / 20.0))
    o = int(e["t"] * SR); m = min(len(y), len(buf) - o)
    buf[o:o + m] += y[:m]
pk = float(np.max(np.abs(buf)))
if pk > 0.89: buf *= 0.89 / pk
wav = os.path.splitext(out)[0] + "_audio.wav"
with wave.open(wav, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((buf * 32767).astype("<i2").tobytes())

import shutil
workdir = os.path.dirname(os.path.abspath(out))
shutil.copy("C:/Windows/Fonts/consola.ttf", os.path.join(workdir, "_font.ttf"))
font = "_font.ttf"
def esc(s): return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "")
rows = list(dict.fromkeys(e["ev"] for e in d["events"]))
H = 14 + 26 * len(rows)
f = [
 "drawbox=x=0:y=0:w=iw:h=64:color=black@0.55:t=fill",
 "drawtext=fontfile=%s:text='%s':fontcolor=white:fontsize=26:x=20:y=10" % (font, esc(title)),
 "drawtext=fontfile=%s:text='%s':fontcolor=0xffc857:fontsize=20:x=20:y=38" % (font, esc(codeline)),
 "drawbox=x=0:y=ih-%d:w=470:h=%d:color=black@0.6:t=fill" % (H, H),
]
for r, name in enumerate(rows):
    y = 720 - H + 8 + r * 26
    f.append("drawtext=fontfile=%s:text='%s':fontcolor=0x6b6b80:fontsize=20:x=16:y=%d" % (font, esc(name), y))
    for e in d["events"]:
        if e["ev"] == name:
            f.append("drawtext=fontfile=%s:text='%s  ->  %s.wav':fontcolor=0x9be564:fontsize=20:x=16:y=%d:enable='between(t,%.2f,%.2f)'" % (font, esc(name), esc(e["clip"]), y, e["t"], e["t"] + 1.2))
open(os.path.splitext(out)[0] + "_filter.txt", "w").write(",".join(f))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", os.path.abspath(os.path.join(frames, "f_%05d.png")), "-i", os.path.abspath(wav),
                "-/filter:v", os.path.abspath(os.path.splitext(out)[0] + "_filter.txt"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k", "-shortest", os.path.abspath(out)], check=True, cwd=workdir)
print("video:", out, "%.1fs" % dur)
