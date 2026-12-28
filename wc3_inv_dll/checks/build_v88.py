#!/usr/bin/env python3
# Build WC3_Inv18_x86_v8.8.zip: v8.7 + Kho Unit 90 o (wc3uv_*): nut nho "Kho X/90" tren goc phai khung ky nang,
#   cua so 3 trang x 30 o, avatar unit, bang chi so khi re chuot, Cat dang chon / Cat tat ca / Tu cat (-rev).
#   Nen = Scripts/blizzard.j cua v8.7 (tai tao tu nguon repo + kiem tra giong het zip v8.7). UI/* + dll giu nguyen.
#   Khong ghi de WC3_Inv18_x86_v8.7.zip.
import hashlib, os, re, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
MM = "/workspace/wc3_tool_mod_menu"
sys.path.insert(0, MM + "/modmenu_custom_ui"); sys.path.insert(0, MM)
import build_package as b
BASE = "/home/box/agent-data/agents/1b4cf042-fd7d-421b-84f0-167b08d7be94/attachments/9512ecf944ada327f14c2e0cfbe55b6b98760122d1eaaf87dd132142d29606b3.j"
V87Z = os.path.join(HERE, "WC3_Inv18_x86_v8.7.zip")
PKG = os.path.join(HERE, "pkg_v88")
ZIP = os.path.join(HERE, "WC3_Inv18_x86_v8.8.zip")
JD = MM + "/modmenu_custom_ui/jass/"
UV_SRC = JD + "wc3uv_unit_vault.j"
UV_GLB = JD + "wc3uv_globals.j"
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

v87_sha_before = sha(V87Z)
zv = zipfile.ZipFile(V87Z)
v87bj = zv.read("Scripts/blizzard.j").decode("utf-8")

