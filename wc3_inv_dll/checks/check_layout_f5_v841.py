#!/usr/bin/env python3
# v8.41 (tu v8.36): HK_ROWS dong. v8.34: trang phim tat F5 (wc3qol_HkBuildUI) 0.580 x 0.400; cot trai = bang phim (HK_N dong), cot phai = Chien dau & phim tat (667..671).
# Moi frame trong panel (le 0.008), khong 2 frame chong nhau, khe doc >= 0.002 cung cot, moi act 667..671 dung 1 nut, panel trong man 4:3.
import re, sys, itertools
J = "/workspace/wc3_tool_mod_menu/modmenu_custom_ui/jass/"
SRC = sys.argv[1] if len(sys.argv) > 1 else J + "wc3qol_qol.j"
GL = sys.argv[2] if len(sys.argv) > 2 else J + "wc3qol_globals.j"
t = open(SRC, encoding="utf-8").read()
_gl = open(GL, encoding="utf-8").read()
_m = re.search(r"constant integer wc3qol_HK_ROWS = (\d+)", _gl) or re.search(r"constant integer wc3qol_HK_N = (\d+)", _gl)
HK_N = int(_m.group(1))   # v8.41: so dong = wc3qol_HK_ROWS (9) neu co
body = re.search(r"^function wc3qol_HkBuildUI takes.*?^endfunction", t, re.S | re.M).group(0)
EPS = 1e-9
def split_args(s):
    out, d, cur, q = [], 0, "", False
    for ch in s:
        if ch == '"': q = not q
        if not q and ch == "(": d += 1
        if not q and ch == ")": d -= 1
        if ch == "," and d == 0 and not q: out.append(cur.strip()); cur = ""
        else: cur += ch
    out.append(cur.strip()); return out
def num(e, a):
    e = e.replace("I2R(a)", str(a))
    return float(eval(e, {}, {}))
m = re.search(r"BlzFrameSetAbsPoint\(wc3qol_hkPanel, FRAMEPOINT_TOPLEFT, ([\d.]+), ([\d.]+)\)", body)
PX, PY = float(m.group(1)), float(m.group(2))
m = re.search(r"BlzFrameSetSize\(wc3qol_hkPanel, ([\d.]+), ([\d.]+)\)", body)
PW, PH = float(m.group(1)), float(m.group(2))
frames, yexpr, inloop = [], None, False
for line in body.splitlines():
    s = line.strip()
    if s == "loop": inloop = True; continue
    if s == "endloop": inloop = False; continue
    my = re.match(r"set y = (.*)$", s)
    if my: yexpr = my.group(1); continue
    mm = re.search(r"wc3qol_(HkMkText|HkMkBtn)\((.*)\)\s*$", s)
    if not mm: continue
    a = split_args(mm.group(2))
    for k in (range(HK_N) if inloop else [0]):
        x = num(a[2], k); y = num(yexpr, k) if a[3] == "y" else num(a[3], k); w = num(a[4], k); h = num(a[5], k)
        act = a[6] if mm.group(1) == "HkMkBtn" else ""
        if mm.group(1) == "HkMkBtn" and "+ a" in a[6]: act = str(int(a[6].split("+")[0]) + k)
        nm = re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", a[1])[:30] + ("#" + act if act else "")
        frames.append((nm, x, y, w, h))
bad = 0
M = 0.008
if PX < -EPS or PX + PW > 0.8 + EPS or PY > 0.6 + EPS or PY - PH < -EPS:
    print("  panel outside 4:3 screen", PX, PY, PW, PH); bad += 1
def rect(f): return (f[1], -f[2], f[1] + f[3], -f[2] + f[4])
for f in frames:
    l, tp, r, bt = rect(f)
    if l < M - EPS or tp < M - EPS or r > PW - M + EPS or bt > PH - M + EPS:
        print("  OUTSIDE F5:", f); bad += 1
for a, b in itertools.combinations(frames, 2):
    ra, rb = rect(a), rect(b)
    if ra[0] < rb[2] - EPS and rb[0] < ra[2] - EPS and ra[1] < rb[3] - EPS and rb[1] < ra[3] - EPS:
        print("  OVERLAP F5:", a, b); bad += 1
    elif ra[0] < rb[2] - EPS and rb[0] < ra[2] - EPS:
        gap = max(rb[1] - ra[3], ra[1] - rb[3])
        if -EPS < gap < 0.002 - EPS:
            print("  TIGHT GAP %.4f:" % gap, a, b); bad += 1
for act in ("1", "2", "3", "667", "668", "669", "670", "671"):
    n = len([f for f in frames if f[0].endswith("#" + act)])
    if n != 1: print("  act %s: %d buttons (need 1)" % (act, n)); bad += 1
for k in range(HK_N):
    for base in (100, 200):
        if len([f for f in frames if f[0].endswith("#%d" % (base + k))]) != 1:
            print("  act %d missing" % (base + k)); bad += 1
for v in ("utilCdBtn", "utilHpBtn", "utilHkBtn", "utilQcBtn", "utilHkTxt"):
    if not re.search(r"set wc3mm_%s = wc3qol_HkMk" % v, body): print("  thieu framehandle wc3mm_%s" % v); bad += 1
print("F5 Phim tat: %d frames, panel %.3f x %.3f tai (%.3f, %.3f)" % (len(frames), PW, PH, PX, PY))
print("layout F5:", "OK - 0 overlaps, all inside bounds" if bad == 0 else "FAIL %d" % bad)
sys.exit(1 if bad else 0)
