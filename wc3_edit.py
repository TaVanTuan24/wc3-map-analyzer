"""Sua map: chi so unit / item / ability (object data) + script, roi ghi map moi (wc3_mpq_writer).

MapEditor(res) dung ket qua phan tich (AnalysisResult). Moi sua doi la (kind, obj_id, field_id, level) -> gia tri.
Ghi: object data cua map (w3u/w3t/w3a) duoc sua bang wc3_objwriter (giu byte cac phan khong sua),
script thay bang text moi; moi file khac chep nguyen. Khong bao gio ghi de map goc.
"""
import json
import os
import re

import wc3_builtin
import wc3_lists
import wc3_objdata as od
import wc3_objwriter as ow
import wc3_slk

KIND_OF = {"unit": "w3u", "item": "w3t", "ability": "w3a"}
FILE_OF = {"w3u": "war3map.w3u", "w3t": "war3map.w3t", "w3a": "war3map.w3a"}
META_SLK = {"w3u": "UnitMetaData.slk", "w3t": "UnitMetaData.slk", "w3a": "AbilityMetaData.slk",
            "unit": "UnitMetaData.slk", "item": "UnitMetaData.slk", "ability": "AbilityMetaData.slk"}
LETTERS = "ABCDEFGHI"

# Form "than thien": (field_id, nhan tieng Viet)
COMMON_FIELDS = {
    "unit": [("unam", "Tên"), ("utub", "Mô tả (tooltip mở rộng)"), ("uhpm", "Máu (HP)"), ("umpm", "Mana"),
             ("udef", "Giáp"), ("ua1b", "Sát thương cơ bản"), ("ua1d", "Số xúc xắc"), ("ua1s", "Mặt xúc xắc"),
             ("ua1c", "Hồi chiêu đánh"), ("ua1r", "Tầm đánh"), ("umvs", "Tốc chạy"),
             ("ustr", "STR"), ("uagi", "AGI"), ("uint", "INT"),
             ("ustp", "STR mỗi cấp"), ("uagp", "AGI mỗi cấp"), ("uinp", "INT mỗi cấp"), ("upra", "Thuộc tính chính"),
             ("uabi", "Ability"), ("uhab", "Kỹ năng hero")],
    "item": [("unam", "Tên"), ("ides", "Mô tả"), ("utub", "Tooltip mở rộng"), ("igol", "Giá vàng"),
             ("iabi", "Ability"), ("iuse", "Số lần dùng (charges)")],
    "ability": [("anam", "Tên"), ("atp1", "Tooltip"), ("aub1", "Mô tả (tooltip mở rộng)"), ("acdn", "Hồi chiêu"),
                ("amcs", "Mana"), ("aare", "Vùng ảnh hưởng"), ("adur", "Thời gian"), ("ahdu", "Thời gian (hero)")],
}
LIST_FIELDS = {"uabi", "uhab", "iabi"}
# Nhan tieng Viet cho field du lieu hay gap cua ability (ID meta rieng theo tung ability goc)
VN_LABELS = {
    "Iatt": "Tăng sát thương", "Idef": "Tăng giáp", "Ilif": "Tăng máu tối đa", "Iman": "Tăng mana tối đa",
    "Istr": "Tăng STR", "Iagi": "Tăng AGI", "Iint": "Tăng INT", "Ihpg": "Hồi máu", "Impg": "Hồi mana",
    "Ihps": "Hồi máu", "Imps": "Hồi mana", "Isx1": "Tăng tốc đánh (%)", "Imvb": "Tăng tốc chạy",
    "Ihpr": "Hồi máu mỗi giây", "Imrp": "Hồi mana (%)", "Ixpg": "Kinh nghiệm nhận", "Ilev": "Số cấp tăng",
    "Hhb1": "Lượng hồi máu", "Hbz2": "Sát thương mỗi đợt", "Htb1": "Sát thương", "Hfs1": "Sát thương",
    "Hmt1": "Số mục tiêu", "Oww1": "Sát thương mỗi giây", "Ocr1": "Tỉ lệ chí mạng (%)", "Ocr2": "Hệ số chí mạng",
    "Ucs1": "Sát thương", "Udc1": "Lượng hồi / sát thương", "Uim1": "Sát thương", "Nfd1": "Sát thương",
    "Ahea": "Lượng hồi máu", "Arej": "Lượng hồi máu", "Arpl": "Lượng hồi máu", "Ablo": "Tăng tốc đánh",
}

