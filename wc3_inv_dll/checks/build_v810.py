#!/usr/bin/env python3
# Build WC3_Inv18_x86_v8.10.zip: v8.9 +
#   1) chuot phai len o ky nang (Auto-Cast) doc qua wc3_inv18.dll moi (lenh 7793, khong nuot chuot phai)
#   2) nut "Kho X/90" sat mep phai man hinh rong (BlzFrameSetPoint tuong doi GAME_UI, cha = Leaderboard rieng v8.7)
#   3) khung ghim cong thuc F8 keo duoc toi 2 mep man hinh rong (bo BlzFrameSetAbsPoint bi kep 0..0.8)
#   Nen = Scripts/blizzard.j cua v8.9. Khong ghi de WC3_Inv18_x86_v8.9.zip.
import hashlib, os, re, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
MM = "/workspace/wc3_tool_mod_menu"
sys.path.insert(0, MM + "/modmenu_custom_ui"); sys.path.insert(0, MM)
import build_package as b
BASE = "/home/box/agent-data/agents/1b4cf042-fd7d-421b-84f0-167b08d7be94/attachments/9512ecf944ada327f14c2e0cfbe55b6b98760122d1eaaf87dd132142d29606b3.j"
V89Z = os.path.join(HERE, "WC3_Inv18_x86_v8.9.zip")
PKG = os.path.join(HERE, "pkg_v810")
ZIP = os.path.join(HERE, "WC3_Inv18_x86_v8.10.zip")
JD = MM + "/modmenu_custom_ui/jass/"
DLLSRC = MM + "/wc3_inv_dll/src/wc3_inv18_standalone.c"
WORK = os.path.join(HERE, "work810")
V89_COMMIT = "d0921f3"
STRICT = ["+shadow", "+rb", "+filter", "+checklongnames", "+checknumberliterals", "+checkstringlength"]
D = MM + "/wc3tr/data"
SRC = ["wc3ac_autocast", "wc3ac_globals", "wc3uv_unit_vault", "wc3uv_globals", "wc3cg_craft_ui"]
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
def v89src(f):
    return subprocess.run(["git", "-C", MM, "show", "%s:modmenu_custom_ui/jass/%s.j" % (V89_COMMIT, f)], capture_output=True, text=True, encoding="utf-8").stdout

v89_sha_before = sha(V89Z)
zv = zipfile.ZipFile(V89Z)
v89bj = zv.read("Scripts/blizzard.j").decode("utf-8")
os.makedirs(WORK, exist_ok=True)

p = run([os.path.join(HERE, "check_layout_v80.py"), JD + "wc3bp_backpack_ui.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F6 Balo layout: 0 overlaps")
p = run([os.path.join(HERE, "check_layout_v87.py"), JD + "wc3cg_craft_ui.j", JD + "wc3cg_globals.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F8 + pinned HUD layout (v8.7): 0 overlaps")
p = run([os.path.join(HERE, "check_layout_f7_v82.py"), JD + "wc3mm_custom_ui.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F7 Utilities layout: 0 overlaps")
p = subprocess.run([sys.executable, "-m", "pytest", "-q", MM + "/tests/test_craft_pld.py"], capture_output=True, text=True, cwd=MM)
print("test_craft_pld.py:", (p.stdout.strip().splitlines() or ["?"])[-1])
check(p.returncode == 0, "tests/test_craft_pld.py 100% pass")

# 1) thay cac module da sua (ban v8.9 nam trong blizzard.j v8.9) bang ban nguon v8.10
out = v89bj
for f in SRC:
    old = v89src(f).strip("\n")
    new = open(JD + f + ".j", encoding="utf-8").read().strip("\n")
    check(old and out.count(old) == 1, "v8.9 module %s found exactly once in v8.9 blizzard.j" % f)
    check(new != old, "module %s changed for v8.10" % f)
    out = out.replace(old, new, 1)

fo = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(out)}
f9 = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(v89bj)}
added = sorted(set(fo) - set(f9)); removed = sorted(set(f9) - set(fo))
changed = sorted(k for k in f9 if k in fo and f9[k] != fo[k])
print("blizzard.j lines v8.9=%d v8.10=%d | funcs v8.9=%d v8.10=%d" % (len(v89bj.splitlines()), len(out.splitlines()), len(f9), len(fo)))
print("  added (%d): %s" % (len(added), ", ".join(added)))
print("  changed vs v8.9: %s | removed: %s" % (changed, removed))
check(not removed, "no function removed vs v8.9")
EXP_ADD = {"wc3ac_ToggleSlotForPlayer", "wc3ac_DllPoll", "wc3ac_OnSync", "wc3ac_SyncPing", "wc3uv_RightEdge", "wc3uv_PlaceToggle", "wc3cg_PinPlace"}
check(set(added) == EXP_ADD, "only expected functions added")
check(set(changed) <= {"wc3ac_ToggleSlot", "wc3ac_OnMouseDown", "wc3ac_Init", "wc3uv_MkToggle", "wc3uv_BuildUI", "wc3uv_Tick", "wc3cg_PinMoveTo", "wc3cg_BuildUI"},
      "only expected functions changed")
fb = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(b._read(BASE))}
HOOKED = {"InitBlizzard", "udh_OnUnitDeath"} | {f for f, _ in b.BOOT_HOOKS}
check(all(k in fo for k in fb), "no original function deleted")
check(all(fo[k] == v for k, v in fb.items() if k not in HOOKED and not k.startswith(b.OURS)), "original function bodies byte-identical (except InitBlizzard, boot hooks, udh_OnUnitDeath)")
for pfx in ("udh_", "KEOQUAI_", "wc3uv_", "wc3bp_", "wc3cg_", "wc3mm_", "wc3ac_"):
    a = sum(1 for k in f9 if k.startswith(pfx)); c = sum(1 for k in fo if k.startswith(pfx))
    check(c >= a > 0, "%s* all present (v8.9 %d, v8.10 %d)" % (pfx, a, c))
