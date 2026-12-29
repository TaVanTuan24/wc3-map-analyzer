#!/usr/bin/env python3
# Build WC3_Inv18_x86_v8.20.zip: sua crash Custom Game cua v8.19 (log nguoi dung dung o 'waiting for match' khi DLL nam
#   trong game o menu). DLL chi duoc nap khi JASS ghi marker CustomMapData\\wc3inv18_match.pld (~2 s sau khi tran bat dau),
#   tu go khi het tran. Launcher: thu muc lam viec x86\\, log wc3_inv18\\wc3_inv18_attach.log. Nen = goi v8.19.
import hashlib, os, re, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))          # repo checks/
V7 = "/workspace/wc3_inv_dll/v7"
MM = "/workspace/wc3_tool_mod_menu"
sys.path.insert(0, MM + "/modmenu_custom_ui"); sys.path.insert(0, MM)
import build_package as b
BASE = "/home/box/agent-data/agents/1b4cf042-fd7d-421b-84f0-167b08d7be94/attachments/9512ecf944ada327f14c2e0cfbe55b6b98760122d1eaaf87dd132142d29606b3.j"
V813Z = os.path.join(V7, "WC3_Inv18_x86_v8.16.zip")   # nen ghep JASS giong build_v817
V817Z = os.path.join(V7, "WC3_Inv18_x86_v8.19.zip")   # goi nen de dong goi = v8.19
PKG = os.path.join(V7, "pkg_v820")
WORK = os.path.join(V7, "work820b")
LIVEBJ = os.path.join(V7, "work820", "blizzard_v820.j")   # blizzard.j da chay live test v8.20
ZIP = os.path.join(V7, "WC3_Inv18_x86_v8.20.zip")
JD = MM + "/modmenu_custom_ui/jass/"
DLLSRC = MM + "/wc3_inv_dll/src/wc3_inv18_standalone.c"
INI = MM + "/wc3_inv_dll/wc3_hotkeys.ini"
BAT = MM + "/wc3_inv_dll/install_inv18.bat"
V813_COMMIT = "dcc04fa"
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
def run(args): return subprocess.run([sys.executable] + args, capture_output=True, text=True)
def gsrc(commit, f):
    return subprocess.run(["git", "-C", MM, "show", "%s:modmenu_custom_ui/jass/%s.j" % (commit, f)], capture_output=True, text=True, encoding="utf-8").stdout

os.makedirs(WORK, exist_ok=True)
v814_sha_before = sha(V813Z)
zv = zipfile.ZipFile(V817Z)   # goi nen de dong goi = v8.19
basebj = zipfile.ZipFile(V813Z).read("Scripts/blizzard.j").decode("utf-8")   # nen ghep = v8.16

print("== offsets")
p = run([os.path.join(HERE, "verify_offsets_v819.py")]); print(p.stdout.rstrip())
check(p.returncode == 0 and "verify_offsets_v819: PASS" in p.stdout and "[FAIL]" not in p.stdout and p.stdout.count("CGameUI decode:") == 2, "verify_offsets_v819.py PASS (every AOBDEF matches exactly once + CGameUI decode on 12164 / 12173)")

print("== layout + tests")
lay = V7 if os.path.exists(os.path.join(V7, "check_layout_v80.py")) else HERE
p = run([os.path.join(lay, "check_layout_v80.py"), JD + "wc3bp_backpack_ui.j"]); print(p.stdout.strip()[-200:])
check(p.returncode == 0, "Balo window layout: 0 overlaps")
p = run([os.path.join(HERE, "check_layout_v87.py"), JD + "wc3cg_craft_ui.j", JD + "wc3cg_globals.j"]); print(p.stdout.strip()[-200:])
check(p.returncode == 0, "F8 + pinned HUD layout (v8.7): 0 overlaps")
p = run([os.path.join(HERE, "check_layout_f7_v813.py"), JD + "wc3mm_custom_ui.j"]); print(p.stdout.strip()[-900:])
check(p.returncode == 0, "F7 Tien ich layout (panel 0.50 x 0.52, acts 664..671 + 631 once each, status y -0.482): 0 overlaps, inside panel")
p = subprocess.run([sys.executable, "-m", "pytest", "-q", MM + "/tests/test_craft_pld.py"], capture_output=True, text=True, cwd=MM)
print("test_craft_pld.py:", (p.stdout.strip().splitlines() or ["?"])[-1])
check(p.returncode == 0, "tests/test_craft_pld.py 100% pass")

print("== assemble blizzard.j")
out = basebj
ALL = ["wc3ac_autocast", "wc3ac_globals", "wc3bp_backpack_ui", "wc3bp_globals", "wc3cg_craft_ui", "wc3cg_globals",
       "wc3mm_custom_ui", "wc3mm_globals", "wc3qol_globals", "wc3qol_qol", "wc3uv_globals", "wc3uv_unit_vault"]
