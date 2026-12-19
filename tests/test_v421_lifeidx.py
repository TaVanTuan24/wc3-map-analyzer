import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C

N = 30   # 6 families x 5 tiers


def _script(up_body):
    sets = "\n".join("set udg_Item[%d]='I%03d'" % (k, k) for k in range(1, N + 1))
    return """globals
item array udg_Item
hashtable YDLOC=InitHashtable()
endglobals
function InitItems takes nothing returns nothing
%s
endfunction
function Trig_SJZB_Actions takes nothing returns nothing
%s
endfunction
""" % (sets, up_body)


UP_HT = """call SaveItemHandle(YDLOC, 1, 0x1769D332, GetManipulatedItem())
call SaveInteger(YDLOC, 1, 0x56202239, GetItemLevel(LoadItemHandle(YDLOC, 1, 0x1769D332)))
call SaveInteger(YDLOC, 1, 0xB7279243, ( 50 * R2I(Pow(2.00, ( I2R(LoadInteger(YDLOC, 1, 0x56202239)) - 1.00 ))) ))
call SaveInteger(YDLOC, 1, 0x1785B127, ( R2I(GetItemLifeBJ(LoadItemHandle(YDLOC, 1, 0x1769D332))) + 1 ))
if ( ( GetPlayerState(GetOwningPlayer(GetManipulatingUnit()), PLAYER_STATE_RESOURCE_LUMBER) >= LoadInteger(YDLOC, 1, 0xB7279243) ) ) then
call RemoveItem(LoadItemHandle(YDLOC, 1, 0x1769D332))
call SaveItemHandle(YDLOC, 1, 0x019ECA7A, CreateItem(udg_Item[LoadInteger(YDLOC, 1, 0x1785B127)], GetUnitX(GetManipulatingUnit()), GetUnitY(GetManipulatingUnit())))
endif"""

UP_VAR = """local integer k
set k = R2I(GetItemLifeBJ(GetManipulatedItem())) + 1
call RemoveItem(GetManipulatedItem())
call UnitAddItemById(GetManipulatingUnit(), udg_Item[k])"""

NAMES = {"I%03d" % k: "item%d" % k for k in range(1, N + 1)}


def _stats(hp_ok=True):
    st = {}
    for k in range(1, N + 1):
        st["I%03d" % k] = {"hp": float(k if hp_ok else 75), "level": float((k - 1) % 5 + 1)}
    return st


class TestLifeIndexUpgrades(unittest.TestCase):
    def run_(self, body, stats=None, names=NAMES):
        sc = C.Script(C.norm_newlines(_script(body)))
        return C.life_index_upgrades(sc, names, stats if stats is not None else _stats())

    def test_hashtable_chain(self):
        recs = self.run_(UP_HT)
        self.assertEqual(len(recs), 6 * 4)                       # 4 steps per family, no cross-family step
        pairs = {(list(r["ingredients"])[0], list(r["results"])[0]) for r in recs}
        self.assertIn(("I001", "I002"), pairs)
        self.assertNotIn(("I005", "I006"), pairs)                 # 觉醒 (lvl 5) -> next family 普通 (lvl 1): no
        r = next(r for r in recs if list(r["ingredients"])[0] == "I003")
        self.assertEqual(r["req"].get("lumber"), 200)             # 50 * 2^(3-1)
        self.assertEqual(r["cat"], "upgrade")

    def test_variable_index(self):
        self.assertEqual(len(self.run_(UP_VAR)), 24)

    def test_hp_not_index_rejected(self):
        self.assertEqual(self.run_(UP_HT, _stats(hp_ok=False)), [])

    def test_no_remove_rejected(self):
        self.assertEqual(self.run_(UP_VAR.replace("call RemoveItem(GetManipulatedItem())", "")), [])

    def test_unrelated_index_rejected(self):
        body = UP_VAR.replace("udg_Item[k]", "udg_Item[GetRandomInt(1, 30)]")
        self.assertEqual(self.run_(body), [])

    def test_hp_minus_or_plus10_rejected(self):
        self.assertEqual(self.run_(UP_VAR.replace(") + 1", ") + 10")), [])

    def test_small_array_rejected(self):
        names = {k: v for k, v in NAMES.items() if int(k[1:]) <= 10}
        self.assertEqual(self.run_(UP_VAR, names=names), [])

    def test_item_stats_overlay(self):
        class F:  # minimal res
            files = []
            objects = {"w3t": {"original": [], "custom": [
                {"old_id": "ratc", "new_id": "I001", "modifications": [
                    {"id": "ihtp", "type": 0, "value": 7}, {"id": "ilev", "type": 0, "value": 3}]}]}}
        st = C.item_stats(F())
        self.assertEqual(st["I001"], {"hp": 7.0, "level": 3.0})


if __name__ == "__main__":
    unittest.main()
