# -*- coding: utf-8 -*-
"""v8.14: Boss chet nap pool item vao mang (pool_death_drops) va mang item toan cuc theo khoang
GetRandomInt(lo, hi) trong trigger chet (range_pool_drops). Ten bien/ham trong fixture dat trung tinh."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C  # noqa: E402

UNITS = {"H001": "Boss A", "H002": "Boss B", "n001": "Wolf", "H00P": "Hero"}
ITEMS = {"I%03d" % i: "Item %d" % i for i in range(1, 12)}
ITEMS["I00X"] = "Not item? kept"


def sc_of(text):
    return C.Script(C.norm_newlines(text.strip() + "\n"))


POOL = """
function zzCond takes nothing returns boolean
if(not zzCond2())then
return false
endif
return true
endfunction
function zzCond2 takes nothing returns boolean
if((GetUnitTypeId(GetTriggerUnit())=='n001'))then
return true
endif
if((GetUnitTypeId(GetTriggerUnit())=='H001'))then
return true
endif
return false
endfunction
function zzIsBoss takes nothing returns boolean
if(not(GetUnitTypeId(GetTriggerUnit())=='H001'))then
return false
endif
return true
endfunction
function zzGive takes nothing returns nothing
set zzIdx=GetRandomInt(1,zzN)
call CreateItemLoc(zzPool[zzIdx],GetUnitLoc(GetTriggerUnit()))
endfunction
function zzAct takes nothing returns nothing
if(zzIsBoss())then
set zzPool[1]='I001'
set zzPool[2]='I002'
set zzPool[3]='I003'
set zzN=3
call ForForce(zzF,function zzGive)
endif
endfunction
function zzInit takes nothing returns nothing
set zzT=CreateTrigger()
call TriggerRegisterAnyUnitEventBJ(zzT,EVENT_PLAYER_UNIT_DEATH)
call TriggerAddCondition(zzT,Condition(function zzCond))
call TriggerAddAction(zzT,function zzAct)
endfunction
"""


def test_pool_death_drops_branch_unit():
    d = C.pool_death_drops(sc_of(POOL), UNITS, set(ITEMS))
    assert set(d) == {"I001", "I002", "I003"}
    for it in d:
        assert d[it] == ["H001"]          # nhanh if chi danh cho Boss A, khong gan cho Wolf n001


def test_pool_death_drops_filters_unknown_items():
    d = C.pool_death_drops(sc_of(POOL.replace("'I003'", "'ZZZZ'")), UNITS, set(ITEMS))
    assert set(d) == {"I001", "I002"}


RANGE = """
function zzSetup takes nothing returns nothing
set zzTab[1]='I001'
set zzTab[2]='I002'
set zzTab[3]='I003'
set zzTab[4]='I004'
set zzTab[5]='I005'
set zzTab[6]='I006'
endfunction
function zzBossCond takes nothing returns boolean
if(not(GetUnitTypeId(GetDyingUnit())=='H002'))then
return false
endif
return true
endfunction
function zzBossAct takes nothing returns nothing
call CreateItemLoc(zzTab[GetRandomInt(4,6)],GetUnitLoc(GetDyingUnit()))
endfunction
function zzBossInit takes nothing returns nothing
set zzB=CreateTrigger()
call TriggerRegisterPlayerUnitEventSimple(zzB,Player(PLAYER_NEUTRAL_AGGRESSIVE),EVENT_PLAYER_UNIT_DEATH)
call TriggerAddCondition(zzB,Condition(function zzBossCond))
call TriggerAddAction(zzB,function zzBossAct)
endfunction
function zzAnyCond takes nothing returns boolean
if(not(GetUnitTypeId(GetDyingUnit())!='H00P'))then
return false
endif
return true
endfunction
function zzAnyAct takes nothing returns nothing
call CreateItemLoc(zzTab[GetRandomInt(1,3)],GetUnitLoc(GetDyingUnit()))
endfunction
function zzAnyInit takes nothing returns nothing
set zzA=CreateTrigger()
call TriggerRegisterAnyUnitEventBJ(zzA,EVENT_PLAYER_UNIT_DEATH)
call TriggerAddCondition(zzA,Condition(function zzAnyCond))
call TriggerAddAction(zzA,function zzAnyAct)
endfunction
"""


def test_range_pool_drops_boss_only():
    d = C.range_pool_drops(sc_of(RANGE), UNITS, set(ITEMS))
    assert set(d) == {"I004", "I005", "I006"}   # khoang 1..3 thuoc trigger chet chung, khong co loai unit
    for it in d:
        assert d[it] == ["H002"]


def test_range_pool_drops_valid_items_only():
    d = C.range_pool_drops(sc_of(RANGE), UNITS, set(ITEMS) - {"I005"})
    assert set(d) == {"I004", "I006"}
