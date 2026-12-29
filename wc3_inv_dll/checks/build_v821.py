#!/usr/bin/env python3
# Build WC3_Inv18_x86_v8.21.zip: sua crash khi mo game bang Play_WC3_Inv18.bat (v8.20 tu tao tien trinh game bang
#   CreateProcess, game la tien trinh con cua launcher). v8.21 --launch nho Windows Explorer mo game
#   (IShellDispatch2::ShellExecute, du phong explorer.exe "<file>"), dung lai tham so shortcut .lnk cua nguoi dung.
#   wc3_inv18.dll + Scripts/blizzard.j lay NGUYEN tu goi v8.20 (khong bien dich lai). Nen = goi v8.20.
import hashlib, os, re, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
V7 = "/workspace/wc3_inv_dll/v7"
MM = "/workspace/wc3_tool_mod_menu"
D = MM + "/wc3_inv_dll"
V820Z = os.path.join(V7, "WC3_Inv18_x86_v8.20.zip")
PKG = os.path.join(V7, "pkg_v821")
ZIP = os.path.join(V7, "WC3_Inv18_x86_v8.21.zip")
ASRC = D + "/src/wc3_inv18_attach.c"
ok = True
nchecks = 0

def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def h(b): return hashlib.sha256(b).hexdigest()
def check(cond, label):
    global ok, nchecks
    nchecks += 1
    print("  [%s] %s" % ("OK" if cond else "FAIL", label))
    ok = ok and bool(cond)
def git_unchanged(path):
    return subprocess.run(["git", "-C", MM, "diff", "--quiet", "HEAD", "--", path]).returncode == 0

v820_sha_before = sha(V820Z)
z20 = zipfile.ZipFile(V820Z)
print("== base v8.20")
check(z20.testzip() is None, "v8.20 zip readable, CRC ok (%d entries)" % len(z20.infolist()))
check(git_unchanged("wc3_inv_dll/src/wc3_inv18_standalone.c"), "wc3_inv18_standalone.c unchanged vs v8.20 commit c9e3de2")
check(git_unchanged("modmenu_custom_ui/jass"), "JASS modules unchanged vs v8.20 commit c9e3de2")

print("== offsets")
p = subprocess.run([sys.executable, os.path.join(HERE, "verify_offsets_v819.py")], capture_output=True, text=True)
check(p.returncode == 0 and "verify_offsets_v819: PASS" in p.stdout and "[FAIL]" not in p.stdout, "verify_offsets_v819.py PASS (DLL unchanged, offsets unchanged)")

