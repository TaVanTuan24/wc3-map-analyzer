#!/usr/bin/env python3
# Build WC3_Inv18_x86_v8.9.zip: v8.8 + Auto-Cast moi skill (wc3ac_*): chuot phai len o ky nang de bat/tat,
#   tu hoc lenh skill lan dau dung tay, moi unit phe minh, chi khi dung yen / dang danh / giu vi tri,
#   skill can muc tieu -> chon ngau nhien 1 muc tieu hop le trong tam. Du phong: lenh chat "-ac".
#   Nen = Scripts/blizzard.j cua v8.8. UI/* + dll giu nguyen (wc3_inv18.dll van la ban v8.5).
#   Khong ghi de WC3_Inv18_x86_v8.8.zip.
import hashlib, os, re, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
MM = "/workspace/wc3_tool_mod_menu"
sys.path.insert(0, MM + "/modmenu_custom_ui"); sys.path.insert(0, MM)
import build_package as b
BASE = "/home/box/agent-data/agents/1b4cf042-fd7d-421b-84f0-167b08d7be94/attachments/9512ecf944ada327f14c2e0cfbe55b6b98760122d1eaaf87dd132142d29606b3.j"
V88Z = os.path.join(HERE, "WC3_Inv18_x86_v8.8.zip")
PKG = os.path.join(HERE, "pkg_v89")
ZIP = os.path.join(HERE, "WC3_Inv18_x86_v8.9.zip")
JD = MM + "/modmenu_custom_ui/jass/"
AC_SRC = JD + "wc3ac_autocast.j"
AC_GLB = JD + "wc3ac_globals.j"
STRICT = ["+shadow", "+rb", "+filter", "+checklongnames", "+checknumberliterals", "+checkstringlength"]
D = MM + "/wc3tr/data"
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

v88_sha_before = sha(V88Z)
zv = zipfile.ZipFile(V88Z)
v88bj = zv.read("Scripts/blizzard.j").decode("utf-8")

# 0) bo cuc cu (F6 / F8+ghim / F7) + pytest
p = run([os.path.join(HERE, "check_layout_v80.py"), JD + "wc3bp_backpack_ui.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F6 Balo layout: 0 overlaps")
p = run([os.path.join(HERE, "check_layout_v87.py"), JD + "wc3cg_craft_ui.j", JD + "wc3cg_globals.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F8 + pinned HUD layout (v8.7): 0 overlaps")
p = run([os.path.join(HERE, "check_layout_f7_v82.py"), JD + "wc3mm_custom_ui.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F7 Utilities layout: 0 overlaps")
p = subprocess.run([sys.executable, "-m", "pytest", "-q", MM + "/tests/test_craft_pld.py"], capture_output=True, text=True, cwd=MM)
print("test_craft_pld.py:", (p.stdout.strip().splitlines() or ["?"])[-1])
check(p.returncode == 0, "tests/test_craft_pld.py 100% pass")

# 1) chen wc3ac vao nen v8.8
gl = open(AC_GLB, encoding="utf-8").read().rstrip("\n")
fn = open(AC_SRC, encoding="utf-8").read().rstrip("\n")
out = v88bj
check("wc3ac_" not in out, "v8.8 has no wc3ac_ yet")
check("wc3uv_" in out and 'ExecuteFunc("wc3uv_Init")' in out, "base is v8.8 (contains Kho Unit wc3uv_)")
gi = out.index("\nendglobals")
out = out[:gi] + "\n" + gl + out[gi:]
assert out.endswith("\n")
out = out + "\n" + fn + "\n"
out = rep(out, '    call ExecuteFunc("wc3uv_Init")\nendfunction', '    call ExecuteFunc("wc3uv_Init")\n    call ExecuteFunc("wc3ac_Init")\nendfunction')

fo = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(out)}
f8 = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(v88bj)}
added = sorted(set(fo) - set(f8)); removed = sorted(set(f8) - set(fo))
changed = sorted(k for k in f8 if k in fo and f8[k] != fo[k])
print("blizzard.j lines v8.8=%d v8.9=%d | funcs v8.8=%d v8.9=%d" % (len(v88bj.splitlines()), len(out.splitlines()), len(f8), len(fo)))
print("  added (%d): %s" % (len(added), ", ".join(added)))
print("  changed vs v8.8: %s | removed: %s" % (changed, removed))
check(not removed, "no function removed vs v8.8")
check(added and all(k.startswith("wc3ac_") for k in added), "only wc3ac_* functions added (%d)" % len(added))
check(changed == ["wc3mm_BootOnce"], "only wc3mm_BootOnce (init) changed vs v8.8")
check(fo["wc3mm_BootOnce"].replace('    call ExecuteFunc("wc3ac_Init")\n', "") == f8["wc3mm_BootOnce"], "BootOnce: exactly +1 line ExecuteFunc(wc3ac_Init)")
bo = fo["wc3mm_BootOnce"]
check(bo.index('ExecuteFunc("wc3bp_Init")') < bo.index('ExecuteFunc("wc3cg_Init")') < bo.index('ExecuteFunc("wc3uv_Init")') < bo.index('ExecuteFunc("wc3ac_Init")'),
      "BootOnce order: wc3bp -> wc3cg -> wc3uv -> wc3ac")

fb = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(b._read(BASE))}
HOOKED = {"InitBlizzard", "udh_OnUnitDeath"} | {f for f, _ in b.BOOT_HOOKS}
check(all(k in fo for k in fb), "no original function deleted")
check(all(fo[k] == v for k, v in fb.items() if k not in HOOKED and not k.startswith(b.OURS)), "original function bodies byte-identical (except InitBlizzard, boot hooks, udh_OnUnitDeath)")
for pfx in ("udh_", "KEOQUAI_", "wc3uv_", "wc3bp_", "wc3cg_"):
    a = sum(1 for k in f8 if k.startswith(pfx)); c = sum(1 for k in fo if k.startswith(pfx))
    check(a == c > 0, "%s* all present (%d)" % (pfx, a))
