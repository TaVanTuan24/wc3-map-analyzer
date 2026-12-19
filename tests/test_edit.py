# -*- coding: utf-8 -*-
"""Test tinh nang sua map (v4.3): wc3_objwriter, wc3_mpq_writer, wc3_edit, CLI --apply-edits, GUI che do sua."""
import json
import os
import struct
import sys
import tempfile
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import wc3_mpq as mq            # noqa: E402
import wc3_extract as ex        # noqa: E402
import wc3_builtin as wb        # noqa: E402
import wc3_objwriter as ow      # noqa: E402
import wc3_mpq_writer as mw     # noqa: E402
import wc3_edit                 # noqa: E402
from mpq_builder import F, build_mpq, wrap_hm3w   # noqa: E402
from test_all import mkobj, JASS                  # noqa: E402

wb.disable()

W3U = mkobj(2, "w3u", [("original", b"hfoo", None, [(b"uhpm", 0, 420, 0, 0)]),
                       ("custom", b"Hpal", b"H000", [(b"unam", 3, "Paladin X", 0, 0), (b"ustr", 0, 5, 0, 0),
                                                     (b"ua1c", 2, 1.5, 0, 0)])])
W3A = mkobj(2, "w3a", [("custom", b"AHhb", b"A000", [(b"anam", 3, "Spell", 0, 0), (b"acdn", 2, 9.0, 1, 0),
                                                       (b"acdn", 2, 8.0, 2, 0), (b"Hhb1", 1, 1.5, 1, 1)])])
W3T = mkobj(2, "w3t", [("custom", b"ratc", b"I000", [(b"unam", 3, "Sword", 0, 0), (b"igol", 0, 100, 0, 0)])])
CRLF_JASS = JASS.replace(b"\n", b"\r\n")


def make_map(d, name="m.w3x", extra=(), listfile=False, attributes=False, script=CRLF_JASS):
    files = [F("war3map.j", script, "zlib", encrypt=True, fix_key=True),
             F("war3map.w3u", W3U, "zlib"), F("war3map.w3a", W3A, "bz2", encrypt=True),
             F("war3map.w3t", W3T, "zlib", single=True),
             F("war3map.w3i", struct.pack("<III", 25, 1, 1) + b"Map\0A\0B\0C\0" + bytes(50), "pk")] + list(extra)
    if attributes:
        n = len(files) + 1 + (1 if listfile else 0)
        crcs = b"".join(struct.pack("<I", zlib.crc32(f.data) & 0xFFFFFFFF) for f in files)
        crcs += bytes(4 * (n - len(files)))
        files.append(F("(attributes)", struct.pack("<II", 100, 1) + crcs, "zlib"))
    p = os.path.join(d, name)
    with open(p, "wb") as fh:
        fh.write(wrap_hm3w(build_mpq(files, sector_shift=1, listfile=listfile)))
    return p, files


class TestObjWriter(unittest.TestCase):
    def test_roundtrip_byte_exact(self):
        for kind, data in (("w3u", W3U), ("w3a", W3A), ("w3t", W3T), ("w3u", mkobj(3, "w3u", [
                ("custom", b"hfoo", b"h001", [(b"uhpm", 0, 7, 0, 0)])]))):
            self.assertEqual(ow.ObjectFile(data, kind).serialize(), data, kind)

    def test_set_get_new_object_and_level(self):
        f = ow.ObjectFile(W3A, "w3a")
        self.assertAlmostEqual(f.get("A000", "acdn", 2), 8.0)
        f.set("A000", "acdn", 3.5, ow.TYPE_UNREAL, level=1)
        f.set("A000", "amcs", 25, ow.TYPE_INT, level=3)
        g = ow.ObjectFile(f.serialize(), "w3a")
        self.assertAlmostEqual(g.get("A000", "acdn", 1), 3.5)
        self.assertAlmostEqual(g.get("A000", "acdn", 2), 8.0)
        self.assertEqual(g.get("A000", "amcs", 3), 25)
        u = ow.ObjectFile(W3U, "w3u")
        u.set("hkni", "uhpm", 999, ow.TYPE_INT)          # object goc chua co -> them vao bang original
        u.set("H000", "unam", "Tên mới", ow.TYPE_STRING)
        v = ow.ObjectFile(u.serialize(), "w3u")
        self.assertEqual(v.get("hkni", "uhpm"), 999)
        self.assertEqual(v.find("hkni").table, "original")
        self.assertEqual(v.get("H000", "unam"), "Tên mới")
        self.assertEqual(v.get("hfoo", "uhpm"), 420)

    def test_bad_data(self):
        with self.assertRaises(ow.ObjWriteError):
            ow.ObjectFile(b"\x02\0\0\0\xff\xff", "w3u")


