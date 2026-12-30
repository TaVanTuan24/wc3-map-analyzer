# -*- coding: utf-8 -*-
"""Mod Menu Custom UI (Warcraft Classic RPG, WC3 1.31.1): texture TGA, FDF/TOC, chen blizzard.j + pjass."""
import json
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
        # BlzFrameSetAllPoints duoc dung tu v5 (an toan tren 1.31.1); chi cam doi frame level.
        b = re.search(r"^function wc3mm_BuildUI.*?^endfunction", self.f, re.S | re.M).group(0)
        self.assertLess(b.index("wc3mm_MkBox(\"wc3mmStatBox\")"), b.index("WC3MM_CloseButton"))
        # nut tab (WC3MM_TabButton) tao o ham dung UI sau (v8.x), khung neo van tao truoc nut X
        self.assertLess(b.index("wc3mm_MkBox(\"wc3mmListBox\")"), b.index("WC3MM_CloseButton"))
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
            # Module goi udh_* / KEOQUAI_* chi co trong blizzard.j cua nguoi dung (khong co trong ban stock):
            # bo qua loi "Undefined function/variable" cua 2 tien to nay, moi loi khac van phai = 0.
            ext = re.compile(r"Und\w+ (?:function|variable) (?:udh_|KEOQUAI_)"
                             r"|failed with \d+ errors|Parse failed: \d+ errors")
            for flags, rc, txt in bp.pjass(p):
                bad = [l for l in txt.splitlines() if l.strip() and not l.startswith("Parse successful")
                       and not ext.search(l)]
                self.assertEqual(bad, [], txt)


class ScannerTest(unittest.TestCase):
    """Bo quet day du: builtin WC3 + tien to quet tron 1296 ma, khong dung som, cap mang an toan."""

    def setUp(self):
        self.f = rd(CUI, "jass", "wc3mm_custom_ui.j")
        self.g = rd(CUI, "jass", "wc3mm_globals.j")

    def fn(self, name):
        return re.search(r"^function %s takes.*?^endfunction" % name, self.f, re.S | re.M).group(0)

    def coverage(self):
        """Khong gian co the tim thay: builtin + moi ma cua moi tien to job (chu hoa & ky tu 4 chu thuong)."""
        items, units = gj.load_builtin()
        cov = set(items) | set(units)
        low = "abcdefghijklmnopqrstuvwxyz"
        for _, p, _full in gj.jobs():
            for a in gj.B36:
                for b in gj.B36 + low:
                    cov.add(p + a + b)
        return cov

    def test_generated_block_up_to_date(self):
        block, n, jobs = gj.generate()
        self.assertIn(block, self.f)
        self.assertGreaterEqual(n, 900)
        self.assertEqual(self.f.count("call wc3mm_AddJob("), len(jobs))

    def test_no_early_stop(self):
        for bad in ("scMiss", "wc3mm_AddScanPrefix", "exitwhen d3 >= 36"):
            self.assertNotIn(bad, self.f)
        s = self.fn("wc3mm_ScanStep")
        self.assertIn("pos >= 1296", s)
        self.assertIn("pos >= 936", s)
        self.assertIn("pos >= 260", s)

    def test_coverage_real_world_patterns(self):
        cov = self.coverage()
        for code in ("I000", "I0ZZ", "I0A0", "I100", "I300", "I900", "IX0A", "IE03", "IQ00", "IXXX", "GW0L",
                     "GE0G", "i0Z1", "i9AA", "H000", "h1ZZ", "n03d", "e0A1", "N9ZZ", "u5K2",
                     "rat6", "ckng", "rde1", "hfoo", "Hamg", "Obla", "shdt", "tbak", "TWN1", "Uclc", "nsel"):
            self.assertIn(code, cov, code)

    def test_caps_fit_jass_arrays(self):
        m = {k: int(v) for k, v in re.findall(r"constant integer wc3mm_(\w+) = (\d+)", self.g)}
        self.assertGreaterEqual(m["MAX_CUSTOM"], 8000)
        self.assertLessEqual(m["BI_BASE"] + m["MAX_BUILTIN"], 32768)
        self.assertGreaterEqual(m["BI_BASE"], m["MAX_CUSTOM"])
        items, units = gj.load_builtin()
        self.assertLess(max(len(items) + len(units), 1), m["MAX_BUILTIN"])
        self.assertNotIn("30000", self.f)


