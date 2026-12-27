#!/usr/bin/env python3
# v8.7 (tu v8.5): bo nut 'Tim' tren the ghim (F8 giu 6 nut Tim); khung ghim ra ngoai 4:3 (cha Leaderboard rieng) -> kiem tra
#   vung keo ngang 4:3 / 16:10 / 16:9 / 21:9 / 32:9. Tu v8.5: F8 nhu v8.2; khung ghim (HUD) gio co the KEO-THA / CO GIAN: kiem tra wc3cg_PinLayout voi moi rong 0.160..0.360,
#   buoc the 0.062..0.122, 0..3 the + thu gon (0 chong lan), BuildUI = PinLayout mac dinh, vung bam chuot trong wc3cg_PinMouse khop frame.
# Doc truc tiep loi goi wc3cg_MkText / MkBtn / MkIcon / MkSlot / Place trong JASS (ke ca vong "// layout-loop k A B").
#  F8 : moi frame trong panel (le 0.008); khong 2 frame la nao chong nhau, tru: nut rong ("") chua tron icon/chu cua chinh hang do,
#       cap nut loc / nut loc dang chon (WC3MM_TabButtonActive) trung khit (chi 1 cai hien), thanh tieu de chua tron chu tieu de.
#  HUD: moi frame trong khung (le 0.004) voi moi so the 0..3 va khi thu gon; khung nam trong man hinh 0.8 x 0.6,
#       khong cham icon Hero, minimap, thanh 8 o phu, tooltip thanh 8 o; bao cao F6 / F7 / F8 co de len khong (=> phai tu an).
import re, sys, itertools
SRC = sys.argv[1] if len(sys.argv) > 1 else "/workspace/wc3_tool_mod_menu/modmenu_custom_ui/jass/wc3cg_craft_ui.j"
GLB = sys.argv[2] if len(sys.argv) > 2 else "/workspace/wc3_tool_mod_menu/modmenu_custom_ui/jass/wc3cg_globals.j"
t = open(SRC, encoding="utf-8").read()
gl = open(GLB, encoding="utf-8").read()
body = re.search(r"^function wc3cg_BuildUI takes.*?^endfunction", t, re.S | re.M).group(0)
EPS = 1e-9
def const(n): return float(re.search(r"constant real %s = ([\d.]+)" % n, gl).group(1))
PX, PY, PW = const("wc3cg_PIN_X"), const("wc3cg_PIN_Y"), const("wc3cg_PIN_W")
PMAX = int(re.search(r"constant integer wc3cg_PIN_MAX = (\d+)", gl).group(1))

def split_args(s):
    out, d, cur, q = [], 0, "", False
    for ch in s:
        if ch == '"': q = not q
        if not q and ch == "(": d += 1
        if not q and ch == ")": d -= 1
        if ch == "," and d == 0 and not q:
            out.append(cur.strip()); cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    return out

def ev(e, env):
    e = e.replace("wc3cg_PIN_MAX", str(PMAX))
    return eval(re.sub(r"(\w+|\))\s*/\s*(\d+)(?![\d.])", r"\1 // \2", e), {"__builtins__": {}}, dict(env, ModuloInteger=lambda a, b: a % b))

