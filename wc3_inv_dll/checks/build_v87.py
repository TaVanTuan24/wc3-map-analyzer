#!/usr/bin/env python3
# Build WC3_Inv18_x86_v8.7.zip: v8.6 + khung ghim keo tu do toi sat 2 mep man hinh rong + bo nut 'Tim' tren the ghim.
#   Khung ghim: cha = Leaderboard rieng vo hinh (cach TasFullScreenFrame cua Tasyen cho 1.31.1; "ConsoleUIBackdrop" chua co o 1.31.1),
#   wc3cg_PinView dung 2 mep that cua cua so (DLL 7791 = W/H*10000). Nut 'Tim' trong F8 giu nguyen.
#   blizzard.j goc van nhu v8.6 (bo phim V). wc3_inv18.dll giu nguyen v8.5. Khong ghi de WC3_Inv18_x86_v8.6.zip.
import hashlib, os, re, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
MM = "/workspace/wc3_tool_mod_menu"
sys.path.insert(0, MM + "/modmenu_custom_ui"); sys.path.insert(0, MM)
import build_package as b
BASE = "/home/box/agent-data/agents/1b4cf042-fd7d-421b-84f0-167b08d7be94/attachments/9512ecf944ada327f14c2e0cfbe55b6b98760122d1eaaf87dd132142d29606b3.j"
V82Z = os.path.join(HERE, "WC3_Inv18_x86_v8.6.zip")   # nen = v8.6
DLLSRC = MM + "/wc3_inv_dll/src/wc3_inv18_standalone.c"
PKG = os.path.join(HERE, "pkg_v87")
ZIP = os.path.join(HERE, "WC3_Inv18_x86_v8.7.zip")
MAP = "/workspace/wc3_maps/MocKiem_v1.7.2.w3x"
SAC_MAP = "/workspace/tmp_epicwar_356154/The Sacrifice RPG v1.19.29.2.w3x"   # epicwar.com/maps/356154
SAC_USER = "/workspace/wc3_sacrifice_pld/sacrifice_user.pld"          # file .pld nguoi dung gui (loi)
SAC_FIXED = "/workspace/wc3_sacrifice_pld/wc3mm_craft.pld"            # xuat bang WC3_Craft_F8_Export.exe v8.4 tren Wine
SAC_V831 = "/workspace/wc3_sacrifice_pld/wc3mm_craft_v831_aloc.pld"   # ban v8.3.1 ('Aloc', loi)
EXE_PLD = [os.path.join(HERE, "f8_v84_test", n) for n in ("lof_c2.pld", "mockiem.pld")]
LOF_J = "/workspace/tmp_epicwar_359015/Scripts_war3map.j"              # LOF WORLD RPGv0.74c2_eng.w3x Scripts\war3map.j
SAC_J = "/workspace/edit_tests/outA/The Sacrifice RPG v1.19.29.2_data/script/war3map.j"
STRICT = ["+shadow", "+rb", "+filter", "+checklongnames", "+checknumberliterals", "+checkstringlength"]
D = MM + "/wc3tr/data"
JD = MM + "/modmenu_custom_ui/jass/"
BP_SRC = JD + "wc3bp_backpack_ui.j"
CG_SRC = JD + "wc3cg_craft_ui.j"
CG_GLB = JD + "wc3cg_globals.j"
MM_SRC = JD + "wc3mm_custom_ui.j"
ok = True

def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()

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

def check(cond, label):
    global ok
    print("  [%s] %s" % ("OK" if cond else "FAIL", label))
    ok = ok and bool(cond)

v82_zip_sha_before = sha(V82Z)