check(all(fo[k] == f9[k] for k in f9 if k.startswith(("wc3bp_", "wc3mm_"))), "F6 Balo / F7 / kho phu functions identical to v8.9")
check(out.count('ExecuteFunc("wc3ac_Init")') == 1 and out.count('ExecuteFunc("wc3uv_Init")') == 1, "init calls wc3uv_Init / wc3ac_Init kept")
check(out.count("udh_InitTrig_HotkeyV()") == 0 and "function udh_InitTrig_HotkeyV takes" in out, "udh_InitTrig_HotkeyV still uncalled (V key off)")
nsl = len(re.findall(r"^\s*call\s+BlzFrameSetLevel", out, re.M))
check(nsl == 0, "call BlzFrameSetLevel occurrences: %d" % nsl)

# feature checks
tg = fo.get("wc3ac_ToggleSlotForPlayer", "")
check("integer slot returns nothing" in tg and "wc3ac_AbilAtSlot(u, slot)" in tg and "wc3ac_HoverSlot" not in tg, "ToggleSlotForPlayer uses slot argument, not hover slot")
check("wc3ac_ToggleSlotForPlayer(Player(pid), wc3ac_HoverSlot[pid])" in fo.get("wc3ac_ToggleSlot", ""), "ToggleSlot (hover / -ac fallback) delegates to ToggleSlotForPlayer")
dp = fo.get("wc3ac_DllPoll", "")
for s in ["GetPlayerId(GetLocalPlayer())", "call UnitDropItemSlot(null, null, 7793)", "set v = UnitInventorySize(null)", "v >= 100 and v <= 111",
          "BlzSendSyncData(wc3ac_SYNC, I2S(slot))", "call wc3ac_ToggleSlotForPlayer(Player(pid), slot)"]:
    check(s in dp, "DllPoll: " + s)
sy = fo.get("wc3ac_OnSync", "")
check("wc3ac_ToggleSlotForPlayer(Player(pid), S2I(d))" in sy and 'd == "ping"' in sy, "OnSync: synced toggle for the triggering player")
ini = fo.get("wc3ac_Init", "")
for s in ["BlzTriggerRegisterPlayerSyncEvent(sy, Player(i), wc3ac_SYNC, false)", "0.03, true, function wc3ac_DllPoll", "EVENT_PLAYER_MOUSE_DOWN", '"-ac"']:
    check(s in ini, "wc3ac_Init: " + s)
check('constant string wc3ac_SYNC = "wc3acrc"' in out, "sync prefix wc3acrc")
pt = fo.get("wc3uv_PlaceToggle", "")
for s in ["wc3cg_pinWide and wc3cg_pinLbF != null", "wc3uv_RightEdge() - 0.8 - 0.006", "BlzFrameClearAllPoints(wc3uv_toggle)",
          "BlzFrameSetPoint(wc3uv_toggle, FRAMEPOINT_BOTTOMRIGHT, g, FRAMEPOINT_BOTTOMRIGHT, off, 0.1665)"]:
    check(s in pt, "PlaceToggle: " + s)