RAWCODE_RX = re.compile(r"^[\x21-\x7e]{4}$")


class EditError(Exception):
    pass


def meta_type_code(t):
    t = (t or "").strip()
    if t == "real":
        return ow.TYPE_REAL
    if t == "unreal":
        return ow.TYPE_UNREAL
    if t in ("int", "bool") or t.endswith(("Int", "Flags", "Bits")) or t in (
            "attackBits", "channelType", "channelFlags", "deathType", "detectionType", "spellDetail", "teamColor",
            "techAvail", "versionFlags", "fullFlags", "interactionFlags", "pickFlags", "silenceFlags", "stackFlags",
            "morphFlags", "itemClass"):
        return ow.TYPE_INT if t not in ("itemClass",) else ow.TYPE_STRING
    return ow.TYPE_STRING


def _meta_rows(kind):
    files = {f.name.lower(): f for f in wc3_builtin.data_files()}
    f = files.get("units\\" + META_SLK[kind].lower())
    if not f:
        return {}
    t = wc3_slk.parse_slk(f.data)
    h = t[0]
    return {r[0]: dict(zip(h, r)) for r in t[1:] if r and r[0]}


_META = {}


def meta(kind):
    if kind not in _META:
        _META[kind] = _meta_rows(kind)
    return _META[kind]


_WES = {}


def wes():
    """WESTRING_* -> chu (WorldEditStrings.txt enUS trong goi du lieu goc)."""
    if not _WES:
        f = next((x for x in wc3_builtin.data_files() if x.name.lower() == "ui\\worldeditstrings.txt"), None)
        d = {}
        if f is not None:
            for ln in f.data.decode("utf-8", "replace").splitlines():
                if "=" in ln:
                    k, v = ln.split("=", 1)
                    d[k.strip()] = v.strip().strip('"')
        _WES["d"] = d
    return _WES["d"]


def _split_profile(v):
    """'"a,b",c' -> ['a,b','c'] (gia tri nhieu cap trong *Strings.txt)."""
    out, cur, q = [], "", False
    for ch in str(v):
        if ch == '"':
            q = not q
        elif ch == "," and not q:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return out


