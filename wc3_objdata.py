# -*- coding: utf-8 -*-
"""
wc3_objdata.py - Parse object data cua Warcraft 3 (w3u/w3t/w3a/w3b/w3d/w3h/w3q), war3map.wts, war3map.w3i.

* Ho tro format version 1/2/3 (3 = Reforged, co 'set flag').
* Tu dong do layout: file co/khong co level + data-pointer, co/khong co "sets" -> chon layout doc het file.
* Giai TRIGSTR_xxx bang war3map.wts.
* Bang dich field ID -> ten doc duoc, mo rong bang JSON (wc3_fields.json hoac duong dan tu chon).

API chinh:
    parsed = parse_object_file(data, "w3u")          # dict
    wts    = parse_wts(wts_bytes)                    # {int: str}
    fields = FieldTable(extra_json=None)             # fields.name("w3u", "unam") -> "Name"
    resolve_trigstr(parsed, wts)                     # them 'value_resolved' vao mod
    text   = format_objects_text(parsed, kind, fields, wts)
"""
import json
import os
import re
import struct
import sys

KIND_LABELS = {
    "w3u": "Units",
    "w3t": "Items",
    "w3a": "Abilities",
    "w3b": "Destructables",
    "w3d": "Doodads",
    "w3h": "Buffs",
    "w3q": "Upgrades",
}
KIND_VN = {
    "w3u": "Don vi (Units)", "w3t": "Vat pham (Items)", "w3a": "Ky nang (Abilities)",
    "w3b": "Vat the pha huy (Destructables)", "w3d": "Doodads", "w3h": "Buff", "w3q": "Nang cap (Upgrades)",
}
# file nao co level + data pointer trong moi modification
KINDS_WITH_LEVEL = {"w3a", "w3d", "w3q"}

VALUE_TYPE_NAMES = {0: "int", 1: "real", 2: "unreal", 3: "string", 4: "bool", 5: "char"}


class ObjParseError(Exception):
    pass