changed_mods = []
for f in ALL:
    old = gsrc(V813_COMMIT, f).strip("\n")
    new = open(JD + f + ".j", encoding="utf-8").read().strip("\n")
    if new == old:
        continue
    changed_mods.append(f)
    if out.count(old) != 1:
        ol, nl = old.split("\n"), new.split("\n"); k = 0
        while k < min(len(ol), len(nl)) - 1 and ol[-1 - k] == nl[-1 - k]: k += 1
        old, new = "\n".join(ol[:len(ol) - k]), "\n".join(nl[:len(nl) - k])
        print("  (module %s: unchanged tail of %d lines kept as built)" % (f, k))
    check(old and out.count(old) == 1, "v8.13 module %s found exactly once in v8.13 blizzard.j" % f)
    out = out.replace(old, new, 1)
print("  changed modules:", changed_mods)
check(changed_mods == ["wc3bp_backpack_ui", "wc3cg_craft_ui", "wc3mm_custom_ui", "wc3mm_globals", "wc3qol_qol", "wc3uv_unit_vault"], "v8.20: JASS modules changed vs v8.16 (dcc04fa) = v8.17 set + wc3qol_qol (match marker): %s" % changed_mods)

fo = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(out)}
f13 = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(basebj)}
added = sorted(set(fo) - set(f13)); removed = sorted(set(f13) - set(fo))
changed = sorted(k for k in f13 if k in fo and f13[k] != fo[k])
print("blizzard.j lines v8.13=%d v8.14=%d | funcs v8.13=%d v8.14=%d" % (len(basebj.splitlines()), len(out.splitlines()), len(f13), len(fo)))
print("  added (%d): %s" % (len(added), ", ".join(added)))
print("  changed (%d): %s" % (len(changed), ", ".join(changed)))
check(added == ["wc3mm_IsModalOpen", "wc3mm_SyncModalHud", "wc3mm_SyncModalHudFor", "wc3mm_SyncModalHudReq", "wc3qol_MatchMarker", "wc3uv_SyncModalHud"], "v8.17 + v8.20: added wc3mm_IsModalOpen + SyncModalHud(For/Req) + wc3uv_SyncModalHud + wc3qol_MatchMarker (got %s)" % added)
check(not removed, "no function removed")
EXP_CH = {"wc3mm_Open", "wc3mm_Close", "wc3mm_InvRender", "wc3mm_InvAct", "wc3mm_InvOnClick", "wc3mm_InvOnHover",
          "wc3cg_Open", "wc3cg_Close", "wc3bp_Open", "wc3bp_ApplyBtnLocal", "wc3bp_OnHover", "wc3uv_Open", "wc3uv_ApplyBtnLocal", "wc3uv_OnHover", "wc3qol_Init"}
check(set(changed) == EXP_CH, "v8.17 + v8.20 (wc3qol_Init): exactly the expected JASS functions changed vs v8.16 (got %s)" % changed)
fb = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(b._read(BASE))}
HOOKED = {"InitBlizzard", "udh_OnUnitDeath"} | {f for f, _ in b.BOOT_HOOKS}
check(all(k in fo for k in fb), "no original function deleted")
check(all(fo[k] == v for k, v in fb.items() if k not in HOOKED and not k.startswith(b.OURS)), "original function bodies byte-identical")
check(all(fo[k] == f13[k] for k in f13 if k.startswith(("udh_", "KEOQUAI_", "wc3ac_", "wc3qol_")) and k != "wc3qol_Init"), "udh_* / KEOQUAI_* / wc3ac_* / wc3qol_* (except wc3qol_Init) identical to v8.16")
_qi, _qi16 = fo["wc3qol_Init"], f13["wc3qol_Init"]
_mline = "    call TimerStart(CreateTimer(), 2.00, false, function wc3qol_MatchMarker)\n"
check(_qi.replace(_mline, "") == _qi16 and _qi.count(_mline) == 1, "wc3qol_Init = v8.16 + exactly one line: TimerStart 2.00 s one-shot -> wc3qol_MatchMarker")
_mk = fo["wc3qol_MatchMarker"]
check("call PreloadGenClear()" in _mk and "call PreloadGenStart()" in _mk and 'call PreloadGenEnd("wc3inv18_match.pld")' in _mk and "DestroyTimer(GetExpiredTimer())" in _mk and "GetLocalPlayer" not in _mk,
      "wc3qol_MatchMarker writes CustomMapData\\wc3inv18_match.pld (local file only, no net-sync state)")
v819bj = zipfile.ZipFile(V817Z).read("Scripts/blizzard.j").decode("utf-8")
check(out != v819bj and len(out.splitlines()) - len(v819bj.splitlines()) == 11, "v8.20: blizzard.j = v8.19 + 11 lines (wc3qol_MatchMarker + timer line)")
check(os.path.exists(LIVEBJ) and open(LIVEBJ, encoding="utf-8").read() == out, "v8.20: built blizzard.j byte-identical to the blizzard.j used in the live Wine test (work820/blizzard_v820.j)")
check(out.count("udh_InitTrig_HotkeyV()") == 0 and "function udh_InitTrig_HotkeyV takes" in out, "udh_InitTrig_HotkeyV still uncalled (V key off)")
nsl = len(re.findall(r"^\s*call\s+BlzFrameSetLevel", out, re.M))
check(nsl == 0, "call BlzFrameSetLevel occurrences: %d" % nsl)
check("OSKEY_F6" not in out, "no OSKEY_F6")

