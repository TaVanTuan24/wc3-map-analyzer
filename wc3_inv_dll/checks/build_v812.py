#!/usr/bin/env python3
# Build WC3_Inv18_x86_v8.12.zip: v8.11 +
#   1) Balo: bo phim F6 (trung Quick Save) -> nut nho "Balo X/90" (cung kieu nut "Kho X/90")
#   2) Nut "Balo X/90" + "Kho X/90" ben trai, ngay tren minimap (trong 4:3), mac dinh TAT; F7 > Tien ich bat/tat (act 666 / 665)
#   3) Auto-Cast: hoc skill chac chan (khong loai item ability, lenh = GetUnitCurrentOrder, SPELL_CHANNEL), o that qua chuot trai DLL 7794,
#      ObjSlot = ABILITY_IF_BUTTON_POSITION_NORMAL_X/Y, doan o khi WC3 doi cho, nhom dang chon, native theo loai unit
#   4) wc3_inv18.dll build lai (them 7794 = chuot trai tren khung ky nang)
#   Nen = Scripts/blizzard.j cua v8.11 (thay cac module v8.11 = git ee694a9 bang ban v8.12).
import hashlib, os, re, shutil, subprocess, sys, zipfile, itertools
HERE = os.path.dirname(os.path.abspath(__file__))
MM = "/workspace/wc3_tool_mod_menu"
sys.path.insert(0, MM + "/modmenu_custom_ui"); sys.path.insert(0, MM)
import build_package as b
BASE = "/home/box/agent-data/agents/1b4cf042-fd7d-421b-84f0-167b08d7be94/attachments/9512ecf944ada327f14c2e0cfbe55b6b98760122d1eaaf87dd132142d29606b3.j"
V811Z = os.path.join(HERE, "WC3_Inv18_x86_v8.11.zip")
PKG = os.path.join(HERE, "pkg_v812")
WORK = os.path.join(HERE, "work812")
ZIP = os.path.join(HERE, "WC3_Inv18_x86_v8.12.zip")
JD = MM + "/modmenu_custom_ui/jass/"
DLLSRC = MM + "/wc3_inv_dll/src/wc3_inv18_standalone.c"
V811_COMMIT = "ee694a9"
STRICT = ["+shadow", "+rb", "+filter", "+checklongnames", "+checknumberliterals", "+checkstringlength"]
D = MM + "/wc3tr/data"
SRC = ["wc3ac_autocast", "wc3ac_globals", "wc3uv_unit_vault", "wc3bp_backpack_ui", "wc3bp_globals", "wc3mm_custom_ui", "wc3mm_globals"]
ok = True
EPS = 1e-9

def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def check(cond, label):
    global ok
    print("  [%s] %s" % ("OK" if cond else "FAIL", label))
    ok = ok and bool(cond)
def pj(path):
    global ok
    res = []
    for fl, lab in ((STRICT, "strict"), ([], "default")):
        p = subprocess.run([D + "/pjass", D + "/common_1311.j"] + fl + [path], capture_output=True)
        txt = (p.stdout + p.stderr).decode("utf-8", "replace")
        bad = [l for l in txt.splitlines() if l.strip() and not l.startswith("Parse successful")]
        res.append("%s rc=%d%s" % (lab, p.returncode, (" " + " / ".join(bad[:8])) if bad else ""))
        ok = ok and p.returncode == 0 and not bad
    return ", ".join(res)
def rep(t, a, c):
    assert t.count(a) == 1, (a, t.count(a))
    return t.replace(a, c)
def run(args): return subprocess.run([sys.executable] + args, capture_output=True, text=True)
def gsrc(commit, f):
    return subprocess.run(["git", "-C", MM, "show", "%s:modmenu_custom_ui/jass/%s.j" % (commit, f)], capture_output=True, text=True, encoding="utf-8").stdout
def nocomment(s): return "\n".join(l.split("//")[0] for l in s.splitlines())
def nostr(s): return re.sub(r'"[^"\n]*"', '""', s)

os.makedirs(WORK, exist_ok=True)
v811_sha_before = sha(V811Z)
zv = zipfile.ZipFile(V811Z)
basebj = zv.read("Scripts/blizzard.j").decode("utf-8")