def collect(lines):
    frames, env, i, skip = [], {}, 0, []
    def one(s, env):
        m = re.match(r"set (y) = (.*)$", s)
        if m:
            env["y"] = ev(m.group(2), env); return
        mc = re.search(r"wc3cg_(MkText|MkBtn|MkIcon|MkSlot|Place|MkHit)\((.*)\)\s*$", s)
        if not mc: return
        kind, a = mc.group(1), split_args(mc.group(2))
        if kind == "MkHit":
            x, y, w, h = (ev(v, env) for v in a[:4]); frames.append(("hit#%d" % ev(a[4], env), x, y, w, h, "MkHit", "")); return
        if kind == "MkSlot":
            x, y = ev(a[1], env), ev(a[2], env); frames.append(("slot%d" % ev(a[0], env), x, y, 0.042, 0.042, "slot", ""))
        elif kind == "MkIcon":
            x, y, sz = (ev(v, env) for v in a); frames.append(("icon", x, y, sz, sz, "icon", ""))
        elif kind == "Place":
            if a[0] == "f": return
            frames.append((a[0], ev(a[1], env), ev(a[2], env), ev(a[3], env), ev(a[4], env), "backdrop" if a[0] == "h" else "leaf", ""))
        else:
            x, y, w, h = (ev(v, env) for v in a[2:6])
            frames.append(((a[1][:30] or a[0]) + ("#%d" % ev(a[6], env) if kind == "MkBtn" else ""), x, y, w, h, kind, a[0] + "|" + a[1]))
    while i < len(lines):
        s = lines[i].strip()
        if s in ("if wc3mm_custom then",): skip.append(False)
        elif s == "else" and skip and skip[-1] is False: skip[-1] = True
        elif s == "endif" and skip and len([1 for _ in [0]]): pass
        mm = re.match(r"// layout-loop k (\d+) (\d+)", s)
        if mm:
            j = i + 1; blk = []
            while not lines[j].strip().startswith("// layout-end"):
                blk.append(lines[j].strip()); j += 1
            for k in range(int(mm.group(1)), int(mm.group(2))):
                env2 = dict(env, k=k)
                for b in blk: one(b, env2)
            i = j + 1; continue
        if not (skip and skip[-1] is True):
            one(s, env)
        if s == "endif" and skip:
            # chi dong khoi 'if wc3mm_custom' khi gap endif ngang hang (cac khoi trong BuildUI khong long nhau)
            skip.pop()
        i += 1
    return frames

def rect(f): return (f[1], -f[2], f[1] + f[3], -f[2] + f[4])
def ov(a, b): return a[0] < b[2] - EPS and b[0] < a[2] - EPS and a[1] < b[3] - EPS and b[1] < a[3] - EPS
def inside(r, R): return r[0] >= R[0] - EPS and r[1] >= R[1] - EPS and r[2] <= R[2] + EPS and r[3] <= R[3] + EPS
def is_container(f): return (f[5] == "MkBtn" and f[6].endswith('|""')) or f[5] == "MkHit"

def check_frames(frames, pw, ph, M, label):
    bad = 0
    for f in frames:
        l, tp, r, bt = rect(f)
        if l < M - EPS or tp < M - EPS or r > pw - M + EPS or bt > ph - M + EPS:
            print("  OUTSIDE %s:" % label, f[:5]); bad += 1
    leaves = [f for f in frames if f[5] != "backdrop"]
    for a, b in itertools.combinations(leaves, 2):
        ra, rb = rect(a), rect(b)
        if not ov(ra, rb): continue
        if is_container(a) and inside(rb, ra) and b[5] in ("icon", "MkText"): continue
        if is_container(b) and inside(ra, rb) and a[5] in ("icon", "MkText"): continue
        if ra == rb and ("TabButtonActive" in a[6] or "TabButtonActive" in b[6]): continue
        print("  OVERLAP %s:" % label, a[:5], b[:5]); bad += 1
    for hb in [f for f in frames if f[5] == "backdrop"]:
        R = rect(hb)
        for f in leaves:
            if ov(R, rect(f)) and not inside(rect(f), R):
                print("  PARTIAL over header:", f[:5]); bad += 1
    return bad

parts = body.split("// ---- v8.1 HUD")
assert len(parts) == 2, "thieu dau '// ---- v8.1 HUD' trong wc3cg_BuildUI"
f8 = collect(parts[0].splitlines())
hud = collect(parts[1].splitlines())
bad = 0
# ---------- F8 ----------
bad += check_frames(f8, 0.62, 0.44, 0.008, "F8")
pin = [f for f in f8 if f[0].endswith("#19")]
row = sorted([f for f in f8 if abs(f[2] + 0.096) < 1e-9 and f[5] == "MkBtn"], key=lambda f: f[1])
if len(pin) != 1: print("  F8: nut Ghim (act 19) khong co / trung"); bad += 1
else:
    p = pin[0]
    print("F8 window 0.62 x 0.44 at abs (0.090, 0.580): %d frames | detail button row: %s" % (len(f8), " | ".join(
        "%s x %.3f..%.3f" % (f[0].split("#")[0], f[1], f[1] + f[3]) for f in row)))
    print("  Ghim button: panel (%.3f, %.3f) %.3f x %.3f -> abs x %.3f..%.3f, y %.3f..%.3f" % (
        p[1], p[2], p[3], p[4], 0.09 + p[1], 0.09 + p[1] + p[3], 0.58 + p[2] - p[4], 0.58 + p[2]))
    if not (p[1] >= 0.31): print("  Ghim button not in detail column"); bad += 1
