# -*- coding: utf-8 -*-
"""v4.12: map KKWE / DZ 1.27 (khong co (listfile), war3map.j la stub 136 byte, script that + Lua nam trong block mo coi):
chon dung script chinh trong cac block mo coi; file Lua khong ten duoc dua vao Ghep do (Quet AI)."""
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
from mpq_builder import F, build_mpq, wrap_hm3w   # noqa: E402

STUB = b"\n// *** GENERATED WITH KKWE DO NOT EDIT ***\n// Generator Version: 2.0.0.0\r\n// by Jai\r\n"
LEAK = ("--[=[ leak detector ]=]\nlocal jass = require 'jass.common'\nlocal dbg = require 'jass.debug'\n"
        "local function check() return 1 end\nfunction Leak()\n  print(check())\nend\n").encode()
MAIN_J = (b"globals\r\ninteger array W\r\nendglobals\r\n"
          b"function config takes nothing returns nothing\r\n call SetPlayers(1)\r\nendfunction\r\n"
          b"function main takes nothing returns nothing\r\n call ExecuteFunc(\"x\")\r\nendfunction\r\n")
CRAFT_LUA = ("local jass = require 'jass.common'\n"
             "-- 合成: 'I001' + 'I002' -> 'I003'\n"
             "function combine(u)\n  if jass.UnitHasItemOfTypeBJ(u, 'I001') then jass.RemoveItem(it) end\nend\n").encode()


def _w3i():
    return struct.pack("<III", 25, 1, 1) + b"A\0B\0C\0D\0" + bytes(50)


def _map(files):
    d = tempfile.mkdtemp()
    mp = os.path.join(d, "m.w3x")
    open(mp, "wb").write(wrap_hm3w(build_mpq(files)))
    return mp, d


class TestOrphanScriptPick412(unittest.TestCase):
    def test_rank_prefers_jass_main_over_lua(self):
        r = ex._orphan_script_rank
        self.assertGreater(r("war3map.j", MAIN_J), r("war3map.lua", LEAK))
        self.assertGreater(r("war3map.j", MAIN_J), r("war3map.j", b"function foo takes nothing returns nothing\nendfunction" * 50))

    def test_kkwe_stub_picks_real_orphan_jass(self):
        files = [F("war3map.w3i", _w3i(), "zlib"), F("war3map.j", STUB, "zlib"),
                 F("o1", LEAK, "zlib", in_hash=False), F("o2", MAIN_J, "zlib", in_hash=False),
                 F("o3", CRAFT_LUA, "zlib", in_hash=False)]
        mp, d = _map(files)
        res = ex.analyze(mp, output_root=d)
        self.assertTrue(res.script_name.startswith("orphan_block"), res.script_name)
        self.assertTrue(res.script_name.endswith("war3map.j"), res.script_name)
        self.assertEqual(res.script_text.encode(), MAIN_J)

    def test_only_lua_candidates_still_works(self):
        files = [F("war3map.w3i", _w3i(), "zlib"), F("o1", LEAK, "zlib", in_hash=False)]
        mp, d = _map(files)
        res = ex.analyze(mp, output_root=d)
        self.assertTrue(res.script_name.endswith("war3map.lua"))

    def test_orphan_lua_goes_to_craft_lua_files(self):
        files = [F("war3map.w3i", _w3i(), "zlib"), F("war3map.j", STUB, "zlib"),
                 F("o2", MAIN_J, "zlib", in_hash=False), F("o3", CRAFT_LUA, "zlib", in_hash=False),
                 F("o1", LEAK, "zlib", in_hash=False)]
        mp, d = _map(files)
        res = ex.analyze(mp, output_root=d)
        db = C.build(res, None, log=lambda m: None)
        srcs = list(db.lua_files.values())
        self.assertTrue(any("UnitHasItemOfTypeBJ" in s for s in srcs), srcs)
        import wc3_craft_ai as A
        reqs = A.build_requests(db, "all")
        self.assertTrue(any("I001" in str(r) for r in reqs))

    def test_jass_map_without_orphans_unchanged(self):
        files = [F("war3map.w3i", _w3i(), "zlib"), F("war3map.j", MAIN_J, "zlib")]
        mp, d = _map(files)
        res = ex.analyze(mp, output_root=d)
        self.assertEqual(res.script_name, "war3map.j")
        db = C.build(res, None, log=lambda m: None)
        self.assertEqual(db.lua_files, {})


if __name__ == "__main__":
    unittest.main()