# 0) bo cuc cu (F6 / F8+ghim / F7) + pytest
p = run([os.path.join(HERE, "check_layout_v80.py"), JD + "wc3bp_backpack_ui.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F6 Balo layout: 0 overlaps")
p = run([os.path.join(HERE, "check_layout_v87.py"), JD + "wc3cg_craft_ui.j", JD + "wc3cg_globals.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F8 + pinned HUD layout (v8.7): 0 overlaps")
p = run([os.path.join(HERE, "check_layout_f7_v82.py"), JD + "wc3mm_custom_ui.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F7 Utilities layout: 0 overlaps")
p = subprocess.run([sys.executable, "-m", "pytest", "-q", MM + "/tests/test_craft_pld.py"], capture_output=True, text=True, cwd=MM)
print("test_craft_pld.py:", (p.stdout.strip().splitlines() or ["?"])[-1])
check(p.returncode == 0, "tests/test_craft_pld.py 100% pass (same suite as build_v87)")

# 1) nen v8.7 tai tao duoc tu nguon
VLINE = "    call udh_InitTrig_HotkeyV()\n"
def drop_v(text):
    ib = re.search(r"^function InitBlizzard takes.*?^endfunction", text, re.S | re.M)
    body = ib.group(0)
    if VLINE in body:
        text = text[:ib.start()] + body.replace(VLINE, "") + text[ib.end():]
    return text
check(drop_v(b.inject(b._read(BASE), *b.read_sources())) == v87bj, "v8.7 blizzard.j reproduced byte-identical from repo sources (inject + V patch)")

# 2) chen wc3uv
gl = open(UV_GLB, encoding="utf-8").read().rstrip("\n")
fn = open(UV_SRC, encoding="utf-8").read().rstrip("\n")
out = v87bj
check("wc3uv_" not in out, "v8.7 has no wc3uv_ yet")
# globals: ngay truoc endglobals
gi = out.index("\nendglobals")
out = out[:gi] + "\n" + gl + out[gi:]
# functions: ngay truoc khoi wc3mm (truoc comment header neu co)
# cuoi file: wc3uv_* goi wc3bp_Close / wc3mm_Close (dinh nghia sau khoi wc3mm) -> phai nam SAU tat ca
assert out.endswith("\n")
out = out + "\n" + fn + "\n"
# BootOnce: + wc3uv_Init sau wc3cg_Init
out = rep(out, '    call ExecuteFunc("wc3cg_Init")\nendfunction', '    call ExecuteFunc("wc3cg_Init")\n    call ExecuteFunc("wc3uv_Init")\nendfunction')
# udh_OnUnitDeath: sau khi tao revived
HOOK_OLD = '''            if revived != null then
                call SetUnitLifePercentBJ(revived, 100)
                call DestroyEffect(AddSpecialEffect("Abilities\\\\Spells\\\\Human\\\\Resurrect\\\\ResurrectTarget.mdl", x, y))
            endif'''
HOOK_NEW = '''            if revived != null then
                call SetUnitLifePercentBJ(revived, 100)
                call DestroyEffect(AddSpecialEffect("Abilities\\\\Spells\\\\Human\\\\Resurrect\\\\ResurrectTarget.mdl", x, y))
                // v8.8 wc3uv: Tu cat (-rev) -> Kho Unit (TriggerExecute dong bo; wc3uv_OnRevived nam sau trong file)
                if wc3uv_revTrig != null and revived != null then
                    set wc3uv_revU = revived
                    set wc3uv_revP = killerOwner
                    call TriggerExecute(wc3uv_revTrig)
                endif
            endif'''
out = rep(out, HOOK_OLD, HOOK_NEW)

fo = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(out)}
f7 = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(v87bj)}
added = sorted(set(fo) - set(f7)); removed = sorted(set(f7) - set(fo))
changed = sorted(k for k in f7 if k in fo and f7[k] != fo[k])
print("blizzard.j lines v8.7=%d v8.8=%d | funcs v8.7=%d v8.8=%d" % (len(v87bj.splitlines()), len(out.splitlines()), len(f7), len(fo)))
print("  added (%d): %s" % (len(added), ", ".join(added)))
print("  changed vs v8.7: %s | removed: %s" % (changed, removed))
check(not removed, "no function removed vs v8.7")
check(added and all(k.startswith("wc3uv_") for k in added), "only wc3uv_* functions added (%d)" % len(added))
check(changed == ["udh_OnUnitDeath", "wc3mm_BootOnce"], "only udh_OnUnitDeath (revive hook) + wc3mm_BootOnce (init) changed vs v8.7")
check(fo["wc3mm_BootOnce"].replace('    call ExecuteFunc("wc3uv_Init")\n', "") == f7["wc3mm_BootOnce"], "BootOnce: exactly +1 line ExecuteFunc(wc3uv_Init)")
bo = fo["wc3mm_BootOnce"]
check(bo.index('ExecuteFunc("wc3bp_Init")') < bo.index('ExecuteFunc("wc3cg_Init")') < bo.index('ExecuteFunc("wc3uv_Init")'), "BootOnce order: wc3bp -> wc3cg -> wc3uv")
dh_old, dh_new = f7["udh_OnUnitDeath"], fo["udh_OnUnitDeath"]
extra = [l for l in dh_new.split("\n") if l not in dh_old.split("\n")]
check([l for l in dh_old.split("\n") if l not in dh_new.split("\n")] == [] and len(extra) == 6, "udh_OnUnitDeath: only %d lines added, none removed/changed" % len(extra))
check(dh_new.index("set revived = CreateUnit(") < dh_new.index("call TriggerExecute(wc3uv_revTrig)") < dh_new.index("set revived = null"), "hook sits right after revived = CreateUnit(...) and its setup")

# originals preserved
fb = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(b._read(BASE))}
HOOKED = {"InitBlizzard", "udh_OnUnitDeath"} | {f for f, _ in b.BOOT_HOOKS}
check(all(k in fo for k in fb), "no original function deleted")
check(all(fo[k] == v for k, v in fb.items() if k not in HOOKED and not k.startswith(b.OURS)), "original function bodies byte-identical (except InitBlizzard, boot hooks, udh_OnUnitDeath)")
for pfx in ("udh_", "KEOQUAI_"):
    a = sum(1 for k in fb if k.startswith(pfx)); c = sum(1 for k in fo if k.startswith(pfx))
    check(a == c > 0, "%s* all present (%d)" % (pfx, a))
check(all(fo[k] == f7[k] for k in f7 if k.startswith(("wc3bp_", "wc3cg_")) or (k.startswith("wc3mm_") and k != "wc3mm_BootOnce")),
      "F6 Balo / F7 / kho phu / F8 + ghim functions (wc3bp_*, wc3mm_*, wc3cg_*) identical to v8.7")
