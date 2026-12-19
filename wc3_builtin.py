"""Du lieu + icon goc cua game dong goi san (assets/wc3_builtin.zip, lay tu Warcraft III 1.31.1).
 - icons/<commandbuttons|passivebuttons>/<ten>.jpg : icon 64x64
 - data/Units/*.slk, *Func.txt, *Strings.txt      : du lieu goc (lop co ban cho ten/icon/chi so cua object goc)
Nap lazy: chi mo zip va giai nen file khi duoc hoi. Khong co file zip -> moi ham tra ve rong (tool van chay)."""
import os
import re
import sys
import threading
import zipfile

PACK_NAME = "wc3_builtin.zip"
_lock = threading.Lock()
_state = {"zip": None, "tried": False, "names": None, "files": None, "stock": {}, "rows": None}


def pack_path():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(base, "assets", PACK_NAME), os.path.join(os.path.dirname(os.path.abspath(sys.argv[0] or ".")),
                                                                     "assets", PACK_NAME)):
        if os.path.isfile(p):
            return p
    return None


def _zip():
    with _lock:
        if not _state["tried"]:
            _state["tried"] = True
            p = pack_path()
            if p:
                try:
                    _state["zip"] = zipfile.ZipFile(p)
                    _state["names"] = set(_state["zip"].namelist())
                except Exception:
                    _state["zip"] = None
        return _state["zip"]


def available():
    return _zip() is not None


def status_text():
    """Thong bao ngan ve goi di kem (goi la TUY CHON): dung cho GUI / log."""
    if available():
        return "Gói icon gốc đi kèm: có (%d icon)" % icon_count()
    return ("Gói icon gốc đi kèm (assets/wc3_builtin.zip) không có – tool vẫn chạy bình thường; "
            "icon gốc của game hiện bằng chữ cái. Xem README để tự tạo gói bằng tools/build_builtin_pack.py.")


def reset(path=None):
    """Dung cho test: dong zip, nap lai (co the tro toi file khac)."""
    with _lock:
        if _state["zip"]:
            _state["zip"].close()
        _state.update(zip=None, tried=False, names=None, files=None, stock={}, rows=None)
        if path:
            _state["tried"] = True
            _state["zip"] = zipfile.ZipFile(path)
            _state["names"] = set(_state["zip"].namelist())


def disable():
    """Tat goi dong goc (dung cho test cac chuc nang khong lien quan)."""
    reset()
    _state["tried"] = True


def meta():
    z = _zip()
    if not z or "meta.json" not in _state["names"]:
        return {}
    import json
    try:
        return json.loads(z.read("meta.json").decode("utf-8"))
    except Exception:
        return {}


# ---------------------------------------------------------------- icon
_ICON_RX = re.compile(r"^(?:replaceabletextures\\)?(commandbuttons|passivebuttons)\\([^\\]+?)(?:\.(?:blp|tga|dds|png|jpg))?$")


def icon_key(path):
    """'ReplaceableTextures\\CommandButtons\\BTNFoo.tga' -> 'icons/commandbuttons/btnfoo.jpg' (hoac None)."""
    p = (path or "").strip().strip('"').replace("/", "\\").lower()
    m = _ICON_RX.match(p)
    return "icons/%s/%s.jpg" % m.groups() if m else None


def has_icon(path):
    k = icon_key(path)
    return bool(k) and _zip() is not None and k in _state["names"]


def icon_bytes(path):
    """JPEG 64x64 bytes cua icon goc, hoac None."""
    k = icon_key(path)
    z = _zip()
    if not k or z is None or k not in _state["names"]:
        return None
    with _lock:
        try:
            return z.read(k)
        except Exception:
            return None


def icon_count():
    z = _zip()
    return sum(1 for n in _state["names"] if n.startswith("icons/")) if z else 0


# ---------------------------------------------------------------- du lieu goc
class _F:
    """Giong ExtractedFile toi thieu (name, data, status) de dung chung code build_category."""
    def __init__(self, name, data):
        self.name, self.data, self.status = name, data, "ok"


def data_files():
    """[_F('Units\\HumanUnitFunc.txt', bytes), ...] (cache)."""
    if _state["files"] is None:
        z = _zip()
        out = []
        if z:
            for n in sorted(_state["names"]):
                if n.startswith("data/"):
                    try:
                        out.append(_F(n[5:].replace("/", "\\"), z.read(n)))
                    except Exception:
                        pass
        _state["files"] = out
    return _state["files"]


def stock_records(key):
    """{id: {name, uber, tip, desc, art, slkname}} cua object goc ('unit'|'item'|'ability'). Cache."""
    if key not in _state["stock"]:
        import wc3_lists
        files = data_files()
        recs = {}
        if files:
            for k, kind, slks, rx, _ in wc3_lists.LIST_CATS:
                if k == key:
                    if k == "ability":   # them Command*Func/Strings (Amov, Aatk, ...)
                        rx = re.compile(r"^units\\(\w*AbilityStrings|\w*AbilityFunc|Command(Strings|Func))\.txt$", re.I)
                    recs = wc3_lists.collect_recs(files, slks, rx, kind, {})
        _state["stock"][key] = recs
    return _state["stock"][key]


def stock_record(key, oid):
    return stock_records(key).get(oid)


def stock_unit_rows():
    """{unitID: {slk_col: value}} tu SLK goc (cache; tra ban sao nong de sua duoc)."""
    if _state["rows"] is None:
        import wc3_lists
        _state["rows"] = wc3_lists.slk_rows(data_files(), wc3_lists.UNIT_STAT_SLKS) if available() else {}
    return {k: dict(v) for k, v in _state["rows"].items()}