finds = sorted([f for f in f8 if re.search(r"#21[0-5]$", f[0])], key=lambda f: -f[2])
ings = sorted([f for f in f8 if re.search(r"#20[0-5]$", f[0])], key=lambda f: -f[2])
if len(finds) != 6 or len(ings) != 6: print("  F8: thieu nut Tim / dong nguyen lieu (%d / %d)" % (len(finds), len(ings))); bad += 1
else:
    for fi, ig in zip(finds, ings):
        if abs(fi[2] - ig[2]) > 1e-9 or fi[1] < ig[1] + ig[3] - 1e-9: print("  F8: nut Tim khong nam ben phai dong", fi[:5], ig[:5]); bad += 1
    print("  F8 'Tim' buttons x %.3f..%.3f (6 rows y %.3f..%.3f), ingredient rows x %.3f..%.3f" % (finds[0][1], finds[0][1] + finds[0][3], finds[0][2], finds[-1][2] - finds[-1][4], ings[0][1], ings[0][1] + ings[0][3]))
pf = [f for f in collect(body.split("// ---- v8.1 HUD")[1].splitlines()) if re.search(r"#43\d$", f[0]) or f[0].startswith("Tìm")]
if pf: print("  HUD: van con nut Tim tren the ghim:", pf); bad += 1
else: print("  HUD: 0 nut 'Tim' tren the ghim (v8.7 da bo); F8 van giu %d nut 'Tim' (#210..215)" % len(finds))
for s_ in ("pcFind", "act >= 430", "wc3cg_PinLocate", "wc3cg_PinLocItem"):
    if s_ in t or s_ in gl: print("  HUD: con dau vet nut Tim the ghim:", s_); bad += 1
# ---------- HUD (v8.5: bo cuc dong theo rong w / buoc the p) ----------
def fconst(n): return float(re.search(r"constant real %s = ([\d.]+)" % n, gl).group(1))
PP, WMIN, WMAX, PMIN, PMAX_ = fconst("wc3cg_PIN_P"), fconst("wc3cg_PIN_WMIN"), fconst("wc3cg_PIN_WMAX"), fconst("wc3cg_PIN_PMIN"), fconst("wc3cg_PIN_PMAX")
lay = re.search(r"^function wc3cg_PinLayout takes.*?^endfunction", t, re.S | re.M).group(0)
def layout(w, p, n):
    env = {"w": w, "p": p, "n": n}; out = {}
    lines = [l.strip() for l in lay.splitlines()]
    i = 0
    def one(s, env):
        m = re.match(r"set y = (.*)$", s)
        if m: env["y"] = ev(m.group(1), env); return
        m = re.match(r"call wc3cg_PinPut\((wc3cg_\w+)(\[k\])?, (.*)\)$", s)
        if m:
            nm = m.group(1) + ("[%d]" % env["k"] if m.group(2) else "")
            out[nm] = tuple(ev(v, env) for v in split_args(m.group(3)))
    while i < len(lines):
        s = lines[i]
        mm = re.match(r"// layout-loop k (\d+) (\d+)", s)
        if mm:
            j = i + 1; blk = []
            while not lines[j].startswith("// layout-end"): blk.append(lines[j]); j += 1
            for k in range(int(mm.group(1)), int(mm.group(2))):
                e2 = dict(env, k=k)
                for b in blk: one(b, e2)
            i = j + 1; continue
        one(s, env); i += 1
    return out
# BuildUI (HUD) = PinLayout(mac dinh, 3 the)
hudtxt = parts[1]
built = {}
env = {}
for l in hudtxt.splitlines():
    s = l.strip()
    m = re.match(r"set (wc3cg_\w+)(\[k\])? = wc3cg_(MkText|MkBtn|MkIcon|MkHit)\((.*)\)$", s)
    if m:
        a = split_args(m.group(4)); kind = m.group(3)
        vals = a[2:6] if kind in ("MkText", "MkBtn") else (a[:4] if kind == "MkHit" else [a[0], a[1], a[2], a[2]])
        built.setdefault(m.group(1) + ("[k]" if m.group(2) else ""), []).append((vals, kind))
