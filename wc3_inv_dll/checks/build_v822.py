#!/usr/bin/env python3
# Build WC3_Inv18_x86_v8.22.zip: kho phu cong chi so cho map RPG (hook thu 13 UnitRemoveAbility, ghi lai / phat lai bonus
#   trigger bo do khi chuyen do sang o phu, sua boolean AL / toc do danh / AIrm / RTTI / giap / ability trung) + Balo hien
#   "Gia ban: N vang" (cau noi DLL 7810 = CItem::GetPawnGold). Nen = goi v8.21. wc3_inv18_attach.exe lay NGUYEN tu v8.21.
#   wc3_inv18.dll bien dich lai tu src; Scripts/blizzard.j ghep lai tu blizzard.j v8.21 + module JASS wc3bp_* da sua.
#   Khong dua harness thu (blizzard_test822.j, mk_test822.py) vao goi.
import hashlib, os, re, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
V7 = "/workspace/wc3_inv_dll/v7"
MM = "/workspace/wc3_tool_mod_menu"
sys.path.insert(0, MM + "/modmenu_custom_ui"); sys.path.insert(0, MM)
import build_package as b
D = MM + "/wc3_inv_dll"
V821Z = os.path.join(V7, "WC3_Inv18_x86_v8.21.zip")
PKG = os.path.join(V7, "pkg_v822")
WORK = os.path.join(V7, "work822b")
LIVEBJ = os.path.join(V7, "work822", "blizzard_v822.j")
ZIP = os.path.join(V7, "WC3_Inv18_x86_v8.22.zip")
JD = MM + "/modmenu_custom_ui/jass/"
DLLSRC = D + "/src/wc3_inv18_standalone.c"
STRICT = ["+shadow", "+rb", "+filter", "+checklongnames", "+checknumberliterals", "+checkstringlength"]
PD = MM + "/wc3tr/data"
ok = True
nchecks = 0

def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def h(x): return hashlib.sha256(x).hexdigest()
def check(cond, label):
    global ok, nchecks
    nchecks += 1
    print("  [%s] %s" % ("OK" if cond else "FAIL", label))
    ok = ok and bool(cond)
def run(args): return subprocess.run([sys.executable] + args, capture_output=True, text=True)
def pj(path):
    global ok
    res = []
    for fl, lab in ((STRICT, "strict"), ([], "default")):
        p = subprocess.run([PD + "/pjass", PD + "/common_1311.j"] + fl + [path], capture_output=True)
        txt = (p.stdout + p.stderr).decode("utf-8", "replace")
        bad = [l for l in txt.splitlines() if l.strip() and not l.startswith("Parse successful")]
        res.append("%s rc=%d%s" % (lab, p.returncode, (" " + " / ".join(bad[:8])) if bad else ""))
        ok = ok and p.returncode == 0 and not bad
    return ", ".join(res)
def head_src(f):
    return subprocess.run(["git", "-C", MM, "show", "HEAD:modmenu_custom_ui/jass/%s.j" % f], capture_output=True, text=True, encoding="utf-8").stdout
def has_harness(name, data):
    for marker in ("wc3test822", "-t "):
        if marker in name or marker.encode("utf-8") in data or marker.encode("utf-16le") in data:
            return True
    return False

os.makedirs(WORK, exist_ok=True)
v821_sha_before = sha(V821Z)
z21 = zipfile.ZipFile(V821Z)
print("== base v8.21")
check(z21.testzip() is None, "v8.21 zip readable, CRC ok (%d entries)" % len(z21.infolist()))

print("== offsets")
p = run([os.path.join(HERE, "verify_offsets_v819.py")]); print(p.stdout.rstrip()[-600:])
check(p.returncode == 0 and "verify_offsets_v819: PASS" in p.stdout and "[FAIL]" not in p.stdout and p.stdout.count("CGameUI decode:") == 2, "verify_offsets_v819.py PASS (every AOBDEF incl. PawnGold matches exactly once + CGameUI decode on 12164 / 12173)")
check(p.stdout.count("[OK] PawnGold") == 2, "AOBDEF PawnGold (CItem::GetPawnGold) matches once on both dumps")

