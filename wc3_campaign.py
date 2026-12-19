# -*- coding: utf-8 -*-
"""v4.9: campaign .w3n -> danh sach chuong (map nhung ben trong, luu nguyen khoi) -> tach 1 chuong ra file .w3x tam.
Moi chuong: header HM3W (512 byte) + MPQ. Mot so campaign luu chuong khong co HM3W (chi MPQ) -> them header rong."""
import mmap
import os
import re
import struct
import tempfile


def _name_at(m, k):
    raw = m[k + 8:k + 8 + 160].split(b"\0")[0]
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def list_chapters(path):
    """-> [dict(index, name, offset, size, header)] (header False = MPQ tran, can them HM3W khi tach)."""
    out = []
    with open(path, "rb") as fh:
        m = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            n = len(m)
            covered = []
            for x in re.finditer(rb"HM3W", m):
                k = x.start()
                if k == 0 or m[k + 512:k + 516] != b"MPQ\x1a":
                    continue
                hs, asz = struct.unpack("<II", m[k + 516:k + 524])
                if asz < 1000 or k + 512 + asz > n:
                    continue
                out.append(dict(name=_name_at(m, k), offset=k, size=512 + asz, header=True))
                covered.append((k, k + 512 + asz))
            if not out:
                for x in re.finditer(rb"MPQ\x1a", m):
                    k = x.start()
                    if k == 0:
                        continue
                    hs, asz = struct.unpack("<II", m[k + 4:k + 12])
                    if hs not in (32, 44, 208) or asz < 10000 or k + asz > n:
                        continue
                    if any(a <= k < b for a, b in covered):
                        continue
                    out.append(dict(name="", offset=k, size=asz, header=False))
                    covered.append((k, k + asz))
        finally:
            m.close()
    for i, c in enumerate(out):
        c["index"] = i + 1
        if c["name"].startswith("TRIGSTR"):
            c["name"] = ""
        if not c["name"]:
            c["name"] = _w3i_name(path, c) or "Chương %d" % (i + 1)
    return out


def _w3i_name(path, ch):
    try:
        import wc3_mpq
        p = extract_chapter(path, ch, os.path.join(tempfile.gettempdir(), "wc3_campaign_probe"))
        a = wc3_mpq.MPQArchive(p)
        w = a.read_file("war3map.w3i")
        os.remove(p)
        # w3i: format(4) saves(4) editor(4) [v28: +16 game ver] name(cstr)
        fv = struct.unpack("<I", w[:4])[0]
        off = 12 + (16 if fv >= 28 else 0)
        nm = w[off:w.index(b"\0", off)].decode("utf-8", "replace")
        return "" if nm.startswith("TRIGSTR") else nm
    except Exception:  # noqa: BLE001
        return ""


def extract_chapter(path, ch, out_dir=None):
    out_dir = out_dir or os.path.join(tempfile.gettempdir(), "wc3_campaign")
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.splitext(os.path.basename(path))[0]
    safe = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", ch.get("name") or "")[:60].strip() or "chuong"
    out = os.path.join(out_dir, "%s__%02d_%s.w3x" % (base, ch["index"] if "index" in ch else 0, safe))
    with open(path, "rb") as fh:
        fh.seek(ch["offset"])
        data = fh.read(ch["size"])
    with open(out, "wb") as f:
        if not ch["header"]:
            f.write(b"HM3W" + b"\0" * 508)
        f.write(data)
    return out
