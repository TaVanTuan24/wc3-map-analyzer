#!/usr/bin/env python3
# Build WC3_Inv18_x86_v8.13.zip: v8.12 +
#   1) So cooldown tren 12 o ky nang (wc3qol_CdTxt[0..11], TEXT con GAME_UI, luoi 4x3 cua wc3ac_, 0.10s, chi may cuc bo)
#   2) So mau "cur/max" tren dau toi da 35 unit (35 TextTag tao 1 lan, tai su dung; uu tien dang chon + Hero -> Hero/Boss -> gan camera)
#   3) wc3_hotkeys.ini + wc3_inv18.dll: doi phim 12 o ky nang + 6 o do, QuickCast, chan khi chat / modal; JASS 7795..7799 / 77950.. / 780000+mask
#   4) F7 > Tien ich: So Cooldown 667, So mau Unit 668, Phim tat 669, QuickCast 670, Nap lai INI 671 (panel 0.50 x 0.52)
#   Nen = Scripts/blizzard.j cua v8.12 (thay module v8.12 = git 6100849 bang ban v8.13, chen module moi wc3qol_*).
import hashlib, os, re, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
MM = "/workspace/wc3_tool_mod_menu"
sys.path.insert(0, MM + "/modmenu_custom_ui"); sys.path.insert(0, MM)
import build_package as b
BASE = "/home/box/agent-data/agents/1b4cf042-fd7d-421b-84f0-167b08d7be94/attachments/9512ecf944ada327f14c2e0cfbe55b6b98760122d1eaaf87dd132142d29606b3.j"
V812Z = os.path.join(HERE, "WC3_Inv18_x86_v8.12.zip")
PKG = os.path.join(HERE, "pkg_v813")
WORK = os.path.join(HERE, "work813")
ZIP = os.path.join(HERE, "WC3_Inv18_x86_v8.13.zip")
JD = MM + "/modmenu_custom_ui/jass/"
DLLSRC = MM + "/wc3_inv_dll/src/wc3_inv18_standalone.c"
INI = MM + "/wc3_inv_dll/wc3_hotkeys.ini"
V812_COMMIT = "6100849"
STRICT = ["+shadow", "+rb", "+filter", "+checklongnames", "+checknumberliterals", "+checkstringlength"]
D = MM + "/wc3tr/data"
SRC = ["wc3ac_autocast", "wc3mm_custom_ui", "wc3mm_globals"]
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
v812_sha_before = sha(V812Z)
zv = zipfile.ZipFile(V812Z)
basebj = zv.read("Scripts/blizzard.j").decode("utf-8")

print("== layout + tests")
p = run([os.path.join(HERE, "check_layout_v80.py"), JD + "wc3bp_backpack_ui.j"]); print(p.stdout.strip()[-200:])
check(p.returncode == 0, "Balo window layout: 0 overlaps")
p = run([os.path.join(HERE, "check_layout_v87.py"), JD + "wc3cg_craft_ui.j", JD + "wc3cg_globals.j"]); print(p.stdout.strip()[-200:])
check(p.returncode == 0, "F8 + pinned HUD layout (v8.7): 0 overlaps")
p = run([os.path.join(HERE, "check_layout_f7_v813.py"), JD + "wc3mm_custom_ui.j"]); print(p.stdout.strip()[-900:])
check(p.returncode == 0, "F7 Tien ich layout v8.13 (panel 0.50 x 0.52, acts 664..671 + 631 once each, status y -0.482): 0 overlaps, inside panel")
p = subprocess.run([sys.executable, "-m", "pytest", "-q", MM + "/tests/test_craft_pld.py"], capture_output=True, text=True, cwd=MM)
print("test_craft_pld.py:", (p.stdout.strip().splitlines() or ["?"])[-1])
check(p.returncode == 0, "tests/test_craft_pld.py 100% pass")

print("== assemble blizzard.j")
out = basebj
for f in SRC:
    old = gsrc(V812_COMMIT, f).strip("\n")
    new = open(JD + f + ".j", encoding="utf-8").read().strip("\n")
    if out.count(old) != 1:
        ol, nl = old.split("\n"), new.split("\n"); k = 0
        while k < min(len(ol), len(nl)) - 1 and ol[-1 - k] == nl[-1 - k]: k += 1
        old, new = "\n".join(ol[:len(ol) - k]), "\n".join(nl[:len(nl) - k])
        print("  (module %s: unchanged tail of %d lines kept as built)" % (f, k))
    check(old and out.count(old) == 1, "v8.12 module %s found exactly once in v8.12 blizzard.j" % f)
    check(new != old, "module %s changed for v8.13" % f)
    out = out.replace(old, new, 1)