cmp_bad = 0; nb = 0
L0 = layout(PW, PP, PMAX)
# lap lai vong BuildUI cho tung k
for nm, lst in built.items():
    vals, kind = lst[0]
    ks = range(PMAX) if nm.endswith("[k]") else [None]
    for k in ks:
        e = {"k": k} if k is not None else {}
        if k is not None: e["y"] = -0.026 - k * 0.073
        v = tuple(ev(x, e) for x in vals)
        key = nm.replace("[k]", "[%d]" % k) if k is not None else nm
        if key not in L0: print("  BuildUI frame not in PinLayout:", key); cmp_bad += 1; continue
        if any(abs(a - b) > 1e-9 for a, b in zip(v, L0[key])): print("  BuildUI != PinLayout default:", key, v, L0[key]); cmp_bad += 1
        nb += 1
missing = [k for k in L0 if k not in {n.replace("[k]", "[%d]" % i) for n in built for i in (range(PMAX) if n.endswith("[k]") else [0])} and k not in built]
if missing: print("  PinLayout frames not created in BuildUI:", missing); cmp_bad += 1
print("Pinned HUD: BuildUI creates %d frames == wc3cg_PinLayout(w %.3f, p %.3f, 3 cards): %s" % (nb, PW, PP, "OK" if not cmp_bad else "FAIL"))
bad += cmp_bad
CONT = {"wc3cg_pinHit": ["wc3cg_pinHead"]}
for k in range(PMAX): CONT["wc3cg_pcBtn[%d]" % k] = ["wc3cg_pcIcon[%d]" % k, "wc3cg_pcTitle[%d]" % k, "wc3cg_pcBody[%d]" % k]
def hud_check(w, p, n, label):
    L = layout(w, p, n); b = 0
    vis = ["wc3cg_pinHit", "wc3cg_pinHead", "wc3cg_pinRst", "wc3cg_pinTog"]
    for k in range(n): vis += ["wc3cg_pcBtn[%d]" % k, "wc3cg_pcIcon[%d]" % k, "wc3cg_pcTitle[%d]" % k, "wc3cg_pcBody[%d]" % k, "wc3cg_pcX[%d]" % k]
    if n > 0: vis.append("wc3cg_pinGrip")
    ph = 0.028 + n * p
    R = {v: (L[v][0], -L[v][1], L[v][0] + L[v][2], -L[v][1] + L[v][3]) for v in vis}
    for v in vis:
        l_, tp, r_, bt = R[v]
        if L[v][2] <= 0 or L[v][3] <= 0 or l_ < 0.004 - EPS or tp < 0.004 - EPS or r_ > w - 0.004 + EPS or bt > ph - 0.004 + EPS:
            print("  OUTSIDE %s:" % label, v, L[v]); b += 1
    for a_, c_ in itertools.combinations(vis, 2):
        if not ov(R[a_], R[c_]): continue
        if c_ in CONT.get(a_, []) and inside(R[c_], R[a_]): continue
        if a_ in CONT.get(c_, []) and inside(R[a_], R[c_]): continue
        print("  OVERLAP %s:" % label, a_, L[a_], c_, L[c_]); b += 1
    # v8.7: ten + nguyen lieu keo dai toi sat nut X (cach >= 0.004), khong con cot Tim
    for k in range(n):
        gapT = L["wc3cg_pcX[%d]" % k][0] - (L["wc3cg_pcTitle[%d]" % k][0] + L["wc3cg_pcTitle[%d]" % k][2])
        gapB = L["wc3cg_pcX[%d]" % k][0] - (L["wc3cg_pcBody[%d]" % k][0] + L["wc3cg_pcBody[%d]" % k][2])
        if gapT < 0.004 - EPS or gapB < 0.004 - EPS or gapT > 0.006 + EPS or gapB > 0.006 + EPS:
            print("  text not extended to X", label, k, gapT, gapB); b += 1
    # vung bam chuot trong wc3cg_PinMouse: thanh tieu de = pinHit, nut '::' (le 0.001); khong cham R / - / X / the
    tz = (0.004, 0.004, w - 0.044, 0.024)
    if any(abs(a1 - a2) > 1e-9 for a1, a2 in zip(tz, R["wc3cg_pinHit"])): print("  title drag zone != pinHit", label); b += 1
    for o in ("wc3cg_pinRst", "wc3cg_pinTog"):
        if ov(tz, R[o]): print("  title drag zone touches", o, label); b += 1
    if n > 0:
        gy = -0.026 - n * p + 0.020
        gz = (w - 0.023, -(gy + 0.001), w - 0.004, -(gy - 0.018))
        if not inside(R["wc3cg_pinGrip"], gz): print("  grip zone does not cover grip", label); b += 1
        for v in vis:
            if v not in ("wc3cg_pinGrip",) and ov(gz, R[v]): print("  grip zone touches", v, label); b += 1
    return b