class StructureAndPacingTest(unittest.TestCase):
    """Loai building khoi tab Unit + quet tre/nhip deu (het giat khi vao map) + tham do thich ung."""

    def setUp(self):
        self.f = rd(CUI, "jass", "wc3mm_custom_ui.j")
        self.g = rd(CUI, "jass", "wc3mm_globals.j")

    def fn(self, name):
        return re.search(r"^function %s takes.*?^endfunction" % name, self.f, re.S | re.M).group(0)

    def test_runtime_structure_skip(self):
        t = self.fn("wc3mm_TryObj")
        self.assertIn("IsUnitIdType(raw, UNIT_TYPE_STRUCTURE)", t)
        # building bi bo qua TRUOC khi them vao danh sach unit, nhung van tinh la "ton tai" (return 2)
        self.assertLess(t.index("UNIT_TYPE_STRUCTURE"), t.index("call wc3mm_AddU("))
        self.assertRegex(t, r"UNIT_TYPE_STRUCTURE\) then\s+return 2")
        # G*: CreateItem chi sau khi GetObjectName tra ve ten hop le
        self.assertLess(t.index('"Default string"'), t.index("CreateItem("))

    def test_stock_buildings_filtered(self):
        with open(os.path.join(CUI, "builtin_ids.json"), encoding="utf-8") as fh:
            d = json.load(fh)
        bl = set(d["stock_buildings_excluded"])
        self.assertGreaterEqual(len(bl), 140)
        for b in ("htow", "hbar", "ogre", "ngol", "etol", "unpl"):
            self.assertIn(b, bl)
        self.assertFalse(bl & set(d["units"]))
        self.assertFalse(bl & set(d["items"]))
        block = gj.generate()[0]
        for b in ("htow", "hbar", "ogre", "ngol"):
            self.assertNotIn("'%s'" % b, block)

    @unittest.skipUnless(os.path.isfile(os.path.join(ROOT, "assets", "wc3_builtin.zip")), "khong co wc3_builtin.zip")
    def test_refresh_builtin_reproducible(self):
        with open(os.path.join(CUI, "builtin_ids.json"), encoding="utf-8") as fh:
            before = fh.read()
        try:
            items, units, bl = gj.refresh_builtin()
            self.assertFalse(set(units) & set(bl))
            with open(os.path.join(CUI, "builtin_ids.json"), encoding="utf-8") as fh:
                self.assertEqual(json.loads(fh.read()), json.loads(before))
        finally:
            with open(os.path.join(CUI, "builtin_ids.json"), "w", encoding="utf-8") as fh:
                fh.write(before)

    def test_delayed_and_paced(self):
        m = dict(re.findall(r"constant (?:integer|real) wc3mm_(SCAN_\w+) = ([\d.]+)", self.g))
        self.assertGreaterEqual(float(m["SCAN_DELAY"]), 2.0)
        self.assertGreaterEqual(float(m["SCAN_PERIOD"]), 0.02)
        self.assertLessEqual(int(m["SCAN_BUDGET"]), 100)
        self.assertLessEqual(int(m["SCAN_BUDGET"]) / float(m["SCAN_PERIOD"]), 4000)   # <= 4000 ma/giay
        init = self.fn("wc3mm_InitCatalog")
        # v7.2: khong tu quet khi vao map nua (chi quet khi mo F7) -> InitCatalog khong hen gio quet nao
        self.assertNotIn("function wc3mm_ScanDelayed", init)
        self.assertNotIn("function wc3mm_ScanStep", init)
        self.assertIn("wc3mm_SCAN_PERIOD, true, function wc3mm_ScanStep", self.fn("wc3mm_StartScan"))
        self.assertNotIn("call wc3mm_StartScan()", self.fn("wc3mm_Open"))   # v7.2: mo F7 khong tu quet (chi nut Quet)

    def test_hot_loop_no_strings(self):
        s = self.fn("wc3mm_ScanStep")
        self.assertEqual(set(re.findall(r'"[^"]*"', s)), {'"#"'})   # chi co co danh dau loc lai
        for bad in ("SubString", "B36Char", "B36Byte", "S2I", "I2S", "StringHash"):
            self.assertNotIn(bad, s)
        self.assertIn("wc3mm_b36[", s)
        self.assertIn("set wc3mm_b36[i] = 48 + i", self.f)
        self.assertIn("set wc3mm_b36[i] = 55 + i", self.f)
        for pos in gj.probe_positions():
            self.assertIn("set wc3mm_prb", self.f)
            self.assertIn("set wc3mm_isPrb[%d] = true" % pos, self.f)

    def test_adaptive_jobs(self):
        J = gj.jobs()
        full = {p for _, p, f in J if f}
        self.assertEqual(full, set(gj.HOT_ITEMS) | set(gj.HOT_UNITS) | set(gj.G_ITEMS))
        self.assertEqual(len({p for _, p, _ in J}), len(J))
        self.assertEqual(len(gj.PROBE), 39)
        # ma thuoc tien to hiem: tham do 39 ma thay vi 1296
        codes, found = gj.simulate(set())
        self.assertLess(codes, 40000)

    def test_adaptive_recall_real_maps(self):
        p = os.path.join(ROOT, "tests", "data", "wc3mm_map_ids.json")
        if not os.path.isfile(p):
            self.skipTest("khong co du lieu map")
        with open(p, encoding="utf-8") as fh:
            maps = json.load(fh)
        self.assertGreaterEqual(len(maps), 7)
        for name, ids in maps.items():
            ids = set(ids)
            target = {i for i in ids if gj.scan_space(i)}
            codes, found = gj.simulate(ids)
            self.assertEqual(target - found, set(), name)
            self.assertLess(codes, 60000, name)     # truoc: 212.732 ma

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