# 0) bo cuc F6 / F8 + ghim / F7 (khong doi so voi v8.2, chay lai bo kiem tra)
def run(args): return subprocess.run([sys.executable] + args, capture_output=True, text=True)
p = run([os.path.join(HERE, "check_layout_v80.py"), BP_SRC]); print(p.stdout.strip())
check(p.returncode == 0, "F6 Balo layout: 0 overlaps")
p = run([os.path.join(HERE, "check_layout_v87.py"), CG_SRC, CG_GLB]); print(p.stdout.strip())
check(p.returncode == 0, "F8 + pinned HUD layout (v8.7: no pinned 'Tim', 64 width x step x cards combos, widescreen 4:3..32:9 drag bounds): 0 overlaps")
p = subprocess.run([sys.executable, "-m", "pytest", "-q", MM + "/tests/test_craft_pld.py"], capture_output=True, text=True, cwd=MM)
print("test_craft_pld.py:", (p.stdout.strip().splitlines() or ["?"])[-1])
check(p.returncode == 0, "tests/test_craft_pld.py 100% pass")
p = run([os.path.join(HERE, "check_layout_f7_v82.py"), MM_SRC]); print(p.stdout.strip())
check(p.returncode == 0, "F7 Utilities layout: 0 overlaps")

# 1) blizzard.j
VLINE = "    call udh_InitTrig_HotkeyV()\n"
def drop_v(text):
    # v8.6: bo phim V (Shop Goblin) cua blizzard.j goc = bo dung 1 dong dang ky trong InitBlizzard
    ib = re.search(r"^function InitBlizzard takes.*?^endfunction", text, re.S | re.M)
    body = ib.group(0)
    if VLINE in body:
        assert body.count(VLINE) == 1
        text = text[:ib.start()] + body.replace(VLINE, "") + text[ib.end():]
    return text
base = b._read(BASE)
out0 = b.inject(base, *b.read_sources())
n = b.check_preserved(base, out0)
check(n == 1014, "1014 original blizzard.j functions intact before the V patch")
out = drop_v(out0)
check(drop_v(b.inject(out, *b.read_sources())) == out, "inject + V patch idempotent (re-build = same text)")
ta = {mm.group(1): "\n".join(l for l in mm.group(0).split("\n") if not b._ours_line(l)) for mm in b.FUNC_RE.finditer(base) if not mm.group(1).startswith(b.OURS)}
tb = {mm.group(1): "\n".join(l for l in mm.group(0).split("\n") if not b._ours_line(l)) for mm in b.FUNC_RE.finditer(out) if not mm.group(1).startswith(b.OURS)}
chg = [k for k in ta if k in tb and ta[k] != tb[k]]
check(not [k for k in ta if k not in tb] and chg == ["InitBlizzard"], "V patch: only InitBlizzard differs among %d original functions (%s)" % (len(ta), chg))
check(ta["InitBlizzard"].replace(VLINE, "") == tb["InitBlizzard"] and VLINE in ta["InitBlizzard"], "InitBlizzard: exactly 1 line removed: call udh_InitTrig_HotkeyV()")
print("original functions preserved byte-identical (after removing tool hook lines): %d / %d (+ InitBlizzard minus 1 line)" % (len(ta) - 1, len(ta)))
check(len(ta) - 1 == 1013, "1013 original functions byte-identical + InitBlizzard (-1 line)")
check(out.count("udh_InitTrig_HotkeyV()") == 0 and out.count("function udh_InitTrig_HotkeyV takes") == 1 and out.count("function udh_OnKeyV takes") == 1,
      "phim V: udh_InitTrig_HotkeyV() no longer called anywhere (udh_OnKeyV / udh_InitTrig_HotkeyV kept as untouched dead code)")
