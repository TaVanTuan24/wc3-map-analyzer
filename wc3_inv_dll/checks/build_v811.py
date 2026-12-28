#!/usr/bin/env python3
# Build WC3_Inv18_x86_v8.11.zip: v8.10 +
#   1) Auto-Cast: sua loi "bao BAT nhung khong tu cast" (smart / co niem chu ket / FirstOfGroup ghost / mana / tam / lenh du phong)
#   2) Vien vang 12 o ky nang: BACKDROP con GAME_UI dat tuyet doi theo luoi 4x3 (cung toa do DLL 7793), khong SetAllPoints vao SIMPLEBUTTON
#   3) Nut "Kho X/90" + khung ghim cong thuc F8 quay ve dung vi tri v8.9 (trong vung 0..0.8, da hien on dinh)
#   4) F7 > Tien ich: nut "Nut Kho Unit: BAT / TAT" (act 665, mac dinh BAT)
#   Nen = Scripts/blizzard.j cua v8.10. wc3_inv18.dll giu NGUYEN ban v8.10 (lenh 7793 da chay dung trong game).
import hashlib, os, re, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
MM = "/workspace/wc3_tool_mod_menu"
sys.path.insert(0, MM + "/modmenu_custom_ui"); sys.path.insert(0, MM)
import build_package as b
BASE = "/home/box/agent-data/agents/1b4cf042-fd7d-421b-84f0-167b08d7be94/attachments/9512ecf944ada327f14c2e0cfbe55b6b98760122d1eaaf87dd132142d29606b3.j"
V810Z = os.path.join(HERE, "WC3_Inv18_x86_v8.10.zip")
PKG = os.path.join(HERE, "pkg_v811")
ZIP = os.path.join(HERE, "WC3_Inv18_x86_v8.11.zip")
JD = MM + "/modmenu_custom_ui/jass/"
V810_COMMIT = "275c7af"
V89_COMMIT = "d0921f3"
STRICT = ["+shadow", "+rb", "+filter", "+checklongnames", "+checknumberliterals", "+checkstringlength"]
D = MM + "/wc3tr/data"
SRC = ["wc3ac_autocast", "wc3ac_globals", "wc3uv_unit_vault", "wc3uv_globals", "wc3cg_craft_ui", "wc3mm_custom_ui", "wc3mm_globals"]
ok = True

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

v810_sha_before = sha(V810Z)
zv = zipfile.ZipFile(V810Z)
basebj = zv.read("Scripts/blizzard.j").decode("utf-8")

