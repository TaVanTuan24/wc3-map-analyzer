#!/usr/bin/env python3
"""v8.33 release build: goi v8.32 + module repo doi so voi 80ac924 (Khong giam vang / No Upkeep) + banner DLL / proxy / installer v8.33.

Khong giam vang: game tinh lai PLAYER_STATE_GOLD_UPKEEP_RATE moi khi so linh doi; wc3mm_UpkInit dang ky su kien
player state "ti le > 0" cho moi nguoi choi that va dat lai 0 ngay (do tren 1.31.1.12164: 85/100 linh, Peasant mang ve 10 vang;
TAT -> 4 vang). Chu HUD "Low / High Upkeep" doi thanh "No Upkeep" cua game cho nguoi do.

Dung: python3 build_v833.py
Tao /workspace/wc3_inv_dll/v7/WC3_Inv18_x86_v8.33.zip, ..._update.zip va thu muc pkg_v833.
"""
from pathlib import Path
import re
import sys
import tempfile
import zipfile

import build_v831 as v831
from build_v823 import CHECKS, REPO, V7, SCRIPT, pjass, run

BASE = V7 / "WC3_Inv18_x86_v8.32.zip"
REVISION = "80ac924"
VER = "v8.33"


def build_script(raw):
    v831.REVISION = REVISION
    s = v831.patch_script(raw)
    if b"wc3mm_UpkInit" not in s:
        raise ValueError("No Upkeep module code missing")
    return s


NOTE33 = ("THAY ĐỔI Ở BẢN v8.33\n"
          "- Không giảm vàng (No Upkeep): đào vàng luôn nhận 100% dù có bao nhiêu lính (game gốc giảm còn 70% / 40% khi "
          "nhiều lính). Mặc định BẬT cho mọi người chơi thật, không áp dụng cho máy (AI). Thanh tài nguyên hiện \"No Upkeep\".\n"
          "  Bật / tắt: F7 > Tiện ích > \"Không giảm vàng\", hoặc gõ -noupkeep (-noupkeep on / -noupkeep off). Giữ nguyên sau khi lưu / tải game.\n\n")


