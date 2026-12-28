#!/usr/bin/env python3
# Build WC3_Inv18_x86_v8.19.zip: v8.18 + sua crash khi mo Custom Game: DLL dung yen o Main Menu / Custom Game
#   (chi doc con tro tinh CGameUI giai ma tu GetGameUI, khong quet heap, khong hook) va chi cai 12 hook khi tran bat dau.
#   attach --launch cho cua so chinh cua game xuat hien + ~1.5 s roi moi nap DLL. JASS khong doi so voi v8.18. Nen = goi v8.18.
import hashlib, os, re, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))          # repo checks/
V7 = "/workspace/wc3_inv_dll/v7"
MM = "/workspace/wc3_tool_mod_menu"
sys.path.insert(0, MM + "/modmenu_custom_ui"); sys.path.insert(0, MM)
import build_package as b
BASE = "/home/box/agent-data/agents/1b4cf042-fd7d-421b-84f0-167b08d7be94/attachments/9512ecf944ada327f14c2e0cfbe55b6b98760122d1eaaf87dd132142d29606b3.j"
V813Z = os.path.join(V7, "WC3_Inv18_x86_v8.16.zip")   # nen ghep JASS giong build_v817
V817Z = os.path.join(V7, "WC3_Inv18_x86_v8.18.zip")   # goi nen de dong goi = v8.18
PKG = os.path.join(V7, "pkg_v819")
WORK = os.path.join(V7, "work819b")
ZIP = os.path.join(V7, "WC3_Inv18_x86_v8.19.zip")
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
zv = zipfile.ZipFile(V817Z)   # goi nen de dong goi = v8.18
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
check(changed_mods == ["wc3bp_backpack_ui", "wc3cg_craft_ui", "wc3mm_custom_ui", "wc3mm_globals", "wc3uv_unit_vault"], "v8.19: JASS modules changed vs v8.16 (dcc04fa) are still exactly the v8.17 set: %s" % changed_mods)

fo = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(out)}
f13 = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(basebj)}
added = sorted(set(fo) - set(f13)); removed = sorted(set(f13) - set(fo))
changed = sorted(k for k in f13 if k in fo and f13[k] != fo[k])
print("blizzard.j lines v8.13=%d v8.14=%d | funcs v8.13=%d v8.14=%d" % (len(basebj.splitlines()), len(out.splitlines()), len(f13), len(fo)))
print("  added (%d): %s" % (len(added), ", ".join(added)))
print("  changed (%d): %s" % (len(changed), ", ".join(changed)))
check(added == ["wc3mm_IsModalOpen", "wc3mm_SyncModalHud", "wc3mm_SyncModalHudFor", "wc3mm_SyncModalHudReq", "wc3uv_SyncModalHud"], "v8.17: added wc3mm_IsModalOpen + SyncModalHud(For/Req) + wc3uv_SyncModalHud (got %s)" % added)
check(not removed, "no function removed")
EXP_CH = {"wc3mm_Open", "wc3mm_Close", "wc3mm_InvRender", "wc3mm_InvAct", "wc3mm_InvOnClick", "wc3mm_InvOnHover",
          "wc3cg_Open", "wc3cg_Close", "wc3bp_Open", "wc3bp_ApplyBtnLocal", "wc3bp_OnHover", "wc3uv_Open", "wc3uv_ApplyBtnLocal", "wc3uv_OnHover"}
check(set(changed) == EXP_CH, "v8.17: exactly the expected JASS functions changed vs v8.16 (got %s)" % changed)
fb = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(b._read(BASE))}
HOOKED = {"InitBlizzard", "udh_OnUnitDeath"} | {f for f, _ in b.BOOT_HOOKS}
check(all(k in fo for k in fb), "no original function deleted")
check(all(fo[k] == v for k, v in fb.items() if k not in HOOKED and not k.startswith(b.OURS)), "original function bodies byte-identical")
check(all(fo[k] == f13[k] for k in f13 if k.startswith(("udh_", "KEOQUAI_", "wc3ac_", "wc3qol_"))), "udh_* / KEOQUAI_* / wc3ac_* / wc3qol_* identical to v8.16")
v817bj = zipfile.ZipFile(V817Z).read("Scripts/blizzard.j").decode("utf-8")
check(out == v817bj, "v8.19: blizzard.j byte-identical to v8.18 (JASS unchanged)")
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

