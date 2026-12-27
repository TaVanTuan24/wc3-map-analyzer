# -*- coding: utf-8 -*-
"""v8.10: rawcode thap phan, bang tham so (Gaias), mang song song + wrapper/pool (Black Road), set+call (Twilight's Eve)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C  # noqa: E402


def dec(s):
    return str(int.from_bytes(s.encode(), "big"))


ITEMS = {"I000", "I001", "I002", "I003", "I004", "I005", "I006", "I007", "I008", "I009", "I00A", "I00B", "I00C", "I00D", "I00E", "I00F", "I00G"}
UNITS = {"n000", "n001", "n002", "n003", "h000", "n0BS"}


def sc_of(text):
    return C.Script(C.norm_newlines(text.strip() + "\n"))


def test_dec_id_only_valid():
    assert C.dec_id("1227894832", {"I000"}) == "I000"
    assert C.dec_id("1227894832", {"I001"}) is None          # khong thuoc tap hop le -> bo
    assert C.dec_id("1500", {"I000"}) is None                 # so thuong (damage/gold)
    assert C.dec_id("1227894832", None) is None
    assert C.id_of("'I001'", ITEMS) == "I001" and C.id_of(dec("I00A"), ITEMS) == "I00A"


def test_plist_recipes_and_drops():
    calls = "\n".join("call goD('I00%d','n000','I00%s','I001',2,'I002',1,0,0,0,0,0,0,%s,0,0)"
                      % (k, "ABCDE"[k - 3], "'I009'" if k == 3 else "0") for k in range(3, 8))
    drops = "\n".join("call eQI('n00%d',1.5,'I008',.3,'I009',0.,0)" % k for k in range(0, 3)) + \
        "\ncall eQI('h000',2.,'I008',0.,0,0.,0)\ncall eQI('n0BS',100.,'I00A',0.,0,0.,0)"
    j = """
function goD takes integer a,integer b,integer c,integer d,integer e,integer f,integer g,integer h,integer i,integer j,integer k,integer l,integer m,integer n,integer o,integer p returns nothing
endfunction
function eQI takes integer u,real p1,integer i1,real p2,integer i2,real p3,integer i3 returns nothing
endfunction
function Init takes nothing returns nothing
%s
%s
call Foo(1500,20,30)
endfunction
""" % (calls, drops)
    sc = sc_of(j)
    recs = C.plist_recipes(sc, ITEMS, UNITS)
    assert len(recs) == 5
    r0 = [r for r in recs if "I003" in r["results"]][0]
    assert r0["ingredients"] == {"I001": 2, "I002": 1, "I009": 1}
    r4 = [r for r in recs if "I004" in r["results"]][0]
    assert r4["ingredients"] == {"I001": 2, "I002": 1} and r4["req"] == {"shop": "n000", "button": "I00B"}
    d = C.plist_drops(sc, UNITS, ITEMS)
    assert sorted(u for u, _ in d["I008"]) == ["h000", "n000", "n001", "n002"]
    assert ("n0BS", 100.0) in d["I00A"] and ("n000", 0.3) in d["I009"]


def test_parallel_arrays_and_no_loop_lists():
    sets = []
    for k in range(12):
        sets.append("set RES[%d]=%s" % (k, dec("I00" + "3456789ABCDE"[k])))
        sets.append("set ING1[%d]='I001'" % k)
        sets.append("set ING2[%d]='I002'" % k)
        sets.append("set LST[%d]='I001'" % k)
    j = """