print("== layout")
p = run([os.path.join(HERE, "check_layout_v80.py"), JD + "wc3bp_backpack_ui.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "Balo window layout: 0 overlaps")
p = run([os.path.join(HERE, "check_layout_v87.py"), JD + "wc3cg_craft_ui.j", JD + "wc3cg_globals.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F8 + pinned HUD layout (v8.7): 0 overlaps")
p = run([os.path.join(HERE, "check_layout_f7_v82.py"), JD + "wc3mm_custom_ui.j"]); print(p.stdout.strip()[-400:])
check(p.returncode == 0, "F7 Utilities layout (incl. act 666 Nut Balo + act 665 Nut Kho Unit): 0 overlaps, inside panel")
p = subprocess.run([sys.executable, "-m", "pytest", "-q", MM + "/tests/test_craft_pld.py"], capture_output=True, text=True, cwd=MM)
print("test_craft_pld.py:", (p.stdout.strip().splitlines() or ["?"])[-1])
check(p.returncode == 0, "tests/test_craft_pld.py 100% pass")
for f in ("wc3cg_craft_ui", "wc3cg_globals"):
    check(open(JD + f + ".j", encoding="utf-8").read() == gsrc(V811_COMMIT, f), "%s.j byte-identical to v8.11 (%s)" % (f, V811_COMMIT))

print("== blizzard.j")
out = basebj
for f in SRC:
    old = gsrc(V811_COMMIT, f).strip("\n")
    new = open(JD + f + ".j", encoding="utf-8").read().strip("\n")
    if out.count(old) != 1:
        ol, nl = old.split("\n"), new.split("\n"); k = 0
        while k < min(len(ol), len(nl)) - 1 and ol[-1 - k] == nl[-1 - k]: k += 1
        old, new = "\n".join(ol[:len(ol) - k]), "\n".join(nl[:len(nl) - k])
        print("  (module %s: unchanged tail of %d lines kept as built)" % (f, k))
    check(old and out.count(old) == 1, "v8.11 module %s found exactly once in v8.11 blizzard.j" % f)
    check(new != old, "module %s changed for v8.12" % f)
    out = out.replace(old, new, 1)

fo = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(out)}
f11 = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(basebj)}
added = sorted(set(fo) - set(f11)); removed = sorted(set(f11) - set(fo))
changed = sorted(k for k in f11 if k in fo and f11[k] != fo[k])
print("blizzard.j lines v8.11=%d v8.12=%d | funcs v8.11=%d v8.12=%d" % (len(basebj.splitlines()), len(out.splitlines()), len(f11), len(fo)))
print("  added (%d): %s" % (len(added), ", ".join(added)))
print("  removed (%d): %s" % (len(removed), ", ".join(removed)))
print("  changed (%d): %s" % (len(changed), ", ".join(changed)))
EXP_ADD = {"wc3ac_Nop", "wc3ac_Now", "wc3ac_Bind", "wc3ac_ObjSlot", "wc3ac_BasicTaken", "wc3ac_SlotOf", "wc3ac_OnLeftClick", "wc3ac_FocusUnit",
           "wc3bp_DrawToggle", "wc3bp_ApplyBtnLocal", "wc3bp_SetBtnVisible", "wc3bp_BtnToggleReq", "wc3bp_MkToggle"}
EXP_CH = {"wc3ac_AddNativeOrd", "wc3ac_IsNativeOrd", "wc3ac_MarkNativeByOrd", "wc3ac_OnIssued", "wc3ac_OnSpell", "wc3ac_OnDeath", "wc3ac_AbilAtSlot",
          "wc3ac_UpdateGlow", "wc3ac_ToggleSlotForPlayer", "wc3ac_DllPoll", "wc3ac_OnSync", "wc3ac_OnSelect", "wc3ac_ProcessUnit", "wc3ac_Tick",
          "wc3ac_OnInfo", "wc3ac_Init",
          "wc3bp_Render", "wc3bp_StashOverflow", "wc3bp_OnClick", "wc3bp_OnHover", "wc3bp_Tick", "wc3bp_BuildUI", "wc3bp_Init",
          "wc3uv_MkToggle", "wc3uv_SetBtnVisible", "wc3uv_Init",
          "wc3mm_UtilRender", "wc3mm_UtilClick", "wc3mm_UtilBuildUI"}
check(set(added) == EXP_ADD, "only expected functions added (missing %s, extra %s)" % (sorted(EXP_ADD - set(added)), sorted(set(added) - EXP_ADD)))
check(not removed, "no function removed")
unexp = sorted(k for k in set(changed) - EXP_CH if not k.startswith("wc3bp_"))
check(not unexp, "only expected functions changed (unexpected: %s)" % unexp)
print("  wc3bp changed:", sorted(k for k in changed if k.startswith("wc3bp_")))
fb = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(b._read(BASE))}
HOOKED = {"InitBlizzard", "udh_OnUnitDeath"} | {f for f, _ in b.BOOT_HOOKS}
check(all(k in fo for k in fb), "no original function deleted")
check(all(fo[k] == v for k, v in fb.items() if k not in HOOKED and not k.startswith(b.OURS)), "original function bodies byte-identical (except InitBlizzard, boot hooks, udh_OnUnitDeath)")
for pfx in ("udh_", "KEOQUAI_", "wc3uv_", "wc3bp_", "wc3cg_", "wc3mm_", "wc3ac_"):
    a_ = sum(1 for k in f11 if k.startswith(pfx)); c_ = sum(1 for k in fo if k.startswith(pfx))
    check(c_ > 0 and a_ > 0, "%s* present (v8.11 %d, v8.12 %d)" % (pfx, a_, c_))