print("== v8.19 DLL source (v8.17 native code + CGameUI-gated passive auto-attach)")
check("n_fsctor(mem, (void *)parent, layer, 1)" in csrc, "v8.15: CSimpleFontString ctor called with show=1")
check("wc3_inv18 v8.19" in csrc and 'L("wc3_inv18 v8.19 ' in csrc and 'L("wc3_inv18 v8.18' not in csrc, "v8.19: version strings say v8.19")
check("static float g_ni_hp_h = 0.0095f" in csrc and "ihh = 0.0095f" in csrc and "g_ni_cd_h = 0.0155f" in csrc, "v8.15: default HpFontSize 0.0095, CdFontSize 0.0155")
check(".?AVCSimpleGlueFrame@@" in csrc and ".?AVCSpriteFrame@@" in csrc, "v8.15: RTTI names CSimpleGlueFrame + CSpriteFrame present")
check(".?AVCSimpleFrame@@" in csrc and 'AOBDEF("FrameCtor"' in csrc, "v8.16: RTTI CSimpleFrame + AOB FrameCtor present")
check("g_ni_cd_col = 0xFFFFFF66u" in csrc and "icc = 0xFFFFFF66u" in csrc and "0xFFFFE040" not in csrc, "v8.16: default CdColor 0xFFFFFF66 (DLL)")
check("g_cd_overlay_ok = 0;" in csrc and "OFF (text stays on the button)" in csrc, "v8.16: CSimpleFrame cooldown overlay disabled after live test (text stays on CCommandButton)")

print("== v8.19 CGameUI-gated idle / auto-attach")
check("static int hooks_still_valid(void)" not in csrc and "static int same_records(" not in csrc and "native table not ready yet" not in csrc,
      "DLL: v8.18 background monitor helpers removed (hooks_still_valid / same_records / native table not ready yet)")
check("static void gameui_locate(void)" in csrc and "static uintptr_t gameui_read(void)" in csrc, "DLL: gameui_locate + gameui_read present")
gl = csrc[csrc.find("static void gameui_locate(void)"):csrc.find("static uintptr_t gameui_read(void)")]
check("AOK(A_GAMEUI)" in gl and "b[3] != 0x8B || b[4] != 0x15" in gl and "b[12] != 0xA1" in gl and "b[17] != 0x8D || b[18] != 0x8A" in gl,
      "DLL: GetGameUI located by AOB GameUI_Get, opcodes mov edx,[enc] / mov eax,[key] / lea ecx,[edx+K] verified")
check("memcpy(&enc, b + 5, 4); memcpy(&key, b + 13, 4); memcpy(&add, b + 19, 4);" in gl and "in_data_img(enc)" in gl and "in_data_img(key)" in gl,
      "DLL: encoded / key / add decoded from GetGameUI bytes; globals must be in the exe data image")
gr = csrc[csrc.find("static uintptr_t gameui_read(void)"):csrc.find("static void log_optional_once")]
check("(enc + g_gui_add) ^ key" in gr and "rd(g_gui_enc, &enc, 4)" in gr and "rd(g_gui_key, &key, 4)" in gr and "VirtualQuery" not in gr,
      "DLL: CGameUI = (encoded + add) ^ key from 2 static dwords (ReadProcessMemory only, no VirtualQuery)")
_it = csrc[csrc.find("static DWORD WINAPI init_thread"):]
check("[attach] v8.19 passive mode: no heap scan and no hooks at the Main Menu / Custom Game" in _it, "DLL: init logs v8.19 passive mode")
check("nat_resolve();" in _it and "gameui_locate();" in _it and _it.index("gameui_locate();") < _it.index("for (;;)"),
      "DLL: static AOB / RTTI + CGameUI globals resolved once before the monitor loop")
