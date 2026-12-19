"""Sua + ghi lai object data (war3map.w3u / w3t / w3a ...) ma khong lam hong byte nao khong lien quan.

Doc file thanh cau truc "giu byte goc": moi modification giu nguyen doan byte cua no; chi modification bi sua / them
moi duoc ma hoa lai. Khong sua gi -> serialize() tra ve dung tung byte ban dau (round-trip).
Quy tac ghi (giong World Editor / w3x2lni): sua object da co trong bang custom -> sua o do; nguoc lai sua/them vao
bang original (old_id = ID object, new_id = 0) - modification trong object data duoc game ap SAU SLK/txt nen ghi de chung.
"""
import struct

import wc3_objdata as od

TYPE_INT, TYPE_REAL, TYPE_UNREAL, TYPE_STRING = 0, 1, 2, 3


class ObjWriteError(Exception):
    pass


def _id4(s):
    b = s.encode("latin-1") if isinstance(s, str) else bytes(s)
    if len(b) != 4:
        raise ObjWriteError("raw ID phải đúng 4 ký tự: %r" % (s,))
    return b


class Mod:
    __slots__ = ("fid", "typ", "level", "ptr", "raw", "value")

    def __init__(self, fid, typ, level, ptr, raw, value):
        self.fid, self.typ, self.level, self.ptr, self.raw, self.value = fid, typ, level, ptr, raw, value


class Obj:
    def __init__(self, oid, nid, sets, table):
        self.oid, self.nid, self.sets, self.table = oid, nid, sets, table   # sets: [[flag_raw|None, [Mod]]]

    @property
    def id(self):
        return self.nid if self.table == "custom" and self.nid.strip(b"\0") else self.oid


def encode_value(typ, value):
    if typ == TYPE_STRING:
        s = value if isinstance(value, bytes) else str(value).encode("utf-8")
        if b"\0" in s:
            raise ObjWriteError("chuỗi không được chứa ký tự NUL")
        return s + b"\0"
    if typ in (TYPE_REAL, TYPE_UNREAL):
        try:
            return struct.pack("<f", float(value))
        except (TypeError, ValueError):
            raise ObjWriteError("giá trị số thực không hợp lệ: %r" % (value,))
    try:
        v = int(float(value)) if not isinstance(value, int) else value
    except (TypeError, ValueError):
        raise ObjWriteError("giá trị số nguyên không hợp lệ: %r" % (value,))
    return struct.pack("<i", v)