class MapEditor:
    def __init__(self, res):
        self.res = res
        self.map_path = res.map_path
        self.edits = {}          # (kind, oid, fid, level) -> value
        self.script_text = None  # None = khong sua
        self._objfiles = {}
        self._slk = {}
        self._prof = {}
        self._docs = {}
        self.last_targets = {}
        self.fields = od.FieldTable()

    # ---- du lieu goc (SLK + profile: map de len du lieu game)
    def _files(self):
        return [f for f in self.res.files if f.status == "ok" and f.data]

    def slk_rows(self, slk):
        if slk not in self._slk:
            name = slk if slk.lower().endswith(".slk") else slk + ".slk"
            rows = {}
            for src in (wc3_builtin.data_files(), self._files()):
                for i, r in wc3_lists.slk_rows(src, [name]).items():
                    rows.setdefault(i, {}).update(r)
            self._slk[slk] = rows
        return self._slk[slk]

    def profile(self):
        if not self._prof:
            prof = {}
            rx = re.compile(r"^units\\\w*(Strings|Func)\.txt$", re.I)
            for src in (wc3_builtin.data_files(), self._files()):
                for f in src:
                    if rx.match(f.name):
                        for oid, kv in wc3_slk.parse_profile_txt(f.data).items():
                            prof.setdefault(oid, {}).update({k: v for k, v in kv.items() if v not in (None, "")})
            self._prof = prof
        return self._prof

    def objfile(self, kind):
        if kind not in self._objfiles:
            name = FILE_OF[kind]
            f = next((x for x in self.res.files if x.name.lower() == name and x.status == "ok" and x.data is not None),
                     None)
            try:
                self._objfiles[kind] = ow.ObjectFile(f.data, kind) if f is not None else ow.ObjectFile.empty(kind)
            except ow.ObjWriteError as e:
                raise EditError(str(e))
        return self._objfiles[kind]

    # ---- thong tin field
    def base_id(self, kind, oid):
        """ID object goc (custom -> old_id)."""
        o = self.objfile(kind).find(oid)
        if o is not None and o.table == "custom":
            return o.oid.decode("latin-1")
        return oid

    def ability_code(self, oid):
        b = self.base_id("w3a", oid)
        for rows in (self.slk_rows("AbilityData"),):
            r = rows.get(oid) or rows.get(b) or {}
            if r.get("code"):
                return str(r["code"])
        return b

    def levels(self, kind, oid):
        if kind != "w3a":
            return 1
        v = self.value(kind, oid, "alev")
        try:
            return max(1, min(100, int(float(v))))
        except (TypeError, ValueError):
            o = self.objfile(kind).find(oid)      # khong co alev: lay cap cao nhat trong object data
            lv = [x.level or 0 for _f, mods in (o.sets if o else []) for x in mods]
            return max([1] + [min(100, x) for x in lv])

    def _od_field(self, kind, fid):
        """(co cap?, data_ptr) suy tu object data cua map khi meta khong co field nay."""
        b = fid.encode("latin-1")
        of = self.objfile(kind)
        for o in of.tables["original"] + of.tables["custom"]:
            for _f, mods in o.sets:
                for x in mods:
                    if x.fid == b:
                        return (x.level or 0) > 0, x.ptr or 0
        return False, 0

    def field_info(self, kind, fid):
        m = meta(kind).get(fid, {})
        leveled = kind == "w3a" and str(m.get("repeat") or "0") not in ("0", "")
        data = int(m.get("data") or 0) if str(m.get("data") or "0").isdigit() else 0
        if not m and kind == "w3a":
            leveled, data = self._od_field(kind, fid)
        return {"id": fid, "label": self.label(kind, fid, m), "type": self.field_type(kind, fid, m),
                "leveled": leveled, "data": data, "meta": m}

    def label(self, kind, fid, m=None):
        if fid in VN_LABELS:
            return VN_LABELS[fid]
        n = self.fields.name(kind, fid)
        if n != fid and not re.match(r"^Data[A-I]\d?$", n):
            return n
        m = m if m is not None else meta(kind).get(fid, {})
        w = wes().get(str(m.get("displayName") or ""))
        if w:
            return w
        f = m.get("field") or fid
        if m.get("data") and str(m.get("data")) not in ("0", ""):
            f = "Data" + LETTERS[int(m["data"]) - 1]
        return f

    def field_type(self, kind, fid, m=None):
        t = self.objfile(kind).type_of(fid)
        if t is not None:
            return t
        m = m if m is not None else meta(kind).get(fid)
        if m:
            return meta_type_code(m.get("type"))
        return None

    def fields_for(self, kind, oid):
        """Danh sach field ID ap dung cho object (bang sua tong quat)."""
        rows = meta(kind)
        out = []
        if kind == "w3a":
            code = self.ability_code(oid)
            for fid, m in rows.items():
                spec = [s for s in str(m.get("useSpecific") or "").split(",") if s]
                notspec = [s for s in str(m.get("notSpecific") or "").split(",") if s]
                if (not spec and code not in notspec) or code in spec:
                    out.append(fid)
        else:
            want = ("useItem",) if kind == "w3t" else ("useUnit", "useHero", "useBuilding")
            for fid, m in rows.items():
                if any(str(m.get(k) or "0") == "1" for k in want):
                    out.append(fid)
        # them field da co trong object data ma meta khong biet
        o = self.objfile(kind).find(oid)
        if o is not None:
            for _f, mods in o.sets:
                for x in mods:
                    f = x.fid.decode("latin-1")
                    if f not in out:
                        out.append(f)
        return sorted(out, key=lambda f: (str(rows.get(f, {}).get("category") or "~"), self.label(kind, f)))

    def base_value(self, kind, oid, fid, level=0):
        """Gia tri tu SLK / *.txt (khong tinh object data)."""
        m = meta(kind).get(fid)
        if not m:
            return None
        ids = [oid, self.base_id(kind, oid)]
        slk = m.get("slk") or ""
        field = m.get("field") or ""
        rep = str(m.get("repeat") or "0") not in ("0", "")
        if slk == "Profile":
            prof = self.profile()
            for i in ids:
                sec = prof.get(i, {})
                v = sec.get(field)
                if v is None:
                    v = next((vv for kk, vv in sec.items() if kk.lower() == field.lower()), None)
                if v is not None:
                    parts = _split_profile(v)
                    idx = (level - 1) if (rep and level) else int(m.get("index") or 0)
                    if idx < 0:
                        return parts[0] if len(parts) == 1 else v
                    return parts[idx] if idx < len(parts) else parts[-1]
            return None
        col = field
        if m.get("data") and str(m["data"]) not in ("0", ""):
            col = "Data" + LETTERS[int(m["data"]) - 1]
        if rep:
            col += str(max(1, level))
        rows = self.slk_rows(slk)
        for i in ids:
            r = rows.get(i)
            if r and col in r:
                return r[col]
        return None

    def od_value(self, kind, oid, fid, level=0):
        lv = level if self.field_info(kind, fid)["leveled"] else 0
        try:
            return self.objfile(kind).get(oid, fid, lv)
        except ow.ObjWriteError:
            return None

    def value(self, kind, oid, fid, level=0):
        k = (kind, oid, fid, level if self.field_info(kind, fid)["leveled"] else 0)
        if k in self.edits:
            return self.edits[k]
        v = self.od_value(kind, oid, fid, level)
        return v if v is not None else self.base_value(kind, oid, fid, level)

    def level_key(self, kind, fid, level):
        return level if self.field_info(kind, fid)["leveled"] else 0

    def orig_value(self, kind, oid, fid, level=0):
        """Gia tri trong map goc (truoc khi sua)."""
        v = self.od_value(kind, oid, fid, level)
        return v if v is not None else self.base_value(kind, oid, fid, level)

    def changed_count(self, kind=None, oid=None):
        return sum(1 for k in self.edits if (kind is None or k[0] == kind) and (oid is None or k[1] == oid))

    # ---- sua
    def validate(self, kind, fid, value):
        info = self.field_info(kind, fid)
        t = info["type"]
        if t is None:
            raise EditError("Không biết kiểu của field %s" % fid)
        if fid in LIST_FIELDS:
            ids = [x.strip() for x in str(value).split(",") if x.strip()]
            for x in ids:
                if not RAWCODE_RX.match(x):
                    raise EditError("Raw ID ability không hợp lệ: %r (cần đúng 4 ký tự)" % x)
            return ",".join(ids)
        if fid == "upra" and str(value).upper() not in ("STR", "AGI", "INT", "_", ""):
            raise EditError("Thuộc tính chính phải là STR / AGI / INT")
        try:
            ow.encode_value(t, value)
        except ow.ObjWriteError as e:
            raise EditError(str(e))
        if t == ow.TYPE_INT:
            return int(float(value))
        if t in (ow.TYPE_REAL, ow.TYPE_UNREAL):
            return float(value)
        return str(value).upper() if fid == "upra" else str(value)

    BASE_SLK = {"w3u": ("UnitData", "UnitBalance", "UnitUI"), "w3t": ("ItemData",), "w3a": ("AbilityData",)}

    def exists(self, kind, oid):
        """Object co trong map (object data / SLK cua map) hoac trong du lieu game goc."""
        if self.objfile(kind).find(oid) is not None:
            return True
        return any(oid in self.slk_rows(s) for s in self.BASE_SLK[kind])

    def set(self, kind, oid, fid, value, level=0):
        if not RAWCODE_RX.match(oid or ""):
            raise EditError("Raw ID object không hợp lệ: %r" % oid)
        if not self.exists(kind, oid):
            raise EditError("Không có object %s trong map / dữ liệu game" % oid)
        v = self.validate(kind, fid, value)
        lv = level if self.field_info(kind, fid)["leveled"] else 0
        if self.field_info(kind, fid)["leveled"] and lv < 1:
            raise EditError("Field %s theo cấp - cần level >= 1" % fid)
        self.edits[(kind, oid, fid, lv)] = v
        return v

    def revert(self, kind, oid, fid=None, level=None):
        for k in list(self.edits):
            if k[0] == kind and k[1] == oid and (fid is None or k[2] == fid) and (level is None or k[3] == level):
                del self.edits[k]

    def is_changed(self, kind, oid, fid=None):
        return any(k[0] == kind and k[1] == oid and (fid is None or k[2] == fid) for k in self.edits)

    def set_script(self, text):
        self.script_text = text

    def dirty(self):
        return bool(self.edits) or (self.script_text is not None and self.script_text != (self.res.script_text or ""))

    # ---- ghi
    # ---- noi luu that su cua 1 field
    def _map_file(self, name):
        low = name.lower()
        return next((f for f in self._files() if f.name.lower() == low), None)

    def _doc(self, name, cls):
        key = ("doc", name.lower())
        if key not in self._docs:
            f = self._map_file(name)
            self._docs[key] = cls(f.data) if f is not None else None
        return self._docs[key]

    def target(self, kind, oid, fid, level=0):
        """Noi ghi field: ("od",) object data | ("slk", file, cot) | ("txt", file, key, index).
        Uu tien: field da co trong object data -> object data; object custom -> object data;
        object dinh nghia trong SLK / txt cua map (map dang w3x2lni slk) -> sua thang SLK / txt (game doc chac chan);
        con lai (object goc cua game) -> object data."""
        import wc3_slkwriter as sw
        of = self.objfile(kind)
        lv = self.level_key(kind, fid, level)
        o = of.find(oid)
        if o is not None and (o.table == "custom" or of.get(oid, fid, lv) is not None):
            return ("od",)
        m = meta(kind).get(fid)
        if not m:
            return ("od",)
        slk = str(m.get("slk") or "")
        field = str(m.get("field") or "")
        rep = str(m.get("repeat") or "0") not in ("0", "")
        if slk == "Profile":
            idx = (level - 1) if (rep and level) else int(m.get("index") or 0)
            rx = re.compile(r"^units\\\w*(strings|func)\.txt$", re.I)
            cands = [f for f in self._files() if rx.match(f.name)]
            with_sec = []
            for f in cands:
                d = self._doc(f.name, sw.TxtDoc)
                if d is not None and d.has_section(oid):
                    if d.find_key(oid, field) is not None:
                        return ("txt", f.name, field, idx)
                    with_sec.append(f.name)
            if with_sec:
                pref = [n for n in with_sec if n.lower().endswith("strings.txt")] if m.get("type") == "string" else []
                return ("txt", (pref or with_sec)[0], field, idx)
            return ("od",)
        if rep and level > 4:
            return ("od",)     # SLK cua game chi co 4 cot cap (w3x2lni cung dua cap 5+ vao w3a)
        col = field
        if m.get("data") and str(m["data"]) not in ("0", ""):
            col = "Data" + LETTERS[int(m["data"]) - 1]
        if rep:
            col += str(max(1, level))
        name = "Units\\%s.slk" % slk
        d = self._doc(name, sw.SlkDoc)
        if d is not None and d.has_row(oid):
            return ("slk", self._map_file(name).name, col)
        return ("od",)

    def target_text(self, kind, oid, fid, level=0):
        t = self.target(kind, oid, fid, level)
        if t[0] == "od":
            return "object data (%s)" % FILE_OF[kind]
        if t[0] == "slk":
            return "%s, cột %s" % (t[1], t[2])
        return "%s, khoá %s%s" % (t[1], t[2], (" [%d]" % t[3]) if t[3] is not None and t[3] >= 0 else "")

    def build_replacements(self):
        import wc3_slkwriter as sw
        rep = {}
        self._docs = {}
        self.last_targets = {}
        kinds = sorted({k[0] for k in self.edits})
        od_kinds = set()
        for kind in kinds:
            f = self.objfile(kind)
            for (kd, oid, fid, lv), v in sorted(self.edits.items()):
                if kd != kind:
                    continue
                info = self.field_info(kind, fid)
                t = self.target(kind, oid, fid, lv)
                self.last_targets[(kd, oid, fid, lv)] = t
                try:
                    if t[0] == "slk":
                        d = self._doc(t[1], sw.SlkDoc)
                        sv = v
                        if info["type"] == ow.TYPE_STRING:
                            sv = str(v) if str(v) != "" else "_"
                        elif info["type"] in (ow.TYPE_REAL, ow.TYPE_UNREAL):
                            sv = float(v)
                        else:
                            sv = int(v)
                        d.set(oid, t[2], sv)
                        rep[t[1]] = d.serialize()
                        continue
                    if t[0] == "txt":
                        d = self._doc(t[1], sw.TxtDoc)
                        d.set(oid, t[2], self._txt_value(info, v), t[3])
                        rep[t[1]] = d.serialize()
                        continue
                except sw.SlkError as e:
                    raise EditError("%s %s: %s" % (oid, fid, e))
                f.set(oid, fid, v, info["type"], level=lv, data_ptr=info["data"] if kind == "w3a" else 0)
                od_kinds.add(kind)
            if kind in od_kinds:
                rep[FILE_OF[kind]] = f.serialize()
        if self.script_text is not None and self.script_text != (self.res.script_text or ""):
            if getattr(self.res, "script_lossy", False):
                raise EditError("Script có ký tự không phải UTF-8 - không ghi lại an toàn được (sửa object vẫn được)")
            name = self.res.script_name or "war3map.j"
            if name.startswith("orphan_block"):
                raise EditError("Script của map không có tên trong bảng hash (map bảo vệ) - không ghi lại được script")
            enc = getattr(self.res, "script_encoding", None) or "utf-8"
            rep[name] = self.script_text.replace("\r\n", "\n").replace("\n", "\r\n").encode(enc, "replace") \
                if b"\r\n" in self._orig_script_bytes() else self.script_text.encode(enc, "replace")
        self._objfiles = {}     # lan sau doc lai tu dau (cac set() o tren da ap vao ban sao)
        self._docs = {}
        return rep

    @staticmethod
    def _txt_value(info, v):
        if info["type"] in (ow.TYPE_REAL, ow.TYPE_UNREAL):
            x = ("%.4f" % float(v)).rstrip("0").rstrip(".")
            return x or "0"
        return str(v)

    def _orig_script_bytes(self):
        name = (self.res.script_name or "").lower()
        f = next((x for x in self.res.files if x.name.lower() == name and x.data), None)
        return f.data if f else b""

    def save(self, out_path, log=None):
        import wc3_mpq_writer
        if os.path.abspath(out_path) == os.path.abspath(self.map_path):
            raise EditError("Không được ghi đè map gốc - hãy lưu thành file khác")
        rep = self.build_replacements()
        known = [f.name for f in self.res.files if not f.name.startswith("orphan_block")]
        try:
            return wc3_mpq_writer.rebuild_map(self.map_path, out_path, rep, known_names=known, log=log)
        except wc3_mpq_writer.MPQWriteError as e:
            raise EditError(str(e))

    # ---- JSON (CLI --apply-edits)
    def apply_json(self, data):
        """{"unit": {"H00X": {"uhpm": 500, "ustr": 10}}, "ability": {"A02A": {"acdn": {"1": 5.0}}},
            "script_replace": [["tim", "thay"]], "script": "toan bo script"}"""
        n = 0
        for key, kind in KIND_OF.items():
            for oid, fields in (data.get(key) or {}).items():
                for fid, v in fields.items():
                    if isinstance(v, dict):
                        for lv, vv in v.items():
                            self.set(kind, oid, fid, vv, int(lv))
                            n += 1
                    else:
                        self.set(kind, oid, fid, v, 1 if self.field_info(kind, fid)["leveled"] else 0)
                        n += 1
        if "script" in data:
            self.set_script(data["script"])
            n += 1
        for a, b in data.get("script_replace") or []:
            cur = self.script_text if self.script_text is not None else (self.res.script_text or "")
            if a not in cur:
                raise EditError("Không thấy đoạn cần thay trong script: %r" % a[:60])
            self.set_script(cur.replace(a, b, 1))
            n += 1
        return n