print("== v8.14 JASS")
check("integer wc3qol_nativeMask = 0" in out, "wc3qol_nativeMask stored (default 0)")
ini_ = fo["wc3qol_Init"]
check("TimerStart(CreateTimer(), 0.03, true, function wc3qol_NativeTick)" in ini_, "Init starts local 0.03s native timer")
nt = fo["wc3qol_NativeTick"]
check("wc3qol_DllCall(78040)" in nt and "not wc3qol_natCleared" in nt and nt.index("78040") < nt.index("wc3qol_DllCall(7801)"), "first tick with DLL: 78040 clears stale state, then 7801")
check("if not wc3qol_dll then" in nt and "r >= 1000 and r <= 1007" in nt and "local integer m = 0" in nt and "set m = r - 1000" in nt and "set wc3qol_nativeMask = m" in nt,
      "7801 guarded by wc3qol_dll; mask = r - 1000 only if 1000..1007, else 0")
ds = fo["wc3qol_DllSendState"]
check("wc3qol_DllCall(78020 + wc3qol_Bit(not wc3mm_hpNumOff[lp]))" in ds and "wc3qol_DllCall(78030 + wc3qol_Bit(not wc3mm_cdNumOff[lp]))" in ds,
      "DllSendState sends 78020+hpOn and 78030+cdOn")
ur = fo["wc3qol_UtilReq"]
check("wc3qol_DllCall(78030 + wc3qol_Bit(not wc3mm_cdNumOff[pid]))" in ur and "wc3qol_DllCall(78020 + wc3qol_Bit(not wc3mm_hpNumOff[pid]))" in ur,
      "F7 667 / 668 send native toggles immediately")
cd = fo["wc3qol_CdDraw"]
check("if wc3qol_natCdOn then" in cd and "ModuloInteger(wc3qol_nativeMask / 2, 2) == 1" in fo["wc3qol_NativeApply"] and cd.index("wc3qol_natCdOn") < cd.index("BlzGetUnitAbilityCooldownRemaining"),
      "CdDraw: native cooldown (bit1) active -> hide 12 JASS labels and skip drawing")
hp = fo["wc3qol_HpPick"]; dr = fo["wc3qol_HpDraw"]
check("if wc3qol_natHpOn then" in hp and "if wc3qol_natHpOn then" in dr and "ModuloInteger(wc3qol_nativeMask, 2) == 1" in fo["wc3qol_NativeApply"],
      "HpPick / HpDraw: native HP (bit0) active -> hide JASS TextTags and skip")
check('set wc3qol_TagS[i] = wc3qol_Fmt(hp)' in dr and '"/" + wc3qol_Fmt(mx)' not in out and "wc3qol_Fmt(mx)" not in out, "JASS fallback HP shows CURRENT HP only (no /max)")
rr = fo["wc3mm_UtilRender"]
check("wc3mm_nativeMask" in rr and "|nNative: " in rr and "Chờ DLL" in rr and '"Máu"' in rr and '"CD"' in rr and '"Click"' in rr and "wc3mm_hkCount" in rr,
      "F7 status label: INI key count + Native: Mau/CD/Click (or Cho DLL)")
check(not re.search(r"\bwc3qol_\w+", re.sub(r'"[^"\n]*"', '""', "\n".join(l.split("//")[0] for l in fo["wc3mm_UtilRender"].splitlines()))), "wc3mm_UtilRender does not reference wc3qol_ directly (uses wc3mm_nativeMask)")

print("== v8.17 F7/F8 modal HUD guard")
def body(name):
    return "\n".join(l.split("//")[0] for l in fo[name].splitlines())
sy = body("wc3mm_SyncModalHudFor")
check("return wc3mm_open[pid] or wc3mm_cgOpen[pid]" in body("wc3mm_IsModalOpen"), "wc3mm_IsModalOpen = wc3mm_open or wc3mm_cgOpen")
check("set modal = wc3mm_IsModalOpen(pid)" in sy, "SyncModalHud: modal = F7 open or F8 open")
check("call BlzFrameSetVisible(wc3mm_invPanel, show)" in sy and "call BlzFrameSetVisible(wc3mm_invTip, false)" in sy and "set wc3mm_invShown = show" in sy,
      "SyncModalHud: hides/restores 8-slot extended bar + its tooltip, keeps wc3mm_invShown consistent")
check("call BlzFrameSetVisible(wc3bp_toggle, (not wc3mm_bpBtnOff[pid]) and (not modal))" in sy,
      "SyncModalHud: Balo mini-button follows its F7 flag, hidden while modal")
check("set wc3mm_bpOpen[pid] = false" in sy and "BlzFrameSetVisible(wc3bp_panel, false)" in sy,
      "SyncModalHud: closes open Balo 90-slot panel while modal")
uvh = body("wc3uv_SyncModalHud")
check("if wc3mm_uvReady then" in sy and 'call ExecuteFunc("wc3uv_SyncModalHud")' in sy and "set wc3mm_modalPid = pid" in sy,
      "SyncModalHud: Kho Unit delegated to wc3uv_SyncModalHud via ExecuteFunc only when wc3uv_Init ran")
check("call wc3uv_Close(pid)" in uvh and "if modal and wc3uv_open[pid] then" in uvh,
      "wc3uv_SyncModalHud: closes open Kho Unit 90-slot panel while modal")