# ----------------------------------------------------------------------------
# Field-ID table
# ----------------------------------------------------------------------------
_BUILTIN_FIELDS = {
    "*": {},
    "w3u": {
        "unam": "Name", "ides": "Description", "utip": "Tooltip - Basic", "utub": "Tooltip - Extended",
        "uubs": "Tooltip - Extended (ubertip)", "upro": "Proper Names", "uhot": "Hotkey",
        "uico": "Icon - Game Interface", "umdl": "Model File", "uscb": "Scaling Value",
        "uhpm": "Hit Points Maximum (Base)", "uhpr": "Hit Points Regeneration Rate", "uhrt": "Hit Points Regeneration Type",
        "umpm": "Mana Maximum", "umpi": "Mana Initial Amount", "umpr": "Mana Regeneration",
        "udef": "Defense Base", "udty": "Defense Type", "uarm": "Armor Sound Type",
        "ua1b": "Attack 1 - Damage Base", "ua1d": "Attack 1 - Damage Number of Dice",
        "ua1s": "Attack 1 - Damage Sides per Die", "ua1t": "Attack 1 - Attack Type",
        "ua1w": "Attack 1 - Weapon Type", "ua1c": "Attack 1 - Cooldown Time", "ua1r": "Attack 1 - Range",
        "ua1z": "Attack 1 - Projectile Speed", "ua1m": "Attack 1 - Projectile Art",
        "ua2b": "Attack 2 - Damage Base", "ua2d": "Attack 2 - Damage Number of Dice",
        "ua2s": "Attack 2 - Damage Sides per Die", "ua2t": "Attack 2 - Attack Type",
        "ua2c": "Attack 2 - Cooldown Time", "ua2r": "Attack 2 - Range", "uaen": "Attacks Enabled",
        "umvs": "Movement - Speed Base", "umvt": "Movement - Type", "umvh": "Movement - Height",
        "usid": "Sight Radius (Day)", "usin": "Sight Radius (Night)", "ucol": "Collision Size",
        "ulev": "Level", "ugol": "Gold Cost", "ulum": "Lumber Cost", "ubld": "Build Time",
        "ufoo": "Food Cost", "ufma": "Food Produced", "urac": "Race", "utyp": "Unit Classification",
        "uabi": "Abilities - Normal", "uhab": "Abilities - Hero", "udaa": "Default Active Ability",
        "ubdg": "Is a Building", "uhom": "Hide Minimap Display", "uine": "Is a Hero?",
        "ustr": "Starting Strength", "uagi": "Starting Agility", "uint": "Starting Intelligence",
        "ustp": "Strength per Level", "uagp": "Agility per Level", "uinp": "Intelligence per Level",
        "upra": "Primary Attribute", "ubui": "Structures Built", "utra": "Units Trained",
        "ures": "Researches Available", "uupt": "Upgrades To", "useu": "Units Sold", "usei": "Items Sold",
        "umki": "Items Made", "upgr": "Upgrades Used", "ureq": "Requirements", "urqa": "Requirements - Levels",
        "udro": "Items Dropped", "ucbs": "Cast Backswing", "ucpt": "Cast Point", "ubpx": "Button Position X",
        "ubpy": "Button Position Y", "uwu1": "Attack 1 - Weapon Sound", "uitp": "Item Pickup?", "uprw": "Priority",
        "ufle": "Can Flee", "urev": "Revive - Time", "utar": "Targeted As", "umas": "Missile Arc",
        "ubpr": "Build Priority?", "ushu": "Shadow Image - Unit", "ushx": "Shadow Image - Width",
    },
    "w3t": {
        "unam": "Name", "ides": "Description", "utip": "Tooltip - Basic", "utub": "Tooltip - Extended",
        "iabi": "Abilities", "igol": "Gold Cost", "ilum": "Lumber Cost", "icla": "Classification",
        "iclb": "Class?", "iico": "Icon - Game Interface", "ifil": "Model Used", "iuse": "Number of Charges",
        "iper": "Perishable", "idrp": "Can be Dropped", "isel": "Can be Sold To Merchants",
        "ipaw": "Can be Sold By Merchants (Pawnable)", "ipow": "Use Automatically When Acquired",
        "iusa": "Actively Used", "ilev": "Level", "ipri": "Priority", "ihtp": "Hit Points",
        "idro": "Drop When Carrier Dies", "isto": "Stock Maximum", "isst": "Stock Start Delay",
        "istr": "Stock Replenish Interval", "iobx": "Level (Ability?)", "ihot": "Hotkey", "iscb": "Scaling Value",
        "ides_": "Description", "ukid": "Ability? (kid)", "uhot": "Hotkey", "ubpx": "Button Position X",
        "ubpy": "Button Position Y", "ureq": "Requirements", "irel": "Tintable?",
    },
    "w3a": {
        "anam": "Name", "ansf": "Name Editor Suffix", "aher": "Hero Ability", "aite": "Item Ability",
        "arac": "Race", "alev": "Levels", "areq": "Requirements", "arqa": "Requirements - Levels",
        "aart": "Icon - Normal", "aub1": "Tooltip - Normal - Extended", "atp1": "Tooltip - Normal",
        "aut1": "Tooltip - Turn Off", "auu1": "Tooltip - Turn Off - Extended", "ahky": "Hotkey - Normal",
        "auhk": "Hotkey - Turn Off", "abpx": "Button Position - Normal (X)", "abpy": "Button Position - Normal (Y)",
        "acat": "Art - Caster", "atat": "Art - Target", "aeat": "Art - Effect", "aspt": "Art - Special",
        "aani": "Animation Names", "aord": "Order String - Use/Turn On", "aoru": "Order String - Turn Off",
        "acdn": "Cooldown", "amcs": "Mana Cost", "aran": "Cast Range", "adur": "Duration - Normal",
        "ahdu": "Duration - Hero", "aare": "Area of Effect", "atar": "Targets Allowed", "abuf": "Buffs",
        "aeff": "Effects", "acas": "Casting Time", "ahtp": "Hit Points?", "ahdr": "Hero Duration?",
        "aher_": "Hero Ability", "ases": "Sound - Effect", "arlv": "Required Level", "aurl": "Item Level?",
    },
    "w3b": {
        "bnam": "Name", "bfil": "Model File", "bhps": "Hit Points", "bsel": "Selection Size?", "btar": "Targeted As",
        "bcat": "Category", "btlv": "Tileset Level?", "bmap": "Show in Minimap?", "bvcr": "Variation Count?",
        "bshd": "Shadow", "bmas": "Max Scale?", "bmis": "Min Scale?", "bflo": "Fixed Rotation?",
        "bsmm": "Selection Scale", "bfra": "Fogged?", "bdsn": "Display Name?", "buch": "Unit Classification?",
    },
    "w3d": {
        "dnam": "Name", "dfil": "Model File", "dcat": "Category", "dshd": "Shadow", "dsmm": "Selection Scale",
        "dmas": "Max Scale", "dmis": "Min Scale", "dvar": "Variations", "dflo": "Fixed Rotation",
        "dsel": "Selectable In Game", "dmap": "Show In Minimap", "dtyp": "Type?",
    },
    "w3h": {
        "fnam": "Name", "ftip": "Tooltip - Normal", "fube": "Tooltip - Normal - Extended", "fart": "Icon",
        "feff": "Effects", "ftat": "Art - Target", "fspd": "Special?", "fefs": "Effect Sound",
        "fsat": "Special Attach", "fdur": "Duration?",
    },
    "w3q": {
        "gnam": "Name", "gar1": "Icon", "gub1": "Tooltip - Extended", "gtp1": "Tooltip", "ghk1": "Hotkey",
        "glvl": "Levels", "grac": "Race", "gcls": "Class", "greq": "Requirements", "grqc": "Requirements - Levels",
        "gglb": "Gold Cost - Base", "gglm": "Gold Cost - Increment", "glmb": "Lumber Cost - Base",
        "glmm": "Lumber Cost - Increment", "gtib": "Time - Base", "gtim": "Time - Increment",
        "gef1": "Effect 1 - Type", "gba1": "Effect 1 - Base Value", "gmo1": "Effect 1 - Increment",
        "gco1": "Effect 1 - Code", "gef2": "Effect 2 - Type", "gba2": "Effect 2 - Base Value",
        "gmo2": "Effect 2 - Increment", "gco2": "Effect 2 - Code", "ginh": "Inherit Upgrade Classes",
        "gbpx": "Button Position X", "gbpy": "Button Position Y",
    },
}
DATA_LETTERS = "ABCDEFGHI"


