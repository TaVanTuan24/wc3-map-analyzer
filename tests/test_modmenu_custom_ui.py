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
import gen_jass_tables as gj  # noqa: E402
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
        self.assertIn("call wc3mm_ScanRefresh()", self.f)
        self.assertIn("call wc3mm_ScanDoneMsg()", self.f)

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


class ScannerTest(unittest.TestCase):
    """Bo quet day du: builtin WC3 + tien to quet tron 1296 ma, khong dung som, cap mang an toan."""

    def setUp(self):
        self.f = rd(CUI, "jass", "wc3mm_custom_ui.j")
        self.g = rd(CUI, "jass", "wc3mm_globals.j")

    def coverage(self):
        items, units = gj.load_builtin()
        cov = set(items) | set(units)
        low = "abcdefghijklmnopqrstuvwxyz"
        for _, p, m in gj.jobs():
            for a in gj.B36:
                for b in (gj.B36 if m == 0 else low):
                    cov.add(p + a + b)
        return cov

    def test_generated_block_up_to_date(self):
        block, n, jobs = gj.generate()
        self.assertIn(block, self.f)
        self.assertGreaterEqual(n, 1100)
        self.assertEqual(self.f.count("call wc3mm_AddJob("), len(jobs))

    def test_no_early_stop(self):
        for bad in ("scMiss", "wc3mm_AddScanPrefix", "exitwhen d3 >= 36"):
            self.assertNotIn(bad, self.f)
        self.assertIn("set n = 1296", self.f)
        self.assertIn("set n = 936", self.f)

    def test_coverage_real_world_patterns(self):
        cov = self.coverage()
        # khoang trong lon (I000, I0A0, I100, I300, I900), tien to chu (IX/IE/GW), ky tu 4 chu thuong,
        # item/unit goc WC3 bi map sua (rat6, ckng, hfoo, Hamg, Obla, ngol) va item campaign (shdt, tbak)
        for code in ("I000", "I0ZZ", "I0A0", "I100", "I300", "I900", "IX0A", "IE03", "IQ00", "IXXX", "GW0L",
                     "GE0G", "i0Z1", "i9AA", "H000", "h1ZZ", "n03d", "e0A1", "N9ZZ", "u5K2",
                     "rat6", "ckng", "rde1", "hfoo", "Hamg", "Obla", "ngol", "shdt", "tbak", "TWN1", "Uclc", "nsel"):
            self.assertIn(code, cov, code)

    def test_caps_fit_jass_arrays(self):
        m = {k: int(v) for k, v in re.findall(r"constant integer wc3mm_(\w+) = (\d+)", self.g)}
        self.assertGreaterEqual(m["MAX_CUSTOM"], 8000)
        self.assertLessEqual(m["BI_BASE"] + m["MAX_BUILTIN"], 32768)
        self.assertGreaterEqual(m["BI_BASE"], m["MAX_CUSTOM"])
        items, units = gj.load_builtin()
        self.assertLess(max(len(items) + len(units), 1), m["MAX_BUILTIN"])
        self.assertGreaterEqual(m["SCAN_BUDGET"], 120)
        self.assertNotIn("30000", self.f)

    def test_string_literals_short(self):
        for s in re.findall(r'"((?:[^"\\]|\\.)*)"', self.f):
            self.assertLess(len(s.encode("utf-8")), 1024)


class HeroAndStatsTest(unittest.TestCase):
    def setUp(self):
        self.f = rd(CUI, "jass", "wc3mm_custom_ui.j")

    def fn(self, name):
        return re.search(r"^function %s takes.*?^endfunction" % name, self.f, re.S | re.M).group(0)

    def test_hero_flag_and_type_filter(self):
        self.assertIn("IsHeroUnitId(id)", self.fn("wc3mm_AddU"))
        click = self.fn("wc3mm_OnClick")
        self.assertIn("act == 304", click)
        ui = self.fn("wc3mm_BuildUI")
        self.assertIn('"Loại: Tất cả"', ui)
        self.assertIn("wc3mm_typeBtn", self.fn("wc3mm_RenderList"))
        self.assertIn("slot_bg_hero.tga", self.fn("wc3mm_RenderList"))
        self.assertTrue(os.path.isfile(os.path.join(CUI, "UI", "wc3mm", "slot_bg_hero.tga")))
        tip = self.fn("wc3mm_ShowTip")
        self.assertIn("[HERO]", tip)
        self.assertIn("[UNIT]", tip)

    def test_toolbar_no_overlap(self):
        ui = self.fn("wc3mm_BuildUI")
        boxes = []
        for pat in (r"wc3mm_MkEdit\(wc3mm_listBox, ([\d.]+), [-\d.]+, ([\d.]+)",
                    r'"Loại: Tất cả", ([\d.]+), [-\d.]+, ([\d.]+)',
                    r'"Chủ", ([\d.]+), [-\d.]+, ([\d.]+)'):
            x, w = map(float, re.search(pat, ui).groups())
            boxes.append((x, x + w))
        boxes.sort()
        for a, b in zip(boxes, boxes[1:]):
            self.assertLessEqual(a[1], b[0])
        self.assertLessEqual(boxes[-1][1], 0.48)

    def test_unit_stats_probe_cached_and_synced(self):
        st = self.fn("wc3mm_UnitStats")
        for need in ("HaveSavedString(wc3mm_ht, id, 7)", "SaveStr(wc3mm_ht, id, 7, s)", "CreateUnit(Player(PLAYER_NEUTRAL_PASSIVE)",
                     "wc3mm_probeX", "RemoveUnit(u)", "BlzGetUnitMaxHP", "BlzGetUnitMaxMana", "BlzGetUnitDiceNumber",
                     "BlzGetUnitDiceSides", "BlzGetUnitAttackCooldown", "BlzGetUnitArmor", "GetUnitDefaultMoveSpeed",
                     "GetHeroStr", "GetHeroAgi", "GetHeroInt"):
            self.assertIn(need, st)
        self.assertNotIn("GetLocalPlayer", st)
        tip = self.fn("wc3mm_ShowTip")
        self.assertLess(tip.index("wc3mm_UnitStats(id)"), tip.index("GetLocalPlayer()"))
        init = self.fn("wc3mm_Init")
        self.assertIn("call RemoveRect(wb)", init)
        self.assertEqual(self.f.count("GetWorldBounds()"), 1)


if __name__ == "__main__":
    unittest.main()
