# -*- coding: utf-8 -*-
"""v4.25: Mod Menu trong game (wc3_modmenu): danh muc item/unit, sinh JASS 1.31.1 (Frame UI) & 1.27 (Dialog),
chen vao war3map.j, pjass, xuat map (map goc khong doi), chia chunk khi danh muc lon, loi map Lua/khong script,
CLI va smoke test giao dien Qt (offscreen)."""
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import wc3_builtin as wb          # noqa: E402
import wc3_extract as ex          # noqa: E402
import wc3_modmenu as mm          # noqa: E402
import wc3_mpq as mq              # noqa: E402
from mpq_builder import F, build_mpq, wrap_hm3w   # noqa: E402
from test_all import mkobj        # noqa: E402

wb.disable()

SAMPLE_JASS = r'''//===========================================================================
//
// Mod Menu Test Map
//
//===========================================================================
globals
    // Generated
    trigger gg_trg_Init = null
    unit gg_unit_Hpal_0001 = null
endglobals

function InitGlobals takes nothing returns nothing
endfunction

function CreateUnitsForPlayer0 takes nothing returns nothing
    local player p = Player(0)
    set gg_unit_Hpal_0001 = CreateUnit(p, 'Hpal', 0.0, 0.0, 270.0)
endfunction

function Trig_Init_Actions takes nothing returns nothing
    call DisplayTextToForce(GetPlayersAll(), "hello \"world\"")
endfunction

function InitTrig_Init takes nothing returns nothing
    set gg_trg_Init = CreateTrigger()
    call TriggerAddAction(gg_trg_Init, function Trig_Init_Actions)
endfunction

function InitCustomTriggers takes nothing returns nothing
    call InitTrig_Init()
endfunction

function RunInitializationTriggers takes nothing returns nothing
    call ConditionalTriggerExecute(gg_trg_Init)
endfunction

function main takes nothing returns nothing
    call SetCameraBounds(-3328.0, -3584.0, 3328.0, 3072.0, -3328.0, 3072.0, 3328.0, -3584.0)
    call NewSoundEnvironment("Default")
    call CreateUnitsForPlayer0()
    call InitBlizzard()
    call InitGlobals()
    call InitCustomTriggers()
    call RunInitializationTriggers()
endfunction

function config takes nothing returns nothing
    call SetMapName("Test")
    call SetPlayers(1)
    call SetTeams(1)
    call SetGamePlacement(MAP_PLACEMENT_USE_MAP_SETTINGS)
    call DefineStartLocation(0, 0.0, 0.0)
    call SetPlayerStartLocation(Player(0), 0)
endfunction
'''
SAMPLE_CRLF = SAMPLE_JASS.replace("\n", "\r\n").encode("utf-8")

W3T = mkobj(2, "w3t", [("custom", b"ratc", b"I000", [(b"unam", 3, '|cffff0000Kiếm "Rồng"|r\\Lửa|nCấp 2', 0, 0)]),
                       ("custom", b"ratf", b"I001", [(b"unam", 3, "Giáp Thần", 0, 0)]),
                       ("original", b"ckng", None, [(b"unam", 3, "Crown X", 0, 0)])])
W3U = mkobj(2, "w3u", [("custom", b"Hpal", b"H000", [(b"unam", 3, "Thánh Kỵ Sĩ", 0, 0)]),
                       ("custom", b"hfoo", b"h001", [(b"unam", 3, "Lính Gác", 0, 0)])])
W3I = struct.pack("<III", 25, 1, 1) + b"Map\0A\0B\0C\0" + bytes(50)


def big_objs(n, base, prefix, name):
    return [("custom", base, ("%s%03d" % (prefix, i)).encode(), [(b"unam", 3, "%s %d" % (name, i), 0, 0)])
            for i in range(n)]


def make_map(d, name="m.w3x", script=SAMPLE_CRLF, w3t=W3T, w3u=W3U, extra=(), script_name="war3map.j",
             in_hash=True):
    files = []
    if script is not None:
        files.append(F(script_name, script, "zlib", encrypt=True, fix_key=True, in_hash=in_hash))
    files += [F("war3map.w3u", w3u, "zlib"), F("war3map.w3t", w3t, "zlib", single=True), F("war3map.w3i", W3I, "pk")]
    files += list(extra)
    p = os.path.join(d, name)
    with open(p, "wb") as fh:
        fh.write(wrap_hm3w(build_mpq(files, sector_shift=1, hash_size=64, listfile=in_hash)))
    return p