class FieldTable:
    """Bang field-id -> ten. Ban dung san + file JSON mo rong.

    JSON dang:  {"*": {"abcd": "Ten chung"}, "w3u": {"unam": "Name"}, ...}
    hoac dict phang {"abcd": "Ten"} (ap dung cho moi loai file).
    """

    def __init__(self, extra_json=None):
        self.table = {k: dict(v) for k, v in _BUILTIN_FIELDS.items()}
        self.loaded_from = []
        paths = []
        # 1) ban dong goi (canh module / sys._MEIPASS khi chay .exe), 2) file canh .exe (nguoi dung sua duoc)
        cands = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "wc3_fields.json")]
        if getattr(sys, "frozen", False):
            if getattr(sys, "_MEIPASS", None):
                cands.insert(0, os.path.join(sys._MEIPASS, "wc3_fields.json"))
            cands.append(os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "wc3_fields.json"))
        for c in cands:
            if os.path.isfile(c) and c not in paths:
                paths.append(c)
        if extra_json:
            paths.append(extra_json)
        for p in paths:
            self.load_json(p)

    def load_json(self, path):
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return False
        self.merge(data)
        self.loaded_from.append(path)
        return True

    def merge(self, data):
        if not isinstance(data, dict):
            return
        flat = {k: v for k, v in data.items() if isinstance(v, str) and not k.startswith("_")}
        if flat:
            self.table["*"].update(flat)
        for kind, d in data.items():
            if isinstance(d, dict) and not kind.startswith("_"):
                self.table.setdefault(kind, {}).update({k: v for k, v in d.items() if isinstance(v, str)})

    def name(self, kind, field_id, data_ptr=None):
        """Ten doc duoc; neu khong biet tra ve chinh field_id. data_ptr khong anh huong ten (xem data_label)."""
        n = self.table.get(kind, {}).get(field_id) or self.table["*"].get(field_id)
        return n if n is not None else field_id

    @staticmethod
    def data_label(data_ptr):
        if data_ptr and 1 <= data_ptr <= 9:
            return "Data " + DATA_LETTERS[data_ptr - 1]
        return None

    def known(self, kind, field_id):
        return field_id in self.table.get(kind, {}) or field_id in self.table["*"]


# ----------------------------------------------------------------------------
# Binary parser
# ----------------------------------------------------------------------------
_ID_OK = re.compile(rb"^[\x20-\x7e\x80-\xff]{4}$|^\x00\x00\x00\x00$")


def _rawcode(b):
    return b.decode("latin-1").rstrip("\x00")


def _read_cstr(data, off, strict):
    end = data.find(b"\x00", off)
    if end < 0:
        if strict:
            raise ObjParseError("string khong ket thuc")
        return data[off:].decode("utf-8", "replace"), len(data)
    raw = data[off:end]
    try:
        s = raw.decode("utf-8")
    except UnicodeDecodeError:
        s = raw.decode("latin-1")
    return s, end + 1