check(re.findall(r"function (\w+) takes[^\n]*\n(?:(?!endfunction).*\n)*?.*OSKEY_V\b", out) == ["udh_InitTrig_HotkeyV"], "OSKEY_V only inside the uncalled udh_InitTrig_HotkeyV")
check("function wc3mm_UtilGoblin" not in out and "\"Gọi Shop Goblin" not in out and "act == 630" not in out, "F7: 'Goi Shop Goblin (5s)' button / wc3mm_UtilGoblin* removed")
ngme = [mm.group(1) for mm in b.FUNC_RE.finditer(out) if "'ngme'" in mm.group(0)]
check(sorted(ngme) == ["udh_OnKeyV", "wc3bp_SlMakeShop"], "'ngme' only in dead udh_OnKeyV + v8.6 temp sell shop (%s)" % ngme)
fb = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(base)}
fo = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(out)}
HOOKED = {"InitBlizzard"} | {fn for fn, _ in b.BOOT_HOOKS}
check(all(k in fo for k in fb), "no original function deleted")
check(all(fo[k] == v for k, v in fb.items() if k not in HOOKED and not k.startswith(b.OURS)), "original function bodies byte-identical (except 5 hooked)")
for fn in ("udh_InitTrig_Commands", "KEOQUAI_Init"):
    check(fn in fo and fo[fn] == fb[fn], "kept: " + fn)
check(sum(1 for k in fo if k.startswith("udh_")) == sum(1 for k in fb if k.startswith("udh_")) > 0
      and sum(1 for k in fo if k.startswith("KEOQUAI_")) == sum(1 for k in fb if k.startswith("KEOQUAI_")) > 0,
      "udh_* (%d) / KEOQUAI_* (%d) all present" % (sum(1 for k in fb if k.startswith("udh_")), sum(1 for k in fb if k.startswith("KEOQUAI_"))))
for fn in HOOKED:
    added = [l for l in fo[fn].split("\n") if l not in fb[fn].split("\n")]
    removed = [l for l in fb[fn].split("\n") if l not in fo[fn].split("\n")]
    print("    %s: +%s -%s" % (fn, [l.strip() for l in added], [l.strip() for l in removed]))
    if fn == "InitBlizzard":
        check(added == ["    set wc3mm_inIB = true", "    set wc3mm_inIB = false", "    call wc3mm_BootOnce()"]
              and removed == ["    call udh_InitTrig_HotkeyV()", '    call ExecuteFunc("wc3mm_Init")'], "InitBlizzard: inIB flag + BootOnce() at end (old direct ExecuteFunc removed) + V hotkey line removed")
        ib = fo[fn].split("\n")
        check(ib[1] == "    set wc3mm_inIB = true" and fo[fn].rstrip().endswith("call KEOQUAI_Init()\n    set wc3mm_inIB = false\n    call wc3mm_BootOnce()\nendfunction"),
              "InitBlizzard: boot stays after udh_*/KEOQUAI_Init (same order as v8.2)")
    else:
        want = dict(b.BOOT_HOOKS)[fn]
        check(added == ["    " + want] and not removed and fo[fn].rstrip().endswith(want + "\nendfunction"), "%s: last line %s" % (fn, want))
bo = fo["wc3mm_BootOnce"]
check(bo.index("if wc3mm_booted then") < bo.index("set wc3mm_booted = true") < bo.index('ExecuteFunc("wc3mm_Init")')
      < bo.index('ExecuteFunc("wc3mm_InvInit")') < bo.index('ExecuteFunc("wc3bp_Init")') < bo.index('ExecuteFunc("wc3cg_Init")'), "wc3mm_BootOnce: one-shot guard then 4 inits in v8.2 order")
for fn in ("wc3mm_Init", "wc3mm_InvInit", "wc3bp_Init", "wc3cg_Init"):
    check(out.count('call ExecuteFunc("%s")' % fn) == 1 and ('call ExecuteFunc("%s")' % fn) in bo, "ExecuteFunc(%s) x1, only in BootOnce" % fn)
check("if not wc3mm_inIB then\n        call wc3mm_BootOnce()" in fo["wc3mm_BootLate"], "BootLate (DetectGameStarted): boot only outside InitBlizzard")
check("if wc3mm_inIB or wc3mm_booted or wc3mm_bootArmed then" in fo["wc3mm_BootArm"] and "TimerStart(CreateTimer(), 0.00, false, function wc3mm_BootTimer)" in fo["wc3mm_BootArm"],
      "BootArm (early sub-inits): 0s fallback timer, once, only outside InitBlizzard")
