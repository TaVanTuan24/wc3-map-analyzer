# -*- coding: utf-8 -*-
"""v4.8: bang cong thuc dang ky kieu builder (The World RPG): REG(result) + ADD(recipe, ing, qty)."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C
import wc3_craft_ai as A

SCRIPT = """globals
constant integer Js=$49304844
integer array RQ
integer array RI
integer array RN
integer array RC
integer RV=0
endglobals
function ADD takes integer DL,integer JM,integer X3 returns integer
local integer IF
set IF=DL*8+RC[DL]
set RI[IF]=JM
set RN[IF]=X3
set RC[DL]=RC[DL]+1
return DL
endfunction
function REG takes integer da returns integer
local integer DL=RV+1
set RQ[DL]=da
set RC[DL]=0
call DisplayTextToPlayer(Player(0),0,0,"Recipe.register()")
set RV=DL
return DL
endfunction
function WRAP takes integer JM returns integer
local integer r=REG(JM)
return r
endfunction
function Init takes nothing returns nothing
local integer r
call ADD(ADD(REG($49303055),$49303145,1),$49303131,1)
call ADD(ADD(ADD(REG('I0Q2'),'I009',1),'I013',2),'I009',1)
call ADD(WRAP($49303443),Js,12)
call ADD(ADD(REG('I00C'),'I00D',1),'I013',1)
set r=REG('I0AA')
call ADD(r,'I00D',3)
call ADD(r,'I013',1)
endfunction
"""
NAMES = {"I00U": "Acorn Bomb", "I01E": "Lucky Acorn", "I011": "Flame Fairy Stone", "I0Q2": "Bloody Fang",
         "I009": "Silver Fang", "I013": "Troll Blood", "I04C": "Ghost Rod", "I0HD": "Candy Fragment",
         "I00C": "Berserker Axe", "I00D": "Troll Axe", "I0AA": "Axe+"}


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.sc = C.Script(SCRIPT)

    def test_detect_and_parse(self):
        recs = C.registry_recipes(self.sc, NAMES)
        got = {r["results"].popitem()[0]: r["ingredients"] for r in recs}
        self.assertEqual(got["I00U"], {"I01E": 1, "I011": 1})
        self.assertEqual(got["I0Q2"], {"I009": 2, "I013": 2})       # cong don cung nguyen lieu
        self.assertEqual(got["I04C"], {"I0HD": 12})                 # ham boc + hang so
        self.assertEqual(got["I0AA"], {"I00D": 3, "I013": 1})       # qua bien
        self.assertEqual(len(recs), 5)
        self.assertTrue(all(r["cat"] == "table" and r["conf"] == "high" for r in recs))

    def test_min_calls(self):
        self.assertEqual(C.registry_recipes(self.sc, NAMES, min_calls=50), [])

    def test_rawcodes_and_chunks(self):
        self.assertEqual(A.rawcodes("call X($49303055,5)"), "call X('I00U',5)")
        ch = A.registry_chunks(self.sc)
        self.assertEqual(len(ch), 1)
        self.assertIn("'I00U'", ch[0]["text"])
        self.assertNotIn("$4930", ch[0]["text"])
        self.assertIn("ADD", ch[0]["helpers"])
        self.assertIn("'I0HD',12", ch[0]["text"])                  # hang so Js duoc thay bang id


    def test_drops(self):
        lines = ["globals", "integer pg=0", "endglobals",
                 "function BEGIN takes integer u,integer a,integer b returns nothing", "set pg=u", "endfunction",
                 "function ADDDROP takes integer DL,integer JM,real pw returns nothing", "set pg=JM", "endfunction",
                 "function Drops takes nothing returns nothing"]
        for k in range(6):
            lines += ["call BEGIN('n00%d',0,15)" % k, "call ADDDROP(pg,'I009',100*1.)", "call ADDDROP(pg,$49303133,2.5)"]
        lines += ["endfunction"]
        sc = C.Script("\n".join(lines))
        units = {"n00%d" % k: "Wolf %d" % k for k in range(6)}
        d = C.registry_drops(sc, units, {"I009", "I013"})
        self.assertEqual(len(d["I009"]), 6)
        self.assertIn(("n003", 2.5), d["I013"])
        self.assertEqual(C.registry_drops(sc, units, {"I009", "I013"}, min_calls=50), {})


if __name__ == "__main__":
    unittest.main()
