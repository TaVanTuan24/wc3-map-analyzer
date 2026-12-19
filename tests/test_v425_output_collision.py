# -*- coding: utf-8 -*-
"""v4.25: 2 map thuong CUNG ten file o 2 thu muc khac nhau khong duoc dung chung thu muc output;
phan tich lai khong xoa file nguoi dung tu them vao thu muc ket qua. Chi dung map gia lap."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import wc3_extract as ex                       # noqa: E402
from mpq_builder import F, build_mpq, wrap_hm3w   # noqa: E402


def make_map(path, marker):
    jass = ('globals\r\nendglobals\r\nfunction main takes nothing returns nothing\r\n'
            '    call DisplayTextToPlayer(Player(0), 0, 0, "%s")\r\nendfunction\r\n' % marker).encode()
    files = [F("war3map.j", jass, "zlib"),
             F("war3map.wts", ("STRING 1\n{\n%s\n}\n" % marker).encode(), "zlib")]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(wrap_hm3w(build_mpq(files, sector_shift=1, listfile=True)))
    return path


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def run_cli(mp, out_root):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "wc3_extract.py"), mp, "-o", out_root, "-q"],
                       cwd=ROOT, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


class SameBasenameOutput(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="wc3_same_")
        self.out = os.path.join(self.d, "out")
        self.m1 = make_map(os.path.join(self.d, "dirA", "same_name.w3x"), "MAP_ALPHA_UNIQUE_TEXT")
        self.m2 = make_map(os.path.join(self.d, "dirB", "same_name.w3x"), "MAP_BETA_UNIQUE_TEXT")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def dirs(self):
        return sorted(x for x in os.listdir(self.out) if os.path.isdir(os.path.join(self.out, x)))

    def script(self, od):
        return open(os.path.join(od, "script", "war3map.j"), encoding="utf-8").read()

    def test_cli_two_maps_same_basename(self):
        rc, log = run_cli(self.m1, self.out)
        self.assertEqual(rc, 0, log)
        d1 = [os.path.join(self.out, x) for x in self.dirs()]
        self.assertEqual(len(d1), 1)
        d1 = d1[0]
        user = os.path.join(d1, "ghi_chu_cua_toi.txt")
        with open(user, "w", encoding="utf-8") as fh:
            fh.write("file nguoi dung tu them")
        manual = os.path.join(d1, "craft_recipes.json")
        with open(manual, "w", encoding="utf-8") as fh:
            fh.write('{"manual": true}')
        u_sha, m_sha = sha(user), sha(manual)

        rc, log = run_cli(self.m2, self.out)
        self.assertEqual(rc, 0, log)
        ds = [os.path.join(self.out, x) for x in self.dirs()]
        # (a) hai thu muc rieng
        self.assertEqual(len(ds), 2, ds)
        d2 = [x for x in ds if x != d1][0]
        # (b) noi dung rieng, khong de len nhau
        self.assertIn("MAP_ALPHA_UNIQUE_TEXT", self.script(d1))
        self.assertNotIn("MAP_BETA_UNIQUE_TEXT", self.script(d1))
        self.assertIn("MAP_BETA_UNIQUE_TEXT", self.script(d2))
        self.assertNotIn("MAP_ALPHA_UNIQUE_TEXT", self.script(d2))
        self.assertEqual(json.load(open(os.path.join(d1, ex.SOURCE_MARKER)))["map"], ex.canonical_map_path(self.m1))
        self.assertEqual(json.load(open(os.path.join(d2, ex.SOURCE_MARKER)))["map"], ex.canonical_map_path(self.m2))
        # (d) file nguoi dung them vao van nguyen
        self.assertEqual(sha(user), u_sha)
        self.assertEqual(sha(manual), m_sha)

        # (c) chay lai map 1 -> van thu muc cu, on dinh; chay lai map 2 cung vay
        for _ in range(2):
            rc, log = run_cli(self.m1, self.out)
            self.assertEqual(rc, 0, log)
            rc, log = run_cli(self.m2, self.out)
            self.assertEqual(rc, 0, log)
        self.assertEqual([os.path.join(self.out, x) for x in self.dirs()], ds)
        self.assertEqual(ex.output_dir_for(self.m1, self.out), d1)
        self.assertEqual(ex.output_dir_for(os.path.relpath(self.m1), self.out), d1)   # duong dan tuong doi -> cung thu muc
        self.assertIn("MAP_ALPHA_UNIQUE_TEXT", self.script(d1))
        self.assertIn("MAP_BETA_UNIQUE_TEXT", self.script(d2))
        self.assertEqual(sha(user), u_sha)
        self.assertEqual(sha(manual), m_sha)

    def test_order_independent_and_api(self):
        r2 = ex.analyze(self.m2, output_root=self.out, log=None)
        r1 = ex.analyze(self.m1, output_root=self.out, log=None)
        self.assertNotEqual(os.path.abspath(r1.output_dir), os.path.abspath(r2.output_dir))
        self.assertIn("MAP_ALPHA_UNIQUE_TEXT", self.script(r1.output_dir))
        self.assertIn("MAP_BETA_UNIQUE_TEXT", self.script(r2.output_dir))
        self.assertEqual(ex.analyze(self.m2, output_root=self.out, log=None, save=False).output_dir, r2.output_dir)

    def test_legacy_dir_from_old_version_reused(self):
        legacy = os.path.join(self.out, "same_name_data")
        os.makedirs(legacy)
        with open(os.path.join(legacy, "craft_recipes.json"), "w") as fh:
            fh.write("{}")
        r1 = ex.analyze(self.m1, output_root=self.out, log=None)
        self.assertEqual(os.path.abspath(r1.output_dir), os.path.abspath(legacy))
        self.assertTrue(os.path.exists(os.path.join(legacy, "craft_recipes.json")))
        r2 = ex.analyze(self.m2, output_root=self.out, log=None)
        self.assertNotEqual(os.path.abspath(r2.output_dir), os.path.abspath(legacy))
        self.assertTrue(os.path.basename(r2.output_dir).startswith("same_name__"))

    def test_unique_name_keeps_legacy_layout(self):
        m = make_map(os.path.join(self.d, "dirC", "Only One.w3x"), "SOLO")
        r = ex.analyze(m, output_root=self.out, log=None)
        self.assertEqual(os.path.basename(r.output_dir), "Only One_data")

    def test_user_file_kept_and_stale_generated_removed(self):
        r = ex.analyze(self.m1, output_root=self.out, log=None, extract_all=True)
        od = r.output_dir
        self.assertTrue(os.path.exists(os.path.join(od, "report.json")))
        user = os.path.join(od, "raw", "my_notes.md")
        with open(user, "w") as fh:
            fh.write("note")
        ex.analyze(self.m1, output_root=self.out, log=None)       # che do gon
        self.assertFalse(os.path.exists(os.path.join(od, "report.json")))   # file tool ghi lan truoc -> don
        self.assertTrue(os.path.exists(user))                               # file nguoi dung -> giu


if __name__ == "__main__":
    unittest.main()
