# -*- coding: utf-8 -*-
"""
wc3_modmenu.py - Nhung "Mod Menu" vao map Warcraft III (war3map.j) de test map / choi solo.

Hai phien ban:
  1311 = Warcraft III 1.31.1 : giao dien Frame UI (BlzCreateFrameByType, khong can .fdf/.toc) + phim tat (mac dinh F7)
         + chat "-mod". 3 tab: Chi so (HP/Mana toi da, sat thuong, toc do danh, giap, toc do chay, STR/AGI/INT/Level)
         / Item / Unit (phan trang + o loc, bam de tao tai vi tri unit dang chon).
  127  = Warcraft III 1.27 (DZ): Dialog + ESC / chat "-mod" (khong dung Blz*). Chi so 1.27 lam duoc: STR/AGI/INT/Level,
         toc do chay, HP/Mana hien tai. (HP/Mana toi da, sat thuong, toc do danh, giap can Blz* cua 1.31.1.)

API:
    cat = build_catalog(res, include_builtin=False, version="1311")   # {"item": [(code, name)], "unit": [...], ...}
    code = generate(cat, version="1311", hotkey="F7")                  # ModMenuCode (globals + functions)
    text = inject(script_text, code)                                   # war3map.j moi
    rep = export(map_path, version="1311", hotkey="F7", ...)           # ghi <stem>_MOD_1311.w3x (khong dung map goc)

CLI:  python wc3_modmenu.py MAP.w3x --version 1311 --hotkey F7 [--builtin] [--ascii-ui] [-o OUT.w3x]
      (hoac: python wc3_rpg_analyzer.py --cli MAP.w3x --mod-menu 1311 ...)
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

import wc3_modmenu_jass as T

PREFIX = "wc3mm_"
CHUNK = 150           # so muc moi ham nap danh muc (ExecuteFunc -> moi ham 1 op-limit rieng)
FILTER_CHUNK = 100    # so muc moi lan loc (ExecuteFunc)
NAME_MAX = 48

VERSIONS = {
    "1311": {"label": "1.31.1 (Frame UI)", "game": "Warcraft III 1.31.1", "common": "common_1311.j",
             "blizzard": "blizzard_1311.j", "max_entries": 30000, "suffix": "_MOD_1311"},
    "127": {"label": "1.27 DZ (Dialog)", "game": "Warcraft III 1.27 (DZ)", "common": "common_127.j",
            "blizzard": "blizzard_127.j", "max_entries": 8000, "suffix": "_MOD_127"},
}
_VERSION_ALIASES = {"1311": "1311", "1.31.1": "1311", "1.31": "1311", "131": "1311", "31": "1311",
                    "127": "127", "1.27": "127", "1.27dz": "127", "127dz": "127", "dz": "127", "27": "127"}

# phim tat (1.31.1) -> hang so oskeytype trong common.j 1.31.1
HOTKEYS = {"F5": "OSKEY_F5", "F6": "OSKEY_F6", "F7": "OSKEY_F7", "F8": "OSKEY_F8", "F9": "OSKEY_F9",
           "F10": "OSKEY_F10", "F11": "OSKEY_F11", "F12": "OSKEY_F12", "INSERT": "OSKEY_INSERT",
           "HOME": "OSKEY_HOME", "END": "OSKEY_END", "DELETE": "OSKEY_DELETE", "PAGEUP": "OSKEY_PAGEUP",
           "PAGEDOWN": "OSKEY_PAGEDOWN", "TAB": "OSKEY_TAB"}
DEFAULT_HOTKEY = "F7"

# pjass: kiem tra nghiem cho code Mod Menu (module doc lap)
PJASS_STRICT = ["+shadow", "+rb", "+filter", "+checklongnames", "+checknumberliterals", "+checkstringlength"]


class ModMenuError(Exception):
    """Loi co thong bao tieng Viet de hien cho nguoi dung."""


# ----------------------------------------------------------------------------- tien ich
def normalize_version(v):
    k = str(v or "").strip().lower().replace(" ", "").replace("(dz)", "dz")
    if k in _VERSION_ALIASES:
        return _VERSION_ALIASES[k]
    raise ModMenuError("Phiên bản không hợp lệ: %r (chọn 1311 = 1.31.1 hoặc 127 = 1.27 DZ)" % v)


def normalize_hotkey(k):
    key = str(k or DEFAULT_HOTKEY).strip().upper().replace("OSKEY_", "")
    if key not in HOTKEYS:
        raise ModMenuError("Phím tắt không hợp lệ: %r (hỗ trợ: %s)" % (k, ", ".join(HOTKEYS)))
    return key


def strip_diacritics(s):
    s = (s or "").replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


_WC3_CODES = re.compile(r"\|c[0-9a-fA-F]{8}|\|r|\|n", re.I)
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


def clean_name(s, maxlen=NAME_MAX):
    """Ten hien thi: bo ma mau |cAARRGGBB / |r / |n, ky tu dieu khien, gom khoang trang, cat do dai."""
    s = "" if s is None else str(s)
    s = s.replace("\r\n", " ").replace("\n", " ").replace("\r", " ").replace("\\n", " ")
    s = _WC3_CODES.sub("", s)
    s = s.replace("|", "/")
    s = _CTRL.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > maxlen:
        s = s[:maxlen - 1].rstrip() + "…"
    return s


def jass_str(s):
    """Noi dung chuoi JASS an toan (khong gom dau ngoac kep bao ngoai)."""
    s = _CTRL.sub(" ", "" if s is None else str(s))
    return s.replace("\\", "\\\\").replace('"', '\\"')


def rawcode_int(code):
    """'I000' -> so nguyen (big-endian). None neu khong phai 4 ky tu ASCII in duoc."""
    if not isinstance(code, str) or len(code) != 4 or any(not (32 <= ord(c) < 127) for c in code):
        return None
    return int.from_bytes(code.encode("ascii"), "big")


# ----------------------------------------------------------------------------- danh muc
def _builtin_recs(key):
    try:
        import wc3_builtin
        if not wc3_builtin.available():
            return None
        return wc3_builtin.stock_records(key)
    except Exception:  # noqa: BLE001
        return None


def build_catalog(res, include_builtin=False, version="1311"):
    """-> {"item": [(code, name)], "unit": [(code, name)], "warnings": [...], "builtin_used": bool, "counts": {...}}
    Nguon: res.lists (object data w3t/w3u + SLK / *Strings.txt cua map, TRIGSTR da giai bang wts).
    include_builtin: them object goc cua game (goi assets/wc3_builtin.zip) neu co."""
    import wc3_lists
    ver = normalize_version(version)
    limit = VERSIONS[ver]["max_entries"]
    lists = getattr(res, "lists", None)
    if lists is None:
        lists = wc3_lists.build_lists(res)
    out = {"item": [], "unit": [], "warnings": [], "builtin_used": False,
           "counts": {"item": {"map": 0, "builtin": 0}, "unit": {"map": 0, "builtin": 0}}}
    custom_ids = {}
    for key, kind in (("item", "w3t"), ("unit", "w3u")):
        parsed = (getattr(res, "objects", None) or {}).get(kind) or {}
        custom_ids[key] = {(o.get("new_id") or o.get("old_id")) for o in parsed.get("custom", [])}
    builtin_missing = False
    for key in ("item", "unit"):
        seen = set()
        rows_custom, rows_map, rows_builtin = [], [], []
        skipped = 0
        for r in lists.get(key) or []:
            code = (r.get("id") or "").strip()
            if rawcode_int(code) is None:
                skipped += 1
                continue
            if code in seen:
                continue
            seen.add(code)
            name = clean_name(r.get("name")) or code
            (rows_custom if code in custom_ids[key] else rows_map).append((code, name))
        if include_builtin:
            stock = _builtin_recs(key)
            if stock is None:
                builtin_missing = True
            else:
                out["builtin_used"] = True
                for code in sorted(stock):
                    rec = stock[code]
                    if code in seen or rawcode_int(code) is None:
                        continue
                    name = clean_name(wc3_lists.clean_text(rec.get("name") or rec.get("slkname") or "", " "))
                    if not name:
                        continue
                    seen.add(code)
                    rows_builtin.append((code, name))
        rows = rows_custom + rows_map + rows_builtin
        if skipped:
            out["warnings"].append("%s: bỏ qua %d mục có rawcode không hợp lệ (không phải 4 ký tự ASCII)" % (key, skipped))
        if len(rows) > limit:
            out["warnings"].append("%s: %d mục > giới hạn mảng JASS của %s (%d) - chỉ giữ %d mục đầu" %
                                   (key, len(rows), VERSIONS[ver]["game"], limit, limit))
            rows = rows[:limit]
        out[key] = rows
        nb = len({c for c, _ in rows_builtin} & {c for c, _ in rows})
        out["counts"][key] = {"map": len(rows) - nb, "builtin": nb}
    if builtin_missing:
        out["warnings"].append("Không có gói dữ liệu gốc (assets/wc3_builtin.zip) - chỉ dùng object của map")
    return out


# ----------------------------------------------------------------------------- sinh JASS
class ModMenuCode:
    def __init__(self, version, hotkey, globals_text, functions_text, n_item, n_unit, chunk_names):
        self.version = version
        self.hotkey = hotkey
        self.globals_text = globals_text
        self.functions_text = functions_text
        self.n_item = n_item
        self.n_unit = n_unit
        self.chunk_names = chunk_names
        self.main_call = '    call ExecuteFunc("wc3mm_Init")'


def _fill(tpl, subs):
    def rep(m):
        k = m.group(1)
        if k not in subs:
            raise KeyError("thiếu token @@%s@@" % k)
        return subs[k]
    return re.sub(r"@@([A-Z0-9_]+)@@", rep, tpl)


def _catalog_chunks(rows, fn_add, tag, chunk):
    funcs, names = [], []
    for ci in range(0, len(rows), chunk):
        name = "wc3mm_Cat%s_%d" % (tag, ci // chunk)
        names.append(name)
        lines = ["function %s takes nothing returns nothing" % name]
        for code, nm in rows[ci:ci + chunk]:
            nm = clean_name(nm) or code
            lines.append('    call %s(%d, "%s", "%s")' % (fn_add, rawcode_int(code), jass_str(code), jass_str(nm)))
        lines.append("endfunction")
        lines.append("")
        funcs.append("\n".join(lines))
    return funcs, names


def generate(catalog, version="1311", hotkey=DEFAULT_HOTKEY, ascii_ui=False, chunk=CHUNK, filter_chunk=FILTER_CHUNK):
    """-> ModMenuCode. catalog: ket qua build_catalog (hoac dict {"item": [(code,name)], "unit": [...]})."""
    ver = normalize_version(version)
    hk = normalize_hotkey(hotkey)
    items = [(c, n) for c, n in (catalog.get("item") or []) if rawcode_int(c) is not None]
    units = [(c, n) for c, n in (catalog.get("unit") or []) if rawcode_int(c) is not None]
    texts = dict(T.TEXTS)
    subs = {k: jass_str(v) for k, v in texts.items()}
    subs.update({
        "VERSION_LABEL": VERSIONS[ver]["game"],
        "FCHUNK": str(int(filter_chunk)),
        "CHARSET": jass_str("".join(chr(c) for c in range(32, 127))),
        "HOTKEY": hk,
        "OSKEY": HOTKEYS[hk],
        "START_TAB": "1" if ver == "1311" else "0",
        "HP_IDX": "0" if ver == "1311" else "10",
        "MP_IDX": "1" if ver == "1311" else "11",
        "GETSTAT_EXTRA": T.GETSTAT_1311 if ver == "1311" else "",
        "SETSTAT_EXTRA": T.SETSTAT_1311 if ver == "1311" else "",
        "STATOK_EXTRA": "" if ver == "1311" else T.STATOK_127,
    })
    g = T.GLOBALS_COMMON + (T.GLOBALS_1311 if ver == "1311" else T.GLOBALS_127)
    fi, ni = _catalog_chunks(items, "wc3mm_AddI", "I", chunk)
    fu, nu = _catalog_chunks(units, "wc3mm_AddU", "U", chunk)
    init_cat = ["function wc3mm_InitCatalog takes nothing returns nothing"]
    init_cat += ['    call ExecuteFunc("%s")' % n for n in ni + nu]
    init_cat += ["endfunction", ""]
    parts = [T.CATALOG_HEAD] + fi + fu + ["\n".join(init_cat), T.CORE_A]
    if ver == "1311":
        parts += [T.B1_1311, T.CORE_C, T.B2_1311, T.CORE_D]
    else:
        parts += [T.B1_127, T.CORE_C, T.B2_127, T.CORE_D]
    funcs = _fill("\n".join(parts), subs)
    g = _fill(g, subs)
    # bo dong trong thua do token rong (GETSTAT_EXTRA...)
    funcs = re.sub(r"\n[ \t]*\n(?=[ \t]+\S)", "\n", funcs)
    if ascii_ui:
        funcs = strip_diacritics(funcs)
        g = strip_diacritics(g)
    return ModMenuCode(ver, hk, g, funcs, len(items), len(units), ni + nu)


# ----------------------------------------------------------------------------- chen vao war3map.j
_RE_MAIN = re.compile(r"^[ \t]*function[ \t]+main[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing[ \t]*(//.*)?$", re.M)
_RE_ENDFUNC = re.compile(r"^[ \t]*endfunction\b.*$", re.M)
_RE_GLOBALS = re.compile(r"^[ \t]*globals[ \t]*(//.*)?$", re.M)
_RE_ENDGLOBALS = re.compile(r"^[ \t]*endglobals[ \t]*(//.*)?$", re.M)
_RE_FIRST_FUNC = re.compile(r"^[ \t]*(constant[ \t]+)?function[ \t]+\w+", re.M)


def already_injected(script_text):
    return bool(re.search(r"\bwc3mm_\w+", script_text or ""))


def inject(script_text, code):
    """Chen globals truoc 'endglobals' (tao khoi globals neu map khong co), cac ham wc3mm_* ngay truoc
    'function main', va 'call ExecuteFunc("wc3mm_Init")' o cuoi main(). -> script moi (dong ket thuc \n)."""
    if script_text is None or not script_text.strip():
        raise ModMenuError("Script war3map.j rỗng - không nhúng được Mod Menu")
    text = script_text.replace("\r\n", "\n").replace("\r", "\n")
    if already_injected(text):
        raise ModMenuError("Map này đã được nhúng Mod Menu (đã có hàm/biến wc3mm_*) - hãy dùng map gốc")
    m_main = _RE_MAIN.search(text)
    if not m_main:
        raise ModMenuError("Không tìm thấy 'function main takes nothing returns nothing' trong war3map.j")
    m_end = _RE_ENDFUNC.search(text, m_main.end())
    if not m_end:
        raise ModMenuError("Hàm main() trong war3map.j không có 'endfunction'")
    # 1) ExecuteFunc o cuoi main (truoc endfunction cua main)
    text = text[:m_end.start()] + code.main_call + "\n" + text[m_end.start():]
    # 2) ham wc3mm_* ngay truoc main (goi native/BJ + ham cua chinh no, nen khong phu thuoc thu tu ham cua map)
    text = text[:m_main.start()] + code.functions_text.rstrip("\n") + "\n\n" + text[m_main.start():]
    # 3) globals
    m_g = _RE_GLOBALS.search(text)
    m_eg = _RE_ENDGLOBALS.search(text, m_g.end()) if m_g else None
    if m_g and m_eg:
        text = text[:m_eg.start()] + code.globals_text + text[m_eg.start():]
    else:
        m_f = _RE_FIRST_FUNC.search(text)
        pos = m_f.start() if m_f else 0
        text = text[:pos] + "globals\n" + code.globals_text + "endglobals\n\n" + text[pos:]
    return text


def standalone_script(code):
    """Script doc lap (chi Mod Menu + main toi thieu) de kiem tra bang pjass."""
    return ("globals\n" + code.globals_text + "endglobals\n\n" + code.functions_text.rstrip("\n") + "\n\n"
            "function main takes nothing returns nothing\n" + code.main_call + "\nendfunction\n")


def uses_blz(script_text):
    """Script co goi native Blz* (chi co tu 1.29+) ngoai chuoi / chu thich?"""
    t = re.sub(r'"(?:\\.|[^"\\])*"', '""', script_text or "")
    t = "\n".join(ln.split("//", 1)[0] for ln in t.splitlines())
    return bool(re.search(r"\bBlz[A-Z]\w*\s*\(", t))


def execfunc_problems(script_text):
    """ExecuteFunc("X") ma X khong ton tai / khong phai 'takes nothing returns nothing' -> game crash. -> list."""
    defs = set(re.findall(r"^[ \t]*(?:constant[ \t]+)?function[ \t]+(\w+)[ \t]+takes[ \t]+nothing[ \t]+returns[ \t]+nothing",
                          script_text, re.M))
    bad = []
    for name in re.findall(r'ExecuteFunc\(\s*"(\w+)"\s*\)', script_text):
        if name.startswith(PREFIX) and name not in defs:
            bad.append(name)
    return sorted(set(bad))


# ----------------------------------------------------------------------------- pjass
def data_dir():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "wc3tr", "data")


def find_pjass():
    p = os.path.join(data_dir(), "pjass")
    if os.path.isfile(p) and os.access(p, os.X_OK) and sys.platform.startswith("linux"):
        return p
    w = shutil.which("pjass")
    return w or None


def pjass_headers(version):
    ver = normalize_version(version)
    c = os.path.join(data_dir(), VERSIONS[ver]["common"])
    b = os.path.join(data_dir(), VERSIONS[ver]["blizzard"])
    if not (os.path.isfile(c) and os.path.isfile(b)):
        return None
    return c, b


def pjass_check(script_text, version, strict=True, timeout=120):
    """-> {"ok": bool, "output": str, "errors": int} hoac None neu khong co pjass / common.j."""
    exe = find_pjass()
    hdr = pjass_headers(version)
    if not exe or not hdr:
        return None
    fd, path = tempfile.mkstemp(suffix=".j", prefix="wc3mm_")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(script_text.encode("utf-8"))
        args = [exe, hdr[0], hdr[1]] + (PJASS_STRICT if strict else []) + [path]
        p = subprocess.run(args, capture_output=True, timeout=timeout)
        out = (p.stdout + p.stderr).decode("utf-8", "replace").replace(path, "war3map.j")
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    errs = [ln for ln in out.splitlines() if ln.strip() and not ln.startswith("Parse successful")]
    return {"ok": p.returncode == 0 and not errs, "output": out.strip(), "errors": len(errs)}


# ----------------------------------------------------------------------------- xuat map
def default_out_path(map_path, version, output_root=None):
    import wc3_extract as ex
    ver = normalize_version(version)
    stem, ext = os.path.splitext(os.path.basename(map_path))
    root = output_root or ex.default_output_root()
    return os.path.join(root, ex.safe_name(map_path) + "_data",
                        stem + VERSIONS[ver]["suffix"] + (ext.lower() if ext.lower() in (".w3x", ".w3m") else ".w3x"))


def _sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def check_script(res):
    """Kiem tra map co war3map.j doc/ghi lai duoc. Loi -> ModMenuError (tieng Viet)."""
    if res is None or not getattr(res, "files", None) or not any(f.status == "ok" for f in res.files):
        raise ModMenuError("Không đọc được map (không phải file MPQ .w3x/.w3m hợp lệ hoặc file hỏng)")
    name = res.script_name or ""
    low = name.lower()
    has_lua = any(f.status in ("ok", "failed") and f.name.lower().endswith("war3map.lua") for f in res.files)
    if not name and has_lua:
        raise ModMenuError("Map dùng Lua (war3map.lua) - Mod Menu hiện chỉ hỗ trợ map JASS (war3map.j)")
    if not name:
        raise ModMenuError("Không đọc được war3map.j trong map (thiếu script hoặc map bị mã hóa/bảo vệ) - "
                           "Mod Menu chỉ nhúng được vào map thường đọc được war3map.j")
    if low.endswith(".lua") or low.endswith("_war3map.lua"):
        raise ModMenuError("Map dùng Lua (war3map.lua) - Mod Menu hiện chỉ hỗ trợ map JASS (war3map.j)")
    if low.startswith("orphan_block"):
        raise ModMenuError("Script của map không có tên trong bảng hash (map bị bảo vệ/mã hóa) - "
                           "không ghi lại được war3map.j nên không nhúng được Mod Menu")
    if getattr(res, "script_lossy", False):
        raise ModMenuError("war3map.j có ký tự không phải UTF-8 - không ghi lại an toàn được")
    if not re.search(r"\bfunction\s+main\s+takes\s+nothing", res.script_text or ""):
        raise ModMenuError("war3map.j không có hàm main (script bị mã hóa/bảo vệ?) - không nhúng được Mod Menu")


def export(map_path, version="1311", hotkey=DEFAULT_HOTKEY, include_builtin=False, out_path=None, output_root=None,
           ascii_ui=False, res=None, validate=True, log=None):
    """Nhung Mod Menu va ghi map moi. Khong bao gio sua map goc. -> report dict."""
    import wc3_edit
    import wc3_extract as ex
    import wc3_mpq
    L = log or (lambda s: None)
    ver = normalize_version(version)
    hk = normalize_hotkey(hotkey)
    if not map_path or not os.path.isfile(map_path):
        raise ModMenuError("Không thấy file map: %s" % map_path)
    out_path = out_path or default_out_path(map_path, ver, output_root)
    if os.path.abspath(out_path) == os.path.abspath(map_path):
        raise ModMenuError("Không được ghi đè lên map gốc - hãy chọn tên file khác")
    src_sha = _sha1(map_path)
    if res is None:
        L("[*] Đọc map: %s" % map_path)
        res = ex.analyze(map_path, output_root or ex.default_output_root(), log=None, save=False)
    check_script(res)
    cat = build_catalog(res, include_builtin=include_builtin, version=ver)
    for w in cat["warnings"]:
        L("[!] " + w)
    L("[+] Danh mục: %d item, %d unit" % (len(cat["item"]), len(cat["unit"])))
    code = generate(cat, ver, hk, ascii_ui=ascii_ui)
    new_text = inject(res.script_text, code)
    bad = execfunc_problems(new_text)
    if bad:
        raise ModMenuError("Lỗi nội bộ: ExecuteFunc tới hàm không tồn tại: %s" % ", ".join(bad))
    rep = {"version": ver, "version_label": VERSIONS[ver]["label"], "hotkey": hk if ver == "1311" else None,
           "items": len(cat["item"]), "units": len(cat["unit"]), "builtin_used": cat["builtin_used"],
           "warnings": list(cat["warnings"]), "chunks": len(code.chunk_names), "pjass": None,
           "pjass_map": None, "out_path": out_path, "script_name": res.script_name}
    if ver == "127" and uses_blz(res.script_text):
        msg = "Script gốc của map đã dùng native Blz* (1.29+/1.31) - map này vốn không chạy được trên 1.27"
        rep["warnings"].append(msg)
        L("[!] " + msg)
    if validate:
        pm = pjass_check(standalone_script(code), ver, strict=True)
        rep["pjass"] = pm
        if pm is None:
            L("[*] Không có pjass trên máy này - bỏ qua kiểm tra cú pháp JASS")
        else:
            L("[+] pjass (Mod Menu, %s): %s" % (VERSIONS[ver]["game"], "OK" if pm["ok"] else "LỖI"))
            if not pm["ok"]:
                raise ModMenuError("Code Mod Menu không qua pjass (%s):\n%s" % (VERSIONS[ver]["game"], pm["output"][-2000:]))
            orig = pjass_check(res.script_text.replace("\r\n", "\n"), ver, strict=False)
            new = pjass_check(new_text, ver, strict=False)
            rep["pjass_map"] = {"original_ok": bool(orig and orig["ok"]), "modded_ok": bool(new and new["ok"]),
                                "output": (new or {}).get("output", "")}
            if orig and orig["ok"] and new and not new["ok"]:
                raise ModMenuError("war3map.j sau khi nhúng không qua pjass:\n%s" % new["output"][-2000:])
            if orig and not orig["ok"]:
                msg = ("war3map.j gốc của map không qua pjass với %s (map dùng native/cú pháp riêng?) - "
                       "vẫn xuất; phần Mod Menu đã kiểm tra riêng OK" % VERSIONS[ver]["game"])
                rep["warnings"].append(msg)
                L("[!] " + msg)
            else:
                L("[+] pjass (toàn bộ war3map.j sau khi nhúng): OK")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    ed = wc3_edit.MapEditor(res)
    ed.set_script(new_text)
    try:
        wrep = ed.save(out_path, log=L)
    except wc3_edit.EditError as e:
        raise ModMenuError(str(e))
    rep["warnings"] += list(wrep.get("warnings", []))
    # xac minh: map moi doc lai duoc va co Mod Menu; map goc khong doi
    try:
        with wc3_mpq.MPQArchive(out_path) as arc:
            data = arc.read_file(res.script_name)
        if b'ExecuteFunc("wc3mm_Init")' not in data:
            raise ModMenuError("Map xuất ra không chứa Mod Menu (ghi lỗi?)")
    except wc3_mpq.MPQError as e:
        raise ModMenuError("Không đọc lại được map vừa xuất: %s" % e)
    if _sha1(map_path) != src_sha:
        raise ModMenuError("Map gốc bị thay đổi ngoài ý muốn!")
    rep["out_size"] = os.path.getsize(out_path)
    L("[+] Đã xuất: %s" % out_path)
    return rep


def format_report(rep):
    lines = ["Mod Menu %s -> %s" % (rep["version_label"], rep["out_path"]),
             "  Item: %d · Unit: %d%s · %d hàm nạp danh mục" % (rep["items"], rep["units"],
                                                               " (có object gốc WC3)" if rep["builtin_used"] else "",
                                                               rep["chunks"])]
    if rep.get("hotkey"):
        lines.append("  Phím tắt: %s (hoặc gõ -mod)" % rep["hotkey"])
    else:
        lines.append("  Mở menu: ESC hoặc gõ -mod")
    pm = rep.get("pjass")
    if pm is None:
        lines.append("  pjass: không có trên máy này (bỏ qua)")
    else:
        lines.append("  pjass (Mod Menu): %s" % ("OK - 0 lỗi" if pm["ok"] else "%d lỗi" % pm["errors"]))
        mp = rep.get("pjass_map") or {}
        if mp:
            lines.append("  pjass (toàn bộ war3map.j): %s" % ("OK" if mp.get("modded_ok") else
                                                            "map gốc vốn không qua pjass" if not mp.get("original_ok")
                                                            else "LỖI"))
    for w in rep.get("warnings", []):
        lines.append("  [!] " + w)
    return "\n".join(lines)


# ----------------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description="Nhúng Mod Menu vào map Warcraft III (xuất map mới, không sửa map gốc)")
    ap.add_argument("map", help="map .w3x/.w3m (JASS, đọc được war3map.j)")
    ap.add_argument("--version", "--mod-menu", dest="version", default="1311",
                    help="1311 = 1.31.1 Frame UI (mặc định) | 127 = 1.27 DZ Dialog")
    ap.add_argument("--hotkey", "--mod-hotkey", dest="hotkey", default=DEFAULT_HOTKEY,
                    help="phím bật/tắt (1.31.1): %s (mặc định F7)" % ", ".join(HOTKEYS))
    ap.add_argument("--builtin", "--mod-builtin", dest="builtin", action="store_true",
                    help="thêm item/unit gốc của WC3 (cần assets/wc3_builtin.zip)")
    ap.add_argument("--ascii-ui", "--mod-ascii", dest="ascii_ui", action="store_true",
                    help="chữ trong menu không dấu (khi font game không hiện được tiếng Việt)")
    ap.add_argument("-o", "--out", "--mod-out", dest="out", default=None, help="đường dẫn map xuất ra")
    ap.add_argument("--output-root", default=None, help="thư mục gốc wc3_output (mặc định cạnh tool)")
    ap.add_argument("--no-validate", action="store_true", help="bỏ kiểm tra pjass")
    ap.add_argument("-q", "--quiet", action="store_true")
    a = ap.parse_args(argv)
    try:
        if sys.stdout and sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    try:
        rep = export(a.map, version=a.version, hotkey=a.hotkey, include_builtin=a.builtin, out_path=a.out,
                     output_root=a.output_root, ascii_ui=a.ascii_ui, validate=not a.no_validate,
                     log=None if a.quiet else print)
    except ModMenuError as e:
        print("[!] Lỗi: %s" % e)
        return 2
    except OSError as e:
        print("[!] Lỗi ghi/đọc file: %s" % e)
        return 2
    print(format_report(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