check(all(fo[k] == f11[k] for k in f11 if k.startswith(("udh_", "KEOQUAI_", "wc3cg_"))), "udh_* / KEOQUAI_* / wc3cg_* (F8) identical to v8.11")
check(out.count('ExecuteFunc("wc3ac_Init")') == 1 and out.count('ExecuteFunc("wc3uv_Init")') == 1, "init calls wc3uv_Init / wc3ac_Init kept")
check(out.count("udh_InitTrig_HotkeyV()") == 0 and "function udh_InitTrig_HotkeyV takes" in out, "udh_InitTrig_HotkeyV still uncalled (V key off)")
nsl = len(re.findall(r"^\s*call\s+BlzFrameSetLevel", out, re.M))
check(nsl == 0, "call BlzFrameSetLevel occurrences: %d" % nsl)
for nm in sorted(set(re.findall(r'ExecuteFunc\("(wc3(?:ac|uv|bp)_\w+)"\)', out))):
    check(nm in fo and re.search(r"^function %s takes nothing returns nothing" % nm, out, re.M), "ExecuteFunc target %s exists, takes nothing" % nm)

print("== 1) F6 removed, Balo button")
ours = "\n".join(v for k, v in fo.items() if k.startswith(("wc3bp_", "wc3mm_", "wc3uv_", "wc3ac_", "wc3cg_")))
check("OSKEY_F6" not in ours, "OSKEY_F6 no longer registered anywhere in wc3bp_ / wc3mm_ / wc3uv_ / wc3ac_ / wc3cg_")
ini = fo["wc3bp_Init"]
check("-balo" in ini and '"-bp"' in ini, "Balo still opens via chat -balo / -bp")
check(not re.search(r'"[^"\n]*\bF6\b[^"\n]*"', nocomment("\n".join(v for k, v in fo.items() if k.startswith(("wc3bp_", "wc3uv_", "wc3mm_Util"))))), "no UI text says F6 in Balo / Kho / F7 Tien ich")
mt = fo["wc3bp_MkToggle"]; mk = fo["wc3uv_MkToggle"]
check('BlzCreateFrame("WC3MM_ActionButton", g, 0, 0)' in mt and 'BlzCreateFrame("WC3MM_ActionButton", g, 0, 0)' in mk, "Balo + Kho buttons: same WC3MM_ActionButton gold-border template")
check("SaveInteger(wc3mm_ht, GetHandleId(wc3bp_toggle), 2, 5)" in mt and "if a == 5 then\n        // v8.12: nut nho" in fo["wc3bp_OnClick"] and "call wc3bp_Toggle(pid)" in fo["wc3bp_OnClick"], "Balo button click (act 5) -> wc3bp_Toggle")
check('"Balo đồ (" + I2S(wc3bp_Count(pid)) + "/90) - Bấm để mở/đóng"' in fo["wc3bp_OnHover"] and "FRAMEEVENT_MOUSE_ENTER and not wc3mm_bpBtnOff[pid]" in fo["wc3bp_OnHover"], "Balo hover tooltip 'Balo đồ (X/90) - Bấm để mở/đóng', never when OFF")
tk = fo["wc3bp_Tick"]
check("set n = wc3bp_Count(pid)" in tk and "n != wc3bp_btnCnt[pid] and GetLocalPlayer() == Player(pid)" in tk and "call wc3bp_DrawToggle(pid, n)" in tk, "Balo count on button refreshed live (0.25s, counted synced, drawn local)")
check('"|cffffd700Balo|r " + I2S(n) + "/90"' in fo["wc3bp_DrawToggle"] and "GetLocalPlayer() != Player(pid)" in fo["wc3bp_DrawToggle"], "DrawToggle: 'Balo X/90', local only")

