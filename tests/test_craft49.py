# -*- coding: utf-8 -*-
"""v4.9: IsItemOwned/not F() guard, gop quy tac dong, cat gon dau vao AI (YDWE local / trung lap / YDWENewItemsFormula),
tim file Lua qua require/package.path, tach chuong campaign .w3n."""
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wc3_craft as C             # noqa: E402
import wc3_craft_ai as A          # noqa: E402
import wc3_lua                    # noqa: E402
import wc3_campaign               # noqa: E402

SCRIPT = r"""globals
endglobals
function Trig_Gem_Func007C takes nothing returns boolean
if(not(IsItemOwned(GetItemOfTypeFromUnitBJ(GetTriggerUnit(),'bspd'))==true))then
return false
endif
if(not(UnitHasItemOfTypeBJ(GetTriggerUnit(),'anfg')==true))then
return false
endif
return true
endfunction
function Trig_Gem_Conditions takes nothing returns boolean
if(not Trig_Gem_Func007C())then
return false
endif
return true
endfunction
function Trig_Gem_Actions takes nothing returns nothing
call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(),'bspd'))
call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(),'anfg'))
call UnitAddItemByIdSwapped('wtlg',GetTriggerUnit())
endfunction
function InitTrig_Gem takes nothing returns nothing
set gg_trg_Gem=CreateTrigger()
call TriggerRegisterAnyUnitEventBJ(gg_trg_Gem,EVENT_PLAYER_UNIT_PICKUP_ITEM)
call TriggerAddCondition(gg_trg_Gem,Condition(function Trig_Gem_Conditions))
call TriggerAddAction(gg_trg_Gem,function Trig_Gem_Actions)
endfunction
function Trig_Ref_Actions takes nothing returns nothing
if GetItemLevel(UnitItemInSlotBJ(GetTriggerUnit(),1))==4 then
call RemoveItem(UnitItemInSlotBJ(GetTriggerUnit(),2))
call RemoveItem(UnitItemInSlotBJ(GetTriggerUnit(),1))
call UnitAddItemByIdSwapped('I00X',GetTriggerUnit())
endif
if GetItemLevel(UnitItemInSlotBJ(GetTriggerUnit(),1))==5 then
call RemoveItem(UnitItemInSlotBJ(GetTriggerUnit(),2))
call RemoveItem(UnitItemInSlotBJ(GetTriggerUnit(),1))
call UnitAddItemByIdSwapped('I00G',GetTriggerUnit())
endif
if GetItemLevel(UnitItemInSlotBJ(GetTriggerUnit(),1))==6 then
call RemoveItem(UnitItemInSlotBJ(GetTriggerUnit(),2))
call RemoveItem(UnitItemInSlotBJ(GetTriggerUnit(),1))
call UnitAddItemByIdSwapped(ChooseRandomItemExBJ(6,ITEM_TYPE_ARTIFACT),GetTriggerUnit())
endif
endfunction
function InitTrig_Ref takes nothing returns nothing
set gg_trg_Ref=CreateTrigger()
call TriggerRegisterAnyUnitEventBJ(gg_trg_Ref,EVENT_PLAYER_UNIT_SELL)
call TriggerAddAction(gg_trg_Ref,function Trig_Ref_Actions)
endfunction
function YDWENewItemsFormula takes integer type1,integer n1,integer type2,integer n2,integer type3,integer n3,integer type4,integer n4,integer type5,integer n5,integer type6,integer n6,integer eventually returns nothing
endfunction
function Trig_F_Actions takes nothing returns nothing
call YDWENewItemsFormula('bspd',2,$63686573,0,$63686573,0,$63686573,0,$63686573,0,$63686573,0,'wtlg')
endfunction
"""

ITEMS = [dict(id=i, name=n, description="") for i, n in
         (("bspd", "Lam Bao Thach"), ("anfg", "Luc Bao Thach"), ("wtlg", "Chia Khoa"), ("I00X", "Phi Hong Ngoa"),
          ("I00G", "Vo Tuong Than Y"))]


class _Res:
    def __init__(self, script):
        self.map_path = "/tmp/fake49_nonexist.w3x"
        self.script_text = script
        self.script_name = "war3map.j"
        self.files = []
        self.lists = {"item": ITEMS, "unit": [], "ability": []}
        self.objects = {}
        self.wts = {}
        self.output_dir = None


