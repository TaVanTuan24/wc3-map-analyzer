#!/usr/bin/env python3
"""v8.32 release build: goi v8.31 + module repo doi so voi 8cb0974 + sua -sunit va cac loi review (Claude Opus 5.5) trong phan udh_ / KEOQUAI_ goc cua blizzard.j + DLL / proxy / installer v8.32.

-sunit cu quet het "houen" (233.280 ma GetObjectName) -> game 32-bit het bo nho ("Not enough memory").
v8.32: -sunit mac dinh quet kieu World Editor (h/o/u/e/n + hero H/O/U/E/N, ky tu 2 = 0..3, 51.840 ma);
-sunit <chu> quet het 1 chu cai (46.656 ma). udh_StartScan giu nguyen chu ky (wrapper cua udh_StartScanEx).
Phan udh_* chi co trong blizzard.j da ship (khong co module trong repo), nen sua bang patch_udh_scan o day.

Dung: python3 build_v832.py
Tao /workspace/wc3_inv_dll/v7/WC3_Inv18_x86_v8.32.zip, ..._update.zip va thu muc pkg_v832.
"""
from pathlib import Path
import re
import sys
import tempfile
import zipfile

import build_v831 as v831
from build_v823 import CHECKS, REPO, V7, SCRIPT, pjass, run

BASE = V7 / "WC3_Inv18_x86_v8.31.zip"
REVISION = "8cb0974"

SCAN_EX = '''// v8.32: span = so ma moi tien to (46656 = 000..ZZZ; 5184 = 000..3ZZ kieu World Editor)
function udh_StartScanEx takes player p, string prefixes, string fileName, integer span returns nothing
    if udh_ScanActive then
        call DisplayTextToPlayer(p, 0, 0, "|cffff0000Dang quet, vui long cho...|r")
        return
    endif
    set udh_ScanActive = true
    set udh_ScanIndex = 0
    set udh_ScanFound = 0
    set udh_ScanPrefixes = prefixes
    set udh_ScanFile = fileName
    set udh_ScanSpan = span
    set udh_ScanTotal = StringLength(prefixes) * span
    set udh_ScanPlayer = p
    call PreloadGenClear()
    call PreloadGenStart()
    set udh_ScanTimer = CreateTimer()
    call TimerStart(udh_ScanTimer, 0.0, true, function udh_ScanTick)
    call DisplayTimedTextToPlayer(p, 0, 0, 10, "|cFFffcc00Bat dau quet...|r")
endfunction

// Bat dau 1 lan quet: prefixes = cac ky tu dau can quet, fileName = duong dan xuat
function udh_StartScan takes player p, string prefixes, string fileName returns nothing
    call udh_StartScanEx(p, prefixes, fileName, 46656)
endfunction

// v8.32: -sunit           -> quet kieu World Editor: h/o/u/e/n + hero H/O/U/E/N, ky tu thu 2 tu 0..3 (51.840 ma)
//        -sunit <chu cai> -> quet het 1 chu cai (46.656 ma, vd -sunit h, -sunit H)
// Ly do: moi ma GetObjectName lan dau ton ~4 KB bo nho game khong tra lai; quet het houen (233.280 ma)
// lam game 32-bit het bo nho ("Not enough memory").
function udh_ScanUnits takes player p, string arg returns nothing
    local string a = arg
    if udh_ScanActive then
        call DisplayTextToPlayer(p, 0, 0, "|cffff0000Dang quet, vui long cho...|r")
        return
    endif
    if StringLength(a) == 0 then
        call DisplayTimedTextToPlayer(p, 0, 0, 25, "|cFFffcc00-sunit: quet ma unit kieu World Editor (h/o/u/e/n va hero H/O/U/E/N, ky tu thu 2 tu 0 den 3). Quet het 1 chu cai: -sunit <chu> (vd -sunit h, -sunit H). Khong quet het moi chu 1 luc vi game se het bo nho.|r")
        call udh_StartScanEx(p, "houenHOUEN", "CMCitem\\\\AllUnits.txt", 5184)
    elseif StringLength(a) == 1 and StringCase(a, true) != StringCase(a, false) then
        call DisplayTimedTextToPlayer(p, 0, 0, 25, "|cFFffcc00-sunit " + a + ": quet het ma bat dau bang '" + a + "' (46.656 ma). Moi lan quet het 1 chu cai ton khoang 200 MB bo nho game; quet nhieu chu thi nen thoat game giua cac lan.|r")
        if a == StringCase(a, false) then
            call udh_StartScanEx(p, a, "CMCitem\\\\AllUnits_" + a + ".txt", 46656)
        else
            call udh_StartScanEx(p, a, "CMCitem\\\\AllUnits_" + a + "_hoa.txt", 46656)
        endif
    else
        call DisplayTimedTextToPlayer(p, 0, 0, 15, "Dung: -sunit  (quet kieu World Editor)  |  -sunit <1 chu cai>  (quet het chu do, vd -sunit h)")
    endif
    set a = null
endfunction
'''