class TestMPQWriter(unittest.TestCase):
    def _read_all(self, path, names):
        a = mq.MPQArchive(path)
        return {n: a.read_file(n) for n in names}

    def test_roundtrip_identical_and_replace_encrypted(self):
        with tempfile.TemporaryDirectory() as d:
            src, files = make_map(d, attributes=True)
            names = [f.name for f in files]
            out = os.path.join(d, "rt.w3x")
            rep = mw.rebuild_map(src, out, {}, known_names=names)
            self.assertEqual(open(out, "rb").read(), open(src, "rb").read())   # khong sua -> giong het
            self.assertEqual(rep["replaced"], [])
            # thay script (ma hoa + FIX_KEY) va w3t (single unit)
            new_j = CRLF_JASS + b"// edited\r\n"
            out2 = os.path.join(d, "e.w3x")
            rep = mw.rebuild_map(src, out2, {"war3map.j": new_j, "war3map.w3t": W3T + b""}, known_names=names)
            got = self._read_all(out2, names)
            self.assertEqual(got["war3map.j"], new_j)
            for f in files:
                if f.name not in ("war3map.j", "(attributes)"):
                    self.assertEqual(got[f.name], f.data, f.name)
            a = mq.MPQArchive(out2)
            bi = a.find_blocks("war3map.j")[0][3]
            self.assertTrue(a.blocks[bi][3] & mq.FLAG_ENCRYPTED)
            self.assertTrue(a.blocks[bi][3] & mq.FLAG_FIX_KEY)
            # (attributes): CRC cua block da sua duoc cap nhat
            attr = got["(attributes)"]
            crc = struct.unpack_from("<I", attr, 8 + 4 * bi)[0]
            self.assertEqual(crc, zlib.crc32(new_j) & 0xFFFFFFFF)
            self.assertEqual(open(out2, "rb").read(4), b"HM3W")

    def test_add_file_updates_listfile(self):
        with tempfile.TemporaryDirectory() as d:
            src, files = make_map(d, listfile=True)
            out = os.path.join(d, "o.w3x")
            rep = mw.rebuild_map(src, out, {"war3map.w3d": b"\x02\0\0\0\0\0\0\0\0\0\0\0"},
                                 known_names=[f.name for f in files])
            self.assertIn("war3map.w3d", rep["added"])
            a = mq.MPQArchive(out)
            self.assertEqual(a.read_file("war3map.w3d")[:4], b"\x02\0\0\0")
            self.assertIn("war3map.w3d", a.read_file("(listfile)").decode())
            self.assertEqual(a.read_file("war3map.w3u"), W3U)

    def test_refuse_overwrite_and_garbage(self):
        with tempfile.TemporaryDirectory() as d:
            src, _ = make_map(d)
            with self.assertRaises(mw.MPQWriteError):
                mw.rebuild_map(src, src, {})
            g = os.path.join(d, "g.w3x")
            open(g, "wb").write(os.urandom(5000))
            with self.assertRaises((mw.MPQWriteError, mq.MPQError)):
                mw.rebuild_map(g, os.path.join(d, "x.w3x"), {})
            self.assertFalse(os.path.exists(os.path.join(d, "x.w3x")))