mouse = re.search(r"^function wc3cg_PinMouse takes.*?^endfunction", t, re.S | re.M).group(0)
for s in ("rx >= 0.004 and rx <= wc3cg_pinW - 0.044 and ry <= -0.004 and ry >= -0.024",
          "set gy = -0.026 - n * wc3cg_pinP + 0.020",
          "n > 0 and rx >= wc3cg_pinW - 0.023 and rx <= wc3cg_pinW - 0.004 and ry <= gy + 0.001 and ry >= gy - 0.018"):
    if s not in mouse: print("  PinMouse hit-test changed, not verified:", s); bad += 1
WS = [WMIN, PW, (WMIN + WMAX) / 2, WMAX]; PS = [PMIN, PP, (PMIN + PMAX_) / 2, PMAX_]
hb = 0; combos = 0
for w in WS:
    for p in PS:
        for n in range(0, PMAX + 1):
            hb += hud_check(w, p, n, "HUD w=%.3f p=%.4f n=%d" % (w, p, n)); combos += 1
bad += hb
print("Pinned HUD dynamic layout: %d combos (w %s x p %s x cards 0..%d, n=0 = collapsed/header only): %s" % (
    combos, "/".join("%.3f" % x for x in WS), "/".join("%.4f" % x for x in PS), PMAX, "0 overlaps, all inside" if hb == 0 else "FAIL %d" % hb))
for w in (WMIN, PW, WMAX):
    L = layout(w, PMIN, 1)
    print("  w=%.3f: title text %.3f, R x %.3f, '-' x %.3f | card %.3f, recipe title %.3f (v8.6 %.3f), ingredients %.3f (v8.6 %.3f), X x %.3f, '::' x %.3f" % (
        w, L["wc3cg_pinHead"][2], L["wc3cg_pinRst"][0], L["wc3cg_pinTog"][0], L["wc3cg_pcBtn[0]"][2], L["wc3cg_pcTitle[0]"][2], w - 0.082, L["wc3cg_pcBody[0]"][2], w - 0.064,
        L["wc3cg_pcX[0]"][0], L["wc3cg_pinGrip"][0]))
for p in (PMIN, PP, PMAX_):
    print("  card step p=%.3f: card h %.3f, ingredient box h %.3f -> %d lines (R2I((p-0.024)/0.0122+0.01))" % (p, p - 0.003, p - 0.024, int((p - 0.024) / 0.0122 + 0.01)))
# keo: giu khung trong man hinh
mv = re.search(r"^function wc3cg_PinMoveTo takes.*?^endfunction", t, re.S | re.M).group(0)
draw = re.search(r"^function wc3cg_PinDraw takes.*?^endfunction", t, re.S | re.M).group(0)
for s in ("set x = wc3cg_pinXR - wc3cg_pinW", "set x = wc3cg_pinXL", "set y = 0.598", "set y = h + 0.002", "local real h = 0.028 + n * wc3cg_pinP"):
    if s not in mv: print("  PinMoveTo clamp missing:", s); bad += 1
