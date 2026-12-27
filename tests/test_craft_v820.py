# -*- coding: utf-8 -*-
"""v8.20: Boss chet bat trigger roi do (EnableTrigger) hoac dat co boolean, trigger do chay khi unit vao rect
va tao item tai vi tri unit vua vao. Ten bien/ham trong fixture dat trung tinh."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C  # noqa: E402

ITEMS = {"I001", "I002", "I003", "I004"}
UNITS = {"n001": "Wolf Boss", "n002": "Bear Boss", "H001": "Hero"}


def sc_of(text):
    return C.Script(C.norm_newlines(text.strip() + "\n"))


ENABLE = """
function Trig_BossDies_Conditions takes nothing returns boolean
    return GetUnitTypeId(GetDyingUnit()) == 'n001'
endfunction
function Trig_BossDies_Actions takes nothing returns nothing
    call EnableTrigger(gg_trg_BossRewards)
endfunction
function InitTrig_BossDies takes nothing returns nothing
    set gg_trg_BossDies = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(gg_trg_BossDies, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddCondition(gg_trg_BossDies, Condition(function Trig_BossDies_Conditions))
    call TriggerAddAction(gg_trg_BossDies, function Trig_BossDies_Actions)
endfunction
function Trig_BossRewards_Actions takes nothing returns nothing
    if GetUnitTypeId(GetTriggerUnit()) == 'H001' then
        call CreateItemLoc('I001', GetUnitLoc(GetTriggerUnit()))
    else
        call CreateItemLoc('I002', GetUnitLoc(GetEnteringUnit()))
    endif
    call CreateItemLoc('I003', GetRectCenter(gg_rct_A))
    call CreateItemLoc('I009', GetUnitLoc(GetTriggerUnit()))
endfunction
function InitTrig_BossRewards takes nothing returns nothing
    set gg_trg_BossRewards = CreateTrigger()
    call DisableTrigger(gg_trg_BossRewards)
    call TriggerRegisterEnterRectSimple(gg_trg_BossRewards, gg_rct_A)
    call TriggerAddAction(gg_trg_BossRewards, function Trig_BossRewards_Actions)
endfunction
"""

FLAG = """
function Trig_BearDies_Conditions takes nothing returns boolean
    return GetUnitTypeId(GetTriggerUnit()) == 'n002'
endfunction
function Trig_BearDies_Actions takes nothing returns nothing
    set udg_BearDrops = true
endfunction
function InitTrig_BearDies takes nothing returns nothing
    set gg_trg_BearDies = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(gg_trg_BearDies, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddCondition(gg_trg_BearDies, Condition(function Trig_BearDies_Conditions))
    call TriggerAddAction(gg_trg_BearDies, function Trig_BearDies_Actions)
endfunction
function Trig_BearRewards_Conditions takes nothing returns boolean
    return udg_BearDrops
endfunction
function Trig_BearRewards_Actions takes nothing returns nothing
    call CreateItemLoc('I004', GetUnitLoc(GetTriggerUnit()))
endfunction
function InitTrig_BearRewards takes nothing returns nothing
    set gg_trg_BearRewards = CreateTrigger()
    call TriggerRegisterEnterRectSimple(gg_trg_BearRewards, gg_rct_B)
    call TriggerAddCondition(gg_trg_BearRewards, Condition(function Trig_BearRewards_Conditions))
    call TriggerAddAction(gg_trg_BearRewards, function Trig_BearRewards_Actions)
endfunction
"""


def test_enable_trigger_drops_only_at_entering_unit():
    got = C.deferred_boss_drops(sc_of(ENABLE), dict(UNITS), set(ITEMS))
    # I003 tao tai tam rect -> khong nhan; I009 khong thuoc item_ids -> khong nhan
    assert got == {"I001": ["n001"], "I002": ["n001"]}


def test_boolean_flag_drops():
    got = C.deferred_boss_drops(sc_of(FLAG), dict(UNITS), set(ITEMS))
    assert got == {"I004": ["n002"]}


def test_flag_set_false_ignored():
    src = FLAG.replace("set udg_BearDrops = true", "set udg_BearDrops = false")
    assert C.deferred_boss_drops(sc_of(src), dict(UNITS), set(ITEMS)) == {}


def test_enter_rect_trigger_not_disabled_and_no_flag_ignored():
    src = ENABLE.replace("    call DisableTrigger(gg_trg_BossRewards)\n", "")
    assert C.deferred_boss_drops(sc_of(src), dict(UNITS), set(ITEMS)) == {}


def test_item_at_rect_center_only_ignored():
    src = ENABLE.replace("GetUnitLoc(GetTriggerUnit())", "GetRectCenter(gg_rct_A)").replace(
        "GetUnitLoc(GetEnteringUnit())", "GetRectCenter(gg_rct_A)")
    assert C.deferred_boss_drops(sc_of(src), dict(UNITS), set(ITEMS)) == {}


def test_death_without_unit_condition_ignored():
    src = ENABLE.replace("    call TriggerAddCondition(gg_trg_BossDies, Condition(function Trig_BossDies_Conditions))\n", "")
    assert C.deferred_boss_drops(sc_of(src), dict(UNITS), set(ITEMS)) == {}


def test_non_death_enabler_ignored():
    src = ENABLE.replace("EVENT_PLAYER_UNIT_DEATH", "EVENT_PLAYER_UNIT_PICKUP_ITEM")
    assert C.deferred_boss_drops(sc_of(src), dict(UNITS), set(ITEMS)) == {}


def test_deferred_trigger_with_death_event_ignored():
    src = ENABLE.replace("call TriggerRegisterEnterRectSimple(gg_trg_BossRewards, gg_rct_A)",
                         "call TriggerRegisterAnyUnitEventBJ(gg_trg_BossRewards, EVENT_PLAYER_UNIT_DEATH)")
    assert C.deferred_boss_drops(sc_of(src), dict(UNITS), set(ITEMS)) == {}


def test_filters_unknown_units_and_playable_heroes(monkeypatch):
    assert C.deferred_boss_drops(sc_of(ENABLE), {"H001": "Hero"}, set(ITEMS)) == {}
    monkeypatch.setattr(C, "playable_hero_types", lambda sc, un: {"n001"})
    assert C.deferred_boss_drops(sc_of(ENABLE), dict(UNITS), set(ITEMS)) == {}


def test_hero_class_condition_in_drop_trigger_not_source():
    got = C.deferred_boss_drops(sc_of(ENABLE), dict(UNITS), set(ITEMS))
    assert all("H001" not in us for us in got.values())


def test_deterministic_sorted():
    src = ENABLE + FLAG
    a = C.deferred_boss_drops(sc_of(src), dict(UNITS), set(ITEMS))
    b = C.deferred_boss_drops(sc_of(src), dict(UNITS), set(ITEMS))
    assert a == b and list(a) == sorted(a)
    assert a == {"I001": ["n001"], "I002": ["n001"], "I004": ["n002"]}
    assert all(us == sorted(us) for us in a.values())