check("Sleep(250);" in _it and "uintptr_t ui = gameui_read();" in _it, "DLL: monitor polls CGameUI every 250 ms")
check("[monitor] waiting for match (CGameUI=0): idle, no heap scan, no hooks" in _it, "DLL: idle log 'waiting for match (CGameUI=0): idle, no heap scan, no hooks'")
_idle = _it[_it.find("if (!ui) {"):_it.find("idle_logged = 0;")]
check(len(_idle) > 100 and "continue;" in _idle and not any(k in _idle for k in ("scan_natives", "scan_rebuild_hooks", "install_hooks", "VirtualQuery")),
      "DLL: CGameUI == 0 (Main Menu / Custom Game) -> idle branch does no heap scan and installs no hooks")
check("if (ui == g_hooked_ui && !manual) continue;" in _it and "zero heap scanning" in _it, "DLL: same match -> nothing to do, zero heap scanning")
check("Sleep(400);" in _it and "if (gameui_read() != ui) continue;" in _it, "DLL: new match confirmed stable ~400 ms before scanning")
check('if (gameui_read() != ui) { L("[match] CGameUI changed during scan -> not hooking"); return 0; }' in csrc, "DLL: CGameUI changed during scan -> not hooking")
check("[match] CGameUI=%08X -> hooks installed: %d/%d" in csrc and "install_hooks();" in csrc, "DLL: match start -> hooks installed: n/12 logged")
check("[monitor] match ended (CGameUI=0) -> idle until next match" in _it, "DLL: match end -> back to idle until next match")
check("VK_F9" in _it and "F9 -> manual re-activate in match" in _it, "DLL: F9 manual re-activate still available (in a match)")
check("static volatile LONG g_match_active;" in csrc and "if (!g_match_active) {" in csrc, "DLL: hotkey thread idle while no match is hooked")
_mon_scans = _it.count("scan_natives") + _it.count("scan_rebuild_hooks") + _it.count("VirtualQuery")
check(_mon_scans == 0, "DLL: monitor loop itself never scans the heap (scans only inside activate_match on match start: %d)" % _mon_scans)
ASRC = MM + "/wc3_inv_dll/src/wc3_inv18_attach.c"
asrc = open(ASRC, encoding="utf-8").read()
check('"--launch"' in asrc and "launch_mode(dll_path)" in asrc and "Warcraft III.exe" in asrc, "attach: --launch mode starts x86\\Warcraft III.exe and injects")
check('"--watch"' in asrc and "watch_mode(dll_path)" in asrc and 'L"wc3_inv18.dll"' in asrc, "attach: --watch mode injects into any Warcraft III.exe without wc3_inv18.dll")
check("manual_attach(dll_path)" in asrc, "attach: manual attach (no args) kept")
_wi = asrc[asrc.find("static int wait_initialized("):asrc.find("static const char *skip_arg0")]
check("if (mods && has_main_window(pid)) {" in _wi and "for (int i = 0; i < 15; i++)" in _wi and "if (has_main_window(pid)) return 1;" in _wi and "el >= 15000" not in _wi,
      "attach: --launch waits for the visible main window, settles ~1.5 s, re-checks the window; no 15 s fallback without a window")
check("if (el >= 90000) return 0;" in _wi, "attach: --launch gives up (no injection) after ~90 s without the main window")
_lm = asrc[asrc.find("static int launch_mode("):]
check("if (!wait_initialized(pi.hProcess, pi.dwProcessId, 2500)) {" in _lm and _lm.index("wait_initialized(") < _lm.index("inject") if "inject" in _lm else "wait_initialized(" in _lm,
      "attach: launch_mode waits for initialisation before injecting")
