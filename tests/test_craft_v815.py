# -*- coding: utf-8 -*-
"""v8.15: khoang trang kieu GUI World Editor (compact_gui_ws) va roi do tai diem quai chet (dying_loc_drops).
Ten bien/ham trong fixture dat trung tinh."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C  # noqa: E402

UNITS = {"H001": "Boss A", "n001": "Wolf", "H00P": "Hero"}
ITEMS = {"I%03d" % i: "Item %d" % i for i in range(1, 9)}


def sc_of(text):
    return C.Script(C.norm_newlines(text.strip() + "\n"))


def test_compact_keeps_strings_and_rawcodes():
    src = 'call Foo( "a, b (c)" , \'I0 1\' ) // note ( x , y )\n    call Bar( x , y )\n'
    out = C.compact_gui_ws(src)
    assert '"a, b (c)"' in out
    assert "'I0 1'" in out
    assert "// note ( x , y )" in out
    assert "call Bar(x, y)" in out
    assert out.count("\n") == src.count("\n")


def test_compact_noop_without_gui_spaces():
    src = "call Foo(a,b)\n"
    assert C.compact_gui_ws(src) == src


GUI = """
function zzCond takes nothing returns boolean
    if ( not ( GetUnitTypeId(GetDyingUnit()) == 'H001' ) ) then
        return false
    endif
    return true
endfunction
function zzAct takes nothing returns nothing
    call CreateItemLoc( 'I001' , GetUnitLoc(GetDyingUnit()) )
endfunction
function zzInit takes nothing returns nothing
    set zzT = CreateTrigger(  )
    call TriggerRegisterAnyUnitEventBJ( zzT , EVENT_PLAYER_UNIT_DEATH )
    call TriggerAddCondition( zzT , Condition( function zzCond ) )
    call TriggerAddAction( zzT , function zzAct )
endfunction
"""


def test_gui_whitespace_death_trigger_registered():
    sc = sc_of(GUI)
    t = sc.trig.get("zzT")
    assert t is not None
    assert "zzAct" in t["actions"]
    assert "zzCond" in t["conds"]
    dd = C.death_drops(sc, UNITS, set(ITEMS))
    assert dd.get("I001") == ["H001"]


COMMON = """
function zzCond takes nothing returns boolean
    return ( IsUnitType(GetDyingUnit(), UNIT_TYPE_SUMMONED) == false )
endfunction
function zzAct takes nothing returns nothing
    set zzPt = GetUnitLoc(GetDyingUnit())
    set zzRoll = GetRandomInt(1, 10)
    if ( zzRoll <= 3 ) then
        call CreateItemLoc('I002', zzPt)
    endif
    call CreateItemLoc('I003', zzPt)
    call CreateItemLoc('I004', GetRectCenter(gg_rct_Town))
    call RemoveLocation(zzPt)
endfunction
function zzInit takes nothing returns nothing
    set zzT = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(zzT, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddCondition(zzT, Condition(function zzCond))
    call TriggerAddAction(zzT, function zzAct)
endfunction
"""


def test_dying_loc_generic_death_drop():
    sc = sc_of(COMMON)
    d = C.dying_loc_drops(sc, UNITS, set(ITEMS))
    assert d.get("I002") == [None]
    assert d.get("I003") == [None]
    assert "I004" not in d


BRANCH = """
function zzIsBoss takes nothing returns boolean
    return ( GetUnitTypeId(GetDyingUnit()) == 'H001' )
endfunction
function zzAct takes nothing returns nothing
    set zzPt = GetUnitLoc(GetDyingUnit())
    if ( zzIsBoss() ) then
        call CreateItemLoc('I005', zzPt)
    endif
    call CreateItem('I006', GetUnitX(GetDyingUnit()), GetUnitY(GetDyingUnit()))
endfunction
function zzInit takes nothing returns nothing
    set zzT = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(zzT, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddAction(zzT, function zzAct)
endfunction
"""


def test_dying_loc_branch_unit_and_xy():
    sc = sc_of(BRANCH)
    d = C.dying_loc_drops(sc, UNITS, set(ITEMS))
    assert d.get("I005") == ["H001"]
    assert d.get("I006") == [None]


def test_dying_loc_ignores_unknown_item():
    sc = sc_of(COMMON)
    d = C.dying_loc_drops(sc, UNITS, {"I002"})
    assert "I003" not in d
    assert d.get("I002") == [None]