check(all(fo[k] == f8[k] for k in f8 if k.startswith(("wc3bp_", "wc3cg_", "wc3uv_", "wc3mm_")) and k != "wc3mm_BootOnce"),
      "F6 Balo / F7 / kho phu / F8 + ghim / Kho Unit functions identical to v8.8")
check(out.count("udh_InitTrig_HotkeyV()") == 0 and "function udh_InitTrig_HotkeyV takes" in out, "udh_InitTrig_HotkeyV still uncalled (V key off)")
nsl = len(re.findall(r"^\s*call\s+BlzFrameSetLevel", out, re.M))
check(nsl == 0 and "call BlzFrameSetLevel" not in fn, "call BlzFrameSetLevel occurrences: %d" % nsl)

# wc3ac feature checks
need = ["wc3ac_Init", "wc3ac_BuildUI", "wc3ac_OnIssued", "wc3ac_OnSpell", "wc3ac_OnChannel", "wc3ac_OnEndCast", "wc3ac_OnHover",
        "wc3ac_OnMouseDown", "wc3ac_OnSelect", "wc3ac_ToggleSlot", "wc3ac_AbilAtSlot", "wc3ac_UpdateGlow", "wc3ac_Tick",
        "wc3ac_ProcessUnit", "wc3ac_TryCast", "wc3ac_PickTarget", "wc3ac_ValidTarget", "wc3ac_OnDeath", "wc3ac_OnChat",
        "wc3ac_IsBasicOrder", "wc3ac_MarkNativeByOrd", "wc3ac_CountOn"]
check(all(n in fo for n in need), "wc3ac functions present: %s" % ", ".join(need))
ini = fo.get("wc3ac_Init", "")
for s in ["EVENT_PLAYER_UNIT_ISSUED_ORDER", "EVENT_PLAYER_UNIT_ISSUED_POINT_ORDER", "EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER",
          "EVENT_PLAYER_UNIT_SPELL_CAST", "EVENT_PLAYER_UNIT_SPELL_EFFECT", "EVENT_PLAYER_UNIT_SPELL_CHANNEL",
          "EVENT_PLAYER_UNIT_SPELL_ENDCAST", "EVENT_PLAYER_UNIT_SPELL_FINISH", "EVENT_PLAYER_UNIT_SELECTED",
          "EVENT_PLAYER_UNIT_DESELECTED", "EVENT_PLAYER_MOUSE_DOWN", '"-ac"', "0.25, true, function wc3ac_Tick"]:
    check(s in ini, "Init registers: " + s)
oi = fo.get("wc3ac_OnIssued", "")
for s in ["GetIssuedOrderId()", "udh_IsActiveHumanPlayer(GetOwningPlayer(u))", "wc3ac_IsBasicOrder(ord)", "wc3ac_EndsOn(s)", "wc3ac_EndsOff(s)",
          "wc3ac_U_LASTORD, ord", "wc3ac_U_LASTTYPE, 2", "wc3ac_U_LASTTYPE, 3", "wc3ac_U_LASTTYPE, 1"]:
    check(s in oi, "OnIssued: " + s)
bo_ = fo.get("wc3ac_IsBasicOrder", "")
for s in ["851971", "851986", "851983", "851990", "851972", "851993", "851984", "852002 and ord <= 852013"]:
    check(s in bo_, "basic order skipped: " + s)
