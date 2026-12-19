"""Logic che do sua dung cho giao dien (khong co layout/Qt) - de giao dien co the ve lai tuy y.

EditLogic(editor, res): dinh dang gia tri, ap dung / hoan tac, field du lieu rieng cua ability, ability gan kem,
object dung chung ability, goi y "gia tri tinh trong script", cap nhat so trong mo ta.
"""
import re

import wc3_edit
import wc3_objwriter as ow

TEXT_FIELDS = {"w3t": ("ides", "utub", "unam"), "w3a": ("atp1", "aub1", "anam"), "w3u": ("utub", "unam")}
NUMERIC = (ow.TYPE_INT, ow.TYPE_REAL, ow.TYPE_UNREAL)
HARD_MAX = {"umvs": 522}      # gioi han cung cua game (MaxUnitSpeed); cac maxVal khac cua World Editor chi la canh bao


_VN_COMMON = {(wc3_edit.KIND_OF[k], f): vn for k, rows in wc3_edit.COMMON_FIELDS.items() for f, vn in rows}
_VN_COMMON.update({("w3u", "umvs"): "Tốc chạy", ("w3u", "uhpr"): "Hồi máu / giây", ("w3u", "usid"): "Tầm nhìn ngày",
                   ("w3u", "usin"): "Tầm nhìn đêm", ("w3u", "ugol"): "Giá vàng", ("w3u", "ulum"): "Giá gỗ",
                   ("w3u", "umpi"): "Mana ban đầu", ("w3u", "uhpm"): "Máu tối đa", ("w3u", "umpm"): "Mana tối đa",
                   ("w3t", "ilev"): "Cấp item", ("w3t", "ihtp"): "Máu item", ("w3a", "alev"): "Số cấp",
                   ("w3a", "aran"): "Tầm thi triển", ("w3a", "acas"): "Thời gian vận chiêu"})


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def fmt_value(v, t):
    if v is None:
        return ""
    if t == ow.TYPE_INT:
        try:
            return str(int(float(v)))
        except (TypeError, ValueError):
            return str(v)
    if t in (ow.TYPE_REAL, ow.TYPE_UNREAL):
        try:
            x = ("%.4f" % float(v)).rstrip("0").rstrip(".")
            return "0" if x in ("-0", "") else x
        except (TypeError, ValueError):
            return str(v)
    return str(v)


def rawcode_hex(rid):
    return "$%08X" % int.from_bytes(rid.encode("latin-1"), "big") if len(rid) == 4 else ""


