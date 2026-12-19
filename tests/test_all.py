# -*- coding: utf-8 -*-
"""Chay:  python -m unittest discover -s tests -v   (hoac python tests/test_all.py)"""
import json
import os
import struct
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import wc3_mpq as mq
import wc3_objdata as od
import wc3_extract as ex
import wc3_search as se
import wc3_slk
import wc3_icons as wi
import wc3_lists as wl
import wc3_builtin as wb

wb.disable()   # test mac dinh khong dung goi du lieu goc; TestBuiltin bat lai
from mpq_builder import F, build_mpq, wrap_hm3w, pk_implode_literals, sparse_compress

JASS = (b"globals\n  integer x = 1\nendglobals\nfunction main takes nothing returns nothing\n"
        b"  call BJDebugMsg(\"hi\")\nendfunction\n") * 200  # ~ 20KB -> nhieu sector khi sector nho
LUA = b"function main()\n  print('x')\nend\n" * 300


def mkobj(version, kind, objs, sets=False):
    """Tao file object data. objs: list of (table, old, new, [mods]); mod=(id,type,value,level,ptr)."""
    lvl = kind in od.KINDS_WITH_LEVEL
    orig = [o for o in objs if o[0] == "original"]
    cust = [o for o in objs if o[0] == "custom"]
    out = struct.pack("<I", version)
    for group in (orig, cust):
        out += struct.pack("<I", len(group))
        for (_, old, new, mods) in group:
            out += old + (new or b"\0\0\0\0")
            if version >= 3:
                out += struct.pack("<I", 1) + struct.pack("<I", 0)  # 1 set, flag 0
            out += struct.pack("<I", len(mods))
            for (fid, typ, val, level, ptr) in mods:
                out += fid + struct.pack("<I", typ)
                if lvl:
                    out += struct.pack("<II", level or 0, ptr or 0)
                if typ == 3:
                    out += val.encode() + b"\0"
                elif typ in (1, 2):
                    out += struct.pack("<f", val)
                else:
                    out += struct.pack("<i", val)
                out += (new or old)
    return out


class TestPK(unittest.TestCase):
    def test_blast_vector(self):
        self.assertEqual(mq.pk_explode(bytes.fromhex("00048224258f807f")), b"AIAIAIAIAIAIA")

    def test_literal_roundtrip(self):
        d = bytes(range(256)) * 3
        self.assertEqual(mq.pk_explode(pk_implode_literals(d)), d)

    def test_hash_keys(self):
        self.assertEqual(mq.hash_string("(hash table)", 3), 0xC3AF3770)
        self.assertEqual(mq.hash_string("(block table)", 3), 0xEC83B3A3)

    def test_crypt_roundtrip(self):
        d = os.urandom(64)
        self.assertEqual(mq.decrypt_block(mq.encrypt_block(d, 12345), 12345), d)

    def test_sparse(self):
        d = b"abc" + b"\0" * 300 + b"xyz\0\0\0\0" + b"q" * 200
        self.assertEqual(mq._sparse_decompress(sparse_compress(d)), d)


class TestMPQ(unittest.TestCase):
    def roundtrip(self, files, data_map=None, wrap=True, **kw):
        raw = build_mpq(files, **kw)
        if wrap:
            raw = wrap_hm3w(raw)
        a = mq.MPQArchive(raw)
        for f in files:
            if f.in_hash:
                self.assertEqual(a.read_file(f.name), f.data, f.name)
        return a

    def test_all_compression_methods(self):
        files = [F("war3map.j", JASS, "zlib"), F("a.bz2", JASS, "bz2"), F("a.pk", JASS, "pk"),
                 F("a.implode", JASS, "implode"), F("a.sparse", LUA + b"\0" * 5000, "sparse"),
                 F("a.sz", LUA + b"\0" * 5000, "sparse+zlib"), F("a.lzma", JASS, "lzma"),
                 F("a.none", LUA, "none")]
        self.roundtrip(files, sector_shift=2)  # sector 2048 -> nhieu sector

    def test_single_unit_and_empty(self):
        files = [F("one.bin", LUA, "zlib", single=True), F("empty.txt", b"", "none"),
                 F("tiny.txt", b"x", "zlib")]
        self.roundtrip(files)

    def test_encryption_variants(self):
        files = [F("war3map.j", JASS, "zlib", encrypt=True),
                 F("Scripts\\war3map.j", JASS, "zlib", encrypt=True, fix_key=True),
                 F("enc.single", LUA, "zlib", encrypt=True, single=True),
                 F("enc.fix.single", LUA, "bz2", encrypt=True, fix_key=True, single=True),
                 F("enc.none", LUA, "none", encrypt=True),
                 F("dir\\enc.crc", JASS, "zlib", encrypt=True, crc=True)]
        self.roundtrip(files, sector_shift=1)

    def test_fix_key_flag_missing_but_key_adjusted(self):
        # protector dat FIX_KEY nhung ma hoa theo key thuong (hoac nguoc lai) -> thu ca hai key
        f = F("war3map.j", JASS, "zlib", encrypt=True, fix_key=True)
        raw = build_mpq([f], sector_shift=2)
        a = mq.MPQArchive(raw)
        # xoa co FIX_KEY trong block table (trong bo nho) -> reader phai thu key thay the
        off, cs, fs, fl = a.blocks[0]
        a.blocks[0] = (off, cs, fs, fl & ~mq.FLAG_FIX_KEY)
        data, info = a.read_file_ex("war3map.j")
        self.assertEqual(data, JASS)
        self.assertTrue(any("key thay the" in n for n in info["notes"]))

    def test_header_offsets(self):
        files = [F("war3map.j", JASS)]
        raw = build_mpq(files)
        # 1) khong header HM3W (MPQ tran)
        self.assertEqual(mq.MPQArchive(raw).read_file("war3map.j"), JASS)
        # 2) HM3W 512
        a = mq.MPQArchive(wrap_hm3w(raw, b"Ten Map"))
        self.assertEqual(a.header["offset"], 512)
        self.assertEqual(a.hm3w["name"], "Ten Map")
        # 3) offset la (khong chia het 512) -> quet
        a = mq.MPQArchive(b"\xAB" * 1237 + raw)
        self.assertEqual(a.header["offset"], 1237)
        self.assertEqual(a.read_file("war3map.j"), JASS)
        # 4) header gia o 512 (rac) + that o 4096
        decoy = b"MPQ\x1a" + struct.pack("<IIHHIIII", 32, 99999, 0, 3, 600, 700, 16, 16) + os.urandom(1000)
        blob = bytes(512) + decoy[:1024] + bytes(4096 - 512 - 1024) + raw
        a = mq.MPQArchive(blob)
        self.assertEqual(a.header["offset"], 4096)
        self.assertEqual(a.read_file("war3map.j"), JASS)

    def test_user_data_header(self):
        raw = build_mpq([F("war3map.j", JASS)])
        ud = b"MPQ\x1b" + struct.pack("<III", 8, 16 + 8, 8) + bytes(8)
        a = mq.MPQArchive(ud + raw)
        self.assertEqual(a.read_file("war3map.j"), JASS)

    def test_truncated_tables_and_wrong_header_counts(self):
        files = [F("war3map.j", JASS), F("war3map.w3i", b"x" * 100, "none")]
        raw = build_mpq(files, hash_size=16, header_hash_count=4096, header_block_count=9999)
        a = mq.MPQArchive(raw)
        self.assertTrue(any("cat" in n for n in a.notes))
        self.assertEqual(a.read_file("war3map.j"), JASS)

    def test_wrong_compressed_size_and_broken_sector_table(self):
        files = [F("single.bad", LUA * 5, "zlib", single=True, bad_csize=3),
                 F("war3map.j", JASS * 3, "zlib", break_sector_table=True),
                 F("war3map.lua", LUA * 20, "zlib", break_sector_table=True, bad_csize=1)]
        raw = build_mpq(files, sector_shift=1)
        a = mq.MPQArchive(raw)
        self.assertEqual(a.read_file("war3map.j"), JASS * 3)
        self.assertEqual(a.read_file("war3map.lua"), LUA * 20)
        d, info = a.read_file_ex("single.bad")
        self.assertEqual(d, LUA * 5)

    def test_duplicate_locales_first_is_garbage(self):
        good = F("war3map.j", JASS)
        junk = F("junkblock", b"zz", "none", in_hash=False)
        # block 1 co flags hong; hash entry thu nhat tro toi block rac, entry thu hai toi block that
        raw = build_mpq([good, junk], extra_hash=[("war3map.j", 0x409, 1)])
        a = mq.MPQArchive(raw)
        cands = a.find_blocks("war3map.j")
        self.assertEqual(len(cands), 2)
        self.assertEqual(a.read_file("war3map.j"), JASS)
        # validator tu choi block dau -> chuyen sang block ke
        d, info = a.read_file_ex("war3map.j", validator=lambda b: b"function" in b)
        self.assertEqual(d, JASS)
        # case-insensitive & slash
        self.assertTrue(a.has_file("WAR3MAP.J"))

    def test_missing_listfile_and_orphans(self):
        files = [F("war3map.w3i", b"\x19\0\0\0" + bytes(200), "zlib"),
                 F("hidden_script", JASS, "zlib", in_hash=False),
                 F("hidden_wts", b"STRING 1\n{\nHello\n}\n", "none", in_hash=False),
                 F("hidden_enc", JASS, "zlib", encrypt=True, in_hash=False),
                 F("pic.blp", b"BLP1" + bytes(100), "none", in_hash=False)]
        a = mq.MPQArchive(build_mpq(files))
        self.assertEqual(a.listfile(), [])
        orph = a.recover_orphans(["war3map.w3i"])
        guesses = {o["block"]: o["guess"] for o in orph}
        self.assertEqual(guesses[1], "war3map.j")
        self.assertEqual(guesses[2], "war3map.wts")
        self.assertEqual(guesses[4], "image.blp")
        self.assertIn("ma hoa", [o for o in orph if o["block"] == 3][0]["error"])

    def test_listfile(self):
        a = mq.MPQArchive(build_mpq([F("war3map.j", JASS), F("x\\y.txt", b"1", "none")], listfile=True))
        self.assertEqual(sorted(a.listfile()), ["war3map.j", "x\\y.txt"])

    def test_unsupported_compression_reports(self):
        # mask Huffman 0x01 -> MPQUnsupported
        raw = build_mpq([F("a.bin", b"data" * 100, "none")])
        a = mq.MPQArchive(raw)
        with self.assertRaises(mq.MPQUnsupported):
            mq.decompress_sector(b"\x01abcdef", 400)
        with self.assertRaises(mq.MPQUnsupported):
            mq.decompress_sector(b"\x40abcdef", 400)

    def test_garbage_is_not_mpq(self):
        with self.assertRaises(mq.MPQError):
            mq.MPQArchive(os.urandom(5000))