class _FakeDB:
    def __init__(self, names):
        self.items = {i: {"kind": "item"} for i in names}
        self._n = names

    def name(self, i):
        return self._n.get(i, i)


class TestValidatorByName412(unittest.TestCase):
    """map Lua: ID khong co trong ma, chi co ten trong tooltip -> chap nhan khi ID co that + ten khop duy nhat + ten co trong doan"""
    TEXT = "-- tooltip\nmt.x = '每集齐20个共鸣碎片可在基地NPC铁匠合成完整的共鸣石'\n"
    NAMES = {"w192": "共鸣碎片", "w193": "共鸣石", "w300": "共鸣石2", "w400": "龙牙", "w401": "龙牙"}

    def _go(self, raw, text=None):
        import wc3_craft_ai as CA
        req = dict(text=text or self.TEXT, names={}, id="x1", kind="lua")
        return CA.validate(raw, req, _FakeDB(self.NAMES))

    def _raw(self, **kw):
        d = {"result": {"id": "w193", "name": "共鸣石", "qty": 1},
             "ingredients": [{"id": "w192", "name": "共鸣碎片", "qty": 20}],
             "evidence": "每集齐20个共鸣碎片可在基地NPC铁匠合成完整的共鸣石", "where": {"function": ""}, "confidence": 0.8}
        d.update(kw)
        return d

    def test_accepts_real_id_with_matching_name(self):
        rec, why = self._go(self._raw())
        self.assertEqual(why, [], why)
        self.assertEqual(rec["result"], "w193")
        self.assertEqual(rec["ingredients"][0]["id"], "w192")

    def test_rejects_wrong_name_for_id(self):
        rec, why = self._go(self._raw(ingredients=[{"id": "w192", "name": "共鸣石", "qty": 20}]))
        self.assertIsNone(rec)
        self.assertTrue(any("đoạn đã gửi" in w for w in why), why)

    def test_rejects_name_not_in_chunk(self):
        rec, why = self._go(self._raw(), text="-- khong lien quan\nmt.y = '别的文字 共鸣石'\n")
        self.assertIsNone(rec)          # 共鸣碎片 khong xuat hien trong doan

    def test_rejects_duplicate_names_and_unknown_id(self):
        t = self.TEXT + "龙牙"
        rec, why = self._go(self._raw(ingredients=[{"id": "w400", "name": "龙牙", "qty": 1}]), text=t)
        self.assertIsNone(rec)          # 2 id cung ten -> khong chac chan
        rec, why = self._go(self._raw(ingredients=[{"id": "w999", "name": "共鸣碎片", "qty": 1}]))
        self.assertIsNone(rec)
        self.assertTrue(any("không có trong map" in w for w in why))


class TestGrokJsonParse412(unittest.TestCase):
    def test_json_with_braces_in_trailing_reasoning(self):
        from wc3tr import llm
        t = '{"1": "Kiếm", "2": "Giày"}\n\n说明：格式 {id: text} 保持一致 {x}'
        self.assertEqual(llm.parse_json_obj(t), {"1": "Kiếm", "2": "Giày"})

    def test_json_after_reasoning_with_braces(self):
        from wc3tr import llm
        t = 'Plan: output {"id": ...} only.\n{"1": "A", "2": "B", "3": "C"}'
        self.assertEqual(llm.parse_json_obj(t), {"1": "A", "2": "B", "3": "C"})

    def test_garbage_is_none(self):
        from wc3tr import llm
        self.assertIsNone(llm.parse_json_obj('không có json {abc'))

    def test_cli_prefers_text_when_result_not_json(self):
        import json as _j, subprocess, types
        from unittest import mock
        from wc3tr import llm
        out = _j.dumps({"type": "result", "is_error": False, "result": "已明确颜色代码规则。",
                        "text": '{"1": "Kiếm"}\n已明确颜色代码规则。', "usage": {}})
        cfg = dict(model='grok-4.7', max_retries=0, timeout=10, grok_bin='/bin/true')
        c = llm.Client(cfg, llm.Usage(0, 0), lambda m: None)
        with mock.patch.object(llm, 'grok_exe', lambda cfg: '/bin/true'), \
             mock.patch.object(subprocess, 'run', lambda *a, **k: types.SimpleNamespace(stdout=out, stderr='', returncode=0)):
            r = c.chat_grok_cli([{'role': 'system', 'content': 's'}, {'role': 'user', 'content': 'u'}])
        self.assertEqual(llm.parse_json_obj(r), {"1": "Kiếm"})


