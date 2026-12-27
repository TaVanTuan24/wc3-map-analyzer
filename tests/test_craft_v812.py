# -*- coding: utf-8 -*-
"""v8.12: drop gan tren unit dat san (CreateUnit + EVENT_UNIT_DEATH -> RandomDistAddItem) va drop set trong war3mapUnits.doo.
Ten bien/ham trong fixture dat trung tinh de chung minh bo phan tich khong dua vao ten rieng cua map."""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C  # noqa: E402

ITEMS = {"I001", "I002", "I003", "ratc"}
UNITS = {"hfoo": "Boss A", "nbar": "Creep B", "nzzz": "Creep C", "Hpal": "Paladin"}


def sc_of(text):
    return C.Script(C.norm_newlines(text.strip() + "\n"))


DROP_A = """
function zzDropA takes nothing returns nothing
local unit trigUnit = GetTriggerUnit()
call RandomDistReset()
call RandomDistAddItem('I001', 60)
call RandomDistAddItem('I002', 40)
call RandomDistAddItem(-1, 10)
set itemID = RandomDistChoose()
call UnitDropItem(trigUnit, itemID)
endfunction
"""

SCRIPT = DROP_A + """
function main takes nothing returns nothing
local unit u
local trigger t
set u = CreateUnit(p, 'hfoo', 0., 0., 0.)
set t = CreateTrigger()
call TriggerRegisterUnitEvent(t, u, EVENT_UNIT_DEATH)
call TriggerRegisterUnitEvent(t, u, EVENT_UNIT_CHANGE_OWNER)
call TriggerAddAction(t, function zzDropA)
set gg_unit_nbar_0007 = CreateUnit(p, 'nbar', 1., 1., 0.)
set t = CreateTrigger()
call TriggerRegisterUnitEvent(t, gg_unit_nbar_0007, EVENT_UNIT_DEATH)
call TriggerAddAction(t, function zzDropA)
set u = CreateUnit(p, 'nzzz', 2., 2., 0.)
endfunction
"""


def test_we_unit_death_drops_links_created_units():
    sc = sc_of(SCRIPT)
    got = C.we_unit_death_drops(sc, UNITS, ITEMS)
    assert got.get("I001") == ["hfoo", "nbar"]
    assert got.get("I002") == ["hfoo", "nbar"]
    assert "nzzz" not in {u for us in got.values() for u in us}


def test_we_unit_death_drops_skips_unknown_items():
    sc = sc_of(SCRIPT.replace("'I002'", "'XXXX'"))
    got = C.we_unit_death_drops(sc, UNITS, ITEMS)
    assert "XXXX" not in got
    assert got.get("I001") == ["hfoo", "nbar"]


def _unit_record(uid, sets, sub=11, skin=False, rflag=0, ver=8):
    b = bytearray()
    b += uid.encode("latin1")
    b += struct.pack("<i", 0)
    b += struct.pack("<ffffff", 0, 0, 0, 0, 1, 1)
    b += struct.pack("<f", 1)
    if skin:
        b += uid.encode("latin1")
    b += struct.pack("<B", 2)
    b += struct.pack("<i", 0)
    b += b"\x00\x00"
    b += struct.pack("<ii", -1, -1)
    if sub >= 11:
        b += struct.pack("<i", -1)
    b += struct.pack("<i", len(sets))
    for st in sets:
        b += struct.pack("<i", len(st))
        for iid, ch in st:
            b += iid.encode("latin1") + struct.pack("<i", ch)
    b += struct.pack("<i", 0) + struct.pack("<f", -1.0) + struct.pack("<i", 1)
    if sub >= 11:
        b += struct.pack("<iii", 0, 0, 0)
    b += struct.pack("<i", 0)  # inventory
    b += struct.pack("<i", 0)  # abilities
    b += struct.pack("<i", rflag)
    if rflag == 0 and ver < 8:
        b += b"\x00\x00\x00"
    if sub >= 11:
        b += struct.pack("<i", 0)
    b += struct.pack("<iii", -1, -1, 1)
    return bytes(b)


def _doo(records, ver=8, sub=11):
    return b"W3do" + struct.pack("<iii", ver, sub, len(records)) + b"".join(records)


def test_parse_units_doo_sub11_with_and_without_skin():
    recs = [_unit_record("hfoo", [[("I001", 100)], [("I003", 50)]]),
            _unit_record("nbar", [[("ratc", 100)]])]
    p = C.parse_units_doo(_doo(recs))
    assert p and len(p["units"]) == 2
    assert p["units"][0]["id"] == "hfoo"
    assert p["units"][0]["sets"][0][0][0] == "I001"
    recs2 = [_unit_record("hfoo", [[("I002", 100)]], skin=True),
             _unit_record("nbar", [], skin=True)]
    p2 = C.parse_units_doo(_doo(recs2))
    assert p2 and p2["units"][0]["sets"][0][0][0] == "I002"


def test_parse_units_doo_v7_sub9():
    rec = _unit_record("nbar", [[("I003", 100)]], sub=9, ver=7)
    p = C.parse_units_doo(_doo([rec], ver=7, sub=9) + b"\x00")
    assert p and p["units"][0]["id"] == "nbar"
    assert p["units"][0]["sets"] == [[("I003", 100)]]


def test_doo_unit_drops_filters_items(tmp_path, monkeypatch):
    blob = _doo([_unit_record("hfoo", [[("I001", 100), ("ZZZZ", 10)]]),
                 _unit_record("sloc", [[("I002", 100)]])])
    monkeypatch.setattr(C, "_read_map_file", lambda path, name: blob if name == "war3mapUnits.doo" else None)
    got = C.doo_unit_drops("dummy.w3x", UNITS, ITEMS)
    assert got == {"I001": ["hfoo"]}