class SaveSafeStrings(unittest.TestCase):
    """v8.32: JASS string >= 1024 byte -> F10 save khong load duoc ("unavailable or corrupted") + crash 0x00F31D82.
    Moi cho ghep tooltip / ten item cua map phai cat qua wc3mm_Fit / wc3mm_Clip truoc."""

    J = os.path.join(CUI, "jass")

    def test_clip_helper_and_sites(self):
        g = rd(self.J, "wc3mm_globals.j")
        self.assertIn("constant integer wc3mm_STR_SAFE = 1000", g)
        mm = rd(self.J, "wc3mm_custom_ui.j")
        self.assertLess(mm.index("function wc3mm_Clip takes string s, integer n returns string"), mm.index("function wc3mm_Fit takes"))
        self.assertLess(mm.index("function wc3mm_Fit takes"), mm.index("function wc3mm_ShowTip"))
        self.assertIn("set body = wc3mm_Fit(body, 340)", mm)
        self.assertIn("set body = wc3mm_Fit(body, StringLength(st) + 4 + 120", mm)
        self.assertIn("set body = wc3mm_Fit(body, 60)", rd(self.J, "wc3bp_backpack_ui.j"))
        uv = rd(self.J, "wc3uv_unit_vault.j")
        self.assertIn("StringLength(items) + StringLength(GetItemName(it)) < 600", uv)
        self.assertIn("set items = wc3mm_Fit(items, StringLength(s) + 40)", uv)



