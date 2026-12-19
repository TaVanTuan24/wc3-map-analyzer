"""Sua truc tiep file SLK (SYLK) va *.txt (profile) cua map - giu nguyen moi dong khong sua.

Dung cho map luu object o dang SLK (vd map da toi uu bang w3x2lni "slk"): gia tri that nam trong Units\\*.slk / *.txt
chu khong nam trong war3map.w3u/w3t/w3a.
"""
import re

_C_RE = re.compile(r';([A-Z])(?:"((?:[^"]|"")*)"|([^;]*))')


class SlkError(Exception):
    pass


def _fmt_num(v):
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v == int(v) and abs(v) < 1e15:
            return "%.1f" % v
        return ("%.6f" % v).rstrip("0").rstrip(".")
    return str(v)


class SlkDoc:
    """SLK: tim o theo (id hang, ten cot) - cot 1 la ID, hang 1 la ten cot (giong wc3_slk.parse_slk)."""

    def __init__(self, data):
        self.raw = bytes(data)
        text = self.raw.decode("utf-8", "replace")
        self.nl = "\r\n" if "\r\n" in text else "\n"
        self.lines = text.split(self.nl)
        self._index()

    def _index(self):
        self.cells = {}        # (y, x) -> (line_no, quoted)
        self.row_last = {}     # y -> line_no cuoi cung cua hang
        self.vals = {}
        x = y = 1
        self.maxx = self.maxy = 0
        self.b_line = None
        for i, line in enumerate(self.lines):
            if line.startswith("B;"):
                self.b_line = i
                continue
            if not (line.startswith("C;") or line.startswith("C,")):
                continue
            val = q = None
            for m in _C_RE.finditer(line):
                k = m.group(1)
                if k == "X":
                    x = int(m.group(3))
                elif k == "Y":
                    y = int(m.group(3))
                elif k == "K":
                    q = m.group(2) is not None
                    val = m.group(2).replace('""', '"') if q else m.group(3)
            if val is not None:
                self.cells[(y, x)] = (i, q)
                self.vals[(y, x)] = val
                self.maxx, self.maxy = max(self.maxx, x), max(self.maxy, y)
            self.row_last[y] = i
        self.cols = {}
        for (yy, xx), v in self.vals.items():
            if yy == 1:
                self.cols.setdefault(v, xx)
        self.rows = {}
        for (yy, xx), v in self.vals.items():
            if xx == 1 and yy > 1:
                self.rows.setdefault(v, yy)

    def has_row(self, rid):
        return rid in self.rows

    def get(self, rid, col):
        y, x = self.rows.get(rid), self.cols.get(col)
        if y is None or x is None:
            return None
        return self.vals.get((y, x))

    def _col_x(self, col):
        """Cot theo ten (khong phan biet hoa thuong neu khong co ban trung khop); tao cot moi neu chua co."""
        if col in self.cols:
            return self.cols[col]
        low = {k.lower(): v for k, v in self.cols.items()}
        if col.lower() in low:
            return low[col.lower()]
        x = self.maxx + 1
        line = 'C;X%d;Y1;K"%s"' % (x, col)
        self._insert_after(self.row_last.get(1, 0), line)
        return x

    def _insert_after(self, idx, line):
        self.lines.insert(idx + 1, line)
        self._index()
        self._fix_bounds()

    def _fix_bounds(self):
        if self.b_line is None:
            return
        b = self.lines[self.b_line]
        mx = re.search(r";X(\d+)", b)
        my = re.search(r";Y(\d+)", b)
        if mx and int(mx.group(1)) < self.maxx:
            b = b.replace(mx.group(0), ";X%d" % self.maxx)
        if my and int(my.group(1)) < self.maxy:
            b = b.replace(my.group(0), ";Y%d" % self.maxy)
        self.lines[self.b_line] = b

    def set(self, rid, col, value):
        """value: int / float / str. Chuoi duoc ghi trong ngoac kep."""
        y = self.rows.get(rid)
        if y is None:
            raise SlkError("không có hàng %s trong SLK" % rid)
        x = self._col_x(col)
        if isinstance(value, str):
            k = '"%s"' % value.replace('"', '""')
        else:
            k = _fmt_num(value)
        if (y, x) in self.cells:
            i, _q = self.cells[(y, x)]
            line = self.lines[i]
            m = re.search(r';K(?:"(?:[^"]|"")*"|[^;]*)', line)
            self.lines[i] = line[:m.start()] + ";K" + k + line[m.end():]
            self._index()
        else:
            self._insert_after(self.row_last[y], "C;X%d;Y%d;K%s" % (x, y, k))

    def serialize(self):
        return self.nl.join(self.lines).encode("utf-8")