print("== 2) position above minimap")
def absbox(fn, var):
    m = re.search(r"call BlzFrameSetAbsPoint\(%s, FRAMEPOINT_BOTTOMLEFT, ([\d.]+), ([\d.]+)\)" % var, fn)
    s = re.search(r"call BlzFrameSetSize\(%s, ([\d.]+), ([\d.]+)\)" % var, fn)
    x, y, w, h = float(m.group(1)), float(m.group(2)), float(s.group(1)), float(s.group(2))
    return (x, y, x + w, y + h)
def tipbox(fn, tip, btn):
    m = re.search(r"call BlzFrameSetPoint\(%s, FRAMEPOINT_BOTTOMLEFT, %s, FRAMEPOINT_TOPLEFT, ([\d.]+), ([\d.]+)\)" % (tip, "%s"), fn)
    return m
BAL = absbox(mt, "wc3bp_toggle"); KHO = absbox(mk, "wc3uv_toggle")
def tip(fn, t_, b_):
    m = re.search(r"call BlzFrameSetPoint\(%s, FRAMEPOINT_BOTTOMLEFT, %s, FRAMEPOINT_TOPLEFT, ([\d.]+), ([\d.]+)\)" % (t_, b_), fn)
    s = re.search(r"call BlzFrameSetSize\(%s, ([\d.]+), ([\d.]+)\)" % t_, fn)
    bx = BAL if b_ == "wc3bp_toggle" else KHO
    x, y = bx[0] + float(m.group(1)), bx[3] + float(m.group(2))
    return (x, y, x + float(s.group(1)), y + float(s.group(2)))
BT = tip(mt, "wc3bp_tip", "wc3bp_toggle"); KT = tip(mk, "wc3uv_tip", "wc3uv_toggle")
def ov(a, c): return a[0] < c[2] - EPS and c[0] < a[2] - EPS and a[1] < c[3] - EPS and c[1] < a[3] - EPS
def fmt(r): return "x %.4f..%.4f, y %.4f..%.4f" % (r[0], r[2], r[1], r[3])
print("  Balo button:", fmt(BAL), "| tooltip", fmt(BT))
print("  Kho  button:", fmt(KHO), "| tooltip", fmt(KT))
# 1920x1080 screenshot of WC3 1.31.1: minimap frame px x 250..515 (+ minimap buttons to 562), stone wall top y px 788, minimap top y px 812
ux = lambda px: 0.4 + (px - 960.0) / 1080.0 * 0.6
uy = lambda py: 0.6 * (1.0 - py / 1080.0)
MINIMAP = (ux(250), 0.0, ux(562), uy(788))     # minimap + its buttons + stone wall around it
ZONES = {"minimap + buttons + stone wall (%s)" % fmt(MINIMAP): MINIMAP,
         "8-slot bar (x 0.218..0.508, y 0.1425..0.1825)": (0.218, 0.1425, 0.508, 0.1825),
         "F8 pinned HUD default (x 0.005..0.186, y 0.213..0.460)": (0.005, 0.213, 0.186, 0.460),
         "command card (x 0.6169..0.7875, y 0.0067..0.1333)": (0.6169, 0.0067, 0.7875, 0.1333)}
check(abs((BAL[2] - BAL[0]) - (KHO[2] - KHO[0])) < EPS and abs((BAL[3] - BAL[1]) - (KHO[3] - KHO[1])) < EPS and abs(BAL[1] - KHO[1]) < EPS, "Balo + Kho: same size (%.3f x %.3f), same row" % (BAL[2] - BAL[0], BAL[3] - BAL[1]))
check(not ov(BAL, KHO) and KHO[0] - BAL[2] > 0.002, "Balo / Kho side by side, 0 overlap (gap %.4f)" % (KHO[0] - BAL[2]))
for r_, nm in ((BAL, "Balo"), (KHO, "Kho"), (BT, "Balo tooltip"), (KT, "Kho tooltip")):
    check(r_[0] >= 0.0 and r_[2] <= 0.8 and r_[1] >= 0.0 and r_[3] <= 0.6, "%s inside 4:3 area 0..0.8 x 0..0.6" % nm)
for r_, nm in ((BAL, "Balo"), (KHO, "Kho")):
    check(r_[0] >= MINIMAP[0] - EPS and r_[2] <= ux(515) + EPS and r_[1] >= MINIMAP[3] - EPS, "%s directly above the minimap (x within minimap span %.4f..%.4f, bottom >= stone wall top %.4f)" % (nm, MINIMAP[0], ux(515), MINIMAP[3]))
    for zn, z in ZONES.items():
        check(not ov(r_, z), "%s: 0 overlap with %s" % (nm, zn))