for g in ("boolean wc3mm_booted = false", "boolean wc3mm_inIB = false", "boolean wc3mm_bootArmed = false"):
    check(g in out.split("endglobals")[0], "global: " + g)
check(out.count("BlzFrameSetLevel") == 0, "BlzFrameSetLevel occurrences: %d" % out.count("BlzFrameSetLevel"))
# v8.6 Ban do trong Balo
sb, se, st_, oc = fo["wc3bp_SellBegin"], fo["wc3bp_SellEnd"], fo["wc3bp_SellTick"], fo["wc3bp_OnClick"]
check(sb.index("if wc3bp_slItem[pid] != null then") < sb.index("if not IsItemPawnable(it) then") < sb.index("if GetWidgetLife(u) <= 0.405 then")
      < sb.index("call wc3bp_Settle(pid)") < sb.index("wc3bp_SlMakeShop(") < sb.index("set ok = UnitDropItemTarget(u, it, wc3bp_slShop[pid])"),
      "SellBegin: busy guard -> IsItemPawnable -> Hero alive -> settle -> temp shop -> UnitDropItemTarget")
check("RemoveItem(" not in "".join(fo[k] for k in fo if k.startswith("wc3bp_S")).replace("UnitRemoveItem(", ""), "wc3bp_Sell*/Sl*: never RemoveItem (item only leaves via the game's pawn)")
check("call wc3bp_SlUnpark(pid)" in se and "call RemoveUnit(wc3bp_slShop[pid])" in se and "call wc3bp_Rehide(k, it)" in se and 'IssueImmediateOrder(u, "stop")' in se,
      "SellEnd: not sold -> stop order, item back to its Balo / C / P slot; always restore parked C slot + remove temp shop")
check("wc3bp_slT[pid] >= 1.00" in st_ and "not wc3bp_ItemAlive(it) or (IsItemOwned(it) and not UnitHasItem(u, it))" in st_, "SellTick: 0.05s poll, sold = item gone/owned by shop; give up + restore after order change or 1.0s")
ms = fo["wc3bp_SlMakeShop"]
check(all("wc3bp_SlTryType(%s, x, y)" % t in ms for t in ("wc3bp_slType", "'ngme'", "'nmrk'", "'ngad'")) and "GroupEnumUnitsInRect(gr, bj_mapInitialPlayableArea, null)" in ms
      and "'Apit'" in ms and "'Asid'" in ms and "'Aneu'" in ms, "SlMakeShop: cached type -> ngme -> nmrk -> ngad -> clone any map unit with Apit/Asid/Aneu/Ane2")
tt = fo["wc3bp_SlTryType"]
check(all(x in tt for x in ("UnitAddAbility(wc3bp_slTmp, 'Apit')", "SetUnitVertexColor(wc3bp_slTmp, 255, 255, 255, 0)", "SetUnitScale(wc3bp_slTmp, 0.01, 0.01, 0.01)",
      "SetUnitPathing(wc3bp_slTmp, false)", "SetUnitInvulnerable(wc3bp_slTmp, true)")) and "PauseUnit" not in tt and "ShowUnit" not in tt, "temp shop: +Apit, invisible, tiny, no pathing, invulnerable, not paused/hidden")
check("set wc3bp_sellOn[pid] = false" in fo["wc3bp_Close"] and "set wc3bp_sellOn[pid] = false" in fo["wc3bp_Open"], "Ban do auto-resets to TAT on F6 close and open")
check(oc.index("elseif a == 3 then") < oc.index("elseif wc3bp_sellOn[pid] and a >= 100") < oc.index("elseif wc3bp_sellOn[pid] and a >= 200") < oc.index("elseif a >= 100 and a < 100 + wc3bp_PER_PAGE then"),
      "OnClick: act 3 toggles; sell mode intercepts Balo (100..129) + Hero C/P (200..213) clicks before normal take/stash")
