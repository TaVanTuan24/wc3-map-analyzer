# -*- coding: utf-8 -*-
"""v4.25: WC3_RPG_Analyzer.spec build duoc tu clone sach khi KHONG co assets/wc3_builtin.zip (goi tuy chon).
Khong tai / khong them tai san game: khi can 'co goi', test chi tao file zip rong gia trong ban sao tam."""
import io
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

SPEC = "WC3_RPG_Analyzer.spec"


def clone_like(dst, with_pack):
    """Ban sao sach cua repo (chi nhung gi spec can), co/khong co assets/wc3_builtin.zip."""
    for rel in (SPEC, "wc3_fields.json", os.path.join("assets", "wc3.ico")):
        os.makedirs(os.path.dirname(os.path.join(dst, rel)) or dst, exist_ok=True)
        shutil.copy2(os.path.join(ROOT, rel), os.path.join(dst, rel))
    shutil.copytree(os.path.join(ROOT, "assets", "fonts"), os.path.join(dst, "assets", "fonts"))
    shutil.copytree(os.path.join(ROOT, "wc3tr"), os.path.join(dst, "wc3tr"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    for f in os.listdir(ROOT):
        if f.endswith(".py"):
            shutil.copy2(os.path.join(ROOT, f), os.path.join(dst, f))
    if with_pack:
        with zipfile.ZipFile(os.path.join(dst, "assets", "wc3_builtin.zip"), "w") as z:
            z.writestr("meta.json", "{}")


def run_spec_head(spec_dir):
    """Chay phan dau spec (truoc Analysis) nhu PyInstaller: SPECPATH = thu muc spec. -> (datas, stdout)"""
    src = open(os.path.join(spec_dir, SPEC), encoding="utf-8").read()
    head = src[:src.index("\na = Analysis(")]
    ns = {"SPECPATH": spec_dir}
    buf = io.StringIO()
    with redirect_stdout(buf):
        exec(compile(head, SPEC, "exec"), ns)
    return ns["datas"], buf.getvalue()


def has_pack(datas):
    return any(os.path.basename(src) == "wc3_builtin.zip" for src, _ in datas)


class SpecOptionalPack(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="wc3_spec_")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_clean_clone_without_pack(self):
        clone_like(self.d, with_pack=False)
        datas, out = run_spec_head(self.d)          # khong duoc nem FileNotFoundError
        self.assertFalse(has_pack(datas))
        for src, _ in datas:
            self.assertTrue(os.path.exists(src), src)
        self.assertIn("CANH BAO", out)
        self.assertIn("wc3_builtin.zip", out)
        self.assertIn("build_builtin_pack.py", out)

    def test_with_pack_is_bundled(self):
        clone_like(self.d, with_pack=True)
        datas, out = run_spec_head(self.d)
        self.assertTrue(has_pack(datas))
        self.assertIn(("assets",), {tuple(d[1:]) for d in datas if os.path.basename(d[0]) == "wc3_builtin.zip"})
        self.assertNotIn("CANH BAO", out)

    def test_pyinstaller_analysis_without_pack(self):
        try:
            from PyInstaller.building.build_main import Analysis   # noqa: F401
        except ImportError:
            self.skipTest("khong co PyInstaller")
        import subprocess
        clone_like(self.d, with_pack=False)
        r = subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--distpath", os.path.join(self.d, "d"),
                            "--workpath", os.path.join(self.d, "w"), SPEC],
                           cwd=self.d, capture_output=True, text=True, timeout=900)
        log = r.stdout + r.stderr
        self.assertIn("CANH BAO: khong co assets/wc3_builtin.zip", log)
        # PyInstaller phai qua duoc buoc doc datas cua spec (khong loi 'Unable to find ... wc3_builtin.zip')
        self.assertNotIn("Unable to find", log)
        self.assertNotRegex(log, r"(FileNotFoundError|ValueError).*wc3_builtin")
        # buoc phan tich phai xong (tao Analysis-00.toc) va toc khong chua goi
        toc = os.path.join(self.d, "w", "WC3_RPG_Analyzer", "Analysis-00.toc")
        if os.path.exists(toc):
            self.assertNotIn("wc3_builtin.zip", open(toc, encoding="utf-8").read())
        else:
            # moi truong khong dong goi duoc (vd Linux thieu libpython) -> loi phai KHONG lien quan toi goi
            self.assertIn("Looking for Python shared library", log)


class RuntimeWithoutPack(unittest.TestCase):
    def test_runtime_graceful(self):
        import wc3_builtin as wb
        old = dict(wb._state)
        try:
            wb.disable()
            self.assertFalse(wb.available())
            self.assertIsNone(wb.icon_bytes("ReplaceableTextures\\CommandButtons\\BTNFootman.blp"))
            self.assertEqual(wb.stock_records("unit"), {})
            self.assertIn("không có", wb.status_text())
        finally:
            wb.reset()
            if old.get("tried") and old.get("zip") is None:
                wb.disable()


if __name__ == "__main__":
    unittest.main()