class TestObjData(unittest.TestCase):
    def test_v1_v2_v3_units(self):
        mods = [(b"unam", 3, "TRIGSTR_007", 0, 0), (b"uhpm", 0, 750, 0, 0), (b"umvs", 1, 3.5, 0, 0)]
        objs = [("original", b"hfoo", None, [(b"ua1b", 0, 20, 0, 0)]),
                ("custom", b"hfoo", b"h000", mods)]
        wts = od.parse_wts(b"\xef\xbb\xbfSTRING 7\r\n// comment\r\n{\r\nHero Guy\r\n}\r\n\r\nSTRING 8\r\n{\r\nB\r\n}\r\n")
        self.assertEqual(wts, {7: "Hero Guy", 8: "B"})
        for ver in (1, 2, 3):
            p = od.parse_object_file(mkobj(ver, "w3u", objs), "w3u")
            self.assertTrue(p["ok"], (ver, p))
            self.assertEqual(p["format_version"], ver)
            self.assertEqual(len(p["original"]), 1)
            c = p["custom"][0]
            self.assertEqual((c["old_id"], c["new_id"]), ("hfoo", "h000"))
            self.assertEqual(c["modifications"][1]["value"], 750)
            self.assertAlmostEqual(c["modifications"][2]["value"], 3.5)
            self.assertEqual(od.resolve_trigstr(p, wts), 1)
            f = od.FieldTable()
            od.annotate_fields(p, f)
            self.assertEqual(c["name"], "Hero Guy")
            self.assertEqual(c["modifications"][1]["field"], "Hit Points Maximum (Base)")
            txt = od.format_objects_text(p, f)
            self.assertIn("Hero Guy", txt)
            self.assertIn("h000", txt)

    def test_level_kinds(self):
        objs = [("custom", b"AHhb", b"A001", [(b"anam", 3, "Heal", 0, 0), (b"Hhb1", 1, 0.5, 2, 1),
                                               (b"Hhb2", 0, 7, 3, 2)])]
        for ver in (1, 2, 3):
            p = od.parse_object_file(mkobj(ver, "w3a", objs), "w3a")
            self.assertTrue(p["ok"])
            self.assertTrue(p["layout"]["has_level"])
            m = p["custom"][0]["modifications"]
            self.assertEqual((m[1]["level"], m[1]["data_ptr"]), (2, 1))
            od.annotate_fields(p, od.FieldTable())
            self.assertEqual(m[1]["data_label"], "Data A")
            self.assertEqual(m[2]["data_label"], "Data B")

    def test_layout_autodetect(self):
        # w3u nhung co level/ptr (tool la) -> tu do
        objs = [("custom", b"hfoo", b"h001", [(b"uhpm", 0, 5, 1, 0)])]
        data = mkobj(2, "w3a", objs)  # layout co level
        p = od.parse_object_file(data, "w3u")
        self.assertTrue(p["ok"])
        self.assertTrue(p["layout"]["has_level"])
        self.assertTrue(any("layout khac" in w for w in p["warnings"]))

    def test_odd_rawcodes_and_truncated(self):
        objs = [("original", b"The ", None, [(b"utub", 3, "x", 0, 0)])]
        p = od.parse_object_file(mkobj(2, "w3t", objs), "w3t")
        self.assertTrue(p["ok"])
        self.assertEqual(p["original"][0]["old_id"], "The ")
        data = mkobj(2, "w3u", [("custom", b"hfoo", b"h000", [(b"uhpm", 0, 5, 0, 0)] * 3)])
        p = od.parse_object_file(data[:-9], "w3u")
        self.assertFalse(p["ok"])  # khong crash
        self.assertIn("warnings", p)
        self.assertTrue(od.parse_object_file(b"\x02\0\0\0", "w3u").get("error"))
        self.assertTrue(isinstance(od.parse_object_file(os.urandom(300), "w3u"), dict))

    def test_empty_tables(self):
        p = od.parse_object_file(struct.pack("<III", 2, 0, 0), "w3u")
        self.assertTrue(p["ok"])
        self.assertEqual(p["original"], [])

    def test_extensible_fields_json(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "f.json")
            json.dump({"w3u": {"uzzz": "My Field"}, "*": {"zzzz": "Common"}, "ugly": "Flat"}, open(path, "w"))
            f = od.FieldTable(path)
            self.assertEqual(f.name("w3u", "uzzz"), "My Field")
            self.assertEqual(f.name("w3t", "zzzz"), "Common")
            self.assertEqual(f.name("w3t", "ugly"), "Flat")
            self.assertEqual(f.name("w3u", "unam"), "Name")
            self.assertEqual(f.name("w3u", "qqqq"), "qqqq")

    def test_w3i(self):
        d = struct.pack("<III", 25, 3, 99) + b"TRIGSTR_001\0Me\0Desc\0Players\0"
        i = od.parse_w3i(d)
        self.assertEqual(i["name"], "TRIGSTR_001")
        self.assertEqual(i["author"], "Me")


