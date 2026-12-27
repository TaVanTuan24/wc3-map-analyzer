# -*- coding: utf-8 -*-
"""v8.16: loai unit chet qua bien integer cuc bo, nhom hashtable, wrapper tao item va mang item cuc bo.
Ten bien/ham trong fixture dat trung tinh."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C  # noqa: E402

UNITS = {
    "H001": "Boss A", "H002": "Boss B", "n001": "Wolf", "n002": "Bear", "n003": "Boar",
    "n004": "Spider", "H00P": "Hero",
}
ITEMS = {"I%03d" % i: "Item %d" % i for i in range(1, 12)}
ITEMS.update({"I00A": "Pool A", "I00B": "Pool B"})


def sc_of(text):
    return C.Script(C.norm_newlines(text.strip() + "\n"))


ALIAS = """
function zzWrap takes integer id, real x, real y returns item
    return CreateItem(id, x, y)
endfunction
function zzPoolDrop takes itempool p, real x, real y returns item
    return PlaceRandomItem(p, x, y)
endfunction
function zzAct takes nothing returns nothing
    local unit u = GetTriggerUnit()
    local integer ut = GetUnitTypeId(u)
    local real x = GetUnitX(u)
    local real y = GetUnitY(u)
    if ut == 'H001' then
        call zzWrap('I001', x, y)
        set zzArr[1] = 'I002'
        set zzArr[2] = 'I003'
        set zzArr[3] = 'I004'
        call zzWrap(zzArr[GetRandomInt(1, 3)], x, y)
    elseif ut == 'H002' then
        call CreateItem('I005', x, y)
    endif
    if HaveSavedInteger(zzHT, zzGrp, ut) then
        call zzPoolDrop(zzPool, x, y)
    endif
endfunction
function zzInit takes nothing returns nothing
    set zzGrp = 7
    call SaveInteger(zzHT, zzGrp, 'n001', 1)
    call SaveInteger(zzHT, zzGrp, 'n002', 1)
    call SaveInteger(zzHT, zzGrp, 'n003', 1)
    call ItemPoolAddItemType(zzPool, 'I00A', 1.0)
    call ItemPoolAddItemType(zzPool, 'I00B', 1.0)
    set zzT = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(zzT, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddAction(zzT, function zzAct)
endfunction
"""


def test_local_type_alias_and_local_array_wrapper():
    d = C.typed_alias_drops(sc_of(ALIAS), UNITS, set(ITEMS))
    assert d.get("I001") == ["H001"]
    assert d.get("I002") == ["H001"]
    assert d.get("I003") == ["H001"]
    assert d.get("I004") == ["H001"]
    assert d.get("I005") == ["H002"]


def test_saved_integer_group_and_pool_wrapper():
    d = C.typed_alias_drops(sc_of(ALIAS), UNITS, set(ITEMS))
    assert d.get("I00A") == ["n001", "n002", "n003"]
    assert d.get("I00B") == ["n001", "n002", "n003"]


def test_large_hashtable_group_kept_up_to_limit():
    units = dict(UNITS)
    saves = []
    ids = []
    for i in range(20):
        uid = "n%03d" % (10 + i)
        units[uid] = "Creep %d" % i
        ids.append(uid)
        saves.append("    call SaveInteger(zzHT, zzBig, '%s', 1)" % uid)
    text = """
function zzAct takes nothing returns nothing
    local unit u = GetDyingUnit()
    local integer ut = GetUnitTypeId(u)
    if HaveSavedInteger(zzHT, zzBig, ut) then
        call CreateItem('I006', GetUnitX(u), GetUnitY(u))
    endif
endfunction
function zzInit takes nothing returns nothing
    set zzBig = 3
""" + "\n".join(saves) + """
    set zzT = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(zzT, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddAction(zzT, function zzAct)
endfunction
"""
    d = C.typed_alias_drops(sc_of(text), units, set(ITEMS))
    assert d.get("I006") == sorted(ids)
    d2 = C.typed_alias_drops(sc_of(text), units, set(ITEMS), max_group=12)
    assert "I006" not in d2


def test_player_hero_filtered_and_unknown_item_ignored():
    text = """
function zzAct takes nothing returns nothing
    local unit u = GetTriggerUnit()
    local integer ut = GetUnitTypeId(u)
    if ut == 'H00P' then
        call CreateItem('I007', 0, 0)
    endif
    if ut == 'H001' then
        call CreateItem('I099', 0, 0)
        call CreateItem('I008', 0, 0)
    endif
endfunction
function zzInit takes nothing returns nothing
    set zzPick[1] = 'H00P'
    call CreateNUnitsAtLoc(1, zzPick[1], GetTriggerPlayer(), 0, 0)
    set zzT = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(zzT, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddAction(zzT, function zzAct)
endfunction
"""
    d = C.typed_alias_drops(sc_of(text), UNITS, set(ITEMS))
    assert "I007" not in d
    assert "I099" not in d
    assert d.get("I008") == ["H001"]


def test_reused_trigger_variable_does_not_mix_conditions():
    text = """
function zzOtherCond takes nothing returns boolean
    return GetUnitTypeId(GetTriggerUnit()) == 'H002'
endfunction
function zzDeathAct takes nothing returns nothing
    call CreateItem('I009', 0, 0)
endfunction
function zzInit takes nothing returns nothing
    set zzT = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(zzT, EVENT_PLAYER_UNIT_SPELL_EFFECT)
    call TriggerAddCondition(zzT, Condition(function zzOtherCond))
    set zzT = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(zzT, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddAction(zzT, function zzDeathAct)
endfunction
"""
    d = C.typed_alias_drops(sc_of(text), UNITS, set(ITEMS))
    assert "I009" not in d


def test_result_units_sorted():
    d = C.typed_alias_drops(sc_of(ALIAS), UNITS, set(ITEMS))
    for us in d.values():
        assert us == sorted(us)