p = run([os.path.join(HERE, "check_layout_v80.py"), JD + "wc3bp_backpack_ui.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F6 Balo layout: 0 overlaps")
p = run([os.path.join(HERE, "check_layout_v87.py"), JD + "wc3cg_craft_ui.j", JD + "wc3cg_globals.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F8 + pinned HUD layout (v8.7): 0 overlaps")
p = run([os.path.join(HERE, "check_layout_f7_v82.py"), JD + "wc3mm_custom_ui.j"]); print(p.stdout.strip()[-400:])
check(p.returncode == 0, "F7 Utilities layout (incl. new act 665): 0 overlaps, inside panel")
p = subprocess.run([sys.executable, "-m", "pytest", "-q", MM + "/tests/test_craft_pld.py"], capture_output=True, text=True, cwd=MM)
print("test_craft_pld.py:", (p.stdout.strip().splitlines() or ["?"])[-1])
check(p.returncode == 0, "tests/test_craft_pld.py 100% pass")

# Kho button + Ghim cong thuc: nguon == v8.9 (truoc khi them F7 toggle) cho wc3cg; wc3uv chi them phan v8.11
for f in ("wc3cg_craft_ui", "wc3cg_globals"):
    check(open(JD + f + ".j", encoding="utf-8").read() == gsrc(V89_COMMIT, f), "%s.j byte-identical to v8.9 (%s)" % (f, V89_COMMIT))

# 1) thay module v8.10 trong blizzard.j v8.10 bang ban v8.11
out = basebj
for f in SRC:
    old = gsrc(V810_COMMIT, f).strip("\n")
    new = open(JD + f + ".j", encoding="utf-8").read().strip("\n")
    if out.count(old) != 1:
        # wc3mm_custom_ui: build_package chen them goi wc3uv_Init / wc3ac_Init vao wc3mm_BootOnce -> bo phan duoi giong nhau (khong sua), thay phan dau
        ol, nl = old.split("\n"), new.split("\n"); k = 0
        while k < min(len(ol), len(nl)) - 1 and ol[-1 - k] == nl[-1 - k]: k += 1
        old, new = "\n".join(ol[:len(ol) - k]), "\n".join(nl[:len(nl) - k])
        print("  (module %s: unchanged tail of %d lines kept as built)" % (f, k))
    check(old and out.count(old) == 1, "v8.10 module %s found exactly once in v8.10 blizzard.j" % f)
    check(new != old, "module %s changed for v8.11" % f)
    out = out.replace(old, new, 1)

fo = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(out)}
f10 = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(basebj)}
added = sorted(set(fo) - set(f10)); removed = sorted(set(f10) - set(fo))
changed = sorted(k for k in f10 if k in fo and f10[k] != fo[k])
print("blizzard.j lines v8.10=%d v8.11=%d | funcs v8.10=%d v8.11=%d" % (len(basebj.splitlines()), len(out.splitlines()), len(f10), len(fo)))
print("  added (%d): %s" % (len(added), ", ".join(added)))
print("  removed (%d): %s" % (len(removed), ", ".join(removed)))
print("  changed (%d): %s" % (len(changed), ", ".join(changed)))
EXP_ADD = {"wc3ac_B", "wc3ac_ManaOk", "wc3ac_IssueAt", "wc3ac_OrderAllows", "wc3ac_ProcessCur", "wc3ac_TickCollect", "wc3ac_OnInfo",
           "wc3uv_ApplyBtnLocal", "wc3uv_SetBtnVisible", "wc3uv_BtnToggleReq"}
EXP_RM = {"wc3uv_RightEdge", "wc3uv_PlaceToggle", "wc3cg_PinPlace"}
check(set(added) == EXP_ADD, "only expected functions added")
check(set(removed) == EXP_RM, "only the v8.10 widescreen helpers removed (revert): %s" % sorted(EXP_RM))
EXP_CH = {"wc3ac_OnIssued", "wc3ac_OnSpell", "wc3ac_OnChannel", "wc3ac_OnEndCast", "wc3ac_UpdateGlow", "wc3ac_OnHover", "wc3ac_TryCast",
          "wc3ac_ProcessUnit", "wc3ac_Tick", "wc3ac_BuildUI", "wc3ac_Init",
          "wc3uv_MkToggle", "wc3uv_BuildUI", "wc3uv_Tick", "wc3uv_OnHover", "wc3uv_Init",
          "wc3cg_PinMoveTo", "wc3cg_BuildUI", "wc3mm_UtilRender", "wc3mm_UtilClick", "wc3mm_UtilBuildUI"}
mmtxt = re.sub(r'"[^"\n]*"', '""', "\n".join(fo[k] for k in fo if k.startswith("wc3mm_")))
check(not re.search(r"\bwc3uv_\w+", mmtxt), "F7 (wc3mm_*) never references wc3uv_* identifiers directly (only via ExecuteFunc string)")
check(set(changed) <= EXP_CH, "only expected functions changed (unexpected: %s)" % sorted(set(changed) - EXP_CH))
fb = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(b._read(BASE))}
HOOKED = {"InitBlizzard", "udh_OnUnitDeath"} | {f for f, _ in b.BOOT_HOOKS}
check(all(k in fo for k in fb), "no original function deleted")
check(all(fo[k] == v for k, v in fb.items() if k not in HOOKED and not k.startswith(b.OURS)), "original function bodies byte-identical (except InitBlizzard, boot hooks, udh_OnUnitDeath)")
for pfx in ("udh_", "KEOQUAI_", "wc3uv_", "wc3bp_", "wc3cg_", "wc3mm_", "wc3ac_"):
    a = sum(1 for k in f10 if k.startswith(pfx)); c = sum(1 for k in fo if k.startswith(pfx))
    check(c > 0 and a > 0, "%s* present (v8.10 %d, v8.11 %d)" % (pfx, a, c))