def main():
    jass = REPO / v831.MODULES
    run(sys.executable, V7 / "check_layout_v80.py", jass / "wc3bp_backpack_ui.j")
    run(sys.executable, CHECKS / "check_layout_v87.py", jass / "wc3cg_craft_ui.j", jass / "wc3cg_globals.j")
    run(sys.executable, CHECKS / "check_layout_f7_v833.py", jass / "wc3mm_custom_ui.j")

    with zipfile.ZipFile(BASE) as archive:
        names = archive.namelist()
        if archive.testzip() is not None or len(set(names)) != len(names):
            raise ValueError("Invalid v8.32 base archive")
        entries = {name: archive.read(name) for name in names}
    entries[SCRIPT] = build_script(entries[SCRIPT])

    with tempfile.TemporaryDirectory(prefix="v833-cc-", dir=V7) as cc:
        cc = Path(cc)
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "wc3_inv18.dll", v831.SRC / "wc3_inv18_standalone.c", "-lversion", "-s")
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "version.dll", v831.SRC / "wc3_inv18_proxy.c", v831.SRC / "wc3_inv18_proxy.def",
            "-Wl,--enable-stdcall-fixup", "-s")
        entries[v831.DLL] = (cc / "wc3_inv18.dll").read_bytes()
        entries[v831.PROXY] = (cc / "version.dll").read_bytes()
    if f"wc3_inv18 {VER} ".encode() not in entries[v831.DLL] or "WC3INV18_RESIDENT".encode("utf-16-le") not in entries[v831.DLL]:
        raise ValueError("Missing v8.33 DLL banner / resident mode")
    if f"WC3_Inv18 {VER} proxy".encode() not in entries[v831.PROXY]:
        raise ValueError("Missing v8.33 proxy banner")
    for name in v831.BATS:
        data = (REPO / "wc3_inv_dll" / name).read_bytes()
        live = b"\n".join(l for l in data.split(b"\n") if not l.lower().startswith(b"rem "))
        if VER.encode() not in data or b"v8.32" in live:
            raise ValueError(f"{name}: version banner is not {VER}")
        entries[name] = data
    for name in ("install_inv18.bat", "install_autoload_inv18.bat"):
        if b'if defined V_FAIL (' not in entries[name]:
            raise ValueError(f"{name}: missing version.dll copy check")

    guide = entries[v831.GUIDE].decode("utf-8-sig")
    if "THAY ĐỔI Ở BẢN v8.33" not in guide:
        note = NOTE33.replace("\n", "\r\n") if "\r\n" in guide else NOTE33
        bom = b"\xef\xbb\xbf" if entries[v831.GUIDE].startswith(b"\xef\xbb\xbf") else b""
        entries[v831.GUIDE] = bom + note.encode("utf-8") + guide.encode("utf-8")

    bj = entries[SCRIPT].decode("utf-8")
    for need in ("function wc3mm_UpkInit", "function wc3mm_UpkApply", "function wc3mm_UpkRecalc", "function wc3mm_UpkReload",
                 "PLAYER_STATE_GOLD_UPKEEP_RATE, GREATER_THAN", "call wc3mm_UpkInit()", 'call ExecuteFunc("wc3mm_UpkReload")',
                 "elseif act == 675 then", "set wc3mm_utilUpkBtn = null", "boolean array wc3mm_upkOff",
                 # v8.32 pieces must survive
                 "function udh_ScanUnits", "KEOQUAI_world", "function wc3bp_CcRestore", "function wc3mm_FreshStr",
                 "function wc3qol_HkBuildUI", "udh_SelectedUnit", "function KEOQUAI_Init", "function wc3sl_RehideBP"):
        if need not in bj:
            raise ValueError(f"Missing v8.33 piece: {need}")
    code = re.sub(r"(?m)//.*$", "", bj)
    if re.search(r"\bBlzFrameSetLevel\s*\(", code):
        raise ValueError("Unexpected BlzFrameSetLevel call")
    # chuoi JASS >= 1024 byte lam hong file save F10 (v8.32)
    longest = max((len(m.group(0).encode("utf-8")) for m in re.finditer(r'"(?:[^"\\\n]|\\.)*"', code)), default=0)
    if longest >= 1000:
        raise ValueError(f"JASS string literal too long: {longest} bytes")
    order = [m[1] for m in re.finditer(r"(?m)^function (\w+) takes", bj)]
    def mod(name):
        m = re.match(r"(wc3(?:mm|bp|cg|uv|ac|qol|sl)|udh|KEOQUAI)_", name)
        return m[1] if m else None
    blocks = []
    for name in order:
        m = mod(name)
        if m and m != "wc3sl" and (not blocks or blocks[-1] != m):
            blocks.append(m)
    dup = sorted({m for m in blocks if blocks.count(m) > 1})
    print(f"module blocks: {blocks} (split: {dup or 'none'}); longest string literal {longest} bytes")
    # v8.32 da co 1 khoi wc3mm_SyncModalHud* giua wc3bp va wc3cg (co tu truoc); v8.33 khong duoc tach them khoi nao
    if blocks != ["udh", "KEOQUAI", "wc3mm", "wc3bp", "wc3mm", "wc3cg", "wc3uv", "wc3ac", "wc3qol"]:
        raise ValueError(f"Module prefix blocks changed: {blocks}")
    main_mm = order[order.index("wc3mm_B36Byte"):order.index("wc3mm_BootArm") + 1]
    for fn in ("wc3mm_UpkHuman", "wc3mm_UpkApply", "wc3mm_UpkSet", "wc3mm_UpkOnChat", "wc3mm_UpkInit", "wc3mm_UpkReload"):
        if fn not in main_mm:
            raise ValueError(f"{fn} is outside the main wc3mm block")

    for stale in (v831.ATTACH, "Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat"):
        entries.pop(stale, None)
    forbidden = v831.FORBIDDEN + (b"work832", b"work833", b"u_mine", b"-uinfo")
    for name, data in entries.items():
        if any(token in data.lower() or token in name.lower().encode() for token in forbidden):
            raise ValueError(f"Test harness content in {name}")

    with tempfile.TemporaryDirectory(prefix="v833-", dir=V7) as temp:
        temp = Path(temp)
        package = temp / "pkg_v833"
        for name, data in entries.items():
            path = package / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        pjass(package / SCRIPT)
        pjass(package / "mau_ghep_do/wc3mm_craft.pld")
        run(sys.executable, "-m", "pytest", "-q", REPO / "tests/test_craft_pld.py")
        full = temp / "WC3_Inv18_x86_v8.33.zip"
        update = temp / "WC3_Inv18_x86_v8.33_update.zip"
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
    print(f"ALL OK {V7 / full.name} and {V7 / update.name}")


if __name__ == "__main__":
    main()