class NoUpkeep(unittest.TestCase):
    """v8.33: Khong giam vang - game tinh lai PLAYER_STATE_GOLD_UPKEEP_RATE moi khi food used doi;
    su kien player state (ti le > 0) dat lai 0 cho nguoi choi that; HUD "No Upkeep" chi trong khoi GetLocalPlayer."""

    J = os.path.join(CUI, "jass")

    def fn(self, src, name):
        return re.search(r"^function %s takes.*?^endfunction" % name, src, re.S | re.M).group(0)

    def test_no_upkeep(self):
        mm = rd(self.J, "wc3mm_custom_ui.j")
        g = rd(self.J, "wc3mm_globals.j")
        self.assertIn("boolean array wc3mm_upkOff", g)
        self.assertIn("framehandle wc3mm_utilUpkBtn = null", g)
        init = self.fn(mm, "wc3mm_UpkInit")
        self.assertIn("if wc3mm_UpkHuman(i) then", init)
        for st in ("PLAYER_STATE_GOLD_UPKEEP_RATE", "PLAYER_STATE_LUMBER_UPKEEP_RATE"):
            self.assertIn("TriggerRegisterPlayerStateEvent(t, Player(i), %s, GREATER_THAN, 0.)" % st, init)
        self.assertIn('TriggerRegisterPlayerChatEvent(c, Player(i), "-noupkeep", false)', init)
        self.assertIn("MAP_CONTROL_USER", self.fn(mm, "wc3mm_UpkHuman"))
        hud = self.fn(mm, "wc3mm_UpkHud")
        self.assertLess(hud.index('BlzGetFrameByName("ResourceBarUpkeepText", 0)'), hud.index("GetLocalPlayer()"))
        self.assertLess(hud.index("GetLocalPlayer()"), hud.index('GetLocalizedString("UPKEEP_NONE")'))
        self.assertIn("PLAYER_STATE_RESOURCE_FOOD_USED, fu + 1", self.fn(mm, "wc3mm_UpkRecalc"))
        self.assertIn("call wc3mm_UpkInit()", self.fn(mm, "wc3mm_Init"))
        self.assertIn("call wc3mm_UpkSet(pid, wc3mm_upkOff[pid])", self.fn(mm, "wc3mm_UtilClick"))
        self.assertIn("set wc3mm_utilUpkBtn = null", self.fn(mm, "wc3sl_ResetMM"))
        self.assertIn('"Không giảm vàng: BẬT", 0.026, -0.417, 0.220, 0.026, 675)', self.fn(mm, "wc3mm_UtilBuildUI"))
        self.assertIn('call ExecuteFunc("wc3mm_UpkReload")', rd(self.J, "wc3sl_saveload.j"))
        # dinh nghia truoc khi dung
        self.assertLess(mm.index("function wc3mm_UpkSet takes"), mm.index("function wc3mm_UtilClick takes"))
        self.assertLess(mm.index("function wc3mm_UpkInit takes"), mm.index("function wc3mm_Init takes"))



