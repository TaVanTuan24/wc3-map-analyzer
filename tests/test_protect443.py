# -*- coding: utf-8 -*-
"""v4.4.3: map bao ve kieu "Protect by GRT" (KVCT): header MPQ co truong rac (header_size/format/archive_size),
user-data header rac, block table dat TRUOC header (offset am 32-bit), khong co (listfile)."""
import os
import struct
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import wc3_mpq as mq            # noqa: E402
import wc3_extract as ex        # noqa: E402
import wc3_builtin as wb        # noqa: E402
import wc3_edit                 # noqa: E402
from test_edit import make_map, CRLF_JASS   # noqa: E402

wb.disable()
M32 = 0xFFFFFFFF


def protect(src, dst):
    """Bien map chuan (HM3W + MPQ @512) thanh map 'bao ve' giong KVCT v3.195."""
    raw = open(src, "rb").read()
    hm3w, mpq = raw[:512], raw[512:]
    hsize, asize, fmt, shift, hoff, boff, hcnt, bcnt = struct.unpack_from("<IIHHIIII", mpq, 4)
    btab = mpq[boff:boff + bcnt * 16]                     # bang block (da ma hoa, khong phu thuoc vi tri)
    udh = b"MPQ\x1b" + struct.pack("<III", 106862421, 107059029, 458752)   # user-data header rac
    pre = hm3w + udh + btab
    base = (len(pre) + 511) // 512 * 512 + 512            # header that nam xa hon
    pre = pre.ljust(base, b"\x5a")
    btab_abs = 512 + len(udh)
    hdr = b"MPQ\x1a" + struct.pack("<IIHHIIII", 1785556819, 827156530, 54, shift, hoff,
                                   (btab_abs - base) & M32, hcnt, bcnt)
    body = mpq[32:]                                       # du lieu file + hash table giu nguyen vi tri tuong doi
    fake = b"MPQ\x1a" + struct.pack("<IIHHIIII", 32, 99, 0, 3, 106796885, 106927957, 16, 16)
    with open(dst, "wb") as fh:
        fh.write(pre + hdr + body + fake + bytes(64))
    return base


class TestProtectedHeader(unittest.TestCase):
    def test_open_extract_edit_save(self):
        with tempfile.TemporaryDirectory() as d:
            src, _ = make_map(d)
            dst = os.path.join(d, "prot.w3x")
            base = protect(src, dst)
            a = mq.MPQArchive(dst)
            self.assertEqual(a.base, base)
            self.assertTrue(a.wrap32)
            self.assertEqual(a.read_file("war3map.j"), CRLF_JASS)     # file ma hoa FIX_KEY van doc duoc
            self.assertTrue(any("offset am" in n for n in a.notes))
            self.assertTrue(any("truong rac" in n for n in a.notes))
            res = ex.analyze(dst, save=False)
            self.assertEqual(res.script_name, "war3map.j")
            e = wc3_edit.MapEditor(res)
            self.assertEqual(e.value("w3u", "H000", "unam"), "Paladin X")
            e.set("w3u", "H000", "ustr", 42)
            out = os.path.join(d, "prot_edited.w3x")
            e.save(out)
            b = mq.MPQArchive(out)                                     # map luu ra la MPQ chuan
            self.assertEqual(b.base, 512)
            self.assertEqual(b.read_file("war3map.j"), CRLF_JASS)
            e2 = wc3_edit.MapEditor(ex.analyze(out, save=False))
            self.assertEqual(e2.value("w3u", "H000", "ustr"), 42)

    def test_normal_map_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            src, _ = make_map(d)
            a = mq.MPQArchive(src)
            self.assertEqual(a.base, 512)
            self.assertFalse(any("truong rac" in n for n in a.notes))


if __name__ == "__main__":
    unittest.main()