check(out.count("udh_InitTrig_HotkeyV()") == 0 and "function udh_InitTrig_HotkeyV takes" in out, "udh_InitTrig_HotkeyV still uncalled (V key off, as v8.7)")
nsl = len(re.findall(r"^\s*call\s+BlzFrameSetLevel", out, re.M))
check(nsl == 0 and "call BlzFrameSetLevel" not in fn, "call BlzFrameSetLevel occurrences: %d (comment mentions ignored)" % nsl)

# wc3uv feature checks
need = ["wc3uv_IsEligible", "wc3uv_StoreUnit", "wc3uv_ReleaseSlot", "wc3uv_StoreMany", "wc3uv_OnRevived", "wc3uv_Stats", "wc3uv_Icon",
        "wc3uv_Render", "wc3uv_MkToggle", "wc3uv_BuildUI", "wc3uv_Init", "wc3uv_OnClick", "wc3uv_OnHover", "wc3uv_Tick", "wc3uv_Get", "wc3uv_OnEsc"]
check(all(n in fo for n in need), "wc3uv functions present: %s" % ", ".join(need))
el = fo.get("wc3uv_IsEligible", "")
for s in ["u == null", "GetOwningPlayer(u) != p", "GetWidgetLife(u) <= 0.405", "UNIT_TYPE_STRUCTURE", "UNIT_TYPE_HERO", "'Aloc'", "'ngme'", "wc3uv_IsStored(u)"]:
    check(s in el, "IsEligible checks: " + s)
st = fo.get("wc3uv_StoreUnit", "")
for s in ["wc3uv_FreeSlot(pid)", "ShowUnit(u, false)", "PauseUnit(u, true)", "SetUnitInvulnerable(u, true)", 'IssueImmediateOrder(u, "stop")', "SaveBoolean(wc3uv_ht"]:
    check(s in st, "StoreUnit: " + s)
rl = fo.get("wc3uv_ReleaseSlot", "")
for s in ["wc3uv_Get(pid, slot)", "udh_RandomHeroOf(p)", "GetStartLocationX", "ShowUnit(u, true)", "PauseUnit(u, false)", "SetUnitInvulnerable(u, false)",
          "SetUnitPosition(u", "MassTeleportTarget.mdl", "RemoveSavedBoolean"]:
    check(s in rl, "ReleaseSlot: " + s)
sm = fo.get("wc3uv_StoreMany", "")
check("GroupEnumUnitsSelected(g, p, null)" in sm and "GroupEnumUnitsOfPlayer(g, p, null)" in sm and "call DestroyGroup(g)" in sm, "StoreMany: selected / all units, group destroyed")
for s in ["Đã cất ", "Không có unit hợp lệ đang chọn", "Kho đã đầy"]:
    check(s in sm, "StoreMany feedback: " + s)
rv = fo.get("wc3uv_OnRevived", "")
check("wc3uv_autoRev[pid]" in rv and "wc3uv_StoreUnit(p, u)" in rv and "Kho Unit đầy, unit hồi sinh xuất hiện ngoài bản đồ" in rv, "OnRevived: auto flag, store, full-vault message")
ss = fo.get("wc3uv_Stats", "")
for s in ["GetUnitLevel(u)", "BlzGetUnitMaxHP(u)", "BlzGetUnitMaxMana(u) > 0", "BlzGetUnitBaseDamage(u, 0)", "BlzGetUnitDiceNumber(u, 0)", "BlzGetUnitDiceSides(u, 0)",
          "BlzGetUnitBaseDamage(u, 1)", "BlzGetUnitAttackCooldown(u, w)", "UNIT_WEAPON_RF_ATTACK_RANGE", "BlzGetUnitArmor(u)", "GetUnitMoveSpeed(u)", "UnitItemInSlot(u, k)", "GetItemName(it)"]:
    check(s in ss, "Stats: " + s)
