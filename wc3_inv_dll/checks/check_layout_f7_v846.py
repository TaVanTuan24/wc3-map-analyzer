#!/usr/bin/env python3
# v8.34: nhom Chien dau & phim tat (667..671) chuyen sang F5 (check_layout_f5_v834.py); the cuoi = Vang & go (675..678).
# v8.27 (tu v8.25): bo nhom Tao & quet (650/651/652, o nhap 510); them nhom Hoi sinh tai Hero (672/673/674).
# Panel F7 0.50 x 0.52; moi frame MkText / MkBtn / MkEdit trong panel (le 0.008); trang Tien ich nam trong y -0.084 .. -0.478
# (dong trang thai wc3mm_statusTxt o y -0.482); khong 2 frame chong nhau (tru cap tab / tab dang chon trung khit);
# moi act cu van con dung 1 nut; khe doc toi thieu 0.002 giua 2 frame cung cot.
import re, sys, itertools
SRC = sys.argv[1] if len(sys.argv) > 1 else "/workspace/wc3_tool_mod_menu/modmenu_custom_ui/jass/wc3mm_custom_ui.j"
t = open(SRC, encoding="utf-8").read()
EPS = 1e-9
def body(name): return re.search(r"^function %s takes.*?^endfunction" % name, t, re.S | re.M).group(0)
def split_args(s):
    out, d, cur, q = [], 0, "", False
    for ch in s:
        if ch == '"': q = not q
        if not q and ch == "(": d += 1
        if not q and ch == ")": d -= 1
        if ch == "," and d == 0 and not q: out.append(cur.strip()); cur = ""
        else: cur += ch
    out.append(cur.strip()); return out
def parse(lines, only_parent=None):
    fr, skip = [], []
    for s in (l.strip() for l in lines):
        if s == "if wc3mm_custom then": skip.append(False); continue
        if s == "else" and skip: skip[-1] = True; continue
        if s == "endif" and skip: skip.pop(); continue
        if skip and skip[-1]: continue
        m = re.search(r"wc3mm_(MkText|MkBtn|MkEdit)\((.*)\)\s*$", s)
        if not m: continue
        a = split_args(m.group(2))
        if only_parent and a[0] not in only_parent: continue
        if m.group(1) == "MkEdit":
            x, y, w, h = map(float, a[1:5]); fr.append(("edit#%s" % a[5], x, y, w, h, "edit", a[0]))
        else:
            x, y, w, h = map(float, a[3:7])
            nm = re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", a[2])[:34] + ("#%s" % a[7] if m.group(1) == "MkBtn" else "")
            fr.append((nm, x, y, w, h, m.group(1), a[1] if m.group(1) != "MkEdit" else "", a[0]))
    return fr
util = parse(body("wc3mm_UtilBuildUI").splitlines())
base = parse(body("wc3mm_BuildUI").splitlines(), only_parent={"wc3mm_panel"})
frames = util + base
def rect(f): return (f[1], -f[2], f[1] + f[3], -f[2] + f[4])
def ov(a, b): return a[0] < b[2] - EPS and b[0] < a[2] - EPS and a[1] < b[3] - EPS and b[1] < a[3] - EPS
bad = 0
PW, PH, M = 0.50, 0.52, 0.008
for f in frames:
    l, tp, r, bt = rect(f)
    if l < M - EPS or tp < M - EPS or r > PW - M + EPS or bt > PH - M + EPS:
        print("  OUTSIDE F7:", f[:5]); bad += 1
page = [f for f in util if "wc3mm_utilBox" in f]
for f in page:
    l, tp, r, bt = rect(f)
    if tp < 0.084 - EPS or bt > 0.478 + EPS or l < 0.020 - EPS or r > 0.480 + EPS:
        print("  OUTSIDE page area:", f[:5]); bad += 1
for a, b in itertools.combinations(frames, 2):
    if not ov(rect(a), rect(b)): continue
    if rect(a) == rect(b) and ("TabButtonActive" in a[6] or "TabButtonActive" in b[6]): continue
    print("  OVERLAP F7:", a[:5], b[:5]); bad += 1
for a, b in itertools.combinations(page, 2):
    ra, rb = rect(a), rect(b)
    if ra[0] < rb[2] - EPS and rb[0] < ra[2] - EPS:
        gap = max(rb[1] - ra[3], ra[1] - rb[3])
        if -EPS < gap < 0.002 - EPS:
            print("  TIGHT GAP %.4f:" % gap, a[:5], b[:5]); bad += 1
need = "685 681 680 600 601 602 610 611 612 613 620 621 622 631 640 641 642 643 660 661 662 663 664 665 666 672 673 674 675 676 677 678 679".split()
for act in need:
    n_ = len([f for f in util if f[0].endswith("#" + act)])
    if n_ != 1: print("  act %s: %d buttons (need 1)" % (act, n_)); bad += 1
for act in ("667", "668", "669", "670", "671"):
    if [f for f in util if f[0].endswith("#" + act)]: print("  nut Chien dau %s van con o F7" % act); bad += 1
if len([f for f in util if f[0] == "edit#510"]) != 0: print("  o nhap -create (510) van con"); bad += 1
for act in ("650", "651", "652"):
    if [f for f in util if f[0].endswith("#" + act)]: print("  nut Tao & quet %s van con" % act); bad += 1
src = body("wc3mm_UtilBuildUI")
for v in ("utilRevBtn", "utilSmBtn", "utilSmSpdTxt", "utilExtStatBtn", "utilPullTxt", "utilBaloBtn", "utilKhoBtn", "uCtrlBtn", "utilFogBtn",
          "utilRsTxt", "utilCamTxt", "utilCamLockBtn", "utilUpkBtn", "utilHvBtn", "utilHvTxt", "utilFastBtn"):
    if not re.search(r"set wc3mm_%s = wc3mm_Mk" % v, src): print("  thieu framehandle wc3mm_%s" % v); bad += 1
st = [f for f in base if f[2] == -0.482 and f[3] == 0.448]
if len(st) != 1: print("  status line not at y -0.482"); bad += 1
ids = re.findall(r"wc3mm_MkBtn\(wc3mm_utilBox, [^\n]*, (\d+)\)\s*$", src, re.M)
dup = sorted({i for i in ids if ids.count(i) > 1})
if dup: print("  duplicate act ids:", dup); bad += 1
print("F7 Tien ich: %d frames trang + %d frame panel" % (len(page), len(base)))
print("layout F7:", "OK - 0 overlaps, all inside bounds" if bad == 0 else "FAIL %d" % bad)
sys.exit(1 if bad else 0)