sp = fo.get("wc3ac_OnSpell", "")
for s in ["GetSpellAbilityId()", "GetUnitAbilityLevel(u, abilId) <= 0", "ABILITY_BF_ITEM_ABILITY", "wc3ac_clock - LoadReal", "GetSpellTargetUnit()",
          "IsUnitAlly(t, GetOwningPlayer(u))", "BlzGetAbilityPosX(abilId)", "BlzGetAbilityPosY(abilId)", "py * 4 + px",
          "wc3ac_KEY_ORDER, ord", "wc3ac_KEY_TYPE, ct", "wc3ac_KEY_SIDE, side", "wc3ac_RegisterLearned(abilId)", "wc3ac_IsNativeOrd(s)"]:
    check(s in sp, "OnSpell learns: " + s)
bu = fo.get("wc3ac_BuildUI", "")
for s in ["BlzGetOriginFrame(ORIGIN_FRAME_COMMAND_BUTTON, i)", "i >= 12", 'BlzCreateFrameByType("BACKDROP"', "BlzFrameSetAllPoints(gl, btn)",
          "UI\\\\wc3mm\\\\slot_hover.tga", "BlzFrameSetEnable(gl, false)", "FRAMEEVENT_MOUSE_ENTER", "FRAMEEVENT_MOUSE_LEAVE"]:
    check(s in bu, "BuildUI glow/hover: " + s)
md = fo.get("wc3ac_OnMouseDown", "")
check("MOUSE_BUTTON_TYPE_RIGHT" in md and "wc3ac_HoverSlot[pid] >= 0" in md and "wc3ac_ToggleSlot(pid)" in md, "MouseDown: right button + hovered command slot -> toggle")
tg = fo.get("wc3ac_ToggleSlot", "")
for s in ["wc3ac_SelUnit[pid]", "GetOwningPlayer(u) != p", "wc3ac_AbilAtSlot(u, slot)", "wc3ac_KEY_NATIVE", "Auto-Cast BẬT: ", "Auto-Cast TẮT: ",
          "Hãy dùng tay skill ở ô này 1 lần để học lệnh, rồi chuột phải lại để bật Auto-Cast.", "slot >= 5",
          "GroupAddUnit(wc3ac_ActiveGroup, u)", "GroupRemoveUnit(wc3ac_ActiveGroup, u)", "wc3ac_UpdateGlow(pid)"]:
    check(s in tg, "ToggleSlot: " + s)
gl_ = fo.get("wc3ac_UpdateGlow", "")
check("GetLocalPlayer() == Player(pid)" in gl_ and "BlzFrameSetVisible(wc3ac_glow[i], on)" in gl_, "glow drawn local-only (no desync)")
pu = fo.get("wc3ac_ProcessUnit", "")
for s in ["udh_IsActiveHumanPlayer(GetOwningPlayer(u))", "IsUnitHidden(u)", "IsUnitPaused(u)", "wc3ac_U_CHAN", "GetUnitCurrentOrder(u)",
          "ord != 0 and ord != 851983 and ord != 851993", "wc3ac_TryCast(u, a)"]:
    check(s in pu, "ProcessUnit guard: " + s)
tc = fo.get("wc3ac_TryCast", "")
for s in ["BlzGetUnitAbilityCooldownRemaining(u, abilId) > 0.05", "BlzGetUnitAbilityManaCost(u, abilId, lvl - 1)", "UNIT_STATE_MANA",
          "IssueImmediateOrderById(u, ord)", "IssueTargetOrderById(u, ord, t)", "IssuePointOrderById(u, ord, GetUnitX(t), GetUnitY(t))",
          "ABILITY_RLF_CAST_RANGE, lvl - 1", "rng < 150.0", "rng = 600.0", "wc3ac_PickTarget(u, rng"]:
    check(s in tc, "TryCast: " + s)
pk = fo.get("wc3ac_PickTarget", "")
for s in ["GroupEnumUnitsInRange(g, GetUnitX(u), GetUnitY(u), rng, null)", "GetRandomInt(1, n) == 1", "IsUnitEnemy(t, owner)", "IsUnitAlly(t, owner)",
          "UNIT_TYPE_STRUCTURE", "pickStruct", "call DestroyGroup(g)"]:
    check(s in pk, "PickTarget reservoir: " + s)
vt = fo.get("wc3ac_ValidTarget", "")
for s in ["wc3ac_Alive(t)", "'Aloc'", "'Avul'", "IsUnitHidden(t)", "IsUnitVisible(t, owner)"]:
    check(s in vt, "ValidTarget: " + s)