def default_out_path(map_path):
    root, ext = os.path.splitext(map_path)
    p = root + "_edited" + (ext or ".w3x")
    i = 2
    while os.path.exists(p):
        p = "%s_edited%d%s" % (root, i, ext or ".w3x")
        i += 1
    return p


def jass_check(text):
    """Kiem tra so bo cap khoi JASS. -> list canh bao (rong = on)."""
    warns = []
    stack = []
    pairs = {"function": "endfunction", "if": "endif", "loop": "endloop", "globals": "endglobals"}
    ends = {v: k for k, v in pairs.items()}
    in_func = False
    for i, line in enumerate(text.splitlines(), 1):
        s = re.sub(r"//.*$", "", line)
        s = re.sub(r'"(?:\\.|[^"\\])*"', '""', s).strip()
        if not s:
            continue
        w = s.split()[0]
        if w in ("constant",) and len(s.split()) > 1 and s.split()[1] == "function":
            w = "function"
        if w == "native" or (w == "constant" and "native" in s.split()[:2]):
            continue
        if w in pairs:
            if w == "function":
                if in_func:
                    warns.append("dòng %d: 'function' lồng trong function khác (thiếu endfunction?)" % i)
                in_func = True
            stack.append((w, i))
        elif w in ends:
            want = ends[w]
            if not stack or stack[-1][0] != want:
                warns.append("dòng %d: '%s' không khớp (đang mở: %s)" % (i, w, stack[-1][0] if stack else "không có"))
                # phuc hoi: bo den khoi tuong ung
                while stack and stack[-1][0] != want:
                    stack.pop()
            if stack:
                stack.pop()
            if w == "endfunction":
                in_func = False
                if stack and any(x[0] in ("if", "loop") for x in stack):
                    stack = [x for x in stack if x[0] not in ("if", "loop")]
        if len(warns) > 50:
            warns.append("... (quá nhiều cảnh báo)")
            break
    for w, i in stack:
        warns.append("dòng %d: '%s' chưa được đóng" % (i, w))
    return warns