check("call wc3uv_ApplyBtnLocal()" in uvh and "if lp == pid and wc3uv_toggle != null then" in uvh,
      "wc3uv_SyncModalHud: Kho Unit mini-button follows F7 flag via ApplyBtnLocal, hidden while modal (local player)")
check("GetLocalPlayer() != Player(pid)" in sy, "SyncModalHud: frame changes only for the local player")
for f in ("wc3mm_Open", "wc3mm_Close"):
    check("call wc3mm_SyncModalHudReq(pid)" in body(f), "%s calls wc3mm_SyncModalHudReq (ExecuteFunc bridge)" % f)
check("call ExecuteFunc(\"wc3mm_SyncModalHud\")" in body("wc3mm_SyncModalHudReq") and "call wc3mm_SyncModalHudFor(pid)" in body("wc3mm_SyncModalHud"), "SyncModalHudReq -> ExecuteFunc wc3mm_SyncModalHud -> SyncModalHudFor")
for f in ("wc3cg_Open", "wc3cg_Close"):
    check("call wc3mm_SyncModalHudFor(pid)" in body(f), "%s calls wc3mm_SyncModalHudFor" % f)
check("call wc3mm_SyncModalHudReq(pid)" in body("wc3bp_Open") and "call wc3mm_SyncModalHudFor(pid)" in body("wc3uv_Open"),
      "wc3bp_Open (ExecuteFunc, sync defined later) / wc3uv_Open (which close F7/F8) restore the HUD")
check(out.index("function wc3mm_IsModalOpen takes") < out.index("function wc3mm_Open takes"), "IsModalOpen defined before wc3mm_Open")
check(out.index("function wc3bp_Init takes") < out.index("function wc3mm_SyncModalHudFor takes") < out.index("function wc3cg_craft") if "function wc3cg_craft" in out else out.index("function wc3bp_Init takes") < out.index("function wc3mm_SyncModalHudFor takes") < out.index("function wc3cg_Open takes"), "SyncModalHudFor defined at end of wc3bp (after wc3mm, before wc3cg / wc3uv callers)")
check("integer wc3mm_modalPid = -1" in out, "wc3mm_modalPid global declared")
_mm = out[out.index("function wc3mm_B36Byte takes"):out.index("function wc3mm_BootArm takes")]
check(not re.search(r"\bwc3bp_\w+", re.sub(r'"[^"\n]*"', '""', "\n".join(l.split("//")[0] for l in _mm.splitlines()))), "wc3mm module still has no direct wc3bp_ reference (bridge via ExecuteFunc)")
ir = body("wc3mm_InvRender")
check("if show and wc3mm_IsModalOpen(pid) then" in ir and ir.index("wc3mm_IsModalOpen(pid)") < ir.index("if show != wc3mm_invShown then"),
      "InvRender (0.20s tick): extended bar stays hidden while F7 / F8 open")
check("BlzFrameSetVisible(wc3bp_toggle, (not wc3mm_bpBtnOff[lp]) and (not wc3mm_IsModalOpen(lp)))" in body("wc3bp_ApplyBtnLocal"),
      "wc3bp_ApplyBtnLocal: toggling Nut Balo inside F7 does not show the button over F7")
check("BlzFrameSetVisible(wc3uv_toggle, (not wc3mm_uvBtnOff[lp]) and (not wc3mm_IsModalOpen(lp)))" in body("wc3uv_ApplyBtnLocal"),
      "wc3uv_ApplyBtnLocal: toggling Nut Kho Unit inside F7 does not show the button over F7")
check("not wc3mm_bpBtnOff[pid] and not wc3mm_IsModalOpen(pid)" in body("wc3bp_OnHover") and "not wc3mm_uvBtnOff[pid] and not wc3mm_IsModalOpen(pid)" in body("wc3uv_OnHover"),
      "Balo / Kho Unit button tooltips not shown while F7 / F8 open")
ia = body("wc3mm_InvAct")
check("if ev != 900 and wc3mm_IsModalOpen(pid) then" in ia, "InvAct: DLL coordinate clicks on hidden extended bar ignored while F7 / F8 open (pending use 900 kept)")
check("if wc3mm_IsModalOpen(pid) then" in body("wc3mm_InvOnClick") and "if enter and wc3mm_IsModalOpen(pid) then" in body("wc3mm_InvOnHover"),
      "InvOnClick / InvOnHover: extended-slot clicks / tooltip ignored while F7 / F8 open")
check("set wc3mm_bpBtnOff[i] = true" in out or "wc3mm_bpBtnOff" in out, "Balo / Kho Unit button flags still present")

print("== DLL")
csrc = open(DLLSRC, encoding="utf-8").read()
for c in ("7801", "78020", "78021", "78030", "78031", "78040"):
    check(("case %s:" % c) in csrc, "DLL handles JASS code %s" % c)