class TestSearch(unittest.TestCase):
    def test_find(self):
        t = "abc\nFunction Main\nfunction main()\nxx"
        r = se.find_all(t, "main")
        self.assertEqual([(m.line, m.col) for m in r], [(2, 10), (3, 10)])
        self.assertEqual(len(se.find_all(t, "main", case_sensitive=True)), 1)
        self.assertEqual(len(se.find_all(t, r"fun\w+", regex=True)), 2)
        self.assertEqual(se.find_all(t, "(", regex=True), [])  # regex hong -> khong crash


class TestImp(unittest.TestCase):
    def test_imp(self):
        d = struct.pack("<II", 1, 2) + b"\x0a" + b"Units\\x.txt\0" + b"\x00" + b"model.mdx\0"
        self.assertEqual(ex.parse_imp(d), ["Units\\x.txt", "model.mdx", "war3mapImported\\model.mdx"])
        self.assertEqual(ex.parse_imp(b"junk"), [])


class TestSLK(unittest.TestCase):
    def test_slk_and_profile(self):
        slk = (b'ID;PWXL;N;E\r\nB;X3;Y3;D0\r\nC;X1;Y1;K"unitID"\r\nC;X2;K"name"\r\nC;X3;K"hp"\r\n'
               b'C;Y2;X1;K"hfoo"\r\nC;X2;K"Foot;;man ""X"""\r\nC;X3;K420\r\nE\r\n')
        rows = wc3_slk.parse_slk(slk)
        self.assertEqual(rows[0], ["unitID", "name", "hp"])
        self.assertEqual(rows[1][0], "hfoo")
        self.assertEqual(rows[1][2], "420")
        self.assertIn("unitID,name,hp", wc3_slk.slk_to_csv(slk))
        prof = wc3_slk.parse_profile_txt(b"\xef\xbb\xbf[hfoo]\nName=Footman\nTip=a=b\n[hkni]\nName=K\n")
        self.assertEqual(prof["hfoo"]["Tip"], "a=b")
        self.assertEqual(prof["hkni"]["Name"], "K")


class _FakeFile:
    def __init__(self, name, data):
        self.name, self.data, self.status = name, data, "ok"


class _FakeRes:
    def __init__(self, files, objects, wts=None):
        self.files = [_FakeFile(n, d) for n, d in files]
        self.objects = objects
        self.wts = wts or {}