check("call TimerStart(CreateTimer(), 0.05, true, function wc3bp_SellTick)" in fo["wc3bp_Init"], "SellTick timer 0.05s")
# F8 ability 'cho'
import wc3_craft_pld as P
pr = fo["wc3cg_CarProbe"]
check(re.findall(r"set wc3cg_car\[\d+\] = '(\w{4})'", pr) == list(P.CARRIERS), "wc3cg_CarProbe carriers == exporter CARRIERS %s" % (P.CARRIERS,))
check(not set(P.CARRIERS) & set(P.NO_TIP) and all("'%s'" % x not in pr for x in P.NO_TIP), "no tooltip-less carrier (%s) probed" % (P.NO_TIP,))
check("constant integer wc3cg_CAR_N = %d" % len(P.CARRIERS) in out, "wc3cg_CAR_N = %d" % len(P.CARRIERS))
hd = fo["wc3cg_CarHdr"]
check('SubString(s, 0, 6) != "wc3cg#"' in hd and "call SetPlayerName(Player(27), wc3cg_pnOld)" in hd and "wc3cg?probe" in hd, "wc3cg_CarHdr: dynamic carrier from Player(27) name, name restored, round-trip probe")
tk = fo["wc3cg_Take"]
check("BlzGetAbilityTooltip(wc3cg_car[c], 0)" in tk and "'Agyv'" not in tk and 'call wc3cg_Split(s, "|", 5)' in tk
      and "exitwhen c > wc3cg_CAR_N or s != null" in tk and "set wc3cg_takeN = wc3cg_takeN + 1" in tk, "wc3cg_Take scans all carriers + dynamic slot, counts lines")
ld = fo["wc3cg_LoadFromPreloader"]
check(ld.index("call wc3cg_CarProbe()") < ld.index("set wc3cg_loading = true") < ld.index("call Preloader(wc3cg_FILE)")
      < ld.index("set wc3cg_loading = false") < ld.index("call BlzSetAbilityTooltip(wc3cg_car[c], wc3cg_carOld[c], 0)")
      and ld.index("set wc3cg_pnOld = GetPlayerName(Player(27))") < ld.index("call Preloader(wc3cg_FILE)") < ld.index("call SetPlayerName(Player(27), wc3cg_pnOld)")
      and "exitwhen c > wc3cg_CAR_N" in ld, "LoadFromPreloader: probe+save -> Preloader -> restore tooltips (+dynamic slot) + Player(27) name")
check("wc3cg_CarDiag()" in fo["wc3cg_Reload"] and "wc3cg_takeN == 0" in fo["wc3cg_Reload"] and "Map này đã xóa ability 'Agyv'" not in fo["wc3cg_Reload"],
      "Reload: file-missing vs carrier-unreadable diagnostic (names OK/failed abilities)")
for s in ("OSKEY_F6", "OSKEY_F7", "OSKEY_F8", "constant integer wc3cg_PIN_MAX = 3", "function wc3cg_PinTick", "function wc3cg_FindAndPan",
          "call PanCameraToTimed(x, y, 0.25)", "boolean array wc3mm_noFog", '"-nofog", true', '"-momap", true'):
    check(s in out, "contains: " + s)
check(out.count("call wc3mm_StartScan()") == 2, "v7.2 on-demand scan unchanged (2 call sites)")

# 2) LOF World RPG v0.74c2: main() khong goi InitBlizzard, co DetectGameStarted; 0 trung ten voi blizzard.j
def names(t):
    fn = set(re.findall(r"^\s*(?:constant\s+)?function\s+(\w+)\s+takes", t, re.M))
    gb = re.search(r"^globals\s*$(.*?)^endglobals", t, re.S | re.M)
    gl = set()
    if gb:
        for l in gb.group(1).split("\n"):
            l = l.split("//")[0].strip()
            m = re.match(r"(?:constant\s+)?\w+\s+(?:array\s+)?(\w+)", l)
            if m: gl.add(m.group(1))
    return fn, gl