check(all(fo[k] == f10[k] for k in f10 if k.startswith(("wc3bp_", "udh_", "KEOQUAI_"))), "F6 Balo / udh_* / KEOQUAI_* identical to v8.10")
check(all(fo[k] == f10[k] for k in f10 if k.startswith("wc3mm_") and k not in ("wc3mm_UtilRender", "wc3mm_UtilClick", "wc3mm_UtilBuildUI")), "other F7 / kho phu functions identical to v8.10")
check(out.count('ExecuteFunc("wc3ac_Init")') == 1 and out.count('ExecuteFunc("wc3uv_Init")') == 1, "init calls wc3uv_Init / wc3ac_Init kept")
check(out.count("udh_InitTrig_HotkeyV()") == 0 and "function udh_InitTrig_HotkeyV takes" in out, "udh_InitTrig_HotkeyV still uncalled (V key off)")
nsl = len(re.findall(r"^\s*call\s+BlzFrameSetLevel", out, re.M))
check(nsl == 0, "call BlzFrameSetLevel occurrences: %d" % nsl)
# ExecuteFunc targets exist
for nm in re.findall(r'ExecuteFunc\("(wc3(?:ac|uv)_\w+)"\)', out):
    check(nm in fo and re.search(r"^function %s takes nothing returns nothing" % nm, out, re.M), "ExecuteFunc target %s exists, takes nothing" % nm)

# --- Auto-Cast (BUG 1B) ---
pu = fo["wc3ac_ProcessUnit"]; oa = fo["wc3ac_OrderAllows"]
check("ord == 851971" in oa and "wc3ac_U_MOVING" in oa and "ord == 0 or ord == 851983 or ord == 851993 or ord == 851972" in oa, "OrderAllows: idle / attack / hold / stop + smart unless moving")
check("if not wc3ac_OrderAllows(hid, ord) then" in pu, "ProcessUnit uses OrderAllows")
check("ord == LoadInteger(wc3ac_uht, hid, wc3ac_U_CHANORD)" in pu and "< 20.0" in pu and "call SaveBoolean(wc3ac_uht, hid, wc3ac_U_CHAN, false)" in pu, "channel flag: only while current order == channel order (< 20s), else cleared")
check("SaveBoolean(wc3ac_uht, hid, wc3ac_U_MOVING, false)" in pu, "ProcessUnit clears moving flag when idle")
oc = fo["wc3ac_OnChannel"]
check("wc3ac_U_CHANORD, GetUnitCurrentOrder(u)" in oc and "wc3ac_U_CHANTIME, wc3ac_clock" in oc, "OnChannel stores order + time")
oi = fo["wc3ac_OnIssued"]
check("GetOrderTargetUnit()" in oi and "IsUnitEnemy(tg, GetOwningPlayer(u))" in oi and "ord == 851986 or ord == 851990" in oi, "OnIssued: smart on enemy = attacking, move / patrol / smart point = moving")
check("(not isPt) and (not isTg) and s != null and (wc3ac_EndsOn(s)" in oi, "native auto-cast toggles detected only from immediate orders")
check("wc3ac_EndsOn" not in fo["wc3ac_OnSpell"] and "wc3ac_IsNativeOrd(s)" in fo["wc3ac_OnSpell"], "OnSpell: no suffix guessing for native flag")
tk = fo["wc3ac_Tick"]
check("FirstOfGroup" not in tk and "ForGroup(wc3ac_ActiveGroup, function wc3ac_TickCollect)" in tk and 'ExecuteFunc("wc3ac_ProcessCur")' in tk, "Tick: ForGroup snapshot + one thread per unit (no FirstOfGroup)")
tc = fo["wc3ac_TryCast"]
check("wc3ac_ManaOk(u, abilId, lvl)" in tc and "rng <= 0.0 or rng > 5000.0" in tc and "wc3ac_IssueAt(u, ord, ct, t)" in tc, "TryCast: safe mana, range fallback only when invalid, order fallbacks")
ia = fo["wc3ac_IssueAt"]
check(ia.count("IssueTargetOrderById") == 2 and ia.count("IssuePointOrderById") == 2 and "return IssueImmediateOrderById(u, ord)" in ia, "IssueAt: target <-> point fallback then immediate")
mo = fo["wc3ac_ManaOk"]
check("c < 0 or c > 100000" in mo and "BlzGetAbilityManaCost(abilId, lvl - 1)" in mo and "UNIT_STATE_MAX_MANA" in mo, "ManaOk guards negative / bogus / >max-mana values")
check('"-acinfo"' in fo["wc3ac_Init"] and "wc3ac_OnInfo" in fo["wc3ac_Init"], "-acinfo diagnostic chat command")
for s in ["BlzTriggerRegisterPlayerSyncEvent(sy, Player(i), wc3ac_SYNC, false)", "0.03, true, function wc3ac_DllPoll", '"-ac", true', "0.25, true, function wc3ac_Tick"]:
    check(s in fo["wc3ac_Init"], "wc3ac_Init keeps: " + s)
