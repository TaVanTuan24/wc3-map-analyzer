#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sinh khoi JASS tu dong (giua 2 marker) trong jass/wc3mm_custom_ui.j:
  - wc3mm_BL0..BLn : danh sach rawcode item/unit GOC WC3 1.31 (builtin_ids.json, lay tu assets/wc3_builtin.zip)
  - wc3mm_InitCatalog : thu tu quet (job) theo uu tien
Chay lai moi khi doi danh sach tien to / builtin:  python3 gen_jass_tables.py
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
JASS = os.path.join(HERE, "jass", "wc3mm_custom_ui.j")
BEGIN = "// <<WC3MM_GENERATED_BEGIN>>"
END = "// <<WC3MM_GENERATED_END>>"
B36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
RACES = "HhNnEeOoUu"

# (kind, prefix, mode)  kind 0 item, 1 unit, 2 item xac minh bang CreateItem; mode 0 = 0-9A-Z x 0-9A-Z, 1 = 0-9A-Z x a-z
HOT = [(0, p, 0) for p in ("I0", "I1", "I2", "I3", "i0")] + \
      [(1, p, 0) for p in ("H0", "h0", "h1", "N0", "n0", "n1", "E0", "e0", "O0", "o0", "U0", "u0")]


def jobs():
    out = list(HOT)
    seen = {p for _, p, _ in out}
    for c in B36:
        if "I" + c not in seen:
            out.append((0, "I" + c, 0))
    for c in "123456789":
        out.append((0, "i" + c, 0))
    for p in ("G0", "GE", "GQ", "GR", "GW"):   # tien to item kieu YDWE quan sat trong map that
        out.append((2, p, 0))
    for r in RACES:
        for c in "0123456789":
            if r + c not in seen:
                out.append((1, r + c, 0))
    for k, p, _ in HOT:                           # ky tu thu 4 chu thuong (vd n03d)
        out.append((k, p, 1))
    return out


def load_builtin():
    with open(os.path.join(HERE, "builtin_ids.json"), encoding="utf-8") as fh:
        d = json.load(fh)
    for i in d["items"] + d["units"]:
        assert re.match(r"^[A-Za-z0-9]{4}$", i), i
    return d["items"], d["units"]


def generate():
    items, units = load_builtin()
    ids = items + units
    L = [BEGIN, "// Danh sach rawcode item (%d) + unit (%d) goc WC3 - quet truoc tien, hien sau muc custom" % (len(items), len(units))]
    per = 300
    nf = 0
    for s in range(0, len(ids), per):
        L.append("function wc3mm_BL%d takes nothing returns nothing" % nf)
        for n in range(s, min(s + per, len(ids))):
            L.append("    set wc3mm_blId[%d] = '%s'" % (n, ids[n]))
        L.append("endfunction")
        L.append("")
        nf += 1
    J = jobs()
    L.append("function wc3mm_InitCatalog takes nothing returns nothing")
    for f in range(nf):
        L.append("    call wc3mm_BL%d()" % f)
    L.append("    set wc3mm_blItemN = %d" % len(items))
    L.append("    set wc3mm_blN = %d" % len(ids))
    L.append("    set wc3mm_scTotal = wc3mm_blN")
    for k, p, m in J:
        L.append("    call wc3mm_AddJob(%d, %d, %d, %d)  // %s%s" % (k, ord(p[0]), ord(p[1]), m, p, "" if m == 0 else " +a-z"))
    L += ["    set wc3mm_blPos = 0", "    set wc3mm_scJob = 0", "    set wc3mm_scPos = 0", "    set wc3mm_scProc = 0",
          "    set wc3mm_scDone = false", "    set wc3mm_scTmr = CreateTimer()",
          "    call TimerStart(wc3mm_scTmr, 0.01, true, function wc3mm_ScanStep)", "endfunction", END]
    return "\n".join(L), len(ids), J


def main():
    txt = open(JASS, encoding="utf-8").read()
    block, n, J = generate()
    a, b = txt.index(BEGIN), txt.index(END) + len(END)
    txt = txt[:a] + block + txt[b:]
    with open(JASS, "w", encoding="utf-8") as fh:
        fh.write(txt)
    total = n + sum(1296 if m == 0 else 936 for _, _, m in J)
    print("builtin %d, jobs %d, tong ma quet %d" % (n, len(J), total))


if __name__ == "__main__":
    main()
