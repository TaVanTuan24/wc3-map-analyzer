# -*- coding: utf-8 -*-
"""Test v4.3.1: map luu object o dang SLK (w3x2lni) -> sua thang SLK/txt; nhan field; ability gan kem; loc real-time."""
import os
import struct
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import wc3_mpq as mq            # noqa: E402
import wc3_extract as ex        # noqa: E402
import wc3_builtin as wb        # noqa: E402
import wc3_edit                 # noqa: E402
import wc3_edit_logic           # noqa: E402
import wc3_slkwriter as sw      # noqa: E402
from mpq_builder import F, build_mpq, wrap_hm3w   # noqa: E402

wb.disable()

ABIL_SLK = (b'ID;PWXL;N;E\r\nB;X5;Y3;D0\r\nC;X1;Y1;K"alias"\r\nC;X2;K"code"\r\nC;X3;K"DataA1"\r\nC;X4;K"levels"\r\n'
            b'C;X5;K"Cool1"\r\nC;X1;Y2;K"A00X"\r\nC;X2;K"AIat"\r\nC;X3;K10\r\nC;X4;K1\r\n'
            b'C;X1;Y3;K"A00H"\r\nC;X2;K"AIha"\r\nC;X3;K500\r\nC;X4;K1\r\nE\r\n')
ITEM_SLK = (b'ID;PWXL;N;E\r\nC;X1;Y1;K"itemID"\r\nC;X2;K"abilList"\r\nC;X3;K"goldcost"\r\n'
            b'C;X1;Y2;K"I00X"\r\nC;X2;K"A00X,A00X"\r\nC;X1;Y3;K"I00H"\r\nC;X2;K"A00H"\r\nC;X3;K50\r\nE\r\n')
ABIL_TXT = b"[A00X]\r\nName=Damage +10\r\n\r\n[A00H]\r\nName=Potion 500\r\n"
ITEM_TXT = (b"[I00X]\r\nName=Sword\r\nUbertip=Gives [+20] ATTACK\r\n\r\n"
            b"[I00H]\r\nName=Potion\r\nUbertip=\"Heals 500, instantly\"\r\n")
JASS = b"function main takes nothing returns nothing\r\ncall X('A00H')\r\nendfunction\r\n"


def make_slk_map(d):
    files = [F("war3map.j", JASS), F("Units\\AbilityData.slk", ABIL_SLK), F("Units\\ItemData.slk", ITEM_SLK),
             F("Units\\CampaignAbilityStrings.txt", ABIL_TXT), F("Units\\ItemStrings.txt", ITEM_TXT),
             F("war3map.w3i", struct.pack("<III", 25, 1, 1) + b"Map\0A\0B\0C\0" + bytes(50))]
    p = os.path.join(d, "slk.w3x")
    with open(p, "wb") as fh:
        fh.write(wrap_hm3w(build_mpq(files)))
    return p


class TestSlkWriter(unittest.TestCase):
    def test_slk_set_existing_new_cell_new_column(self):
        d = sw.SlkDoc(ABIL_SLK)
        self.assertEqual(d.get("A00X", "DataA1"), "10")
        d.set("A00X", "DataA1", 20)
        d.set("A00X", "Cool1", 2.5)            # o chua co -> them
        d.set("A00H", "DataB1", 7)             # cot chua co -> them cot + sua B
        out = d.serialize()
        self.assertIn(b"C;X3;K20\r\n", out)
        self.assertIn(b"C;X5;Y2;K2.5\r\n", out)
        self.assertIn(b"B;X6;Y3;D0", out)
        import wc3_slk
        t = wc3_slk.parse_slk(out)
        h = t[0]
        rows = {r[0]: dict(zip(h, r)) for r in t[1:]}
        self.assertEqual(rows["A00X"]["DataA1"], "20")
        self.assertEqual(rows["A00X"]["Cool1"], "2.5")
        self.assertEqual(rows["A00H"]["DataB1"], "7")
        self.assertEqual(rows["A00H"]["DataA1"], "500")
        # chi dong da sua thay doi
        a, b = ABIL_SLK.split(b"\r\n"), out.split(b"\r\n")
        self.assertEqual(len(b), len(a) + 3)
        with self.assertRaises(sw.SlkError):
            d.set("ZZZZ", "DataA1", 1)

    def test_txt_set(self):
        t = sw.TxtDoc(ITEM_TXT)
        t.set("I00X", "Ubertip", "Gives [+40] ATTACK")
        t.set("I00X", "Tip", "Buy, sell")            # key moi, co dau phay -> ngoac kep
        t.set("I00H", "Name", "B", index=1)          # danh sach
        out = t.serialize().decode()
        self.assertIn("Ubertip=Gives [+40] ATTACK\r\n", out)
        self.assertIn('Tip="Buy, sell"', out)
        self.assertIn('Name="Potion","B"', out)
        self.assertIn('Ubertip="Heals 500, instantly"', out)