class TestLists(unittest.TestCase):
    def test_clean_text(self):
        s = '"|cffffcc00Holy|r  Light|n|nHeals  <A001,DataA1> hp\\nline2|N end"'
        self.assertEqual(wl.clean_text(s, "\n"), "Holy Light\nHeals <A001,DataA1> hp\nline2\nend")
        self.assertEqual(wl.clean_text(s, " "), "Holy Light Heals <A001,DataA1> hp line2 end")
        self.assertEqual(wl.clean_text(None), "")
        self.assertEqual(wl.first_level_value('"lv1, a","lv2"'), "lv1, a")
        self.assertEqual(wl.first_level_value("plain, text"), "plain, text")

    def test_merge_priority_custom_trigstr_levels(self):
        slk = b'ID;P\r\nC;X1;Y1;K"itemID"\r\nC;Y2;X1;K"I000"\r\nC;Y3;X1;K"I009"\r\nC;Y4;X1;K"I001"\r\nE\r\n'
        strings = (b"[I000]\nName=Old Name\nTip=Buy |cff00ff00Sword|r\nUbertip=\"Sharp|nblade\"\n"
                   b"[I001]\nName=Only Tip\nTip=Short tip\n[I002]\nName=Base\nUbertip=Base desc\n")
        w3t = mkobj(2, "w3t", [("original", b"I000", None, [(b"unam", 3, "TRIGSTR_5", 0, 0)]),
                               ("custom", b"I002", b"I003", [(b"utub", 3, "New desc", 0, 0)])])
        p = od.parse_object_file(w3t, "w3t")
        wts = {5: "New Name"}
        od.resolve_trigstr(p, wts)
        res = _FakeRes([("Units\\ItemData.slk", slk), ("Units\\ItemStrings.txt", strings)], {"w3t": p}, wts)
        recs = wl.build_lists(res)["item"]
        self.assertEqual([r["id"] for r in recs], ["I000", "I001", "I002", "I003"])  # I009 rong -> bo
        d = {r["id"]: r for r in recs}
        self.assertEqual(d["I000"]["name"], "New Name")          # object data ghi de strings
        self.assertEqual(d["I000"]["description"], "Sharp\nblade")  # uu tien Ubertip
        self.assertEqual(d["I001"]["description"], "Short tip")     # fallback Tip
        self.assertEqual((d["I003"]["name"], d["I003"]["description"]), ("Base", "New desc"))  # ke thua + ghi de
        txt = wl.to_txt(recs)
        self.assertIn("[I000] New Name\n  Sharp\n  blade\n\n[I001] Only Tip", txt)
        csvt = wl.to_csv(recs)
        self.assertTrue(csvt.startswith("\ufeffid,name,description"))
        self.assertIn("I000,New Name,Sharp blade", csvt)

    def test_ability_level1_and_editor_suffix(self):
        w3a = mkobj(2, "w3a", [("custom", b"AHhb", b"A000", [
            (b"anam", 3, "Heal", 0, 0), (b"ansf", 3, "(Editor)", 0, 0),
            (b"aub1", 3, "Lv2 text", 2, 0), (b"aub1", 3, "Lv1 text", 1, 0), (b"atp1", 3, "tip", 1, 0)])])
        p = od.parse_object_file(w3a, "w3a")
        recs = wl.build_lists(_FakeRes([], {"w3a": p}))["ability"]
        self.assertEqual(recs, [{"id": "A000", "name": "Heal", "description": "Lv1 text", "icon": ""}])

    def test_unit_strings_and_empty_skip(self):
        strings = b"[hfoo]\nName=Footman\nEditorSuffix=(x)\nUbertip=\"Basic |cffffcc00unit|r\",\"lv2\"\n[hxxx]\nArt=a.blp\n"
        recs = wl.build_lists(_FakeRes([("Units\\HumanUnitStrings.txt", strings)], {}))["unit"]
        self.assertEqual([(r["id"], r["name"], r["description"]) for r in recs], [("hfoo", "Footman", "Basic unit")])

    def test_unit_stats_abilities_hero(self):
        def slk(rows):
            out = b"ID;P\r\n"
            for y, row in enumerate(rows, 1):
                for x, v in enumerate(row, 1):
                    if v != "":
                        out += b'C;X%d;Y%d;K"%s"\r\n' % (x, y, v.encode())
            return out + b"E\r\n"
        bal = slk([["unitBalanceID", "HP", "manaN", "def", "spd", "level", "STR", "AGI", "INT",
                    "STRplus", "AGIplus", "INTplus", "Primary"],
                   ["H000", "1200", "300", "5", "300", "5", "22", "13", "17", "2.7", "1.5", "1.8", "STR"],
                   ["hfoo", "420", "", "2", "270", "2", "", "", "", "", "", "", "_"],
                   ["Hodd", "500", "", "1", "", "", "", "", "", "", "", "", "_"],     # ID hoa, khong thuoc tinh
                   ["nmag", "300", "", "0", "", "", "10", "", "", "", "", "", "INT"]])  # ID thuong, co thuoc tinh
        wep = slk([["unitWeapID", "dmgplus1", "dice1", "sides1", "cool1", "rangeN1"],
                   ["H000", "24", "1", "11", "1.5", "100"], ["hfoo", "11", "1", "2", "1.35", "90"]])
        abl = slk([["unitAbilID", "abilList", "heroAbilList"],
                   ["H000", "A002,AInv", "A003,A004"], ["hfoo", "Adef,Zzzz", ""]])
        strings = (b"[H000]\nName=Hero One\n[hfoo]\nName=Footman\n[h001]\nName=Copy\n"
                   b"[Hodd]\nName=Odd\n[nmag]\nName=Mage\n")
        astr = b"[A002]\nName=The Wisp\n[A003]\nName=Overload\n[A004]\nName=Wisp Force\n[Adef]\nName=Defend\n"
        w3u = mkobj(2, "w3u", [("original", b"hfoo", None, [(b"uhpm", 0, 999, 0, 0), (b"ua1b", 0, 20, 0, 0)]),
                               ("custom", b"hfoo", b"h001", [(b"umvs", 0, 350, 0, 0)])])
        res = _FakeRes([("Units\\UnitBalance.slk", bal), ("Units\\UnitWeapons.slk", wep),
                        ("Units\\UnitAbilities.slk", abl), ("Units\\HumanUnitStrings.txt", strings),
                        ("Units\\HumanAbilityStrings.txt", astr)], {"w3u": od.parse_object_file(w3u, "w3u")})
        units = {r["id"]: r for r in wl.build_lists(res)["unit"]}
        h = units["H000"]
        self.assertTrue(h["hero"])
        self.assertEqual(h["abilities"], [("A002", "The Wisp"), ("AInv", "Inventory")])
        self.assertEqual(h["hero_abilities"], [("A003", "Overload"), ("A004", "Wisp Force")])
        blk = wl.unit_block(h)
        self.assertEqual(blk.split("\n")[:5], [
            "[H000] [HERO] Hero One",
            "  HP 1200 | Mana 300 | Giáp 5 | Dmg 25-35 | CD 1.5 | Range 100 | Speed 300",
            "  STR 22 (+2.7) | AGI 13 (+1.5) | INT 17 (+1.8) | Chính: STR",
            "  Ability: A002 The Wisp, AInv Inventory",
            "  Hero ability: A003 Overload, A004 Wisp Force"])
        f = units["hfoo"]
        self.assertFalse(f["hero"])
        self.assertEqual(wl.unit_block(f).split("\n")[1], "  HP 999 | Giáp 2 | Dmg 21-22 | CD 1.35 | Range 90 | Speed 270 | Lv 2")
        self.assertEqual(f["abilities"], [("Adef", "Defend"), ("Zzzz", "")])
        self.assertIn("Ability: Adef Defend, Zzzz", wl.unit_block(f))
        c = units["h001"]   # custom: ke thua tu hfoo + ghi de toc do
        self.assertEqual(wl.unit_stat_parts(c)[0], "HP 999 | Giáp 2 | Dmg 21-22 | CD 1.35 | Range 90 | Speed 350 | Lv 2")
        self.assertFalse(units["Hodd"]["hero"])
        self.assertFalse(units["nmag"]["hero"])
        self.assertEqual(res.list_stats["hero"]["by_id_only"], ["Hodd"])
        self.assertEqual(res.list_stats["hero"]["by_attr_only"], ["nmag"])
        csvt = wl.to_csv(list(units.values()))
        self.assertIn(",".join(wl.UNIT_CSV_COLS), csvt)
        self.assertIn("H000,Hero One,Có,1200,300,5,25-35,1.5,100,300,22 (+2.7),13 (+1.5),17 (+1.8),STR,"
                      "A002 The Wisp; AInv Inventory,\"A002,AInv\",A003 Overload; A004 Wisp Force,\"A003,A004\",", csvt)


class TestMergeSLK(unittest.TestCase):
    def test_merge(self):
        a = b'ID;P\r\nC;X1;Y1;K"unitID"\r\nC;X2;K"name"\r\nC;Y2;X1;K"h1"\r\nC;X2;K"A"\r\nE\r\n'
        b = (b'ID;P\r\nC;X1;Y1;K"unitBalanceID"\r\nC;X2;K"HP"\r\nC;X3;K"name"\r\n'
             b'C;Y2;X1;K"h1"\r\nC;X2;K5\r\nC;Y3;X1;K"h2"\r\nC;X2;K7\r\nE\r\n')
        h, rows = ex.merge_slks([("UnitData.slk", a), ("UnitBalance.slk", b)])
        self.assertEqual(h, ["unitID", "name", "HP", "name@UnitBalance"])
        self.assertEqual(rows, [["h1", "A", "5", ""], ["h2", "", "7", ""]])