class HarvestAndF5(unittest.TestCase):
    """v8.34: Thu hoach 100 / luot (cong bu qua GOLD_GATHERED / LUMBER_GATHERED, chi nguoi choi that) +
    nhom Chien dau & phim tat (667..671) chuyen tu F7 Tien ich sang trang F5."""

    J = os.path.join(CUI, "jass")

    def fn(self, src, name):
        return re.search(r"^function %s takes.*?^endfunction" % name, src, re.S | re.M).group(0)

    def test_harvest(self):
        # v8.35: patch that suc chua tung tho qua wc3_inv18.dll (khong con cong bu GOLD_GATHERED)
        mm = rd(self.J, "wc3mm_custom_ui.j")
        g = rd(self.J, "wc3mm_globals.j")
        self.assertNotIn("wc3mm_HV_BASE", g + mm)
        self.assertNotIn("function wc3mm_HvTick", mm)
        self.assertIn("group wc3mm_hvGrp = CreateGroup()", g)
        ap = self.fn(mm, "wc3mm_HvApply")
        self.assertIn("UnitDropItemSlot(u, null, 7820000 + n)", ap)
        self.assertIn("call GroupEnumUnitsOfPlayer(wc3mm_hvGrp, Player(pid), null)", ap)
        wk = self.fn(mm, "wc3mm_HvWorker")
        for ab in ("'Ahar'", "'Ahrl'", "'Awha'", "'Aegm'", "'Abgm'"):
            self.assertIn(ab, wk)
        sw = self.fn(mm, "wc3mm_HvSweep")
        self.assertIn("if wc3mm_hvOn[pid] and (wc3mm_hvAmt[pid] > 0 or wc3mm_hvSent[pid] > 0) then", sw)
        self.assertLess(mm.index("function wc3mm_UtilRender takes"), mm.index("function wc3mm_HvSweep takes"))
        init = self.fn(mm, "wc3mm_HvInit")
        self.assertIn("set wc3mm_hvOn[i] = wc3mm_UpkHuman(i)", init)
        self.assertIn("set wc3mm_hvAmt[i] = 10", init)
        self.assertIn("set wc3mm_fastOn[i] = false", init)
        self.assertIn('TriggerRegisterPlayerChatEvent(f, Player(i), "-fast", false)', init)
        self.assertIn('TriggerRegisterPlayerChatEvent(c, Player(i), "-harvest", false)', init)
        self.assertIn("call TimerStart(wc3mm_hvTimer, 1.00, true, function wc3mm_HvSweep)", init)
        self.assertIn("call TriggerRegisterEnterRectSimple(e, bj_mapInitialPlayableArea)", init)
        hs = self.fn(mm, "wc3mm_HvSet")
        for st in ("PLAYER_STATE_GOLD_GATHERED", "SetPlayerState", "BlzSetAbilityIntegerLevelField"):
            self.assertNotIn(st, hs + sw + ap + init)
        self.assertIn("call wc3mm_HvInit()", self.fn(mm, "wc3mm_Init"))
        click = self.fn(mm, "wc3mm_UtilClick")
        self.assertIn("call wc3mm_HvToggle(pid)", click)
        self.assertIn("call wc3mm_HvStep(pid, act == 678)", click)
        ext = rd(ROOT, "wc3_inv_dll", "src", "wc3_inv18_extra.h")
        for need in ("#define HV_CODE 7820000u", "{ 0x198, 0x19C, 0x1DC }", "{ 0x1A8, 0, 0 }", "{ 0x94, 0, 0 }", '".?AVCAbilityHarvest@@"',
                     '".?AVCAbilityWispHarvest@@"', '".?AVCAbilityBlightedGoldMine@@"', "#define FB_FN 0xFD94C0u", "#define FB_ADD 7822000u", "#define FB_VA(a) ((uintptr_t)(a) - FB_IMAGE_BASE + g_base)", "uintptr_t fn = FB_VA(FB_FN);", "((own_fn)FB_VA(FB_OWNER_FN))(", "FB_VA(FB_REFRESH_FN)", "*(volatile float *)FB_VA(FB_ONE)", "[fast] hooked (hwbp)", "[fast] hooked (patch)", "AddVectoredExceptionHandler(1, fb_veh_fn)", "c->Esp += 8;", "WC3INV18_FB_HWBP", "GetProcessMitigationPolicy", "static void fb_unhook(void)"):
            self.assertIn(need, ext)
        c = rd(ROOT, "wc3_inv_dll", "src", "wc3_inv18_standalone.c")
        self.assertIn("if (u && !it && s >= HV_CODE && s <= HV_CODE + HV_MAX) return hv_apply(u, s - HV_CODE);", c)
        self.assertIn("return fb_cmd(u, s);", c)
        fs = self.fn(mm, "wc3mm_FastSet")
        self.assertIn("call UnitDropItemSlot(null, null, 7822002)", fs)
        self.assertIn("UnitDropItemSlot(u, null, 7822010 + pid)", self.fn(mm, "wc3mm_FastApply"))
        self.assertIn("call wc3mm_FastSet(pid, not wc3mm_fastOn[pid])", click)
        self.assertIn("call wc3mm_FastApply(pid)", sw)
        hst = self.fn(mm, "wc3mm_HvStep")
        self.assertIn("set n = 100", hst)
        self.assertNotIn("set n = 1000", hst + hs)
        self.assertNotIn("HV_PROBE", c)

    def test_combat_moved_to_f5(self):
        mm = rd(self.J, "wc3mm_custom_ui.j")
        q = rd(self.J, "wc3qol_qol.j")
        ub = self.fn(mm, "wc3mm_UtilBuildUI")
        for act in ("667", "668", "669", "670", "671"):
            self.assertNotIn(", %s)" % act, ub)
        hb = self.fn(q, "wc3qol_HkBuildUI")
        for v in ("utilCdBtn", "utilHpBtn", "utilHkBtn", "utilQcBtn", "utilHkTxt"):
            self.assertIn("set wc3mm_%s = wc3qol_HkMk" % v, hb)
        self.assertNotIn("wc3mm_utilCdBtn", self.fn(mm, "wc3mm_UtilRender"))
        self.assertIn("call wc3mm_CombatRender(pid)", self.fn(q, "wc3qol_HkRender"))
        oc = self.fn(q, "wc3qol_HkOnClick")
        # dong bo: truoc khoi chi-may-nguoi-bam
        self.assertLess(oc.index('call ExecuteFunc("wc3qol_UtilReq")'), oc.index("if GetLocalPlayer() != Player(pid) then"))
        self.assertLess(mm.index("function wc3mm_CombatRender takes"), q.index("function wc3qol_HkRender") + len(mm))


if __name__ == "__main__":
    unittest.main()