if 0.028 + PMAX * PMAX_ > 0.6 or WMAX > 0.8: print("  max HUD bigger than screen"); bad += 1
print("  drag clamp: left x in [XL, XR - w], top y in [h + 0.002, 0.598]; max HUD %.3f x %.3f fits 0.8 x 0.6" % (WMAX, 0.028 + PMAX * PMAX_))
# ---------- v8.7: vung keo ngang theo ti le cua so (mo phong wc3cg_PinView + PinMoveTo) ----------
pv = re.search(r"^function wc3cg_PinView takes.*?^endfunction", t, re.S | re.M).group(0)
for s_ in ("set wc3cg_pinXL = 0.002", "set wc3cg_pinXR = 0.798", "if half >= 0.15 then", "if wc3cg_pinWide or 0.4 - half > 0.0 then",
           "set wc3cg_pinXL = 0.4 - half + 0.002", "if wc3cg_pinWide or 0.4 + half < 0.8 then", "set wc3cg_pinXR = 0.4 + half - 0.002"):
    if s_ not in pv: print("  PinView changed, not verified:", s_); bad += 1
def view(aspect, wide):
    XL, XR = 0.002, 0.798
    half = 0.3 * round(aspect * 10000) / 10000.0
    if half >= 0.15:
        if wide or 0.4 - half > 0: XL = 0.4 - half + 0.002
        if wide or 0.4 + half < 0.8: XR = 0.4 + half - 0.002
    return XL, XR
def move(x, y, w, h, XL, XR):
    if x > XR - w: x = XR - w
    if x < XL: x = XL
    if y > 0.598: y = 0.598
    if y < h + 0.002: y = h + 0.002
    return x, y
ASP = [("4:3", 4 / 3), ("16:10", 1.6), ("16:9", 16 / 9), ("21:9 (2560x1080)", 64 / 27), ("21:9 (3440x1440)", 3440 / 1440), ("32:9", 32 / 9)]
wb = 0
for nm, a in ASP:
    XL, XR = view(a, True); half = 0.3 * round(a * 10000) / 10000.0   # DLL 7791 = round(W / H * 10000)
    edgeL, edgeR = 0.4 - half, 0.4 + half
    # con tro DLL 7790: x = xq / 5000 - 1, xq 0..16383 -> -1.0..2.2766 phai phu ca 2 mep
    if edgeL < -1.0 or edgeR > 16383 / 5000.0 - 1: print("  cursor code cannot reach edge", nm); wb += 1
    for w in WS:
        for p in PS:
            for n in range(0, PMAX + 1):
                h = 0.028 + n * p
                for (cx, cy) in ((-5.0, 5.0), (5.0, -5.0), (edgeL, 0.3), (edgeR, 0.3)):
                    x, y = move(cx, cy, w, h, XL, XR)
                    if x < edgeL + 0.002 - EPS or x + w > edgeR - 0.002 + EPS or y > 0.598 + EPS or y - h < 0.002 - EPS:
                        print("  HUD escapes screen", nm, w, p, n, x, y); wb += 1
                # toi duoc sat mep trai / phai (trong 0.002)
                xl, _ = move(-9, 0.3, w, h, XL, XR); xr, _ = move(9, 0.3, w, h, XL, XR)
                if abs(xl - (edgeL + 0.002)) > 1e-9 or abs(xr + w - (edgeR - 0.002)) > 1e-9: print("  cannot reach edges", nm, w); wb += 1
    X4L, X4R = view(a, False)
    print("  %-17s aspect %.4f: visible x %.4f..%.4f -> HUD left x %.4f..%.4f (w=%.3f), right edge up to %.4f | fallback GAME_UI %.3f..%.3f" % (
        nm, a, edgeL, edgeR, XL, XR - PW, PW, XR, X4L, X4R))
    if X4L < 0.002 - EPS or X4R > 0.798 + EPS: print("  fallback not 4:3", nm); wb += 1
