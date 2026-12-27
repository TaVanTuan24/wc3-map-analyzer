# -*- coding: utf-8 -*-
r"""WC3_Craft_F8_Export - tool rieng (dong lenh / keo-tha) xuat cong thuc ghep do cua 1 map Warcraft 3
ra Documents\Warcraft III\CustomMapData\wc3mm_craft.pld de xem trong game bang phim F8 (So Tay Ghep Do).

Dung:
  WC3_Craft_F8_Export.exe <map.w3x> [out.pld] [--no-pause]
  - Khong truyen map  -> mo hop thoai chon file map (GetOpenFileNameW, khong can Qt/tkinter).
  - Khong truyen out  -> tu tim <Documents that cua Windows>\Warcraft III\CustomMapData\wc3mm_craft.pld
                          (ke ca khi Documents bi OneDrive chuyen huong).
Logic doc cong thuc = wc3_craft_pld.db_from_map + export_craft_pld (giong nut "Xuat vao game (F8)" cua WC3_RPG_Analyzer).
"""
import builtins
import ctypes
import os
import sys
import traceback

VERSION = "v8.4"
TITLE = "WC3 Craft F8 Export " + VERSION


def setup_console():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    if sys.platform.startswith("win"):
        try:
            k32 = ctypes.windll.kernel32
            k32.SetConsoleOutputCP(65001)
            k32.SetConsoleCP(65001)
        except Exception:  # noqa: BLE001
            pass
        try:
            ctypes.windll.kernel32.SetConsoleTitleW(TITLE)
        except Exception:  # noqa: BLE001
            pass