check(fo["wc3ac_DllPoll"] == f10["wc3ac_DllPoll"] and fo["wc3ac_OnSync"] == f10["wc3ac_OnSync"] and fo["wc3ac_ToggleSlotForPlayer"] == f10["wc3ac_ToggleSlotForPlayer"], "DLL 7793 right-click path (DllPoll / OnSync / ToggleSlotForPlayer) unchanged from v8.10")

# --- golden border (BUG 1A) ---
bu = fo["wc3ac_BuildUI"]
check("BlzFrameSetAllPoints" not in bu and 'BlzCreateFrameByType("BACKDROP", "wc3acGlow" + I2S(i), g, "", 0)' in bu and "ORIGIN_FRAME_GAME_UI" in bu, "glow: BACKDROP parented to GAME_UI, no SetAllPoints on SIMPLEBUTTON")
check("BlzFrameSetAbsPoint(gl, FRAMEPOINT_BOTTOMLEFT" in bu and "BlzFrameSetSize(gl" in bu and "BlzFrameSetEnable(gl, false)" in bu and 'slot_hover.tga' in bu, "glow: absolute grid position + size, disabled (no click block), slot_hover.tga")
G = {k: float(v) for k, v in re.findall(r"constant real (wc3ac_\w+) = ([0-9.]+)", out)}
def px2ux(px): return 0.4 + (px - 960.0) / 1080.0 * 0.6
def py2uy(py): return 0.6 * (1.0 - py / 1080.0)
cols = [(1350, 1422), (1429, 1500), (1507, 1578), (1585, 1657)]
rows = [(840, 908), (919, 990), (997, 1068)]
X0, X1, YB, YT = 0.6169, 0.7875, 0.0067, 0.1333   # DLL 7793 hit-test box
good = True; worst = 0.0
for r_, (ya, yb) in enumerate(rows):
    for c_, (xa, xb) in enumerate(cols):
        gx0 = G["wc3ac_GRID_X0"] + c_ * G["wc3ac_GRID_DX"]; gx1 = gx0 + G["wc3ac_GRID_BW"]
        gyt = G["wc3ac_GRID_YT"] - r_ * G["wc3ac_GRID_DY"]; gyb = gyt - G["wc3ac_GRID_BH"]
        e = max(abs(gx0 - px2ux(xa)), abs(gx1 - px2ux(xb)), abs(gyt - py2uy(ya)), abs(gyb - py2uy(yb)))
        worst = max(worst, e); good = good and e < 0.0015
        pad = G["wc3ac_GLOW_PAD"]
        good = good and 0.0 <= gx0 - pad and gx1 + pad <= 0.8 and gyb - pad >= 0.0
        # glow centre lies inside DLL hit box of the same slot
        cx = (gx0 + gx1) / 2; cy = (gyt + gyb) / 2
        col = min(3, max(0, int((cx - X0) / ((X1 - X0) / 4.0)))); row = min(2, max(0, int((YT - cy) / ((YT - YB) / 3.0))))
        good = good and row * 4 + col == r_ * 4 + c_