bad += wb
print("Pinned HUD widescreen drag: %d aspect ratios x %d combos -> %s" % (len(ASP), combos, "reaches both window edges, never off-screen" if wb == 0 else "FAIL %d" % wb))
# ---------- v8.7: cha toan man hinh ----------
mk = re.search(r"^function wc3cg_PinRootMake takes.*?^endfunction", t, re.S | re.M).group(0)
he = re.search(r"^function wc3cg_PinRootHeal takes.*?^endfunction", t, re.S | re.M).group(0)
rb = 0
for s_ in ("set wc3cg_pinLb = CreateLeaderboard()", "call LeaderboardDisplay(wc3cg_pinLb, true)", 'set f = BlzGetFrameByName("Leaderboard", 0)',
           "call BlzFrameSetSize(f, 0.0, 0.0)", 'BlzGetFrameByName("LeaderboardBackdrop", 0), false', 'BlzGetFrameByName("LeaderboardTitle", 0), false',
           "if mbVis then", "call BlzFrameSetVisible(mb, true)", "call BlzFrameSetVisible(ol, true)", "set wc3cg_pinLbF = g", "set wc3cg_pinWide = true"):
    if s_ not in mk: print("  PinRootMake missing:", s_); rb += 1
if mk.index("set mbVis = BlzFrameIsVisible(mb)") > mk.index("CreateLeaderboard()"): print("  map board visibility must be read before our Leaderboard is shown"); rb += 1
if "BlzFrameSetParent" in t or "MultiboardDisplay" in t or "LeaderboardDisplay(" in t.replace(mk, ""): print("  touches map boards outside PinRootMake"); rb += 1
if "BlzFrameSetVisible(wc3cg_pinLbF, true)" not in he or "not bj_cineModeAlreadyIn" not in he or "wc3cg_pinWide" not in he: print("  PinRootHeal incomplete"); rb += 1
if "call wc3cg_PinRootHeal()" not in draw: print("  PinDraw does not heal parent"); rb += 1
if body.count("wc3cg_PinRootMake(g)") != 1 or body.count('BlzCreateFrame("WC3MM_TooltipPanel", wc3cg_pinLbF, 0, 0)') != 1 or body.count('"wc3cgPinPanel", wc3cg_pinLbF, "", 0)') != 1:
    print("  pin panel not parented to full-screen root"); rb += 1
bad += rb
print("Pinned HUD parent: own invisible Leaderboard (0x0, no backdrop/title), map Multiboard/Leaderboard re-shown, GAME_UI fallback, self-heal: %s" % ("OK" if rb == 0 else "FAIL %d" % rb))
full_ph = 0.028 + PMAX * PP
H = (PX, PY - full_ph, PX + PW, PY)
print("Pinned HUD default: abs x %.3f..%.3f, y %.3f (top) .. %.3f (bottom, 3 cards)" % (H[0], H[2], H[3], H[1]))
def hit(A, B): return A[0] < B[2] - EPS and B[0] < A[2] - EPS and A[1] < B[3] - EPS and B[1] < A[3] - EPS
ZONES = {"Hero icons (x 0.000..0.055, y 0.480..0.580)": (0.0, 0.48, 0.055, 0.58),
         "minimap (x 0.000..0.220, y 0.000..0.200)": (0.0, 0.0, 0.22, 0.20),
         "8-slot bar (x 0.218..0.508, y 0.1425..0.1825)": (0.218, 0.1425, 0.508, 0.1825),
         "8-slot tooltip (x 0.228..0.494, y >= 0.190)": (0.228, 0.19, 0.494, 0.40)}
if not (H[0] >= 0 and H[2] <= 0.8 and H[1] >= 0 and H[3] <= 0.6):
    print("  HUD outside screen"); bad += 1
for z, R in ZONES.items():
    if hit(H, R): print("  HUD COLLIDES with", z); bad += 1
    else: print("  default position clear of %s" % z)
MODAL = {"F6 Balo (0.090..0.710, 0.185..0.585)": (0.09, 0.185, 0.71, 0.585),
         "F7 Mod Menu (0.050..0.550, 0.135..0.575)": (0.05, 0.135, 0.55, 0.575),
         "F8 Ghep do (0.090..0.710, 0.140..0.580)": (0.09, 0.14, 0.71, 0.58)}
hides = "wc3mm_cgOpen[pid] or wc3mm_open[pid] or wc3mm_bpOpen[pid]" in draw
for z, R in MODAL.items():
    print("  %s: HUD %s" % (z, "auto-hidden while open (any position)" if hides else "NOT HIDDEN"))
    bad += not hides
print("layout:", "OK - 0 overlaps, all inside bounds" if bad == 0 else "FAIL %d" % bad)
sys.exit(1 if bad else 0)