rd = fo.get("wc3uv_Render", "")
check("GetUnitName(u)" in rd and "Bấm vào ô để gọi unit ra gần Hero" in rd and "GetLocalPlayer() == Player(pid)" in rd, "Render: gold name, footer hint, local-only drawing")
check("BlzGetAbilityIcon(GetUnitTypeId(u))" in fo.get("wc3uv_Icon", "") and "BTNSelectHeroOn.blp" in fo.get("wc3uv_Icon", ""), "Icon: BlzGetAbilityIcon(unit type) + fallback")
bu = fo.get("wc3uv_BuildUI", "")
tg = fo.get("wc3uv_MkToggle", "")
check("FRAMEPOINT_BOTTOMRIGHT, 0.793, 0.1665" in tg and "0.064, 0.022" in tg and "Kho|r 0/90" in tg and "Bấm để mở/đóng" in tg, "small toggle: bottom-right (0.793, 0.1665), 0.064x0.022, 'Kho 0/90', hover tip")
check("KHO UNIT" in bu and bu.count("Trang ") >= 3 and '"X"' in bu and '"Cất đang chọn"' in bu and '"Cất tất cả"' in bu and '"Tự cất (-rev): TẮT"' in bu, "window: title, Trang 1..3, X, 3 footer buttons")
check("k >= wc3uv_PER_PAGE" in bu and "(k / 6) * 6" in bu and "constant integer wc3uv_SLOTS = 90" in out and "constant integer wc3uv_PER_PAGE = 30" in out
      and "constant integer wc3uv_PAGES = 3" in out, "90 slots = 3 pages x 30 (6x5)")
check("WC3MM_Panel" in bu and "WC3MM_SlotBackdrop" in fo["wc3uv_MkSlot"] and "WC3MM_InvHit" in fo["wc3uv_MkSlot"], "same WC3MM_* FDF templates as F6 Balo")
check("FRAMEEVENT_MOUSE_ENTER" in fo["wc3uv_MkSlot"] and "FRAMEEVENT_MOUSE_LEAVE" in fo["wc3uv_MkSlot"], "slot hover enter/leave registered")
check("OSKEY_F6" not in fn and "OSKEY_F7" not in fn and "OSKEY_F8" not in fn, "vault uses no F6/F7/F8 hotkey")
check("boolean array wc3uv_autoRev" in out and "set wc3uv_autoRev[i] = false" in fo["wc3uv_Init"], "auto-store default TAT")
# hashtable child keys: vault uses 30 on wc3mm_ht, others use 0,1,2,7,20
keys = set(re.findall(r"wc3mm_ht, [^,\n]+, (\d+)", v87bj))
check("30" not in keys, "wc3mm_ht child key 30 unused before v8.8 (used: %s)" % sorted(keys, key=int))
# moi CreateGroup trong wc3uv co DestroyGroup
uvf = [fo[k] for k in fo if k.startswith("wc3uv_")]
check(sum(x.count("CreateGroup()") for x in uvf) == sum(x.count("DestroyGroup(") for x in uvf), "wc3uv: every CreateGroup destroyed")
check(sum(len(re.findall(r"\b(?:Create|Remove)Location\b|\bLocation\s*\(", x)) for x in uvf) == 0, "wc3uv: no locations created")

# layout cua so Kho Unit
PX, PY, PW, PH = 0.09, 0.585, 0.62, 0.40
rects = []
def add(name, x, y, w, h):  # x,y from panel top-left, y negative
    rects.append((name, PX + x, PY + y - h, PX + x + w, PY + y))