bf, bg = names(out)
for lab, path in (("LOF WORLD RPG v0.74c2", LOF_J), ("The Sacrifice RPG", SAC_J)):
    if not os.path.isfile(path):
        check(False, "missing " + path); continue
    wj = open(path, encoding="utf-8", errors="replace").read()
    mf, mg = names(wj)
    coll = sorted((bf | bg) & (mf | mg))
    check(not coll, "%s: %d funcs + %d globals in war3map.j, 0 name collisions with blizzard.j (%s)" % (lab, len(mf), len(mg), coll[:8]))
    if lab.startswith("LOF"):
        mainb = re.search(r"^function main takes.*?^endfunction", wj, re.S | re.M).group(0)
        calls = [fn for fn, _ in b.BOOT_HOOKS if re.search(r"\bcall %s\(\)" % fn, mainb)]
        check("InitBlizzard" not in mainb and "DetectGameStarted" in calls, "LOF main(): no InitBlizzard(), calls hooks %s -> mod boots at DetectGameStarted" % calls)

if os.path.isdir(PKG): shutil.rmtree(PKG)
os.makedirs(PKG)
zv = zipfile.ZipFile(V82Z)
zv.extractall(PKG)
v82bj = zv.read("Scripts/blizzard.j").decode("utf-8")
open(PKG + "/Scripts/blizzard.j", "wb").write(out.encode("utf-8"))
# 3) .pld: mau MocKiem (con 'Agyv') + The Sacrifice RPG (map toi uu SLK -> 'Aloc')
db = P.db_from_map(MAP)
st = P.export_craft_pld(db, PKG + "/mau_ghep_do/wc3mm_craft.pld", "MocKiem_v1.7.2")
print("sample MocKiem .pld: %d recipes, %d items, carrier %s (%s), max line %d B, %d B" % (
    st["recipe_count"], st["item_count"], st["carrier"], st["carrier_reason"], st["max_line_bytes"], st["size_bytes"]))
check(st["carrier"] == "Agyv" and st["max_line_bytes"] <= 800, "MocKiem sample keeps 'Agyv'")
sac_car = P.detect_carrier(SAC_MAP)
check(sac_car[0] == "Asid", "The Sacrifice RPG (356154): -> carrier %s (%s)" % sac_car)
slk_s, tips_s, ov_s, secs_s = P.map_carrier_info(SAC_MAP)
ids_s = P.slk_ability_ids(slk_s)
check("Aloc" in ids_s and "Aloc" in secs_s and "Aloc" not in tips_s, "Sacrifice: 'Aloc' in AbilityData.slk but its [Aloc] section has NO Tip= (root cause of v8.3)")
check("Asid" in ids_s and "Asid" in tips_s and "Agyv" not in ids_s, "Sacrifice: 'Asid' in AbilityData.slk AND has Tip= (Sell Items)")
dbs = P.db_from_map(SAC_MAP)
os.makedirs(os.path.join(HERE, "work87"), exist_ok=True)
SAC_PY = os.path.join(HERE, "work87", "sacrifice_py.pld")
ss = P.export_craft_pld(dbs, SAC_PY)
check(open(SAC_PY, "rb").read() == open(SAC_FIXED, "rb").read(), "Sacrifice .pld: python export == exe v8.4 export (byte-identical)")
print("Sacrifice fixed .pld: %d recipes, %d items, carrier %s, max line %d B, %d B -> %s" % (
    ss["recipe_count"], ss["item_count"], ss["carrier"], ss["max_line_bytes"], ss["size_bytes"], SAC_FIXED))