print("== layout + tests")
p = run([os.path.join(V7, "check_layout_v80.py"), JD + "wc3bp_backpack_ui.j"]); print(p.stdout.strip()[-200:])
check(p.returncode == 0, "Balo window layout: 0 overlaps")
p = run([os.path.join(HERE, "check_layout_v87.py"), JD + "wc3cg_craft_ui.j", JD + "wc3cg_globals.j"]); print(p.stdout.strip()[-200:])
check(p.returncode == 0, "F8 + pinned HUD layout (v8.7): 0 overlaps")
p = run([os.path.join(HERE, "check_layout_f7_v813.py"), JD + "wc3mm_custom_ui.j"]); print(p.stdout.strip()[-300:])
check(p.returncode == 0, "F7 Tien ich layout: 0 overlaps, inside panel")
p = subprocess.run([sys.executable, "-m", "pytest", "-q", MM + "/tests/test_craft_pld.py"], capture_output=True, text=True, cwd=MM)
print("test_craft_pld.py:", (p.stdout.strip().splitlines() or ["?"])[-1])
check(p.returncode == 0, "tests/test_craft_pld.py 100% pass")

print("== assemble blizzard.j")
basebj = z21.read("Scripts/blizzard.j").decode("utf-8")
out = basebj
ALL = ["wc3ac_autocast", "wc3ac_globals", "wc3bp_backpack_ui", "wc3bp_globals", "wc3cg_craft_ui", "wc3cg_globals",
       "wc3mm_custom_ui", "wc3mm_globals", "wc3qol_globals", "wc3qol_qol", "wc3uv_globals", "wc3uv_unit_vault"]
changed_mods = []
for f in ALL:
    old = head_src(f).strip("\n")
    new = open(JD + f + ".j", encoding="utf-8").read().strip("\n")
    if new == old:
        continue
    changed_mods.append(f)
    if out.count(old) != 1:
        ol, nl = old.split("\n"), new.split("\n"); k = 0
        while k < min(len(ol), len(nl)) - 1 and ol[-1 - k] == nl[-1 - k]: k += 1
        old, new = "\n".join(ol[:len(ol) - k]), "\n".join(nl[:len(nl) - k])
        print("  (module %s: unchanged tail of %d lines kept as built)" % (f, k))
    check(old and out.count(old) == 1, "v8.21 module %s found exactly once in v8.21 blizzard.j" % f)
    out = out.replace(old, new, 1)
check(changed_mods == ["wc3bp_backpack_ui", "wc3bp_globals"], "v8.22: only wc3bp_backpack_ui + wc3bp_globals changed vs v8.21 (got %s)" % changed_mods)
fo = {m.group(1): m.group(0) for m in b.FUNC_RE.finditer(out)}
f21 = {m.group(1): m.group(0) for m in b.FUNC_RE.finditer(basebj)}
added = sorted(set(fo) - set(f21)); removed = sorted(set(f21) - set(fo))
changed = sorted(k for k in f21 if k in fo and f21[k] != fo[k])
print("  added: %s | removed: %s | changed: %s" % (added, removed, changed))
check(added == ["wc3bp_Price"], "v8.22: exactly one new function wc3bp_Price")
check(not removed, "no function removed")
check(set(changed) == {"wc3bp_Render", "wc3bp_SellEnd", "wc3bp_SellBegin", "wc3bp_Init"}, "v8.22: only wc3bp_Render / SellEnd / SellBegin / Init changed (got %s)" % changed)
check(all(fo[k] == f21[k] for k in f21 if not k.startswith("wc3bp_")), "every non-wc3bp function identical to v8.21")
pr = fo.get("wc3bp_Price", "")
check("call UnitDropItemSlot(null, it, 7810)" in pr and "set v = UnitInventorySize(null)" in pr, "wc3bp_Price asks DLL bridge 7810")
rd = fo["wc3bp_Render"]
check("if IsItemPawnable(d) then" in rd and '"|cffffd700Giá bán: " + I2S(pr) + " vàng|r|n"' in rd, "Balo detail shows 'Giá bán: N vàng' for pawnable items")
check("hashtable wc3bp_ph = null" in out and "wc3bp_" in [l for l in out.splitlines() if "v8.22" in l][0], "price cache globals present and tagged wc3bp_ (reinject-safe)")
live = open(LIVEBJ, encoding="utf-8").read()
dl = [l for l in zip(live.splitlines(), out.splitlines()) if l[0] != l[1]]
check(len(live.splitlines()) == len(out.splitlines()) and len(dl) == 1 and dl[0][1] == dl[0][0].replace("// v8.22: gia ban", "// v8.22 wc3bp_: gia ban"),
      "built blizzard.j = live-tested work822/blizzard_v822.j except the one globals comment tagged 'wc3bp_' (reinject idempotence)")
