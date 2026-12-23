#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sinh khoi JASS tu dong (giua 2 marker) trong jass/wc3mm_custom_ui.j:
  - wc3mm_BL0..BLn   : rawcode item/unit GOC WC3 1.31 (builtin_ids.json; da loai bo building)
  - wc3mm_InitCatalog: bang ma ASCII 0-9A-Z, vi tri tham do (probe), danh sach job tien to

  python3 gen_jass_tables.py            # sinh lai khoi JASS tu builtin_ids.json
  python3 gen_jass_tables.py --refresh  # doc lai assets/wc3_builtin.zip -> builtin_ids.json roi sinh

Chien luoc quet (do tren 7 map RPG that: recall 100%, trung binh ~36k ma thay vi 212.732):
  * HOT (16 tien to pho bien nhat) + G* : quet du 1296 ma.
  * Tien to hiem: tham do 39 ma (xx00..xx0Z, xx10, xxA0, xxAA); co doi tuong -> quet du 1296.
  * Tien to co doi tuong: tham do ky tu 4 chu thuong (xx0a..xx9z, 260 ma); co -> quet not 676 ma.
"""
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
JASS = os.path.join(HERE, "jass", "wc3mm_custom_ui.j")
BUILTIN = os.path.join(HERE, "builtin_ids.json")
BEGIN = "// <<WC3MM_GENERATED_BEGIN>>"
END = "// <<WC3MM_GENERATED_END>>"
B36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
RACES = "HhNnEeOoUu"
HOT_ITEMS = ("I0", "I1", "I2", "i0")
HOT_UNITS = ("H0", "h0", "h1", "N0", "n0", "n1", "E0", "e0", "O0", "o0", "U0", "u0")
G_ITEMS = ("G0", "GE", "GQ", "GR", "GW")      # item kieu YDWE (xac minh bang CreateItem chi khi co ten)
PROBE = ["0" + c for c in B36] + ["10", "A0", "AA"]


def probe_positions():
    return [B36.index(p[0]) * 36 + B36.index(p[1]) for p in PROBE]


def jobs():
    """-> [(kind, prefix, full)]  kind 0 item, 1 unit, 2 item can CreateItem; full = quet du khong tham do."""
    out = [(0, p, True) for p in HOT_ITEMS] + [(1, p, True) for p in HOT_UNITS] + [(2, p, True) for p in G_ITEMS]
    seen = {p for _, p, _ in out}
    for c in B36:
        if "I" + c not in seen:
            out.append((0, "I" + c, False))
    for c in "123456789":
        if "i" + c not in seen:
            out.append((0, "i" + c, False))
    for r in RACES:
        for c in "0123456789":
            if r + c not in seen:
                out.append((1, r + c, False))
    return out


# ------------------------------------------------------------------ builtin list
def _slk(text):
    rows, y = {}, None
    for line in text.splitlines():
        p = line.split(";")
        if p[0] != "C":
            continue
        d = {q[0]: q[1:] for q in p[1:] if q}
        if "Y" in d:
            y = int(d["Y"])
        if "X" in d and "K" in d:
            rows.setdefault(y, {})[int(d["X"])] = d["K"].strip('"')
    hdr = rows.get(1, {})
    out = {}
    for yy, r in rows.items():
        if yy == 1:
            continue
        rec = {hdr.get(k): v for k, v in r.items()}
        key = rec.get(hdr.get(1))
        if key and len(key) == 4:
            out[key] = rec
    return out


def refresh_builtin(zip_path=None):
    z = zipfile.ZipFile(zip_path or os.path.join(REPO, "assets", "wc3_builtin.zip"))

    def T(n):
        return z.read("data/Units/" + n).decode("utf-8", "replace")

    def sections(n):
        return set(re.findall(r"^\[([A-Za-z0-9]{4})\]", T(n), re.M))

    items = sections("ItemStrings.txt") | sections("ItemFunc.txt") | set(_slk(T("ItemData.slk")))
    units = set()
    for n in z.namelist():
        if re.match(r".*Unit(Strings|Func)\.txt$", n.split("/")[-1]):
            units |= sections(n.split("/")[-1])
    bal = _slk(T("UnitBalance.slk"))
    units |= set(_slk(T("UnitData.slk"))) | set(_slk(T("unitUI.slk"))) | set(bal)
    items -= units
    units.discard("Aimp")                      # ma ability (Vorpal Blades), khong phai unit
    bldg = sorted(k for k, v in bal.items() if v.get("isbldg") == "1")

    def scanned(i):
        return bool(re.match(r"^(I[0-9A-Z]|i[0-9]|G[0EQRW]|[HhEeOoUuNn][0-9])[0-9A-Z][0-9A-Za-z]$", i))
    items = sorted(i for i in items if not scanned(i))
    units = sorted(u for u in units if not scanned(u) and u not in bldg)
    with open(BUILTIN, "w", encoding="utf-8") as fh:
        json.dump({"items": items, "units": units, "stock_buildings_excluded": bldg}, fh, indent=0)
    return items, units, bldg


def load_builtin():
    with open(BUILTIN, encoding="utf-8") as fh:
        d = json.load(fh)
    for i in d["items"] + d["units"]:
        assert re.match(r"^[A-Za-z0-9]{4}$", i), i
    return d["items"], d["units"]


def generate():
    items, units = load_builtin()
    ids = items + units
    L = [BEGIN, "// Rawcode goc WC3: %d item + %d unit (da bo building) - quet truoc, hien sau muc custom" % (len(items), len(units))]
    per, nf = 300, 0
    for s in range(0, len(ids), per):
        L.append("function wc3mm_BL%d takes nothing returns nothing" % nf)
        for n in range(s, min(s + per, len(ids))):
            L.append("    set wc3mm_blId[%d] = '%s'" % (n, ids[n]))
        L += ["endfunction", ""]
        nf += 1
    J = jobs()
    L.append("function wc3mm_InitCatalog takes nothing returns nothing")
    L.append("    local integer i = 0")
    for f in range(nf):
        L.append("    call wc3mm_BL%d()" % f)
    L.append("    set wc3mm_blItemN = %d" % len(items))
    L.append("    set wc3mm_blN = %d" % len(ids))
    L.append("    loop")
    L.append("        exitwhen i >= 36")
    L.append("        if i < 10 then")
    L.append("            set wc3mm_b36[i] = 48 + i")
    L.append("        else")
    L.append("            set wc3mm_b36[i] = 55 + i")
    L.append("        endif")
    L.append("        set i = i + 1")
    L.append("    endloop")
    for n, pos in enumerate(probe_positions()):
        L.append("    set wc3mm_prb[%d] = %d" % (n, pos))
        L.append("    set wc3mm_isPrb[%d] = true" % pos)
    L.append("    set wc3mm_prbN = %d" % len(PROBE))
    for k, p, full in J:
        L.append("    call wc3mm_AddJob(%d, %d, %d, %s)  // %s" % (k, ord(p[0]), ord(p[1]), "true" if full else "false", p))
    L += ["    set wc3mm_blPos = 0", "    set wc3mm_scJob = 0", "    set wc3mm_scPos = 0", "    set wc3mm_scPhase = 0",
          "    set wc3mm_scDone = false",
          "    // Hoan quet SCAN_DELAY giay de map khoi dong muot (mo F7 som thi quet ngay)",
          "    call TimerStart(CreateTimer(), wc3mm_SCAN_DELAY, false, function wc3mm_ScanDelayed)",
          "endfunction", END]
    return "\n".join(L), len(ids), J


def simulate(exists):
    """Mo phong dung may trang thai wc3mm_ScanStep. exists: set rawcode co trong map.
    -> (so ma da kiem tra, tap ma tim thay)."""
    pr = probe_positions()
    prs = set(pr)
    low = "abcdefghijklmnopqrstuvwxyz"
    codes, found = 0, set()

    def code(p, pos):
        return p + B36[pos // 36] + B36[pos % 36]

    def lcode(p, q):
        return p + B36[q // 26] + low[q % 26]

    def tst(c):
        nonlocal codes
        codes += 1
        if c in exists:
            found.add(c)
            return True
        return False
    for _, p, full in jobs():
        hits = 0
        if not full:
            hits = sum(tst(code(p, pos)) for pos in pr)
            if not hits:
                continue
        hits += sum(tst(code(p, pos)) for pos in range(1296) if full or pos not in prs)
        if not hits:
            continue
        if sum(tst(lcode(p, q)) for q in range(260)):
            for q in range(260, 936):
                tst(lcode(p, q))
    return codes, found


def scan_space(i):
    return bool(re.match(r"^(I[0-9A-Z]|i[0-9]|G[0EQRW]|[HhEeOoUuNn][0-9])[0-9A-Z][0-9A-Za-z]$", i))


def main():
    if "--refresh" in sys.argv:
        i, u, b = refresh_builtin()
        print("builtin: %d item, %d unit, bo %d building" % (len(i), len(u), len(b)))
    txt = open(JASS, encoding="utf-8").read()
    block, n, J = generate()
    a, b = txt.index(BEGIN), txt.index(END) + len(END)
    txt = txt[:a] + block + txt[b:]
    with open(JASS, "w", encoding="utf-8") as fh:
        fh.write(txt)
    full = sum(1 for _, _, f in J if f)
    print("builtin %d, jobs %d (%d quet du, %d tham do %d ma)" % (n, len(J), full, len(J) - full, len(PROBE)))


if __name__ == "__main__":
    main()