def _parse_with_layout(data, kind, has_level, set_mode, strict=True, max_objs=1000000):
    """set_mode: 'none' (v1/2), 'sets' (setcount + [flag, modcount, mods]), 'flag' (flag + modcount + mods)."""
    n = len(data)
    if n < 12:
        raise ObjParseError("file qua nho")
    off = 4
    result = {"original": [], "custom": []}
    unpack = struct.unpack_from
    try:
        for table in ("original", "custom"):
            if off + 4 > n:
                if strict:
                    raise ObjParseError("thieu bang %s" % table)
                break
            count = unpack("<I", data, off)[0]
            off += 4
            if count > max_objs or (strict and count * 12 > n):
                raise ObjParseError("so object khong hop ly: %d" % count)
            objs = result[table]
            for _ in range(count):
                if off + 12 > n:
                    raise ObjParseError("cat ngang o object header")
                oid = data[off:off + 4]
                nid = data[off + 4:off + 8]
                if strict and (not _ID_OK.match(oid) or not _ID_OK.match(nid)):
                    raise ObjParseError("rawcode khong hop le tai 0x%X" % off)
                off += 8
                sets = []
                if set_mode == "sets":
                    nsets = unpack("<I", data, off)[0]
                    off += 4
                    if nsets > 16:
                        raise ObjParseError("so set khong hop ly")
                    set_list = nsets
                else:
                    set_list = 1
                for _s in range(set_list):
                    flag = None
                    if set_mode in ("sets", "flag"):
                        flag = unpack("<I", data, off)[0]
                        off += 4
                    mc = unpack("<I", data, off)[0]
                    off += 4
                    if mc > 100000:
                        raise ObjParseError("so modification khong hop ly: %d" % mc)
                    mods = []
                    for _m in range(mc):
                        if off + 8 > n:
                            raise ObjParseError("cat ngang o modification")
                        fid = data[off:off + 4]
                        if strict and not _ID_OK.match(fid):
                            raise ObjParseError("field id khong hop le tai 0x%X" % off)
                        typ = unpack("<I", data, off + 4)[0]
                        off += 8
                        if typ > 10:
                            raise ObjParseError("value type khong hop le: %d" % typ)
                        level = ptr = None
                        if has_level:
                            level, ptr = unpack("<II", data, off)
                            off += 8
                        if typ == 3:
                            value, off = _read_cstr(data, off, strict)
                        elif typ in (1, 2):
                            value = unpack("<f", data, off)[0]
                            off += 4
                            value = round(value, 5)
                        else:
                            value = unpack("<i", data, off)[0]
                            off += 4
                        off += 4  # end marker
                        if off > n:
                            raise ObjParseError("cat ngang o end marker")
                        mod = {"id": _rawcode(fid), "type": typ, "value": value}
                        if has_level:
                            mod["level"] = level
                            mod["data_ptr"] = ptr
                        mods.append(mod)
                    sets.append({"flag": flag, "modifications": mods})
                flat = [m for s in sets for m in s["modifications"]]
                o = {"old_id": _rawcode(oid), "new_id": _rawcode(nid) or None, "modifications": flat}
                if set_mode != "none":
                    o["sets"] = sets
                objs.append(o)
    except struct.error:
        raise ObjParseError("cat ngang giua chung (struct)")
    return result, off