print("== attach source v8.21 (Explorer launch)")
asrc = open(ASRC, encoding="utf-8").read()
lm = asrc[asrc.find("static int launch_mode("):asrc.find("static int watch_mode(")]
wm = asrc[asrc.find("static int watch_mode("):]
check("manual_attach(dll_path)" in asrc and "launch_mode(dll_path)" in asrc and "watch_mode(dll_path)" in asrc, "attach: manual (no args) / --launch / --watch")
check("[v8.21 --launch]" in lm, "--launch banner v8.21")
check("CreateProcessW(NULL, cmd, NULL, NULL, FALSE, 0, NULL, x86dir, &si, &pi)" not in asrc, "--launch: v8.20 CreateProcessW of Warcraft III.exe (working dir x86) removed")
check("IShellDispatch2" in asrc and "SWC_DESKTOP" in asrc and "->ShellExecute(psd, bf, va, vd, vo, vs)" in asrc, "--launch: asks desktop Explorer via IShellDispatch2::ShellExecute")
check("ok = (hr == S_OK);" in asrc, "--launch: only S_OK counts as a confirmed shell start")
check("explorer_exe_open(f)" in lm and "explorer.exe" in asrc and asrc.count(chr(92) + chr(34)) >= 4 and "GetWindowsDirectoryW(win, MAX_PATH);" in asrc, "--launch fallback: explorer.exe from Windows directory, exe and file both quoted")
check("find_user_shortcut()" in lm and "parse_lnk_file(" in asrc and "same_path(L.target, g_exe)" in asrc, "--launch: reuses a .lnk that targets THIS install's x86\\Warcraft III.exe")
check("--shortcut" in lm and "same_path(X.target, g_exe)" in lm, "--launch: --shortcut <lnk> accepted only if it targets this install")
check("wc3_inv18_launch.lnk" in lm and "write_lnk(" in asrc, "--launch: command-line args stored in generated wc3_inv18_launch.lnk")
check("wcscpy(override_args, rest);" in lm and "wcslen(rest) >= 2048" in lm, "review fix: game arguments keep original quoting; over-long tail rejected")
check("override_args[0] && !open_file[0]" in lm, "review fix: generated shortcut failure does not start the game without the requested args")
check("n + 9 <= MAX_PATH" in asrc, "review fix: OneDrive\\\\Desktop path cannot overflow the MAX_PATH buffer")
check("acquire_start_lock();" in lm and lm.index("acquire_start_lock();") < lm.index("int nb = list_install_pids(before, MAX_PIDS)"), "review fix: start lock held around 'game running?' check + Explorer start (no double launch)")
check("WC3Inv18_LaunchStart" in asrc and "WAIT_ABANDONED" in asrc and "ReleaseMutex(g_mutex)" in asrc, "review fix: owned mutexes, abandoned mutex recovered")
check("watch_mode_active()" in lm and "wait_instance_mutex(L\"--launch\")" in lm and "goto watch_game;" in lm, "review fix: --launch does not leave a new game unwatched when another --launch watcher is exiting")
check("mark_watch_mode();" in wm and "wait_instance_mutex(L\"--watch\")" in wm and "return 0;" not in wm[:wm.find("for (;;)")], "review fix: --watch waits for the mutex instead of exiting (keeps watching later games)")
check(lm.count("FreeConsole();") == 2, "review fix: background --launch detaches from the .bat console on the adopt path too")
check("inject_dll(" not in lm and "poll_game(&g, marker_mtime(), dll_path)" in lm and "g.handled = marker_mtime();" in lm, "--launch: no injection at start; injects only on a NEW match marker")
pg = asrc[asrc.find("static void poll_game("):asrc.find("static int launch_mode(")]
check("m <= g->ctime || m <= g->handled" in pg and 'module_loaded(g->pid, L"wc3_inv18.dll", &found)' in pg, "marker must be newer than process + last handled marker; skip if DLL still loaded")
check("poll_game(&w[idx], m, dll_path)" in wm and "int n = list_wc3_pids(pids, MAX_PIDS);" in wm, "--watch: same marker rule, every Warcraft III.exe (x86) as v8.20")
check("SHGetKnownFolderPath(&FID_Docs" in asrc and "wc3inv18_match.pld" in asrc and "wc3_inv18_attach.log" in asrc, "marker in Documents\\Warcraft III\\CustomMapData; log wc3_inv18\\wc3_inv18_attach.log")

print("== bats / installer / docs")
files = {n: open(os.path.join(D, n), "rb").read() for n in ("Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat", "install_inv18.bat", "uninstall_inv18.bat", "wc3_hotkeys.ini", "HUONG_DAN_CAI_DAT.txt")}
play = files["Play_WC3_Inv18.bat"]
check(b"v8.21" in play and b"--launch %*" in play and b"wc3_inv18\\wc3_inv18_attach.exe" in play and play.count(b"\n") == play.count(b"\r\n"), "Play_WC3_Inv18.bat v8.21 runs attach --launch %* (CRLF)")
check(b"v8.21" in files["AutoAttach_WC3_Inv18.bat"] and b"--watch" in files["AutoAttach_WC3_Inv18.bat"], "AutoAttach_WC3_Inv18.bat v8.21 runs attach --watch")
check(b"v8.21" in files["install_inv18.bat"] and b"v8.20 -" not in files["install_inv18.bat"], "install_inv18.bat says v8.21")
check(b"wc3_inv18_launch.lnk" in files["uninstall_inv18.bat"] and b"v8.21" in files["uninstall_inv18.bat"], "uninstall_inv18.bat v8.21 removes generated wc3_inv18_launch.lnk")
ini = files["wc3_hotkeys.ini"]
check(ini.startswith(b"\xef\xbb\xbf") and b"v8.21" in ini.splitlines()[1] and ini.count(b"\n") == ini.count(b"\r\n"), "wc3_hotkeys.ini v8.21 header, UTF-8 BOM + CRLF")
check(files["HUONG_DAN_CAI_DAT.txt"].decode("utf-8").startswith("THAY ĐỔI Ở BẢN v8.21"), "HUONG_DAN starts with v8.21 section")