check("[native] resolve done" in csrc and "ClickMode" in csrc and 'else if (!_strnicmp(line, "[Native]", 8)) sec = 5;' in csrc, "DLL: resolve log, ClickMode, [Native] section")
# safe_write_u32 (WriteProcessMemory) da co tu v8.13 (0eac9b7): chi ghi vao ban ghi native JASS (du lieu), khong phai .text.
# Chi kiem tra phan native moi cua v8.14 (giua moc "v8.14: NATIVE engine features" va moc "v8.13: wc3_hotkeys.ini").
_ns = csrc.find("v8.14: NATIVE engine features")
_ne = csrc.find("v8.13: wc3_hotkeys.ini", _ns + 1) if _ns >= 0 else -1
nat_sec = csrc[_ns:_ne] if _ns >= 0 and _ne > _ns else ""
nat_code = re.sub(r"/\*.*?\*/", "", nat_sec, flags=re.S)
nat_code = "\n".join(l.split("//")[0] for l in nat_code.splitlines())
check(len(nat_sec) > 10000 and "nat_tick_entry" in nat_code and "nat_resolve" in nat_code, "DLL: v8.14 native section located (%d chars)" % len(nat_sec))
check(not any(k in nat_code for k in ("WriteProcessMemory", "VirtualProtect", "safe_write_u32", "FlushInstructionCache")),
      "DLL: v8.14 native section has no WriteProcessMemory / VirtualProtect / safe_write_u32 (zero .text writes, zero inline JMP hooks)")
_v813c = subprocess.run(["git", "-C", MM, "show", V813_COMMIT + ":wc3_inv_dll/src/wc3_inv18_standalone.c"], capture_output=True, text=True, encoding="utf-8").stdout
check(csrc.count("WriteProcessMemory") == _v813c.count("WriteProcessMemory") and "safe_write_u32" in _v813c,
      "DLL: WriteProcessMemory occurrences unchanged vs v8.13 (pre-existing safe_write_u32 only: %d)" % csrc.count("WriteProcessMemory"))

print("== v8.20 DLL source (v8.17 native code + match-scoped life cycle)")
check("n_fsctor(mem, (void *)parent, layer, 1)" in csrc, "v8.15: CSimpleFontString ctor called with show=1")
check("wc3_inv18 v8.20" in csrc and 'L("wc3_inv18 v8.20 ' in csrc and 'L("wc3_inv18 v8.19' not in csrc, "v8.20: version strings say v8.20")
check("static float g_ni_hp_h = 0.0095f" in csrc and "ihh = 0.0095f" in csrc and "g_ni_cd_h = 0.0155f" in csrc, "v8.15: default HpFontSize 0.0095, CdFontSize 0.0155")
check(".?AVCSimpleGlueFrame@@" in csrc and ".?AVCSpriteFrame@@" in csrc, "v8.15: RTTI names CSimpleGlueFrame + CSpriteFrame present")
check(".?AVCSimpleFrame@@" in csrc and 'AOBDEF("FrameCtor"' in csrc, "v8.16: RTTI CSimpleFrame + AOB FrameCtor present")
check("g_ni_cd_col = 0xFFFFFF66u" in csrc and "icc = 0xFFFFFF66u" in csrc and "0xFFFFE040" not in csrc, "v8.16: default CdColor 0xFFFFFF66 (DLL)")
check("g_cd_overlay_ok = 0;" in csrc and "OFF (text stays on the button)" in csrc, "v8.16: CSimpleFrame cooldown overlay disabled after live test (text stays on CCommandButton)")

print("== v8.20 match-scoped DLL (injected after the JASS match marker, unloads at match end)")
check("static void gameui_locate(void)" in csrc and "static uintptr_t gameui_read(void)" in csrc, "DLL: gameui_locate + gameui_read present (CGameUI = (encoded + add) ^ key, ASLR-safe)")
gl = csrc[csrc.find("static void gameui_locate(void)"):csrc.find("static uintptr_t gameui_read(void)")]
check("AOK(A_GAMEUI)" in gl and "in_data_img(enc)" in gl and "in_data_img(key)" in gl, "DLL: GetGameUI globals decoded from code bytes, must lie inside the exe image")
_it = csrc[csrc.find("static DWORD WINAPI init_thread"):]
check(_it.index("nat_resolve();") < _it.index("gameui_locate();") < _it.index("wait_stable_ui(1000, 8000)") < _it.index("activate_with_retries("),
      "DLL: resolve (read-only, exe image) -> locate CGameUI -> require CGameUI stable 1 s -> activate")
check('unload_self("not in a match")' in _it, "DLL: loaded outside a match -> unloads at once, nothing armed")
check('unload_self("match ended")' in _it and "deactivate(" in _it, "DLL: match end -> deactivate + unload")
check("scan_natives" not in _it and "VirtualQuery" not in _it, "DLL: init/monitor loop never scans the heap itself")
_ar = csrc[csrc.find("static int activate_with_retries("):csrc.find("static uintptr_t wait_stable_ui(")]
check("t <= 3" in _ar and "Sleep(1500);" in _ar and "giving up for this match" in _ar, "DLL: one activation per match, max 3 attempts 1.5 s apart, then give up (F9 manual)")
check("VK_F9" in _it and "F9 -> manual activation" in _it, "DLL: F9 manual retry inside a match")
_de = csrc[csrc.find("static int deactivate("):csrc.find("typedef HRESULT (WINAPI *sgkfp_t)")]
check("restore_hooks();" in _de and "unsubclass()" in _de and "veh_disarm();" in _de and "g_quit = 1;" in _de and "WaitForSingleObject(g_hk_th, 3000)" in _de,
      "DLL: deactivate restores native records, window procedure, removes VEH, stops hotkey thread")
