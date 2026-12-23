# -*- coding: utf-8 -*-
"""Mod Menu Custom UI (Warcraft Classic RPG, WC3 1.31.1): texture TGA, FDF/TOC, chen blizzard.j + pjass."""
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUI = os.path.join(ROOT, "modmenu_custom_ui")
sys.path.insert(0, CUI)
sys.path.insert(0, ROOT)

import build_package as bp  # noqa: E402
import gen_textures as gt  # noqa: E402

DATA = os.path.join(ROOT, "wc3tr", "data")
PJASS = os.path.join(DATA, "pjass")
HAS_PJASS = os.path.isfile(PJASS) and os.access(PJASS, os.X_OK) and os.path.isfile(os.path.join(DATA, "common_1311.j"))


def rd(*p):
    with open(os.path.join(*p), "rb") as fh:
        return fh.read().decode("utf-8")


class TexturesTest(unittest.TestCase):
    def test_build_tga_uncompressed_pot(self):
        with tempfile.TemporaryDirectory() as d:
            info = gt.build(d)
            fdf = rd(CUI, "UI", "wc3mm.fdf")
            for name in re.findall(r"UI\\wc3mm\\(\w+)\.tga", fdf):
                self.assertIn(name, info, name)
            for name, (w, h) in info.items():
                with open(os.path.join(d, name + ".tga"), "rb") as fh:
                    hdr = fh.read(18)
                self.assertEqual(hdr[2], 2)  # truecolor, khong RLE
                self.assertEqual(hdr[16], 32)
                self.assertEqual(hdr[17] & 0x0F, 8)
                self.assertEqual(w & (w - 1), 0)
                self.assertEqual(h & (h - 1), 0)
                if name.endswith("_border"):
                    self.assertEqual(w, 8 * h, name)  # BackdropEdgeFile: 8 o N x N

    def test_committed_textures_match_fdf(self):
        fdf = rd(CUI, "UI", "wc3mm.fdf")
        for name in set(re.findall(r"UI\\wc3mm\\(\w+)\.tga", fdf)):
            self.assertTrue(os.path.isfile(os.path.join(CUI, "UI", "wc3mm", name + ".tga")), name)


class FdfTocTest(unittest.TestCase):
    def test_toc_trailing_empty_line(self):
        with open(os.path.join(CUI, "UI", "wc3mm.toc"), "rb") as fh:
            toc = fh.read()
        self.assertTrue(toc.endswith(b"\r\n\r\n") or toc.endswith(b"\n\n"))
        self.assertIn(b"UI\\wc3mm.fdf", toc)

    def test_fdf_templates(self):
        fdf = rd(CUI, "UI", "wc3mm.fdf")
        self.assertEqual(fdf.count("{"), fdf.count("}"))
        for t in ("WC3MM_Panel", "WC3MM_TooltipPanel", "WC3MM_TabButton", "WC3MM_TabButtonActive",
                  "WC3MM_ActionButton", "WC3MM_CloseButton", "WC3MM_IconSlot", "WC3MM_EditBox",
                  "WC3MM_Label", "WC3MM_TooltipTitle", "WC3MM_TooltipBody", "WC3MM_SlotBackdrop",
                  "WC3MM_Header", "WC3MM_IconSlotIcon"):
            self.assertRegex(fdf, r'Frame "\w+" "%s" \{' % t)
        self.assertNotIn("DecorateFileNames,", fdf.split("// =====", 2)[-1].replace("Khong dung DecorateFileNames", ""))
        # template trong JASS phai ton tai trong FDF
        j = rd(CUI, "jass", "wc3mm_custom_ui.j")
        for t in set(re.findall(r'"(WC3MM_\w+)"', j)):
            self.assertRegex(fdf, r'"%s"' % t)


class JassTest(unittest.TestCase):
    def setUp(self):
        self.g = rd(CUI, "jass", "wc3mm_globals.j")
        self.f = rd(CUI, "jass", "wc3mm_custom_ui.j")

    def test_no_setlevel_and_anchor_order(self):
        self.assertNotIn("call BlzFrameSetLevel", self.f)
        self.assertNotIn("BlzFrameSetAllPoints", self.f)
        b = re.search(r"^function wc3mm_BuildUI.*?^endfunction", self.f, re.S | re.M).group(0)
        self.assertLess(b.index("wc3mm_MkBox(\"wc3mmStatBox\")"), b.index("WC3MM_CloseButton"))
        self.assertLess(b.index("wc3mm_MkBox(\"wc3mmListBox\")"), b.index("WC3MM_TabButton"))
        self.assertLess(b.index("BlzLoadTOCFile"), b.index("BlzCreateFrame("))
        self.assertNotRegex(b, r"GetLocalPlayer\(\)[^\n]*\n[^\n]*BlzLoadTOCFile")

    def test_grid_tooltip_scanner(self):
        self.assertIn("exitwhen r >= 40", self.f)
        self.assertIn("FRAMEEVENT_MOUSE_ENTER", self.f)
        self.assertIn("FRAMEEVENT_MOUSE_LEAVE", self.f)
        self.assertIn("BlzGetAbilityExtendedTooltip", self.f)
        self.assertIn("Không có mô tả chi tiết", self.f)
        self.assertIn("BTNSelectHeroOn.blp", self.f)
        for pre in ("I0", "I1", "I2", "i0", "H0", "h0", "h1", "E0", "e0", "O0", "o0", "U0", "u0", "N0", "n0", "n1"):
            self.assertIn('"%s")' % pre, self.f)
        self.assertIn("call wc3mm_ScanRefresh()", self.f)

    @unittest.skipUnless(HAS_PJASS, "khong co pjass")
    def test_inject_into_stock_blizzard_pjass_and_idempotent(self):
        base = rd(DATA, "blizzard_1311.j")
        out = bp.inject(base, self.g, self.f)
        self.assertEqual(out.count('ExecuteFunc("wc3mm_Init")'), 1)
        bp.check_preserved(base, out)
        again = bp.inject(out, self.g, self.f)
        self.assertEqual(again, out)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "blizzard.j")
            with open(p, "wb") as fh:
                fh.write(out.encode("utf-8"))
            for flags, rc, txt in bp.pjass(p):
                bad = [l for l in txt.splitlines() if l.strip() and not l.startswith("Parse successful")]
                self.assertEqual((rc, bad), (0, []), txt)


if __name__ == "__main__":
    unittest.main()
