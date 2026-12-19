# -*- coding: utf-8 -*-
"""v4.21g: map "Lua host" (war3map.j chi la host goi exec-lua, logic nam trong block Lua khong ten, khong co listfile,
vd 189565 幻想风华录) -> cac block Lua lien quan item duoc dua vao Ghep do / Quet AI."""
import os
import struct
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
os.environ.setdefault("WC3TR_HOME", tempfile.mkdtemp(prefix="wc3craft_home_"))

import wc3_extract as ex          # noqa: E402
import wc3_craft as C             # noqa: E402
import wc3_craft_ai as A          # noqa: E402
import wc3_lua                    # noqa: E402
from mpq_builder import F, build_mpq, wrap_hm3w   # noqa: E402

HOST_J = (b"// Full Lua v1: platform host, callback adapters only.\r\nglobals\r\ninteger X=0\r\nendglobals\r\n"
          b"function main takes nothing returns nothing\r\n call AbilityId(\"exec-lua:plugin_main\")\r\nendfunction\r\n"
          b"function config takes nothing returns nothing\r\n call SetPlayers(1)\r\nendfunction\r\n")
PLUGIN = b"local loader = require 'loader'\nloader.boot()\n"
LOADER = b"-- custom loader by hash\nlocal M = {}\nfunction M.boot() end\nreturn M\n"
CRAFT_MOD = ("-- forge module\nreturn {\n recipes = {\n  {out='I003', mats={'I001','I002'}}, -- 合成\n },\n"
             " combine = function(u) RemoveItem(x) UnitAddItem(u, 'I003') end,\n}\n").encode()
NOISE = b"-- ui helper\nlocal t = {}\nfunction t.draw() return 1 end\nreturn t\n"
BYTECODE = b"\x1bLuaS\x00" + b"\x19\x93" * 40


def _w3i():
    return struct.pack("<III", 25, 1, 1) + b"A\0B\0C\0D\0" + bytes(50)


def _map(files):
    d = tempfile.mkdtemp()
    mp = os.path.join(d, "m.w3x")
    open(mp, "wb").write(wrap_hm3w(build_mpq(files)))
    return mp, d


class TestLuaHost421g(unittest.TestCase):
    def test_detection(self):
        self.assertTrue(wc3_lua.looks_like_lua(CRAFT_MOD))
        self.assertTrue(wc3_lua.looks_like_lua(b"local a = 1\nreturn a\n" * 2))
        self.assertFalse(wc3_lua.looks_like_lua(BYTECODE))
        self.assertFalse(wc3_lua.looks_like_lua(HOST_J))
        self.assertFalse(wc3_lua.looks_like_lua(b"-- x\x00\x01\x02 binary" * 4))
        self.assertTrue(wc3_lua.is_lua_host(HOST_J.decode()))
        self.assertFalse(wc3_lua.is_lua_host("function main takes nothing returns nothing\nendfunction"))

    def test_unnamed_lua_reaches_craft_and_ai(self):
        files = [F("war3map.w3i", _w3i(), "zlib"), F("war3map.j", HOST_J, "zlib"),
                 F("plugin_main.lua", PLUGIN, "zlib"),
                 F("o1", LOADER, "zlib", in_hash=False), F("o2", CRAFT_MOD, "zlib", in_hash=False),
                 F("o3", NOISE, "zlib", in_hash=False), F("o4", BYTECODE, "zlib", in_hash=False)]
        mp, d = _map(files)
        res = ex.analyze(mp, output_root=d)
        self.assertEqual(res.script_name, "war3map.j")
        db = C.build(res, None, log=lambda m: None)
        srcs = list(db.lua_files.values())
        self.assertTrue(any("UnitAddItem(u, 'I003')" in s for s in srcs), list(db.lua_files))
        self.assertFalse(any(s == NOISE.decode() for s in srcs))      # khong lien quan item -> bo
        self.assertTrue(any(k.startswith("orphan_block") for k in db.lua_files))
        reqs = A.build_requests(db, "all")
        self.assertTrue(any("I003" in str(r) for r in reqs))

    def test_plain_jass_map_not_scanned(self):
        j = (b"function main takes nothing returns nothing\r\n call SetPlayers(1)\r\nendfunction\r\n"
             b"function config takes nothing returns nothing\r\nendfunction\r\n")
        files = [F("war3map.w3i", _w3i(), "zlib"), F("war3map.j", j, "zlib"),
                 F("o2", CRAFT_MOD, "zlib", in_hash=False)]
        mp, d = _map(files)
        res = ex.analyze(mp, output_root=d)
        db = C.build(res, None, log=lambda m: None)
        self.assertEqual(db.lua_files, {})

    def test_per_file_cap(self):
        class DB:
            items = {}
        big = "\n".join("function f%d() -- 合成 craft combine\n  RemoveItem(x)\nend" % i for i in range(3000))
        DB.lua_files = {"orphan_block1.lua": big, "orphan_block2.lua": "-- 合成\nfunction g() RemoveItem(y) end\n"}
        out = A.lua_request_chunks(DB)
        fns = [c["fn"] for c in out]
        self.assertLessEqual(fns.count("orphan_block1.lua"), A.ORPH_PER_FILE)
        self.assertIn("orphan_block2.lua", fns)


class _DB:
    def __init__(self, ids):
        self.items = {i: {"kind": "item"} for i in ids}

    def name(self, i):
        return i


class TestEvidenceId421g(unittest.TestCase):
    """bang tooltip Lua ghi 《I03Z》+《I02Q》=《I041》 (khong nhay) -> ID that nam nguyen the trong evidence nguyen van -> chap nhan"""
    TEXT = "-- file orphan_block1.lua\n{1,\"x\",\"《I03Z》+《I02Q》=《I041》，合成后继承\"}\n"

    def _raw(self, **kw):
        d = {"result": {"id": "I041", "name": "", "qty": 1},
             "ingredients": [{"id": "I03Z", "name": "", "qty": 1}, {"id": "I02Q", "name": "", "qty": 1}],
             "evidence": "《I03Z》+《I02Q》=《I041》，合成后继承", "where": {"function": "orphan_block1.lua"}, "confidence": 0.9}
        d.update(kw)
        return d

    def _go(self, raw, text=None):
        req = dict(text=text or self.TEXT, names={}, id="l1", kind="lua")
        return A.validate(raw, req, _DB(["I041", "I03Z", "I02Q", "I02R"]))

    def test_accepts_id_in_verbatim_evidence(self):
        rec, why = self._go(self._raw())
        self.assertEqual(why, [], why)
        self.assertEqual(rec["result"], "I041")

    def test_rejects_id_not_in_evidence(self):
        rec, why = self._go(self._raw(ingredients=[{"id": "I02R", "name": "", "qty": 1}]))
        self.assertIsNone(rec)
        self.assertTrue(any("đoạn đã gửi" in w for w in why), why)

    def test_rejects_id_as_substring(self):
        rec, why = self._go(self._raw(result={"id": "I041", "name": "", "qty": 1}), text=self.TEXT.replace("I041", "XI0419"))
        self.assertIsNone(rec)


if __name__ == "__main__":
    unittest.main()