for r_, nm in ((BT, "Balo tooltip"), (KT, "Kho tooltip")):
    for zn in ("8-slot bar (x 0.218..0.508, y 0.1425..0.1825)", "F8 pinned HUD default (x 0.005..0.186, y 0.213..0.460)"):
        check(not ov(r_, ZONES[zn]), "%s: 0 overlap with %s" % (nm, zn))
    check(not ov(r_, BAL) and not ov(r_, KHO), "%s does not cover the buttons" % nm)

print("== 3) default OFF + F7 toggles")
check("set wc3mm_bpBtnOff[i] = true" in fo["wc3bp_Init"] and "set wc3mm_bpReady = true" in fo["wc3bp_Init"], "Balo button default OFF for every player; F7 told Balo module present")
check("set wc3mm_uvBtnOff[i] = true" in fo["wc3uv_Init"] and "set wc3mm_uvBtnOff[i] = false" not in out, "Kho button default OFF for every player")
bb = fo["wc3bp_BuildUI"]
check(bb.index("call wc3bp_MkToggle(g)") < bb.index("call wc3bp_ApplyBtnLocal()"), "Balo BuildUI creates button then applies OFF state (hidden at start)")
check("call wc3uv_ApplyBtnLocal()" in fo["wc3uv_BuildUI"], "Kho BuildUI applies OFF state (hidden at start)")
check("BlzFrameSetVisible(wc3bp_toggle, not wc3mm_bpBtnOff[lp])" in fo["wc3bp_ApplyBtnLocal"] and "BlzFrameSetVisible(wc3uv_toggle, not wc3mm_uvBtnOff[lp])" in fo["wc3uv_ApplyBtnLocal"], "ApplyBtnLocal shows / hides each button")
check("set wc3mm_bpBtnOff[pid] = not on" in fo["wc3bp_SetBtnVisible"] and "call wc3bp_SetBtnVisible(Player(pid), wc3mm_bpBtnOff[pid])" in fo["wc3bp_BtnToggleReq"], "wc3bp_SetBtnVisible / BtnToggleReq toggles state")
ub = fo["wc3mm_UtilBuildUI"]
check('set wc3mm_utilBaloBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Nút Balo: TẮT", 0.026, -0.212, 0.164, 0.028, 666)' in ub, "F7 > Tiện ích: 'Nút Balo: TẮT' act 666 at panel x 0.026..0.190, y -0.212..-0.240")
check('set wc3mm_utilKhoBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Nút Kho Unit: TẮT", 0.196, -0.212, 0.136, 0.028, 665)' in ub, "F7 > Tiện ích: 'Nút Kho Unit: TẮT' act 665 at panel x 0.196..0.332")
uc = fo["wc3mm_UtilClick"]
check("act == 666" in uc and "if wc3mm_bpReady then" in uc and "set wc3mm_bpReqPid = pid" in uc and 'ExecuteFunc("wc3bp_BtnToggleReq")' in uc, "UtilClick 666 -> wc3bp_BtnToggleReq")
check("act == 665" in uc and 'ExecuteFunc("wc3uv_BtnToggleReq")' in uc, "UtilClick 665 -> wc3uv_BtnToggleReq")
ur = fo["wc3mm_UtilRender"]
check("Nút Balo: |cff00ff00BẬT|r" in ur and "Nút Balo: |cffff4040TẮT|r" in ur and "BlzFrameSetText(wc3mm_utilBaloBtn, s)" in ur, "UtilRender shows Nút Balo BẬT / TẮT")
mmtxt = nostr(nocomment("\n".join(fo[k] for k in fo if k.startswith("wc3mm_"))))
check(not re.search(r"\bwc3(?:uv|bp)_\w+", mmtxt), "F7 (wc3mm_*) never references wc3uv_* / wc3bp_* identifiers directly (only via ExecuteFunc string)")