def patch_udh_scan(raw):
    newline = "\r\n" if b"\r\n" in raw else "\n"
    s = raw.decode("utf-8").replace("\r\n", "\n")
    if "udh_ScanSpan" in s:
        raise ValueError("blizzard.j already has the v8.32 -sunit patch")
    r = v831.replace_once
    s = r(s, '    string  udh_ScanFile     = ""    // duong dan file xuat\n',
          '    string  udh_ScanFile     = ""    // duong dan file xuat\n'
          '    integer udh_ScanSpan     = 46656 // v8.32: so ma moi tien to\n', "udh_ScanSpan global")
    s = r(s, '        if udh_ScanIndex / 46656 != prefixIdx then\n            set prefixIdx = udh_ScanIndex / 46656\n',
          '        if udh_ScanIndex / udh_ScanSpan != prefixIdx then\n            set prefixIdx = udh_ScanIndex / udh_ScanSpan\n',
          "udh_ScanTick prefix")
    s = r(s, '        set sub = ModuloInteger(udh_ScanIndex, 46656)\n',
          '        set sub = ModuloInteger(udh_ScanIndex, udh_ScanSpan)\n', "udh_ScanTick sub")
    start = v831.functions([s])["udh_StartScan"]
    s = r(s, "// Bat dau 1 lan quet: prefixes = cac ky tu dau can quet, fileName = duong dan xuat\n" + start,
          SCAN_EX, "udh_StartScan")
    s = r(s, '    elseif cmd == "sunit" then\n        call udh_StartScan(p, "houen", "CMCitem\\\\AllUnits.txt")\n',
          '    elseif cmd == "sunit" then\n        call udh_ScanUnits(p, arg)\n', "udh_RunCommand sunit")
    return s.replace("\n", newline).encode("utf-8")