check(len(re.findall(r"^\s*call\s+BlzFrameSetLevel", out, re.M)) == 0 and "OSKEY_F6" not in out, "no BlzFrameSetLevel, no OSKEY_F6")

print("== DLL source")
csrc = open(DLLSRC, encoding="utf-8").read()
enum = csrc[csrc.index("  N_UnitInventorySize, N_UnitItemInSlot"):csrc.index("  N_HOOKS_END,")]
names = [n.strip().split()[0] for n in re.sub(r"/\*.*?\*/", "", enum, flags=re.S).replace("\n", " ").split(",") if n.strip()]
check(len(names) == 13 and names[-1] == "N_UnitRemoveAbility", "13 hooked natives, 13th = UnitRemoveAbility (%d)" % len(names))
hk = csrc[csrc.index("static void *HOOKS[N_HOOKS_END] = {"):]; hk = hk[:hk.index("};")]
check(hk.count("(void*)h_") == 13 and "(void*)h_UnitRemoveAbility" in hk, "HOOKS[] has 13 entries incl. h_UnitRemoveAbility")
check(csrc.startswith("// wc3_inv18 v8.22 ") and 'L("wc3_inv18 v8.22 ' in csrc and "v8.20 " not in csrc.splitlines()[0], "DLL version strings say v8.22")
check("if (!u && it && s == 7810)" in csrc and 'AOBDEF("PawnGold"' in csrc, "bridge 7810 returns CItem::GetPawnGold")
for sym in ("cap_set_active", "cap_release", "x86 boolean natives return in AL"):
    check(sym in csrc, "DLL contains %s" % sym)

print("== bats / installer / docs")
files = {n: open(os.path.join(D, n), "rb").read() for n in ("Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat", "install_inv18.bat", "uninstall_inv18.bat", "wc3_hotkeys.ini", "HUONG_DAN_CAI_DAT.txt")}
check(b"v8.22" in files["Play_WC3_Inv18.bat"] and b"--launch %*" in files["Play_WC3_Inv18.bat"] and files["Play_WC3_Inv18.bat"].count(b"\n") == files["Play_WC3_Inv18.bat"].count(b"\r\n"), "Play_WC3_Inv18.bat v8.22 (CRLF)")
check(b"v8.22" in files["AutoAttach_WC3_Inv18.bat"] and b"--watch" in files["AutoAttach_WC3_Inv18.bat"], "AutoAttach_WC3_Inv18.bat v8.22")
check(b"v8.22" in files["install_inv18.bat"] and b"v8.21 -" not in files["install_inv18.bat"], "install_inv18.bat says v8.22")
check(b"v8.22" in files["uninstall_inv18.bat"] and b"wc3_inv18_launch.lnk" in files["uninstall_inv18.bat"], "uninstall_inv18.bat v8.22")
ini = files["wc3_hotkeys.ini"]
check(ini.startswith(b"\xef\xbb\xbf") and b"v8.22" in ini.splitlines()[1] and ini.count(b"\n") == ini.count(b"\r\n"), "wc3_hotkeys.ini v8.22 header, UTF-8 BOM + CRLF")
check(files["HUONG_DAN_CAI_DAT.txt"].decode("utf-8").startswith("THAY ĐỔI Ở BẢN v8.22") and b"THAY \xc4\x90\xe1\xbb\x94I \xe1\xbb\x9e B\xe1\xba\xa2N v8.21" in files["HUONG_DAN_CAI_DAT.txt"], "HUONG_DAN starts with v8.22 changelog, keeps v8.21 section")
for n in files:
    src21 = z21.read("wc3_inv18/" + n if n == "wc3_hotkeys.ini" else n)
    if n != "HUONG_DAN_CAI_DAT.txt":
        check(files[n].replace(b"v8.22", b"v8.21") == src21 or n == "uninstall_inv18.bat" and files[n].replace(b"WC3 INV14 v8.22", b"WC3 INV14 v8.21") == src21, "%s = v8.21 except version label" % n)