acf = [fo[k] for k in fo if k.startswith("wc3ac_")]
check(sum(x.count("CreateGroup()") for x in acf) == sum(x.count("DestroyGroup(") for x in acf) + 1, "wc3ac: every temporary CreateGroup destroyed (1 persistent wc3ac_ActiveGroup)")
check(sum(len(re.findall(r"\b(?:Create|Remove)Location\b|\bLocation\s*\(", x)) for x in acf) == 0, "wc3ac: no locations created")
check("GroupAddGroup" not in fn.replace("BlzGroupAddGroupFast", ""), "wc3ac: uses BlzGroupAddGroupFast (GroupAddGroup not in common_1311.j)")
for k in ("OSKEY_F6", "OSKEY_F7", "OSKEY_F8"):
    check(k not in fn, "autocast uses no hotkey " + k)

if os.path.isdir(PKG): shutil.rmtree(PKG)
zv.extractall(PKG)
open(PKG + "/Scripts/blizzard.j", "wb").write(out.encode("utf-8"))
print("pjass blizzard.j:", pj(PKG + "/Scripts/blizzard.j"))
print("pjass MocKiem sample .pld:", pj(PKG + "/mau_ghep_do/wc3mm_craft.pld"))

bat = open(PKG + "/install_inv18.bat", "rb").read().decode("ascii")
bat = rep(bat, "echo   CAI DAT WC3 INV14 v8.8 - Kho phu + Balo F6 (Ban do) + Ghep Do F8 + Ghim + Kho Unit 90 o (1.31.1 x86)",
          "echo   CAI DAT WC3 INV14 v8.9 - Kho phu + Balo F6 + Ghep Do F8 + Ghim + Kho Unit 90 o + Auto-Cast moi skill (1.31.1 x86)")
open(PKG + "/install_inv18.bat", "wb").write(bat.encode("ascii"))
un = open(PKG + "/uninstall_inv18.bat", "rb").read().decode("ascii")
un = rep(un, "echo   GO CAI DAT WC3 INV14 v8.8 - Kho phu + Balo F6 (Ban do) + Ghep Do F8 + Ghim + Kho Unit 90 o",
         "echo   GO CAI DAT WC3 INV14 v8.9 - Kho phu + Balo F6 + Ghep Do F8 + Ghim + Kho Unit 90 o + Auto-Cast moi skill")
open(PKG + "/uninstall_inv18.bat", "wb").write(un.encode("ascii"))
hd = zv.read("HUONG_DAN_CAI_DAT.txt").decode("utf-8")
assert hd.startswith("THAY ĐỔI Ở BẢN v8.8")
head = open(os.path.join(HERE, "HUONG_DAN_v89_head.txt"), encoding="utf-8").read().rstrip("\n") + "\n\n"
open(PKG + "/HUONG_DAN_CAI_DAT.txt", "wb").write((head + hd).encode("utf-8"))

same = 0
for nm in zv.namelist():
    if nm.startswith(("UI/", "wc3_inv18/", "mau_ghep_do/")):
        if zv.read(nm) == open(PKG + "/" + nm, "rb").read(): same += 1
        else: print("DIFF", nm); ok = False
print("UI/* + wc3_inv18/* + mau_ghep_do/* identical to v8.8: %d files" % same)
check(same == sum(1 for n in zv.namelist() if n.startswith(("UI/", "wc3_inv18/", "mau_ghep_do/"))), "unchanged assets identical to v8.8 (dll unchanged)")
if not ok:
    sys.exit("BUILD FAILED")
if os.path.exists(ZIP): os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for info in zv.infolist():
        zf.write(os.path.join(PKG, info.filename), info.filename)
zt = zipfile.ZipFile(ZIP)
print("testzip:", zt.testzip(), "| entries:", len(zt.infolist()), "| same names as v8.8:", zt.namelist() == zv.namelist())
check(zt.testzip() is None and zt.namelist() == zv.namelist(), "zip entries identical list to v8.8, CRC ok")
zb = zt.read("Scripts/blizzard.j").decode("utf-8")
check(zb == out, "zip blizzard.j == built text")
check(sha(V88Z) == v88_sha_before, "v8.8 zip unchanged")
p = subprocess.run(["unzip", "-t", ZIP], capture_output=True, text=True)
print("unzip -t:", p.stdout.strip().splitlines()[-1])
check(p.returncode == 0 and "No errors detected" in p.stdout, "unzip -t clean")
print("zip", ZIP, os.path.getsize(ZIP), "sha256", sha(ZIP))
if not ok:
    sys.exit("BUILD FAILED")
print("ALL OK")