check(ss["carrier"] == "Asid" and ss["recipe_count"] == 243, "Sacrifice .pld (python) with 'Asid', 243 recipes")
txs = open(SAC_FIXED, encoding="utf-8").read()
check("BlzSetAbilityTooltip('Asid', " in txs and "'Aloc'" not in txs and txs.count('call ExecuteFunc("wc3cg_Take")') == ss["record_count"], "Sacrifice .pld exported by exe v8.4 uses 'Asid' (%d records)" % ss["record_count"])
print("pjass blizzard.j:", pj(PKG + "/Scripts/blizzard.j"))
print("pjass MocKiem sample .pld:", pj(PKG + "/mau_ghep_do/wc3mm_craft.pld"))
print("pjass Sacrifice exe-v8.4 .pld:", pj(SAC_FIXED))
for pp in EXE_PLD:
    print("pjass exe-v8.4 %s:" % os.path.basename(pp), pj(pp))
    check("BlzSetAbilityTooltip('Agyv', " in open(pp, encoding="utf-8").read(), os.path.basename(pp) + " keeps 'Agyv'")
if os.path.isfile(SAC_USER):
    print("pjass Sacrifice USER .pld (old, 'Agyv'):", pj(SAC_USER))
if os.path.isfile(SAC_V831):
    print("pjass Sacrifice v8.3.1 .pld (old, 'Aloc'):", pj(SAC_V831))

f82 = {mm.group(1): mm.group(0) for mm in b.FUNC_RE.finditer(v82bj)}
added = sorted(set(fo) - set(f82)); removed = sorted(set(f82) - set(fo))
changed = sorted(k for k in f82 if k in fo and f82[k] != fo[k])
print("blizzard.j lines v8.6=%d v8.7=%d | funcs v8.6=%d v8.7=%d" % (len(v82bj.splitlines()), len(out.splitlines()), len(f82), len(fo)))
print("  added (%d): %s" % (len(added), ", ".join(added)))
print("  changed vs v8.6: %s | removed: %s" % (changed, removed))
check(set(removed) == {"wc3cg_PinLocItem", "wc3cg_PinLocate"}, "removed vs v8.6: only wc3cg_PinLocItem / wc3cg_PinLocate (pinned-card 'Tim')")
check(set(added) == {"wc3cg_PinRootMake", "wc3cg_PinRootHeal"}, "only expected functions added (wc3cg_PinRootMake / wc3cg_PinRootHeal)")
check(set(changed) <= {"wc3cg_PinLayout", "wc3cg_PinMoveTo", "wc3cg_PinView", "wc3cg_PinDraw", "wc3cg_PinReset", "wc3cg_OnClick", "wc3cg_BuildUI"}, "only expected pinned-HUD functions changed")
check(all(fo[k] == f82[k] for k in f82 if not k.startswith("wc3cg_")), "all non-wc3cg functions (F6 Balo + Ban do, F7, originals incl. InitBlizzard) identical to v8.6")
check(out.split("endglobals")[0].count("leaderboard wc3cg_pinLb = null") == 1 and "pcFind" not in out and "wc3cg_PinLocate" not in out and "act >= 430" not in out,
      "globals: +wc3cg_pinLb / pinLbF / pinWide; pinned 'Tim' (pcFind, act 430..432, PinLocate) fully removed")
ob = fo["wc3cg_BuildUI"]
check(ob.count('"Tìm", 0.556, y, 0.038, 0.024, 210 + k)') == 1 and "function wc3cg_FindAndPan" in out and "call wc3cg_FindAndPan(pid, wc3cg_Find(1, wc3cg_rowId[pid * 8 + act - 210]))" in fo["wc3cg_OnClick"],
      "F8 main window keeps its 6 'Tim' buttons (act 210..215 -> wc3cg_FindAndPan)")
check(ob.index("set wc3cg_pinLbF = wc3cg_PinRootMake(g)") < ob.index('"wc3cgPinPanel", wc3cg_pinLbF, "", 0)') and "BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)" in ob,
      "pin panel parent = own Leaderboard root (created in BuildUI 0.10s timer = all players in sync), GAME_UI fallback")
check("ConsoleUIBackdrop" not in out.replace("// ", "//").split("function wc3cg_PinRootMake")[1].split("endfunction")[0] and out.count("BlzFrameSetParent") == 0, "no ConsoleUIBackdrop (1.32+) / BlzFrameSetParent used")

