#!/usr/bin/env python3
"""Build v8.29 against the exact v8.28 release (backpack sort / destroy mode / quick pickup, F5 hotkey editor). History: v8.27 against v8.26: early match marker + fallback hold (JASS), resident mode in
wc3_inv18.dll, optional x86\\version.dll autoload proxy (wc3_inv18/autoload/version.dll + install/uninstall scripts)."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

from build_v823 import CHECKS, REPO, V7, SCRIPT, pjass, run

BASE = V7 / "WC3_Inv18_x86_v8.28.zip"
REVISION = "4950dd6"
MODULES = Path("modmenu_custom_ui/jass")
ATTACH = "wc3_inv18/wc3_inv18_attach.exe"
GUIDE = "HUONG_DAN_CAI_DAT.txt"
BOOT = "wc3mm_BootOnce"
BOOT_CALL = '    call ExecuteFunc("wc3sl_Init")\n'
BOOT_EXTRA = "".join(f'    call ExecuteFunc("wc3{module}_Init")\n'
                     for module in ("uv", "ac", "qol"))
FUNCTION = re.compile(r"^function (\w+) takes [^\n]+\n.*?^endfunction$", re.M | re.S)
FORBIDDEN = (b"stk_", b"stk ready", b"work824", b"work825", b"work826", b"work827", b"work828", b"work829")
DLL = "wc3_inv18/wc3_inv18.dll"
PROXY = "wc3_inv18/autoload/version.dll"
BATS = ("install_inv18.bat", "uninstall_inv18.bat", "install_autoload_inv18.bat", "uninstall_autoload_inv18.bat")
SRC = REPO / "wc3_inv_dll/src"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO).decode("utf-8")


def replace_once(source, old, new, label):
    if source.count(old) != 1:
        raise ValueError(f"Expected exactly one v8.26 match for {label}")
    return source.replace(old, new, 1)


def functions(sources):
    result = {}
    for source in sources:
        for match in FUNCTION.finditer(source):
            name = match[1]
            if name in result:
                raise ValueError(f"Duplicate module function {name}")
            result[name] = match[0]
    return result


def patch_script(raw):
    newline = "\r\n" if b"\r\n" in raw else "\n"
    script = raw.decode("utf-8").replace("\r\n", "\n")
    if "\r" in script or raw.count(b"\n") != raw.count(newline.encode()):
        raise ValueError("Unexpected mixed JASS line endings")

    old_paths = [Path(path) for path in git(
        "ls-tree", "-r", "--name-only", REVISION, str(MODULES)).splitlines()
                 if path.endswith(".j")]
    old_sources = {path: git("show", f"{REVISION}:{path}") for path in old_paths}
    new_sources = {path.relative_to(REPO): path.read_text(encoding="utf-8")
                   for path in sorted((REPO / MODULES).glob("*.j"))}
    old = functions(old_sources.values())
    new = functions(new_sources.values())
    if old.keys() - new.keys():
        raise ValueError(f"Removed module functions: {sorted(old.keys() - new.keys())}")

    for name, before in old.items():
        after = new[name]
        if before == after:
            continue
        if name == BOOT:
            if after != before.removesuffix("endfunction") + BOOT_CALL + "endfunction":
                raise ValueError("Unexpected repo BootOnce change")
            before = before.removesuffix("endfunction") + BOOT_EXTRA + "endfunction"
            after = before.removesuffix("endfunction") + BOOT_CALL + "endfunction"
        script = replace_once(script, before, after, name)

    shipped_boot = functions([script])[BOOT]
    if not shipped_boot.endswith(BOOT_CALL + "endfunction"):
        raise ValueError("Missing save/load initialization")
    # v8.26: a new function goes right before the next already-shipped function of its own module (it may call
    # functions defined earlier in that module); new functions with no shipped successor go before BootOnce.
    tail = []
    for source in new_sources.values():
        pending = []
        for match in FUNCTION.finditer(source):
            name = match[1]
            if name not in old:
                pending.append(new[name])
                continue
            if pending:
                anchor_fn = functions([script])[name]
                script = replace_once(script, anchor_fn, "\n\n".join([*pending, anchor_fn]), name)
                pending = []
        tail.extend(pending)
    if tail:
        shipped_boot = functions([script])[BOOT]
        script = replace_once(script, shipped_boot, "\n\n".join([*tail, shipped_boot]), BOOT)

    globals_added = []
    for path, source in new_sources.items():
        if not path.name.endswith("_globals.j"):
            continue
        previous = old_sources.get(path, "").splitlines()
        current = source.splitlines()
        if [line for line in current if line in previous] != previous:
            raise ValueError(f"Changed or removed existing globals in {path}")
        globals_added.extend(line for line in current if line.strip() and line not in previous)
    end = script.index("\nendglobals")
    anchor = "    boolean wc3mm_custom = false\n"
    script = replace_once(script[:end], anchor, anchor + "\n".join(globals_added) + "\n",
                          "wc3mm globals anchor") + script[end:]

    code = re.sub(r"(?m)//.*$", "", script)
    if re.search(r"\bBlzFrameSetLevel\s*\(", code):
        raise ValueError("Unexpected BlzFrameSetLevel call")
    return script.replace("\n", newline).encode("utf-8")


def write_zip(path, entries):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    with zipfile.ZipFile(path) as archive:
        if (archive.testzip() is not None or archive.namelist() != list(entries)
                or any(archive.read(name) != data for name, data in entries.items())):
            raise ValueError(f"Verification failed for {path.name}")


def main():
    jass = REPO / MODULES
    run(sys.executable, V7 / "check_layout_v80.py", jass / "wc3bp_backpack_ui.j")
    run(sys.executable, CHECKS / "check_layout_v87.py", jass / "wc3cg_craft_ui.j",
        jass / "wc3cg_globals.j")
    run(sys.executable, CHECKS / "check_layout_f7_v827.py", jass / "wc3mm_custom_ui.j")

    with zipfile.ZipFile(BASE) as archive:
        names = archive.namelist()
        if archive.testzip() is not None or len(set(names)) != len(names):
            raise ValueError("Invalid v8.26 base archive")
        entries = {name: archive.read(name) for name in names}
    entries[SCRIPT] = patch_script(entries[SCRIPT])
    with tempfile.TemporaryDirectory(prefix="v829-cc-", dir=V7) as cc:
        cc = Path(cc)
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "wc3_inv18.dll", SRC / "wc3_inv18_standalone.c", "-lversion", "-s")
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "version.dll", SRC / "wc3_inv18_proxy.c", SRC / "wc3_inv18_proxy.def",
            "-Wl,--enable-stdcall-fixup", "-s")
        entries[DLL] = (cc / "wc3_inv18.dll").read_bytes()
        entries[PROXY] = (cc / "version.dll").read_bytes()
    if b"wc3_inv18 v8.29 " not in entries[DLL] or "WC3INV18_RESIDENT".encode("utf-16-le") not in entries[DLL]:
        raise ValueError("Missing v8.29 DLL banner / resident mode")
    if b"WC3_Inv18 v8.29 proxy" not in entries[PROXY]:
        raise ValueError("Missing v8.29 proxy banner")
    for name in BATS:
        entries[name] = (REPO / "wc3_inv_dll" / name).read_bytes()
    guide = entries[GUIDE].decode("utf-8-sig")
    if "THAY ĐỔI Ở BẢN v8.29" not in guide:
        note29 = ("THAY ĐỔI Ở BẢN v8.29\n"
                  "- Balo > Sắp xếp: xếp lại cả 90 ô - đồ bán được lên đầu, rồi theo tên A-Z (bỏ màu chữ, không phân biệt hoa / thường, "
                  "chữ có dấu xếp theo chữ gốc: a < ă < â, d < đ, e < ê, o < ô < ơ, u < ư), các món cùng loại nằm cạnh nhau.\n"
                  "- Balo > Hủy đồ: TẮT / BẬT. Khi BẬT, bấm các ô Balo (cả 3 trang) để đánh dấu X đỏ / bỏ dấu; nút \"Xác nhận hủy (n)\" "
                  "xóa vĩnh viễn mọi món đã đánh dấu. Tắt Hủy đồ, bật Bán đồ hoặc đóng Balo = bỏ hết dấu. Chỉ chọn được ô Balo (không chọn ô C / P của Hero).\n"
                  "- MỚI: Nhặt đồ nhanh - nút \"Nhặt đồ (800)\" trong Balo, lệnh -nhat hoặc phím tắt (mặc định X): nhặt mọi đồ dưới đất "
                  "trong bán kính 800 quanh Hero, vào kho chính -> kho phụ -> Balo.\n"
                  "- MỚI: F5 (hoặc -phim) mở trang Phím tắt: gán phím cho Nhặt đồ, Kéo quái (-pull), Bỏ kéo (-unpull), Mở Balo, Mở Kho Unit, "
                  "Hồi sinh tại Hero (-respawn), Bỏ hồi sinh (-unrespawn), Super Move bật / tắt. Bấm ô phím của 1 dòng rồi nhấn phím mới "
                  "(kèm ALT / CTRL / SHIFT được, ESC = hủy); \"Xóa\" bỏ phím; \"Mặc định\" = chỉ Nhặt đồ = X. Trùng phím giữa 2 chức năng thì tự đổi chỗ; "
                  "không nhận F5 / F7 / F8 / F9 - F12 / ESC / Enter / phím mũi tên / V và phím đã dùng trong wc3_hotkeys.ini. "
                  "Phím được lưu trong CustomMapData\\wc3mm_hotkeys.pld (giữ cho các trận sau). Phím tắt cần wc3_inv18.dll, không chạy khi đang chat "
                  "hoặc khi F7 / F8 / F5 đang mở, và tắt chung với nút Phím tắt trong F7 > Tiện ích. Phím đã gán thay phím gốc của game / map "
                  "(ví dụ skill dùng phím X sẽ không bấm bằng X được nữa - đổi phím khác nếu cần).\n\n")
        if "\r\n" in guide:
            note29 = note29.replace("\n", "\r\n")
        bom = b"\xef\xbb\xbf" if entries[GUIDE].startswith(b"\xef\xbb\xbf") else b""
        entries[GUIDE] = bom + note29.encode("utf-8") + guide.encode("utf-8")
    # v8.28: kiem tra bo nho JASS cua -respawn (mang JASS toi da 8192 phan tu, chi so 0..8191)
    bj = entries[SCRIPT].decode("utf-8")
    def const(name):
        m = re.search(r"constant integer " + name + r" = (\d+)", bj)
        if not m:
            raise ValueError(f"Missing {name}")
        return int(m.group(1))
    rs_max, watch_max = const("wc3mm_rs_MAX"), const("wc3mm_rs_WATCH_MAX")
    if rs_max != 64:
        raise ValueError(f"wc3mm_rs_MAX is {rs_max}, expected 64")
    strides = set(re.findall(r"wc3mm_rs_[txy]\[([^\]]+)\]", bj))
    for expr in strides:
        if not (expr.startswith("pid * wc3mm_rs_MAX") or expr == "b" or expr.startswith("b +")):
            raise ValueError(f"Unexpected respawn index expression: {expr}")
    players = 24  # toi da theo GetPlayerId (0..23 ke ca trung lap) tren 1.31
    if players * rs_max > 8192 or watch_max > 8192:
        raise ValueError("Respawn arrays exceed the 8192 JASS array limit")
    if re.search(r"wc3mm_rs_\w*\s*=\s*InitHashtable|SaveInteger\(wc3mm_rs", bj):
        raise ValueError("Unexpected hashtable storage for respawn")
    print(f"respawn storage: MAX={rs_max}/player, stride arrays pid*{rs_max}+i -> max index {players * rs_max - 1} (<8192); watch list {watch_max} (<8192); index exprs {sorted(strides)}")
    for need in ("function wc3bp_SortAll", "function wc3bp_DelConfirm", "function wc3bp_QuickPick", "function wc3qol_HkBuildUI",
                 "function wc3qol_HkPoll", 'call ExecuteFunc("wc3qol_HkBuildUI")', "OSKEY_F5", '"-nhat"', '"-phim"'):
        if need not in bj:
            raise ValueError(f"Missing v8.29 piece: {need}")
    for stale in (ATTACH, "Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat"):
        entries.pop(stale, None)
    for name, data in entries.items():
        if any(token in data.lower() or token in name.lower().encode() for token in FORBIDDEN):
            raise ValueError(f"Test harness content in {name}")

    with tempfile.TemporaryDirectory(prefix="v829-", dir=V7) as temp:
        temp = Path(temp)
        package = temp / "pkg_v829"
        for name, data in entries.items():
            path = package / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        pjass(package / SCRIPT)
        pjass(package / "mau_ghep_do/wc3mm_craft.pld")
        run(sys.executable, "-m", "pytest", "-q", REPO / "tests/test_craft_pld.py")

        full = temp / "WC3_Inv18_x86_v8.29.zip"
        update = temp / "WC3_Inv18_x86_v8.29_update.zip"
        write_zip(full, entries)
        # v8.27: khong con attach exe -> goi update giong goi day du
        update_entries = dict(entries)
        write_zip(update, update_entries)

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