PLAY = MM + "/wc3_inv_dll/Play_WC3_Inv18.bat"; AUTO = MM + "/wc3_inv_dll/AutoAttach_WC3_Inv18.bat"
play = open(PLAY, "rb").read(); auto = open(AUTO, "rb").read()
check(b"--launch" in play and b"wc3_inv18\\wc3_inv18_attach.exe" in play and play.count(b"\n") == play.count(b"\r\n") and b"v8.19" in play, "Play_WC3_Inv18.bat v8.19 runs attach --launch (CRLF)")
check(b"--watch" in auto and b"wc3_inv18\\wc3_inv18_attach.exe" in auto and auto.count(b"\n") == auto.count(b"\r\n") and b"v8.19" in auto, "AutoAttach_WC3_Inv18.bat v8.19 runs attach --watch (CRLF)")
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
cca = ["i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-static-libgcc", "-o", att, ASRC, "-s"]
p = subprocess.run(cca, capture_output=True, text=True)
check(p.returncode == 0 and not (p.stdout + p.stderr).strip(), "gcc wc3_inv18_attach.exe (-O2 -Wall -Wextra -static-libgcc -s) rc=%d, warnings: %s" % (p.returncode, (p.stdout + p.stderr).strip() or "none"))
fta = subprocess.run(["file", att], capture_output=True, text=True).stdout.strip()
check("PE32 executable" in fta and "Intel i386" in fta, "file attach: " + fta.split(": ", 1)[1])
sa = subprocess.run(["strings", "-el", att], capture_output=True, text=True).stdout + subprocess.run(["strings", att], capture_output=True, text=True).stdout
check("--launch" in sa and "--watch" in sa and "[v8.19 --launch]" in sa and "[v8.19 --watch]" in sa, "attach exe contains --launch / --watch and v8.19 banners")
check(hashlib.sha256(zv.read("wc3_inv18/wc3_inv18_attach.exe")).hexdigest() != sha(att), "attach exe rebuilt (differs from v8.18)")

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
check("v8.19" in bat and "v8.18" not in bat and "Play_WC3_Inv18.bat AutoAttach_WC3_Inv18.bat" in bat and "wc3_hotkeys_user_keep.ini" in bat and "[Native]" in bat and "ClickMode=native" in bat and bat.count("call :nativeini") == 2,
      "install_inv18.bat v8.19: copies Play/AutoAttach bats, keeps user INI, appends [Native] if missing, notes ClickMode")
check(bat.index("HK_KEEP=1") < bat.index('xcopy /y /e /i "%SRC_D%"'), "user INI backed up before xcopy")
hd = open(MM + "/wc3_inv_dll/HUONG_DAN_CAI_DAT.txt", encoding="utf-8").read()
open(PKG + "/HUONG_DAN_CAI_DAT.txt", "wb").write(hd.encode("utf-8"))
check(hd.startswith("THAY ĐỔI Ở BẢN v8.19") and "CGameUI" in hd and "Play_WC3_Inv18.bat" in hd and "AutoAttach_WC3_Inv18.bat" in hd and "F9" in hd and "CdColor=0xFFFFFF66" in hd, "HUONG_DAN starts with v8.19 section (CGameUI-gated idle, Play/AutoAttach, no F9; keeps CdColor 0xFFFFFF66)")
check("v8.19" in txt and "v8.18" not in txt.splitlines()[1], "wc3_hotkeys.ini header says v8.19")

same = 0; tot = 0
for nm in zv.namelist():
    if nm.startswith(("UI/", "mau_ghep_do/", "Scripts/")):
        tot += 1
        if zv.read(nm) == open(PKG + "/" + nm, "rb").read(): same += 1
        else: print("DIFF", nm); ok = False
check(same == tot, "UI/* + mau_ghep_do/* + Scripts/* identical to v8.18 (%d files)" % same)
names = list(zv.namelist())
for extra in ("Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat"):
    if extra not in names: names.append(extra)
check("Play_WC3_Inv18.bat" in zv.namelist() and "AutoAttach_WC3_Inv18.bat" in zv.namelist(), "base v8.18 zip already contains Play/AutoAttach bats")
if not ok:
    sys.exit("BUILD FAILED")
if os.path.exists(ZIP): os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for nm in names:
        zf.write(os.path.join(PKG, nm), nm)
zt = zipfile.ZipFile(ZIP)
print("testzip:", zt.testzip(), "| entries:", len(zt.infolist()))
check(zt.testzip() is None and zt.namelist() == names, "zip entries = v8.18 entries (incl. Play/AutoAttach bats), CRC ok")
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