class TestEndToEnd(unittest.TestCase):
    def test_synthetic_map(self):
        w3u = mkobj(2, "w3u", [("custom", b"hfoo", b"h000", [(b"unam", 3, "TRIGSTR_001", 0, 0)])])
        w3a = mkobj(2, "w3a", [("custom", b"AHhb", b"A000", [(b"anam", 3, "Spell", 0, 0),
                                                                (b"Hhb1", 1, 1.5, 1, 1)])])
        w3i = struct.pack("<III", 25, 1, 1) + b"TRIGSTR_002\0Auth\0Desc\0Rec\0" + bytes(50)
        files = [F("Scripts\\war3map.j", JASS, "zlib", encrypt=True, fix_key=True),
                 F("war3map.w3u", w3u, "zlib"), F("war3map.w3a", w3a, "pk", encrypt=True),
                 F("war3map.w3i", w3i, "bz2"),
                 F("war3map.wts", b"STRING 1\n{\nFootman X\n}\n\nSTRING 2\n{\nMy Map\n}\n", "zlib"),
                 F("war3mapSkin.txt", b"[hfoo]\nName=x\n", "none"),
                 F("Units\\UnitData.slk", b'ID;PWXL;N;E\r\nC;X1;Y1;K"unitID"\r\nC;X2;K"name"\r\n'
                                             b'C;Y2;X1;K"hfoo"\r\nC;X2;K"foot"\r\nE\r\n', "zlib"),
                 F("Units\\UnitBalance.slk", b'ID;PWXL;N;E\r\nC;X1;Y1;K"unitBalanceID"\r\nC;X2;K"HP"\r\n'
                                                b'C;Y2;X1;K"hfoo"\r\nC;X2;K420\r\nE\r\n', "zlib"),
                 F("Units\\HumanUnitStrings.txt", b"[hfoo]\nName=Footman\n", "none"),
                 F("war3map.w3e", b"W3E!" + bytes(64), "zlib")]
        raw = wrap_hm3w(build_mpq(files, sector_shift=1))
        with tempfile.TemporaryDirectory() as d:
            mp = os.path.join(d, "Test Map (1).w3x")
            open(mp, "wb").write(raw)
            res = ex.analyze(mp, output_root=os.path.join(d, "out"), log=None)
            self.assertEqual(res.script_name, "Scripts\\war3map.j")
            self.assertEqual(res.script_text.encode(), JASS)
            self.assertEqual(res.objects["w3u"]["custom"][0]["name"], "Footman X")
            self.assertEqual(res.w3i["name"], "My Map")
            od_ = res.output_dir
            # --- che do gon (mac dinh): chi script / unit / ability / item + summary
            def tree(root):   # bo qua 2 file sieu du lieu an cua tool (dau chu map + danh sach file da ghi, v4.25)
                return sorted(x for x in (os.path.relpath(os.path.join(dp, f), root).replace(os.sep, "/")
                                          for dp, _, fs in os.walk(root) for f in fs)
                              if x not in (".wc3_generated.json", ".wc3_map_source.json"))
            self.assertEqual(tree(od_), [
                "ability/abilities.csv", "ability/abilities.txt",
                "script/war3map.j", "summary.txt",
                "unit/units.csv", "unit/units.txt"])
            self.assertTrue(od_.endswith("Test Map _1__data"))
            self.assertEqual(open(os.path.join(od_, "script", "war3map.j"), "rb").read(), JASS)
            raw_csv = open(os.path.join(od_, "unit", "units.csv"), "rb").read()
            self.assertTrue(raw_csv.startswith(b"\xef\xbb\xbfid,name,hero,hp,"))
            units_csv = raw_csv.decode("utf-8-sig")
            self.assertIn("h000,Footman X,Không,", units_csv)      # custom, TRIGSTR da giai
            self.assertIn("hfoo,Footman,Không,", units_csv)        # tu *Strings.txt
            ab = open(os.path.join(od_, "ability", "abilities.txt"), encoding="utf-8").read()
            self.assertIn("[A000] Spell", ab)
            summ = open(os.path.join(od_, "summary.txt"), encoding="utf-8").read()
            self.assertIn("Unit", summ)
            self.assertEqual(sorted(res.lists), ["ability", "item", "unit"])
            # --- file cu do tool ghi bi xoa, nhung chi trong thu muc _data cua map nay;
            #     v4.25: file nguoi dung tu them (stale.txt) KHONG bi xoa
            os.makedirs(os.path.join(od_, "icons", "unit"), exist_ok=True)
            open(os.path.join(od_, "icons", "unit", "old.png"), "wb").close()   # gia lap file tool ghi lan truoc
            import json as _json
            _mf = os.path.join(od_, ".wc3_generated.json")
            _m = _json.load(open(_mf))
            _m["files"].append("icons/unit/old.png")
            _json.dump(_m, open(_mf, "w"))
            open(os.path.join(od_, "stale.txt"), "w").close()
            sibling = os.path.join(d, "out", "khac.txt")
            open(sibling, "w").close()
            res = ex.analyze(mp, output_root=os.path.join(d, "out"), log=None)
            self.assertFalse(os.path.exists(os.path.join(od_, "icons", "unit", "old.png")))
            self.assertFalse(os.path.isdir(os.path.join(od_, "icons")))
            self.assertTrue(os.path.exists(os.path.join(od_, "stale.txt")))
            self.assertTrue(os.path.exists(sibling))
            # --- che do day du
            res = ex.analyze(mp, output_root=os.path.join(d, "out"), log=None, extract_all=True)
            full = tree(od_)
            for rel in ("report.json", "report.txt", "raw/Scripts/war3map.j", "raw/war3map.wts",
                        "other/w3i.json", "other/wts.json", "other/slk/UnitData.slk.csv", "unit/units.csv",
                        "unit/chi_tiet/war3map.w3u", "unit/chi_tiet/units_objectdata.json",
                        "unit/chi_tiet/units_objectdata.txt", "unit/chi_tiet/units_slk.csv",
                        "unit/chi_tiet/units_strings.json", "ability/chi_tiet/war3map.w3a"):
                self.assertIn(rel, full)
            rep = json.load(open(os.path.join(od_, "report.json")))
            self.assertTrue(any(f["name"] == "war3map.w3a" and f["status"] == "ok" for f in rep["files"]))
            # CLI
            rc = ex.main([mp, "-o", os.path.join(d, "out2"), "-q"])
            self.assertEqual(rc, 0)

    def test_script_only_via_orphan_when_name_hidden(self):
        files = [F("war3map.w3i", struct.pack("<III", 25, 1, 1) + b"A\0B\0C\0D\0" + bytes(50), "zlib"),
                 F("hidden", JASS, "zlib", in_hash=False)]
        raw = wrap_hm3w(build_mpq(files))
        with tempfile.TemporaryDirectory() as d:
            mp = os.path.join(d, "m.w3x")
            open(mp, "wb").write(raw)
            res = ex.analyze(mp, output_root=d)
            self.assertIsNotNone(res.script_name)
            self.assertTrue(res.script_name.startswith("orphan_block"))
            self.assertEqual(res.script_text.encode(), JASS)

    def test_not_a_map(self):
        with tempfile.TemporaryDirectory() as d:
            mp = os.path.join(d, "bad.w3x")
            open(mp, "wb").write(os.urandom(2000))
            res = ex.analyze(mp, output_root=d)
            self.assertEqual(res.files, [])
            self.assertEqual(ex.main([mp, "-o", d, "-q"]), 1)


