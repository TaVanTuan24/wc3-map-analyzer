#!/usr/bin/env python3
"""v8.38 release build (v8.37 + fast build hardware-breakpoint fallback + diagnostics). Older doc:
v8.36 release build: goi v8.35 + module repo doi so voi 15d97ed (thu hoach x N cho moi toc, xay / nghien cuu / tao nhanh) + banner v8.36.

Thu hoach: DLL ghi Ahar +0x198/+0x19C/+0x1DC, Ahrl +0x19C/+0x1DC, Awha +0x1A8, Aegm/Abgm +0x94 = so cua map x N.
Nhanh: DLL thay ham he so toc do 0xFD94C0 (x100 cho cong trinh da dang ky cua nguoi choi bat -fast).

Dung: python3 build_v836.py
Tao /workspace/wc3_inv_dll/v7/WC3_Inv18_x86_v8.36.zip, ..._update.zip va thu muc pkg_v836.
"""
from pathlib import Path
import re
import sys
import tempfile
import zipfile

import build_v831 as v831
from build_v823 import CHECKS, REPO, V7, SCRIPT, pjass, run

BASE = V7 / "WC3_Inv18_x86_v8.37.zip"
REVISION = "49588f0"
VER = "v8.38"


# v8.35 bo han cong bu v8.34: ham va bien sau khong con trong repo -> go khoi ban da phat hanh + ban git cu truoc khi va
REMOVED_FUNCS = ()
REMOVED_GLOBALS = ()


def drop_removed(text, strict):
    for name in REMOVED_FUNCS:
        m = re.search(r"(?ms)^function %s takes.*?^endfunction\n" % name, text)
        if m:
            text = text[:m.start()] + text[m.end():].lstrip("\n")
        elif strict:
            raise ValueError(f"{name} not found in the shipped script")
    lines = text.split("\n")
    kept = [l for l in lines if l not in REMOVED_GLOBALS]
    if strict and len(lines) - len(kept) != len(REMOVED_GLOBALS):
        raise ValueError("v8.34 harvest globals not found in the shipped script")
    return "\n".join(kept)


def build_script(raw):
    v831.REVISION = REVISION
    newline = "\r\n" if b"\r\n" in raw else "\n"
    raw = drop_removed(raw.decode("utf-8").replace("\r\n", "\n"), True).replace("\n", newline).encode("utf-8")
    git = v831.git
    def git_without_removed(*args):
        out = git(*args)
        return drop_removed(out, False) if args and args[0] == "show" else out
    v831.git = git_without_removed
    try:
        s = v831.patch_script(raw)
    finally:
        v831.git = git
    if b"wc3mm_HvInit" not in s:
        raise ValueError("Harvest module code missing")
    return s


NOTE34 = ("THAY ĐỔI Ở BẢN v8.36\n"
          "- Thu hoạch x10 cho mọi tộc (thay số 100 cố định của v8.35): vàng / gỗ mỗi lượt, gỗ mỗi nhát chặt (1 -> 10, nên một lượt 100 gỗ nhanh như lượt 10 gỗ cũ), "
          "Wisp hút gỗ 5 -> 50 mỗi nhịp, mỏ vàng Entangled (Wisp) / Haunted (Acolyte) của bạn 10 -> 100 vàng mỗi nhịp. Mặc định x10, chỉ người chơi thật, máy (AI) giữ như map.\n"
          "  F7 > Tiện ích > \"Thu hoạch\" (bật / tắt, hiện số thợ / mỏ đang áp dụng; nút - / + đổi x1, x2, x5, x10, x20, x50, x100), hoặc gõ -harvest, -harvest 20, -harvest off.\n"
          "- Xây / nghiên cứu / tạo nhanh: nút mới ở F7 > Tiện ích (mặc định TẮT) hoặc gõ -fast / -fast on / -fast off. Khi BẬT, công trình của bạn xây, nâng cấp, nghiên cứu "
          "và huấn luyện nhanh gấp 100 lần (gần như tức thì); máy (AI) không bị ảnh hưởng. Giữ nguyên sau khi lưu / tải (F10).\n"
          "- Cả hai cần wc3_inv18.dll v8.36 (Warcraft III 1.31.1.12164). Chơi mạng: mọi máy trong trận phải cùng có DLL này, nếu không sẽ lệch (desync).\n\n")


