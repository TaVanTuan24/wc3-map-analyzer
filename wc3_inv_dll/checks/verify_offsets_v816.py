#!/usr/bin/env python3
# v8.16: doc truc tiep cac mau AOBDEF(...) trong wc3_inv18_standalone.c (Python va C luon dong bo)
# va kiem tra moi mau khop DUNG 1 lan trong .text da giai ma cua ban 1.31.1.12164 (va 12173 neu co dump).
# In RVA (dia chi - 0x400000). Thoat khac 0 neu co mau khong khop dung 1 lan.
import os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src", "wc3_inv18_standalone.c")
IB = 0x400000
DUMPS = [
    ("1.31.1.12164", "/workspace/wc3_inv_dll/dump86live_12164.bin", True),
    ("1.31.1.12173", "/workspace/wc3_inv_dll/dump86live.bin", False),
]

def parse_aobdefs(path):
    t = open(path, encoding="utf-8").read()
    defs = re.findall(r'^\s*AOBDEF\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\)\s*,?\s*$', t, re.M)
    if not defs:
        sys.exit("FAIL: khong tim thay AOBDEF trong " + path)
    return defs

def sections(img):
    e = struct.unpack_from("<I", img, 0x3C)[0]
    assert img[e:e + 4] == b"PE\0\0", "khong phai PE"
    ns = struct.unpack_from("<H", img, e + 6)[0]
    so = struct.unpack_from("<H", img, e + 20)[0]
    stamp = struct.unpack_from("<I", img, e + 8)[0]
    out = []
    for i in range(ns):
        o = e + 24 + so + 40 * i
        nm = img[o:o + 8].rstrip(b"\0").decode("latin1")
        vs, va = struct.unpack_from("<II", img, o + 8)
        out.append((nm, va, vs))
    return stamp, out

def pat_regex(p):
    parts = []
    for tok in p.split():
        if tok == "??":
            parts.append(b".")
        else:
            assert re.fullmatch(r"[0-9A-F]{2}", tok), tok
            parts.append(re.escape(bytes([int(tok, 16)])))
    return b"".join(parts)

def scan(img, lo, hi, rx):
    # dem ca cac lan khop chong lan (giong vong quet tung byte cua DLL)
    hits, pos = [], lo
    while True:
        m = re.compile(rx, re.S).search(img, pos, hi)
        if not m:
            return hits
        hits.append(m.start())
        pos = m.start() + 1

RTTI_NEW = [".?AVCSimpleGlueFrame@@", ".?AVCSpriteFrame@@", ".?AVCSimpleFrame@@"]

def u32(img, off):
    return struct.unpack_from("<I", img, off)[0]

def rtti_check(img, secs, name):
    """MSVC RTTI giong DLL: ten TD -> COL (sig 0, offset 0, tro toi TD) -> vtable (slot truoc la COL, slot dau la ham trong .text)."""
    text = [x for x in secs if x[0] == ".text"][0]
    tlo, thi = text[1], text[1] + text[2]
    needle = name.encode() + b"\0"
    tds, pos = [], 0
    while True:
        i = img.find(needle, pos)
        if i < 0:
            break
        if not (tlo <= i < thi):
            tds.append(i - 8)
        pos = i + 1
    cols = []
    for td in tds:
        want = struct.pack("<I", IB + td)
        pos = 0
        while True:
            i = img.find(want, pos)
            if i < 0:
                break
            pos = i + 1
            if i & 3 or i < 12 or tlo <= i < thi:
                continue
            if u32(img, i - 12) == 0 and u32(img, i - 8) == 0:
                cols.append(i - 12)
    vts = []
    for col in cols:
        want = struct.pack("<I", IB + col)
        pos = 0
        while True:
            i = img.find(want, pos)
            if i < 0:
                break
            pos = i + 1
            if i & 3 or tlo <= i < thi or i + 8 > len(img):
                continue
            f0 = u32(img, i + 4)
            if IB + tlo <= f0 < IB + thi:
                vts.append(i + 4)
    return len(tds), len(cols), vts

def main():
    defs = parse_aobdefs(SRC)
    print("AOBDEF trong %s: %d mau" % (os.path.relpath(SRC, os.path.dirname(HERE)), len(defs)))
    ok = True
    for label, path, required in DUMPS:
        if not os.path.exists(path):
            print("== %s: %s khong co%s" % (label, path, " (BAT BUOC)" if required else " (bo qua)"))
            ok = ok and not required
            continue
        img = open(path, "rb").read()
        stamp, secs = sections(img)
        text = [s for s in secs if s[0] == ".text"][0]
        lo, hi = text[1], min(len(img), text[1] + text[2])
        print("== %s: %s  TimeDateStamp=%08X  .text RVA %07X..%07X" % (label, path, stamp, lo, hi))
        for name, p in defs:
            hits = scan(img, lo, hi, pat_regex(p))
            good = len(hits) == 1
            ok = ok and good
            print("  [%s] %-15s match_count=%d  RVA=%s" % ("OK" if good else "FAIL", name, len(hits),
                  " ".join("%07X" % h for h in hits[:4]) if hits else "-"))
        for nm in RTTI_NEW:
            ntd, ncol, vts = rtti_check(img, secs, nm)
            good = ntd == 1 and ncol == 1 and len(vts) == 1
            ok = ok and good
            print("  [%s] RTTI %-24s TD=%d COL=%d vtable=%d  RVA=%s" % ("OK" if good else "FAIL", nm, ntd, ncol, len(vts),
                  " ".join("%07X" % v for v in vts[:4]) if vts else "-"))
    print("verify_offsets_v816:", "PASS" if ok else "FAIL")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