print("== 4) Auto-Cast learn fix")
acall = nocomment("\n".join(v for k, v in fo.items() if k.startswith("wc3ac_")))
check("ABILITY_BF_ITEM_ABILITY" not in acall, "no ABILITY_BF_ITEM_ABILITY filter (custom skills based on AIil / AIcl / AIsr ... are learned)")
sp = fo["wc3ac_OnSpell"]
check("set cur = GetUnitCurrentOrder(u)" in sp and "if cur != 0 and not wc3ac_IsBasicOrder(cur) then" in sp and "elseif last != 0 and not wc3ac_IsBasicOrder(last) then" in sp, "OnSpell: order = GetUnitCurrentOrder (spell order while casting), fallback last issued order")
check("> wc3ac_ORD_TTL" in sp and "constant real wc3ac_ORD_TTL = 25.0" in out and "RemoveSavedInteger(wc3ac_uht, hid, wc3ac_U_LASTORD)" not in sp, "OnSpell: last order valid 25s, not cleared after learning")
check("GetUnitAbilityLevel(u, abilId) <= 0" in sp, "OnSpell: skill must be on the unit")
check("set ct = 3" in sp and "GetSpellTargetX()" in sp and "dx * dx + dy * dy > 1.0" in sp and "set ct = 2" in sp and "set ct = 1" in sp, "cast type inferred from spell event (target unit -> 3, point away from caster -> 2, else 1)")
ia = fo["wc3ac_IsBasicOrder"]
check("ord >= 852002 and ord <= 852013" in ia, "item use (852008..852013) recognised by order only")
ini = fo["wc3ac_Init"]
check("TriggerRegisterPlayerUnitEvent(sp, Player(i), EVENT_PLAYER_UNIT_SPELL_CHANNEL, null)" in ini, "learn trigger also on SPELL_CHANNEL")
ab = fo["wc3ac_AbilAtSlot"]
check("LoadInteger(wc3ac_tht, tid, slot)" in ab and "wc3ac_ObjSlot(u, a)" in ab and "BlzGetUnitAbilityByIndex(u, i)" in ab and "set wc3ac_guessed = true" in ab, "AbilAtSlot: left-click binding -> object data -> single-candidate guess (guarded by all unit abilities' positions)")
osl = fo["wc3ac_ObjSlot"]
check("ABILITY_IF_BUTTON_POSITION_NORMAL_X" in osl and "ABILITY_IF_BUTTON_POSITION_NORMAL_Y" in osl and "BlzGetAbilityPosX(a)" in osl and "BlzGetAbilityPosY(a)" in osl, "ObjSlot: per-unit ability field + BlzGetAbilityPosX/Y fallback")
bd = fo["wc3ac_Bind"]
check("SaveInteger(wc3ac_tht, tid, slot, abilId)" in bd and "SaveInteger(wc3ac_tht, tid, abilId, slot + 1)" in bd, "Bind (unit type, skill) <-> visual slot")
oi = fo["wc3ac_OnIssued"]
check("if wc3ac_issuing then" in oi and "wc3ac_U_LASTSLOTORD, ord" in oi and "set wc3ac_LcSlot[pid] = -1" in oi and "IsUnitInGroup(u, wc3ac_SelGrp[pid])" in oi, "OnIssued: own Auto-Cast orders ignored; left-click slot attached to player's next spell order; basic order cancels it")
check("call wc3ac_Bind(tid, abilId, slot)" in sp and "not auto" in sp, "OnSpell binds the left-clicked slot (not for Auto-Cast's own casts)")
lc = fo["wc3ac_OnLeftClick"]
check("wc3ac_Now() - wc3ac_BasicT[pid] <= 0.6" in lc and "wc3ac_Now() - wc3ac_LoTime[pid] <= 1.0" in lc and "call wc3ac_Bind(GetUnitTypeId(u), wc3ac_LsAbil[pid], slot)" in lc, "OnLeftClick: late binding when the order / spell arrived before the click sync")
dp = fo["wc3ac_DllPoll"]
check("call UnitDropItemSlot(null, null, 7793)" in dp and "call UnitDropItemSlot(null, null, 7794)" in dp and 'BlzSendSyncData(wc3ac_SYNC, "L" + I2S(v - 100))' in dp and "v >= 100 and v <= 111 and wc3ac_syncOk[pid]" in dp, "DllPoll: right-click 7793 + left-click 7794 (synced only)")
check('SubString(d, 0, 1) == "L"' in fo["wc3ac_OnSync"] and "call wc3ac_OnLeftClick(pid" in fo["wc3ac_OnSync"], "OnSync dispatches 'L<slot>'")
pu = fo["wc3ac_ProcessUnit"]
check("set wc3ac_issuing = true" in pu and "set wc3ac_issuing = false" in pu and "set wc3ac_issuing = false" in fo["wc3ac_Tick"], "Auto-Cast's own orders flagged (wc3ac_issuing), reset each tick")
check("StringHash(base)" in fo["wc3ac_AddNativeOrd"] and "LoadBoolean(wc3ac_nht, tid, StringHash(s))" in fo["wc3ac_IsNativeOrd"] and "GetUnitAbilityLevel(u, a) > 0" in fo["wc3ac_MarkNativeByOrd"], "native auto-cast marked per unit type, only abilities the unit has")
check("(not isPt) and (not isTg) and s != null and (wc3ac_EndsOn(s) or wc3ac_EndsOff(s))" in oi, "native detection only from immediate '...on'/'...off' orders")
tg = fo["wc3ac_ToggleSlotForPlayer"]
check("wc3ac_AbilAtSlot(u, slot, true)" in tg and "BlzGroupUnitAt(wc3ac_SelGrp[pid], i)" in tg and "if wc3ac_guessed then" in tg and "GetUnitTypeId(v) == GetUnitTypeId(u)" in tg, "Toggle: search selection group, bind guessed slot, apply to same-type selected units")
check("CHUỘT TRÁI" in tg, "Toggle: clear hint (left-click the skill once) when slot still unknown")
check("call GroupAddUnit(wc3ac_SelGrp[pid], u)" in fo["wc3ac_OnSelect"] and "call GroupRemoveUnit(wc3ac_SelGrp[pid], u)" in fo["wc3ac_OnSelect"], "selection group tracked from SELECTED / DESELECTED (synced)")
check("wc3ac_AbilAtSlot(u, i, false)" in fo["wc3ac_UpdateGlow"] and "wc3ac_FocusUnit(pid)" in fo["wc3ac_UpdateGlow"], "glow uses same slot resolution (no guessing)")
check(fo["wc3ac_BuildUI"] == f11["wc3ac_BuildUI"] and fo["wc3ac_TryCast"] == f11["wc3ac_TryCast"] and fo["wc3ac_IssueAt"] == f11["wc3ac_IssueAt"], "glow frames / TryCast / IssueAt unchanged from v8.11")