class TestMapEditor(unittest.TestCase):
    def test_apply_json_save_reopen(self):
        with tempfile.TemporaryDirectory() as d:
            src, _ = make_map(d)
            res = ex.analyze(src, save=False)
            e = wc3_edit.MapEditor(res)
            n = e.apply_json({"unit": {"H000": {"unam": "Paladin Y", "ustr": 42}},
                              "ability": {"A000": {"acdn": {"2": 4.25}}},
                              "item": {"I000": {"igol": 777}},
                              "script_replace": [["call BJDebugMsg(\"hi\")", "call BJDebugMsg(\"ok\")"]]})
            self.assertEqual(n, 5)
            self.assertTrue(e.dirty())
            self.assertTrue(e.is_changed("w3u", "H000", "ustr"))
            out = wc3_edit.default_out_path(src)
            self.assertTrue(out.endswith("m_edited.w3x"))
            rep = e.save(out)
            self.assertEqual(sorted(rep["replaced"]), ["war3map.j", "war3map.w3a", "war3map.w3t", "war3map.w3u"])
            self.assertTrue(wc3_edit.default_out_path(src).endswith("m_edited2.w3x"))
            e2 = wc3_edit.MapEditor(ex.analyze(out, save=False))
            self.assertEqual(e2.value("w3u", "H000", "unam"), "Paladin Y")
            self.assertEqual(e2.value("w3u", "H000", "ustr"), 42)
            self.assertAlmostEqual(e2.value("w3u", "H000", "ua1c"), 1.5)
            self.assertAlmostEqual(e2.value("w3a", "A000", "acdn", 2), 4.25)
            self.assertAlmostEqual(e2.value("w3a", "A000", "acdn", 1), 9.0)
            self.assertEqual(e2.value("w3t", "I000", "igol"), 777)
            a = mq.MPQArchive(out)
            j = a.read_file("war3map.j")
            self.assertIn(b'call BJDebugMsg("ok")\r\n', j)                    # giu CRLF
            self.assertEqual(j.count(b"\r\n"), CRLF_JASS.count(b"\r\n"))
            self.assertEqual(a.read_file("war3map.w3i"), mq.MPQArchive(src).read_file("war3map.w3i"))

    def test_validation_and_revert(self):
        with tempfile.TemporaryDirectory() as d:
            src, _ = make_map(d)
            e = wc3_edit.MapEditor(ex.analyze(src, save=False))
            with self.assertRaises(wc3_edit.EditError):
                e.set("w3u", "H000", "ustr", "abc")
            with self.assertRaises(wc3_edit.EditError):
                e.set("w3u", "ZZZZ", "ustr", 1)               # object khong ton tai
            with self.assertRaises(wc3_edit.EditError):
                e.set("w3u", "H0", "ustr", 1)
            e.set("w3u", "H000", "ustr", "7")
            self.assertEqual(e.value("w3u", "H000", "ustr"), 7)
            self.assertEqual(e.orig_value("w3u", "H000", "ustr"), 5)
            e.revert("w3u", "H000")
            self.assertFalse(e.dirty())
            with self.assertRaises(wc3_edit.EditError):
                e.save(src)                                       # khong ghi de map goc
            with self.assertRaises(wc3_edit.EditError):
                e.apply_json({"script_replace": [["khong-co-trong-script", "x"]]})

    def test_list_field_validation_with_pack(self):
        wb.reset()
        if not wb.available():
            wb.disable()
            self.skipTest("khong co goi du lieu goc")
        try:
            wc3_edit._META.clear()
            with tempfile.TemporaryDirectory() as d:
                src, _ = make_map(d)
                e = wc3_edit.MapEditor(ex.analyze(src, save=False))
                self.assertEqual(e.set("w3u", "H000", "uabi", " AInv , A000 "), "AInv,A000")
                with self.assertRaises(wc3_edit.EditError):
                    e.set("w3u", "H000", "uabi", "AInv,TOOLONG")
                e.set("w3u", "hfoo", "uhpm", 555)                 # object goc cua game
                self.assertIn("uhpm", e.fields_for("w3u", "hfoo"))
                self.assertEqual(e.field_info("w3a", "acdn")["leveled"], True)
                out = os.path.join(d, "p.w3x")
                e.save(out)
                e2 = wc3_edit.MapEditor(ex.analyze(out, save=False))
                self.assertEqual(e2.value("w3u", "hfoo", "uhpm"), 555)
                self.assertEqual(e2.value("w3u", "H000", "uabi"), "AInv,A000")
        finally:
            wb.disable()
            wc3_edit._META.clear()

    def test_jass_check(self):
        self.assertEqual(wc3_edit.jass_check(JASS.decode()), [])
        bad = "function f takes nothing returns nothing\nif x then\nendfunction\n"
        w = wc3_edit.jass_check(bad)
        self.assertTrue(w and any("if" in x for x in w))
        self.assertEqual(wc3_edit.jass_check('function f takes nothing returns nothing\n'
                                             'call A("endif // loop")\nendfunction\n'), [])

    def test_cli_apply_edits(self):
        with tempfile.TemporaryDirectory() as d:
            src, _ = make_map(d)
            ej = os.path.join(d, "e.json")
            with open(ej, "w") as fh:
                json.dump({"unit": {"H000": {"ustr": 11}}}, fh)
            out = os.path.join(d, "cli.w3x")
            self.assertEqual(ex.main([src, "--apply-edits", ej, "--save-map", out, "-q"]), 0)
            e = wc3_edit.MapEditor(ex.analyze(out, save=False))
            self.assertEqual(e.value("w3u", "H000", "ustr"), 11)
            self.assertEqual(ex.main([src, "--save-map", src, "-q"]), 1)        # tu choi ghi de
            with open(ej, "w") as fh:
                json.dump({"unit": {"H000": {"ustr": "x"}}}, fh)
            self.assertEqual(ex.main([src, "--apply-edits", ej, "--save-map", os.path.join(d, "z.w3x"), "-q"]), 1)


