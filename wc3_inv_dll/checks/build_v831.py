#!/usr/bin/env python3
"""Build v8.31 against the exact v8.30 release (Balo + 8 extra slots carried across custom campaign chapters: StoreUnitBJ /
RestoreUnitLocFacingAngleBJ also write / read the mod's own keys in the map's game cache). History: v8.30 against v8.29 (F7 Item / Unit crash after loading a save: saved JASS strings are rebuilt before BlzFrameSetText on the filter EDITBOX; Balo items re-hidden after load; Kho phu +chi so state resent to the DLL after load). History: v8.29 against v8.28: backpack sort / destroy mode / quick pickup, F5 hotkey editor. v8.27 against v8.26: early match marker + fallback hold (JASS), resident mode in
wc3_inv18.dll, optional x86\\version.dll autoload proxy (wc3_inv18/autoload/version.dll + install/uninstall scripts)."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

from build_v823 import CHECKS, REPO, V7, SCRIPT, pjass, run

BASE = V7 / "WC3_Inv18_x86_v8.30.zip"
REVISION = "8dfceeb"
MODULES = Path("modmenu_custom_ui/jass")
ATTACH = "wc3_inv18/wc3_inv18_attach.exe"
GUIDE = "HUONG_DAN_CAI_DAT.txt"
BOOT = "wc3mm_BootOnce"
BOOT_CALL = '    call ExecuteFunc("wc3sl_Init")\n'
BOOT_EXTRA = "".join(f'    call ExecuteFunc("wc3{module}_Init")\n'
                     for module in ("uv", "ac", "qol"))
FUNCTION = re.compile(r"^function (\w+) takes [^\n]+\n.*?^endfunction$", re.M | re.S)
FORBIDDEN = (b"stk_", b"stk ready", b"work824", b"work825", b"work826", b"work827", b"work828", b"work829", b"work830", b"work831", b"sv_Dump", b"-svv", b"cct_", b"-cct")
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


STORE_BJ = """function StoreUnitBJ takes unit whichUnit, string key, string missionKey, gamecache cache returns boolean
    return StoreUnit(cache, missionKey, key, whichUnit)
endfunction"""
STORE_BJ_NEW = """function StoreUnitBJ takes unit whichUnit, string key, string missionKey, gamecache cache returns boolean
    local boolean ok
    // wc3mm v8.31: tra item dang tam cat (mua / ban do) truoc khi luu (wc3bp_CcPre)
    set wc3bp_ccUnit = whichUnit
    call ExecuteFunc("wc3bp_CcPre")
    set ok = StoreUnit(cache, missionKey, key, whichUnit)
    // wc3mm v8.31: luu them Balo + 8 o kho phu cua hero vao cung cache (wc3bp_CcStore)
    if ok then
        set wc3bp_ccCache = cache
        set wc3bp_ccMk = missionKey
        set wc3bp_ccKey = key
        set wc3bp_ccUnit = whichUnit
        call ExecuteFunc("wc3bp_CcStore")
        set wc3bp_ccUnit = null
        set wc3bp_ccCache = null
    endif
    return ok
endfunction"""
RESTORE_BJ = """    set bj_lastLoadedUnit = RestoreUnit(cache, missionKey, key, forWhichPlayer, GetLocationX(loc), GetLocationY(loc), facing)
    return bj_lastLoadedUnit
endfunction"""
RESTORE_BJ_NEW = """    set bj_lastLoadedUnit = RestoreUnit(cache, missionKey, key, forWhichPlayer, GetLocationX(loc), GetLocationY(loc), facing)
    // wc3mm v8.31: tao lai Balo + do kho phu da luu cung hero (wc3bp_CcRestore)
    if bj_lastLoadedUnit != null then
        set wc3bp_ccCache = cache
        set wc3bp_ccMk = missionKey
        set wc3bp_ccKey = key
        set wc3bp_ccUnit = bj_lastLoadedUnit
        call ExecuteFunc("wc3bp_CcRestore")
        set wc3bp_ccUnit = null
        set wc3bp_ccCache = null
    endif
    return bj_lastLoadedUnit