def app_dir():
    """thu muc chua module (source) hoac thu muc goc repo khi chay tu tools/."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (here, os.path.dirname(here)):
        if os.path.isfile(os.path.join(d, "wc3_craft_pld.py")):
            return d
    return here


# ---------------------------------------------------------------- hop thoai chon file
class OPENFILENAMEW(ctypes.Structure):
    _fields_ = [
        ("lStructSize", ctypes.c_uint32),
        ("hwndOwner", ctypes.c_void_p),
        ("hInstance", ctypes.c_void_p),
        ("lpstrFilter", ctypes.c_wchar_p),
        ("lpstrCustomFilter", ctypes.c_wchar_p),
        ("nMaxCustFilter", ctypes.c_uint32),
        ("nFilterIndex", ctypes.c_uint32),
        ("lpstrFile", ctypes.c_wchar_p),
        ("nMaxFile", ctypes.c_uint32),
        ("lpstrFileTitle", ctypes.c_wchar_p),
        ("nMaxFileTitle", ctypes.c_uint32),
        ("lpstrInitialDir", ctypes.c_wchar_p),
        ("lpstrTitle", ctypes.c_wchar_p),
        ("Flags", ctypes.c_uint32),
        ("nFileOffset", ctypes.c_uint16),
        ("nFileExtension", ctypes.c_uint16),
        ("lpstrDefExt", ctypes.c_wchar_p),
        ("lCustData", ctypes.c_void_p),
        ("lpfnHook", ctypes.c_void_p),
        ("lpTemplateName", ctypes.c_wchar_p),
        ("pvReserved", ctypes.c_void_p),
        ("dwReserved", ctypes.c_uint32),
        ("FlagsEx", ctypes.c_uint32),
    ]


OFN_HIDEREADONLY = 0x00000004
OFN_NOCHANGEDIR = 0x00000008
OFN_PATHMUSTEXIST = 0x00000800
OFN_FILEMUSTEXIST = 0x00001000
OFN_EXPLORER = 0x00080000


def pick_map_dialog():
    """hop thoai mo file cua Windows. -> duong dan hoac None neu huy."""
    if not sys.platform.startswith("win"):
        return None
    buf = ctypes.create_unicode_buffer(4096)
    ofn = OPENFILENAMEW()
    ofn.lStructSize = ctypes.sizeof(OPENFILENAMEW)
    ofn.lpstrFilter = "Warcraft 3 Maps (*.w3x;*.w3m)\0*.w3x;*.w3m\0All Files (*.*)\0*.*\0\0"
    ofn.nFilterIndex = 1
    ofn.lpstrFile = ctypes.cast(buf, ctypes.c_wchar_p)
    ofn.nMaxFile = 4096
    ofn.lpstrTitle = "Chọn map Warcraft 3 để xuất công thức ghép đồ (F8)"
    ofn.Flags = OFN_EXPLORER | OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST | OFN_HIDEREADONLY | OFN_NOCHANGEDIR
    dlg = ctypes.windll.comdlg32.GetOpenFileNameW
    dlg.argtypes = [ctypes.POINTER(OPENFILENAMEW)]
    dlg.restype = ctypes.c_int
    if dlg(ctypes.byref(ofn)):
        return buf.value or None
    return None


# ---------------------------------------------------------------- thu muc Documents
CSIDL_PERSONAL = 5


def shell_documents():
    if not sys.platform.startswith("win"):
        return None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        hr = ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL_PERSONAL, None, 0, buf)
        # Wine tra ve HRESULT loi (vd 0x80070002 khi thu muc chua ton tai) nhung van dien duong dan -> van dung buf
        if buf.value and buf.value.strip():
            return os.path.normpath(buf.value.strip())
        if hr == 0:
            return None
    except Exception:  # noqa: BLE001
        pass
    try:
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.shell32.SHGetSpecialFolderPathW(None, buf, CSIDL_PERSONAL, False) and buf.value.strip():
            return os.path.normpath(buf.value.strip())
    except Exception:  # noqa: BLE001
        pass
    return None


def documents_candidates():
    docs = []
    d = shell_documents()
    if d:
        docs.append(d)
    if sys.platform.startswith("win"):
        home = os.environ.get("USERPROFILE") or os.path.expanduser("~")
        docs.append(os.path.join(home, "OneDrive", "Documents"))
        docs.append(os.path.join(home, "Documents"))
    else:
        docs.append(os.path.join(os.path.expanduser("~"), "Documents"))
    out, seen = [], set()
    for d in docs:
        d = d.strip()
        if not d:
            continue
        k = os.path.normcase(os.path.abspath(d))
        if k not in seen:
            seen.add(k)
            out.append(d)
    return out


def default_out_path():
    r"""<Documents>\Warcraft III\CustomMapData\wc3mm_craft.pld.
    Uu tien Documents da co 'Warcraft III\CustomMapData', roi Documents da co 'Warcraft III',
    roi Documents dau tien ton tai. Chua co thu muc dich -> tao."""
    docs = documents_candidates()
    chosen = None
    for d in docs:
        if os.path.isdir(os.path.join(d, "Warcraft III", "CustomMapData")):
            chosen = d
            break
    if chosen is None:
        for d in docs:
            if os.path.isdir(os.path.join(d, "Warcraft III")):
                chosen = d
                break
    if chosen is None:
        # chua co thu muc Warcraft III nao -> dung Documents that (ung vien dau tien)
        chosen = docs[0] if docs else None
    if chosen is None:
        chosen = docs[0] if docs else os.path.expanduser("~")
    dst = os.path.join(chosen, "Warcraft III", "CustomMapData")
    try:
        os.makedirs(dst, exist_ok=True)
    except OSError:
        # v8.3: OneDrive / Controlled Folder Access co the tra ve bat ky OSError nao (ke ca Errno 9 EBADF)
        # -> ghi du phong canh file .exe thay vi bo cuoc
        return fallback_out_path()
    return os.path.join(dst, "wc3mm_craft.pld")


def fallback_out_path():
    """thu muc canh file .exe (khi dong goi) hoac thu muc lam viec hien tai -> wc3mm_craft.pld."""
    if getattr(sys, "frozen", False):
        d = os.path.dirname(os.path.abspath(sys.executable))
    else:
        d = os.getcwd()
    return os.path.join(d, "wc3mm_craft.pld")


# ---------------------------------------------------------------- main
def safe_print(*a):
    """v8.3: in ra console nhung bo qua moi OSError (console dong / chuyen huong hong -> Errno 9 EBADF)."""
    try:
        builtins.print(*a)
    except (OSError, ValueError):
        pass


print = safe_print  # noqa: A001  - moi lenh print trong tool deu an toan


def safe_log(m):
    safe_print("  . %s" % (m,))


def fail_location(e):
    """-> 'file:dong in ham' cua frame cuoi trong traceback (de biet chinh xac cho loi tren Windows)."""
    try:
        tb = traceback.extract_tb(e.__traceback__)
        if not tb:
            return ""
        f = tb[-1]
        return "%s:%s in %s" % (os.path.basename(f.filename), f.lineno, f.name)
    except Exception:  # noqa: BLE001
        return ""


def pause(enabled):
    if not enabled:
        return
    try:
        input("\nNhấn Enter để đóng...")
    except (EOFError, KeyboardInterrupt, OSError, RuntimeError):
        pass


def usage():
    print("Cách dùng: WC3_Craft_F8_Export.exe <map.w3x> [out.pld] [--no-pause]")
    print("  <map.w3x>  : file map Warcraft 3 (.w3x / .w3m). Bỏ trống = mở hộp thoại chọn map.")
    print("  [out.pld]  : file đích. Bỏ trống = Documents\\Warcraft III\\CustomMapData\\wc3mm_craft.pld")
    print("  --no-pause : không dừng chờ nhấn Enter khi xong.")
    print("Mẹo: kéo file .w3x thả vào WC3_Craft_F8_Export.exe là xuất thẳng vào game.")


def main(argv=None):
    setup_console()
    argv = list(sys.argv[1:] if argv is None else argv)
    do_pause = "--no-pause" not in argv
    args = [a for a in argv if a != "--no-pause"]
    if any(a in ("-h", "--help", "/?") for a in args):
        usage()
        pause(do_pause)
        return 0

    print("=" * 64)
    print("  %s - Xuất công thức ghép đồ vào game (phím F8)" % TITLE)
    print("=" * 64)

    if len(args) > 2:
        print("Lỗi: quá nhiều tham số.")
        usage()
        pause(do_pause)
        return 2

    map_path = args[0].strip('"') if args else None
    out_path = args[1].strip('"') if len(args) > 1 else None
    out_explicit = len(args) > 1
    used_fallback = False
    write_err = None

    if not map_path:
        print("Chưa chọn map - đang mở hộp thoại chọn file...")
        map_path = pick_map_dialog()
        if not map_path:
            print("Đã hủy chọn map. Không xuất file nào.")
            return 1
        print("Map đã chọn: %s" % map_path)

    if not os.path.isfile(map_path):
        print("LỖI: Không tìm thấy file map: %s" % map_path)
        pause(do_pause)
        return 2

    try:
        if out_path:
            if os.path.isdir(out_path):
                out_path = os.path.join(out_path, "wc3mm_craft.pld")
            out_path = os.path.abspath(out_path)
        else:
            out_path = default_out_path()
    except OSError as e:
        print("LỖI: Không tạo được thư mục đích: %s" % e)
        pause(do_pause)
        return 3

    print("Thư mục đích: %s" % os.path.dirname(out_path))
    print("Đang đọc map: %s ..." % os.path.basename(map_path))

    root = app_dir()
    if root not in sys.path:
        sys.path.insert(0, root)
    try:
        import wc3_craft_pld as PLD
        db = PLD.db_from_map(map_path, log=safe_log)
        stem = os.path.splitext(os.path.basename(map_path))[0]
        # v8.13: map 0 công thức nhưng có item (Boss/Shop, nút Tìm trong F8) vẫn xuất .pld chỉ gồm bản ghi I|
        if not getattr(db, "recipes", None) and not getattr(db, "items", None):
            print("\nCẢNH BÁO: Không tìm thấy công thức ghép đồ hay item nào trong map này.")
            print("File cũ (nếu có) sẽ KHÔNG bị ghi đè.")
            pause(do_pause)
            return 4
        try:
            st = PLD.export_craft_pld(db, out_path, map_name=stem)
        except OSError as we:  # v8.3: moi OSError (PermissionError, FileNotFoundError, Errno 9 EBADF ...)
            fb = fallback_out_path()
            if out_explicit or os.path.normcase(os.path.abspath(fb)) == os.path.normcase(os.path.abspath(out_path)):
                raise
            try:
                st = PLD.export_craft_pld(db, fb, map_name=stem)
            except OSError:
                raise we
            used_fallback = True
            write_err = we
    except Exception as e:  # noqa: BLE001
        print("\nLỖI: Không xuất được công thức từ map này.")
        safe_print("  Lý do: %s: %s" % (type(e).__name__, e))
        loc = fail_location(e)
        if loc:
            safe_print("  Tại: %s" % loc)
        if os.environ.get("WC3_F8_DEBUG"):
            traceback.print_exc()
        pause(do_pause)
        return 5

    if used_fallback:
        print("")
        print("CẢNH BÁO: Không ghi được vào %s" % out_path)
        print("  Lý do: %s: %s" % (type(write_err).__name__, write_err))
        print("  - Windows Security (Controlled Folder Access) hoặc OneDrive đang chặn file .exe ghi trực tiếp vào thư mục Documents.")
        print("  - File đã được xuất dự phòng tại: %s" % st["out_path"])
        print("    Bạn có thể copy file này vào Documents\\Warcraft III\\CustomMapData\\wc3mm_craft.pld để dùng ngay.")
        print("  - Hoặc mở Windows Security → Protection history (hoặc Ransomware protection → Allow an app through")
        print("    Controlled folder access) để cho phép %s ghi thẳng vào Documents từ lần sau."
              % os.path.basename(sys.executable if getattr(sys, "frozen", False) else "WC3_Craft_F8_Export.exe"))

    print("")
    print("ĐÃ XUẤT XONG!")
    print("  Map          : %s" % st["map_name"])
    print("  Công thức    : %d" % st["recipe_count"])
    print("  Item         : %d" % st["item_count"])
    print("  Có Shop/Boss : %d item (nút Tìm trong F8 / thẻ ghim lia camera tới nơi bán / rơi)" % st.get("uid_item_count", 0))
    print("  Kích thước   : %d byte (%.1f KB)" % (st["size_bytes"], st["size_bytes"] / 1024.0))
    if st.get("carrier", "Agyv") != "Agyv":
        print("  Ability chở  : '%s' (map tối ưu SLK, 'Agyv' không dùng được) - cần bản mod v8.4 trở lên để F8 đọc được"
              % st["carrier"])
        print("                 %s" % st.get("carrier_reason", ""))
    print("  File đã lưu  : %s" % st["out_path"])
    if os.path.basename(st["out_path"]).lower() != "wc3mm_craft.pld":
        print("  ⚠ Game chỉ đọc đúng tên file wc3mm_craft.pld - hãy đổi tên file này.")
    elif os.path.basename(os.path.dirname(st["out_path"])).lower() != "custommapdata" and not used_fallback:
        print("  ⚠ File cần nằm trong Documents\\Warcraft III\\CustomMapData để game đọc được.")
    print("")
    print('Vào game bấm F8 (hoặc bấm "Nạp lại" / gõ -ghep nap nếu đang trong trận).')
    pause(do_pause)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except KeyboardInterrupt:
        raise SystemExit(130)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        pause("--no-pause" not in sys.argv)
        raise SystemExit(6)
