import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C

SCRIPT = """globals
hashtable HT=InitHashtable()
integer RecipeCount=0
endglobals
function Reg takes integer l,string ll returns nothing
call SaveStr(HT,0,l,ll)
set RecipeCount=RecipeCount+1
endfunction
function Init takes nothing returns nothing
call Reg('I001',"I010,0,I001,1,I002,2")
call Reg('I002',"I011,0,I002,1,I003,1")
call Reg('I003',"I012,1,I003,20,I004,1")
call Reg('I004',"I013,0,I004,1,I005,1,I006,3")
call Reg('I005',"I014,0,I005,1,I006,1")
call Reg('I005',"I014,0,I005,1,I006,1")
endfunction
function Few takes nothing returns nothing
call Other('I001',"I010,0,I001,1")
endfunction
"""
NAMES = {"I%03d" % i: "item%d" % i for i in range(1, 20)}


class TestCsvRecipes(unittest.TestCase):
    def test_table(self):
        sc = C.Script(C.norm_newlines(SCRIPT))
        recs = C.csv_recipes(sc, NAMES)
        self.assertEqual(len(recs), 5)                     # duplicate deduped, group 'Other' below min_calls
        r = next(r for r in recs if r["results"] == {"I010": 1})
        self.assertEqual(r["ingredients"], {"I001": 1, "I002": 2})
        self.assertEqual(r["cat"], "table")
        self.assertEqual(r["conf"], "high")                # body mentions Recipe
        r = next(r for r in recs if r["results"] == {"I012": 1})
        self.assertEqual(r["ingredients"], {"I003": 20, "I004": 1})

    def test_unknown_ids_rejected(self):
        sc = C.Script(C.norm_newlines(SCRIPT))
        self.assertEqual(C.csv_recipes(sc, {"I001": "x"}), [])

    def test_no_keyword_medium(self):
        sc = C.Script(C.norm_newlines(SCRIPT.replace("RecipeCount", "Cnt")))
        self.assertTrue(all(r["conf"] == "medium" for r in C.csv_recipes(sc, NAMES)))


if __name__ == '__main__':
    unittest.main()
