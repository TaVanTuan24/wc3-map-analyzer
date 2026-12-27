# -*- coding: utf-8 -*-
"""v8.18: RandomDistAddItem voi ti le la ky tu JASS ('d' = 100) / hex / bieu thuc, item rawcode thap phan;
mang loai unit toan cuc (GetUnitTypeId(GetDyingUnit()) == arr[k]). Ten bien/ham trong fixture dat trung tinh."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C  # noqa: E402

ITEMS = {"I001", "I002", "I003", "I0C3"}
UNITS = {"n001": "Wolf", "n002": "Bear", "n003": "Boar"}


def sc_of(text):
    return C.Script(C.norm_newlines(text.strip() + "\n"))


def test_chance_forms():
    assert C._rd_chance("100") == 100
    assert C._rd_chance(" 25 ") == 25
    assert C._rd_chance("'d'") == 100
    assert C._rd_chance("'2'") == 50
    assert C._rd_chance("'x'") == 120
    assert C._rd_chance("$64") == 100
    assert C._rd_chance("0x32") == 50
    assert C._rd_chance("(40)") == 40
    assert C._rd_chance("zzChance") == -1


def test_chance_zero_or_empty_rejected():
    assert C._rd_chance("0") is None
    assert C._rd_chance("") is None
    assert C._rd_chance("$0") is None
    assert C._rd_chance("-1") is None


def test_item_token_decimal_rawcode():
    assert C._rd_item_token("'I001'", ITEMS) == "I001"
    assert C._rd_item_token(str(int.from_bytes(b"I0C3", "big")), ITEMS) == "I0C3"
    # rawcode thap phan khong thuoc item_ids -> bo
    assert C._rd_item_token(str(int.from_bytes(b"n001", "big")), ITEMS) is None
    assert C._rd_item_token("-1", ITEMS) is None


DROP_FN = """
function Unit000001_DropItems takes nothing returns nothing
    call RandomDistReset()
    call RandomDistAddItem('I001', 'd')
    call RandomDistAddItem('I002', 0x19)
    call RandomDistAddItem('I003', 0)
    call RandomDistAddItem(-1, 50)
    set zzId = RandomDistChoose()
    call UnitDropItem(GetTriggerUnit(), zzId)
endfunction
function main takes nothing returns nothing
    set zzU = CreateUnit(Player(15), 'n001', 0, 0, 0)
    set zzT = CreateTrigger()
    call TriggerRegisterUnitEvent(zzT, zzU, EVENT_UNIT_DEATH)
    call TriggerAddAction(zzT, function Unit000001_DropItems)
endfunction
"""


def _drops(src, iid):
    return [x for x in src.get(iid, []) if x.get("kind") == "drop"]


def test_jass_sources_char_and_hex_chance():
    sc = sc_of(DROP_FN)
    src = C.jass_sources(sc, {}, dict(UNITS), [], set())
    d1 = _drops(src, "I001")
    assert d1 and "(100%)" in d1[0]["text"] and d1[0]["ref"] == "Unit000001_DropItems"
    assert "n001" in (d1[0].get("uids") or [])
    d2 = _drops(src, "I002")
    assert d2 and "(25%)" in d2[0]["text"]
    # ti le 0 -> khong ghi nguon roi
    assert not _drops(src, "I003")


def test_jass_sources_numeric_chance_unchanged():
    sc = sc_of(DROP_FN.replace("'I001', 'd'", "'I001', 60"))
    src = C.jass_sources(sc, {}, dict(UNITS), [], set())
    d1 = _drops(src, "I001")
    assert d1 and "(60%)" in d1[0]["text"]


ARR = """
function zzSetup takes nothing returns nothing
    set zzType[1] = 'n001'
    set zzType[2] = 'n002'
    set zzType[3] = 'n003'
    set zzType[3] = 'n002'
endfunction
function zzCond takes nothing returns boolean
    return GetUnitTypeId(GetDyingUnit()) == zzType[1] or zzType[2] == GetUnitTypeId(GetTriggerUnit())
endfunction
function zzCondBad takes nothing returns boolean
    return GetUnitTypeId(GetDyingUnit()) == zzType[3]
endfunction
"""


def test_unit_type_array_lookup():
    sc = sc_of(ARR)
    arr = C._unit_type_arrays(sc)
    assert arr["zzType"][1] == "n001" and arr["zzType"][2] == "n002"
    # o gan 2 gia tri khac nhau -> bo
    assert 3 not in arr["zzType"]
    dp = r"(?:GetTriggerUnit\s*\(\s*\)|GetDyingUnit\s*\(\s*\))"
    got = C._pd_cond_units(sc, "zzCond()")
    assert {"n001", "n002"} <= got
    assert C._arr_cond_units(sc, "GetUnitTypeId(GetDyingUnit()) == zzType[3]", dp) == set()


def test_unit_type_array_negative_non_death_unit():
    sc = sc_of(ARR)
    dp = r"(?:GetTriggerUnit\s*\(\s*\)|GetDyingUnit\s*\(\s*\))"
    assert C._arr_cond_units(sc, "GetUnitTypeId(zzKiller) == zzType[1]", dp) == set()
    assert C._arr_cond_units(sc, "set zzType[1] = 'n001'", dp) == set()


def test_deterministic_sorted_arrays():
    sc1 = sc_of(ARR)
    sc2 = sc_of(ARR)
    assert C._unit_type_arrays(sc1) == C._unit_type_arrays(sc2)
    assert list(C._unit_type_arrays(sc1)["zzType"]) == sorted(C._unit_type_arrays(sc1)["zzType"])
