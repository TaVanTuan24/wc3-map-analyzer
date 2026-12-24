# -*- coding: utf-8 -*-
"""v4.25: tach "Chi xuat dong da duyet" va "Xuat ban nhap". CHI mock - KHONG goi AI that, map gia lap."""
import hashlib
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

_HOME = tempfile.mkdtemp(prefix="wc3tr_v425_home_")
os.environ["WC3TR_HOME"] = _HOME

import wc3_mpq as mq                       # noqa: E402
import wc3_translate as T                  # noqa: E402
from test_translate45 import make_script_map, run_mock   # noqa: E402

APPROVED_SRC = "Good luck and have fun in this map today"
PENDING_SRC = "Welcome"


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def jesc(s):
    return s.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


def script_of(path):
    a = mq.MPQArchive(path)
    try:
        return a.read_file("war3map.j").decode("utf-8")
    finally:
        a.close()


class ExportModes(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(dir=_HOME)
        self.p = make_script_map(self.d, name="syn_export.w3x")
        self.mt, self.ents, self.proj, r, res = run_mock(self.p)
        todo = [e for e in self.ents.values() if e.status == "todo" and (self.proj.row(e.key) or {}).get("vi")]
        self.appr = next(e for e in todo if APPROVED_SRC in e.text)
        self.pend = next(e for e in todo if PENDING_SRC in e.text and e is not self.appr)
        for e in todo:
            self.proj.set_status(e.key, "p")
        self.proj.set_status(self.appr.key, "a")
        self.appr_vi = self.proj.row(self.appr.key)["vi"]
        self.pend_vi = self.proj.row(self.pend.key)["vi"]
        self.assertNotEqual(self.appr_vi, self.appr.text)
        self.assertNotEqual(self.pend_vi, self.pend.text)
        self.orig = (sha(self.p), os.stat(self.p).st_mtime_ns, os.path.getsize(self.p))

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def assert_original_unchanged(self):
        self.assertEqual((sha(self.p), os.stat(self.p).st_mtime_ns, os.path.getsize(self.p)), self.orig)

    def test_paths_are_separate(self):
        self.assertTrue(T.vi_path(self.p).endswith("syn_export_VI.w3x"))
        self.assertTrue(T.draft_path(self.p).endswith("syn_export_VI_nhap.w3x"))
        self.assertNotEqual(T.vi_path(self.p), T.draft_path(self.p))
        self.assertEqual(T.draft_path_for("/x/abc_VI.w3x"), "/x/abc_VI_nhap.w3x")

    def test_unapproved_only_in_draft(self):
        time.sleep(0.01)
        ra = T.export_vi(self.mt, self.ents, self.proj, T.EXPORT_APPROVED)
        rd = T.export_vi(self.mt, self.ents, self.proj, T.EXPORT_DRAFT)
        self.assertTrue(ra["ok"], ra["problems"])
        self.assertTrue(rd["ok"], rd["problems"])
        self.assertEqual(os.path.abspath(ra["out"]), os.path.abspath(T.vi_path(self.p)))
        self.assertEqual(os.path.abspath(rd["out"]), os.path.abspath(T.draft_path(self.p)))
        ja, jd = script_of(ra["out"]), script_of(rd["out"])
        # (b) dong da duyet co trong ca hai
        self.assertIn(jesc(self.appr_vi), ja)
        self.assertIn(jesc(self.appr_vi), jd)
        # (a) dong chua duyet CHI co trong ban nhap; ban da duyet giu chu goc
        self.assertIn(jesc(self.pend_vi), jd)
        self.assertNotIn(jesc(self.pend_vi), ja)
        self.assertIn(jesc(PENDING_SRC), ja)
        self.assertEqual(ra["stats"].get("pending_skipped"), 1)
        # (c) map goc khong doi
        self.assert_original_unchanged()

    def test_draft_does_not_touch_approved_file(self):
        ra = T.export_vi(self.mt, self.ents, self.proj, T.EXPORT_APPROVED)
        before = sha(ra["out"])
        T.export_vi(self.mt, self.ents, self.proj, T.EXPORT_DRAFT)
        self.assertEqual(sha(ra["out"]), before)
        self.assert_original_unchanged()

    def test_no_approved_rows(self):
        for e in self.ents.values():
            if (self.proj.row(e.key) or {}).get("st") == "a":
                self.proj.set_status(e.key, "p")
        ra = T.export_vi(self.mt, self.ents, self.proj, T.EXPORT_APPROVED)
        self.assertFalse(ra["ok"])
        self.assertFalse(os.path.exists(T.vi_path(self.p)))
        rd = T.export_vi(self.mt, self.ents, self.proj, T.EXPORT_DRAFT)
        self.assertTrue(rd["ok"], rd["problems"])
        self.assert_original_unchanged()

    def test_never_overwrite_original(self):
        for mode in T.EXPORT_MODES:
            with self.assertRaises(Exception):
                T.export_vi(self.mt, self.ents, self.proj, mode, self.p)
        self.assert_original_unchanged()
        with self.assertRaises(ValueError):
            T.export_vi(self.mt, self.ents, self.proj, "bogus")

    def test_legacy_save_vi_unchanged(self):
        out = os.path.join(self.d, "legacy_VI.w3x")
        r = T.save_vi(self.mt, self.ents, self.proj, out)
        self.assertTrue(r["ok"], r["problems"])
        self.assertIn(self.pend_vi, script_of(out))     # hanh vi cu: dong chua duyet van duoc ghi


@unittest.skipIf(os.environ.get("WC3_NO_QT") == "1", "Qt tat")
class ExportModesQt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            from PySide6 import QtWidgets
        except Exception as e:  # noqa: BLE001
            raise unittest.SkipTest("khong co PySide6: %s" % e)
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def wait(self, cond, timeout=120):
        t0 = time.time()
        while not cond() and time.time() - t0 < timeout:
            self.app.processEvents()
            time.sleep(0.02)
        self.app.processEvents()
        return cond()

    def test_buttons_and_exports(self):
        import wc3_qt_gui
        d = tempfile.mkdtemp(dir=_HOME)
        p = make_script_map(d, name="syn_qt.w3x")
        mt, ents, proj, r, res = run_mock(p)
        todo = [e for e in ents.values() if e.status == "todo" and (proj.row(e.key) or {}).get("vi")]
        appr = next(e for e in todo if APPROVED_SRC in e.text)
        pend = next(e for e in todo if PENDING_SRC in e.text and e is not appr)
        for e in todo:
            proj.set_status(e.key, "p")
        proj.set_status(appr.key, "a")
        proj.save()
        orig = sha(p)
        win = wc3_qt_gui.MainWindow()
        try:
            tab = win.tr_tab
            self.assertIsNotNone(tab)
            self.assertIn("Chỉ xuất dòng đã duyệt", tab.save_btn.text())
            self.assertIn("Xuất bản nháp", tab.draft_btn.text())
            tab.set_map(p)
            self.assertTrue(self.wait(lambda: tab.mt is not None and tab.project is not None, 60),
                            "khong nap duoc map")
            # ban dich mock + trang thai duyet -> project cua tab
            for e in todo:
                row = proj.row(e.key)
                tab.project.set_tr(e.key, e.text, row["vi"], "mock")
                tab.project.set_status(e.key, "a" if e.key == appr.key else "p")
            tab.rep_chk.setChecked(False)
            out_dir = os.path.join(d, "xuat")
            os.makedirs(out_dir)
            tab.out_ed.setText(os.path.join(out_dir, "syn_qt_VI.w3x"))
            self.assertIn("syn_qt_VI_nhap.w3x", tab.draft_lbl.text())

            tab.last_save = None
            tab.draft_btn.click()
            self.assertTrue(self.wait(lambda: tab.saver is None and tab.last_save is not None), "nhap khong xong")
            self.assertTrue(tab.last_save["ok"], tab.last_save)
            self.assertEqual(tab.last_save["mode"], T.EXPORT_DRAFT)
            draft = os.path.join(out_dir, "syn_qt_VI_nhap.w3x")
            self.assertTrue(os.path.isfile(draft))
            self.assertFalse(os.path.exists(os.path.join(out_dir, "syn_qt_VI.w3x")))

            tab.last_save = None
            tab.save_btn.click()
            self.assertTrue(self.wait(lambda: tab.saver is None and tab.last_save is not None), "duyet khong xong")
            self.assertTrue(tab.last_save["ok"], tab.last_save)
            self.assertEqual(tab.last_save["mode"], T.EXPORT_APPROVED)
            appr_out = os.path.join(out_dir, "syn_qt_VI.w3x")
            self.assertTrue(os.path.isfile(appr_out))

            ja, jd = script_of(appr_out), script_of(draft)
            avi, pvi = proj.row(appr.key)["vi"], proj.row(pend.key)["vi"]
            self.assertIn(jesc(avi), ja)
            self.assertIn(jesc(avi), jd)
            self.assertIn(jesc(pvi), jd)
            self.assertNotIn(jesc(pvi), ja)
            self.assertEqual(sha(p), orig)
        finally:
            win.close()
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