endfunction"""


def patch_campaign(raw):
    """v8.31: the stock BJ wrappers used by GUI campaigns (StoreUnitBJ, RestoreUnitLocFacingAngleBJ; ...PointBJ calls the latter)."""
    newline = "\r\n" if b"\r\n" in raw else "\n"
    script = raw.decode("utf-8").replace("\r\n", "\n")
    script = replace_once(script, STORE_BJ, STORE_BJ_NEW, "StoreUnitBJ")
    script = replace_once(script, RESTORE_BJ, RESTORE_BJ_NEW, "RestoreUnitLocFacingAngleBJ")
    if "return RestoreUnitLocFacingAngleBJ(key, missionKey, cache, forWhichPlayer, loc, AngleBetweenPoints(loc, lookAt))" not in script:
        raise ValueError("RestoreUnitLocFacingPointBJ no longer goes through RestoreUnitLocFacingAngleBJ")
    code = re.sub(r"(?m)//.*$", "", script)
    direct = [m.start() for m in re.finditer(r"\b(?:StoreUnit|RestoreUnit)\s*\(", code)]
    if len(direct) != 2:
        raise ValueError(f"Unexpected StoreUnit / RestoreUnit call sites in blizzard.j: {len(direct)}")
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
    entries[SCRIPT] = patch_campaign(entries[SCRIPT])
    with tempfile.TemporaryDirectory(prefix="v831-cc-", dir=V7) as cc:
        cc = Path(cc)
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "wc3_inv18.dll", SRC / "wc3_inv18_standalone.c", "-lversion", "-s")
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "version.dll", SRC / "wc3_inv18_proxy.c", SRC / "wc3_inv18_proxy.def",
            "-Wl,--enable-stdcall-fixup", "-s")
        entries[DLL] = (cc / "wc3_inv18.dll").read_bytes()
        entries[PROXY] = (cc / "version.dll").read_bytes()
    if b"wc3_inv18 v8.31 " not in entries[DLL] or "WC3INV18_RESIDENT".encode("utf-16-le") not in entries[DLL]:
        raise ValueError("Missing v8.31 DLL banner / resident mode")
    if b"WC3_Inv18 v8.31 proxy" not in entries[PROXY]:
        raise ValueError("Missing v8.31 proxy banner")
    for name in BATS:
        entries[name] = (REPO / "wc3_inv_dll" / name).read_bytes()
    guide = entries[GUIDE].decode("utf-8-sig")
    if "THAY ĐỔI Ở BẢN v8.31" not in guide:
        note31 = ("THAY ĐỔI Ở BẢN v8.31\n"
                  "- Custom campaign: Balo và 8 ô Kho phụ (P1..P8) của hero được mang sang chapter sau. Khi map lưu hero "
                  "(Game Cache - Store Unit), mod lưu thêm Balo của người chơi và đồ ở ô phụ của hero đó vào cùng game cache; "
                  "khi chapter sau khôi phục hero (Game Cache - Restore Unit), mod tạo lại các món này (giữ số lần dùng). "
                  "Balo chỉ được khôi phục 1 lần cho mỗi người chơi trong một màn, kể cả khi map khôi phục nhiều hero.\n"
                  "- Chơi lại hoặc khởi động lại chapter vẫn mang đồ sang như lần đầu (dữ liệu không bị xoá khi đọc).\n"
                  "- Món không có trong chapter mới được bỏ qua và báo tên trong khung chat. Ô phụ chỉ khôi phục được khi có "
                  "wc3_inv18.dll; không có DLL thì đồ ô phụ được cho vào Balo.\n"
                  "- Đồ được tạo lại là món mới: hiệu ứng riêng mà trigger của map gắn với món cũ có thể không còn.\n\n")
        if "\r\n" in guide:
            note31 = note31.replace("\n", "\r\n")
        bom31 = b"\xef\xbb\xbf" if entries[GUIDE].startswith(b"\xef\xbb\xbf") else b""
        entries[GUIDE] = bom31 + note31.encode("utf-8") + guide.encode("utf-8")
        guide = entries[GUIDE].decode("utf-8-sig")
    if "THAY ĐỔI Ở BẢN v8.30" not in guide:
        note30 = ("THAY ĐỔI Ở BẢN v8.30\n"
                  "- Sửa lỗi: sau khi tải save (F10 / Load), mở F7 rồi bấm tab Item hoặc Unit làm game crash sau vài giây. "
                  "Nguyên nhân: chuỗi lọc của ô tìm kiếm được lưu trong save không còn hợp lệ sau khi tải; nay mod tạo lại chuỗi trước khi đưa vào ô tìm kiếm.\n"
                  "- Sau khi tải save: đồ trong Balo được ẩn lại (trước đây hiện ra ở góc bản đồ).\n"
                  "- Sau khi tải save: trạng thái \"Kho phụ +chỉ số\" (BẬT / TẮT) trong F7 > Tiện ích được gửi lại cho wc3_inv18.dll, "
                  "khớp với nút trong menu (trước đây DLL tự BẬT lại trong khi menu vẫn ghi TẮT).\n\n")
        if "\r\n" in guide:
            note30 = note30.replace("\n", "\r\n")
        bom = b"\xef\xbb\xbf" if entries[GUIDE].startswith(b"\xef\xbb\xbf") else b""
        entries[GUIDE] = bom + note30.encode("utf-8") + guide.encode("utf-8")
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
                 "function wc3qol_HkPoll", 'call ExecuteFunc("wc3qol_HkBuildUI")', "OSKEY_F5", '"-nhat"', '"-phim"',
                 "function wc3mm_FreshStr", "set f = wc3mm_FreshStr(wc3mm_filt[", "function wc3sl_RehideBP",
                 'call ExecuteFunc("wc3sl_RehideBP")', 'call BlzSendSyncData(wc3mm_INV_SYNC, "ext")', 'elseif d == "ext" then',
                 "function wc3bp_CcStore", "function wc3bp_CcRestore", "function wc3bp_CcPre", 'call ExecuteFunc("wc3bp_CcPre")', "function wc3bp_CcTick", 'call ExecuteFunc("wc3bp_CcStore")',
                 'call ExecuteFunc("wc3bp_CcRestore")', "UnitAddItemToSlotById(u, wc3bp_ccQt[i], s)"):
        if need not in bj:
            raise ValueError(f"Missing v8.29 / v8.30 / v8.31 piece: {need}")
    for stale in (ATTACH, "Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat"):
        entries.pop(stale, None)
    for name, data in entries.items():
        if any(token in data.lower() or token in name.lower().encode() for token in FORBIDDEN):
            raise ValueError(f"Test harness content in {name}")

    with tempfile.TemporaryDirectory(prefix="v831-", dir=V7) as temp:
        temp = Path(temp)
        package = temp / "pkg_v831"
        for name, data in entries.items():
            path = package / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        pjass(package / SCRIPT)
        pjass(package / "mau_ghep_do/wc3mm_craft.pld")
        run(sys.executable, "-m", "pytest", "-q", REPO / "tests/test_craft_pld.py")

        full = temp / "WC3_Inv18_x86_v8.31.zip"
        update = temp / "WC3_Inv18_x86_v8.31_update.zip"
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
