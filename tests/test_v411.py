# -*- coding: utf-8 -*-
"""v4.11: so do ghep do keo chuot de di chuyen, lan chuot phong to / thu nho quanh con tro (20%..400%),
bam vs keo (nguong), 'Vua khung' / '100%', xuat PNG luon 100%. Dung map KVCT that (thieu thi bo qua)."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("WC3TR_HOME", tempfile.mkdtemp(prefix="wc3craft_home_"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

MAPS = os.environ.get("WC3_TEST_MAPS") or "/workspace/wc3_maps"
KVCT = os.path.join(MAPS, "KVCT v3.195.w3x")


@unittest.skipUnless(os.path.isfile(KVCT), "thieu map KVCT")
class TestZoomPan411(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import wc3_qt_gui as G
        except Exception as e:  # noqa: BLE001
            raise unittest.SkipTest("khong co PySide6: %s" % e)
        import wc3_extract as ex
        import wc3_craft_ui as U
        cls.U = U
        cls.app = G.make_app()
        cls.res = ex.analyze(KVCT, output_root=tempfile.mkdtemp(), log=lambda m: None)
        cls.tab = U.CraftTab(None)
        cls.tab.resize(1250, 640)            # ~1280x720 logic
        cls.tab.show()
        cls.tab.set_map(KVCT, cls.res)
        db = cls.tab.db
        # item co cay rong nhat (rong hon vung nhin -> cuon ngang duoc)
        cls.pick = max(db.finals(), key=lambda i: (db.depth(i), len(db.base_materials(i)[0])))
        cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.tab.close()

    def setUp(self):
        self.tab.popup.hide()
        self.tab.select_item(self.pick)
        self.tab.canvas.expand_all()
        self.app.processEvents()
        self.cv = self.tab.canvas

    # ---- helpers
    def _mouse(self, kind, pos, buttons=None):
        from PySide6.QtCore import QEvent, QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        typ = {"press": QEvent.MouseButtonPress, "move": QEvent.MouseMove, "release": QEvent.MouseButtonRelease,
               "double": QEvent.MouseButtonDblClick}[kind]
        btn = Qt.NoButton if kind == "move" else Qt.LeftButton
        if buttons is None:
            buttons = Qt.NoButton if kind == "release" else Qt.LeftButton
        lp = QPointF(pos)
        ev = QMouseEvent(typ, lp, QPointF(self.cv.mapToGlobal(pos)), btn, buttons, Qt.NoModifier)
        getattr(self.cv, {"press": "mousePressEvent", "move": "mouseMoveEvent", "release": "mouseReleaseEvent",
                          "double": "mouseDoubleClickEvent"}[kind])(ev)
        self.app.processEvents()

    def _wheel(self, pos, delta=120):
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QWheelEvent
        ev = QWheelEvent(QPointF(pos), QPointF(self.cv.mapToGlobal(pos)), QPoint(0, 0), QPoint(0, delta),
                         Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
        self.cv.wheelEvent(ev)
        self.app.processEvents()

    def _empty_point(self):
        """mot diem trong vung nhin khong trung node nao"""
        from PySide6.QtCore import QPoint
        vp = self.tab.scroll.viewport()
        for y in range(10, vp.height() - 10, 7):
            for x in range(10, vp.width() - 10, 13):
                p = self.cv.mapFrom(vp, QPoint(x, y))
                if self.cv.node_at(p) is None:
                    return p
        self.fail("khong tim duoc cho trong")

    # ---- tests
    def test_zoom_limits(self):
        U = self.U
        self.assertEqual(self.cv.zoom, 1.0)
        self.assertAlmostEqual(self.cv.zoom_by(100), U.ZOOM_MAX)
        self.assertAlmostEqual(self.cv.zoom_by(1.5), 4.0)
        self.assertFalse(self.tab.b_zin.isEnabled())
        self.assertEqual(self.tab.zoom_lbl.text(), "400%")
        for _ in range(40):
            self._wheel(self._empty_point(), -120)
        self.assertAlmostEqual(self.cv.zoom, U.ZOOM_MIN)
        self.assertFalse(self.tab.b_zout.isEnabled())
        self.assertEqual(self.tab.zoom_lbl.text(), "20%")
        self.assertEqual(self.cv.width(), max(self.tab.scroll.viewport().width(),
                                              round(self.cv.tree_w * 0.2) + int(U.POP_RESERVE * 0.2)))
        self.tab.b_z100.click()
        self.assertEqual(self.cv.zoom, 1.0)

    def test_zoom_around_cursor(self):
        from PySide6.QtCore import QPoint
        vp = self.tab.scroll.viewport()
        hsb, vsb = self.tab.scroll.horizontalScrollBar(), self.tab.scroll.verticalScrollBar()
        self.assertGreater(hsb.maximum(), 0)
        hsb.setValue(hsb.maximum() // 2)
        self.app.processEvents()
        for vx, vy, d in ((vp.width() // 3, vp.height() // 2, 120), (2 * vp.width() // 3, vp.height() // 3, 240),
                          (vp.width() // 2, vp.height() // 2, -120)):
            a = self.cv.mapFrom(vp, QPoint(vx, vy))
            lx, ly = self.cv.to_logical(a)
            z0 = self.cv.zoom
            self._wheel(a, d)
            self.assertAlmostEqual(self.cv.zoom, z0 * self.U.ZOOM_STEP ** (d / 120.0), places=6)
            p = self.cv.mapTo(vp, self.cv.from_logical(lx, ly))
            self.assertLessEqual(abs(p.x() - vx), 2, (p, vx, vy))
            self.assertLessEqual(abs(p.y() - vy), 2, (p, vx, vy))
        # node van bam trung sau khi zoom (hit test theo ti le)
        n = self.cv.root
        self.assertIs(self.cv.node_at(self.cv.icon_rect(n).center()), n)

    def test_click_vs_drag(self):
        from PySide6.QtCore import QPoint
        got = []
        self.cv.node_clicked.connect(lambda i, r: got.append(i))
        n = next(x for x in self.cv.visible_nodes() if x.depth == 1)
        nr = self.cv.node_rect(n)
        self.tab.scroll.ensureVisible(nr.center().x(), nr.center().y(), 200, 200)
        self.app.processEvents()
        c = self.cv.icon_rect(n).center()
        # bam (rung tay 3px < nguong) -> mo bang thong tin
        self._mouse("press", c)
        self._mouse("move", c + QPoint(3, 1))
        self._mouse("release", c + QPoint(3, 1))
        self.assertEqual(got, [n.id])
        self.assertTrue(self.tab.popup.isVisible())
        # keo bat dau tren icon, qua nguong -> di chuyen cay, khong bam
        hsb, vsb = self.tab.scroll.horizontalScrollBar(), self.tab.scroll.verticalScrollBar()
        hsb.setValue(hsb.maximum() // 2)
        vsb.setValue(0)
        self.app.processEvents()
        h0, v0 = hsb.value(), vsb.value()
        c = self.cv.icon_rect(n).center()
        self._mouse("press", c)
        self._mouse("move", c + QPoint(-40, 0))
        self.assertTrue(self.cv.panning)
        self.assertEqual(self.cv.cursor().shape(), __import__("PySide6.QtCore", fromlist=["Qt"]).Qt.ClosedHandCursor)
        self._mouse("release", c + QPoint(-40, 0))
        self.assertEqual(got, [n.id])                  # khong co click moi
        self.assertEqual(hsb.value(), min(hsb.maximum(), h0 + 40))
        self.assertEqual(vsb.value(), v0)
        self.assertFalse(self.cv.panning)
        # keo cho trong: cung di chuyen; bam cho trong (khong keo) -> dong bang noi
        e = self._empty_point()
        self._mouse("press", e)
        self._mouse("move", e + QPoint(25, 0))
        self._mouse("release", e + QPoint(25, 0))
        self.assertEqual(got, [n.id])
        self.assertTrue(self.tab.popup.isVisible())
        e = self._empty_point()
        self._mouse("press", e)
        self._mouse("release", e)
        self.assertEqual(got[-1], "")
        self.assertFalse(self.tab.popup.isVisible())

    def test_fit_double_click_reset_and_dock(self):
        e = self._empty_point()
        self._mouse("press", e)
        self._mouse("release", e)
        self._mouse("double", e)
        z = self.cv.zoom
        self.assertTrue(self.cv.fit_mode)
        self.assertLess(z, 1.0)
        vp = self.tab.scroll.viewport()
        want = min(1.0, (vp.width() - 8) / self.cv.tree_w, (vp.height() - 8) / self.cv.tree_h)
        self.assertAlmostEqual(z, max(self.U.ZOOM_MIN, want), places=6)   # cay KVCT rat rong: cham san 20%
        if want >= self.U.ZOOM_MIN:
            self.assertLessEqual(round(self.cv.tree_w * z), vp.width())
        self.assertEqual(self.tab.zoom_lbl.text(), "%d%%" % round(z * 100))
        # bang noi (ke ca khi neo cot phai) khong doi zoom
        self.cv.zoom_by(1.6)
        z = self.cv.zoom
        n = next(x for x in self.cv.visible_nodes() if x.depth == 1)
        self.cv.click_node(n)
        self.app.processEvents()
        self.tab._dock_popup(self.cv.icon_rect(n))
        self.app.processEvents()
        self.assertTrue(self.tab.popup.isVisible())
        self.assertEqual(self.cv.zoom, z)
        self.tab.popup.hide()
        self.assertEqual(self.cv.zoom, z)
        # doi item goc -> ve 100%
        other = next(i for i in self.tab.db.finals() if i != self.pick)
        self.tab.select_item(other)
        self.assertEqual(self.cv.zoom, 1.0)
        self.assertFalse(self.cv.fit_mode)
        self.assertEqual(self.tab.zoom_lbl.text(), "100%")
        # cay nho hon (thu gon): vua khung that su nam gon trong vung nhin
        self.cv.collapse_all(2)
        self.app.processEvents()
        z = self.cv.fit_view()
        if self.cv.tree_w * self.U.ZOOM_MIN <= vp.width() - 8:
            self.assertLessEqual(round(self.cv.tree_w * z), vp.width())
            self.assertLessEqual(round(self.cv.tree_h * z), max(vp.height(), 200))

    def test_export_unaffected_by_zoom(self):
        from PySide6.QtGui import QImage
        d = tempfile.mkdtemp()
        self.cv.zoom_100()
        p1 = self.tab.export_png(os.path.join(d, "a.png"))
        self.cv.zoom_by(2.7)
        p2 = self.tab.export_png(os.path.join(d, "b.png"))
        self.cv.fit_view()
        p3 = self.tab.export_png(os.path.join(d, "c.png"))
        i1, i2, i3 = QImage(p1), QImage(p2), QImage(p3)
        self.assertEqual(i1.size(), i2.size())
        self.assertEqual(i1, i2)
        self.assertEqual(i1, i3)
        self.assertGreaterEqual(i1.width(), self.cv.tree_w)

    def test_ui_fits_1280x720(self):
        b = self.tab.zoom_bar
        self.assertTrue(b.isVisible())
        vp = self.tab.scroll.viewport().geometry()
        self.assertTrue(vp.contains(b.geometry()), (vp, b.geometry()))
        self.assertLess(b.width(), vp.width() // 2)


if __name__ == "__main__":
    unittest.main()
