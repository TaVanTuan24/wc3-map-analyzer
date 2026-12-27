# -*- coding: utf-8 -*-
"""v8.8: registry_drops (ngoac thua, hang ky tu/hex, ham dung chung bang FQM, rawcode hang toan cuc dL)
+ death_drops (trigger chet GUI) + playable_hero_types (loai hero nguoi choi chon)."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C


def _script(lines):
    return C.Script("\n".join(lines))


class RegistryDropsV88Test(unittest.TestCase):
    def test_paren_char_and_hex_literals(self):
        # LOF World RPG: call lHx('n005',0,$F) / call lDx(vq,('I009'),(('d')*1.))
        lines = ["globals", "integer vq=0", "endglobals",
                 "function lHx takes integer u,integer a,integer b returns nothing", "set vq=u", "endfunction",
                 "function lDx takes integer DL,integer JM,real pw returns nothing", "set vq=JM", "endfunction",
                 "function Drops takes nothing returns nothing"]
        for k in range(6):
            lines += ["call lHx('n00%d',0,$F)" % k,
                      "call lDx(vq,('I009'),(('d')*1.))",      # 'd' = 100
                      "call lDx(vq,(('I013')),(($F)*1.))"]     # $F = 15
        lines += ["endfunction"]
        units = {"n00%d" % k: "Wolf %d" % k for k in range(6)}
        d = C.registry_drops(_script(lines), units, {"I009", "I013"})
        self.assertEqual(sorted(u for u, _ in d["I009"]), ["n00%d" % k for k in range(6)])
        self.assertTrue(all(p == 100 for _, p in d["I009"]), d["I009"])
        self.assertEqual(len(d["I013"]), 6)
        self.assertTrue(all(p == 15 for _, p in d["I013"]), d["I013"])

    def test_num_helpers(self):
        self.assertEqual(C._num_ex("(('d')*1.)"), 100)
        self.assertEqual(C._num_ex("(($F)*1.)"), 15)
        self.assertEqual(C._num_ex("((2)*1.)"), 2)
        self.assertEqual(C._lit_arg("('I009')"), "I009")
        self.assertEqual(C._lit_arg("(('I009'))"), "I009")

    def test_shared_table_fn_and_global_const(self):
        # TWRPG v0.77d: FQK('oshm',1,0) ... FP9 drops ... FQM('otau',0)  -> otau dung chung bang cua oshm
        #               FQL(dL,2,0,..) voi constant integer dL=$6E303359 ('n03Y')
        lines = ["globals", "constant integer dL=$6E303359", "integer pg=0", "endglobals",
                 "function FQK takes integer u,integer a,integer b returns nothing", "set pg=u", "endfunction",
                 "function FQL takes integer u,integer a,integer b,integer c,integer e returns nothing", "set pg=u", "endfunction",
                 "function FQM takes integer u,integer a returns nothing", "set pg=u", "endfunction",
                 "function FP9 takes integer DL,integer JM,real pw returns nothing", "set pg=JM", "endfunction",
                 "function Drops takes nothing returns nothing"]
        owners = ["oshm", "o005", "h00T", "n024", "n025", "n026"]
        shared = ["otau", "h00I", "h017", "n03Z", "n027", "n028"]
        for k, (o, s) in enumerate(zip(owners, shared)):
            lines += ["call FQK('%s',1,0)" % o,
                      "call FP9(pg,'I0%02d',100*1.)" % k,
                      "call FP9(pg,'I1%02d',40.*1.)" % k,
                      "call FQM('%s',0)" % s]
        lines += ["call FQL(dL,2,0,kR,kr)", "call FP9(pg,'I0AA',25*1.)", "call FP9(pg,'I0AB',25*1.)", "endfunction"]
        units = {u: u for u in owners + shared}
        units["n03Y"] = "Boss dL"
        items = {"I0%02d" % k for k in range(6)} | {"I1%02d" % k for k in range(6)} | {"I0AA", "I0AB"}
        sc = _script(lines)
        self.assertEqual(C.global_id_consts(sc).get("dL"), "n03Y")
        d = C.registry_drops(sc, units, items)
        for k, (o, s) in enumerate(zip(owners, shared)):
            self.assertIn((o, 100), d["I0%02d" % k])
            self.assertIn((s, 100), d["I0%02d" % k], "shared %s <- %s" % (s, o))
            self.assertIn((s, 40), d["I1%02d" % k])
        # rawcode hang toan cuc dL
        self.assertIn(("n03Y", 25), d["I0AA"])
        self.assertIn(("n03Y", 25), d["I0AB"])
        # bang dung chung khong bi gan nham cho unit khac
        self.assertNotIn("otau", [u for u, _ in d["I001"]])


def _death_script(extra_globals=(), body_lines=(), cond_lines=(), setup=()):
    lines = ["globals"] + list(extra_globals) + ["trigger gg_trg_BossDie=null", "endglobals"]
    lines += list(setup)
    lines += ["function Trig_BossDie_Conditions takes nothing returns boolean"] + list(cond_lines) + ["return true", "endfunction"]
    lines += ["function Trig_BossDie_Actions takes nothing returns nothing"] + list(body_lines) + ["endfunction"]
    lines += ["function InitTrig_BossDie takes nothing returns nothing",
              "set gg_trg_BossDie=CreateTrigger()",
              "call TriggerRegisterAnyUnitEventBJ(gg_trg_BossDie,EVENT_PLAYER_UNIT_DEATH)",
              "call TriggerAddCondition(gg_trg_BossDie,Condition(function Trig_BossDie_Conditions))",
              "call TriggerAddAction(gg_trg_BossDie,function Trig_BossDie_Actions)",
              "endfunction"]
    return _script(lines)


class DeathDropsV88Test(unittest.TestCase):
    def test_gui_death_trigger_create_item(self):
        # Ragnarok: dieu kien GetUnitTypeId(GetTriggerUnit())=='n08A', hanh dong CreateItemLoc('I09O',...)
        sc = _death_script(
            cond_lines=["if(not(GetUnitTypeId(GetTriggerUnit())=='n08A'))then", "return false", "endif"],
            body_lines=["if(Trig_BossDie_Func001001())then",
                        "call CreateItemLoc('I09O',GetUnitLoc(GetTriggerUnit()))",
                        "else", "call DoNothing()", "endif",
                        "call CreateItemLoc('I09P',GetUnitLoc(GetDyingUnit()))"])
        units = {"n08A": "[BOSS] Dragon"}
        d = C.death_drops(sc, units, {"I09O", "I09P"})
        self.assertEqual(d.get("I09O"), ["n08A"])
        self.assertEqual(d.get("I09P"), ["n08A"])

    def test_boss_array_and_item_array(self):
        # Daemonic Sword: udg_Unit_Bosses[2]=GetLastCreatedUnit() sau CreateNUnitsAtLoc(1,'Hvsh',..)
        #                 GetTriggerUnit()==udg_Unit_Bosses[2] -> CreateItemLoc(udg_ItemDrop_Type[GetRandomInt(3,5)],..)
        setup = ["function SpawnBoss takes nothing returns nothing",
                 "call CreateNUnitsAtLoc(1,'Hvsh',Player(PLAYER_NEUTRAL_AGGRESSIVE),udg_Generic_Point,270.00)",
                 "set udg_Unit_Bosses[2]=GetLastCreatedUnit()",
                 "endfunction",
                 "function InitItems takes nothing returns nothing",
                 "set udg_ItemDrop_Type[3]='I0A1'",
                 "set udg_ItemDrop_Type[4]='I0A2'",
                 "set udg_ItemDrop_Type[5]='I0A3'",
                 "set udg_ItemDrop_Type[9]='I0A9'",
                 "endfunction"]
        sc = _death_script(
            extra_globals=["unit array udg_Unit_Bosses", "integer array udg_ItemDrop_Type"],
            setup=setup,
            cond_lines=["if(not(GetTriggerUnit()==udg_Unit_Bosses[2]))then", "return false", "endif"],
            body_lines=["call CreateItemLoc(udg_ItemDrop_Type[GetRandomInt(3,5)],udg_Generic_Pointa)",
                        "call CreateItemLoc(udg_ItemDrop_Type[9],udg_Generic_Pointa)"])
        units = {"Hvsh": "[HERO] Boss Hvsh"}
        d = C.death_drops(sc, units, {"I0A1", "I0A2", "I0A3", "I0A9"})
        for it in ("I0A1", "I0A2", "I0A3", "I0A9"):
            self.assertEqual(d.get(it), ["Hvsh"], it)

    def test_playable_heroes_excluded_boss_hero_kept(self):
        # Sacrifice: set XK[1]=$48303149 ... call CreateNUnitsAtLoc(1,XK[GetForLoopIndexA()],GetTriggerPlayer(),..)
        setup = ["function InitHeroes takes nothing returns nothing",
                 "set XK[1]=$48303149",
                 "set XK[2]='H00W'",
                 "endfunction",
                 "function PickHero takes nothing returns nothing",
                 "call CreateNUnitsAtLoc(1,XK[GetForLoopIndexA()],GetTriggerPlayer(),Wl,270.)",
                 "endfunction"]
        units = {"H01I": "Hero Player 1", "H00W": "Hero Player 2", "Hvsh": "[HERO] Boss"}
        # hero nguoi choi chet -> tao item (revive) : phai bi loai
        sc = _death_script(
            extra_globals=["integer array XK"], setup=setup,
            body_lines=["if(GetUnitTypeId(GetTriggerUnit())=='H01I')then",
                        "call CreateItemLoc('I0B1',GetUnitLoc(GetTriggerUnit()))",
                        "endif",
                        "if(GetUnitTypeId(GetTriggerUnit())=='Hvsh')then",
                        "call CreateItemLoc('I0B2',GetUnitLoc(GetTriggerUnit()))",
                        "endif"])
        self.assertEqual(C.playable_hero_types(sc, units), {"H01I", "H00W"})
        d = C.death_drops(sc, units, {"I0B1", "I0B2"})
        self.assertNotIn("I0B1", d)
        self.assertEqual(d.get("I0B2"), ["Hvsh"])


if __name__ == "__main__":
    unittest.main()
