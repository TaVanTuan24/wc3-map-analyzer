import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wc3_craft as C       # noqa: E402
import wc3_craft_ai as A    # noqa: E402

JASS = """function InitTables takes nothing returns nothing
\tcall SaveInteger(YDHT, 3, 0x8D5545E2, 'I02T')
\tcall SaveInteger(YDHT, 4, 0x8D5545E2, 'I02U')
\tcall SaveInteger(YDHT, 101, 0x8D5545E2, 'I02W')
\tcall SaveInteger(YDHT, 7, 0x11111111, 5)
endfunction
function InitTables2 takes nothing returns nothing
\tcall SaveInteger(YDHT, 102, 0x8D5545E2, 'I001')
endfunction
function InitTables3 takes nothing returns nothing
\tcall SaveInteger(YDHT, 102, 0x8D5545E2, 'I03K')
endfunction
function Combine takes nothing returns nothing
 local integer ydul_m
\tif ( YDWEUnitHasItemOfTypeBJNull(GetTriggerUnit(), LoadInteger(YDHT, 3, 0x8D5545E2)) == true ) then
\t\tset ydul_m=3
\t\tloop
\t\t\texitwhen ydul_m > 4
\t\t\tcall RemoveItem(YDWEGetItemOfTypeFromUnitBJNull(GetTriggerUnit(), LoadInteger(YDHT, ydul_m, 0x8D5545E2)))
\t\t\tset ydul_m=ydul_m + 1
\t\tendloop
\t\tcall UnitAddItemById(GetTriggerUnit(), LoadInteger(YDHT, 101, 0x8D5545E2))
\t\tcall UnitAddItemById(GetTriggerUnit(), LoadInteger(YDHT, 102, 0x8D5545E2))
\tendif
endfunction
"""


class TestHashtableConsts413(unittest.TestCase):
    def setUp(self):
        self.sc = C.Script(JASS)

    def test_table(self):
        t = A.ht_consts(self.sc)
        self.assertEqual(t[("YDHT", 3, 0x8D5545E2)], "I02T")
        self.assertEqual(t[("YDHT", 101, 0x8D5545E2)], "I02W")
        self.assertEqual(t[("YDHT", 102, 0x8D5545E2)], ("I001", "I03K"))     # ghi o 2 ham -> chi la kha nang
        self.assertNotIn(("YDHT", 7, 0x11111111), t)                           # gia tri khong phai rawcode

    def test_resolve_literal_and_loop_var(self):
        body = "\n".join(self.sc.F["Combine"][3])
        out = A.ht_resolve(self.sc, body)
        self.assertIn("YDWEUnitHasItemOfTypeBJNull(GetTriggerUnit(), 'I02T')", out)
        self.assertIn("UnitAddItemById(GetTriggerUnit(), 'I02W')", out)
        self.assertIn("LoadInteger(YDHT, 102, 0x8D5545E2)", out)              # mo ho -> giu nguyen
        self.assertIn("LoadInteger(YDHT, ydul_m, 0x8D5545E2)", out)
        note = out.split("\n")[-1]
        self.assertTrue(note.startswith("// constant table LoadInteger(YDHT, n, 0x8d5545e2): 3='I02T', 4='I02U'"))
        self.assertIn("102='I001'|'I03K'", note)

    def test_no_table_unchanged(self):
        sc = C.Script("function F takes nothing returns nothing\n\tcall RemoveItem(GetManipulatedItem())\nendfunction\n")
        self.assertEqual(A.ht_resolve(sc, "call X(LoadInteger(YDHT, 1, 2))"), "call X(LoadInteger(YDHT, 1, 2))")
