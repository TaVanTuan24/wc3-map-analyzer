#!/usr/bin/env python3
"""v8.55 release build: bang tim do an F11 giao dien kieu Balo (luoi o item + cot chi tiet, re chuot = chi so item). JASS + banner. Dung: python3 build_v855.py"""
from pathlib import Path
import sys, tempfile, zipfile
import build_v831 as v831
from build_v823 import CHECKS, REPO, V7, SCRIPT, pjass, run

BASE = V7 / "WC3_Inv18_x86_v8.54.zip"
REVISION = "9b2a2f9"
VER = "v8.55"
PREV = "v8.54"

NOTE55 = ('THAY ĐỔI Ở BẢN v8.55\n'
 '- Bang tim do an (F11 / -timdo) lam lai giong Balo: cung khung, luoi 6 x 5 o item co icon, nut va chu giong Balo.\n'
 '- Re chuot vao o item: cot ben phai hien ten mon, nguon roi, khoang cach va mo ta / chi so cua item.\n'
 '- So nho tren o = khoang cach toi tam camera (1 = 128). O mo + x do = nguon da pha.\n'
 '- Bam o: camera bay toi nguon roi + ping minimap (chi tren may ban).\n\n')

def main():
    jass = REPO / v831.MODULES
    run(sys.executable, V7 / "check_layout_v80.py", jass / "wc3bp_backpack_ui.j")
    run(sys.executable, CHECKS / "check_layout_v87.py", jass / "wc3cg_craft_ui.j", jass / "wc3cg_globals.j")
    run(sys.executable, CHECKS / "check_layout_f7_v847.py", jass / "wc3mm_custom_ui.j")
    run(sys.executable, CHECKS / "check_layout_f5_v841.py", jass / "wc3qol_qol.j", jass / "wc3qol_globals.j")
    run(sys.executable, CHECKS / "check_layout_hi_v855.py", jass / "wc3hi_hidden_items.j")

    with zipfile.ZipFile(BASE) as archive:
        names = archive.namelist()
        if archive.testzip() is not None or len(set(names)) != len(names):
            raise ValueError("Invalid base archive")
        entries = {name: archive.read(name) for name in names}

    v831.REVISION = REVISION
    entries[SCRIPT] = v831.patch_script(entries[SCRIPT])

    with tempfile.TemporaryDirectory(prefix="v855-cc-", dir=V7) as cc:
        cc = Path(cc)
        run("i686-w64-mingw32-gcc", "-O2", "-w", "-c", v831.SRC / "miniz.c", "-o", cc / "miniz.o")
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "wc3_inv18.dll", v831.SRC / "wc3_inv18_standalone.c", v831.SRC / "wc3_dropscan.c",
            cc / "miniz.o", "-lversion", "-s")
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "version.dll", v831.SRC / "wc3_inv18_proxy.c", v831.SRC / "wc3_inv18_proxy.def",
            "-Wl,--enable-stdcall-fixup", "-s")
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "ClientSdk.dll", v831.SRC / "wc3_inv18_clientsdk_early.c", v831.SRC / "wc3_inv18_clientsdk_early.def", "-s")
        entries[v831.DLL] = (cc / "wc3_inv18.dll").read_bytes()
        entries[v831.PROXY] = (cc / "version.dll").read_bytes()
        entries["wc3_inv18/earlyhook/ClientSdk.dll"] = (cc / "ClientSdk.dll").read_bytes()

    dll = entries[v831.DLL]
    if f"wc3_inv18 {VER} ".encode() not in dll or "WC3INV18_RESIDENT".encode("utf-16-le") not in dll:
        raise ValueError("Missing DLL banner / resident mode")
    if b"[dropscan] method=" not in dll or b"bang tim do an" not in dll:
        raise ValueError("DLL v8.53 dropscan strings missing")
    if b"v8.54: sua nhay so mau khi re chuot" not in dll:
        raise ValueError("DLL v8.54 hover fix banner missing")
    if b"[sel] bao 6 ham lenh" not in dll:
        raise ValueError("DLL select-24 code missing")
    if f"WC3_Inv18 {VER} proxy".encode() not in entries[v831.PROXY]:
        raise ValueError("Missing proxy banner")

    for name in v831.BATS:
        data = (REPO / "wc3_inv_dll" / name).read_bytes()
        live = b"\n".join(l for l in data.split(b"\n") if not l.lower().startswith(b"rem "))
        if VER.encode() not in data or PREV.encode() in live:
            raise ValueError(f"{name}: version banner is not {VER}")
        entries[name] = data
    for name in ("install_earlyhook_inv18.bat", "uninstall_earlyhook_inv18.bat"):
        data = (REPO / "wc3_inv_dll" / name).read_bytes()
        if VER.encode() not in data:
            raise ValueError(f"{name}: version banner is not {VER}")
        entries[name] = data

    ini = [n for n in entries if n.lower().endswith("wc3_hotkeys.ini")]
    if len(ini) == 1:
        entries[ini[0]] = (REPO / "wc3_inv_dll" / "wc3_hotkeys.ini").read_bytes()

    guide = entries[v831.GUIDE].decode("utf-8-sig")
    if "v8.55" not in guide:
        note = NOTE55.replace("\n", "\r\n") if "\r\n" in guide else NOTE55
        bom = b"\xef\xbb\xbf" if entries[v831.GUIDE].startswith(b"\xef\xbb\xbf") else b""
        entries[v831.GUIDE] = bom + note.encode("utf-8") + guide.encode("utf-8")

    bj = entries[SCRIPT].decode("utf-8")
    for need in ("function wc3hi_MkSlot", "function wc3hi_RenderDetail", "BlzGetAbilityExtendedTooltip(raw, 0)", "WC3MM_InvHit\", wc3hi_panel"):
        if need not in bj:
            raise ValueError(f"Missing v8.55 Balo-style F11: {need}")
    for need in ("function wc3hi_Init", 'ExecuteFunc("wc3hi_Init")', "function wc3hi_ReadChunk", "7826000", "function wc3hi_Render"):
        if need not in bj:
            raise ValueError(f"Missing hidden-item finder: {need}")
    # BlzFrameSetLevel ban on NEW lines is enforced by v831.patch_script; base may use it.

    for stale in (v831.ATTACH, "Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat"):
        entries.pop(stale, None)

    for name, data in entries.items():
        if any(token in data.lower() or token in name.lower().encode() for token in v831.FORBIDDEN):
            raise ValueError(f"Test harness content in {name}")

    with tempfile.TemporaryDirectory(prefix="v855-", dir=V7) as temp:
        temp = Path(temp)
        package = temp / "pkg_v855"
        for name, data in entries.items():
            path = package / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        pjass(package / SCRIPT)
        full = temp / "WC3_Inv18_x86_v8.55.zip"
        update = temp / "WC3_Inv18_x86_v8.55_update.zip"
        v831.write_zip(full, entries)
        v831.write_zip(update, dict(entries))
        target = V7 / package.name
        target.mkdir(exist_ok=True)
        for name in entries:
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            (package / name).replace(path)
        full.replace(V7 / full.name)
        update.replace(V7 / update.name)
    print(f"ALL OK {V7 / full.name}")

if __name__ == "__main__":
    main()
