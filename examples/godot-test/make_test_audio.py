"""Creates synthetic placeholder takes for the headless test (the repo ships no real audio). Run once before opening the project."""
import os, wave
import numpy as np
SR = 44100
here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio")
os.makedirs(here, exist_ok=True)
rng = np.random.default_rng(1)
for name, f0 in (("arrow_shot", 440), ("coin_pickup", 880)):
    for k in (1, 2, 3):
        t = np.arange(int(0.4 * SR)) / SR
        x = 0.7 * np.sin(2 * np.pi * f0 * (1 + 0.1 * k) * t) * np.exp(-6 * t) + 0.05 * rng.standard_normal(len(t)) * np.exp(-6 * t)
        with wave.open(os.path.join(here, "%s_%02d.wav" % (name, k)), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