NOTE38 = ("THAY ĐỔI Ở BẢN v8.38\n"
          "- Nút Xây / nghiên cứu / tạo nhanh (F7 > Tiện ích, -fast): trên một số máy Windows, game không cho sửa mã của chính nó (lỗi 998), nên v8.37 vẫn báo lỗi. "
          "v8.38 tự chuyển sang cách khác không cần sửa mã (điểm dừng phần cứng). File wc3_inv18.log sẽ ghi \"[fast] hooked (patch)\" hoặc \"[fast] hooked (hwbp)\" nếu chạy được; "
          "nếu vẫn lỗi, log ghi rõ lý do (dòng \"[fast] diag ...\" / \"[fast] hwbp ...\").\n"
          "- Nếu bật -fast mà game báo \"cần wc3_inv18.dll v8.38+ (xem wc3_inv18.log)\": gửi file Warcraft III\\x86\\wc3_inv18.log để kiểm tra.\n"
          "- Chơi mạng: mọi máy trong trận phải cùng dùng wc3_inv18.dll v8.38, nếu không sẽ lệch (desync).\n\n")


def main():
    jass = REPO / v831.MODULES
    run(sys.executable, V7 / "check_layout_v80.py", jass / "wc3bp_backpack_ui.j")
    run(sys.executable, CHECKS / "check_layout_v87.py", jass / "wc3cg_craft_ui.j", jass / "wc3cg_globals.j")
    run(sys.executable, CHECKS / "check_layout_f7_v836.py", jass / "wc3mm_custom_ui.j")
    run(sys.executable, CHECKS / "check_layout_f5_v836.py", jass / "wc3qol_qol.j", jass / "wc3qol_globals.j")

    with zipfile.ZipFile(BASE) as archive:
        names = archive.namelist()
        if archive.testzip() is not None or len(set(names)) != len(names):
            raise ValueError("Invalid v8.34 base archive")
        entries = {name: archive.read(name) for name in names}
    entries[SCRIPT] = build_script(entries[SCRIPT])

    with tempfile.TemporaryDirectory(prefix="v838-cc-", dir=V7) as cc:
        cc = Path(cc)
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "wc3_inv18.dll", v831.SRC / "wc3_inv18_standalone.c", "-lversion", "-s")
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "version.dll", v831.SRC / "wc3_inv18_proxy.c", v831.SRC / "wc3_inv18_proxy.def",
            "-Wl,--enable-stdcall-fixup", "-s")
        entries[v831.DLL] = (cc / "wc3_inv18.dll").read_bytes()
        entries[v831.PROXY] = (cc / "version.dll").read_bytes()
    if f"wc3_inv18 {VER} ".encode() not in entries[v831.DLL] or "WC3INV18_RESIDENT".encode("utf-16-le") not in entries[v831.DLL]:
        raise ValueError("Missing v8.36 DLL banner / resident mode")
    if b"[fast] hooked (hwbp)" not in entries[v831.DLL] or b".?AVCAbilityWispHarvest@@" not in entries[v831.DLL]:
        raise ValueError("DLL v8.36 harvest / fast build code missing")
    if b"[harvest] unit %08X" not in entries[v831.DLL] or b".?AVCAbilityHarvest@@" not in entries[v831.DLL] or b"[hvp]" in entries[v831.DLL]:
        raise ValueError("DLL harvest patch missing or research probe left in")
    if f"WC3_Inv18 {VER} proxy".encode() not in entries[v831.PROXY]:
        raise ValueError("Missing v8.36 proxy banner")
    for name in v831.BATS:
        data = (REPO / "wc3_inv_dll" / name).read_bytes()
        live = b"\n".join(l for l in data.split(b"\n") if not l.lower().startswith(b"rem "))
        if VER.encode() not in data or b"v8.37" in live:
            raise ValueError(f"{name}: version banner is not {VER}")
        entries[name] = data
    for name in ("install_inv18.bat", "install_autoload_inv18.bat"):
        if b'if defined V_FAIL (' not in entries[name]:
            raise ValueError(f"{name}: missing version.dll copy check")

    guide = entries[v831.GUIDE].decode("utf-8-sig")
    if "THAY ĐỔI Ở BẢN v8.38" not in guide:
        note = NOTE38.replace("\n", "\r\n") if "\r\n" in guide else NOTE38
        bom = b"\xef\xbb\xbf" if entries[v831.GUIDE].startswith(b"\xef\xbb\xbf") else b""
        entries[v831.GUIDE] = bom + note.encode("utf-8") + guide.encode("utf-8")

    bj = entries[SCRIPT].decode("utf-8")
    for need in ("function wc3mm_UpkInit", "function wc3mm_UpkApply", "function wc3mm_UpkRecalc", "function wc3mm_UpkReload",
                 "PLAYER_STATE_GOLD_UPKEEP_RATE, GREATER_THAN", "call wc3mm_UpkInit()", 'call ExecuteFunc("wc3mm_UpkReload")',
                 "elseif act == 675 then", "set wc3mm_utilUpkBtn = null", "boolean array wc3mm_upkOff",
                 "function wc3mm_HvSweep", "function wc3mm_HvApply", "function wc3mm_FastSet", "function wc3mm_FastApply", "UnitDropItemSlot(u, null, 7822010 + pid)", "elseif act == 679 then", "UnitDropItemSlot(u, null, 7820000 + n)", "function wc3mm_HvInit", "call wc3mm_HvInit()", "function wc3mm_CombatRender",
                 "call wc3mm_CombatRender(pid)", "set wc3mm_utilCdBtn = wc3qol_HkMkBtn", "elseif act == 676 then",
                 # v8.32 pieces must survive
                 "function udh_ScanUnits", "KEOQUAI_world", "function wc3bp_CcRestore", "function wc3mm_FreshStr",
                 "function wc3qol_HkBuildUI", "udh_SelectedUnit", "function KEOQUAI_Init", "function wc3sl_RehideBP"):
        if need not in bj:
            raise ValueError(f"Missing v8.36 piece: {need}")
    if "function wc3mm_HvTick" in bj or "wc3mm_HV_BASE" in bj:
        raise ValueError("v8.34 harvest top-up still present")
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
    # v8.32 da co 1 khoi wc3mm_SyncModalHud* giua wc3bp va wc3cg (co tu truoc); v8.34 khong duoc tach them khoi nao
    if blocks != ["udh", "KEOQUAI", "wc3mm", "wc3bp", "wc3mm", "wc3cg", "wc3uv", "wc3ac", "wc3qol"]:
        raise ValueError(f"Module prefix blocks changed: {blocks}")
    main_mm = order[order.index("wc3mm_B36Byte"):order.index("wc3mm_BootArm") + 1]
    for fn in ("wc3mm_UpkHuman", "wc3mm_UpkApply", "wc3mm_UpkSet", "wc3mm_UpkOnChat", "wc3mm_UpkInit", "wc3mm_UpkReload",
               "wc3mm_HvApply", "wc3mm_HvSweep", "wc3mm_HvSet", "wc3mm_FastApply", "wc3mm_FastSet", "wc3mm_FastOnChat", "wc3mm_FastKickAll", "wc3mm_HvStep", "wc3mm_HvOnChat", "wc3mm_HvInit", "wc3mm_CombatRender"):
        if fn not in main_mm:
            raise ValueError(f"{fn} is outside the main wc3mm block")

    for stale in (v831.ATTACH, "Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat"):
        entries.pop(stale, None)
    forbidden = v831.FORBIDDEN + (b"work832", b"work833", b"work834", b"work835", b"work836", b"work837", b"work838", b"hv_probe", b"[hvq]", b"u_mine", b"-uinfo", b"h_tick", b"-hwood")
    for name, data in entries.items():
        if any(token in data.lower() or token in name.lower().encode() for token in forbidden):
            raise ValueError(f"Test harness content in {name}")

    with tempfile.TemporaryDirectory(prefix="v838-", dir=V7) as temp:
        temp = Path(temp)
        package = temp / "pkg_v838"
        for name, data in entries.items():
            path = package / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        pjass(package / SCRIPT)
        pjass(package / "mau_ghep_do/wc3mm_craft.pld")
        run(sys.executable, "-m", "pytest", "-q", REPO / "tests/test_craft_pld.py")
        full = temp / "WC3_Inv18_x86_v8.38.zip"
        update = temp / "WC3_Inv18_x86_v8.38_update.zip"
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
