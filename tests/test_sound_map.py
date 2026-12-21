"""Tests for the sound-design knowledge map (recipes/knowledge/sound_map.json) and tools/sound_map.py.
Run:  python -W ignore -m unittest discover tests"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import sound_map  # noqa: E402

from test_soundlab import tone, write_wav  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_KEYS = {"role", "query", "max", "fade", "rms", "db", "delay", "delay_jitter", "pitch", "pitch_jitter", "kind", "dur",
                 "avoid", "sync", "optional", "require", "full"}


class SoundMapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.km = sound_map.load()

    def test_knowledge_file_is_clean(self):
        self.assertEqual(sound_map.lint(self.km), [])

    def test_every_shipped_template_has_an_event(self):
        names = {f[:-5] for f in os.listdir(os.path.join(REPO, "recipes", "templates"))}
        self.assertEqual(names - {e.get("template") for e in self.km["events"]}, set())

    def test_find_by_alias_and_words(self):
        self.assertEqual(sound_map.find(self.km, "shotgun")[0][1]["id"], "gunshot_shotgun")
        self.assertEqual(sound_map.find(self.km, "Boss Roar")[0][1]["id"], "boss_roar")
        self.assertIn(sound_map.find(self.km, "enemy got hit")[0][1]["id"], {"monster_hurt", "punch_hit"})

    def test_every_event_drafts_a_valid_template(self):
        for e in self.km["events"]:
            tpl = sound_map.draft(self.km, e)
            self.assertTrue(tpl["layers"], e["id"])
            self.assertIn("rms", tpl["layers"][0], e["id"])
            self.assertFalse(tpl["layers"][0].get("optional"), e["id"])
            for L in tpl["layers"][1:]:
                self.assertIn("db", L, e["id"])
                self.assertLessEqual(L["db"], 0, e["id"])
            for L in tpl["layers"]:
                self.assertEqual(set(L) - TEMPLATE_KEYS, set(), e["id"])
                self.assertTrue(L["query"], e["id"])

    def test_modifiers_change_queries_pitch_and_tail(self):
        e = sound_map.resolve(self.km, "bullet_impact")
        base = sound_map.draft(self.km, e)
        metal = sound_map.draft(self.km, e, material="metal", size="small")
        self.assertEqual(metal["layers"][1]["query"][0], "metal impact")
        self.assertGreater(metal["layers"][0]["pitch"], 0)
        self.assertLess(metal["tail"]["time"], base["tail"]["time"])
        big = sound_map.draft(self.km, sound_map.resolve(self.km, "spell_impact_generic"), element="fire", size="huge")
        self.assertTrue(big["layers"][0]["query"][0].startswith("fire"))
        self.assertLess(big["layers"][0]["pitch"], 0)
        ice = sound_map.draft(self.km, sound_map.resolve(self.km, "footstep"), material="ice")
        self.assertNotIn("ice", ice["layers"][0]["avoid"])

    def test_small_size_drops_the_sub(self):
        e = sound_map.resolve(self.km, "kick_hit")
        roles = [L["role"] for L in sound_map.draft(self.km, e, size="small")["layers"]]
        self.assertNotIn("sub", roles)


class DraftComposeTest(unittest.TestCase):
    """A drafted template must build with soundlab compose on a pack that has matching sounds."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="smtest_")
        cls.home = os.path.join(cls.tmp, "toolkit")
        os.makedirs(cls.home)
        for d in ("tools", "recipes"):
            shutil.copytree(os.path.join(REPO, d), os.path.join(cls.home, d), ignore=shutil.ignore_patterns("__pycache__", "custom"))
        cls.pack = os.path.join(cls.tmp, "pack")
        os.makedirs(cls.pack)
        rng = np.random.default_rng(5)
        for i, name in enumerate(["bullet_impact", "metal_impact", "metal_debris_rattle"]):
            for k in range(1, 5):
                write_wav(os.path.join(cls.pack, "%s_%02d.wav" % (name, k)), tone(rng, 0.3 + 0.1 * i, 500 + 200 * i + 30 * k, decay=8.0))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_tool(self, tool, *args):
        r = subprocess.run([sys.executable, os.path.join(self.home, "tools", tool), *args], capture_output=True, text=True, cwd=self.home)
        if r.returncode:
            raise AssertionError("%s %s failed:\n%s\n%s" % (tool, " ".join(args), r.stdout, r.stderr))
        return r.stdout + r.stderr

    def test_draft_then_compose(self):
        self.run_tool("soundlab.py", "pack", "add", self.pack)
        self.run_tool("sound_map.py", "draft", "bullet_impact", "--material", "metal", "--as", "bullet_hit_metal")
        self.assertTrue(os.path.exists(os.path.join(self.home, "recipes", "custom", "bullet_hit_metal.json")))
        self.assertNotIn("MISSING", self.run_tool("soundlab.py", "capacity", "bullet_hit_metal"))
        out = os.path.join(self.tmp, "out")
        self.run_tool("soundlab.py", "compose", "bullet_hit_metal", "--out", out, "--engine", "ffmpeg", "--seed", "2")
        self.assertEqual(sorted(f for f in os.listdir(out) if f.endswith(".wav")),
                         ["bullet_hit_metal_01.wav", "bullet_hit_metal_02.wav", "bullet_hit_metal_03.wav"])


if __name__ == "__main__":
    unittest.main()
