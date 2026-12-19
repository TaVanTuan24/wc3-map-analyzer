# -*- coding: utf-8 -*-
"""v4.8 Ghep do: mau map 1.27 DZ / YDWE (Moc Kiem): YDWENewItemsFormula, doi/ren qua shop (nut mua + vang/go + ti le),
roi tu quai chet (GetDyingUnit + ti le), Sellitems trong profile txt (map SLK). Dung doan JASS tong hop nho."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wc3_craft as C             # noqa: E402

SCRIPT = r"""globals
endglobals
function YDWENewItemsFormula takes integer type1,integer n1,integer type2,integer n2,integer type3,integer n3,integer type4,integer n4,integer type5,integer n5,integer type6,integer n6,integer eventually returns nothing
endfunction
function Trig_F_Actions takes nothing returns nothing
call YDWENewItemsFormula($49303030,2,$63686573,0,$63686573,0,$63686573,0,$63686573,0,$63686573,0,$49303048)
call YDWENewItemsFormula('IscR',1,'I00H',1,'Imat',3,$63686573,0,$63686573,0,$63686573,0,'IBIG')
call YDWENewItemsFormula($49303030,0,$63686573,0,$63686573,0,$63686573,0,$63686573,0,$63686573,0,$49303049)
endfunction
function InitTrig_F takes nothing returns nothing
set gg_trg_F=CreateTrigger()
call TriggerAddAction(gg_trg_F,function Trig_F_Actions)
endfunction
function Trig_S_Conditions takes nothing returns boolean
return GetUnitTypeId(GetSellingUnit())==$48303037 and GetItemTypeId(GetSoldItem())==$49305441
endfunction
function Trig_S_Actions takes nothing returns nothing
if YDWEUnitHasItemOfTypeBJNull(GetBuyingUnit(),'Iw0s')==true and YDWEUnitHasItemOfTypeBJNull(GetBuyingUnit(),'IscR')==true and GetPlayerState(GetOwningPlayer(GetBuyingUnit()),PLAYER_STATE_RESOURCE_GOLD)>=2000 and GetUnitLevel(GetBuyingUnit())>=40 then
call AdjustPlayerStateBJ(-2000,GetOwningPlayer(GetBuyingUnit()),PLAYER_STATE_RESOURCE_GOLD)
call AdjustPlayerStateBJ(-5,GetOwningPlayer(GetBuyingUnit()),PLAYER_STATE_RESOURCE_LUMBER)
call RemoveItem(YDWEGetItemOfTypeFromUnitBJNull(GetBuyingUnit(),'IscR'))
set udg_ji=GetRandomInt(1,3)
if udg_ji<=1 then
call RemoveItem(YDWEGetItemOfTypeFromUnitBJNull(GetBuyingUnit(),'Iw0s'))
call UnitAddItemByIdSwapped('Iw1s',GetBuyingUnit())
else
call DisplayTextToPlayer(GetOwningPlayer(GetBuyingUnit()),0,0,"fail")
endif
else
if YDWEUnitHasItemOfTypeBJNull(GetBuyingUnit(),'Iw1s')==true then
call RemoveItem(YDWEGetItemOfTypeFromUnitBJNull(GetBuyingUnit(),'Iw1s'))
set udg_ji=GetRandomInt(1,4)
if udg_ji<=1 then
call UnitAddItemByIdSwapped('IrA1',GetBuyingUnit())
elseif udg_ji<=3 then
call UnitAddItemByIdSwapped('IrB1',GetBuyingUnit())
else
call UnitAddItemByIdSwapped('IrC1',GetBuyingUnit())
endif
endif
endif
endfunction
function InitTrig_S takes nothing returns nothing
set gg_trg_S=CreateTrigger()
call TriggerRegisterAnyUnitEventBJ(gg_trg_S,EVENT_PLAYER_UNIT_SELL_ITEM)
call TriggerAddCondition(gg_trg_S,Condition(function Trig_S_Conditions))
call TriggerAddAction(gg_trg_S,function Trig_S_Actions)
endfunction
function Trig_D_Actions takes nothing returns nothing
if GetUnitTypeId(GetDyingUnit())==$68303033 or GetUnitTypeId(GetDyingUnit())==$68303034 then
set udg_ji=GetRandomInt(1,50)
if udg_ji<=1 then
call CreateItemLoc('Idrp',GetUnitLoc(GetDyingUnit()))
endif
endif
endfunction
function InitTrig_D takes nothing returns nothing
set gg_trg_D=CreateTrigger()
call TriggerRegisterAnyUnitEventBJ(gg_trg_D,EVENT_PLAYER_UNIT_DEATH)
call TriggerAddAction(gg_trg_D,function Trig_D_Actions)
endfunction
"""

NAMES = {"I000": "Moc Kiem", "I00H": "Moc Kiem (*)", "I00I": "x", "IscR": "Scroll", "Imat": "Ore", "IBIG": "Big Sword",
         "Iw0s": "Sword *0", "Iw1s": "Sword *1", "IrA1": "Rune A", "IrB1": "Rune B", "IrC1": "Rune C", "Idrp": "Drop",
         "IbtN": "Forge button", "I0TA": "Forge (10)"}
ITEMS = [dict(id=k, name=v, icon="") for k, v in NAMES.items()]
UNITS = [dict(id="H007", name="Forge Shop"), dict(id="h003", name="Bandit"), dict(id="h004", name="Bandit")]


class _F:
    def __init__(self, name, data):
        self.name, self.data, self.status = name, data, "ok"


class _Res:
    def __init__(self, script, files=()):
        self.map_path = "/tmp/fake48.w3x"
        self.script_text = script
        self.script_name = "war3map.j"
        self.files = list(files)
        self.lists = {"item": ITEMS, "unit": UNITS, "ability": []}
        self.objects = {}
        self.wts = {}
        self.output_dir = None


PROFILE = "[H007]\r\nName=Forge Shop\r\nSellitems=I0TA,IbtN\r\n[h003]\r\nName=Bandit\r\n".encode("utf-8")


class TestYDWE48(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = C.build(_Res(SCRIPT, files=[_F("Units\\CampaignUnitStrings.txt", PROFILE)]), None)

    def rec(self, rid):
        rs = self.db.recipes_for(rid)
        self.assertTrue(rs, rid)
        return rs[0]

    def ings(self, r):
        return {i["id"]: (i["qty"], i["role"]) for i in r["ingredients"]}

    def test_formula_placeholder_and_qty(self):
        r = self.rec("I00H")
        self.assertEqual(r["cat"], "combine")
        self.assertEqual(r["conf"], "high")
        self.assertEqual(self.ings(r), {"I000": (2, C.ROLE_ING)})
        self.assertIn("YDWE", r["mechanism"])
        big = self.ings(self.rec("IBIG"))
        self.assertEqual(big["Imat"][0], 3)
        self.assertEqual(set(big), {"IscR", "I00H", "Imat"})
        self.assertFalse(self.db.recipes_for("I00I"))          # moi o deu n=0 -> bo qua

    def test_shop_exchange_requirements(self):
        r = self.rec("Iw1s")
        self.assertEqual(r["cat"], "shop")
        self.assertEqual(set(self.ings(r)), {"IscR", "Iw0s"})
        q = r["requirements"]
        self.assertEqual((q["gold"], q["lumber"], q["level"]), (2000, 5, 40))
        self.assertAlmostEqual(float(q["chance_pct"]), 33.3, places=1)
        self.assertEqual((q["shop_id"], q["button_id"]), ("H007", "I0TA"))
        self.assertIn("Forge Shop", q["shop"])
        self.assertIn("Thất bại vẫn mất: Scroll", r["note"])
        self.assertNotIn("Sword *0", r["note"])                 # chi mat khi thanh cong
        self.assertNotIn("other", q)                            # dieu kien rac da loc

    def test_else_if_chance_and_else_not_catalyst(self):
        ch = {rid: float(self.rec(rid)["requirements"]["chance_pct"]) for rid in ("IrA1", "IrB1", "IrC1")}
        self.assertEqual(ch, {"IrA1": 25.0, "IrB1": 50.0, "IrC1": 25.0})
        roles = self.ings(self.rec("IrA1"))
        self.assertNotIn("Iw0s", roles)                         # dieu kien nhanh 'if' truoc (ELSE-of) khong phai xuc tac
        self.assertEqual(roles, {"Iw1s": (1, C.ROLE_ING)})

    def test_drop_and_profile_shop_sources(self):
        txt = [s["text"] for s in self.db.item_sources("Idrp")]
        self.assertEqual(txt, ["Rơi từ Bandit (2%)"])           # 2 unit cung ten -> 1 ten, ti le 1/50
        self.assertTrue(any(s["kind"] == "shop" and "Forge Shop" in s["text"] for s in self.db.item_sources("I0TA")))

    def test_chance_helpers(self):
        rng = {"v": [1, 10, 1, 10]}
        m = C.chance_marks("v<=3", rng)
        self.assertEqual(C.chance_pct(m), 30.0)
        self.assertEqual(C.chance_pct(C.chance_marks("GetRandomInt(1,100)<=15", {})), 15.0)
        self.assertEqual(C.split_and("a and (b and c) and d"), ["a", "(b and c)", "d"])
        self.assertEqual(C.clean_conds(["udg_ji<=1", "CHANCE:udg_ji:1:1:1:3", "udg_mode==2 and IsUnitType(GetBuyingUnit(),UNIT_TYPE_HERO)==true"]),
                         ["udg_mode==2"])


if __name__ == "__main__":
    unittest.main()
