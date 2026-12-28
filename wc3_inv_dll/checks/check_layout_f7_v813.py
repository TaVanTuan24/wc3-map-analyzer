#!/usr/bin/env python3
# v8.13: kiem tra bo cuc F7 > tab Tien ich sau khi them 2 hang Chien dau / Phim tat (act 667..671); panel 0.50 x 0.52.
# Panel F7 0.50 x 0.52 (abs 0.050..0.550, 0.055..0.575); moi frame trong panel (le 0.008); khong 2 frame chong nhau
# (tru cap tab / tab dang chon trung khit). Gom ca tieu de, nut X dong, dong trang thai wc3mm_statusTxt (luon hien).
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
            x, y, w, h = map(float, a[1:5]); fr.append(("edit#%s" % a[5], x, y, w, h, "edit", ""))
        else:
            x, y, w, h = map(float, a[3:7])
            nm = re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", a[2])[:34] + ("#%s" % a[7] if m.group(1) == "MkBtn" else "")
            fr.append((nm, x, y, w, h, m.group(1), a[1]))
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
for a, b in itertools.combinations(frames, 2):
    if not ov(rect(a), rect(b)): continue
    if rect(a) == rect(b) and ("TabButtonActive" in a[6] or "TabButtonActive" in b[6]): continue
    print("  OVERLAP F7:", a[:5], b[:5]); bad += 1
fog = [f for f in util if f[0].endswith("#664")]
if len(fog) != 1: print("  thieu / trung nut Mo Map (act 664)"); bad += 1
else:
    f = fog[0]
    print("F7 Tien ich: %d frames (tab + panel %d) | Mo Map button: panel x %.3f..%.3f, y %.3f..%.3f -> abs x %.3f..%.3f, y %.3f..%.3f" % (
        len(util), len(base), f[1], f[1] + f[3], f[2], f[2] - f[4], 0.05 + f[1], 0.05 + f[1] + f[3], 0.575 + f[2] - f[4], 0.575 + f[2]))
    nb = sorted([(g[0], round(-g[2], 3), round(-g[2] + g[4], 3)) for g in util if g is not f and g[1] < f[1] + f[3] and f[1] < g[1] + g[3]], key=lambda x: x[1])
    above = max((y2 for _, y1, y2 in nb if y2 <= -f[2] + EPS), default=None)
    below = min((y1 for _, y1, y2 in nb if y1 >= -f[2] + f[4] - EPS), default=None)
    print("  gap above %.3f, gap below %.3f (same x-span neighbours)" % ((-f[2]) - above, below - (-f[2] + f[4])))
for act in ("665", "666", "667", "668", "669", "670", "671", "664", "631"):
    n_ = len([f for f in util if f[0].endswith("#" + act)])
    if n_ != 1: print("  act %s: %d buttons (need 1)" % (act, n_)); bad += 1
st = [f for f in base if f[2] == -0.482 and f[3] == 0.448]
if len(st) != 1: print("  status line not at y -0.482"); bad += 1
new = sorted([f for f in util if re.search(r"#(66[7-9]|67[01])$", f[0])], key=lambda f: (-f[2], f[1]))
for f in new: print("  v8.13 %-26s panel x %.3f..%.3f y %.3f..%.3f" % (f[0], f[1], f[1] + f[3], -f[2], -f[2] + f[4]))
ids = re.findall(r"wc3mm_MkBtn\(wc3mm_utilBox, [^\n]*, (\d+)\)\s*$", body("wc3mm_UtilBuildUI"), re.M)
dup = sorted({i for i in ids if ids.count(i) > 1})
if dup: print("  duplicate act ids:", dup); bad += 1
print("layout F7:", "OK - 0 overlaps, all inside bounds" if bad == 0 else "FAIL %d" % bad)
sys.exit(1 if bad else 0)