class ObjectFile:
    def __init__(self, data, kind):
        self.kind = kind
        p = od.parse_object_file(data, kind)
        if not p.get("ok"):
            raise ObjWriteError("File object data %s không parse trọn vẹn - không sửa an toàn được (%s)" %
                                (kind, p.get("error") or "; ".join(p.get("warnings", []))))
        self.version = struct.unpack_from("<I", data, 0)[0]
        self.has_level = p["layout"]["has_level"]
        self.set_mode = p["layout"]["sets"]
        self.tables = {"original": [], "custom": []}
        self._parse(data)

    @classmethod
    def empty(cls, kind, version=2):
        self = cls.__new__(cls)
        self.kind, self.version = kind, version
        self.has_level = kind in od.KINDS_WITH_LEVEL
        self.set_mode = "sets" if version >= 3 else "none"
        self.tables = {"original": [], "custom": []}
        self.tail = b""
        return self

    def _parse(self, data):
        off = 4
        n = len(data)
        u = struct.unpack_from
        for table in ("original", "custom"):
            cnt = u("<I", data, off)[0]
            off += 4
            for _ in range(cnt):
                oid, nid = data[off:off + 4], data[off + 4:off + 8]
                off += 8
                nsets = 1
                if self.set_mode == "sets":
                    nsets = u("<I", data, off)[0]
                    off += 4
                sets = []
                for _s in range(nsets):
                    flag = None
                    if self.set_mode in ("sets", "flag"):
                        flag = data[off:off + 4]
                        off += 4
                    mc = u("<I", data, off)[0]
                    off += 4
                    mods = []
                    for _m in range(mc):
                        st = off
                        fid = data[off:off + 4]
                        typ = u("<I", data, off + 4)[0]
                        off += 8
                        level = ptr = None
                        if self.has_level:
                            level, ptr = u("<II", data, off)
                            off += 8
                        if typ == TYPE_STRING:
                            e = data.index(b"\0", off)
                            value = data[off:e]
                            off = e + 1
                        elif typ in (TYPE_REAL, TYPE_UNREAL):
                            value = u("<f", data, off)[0]
                            off += 4
                        else:
                            value = u("<i", data, off)[0]
                            off += 4
                        off += 4   # end marker (giu nguyen trong raw)
                        mods.append(Mod(fid, typ, level, ptr, data[st:off], value))
                    sets.append([flag, mods])
                self.tables[table].append(Obj(oid, nid, sets, table))
        self.tail = data[off:n]

    # ---- ghi
    def _mod_bytes(self, m):
        if m.raw is not None:
            return m.raw
        b = m.fid + struct.pack("<I", m.typ)
        if self.has_level:
            b += struct.pack("<II", m.level or 0, m.ptr or 0)
        end = self._end_marker(m)
        return b + encode_value(m.typ, m.value) + end

    def _end_marker(self, m):
        # World Editor ghi end marker = 0 (mot so ban ghi object id); dung gia tri pho bien nhat trong file
        cnt = {}
        for t in self.tables.values():
            for o in t:
                for _f, mods in o.sets:
                    for x in mods:
                        if x.raw is not None:
                            cnt[x.raw[-4:]] = cnt.get(x.raw[-4:], 0) + 1
        return max(cnt, key=cnt.get) if cnt else b"\0\0\0\0"

    def serialize(self):
        out = [struct.pack("<I", self.version)]
        for table in ("original", "custom"):
            objs = self.tables[table]
            out.append(struct.pack("<I", len(objs)))
            for o in objs:
                out.append(o.oid + o.nid)
                if self.set_mode == "sets":
                    out.append(struct.pack("<I", len(o.sets)))
                for flag, mods in o.sets:
                    if self.set_mode in ("sets", "flag"):
                        out.append(flag if flag is not None else b"\0\0\0\0")
                    out.append(struct.pack("<I", len(mods)))
                    out.extend(self._mod_bytes(m) for m in mods)
        out.append(self.tail)
        return b"".join(out)

    # ---- tra / sua
    def find(self, obj_id):
        try:
            b = _id4(obj_id)
        except ObjWriteError:
            return None
        for o in self.tables["custom"]:
            if o.nid == b:
                return o
        for o in self.tables["original"]:
            if o.oid == b:
                return o
        return None

    def type_of(self, fid):
        """Kieu cua field theo cac modification da co trong file (tin cay nhat)."""
        b = _id4(fid)
        for t in self.tables.values():
            for o in t:
                for _f, mods in o.sets:
                    for m in mods:
                        if m.fid == b:
                            return m.typ
        return None

    def get(self, obj_id, fid, level=0):
        o = self.find(obj_id)
        if not o:
            return None
        b = _id4(fid)
        for _f, mods in o.sets:
            for m in mods:
                if m.fid == b and (not self.has_level or (m.level or 0) == (level or 0)):
                    return m.value.decode("utf-8", "replace") if m.typ == TYPE_STRING else m.value
        return None

    def set(self, obj_id, fid, value, typ, level=0, data_ptr=0):
        """Dat gia tri field; tao object (bang original) / modification neu chua co."""
        b = _id4(fid)
        o = self.find(obj_id)
        if o is None:
            o = Obj(_id4(obj_id), b"\0\0\0\0", [[b"\0\0\0\0" if self.set_mode != "none" else None, []]], "original")
            self.tables["original"].append(o)
        encode_value(typ, value)     # kiem tra som
        for _f, mods in o.sets:
            for i, m in enumerate(mods):
                if m.fid == b and (not self.has_level or (m.level or 0) == (level or 0)):
                    v = value.encode("utf-8") if typ == TYPE_STRING and isinstance(value, str) else value
                    mods[i] = Mod(b, typ, m.level, m.ptr, None, v)
                    return
        v = value.encode("utf-8") if typ == TYPE_STRING and isinstance(value, str) else value
        o.sets[0][1].append(Mod(b, typ, level if self.has_level else None, data_ptr if self.has_level else None, None, v))

    def remove(self, obj_id, fid, level=0):
        """Bo modification (tro ve gia tri SLK/goc). Tra ve True neu co bo."""
        o = self.find(obj_id)
        if not o:
            return False
        b = _id4(fid)
        for s in o.sets:
            keep = [m for m in s[1] if not (m.fid == b and (not self.has_level or (m.level or 0) == (level or 0)))]
            if len(keep) != len(s[1]):
                s[1] = keep
                return True
        return False
