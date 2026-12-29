#!/usr/bin/env python3
"""Build the v8.23 package from the v8.22 release and the current sources."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import zipfile

CHECKS = Path(__file__).resolve().parent
DLL_DIR = CHECKS.parent
REPO = DLL_DIR.parent
V7 = Path("/workspace/wc3_inv_dll/v7")
BASE = V7 / "WC3_Inv18_x86_v8.22.zip"
JASS_MODULE = "modmenu_custom_ui/jass/wc3mm_custom_ui.j"
SCRIPT = "Scripts/blizzard.j"
DLL = "wc3_inv18/wc3_inv18.dll"
FILES = ("Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat", "install_inv18.bat",
         "uninstall_inv18.bat", "HUONG_DAN_CAI_DAT.txt")
STRICT = ("+shadow", "+rb", "+filter", "+checklongnames", "+checknumberliterals",
          "+checkstringlength")


def run(*command):
    subprocess.run(command, cwd=REPO, check=True)


def pjass(path):
    data = REPO / "wc3tr/data"
    for flags in ((), STRICT):
        run(data / "pjass", data / "common_1311.j", *flags, path)


def patch_replace_unit(script):
    start = script.index("function ReplaceUnitBJ takes ")
    end = script.index("endfunction", start)
    original = script[start:end]
    replacements = (
        ("    local integer index\n",
         "    local integer index\n    local integer inventoryLimit = bj_MAX_INVENTORY\n"),
        ("        set index = 0\n", """        if UnitInventorySize(newUnit) == 14 and UnitDropItemSlot(oldUnit, null, 7811) then
            set inventoryLimit = 14
        endif
        set index = 0
"""),
        ("""                call UnitRemoveItem(oldUnit, indexItem)
                call UnitAddItem(newUnit, indexItem)
""", """                if index < 6 then
                    call UnitRemoveItem(oldUnit, indexItem)
                    call UnitAddItem(newUnit, indexItem)
                else
                    set indexItem = UnitRemoveItemFromSlot(oldUnit, index)
                    if indexItem != null and UnitAddItem(newUnit, indexItem) then
                        if UnitItemInSlot(newUnit, index) == null then
                            call UnitDropItemSlot(newUnit, indexItem, index)
                        endif
                    endif
                endif
"""),
        ("            exitwhen index >= bj_MAX_INVENTORY", "            exitwhen index >= inventoryLimit"),
    )
    patched = original
    for before, after in replacements:
        if patched.count(before) != 1:
            raise ValueError(f"Unexpected v8.22 ReplaceUnitBJ block {before!r}")
        patched = patched.replace(before, after, 1)
    return script[:start] + patched + script[end:]


def assemble(original, bj_max):
    previous = subprocess.check_output(
        ["git", "show", f"a12fb18:{JASS_MODULE}"], cwd=REPO, text=True)
    current = (REPO / JASS_MODULE).read_text()
    start = "function wc3mm_InvInit takes nothing returns nothing\n"
    end = "endfunction\n"

    def function(source):
        return source[source.index(start):source.index(end, source.index(start)) + len(end)]

    old = function(previous)
    recovery = current[current.index("function wc3mm_InvRecoverTick"):current.index(start)]
    if original.count(old) != 1 or not recovery.startswith("function wc3mm_InvRecoverTick"):
        raise ValueError("v8.22 JASS does not contain the expected wc3mm_InvInit")
    result = original.replace(old, recovery + function(current), 1)
    if bj_max == 14:
        pattern = r"(?m)^(\s*constant integer +bj_MAX_INVENTORY += +)6$"
        result, count = re.subn(pattern, r"\g<1>14", result)
        if count != 1:
            raise ValueError("Could not apply the BJ inventory variant")
    if re.search(r"(?m)^\s*call\s+BlzFrameSetLevel\b", result):
        raise ValueError("Unexpected frame level call")
    return patch_replace_unit(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bj-max-inventory", type=int, choices=(6, 14), default=6)
    args = parser.parse_args()
    suffix = "_bj14" if args.bj_max_inventory == 14 else ""
    pkg = V7 / ("pkg_v823" + suffix)
    work = V7 / ("work823b" + suffix)
    archive = V7 / ("WC3_Inv18_x86_v8.23" + suffix + ".zip")
    work.mkdir(parents=True, exist_ok=True)

    run(sys.executable, CHECKS / "verify_offsets_v823.py")
    jass = REPO / "modmenu_custom_ui/jass"
    run(sys.executable, V7 / "check_layout_v80.py", jass / "wc3bp_backpack_ui.j")
    run(sys.executable, CHECKS / "check_layout_v87.py", jass / "wc3cg_craft_ui.j",
        jass / "wc3cg_globals.j")
    run(sys.executable, CHECKS / "check_layout_f7_v813.py", jass / "wc3mm_custom_ui.j")
    run(sys.executable, "-m", "pytest", "-q", REPO / "tests/test_craft_pld.py")

    with zipfile.ZipFile(BASE) as base:
        if base.testzip() is not None:
            raise ValueError("Invalid v8.22 zip")
        entries = {name: base.read(name) for name in base.namelist()}
    entries[SCRIPT] = assemble(entries[SCRIPT].decode("utf-8"), args.bj_max_inventory).encode("utf-8")
    for name in FILES:
        entries[name] = (DLL_DIR / name).read_bytes()
    entries["wc3_inv18/wc3_hotkeys.ini"] = (DLL_DIR / "wc3_hotkeys.ini").read_bytes()

    staged_dll = work / "wc3_inv18.dll"
    run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared",
        "-static-libgcc", "-o", staged_dll, DLL_DIR / "src/wc3_inv18_standalone.c", "-lversion", "-s")
    entries[DLL] = staged_dll.read_bytes()
    if b"wc3_inv18 v8.23 " not in entries[DLL]:
        raise ValueError("Missing v8.23 DLL banner")
    for name, data in entries.items():
        if b"wc3test823" in data or re.search(r"test823|mk_test|work823", name):
            raise ValueError(f"Test harness in package entry {name}")
        path = pkg / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    pjass(pkg / SCRIPT)
    pjass(pkg / "mau_ghep_do/wc3mm_craft.pld")

    pending = work / archive.name
    with zipfile.ZipFile(pending, "w", zipfile.ZIP_DEFLATED) as output:
        for name in entries:
            output.write(pkg / name, name)
    with zipfile.ZipFile(pending) as output:
        if output.testzip() is not None or any(output.read(name) != data for name, data in entries.items()):
            raise ValueError("Package verification failed")
    pending.replace(archive)
    print(f"ALL OK {archive} (bj_MAX_INVENTORY={args.bj_max_inventory})")


if __name__ == "__main__":
    main()