def _split_values(v):
    out, cur, q = [], "", False
    for ch in v:
        if ch == '"':
            q = not q
            cur += ch
        elif ch == "," and not q:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return out


def _unq(s):
    s = s.strip()
    return s[1:-1] if len(s) >= 2 and s[0] == '"' and s[-1] == '"' else s


def _q(s):
    return '"%s"' % s if ("," in s or (s[:1] == " " or s[-1:] == " ")) else s


class TxtDoc:
    """*.txt profile: [ID] / Key=Value. Giu nguyen moi dong khac."""

    def __init__(self, data):
        self.raw = bytes(data)
        self.bom = self.raw.startswith(b"\xef\xbb\xbf")
        text = self.raw.decode("utf-8-sig", "replace")
        self.nl = "\r\n" if "\r\n" in text else "\n"
        self.lines = text.split(self.nl)

    def _section(self, sid):
        start = None
        for i, ln in enumerate(self.lines):
            s = ln.strip()
            if s.startswith("[") and s.endswith("]"):
                if start is not None:
                    return start, i
                if s[1:-1] == sid:
                    start = i
        return (start, len(self.lines)) if start is not None else (None, None)

    def has_section(self, sid):
        return self._section(sid)[0] is not None

    def find_key(self, sid, key):
        a, b = self._section(sid)
        if a is None:
            return None
        for i in range(a + 1, b):
            ln = self.lines[i]
            if "=" in ln and not ln.strip().startswith("//") and ln.split("=", 1)[0].strip().lower() == key.lower():
                return i
        return None

    def get(self, sid, key):
        i = self.find_key(sid, key)
        return None if i is None else self.lines[i].split("=", 1)[1]

    def set(self, sid, key, value, index=None):
        """index None/-1: thay ca gia tri; index n: thay phan tu thu n trong danh sach "a","b",c."""
        a, b = self._section(sid)
        if a is None:
            raise SlkError("không có mục [%s] trong file txt" % sid)
        i = self.find_key(sid, key)
        value = str(value)
        if index is None or index < 0:
            new = _q(value)
            if i is not None:
                k = self.lines[i].split("=", 1)[0]
                self.lines[i] = k + "=" + new
            else:
                self._insert_key(a, b, key, new)
            return
        parts = [_unq(p) for p in _split_values(self.lines[i].split("=", 1)[1])] if i is not None else []
        if not parts:
            parts = [""]
        while len(parts) <= index:
            parts.append(parts[-1])
        parts[index] = value
        if len(parts) > 1:
            new = ",".join('"%s"' % p for p in parts)
        else:
            new = _q(parts[0])
        if i is not None:
            k = self.lines[i].split("=", 1)[0]
            self.lines[i] = k + "=" + new
        else:
            self._insert_key(a, b, key, new)

    def _insert_key(self, a, b, key, new):
        j = b
        while j - 1 > a and not self.lines[j - 1].strip():
            j -= 1
        self.lines.insert(j, "%s=%s" % (key, new))

    def serialize(self):
        out = self.nl.join(self.lines).encode("utf-8")
        return (b"\xef\xbb\xbf" + out) if self.bom else out