check("wc3qol_" not in basebj, "v8.12 has no wc3qol_ yet")
gl = open(JD + "wc3qol_globals.j", encoding="utf-8").read().rstrip("\n")
fn = open(JD + "wc3qol_qol.j", encoding="utf-8").read().rstrip("\n")
gi = out.index("\nendglobals")
out = out[:gi] + "\n" + gl + out[gi:]
out = out.rstrip("\n") + "\n\n" + fn + "\n"
out = rep(out, '    call ExecuteFunc("wc3ac_Init")\nendfunction', '    call ExecuteFunc("wc3ac_Init")\n    call ExecuteFunc("wc3qol_Init")\nendfunction')

fo = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(out)}
f12 = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(basebj)}
added = sorted(set(fo) - set(f12)); removed = sorted(set(f12) - set(fo))
changed = sorted(k for k in f12 if k in fo and f12[k] != fo[k])
print("blizzard.j lines v8.12=%d v8.13=%d | funcs v8.12=%d v8.13=%d" % (len(basebj.splitlines()), len(out.splitlines()), len(f12), len(fo)))
print("  added (%d): %s" % (len(added), ", ".join(added)))
print("  changed (%d): %s" % (len(changed), ", ".join(changed)))
check(all(k.startswith("wc3qol_") for k in added if k != "wc3ac_FindAbilForSlot") and "wc3ac_FindAbilForSlot" in added, "only wc3qol_* + wc3ac_FindAbilForSlot added")
check(not removed, "no function removed")
EXP_CH = {"wc3mm_UtilRender", "wc3mm_UtilClick", "wc3mm_UtilBuildUI", "wc3mm_BuildUI", "wc3mm_BootOnce"}
check(set(changed) == EXP_CH, "changed exactly %s (got %s)" % (sorted(EXP_CH), changed))
check(fo["wc3mm_BootOnce"].replace('    call ExecuteFunc("wc3qol_Init")\n', "") == f12["wc3mm_BootOnce"], "BootOnce: exactly +1 line ExecuteFunc(wc3qol_Init), after wc3ac_Init")
fb = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(b._read(BASE))}
HOOKED = {"InitBlizzard", "udh_OnUnitDeath"} | {f for f, _ in b.BOOT_HOOKS}
check(all(k in fo for k in fb), "no original function deleted")
check(all(fo[k] == v for k, v in fb.items() if k not in HOOKED and not k.startswith(b.OURS)), "original function bodies byte-identical")
check(all(fo[k] == f12[k] for k in f12 if k.startswith(("udh_", "KEOQUAI_", "wc3cg_", "wc3bp_", "wc3uv_", "wc3ac_"))), "udh_* / KEOQUAI_* / wc3cg_* / wc3bp_* / wc3uv_* / wc3ac_* identical to v8.12")
check(out.count("udh_InitTrig_HotkeyV()") == 0 and "function udh_InitTrig_HotkeyV takes" in out, "udh_InitTrig_HotkeyV still uncalled (V key off)")
nsl = len(re.findall(r"^\s*call\s+BlzFrameSetLevel", out, re.M))
check(nsl == 0, "call BlzFrameSetLevel occurrences: %d" % nsl)
ours = "\n".join(v for k, v in fo.items() if k.startswith(("wc3bp_", "wc3mm_", "wc3uv_", "wc3ac_", "wc3cg_", "wc3qol_")))
check("OSKEY_F6" not in ours, "OSKEY_F6 still not registered anywhere in our modules")
for nm in sorted(set(re.findall(r'ExecuteFunc\("(wc3(?:ac|uv|bp|qol)_\w+)"\)', out))):
    check(nm in fo and re.search(r"^function %s takes nothing returns nothing" % nm, out, re.M), "ExecuteFunc target %s exists, takes nothing" % nm)
mmtxt = nostr(nocomment("\n".join(fo[k] for k in fo if k.startswith("wc3mm_"))))
check(not re.search(r"\bwc3(?:uv|bp|qol)_\w+", mmtxt), "F7 (wc3mm_*) never references wc3uv_ / wc3bp_ / wc3qol_ identifiers directly (only via ExecuteFunc)")
qall = nocomment("\n".join(v for k, v in fo.items() if k.startswith("wc3qol_")))

