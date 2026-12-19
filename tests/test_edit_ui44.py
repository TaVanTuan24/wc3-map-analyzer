# -*- coding: utf-8 -*-
"""Test v4.4: trang sua moi (kiem tra gia tri, bang Thay doi, ability gan kem, luoi cap, o -/+)."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import wc3_extract as ex        # noqa: E402
import wc3_builtin as wb        # noqa: E402
import wc3_edit                 # noqa: E402
import wc3_edit_logic           # noqa: E402
from test_edit431 import make_slk_map   # noqa: E402


class _PackCase(unittest.TestCase):
    def setUp(self):
        wb.reset()
        if not wb.available():
            wb.disable()
            self.skipTest("khong co goi du lieu goc")
        wc3_edit._META.clear()

    def tearDown(self):
        wb.disable()
        wc3_edit._META.clear()


class TestLogic44(_PackCase):
    def test_check_invalid_changes_sums(self):
        with tempfile.TemporaryDirectory() as d:
            res = ex.analyze(make_slk_map(d), save=False)
            lg = wc3_edit_logic.EditLogic(wc3_edit.MapEditor(res))
            self.assertEqual(lg.check("w3u", "umvs", "600")[0], "tối đa 522 (giới hạn của game)")
            self.assertIsNone(lg.check("w3u", "umvs", "522")[0])
            self.assertIn("≥ 0", lg.check("w3t", "iuse", "-1")[0])
            self.assertIsNone(lg.check("w3u", "uhpm", "900000")[0])       # vuot maxVal WE: chi canh bao
            self.assertIn("World Editor", lg.check("w3u", "uhpm", "900000")[1])
            ch, _old, err = lg.commit("w3a", "A00X", "Iatt", "-5", 1)
            self.assertFalse(ch)
            self.assertIn("≥ 0", err)
            self.assertEqual(lg.errors(), [err])
            self.assertEqual(lg.cell("A00X", "Iatt", 1)["val"], "-5")     # o giu chu da go (hien do)
            ch, _old, err = lg.commit("w3a", "A00X", "Iatt", "20", 1)
            self.assertTrue(ch and err is None)
            self.assertEqual(lg.errors(), [])
            sums = lg.linked_sums("w3t", "I00X")
            self.assertEqual([(f, o, v) for f, _l, o, v, _a, _b in sums], [("Iatt", "20", "40")])   # A00X x2
            self.assertEqual(lg.tooltip_suggestions("w3t", "I00X"), [("Iatt", "Tăng sát thương", "20", "40", 1)])
            lg.commit("w3t", "I00X", "iuse", "x", 0)
            ch = lg.changes()
            self.assertEqual([(k, o, [r[0] for r in rows]) for k, o, rows in ch],
                             [("w3a", "A00X", ["Iatt"]), ("w3t", "I00X", ["iuse"])])
            self.assertEqual(ch[1][2][0][4], "x")
            self.assertTrue(ch[1][2][0][5])                               # loi
            self.assertEqual(lg.count(), (2, 2))
            self.assertEqual(lg.linear(1, 4, 10, 40, 0), {1: "10", 2: "20", 3: "30", 4: "40"})
            self.assertEqual(lg.stepped("w3a", "A00X", "Iatt", 1, 1), "21")
            lg.revert_all()
            self.assertEqual((lg.count(), lg.errors()), ((0, 0), []))


class TestQtEditPage44(_PackCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            import wc3_qt_gui  # noqa: F401
        except Exception as e:
            raise unittest.SkipTest("khong co PySide6: %s" % e)

    def test_item_linked_diff_grid_save(self):
        import wc3_qt_gui as q
        app = q.make_app()
        sys.argv.append("--selftest-nodialog")
        self.addCleanup(sys.argv.remove, "--selftest-nodialog")
        win = q.MainWindow()
        win.show()

        def pump():
            for _ in range(6):
                app.processEvents()
        with tempfile.TemporaryDirectory() as d:
            src = make_slk_map(d)
            win.set_map(src)
            win._finish(ex.analyze(src, output_root=d, log=lambda m: None))
            pump()
            self.assertTrue(win.seg_edit.isEnabled())
            win.seg_edit.click()
            pump()
            self.assertTrue(win.item_tab.edit_mode and win.abil_tab.edit_mode)
            it = win.item_tab
            win.tabs.setCurrentIndex(win.TAB_ITEM)
            self.assertTrue(it.select_id("I00X"))
            pump()
            self.assertTrue(it.side.isVisible())
            le = it.widget_for(("w3a", "A00X", "Iatt", 1)) or it.widget_for(("w3a", "A00X", "Iatt", 0))
            self.assertIsNotNone(le, "o sua ability gan kem")
            le.commit_text("20")
            pump()
            self.assertEqual(win.editor.value("w3a", "A00X", "Iatt", 1), 20)
            self.assertTrue(it.sugg_buttons)
            it.sugg_buttons[-1].click()
            pump()
            self.assertEqual(win.editor.value("w3t", "I00X", "utub"), "Gives [+40] ATTACK")
            # bang Thay doi
            it.diff.refresh()
            self.assertEqual(sorted((r[0], r[1], r[2]) for r in it.diff.rows),
                             [("w3a", "A00X", "Iatt"), ("w3t", "I00X", "utub")])
            self.assertTrue(it.diff.b_save.isEnabled())
            # o sai -> chan luu
            it.widget_for(("w3t", "I00X", "iuse", 0)).commit_text("-3")
            pump()
            it.diff.refresh()
            self.assertFalse(it.diff.b_save.isEnabled())
            self.assertIn("lỗi", win.pill.text())
            self.assertIsNone(win.save_map(os.path.join(d, "x.w3x")))
            win.undo_key(("w3t", "I00X", "iuse", 0))
            it.diff.refresh()
            self.assertTrue(it.diff.b_save.isEnabled())
            # bam dong -> nhay toi luoi cap cua ability
            self.assertTrue(win.navigate("w3a", "A00X", "Iatt", 1))
            pump()
            a = win.abil_tab
            self.assertEqual(win.tabs.currentIndex(), win.TAB_ABIL)
            self.assertIsNotNone(a.grid)
            self.assertIn("Iatt", a.grid.fids)
            self.assertEqual(a.quick.fid, "Iatt")
            a.grid.edit_cell("Iatt", 1, "25")
            pump()
            self.assertEqual(win.editor.value("w3a", "A00X", "Iatt", 1), 25)
            # v4.4.1: khong con nut −10% / +10% / ×2 / = gốc
            from PySide6.QtWidgets import QPushButton
            txt = [b.text() for b in a.quick.findChildren(QPushButton)]
            for bad in ("−10%", "+10%", "×2", "= gốc"):
                self.assertNotIn(bad, txt)
            a.quick.new.setText("50")        # go gia tri moi -> Ap dung cho cap dang chon
            a.quick.apply()
            self.assertEqual(win.editor.value("w3a", "A00X", "Iatt", 1), 50)
            a.quick.undo_cell()
            self.assertNotIn(("w3a", "A00X", "Iatt", 1), win.editor.edits)
            a.grid.edit_cell("Iatt", 1, "20")
            pump()
            # luu bang nut cua bang Thay doi
            out = os.path.join(d, "ui44.w3x")
            win.last_saved = out
            win._refresh_diffs()
            a.diff.refresh()
            a.diff.b_save.click()
            pump()
            self.assertFalse(win.unsaved)
            e2 = wc3_edit.MapEditor(ex.analyze(out, save=False))
            self.assertEqual(e2.value("w3a", "A00X", "Iatt", 1), "20")
            self.assertEqual(e2.value("w3t", "I00X", "utub"), "Gives [+40] ATTACK")
            win.seg_view.click()
            pump()
            self.assertFalse(it.edit_mode)
            self.assertFalse(it.side.isVisible())
        win.unsaved = False
        win.close()

    def test_narrow_window_no_overflow(self):
        """v4.4.1: cua so 1000x600 (1280x720 @125%...): trang sua khong bi tran ngang, tab khong co nut truot."""
        import wc3_qt_gui as q
        from PySide6.QtWidgets import QPushButton
        app = q.make_app()
        sys.argv.append("--selftest-nodialog")
        self.addCleanup(sys.argv.remove, "--selftest-nodialog")
        win = q.MainWindow()
        win.resize(1000, 600)
        win.show()

        def pump():
            for _ in range(8):
                app.processEvents()
        with tempfile.TemporaryDirectory() as d:
            src = make_slk_map(d)
            win.set_map(src)
            win._finish(ex.analyze(src, output_root=d, log=lambda m: None))
            pump()
            win.seg_edit.click()
            pump()
            self.assertFalse(win.tabs.tabBar().usesScrollButtons())
            self.assertLessEqual(win._hl.minimumSize().width(), win.width())
            for tab, idx, oid in ((win.item_tab, win.TAB_ITEM, "I00X"), (win.abil_tab, win.TAB_ABIL, "A00X")):
                win.tabs.setCurrentIndex(idx)
                self.assertTrue(tab.select_id(oid))
                pump()
                self.assertTrue(tab._compact)
                body = tab.scroll.widget()
                self.assertLessEqual(body.minimumSizeHint().width(), tab.scroll.viewport().width() + 1, oid)
                holder = tab.side.ctx_holder
                self.assertLessEqual(holder.minimumSizeHint().width(), tab.side.ctx_scroll.viewport().width() + 1, oid)
                txt = [b.text() for b in tab.findChildren(QPushButton)]
                for bad in ("−10%", "+10%", "×2", "= gốc", "× Nhân %", "−", "+"):
                    self.assertNotIn(bad, txt)
        win.unsaved = False
        win.close()

    @staticmethod
    def _overflow(scroll):
        """Widget con (khong nam trong scroll area long nhau) co mep phai vuot viewport."""
        from PySide6.QtCore import QPoint
        from PySide6.QtWidgets import QWidget
        vp = scroll.viewport()
        body = scroll.widget()
        out = []
        if body.width() > vp.width() + 1:
            out.append(("BODY", body.width(), vp.width()))
        for w in body.findChildren(QWidget):
            if not w.isVisibleTo(body):
                continue
            p, inner = w.parentWidget(), False
            while p is not None and p is not body:
                if p.inherits("QAbstractScrollArea"):
                    inner = True
                    break
                p = p.parentWidget()
            if inner:
                continue
            right = w.mapTo(vp, QPoint(w.width(), 0)).x()
            if right > vp.width() + 1:
                out.append((type(w).__name__, w.objectName(), right, vp.width()))
        return out

    def test_v442_no_overflow_and_used_by(self):
        """v4.4.2: 1000x600 / 1024x640: noi dung giua + cot phai khong rong hon viewport (Xem + Sửa);
        trang ability co muc "Dùng bởi" bam duoc -> mo item (giu che do)."""
        import wc3_qt_gui as q
        app = q.make_app()
        sys.argv.append("--selftest-nodialog")
        self.addCleanup(sys.argv.remove, "--selftest-nodialog")

        def pump():
            for _ in range(10):
                app.processEvents()
        with tempfile.TemporaryDirectory() as d:
            src = make_slk_map(d)
            res = ex.analyze(src, output_root=d, log=lambda m: None)
            for size in ((1000, 600), (1024, 640)):
                win = q.MainWindow()
                win.resize(*size)
                win.show()
                win.set_map(src)
                win._finish(res)
                pump()
                for mode in (False, True):
                    win.set_edit_mode(mode)
                    pump()
                    for tab, idx, oid in ((win.item_tab, win.TAB_ITEM, "I00X"), (win.item_tab, win.TAB_ITEM, "I00H"),
                                          (win.abil_tab, win.TAB_ABIL, "A00X"), (win.abil_tab, win.TAB_ABIL, "A00H"),
                                          (win.unit_tab, win.TAB_UNIT, None)):
                        win.tabs.setCurrentIndex(idx)
                        if oid is None:
                            cur = tab.current()
                            if cur is None:
                                continue
                            oid = cur["id"]
                        self.assertTrue(tab.select_id(oid), oid)
                        pump()
                        self.assertEqual(self._overflow(tab.scroll), [], (size, mode, oid))
                        if mode and tab.side.isVisible():
                            self.assertEqual(self._overflow(tab.side.ctx_scroll), [], (size, mode, oid, "side"))
                # Dung boi: A00X <- I00X (ca 2 che do)
                for mode in (False, True):
                    win.set_edit_mode(mode)
                    pump()
                    win.tabs.setCurrentIndex(win.TAB_ABIL)
                    a = win.abil_tab
                    self.assertTrue(a.select_id("A00X"))
                    pump()
                    self.assertIn("I00X", a.used_by_chips)
                    a.used_by_chips["I00X"].clicked.emit("I00X")
                    pump()
                    self.assertEqual(win.tabs.currentIndex(), win.TAB_ITEM)
                    self.assertEqual(win.item_tab.current()["id"], "I00X")
                    self.assertEqual(win.item_tab.edit_mode, mode)
                    # link trong canh bao / the ability gan kem
                    win.tabs.setCurrentIndex(win.TAB_ABIL)
                    a.goto("w3t", "I00H")
                    pump()
                    self.assertEqual(win.item_tab.current()["id"], "I00H")
                win.unsaved = False
                win.close()


if __name__ == "__main__":
    unittest.main()
