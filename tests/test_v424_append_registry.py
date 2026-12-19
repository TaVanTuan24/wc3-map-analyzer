# -*- coding: utf-8 -*-
"""v4.24: bang cong thuc dang ky kieu void 'them nguyen lieu' (Masin RPG Newborn v1.53, W3x2lni): ud(kq,nl) + ham boc ue/uf/ug."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C
import wc3_craft_ai as A

# rut gon tu war3map.j cua Masin (giu nguyen ten ham/bien da bi rut gon va id dang $hex)
MASIN = """globals
hashtable Se
integer Si=0
integer Sh=0
integer aL=0
integer array aI
integer array aK
integer aJ=0
endglobals
function uK takes integer KS,integer GV returns integer
local integer FZ=LoadInteger(Se,KS,GV)
if FZ==0 then
set FZ=uI()
call SaveInteger(Se,KS,GV,FZ)
endif
return FZ
endfunction
function ud takes integer Ud,integer U5 returns nothing
local integer Ue
set aJ=aJ+1
set aK[aJ]=Ud
set Ue=LoadInteger(Se,uK(Si,Ud),0)+1
call SaveInteger(Se,uK(Si,Ud),0,Ue)
call SaveInteger(Se,uK(Si,Ud),Ue,U5)
if not HaveSavedBoolean(Se,uK(Sh,U5),Ud) then
call SaveBoolean(Se,uK(Sh,U5),Ud,true)
set Ue=LoadInteger(Se,uK(Sh,U5),0)+1
call SaveInteger(Se,uK(Sh,U5),0,Ue)
call SaveInteger(Se,uK(Sh,U5),Ue,Ud)
call uP(U5)
endif
call uP(Ud)
endfunction
function ue takes integer Ud,integer a6,integer Lk returns nothing
call ud(Ud,a6)
call ud(Ud,Lk)
endfunction
function uf takes integer Ud,integer a6,integer Lk,integer Kd returns nothing
call ud(Ud,a6)
call ud(Ud,Lk)
call ud(Ud,Kd)
endfunction
function ug takes integer Ud,integer a6,integer Lk,integer Kd,integer Mp returns nothing
call ud(Ud,a6)
call ud(Ud,Lk)
call ud(Ud,Kd)
call ud(Ud,Mp)
endfunction
function wx takes nothing returns nothing
local integer Gb=1
loop
exitwhen aI[Gb]==0
call ud(aL,aI[Gb])
set Gb=Gb+1
endloop
endfunction
function w4 takes nothing returns nothing
call ue($49303045,$49303036,$49303048)
call ue($49303053,$49303045,$49303052)
call ue($49303058,$49303053,$49303059)
call uf($4930375A,$49303648,$49303837,$49303836)
call ue($49303131,$49303058,$49303133)
call ug($49304450,$49303751,$49303751,$49304243,$49304244)
call ud($49303737,$4930464F)
call ud($49303734,$4930464F)
call ud($49303739,$4930464F)
endfunction
"""
NAMES = {i: "item " + i for i in ["I00E", "I006", "I00H", "I00S", "I00R", "I00X", "I00Y", "I011", "I013", "I07Z", "I06H", "I087", "I086",
                                 "I0DP", "I07Q", "I0BC", "I0BD", "I077", "I074", "I079", "I0FO"]}


def _ids(recs):
    return {next(iter(r["results"])): r["ingredients"] for r in recs}


class AppendRegistryTest(unittest.TestCase):
    def setUp(self):
        self.sc = C.Script(MASIN)

    def test_shape_detection(self):
        add, wr = C._append_registry_fns(self.sc)
        self.assertEqual(set(add), {"ud"})                      # chi ud: uK la ham khac, khong co SaveInteger(...,0,n)
        self.assertEqual(wr, {"ue": 2, "uf": 3, "ug": 4})

    def test_recipes(self):
        recs = C.append_registry_recipes(self.sc, NAMES)
        got = _ids(recs)
        self.assertEqual(got["I00E"], {"I006": 1, "I00H": 1})
        self.assertEqual(got["I00S"], {"I00E": 1, "I00R": 1})  # chuoi nang cap: ket qua cua cong thuc nay la nguyen lieu cua cong thuc sau
        self.assertEqual(got["I00X"], {"I00S": 1, "I00Y": 1})
        self.assertEqual(got["I011"], {"I00X": 1, "I013": 1})
        self.assertEqual(got["I07Z"], {"I06H": 1, "I087": 1, "I086": 1})  # ham boc 3 nguyen lieu (uf)
        self.assertEqual(len(recs), 9)                                    # 9 ket qua khac nhau (I00E,I00S,I00X,I07Z,I011,I0DP,I077,I074,I079)
        self.assertTrue(all(r["cat"] == "table" and r["fn"] == "w4" and r["via"] for r in recs))

    def test_repeat_is_quantity_and_single_ud(self):
        # ug('I0DP'..) co nguyen lieu lap -> so luong 2;  ud('I077','I0FO') la bang ud don le
        recs = C.append_registry_recipes(self.sc, NAMES)
        got = _ids(recs)
        self.assertEqual(got["I0DP"], {"I07Q": 2, "I0BC": 1, "I0BD": 1})
        self.assertEqual(got["I077"], {"I0FO": 1})
        self.assertEqual(got["I074"], {"I0FO": 1})

    def test_dynamic_call_ignored(self):
        recs = C.append_registry_recipes(self.sc, NAMES)
        self.assertFalse(any(k.startswith("?") for r in recs for k in list(r["results"]) + list(r["ingredients"])))
        self.assertFalse(any(r["fn"] == "wx" for r in recs))     # 'call ud(aL,aI[Gb])' la bien -> khong doan

    def test_min_calls(self):
        self.assertEqual(C.append_registry_recipes(self.sc, NAMES, min_calls=50), [])

    def test_names_guard_drop_table(self):
        # cung mau nhung 'ket qua' la ID unit (bang roi / kho hang) -> khong phai ghep do: ket qua khong nam trong danh sach item
        unit_names = {"I0FO": "item", "I077": "item"}           # ket qua I00E.. khong phai item
        self.assertEqual(C.append_registry_recipes(self.sc, unit_names), [])

    def test_no_pattern_no_junk(self):
        plain = "globals\nendglobals\nfunction A takes integer x,integer y returns nothing\ncall BJDebugMsg(I2S(x+y))\nendfunction\n" \
                "function B takes nothing returns nothing\ncall A($49303045,$49303036)\ncall A($49303046,$49303037)\n" * 4 + "endfunction\n"
        sc = C.Script(plain)
        self.assertEqual(C._append_registry_fns(sc), ({}, {}))
        self.assertEqual(C.append_registry_recipes(sc, NAMES), [])
        self.assertEqual(A.registry_chunks(sc), [])

    def test_world_rpg_pattern_untouched(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import test_craft_registry48 as T
        sc = C.Script(T.SCRIPT)
        self.assertEqual(len(C.registry_recipes(sc, T.NAMES)), 5)
        self.assertEqual(C.append_registry_recipes(sc, T.NAMES), [])          # REG/ADD (integer) khong bi mau moi nhan nham
        self.assertEqual(C._append_registry_fns(sc), ({}, {}))
        self.assertEqual(len(A.registry_chunks(sc)), 1)

    def test_ai_chunks_reach_ai(self):
        ch = A.registry_chunks(self.sc)
        self.assertEqual(len(ch), 1)
        t = ch[0]["text"]
        self.assertIn("call ue('I00E','I006','I00H')", t)
        self.assertNotIn("$4930", t)
        self.assertIn("call ud('I077','I0FO')", t)
        self.assertEqual(set(ch[0]["helpers"]), {"ud", "ue", "uf", "ug"})
        self.assertNotIn("aI[Gb]", t)


if __name__ == "__main__":
    unittest.main()