print("== 1) cooldown numbers")
bc = fo["wc3qol_BuildCd"]
check("exitwhen i >= 12" in bc and 'BlzCreateFrameByType("TEXT", "wc3qolCd" + I2S(i), g, "", 0)' in bc and "set wc3qol_CdTxt[i] = f" in bc, "12 TEXT frames wc3qol_CdTxt[0..11], parent GAME_UI")
check("BlzFrameSetAbsPoint(f, FRAMEPOINT_BOTTOMLEFT, wc3ac_GRID_X0 + I2R(c) * wc3ac_GRID_DX, wc3ac_GRID_YT - I2R(r) * wc3ac_GRID_DY - wc3ac_GRID_BH)" in bc and "BlzFrameSetSize(f, wc3ac_GRID_BW, wc3ac_GRID_BH)" in bc, "same 4x3 grid as wc3ac_ gold glow")
check("BlzFrameSetEnable(f, false)" in bc and "TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_CENTER" in bc and "BlzFrameSetVisible(f, false)" in bc, "labels never take the mouse, centred, hidden by default")
gx0 = float(re.search(r"wc3ac_GRID_X0 = ([\d.]+)", out).group(1)); gdx = float(re.search(r"wc3ac_GRID_DX = ([\d.]+)", out).group(1))
gbw = float(re.search(r"wc3ac_GRID_BW = ([\d.]+)", out).group(1)); gyt = float(re.search(r"wc3ac_GRID_YT = ([\d.]+)", out).group(1))
gdy = float(re.search(r"wc3ac_GRID_DY = ([\d.]+)", out).group(1)); gbh = float(re.search(r"wc3ac_GRID_BH = ([\d.]+)", out).group(1))
cells = [(gx0 + c * gdx, gyt - r * gdy - gbh, gx0 + c * gdx + gbw, gyt - r * gdy) for r in range(3) for c in range(4)]
inside = all(0.6169 - 0.002 <= x0 and x1 <= 0.7875 + 0.002 and 0.0067 - 0.002 <= y0 and y1 <= 0.1333 + 0.002 for x0, y0, x1, y1 in cells)
disj = all(not (a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]) for i, a in enumerate(cells) for c in cells[i + 1:])
check(inside and disj, "12 label cells inside command card x 0.6169..0.7875, y 0.0067..0.1333 and disjoint")
cd = fo["wc3qol_CdDraw"]
check("wc3mm_cdNumOff[lp]" in cd and "BlzGetUnitAbilityCooldownRemaining(u, a)" in cd and "if rem > 0.05 then" in cd and '"|cFFFFE040" + wc3qol_FmtCd(rem) + "|r"' in cd, "CdDraw: OFF -> hidden, remaining > 0.05 -> gold text")
check("GetLocalPlayer()" in cd and "GetLocalPlayer() ==" not in cd, "CdDraw drawn from the local player's data only")
check("wc3ac_FindAbilForSlot(u, s)" in fo["wc3qol_ResolveSlots"] and "wc3ac_FocusUnit(pid)" in fo["wc3qol_ResolveSlots"], "slot -> skill = wc3ac_FindAbilForSlot on wc3ac_FocusUnit (synced 0.10s)")
check("wc3ac_AbilAtSlot(u, slot, false)" in fo["wc3ac_FindAbilForSlot"], "wc3ac_FindAbilForSlot = glow slot resolution (no guessing)")
check("constant real wc3qol_CD_TICK = 0.10" in out and "TimerStart(CreateTimer(), wc3qol_CD_TICK, true, function wc3qol_CdTick)" in fo["wc3qol_Init"], "cooldown tick 0.10s")
def fmtcd(r): return str(int(r + 0.5)) if r >= 9.95 else "%.1f" % r
check([fmtcd(x) for x in (12.3, 10.0, 9.96, 3.5, 0.8)] == ["12", "10", "10", "3.5", "0.8"] and "if r >= 9.95 then" in fo["wc3qol_FmtCd"] and "R2SW(r, 1, 1)" in fo["wc3qol_FmtCd"], "cooldown format: >= 10 integer, < 10 one decimal")