class TestGUI(unittest.TestCase):
    def test_gui_constructs(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception as e:  # khong co display / tkinter
            self.skipTest("khong co display/tkinter: %s" % e)
            return
        import wc3_rpg_analyzer_tk as g   # giao dien tkinter cu (du phong)
        app = g.AnalyzerGUI(root)
        root.update()
        # chay phan tich qua ham worker (dong bo) tren map gia lap
        files = [F("war3map.j", JASS, "zlib"), F("war3map.w3u", mkobj(2, "w3u", [("original", b"hfoo", None, [(b"uhpm", 0, 1, 0, 0)])]))]
        with tempfile.TemporaryDirectory() as d:
            mp = os.path.join(d, "g.w3x")
            open(mp, "wb").write(wrap_hm3w(build_mpq(files)))
            app.map_path = mp
            app.output_root = d
            app.running = True
            app._worker(mp)
            app._poll()
            root.update()
            self.assertIsNotNone(app.result)
            self.assertIn("function main", app.script_text.get("1.0", "end"))
            app.list_var.set("Unit")
            self.assertGreaterEqual(app.show_list(), 0)
            app.hero_only.set(True)
            self.assertEqual(app.show_list(), 0)
            n = app.do_search("main")
            self.assertGreater(n, 0)
            self.assertTrue(app.script_text.tag_ranges("hit"))
        root.destroy()


class TestQtGUI(unittest.TestCase):
    """Smoke test giao dien PySide6 (chay offscreen, khong can man hinh)."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            import wc3_qt_gui  # noqa: F401
        except Exception as e:
            raise unittest.SkipTest("khong co PySide6: %s" % e)

    def test_helpers(self):
        import wc3_qt_gui as q
        self.assertTrue(q.is_latin_plain("Mage Class"))
        self.assertFalse(q.is_latin_plain("Phân tích"))
        self.assertEqual(q.title_font_family("Kỹ năng"), q.F_LABEL)
        self.assertEqual(q.rawcode_hex("A05I"), "$41303549")
        self.assertIn('color:#FF3535', q.wc3_color_html("|cFFFF3535Red|r x"))
        self.assertEqual(q.initial_letter("Tier 1 - Mage Class"), "M")
        src = "function f takes nothing returns nothing\nif x then\nset a=1\nelse\nset a=2\nendif\nendfunction"
        out = q.jass_reindent(src).split("\n")
        self.assertEqual(len(out), 7)
        self.assertEqual(out[2], "        set a=1")
        self.assertEqual(out[3], "    else")
        self.assertEqual(out[6], "endfunction")

    def test_window_with_map(self):
        import wc3_qt_gui as q
        app = q.make_app()
        fams = q.load_fonts()
        for f in (q.F_LABEL, q.F_TITLE, q.F_BODY, q.F_MONO, q.F_SYM):
            self.assertIn(f, fams)
        win = q.MainWindow()
        win.show()
        app.processEvents()
        u_raw = [("original", b"hfoo", None, [(b"uhpm", 0, 1, 0, 0)])]
        files = [F("war3map.j", JASS + b"\n// 'A000' $41303030\n", "zlib"), F("war3map.w3u", mkobj(2, "w3u", u_raw))]
        with tempfile.TemporaryDirectory() as d:
            mp = os.path.join(d, "g.w3x")
            with open(mp, "wb") as fh:
                fh.write(wrap_hm3w(build_mpq(files)))
            win.output_root = d
            win.set_map(mp)
            res = ex.analyze(mp, output_root=d, log=lambda m: None)
            win._finish(res)
            app.processEvents()
            self.assertIs(win.result, res)
            self.assertIn("function main", win.script_tab.view.toPlainText())
            self.assertGreater(win.script_tab.search_for("main"), 0)
            self.assertIn("/", win.script_tab.info.text())
            # tim rawcode ca 2 dang ('A000' va $41303030)
            self.assertEqual(win.script_tab.search_for("'A000'|\\$41303030", regex=True), 2)
            self.assertTrue(win.tabs.tabText(0).startswith("Unit"))
            # du lieu gia lap: unit/ability/hero + nhay ability
            units = [{"id": "H000", "name": "Mage", "description": "", "hero": True,
                      "stats": {"hp": "100", "str": "5", "agi": "9", "int": "20", "primary": "INT"},
                      "abilities": [("AInv", "Inventory")], "hero_abilities": [("A000", "Bolt")]},
                     {"id": "h001", "name": "Lính", "description": "", "hero": False, "stats": {"hp": "50"},
                      "abilities": [], "hero_abilities": []}]
            abils = [{"id": "A000", "name": "Bolt", "description": "[+5] INT"}]
            ctx = dict(abil_by_id={"A000": abils[0]}, ability_users={"A000": [units[0]]},
                       script_refs=lambda rid: (1, rid), script_name="war3map.j")
            win.unit_tab.set_data(units, ctx)
            win.abil_tab.set_data(abils, ctx)
            self.assertEqual(win.unit_tab.model.rowCount(), 2)
            win.unit_tab.hero_btn.setChecked(True)
            self.assertEqual(win.unit_tab.model.rowCount(), 1)
            win.unit_tab.search.setText("khong-co")
            win.unit_tab.refilter()   # loc real-time co tre 60 ms
            self.assertEqual(win.unit_tab.model.rowCount(), 0)
            self.assertTrue(win.unit_tab.select_id("h001"))   # tu bo loc de hien unit
            self.assertEqual(win.unit_tab.current()["id"], "h001")
            win.unit_tab.select_id("H000")
            chips = [c for c in win.unit_tab.findChildren(q.Chip)]
            self.assertTrue(any(c.rid == "A000" for c in chips))
            next(c for c in chips if c.rid == "A000").clicked.emit("A000")
            self.assertEqual(win.tabs.currentIndex(), win.TAB_ABIL)
            self.assertEqual(win.abil_tab.current()["id"], "A000")
            img = win.grab()
            self.assertGreater(img.width(), 800)
        win.close()


class TestQtIcons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            import wc3_qt_gui
            import PIL  # noqa: F401
        except Exception as e:
            raise unittest.SkipTest("khong co PySide6/Pillow: %s" % e)
        cls.g = wc3_qt_gui
        cls.app = wc3_qt_gui.make_app()

    def test_provider(self):
        g = self.g
        prov = g.IconProvider()
        red = _blp1_pal(4, 4, [0] * 16, [(0, 0, 255, 0)])
        prov.set_map({"a\\red.blp": red, "a\\bad.blp": b"BLP1" + bytes(300)})
        pm = prov.pixmap("A/Red.blp", 34)
        self.assertIsNotNone(pm)
        self.assertEqual((pm.width(), pm.height()), (34, 34))
        self.assertIs(prov.pixmap("a\\red.blp", 34), pm)              # cache
        self.assertEqual(prov.pixmap("a\\red.blp", 34).toImage().pixelColor(3, 3).red(), 255)
        self.assertIsNone(prov.pixmap("a\\bad.blp", 34))               # loi giai ma -> chu cai
        self.assertEqual(prov.source("a\\red.blp"), "map")
        self.assertEqual(prov.source("x\\none.blp"), "missing")
        self.assertIsNone(prov.source(""))
        self.assertEqual(prov.decoded, 1)

    def test_no_game_folder_button_and_bundled_source(self):
        g = self.g
        win = g.MainWindow()
        try:
            self.assertFalse(hasattr(win, "game_btn"))
            self.assertFalse(any("WC3" in b.text() for b in win.findChildren(g.QPushButton)))
        finally:
            win.close()
        with tempfile.TemporaryDirectory() as d:
            wb.reset(TestBuiltin._mini_pack(None, d))
            try:
                prov = g.IconProvider()
                self.assertEqual(prov.source("ReplaceableTextures\\CommandButtons\\BTNFoo.tga"), "bundled")
                self.assertIsNotNone(prov.pixmap("ReplaceableTextures\\CommandButtons\\BTNFoo.tga", 34))
                self.assertEqual(prov.source("ReplaceableTextures\\CommandButtons\\BTNNope.blp"), "missing")
            finally:
                wb.disable()


class TestBuiltin(unittest.TestCase):
    """Goi icon + du lieu goc dong goc san (assets/wc3_builtin.zip)."""

    def tearDown(self):
        wb.disable()

    def _mini_pack(self, d):
        import io
        import zipfile
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (64, 64), (200, 20, 20)).save(buf, "JPEG", quality=95)
        zp = os.path.join(d, "mini.zip")
        with zipfile.ZipFile(zp, "w") as z:
            z.writestr("icons/commandbuttons/btnfoo.jpg", buf.getvalue())
            z.writestr("data/Units/HumanUnitStrings.txt", "[hfoo]\nName=Stock Footman\nUbertip=From stock\n")
            z.writestr("data/Units/HumanUnitFunc.txt", "[hfoo]\nArt=ReplaceableTextures\\CommandButtons\\BTNFoo.tga\n")
            z.writestr("data/Units/NeutralAbilityStrings.txt", "[Abdl]\nName=Blight Dispel Large\n")
            z.writestr("data/Units/UnitBalance.slk", 'ID;PWXL;N;E\r\nC;X1;Y1;K"unitBalanceID"\r\nC;X2;K"HP"\r\n'
                       'C;Y2;X1;K"hfoo"\r\nC;X2;K420\r\nE\r\n')
        return zp

    def test_lookup_keys_and_decode(self):
        self.assertEqual(wb.icon_key("ReplaceableTextures\\CommandButtons\\BTNFoo.tga"), "icons/commandbuttons/btnfoo.jpg")
        self.assertEqual(wb.icon_key("replaceabletextures/passivebuttons/PASBTNx.blp"), "icons/passivebuttons/pasbtnx.jpg")
        self.assertIsNone(wb.icon_key("war3mapImported\\BTNFoo.blp"))
        with tempfile.TemporaryDirectory() as d:
            wb.reset(self._mini_pack(d))
            self.assertTrue(wb.available())
            self.assertTrue(wb.has_icon("ReplaceableTextures\\CommandButtons\\BTNFoo.blp"))
            self.assertFalse(wb.has_icon("ReplaceableTextures\\CommandButtons\\BTNNope.blp"))
            src, data = wi.resolve("ReplaceableTextures\\CommandButtons\\BTNFoo.tga", {})
            self.assertEqual(src, "bundled")
            r, g, b, a = wi.decode_icon(data).getpixel((10, 10))
            self.assertTrue(r > 170 and g < 60 and b < 60)
            # map uu tien hon goi
            self.assertEqual(wi.resolve("ReplaceableTextures\\CommandButtons\\BTNFoo.blp",
                                        {"replaceabletextures\\commandbuttons\\btnfoo.blp": b"x"})[0], "map")
            self.assertEqual(wb.stock_record("unit", "hfoo")["name"], "Stock Footman")
            self.assertEqual(wb.stock_record("ability", "Abdl")["name"], "Blight Dispel Large")
            self.assertEqual(wb.stock_unit_rows()["hfoo"]["HP"], "420")

    def test_no_pack_is_harmless(self):
        wb.disable()
        self.assertFalse(wb.available())
        self.assertIsNone(wb.icon_bytes("ReplaceableTextures\\CommandButtons\\BTNFoo.blp"))
        self.assertEqual(wb.stock_records("unit"), {})
        self.assertEqual(wi.resolve("x.blp", {})[0], None)

    def test_map_uses_stock_as_base_layer(self):
        w3u = mkobj(2, "w3u", [("custom", b"hfoo", b"h000", [(b"uhpm", 1, 999, 0, 0)]),
                               ("custom", b"hfoo", b"h001", [])])
        files = [F("war3map.j", JASS, "zlib"), F("war3map.w3u", w3u, "zlib"),
                 F("Units\\HumanUnitStrings.txt", b"[hpea]\nName=Peasant Map\nArt=BTNMine.blp\n", "none"),
                 F("war3mapImported\\BTNMine.blp", _blp1_pal(4, 4, [0] * 16, [(0, 0, 255, 0)]), "zlib")]
        with tempfile.TemporaryDirectory() as d:
            mp = os.path.join(d, "stock.w3x")
            open(mp, "wb").write(build_mpq(files))
            wb.reset(self._mini_pack(d))
            res = ex.analyze(mp, output_root=os.path.join(d, "out"), log=None, extract_all=True)
            by = {r["id"]: r for r in res.lists["unit"]}
            self.assertEqual(by["hpea"]["name"], "Peasant Map")                  # map co ten rieng
            self.assertEqual(by["h000"]["name"], "Stock Footman")               # custom ke thua tu object goc cua game
            self.assertTrue(by["h000"]["icon"].lower().endswith("btnfoo.tga"))
            self.assertEqual(float(by["h000"]["stats"]["hp"]), 999.0)           # object data de len
            self.assertEqual(str(by["h001"]["stats"]["hp"]), "420")             # chi so tu SLK goc
            self.assertNotIn("hfoo", by)                                        # khong day object goc khong dung vao danh sach
            ist = res.list_stats["icons"]
            self.assertEqual((ist["in_map"], ist["bundled"], ist["unresolved"]), (1, 2, 0))
            self.assertTrue(os.path.isfile(os.path.join(res.output_dir, "icons", "unit", "h000.png")))
            self.assertTrue(os.path.isfile(os.path.join(res.output_dir, "icons", "unit", "hpea.png")))

    def test_real_pack_if_present(self):
        p = os.path.join(os.path.dirname(HERE), "assets", wb.PACK_NAME)
        if not os.path.isfile(p):
            self.skipTest("chua co assets/wc3_builtin.zip")
        wb.reset(p)
        self.assertGreater(wb.icon_count(), 1000)
        self.assertEqual(wb.stock_record("ability", "Amic")["name"], "Call To Arms")
        for oid in ("Abdl", "Abds", "Argl"):
            self.assertTrue(wb.stock_record("ability", oid)["name"])
        self.assertTrue(wb.has_icon("ReplaceableTextures\\CommandButtons\\BTNCastle.tga"))
        im = wi.decode_icon(wb.icon_bytes("ReplaceableTextures\\CommandButtons\\BTNCastle.blp"))
        self.assertEqual(im.size, (64, 64))
        self.assertIn("hfoo", wb.stock_unit_rows())


# ------------------------------------------------------------------ icon (BLP tu tao)
def _blp1_pal(w, h, idx, pal_bgra, alpha=None):
    alpha_bits = 8 if alpha is not None else 0
    hdr = b"BLP1" + struct.pack("<6I", 1, alpha_bits, w, h, 4 if alpha is not None else 5, 0)
    pal = b"".join(bytes(c) for c in pal_bgra).ljust(1024, b"\0")
    off = 156 + 1024
    body = bytes(idx) + (bytes(alpha) if alpha is not None else b"")
    return hdr + struct.pack("<16I", off, *[0] * 15) + struct.pack("<16I", len(body), *[0] * 15) + pal + body


def _blp1_jpeg(rgba_img):
    """JPEG 4 kenh luu 255-BGRA (nhu file BLP that) -> BLP1."""
    import io
    from PIL import Image, ImageChops
    r, g, b, a = rgba_img.split()
    cmyk = Image.merge("CMYK", [ImageChops.invert(x) for x in (b, g, r, a)])
    buf = io.BytesIO()
    cmyk.save(buf, "JPEG", quality=100, subsampling=0)
    jpg = buf.getvalue()
    w, h = rgba_img.size
    hdr = b"BLP1" + struct.pack("<6I", 0, 8, w, h, 4, 0)
    head_len = 0
    off = 160
    return hdr + struct.pack("<16I", off, *[0] * 15) + struct.pack("<16I", len(jpg), *[0] * 15) + \
        struct.pack("<I", head_len) + jpg


def _blp2(w, h, enc, payload, alpha_depth=0, aenc=0, pal=b""):
    hdr = b"BLP2" + struct.pack("<IBBBB", 1, enc, alpha_depth, aenc, 0) + struct.pack("<II", w, h)
    off = 148 + 1024
    return hdr + struct.pack("<16I", off, *[0] * 15) + struct.pack("<16I", len(payload), *[0] * 15) + \
        pal.ljust(1024, b"\0") + payload


class TestIcons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import PIL  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("khong co Pillow")
        import wc3_icons
        cls.wi = wc3_icons

    def test_blp1_palettized_alpha(self):
        pal = [(0, 0, 255, 0), (0, 255, 0, 0), (255, 0, 0, 0)]           # BGRA: do, xanh la, xanh duong
        data = _blp1_pal(2, 2, [0, 1, 2, 0], pal, alpha=[255, 128, 0, 255])
        im = self.wi.decode_icon(data)
        self.assertEqual(im.mode, "RGBA")
        self.assertEqual([im.getpixel((i % 2, i // 2)) for i in range(4)], [(255, 0, 0, 255), (0, 255, 0, 128), (0, 0, 255, 0), (255, 0, 0, 255)])

    def test_blp1_palettized_no_alpha(self):
        data = _blp1_pal(1, 2, [1, 0], [(10, 20, 30, 0), (40, 50, 60, 0)])
        self.assertEqual([self.wi.decode_icon(data).getpixel((0, y)) for y in range(2)], [(60, 50, 40, 255), (30, 20, 10, 255)])

    def test_blp1_jpeg_colors(self):
        from PIL import Image
        src = Image.new("RGBA", (16, 16), (200, 30, 40, 255))
        for x in range(8, 16):
            for y in range(16):
                src.putpixel((x, y), (20, 60, 220, 255))
        im = self.wi.decode_icon(_blp1_jpeg(src))
        self.assertEqual(im.size, (16, 16))
        for (x, y), want in (((2, 8), (200, 30, 40, 255)), ((13, 8), (20, 60, 220, 255))):
            got = im.getpixel((x, y))
            self.assertTrue(all(abs(a - b) <= 8 for a, b in zip(got, want)), (got, want))

    def test_blp2_raw_bgra_and_dxt1(self):
        im = self.wi.decode_icon(_blp2(1, 1, 3, bytes([10, 20, 30, 40])))
        self.assertEqual(im.getpixel((0, 0)), (30, 20, 10, 40))
        # DXT1 4x4 do thuan: color0 = color1 = 0xF800, chi so 0
        blk = struct.pack("<HHI", 0xF800, 0xF800, 0)
        im = self.wi.decode_icon(_blp2(4, 4, 2, blk, alpha_depth=0, aenc=0))
        r, g, b, a = im.getpixel((1, 1))
        self.assertGreater(r, 240)
        self.assertLess(g + b, 10)

    def test_bad_data(self):
        with self.assertRaises(self.wi.IconDecodeError):
            self.wi.decode_icon(b"BLP1" + bytes(200))
        with self.assertRaises(self.wi.IconDecodeError):
            self.wi.decode_icon(b"xx")

    def test_candidates_and_clean(self):
        c = self.wi.candidates("ReplaceableTextures/CommandButtons/BTNFoo.blp")
        self.assertEqual(c, ["ReplaceableTextures\\CommandButtons\\BTNFoo.blp",
                             "ReplaceableTextures\\CommandButtons\\BTNFoo.dds"])
        c = self.wi.candidates("BTNBar")
        self.assertIn("BTNBar.blp", c)
        self.assertIn("war3mapImported\\BTNBar.blp", c)
        self.assertIn("BTNx.blp", self.wi.candidates("war3mapImported\\BTNx.blp"))
        self.assertEqual(wl.clean_art('"A\\b.blp",C\\d.blp'), "A\\b.blp")
        self.assertEqual(wl.clean_art("_"), "")

    def test_config_and_game_dir(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.wi.detect_game_dir(d)[0], None)
            open(os.path.join(d, ".build.info"), "w").close()
            gi = self.wi.GameIcons(d)
            self.assertEqual(gi.kind, "casc")
            self.assertFalse(gi.ok)
            self.assertIn("CASC", gi.error)
            blp = _blp1_pal(1, 1, [0], [(0, 0, 255, 0)])
            g2 = os.path.join(d, "game")
            os.makedirs(g2)
            open(os.path.join(g2, "War3Patch.mpq"), "wb").write(
                build_mpq([F("ReplaceableTextures\\CommandButtons\\BTNGame.blp", blp, "zlib")]))
            gi = self.wi.GameIcons(g2)
            self.assertEqual(gi.kind, "mpq")
            self.assertTrue(gi.ok)
            self.assertEqual(gi.get("ReplaceableTextures/CommandButtons/BTNGame.blp"), blp)
            self.assertIsNone(gi.get("ReplaceableTextures\\CommandButtons\\BTNNope.blp"))
            gi.close()
            # thu muc giai nen (loose)
            g3 = os.path.join(d, "loose", "ReplaceableTextures", "CommandButtons")
            os.makedirs(g3)
            open(os.path.join(g3, "BTNLoose.blp"), "wb").write(blp)
            gi = self.wi.GameIcons(os.path.join(d, "loose"))
            self.assertEqual(gi.kind, "loose")
            self.assertEqual(gi.get("ReplaceableTextures\\CommandButtons\\BTNLoose.blp"), blp)
            # config
            old = self.wi.app_dir
            self.wi.app_dir = lambda: d
            try:
                self.assertEqual(self.wi.load_config(), {})
                self.wi.save_config({"wc3_dir": g2})
                self.assertEqual(self.wi.load_config()["wc3_dir"], g2)
                open(self.wi.config_path(), "w").write("{hong")
                self.assertEqual(self.wi.load_config(), {})
            finally:
                self.wi.app_dir = old

    def test_map_icons_end_to_end(self):
        red = _blp1_pal(4, 4, [0] * 16, [(0, 0, 255, 0)])
        blue = _blp1_pal(4, 4, [0] * 16, [(255, 0, 0, 0)])
        txt = (b"[hfoo]\nName=Footman\nArt=ReplaceableTextures\\CommandButtons\\BTNFootman.blp\n"
               b"[hkni]\nName=Knight\nArt=ReplaceableTextures\\CommandButtons\\BTNKnight.blp\n"
               b"[hpea]\nName=Peasant\n")
        files = [F("war3map.j", JASS, "zlib"),
                 F("Units\\HumanUnitStrings.txt", txt, "none"),
                 F("Units\\ItemStrings.txt", b"[I000]\nName=Orb\nArt=war3mapImported\\BTNOrb.blp\n", "none"),
                 F("ReplaceableTextures\\CommandButtons\\BTNFootman.blp", red, "zlib"),
                 F("war3mapImported\\BTNOrb.blp", blue, "zlib")]
        with tempfile.TemporaryDirectory() as d:
            mp = os.path.join(d, "icons.w3x")
            open(mp, "wb").write(build_mpq(files))
            game = os.path.join(d, "War3")
            os.makedirs(game)
            open(os.path.join(game, "War3.mpq"), "wb").write(
                build_mpq([F("ReplaceableTextures\\CommandButtons\\BTNKnight.blp", blue, "zlib")]))
            res = ex.analyze(mp, output_root=os.path.join(d, "out"), log=None)
            st = res.list_stats["icons"]
            self.assertEqual((st["in_map"], st["builtin"]), (2, 1))
            self.assertNotIn("builtin_found", st)
            units_csv = open(os.path.join(res.output_dir, "unit", "units.csv"), encoding="utf-8-sig").read()
            self.assertTrue(units_csv.splitlines()[0].endswith(",icon"))
            self.assertIn("ReplaceableTextures\\CommandButtons\\BTNFootman.blp", units_csv)
            self.assertFalse(os.path.exists(os.path.join(res.output_dir, "icons")))   # che do gon: khong xuat
            # day du + thu muc game
            res = ex.analyze(mp, output_root=os.path.join(d, "out"), log=None, extract_all=True, game_dir=game)
            self.assertEqual(res.list_stats["icons"]["builtin_found"], 1)
            ic = os.path.join(res.output_dir, "icons")
            self.assertEqual(sorted(os.listdir(os.path.join(ic, "unit"))), ["hfoo.png", "hkni.png"])
            self.assertEqual(os.listdir(os.path.join(ic, "item")), ["I000.png"])
            from PIL import Image
            with Image.open(os.path.join(ic, "unit", "hfoo.png")) as im:
                self.assertEqual(im.size, (64, 64))
                self.assertEqual(im.convert("RGBA").getpixel((5, 5)), (255, 0, 0, 255))
            summ = open(os.path.join(res.output_dir, "summary.txt"), encoding="utf-8").read()
            self.assertIn("icons/<unit|item|ability>/<id>.png  (3 file PNG", summ)


if __name__ == "__main__":
    unittest.main(verbosity=2)
