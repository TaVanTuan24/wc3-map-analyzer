import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wc3_craft as C       # noqa: E402
import wc3_craft_ai as A    # noqa: E402

# v4.15: bang hang SaveIntegerBJ(gia_tri, khoa2, khoa1, ht) voi khoa1 = bien gan so (set QK=n) + vong lap nang cap
JASS = """function InitE3 takes nothing returns nothing
set e3=InitHashtable()
set QK=1
call SaveStringBJ("A",24,QK,e3)
call SaveIntegerBJ('W100',0,QK,e3)
call SaveIntegerBJ('W101',1,QK,e3)
call SaveIntegerBJ('W102',2,QK,e3)
call SaveIntegerBJ('M1a0',22,QK,e3)
call SaveIntegerBJ('M1b0',23,QK,e3)
set QK=2
call SaveIntegerBJ($57323030,0,QK,e3)
call SaveIntegerBJ($57323031,1,QK,e3)
call SaveIntegerBJ($57323032,2,QK,e3)
call SaveIntegerBJ('M2a0',22,QK,e3)
call SaveIntegerBJ('M2b0',23,QK,e3)
set QK=1
loop
exitwhen QK>2
call SaveIntegerBJ('X000',9,QK,e3)
set QK=QK+1
endloop
call SaveIntegerBJ(5,7,1,e3)
endfunction
function Cond1 takes nothing returns boolean
return UnitHasItemOfTypeBJ(gj[1],LoadIntegerBJ(QL,QK,e3))==true
endfunction
function Upg takes nothing returns nothing
set QK=1
loop
exitwhen QK>2
set QL=0
loop
exitwhen QL>1
if Cond1() then
call RemoveItem(GetItemOfTypeFromUnitBJ(gj[1],LoadIntegerBJ(QL,QK,e3)))
call RemoveItem(GetItemOfTypeFromUnitBJ(iX[1],LoadIntegerBJ(22,QK,e3)))
call RemoveItem(GetItemOfTypeFromUnitBJ(iX[1],LoadIntegerBJ(23,QK,e3)))
call CreateItemLoc(LoadIntegerBJ(QL+1,QK,e3),GetUnitLoc(gj[1]))
call UnitAddItemSwapped(GetLastCreatedItem(),gj[1])
return
endif
set QL=QL+1
endloop
set QK=QK+1
endloop
endfunction
function InitUpg takes nothing returns nothing
set t=CreateTrigger()
call TriggerRegisterAnyUnitEventBJ(t,EVENT_PLAYER_UNIT_PICKUP_ITEM)
call TriggerAddAction(t,function Upg)
endfunction
"""


class TestHashtableBJ415(unittest.TestCase):
    def setUp(self):
        self.sc = C.Script(JASS)

    def test_tables_bj_and_key_var(self):
        t = C.ht_tables(self.sc)
        self.assertEqual(t[("e3", 1, 0)], "W100")
        self.assertEqual(t[("e3", 1, 23)], "M1b0")
        self.assertEqual(t[("e3", 2, 1)], "W201")          # $57323031
        self.assertNotIn(("e3", 1, 9), t)                  # ghi trong vong lap -> khoa bien khong tin
        self.assertNotIn(("e3", 1, 7), t)                  # gia tri khong phai rawcode
        self.assertEqual(A.ht_consts(self.sc), t)

    def test_loop_bounds(self):
        self.assertEqual(C._loop_bounds(self.sc, "Upg", "QK"), range(1, 3))
        self.assertEqual(C._loop_bounds(self.sc, "Upg", "QL"), range(0, 2))
        self.assertIsNone(C._loop_bounds(self.sc, "Upg", "ZZ"))

    def test_expand_synthetic(self):
        r = dict(fn="Upg", line=40, cat="dynamic", conf="low", results={"?LoadIntegerBJ(QL+1,QK,e3)": 1},
                 ingredients={"?LoadIntegerBJ(QL,QK,e3)": 1, "?LoadIntegerBJ(22,QK,e3)": 1, "?LoadIntegerBJ(23,QK,e3)": 1})
        out = C.expand_table_recipes(self.sc, [r])
        got = sorted((list(x["results"])[0], tuple(sorted(x["ingredients"]))) for x in out)
        self.assertEqual(got, [("W101", ("M1a0", "M1b0", "W100")), ("W102", ("M1a0", "M1b0", "W101")),
                               ("W201", ("M2a0", "M2b0", "W200")), ("W202", ("M2a0", "M2b0", "W201"))])
        self.assertTrue(all(x["cat"] == "table" and x["conf"] == "medium" for x in out))

    def test_unresolvable_kept(self):
        r = dict(fn="Upg", line=40, cat="dynamic", results={"?LoadIntegerBJ(0,QM[GetConvertedPlayerId(p)],e3)": 1},
                 ingredients={"?LoadIntegerBJ(22,QK,e3)": 1})
        self.assertEqual(C.expand_table_recipes(self.sc, [r]), [r])
        r2 = dict(r, results={"?LoadIntegerBJ(QL+1,QK,nope)": 1}, ingredients={"?LoadIntegerBJ(QL,QK,nope)": 1})
        self.assertEqual(C.expand_table_recipes(self.sc, [r2]), [r2])

    def test_fixed_slot_guard_and_dedupe(self):
        # QL toi 2 -> QL+1 = 3 khong co; them nhanh dung o 22 lam nguyen lieu: chi so bien khong duoc roi vao o 22
        r = dict(fn="Upg", line=40, cat="dynamic", results={"?LoadIntegerBJ(QL+1,QK,e3)": 1},
                 ingredients={"?LoadIntegerBJ(QL,QK,e3)": 1, "?LoadIntegerBJ(22,QK,e3)": 1, "?LoadIntegerBJ(23,QK,e3)": 1})
        dup = dict(r, fn="Upg", line=50)
        out = C.expand_table_recipes(self.sc, [r, dup])
        self.assertEqual(len(out), 4)                       # trigger thu 2 giong het -> khong nhan doi

    def test_jass_recipes_integration(self):
        names = {}
        recs, _plain = C.jass_recipes(self.sc, names)
        tab = sorted((list(x["results"])[0], tuple(sorted(x["ingredients"]))) for x in recs if x.get("cat") == "table")
        self.assertIn(("W102", ("M1a0", "M1b0", "W101")), tab)
        self.assertIn(("W201", ("M2a0", "M2b0", "W200")), tab)

    def test_ai_resolve_bj(self):
        body = "\n".join(self.sc.F["Upg"][3])
        out = A.ht_resolve(self.sc, body + "\ncall X(LoadIntegerBJ(0,1,e3))")
        self.assertIn("call X('W100')", out)
        self.assertIn("LoadIntegerBJ(QL,QK,e3)", out)
        note = out.split("\n")[-1]
        self.assertTrue(note.startswith("// constant table LoadIntegerBJ(k2, k1, e3): k1=1: 0='W100', 1='W101'"))
        self.assertIn("k1=2: 0='W200'", note)


if __name__ == "__main__":
    unittest.main()