check(good, "command-card glow grid: 12 rects match 1920x1080 button measurements (max err %.4f) + same slot as DLL 7793 hit-test, inside 0..0.8" % worst)
try:
    from PIL import Image
    im = Image.open(PKG.replace("pkg_v811", "pkg_v810") + "/UI/wc3mm/slot_hover.tga").convert("RGBA")
    w, h = im.size
    check(im.getpixel((w // 2, h // 2))[3] == 0 and im.getpixel((w // 4, h // 4))[3] == 0 and im.getpixel((2, h // 2))[3] == 255, "slot_hover.tga = hollow gold border (opaque edge, transparent centre)")
except Exception as ex:
    check(False, "slot_hover.tga check: %s" % ex)
ug = fo["wc3ac_UpdateGlow"]
check("wc3ac_glow[i] != null and GetLocalPlayer() == Player(pid)" in ug and "not IsUnitHidden(u)" in ug, "UpdateGlow: local only, null-safe, hidden unit -> no glow")
check("call wc3ac_UpdateGlow(pid)" in fo["wc3ac_ToggleSlotForPlayer"] and "call wc3ac_UpdateGlow(pid)" in fo["wc3ac_OnSelect"] and "call wc3ac_UpdateGlow(i)" in tk, "glow refresh on toggle, selection and 0.25s tick")

# --- Kho button + pin revert (Fix 2) ---
uv9 = gsrc(V89_COMMIT, "wc3uv_unit_vault")
f9 = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(uv9)}
check(fo["wc3uv_MkToggle"] == f9["wc3uv_MkToggle"], "wc3uv_MkToggle byte-identical to v8.9 (GAME_UI parent, AbsPoint BOTTOMRIGHT 0.793, 0.1665, size 0.064 x 0.022)")
check("BlzFrameSetAbsPoint(wc3uv_toggle, FRAMEPOINT_BOTTOMRIGHT, 0.793, 0.1665)" in fo["wc3uv_MkToggle"], "Kho button at v8.9 position x 0.729..0.793, y 0.1665..0.1885")
check(fo["wc3uv_Tick"] == f9["wc3uv_Tick"], "wc3uv_Tick byte-identical to v8.9")
check("PlaceToggle" not in out and "wc3uv_cliW" not in out and "wc3cg_PinPlace" not in out, "no v8.10 widescreen placement code left")
check("call BlzFrameSetAbsPoint(wc3cg_pinPanel, FRAMEPOINT_TOPLEFT, x, y)" in fo["wc3cg_PinMoveTo"], "pinned HUD back to v8.9 BlzFrameSetAbsPoint")

# --- F7 Kho toggle (Fix 3) ---
ub = fo["wc3mm_UtilBuildUI"]
check('set wc3mm_utilKhoBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Nút Kho Unit: BẬT", 0.196, -0.212, 0.136, 0.028, 665)' in ub, "F7 > Tiện ích: button act 665 at panel x 0.196..0.332, y -0.212..-0.240")
uc = fo["wc3mm_UtilClick"]
check("act == 665" in uc and "if wc3mm_uvReady then" in uc and "set wc3mm_uvReqPid = pid" in uc and 'ExecuteFunc("wc3uv_BtnToggleReq")' in uc and "call wc3mm_UtilRender(pid)" in uc, "UtilClick 665 -> wc3uv_BtnToggleReq, then re-render text")
ur = fo["wc3mm_UtilRender"]
check("if not wc3mm_uvBtnOff[pid] then" in ur and "BlzFrameSetText(wc3mm_utilKhoBtn, s)" in ur and "Nút Kho Unit: |cff00ff00BẬT|r" in ur and "Nút Kho Unit: |cffff4040TẮT|r" in ur, "UtilRender shows BẬT / TẮT")
sv = fo["wc3uv_SetBtnVisible"]
check("set wc3mm_uvBtnOff[pid] = not on" in sv and "GetLocalPlayer() == p" in sv and "wc3uv_ApplyBtnLocal()" in sv, "SetBtnVisible updates state + local frame")
al = fo["wc3uv_ApplyBtnLocal"]
check("BlzFrameSetVisible(wc3uv_toggle, not wc3mm_uvBtnOff[lp])" in al and "BlzFrameSetVisible(wc3uv_tip, false)" in al, "ApplyBtnLocal shows/hides button, hides tooltip when OFF")
check("set wc3mm_uvBtnOff[i] = false" in fo["wc3uv_Init"] and "set wc3mm_uvReady = true" in fo["wc3uv_Init"], "default ON for every player; F7 told Kho module present")
check("call wc3uv_ApplyBtnLocal()" in fo["wc3uv_BuildUI"] and "enter and not wc3mm_uvBtnOff[pid]" in fo["wc3uv_OnHover"], "BuildUI applies setting; tooltip never shows when OFF")

if os.path.isdir(PKG): shutil.rmtree(PKG)
zv.extractall(PKG)
open(PKG + "/Scripts/blizzard.j", "wb").write(out.encode("utf-8"))
print("pjass blizzard.j:", pj(PKG + "/Scripts/blizzard.j"))
print("pjass MocKiem sample .pld:", pj(PKG + "/mau_ghep_do/wc3mm_craft.pld"))

dll = PKG + "/wc3_inv18/wc3_inv18.dll"
check(sha(dll) == hashlib.sha256(zv.read("wc3_inv18/wc3_inv18.dll")).hexdigest(), "wc3_inv18.dll = v8.10 build, unchanged (sha256 %s, %d B)" % (sha(dll), os.path.getsize(dll)))
bat = open(PKG + "/install_inv18.bat", "rb").read().decode("ascii")
bat = rep(bat, "INV14 v8.10 -", "INV14 v8.11 -")
open(PKG + "/install_inv18.bat", "wb").write(bat.encode("ascii"))
un = open(PKG + "/uninstall_inv18.bat", "rb").read().decode("ascii")
un = rep(un, "INV14 v8.10 -", "INV14 v8.11 -")
open(PKG + "/uninstall_inv18.bat", "wb").write(un.encode("ascii"))
hd = zv.read("HUONG_DAN_CAI_DAT.txt").decode("utf-8")
assert hd.startswith("THAY ĐỔI Ở BẢN v8.10")
head = open(os.path.join(HERE, "HUONG_DAN_v811_head.txt"), encoding="utf-8").read().rstrip("\n") + "\n\n"
open(PKG + "/HUONG_DAN_CAI_DAT.txt", "wb").write((head + hd).encode("utf-8"))

same = 0; tot = 0
for nm in zv.namelist():
    if nm.startswith(("UI/", "mau_ghep_do/", "wc3_inv18/")):
        tot += 1
        if zv.read(nm) == open(PKG + "/" + nm, "rb").read(): same += 1
        else: print("DIFF", nm); ok = False
check(same == tot, "UI/* + mau_ghep_do/* + wc3_inv18/* (dll, attach exe) identical to v8.10 (%d files)" % same)
if not ok:
    sys.exit("BUILD FAILED")
if os.path.exists(ZIP): os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for info in zv.infolist():
        zf.write(os.path.join(PKG, info.filename), info.filename)
zt = zipfile.ZipFile(ZIP)
print("testzip:", zt.testzip(), "| entries:", len(zt.infolist()), "| same names as v8.10:", zt.namelist() == zv.namelist())
check(zt.testzip() is None and zt.namelist() == zv.namelist(), "zip entries identical list to v8.10, CRC ok")
check(zt.read("Scripts/blizzard.j").decode("utf-8") == out, "zip blizzard.j == built text")
check(sha(V810Z) == v810_sha_before, "v8.10 zip unchanged")
p = subprocess.run(["unzip", "-t", ZIP], capture_output=True, text=True)
print("unzip -t:", p.stdout.strip().splitlines()[-1])
check(p.returncode == 0 and "No errors detected" in p.stdout, "unzip -t clean")
print("zip", ZIP, os.path.getsize(ZIP), "sha256", sha(ZIP))
if not ok:
    sys.exit("BUILD FAILED")
print("ALL OK")