check("0.4 + 0.3 * I2R(w) / I2R(h)" in fo.get("wc3uv_RightEdge", "") and "BlzGetLocalClientWidth()" in fo.get("wc3uv_RightEdge", ""), "RightEdge = 0.4 + 0.3 * clientW / clientH")
mk = fo.get("wc3uv_MkToggle", "")
check("BlzCreateFrame(\"WC3MM_ActionButton\", par, 0, 0)" in mk and "set par = wc3cg_pinLbF" in mk, "Kho button + tooltip parented to wide Leaderboard root when available")
check("call wc3uv_PlaceToggle()" in fo.get("wc3uv_BuildUI", ""), "BuildUI places Kho button")
tk = fo.get("wc3uv_Tick", "")
check("BlzGetLocalClientWidth() != wc3uv_cliW" in tk and "call wc3uv_PlaceToggle()" in tk and "BlzFrameSetVisible(wc3cg_pinLbF, true)" in tk, "Tick: re-place on resize + keep wide root visible")
pp = fo.get("wc3cg_PinPlace", "")
check("BlzFrameSetPoint(wc3cg_pinPanel, FRAMEPOINT_TOPLEFT, g, FRAMEPOINT_TOPLEFT, x, y - 0.6)" in pp, "PinPlace: relative to GAME_UI TOPLEFT (no 0..0.8 clamp)")
check("BlzFrameSetAbsPoint(wc3cg_pinPanel" not in out, "pinned HUD no longer positioned with BlzFrameSetAbsPoint")
check("call wc3cg_PinPlace(x, y)" in fo.get("wc3cg_PinMoveTo", ""), "PinMoveTo uses PinPlace")
pv = fo.get("wc3cg_PinView", "")
check("if wc3cg_pinWide or 0.4 - half > 0.0 then" in pv and "set wc3cg_pinXL = 0.4 - half + 0.002" in pv and "set wc3cg_pinXR = 0.4 + half - 0.002" in pv,
      "PinView drag bounds = real window edges when wide root exists")

if os.path.isdir(PKG): shutil.rmtree(PKG)
zv.extractall(PKG)
open(PKG + "/Scripts/blizzard.j", "wb").write(out.encode("utf-8"))
print("pjass blizzard.j:", pj(PKG + "/Scripts/blizzard.j"))
print("pjass MocKiem sample .pld:", pj(PKG + "/mau_ghep_do/wc3mm_craft.pld"))

# 2) DLL moi
dll = PKG + "/wc3_inv18/wc3_inv18.dll"
old_dll = zv.read("wc3_inv18/wc3_inv18.dll")
open(os.path.join(WORK, "v85.dll"), "wb").write(old_dll)
cc = ["i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-shared", "-static-libgcc", "-o", dll, DLLSRC, "-lversion", "-s"]
p = subprocess.run(cc, capture_output=True, text=True)
check(p.returncode == 0 and not (p.stdout + p.stderr).strip(), "gcc wc3_inv18.dll (same flags as v8.5) rc=%d, warnings: %s" % (p.returncode, (p.stdout + p.stderr).strip() or "none"))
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
i_new, e_new = pe_info(dll); i_old, e_old = pe_info(os.path.join(WORK, "v85.dll"))
add_imp = {k: sorted(i_new[k] - i_old.get(k, set())) for k in i_new if i_new[k] - i_old.get(k, set())}
check(set(i_new) == set(i_old) and not add_imp and e_new == e_old, "DLL imports/exports same as v8.5: added %s" % add_imp)
csrc = open(DLLSRC, encoding="utf-8").read()
check("s >= 7790 && s <= 7793" in csrc and "static u32 rcard_poll(void)" in csrc and "if (mode == BR_RCARD) return rcard_poll();" in csrc, "DLL source: 7793 command-card right-click bridge")
rc = re.search(r"static u32 rcard_poll\(void\) \{.*?\n\}", csrc, re.S).group(0)
check(not any(x in rc for x in ("rd(", "WriteProcessMemory", "VirtualProtect", "fopen", "g_prev_rbtn", "g_prev_lbtn", "SetWindowLong", "CallWindowProc")),
      "rcard_poll: read-only (GetAsyncKeyState/cursor), no WndProc change, does not touch 7771 edges")
check(sha(dll) != hashlib.sha256(old_dll).hexdigest(), "dll rebuilt (sha256 %s, %d B)" % (sha(dll), os.path.getsize(dll)))
# geometry self-check against the user's 1920x1080 screenshot measurements
def slot_at(px, py, W=1920, H=1080):
    ux = 0.4 + ((px - W * 0.5) / H) * 0.6; uy = 0.6 * (1.0 - py / H)
    X0, X1, YB, YT = 0.6169, 0.7875, 0.0067, 0.1333
    if ux < X0 or ux > X1 or uy < YB or uy > YT: return -1
    col = min(3, max(0, int((ux - X0) / ((X1 - X0) / 4.0)))); row = min(2, max(0, int((YT - uy) / ((YT - YB) / 3.0))))
    return row * 4 + col