# ---------------------------------------------------------------- v8.32 review fixes in the shipped udh_ / KEOQUAI_ code
def patch_udh_review(raw):
    newline = "\r\n" if b"\r\n" in raw else "\n"
    s = raw.decode("utf-8").replace("\r\n", "\n")
    if "KEOQUAI_world" in s:
        raise ValueError("blizzard.j already has the v8.32 review patch")
    r = v831.replace_once
    fns = lambda: v831.functions([s])

    # review #4: GetWorldBounds() tao rect moi moi lan goi -> 1 rect dung chung (giu tien to KEOQUAI_)
    s = r(s, "    group         KEOQUAI_g = null\n",
          "    group         KEOQUAI_g = null\n"
          "    rect          KEOQUAI_world = null    // v8.32: GetWorldBounds 1 lan (truoc day ro ri 1 rect moi 5 giay)\n", "KEOQUAI_world global")
    init = fns()["KEOQUAI_Init"]
    new = r(init, "    local region re=CreateRegion()\n    loop\n",
            "    local region re=CreateRegion()\n    if KEOQUAI_world==null then\n        set KEOQUAI_world=GetWorldBounds()\n    endif\n    loop\n", "KEOQUAI_Init set")
    new = r(new, "    call RegionAddRect(re,GetWorldBounds())\n", "    call RegionAddRect(re,KEOQUAI_world)\n", "KEOQUAI_Init region")
    s = r(s, init, new, "KEOQUAI_Init")
    scan = fns()["KEOQUAI_ScanAll"]
    s = r(s, scan, r(scan, "    call GroupEnumUnitsInRect(g,GetWorldBounds(),null)\n",
                     "    if KEOQUAI_world==null then\n        set KEOQUAI_world=GetWorldBounds()\n    endif\n"
                     "    call GroupEnumUnitsInRect(g,KEOQUAI_world,null)\n", "ScanAll enum"), "KEOQUAI_ScanAll")

    # review #4 + #28: KEOQUAI_Tick: rect dung chung; chi duyet nguoi choi co hero dich (bo qua enum khi khong ai can keo)
    tick = fns()["KEOQUAI_Tick"]
    new = r(tick, "    local boolean any=false\n", "    local boolean any=false\n    local integer array act\n    local integer na=0\n    local integer k\n    local integer tid\n", "Tick locals")
    new = r(new, """                if KEOQUAI_Alive(h) then
                    set KEOQUAI_fh[pid]=h
                endif""", """                if KEOQUAI_Alive(h) then
                    set KEOQUAI_fh[pid]=h
                    set act[na]=pid
                    set na=na+1
                endif""", "Tick act list")
    new = r(new, "    call GroupEnumUnitsInRect(KEOQUAI_g,GetWorldBounds(),null)\n", """    // v8.32 (review #28): khong ai co hero dich -> khong duyet unit tren ban do
    if na==0 then
        set h=null
        set p=null
        return
    endif
    if KEOQUAI_world==null then
        set KEOQUAI_world=GetWorldBounds()
    endif
    call GroupEnumUnitsInRect(KEOQUAI_g,KEOQUAI_world,null)
""", "Tick enum")
    new = r(new, """        if KEOQUAI_Pullable(u) then
            set pid=0
            loop
                exitwhen pid>=bj_MAX_PLAYERS
                set h=KEOQUAI_fh[pid]
                set n=KEOQUAI_n[pid]
                if h!=null and n>0 and IsUnitEnemy(u,Player(pid)) then
                    set b=pid*KEOQUAI_MAX_TYPES
                    set i=0
                    loop
                        exitwhen i>=n
                        if KEOQUAI_t[b+i]==GetUnitTypeId(u) then
                            call IssueTargetOrder(u,"attack",h)
                            set i=n
                        endif
                        set i=i+1
                    endloop
                endif
                set pid=pid+1
            endloop
        endif""", """        if KEOQUAI_Pullable(u) then
            set tid=GetUnitTypeId(u)
            set k=0
            loop
                exitwhen k>=na
                set pid=act[k]
                set h=KEOQUAI_fh[pid]
                set n=KEOQUAI_n[pid]
                if h!=null and n>0 and IsUnitEnemy(u,Player(pid)) then
                    set b=pid*KEOQUAI_MAX_TYPES
                    set i=0
                    loop
                        exitwhen i>=n
                        if KEOQUAI_t[b+i]==tid then
                            call IssueTargetOrder(u,"attack",h)
                            set i=n
                        endif
                        set i=i+1
                    endloop
                endif
                set k=k+1
            endloop
        endif""", "Tick inner loop")
    s = r(s, tick, new, "KEOQUAI_Tick")

    # review #10: Super Move: unit bi xoa / chet -> tat dong ho (truoc day chay mai 50 lan/giay)
    sm = fns()["udh_SuperMoveTick"]
    s = r(s, sm, r(sm, """    set u = udh_SuperMoveUnit[pid]
    if u == null then
        call PauseTimer(t)
        call DestroyTimer(t)
        set udh_SuperMoveTimer[pid] = null
        return
    endif""", """    set u = udh_SuperMoveUnit[pid]
    // v8.32 (review #10): unit da bi xoa / da chet -> dung (truoc day dong ho 0.02 s chay mai)
    if u == null or GetUnitTypeId(u) == 0 or GetWidgetLife(u) <= 0.405 then
        call PauseTimer(t)
        call DestroyTimer(t)
        set udh_SuperMoveTimer[pid] = null
        set udh_SuperMoveUnit[pid] = null
        set u = null
        set t = null
        return
    endif""", "SuperMoveTick check"), "udh_SuperMoveTick")

    # review #11: -rev khong co tham so -> huong dan (truoc day S2I("") = 0 -> dat 0%)
    rv = fns()["udh_SetRevive"]
    s = r(s, rv, r(rv, """        call DisplayTimedTextToPlayer(p, 0, 0, 10, "Auto Revive: |cFFff0000OFF|r")
    else""", """        call DisplayTimedTextToPlayer(p, 0, 0, 10, "Auto Revive: |cFFff0000OFF|r")
    elseif arg == "" then
        // v8.32 (review #11): khong co tham so -> chi hien huong dan, khong doi ti le
        call DisplayTimedTextToPlayer(p, 0, 0, 10, "Dung: -rev on | -rev off | -rev <0..100>   (ti le hien tai " + I2S(udh_ReviveChance[id]) + "%)")
    else""", "SetRevive"), "udh_SetRevive")

    # review #9: unit dang chon da bi xoa -> khong dung toa do (0,0)
    kl = fns()["udh_OnKeyLeft"]
    s = r(s, kl, r(kl, """    if sel == null then
        set p = null
        return
    endif""", """    // v8.32 (review #9): unit dang chon da bi xoa -> khong dich chuyen Hero ve (0,0)
    if sel == null or GetUnitTypeId(sel) == 0 then
        set sel = null
        set p = null
        return
    endif""", "OnKeyLeft"), "udh_OnKeyLeft")
    kd = fns()["udh_OnKeyDown"]
    s = r(s, kd, r(kd, "    if sel != null then\n", "    if sel != null and GetUnitTypeId(sel) != 0 then\n", "OnKeyDown"), "udh_OnKeyDown")
    co = fns()["udh_CreateObject"]
    s = r(s, co, r(co, """    if sel == null then
        call DisplayTextToPlayer(p, 0, 0, "|cffff0000Hay chon 1 unit truoc da.|r")
        return
    endif""", """    // v8.32 (review #9): unit dang chon da bi xoa -> khong tao o (0,0)
    if sel == null or GetUnitTypeId(sel) == 0 then
        call DisplayTextToPlayer(p, 0, 0, "|cffff0000Hay chon 1 unit truoc da.|r")
        set sel = null
        return
    endif""", "CreateObject"), "udh_CreateObject")

    code = re.sub(r"(?m)//.*$", "", s)
    leaks = [m.start() for m in re.finditer(r"GetWorldBounds\(\)", code)]
    keo = [x for x in leaks if "KEOQUAI" in code[max(0, x - 200):x]]
    if len(keo) != 3:
        raise ValueError(f"Unexpected KEOQUAI GetWorldBounds sites: {len(keo)}")
    return s.replace("\n", newline).encode("utf-8")


