# -*- coding: utf-8 -*-
"""v8.17: bang roi dang ky vao hashtable theo loai unit, doc lai khi quai chet (Fantasy World RPG).
Ten bien/ham trong fixture dat trung tinh."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C  # noqa: E402

UNITS = {
    "n001": "Wolf", "n002": "Bear", "n003": "Boar", "H00P": "Player Hero", "H001": "Boss",
}
ITEMS = {"I%03d" % i: "Item %d" % i for i in range(1, 10)}


def sc_of(text):
    return C.Script(C.norm_newlines(text.strip() + "\n"))


BASE = """
function zzAdd takes integer key, integer it, integer kind returns integer
    local integer n = LoadInteger(zzHT, key, 0) + 1
    call SaveInteger(zzHT, key, 0, n)
    call SaveInteger(zzHT, key, n * 3 - 2, it)
    call SaveInteger(zzHT, key, n * 3, kind)
    return n
endfunction
function zzRegA takes integer chance, integer it, integer ut returns nothing
    local integer n = zzAdd(ut, it, 0)
    call SaveInteger(zzHT, ut, n * 3 - 1, chance)
endfunction
function zzRegB takes integer ut, integer chance, integer it returns nothing
    local integer n = zzAdd(ut, it, 1)
    call SaveReal(zzHT, ut, n * 3 - 1, chance)
endfunction
function zzMake takes integer it, real x, real y returns nothing
    call CreateItem(it, x, y)
endfunction
function zzDeath takes nothing returns nothing
    local unit u = GetTriggerUnit()
    local integer ut = GetUnitTypeId(u)
    local integer cnt = LoadInteger(zzHT, ut, 0)
    local integer k = 1
    loop
        exitwhen k > cnt
        if GetRandomInt(1, 100) <= LoadInteger(zzHT, ut, k * 3 - 1) then
            call zzMake(LoadInteger(zzHT, ut, k * 3 - 2), GetUnitX(u), GetUnitY(u))
        endif
        set k = k + 1
    endloop
    set u = null
endfunction
function zzInit takes nothing returns nothing
    call zzRegA(100, 'I001', 'n001')
    call zzRegA(5, 'I002', 'n001')
    call zzRegB('n002', 3, 'I003')
    call zzRegA(10, 'I004', 'H001')
    set zzT = CreateTrigger()
    call TriggerRegisterAnyUnitEventBJ(zzT, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddAction(zzT, function zzDeath)
endfunction
"""


def test_registry_positive_orders():
    d = C.ht_registry_drops(sc_of(BASE), UNITS, set(ITEMS))
    assert d.get("I001") == ["n001"]
    assert d.get("I002") == ["n001"]
    # thu tu tham so khac: (unit, chance, item)
    assert d.get("I003") == ["n002"]
    assert d.get("I004") == ["H001"]


def test_kind_slot_not_taken_as_item():
    # o n*3 luu loai (hang 0/1), khong phai item
    d = C.ht_registry_drops(sc_of(BASE), UNITS, set(ITEMS))
    assert set(d) == {"I001", "I002", "I003", "I004"}


def test_no_death_reader_negative():
    text = BASE.replace("call TriggerRegisterAnyUnitEventBJ(zzT, EVENT_PLAYER_UNIT_DEATH)",
                        "call TriggerRegisterAnyUnitEventBJ(zzT, EVENT_PLAYER_UNIT_SPELL_EFFECT)")
    assert C.ht_registry_drops(sc_of(text), UNITS, set(ITEMS)) == {}


def test_reader_without_item_creation_negative():
    text = BASE.replace("call zzMake(LoadInteger(zzHT, ut, k * 3 - 2), GetUnitX(u), GetUnitY(u))",
                        "set k = k")
    text = text.replace("call CreateItem(it, x, y)", "set x = y")
    assert C.ht_registry_drops(sc_of(text), UNITS, set(ITEMS)) == {}


def test_filters_items_units_and_player_heroes():
    extra = ("call zzRegA(10, 'I004', 'H001')\n    call zzRegA(10, 'I009', 'H00P')\n"
             "    call zzRegA(10, 'I008', 'n0ZZ')\n    call zzRegA(10, 'Z999', 'n003')\n"
             "    call zzRegA(10, 'I005', 'n003')")
    text = BASE.replace("call zzRegA(10, 'I004', 'H001')", extra)
    d = C.ht_registry_drops(sc_of(text), UNITS, set(ITEMS))
    assert d.get("I005") == ["n003"]
    assert "Z999" not in d
    assert "I008" not in d          # n0ZZ khong co trong unit_names
    orig = C.playable_hero_types
    try:
        C.playable_hero_types = lambda sc, un: {"H00P"}
        d2 = C.ht_registry_drops(sc_of(text), UNITS, set(ITEMS))
    finally:
        C.playable_hero_types = orig
    assert "I009" not in d2
    assert d2.get("I005") == ["n003"]


def test_deterministic_sorted():
    text = BASE.replace("call zzRegA(100, 'I001', 'n001')",
                        "call zzRegA(100, 'I001', 'n003')\n    call zzRegA(100, 'I001', 'n001')\n"
                        "    call zzRegA(100, 'I001', 'n002')")
    d = C.ht_registry_drops(sc_of(text), UNITS, set(ITEMS))
    assert d["I001"] == ["n001", "n002", "n003"]
    assert list(d) == sorted(d)