if os.path.isdir(PKG): shutil.rmtree(PKG)
zv.extractall(PKG)
open(PKG + "/Scripts/blizzard.j", "wb").write(out.encode("utf-8"))
print("pjass blizzard.j:", pj(PKG + "/Scripts/blizzard.j"))
print("pjass MocKiem sample .pld:", pj(PKG + "/mau_ghep_do/wc3mm_craft.pld"))

print("== DLL")
dll = PKG + "/wc3_inv18/wc3_inv18.dll"
old_dll = zv.read("wc3_inv18/wc3_inv18.dll")
open(os.path.join(WORK, "v811.dll"), "wb").write(old_dll)
cc = ["i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-shared", "-static-libgcc", "-o", dll, DLLSRC, "-lversion", "-s"]
p = subprocess.run(cc, capture_output=True, text=True)
check(p.returncode == 0 and not (p.stdout + p.stderr).strip(), "gcc wc3_inv18.dll (same flags as v8.10) rc=%d, warnings: %s" % (p.returncode, (p.stdout + p.stderr).strip() or "none"))
ft = subprocess.run(["file", dll], capture_output=True, text=True).stdout.strip()
check("PE32 executable" in ft and "(DLL)" in ft and "Intel i386" in ft, "file: " + ft.split(": ", 1)[1])
def pe_info(path):
    o = subprocess.run(["i686-w64-mingw32-objdump", "-p", path], capture_output=True, text=True).stdout
    imps, cur = {}, None
    for l in o.splitlines():
        m = re.match(r"\s*DLL Name: (\S+)", l)
        if m: cur = m.group(1); imps[cur] = set(); continue
        m = re.match(r"\s+[0-9a-f]+\s+<none>\s+[0-9a-f]+\s+(\w+)", l)
        if m and cur: imps[cur].add(m.group(1))
    exps = re.findall(r"^\s*\[\s*\d+\]\s+\+?base\[\s*\d+\]\s+[0-9a-f]+\s+(\w+)", o, re.M)
    return imps, exps
i_new, e_new = pe_info(dll); i_old, e_old = pe_info(os.path.join(WORK, "v811.dll"))
add_imp = {k: sorted(i_new[k] - i_old.get(k, set())) for k in i_new if i_new[k] - i_old.get(k, set())}
check(set(i_new) == set(i_old) and not add_imp and e_new == e_old, "DLL imports/exports same as v8.11: added %s" % add_imp)
csrc = open(DLLSRC, encoding="utf-8").read()
check("s >= 7790 && s <= 7794" in csrc and "static u32 lcard_poll(void)" in csrc and "if (mode == BR_LCARD) return lcard_poll();" in csrc and "#define BR_LCARD  6" in csrc, "DLL source: 7794 command-card left-click bridge")
check("static u32 rcard_poll(void)" in csrc and "if (mode == BR_RCARD) return rcard_poll();" in csrc, "DLL source: 7793 right-click bridge kept")
lcs = re.search(r"static u32 lcard_poll\(void\) \{.*?\n\}", csrc, re.S).group(0)
check(not any(x in lcs for x in ("rd(", "WriteProcessMemory", "VirtualProtect", "fopen", "g_prev_rbtn", "g_prev_lbtn", "g_prev_rcard", "SetWindowLong", "CallWindowProc")) and "VK_LBUTTON" in lcs and "command_slot_at(ux, uy)" in lcs,
      "lcard_poll: read-only (GetAsyncKeyState/cursor), own edge state, same grid as 7793")