def build_script(raw):
    v831.REVISION = REVISION
    raw = v831.patch_script(raw)      # module repo (wc3mm / wc3bp / wc3cg ...) doi so voi 8cb0974 + globals moi
    raw = patch_udh_scan(raw)
    return patch_udh_review(raw)


NOTE32 = ("THAY ĐỔI Ở BẢN v8.32\n"
          "- -sunit: mặc định chỉ quét mã unit kiểu World Editor (h/o/u/e/n và hero H/O/U/E/N), tránh game hết bộ nhớ "
          "(\"Not enough memory\"). Quét hết 1 chữ cái: -sunit <chữ>, ví dụ -sunit h.\n"
          "- F8 Ghép đồ: ô tìm kiếm bỏ dấu tiếng Việt (gõ \"giap\" vẫn ra \"Giáp\").\n"
          "- Sửa lỗi chỉ số: khi vào trận mới (không tắt game), chỉ số của đồ trùng ở kho phụ trong trận trước không còn bị trừ nhầm vào unit của trận mới.\n"
          "- Custom campaign: khôi phục Balo / kho phụ khi sang chapter nhẹ hơn nhiều, không còn nguy cơ dừng giữa chừng (tạo thiếu hoặc tạo trùng đồ).\n"
          "- Balo: Sắp xếp an toàn hơn với Balo đầy 90 món; nếu không sắp xếp được thì Balo giữ nguyên, không mất món nào.\n"
          "- Sau khi tải save: đồ đang tạm cất lúc mua / bán đồ cũng được ẩn lại.\n"
          "- -rev không có số: chỉ hiện hướng dẫn (trước đây đặt tỉ lệ hồi sinh về 0%).\n"
          "- Dịch chuyển tới unit đang chọn / -create: không còn đưa Hero hoặc đồ về góc bản đồ khi unit đó đã bị xoá.\n"
          "- Super Move: tự dừng khi unit đã chết hoặc bị xoá.\n"
          "- -pull: không còn rò rỉ bộ nhớ mỗi 5 giây; nhẹ hơn khi không ai đang kéo quái.\n"
          "- Số máu (HP) trên thanh máu: bảng theo dõi tự dọn, trận dài không còn bị mất số máu ở unit mới.\n"
          "- F9 (thử nạp lại DLL) chỉ có tác dụng khi cửa sổ Warcraft III đang được chọn.\n"
          "- Trình cài: báo lỗi nếu không chép được x86\\version.dll (ví dụ game đang mở), thay vì báo thành công.\n\n")