def parse_object_file(data, kind, strict_fallback=True):
    """Parse 1 file object data. Tra ve dict:
    {kind, label, format_version, layout, original:[...], custom:[...], warnings:[...], ok:bool, bytes_left}
    """
    out = {"kind": kind, "label": KIND_LABELS.get(kind, kind), "size": len(data), "warnings": [],
           "original": [], "custom": [], "ok": False}
    if len(data) < 12:
        out["error"] = "File qua nho (%d byte)" % len(data)
        return out
    version = struct.unpack_from("<I", data, 0)[0]
    out["format_version"] = version
    if version > 10:
        out["warnings"].append("version la %d - khong giong format object data" % version)
    default_level = kind in KINDS_WITH_LEVEL
    default_sets = "sets" if version >= 3 else "none"
    layouts = [(default_level, default_sets)]
    for lv in (default_level, not default_level):
        for sm in ("none", "sets", "flag"):
            if (lv, sm) not in layouts:
                layouts.append((lv, sm))
    last_err = None
    for (lv, sm) in layouts:
        try:
            res, off = _parse_with_layout(data, kind, lv, sm, strict=True)
        except ObjParseError as e:
            last_err = e
            continue
        if off == len(data) or (off < len(data) and not any(data[off:])):
            out.update(res)
            out["layout"] = {"has_level": lv, "sets": sm}
            out["ok"] = True
            if (lv, sm) != layouts[0]:
                out["warnings"].append("layout khac du kien (level=%s, sets=%s) - map co the dung tool khac"
                                       % (lv, sm))
            return out
        # parse het nhung con byte thua
        last_err = ObjParseError("con %d byte thua sau khi parse" % (len(data) - off))
    # khong layout nao khop -> lenient parse voi layout mac dinh
    try:
        res, off = _parse_with_layout(data, kind, default_level, default_sets, strict=False)
        out.update(res)
        out["layout"] = {"has_level": default_level, "sets": default_sets}
        out["warnings"].append("parse khong tron ven: %s" % last_err)
        out["bytes_left"] = len(data) - off
    except ObjParseError as e:
        out["error"] = "Parse that bai: %s" % e
    return out


# ----------------------------------------------------------------------------
# WTS
# ----------------------------------------------------------------------------
_WTS_RE = re.compile(r"STRING\s+(\d+)\s*\r?\n(?:\s*//[^\n]*\n)*\s*\{\r?\n(.*?)\r?\n\s*\}", re.S)