check(sha(dll) != hashlib.sha256(old_dll).hexdigest(), "dll rebuilt (sha256 %s, %d B)" % (sha(dll), os.path.getsize(dll)))
def slot_at(px, py, W=1920, H=1080):
    ux_ = 0.4 + ((px - W * 0.5) / H) * 0.6; uy_ = 0.6 * (1.0 - py / H)
    X0, X1, YB, YT = 0.6169, 0.7875, 0.0067, 0.1333
    if ux_ < X0 or ux_ > X1 or uy_ < YB or uy_ > YT: return -1
    col = min(3, max(0, int((ux_ - X0) / ((X1 - X0) / 4.0)))); row = min(2, max(0, int((YT - uy_) / ((YT - YB) / 3.0))))
    return row * 4 + col
cols = [(1350, 1422), (1429, 1500), (1507, 1578), (1585, 1657)]
rows = [(840, 908), (919, 990), (997, 1068)]
good = all(slot_at((xa + xb) / 2, (ya + yb) / 2) == r_ * 4 + c_ for r_, (ya, yb) in enumerate(rows) for c_, (xa, xb) in enumerate(cols))
good = good and slot_at(1300, 870) == -1 and slot_at(1700, 870) == -1 and slot_at(1380, 800) == -1 and slot_at(1380, 1075) == -1
check(good, "command-card hit test (7793 + 7794): 12 button centres -> slots 0..11, outside -> none (1920x1080)")

bat = open(PKG + "/install_inv18.bat", "rb").read().decode("ascii")
bat = rep(bat, "INV14 v8.11 - Kho phu + Balo F6 +", "INV14 v8.12 - Kho phu + Balo +")
open(PKG + "/install_inv18.bat", "wb").write(bat.encode("ascii"))
un = open(PKG + "/uninstall_inv18.bat", "rb").read().decode("ascii")
un = rep(un, "INV14 v8.11 - Kho phu + Balo F6 +", "INV14 v8.12 - Kho phu + Balo +")
open(PKG + "/uninstall_inv18.bat", "wb").write(un.encode("ascii"))
hd = zv.read("HUONG_DAN_CAI_DAT.txt").decode("utf-8")
assert hd.startswith("THAY ĐỔI Ở BẢN v8.11")
head = open(os.path.join(HERE, "HUONG_DAN_v812_head.txt"), encoding="utf-8").read().rstrip("\n") + "\n\n"
open(PKG + "/HUONG_DAN_CAI_DAT.txt", "wb").write((head + hd).encode("utf-8"))

same = 0; tot = 0
for nm in zv.namelist():
    if nm.startswith(("UI/", "mau_ghep_do/")) or nm == "wc3_inv18/wc3_inv18_attach.exe":
        tot += 1
        if zv.read(nm) == open(PKG + "/" + nm, "rb").read(): same += 1
        else: print("DIFF", nm); ok = False
check(same == tot, "UI/* + mau_ghep_do/* + attach exe identical to v8.11 (%d files)" % same)
if not ok:
    sys.exit("BUILD FAILED")
if os.path.exists(ZIP): os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for info in zv.infolist():
        zf.write(os.path.join(PKG, info.filename), info.filename)
zt = zipfile.ZipFile(ZIP)
print("testzip:", zt.testzip(), "| entries:", len(zt.infolist()), "| same names as v8.11:", zt.namelist() == zv.namelist())
check(zt.testzip() is None and zt.namelist() == zv.namelist(), "zip entries identical list to v8.11, CRC ok")
check(zt.read("Scripts/blizzard.j").decode("utf-8") == out, "zip blizzard.j == built text")
check(hashlib.sha256(zt.read("wc3_inv18/wc3_inv18.dll")).hexdigest() == sha(dll), "zip dll == rebuilt dll")
check(sha(V811Z) == v811_sha_before, "v8.11 zip unchanged")
p = subprocess.run(["unzip", "-t", ZIP], capture_output=True, text=True)
print("unzip -t:", p.stdout.strip().splitlines()[-1])
check(p.returncode == 0 and "No errors detected" in p.stdout, "unzip -t clean")
print("zip", ZIP, os.path.getsize(ZIP), "sha256", sha(ZIP))
print("dll", os.path.getsize(dll), "sha256", sha(dll))
if not ok:
    sys.exit("BUILD FAILED")
print("ALL OK")
