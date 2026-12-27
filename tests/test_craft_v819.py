# -*- coding: utf-8 -*-
"""v8.19: mang item toan cuc doc theo chi so hex / ky tu JASS, hoac Boss chet nhan dien qua bien unit
(GetDyingUnit()==q[k]), trong trigger chet. Ten bien/ham trong fixture dat trung tinh."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C  # noqa: E402

ITEMS = {"I001", "I002", "I003", "I004", "I005", "I006"}
UNITS = {"n001": "Wolf", "n002": "Bear", "h001": "Boss", "H001": "Hero"}


def sc_of(text):
    return C.Script(C.norm_newlines(text.strip() + "\n"))


CHAR_IDX = """
function zzInit takes nothing returns nothing
    set zzPool[$A] = 'I001'
    set zzPool[$B] = 'I002'
    set zzPool['c'] = 'I003'
    set zzPool['d'] = 'I004'
    set zzPool[5] = 'I005'
endfunction
function zzCond takes nothing returns boolean
    return GetUnitTypeId(GetDyingUnit()) == 'n001'
endfunction
function zzAct takes nothing returns nothing
    call CreateItemLoc(zzPool[$A], GetRectCenter(zzRect))
    call CreateItemLoc(zzPool[GetRandomInt('c', 'd')], GetRectCenter(zzRect))
endfunction
function zzInitTrig takes nothing returns nothing
    set zzT = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(zzT, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddCondition(zzT, Condition(function zzCond))
    call TriggerAddAction(zzT, function zzAct)
endfunction
"""

UVAR = """
function zzSpawn takes nothing returns nothing
    call CreateNUnitsAtLoc(1, 'h001', Player(11), zzLoc, 0)
    set zzBoss[2] = bj_lastCreatedUnit
endfunction
function zzCond takes nothing returns boolean
    return GetDyingUnit() == zzBoss[2]
endfunction
function zzAct takes nothing returns nothing
    call CreateItemLoc(zzPool[3], GetRectCenter(zzRect))
    call CreateItemLoc(zzPool[4], GetRectCenter(zzRect))
endfunction
function zzInit2 takes nothing returns nothing
    set zzPool[3] = 'I002'
    set zzPool[4] = 'I003'
endfunction
function zzInitTrig takes nothing returns nothing
    set zzT = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(zzT, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddCondition(zzT, Condition(function zzCond))
    call TriggerAddAction(zzT, function zzAct)
endfunction
"""


def test_index_forms():
    assert C._ia_index("12") == 12
    assert C._ia_index(" $0C ") == 12
    assert C._ia_index("'c'") == ord("c")
    assert C._ia_index("zzVar") is None
    assert C._ia_index("") is None


def test_char_and_hex_index_drops():
    got = C.indexed_array_drops(sc_of(CHAR_IDX), dict(UNITS), set(ITEMS))
    assert got == {"I001": ["n001"], "I003": ["n001"], "I004": ["n001"]}


def test_unit_variable_condition_drops():
    got = C.indexed_array_drops(sc_of(UVAR), dict(UNITS), set(ITEMS))
    assert got == {"I002": ["h001"], "I003": ["h001"]}


def test_plain_decimal_index_without_uvar_ignored():
    src = CHAR_IDX.replace("zzPool[$A]", "zzPool[5]").replace("GetRandomInt('c', 'd')", "GetRandomInt(5, 5)")
    assert C.indexed_array_drops(sc_of(src), dict(UNITS), set(ITEMS)) == {}


def test_generic_death_without_unit_condition_ignored():
    src = CHAR_IDX.replace("    call TriggerAddCondition(zzT, Condition(function zzCond))\n", "")
    assert C.indexed_array_drops(sc_of(src), dict(UNITS), set(ITEMS)) == {}


def test_non_death_trigger_ignored():
    src = CHAR_IDX.replace("EVENT_PLAYER_UNIT_DEATH", "EVENT_PLAYER_UNIT_PICKUP_ITEM")
    assert C.indexed_array_drops(sc_of(src), dict(UNITS), set(ITEMS)) == {}


def test_filters_items_and_playable_heroes(monkeypatch):
    src = CHAR_IDX.replace("set zzPool['d'] = 'I004'", "set zzPool['d'] = 'I009'")
    got = C.indexed_array_drops(sc_of(src), dict(UNITS), set(ITEMS))
    assert "I009" not in got and got["I003"] == ["n001"]
    monkeypatch.setattr(C, "playable_hero_types", lambda sc, un: {"n001"})
    assert C.indexed_array_drops(sc_of(CHAR_IDX), dict(UNITS), set(ITEMS)) == {}


def test_conflicting_slot_dropped():
    src = CHAR_IDX.replace("    set zzPool[5] = 'I005'\n", "    set zzPool[$A] = 'I006'\n")
    got = C.indexed_array_drops(sc_of(src), dict(UNITS), set(ITEMS))
    assert "I001" not in got and "I006" not in got
    assert got["I003"] == ["n001"]


def test_deterministic_sorted():
    a = C.indexed_array_drops(sc_of(CHAR_IDX), dict(UNITS), set(ITEMS))
    b = C.indexed_array_drops(sc_of(CHAR_IDX), dict(UNITS), set(ITEMS))
    assert a == b and list(a) == sorted(a)
