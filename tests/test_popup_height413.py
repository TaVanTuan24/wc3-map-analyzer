# -*- coding: utf-8 -*-
"""v4.13 (UI): bang mo ta ben phai tab Ghep do doi khi bi bop nho (chi hien 'Nguon' + 1 nguyen lieu, nut bi keo len).
Nguyen nhan: chieu cao lay tu body.sizeHint() ngay sau khi dung lai noi dung (widget cu cho deleteLater, layout chua
activate) -> ~128px -> san 260px. Nay: bang luon cao het vung cay (hoac cot neo), than cuon, nut o day; doi co / doi
item van giu dung; khong che thanh zoom goc duoi-trai. Dung map Chung Mat Thanh Dien (thieu thi bo qua)."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("WC3TR_HOME", tempfile.mkdtemp(prefix="wc3craft_home_"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

MAPS = os.environ.get("WC3_TEST_MAPS") or "/workspace/wc3_maps"
CMTD = os.path.join(MAPS, "batch", "ChungMatThanhDien_v2.0.1.w3x")


@unittest.skipUnless(os.path.isfile(CMTD), "thieu map Chung Mat Thanh Dien")
class TestPopupHeight413(unittest.TestCase):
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
        cls.res = ex.analyze(CMTD, output_root=tempfile.mkdtemp(), log=lambda m: None)
        cls.tab = U.CraftTab(None)
        cls.tab.resize(1250, 640)            # ~1280x720 logic
        cls.tab.show()
        cls.tab.set_map(CMTD, cls.res)
        cls.app.processEvents()
        db = cls.tab.db
        cls.roots = [i for i in sorted(db.finals()) if db.recipes_for(i)][:8]

    @classmethod
    def tearDownClass(cls):
        cls.tab.close()

    def _check(self, where=""):
        from PySide6.QtCore import QPoint, QRect
        tab, pop = self.tab, self.tab.popup
        self.assertTrue(pop.isVisible())
        g = pop.geometry()
        if tab._docked:
            dr = QRect(tab.dock.mapTo(tab, QPoint(0, 0)), tab.dock.size()).adjusted(6, 6, -6, -6)
            self.assertEqual(g, QRect(dr.left(), dr.top(), pop.width(), dr.height()), where)
            return
        area = tab._area().adjusted(6, 6, -6, -6)
        self.assertTrue(tab._area().contains(g), (where, g, area))
        self.assertEqual(g.top(), area.top(), where)
        zb = QRect(tab.zoom_bar.mapTo(tab, QPoint(0, 0)), tab.zoom_bar.size())
        if g.left() <= zb.right() and g.right() >= zb.left():
            self.assertLess(g.bottom(), zb.top(), (where, g, zb))     # khong che thanh zoom
        else:
            self.assertEqual(g.height(), area.height(), (where, g, area))   # cao het vung cay (khong bi bop)
        self.assertGreaterEqual(g.height(), 120, where)
        # nut o day bang, than cuon lap phan con lai
        self.app.processEvents()
        b = pop.b_item.geometry()
        self.assertGreater(b.bottom(), pop.height() - 40, (where, b, pop.height()))
        self.assertGreaterEqual(pop.scroll.geometry().bottom(), pop.height() - 80, where)

    def test_click_sequence_stable(self):
        tab = self.tab
        n_checked = 0
        for iid in self.roots:
            tab.select_item(iid)
            self.app.processEvents()
            nodes = [x for x in tab.canvas.visible_nodes() if x.depth <= 2][:4] + [tab.canvas.root]
            for n in nodes:
                tab.canvas.click_node(n)          # do ngay, khong processEvents (dung luc nguoi dung bam lien tiep)
                self._check("%s/%s" % (iid, n.id))
                n_checked += 1
        self.assertGreater(n_checked, 10)

    def test_resize_follows(self):
        tab = self.tab
        tab.select_item(self.roots[1])
        self.app.processEvents()
        n = next(x for x in tab.canvas.visible_nodes() if x.depth == 1)
        tab.canvas.click_node(n)
        self._check("first")
        for w, h in ((1250, 540), (1250, 700), (1180, 600), (1250, 640)):
            tab.resize(w, h)
            self.app.processEvents()
            self.app.processEvents()
            if tab.popup.isVisible():
                self._check("resize %dx%d" % (w, h))

    def test_left_placement_avoids_zoom_bar(self):
        """ep bang noi sang trai (node o mep phai): khong de len thanh zoom"""
        from PySide6.QtCore import QPoint, QRect
        tab = self.tab
        tab.resize(900, 640)                 # vung cay hep: cot nao cua bang noi cung trung cot thanh zoom
        self.app.processEvents()
        try:
            tab.select_item(self.roots[0])
            self.app.processEvents()
            tab.canvas.click_node(tab.canvas.root)
            tab._undock()
            a = tab._area()
            rr = QRect(a.left() + 500, a.top() + 40, 48, 48)     # ben phai khong du cho -> bang sang trai, trung cot zoom
            tab._pop_rect = QRect(tab.canvas.mapFrom(tab, rr.topLeft()), rr.size())
            tab._place_popup()
            g = tab.popup.geometry()
            zb = QRect(tab.zoom_bar.mapTo(tab, QPoint(0, 0)), tab.zoom_bar.size())
            self.assertTrue(g.left() <= zb.right() and g.right() >= zb.left(), (g, zb))   # dung la ca can test
            self._check("forced")
            self.assertFalse(g.intersects(zb), (g, zb))
        finally:
            tab.resize(1250, 640)
            self.app.processEvents()

    def test_ideal_height_not_used(self):
        """noi dung it hay nhieu thi chieu cao bang van nhu nhau (khong phu thuoc sizeHint)"""
        tab = self.tab
        hs = set()
        for iid in self.roots[:4]:
            tab.select_item(iid)
            self.app.processEvents()
            tab.canvas.click_node(tab.canvas.root)
            if not tab._docked and tab.popup.x() > tab.zoom_bar.mapTo(tab, tab.zoom_bar.rect().topRight()).x():
                hs.add(tab.popup.height())
        self.assertLessEqual(len(hs), 1, hs)

    def test_late_scroll_to_root_cancelled_by_zoom(self):
        """v4.13: doi item roi zoom ngay (< 150 ms): timer cuon-ve-goc tre khong duoc keo thanh cuon ve goc nua"""
        import time
        from PySide6.QtCore import QPoint
        tab, cv = self.tab, self.tab.canvas
        tab.popup.hide()
        tab.select_item(self.roots[0])
        vp = tab.scroll.viewport()
        a = cv.mapFrom(vp, QPoint(vp.width() // 3, vp.height() // 2))
        cv.zoom_by(3.0, a)                         # nhu lan chuot ngay sau khi doi item
        hsb = tab.scroll.horizontalScrollBar()
        self.assertGreater(hsb.maximum(), 0)
        root_x = max(0, min(hsb.maximum(), cv.node_rect(cv.root).center().x() - vp.width() // 2))
        h0 = 0 if root_x > hsb.maximum() // 2 else hsb.maximum()      # vi tri khac han vi tri 'cuon ve goc'
        hsb.setValue(h0)
        t0 = time.time()
        while time.time() - t0 < 0.4:              # qua moc 0 ms va 150 ms cua timer cu
            self.app.processEvents()
            time.sleep(0.01)
        self.assertEqual(hsb.value(), h0)
        self.assertAlmostEqual(cv.zoom, 3.0)
        # khong zoom: van cuon ve goc nhu cu (node goc nam trong tam nhin)
        tab.select_item(self.roots[1])
        t0 = time.time()
        while time.time() - t0 < 0.3:
            self.app.processEvents()
            time.sleep(0.01)
        r = cv.node_rect(cv.root)
        self.assertTrue(vp.rect().intersects(r.translated(cv.mapTo(vp, QPoint(0, 0)))))
        self.assertFalse(tab._root_timer.isActive())


if __name__ == "__main__":
    unittest.main()
