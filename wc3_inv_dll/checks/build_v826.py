#!/usr/bin/env python3
"""Build v8.26 against the exact v8.25 release: early match marker + fallback hold (JASS), resident mode in
wc3_inv18.dll, optional x86\\version.dll autoload proxy (wc3_inv18/autoload/version.dll + install/uninstall scripts)."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

from build_v823 import CHECKS, REPO, V7, SCRIPT, pjass, run

BASE = V7 / "WC3_Inv18_x86_v8.25.zip"
REVISION = "11082c6"
MODULES = Path("modmenu_custom_ui/jass")
ATTACH = "wc3_inv18/wc3_inv18_attach.exe"
GUIDE = "HUONG_DAN_CAI_DAT.txt"
BOOT = "wc3mm_BootOnce"
BOOT_CALL = '    call ExecuteFunc("wc3sl_Init")\n'
BOOT_EXTRA = "".join(f'    call ExecuteFunc("wc3{module}_Init")\n'
                     for module in ("uv", "ac", "qol"))
FUNCTION = re.compile(r"^function (\w+) takes [^\n]+\n.*?^endfunction$", re.M | re.S)
FORBIDDEN = (b"stk_", b"stk ready", b"work824", b"work825", b"work826")
DLL = "wc3_inv18/wc3_inv18.dll"
PROXY = "wc3_inv18/autoload/version.dll"
BATS = ("install_inv18.bat", "uninstall_inv18.bat", "install_autoload_inv18.bat", "uninstall_autoload_inv18.bat")
SRC = REPO / "wc3_inv_dll/src"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO).decode("utf-8")


def replace_once(source, old, new, label):
    if source.count(old) != 1:
        raise ValueError(f"Expected exactly one v8.25 match for {label}")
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
    run(sys.executable, CHECKS / "check_layout_f7_v825.py", jass / "wc3mm_custom_ui.j")

    with zipfile.ZipFile(BASE) as archive:
        names = archive.namelist()
        if archive.testzip() is not None or len(set(names)) != len(names):
            raise ValueError("Invalid v8.25 base archive")
        entries = {name: archive.read(name) for name in names}
    entries[SCRIPT] = patch_script(entries[SCRIPT])
    with tempfile.TemporaryDirectory(prefix="v826-cc-", dir=V7) as cc:
        cc = Path(cc)
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "wc3_inv18.dll", SRC / "wc3_inv18_standalone.c", "-lversion", "-s")
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "version.dll", SRC / "wc3_inv18_proxy.c", SRC / "wc3_inv18_proxy.def",
            "-Wl,--enable-stdcall-fixup", "-s")
        entries[DLL] = (cc / "wc3_inv18.dll").read_bytes()
        entries[PROXY] = (cc / "version.dll").read_bytes()
    if b"wc3_inv18 v8.26 " not in entries[DLL] or "WC3INV18_RESIDENT".encode("utf-16-le") not in entries[DLL]:
        raise ValueError("Missing v8.26 DLL banner / resident mode")
    if b"WC3_Inv18 v8.26 proxy" not in entries[PROXY]:
        raise ValueError("Missing v8.26 proxy banner")
    for name in BATS:
        entries[name] = (REPO / "wc3_inv_dll" / name).read_bytes()
    guide = entries[GUIDE].decode("utf-8-sig")
    if "THAY ĐỔI Ở BẢN v8.25" in guide and "THAY ĐỔI Ở BẢN v8.26" not in guide:
        note = ("THAY ĐỔI Ở BẢN v8.26\n"
                "- Số máu / số hồi chiêu dự phòng (chữ xanh của script) không còn hiện lệch lúc vừa vào trận và sau khi tải save: "
                "mod chờ DLL tối đa 5 giây. Không có DLL thì sau 5 giây số dự phòng hiện như cũ.\n"
                "- Marker trận được ghi ngay khi trận bắt đầu (trước đây 2 giây) và 0,3 giây sau khi tải save, nên DLL nạp sớm hơn.\n"
                "- TÙY CHỌN MỚI: install_autoload_inv18.bat chép wc3_inv18\\autoload\\version.dll vào x86\\. Mod được nạp ngay khi mở "
                "Warcraft III.exe, ngủ yên ở Main Menu / Custom Game (không hook, không quét bộ nhớ) và bật ngay khi trận bắt đầu, "
                "hết trận tự gỡ hook nhưng vẫn nằm sẵn cho trận sau. Không cần Play_WC3_Inv18.bat / AutoAttach nữa "
                "(chạy chung cũng không nạp 2 lần). Gỡ: uninstall_autoload_inv18.bat. Tạm tắt: tạo file wc3_inv18\\proxy_off.txt. "
                "Chỉ nạp khi vào trận: tạo file wc3_inv18\\proxy_marker_mode.txt. Log: wc3_inv18\\wc3_inv18_proxy.log.\n"
                "- install_inv18.bat không còn bắt buộc version.dll; nếu bạn đã bật tùy chọn trên thì nó chỉ cập nhật file đó.\n\n")
        if "\r\n" in guide:
            note = note.replace("\n", "\r\n")
        bom = b"\xef\xbb\xbf" if entries[GUIDE].startswith(b"\xef\xbb\xbf") else b""
        entries[GUIDE] = bom + note.encode("utf-8") + guide.encode("utf-8")
    for name, data in entries.items():
        if any(token in data.lower() or token in name.lower().encode() for token in FORBIDDEN):
            raise ValueError(f"Test harness content in {name}")

    with tempfile.TemporaryDirectory(prefix="v826-", dir=V7) as temp:
        temp = Path(temp)
        package = temp / "pkg_v826"
        for name, data in entries.items():
            path = package / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        pjass(package / SCRIPT)
        pjass(package / "mau_ghep_do/wc3mm_craft.pld")
        run(sys.executable, "-m", "pytest", "-q", REPO / "tests/test_craft_pld.py")

        full = temp / "WC3_Inv18_x86_v8.26.zip"
        update = temp / "WC3_Inv18_x86_v8.26_update.zip"
        write_zip(full, entries)
        update_entries = dict(entries)
        del update_entries[ATTACH]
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
