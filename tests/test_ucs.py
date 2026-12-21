"""UCS helpers: list, name parsing, classification rules, renaming into a new folder, scanning UCS-named packs."""
import csv
import os
import shutil
import sys
import tempfile
import unittest
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import soundlab  # noqa: E402
import ucs  # noqa: E402


def write_wav(path, seconds=0.2):
    n = int(44100 * seconds)
    x = (np.sin(np.arange(n) * 0.05) * 8000).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes(x.tobytes())


class UcsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_list_is_complete(self):
        cats = ucs.load()
        self.assertEqual(len(cats), 753)
        self.assertEqual(len({c["category"] for c in cats.values()}), 82)
        self.assertIn("WOODHndl", cats)            # the 8.2.1 correction

    def test_parse_and_names(self):
        d = ucs.parse("WEAPSwrd_Sword Hit Metal 01_LegroSFX_Combat.wav")
        self.assertEqual((d["catid"], d["fx"], d["creator"], d["source"]), ("WEAPSwrd", "Sword Hit Metal 01", "LegroSFX", "Combat"))
        self.assertIsNone(ucs.parse("sword_hit_01.wav"))
        self.assertIsNone(ucs.parse("ZZZZNope_A_B_C.wav"))
        self.assertEqual(ucs.fx_name("ui_click_alt", 2), "UI Click Alt 02")

    def test_classify_rules_and_scoring(self):
        self.assertEqual(ucs.classify("sword_hit")[0], "WEAPSwrd")
        self.assertEqual(ucs.classify("footsteps_gravel")[0], "FEETHmn")
        self.assertEqual(ucs.classify("ambience_unknown_thing_loop")[0][:3], "AMB")   # group rule keeps it inside the ambience group

    def test_rename_copies_and_keeps_originals(self):
        src = os.path.join(self.tmp, "src")
        os.makedirs(src)
        for n in ("sword_hit_01", "sword_hit_02", "coin_gold_drop_movement_01"):
            write_wav(os.path.join(src, n + ".wav"))
        out = os.path.join(self.tmp, "out")
        mp = os.path.join(self.tmp, "map.csv")
        ucs.main(["rename", src, "--out", out, "--mapping", mp, "--creator", "TestCo"])
        names = sorted(os.listdir(out))
        self.assertEqual(len(names), 3)
        self.assertTrue(all(ucs.parse(n) and "_TestCo_" in n for n in names), names)
        self.assertTrue(names[0].startswith("OBJCoin_") or names[-1].startswith("WEAPSwrd_"))
        self.assertEqual(sorted(os.listdir(src)), ["coin_gold_drop_movement_01.wav", "sword_hit_01.wav", "sword_hit_02.wav"])
        rows = list(csv.DictReader(open(mp, encoding="utf-8-sig")))
        self.assertEqual({r["old_name"] for r in rows}, {"coin_gold_drop_movement_01.wav", "sword_hit_01.wav", "sword_hit_02.wav"})

    def test_scan_pack_reads_ucs_names(self):
        d = os.path.join(self.tmp, "pack")
        os.makedirs(d)
        for i in (1, 2, 3):
            write_wav(os.path.join(d, "WEAPSwrd_Sword Hit %02d_LegroSFX_Combat.wav" % i))
        sounds = soundlab.scan_pack(d)
        self.assertEqual(len(sounds), 3)
        self.assertEqual(len({s["family"] for s in sounds.values()}), 1)          # takes 01-03 are one family
        s = next(iter(sounds.values()))
        self.assertIn("sword", s["name_tokens"])
        self.assertIn("weapons", s["tags"])                                       # category word is searchable (weaker than the FXName)
        self.assertNotIn("weapons", s["name_tokens"])
        self.assertNotIn("legrosfx", s["name_tokens"])


if __name__ == "__main__":
    unittest.main()