class TestSlkModeMap(unittest.TestCase):
    """Can goi du lieu goc (AbilityMetaData...) de biet field nao nam o SLK nao."""

    def setUp(self):
        wb.reset()
        if not wb.available():
            wb.disable()
            self.skipTest("khong co goi du lieu goc")
        wc3_edit._META.clear()

    def tearDown(self):
        wb.disable()
        wc3_edit._META.clear()

    def test_targets_write_readback_and_logic(self):
        with tempfile.TemporaryDirectory() as d:
            src = make_slk_map(d)
            res = ex.analyze(src, save=False)
            e = wc3_edit.MapEditor(res)
            self.assertEqual(e.value("w3a", "A00X", "Iatt", 1), "10")
            self.assertEqual(e.label("w3a", "Iatt"), "Tăng sát thương")
            self.assertEqual(e.label("w3a", "Ihpg"), "Hồi máu")
            self.assertEqual(e.target("w3a", "A00X", "Iatt", 1), ("slk", "Units\\AbilityData.slk", "DataA1"))
            self.assertEqual(e.target("w3a", "A00X", "Iatt", 5), ("od",))       # cap 5+ -> w3a
            self.assertEqual(e.target("w3t", "I00X", "igol")[0], "slk")
            self.assertEqual(e.target("w3t", "I00X", "utub")[:3], ("txt", "Units\\ItemStrings.txt", "Ubertip"))
            self.assertEqual(e.target("w3u", "hfoo", "uhpm"), ("od",))            # object goc, map khong co SLK unit
            lg = wc3_edit_logic.EditLogic(e, res)
            self.assertIn("Iatt", lg.specific_fields("A00X"))
            self.assertIn("Ihpg", lg.specific_fields("A00H"))
            self.assertEqual(lg.linked_abilities("w3t", "I00X"), ["A00X"])
            self.assertEqual(lg.script_refs("A00H")[0], 1)
            # sua: +10 -> +20 va hoi 500 -> 1000 (cap nhat so trong mo ta)
            ch, old, err = lg.commit("w3a", "A00X", "Iatt", "20", 1)
            self.assertTrue(ch and err is None and old == "10")
            ch, old, err = lg.commit("w3a", "A00H", "Ihpg", "1000", 1)
            self.assertTrue(ch)
            self.assertEqual(lg.replace_number("w3t", "I00H", "500", "1000"), 1)
            self.assertEqual(lg.replace_number("w3a", "A00H", "500", "1000"), 1)
            self.assertEqual(lg.replace_number("w3t", "I00X", "10", "20"), 0)   # "[+20]" khong phai "10"
            e.set("w3t", "I00X", "igol", 300)
            out = os.path.join(d, "o.w3x")
            rep = e.save(out)
            self.assertEqual(sorted(rep["replaced"]), ["Units\\AbilityData.slk", "Units\\CampaignAbilityStrings.txt",
                                                       "Units\\ItemData.slk", "Units\\ItemStrings.txt"])
            self.assertNotIn("war3map.w3a", rep["replaced"])
            e2 = wc3_edit.MapEditor(ex.analyze(out, save=False))
            self.assertEqual(e2.value("w3a", "A00X", "Iatt", 1), "20")
            self.assertEqual(e2.value("w3a", "A00H", "Ihpg", 1), "1000")
            self.assertEqual(e2.value("w3a", "A00H", "anam"), "Potion 1000")
            self.assertEqual(e2.value("w3t", "I00H", "utub"), "Heals 1000, instantly")
            self.assertEqual(e2.value("w3t", "I00X", "igol"), "300")
            a = mq.MPQArchive(out)
            self.assertEqual(a.read_file("war3map.j"), JASS)


class TestQtRealtime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            import wc3_qt_gui  # noqa: F401
        except Exception as e:
            raise unittest.SkipTest("khong co PySide6: %s" % e)

    def test_list_and_script_search_while_typing(self):
        import time
        import wc3_qt_gui as q
        app = q.make_app()
        win = q.MainWindow()
        recs = [{"id": "I%03d" % i, "name": "Kiếm %d" % i, "description": ""} for i in range(50)]
        win.item_tab.set_data(recs, {})
        win.script_tab.set_script("war3map.j", "function a takes nothing returns nothing\nendfunction\n" * 50)

        def pump(ms=400):
            t = time.time()
            while time.time() - t < ms / 1000:
                app.processEvents()
                time.sleep(0.01)
        win.item_tab.search.setText("Kiếm 4")
        pump()
        self.assertEqual(win.item_tab.model.rowCount(), 11)     # 4, 40..49 - khong can Enter
        win.script_tab.q.setText("endfunction")
        pump()
        self.assertEqual(len(win.script_tab.view.matches), 50)
        win.script_tab.q.setText("")
        pump()
        self.assertEqual(win.script_tab.view.matches, [])
        win.unsaved = False
        win.close()


if __name__ == "__main__":
    unittest.main()