_rh = csrc[csrc.find("static void restore_hooks(void)"):csrc.find("/* ------------------------------------------------------------------ v8.20: match-scoped")]
check("cur == (u32)(uintptr_t)HOOKS[k]" in _rh and "verify_record(k, rec, 1)" in _rh and "safe_write_u32(rec + 4, g_orig[k])" in _rh, "DLL: restore only records still holding our hook with same name/signature")
check(csrc.count("AddVectoredExceptionHandler(") == 1 and "AddVectoredExceptionHandler(1, nat_veh)" in csrc[csrc.find("static int veh_arm("):csrc.find("static void veh_disarm(")],
      "DLL: vectored handler armed only by veh_arm() at activation (not at resolve / load)")
check("if (!g_match_active) return CallWindowProcW(g_hk_oldproc, h, msg, wp, lp);" in csrc, "DLL: window subclass pure pass-through outside an active match")
_dm = csrc[csrc.find("BOOL WINAPI DllMain("):]
check("CreateThread(NULL, 0, hk_thread" not in _dm and "CreateThread(NULL, 0, hk_thread" in csrc[csrc.find("static int activate_match("):csrc.find("static int activate_with_retries(")],
      "DLL: hotkey thread started only on activation (not in DllMain)")
check("FreeLibraryAndExitThread(g_self, 0);" in csrc, "DLL: self-unload via FreeLibraryAndExitThread")
_sc = csrc[csrc.find("static int scan_natives(void)"):csrc.find("static int g_rebuilds;")]
check("strs[" not in _sc and "ns[k] < 8" not in _sc, "scan: no 8-copies string cap (records matched by name pointer -> name)")
check("0x10000 + 12" in _sc and "size_t lim = n < 0x10000 ? n : 0x10000;" in _sc, "scan: 64 KB chunks overlap by 12 bytes (records straddling a chunk boundary kept)")
check("(mbi.Protect & 0xFF) == PAGE_READWRITE" in _sc and "PAGE_GUARD" in _sc and "15000" in _sc and "TIME LIMIT" in _sc, "scan: only plain PAGE_READWRITE private pages, 15 s time limit")
check("while (a < g_addr_hi" in _sc and "lpMaximumApplicationAddress" in csrc and "0x7FFE0000" not in csrc, "scan: whole user address range (LARGE_ADDRESS_AWARE exe: up to lpMaximumApplicationAddress)")
check("static int pok(uintptr_t p) { return p >= 0x10000 && p < g_addr_hi && !(p & 3); }" in csrc, "pok(): upper limit = lpMaximumApplicationAddress (not 0x7FFF0000)")
check("NOT found" in _sc, "scan: logs every missing required native by name")
check(not re.search(r"0x0?0400000", csrc), "DLL: no hardcoded 0x400000 image base")
check("lt.wHour, lt.wMinute, lt.wSecond, lt.wMilliseconds" in csrc, "DLL: every log line timestamped")
check('_wfopen(logp, sz > (1u << 20) ? L"w" : L"a")' in csrc, "DLL: x86\\wc3_inv18.log appended per match (fresh file past 1 MB)")
ASRC = MM + "/wc3_inv_dll/src/wc3_inv18_attach.c"
asrc = open(ASRC, encoding="utf-8").read()
check("manual_attach(dll_path)" in asrc and "launch_mode(dll_path)" in asrc and "watch_mode(dll_path)" in asrc, "attach: manual (no args) / --launch / --watch")
_lm = asrc[asrc.find("static int launch_mode("):asrc.find("static int watch_mode(")]
check("CreateProcessW(NULL, cmd, NULL, NULL, FALSE, 0, NULL, x86dir, &si, &pi)" in _lm, "attach --launch: Warcraft III.exe started with working directory x86\\")
check("inject_dll(" not in _lm and "poll_game(&g, marker_mtime(), dll_path)" in _lm and "g.handled = marker_mtime();" in _lm, "attach --launch: no injection at start; injects only on a NEW marker (older markers ignored)")
check("FreeConsole();" in _lm and "WaitForSingleObject(pi.hProcess, 1000)" in _lm, "attach --launch: runs in the background (no console) until the game exits")
_pg = asrc[asrc.find("static void poll_game("):asrc.find("static int launch_mode(")]
check("m <= g->ctime || m <= g->handled" in _pg and 'module_loaded(g->pid, L"wc3_inv18.dll", &found)' in _pg, "attach: marker must be newer than the process + last handled marker; skip if DLL still loaded")
check("SHGetKnownFolderPath(&FID_Docs" in asrc and "CoTaskMemFree" in asrc and "\\\\Warcraft III\\\\CustomMapData\\\\" in asrc, "attach: marker in <Documents>\\Warcraft III\\CustomMapData (SHGetKnownFolderPath, OneDrive-aware) + game dirs")
check("wc3_inv18_attach.log" in asrc and "t.wHour, t.wMinute, t.wSecond, t.wMilliseconds" in asrc, "attach: timestamped log wc3_inv18\\wc3_inv18_attach.log")
check("poll_game(&w[idx], m, dll_path)" in asrc[asrc.find("static int watch_mode("):], "attach --watch: same marker rule per PID")
check("wait_initialized" not in asrc and "has_main_window" not in asrc, "attach: v8.19 start-up injection helpers removed")
PLAY = MM + "/wc3_inv_dll/Play_WC3_Inv18.bat"; AUTO = MM + "/wc3_inv_dll/AutoAttach_WC3_Inv18.bat"
play = open(PLAY, "rb").read(); auto = open(AUTO, "rb").read()
check(b"--launch" in play and b"wc3_inv18\\wc3_inv18_attach.exe" in play and play.count(b"\n") == play.count(b"\r\n") and b"v8.20" in play and b"x86\\wc3_inv18.log" in play, "Play_WC3_Inv18.bat v8.20 runs attach --launch (CRLF), documents log locations")
check(b"--watch" in auto and b"wc3_inv18\\wc3_inv18_attach.exe" in auto and auto.count(b"\n") == auto.count(b"\r\n") and b"v8.20" in auto, "AutoAttach_WC3_Inv18.bat v8.20 runs attach --watch (CRLF)")
UNB = MM + "/wc3_inv_dll/uninstall_inv18.bat"