print("== 2) unit HP numbers")
bt = fo["wc3qol_BuildTags"]
check("constant integer wc3qol_HP_MAX = 35" in out and "exitwhen wc3qol_TagN >= wc3qol_HP_MAX" in bt and "SetTextTagPermanent(tt, true)" in bt, "35 TextTags created once (permanent), never more")
check(qall.count("CreateTextTag(") == 1 and "DestroyTextTag" not in qall, "CreateTextTag only in BuildTags, no destroy / re-create churn")
check(re.search(r"CreateTextTag|DestroyTextTag", nocomment("\n".join(v for k, v in fo.items() if k.startswith("wc3qol_") and k != "wc3qol_BuildTags"))) is None, "no texttag allocation outside BuildTags")
check("k >= wc3qol_TagN or k >= wc3qol_HP_MAX" in fo["wc3qol_HpAdd"], "HpAdd capped at 35")
el = fo["wc3qol_HpEligible"]
check(all(s in el for s in ("GetWidgetLife(u) <= 0.405", "IsUnitHidden(u)", "BlzGetUnitMaxHP(u) <= 0", "GetUnitAbilityLevel(u, 'Aloc') > 0", "GetUnitTypeId(u) == 'ngme'", "IsUnitType(u, UNIT_TYPE_STRUCTURE)", "IsUnitVisible(u, lp)")), "eligibility: alive, max HP, not hidden, no Aloc / ngme / structure, visible")
hp = fo["wc3qol_HpPick"]
check(hp.index("wc3ac_SelGrp[pid]") < hp.index("GroupEnumUnitsInRange(wc3qol_G, cx, cy, wc3qol_HP_RADIUS, null)") < hp.index("call wc3qol_HpAdd(wc3qol_BossU[i], 1)") < hp.index("call wc3qol_HpAdd(wc3qol_CandU[best], wc3qol_CandK[best])"), "priority: selected + own Heroes -> Heroes / Bosses -> nearest to camera")
check("GetCameraTargetPositionX()" in hp and "constant real wc3qol_HP_RADIUS = 1400.0" in out and "constant integer wc3qol_CAND_MAX = 120" in out, "radius 1400 around camera target, candidates capped (op limit)")
check("GetLocalPlayer()" in hp and "GetLocalPlayer() ==" not in hp and "wc3mm_hpNumOff[pid]" in hp, "HpPick local-only, OFF hides every tag")
check("GetUnitLevel(u) >= 10 or BlzGetUnitMaxHP(u) >= 10000" in fo["wc3qol_HpKind"], "Boss = Hero / level >= 10 / max HP >= 10000")
dr = fo["wc3qol_HpDraw"]
check("SetTextTagColor(tt, 90, 255, 110, 255)" in dr and "SetTextTagColor(tt, 255, 200, 50, 255)" in dr and "SetTextTagColor(tt, 255, 95, 95, 255)" in dr, "colours green / gold / red")
check('wc3qol_Fmt(hp) + "/" + wc3qol_Fmt(mx)' in dr and "constant real wc3qol_HP_SIZE = 0.019" in out and "hp != wc3qol_TagHp[i] or mx != wc3qol_TagMax[i]" in dr, "text 'cur/max', size 0.019, rebuilt only when HP changes")
def fmt(v):
    if v < 10000: return str(v)
    if v < 100000: return "%.1fK" % (v / 1000.0)
    if v < 1000000: return "%dK" % (v // 1000)
    if v < 100000000: return "%.1fM" % (v / 1000000.0)
    return "%dM" % (v // 1000000)
check([fmt(x) for x in (2050, 12500, 45200, 120000, 1200000, 250000000)] == ["2050", "12.5K", "45.2K", "120K", "1.2M", "250M"], "compact HP format 2050 / 12.5K / 45.2K / 120K / 1.2M / 250M")
check("TimerStart(CreateTimer(), wc3qol_HP_PICK, true, function wc3qol_HpPick)" in fo["wc3qol_Init"] and "constant real wc3qol_HP_PICK = 0.20" in out and "constant real wc3qol_HP_POS = 0.05" in out, "pick 0.20s, follow units 0.05s")

print("== 3) hotkeys / QuickCast JASS bridge + DLL")
ds = fo["wc3qol_DllSync"]
check("wc3mm_open[lp] or wc3mm_bpOpen[lp] or wc3mm_cgOpen[lp] or wc3uv_open[lp]" in ds and "wc3qol_DllCall(77980 + m)" in ds and "wc3qol_DllCall(780000 + m)" in ds and "wc3ac_KEY_TYPE) == 1" in ds, "modal (F7 / F8 / Balo / Kho) + no-target mask sent to DLL on change")
check("wc3qol_DllCall(7798)" in ds and "wc3qol_probeT < 20" in ds, "DLL probed every 2s until attached (attach exe runs after match start)")
ur = fo["wc3qol_UtilReq"]
check(all(s in ur for s in ("act == 667", "act == 668", "act == 669", "act == 670", "act == 671", "wc3qol_DllCall(77950 +", "wc3qol_DllCall(77960 +", "wc3qol_DllCall(7797)", "Đã nạp lại wc3_hotkeys.ini (")), "UtilReq: 667..671 (toggle + DLL codes, reload message with N keys)")
check(ur.count("if GetLocalPlayer() == Player(pid) then") == 3, "DLL calls only inside local-player blocks")
check("call TriggerRegisterPlayerChatEvent(c, Player(i), \"\", false)" in fo["wc3qol_Init"] and "wc3qol_DllCall(7799)" in fo["wc3qol_OnChatAny"], "every chat message of the local player -> DLL chat closed (7799)")
check(all("set wc3mm_%s[i] = false" % v in fo["wc3qol_Init"] for v in ("cdNumOff", "hpNumOff", "hkOff", "qcOff")) and "set wc3mm_qolReady = true" in fo["wc3qol_Init"], "all 4 features default ON")
uc = fo["wc3mm_UtilClick"]
check("act >= 667 and act <= 671" in uc and 'ExecuteFunc("wc3qol_UtilReq")' in uc and "if wc3mm_qolReady then" in uc, "F7 667..671 -> ExecuteFunc(wc3qol_UtilReq)")
rr = fo["wc3mm_UtilRender"]
check(all(s in rr for s in ("Số Cooldown: |cff00ff00BẬT|r", "Số máu Unit: |cffff4040TẮT|r", "Phím tắt: |cff00ff00BẬT|r", "QuickCast: |cffff4040TẮT|r", "INI: |cffffcc00")), "UtilRender shows 4 BẬT / TẮT states + INI key count")
ub = fo["wc3mm_UtilBuildUI"]
check('"Nút Balo: TẮT", 0.026, -0.212, 0.164, 0.028, 666)' in ub and '"Nút Kho Unit: TẮT", 0.196, -0.212, 0.136, 0.028, 665)' in ub and "664)" in ub, "Nút Balo / Nút Kho Unit / Mở Map kept in place")
check("call BlzFrameSetSize(wc3mm_panel, 0.50, 0.52)" in fo["wc3mm_BuildUI"] and '"", 0.026, -0.482, 0.448, 0.022)' in fo["wc3mm_BuildUI"], "F7 panel 0.50 x 0.52 (bottom abs 0.055), status line y -0.482")

csrc = open(DLLSRC, encoding="utf-8").read()
check("s >= 7790 && s <= 7794" in csrc and "static u32 lcard_poll(void)" in csrc and "static u32 rcard_poll(void)" in csrc, "DLL: 7790..7794 bridges kept")
check("if (!u && !it && hk_jass_code(s)) return 0;" in csrc and all("case %s:" % c in csrc for c in ("77950", "77951", "77960", "77961", "7797", "7798", "77980", "77981", "7799")) and "s >= 780000 && s <= 784095" in csrc, "DLL: JASS codes 7795..7799 (77950/1, 77960/1, 7797, 7798, 77980/1, 7799, 780000+mask)")
check("if (mode == BR_HKSTAT) return g_hk_file_ok ? (u32)(1000 + g_hk_nbind) : 999u;" in csrc, "DLL: answer 1000 + N bindings / 999 INI missing")
check('wcscat(path, L"wc3_hotkeys.ini");' in csrc and "GetModuleFileNameW(g_self, path, MAX_PATH)" in csrc and "g_self = h;" in csrc, "DLL: INI next to wc3_inv18.dll (own module path)")
check("th = CreateThread(NULL, 0, hk_thread, NULL, 0, NULL);" in csrc and "WaitForSingleObject(g_hk_ev, 200);" in csrc, "DLL: dedicated hotkey thread (event queue, never blocks the game thread)")
ha = re.search(r"static int hk_active\(void\) \{.*?\n\}", csrc, re.S).group(0)
check(all(s in ha for s in ("g_hk_ini_on", "g_hk_jass_on", "g_hk_modal", "g_hk_chat", "now - g_hk_last_jass > 1500")), "hk_active: OFF / modal / chat / JASS not alive -> nothing fires")
wp = re.search(r"static LRESULT CALLBACK hk_wndproc.*?\n\}", csrc, re.S).group(0)
check("vk == VK_RETURN && !rep" in wp and "vk == VK_ESCAPE" in wp and "if (!rep) hk_push(i);" in wp and "lp & HK_MARK" in wp and "WM_XBUTTONDOWN" in wp, "wndproc: Enter toggles chat, Esc closes, rising edge only (no key-repeat), own posted keys ignored, MB4/MB5")
check("g_hk_last_jass && GetTickCount() - g_hk_last_jass <= 1500" in wp, "chat state only tracked in a live match")
hf = re.search(r"static void hk_fire\(int i\) \{.*?\n\}", csrc, re.S).group(0)
check("CC_X0 + ((i % 4) + 0.5)" in hf and "CC_YT - ((i / 4) + 0.5)" in hf and "(ux - 0.4) * (double)H / 0.6" in hf and "(1.0 - uy / 0.6)" in hf, "slot centre = inverse of the measured 4:3 UI mapping (same grid as 7793 / 7794)")
check("(g_hk_imm >> i) & 1" in hf and "Sleep((DWORD)qms);" in hf and "SetCursorPos(cur.x, cur.y)" in hf and "VK_NUMPAD7, VK_NUMPAD8, VK_NUMPAD4, VK_NUMPAD5, VK_NUMPAD1, VK_NUMPAD2" in hf, "QuickCast 2nd click at live cursor (skipped for no-target skills), cursor restored, items = numpad 7 8 4 5 1 2")
def slot_px(i, W=1920, H=1080):
    ux = 0.6169 + ((i % 4) + 0.5) * ((0.7875 - 0.6169) / 4.0); uy = 0.1333 - ((i // 4) + 0.5) * ((0.1333 - 0.0067) / 3.0)
    return int(W * 0.5 + (ux - 0.4) * H / 0.6 + 0.5), int(H * (1.0 - uy / 0.6) + 0.5)
cols = [(1350, 1422), (1429, 1500), (1507, 1578), (1585, 1657)]; rows = [(840, 908), (919, 990), (997, 1068)]
check(all(cols[i % 4][0] <= slot_px(i)[0] <= cols[i % 4][1] and rows[i // 4][0] <= slot_px(i)[1] <= rows[i // 4][1] for i in range(12)), "hotkey click points land inside the 12 buttons measured on the 1920x1080 screenshot: %s" % [slot_px(i) for i in (0, 3, 8, 11)])

print("== INI")
raw = open(INI, "rb").read()
txt = raw.decode("utf-8-sig")
check(raw.startswith(b"\xef\xbb\xbf") and b"\r\n" in raw and raw.count(b"\n") == raw.count(b"\r\n"), "wc3_hotkeys.ini: UTF-8 (BOM) + CRLF (Notepad)")
sec, kv = None, {}
for ln in txt.splitlines():
    s = ln.strip()
    if not s or s[0] in ";#": continue
    if s.startswith("["): sec = s.strip("[]"); kv.setdefault(sec, {}); continue
    k, v = s.split("=", 1); kv[sec][k.strip()] = v.split(";")[0].split("#")[0].strip()
check(list(kv) == ["General", "Skills", "Inventory", "QuickCast"], "sections [General] [Skills] [Inventory] [QuickCast]")
check(kv["General"].get("Enabled") == "1" and kv["General"].get("QuickCast") == "1", "General: Enabled=1, QuickCast=1")
check(all(kv["Skills"]["Slot%d" % i] == "" for i in range(8)) and [kv["Skills"]["Slot%d" % i] for i in range(8, 12)] == ["Q", "W", "E", "R"], "Skills: Slot0..7 empty, Slot8..11 = Q W E R")
check([kv["Inventory"]["Item%d" % i] for i in range(6)] == ["ALT+Q", "ALT+W", "ALT+A", "ALT+S", "ALT+Z", "ALT+X"], "Inventory: Item0..5 = Alt+Q W A S Z X")
check(all(kv["QuickCast"]["Slot%d" % i] == ("1" if i >= 8 else "0") for i in range(12)) and all(kv["QuickCast"]["Item%d" % i] == "0" for i in range(6)), "QuickCast: Slot8..11 = 1, Slot0..7 + Item0..5 = 0")
check(len(re.findall(r"^;", txt, re.M)) >= 30 and "Numpad 7, 8, 4, 5, 1, 2" in txt and "Enter mở / đóng chat" in txt, "Vietnamese comments explain every section")
# C harness: compile the DLL's own hk_parse / hk_trim natively and parse every value of the INI
hk = re.search(r"static int hk_parse\(.*?\n\}\n", csrc, re.S).group(0)
harn = os.path.join(WORK, "hk_parse_test.c")
vals = [v for s_ in ("Skills", "Inventory") for v in kv[s_].values() if v] + ["alt+q", "Ctrl+Space", "SHIFT+F1", "~", "TILDE", "NUM7", "mb4", "XBUTTON2", "Tab", "caps", "F5", "0", "Z", "ALT+CTRL+E"]
open(harn, "w").write("#include <stdio.h>\n#include <string.h>\n#include <stdlib.h>\ntypedef unsigned short WORD; typedef unsigned char BYTE;\n"
    "#define VK_OEM_3 0xC0\n#define VK_SPACE 0x20\n#define VK_TAB 0x09\n#define VK_CAPITAL 0x14\n#define VK_XBUTTON1 0x05\n#define VK_XBUTTON2 0x06\n#define VK_F1 0x70\n#define VK_NUMPAD0 0x60\n"
    + hk + "int main(int c, char **v) { for (int i = 1; i < c; i++) { WORD vk; BYTE m; int ok = hk_parse(v[i], &vk, &m); printf(\"%d %02X %d\\n\", ok, vk, m); } return 0; }\n")
p = subprocess.run(["gcc", "-O1", "-Wall", "-o", harn[:-2], harn], capture_output=True, text=True)
check(p.returncode == 0, "hk_parse harness compiles natively (%s)" % (p.stderr.strip()[:200] or "no warnings"))
res = subprocess.run([harn[:-2]] + vals, capture_output=True, text=True).stdout.split("\n")
got = dict(zip(vals, [tuple(r.split()) for r in res]))
exp = {"Q": ("1", "51", "0"), "R": ("1", "52", "0"), "ALT+Q": ("1", "51", "1"), "ALT+X": ("1", "58", "1"), "alt+q": ("1", "51", "1"), "Ctrl+Space": ("1", "20", "2"),
       "SHIFT+F1": ("1", "70", "4"), "~": ("1", "C0", "0"), "TILDE": ("1", "C0", "0"), "NUM7": ("1", "67", "0"), "mb4": ("1", "05", "0"), "XBUTTON2": ("1", "06", "0"),
       "Tab": ("1", "09", "0"), "caps": ("1", "14", "0"), "F5": ("1", "74", "0"), "0": ("1", "30", "0"), "Z": ("1", "5A", "0"), "ALT+CTRL+E": ("1", "45", "3")}
bad = {k: got.get(k) for k, v in exp.items() if got.get(k) != v}
check(not bad and all(got[v][0] == "1" for v in vals), "DLL key parser: all %d INI values + syntax samples parse correctly %s" % (len(vals), bad or ""))
nb = sum(1 for s_ in ("Skills", "Inventory") for v in kv[s_].values() if v)
print("  default bindings:", nb)
check(nb == 10, "default INI = 10 bindings (4 skills + 6 items)")

print("== package")
if os.path.isdir(PKG): shutil.rmtree(PKG)
zv.extractall(PKG)
open(PKG + "/Scripts/blizzard.j", "wb").write(out.encode("utf-8"))
print("pjass blizzard.j:", pj(PKG + "/Scripts/blizzard.j"))
print("pjass MocKiem sample .pld:", pj(PKG + "/mau_ghep_do/wc3mm_craft.pld"))
shutil.copyfile(INI, PKG + "/wc3_inv18/wc3_hotkeys.ini")

print("== DLL")
dll = PKG + "/wc3_inv18/wc3_inv18.dll"
old_dll = zv.read("wc3_inv18/wc3_inv18.dll")
open(os.path.join(WORK, "v812.dll"), "wb").write(old_dll)
cc = ["i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-shared", "-static-libgcc", "-o", dll, DLLSRC, "-lversion", "-s"]
p = subprocess.run(cc, capture_output=True, text=True)
check(p.returncode == 0 and not (p.stdout + p.stderr).strip(), "gcc wc3_inv18.dll (same flags as v8.12) rc=%d, warnings: %s" % (p.returncode, (p.stdout + p.stderr).strip() or "none"))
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
i_new, e_new = pe_info(dll); i_old, e_old = pe_info(os.path.join(WORK, "v812.dll"))
add_imp = {k: sorted(i_new[k] - i_old.get(k, set())) for k in i_new if i_new[k] - i_old.get(k, set())}
print("  added imports:", add_imp)
ALLOWED = {"USER32.dll": {"SendInput", "SetCursorPos", "ClientToScreen", "SetWindowLongW", "CallWindowProcW", "IsWindow", "GetWindow", "GetKeyState", "GetClientRect", "ScreenToClient", "GetCursorPos", "PostMessageW", "MapVirtualKeyW"},
           "KERNEL32.dll": {"CreateEventW", "SetEvent", "WaitForSingleObject", "GetModuleFileNameW", "InitializeCriticalSection", "EnterCriticalSection", "LeaveCriticalSection", "CreateThread", "CloseHandle", "GetTickCount", "Sleep"},
           "msvcrt.dll": {"_wfopen", "fseek", "ftell", "fread", "fclose", "malloc", "free", "_strnicmp", "_stricmp", "strncmp", "strcmp", "strchr", "strlen", "atoi", "wcsrchr", "wcscat"}}
check(set(i_new) == set(i_old) and all(set(v) <= ALLOWED.get(k, set()) for k, v in add_imp.items()) and e_new == e_old,
      "DLL: same import DLLs + exports as v8.12; new imports only window / input / event / file APIs: %s" % add_imp)
check(not re.search(r"WriteProcessMemory|VirtualProtect|SetWindowsHookEx", re.search(r"/\* -+ v8\.13: wc3_hotkeys\.ini.*?static DWORD WINAPI hk_thread.*?\n\}", csrc, re.S).group(0)), "hotkey block: no game-memory writes, no global keyboard hook")
check(sha(dll) != hashlib.sha256(old_dll).hexdigest(), "dll rebuilt (sha256 %s, %d B)" % (sha(dll), os.path.getsize(dll)))

print("== installer / guide")
bat = open(PKG + "/install_inv18.bat", "rb").read().decode("ascii").replace("\r\n", "\n")
bat = rep(bat, "INV14 v8.12 - Kho phu + Balo + Ghep Do F8 + Ghim + Kho Unit 90 o + Auto-Cast moi skill (1.31.1 x86)",
          "INV14 v8.13 - Kho phu + Balo + Ghep Do F8 + Ghim + Kho Unit + Auto-Cast + Cooldown/Mau/Phim tat (1.31.1 x86)")
OLDX = '''  xcopy /y /e /i "%SRC_D%" "%DST_D%" >nul
  if errorlevel 1 (echo [LOI] Khong chep duoc wc3_inv18\\) else (echo [OK] Da chep wc3_inv18\\wc3_inv18.dll va wc3_inv18_attach.exe)
'''
NEWX = '''  rem --- v8.13: giu nguyen wc3_hotkeys.ini nguoi dung da sua (ban mac dinh moi -> wc3_hotkeys.mac_dinh.ini) ---
  set "HK_KEEP="
  if exist "%DST_D%\\wc3_hotkeys.ini" (
    copy /y "%DST_D%\\wc3_hotkeys.ini" "%TEMP%\\wc3_hotkeys_user_keep.ini" >nul && set "HK_KEEP=1"
  )
  xcopy /y /e /i "%SRC_D%" "%DST_D%" >nul
  if errorlevel 1 (echo [LOI] Khong chep duoc wc3_inv18\\) else (echo [OK] Da chep wc3_inv18\\wc3_inv18.dll, wc3_inv18_attach.exe va wc3_hotkeys.ini)
  if defined HK_KEEP (
    copy /y "%SRC_D%\\wc3_hotkeys.ini" "%DST_D%\\wc3_hotkeys.mac_dinh.ini" >nul
    copy /y "%TEMP%\\wc3_hotkeys_user_keep.ini" "%DST_D%\\wc3_hotkeys.ini" >nul
    del /f /q "%TEMP%\\wc3_hotkeys_user_keep.ini" >nul 2>nul
    echo [OK] Giu nguyen wc3_inv18\\wc3_hotkeys.ini cua ban - ban mac dinh moi: wc3_hotkeys.mac_dinh.ini
  )
'''
bat = rep(bat, OLDX, NEWX)
bat = rep(bat, "echo   F8 hoac -ghep: So Tay Ghep Do", "echo   Phim tat / QuickCast: sua wc3_inv18\\wc3_hotkeys.ini, F7 ^> Tien ich ^> Nap lai INI.\necho   F8 hoac -ghep: So Tay Ghep Do")
if "\r\n" in open(PKG + "/install_inv18.bat", "rb").read().decode("ascii"):
    bat = bat.replace("\r\n", "\n").replace("\n", "\r\n")
open(PKG + "/install_inv18.bat", "wb").write(bat.encode("ascii"))
check("wc3_hotkeys_user_keep.ini" in bat and "wc3_hotkeys.mac_dinh.ini" in bat and bat.index("HK_KEEP=1") < bat.index('xcopy /y /e /i "%SRC_D%"'), "install_inv18.bat keeps an existing user wc3_hotkeys.ini (backup before xcopy, restore after)")
un = open(PKG + "/uninstall_inv18.bat", "rb").read().decode("ascii")
nl = "\r\n" if "\r\n" in un else "\n"
un = rep(un, "INV14 v8.12 - Kho phu + Balo + Ghep Do F8 + Ghim + Kho Unit 90 o + Auto-Cast moi skill", "INV14 v8.13 - Kho phu + Balo + Ghep Do F8 + Ghim + Kho Unit + Auto-Cast + Cooldown/Mau/Phim tat")
un = rep(un, 'if exist "%ROOT%\\wc3_inv18" rd /s /q', 'if exist "%ROOT%\\wc3_inv18\\wc3_hotkeys.ini" copy /y "%ROOT%\\wc3_inv18\\wc3_hotkeys.ini" "%ROOT%\\wc3_hotkeys_backup.ini" >nul && echo [OK] Da sao luu phim tat -^> wc3_hotkeys_backup.ini' + nl + 'if exist "%ROOT%\\wc3_inv18" rd /s /q')
open(PKG + "/uninstall_inv18.bat", "wb").write(un.encode("ascii"))
check("wc3_hotkeys_backup.ini" in un, "uninstall_inv18.bat backs up wc3_hotkeys.ini before removing wc3_inv18\\")
hd = zv.read("HUONG_DAN_CAI_DAT.txt").decode("utf-8")
assert hd.startswith("THAY ĐỔI Ở BẢN v8.12")
head = open(os.path.join(HERE, "HUONG_DAN_v813_head.txt"), encoding="utf-8").read().rstrip("\n") + "\n\n"
open(PKG + "/HUONG_DAN_CAI_DAT.txt", "wb").write((head + hd).encode("utf-8"))

same = 0; tot = 0
for nm in zv.namelist():
    if nm.startswith(("UI/", "mau_ghep_do/")) or nm == "wc3_inv18/wc3_inv18_attach.exe":
        tot += 1
        if zv.read(nm) == open(PKG + "/" + nm, "rb").read(): same += 1
        else: print("DIFF", nm); ok = False
check(same == tot, "UI/* + mau_ghep_do/* + attach exe identical to v8.12 (%d files)" % same)
if not ok:
    sys.exit("BUILD FAILED")
names = list(zv.namelist())
names.insert(names.index("wc3_inv18/wc3_inv18_attach.exe") + 1, "wc3_inv18/wc3_hotkeys.ini")
if os.path.exists(ZIP): os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for nm in names:
        zf.write(os.path.join(PKG, nm), nm)
zt = zipfile.ZipFile(ZIP)
print("testzip:", zt.testzip(), "| entries:", len(zt.infolist()))
check(zt.testzip() is None and zt.namelist() == names and len(names) == len(zv.namelist()) + 1, "zip = v8.12 entries + wc3_inv18/wc3_hotkeys.ini, CRC ok")
check(zt.read("Scripts/blizzard.j").decode("utf-8") == out, "zip blizzard.j == built text")
check(hashlib.sha256(zt.read("wc3_inv18/wc3_inv18.dll")).hexdigest() == sha(dll), "zip dll == rebuilt dll")
check(zt.read("wc3_inv18/wc3_hotkeys.ini") == raw, "zip wc3_hotkeys.ini == source INI")
check(sha(V812Z) == v812_sha_before, "v8.12 zip unchanged")
p = subprocess.run(["unzip", "-t", ZIP], capture_output=True, text=True)
print("unzip -t:", p.stdout.strip().splitlines()[-1])
check(p.returncode == 0 and "No errors detected" in p.stdout, "unzip -t clean")
print("zip", ZIP, os.path.getsize(ZIP), "sha256", sha(ZIP))
print("dll", os.path.getsize(dll), "sha256", sha(dll))
if not ok:
    sys.exit("BUILD FAILED")
print("ALL OK")