class TestQtEdit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            import wc3_qt_gui  # noqa: F401
        except Exception as e:
            raise unittest.SkipTest("khong co PySide6: %s" % e)

    def test_edit_mode_script_and_save(self):
        import wc3_qt_gui as q
        app = q.make_app()
        sys.argv.append("--selftest-nodialog")     # khong mo hop thoai modal trong test
        self.addCleanup(sys.argv.remove, "--selftest-nodialog")
        win = q.MainWindow()
        win.show()
        with tempfile.TemporaryDirectory() as d:
            src, _ = make_map(d)
            win.output_root = d
            win.set_map(src)
            res = ex.analyze(src, output_root=d, log=lambda m: None)
            win._finish(res)
            app.processEvents()
            self.assertIsNotNone(win.editor)
            self.assertTrue(win.save_btn.isEnabled())
            u = win.unit_tab
            self.assertTrue(u.select_id("H000"))
            u.edit_btn.setChecked(True)
            app.processEvents()
            q.QTimer.singleShot(0, lambda: None)
            app.processEvents()
            self.assertTrue(u.edit_mode)
            self.assertTrue(u.edit_field("ustr", "33"))
            self.assertFalse(u.edit_field("ustr", "abc"))
            self.assertTrue(u.err_lbl.isVisibleTo(u))
            key = ("w3u", "H000", "ustr", 0)
            # v4.4: gia tri sai duoc giu (o do) va chan luu
            self.assertIn(key, win._lg().invalid)
            self.assertIsNone(win.save_map(os.path.join(d, "blocked.w3x")))
            self.assertFalse(os.path.exists(os.path.join(d, "blocked.w3x")))
            w = u.widget_for(key)
            self.assertIsNotNone(w)                       # STR: o -/+ cua khoi thuoc tinh hero
            self.assertEqual(w.edit.text(), "abc")
            self.assertEqual(w.edit.property("state"), "err")
            self.assertIn("chưa lưu", win.dirty_lbl.text())
            u._on_undo(key)
            self.assertEqual(w.edit.text(), "5")
            self.assertEqual(w.edit.property("state"), "")
            self.assertFalse(win.editor.edits)
            self.assertFalse(win._lg().invalid)
            self.assertFalse(hasattr(w, "plus"))          # v4.4.1: khong con nut −/+
            w.commit_text("6")                            # go 6 : 5 -> 6
            self.assertEqual(win.editor.value("w3u", "H000", "ustr"), 6)
            self.assertEqual(w.edit.property("state"), "chg")
            u._on_undo(key)
            u.edit_field("ustr", "34")
            # nhap lai gia tri goc = hoan tac
            u.edit_field("ustr", "5")
            self.assertFalse(win.editor.edits)
            u.edit_field("ustr", "34")
            # ability theo cap
            win.abil_tab.set_data([{"id": "A000", "name": "Spell", "description": ""}], u.ctx)
            a = win.abil_tab
            a.select_id("A000")
            a.edit_mode = True
            a.show_detail(a.current())
            self.assertTrue(a.edit_field("acdn", "2.5", level=2))
            self.assertAlmostEqual(win.editor.value("w3a", "A000", "acdn", 2), 2.5)
            # script: sua, thay, den dong
            st = win.script_tab
            self.assertTrue(st.edit_btn.isEnabled())
            st.edit_btn.setChecked(True)
            self.assertFalse(st.view.isReadOnly())
            self.assertFalse(st.indent.isChecked())
            st.search_for('BJDebugMsg("hi")')
            st.rq.setText('BJDebugMsg("A")')
            self.assertEqual(st.replace_one(), 1)
            self.assertTrue(st.modified)
            st.search_for('BJDebugMsg("hi")')
            n_left = len(st.view.matches)
            self.assertEqual(st.replace_all(), n_left)
            self.assertTrue(st.goto_line(3))
            self.assertEqual(st.view.textCursor().blockNumber(), 2)
            self.assertEqual(st.check_jass(), [])
            self.assertIn("●", win.tabs.tabText(win.TAB_SCRIPT))
            out = os.path.join(d, "gui.w3x")
            rep = win.save_map(out)
            self.assertIsNotNone(rep)
            self.assertFalse(win.unsaved)
            self.assertIn("Đã lưu", win.dirty_lbl.text())
            e = wc3_edit.MapEditor(ex.analyze(out, save=False))
            self.assertEqual(e.value("w3u", "H000", "ustr"), 34)
            self.assertAlmostEqual(e.value("w3a", "A000", "acdn", 2), 2.5)
            j = mq.MPQArchive(out).read_file("war3map.j")
            self.assertNotIn(b'BJDebugMsg("hi")', j)
            self.assertEqual(j.count(b'BJDebugMsg("A")'), 200)
            self.assertEqual(len(j), len(CRLF_JASS) - 200)       # "hi" -> "A" x 200
            self.assertIsNone(win.save_map(src))     # khong ghi de map goc
        win.unsaved = False
        win.close()


if __name__ == "__main__":
    unittest.main()