def _decode_wts(data):
    """v4.21h: 1 vai byte UTF-8 hong (vd chuoi bi cat cut 0xE7 trong map 189565) truoc day lam CA FILE roi ve latin-1
    -> moi ten item thanh mojibake (DÅ©ng...). Gio: UTF-8 hop le gan het (byte loi it, <=0.1% va <5% ky tu phi ASCII) -> giu UTF-8, thay byte
    loi bang U+FFFD; neu khong thi thu GBK (map TQ cu), cuoi cung moi latin-1."""
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        pass
    text = data.decode("utf-8", "replace")
    bad = text.count("\ufffd")
    good = sum(1 for ch in text if ord(ch) > 127) - bad
    if bad <= max(2, len(data) // 1000) and good >= 20 * bad:
        return text
    try:
        return data.decode("gbk")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def parse_wts(data):
    """war3map.wts -> {int: str}"""
    if isinstance(data, (bytes, bytearray)):
        if data[:3] == b"\xef\xbb\xbf":
            data = data[3:]
        text = _decode_wts(bytes(data))
    else:
        text = data
    res = {}
    for m in _WTS_RE.finditer(text):
        res[int(m.group(1))] = m.group(2)
    return res


_TRIG_RE = re.compile(r"^TRIGSTR_0*(\d+)$")


def resolve_trigstr_value(value, wts):
    if isinstance(value, str) and wts:
        m = _TRIG_RE.match(value.strip())
        if m:
            return wts.get(int(m.group(1)))
    return None


def resolve_trigstr(parsed, wts):
    """Them mod['value_resolved'] cho cac string TRIGSTR_xxx tim thay trong wts. Tra ve so luong da giai."""
    n = 0
    for table in ("original", "custom"):
        for o in parsed.get(table, []):
            for m in o["modifications"]:
                if m["type"] == 3:
                    r = resolve_trigstr_value(m["value"], wts)
                    if r is not None:
                        m["value_resolved"] = r
                        n += 1
    return n


# ----------------------------------------------------------------------------
# Presentation helpers
# ----------------------------------------------------------------------------
NAME_FIELDS = {"w3u": "unam", "w3t": "unam", "w3a": "anam", "w3b": "bnam", "w3d": "dnam", "w3h": "fnam", "w3q": "gnam"}


def object_display_name(obj, kind):
    nf = NAME_FIELDS.get(kind)
    for m in obj["modifications"]:
        if m["id"] == nf and m["type"] == 3:
            return m.get("value_resolved", m["value"])
    return None


def object_id(obj):
    return obj["new_id"] or obj["old_id"]


def annotate_fields(parsed, fields):
    """Them mod['field'] (ten doc duoc) vao moi modification."""
    kind = parsed["kind"]
    for table in ("original", "custom"):
        for o in parsed.get(table, []):
            o["name"] = object_display_name(o, kind)
            for m in o["modifications"]:
                m["field"] = fields.name(kind, m["id"])
                dl = fields.data_label(m.get("data_ptr"))
                if dl:
                    m["data_label"] = dl


def _fmt_value(m):
    v = m["value"]
    if "value_resolved" in m:
        return "%r  (%s)" % (m["value_resolved"], v)
    if m["type"] == 3:
        return repr(v)
    if m["type"] == 4:
        return "%s (%s)" % (bool(v), v)
    return str(v)


def format_objects_text(parsed, fields=None, max_mods=None):
    """Doc duoc: liet ke object + modification."""
    fields = fields or FieldTable()
    kind = parsed["kind"]
    L = []
    title = KIND_VN.get(kind, kind)
    L.append("=" * 70)
    L.append("%s  [%s]   format version: %s" % (title, kind, parsed.get("format_version")))
    L.append("=" * 70)
    if parsed.get("error"):
        L.append("LOI: " + parsed["error"])
        return "\n".join(L)
    if parsed.get("layout"):
        L.append("layout: level/data-ptr=%s, sets=%s" % (parsed["layout"]["has_level"], parsed["layout"]["sets"]))
    for w in parsed.get("warnings", []):
        L.append("! " + w)
    L.append("Original (da sua): %d   |   Custom: %d" % (len(parsed["original"]), len(parsed["custom"])))
    L.append("")
    for table, head in (("original", "--- ORIGINAL OBJECTS (sua object goc) ---"),
                        ("custom", "--- CUSTOM OBJECTS (object moi) ---")):
        objs = parsed[table]
        if not objs:
            continue
        L.append(head)
        for o in objs:
            nm = o.get("name") or object_display_name(o, kind)
            if table == "custom":
                hdr = "[%s] dua tren %s" % (object_id(o), o["old_id"])
            else:
                hdr = "[%s]" % o["old_id"]
            if nm:
                hdr += "  \"%s\"" % nm
            hdr += "   (%d mod)" % len(o["modifications"])
            L.append(hdr)
            mods = o["modifications"]
            for i, m in enumerate(mods):
                if max_mods is not None and i >= max_mods:
                    L.append("    ... (+%d mod)" % (len(mods) - max_mods))
                    break
                fname = m.get("field") or fields.name(kind, m["id"])
                extra = ""
                if "level" in m:
                    dl = fields.data_label(m.get("data_ptr"))
                    extra = "  [level=%s%s]" % (m["level"], (", " + dl) if dl else
                                                (", ptr=%s" % m["data_ptr"] if m["data_ptr"] else ""))
                tname = VALUE_TYPE_NAMES.get(m["type"], "t%d" % m["type"])
                L.append("    %s  %s (%s)%s = %s" % (m["id"], fname if fname != m["id"] else "?", tname, extra,
                                                    _fmt_value(m)))
            L.append("")
    return "\n".join(L)


def objects_summary_lines(parsed, limit=30):
    kind = parsed["kind"]
    lines = ["=== %s ===" % parsed["label"]]
    if parsed.get("error"):
        lines.append("  LOI: " + parsed["error"])
        return lines
    lines.append("  Original: %d | Custom: %d | format v%s" % (len(parsed["original"]), len(parsed["custom"]),
                                                              parsed.get("format_version")))
    cnt = 0
    for table in ("original", "custom"):
        for o in parsed[table]:
            if cnt >= limit:
                break
            nm = o.get("name") or object_display_name(o, kind)
            ids = o["old_id"] + ((" -> " + o["new_id"]) if o["new_id"] else "")
            lines.append("  - %s%s (%d mods)" % (ids, (' "%s"' % nm) if nm else "", len(o["modifications"])))
            cnt += 1
    total = len(parsed["original"]) + len(parsed["custom"])
    if total > limit:
        lines.append("  ... (%d object nua - xem parsed/*.txt)" % (total - limit))
    return lines


# ----------------------------------------------------------------------------
# war3map.w3i (toi thieu)
# ----------------------------------------------------------------------------
def parse_w3i(data):
    try:
        ver = struct.unpack_from("<I", data, 0)[0]
        off = 4
        info = {"format_version": ver}
        info["map_saves"], info["editor_version"] = struct.unpack_from("<II", data, off)
        off += 8
        if ver >= 28:
            info["game_version"] = list(struct.unpack_from("<4I", data, off))
            off += 16
        for key in ("name", "author", "description", "recommended_players"):
            s, off = _read_cstr(data, off, False)
            info[key] = s
        return info
    except (struct.error, ValueError):
        return {"error": "khong doc duoc w3i"}