dll = PKG + "/wc3_inv18/wc3_inv18.dll"
old_dll = zv.read("wc3_inv18/wc3_inv18.dll")
check(hashlib.sha256(old_dll).hexdigest().startswith("8c2670a7") and open(dll, "rb").read() == old_dll, "wc3_inv18.dll = v8.5 unchanged (8c2670a7..., same as v8.6)")
gd = subprocess.run(["git", "-C", MM, "diff", "26378d3", "--", "wc3_inv_dll/src/"], capture_output=True, text=True).stdout
check(gd == "", "dll source unchanged vs v8.5 (git 26378d3)")
csrc = open(DLLSRC, encoding="utf-8").read()
check(not re.search(r"\b(VK_V|0x56|'V')\b", csrc) and "ngme" not in csrc, "dll has no V key / Goblin Shop code")

bat = open(PKG + "/install_inv18.bat", "rb").read().decode("ascii")
bat = rep(bat, "echo   CAI DAT WC3 INV14 v8.6 - Kho phu + Balo F6 (Ban do) + Ghep Do F8 + Ghim keo-tha (1.31.1 x86)",
          "echo   CAI DAT WC3 INV14 v8.7 - Kho phu + Balo F6 (Ban do) + Ghep Do F8 + Ghim keo-tha toan man hinh (1.31.1 x86)")
open(PKG + "/install_inv18.bat", "wb").write(bat.encode("ascii"))
un = open(PKG + "/uninstall_inv18.bat", "rb").read().decode("ascii")
un = rep(un, "echo   GO CAI DAT WC3 INV14 v8.6 - Kho phu + Balo F6 (Ban do) + Ghep Do F8 + Ghim keo-tha", "echo   GO CAI DAT WC3 INV14 v8.7 - Kho phu + Balo F6 (Ban do) + Ghep Do F8 + Ghim keo-tha toan man hinh")
open(PKG + "/uninstall_inv18.bat", "wb").write(un.encode("ascii"))
hd = zv.read("HUONG_DAN_CAI_DAT.txt").decode("utf-8")
assert hd.startswith("THAY ĐỔI Ở BẢN v8.6")
head = open(os.path.join(HERE, "HUONG_DAN_v87_head.txt"), encoding="utf-8").read().rstrip("\n") + "\n\n"
open(PKG + "/HUONG_DAN_CAI_DAT.txt", "wb").write((head + hd).encode("utf-8"))

same = 0
for nm in zv.namelist():
    if nm.startswith(("UI/", "wc3_inv18/")):
        if zv.read(nm) == open(PKG + "/" + nm, "rb").read(): same += 1
        else: print("DIFF", nm); ok = False
print("UI/* + wc3_inv18/* (dll v8.5 + attach.exe) identical to v8.6: %d files (only blizzard.j + docs changed)" % same)
if not ok:
    sys.exit("BUILD FAILED")
if os.path.exists(ZIP): os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for info in zv.infolist():
        zf.write(os.path.join(PKG, info.filename), info.filename)
zt = zipfile.ZipFile(ZIP)
print("testzip:", zt.testzip(), "| entries:", len(zt.infolist()))
for i in zt.infolist():
    if not i.filename.endswith(".tga"): print("  %8d %s" % (i.file_size, i.filename))
print("zip", ZIP, os.path.getsize(ZIP), "sha256", sha(ZIP))
check(sha(V82Z) == v82_zip_sha_before, "v8.6 zip unchanged")
p = subprocess.run(["unzip", "-t", ZIP], capture_output=True, text=True)
print("unzip -t:", p.stdout.strip().splitlines()[-1])
check(p.returncode == 0 and "No errors detected" in p.stdout, "unzip -t clean")
print("dll", dll, os.path.getsize(dll), "sha256", sha(dll))
if not ok:
    sys.exit("BUILD FAILED")
print("ALL OK")