class TestCraft49(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = C.build(_Res(SCRIPT), None)

    def test_isitemowned_not_fn_guard_high(self):
        r = [x for x in self.db.auto if x["result"] == "wtlg" and x["where"]["function"] == "Trig_Gem_Actions"]
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["conf"], "high")
        self.assertEqual(sorted(i["id"] for i in r[0]["ingredients"]), ["anfg", "bspd"])

    def test_cond_items_pattern(self):
        self.assertEqual(C.cond_items("IsItemOwned(GetItemOfTypeFromUnitBJ(GetTriggerUnit(),'bspd'))==true"), ["'bspd'"])

    def test_rule_collapse(self):
        rules = [x for x in self.db.auto if x["cat"] == "rule"]
        self.assertEqual(len(rules), 1)
        r = rules[0]
        self.assertTrue(r["result"].startswith("?rule:Trig_Ref_Actions"))
        self.assertIn("I00X", r["requirements"]["outcomes"])
        self.assertIn("I00G", r["requirements"]["outcomes"])
        self.assertIn("Phi Hong Ngoa", r["requirements"]["other"])
        self.assertFalse([x for x in self.db.auto if x["cat"] == "dynamic" and x["where"]["function"] == "Trig_Ref_Actions"])

    def test_collapse_keeps_single(self):
        recs = [dict(fn="f", line=1, cat="dynamic", ingredients={"?slot(1)": 1}, results={"X": 1}, other_conds=[])]
        self.assertEqual(C.collapse_rules(recs)[0]["cat"], "dynamic")

    def test_ydwe_chunks_sent_to_ai(self):
        reqs = A.build_requests(self.db, "all")
        ids = [c["id"] for r in reqs for c in r["chunks"]]
        self.assertIn("ry0", ids)
        txt = "\n".join(r["text"] for r in reqs)
        self.assertIn("YDWENewItemsFormula('bspd',2", txt)
        self.assertIn("YDWENewItemsFormula", A.SYSTEM_PROMPT)

    def test_lean_line(self):
        t = "call RemoveItem(LoadItemHandle(YDLOC,GetHandleId(GetTriggeringTrigger())*ydl_localvar_step,$D14F34A9+1))"
        self.assertEqual(A.lean_line(t), "call RemoveItem(L.Item[$D14F34A9+1])")
        self.assertIsNone(A.lean_line("set ydl_localvar_step=ydl_localvar_step+3"))
        s = "call SaveUnitHandle(YDLOC, GetHandleId(GetExpiredTimer()), 0x911D5DC2, GetTriggerUnit())"
        self.assertEqual(A.lean_line(s), "set L.Unit[0x911D5DC2]=GetTriggerUnit()")
        self.assertFalse(A._lean_keep("call DisplayTextToPlayer(p,0,0,\"x\")"))
        self.assertTrue(A._lean_keep("call SaveInteger(ht,1,2,'I000')"))
        self.assertFalse(A._lean_keep("call SaveInteger(ht,1,2,3)"))


class TestLua49(unittest.TestCase):
    FILES = {
        "plugin_main.lua": b"local p = require 'script.path'\nrequire 'Code'\n",
        "script\\path.lua": b'package.path = package.path .. ";" .. "script\\\\Code\\\\?.lua;" .. "script\\\\Code\\\\?\\\\init.lua;"\n',
        "script\\Code\\init.lua": b"local requireList = {'base', 'craft'}\nfor k,v in ipairs(requireList) do require(v) end\n",
        "script\\Code\\base\\init.lua": b"x = 1\n",
        "script\\Code\\craft.lua": "-- 合成表\nlocal recipes = { {'I001', 'I002', result = 'I003'} } -- 合成\nfunction combine(u) RemoveItem(x) end\n".encode("utf-8"),
    }

    def reader(self, n):
        return self.FILES.get(n)

    def test_discover_follows_require_and_path(self):
        files, missing, entries = wc3_lua.discover(self.reader, "")
        self.assertEqual(entries, ["plugin_main"])
        self.assertEqual(set(files), set(self.FILES))
        self.assertEqual(missing, [])
        files2, _m, ent2 = wc3_lua.discover(self.reader, 'call AbilityId("exec-lua:plugin_main")')
        self.assertEqual(ent2, ["plugin_main"])

    def test_not_lua_map(self):
        self.assertEqual(wc3_lua.discover(lambda n: None, "function main takes nothing returns nothing")[0], {})

    def test_lua_chunks_in_requests(self):
        files, _m, _e = wc3_lua.discover(self.reader, "")
        db = C.build(_Res("globals\nendglobals\n"), None)
        db.lua_files = files
        reqs = A.build_requests(db, "all")
        kinds = {c["kind"] for r in reqs for c in r["chunks"]}
        self.assertIn("lua", kinds)
        self.assertIn("result = 'I003'", "\n".join(r["text"] for r in reqs))


