"""End-to-end tests on a synthetic sound pack, in a throw-away copy of the toolkit (your own packs and config are never touched).
Run:  python -m unittest discover tests -v      (needs numpy and ffmpeg, like the toolkit)"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 44100
NAMES = ["bow_pull", "combat_whoosh", "swoosh_air", "bow_release_hit", "bow_release", "leather_bow_stress_pull"]


def write_wav(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def tone(rng, dur, f0, noise=0.2, decay=4.0):
    t = np.arange(int(dur * SR)) / SR
    x = np.sin(2 * np.pi * f0 * t) * np.exp(-decay * t) + noise * rng.standard_normal(len(t)) * np.exp(-decay * t)
    return 0.8 * x / (np.max(np.abs(x)) + 1e-9)


class ToolkitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="sbtest_")
        cls.home = os.path.join(cls.tmp, "toolkit")
        os.makedirs(cls.home)
        for d in ("tools", "recipes"):
            shutil.copytree(os.path.join(REPO, d), os.path.join(cls.home, d), ignore=shutil.ignore_patterns("__pycache__", "custom"))
        os.makedirs(os.path.join(cls.home, "recipes", "custom"), exist_ok=True)
        cls.pack = os.path.join(cls.tmp, "pack")
        os.makedirs(cls.pack)
        rng = np.random.default_rng(1)
        for i, name in enumerate(NAMES):
            for k in range(1, 5):
                write_wav(os.path.join(cls.pack, "%s_%02d.wav" % (name, k)), tone(rng, 0.25 + 0.1 * (i % 3) + 0.03 * k, 300 + 120 * i + 20 * k))
        cls.run_cli("pack", "add", cls.pack)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def run_cli(cls, *args, check=True):
        r = subprocess.run([sys.executable, os.path.join(cls.home, "tools", "soundlab.py"), *args], capture_output=True, text=True, cwd=cls.home)
        if check and r.returncode:
            raise AssertionError("soundlab %s failed:\n%s\n%s" % (" ".join(args), r.stdout, r.stderr))
        return r.stdout + r.stderr

    def read(self, path):
        with wave.open(path, "rb") as w:
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float64) / 32768.0
            return x.reshape(-1, w.getnchannels()), w.getframerate(), w.getsampwidth()

    def test_search_finds_families(self):
        out = self.run_cli("search", "bow pull")
        self.assertIn("bow_pull", out)

    def test_capacity_reports_buildable_and_missing(self):
        out = self.run_cli("capacity")
        line = [l for l in out.splitlines() if l.strip().startswith("arrow_shot")][0]
        self.assertNotIn("MISSING", line)
        self.assertIn("MISSING", self.run_cli("capacity", "fireball_cast"))

    def test_compose_arrow_shot(self):
        out = os.path.join(self.tmp, "out1")
        self.run_cli("compose", "arrow_shot", "--out", out, "--engine", "ffmpeg", "--seed", "7")
        files = sorted(os.listdir(out))
        self.assertEqual([f for f in files if f.endswith(".wav")], ["arrow_shot_01.wav", "arrow_shot_02.wav", "arrow_shot_03.wav"])
        for f in files:
            if not f.endswith(".wav"):
                continue
            x, sr, width = self.read(os.path.join(out, f))
            self.assertEqual(width, 2)
            self.assertLessEqual(np.abs(x).max(), 0.97, "peak must stay below -0.3 dBFS")
            self.assertGreater(np.abs(x).max(), 0.3)
            self.assertGreater(len(x) / sr, 0.3)
            self.assertLess(np.abs(x[-int(0.01 * sr):]).max(), 1e-3, "must end in silence (no abrupt cut)")

    def test_compose_manifest_and_qa(self):
        out = os.path.join(self.tmp, "out_manifest")
        txt = self.run_cli("compose", "arrow_shot", "--out", out, "--engine", "ffmpeg", "--seed", "7", "--manifest")
        self.assertIn("qa arrow_shot_01.wav", txt)
        man = json.load(open(os.path.join(out, "arrow_shot_manifest.json"), encoding="utf8"))
        self.assertEqual(len(man["variations"]), 3)
        v = man["variations"][0]
        self.assertEqual(v["file"], "arrow_shot_01.wav")
        self.assertTrue(v["layers"] and all(k in v["layers"][0] for k in ("role", "family", "source", "delay_s")))
        self.assertFalse(v["verified_by_ear"])
        self.assertNotIn("clipping", v["warnings"])

    def test_compose_explain_scores_and_select_modes(self):
        txt = self.run_cli("compose", "arrow_shot", "--dry", "--explain", "--seed", "7")
        line = [l for l in txt.splitlines() if l.startswith("   v1 ")][0]
        for word in ("score", "role", "timbre", "envelope", "frequency", "source", "style"):
            self.assertIn(word, line)
        old = self.run_cli("compose", "arrow_shot", "--dry", "--select", "rotate", "--seed", "7")
        self.assertIn("variation 3:", old)
        self.assertNotIn("   v1 ", old)

    def test_compose_is_reproducible_with_seed(self):
        digests = []
        for n in (1, 2):
            out = os.path.join(self.tmp, "rep%d" % n)
            self.run_cli("compose", "arrow_shot", "--out", out, "--engine", "ffmpeg", "--seed", "11")
            digests.append([hashlib.md5(open(os.path.join(out, f), "rb").read()).hexdigest() for f in sorted(os.listdir(out)) if f.endswith(".wav")])
        self.assertEqual(digests[0], digests[1])

    def test_no_reverb_by_default_and_tail_option(self):
        a, b = os.path.join(self.tmp, "t0"), os.path.join(self.tmp, "t1")
        self.run_cli("compose", "arrow_shot", "--out", a, "--engine", "ffmpeg", "--seed", "3", "--tail", "0")
        self.run_cli("compose", "arrow_shot", "--out", b, "--engine", "ffmpeg", "--seed", "3", "--tail", "0.8")
        da = len(self.read(os.path.join(a, "arrow_shot_01.wav"))[0])
        db = len(self.read(os.path.join(b, "arrow_shot_01.wav"))[0])
        self.assertGreaterEqual(db, da, "a longer --tail never shortens the sound")

    def test_preview_writes_layers_and_gallery(self):
        out = os.path.join(self.tmp, "prev")
        self.run_cli("compose", "arrow_shot", "--out", out, "--engine", "ffmpeg", "--preview", "--seed", "5")
        self.assertTrue(os.path.exists(os.path.join(out, "index.html")))
        self.assertGreaterEqual(len(os.listdir(os.path.join(out, "_layers"))), 9)

    def test_loopcheck_detects_and_fixes_click(self):
        d = os.path.join(self.tmp, "loops")
        os.makedirs(d)
        t = np.arange(int(2.0 * SR)) / SR
        write_wav(os.path.join(d, "click.wav"), 0.6 * np.sin(2 * np.pi * 220 * t) * np.linspace(0.1, 1.0, len(t)))
        write_wav(os.path.join(d, "ok.wav"), 0.6 * np.sin(2 * np.pi * 220 * np.arange(int(2.0 * SR)) / SR) * 0.5 + 0 * t)
        out = self.run_cli("loopcheck", d, "--fix")
        self.assertIn("CLICK/STEP", out)
        self.assertTrue(os.path.exists(os.path.join(d, "click_loop.wav")))

    def test_fmod_script(self):
        d = os.path.join(self.tmp, "fm")
        os.makedirs(d)
        for k in (1, 2, 3):
            shutil.copy(os.path.join(self.pack, "bow_pull_0%d.wav" % k), os.path.join(d, "thing_0%d.wav" % k))
        js = os.path.join(self.tmp, "gen.js")
        self.run_cli("fmod", d, "--out", js)
        txt = open(js, encoding="utf8").read()
        self.assertIn('"name": "thing"', txt)
        self.assertEqual(txt.count("thing_0"), 3)
        self.assertIn("RandomizerModulator", txt)

    def test_suggest_maps_game_events(self):
        g = os.path.join(self.tmp, "game")
        os.makedirs(g)
        open(os.path.join(g, "Player.cs"), "w").write("void FireArrow() { PlaySfx(\"arrow\"); }\nvoid OnCoinCollected() {}\n")
        out = self.run_cli("suggest", g)
        self.assertIn("arrow_shot", out)
        self.assertIn("coin_pickup", out)

    def test_feedback_avoid_changes_pick(self):
        base = self.run_cli("compose", "arrow_shot", "--dry", "--seed", "1")
        fb = os.path.join(self.home, "recipes", "feedback.json")
        try:
            json.dump({"arrow_shot": {"whoosh": {"avoid": ["combat_whoosh"]}}}, open(fb, "w"))
            after = self.run_cli("compose", "arrow_shot", "--dry", "--seed", "1")
        finally:
            os.remove(fb)
        self.assertIn("combat_whoosh", base)
        self.assertNotIn("combat_whoosh", after)

    def test_pack_add_warns_about_uassets(self):
        d = os.path.join(self.tmp, "fabpack", "Content")
        os.makedirs(d)
        open(os.path.join(d, "Sword_01.uasset"), "wb").write(b"x")
        out = self.run_cli("pack", "add", d)
        self.assertIn("unreal-export", out)
        self.run_cli("pack", "remove", d)

    def test_import_unitypackage(self):
        import io, tarfile
        pk = os.path.join(self.tmp, "Fake Pack.unitypackage")
        with tarfile.open(pk, "w:gz") as tf:
            for guid, name in (("aaa", "Assets/SFX/laser_beam_01.wav"), ("bbb", "Assets/Readme.txt")):
                for member, data in ((guid + "/pathname", name.encode()), (guid + "/asset", open(os.path.join(self.pack, "bow_pull_01.wav"), "rb").read())):
                    ti = tarfile.TarInfo(member); ti.size = len(data); tf.addfile(ti, io.BytesIO(data))
        out = os.path.join(self.tmp, "imp_unity")
        txt = self.run_cli("import", pk, "--out", out)
        self.assertEqual(os.listdir(out), ["laser_beam_01.wav"])
        self.assertIn("registered", txt)
        self.run_cli("pack", "remove", out)

    def test_find_packs_runs(self):
        self.run_cli("find-packs")

    def test_optional_layer_is_skipped_until_the_layer_files_exist(self):
        tpl = {"event": "opt_test", "layers": [
            {"role": "base", "query": ["bow pull"], "max": 0.4, "fade": 0.1},
            {"role": "extra", "query": ["layer shimmer"], "require": ["layer"], "optional": True, "delay": 0.1, "db": -6, "max": 0.4, "fade": 0.1}]}
        json.dump(tpl, open(os.path.join(self.home, "recipes", "custom", "opt_test.json"), "w"))
        self.assertNotIn("extra(", self.run_cli("compose", "opt_test", "--dry"))
        rng = np.random.default_rng(3)
        for k in (1, 2, 3):
            write_wav(os.path.join(self.pack, "layer_shimmer_pad_%02d.wav" % k), tone(rng, 0.5, 900 + 50 * k))
        self.run_cli("reindex")
        self.assertIn("extra(layer_shimmer_pad", self.run_cli("compose", "opt_test", "--dry"))

    def test_all_templates_are_valid(self):
        names = [f[:-5] for f in os.listdir(os.path.join(REPO, "recipes", "templates"))]
        self.assertGreaterEqual(len(names), 45)
        for n in names:
            tpl = json.load(open(os.path.join(REPO, "recipes", "templates", n + ".json"), encoding="utf8"))
            self.assertTrue(tpl["layers"], n)
            self.assertIn("time", tpl.get("tail", {"time": 0}), n)
            self.assertNotIn("wet", tpl.get("tail", {}), n + ": reverb must stay opt-in")
            for L in tpl["layers"]:
                self.assertTrue(L.get("query"), n)


if __name__ == "__main__":
    unittest.main()