class EditLogic:
    def __init__(self, editor, res=None):
        self.ed = editor
        self.res = res if res is not None else editor.res
        self._users = None
        self._script_up = None
        self.invalid = {}       # (kind, oid, fid, level) -> (chuoi nguoi dung go, loi) - chan Luu map
        self.names = {}         # (kind, oid) -> ten hien thi (giao dien dien vao)

    # ---- gia tri
    def ftype(self, kind, fid):
        return self.ed.field_info(kind, fid)["type"]

    def state(self, kind, oid, fid, level=0):
        """(gia tri hien tai, gia tri goc, da sua?) dang chuoi."""
        ed = self.ed
        lv = ed.level_key(kind, fid, level)
        t = self.ftype(kind, fid)
        return (fmt_value(ed.value(kind, oid, fid, lv), t), fmt_value(ed.orig_value(kind, oid, fid, lv), t),
                (kind, oid, fid, lv) in ed.edits)

    def check(self, kind, fid, text):
        """Kiem tra gia tri moi (ngoai kieu du lieu): -> (loi | None, canh bao | None)."""
        t = self.ftype(kind, fid)
        if t not in NUMERIC or str(text).strip() == "":
            return None, None
        try:
            x = float(text)
        except (TypeError, ValueError):
            return None, None
        m = wc3_edit.meta(kind).get(fid, {})
        lo, hi = _num(m.get("minVal")), _num(m.get("maxVal"))
        if fid in HARD_MAX and x > HARD_MAX[fid]:
            return "tối đa %s (giới hạn của game)" % fmt_value(HARD_MAX[fid], t), None
        if lo is not None and x < lo and lo <= 0:
            return "phải ≥ %s" % fmt_value(lo, t), None
        if lo is not None and x < lo:
            return None, "nhỏ hơn mức tối thiểu của World Editor (%s)" % fmt_value(lo, t)
        if hi is not None and x > hi:
            return None, "vượt giới hạn World Editor (%s) — game vẫn đọc được" % fmt_value(hi, t)
        return None, None

    def commit(self, kind, oid, fid, text, level=0):
        """Ap dung chuoi nguoi dung go. -> (thay_doi?, gia_tri_cu, loi). Go lai gia tri goc = hoan tac.
        Gia tri sai duoc giu lai trong self.invalid (hien do, chan luu) cho den khi sua/hoan tac."""
        ed = self.ed
        lv = ed.level_key(kind, fid, level)
        key = (kind, oid, fid, lv)
        t = self.ftype(kind, fid)
        text = text.strip() if t != ow.TYPE_STRING else text
        cur, orig, _ = self.state(kind, oid, fid, lv)
        if text == cur:
            had = self.invalid.pop(key, None)
            return had is not None, cur, None
        err, _warn = self.check(kind, fid, text) if text != orig else (None, None)
        try:
            if err:
                raise wc3_edit.EditError(err)
            if text == orig:
                ed.revert(kind, oid, fid, lv)
            else:
                ed.set(kind, oid, fid, text, lv)
        except wc3_edit.EditError as e:
            msg = "%s %s: %s" % (oid, fid, e)
            self.invalid[key] = (text, msg)
            return False, cur, msg
        self.invalid.pop(key, None)
        return True, cur, None

    def undo(self, kind, oid, fid, level=0):
        lv = self.ed.level_key(kind, fid, level)
        self.ed.revert(kind, oid, fid, lv)
        self.invalid.pop((kind, oid, fid, lv), None)

    def revert_object(self, kind, oid):
        self.ed.revert(kind, oid)
        for k in [k for k in self.invalid if k[0] == kind and k[1] == oid]:
            del self.invalid[k]

    def revert_all(self):
        self.ed.edits.clear()
        self.invalid.clear()

    def error_of(self, kind, oid, fid, level=0):
        x = self.invalid.get((kind, oid, fid, self.ed.level_key(kind, fid, level)))
        return x

    def errors(self):
        return [v[1] for v in self.invalid.values()]

    def warning(self, kind, oid, fid, level=0):
        v = self.state(kind, oid, fid, level)
        return self.check(kind, fid, v[0])[1] if v[2] else None

    def step_size(self, kind, fid):
        t = self.ftype(kind, fid)
        if t == ow.TYPE_INT:
            return 1
        return 0.1 if fid in ("ua1c", "ustp", "uagp", "uinp", "uhpr", "umpr", "acas", "acdn") else 1

    def stepped(self, kind, oid, fid, level, direction):
        """Gia tri sau khi bam -/+ (chuoi) hoac None."""
        t = self.ftype(kind, fid)
        if t not in NUMERIC:
            return None
        cur = self.state(kind, oid, fid, level)[0]
        try:
            x = float(cur or 0)
        except ValueError:
            return None
        x = x + direction * self.step_size(kind, fid)
        return fmt_value(round(x, 4), t)

    def label(self, kind, fid):
        """Nhan tieng Viet (form than thien) neu co, khong thi ten World Editor."""
        vn = _VN_COMMON.get((kind, fid))
        return vn or self.ed.label(kind, fid)

    # ---- danh sach thay doi (bang "Thay doi")
    def name_of(self, kind, oid):
        n = self.names.get((kind, oid))
        if n:
            return n
        v = self.ed.value(kind, oid, "anam" if kind == "w3a" else "unam")
        return re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", str(v)) if v else oid

    def changes(self):
        """[(kind, oid, [(fid, level, label, old, new, err)])] - gom theo object, theo thu tu sua."""
        groups = {}
        order = []
        keys = list(self.ed.edits) + [k for k in self.invalid if k not in self.ed.edits]
        for k in keys:
            kind, oid, fid, lv = k
            g = (kind, oid)
            if g not in groups:
                groups[g] = []
                order.append(g)
            t = self.ftype(kind, fid)
            old = fmt_value(self.ed.orig_value(kind, oid, fid, lv), t)
            if k in self.invalid:
                new, err = self.invalid[k]
            else:
                new, err = fmt_value(self.ed.edits[k], t), None
            groups[g].append((fid, lv, self.label(kind, fid), old, new, err))
        return [(kind, oid, groups[(kind, oid)]) for kind, oid in order]

    def count(self):
        ch = self.changes()
        return sum(len(r) for _k, _o, r in ch), len(ch)

    # ---- luoi cap (ability)
    GRID_FIRST = ("acdn", "amcs", "aare", "aran", "acas", "adur", "ahdu", "atar", "abuf", "aeff", "atp1", "aub1")

    def grid_fields(self, aid, all_fields=False):
        """Field theo cap hien trong luoi: field du lieu rieng (DataA..) truoc, roi field chung."""
        ed = self.ed
        spec = [f for f in self.specific_fields(aid) if ed.field_info("w3a", f)["leveled"]]
        out = spec + [f for f in self.GRID_FIRST if f not in spec and ed.field_info("w3a", f)["type"] is not None]
        if all_fields:
            out += [f for f in ed.fields_for("w3a", aid)
                    if f not in out and ed.field_info("w3a", f)["leveled"] and ed.field_info("w3a", f)["type"] is not None]
        return out

    def cell(self, aid, fid, level):
        """Trang thai 1 o luoi: dict(val, orig, changed, err, empty)."""
        ed = self.ed
        val, orig, changed = self.state("w3a", aid, fid, level)
        e = self.error_of("w3a", aid, fid, level)
        return {"val": e[0] if e else val, "orig": orig, "changed": changed, "err": e[1] if e else None,
                "empty": val == "" and not changed and not e}

    def linear(self, a, b, x, y, t):
        """Gia tri dien dan tu cap a (=x) den cap b (=y)."""
        out = {}
        for lv in range(a, b + 1):
            v = x if b == a else x + (y - x) * (lv - a) / float(b - a)
            out[lv] = fmt_value(round(v) if t == ow.TYPE_INT else round(v, 3), t)
        return out

    def apply_many(self, aid, fid, values):
        """values {cap: chuoi}. -> (so o doi, [loi])"""
        n, errs = 0, []
        for lv, text in sorted(values.items()):
            ch, _old, err = self.commit("w3a", aid, fid, text, lv)
            n += 1 if ch else 0
            if err:
                errs.append(err)
        return n, errs

    # ---- item: tong chi so tu ability gan kem + goi y cap nhat tooltip
    def linked_counts(self, kind, oid):
        fids = ("iabi",) if kind == "w3t" else ("uhab", "uabi") if kind == "w3u" else ()
        raw = [a.strip() for f in fids for a in str(self.ed.value(kind, oid, f) or "").split(",") if a.strip()]
        return {a: raw.count(a) for a in raw}

    def linked_sums(self, kind, oid):
        """[(fid, nhan, tong goc, tong moi, cong thuc goc, cong thuc moi)] cho field so xuat hien o >= 1 ability gan kem."""
        cnt = self.linked_counts(kind, oid)
        acc = {}
        for aid in self.linked_abilities(kind, oid):
            for fid in self.specific_fields(aid):
                if self.ftype("w3a", fid) not in NUMERIC:
                    continue
                v, o, _c = self.state("w3a", aid, fid, 1)
                try:
                    v, o = float(v or 0), float(o or 0)
                except ValueError:
                    continue
                a = acc.setdefault(fid, [0.0, 0.0, [], []])
                k = cnt.get(aid, 1)
                a[0] += o * k
                a[1] += v * k
                a[2].append("%s×%d" % (fmt_value(o, self.ftype("w3a", fid)), k) if k > 1 else fmt_value(o, self.ftype("w3a", fid)))
                a[3].append("%s×%d" % (fmt_value(v, self.ftype("w3a", fid)), k) if k > 1 else fmt_value(v, self.ftype("w3a", fid)))
        out = []
        for fid, (o, v, fo, fv) in acc.items():
            t = self.ftype("w3a", fid)
            out.append((fid, self.ed.label("w3a", fid), fmt_value(o, t), fmt_value(v, t), " + ".join(fo), " + ".join(fv)))
        return out

    def tooltip_suggestions(self, kind, oid):
        """[(fid, nhan, so cu, so moi, so cho trong mo ta)] khi tong chi so doi ma mo ta van ghi so cu."""
        out = []
        for fid, label, o, v, _fo, _fv in self.linked_sums(kind, oid):
            if o == v:
                continue
            rx = re.compile(r"(?<![\d.])%s(?![\d])" % re.escape(o))
            n = 0
            for f in TEXT_FIELDS.get(kind, ()):
                if self.ed.field_info(kind, f)["type"] == ow.TYPE_STRING:
                    n += len(rx.findall(str(self.ed.value(kind, oid, f) or "")))
            if n:
                out.append((fid, label, o, v, n))
        return out

    def where(self, kind, oid, fid, level=0):
        try:
            return self.ed.target_text(kind, oid, fid, level)
        except Exception:  # noqa: BLE001
            return ""

    # ---- ability
    def specific_fields(self, aid):
        """Field du lieu (DataA..I) va field rieng cua ability goc (vd AIat -> Iatt), theo thu tu DataA, B..."""
        code = self.ed.ability_code(aid)
        out = []
        for fid, m in wc3_edit.meta("w3a").items():
            spec = [s for s in str(m.get("useSpecific") or "").split(",") if s]
            if code in spec:
                out.append((int(m.get("data") or 0) if str(m.get("data") or "0").isdigit() else 0, str(m.get("sort") or ""), fid))
        return [f for _d, _s, f in sorted(out)]

    def linked_abilities(self, kind, oid):
        """Ability gan kem: item -> iabi; unit -> uabi + uhab (khong trung)."""
        fids = ("iabi",) if kind == "w3t" else ("uhab", "uabi") if kind == "w3u" else ()
        out = []
        for f in fids:
            for a in str(self.ed.value(kind, oid, f) or "").split(","):
                a = a.strip()
                if wc3_edit.RAWCODE_RX.match(a) and a not in out and self.ed.exists("w3a", a):
                    out.append(a)
        return out

    def ability_users(self, aid):
        """[(kind, id)] cac item/unit co ability nay (de canh bao sua dung chung)."""
        if self._users is None:
            u = {}
            lists = getattr(self.res, "lists", None) or {}
            for key, kind in (("item", "w3t"), ("unit", "w3u")):
                for r in lists.get(key, []):
                    rid = r.get("id") or ""
                    if len(rid) != 4:
                        continue
                    for a in self.linked_abilities(kind, rid):
                        u.setdefault(a, []).append((kind, rid))
            self._users = u
        return self._users.get(aid, [])

    def script_refs(self, rid):
        """(so lan, so dong dau tien) rawcode xuat hien trong script ('A008' hoac $41303038)."""
        s = self.res.script_text or ""
        if not s or len(rid) != 4:
            return 0, []
        hx = rawcode_hex(rid)
        rx = re.compile(re.escape("'%s'" % rid) + ("|" + re.escape(hx) if hx else ""), re.I)
        lines = []
        n = 0
        for m in rx.finditer(s):
            n += 1
            if len(lines) < 5:
                lines.append(s.count("\n", 0, m.start()) + 1)
        return n, lines

    # ---- cap nhat so trong mo ta
    def replace_number(self, kind, oid, old, new, level=0):
        """Thay so `old` (nguyen to, khong dinh vao so khac) bang `new` trong cac field mo ta cua object. -> so cho da thay."""
        if old in ("", None) or new in ("", None) or old == new:
            return 0
        rx = re.compile(r"(?<![\d.])%s(?![\d])" % re.escape(old))
        n = 0
        for fid in TEXT_FIELDS.get(kind, ()):
            info = self.ed.field_info(kind, fid)
            if info["type"] != ow.TYPE_STRING:
                continue
            lv = level if info["leveled"] else 0
            cur = self.ed.value(kind, oid, fid, lv)
            if not cur:
                continue
            new_txt, k = rx.subn(new, str(cur))
            if k:
                try:
                    self.ed.set(kind, oid, fid, new_txt, lv)
                    n += k
                except wc3_edit.EditError:
                    pass
        return n