add("title", 0.026, -0.019, 0.200, 0.022)
for i in range(3): add("page%d" % i, 0.300 + i * 0.086, -0.017, 0.080, 0.026)
add("close", 0.566, -0.016, 0.030, 0.028)
for k in range(30): add("slot%d" % k, 0.026 + (k % 6) * 0.044, -0.054 - (k // 6) * 0.044, 0.040, 0.040)
add("detail", 0.296, -0.050, 0.304, 0.226)
add("storeSel", 0.026, -0.284, 0.120, 0.028)
add("storeAll", 0.152, -0.284, 0.100, 0.028)
add("auto", 0.258, -0.284, 0.150, 0.028)
add("status", 0.026, -0.318, 0.570, 0.018)
bad = []
for i in range(len(rects)):
    for j in range(i + 1, len(rects)):
        a, c = rects[i], rects[j]
        if a[1] < c[3] - 1e-9 and c[1] < a[3] - 1e-9 and a[2] < c[4] - 1e-9 and c[2] < a[4] - 1e-9:
            bad.append((a[0], c[0]))
inside = all(r[1] >= PX + 0.012 and r[3] <= PX + PW - 0.012 and r[2] >= PY - PH + 0.012 and r[4] <= PY - 0.012 for r in rects)
check(not bad and inside, "Kho Unit window layout: %d rects, %d overlaps, all inside panel (bottom %.3f >= 0.185 above 8-slot bar)" % (len(rects), len(bad), min(r[2] for r in rects)))
check(abs((PY - PH) - 0.185) < 1e-9, "panel bottom 0.185")
# nut nho: tren command card, trong 4:3
tx0, ty0, tx1, ty1 = 0.793 - 0.064, 0.1665, 0.793, 0.1665 + 0.022
check(0.0 <= tx0 and tx1 <= 0.8 and ty1 <= 0.6 and ty0 >= 0.160, "toggle rect x %.3f..%.3f y %.4f..%.4f inside 4:3 and above command card top (~0.16)" % (tx0, tx1, ty0, ty1))
check(tx0 >= PX + PW, "toggle (x %.3f..%.3f) is right of the Kho Unit / Balo window (x <= %.2f): no overlap" % (tx0, tx1, PX + PW))

if os.path.isdir(PKG): shutil.rmtree(PKG)
zv.extractall(PKG)
open(PKG + "/Scripts/blizzard.j", "wb").write(out.encode("utf-8"))
print("pjass blizzard.j:", pj(PKG + "/Scripts/blizzard.j"))
print("pjass MocKiem sample .pld:", pj(PKG + "/mau_ghep_do/wc3mm_craft.pld"))

bat = open(PKG + "/install_inv18.bat", "rb").read().decode("ascii")
bat = rep(bat, "echo   CAI DAT WC3 INV14 v8.7 - Kho phu + Balo F6 (Ban do) + Ghep Do F8 + Ghim keo-tha toan man hinh (1.31.1 x86)",
          "echo   CAI DAT WC3 INV14 v8.8 - Kho phu + Balo F6 (Ban do) + Ghep Do F8 + Ghim + Kho Unit 90 o (1.31.1 x86)")
open(PKG + "/install_inv18.bat", "wb").write(bat.encode("ascii"))
un = open(PKG + "/uninstall_inv18.bat", "rb").read().decode("ascii")
un = rep(un, "echo   GO CAI DAT WC3 INV14 v8.7 - Kho phu + Balo F6 (Ban do) + Ghep Do F8 + Ghim keo-tha toan man hinh",
         "echo   GO CAI DAT WC3 INV14 v8.8 - Kho phu + Balo F6 (Ban do) + Ghep Do F8 + Ghim + Kho Unit 90 o")
open(PKG + "/uninstall_inv18.bat", "wb").write(un.encode("ascii"))
hd = zv.read("HUONG_DAN_CAI_DAT.txt").decode("utf-8")
assert hd.startswith("THAY ĐỔI Ở BẢN v8.7")
head = open(os.path.join(HERE, "HUONG_DAN_v88_head.txt"), encoding="utf-8").read().rstrip("\n") + "\n\n"
open(PKG + "/HUONG_DAN_CAI_DAT.txt", "wb").write((head + hd).encode("utf-8"))

same = 0
for nm in zv.namelist():
    if nm.startswith(("UI/", "wc3_inv18/", "mau_ghep_do/")):
        if zv.read(nm) == open(PKG + "/" + nm, "rb").read(): same += 1
        else: print("DIFF", nm); ok = False
print("UI/* + wc3_inv18/* + mau_ghep_do/* identical to v8.7: %d files" % same)
check(same == sum(1 for n in zv.namelist() if n.startswith(("UI/", "wc3_inv18/", "mau_ghep_do/"))), "unchanged assets identical to v8.7")
if not ok:
    sys.exit("BUILD FAILED")
if os.path.exists(ZIP): os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for info in zv.infolist():
        zf.write(os.path.join(PKG, info.filename), info.filename)
zt = zipfile.ZipFile(ZIP)
print("testzip:", zt.testzip(), "| entries:", len(zt.infolist()), "| same names as v8.7:", zt.namelist() == zv.namelist())
check(zt.testzip() is None and zt.namelist() == zv.namelist(), "zip entries identical list to v8.7, CRC ok")
zb = zt.read("Scripts/blizzard.j").decode("utf-8")
check(zb == out, "zip blizzard.j == built text")
check(sha(V87Z) == v87_sha_before, "v8.7 zip unchanged")
p = subprocess.run(["unzip", "-t", ZIP], capture_output=True, text=True)
print("unzip -t:", p.stdout.strip().splitlines()[-1])
check(p.returncode == 0 and "No errors detected" in p.stdout, "unzip -t clean")
print("zip", ZIP, os.path.getsize(ZIP), "sha256", sha(ZIP))
if not ok:
    sys.exit("BUILD FAILED")
print("ALL OK")