print("== package")
if os.path.isdir(PKG): shutil.rmtree(PKG)
z20.extractall(PKG)
for n, b in files.items():
    dst = os.path.join(PKG, "wc3_inv18", n) if n == "wc3_hotkeys.ini" else os.path.join(PKG, n)
    open(dst, "wb").write(b)
att = PKG + "/wc3_inv18/wc3_inv18_attach.exe"
cc = ["i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-static-libgcc", "-o", att, ASRC, "-lshell32", "-lole32", "-loleaut32", "-luuid", "-s"]
p = subprocess.run(cc, capture_output=True, text=True)
check(p.returncode == 0 and not (p.stdout + p.stderr).strip(), "gcc wc3_inv18_attach.exe (-O2 -Wall -Wextra) rc=%d, warnings: %s" % (p.returncode, (p.stdout + p.stderr).strip() or "none"))
fta = subprocess.run(["file", att], capture_output=True, text=True).stdout.strip()
check("PE32 executable" in fta and "Intel i386" in fta, "file attach: " + fta.split(": ", 1)[1])
sa = subprocess.run(["strings", att], capture_output=True, text=True).stdout + subprocess.run(["strings", "-el", att], capture_output=True, text=True).stdout
check("[v8.21 --launch]" in sa and "--watch" in sa and "explorer.exe" in sa and "WC3Inv18_LaunchStart" in sa, "attach exe contains v8.21 launch banner, explorer.exe fallback, start lock")
check(h(z20.read("wc3_inv18/wc3_inv18_attach.exe")) != sha(att), "attach exe differs from v8.20")
check(sha(PKG + "/wc3_inv18/wc3_inv18.dll") == h(z20.read("wc3_inv18/wc3_inv18.dll")), "wc3_inv18.dll identical to v8.20 (sha256 %s)" % sha(PKG + "/wc3_inv18/wc3_inv18.dll"))
check(sha(PKG + "/Scripts/blizzard.j") == h(z20.read("Scripts/blizzard.j")), "Scripts/blizzard.j identical to v8.20")
for nm in z20.namelist():
    if nm.startswith(("UI/", "mau_ghep_do/")):
        check(z20.read(nm) == open(os.path.join(PKG, nm), "rb").read(), "%s identical to v8.20" % nm)

print("== tests")
p = subprocess.run([sys.executable, "-m", "pytest", "-q", MM + "/tests/test_craft_pld.py"], capture_output=True, text=True, cwd=MM)
print("test_craft_pld.py:", (p.stdout.strip().splitlines() or ["?"])[-1])
check(p.returncode == 0, "tests/test_craft_pld.py 100% pass")

if not ok:
    sys.exit("BUILD FAILED")
names = list(z20.namelist())
if os.path.exists(ZIP): os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
    for nm in names:
        zf.write(os.path.join(PKG, nm), nm)
zt = zipfile.ZipFile(ZIP)
check(zt.testzip() is None and zt.namelist() == names, "zip entries = v8.20 entries, CRC ok")
for n in ("Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat", "install_inv18.bat", "uninstall_inv18.bat", "HUONG_DAN_CAI_DAT.txt"):
    check(zt.read(n) == files[n], "zip %s == repo" % n)
check(zt.read("wc3_inv18/wc3_hotkeys.ini") == ini, "zip wc3_hotkeys.ini == repo")
check(h(zt.read("wc3_inv18/wc3_inv18_attach.exe")) == sha(att), "zip attach exe == rebuilt attach exe")
check(zt.read("wc3_inv18/wc3_inv18.dll") == z20.read("wc3_inv18/wc3_inv18.dll") and zt.read("Scripts/blizzard.j") == z20.read("Scripts/blizzard.j"), "zip DLL + blizzard.j == v8.20")
check(sha(V820Z) == v820_sha_before, "v8.20 zip unchanged")
p = subprocess.run(["unzip", "-t", ZIP], capture_output=True, text=True)
print("unzip -t:", p.stdout.strip().splitlines()[-1])
check(p.returncode == 0 and "No errors detected" in p.stdout, "unzip -t clean")
print("zip", ZIP, os.path.getsize(ZIP), "sha256", sha(ZIP))
print("attach", os.path.getsize(att), "sha256", sha(att))
print("checks:", nchecks)
if not ok:
    sys.exit("BUILD FAILED")
print("ALL OK")