cols = [(1350, 1422), (1429, 1500), (1507, 1578), (1585, 1657)]
rows = [(840, 908), (919, 990), (997, 1068)]
good = True
for r_, (ya, yb) in enumerate(rows):
    for c_, (xa, xb) in enumerate(cols):
        good = good and slot_at((xa + xb) / 2, (ya + yb) / 2) == r_ * 4 + c_
good = good and slot_at(1300, 870) == -1 and slot_at(1700, 870) == -1 and slot_at(1380, 800) == -1 and slot_at(1380, 1075) == -1
check(good, "command-card hit test: 12 button centres -> slots 0..11, outside -> none (1920x1080)")

bat = open(PKG + "/install_inv18.bat", "rb").read().decode("ascii")
bat = rep(bat, "echo   CAI DAT WC3 INV14 v8.9 - Kho phu + Balo F6 + Ghep Do F8 + Ghim + Kho Unit 90 o + Auto-Cast moi skill (1.31.1 x86)",
          "echo   CAI DAT WC3 INV14 v8.10 - Kho phu + Balo F6 + Ghep Do F8 + Ghim + Kho Unit 90 o + Auto-Cast moi skill (1.31.1 x86)")
open(PKG + "/install_inv18.bat", "wb").write(bat.encode("ascii"))
un = open(PKG + "/uninstall_inv18.bat", "rb").read().decode("ascii")
un = rep(un, "echo   GO CAI DAT WC3 INV14 v8.9 - Kho phu + Balo F6 + Ghep Do F8 + Ghim + Kho Unit 90 o + Auto-Cast moi skill",
         "echo   GO CAI DAT WC3 INV14 v8.10 - Kho phu + Balo F6 + Ghep Do F8 + Ghim + Kho Unit 90 o + Auto-Cast moi skill")
open(PKG + "/uninstall_inv18.bat", "wb").write(un.encode("ascii"))
hd = zv.read("HUONG_DAN_CAI_DAT.txt").decode("utf-8")
assert hd.startswith("THAY ĐỔI Ở BẢN v8.9")
head = open(os.path.join(HERE, "HUONG_DAN_v810_head.txt"), encoding="utf-8").read().rstrip("\n") + "\n\n"
open(PKG + "/HUONG_DAN_CAI_DAT.txt", "wb").write((head + hd).encode("utf-8"))

same = 0
for nm in zv.namelist():
    if nm.startswith(("UI/", "mau_ghep_do/")) or nm == "wc3_inv18/wc3_inv18_attach.exe":
        if zv.read(nm) == open(PKG + "/" + nm, "rb").read(): same += 1
        else: print("DIFF", nm); ok = False
check(same == sum(1 for n in zv.namelist() if n.startswith(("UI/", "mau_ghep_do/")) or n == "wc3_inv18/wc3_inv18_attach.exe"), "UI/* + mau_ghep_do/* + attach exe identical to v8.9 (%d files)" % same)
if not ok:
    sys.exit("BUILD FAILED")
if os.path.exists(ZIP): os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for info in zv.infolist():
        zf.write(os.path.join(PKG, info.filename), info.filename)
zt = zipfile.ZipFile(ZIP)
print("testzip:", zt.testzip(), "| entries:", len(zt.infolist()), "| same names as v8.9:", zt.namelist() == zv.namelist())
check(zt.testzip() is None and zt.namelist() == zv.namelist(), "zip entries identical list to v8.9, CRC ok")
check(zt.read("Scripts/blizzard.j").decode("utf-8") == out, "zip blizzard.j == built text")
check(hashlib.sha256(zt.read("wc3_inv18/wc3_inv18.dll")).hexdigest() == sha(dll), "zip dll == rebuilt dll")
check(sha(V89Z) == v89_sha_before, "v8.9 zip unchanged")
p = subprocess.run(["unzip", "-t", ZIP], capture_output=True, text=True)
print("unzip -t:", p.stdout.strip().splitlines()[-1])
check(p.returncode == 0 and "No errors detected" in p.stdout, "unzip -t clean")
print("zip", ZIP, os.path.getsize(ZIP), "sha256", sha(ZIP))
print("dll", os.path.getsize(dll), "sha256", sha(dll))
if not ok:
    sys.exit("BUILD FAILED")
print("ALL OK")