print("== package")
if os.path.isdir(PKG): shutil.rmtree(PKG)
zv.extractall(PKG)
open(PKG + "/Scripts/blizzard.j", "wb").write(out.encode("utf-8"))
print("pjass blizzard.j:", pj(PKG + "/Scripts/blizzard.j"))
print("pjass MocKiem sample .pld:", pj(PKG + "/mau_ghep_do/wc3mm_craft.pld"))
shutil.copyfile(INI, PKG + "/wc3_inv18/wc3_hotkeys.ini")
shutil.copyfile(BAT, PKG + "/install_inv18.bat")
shutil.copyfile(UNB, PKG + "/uninstall_inv18.bat")
shutil.copyfile(PLAY, PKG + "/Play_WC3_Inv18.bat")
shutil.copyfile(AUTO, PKG + "/AutoAttach_WC3_Inv18.bat")
unb = open(PKG + "/uninstall_inv18.bat", "rb").read().decode("ascii")
check("Play_WC3_Inv18.bat AutoAttach_WC3_Inv18.bat" in unb, "uninstall_inv18.bat removes Play_WC3_Inv18.bat + AutoAttach_WC3_Inv18.bat")

att = PKG + "/wc3_inv18/wc3_inv18_attach.exe"
cca = ["i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-static-libgcc", "-o", att, ASRC, "-lshell32", "-lole32", "-s"]
p = subprocess.run(cca, capture_output=True, text=True)
check(p.returncode == 0 and not (p.stdout + p.stderr).strip(), "gcc wc3_inv18_attach.exe (-O2 -Wall -Wextra -static-libgcc -lshell32 -lole32 -s) rc=%d, warnings: %s" % (p.returncode, (p.stdout + p.stderr).strip() or "none"))
fta = subprocess.run(["file", att], capture_output=True, text=True).stdout.strip()
check("PE32 executable" in fta and "Intel i386" in fta, "file attach: " + fta.split(": ", 1)[1])
sa = subprocess.run(["strings", "-el", att], capture_output=True, text=True).stdout + subprocess.run(["strings", att], capture_output=True, text=True).stdout
check("--launch" in sa and "--watch" in sa and "[v8.20 --launch]" in sa and "[v8.20 --watch]" in sa, "attach exe contains --launch / --watch and v8.20 banners")
check(hashlib.sha256(zv.read("wc3_inv18/wc3_inv18_attach.exe")).hexdigest() != sha(att), "attach exe rebuilt (differs from v8.19)")

dll = PKG + "/wc3_inv18/wc3_inv18.dll"
old_dll = zv.read("wc3_inv18/wc3_inv18.dll")
open(os.path.join(WORK, "v814.dll"), "wb").write(old_dll)
cc = ["i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-shared", "-static-libgcc", "-o", dll, DLLSRC, "-lversion", "-s"]
p = subprocess.run(cc, capture_output=True, text=True)
check(p.returncode == 0 and not (p.stdout + p.stderr).strip(), "gcc wc3_inv18.dll (-O2 -Wall -Wextra -shared -static-libgcc -lversion -s) rc=%d, warnings: %s" % (p.returncode, (p.stdout + p.stderr).strip() or "none"))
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
i_new, e_new = pe_info(dll); i_old, e_old = pe_info(os.path.join(WORK, "v814.dll"))
add_imp = {k: sorted(i_new[k] - i_old.get(k, set())) for k in i_new if i_new[k] - i_old.get(k, set())}
print("  added imports vs v8.13:", add_imp)
check(set(i_new) == set(i_old) and e_new == e_old, "DLL: same import DLLs + exports as v8.13")
check(sha(dll) != hashlib.sha256(old_dll).hexdigest(), "dll rebuilt (sha256 %s, %d B)" % (sha(dll), os.path.getsize(dll)))