function Init takes nothing returns nothing
%s
endfunction
function Craft takes nothing returns nothing
local integer id=GetPlayerId(GetTriggerPlayer())*10
local integer array t
set t[0]=ING1[id]
set t[1]=ING2[id]
call CreateItem(RES[id],0.,0.)
endfunction
function Give takes nothing returns nothing
call UnitAddItemByIdSwapped(LST[GetForLoopIndexA()],udg_h)
endfunction
""" % "\n".join(sets)
    recs = C.parallel_array_recipes(sc_of(j), ITEMS)
    assert len(recs) == 12
    assert recs[0]["results"] == {"I003": 1} and recs[0]["ingredients"] == {"I001": 1, "I002": 1}
    assert all("LST" not in r["via"] for r in recs)


def test_setcall_recipes():
    blocks = []
    for k in range(6):
        blocks += ["set ING[1]='I001'", "set ING[2]='I00%d'" % (k + 2), "set CNT=2",
                   "set RES='I00%s'" % "89ABCD"[k], "set KEY='I00F'" if k == 0 else "set KEY='I000'",
                   'set MSG="|cffff0000Boss|r has cursed "', "call Reg()"]
    blocks += ["set ING[1]='I00D'", "set CNT=1", "set RES='I00G'", "set KEY='I000'", "call Reg()"]
    j = """
function Reg takes nothing returns nothing
set N=N+1
endfunction
function Init takes nothing returns nothing
%s
endfunction
""" % "\n".join(blocks)
    recs = C.setcall_recipes(sc_of(j), ITEMS)
    assert len(recs) == 7
    r = [x for x in recs if "I00G" in x["results"]][0]
    assert r["ingredients"] == {"I00D": 1}           # chuoi: I008 la ket qua cua block truoc -> bien RES dung
    assert recs[0]["ingredients"] == {"I001": 1, "I002": 1} and recs[0]["req"] == {"button": "I00F"}


def test_death_drops_decimal_wrapper_pool_htgroup():
    j = """
function MkItem takes integer id,real x,real y returns item
set bj_lastCreatedItem=CreateItem(id,x,y)
return bj_lastCreatedItem
endfunction
function MkPool takes itempool p,real x,real y returns item
return PlaceRandomItem(p,x,y)
endfunction
function Setup takes nothing returns nothing
set gPool=CreateItemPool()
call ItemPoolAddItemType(gPool,%s,.5)
call ItemPoolAddItemType(gPool,'I006',.5)
call SaveInteger(ht,GRP,%s,1)
call SaveInteger(ht,GRP,'n002',1)
set gBoss=BlzCreateUnitWithSkin(Player(12),%s,0.,0.,0.,%s)
endfunction
function BossDie takes nothing returns nothing
call MkItem(%s,0.,0.)
endfunction
function Reg takes nothing returns nothing
local trigger t=CreateTrigger()
call TriggerRegisterUnitEvent(t,gBoss,EVENT_UNIT_DEATH)
call TriggerAddAction(t,function BossDie)
endfunction
function CreepCond takes nothing returns boolean
return HaveSavedInteger(ht,GRP,GetUnitTypeId(GetTriggerUnit()))
endfunction
function CreepAct takes nothing returns nothing
call MkPool(gPool,0.,0.)
endfunction
function InitTrig takes nothing returns nothing
set gg_trg_creep=CreateTrigger()
call TriggerRegisterAnyUnitEventBJ(gg_trg_creep,EVENT_PLAYER_UNIT_DEATH)
call TriggerAddCondition(gg_trg_creep,Condition(function CreepCond))
call TriggerAddAction(gg_trg_creep,function CreepAct)
endfunction
""" % (dec("I005"), dec("n001"), dec("n0BS"), dec("n0BS"), dec("I007"))
    dd = C.death_drops(sc_of(j), UNITS, ITEMS)
    assert dd.get("I007") == ["n0BS"]
    assert dd.get("I005") == ["n001", "n002"] and dd.get("I006") == ["n001", "n002"]


def test_no_false_positive_plain_numbers():
    j = """
function Dmg takes integer a,integer b,integer c,integer d,integer e,integer f,integer g,integer h returns nothing
endfunction
function Init takes nothing returns nothing
""" + "\n".join("call Dmg(%d,2,3,4,5,6,7,8)" % (1000 + k) for k in range(8)) + """
endfunction
"""
    sc = sc_of(j)
    assert C.plist_recipes(sc, ITEMS, UNITS) == [] and C.plist_drops(sc, UNITS, ITEMS) == {}
    assert C.setcall_recipes(sc, ITEMS) == [] and C.parallel_array_recipes(sc, ITEMS) == []
