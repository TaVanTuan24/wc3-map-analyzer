import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wc3_craft as C       # noqa: E402
import wc3_craft_ai as A    # noqa: E402


def _cfg(n):
    rows = ["    {\n        id = 'A%02d',\n        name = '刀%d',\n        level = '1',\n    }," % (i, i) for i in range(n)]
    return "local t = {\n" + "\n".join(rows) + "\n}\n"


class TestLuaItemTable414(unittest.TestCase):
    def test_parse(self):
        src = _cfg(25) + "{ id = 'M1O', -- vat lieu\n name = \"冥虎锐牙\" }\n"
        t = C.lua_item_table({"a.lua": src})
        self.assertEqual(t["A03"], "刀3")
        self.assertEqual(t["M1O"], "冥虎锐牙")
        self.assertEqual(len(t), 26)

    def test_min_items_and_conflict(self):
        self.assertEqual(C.lua_item_table({"a.lua": _cfg(5)}), {})       # bang le -> bo qua
        t = C.lua_item_table({"a.lua": _cfg(25), "b.lua": "{ id = 'A01', name = 'khac' }"})
        self.assertNotIn("A01", t)                                        # 1 id 2 ten -> khong chac -> bo

    def test_request_names_and_validate(self):
        db = C.CraftDB()
        for iid, nm in C.lua_item_table({"a.lua": _cfg(25)}).items():
            db.items[iid] = dict(id=iid, name=nm, icon="", kind="lua")
        text = "-- file scripts\\\\hc.lua (line 1)\nhandleLogic('A01', 1, 'A02', 150, 'A03')"
        ids = A.ids_in(text) | {m for m in A._LUA_ID.findall(text) if (db.items.get(m) or {}).get("kind") == "lua"}
        req = dict(text=text, names={i: db.name(i) for i in ids if i in db.items})
        self.assertEqual(set(req["names"]), {"A01", "A02", "A03"})
        raw = {"result": {"id": "A03", "name": "刀3", "qty": 1},
               "ingredients": [{"id": "A01", "name": "刀1", "qty": 1}, {"id": "A02", "name": "", "qty": 150}],
               "evidence": "handleLogic('A01', 1, 'A02', 150, 'A03')", "where": {"function": "handleLogic"}, "confidence": 0.9}
        rec, why = A.validate(raw, req, db)
        self.assertEqual(why, [])
        self.assertEqual(rec["result"], "A03")
        self.assertEqual([i["qty"] for i in rec["ingredients"]], [1, 150])   # so luong > 99 duoc chap nhan


import wc3_lua as L    # noqa: E402


class TestExecLuaSpace414(unittest.TestCase):
    def test_space_after_colon(self):
        j = 'call Cheat( "exec-lua: xmload")\ncall Cheat( "exec-lua: xmload")\ncall Cheat("exec-lua:main")\n'
        self.assertEqual(L.entries_from_jass(j), ["xmload", "main"])

    def test_discover_with_space(self):
        files = {"xmload.lua": b"local x = 1\n"}
        got, missing, ent = L.discover(lambda n: files.get(n), 'call Cheat( "exec-lua: xmload")')
        self.assertEqual(ent, ["xmload"])
        self.assertIn("xmload.lua", got)