print("== installer / INI / guide")
raw = open(INI, "rb").read(); txt = raw.decode("utf-8-sig")
check(raw.startswith(b"\xef\xbb\xbf") and raw.count(b"\n") == raw.count(b"\r\n"), "wc3_hotkeys.ini UTF-8 BOM + CRLF")
check(re.search(r"^ClickMode=native\r?$", txt, re.M) is not None and "[Native]" in txt, "INI default ClickMode=native + [Native]")
for k, v in (("HpText", "1"), ("CooldownText", "1"), ("HpFontSize", "0.0095"), ("HpOffsetY", "0.0"), ("HpPosition", "center"),
             ("HpColor", "0xFFFFFFFF"), ("CdFontSize", "0.0155"), ("CdColor", "0xFFFFFF66")):
    check(re.search(r"^%s=%s\r?$" % (k, re.escape(v)), txt, re.M) is not None and ('_stricmp(key, "%s")' % k) in csrc, "[Native] %s=%s matches DLL key + default" % (k, v))
check("Slot8=Q" in txt and "Item0=ALT+Q" in txt and "Item5=ALT+X" in txt, "default keybinds unchanged (Q W E R, Alt+Q..X)")
bat = open(PKG + "/install_inv18.bat", "rb").read().decode("ascii")
check("v8.20" in bat and "v8.19 -" not in bat and "x86\\wc3_inv18.log" in bat and "Play_WC3_Inv18.bat AutoAttach_WC3_Inv18.bat" in bat and "wc3_hotkeys_user_keep.ini" in bat and "[Native]" in bat and "ClickMode=native" in bat and bat.count("call :nativeini") == 2,
      "install_inv18.bat v8.20: copies Play/AutoAttach bats, keeps user INI, appends [Native] if missing, notes ClickMode")
check(bat.index("HK_KEEP=1") < bat.index('xcopy /y /e /i "%SRC_D%"'), "user INI backed up before xcopy")
hd = open(MM + "/wc3_inv_dll/HUONG_DAN_CAI_DAT.txt", encoding="utf-8").read()
open(PKG + "/HUONG_DAN_CAI_DAT.txt", "wb").write(hd.encode("utf-8"))
check(hd.startswith("THAY ĐỔI Ở BẢN v8.20") and "wc3inv18_match.pld" in hd and "x86\\wc3_inv18.log" in hd and "FreeLibrary" in hd and "LARGE_ADDRESS_AWARE" in hd and "Play_WC3_Inv18.bat" in hd and "AutoAttach_WC3_Inv18.bat" in hd and "F9" in hd and "CdColor=0xFFFFFF66" in hd, "HUONG_DAN starts with v8.20 section (marker-triggered injection, unload at match end, log locations, LAA; keeps CdColor 0xFFFFFF66)")
check("v8.20" in txt and "v8.19" not in txt.splitlines()[1], "wc3_hotkeys.ini header says v8.20")

same = 0; tot = 0
for nm in zv.namelist():
    if nm.startswith(("UI/", "mau_ghep_do/")):
        tot += 1
        if zv.read(nm) == open(PKG + "/" + nm, "rb").read(): same += 1
        else: print("DIFF", nm); ok = False
check(same == tot, "UI/* + mau_ghep_do/* identical to v8.19 (%d files); Scripts/blizzard.j checked separately" % same)
names = list(zv.namelist())
for extra in ("Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat"):
    if extra not in names: names.append(extra)
check("Play_WC3_Inv18.bat" in zv.namelist() and "AutoAttach_WC3_Inv18.bat" in zv.namelist(), "base v8.19 zip already contains Play/AutoAttach bats")
if not ok:
    sys.exit("BUILD FAILED")
if os.path.exists(ZIP): os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for nm in names:
        zf.write(os.path.join(PKG, nm), nm)
zt = zipfile.ZipFile(ZIP)
print("testzip:", zt.testzip(), "| entries:", len(zt.infolist()))
check(zt.testzip() is None and zt.namelist() == names, "zip entries = v8.19 entries (incl. Play/AutoAttach bats), CRC ok")
check(zt.read("Play_WC3_Inv18.bat") == play and zt.read("AutoAttach_WC3_Inv18.bat") == auto, "zip Play/AutoAttach bats == repo")
check(hashlib.sha256(zt.read("wc3_inv18/wc3_inv18_attach.exe")).hexdigest() == sha(att), "zip attach exe == rebuilt attach exe")
check(zt.read("uninstall_inv18.bat") == open(UNB, "rb").read(), "zip uninstall_inv18.bat == repo")
check(zt.read("Scripts/blizzard.j").decode("utf-8") == out, "zip blizzard.j == built text")
check(hashlib.sha256(zt.read("wc3_inv18/wc3_inv18.dll")).hexdigest() == sha(dll), "zip dll == rebuilt dll")
check(zt.read("wc3_inv18/wc3_hotkeys.ini") == raw, "zip wc3_hotkeys.ini == source INI")
check(zt.read("install_inv18.bat") == open(BAT, "rb").read(), "zip install_inv18.bat == repo installer")
check(sha(V813Z) == v814_sha_before, "v8.16 zip unchanged")
p = subprocess.run(["unzip", "-t", ZIP], capture_output=True, text=True)
print("unzip -t:", p.stdout.strip().splitlines()[-1])
check(p.returncode == 0 and "No errors detected" in p.stdout, "unzip -t clean")
print("zip", ZIP, os.path.getsize(ZIP), "sha256", sha(ZIP))
print("dll", os.path.getsize(dll), "sha256", sha(dll))
print("attach", os.path.getsize(att), "sha256", sha(att))
if not ok:
    sys.exit("BUILD FAILED")
print("ALL OK")