def main():
    jass = REPO / v831.MODULES
    run(sys.executable, V7 / "check_layout_v80.py", jass / "wc3bp_backpack_ui.j")
    run(sys.executable, CHECKS / "check_layout_v87.py", jass / "wc3cg_craft_ui.j", jass / "wc3cg_globals.j")
    run(sys.executable, CHECKS / "check_layout_f7_v827.py", jass / "wc3mm_custom_ui.j")

    with zipfile.ZipFile(BASE) as archive:
        names = archive.namelist()
        if archive.testzip() is not None or len(set(names)) != len(names):
            raise ValueError("Invalid v8.31 base archive")
        entries = {name: archive.read(name) for name in names}
    entries[SCRIPT] = build_script(entries[SCRIPT])

    with tempfile.TemporaryDirectory(prefix="v832-cc-", dir=V7) as cc:
        cc = Path(cc)
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "wc3_inv18.dll", v831.SRC / "wc3_inv18_standalone.c", "-lversion", "-s")
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "version.dll", v831.SRC / "wc3_inv18_proxy.c", v831.SRC / "wc3_inv18_proxy.def",
            "-Wl,--enable-stdcall-fixup", "-s")
        entries[v831.DLL] = (cc / "wc3_inv18.dll").read_bytes()
        entries[v831.PROXY] = (cc / "version.dll").read_bytes()
    if b"wc3_inv18 v8.32 " not in entries[v831.DLL] or "WC3INV18_RESIDENT".encode("utf-16-le") not in entries[v831.DLL]:
        raise ValueError("Missing v8.32 DLL banner / resident mode")
    if b"WC3_Inv18 v8.32 proxy" not in entries[v831.PROXY]:
        raise ValueError("Missing v8.32 proxy banner")
    for name in v831.BATS:
        data = (REPO / "wc3_inv_dll" / name).read_bytes()
        if b"v8.32" not in data or b"v8.31" in data:
            raise ValueError(f"{name}: version banner is not v8.32")
        entries[name] = data
    for name in ("install_inv18.bat", "install_autoload_inv18.bat"):
        if b'if defined V_FAIL (' not in entries[name]:
            raise ValueError(f"{name}: missing version.dll copy check")

    guide = entries[v831.GUIDE].decode("utf-8-sig")
    if "THAY ĐỔI Ở BẢN v8.32" not in guide:
        note = NOTE32.replace("\n", "\r\n") if "\r\n" in guide else NOTE32
        bom = b"\xef\xbb\xbf" if entries[v831.GUIDE].startswith(b"\xef\xbb\xbf") else b""
        entries[v831.GUIDE] = bom + note.encode("utf-8") + guide.encode("utf-8")

    bj = entries[SCRIPT].decode("utf-8")
    for need in ("function udh_ScanUnits", "function udh_StartScanEx", "call udh_ScanUnits(p, arg)",
                 "wc3mm_worldMinX", 'udh_RunCommand(p, pid, "sunit", "")', "KEOQUAI_world", "function wc3bp_CcMarkBP",
                 'call ExecuteFunc("wc3bp_CcMarkBP")', "set wc3bp_srtDone = wc3bp_srtTo", "function wc3mm_GetSelRO",
                 "set u = wc3mm_GetSelRO(pid)", "elseif bj_isSinglePlayer then", "set wc3mm_selGrp = CreateGroup()",
                 "set act[na]=pid", "elseif arg == \"\" then", "set udh_SuperMoveUnit[pid] = null\n        set u = null".replace("\n", "\r\n" if "\r\n" in bj else "\n"),
                 "function wc3sl_RehideBP", "set it = wc3bp_spItem[i]", "function wc3bp_CcStore", "function wc3bp_CcRestore",
                 "function wc3mm_FreshStr", "function wc3qol_HkBuildUI", "udh_SelectedUnit", "function KEOQUAI_Init"):
        if need not in bj:
            raise ValueError(f"Missing v8.32 piece: {need}")
    code = re.sub(r"(?m)//.*$", "", bj)
    if re.search(r"\bBlzFrameSetLevel\s*\(", code):
        raise ValueError("Unexpected BlzFrameSetLevel call")
    # tien to module lien tuc: moi ham wcXX_ cua cung module nam thanh 1 khoi (khong xen ham cua module khac)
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
    print(f"module blocks: {blocks} (split: {dup or 'none'})")

    for stale in (v831.ATTACH, "Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat"):
        entries.pop(stale, None)
    forbidden = v831.FORBIDDEN + (b"work832",)
    for name, data in entries.items():
        if any(token in data.lower() or token in name.lower().encode() for token in forbidden):
            raise ValueError(f"Test harness content in {name}")

    with tempfile.TemporaryDirectory(prefix="v832-", dir=V7) as temp:
        temp = Path(temp)
        package = temp / "pkg_v832"
        for name, data in entries.items():
            path = package / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        pjass(package / SCRIPT)
        pjass(package / "mau_ghep_do/wc3mm_craft.pld")
        run(sys.executable, "-m", "pytest", "-q", REPO / "tests/test_craft_pld.py")
        full = temp / "WC3_Inv18_x86_v8.32.zip"
        update = temp / "WC3_Inv18_x86_v8.32_update.zip"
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
