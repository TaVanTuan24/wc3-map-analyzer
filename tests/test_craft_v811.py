# -*- coding: utf-8 -*-
"""v8.11: bang roi nhieu lop (chi so item -> pool/nhom -> trigger chet Boss / loai quai -> bang dang ky unit), kieu TKoK.
Ten ham/bien trong fixture co tinh dat khac TKoK de chung minh bo phan tich khong dua vao ten."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_craft as C  # noqa: E402


def dec(s):
    return str(int.from_bytes(s.encode(), "big"))


ITEMS = {"I%03d" % k for k in range(0, 40)} | {"I0%02X" % k for k in range(0x10, 0x30)}
UNITS = {"n%03d" % k for k in range(0, 30)} | {"hfoo"}


def sc_of(text):
    return C.Script(C.norm_newlines(text.strip() + "\n"))


def _items_block():
    L = ["set kk=1"]
    # 30 item: I000.. ; nhom (g)*50 ; pool
    for k in range(30):
        iid = "I%03d" % k
        L.append("set zz[kk]=mkItem(\"n%d\",%s)" % (k, dec(iid)))
        g = 3 * (k // 10) + (k % 3)          # boss k//10 -> nhom 3b, 3b+1, 3b+2
        L.append("set gg[(%d)*(50)+q]=zz[kk]" % g)
        if k < 6:
            L.append("set pp[q]=zz[kk]")
        L.append("set q=q+1")
        L.append("set kk=kk+1")
    return "\n".join(L)


def _units_block():
    L = ["set s=1", "set z=9"]
    for k in range(20):
        uid = "n%03d" % k
        L.append("set rr[s]=mkUnit(%s,z,s)" % dec(uid))
        L.append("set s=s+1")
    # boss: bi danh aa[bid]=s
    L += ["set bid=1", "set aa[bid]=s", "set rr[aa[bid]]=mkUnit(%s,3,aa[bid])" % dec("n020"), "set s=s+1",
          "set bid=bid+1", "set aa[bid]=s", "set rr[aa[bid]]=mkUnit(%s,3,aa[bid])" % dec("n021"), "set s=s+1"]
    # trigger chet boss 1 -> action BAct (goi SEL(0)); boss 2 -> action CAct (goi SEL(1))
    L += ["set tg=CreateTrigger()", "call TriggerAddAction(tg,function BAct)", "set fld[rr[aa[1]]]=tg",
          "set tg2=CreateTrigger()", "call TriggerAddAction(tg2,function CAct)", "set fld[rr[aa[2]]]=tg2"]
    return "\n".join(L)


HEAD = """
function mkItem takes string a,integer b returns integer
return 0
endfunction
function mkUnit takes integer a,integer b,integer c returns integer
return 0
endfunction
function sel takes integer b,integer n returns nothing
local integer g0=b*3
local integer g1=g0+1
local integer g2=g1+1
set it=gg[(g0)*(50)+1]
set it=gg[(g1)*(50)+1]
set it=gg[(g2)*(50)+1]
endfunction
function BAct takes nothing returns nothing
call sel(0,1)
endfunction
function CAct takes nothing returns nothing
call sel(1,1)
endfunction
function catDrop takes integer e returns nothing
if ct[rr[e]]==9 then
call mk(pp[GetRandomInt(1,6)])
endif
endfunction
"""


def fixture():
    return HEAD + "function Init takes nothing returns nothing\n" + _items_block() + "\n" + _units_block() + "\nendfunction\n"


def test_layered_boss_groups_and_category_pools():
    sc = sc_of(fixture())
    d = C.layered_drops(sc, UNITS, ITEMS)
    # boss 1 (n020) -> nhom 0,1,2 = item k 0..9
    for k in range(10):
        assert "n020" in d.get("I%03d" % k, []), k
    # boss 2 (n021) -> nhom 3,4,5 = item k 10..19
    for k in range(10, 20):
        assert "n021" in d.get("I%03d" % k, []), k
    assert "n021" not in d.get("I000", [])
    # loai 9 -> pool pp = item 0..5 cho 20 quai n000..n019
    for k in range(20):
        assert "n%03d" % k in d.get("I003", []), k
    assert "n000" not in d.get("I008", [])


def test_layered_requires_tables():
    # khong co bang dang ky unit -> khong sinh nguon roi
    txt = HEAD + "function Init takes nothing returns nothing\n" + _items_block() + "\nendfunction\n"
    assert C.layered_drops(sc_of(txt), UNITS, ITEMS) == {}
    # khong co bang chi so item -> rong
    txt = HEAD + "function Init takes nothing returns nothing\n" + _units_block() + "\nendfunction\n"
    assert C.layered_drops(sc_of(txt), UNITS, ITEMS) == {}


def test_layered_ignores_unknown_rawcodes():
    sc = sc_of(fixture())
    # neu rawcode item khong nam trong item_ids thi khong nhan bang chi so
    assert C.layered_drops(sc, UNITS, {"zzzz"}) == {}