class TestCampaign49(unittest.TestCase):
    def _mini_map(self, name):
        hdr = b"HM3W" + b"\0" * 4 + name.encode() + b"\0"
        hdr += b"\0" * (512 - len(hdr))
        body = b"x" * 3000
        mpq = b"MPQ\x1a" + struct.pack("<II", 32, 32 + len(body)) + b"\0" * 20 + body
        return hdr + mpq

    def test_list_and_extract(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "camp.w3n")
        outer = b"HM3W" + b"\0" * 508 + b"MPQ\x1a" + struct.pack("<II", 32, 100) + b"\0" * 60
        data = outer + self._mini_map("Chapter One") + b"pad" * 10 + self._mini_map("Chapter Two")
        open(p, "wb").write(data)
        chs = wc3_campaign.list_chapters(p)
        self.assertEqual([c["name"] for c in chs], ["Chapter One", "Chapter Two"])
        out = wc3_campaign.extract_chapter(p, chs[1], d)
        b = open(out, "rb").read()
        self.assertTrue(b.startswith(b"HM3W"))
        self.assertEqual(b[512:516], b"MPQ\x1a")
        self.assertEqual(len(b), chs[1]["size"])


if __name__ == "__main__":
    unittest.main()


SCRIPT2 = r"""globals
endglobals
function Trig_T_Func006Func001C takes nothing returns boolean
if(not(GetItemTypeId(GetManipulatedItem())=='I05L'))then
return false
endif
if(not(UnitHasItemOfTypeBJ(GetTriggerUnit(),'I03N')==true))then
return false
endif
return true
endfunction
function Trig_T_Func006Func002C takes nothing returns boolean
if(not(GetItemTypeId(GetManipulatedItem())=='I03N'))then
return false
endif
if(not(UnitHasItemOfTypeBJ(GetTriggerUnit(),'I05L')==true))then
return false
endif
return true
endfunction
function Trig_T_Func006C takes nothing returns boolean
if(Trig_T_Func006Func001C())then
return true
endif
if(Trig_T_Func006Func002C())then
return true
endif
return false
endfunction
function Trig_T_Conditions takes nothing returns boolean
if(not Trig_T_Func006C())then
return false
endif
return true
endfunction
function Trig_T_Actions takes nothing returns nothing
call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(),'I05L'))
call RemoveItem(GetManipulatedItem())
call UnitAddItemByIdSwapped('I05K',GetTriggerUnit())
endfunction
function InitTrig_T takes nothing returns nothing
set gg_trg_T=CreateTrigger()
call TriggerRegisterAnyUnitEventBJ(gg_trg_T,EVENT_PLAYER_UNIT_PICKUP_ITEM)
call TriggerAddCondition(gg_trg_T,Condition(function Trig_T_Conditions))
call TriggerAddAction(gg_trg_T,function Trig_T_Actions)
endfunction
function Trig_B_Actions takes nothing returns nothing
set udg_ItemComponents[0]='I0AN'
set udg_ItemComponents[1]='I07P'
call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(),udg_ItemComponents[0]))
call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(),udg_ItemComponents[1]))
call UnitAddItemByIdSwapped('I0AI',GetTriggerUnit())
endfunction
function InitTrig_B takes nothing returns nothing
set gg_trg_B=CreateTrigger()
call TriggerRegisterAnyUnitEventBJ(gg_trg_B,EVENT_PLAYER_UNIT_PICKUP_ITEM)
call TriggerAddAction(gg_trg_B,function Trig_B_Actions)
endfunction
"""


class TestManipArray49(unittest.TestCase):
    def test_any_order_manipulated_and_array_consts(self):
        db = C.build(_Res(SCRIPT2), None)
        t = [r for r in db.auto if r["result"] == "I05K"]
        self.assertEqual(len(t), 1)
        self.assertEqual(sorted(i["id"] for i in t[0]["ingredients"]), ["I03N", "I05L"])
        self.assertEqual(t[0]["cat"], "combine")
        b = [r for r in db.auto if r["result"] == "I0AI"]
        self.assertEqual(len(b), 1)
        self.assertEqual(sorted(i["id"] for i in b[0]["ingredients"]), ["I07P", "I0AN"])
        self.assertNotEqual(b[0]["cat"], "dynamic")