print("== package")
if os.path.isdir(PKG): shutil.rmtree(PKG)
z21.extractall(PKG)
for n, data in files.items():
    dst = os.path.join(PKG, "wc3_inv18", n) if n == "wc3_hotkeys.ini" else os.path.join(PKG, n)
    open(dst, "wb").write(data)
open(PKG + "/Scripts/blizzard.j", "wb").write(out.encode("utf-8"))
print("pjass blizzard.j:", pj(PKG + "/Scripts/blizzard.j"))
print("pjass MocKiem sample .pld:", pj(PKG + "/mau_ghep_do/wc3mm_craft.pld"))
att = PKG + "/wc3_inv18/wc3_inv18_attach.exe"
check(sha(att) == h(z21.read("wc3_inv18/wc3_inv18_attach.exe")), "attach exe byte-identical to v8.21 (sha256 %s)" % sha(att))
dll = PKG + "/wc3_inv18/wc3_inv18.dll"
cc = ["i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-shared", "-static-libgcc", "-o", dll, DLLSRC, "-lversion", "-s"]
p = subprocess.run(cc, capture_output=True, text=True)
check(p.returncode == 0 and not (p.stdout + p.stderr).strip(), "gcc wc3_inv18.dll (-O2 -Wall -Wextra -shared -static-libgcc -lversion -s) rc=%d, warnings: %s" % (p.returncode, (p.stdout + p.stderr).strip() or "none"))
ft = subprocess.run(["file", dll], capture_output=True, text=True).stdout.strip()
check("PE32 executable" in ft and "(DLL)" in ft and "Intel i386" in ft, "file: " + ft.split(": ", 1)[1])
sd = subprocess.run(["strings", dll], capture_output=True, text=True).stdout
check("wc3_inv18 v8.22 " in sd and "wc3_inv18 v8.20 " not in sd, "DLL binary carries v8.22 banner")
check(sha(dll) != h(z21.read("wc3_inv18/wc3_inv18.dll")), "DLL differs from v8.21")
for nm in z21.namelist():
    if nm.startswith(("UI/", "mau_ghep_do/")):
        check(z21.read(nm) == open(os.path.join(PKG, nm), "rb").read(), "%s identical to v8.21" % nm)

names_ = list(z21.namelist())
check(not any(has_harness(n, open(os.path.join(PKG, n), "rb").read()) for n in names_), "package output has no test harness strings")
if not ok:
    sys.exit("BUILD FAILED")
names_ = list(z21.namelist())
if os.path.exists(ZIP): os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for nm in names_:
        zf.write(os.path.join(PKG, nm), nm)
zt = zipfile.ZipFile(ZIP)
check(zt.testzip() is None and zt.namelist() == names_, "zip entries = v8.21 entries, CRC ok")
check(not any(re.search(r"test822|mk_test|work822", n) for n in zt.namelist()), "no test harness in zip")
check(not any(has_harness(n, zt.read(n)) for n in zt.namelist()), "zip has no test harness strings")
for n in ("Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat", "install_inv18.bat", "uninstall_inv18.bat", "HUONG_DAN_CAI_DAT.txt"):
    check(zt.read(n) == files[n], "zip %s == repo" % n)
check(zt.read("wc3_inv18/wc3_hotkeys.ini") == ini, "zip wc3_hotkeys.ini == repo")
check(zt.read("wc3_inv18/wc3_inv18_attach.exe") == z21.read("wc3_inv18/wc3_inv18_attach.exe"), "zip attach exe == v8.21 attach exe")
check(zt.read("Scripts/blizzard.j").decode("utf-8") == out, "zip blizzard.j == built text")
check(sha(dll) == h(zt.read("wc3_inv18/wc3_inv18.dll")), "zip dll == rebuilt dll")
check(sha(V821Z) == v821_sha_before, "v8.21 zip unchanged")
p = subprocess.run(["unzip", "-t", ZIP], capture_output=True, text=True)
print("unzip -t:", p.stdout.strip().splitlines()[-1])
check(p.returncode == 0 and "No errors detected" in p.stdout, "unzip -t clean")
print("zip", ZIP, os.path.getsize(ZIP), "sha256", sha(ZIP))
print("dll", os.path.getsize(dll), "sha256", sha(dll))
print("attach", os.path.getsize(att), "sha256", sha(att))
print("checks:", nchecks)
if not ok:
    sys.exit("BUILD FAILED")
print("ALL OK")