class TestBreakSpaces412(unittest.TestCase):
    def test_removes_space_after_break(self):
        from wc3tr.textfmt import fix_break_spaces, fix_whitespace
        src = '|cff99ccff护甲+40|r|n|cff99cc00等级：E|r|n|n|r野区'
        dst = '|cff99ccffGiáp +40|r|n |cff99cc00Cấp: E|r|n|n|r Áo'
        self.assertEqual(fix_break_spaces(src, dst), '|cff99ccffGiáp +40|r|n|cff99cc00Cấp: E|r|n|n|r Áo')
        self.assertEqual(fix_whitespace(src, dst), '|cff99ccffGiáp +40|r|n|cff99cc00Cấp: E|r|n|n|r Áo')

    def test_keeps_when_source_has_space(self):
        from wc3tr.textfmt import fix_break_spaces
        self.assertEqual(fix_break_spaces('A|n  - B', 'X|n  - Y'), 'X|n  - Y')
        self.assertEqual(fix_break_spaces('A\n B', 'X\n Y'), 'X\n Y')


class TestGrokCliEstimate412(unittest.TestCase):
    """v4.12: uoc tinh chi phi Grok CLI hieu chinh theo 5 lan chay that -> khoang hien thi bao gom chi phi thuc te"""
    RUNS = {"Mao": (814, 18811, 0.501), "KN8": (5173, 569001, 7.821), "Dao": (6921, 160321, 5.348),
            "TMZX": (5575, 397880, 7.410), "MeiLing": (10230, 573836, 8.350)}

    def _entries(self, n, chars):
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import wc3_translate as T
        per, extra = divmod(chars, n)
        return T, [T.Entry(key="k%d" % i, text="字" * (per + (1 if i < extra else 0)), group="tip", cls="text", hint="", sids=[])
                   for i in range(n)]

    def test_range_covers_real_runs(self):
        for name, (n, chars, actual) in self.RUNS.items():
            T, ents = self._entries(n, chars)
            cfg = dict(provider="grok_cli", batch_size=400, batch_chars=30000, price_in=2.0, price_out=6.0)
            e = T.estimate(ents, cfg)
            self.assertLessEqual(e["cost_lo"], actual, name)
            self.assertGreaterEqual(e["cost_hi"], actual, name)
            self.assertTrue(e["cost_lo"] < e["cost_mid"] < e["cost_hi"], name)
            self.assertGreaterEqual(e["tok_in"], T.GROK_CLI_OVERHEAD * e["batches"], name)

    def test_other_providers_unchanged(self):
        T, ents = self._entries(10, 10000)
        e = T.estimate(ents, dict(provider="xai", batch_size=40, batch_chars=6000, price_in=2.0, price_out=6.0))
        self.assertNotIn("cost_mid", e)


class TestCrosscheckEvidence412(unittest.TestCase):
    def _db(self):
        class DB:
            recipes = [dict(key="b1", origin="backend", result="I01B", result_name="X.2", qty=1, cat="shop", conf="high",
                            ingredients=[dict(id="I01A", name="X.1", qty=1, role="ingredient"),
                                         dict(id="I00J", name="X.0", qty=1, role="ingredient")])]
            def name(self, i):
                return {"I01A": "X.1", "I00J": "X.0", "I01B": "X.2"}.get(i, i)
        return DB()

    def _raw(self, ings):
        return dict(result=dict(id="I01B", name="X.2", qty=1), evidence="(reconstructed)",
                    ingredients=[dict(id=i, name=i, qty=q, role="ingredient") for i, q in ings])

    def test_exact_match_confirmed(self):
        import wc3_craft_ai as A
        rows = A.crosscheck(self._db(), [], [(self._raw([("I00J", 1), ("I01A", 1)]), [A.EV_NOT_VERBATIM], 5)])
        st = [r["status"] for r in rows]
        self.assertEqual(st, ["CONFIRMED"])
        self.assertTrue(rows[0]["accept"])

    def test_count_mismatch_stays_rejected(self):
        import wc3_craft_ai as A
        rows = A.crosscheck(self._db(), [], [(self._raw([("I00J", 2), ("I01A", 1)]), [A.EV_NOT_VERBATIM], 5)])
        self.assertEqual(sorted(r["status"] for r in rows), ["MISSING", "REJECT"])

    def test_other_reason_stays_rejected(self):
        import wc3_craft_ai as A
        rows = A.crosscheck(self._db(), [], [(self._raw([("I00J", 1), ("I01A", 1)]), [A.EV_NOT_VERBATIM, "Hàm 'x' không có"], 5)])
        self.assertEqual(sorted(r["status"] for r in rows), ["MISSING", "REJECT"])
