# -*- coding: utf-8 -*-
"""wc3_slk.py - doc file SLK (Units\\UnitData.slk...) va profile txt ([hfoo] Name=...) cua WC3.
Nhieu map RPG luu du lieu unit/item/skill trong SLK + *Func.txt/*Strings.txt thay vi w3u/w3a."""
import csv
import io
import re

_C_RE = re.compile(r';([XYK])(?:"((?:[^"]|"")*)"|([^;\r\n]*))')


def parse_slk(data):
    """-> list[list[str]] (hang x cot, o trong = '')"""
    text = data.decode("utf-8", "replace") if isinstance(data, (bytes, bytearray)) else data
    cells = {}
    x = y = 1
    maxx = maxy = 0
    for line in text.splitlines():
        if not line.startswith("C;") and not line.startswith("C,"):
            continue
        val = None
        for m in _C_RE.finditer(line):
            key, q, raw = m.group(1), m.group(2), m.group(3)
            if key == "X":
                x = int(raw)
            elif key == "Y":
                y = int(raw)
            elif key == "K":
                val = q.replace('""', '"') if q is not None else raw
        if val is not None:
            cells[(y, x)] = val
            maxx, maxy = max(maxx, x), max(maxy, y)
    return [[cells.get((r, c), "") for c in range(1, maxx + 1)] for r in range(1, maxy + 1)]


def slk_to_csv(data):
    rows = parse_slk(data)
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    return buf.getvalue()


def split_levels(v):
    """Gia tri txt nhieu level: 'a,b,"c, d",""' -> ['a', 'b', 'c, d', '']. Dau phay trong ngoac kep khong tach;
    '""' trong ngoac kep = 1 dau ngoac kep. (v4.6: sua loi tooltip ability nhieu level bi gop thanh 1 khoi)"""
    if v is None:
        return []
    out, cur, q, i = [], "", False, 0
    while i < len(v):
        c = v[i]
        if c == '"':
            if q and i + 1 < len(v) and v[i + 1] == '"':
                cur += '"'
                i += 2
                continue
            q = not q
            i += 1
            continue
        if c == "," and not q:
            out.append(cur)
            cur = ""
            i += 1
            continue
        cur += c
        i += 1
    out.append(cur)
    return out


def parse_profile_txt(data):
    """[id]\\nKey=Value -> {id: {key: value}} (WC3 *Func.txt / *Strings.txt)"""
    text = data.decode("utf-8-sig", "replace") if isinstance(data, (bytes, bytearray)) else data
    res, cur = {}, None
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        if line.startswith("[") and line.endswith("]"):
            cur = res.setdefault(line[1:-1], {})
        elif cur is not None and "=" in line:
            k, v = line.split("=", 1)
            cur[k.strip()] = v.strip()
    return res
