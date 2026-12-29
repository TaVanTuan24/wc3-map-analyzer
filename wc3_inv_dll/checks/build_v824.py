#!/usr/bin/env python3
"""Build the v8.24 save/load update against the exact v8.23 release."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

from build_v823 import CHECKS, REPO, V7, SCRIPT, pjass, run

BASE = V7 / "WC3_Inv18_x86_v8.23.zip"
REVISION = "9d214a1"
MODULES = Path("modmenu_custom_ui/jass")
ATTACH = "wc3_inv18/wc3_inv18_attach.exe"
GUIDE = "HUONG_DAN_CAI_DAT.txt"
BOOT = "wc3mm_BootOnce"
BOOT_CALL = '    call ExecuteFunc("wc3sl_Init")\n'
BOOT_EXTRA = "".join(f'    call ExecuteFunc("wc3{module}_Init")\n'
                     for module in ("uv", "ac", "qol"))
FUNCTION = re.compile(r"^function (\w+) takes [^\n]+\n.*?^endfunction$", re.M | re.S)
FORBIDDEN = (b"stk_", b"stk ready", b"work824")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO).decode("utf-8")


def replace_once(source, old, new, label):
    if source.count(old) != 1:
        raise ValueError(f"Expected exactly one v8.23 match for {label}")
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
    additions = [body for name, body in new.items() if name not in old]
    script = replace_once(script, shipped_boot, "\n\n".join([*additions, shipped_boot]), BOOT)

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
    run(sys.executable, CHECKS / "check_layout_f7_v813.py", jass / "wc3mm_custom_ui.j")

    with zipfile.ZipFile(BASE) as archive:
        names = archive.namelist()
        if archive.testzip() is not None or len(set(names)) != len(names):
            raise ValueError("Invalid v8.23 base archive")
        entries = {name: archive.read(name) for name in names}
    entries[SCRIPT] = patch_script(entries[SCRIPT])
    guide = entries[GUIDE].decode("utf-8-sig")
    if "THAY ĐỔI Ở BẢN v8.23" in guide:
        note = "THAY ĐỔI Ở BẢN v8.24\n- Sửa lỗi văng game khi tải lại trò chơi đã lưu.\n- Save tạo bằng bản cũ (v8.23 trở về trước) vẫn có thể văng khi tải; hãy bắt đầu trận mới với v8.24 rồi lưu lại.\n\n"
        if "\r\n" in guide:
            note = note.replace("\n", "\r\n")
        bom = b"\xef\xbb\xbf" if entries[GUIDE].startswith(b"\xef\xbb\xbf") else b""
        entries[GUIDE] = bom + note.encode("utf-8") + guide.encode("utf-8")
    for name, data in entries.items():
        if any(token in data.lower() or token in name.lower().encode() for token in FORBIDDEN):
            raise ValueError(f"Test harness content in {name}")

    with tempfile.TemporaryDirectory(prefix="v824-", dir=V7) as temp:
        temp = Path(temp)
        package = temp / "pkg_v824"
        for name, data in entries.items():
            path = package / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        pjass(package / SCRIPT)
        pjass(package / "mau_ghep_do/wc3mm_craft.pld")
        run(sys.executable, "-m", "pytest", "-q", REPO / "tests/test_craft_pld.py")

        full = temp / "WC3_Inv18_x86_v8.24.zip"
        update = temp / "WC3_Inv18_x86_v8.24_update.zip"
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
