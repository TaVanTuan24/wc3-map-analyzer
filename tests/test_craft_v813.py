# -*- coding: utf-8 -*-
"""v8.13: cong thuc theo chi so mang item, nang cap theo o hanh trang, xuat .pld khi map 0 cong thuc nhung co item.
Ten bien/ham trong fixture dat trung tinh de chung minh bo phan tich khong dua vao ten rieng cua map."""
import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C  # noqa: E402
import wc3_craft_pld as P  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ITEMS = {"I%03d" % i: "Item %d" % i for i in range(1, 12)}


def sc_of(text):
    return C.Script(C.norm_newlines(text.strip() + "\n"))


IDX = """
function setupArr takes nothing returns nothing
""" + "\n".join("set zzArr[%d]='I%03d'" % (i, i) for i in range(1, 12)) + """
endfunction
function zzCombine takes nothing returns nothing
set aa=1
set bb=7
set cc=2
if(zzHas())then
call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(), zzArr[aa]))
call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(), zzArr[bb]))
call CreateItemLoc(zzArr[cc], GetUnitLoc(GetTriggerUnit()))
return
endif
set aa=2
set bb=8
set cc=3
if(zzHas2())then
call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(), zzArr[aa]))
call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(), zzArr[bb]))
call CreateItemLoc(zzArr[cc], GetUnitLoc(GetTriggerUnit()))
return
endif
set aa=3
set bb=3
set bb=9
set cc=4
if(zzHas3())then
call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(), zzArr[aa]))
call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(), zzArr[bb]))
call CreateItemLoc(zzArr[cc], GetUnitLoc(GetTriggerUnit()))
return
endif
endfunction
"""


def test_index_var_recipes():
    recs = C.index_var_recipes(sc_of(IDX), ITEMS)
    got = {(next(iter(r["results"])), tuple(sorted(r["ingredients"].items()))) for r in recs}
    assert got == {("I002", (("I001", 1), ("I007", 1))),
                   ("I003", (("I002", 1), ("I008", 1))),
                   ("I004", (("I003", 1), ("I009", 1)))}


def test_index_var_recipes_needs_known_array():
    # mang khong phai item -> khong sinh cong thuc
    txt = IDX.replace("'I0", "'Z0")
    assert C.index_var_recipes(sc_of(txt), ITEMS) == []


SLOT = """
function zzCondA takes nothing returns boolean
return(GetItemTypeId(UnitItemInSlotBJ(GetSpellAbilityUnit(),bj_forLoopAIndex))=='I001')
endfunction
function zzCondB takes nothing returns boolean
return(GetItemTypeId(UnitItemInSlotBJ(GetTriggerUnit(),bj_forLoopAIndex))=='I005')and(GetItemTypeId(UnitItemInSlotBJ(GetTriggerUnit(),bj_forLoopBIndex))=='I005')and(UnitItemInSlotBJ(GetTriggerUnit(),bj_forLoopAIndex)!=UnitItemInSlotBJ(GetTriggerUnit(),bj_forLoopBIndex))
endfunction
function zzCondC takes nothing returns boolean
return(GetItemTypeId(UnitItemInSlotBJ(GetSpellAbilityUnit(),bj_forLoopAIndex))=='I007')
endfunction
function zzUp takes nothing returns nothing
if(zzNear())then
if(zzCondA())then
call RemoveItem(UnitItemInSlotBJ(GetSpellAbilityUnit(),bj_forLoopAIndex))
call CreateItemLoc('I002', udg_P)
else
if(zzCondC())then
call CreateItemLoc('I008', udg_P)
endif
endif
endif
endfunction
function zzFuse takes nothing returns nothing
if(zzCondB())then
call RemoveItem(UnitItemInSlotBJ(GetTriggerUnit(),bj_forLoopAIndex))
call RemoveItem(UnitItemInSlotBJ(GetTriggerUnit(),bj_forLoopBIndex))
call CreateItemLoc('I006', udg_P)
endif
endfunction
function zzOther takes nothing returns nothing
if(zzCondA())then
call RemoveItem(UnitItemInSlotBJ(GetSpellAbilityUnit(),bj_forLoopAIndex))
call CreateItemLoc('I003', udg_P)
endif
endfunction
"""


def test_slot_upgrade_recipes():
    recs = C.slot_upgrade_recipes(sc_of(SLOT), ITEMS)
    got = {(next(iter(r["results"])), tuple(sorted(r["ingredients"].items()))) for r in recs}
    assert ("I002", (("I001", 1),)) in got
    assert ("I006", (("I005", 2),)) in got          # ghep 2 vien giong nhau
    assert ("I003", (("I001", 1),)) in got
    assert not any(r[0] == "I008" for r in got)     # nhanh else khong xoa o -> khong phai cong thuc


def _exporter():
    spec = importlib.util.spec_from_file_location("wc3_craft_f8_export_v813", os.path.join(ROOT, "tools", "wc3_craft_f8_export.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _DB:
    def __init__(self, recipes, items):
        self.recipes = recipes
        self.items = items


def test_export_zero_recipes_with_items(tmp_path, monkeypatch):
    E = _exporter()
    mp = tmp_path / "m.w3x"
    mp.write_bytes(b"x")
    out = tmp_path / "o.pld"
    calls = []
    monkeypatch.setattr(P, "db_from_map", lambda path, log=None: _DB([], {"I001": {}}))
    monkeypatch.setattr(P, "export_craft_pld", lambda db, p, map_name="": calls.append(p) or dict(
        recipe_count=0, item_count=1, uid_item_count=1, size_bytes=1, out_path=p, map_name="m", carrier="Agyv"))
    rc = E.main([str(mp), str(out), "--no-pause"])
    assert rc == 0 and calls == [str(out)]


def test_export_zero_recipes_zero_items_still_refused(tmp_path, monkeypatch):
    E = _exporter()
    mp = tmp_path / "m.w3x"
    mp.write_bytes(b"x")
    monkeypatch.setattr(P, "db_from_map", lambda path, log=None: _DB([], {}))
    monkeypatch.setattr(P, "export_craft_pld", lambda *a, **k: (_ for _ in ()).throw(AssertionError("khong duoc xuat")))
    assert E.main([str(mp), str(tmp_path / "o.pld"), "--no-pause"]) == 4