def sha1(p):
    with open(p, "rb") as fh:
        return hashlib.sha1(fh.read()).hexdigest()


def analyze(p, root):
    return ex.analyze(p, root, log=None, save=False)


def code_only(text):
    """Bo chuoi va chu thich (de kiem tra native/ky hieu thuc su dung)."""
    text = re.sub(r'"(?:\\.|[^"\\])*"', '""', text)
    return "\n".join(ln.split("//", 1)[0] for ln in text.splitlines())


HAS_PJASS = mm.find_pjass() is not None and mm.pjass_headers("1311") and mm.pjass_headers("127")


class TestSanitize(unittest.TestCase):
    def test_clean_name(self):
        self.assertEqual(mm.clean_name('|cffff0000Kiếm|r |nRồng\r\nx\ty'), "Kiếm Rồng x y")
        self.assertEqual(mm.clean_name("a|b"), "a/b")
        self.assertEqual(len(mm.clean_name("x" * 200)), mm.NAME_MAX)
        self.assertEqual(mm.clean_name(None), "")

    def test_jass_str(self):
        self.assertEqual(mm.jass_str('a"b\\c'), 'a\\"b\\\\c')
        self.assertEqual(mm.jass_str("a\nb\x01"), "a b ")

    def test_rawcode(self):
        self.assertEqual(mm.rawcode_int("I000"), 0x49303030)
        self.assertEqual(mm.rawcode_int("hfoo"), int.from_bytes(b"hfoo", "big"))
        for bad in ("I00", "I0000", "I\x0100", "Ĩ000", None):
            self.assertIsNone(mm.rawcode_int(bad))

    def test_versions_hotkeys(self):
        self.assertEqual(mm.normalize_version("1.31.1"), "1311")
        self.assertEqual(mm.normalize_version("1.27"), "127")
        self.assertEqual(mm.normalize_version("1.27 DZ"), "127")
        self.assertEqual(mm.normalize_hotkey("f7"), "F7")
        self.assertEqual(mm.normalize_hotkey("OSKEY_INSERT"), "INSERT")
        with self.assertRaises(mm.ModMenuError):
            mm.normalize_version("1.20")
        with self.assertRaises(mm.ModMenuError):
            mm.normalize_hotkey("Q")

    def test_hotkeys_exist_in_common_1311(self):
        with open(os.path.join(mm.data_dir(), "common_1311.j"), encoding="utf-8", errors="replace") as fh:
            common = fh.read()
        for k, const in mm.HOTKEYS.items():
            self.assertRegex(common, r"constant\s+oskeytype\s+%s\b" % const, k)

    def test_strip_diacritics(self):
        self.assertEqual(mm.strip_diacritics("Đặt Tốc độ chạy"), "Dat Toc do chay")


class TestCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.res = analyze(make_map(cls.tmp), cls.tmp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_items_units_custom_first_and_clean(self):
        cat = mm.build_catalog(self.res)
        items = dict(cat["item"])
        self.assertEqual(items["I000"], 'Kiếm "Rồng"\\Lửa Cấp 2')
        self.assertEqual(items["I001"], "Giáp Thần")
        self.assertIn("ckng", items)                     # object goc da sua trong map
        self.assertEqual([c for c, _ in cat["item"]][:2], ["I000", "I001"])   # custom truoc
        units = dict(cat["unit"])
        self.assertEqual(units["H000"], "Thánh Kỵ Sĩ")
        self.assertEqual(units["h001"], "Lính Gác")
        self.assertFalse(cat["builtin_used"])

    def test_builtin_missing_is_graceful(self):
        cat = mm.build_catalog(self.res, include_builtin=True)
        self.assertFalse(cat["builtin_used"])
        self.assertTrue(any("wc3_builtin" in w for w in cat["warnings"]))
        self.assertEqual(len(cat["item"]), 3)

    @unittest.skipUnless(wb.pack_path(), "khong co assets/wc3_builtin.zip")
    def test_builtin_included(self):
        wb.reset(wb.pack_path())
        try:
            res = analyze(make_map(self.tmp, "b.w3x"), self.tmp)
            cat = mm.build_catalog(res, include_builtin=True)
            self.assertTrue(cat["builtin_used"])
            codes = [c for c, _ in cat["item"]]
            self.assertEqual(codes[:2], ["I000", "I001"])
            self.assertIn("ratc", codes)
            self.assertIn("hfoo", [c for c, _ in cat["unit"]])
            self.assertGreater(cat["counts"]["unit"]["builtin"], 100)
            self.assertEqual(len(codes), len(set(codes)))
        finally:
            wb.disable()

    def test_limit_127(self):
        class R:
            objects = {}
            lists = {"item": [{"id": "I%03d" % (i % 1000) if i < 1000 else "J%03d" % (i % 1000), "name": "x"}
                              for i in range(2000)], "unit": []}
        old = mm.VERSIONS["127"]["max_entries"]
        mm.VERSIONS["127"]["max_entries"] = 1500
        try:
            cat = mm.build_catalog(R(), version="127")
        finally:
            mm.VERSIONS["127"]["max_entries"] = old
        self.assertEqual(len(cat["item"]), 1500)
        self.assertTrue(any("giới hạn" in w for w in cat["warnings"]))


BIG = {"item": [("I%03d" % i, 'Vật phẩm "%d" \\ |cff00ff00xanh|r' % i) for i in range(450)],
       "unit": [("u%03d" % i, "Quái %d" % i) for i in range(451)]}


class TestGenerate(unittest.TestCase):
    def test_1311_frame_ui(self):
        code = mm.generate(BIG, "1311", "F7")
        src = code_only(code.functions_text)
        for need in ("BlzTriggerRegisterPlayerKeyEvent(t, Player(i), OSKEY_F7, 0, true)", "BlzCreateFrameByType",
                     "BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)", "EVENT_PLAYER_UNIT_SELECTED",
                     "GroupEnumUnitsSelected", "FRAMEEVENT_CONTROL_CLICK", "FRAMEEVENT_EDITBOX_TEXT_CHANGED",
                     "BlzSetUnitMaxHP(u, R2I(v))", "BlzSetUnitMaxMana(u, R2I(v))", "BlzSetUnitBaseDamage(u, R2I(v), 0)",
                     "BlzSetUnitAttackCooldown(u, v, 0)", "BlzSetUnitArmor(u, v)", "SetUnitMoveSpeed(u, v)",
                     "SetHeroStr(u, R2I(v), true)", "SetHeroAgi(u, R2I(v), true)", "SetHeroInt(u, R2I(v), true)",
                     "SetHeroLevel(u, lv, false)", "IsUnitType(u, UNIT_TYPE_HERO)",
                     "CreateItem(wc3mm_iId[idx], GetUnitX(wc3mm_sel[pid]), GetUnitY(wc3mm_sel[pid]))",
                     "bj_UNIT_FACING", "PLAYER_NEUTRAL_AGGRESSIVE", "PLAYER_NEUTRAL_PASSIVE",
                     "TriggerRegisterPlayerChatEvent(c, Player(i), \"\", false)"):
            self.assertIn(need, src, need)
        # khong dung .fdf/.toc; khong them Vang/Go (nguoi dung khong yeu cau)
        for bad in ("BlzLoadTOCFile", "BlzCreateFrame(", "BlzCreateSimpleFrame", "PLAYER_STATE_RESOURCE_GOLD",
                    "PLAYER_STATE_RESOURCE_LUMBER"):
            self.assertNotIn(bad, src)
        self.assertIn("v < 0.05", src)
        self.assertIn("v > 522", src)
        self.assertEqual(code.n_item, 450)

    def test_hotkey_configurable(self):
        for k in ("F6", "F8", "F9", "INSERT", "HOME", "END", "TAB"):
            src = mm.generate(BIG, "1311", k).functions_text
            self.assertIn(mm.HOTKEYS[k] + ", 0, true", src)
            self.assertNotIn("OSKEY_F7", src)

    def test_127_dialog_no_blz(self):
        code = mm.generate(BIG, "127")
        src = code_only(code.globals_text + "\n" + code.functions_text)
        self.assertNotRegex(src, r"\bBlz\w*")
        for bad in ("framehandle", "oskeytype", "OSKEY_", "FRAMEEVENT", "%"):
            self.assertNotIn(bad, src)
        for need in ("DialogCreate()", "TriggerRegisterDialogEvent", "EVENT_PLAYER_END_CINEMATIC", "GetClickedButton()",
                     "SetHeroStr(u, R2I(v), true)", "SetHeroLevel(u, lv, false)", "SetUnitMoveSpeed(u, v)",
                     "UNIT_STATE_LIFE", "CreateUnit(wc3mm_OwnerP(pid)"):
            self.assertIn(need, src, need)
        # 1.27: chi so can Blz -> StatOk tra false cho idx 0..4
        self.assertIn("if idx <= 4 then\n        return false", src)

    def test_prefix_and_symbols(self):
        for ver in ("1311", "127"):
            code = mm.generate(BIG, ver)
            funcs = re.findall(r"^function\s+(\w+)", code.functions_text, re.M)
            self.assertTrue(funcs and all(f.startswith("wc3mm_") for f in funcs), ver)
            self.assertEqual(len(funcs), len(set(funcs)))
            gl = re.findall(r"^\s+\w+(?:\s+array)?\s+(\w+)", code_only(code.globals_text), re.M)
            self.assertTrue(gl and all(g.startswith("wc3mm_") for g in gl), gl)

    def test_chunked_init(self):
        code = mm.generate(BIG, "1311", chunk=150)
        txt = code.functions_text
        self.assertEqual(code.chunk_names, ["wc3mm_CatI_0", "wc3mm_CatI_1", "wc3mm_CatI_2",
                                            "wc3mm_CatU_0", "wc3mm_CatU_1", "wc3mm_CatU_2", "wc3mm_CatU_3"])
        for name in code.chunk_names:
            body = re.search(r"function %s takes nothing returns nothing\n(.*?)endfunction" % name, txt, re.S).group(1)
            self.assertLessEqual(body.count("call wc3mm_Add"), 150)
            self.assertIn('call ExecuteFunc("%s")' % name, txt)
        self.assertEqual(txt.count("call wc3mm_AddI("), 450)
        self.assertEqual(txt.count("call wc3mm_AddU("), 451)
        self.assertEqual(mm.execfunc_problems(mm.standalone_script(code)), [])
        self.assertIn('call ExecuteFunc("wc3mm_FilterChunk")', txt)
        # ten da lam sach + escape
        self.assertIn('call wc3mm_AddI(1227894832, "I000", "Vật phẩm \\"0\\" \\\\ xanh")', txt)

    def test_ascii_ui(self):
        code = mm.generate({"item": [("I000", "Kiếm")], "unit": []}, "1311", ascii_ui=True)
        self.assertNotIn("Chỉ số", code.functions_text)
        self.assertIn("Chi so", code.functions_text)
        self.assertIn('"Kiem"', code.functions_text)

    def test_execfunc_problem_detected(self):
        self.assertEqual(mm.execfunc_problems('call ExecuteFunc("wc3mm_Nope")'), ["wc3mm_Nope"])


class TestInject(unittest.TestCase):
    def setUp(self):
        self.code = mm.generate({"item": [("I000", "A")], "unit": [("h000", "B")]}, "1311")

    def test_positions(self):
        out = mm.inject(SAMPLE_JASS, self.code)
        self.assertLess(out.index("hashtable wc3mm_ht"), out.index("endglobals"))
        self.assertLess(out.index("gg_unit_Hpal_0001 = null"), out.index("hashtable wc3mm_ht"))
        self.assertLess(out.index("function wc3mm_Init takes"), out.index("function main takes"))
        self.assertGreater(out.index("function wc3mm_AddI"), out.index("function RunInitializationTriggers"))
        main = re.search(r"function main takes nothing returns nothing\n(.*?)endfunction", out, re.S).group(1)
        self.assertTrue(main.rstrip().endswith('call ExecuteFunc("wc3mm_Init")'))
        self.assertIn("call RunInitializationTriggers()", main)
        self.assertIn("function config takes nothing", out)
        self.assertEqual(out.count("\nglobals"), 1)

    def test_crlf_and_no_globals(self):
        out = mm.inject(SAMPLE_JASS.replace("\n", "\r\n"), self.code)
        self.assertNotIn("\r", out)
        src = "function main takes nothing returns nothing\n    call InitBlizzard()\nendfunction\n"
        out = mm.inject(src, self.code)
        self.assertRegex(out, r"(?m)^globals\n    // ===== wc3mm")
        self.assertEqual(len(re.findall(r"(?m)^endglobals$", out)), 1)
        self.assertLess(out.index("endglobals"), out.index("function wc3mm_AddI"))

    def test_errors(self):
        with self.assertRaises(mm.ModMenuError):
            mm.inject("function foo takes nothing returns nothing\nendfunction\n", self.code)
        with self.assertRaises(mm.ModMenuError):
            mm.inject(mm.inject(SAMPLE_JASS, self.code), self.code)
        with self.assertRaises(mm.ModMenuError):
            mm.inject("", self.code)


@unittest.skipUnless(HAS_PJASS, "khong co pjass / common.j")
class TestPjass(unittest.TestCase):
    def assert_clean(self, r):
        self.assertIsNotNone(r)
        self.assertTrue(r["ok"], r["output"])
        self.assertEqual(r["errors"], 0)
        lines = [ln for ln in r["output"].splitlines() if ln.strip()]
        self.assertTrue(all(ln.startswith("Parse successful") for ln in lines), r["output"])

    def test_standalone_strict(self):
        for ver in ("1311", "127"):
            for ascii_ui in (False, True):
                code = mm.generate(BIG, ver, ascii_ui=ascii_ui)
                self.assert_clean(mm.pjass_check(mm.standalone_script(code), ver, strict=True))

    def test_injected_sample(self):
        for ver in ("1311", "127"):
            txt = mm.inject(SAMPLE_JASS, mm.generate(BIG, ver))
            self.assert_clean(mm.pjass_check(txt, ver, strict=True))
            self.assert_clean(mm.pjass_check(txt, ver, strict=False))

    def test_1311_code_rejected_by_127_headers(self):
        txt = mm.standalone_script(mm.generate(BIG, "1311"))
        r = mm.pjass_check(txt, "127", strict=False)
        self.assertFalse(r["ok"])

    def test_all_hotkeys(self):
        for k in mm.HOTKEYS:
            self.assert_clean(mm.pjass_check(mm.standalone_script(mm.generate(BIG, "1311", k)), "1311"))


class TestExport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _check_out(self, src, out, ver):
        with mq.MPQArchive(out) as a:
            j = a.read_file("war3map.j")
            w3u = a.read_file("war3map.w3u")
            w3t = a.read_file("war3map.w3t")
        self.assertIn(b'call ExecuteFunc("wc3mm_Init")', j)
        self.assertIn(b"\r\n", j)                        # giu kieu xuong dong CRLF cua map goc
        self.assertNotIn(b"\n\n\n\n", j.replace(b"\r\n", b"\n"))
        self.assertEqual(w3u, W3U)
        self.assertEqual(w3t, W3T)
        res = analyze(out, self.tmp)
        self.assertIn("wc3mm_Init", res.script_text)
        if ver == "127":
            self.assertNotRegex(code_only(res.script_text), r"\bBlz\w*")

    def test_export_both_versions_original_untouched(self):
        src = make_map(self.tmp)
        h = sha1(src)
        for ver in ("1311", "127"):
            rep = mm.export(src, version=ver, output_root=self.tmp)
            self.assertTrue(rep["out_path"].endswith("m_MOD_%s.w3x" % ver), rep["out_path"])
            self.assertEqual(os.path.dirname(rep["out_path"]), os.path.join(self.tmp, "m_data"))
            self.assertEqual((rep["items"], rep["units"]), (3, 2))
            self._check_out(src, rep["out_path"], ver)
            if HAS_PJASS:
                self.assertTrue(rep["pjass"]["ok"])
                self.assertTrue(rep["pjass_map"]["modded_ok"])
            self.assertIn(mm.VERSIONS[ver]["label"], mm.format_report(rep))
        self.assertEqual(sha1(src), h)

    def test_large_catalog_map(self):
        w3t = mkobj(2, "w3t", big_objs(420, b"ratc", "I", "Đồ"))
        w3u = mkobj(2, "w3u", big_objs(410, b"hfoo", "u", "Quái"))
        src = make_map(self.tmp, "big.w3x", w3t=w3t, w3u=w3u)
        h = sha1(src)
        for ver in ("1311", "127"):
            out = os.path.join(self.tmp, "out_%s.w3x" % ver)
            rep = mm.export(src, version=ver, out_path=out, hotkey="F8")
            self.assertEqual((rep["items"], rep["units"]), (420, 410))
            self.assertEqual(rep["chunks"], 3 + 3)
            with mq.MPQArchive(out) as a:
                j = a.read_file("war3map.j").decode("utf-8")
            self.assertEqual(j.count("call wc3mm_AddI("), 420)
            self.assertEqual(mm.execfunc_problems(j), [])
            if ver == "1311":
                self.assertIn("OSKEY_F8", j)
            if HAS_PJASS:
                self.assertTrue(rep["pjass_map"]["original_ok"])
                self.assertTrue(rep["pjass_map"]["modded_ok"], rep["pjass_map"]["output"])
        self.assertEqual(sha1(src), h)

    def test_127_warns_when_map_uses_blz(self):
        script = SAMPLE_JASS.replace("function InitGlobals takes nothing returns nothing\n",
                                     "function InitGlobals takes nothing returns nothing\n"
                                     "    // BlzFoo( in comment is ignored\n"
                                     "    call BlzSetUnitMaxHP(gg_unit_Hpal_0001, 10)\n")
        self.assertTrue(mm.uses_blz(script))
        self.assertFalse(mm.uses_blz(SAMPLE_JASS + '// BlzX(\nfunction f takes nothing returns string\n return "BlzY("\nendfunction\n'))
        src = make_map(self.tmp, "blz.w3x", script=script.encode("utf-8"))
        rep = mm.export(src, version="127", out_path=os.path.join(self.tmp, "b127.w3x"))
        self.assertTrue(any("Blz" in w for w in rep["warnings"]))
        rep = mm.export(src, version="1311", out_path=os.path.join(self.tmp, "b1311.w3x"))
        self.assertFalse(any("Blz*" in w for w in rep["warnings"]))

    def test_refuse_overwrite_and_reinject(self):
        src = make_map(self.tmp)
        with self.assertRaises(mm.ModMenuError):
            mm.export(src, out_path=src)
        out = os.path.join(self.tmp, "o.w3x")
        mm.export(src, out_path=out)
        with self.assertRaises(mm.ModMenuError) as cm:
            mm.export(out, out_path=os.path.join(self.tmp, "o2.w3x"))
        self.assertIn("đã được nhúng", str(cm.exception))

    def test_lua_map_error(self):
        src = make_map(self.tmp, "lua.w3x", script=b"function main()\n  print('x')\nend\n" * 20,
                       script_name="war3map.lua")
        with self.assertRaises(mm.ModMenuError) as cm:
            mm.export(src, out_path=os.path.join(self.tmp, "x.w3x"))
        self.assertIn("Lua", str(cm.exception))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "x.w3x")))

    def test_missing_script_error(self):
        src = make_map(self.tmp, "noscript.w3x", script=None)
        with self.assertRaises(mm.ModMenuError) as cm:
            mm.export(src, out_path=os.path.join(self.tmp, "x.w3x"))
        self.assertIn("war3map.j", str(cm.exception))

    def test_protected_unnamed_script_error(self):
        src = make_map(self.tmp, "prot.w3x", in_hash=False)
        res = analyze(src, self.tmp)
        with self.assertRaises(mm.ModMenuError) as cm:
            mm.check_script(res)
        self.assertRegex(str(cm.exception), "không có tên|Không đọc được war3map.j")

    def test_not_a_map(self):
        p = os.path.join(self.tmp, "junk.w3x")
        with open(p, "wb") as fh:
            fh.write(os.urandom(4096))
        with self.assertRaises(mm.ModMenuError):
            mm.export(p, out_path=os.path.join(self.tmp, "x.w3x"))
        with self.assertRaises(mm.ModMenuError):
            mm.export(os.path.join(self.tmp, "nope.w3x"))


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.src = make_map(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_modmenu_main(self):
        out = os.path.join(self.tmp, "cli.w3x")
        self.assertEqual(mm.main([self.src, "--version", "1.31.1", "--hotkey", "F9", "-o", out, "-q"]), 0)
        with mq.MPQArchive(out) as a:
            self.assertIn(b"OSKEY_F9", a.read_file("war3map.j"))

    def test_extract_cli_flag(self):
        out = os.path.join(self.tmp, "cli127.w3x")
        self.assertEqual(ex.main([self.src, "--mod-menu", "127", "--mod-out", out, "-q"]), 0)
        with mq.MPQArchive(out) as a:
            self.assertIn(b"EVENT_PLAYER_END_CINEMATIC", a.read_file("war3map.j"))

    def test_subprocess_entrypoint(self):
        out = os.path.join(self.tmp, "sub.w3x")
        p = subprocess.run([sys.executable, os.path.join(ROOT, "wc3_rpg_analyzer.py"), "--cli", self.src,
                            "--mod-menu", "1311", "--mod-out", out], capture_output=True, text=True, timeout=300,
                           cwd=self.tmp)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue(os.path.isfile(out))
        self.assertIn("Mod Menu", p.stdout)

    def test_cli_error_lua(self):
        lua = make_map(self.tmp, "lua.w3x", script=b"function main()\nend\n", script_name="war3map.lua")
        self.assertEqual(mm.main([lua, "-o", os.path.join(self.tmp, "x.w3x"), "-q"]), 2)


try:
    import PySide6  # noqa: F401
    HAS_QT = True
except Exception:  # noqa: BLE001
    HAS_QT = False


@unittest.skipUnless(HAS_QT, "khong co PySide6")
class TestQtSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import wc3_qt_gui
        cls.app = wc3_qt_gui.make_app()
        cls.tmp = tempfile.mkdtemp()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_tab_export(self):
        import wc3_modmenu_ui
        src = make_map(self.tmp)
        res = analyze(src, self.tmp)
        tab = wc3_modmenu_ui.ModMenuTab()
        self.assertFalse(tab.export_btn.isEnabled())
        tab.set_map(src, res)
        self.assertTrue(tab.export_btn.isEnabled())
        self.assertIn("Item: 3 · Unit: 2", tab.counts.text())
        self.assertTrue(tab.hotkey.isEnabled())
        self.assertEqual(tab.hotkey.currentData(), "F7")
        self.assertTrue(tab.out.text().endswith("_MOD_1311.w3x"))
        tab.ver.setCurrentIndex(1)
        self.assertFalse(tab.hotkey.isEnabled())
        self.assertTrue(tab.out.text().endswith("_MOD_127.w3x"))
        out = os.path.join(self.tmp, "gui127.w3x")
        tab.out.setText(out)
        rep = tab.do_export(sync=True)
        self.assertIsNotNone(rep, tab.logv.toPlainText())
        self.assertTrue(os.path.isfile(out))
        self.assertIn("Đã xuất", tab.status.text())
        self.assertTrue(tab.open_btn.isEnabled())

    def test_tab_async_export(self):
        import wc3_modmenu_ui
        from PySide6.QtCore import QEventLoop, QTimer
        src = make_map(self.tmp, "a.w3x")
        tab = wc3_modmenu_ui.ModMenuTab()
        tab.set_map(src, analyze(src, self.tmp))
        out = os.path.join(self.tmp, "async.w3x")
        tab.out.setText(out)
        loop = QEventLoop()
        tab.do_export()
        tab.worker.finished.connect(loop.quit)
        QTimer.singleShot(60000, loop.quit)
        if tab.worker is not None and tab.worker.isRunning():
            loop.exec()
        self.app.processEvents()
        self.assertTrue(os.path.isfile(out), tab.logv.toPlainText())
        self.assertIsNotNone(tab.last_report)

    def test_tab_lua_disabled(self):
        import wc3_modmenu_ui
        src = make_map(self.tmp, "l.w3x", script=b"function main()\nend\n", script_name="war3map.lua")
        tab = wc3_modmenu_ui.ModMenuTab()
        tab.set_map(src, analyze(src, self.tmp))
        self.assertFalse(tab.export_btn.isEnabled())
        self.assertIn("Lua", tab.status.text())

    def test_main_window_has_tab(self):
        import wc3_qt_gui
        win = wc3_qt_gui.MainWindow()
        try:
            names = [win.tabs.tabText(i) for i in range(win.tabs.count())]
            self.assertTrue(any("Mod Menu" in n for n in names), names)
            self.assertIsNotNone(win.mm_tab)
        finally:
            win.close()
            win.deleteLater()


if __name__ == "__main__":
    unittest.main()
