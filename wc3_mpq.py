# -*- coding: utf-8 -*-
"""
wc3_mpq.py - Bo doc MPQ tu viet (pure Python, khong can thu vien ngoai) danh cho map Warcraft 3.

Muc tieu: doc duoc ca nhung map bi "bao ve" (protected) ma mpyq/StormLib co the that bai:
  * Header HM3W 512 byte; header MPQ gia / bi doi vi tri (quet 'MPQ\\x1a' & 'MPQ\\x1b')
  * Hash table / block table bi cat, kich thuoc sai, entry rac
  * Tim file theo hash (hashA/hashB) quet toan bo bang -> bo qua locale/platform va thu tu probe sai
  * Ma hoa file + FIX_KEY (thu nhieu cach tinh key, kiem tra bang sector-offset-table)
  * Kich thuoc nen (compressed size) sai -> doc theo sector / quet tuan tu zlib
  * Nen: zlib, bzip2, PKWARE implode, sparse, LZMA (0x12). Chua ho tro: Huffman, ADPCM (chi dung cho .wav)
  * Khong co (listfile): tra file theo danh sach ten da biet; phuc hoi block "mo coi" bang cach nhan dang noi dung

API chinh:
    arc = MPQArchive("map.w3x")
    data = arc.read_file("war3map.j")          # bytes, raise MPQError neu that bai
    data, info = arc.read_file_ex("war3map.j")  # info: dict (block, flags, notes, ...)
    arc.has_file("war3map.j")
    arc.find_blocks("war3map.j")                # danh sach hash entry khop
    arc.recover_orphans()                       # block khong co ten -> nhan dang theo noi dung
"""
import bz2
import lzma
import mmap
import os
import re
import struct
import zlib

__all__ = ["MPQArchive", "MPQError", "MPQUnsupported", "hash_string", "pk_explode",
           "decrypt_block", "encrypt_block"]

M32 = 0xFFFFFFFF

# --- block flags ---
FLAG_IMPLODE = 0x00000100
FLAG_COMPRESS = 0x00000200
FLAG_ENCRYPTED = 0x00010000
FLAG_FIX_KEY = 0x00020000
FLAG_PATCH = 0x00100000
FLAG_SINGLE_UNIT = 0x01000000
FLAG_DELETE = 0x02000000
FLAG_SECTOR_CRC = 0x04000000
FLAG_EXISTS = 0x80000000

HASH_EMPTY = 0xFFFFFFFF
HASH_DELETED = 0xFFFFFFFE


class MPQError(Exception):
    pass


class MPQUnsupported(MPQError):
    pass


# ----------------------------------------------------------------------------
# Crypto
# ----------------------------------------------------------------------------
def _build_crypt_table():
    table = [0] * 0x500
    seed = 0x00100001
    for i in range(0x100):
        idx = i
        for _ in range(5):
            seed = (seed * 125 + 3) % 0x2AAAAB
            t1 = (seed & 0xFFFF) << 16
            seed = (seed * 125 + 3) % 0x2AAAAB
            t2 = seed & 0xFFFF
            table[idx] = t1 | t2
            idx += 0x100
    return table


_CRYPT = _build_crypt_table()


def hash_string(name, htype):
    """htype: 0=table offset, 1=hashA, 2=hashB, 3=file key."""
    if isinstance(name, str):
        name = name.encode("utf-8", "surrogateescape")
    seed1 = 0x7FED7FED
    seed2 = 0xEEEEEEEE
    ct = _CRYPT
    base = htype << 8
    for ch in name:
        if 0x61 <= ch <= 0x7A:
            ch -= 0x20
        elif ch == 0x2F:  # '/' -> '\\'
            ch = 0x5C
        seed1 = ct[base + ch] ^ ((seed1 + seed2) & M32)
        seed2 = (ch + seed1 + seed2 + ((seed2 << 5) & M32) + 3) & M32
    return seed1



def detect_file_key(enc0, enc1, sector_size, decrypted0):
    """v4.24: tim key cua file ma hoa KHONG biet ten (known-plaintext tren sector offset table, cach StormLib).
    enc0/enc1: 2 DWORD dau (da ma hoa) cua sector table; decrypted0: gia tri mong doi cua DWORD dau
    (= kich thuoc bang sector). Tra ve file key (key sector 0) hoac None."""
    if not decrypted0:
        return None
    k12 = ((enc0 ^ decrypted0) - 0xEEEEEEEE) & M32
    for i in range(256):
        k1 = (k12 - _CRYPT[0x400 + i]) & M32
        k2 = (0xEEEEEEEE + _CRYPT[0x400 + (k1 & 0xFF)]) & M32
        if enc0 ^ ((k1 + k2) & M32) != decrypted0:
            continue
        save = (k1 + 1) & M32
        k1b = ((((~k1) << 0x15) + 0x11111111) | (k1 >> 0x0B)) & M32
        k2b = (decrypted0 + k2 + (k2 << 5) + 3) & M32
        k2b = (k2b + _CRYPT[0x400 + (k1b & 0xFF)]) & M32
        if enc1 ^ ((k1b + k2b) & M32) <= sector_size + decrypted0:
            return save
    return None

def decrypt_block(data, key):
    n = len(data) // 4
    if n == 0:
        return bytes(data)
    vals = struct.unpack("<%dI" % n, data[:n * 4])
    out = [0] * n
    seed = 0xEEEEEEEE
    ct = _CRYPT
    for i in range(n):
        seed = (seed + ct[0x400 + (key & 0xFF)]) & M32
        v = vals[i] ^ ((key + seed) & M32)
        out[i] = v
        key = ((((~key & M32) << 21) + 0x11111111) & M32) | (key >> 11)
        seed = (v + seed + ((seed << 5) & M32) + 3) & M32
    return struct.pack("<%dI" % n, *out) + bytes(data[n * 4:])


def encrypt_block(data, key):
    """Dung de tao MPQ thu nghiem (test)."""
    n = len(data) // 4
    vals = struct.unpack("<%dI" % n, data[:n * 4])
    out = [0] * n
    seed = 0xEEEEEEEE
    ct = _CRYPT
    for i in range(n):
        seed = (seed + ct[0x400 + (key & 0xFF)]) & M32
        v = vals[i]
        out[i] = v ^ ((key + seed) & M32)
        key = ((((~key & M32) << 21) + 0x11111111) & M32) | (key >> 11)
        seed = (v + seed + ((seed << 5) & M32) + 3) & M32
    return struct.pack("<%dI" % n, *out) + bytes(data[n * 4:])


# ----------------------------------------------------------------------------
# Decompressors
# ----------------------------------------------------------------------------
class _PKBits:
    __slots__ = ("data", "pos", "n")

    def __init__(self, data):
        self.data = data
        self.pos = 0
        self.n = len(data) * 8

    def bits(self, need):
        if need == 0:
            return 0
        if self.pos + need > self.n:
            raise MPQError("PKWARE: het du lieu")
        val = 0
        for i in range(need):
            p = self.pos + i
            val |= ((self.data[p >> 3] >> (p & 7)) & 1) << i
        self.pos += need
        return val

    def bit(self):
        p = self.pos
        if p >= self.n:
            raise MPQError("PKWARE: het du lieu")
        self.pos = p + 1
        return (self.data[p >> 3] >> (p & 7)) & 1


_PK_LITLEN = [11, 124, 8, 7, 28, 7, 188, 13, 76, 4, 10, 8, 12, 10, 12, 10, 8, 23, 8,
              9, 7, 6, 7, 8, 7, 6, 55, 8, 23, 24, 12, 11, 7, 9, 11, 12, 6, 7, 22, 5,
              7, 24, 6, 11, 9, 6, 7, 22, 7, 11, 38, 7, 9, 8, 25, 11, 8, 11, 9, 12,
              8, 12, 5, 38, 5, 38, 5, 11, 7, 5, 6, 21, 6, 10, 53, 8, 7, 24, 10, 27,
              44, 253, 253, 253, 252, 252, 252, 13, 12, 45, 12, 45, 12, 61, 12, 45,
              44, 173]
_PK_LENLEN = [2, 35, 36, 53, 38, 23]
_PK_DISTLEN = [2, 20, 53, 230, 247, 151, 248]
_PK_BASE = [3, 2, 4, 5, 6, 7, 8, 9, 10, 12, 16, 24, 40, 72, 136, 264]
_PK_EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8]
_MAXBITS = 13


def _pk_construct(rep):
    lengths = []
    for b in rep:
        left = (b >> 4) + 1
        ln = b & 15
        lengths.extend([ln] * left)
    count = [0] * (_MAXBITS + 1)
    for ln in lengths:
        count[ln] += 1
    offs = [0] * (_MAXBITS + 2)
    for ln in range(1, _MAXBITS):
        offs[ln + 1] = offs[ln] + count[ln]
    symbol = [0] * len(lengths)
    for s, ln in enumerate(lengths):
        if ln:
            symbol[offs[ln]] = s
            offs[ln] += 1
    return count, symbol


_PK_LIT = _pk_construct(_PK_LITLEN)
_PK_LEN = _pk_construct(_PK_LENLEN)
_PK_DIST = _pk_construct(_PK_DISTLEN)


def _pk_decode(br, table):
    count, symbol = table
    code = first = index = 0
    for ln in range(1, _MAXBITS + 1):
        code |= br.bit() ^ 1
        c = count[ln]
        if code < first + c:
            return symbol[index + (code - first)]
        index += c
        first = (first + c) << 1
        code <<= 1
    raise MPQError("PKWARE: ma khong hop le")


def pk_explode(data, max_out=None):
    """PKWARE DCL explode (port tu blast.c cua Mark Adler)."""
    br = _PKBits(data)
    lit = br.bits(8)
    if lit > 1:
        raise MPQError("PKWARE: header sai")
    dict_bits = br.bits(8)
    if dict_bits < 4 or dict_bits > 6:
        raise MPQError("PKWARE: kich thuoc dictionary sai")
    out = bytearray()
    while True:
        if br.bit():
            sym = _pk_decode(br, _PK_LEN)
            ln = _PK_BASE[sym] + br.bits(_PK_EXTRA[sym])
            if ln == 519:
                break
            sh = 2 if ln == 2 else dict_bits
            dist = (_pk_decode(br, _PK_DIST) << sh)
            dist += br.bits(sh)
            dist += 1
            if dist > len(out):
                raise MPQError("PKWARE: khoang cach vuot qua dau du lieu")
            start = len(out) - dist
            if dist >= ln:
                out += out[start:start + ln]
            else:
                for i in range(ln):
                    out.append(out[start + i])
        else:
            out.append(_pk_decode(br, _PK_LIT) if lit else br.bits(8))
        if max_out and len(out) > max_out + 4096:
            break
    return bytes(out)


def _zlib_decompress(data):
    d = zlib.decompressobj()
    try:
        out = d.decompress(data)
        out += d.flush()
        if not d.eof:
            raise MPQError("zlib: stream chua ket thuc (du lieu bi cat?)")
    except zlib.error:
        # co the data thieu trailer / co byte rac; thu raw deflate bo header 2 byte
        d2 = zlib.decompressobj(-15)
        try:
            out = d2.decompress(data[2:])
        except zlib.error as e:
            raise MPQError("zlib loi: %s" % e)
        if not out:
            raise MPQError("zlib loi: rong")
    return out


def _bz2_decompress(data):
    d = bz2.BZ2Decompressor()
    try:
        return d.decompress(data)
    except (OSError, ValueError) as e:
        raise MPQError("bzip2 loi: %s" % e)


def _sparse_decompress(data):
    if len(data) < 4:
        raise MPQError("sparse: qua ngan")
    total = struct.unpack(">I", data[:4])[0]
    out = bytearray()
    i = 4
    n = len(data)
    while i < n and len(out) < total:
        c = data[i]
        i += 1
        if c & 0x80:
            ln = (c & 0x7F) + 1
            out += data[i:i + ln]
            i += ln
        else:
            out += b"\x00" * ((c & 0x7F) + 3)
    return bytes(out[:total])


def _lzma_decompress(payload):
    # payload (sau byte mask 0x12): [filter=0][props 5][size 8][stream]
    if len(payload) < 14 or payload[0] != 0:
        raise MPQError("LZMA: header sai")
    dec = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE)
    try:
        return dec.decompress(payload[1:])
    except lzma.LZMAError as e:
        raise MPQError("LZMA loi: %s" % e)


def decompress_sector(chunk, expected, implode_only=False):
    """Giai nen 1 sector/single-unit. chunk co byte mask o dau (tru implode_only)."""
    if len(chunk) == expected:
        return bytes(chunk)
    if implode_only:
        return pk_explode(chunk, expected)
    if not chunk:
        raise MPQError("sector rong")
    mask = chunk[0]
    payload = chunk[1:]
    if mask == 0x12:
        return _lzma_decompress(payload)
    known = 0x10 | 0x08 | 0x02 | 0x01 | 0x80 | 0x40 | 0x20
    if mask & ~known:
        raise MPQUnsupported("kieu nen khong ho tro: 0x%02X" % mask)
    if mask & 0x01:
        raise MPQUnsupported("Huffman (0x01) chua ho tro")
    if mask & (0x80 | 0x40):
        raise MPQUnsupported("ADPCM (0x%02X) chua ho tro (chi dung cho .wav)" % mask)
    cur = payload
    if mask & 0x10:
        cur = _bz2_decompress(cur)
    if mask & 0x08:
        cur = pk_explode(cur, expected)
    if mask & 0x02:
        cur = _zlib_decompress(cur)
    if mask & 0x20:
        cur = _sparse_decompress(cur)
    return cur


# ----------------------------------------------------------------------------
# Content sniffing (for orphan blocks)
# ----------------------------------------------------------------------------
def sniff_content(data):
    """Doan loai file tu noi dung. Tra ve ten goi y hoac None."""
    head = data[:65536]
    if head[:3] == b"\xef\xbb\xbf":
        head = head[3:]
    if head[:7] == b"STRING " or head[:8] == b"STRING\t":
        return "war3map.wts"
    magics = {b"W3E!": "war3map.w3e", b"W3do": "war3map.doo", b"MP3W": "war3map.wpm",
              b"WTG!": "war3map.wtg", b"BLP1": "image.blp", b"BLP2": "image.blp",
              b"RIFF": "sound.wav", b"MDLX": "model.mdx", b"OggS": "sound.ogg",
              b"DDS ": "image.dds", b"\x89PNG": "image.png", b"GIF8": "image.gif"}
    if head[:4] in magics:
        return magics[head[:4]]
    if head[:3] == b"ID3" or (len(head) > 2 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0 and head[1] & 0x06):
        return "sound.mp3"
    if head[:2] == b"MZ":
        return "binary.exe"
    if head[:4] == b"ID;P":
        return "data.slk"
    if re.match(rb"\[[^\]\r\n]{1,16}\]\s*\r?\n[A-Za-z_]+\s*=", head):
        return "profile.txt"
    if b"endfunction" in head and (b"function " in head):
        return "war3map.j"
    if b"globals" in head and b"endglobals" in data[:2000000]:
        return "war3map.j"
    if b"function main" in head or (b"function " in head and b"\nend" in head and b"endfunction" not in head):
        return "war3map.lua"
    if len(data) >= 12:
        ver = struct.unpack_from("<I", data, 0)[0]
        if 18 <= ver <= 40 and len(data) > 100:
            # w3i thuong co ten map (cstring) ngay sau cac field version
            off = 4 + (16 if ver >= 28 else 0)
            # bo qua; chi nhan dang yeu
            if b"TRIGSTR_" in data[:400] or all(c < 128 for c in data[off + 8:off + 40]):
                if ver >= 25 and data[off + 8:off + 40].strip(b"\x00").isascii():
                    return "war3map.w3i?"
    return None


# ----------------------------------------------------------------------------
# Archive
# ----------------------------------------------------------------------------
class _Candidate:
    pass


class MPQArchive:
    def __init__(self, source, max_candidates=64, probe_names=None):
        """source: duong dan file hoac bytes."""
        self.notes = []          # canh bao khi mo
        self.hm3w = None         # thong tin header HM3W (neu co)
        self.wrap32 = False      # offset cong modulo 2^32 (kieu Warcraft III)
        self.variant = ""
        if isinstance(source, (bytes, bytearray, memoryview)):
            self._f = None
            self._buf = bytes(source)
            self.path = None
            self.file_size = len(self._buf)
        else:
            self._f = open(source, "rb")
            self._buf = None
            self.path = str(source)
            self._f.seek(0, 2)
            self.file_size = self._f.tell()
        self._mm = None
        if self._f is not None and self.file_size > 0:
            try:
                self._mm = mmap.mmap(self._f.fileno(), 0, access=mmap.ACCESS_READ)
            except (OSError, ValueError):
                self._mm = None
        try:
            self._parse_hm3w()
            self._cache_listfile = None
            self._open(max_candidates)
        except BaseException:
            self.close()   # khong de ro ri file khi map hong / khong phai MPQ
            raise

    # ---- low-level IO
    def _read_at(self, off, n):
        if off < 0 or n < 0:
            return b""
        if self._buf is not None:
            return self._buf[off:off + n]
        if self._mm is not None:
            return self._mm[off:off + n]
        self._f.seek(off)
        return self._f.read(n)

    def _find_all(self, needle, limit):
        res = []
        pos = 0
        while len(res) < limit:
            if self._buf is not None:
                p = self._buf.find(needle, pos)
            elif self._mm is not None:
                p = self._mm.find(needle, pos)
            else:
                break
            if p < 0:
                break
            res.append(p)
            pos = p + 1
        return res

    def close(self):
        if self._mm is not None:
            try:
                self._mm.close()
            except Exception:
                pass
        if self._f is not None:
            self._f.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    # ---- HM3W
    def _parse_hm3w(self):
        h = self._read_at(0, 512)
        if h[:4] == b"HM3W" and len(h) >= 16:
            end = h.find(b"\x00", 8)
            name = h[8:end if end > 0 else 64].decode("utf-8", "replace")
            flags = struct.unpack_from("<I", h, end + 1)[0] if end > 0 and end + 5 <= len(h) else None
            maxp = struct.unpack_from("<I", h, end + 5)[0] if end > 0 and end + 9 <= len(h) else None
            self.hm3w = {"name": name, "flags": flags, "max_players": maxp}

    # ---- header candidates
    def _candidate_offsets(self, max_candidates):
        offs = []
        seen = set()

        def add(o):
            if o not in seen and 0 <= o < self.file_size - 32:
                seen.add(o)
                offs.append(o)

        # 1. offset chuan: 0 va 512 (HM3W) va boi so 512 dau file
        for o in range(0, min(self.file_size, 512 * 16), 512):
            if self._read_at(o, 4) == b"MPQ\x1a":
                add(o)
        # 2. user data header MPQ\x1b -> header offset
        for p in self._find_all(b"MPQ\x1b", 8):
            ud = self._read_at(p, 12)
            if len(ud) >= 12:
                add(p + struct.unpack_from("<I", ud, 8)[0])
                self.notes.append("tim thay MPQ user-data header tai 0x%X" % p)
        # 3. quet moi 'MPQ\x1a'
        for p in self._find_all(b"MPQ\x1a", max_candidates):
            add(p)
        return offs

    def _try_candidate(self, base):
        """Thu 1 header MPQ tai base. Tra ve ung vien tot nhat trong cac cach hieu header:
        - "v0/wrap": nhu Warcraft III (Storm cua game): chi dung truong 32-bit cua header v1, bo qua header_size /
          format_version / archive_size (map bao ve hay ghi rac vao day, vd format=54), offset cong theo modulo 2^32
          (bang dat TRUOC header: offset "am" 0xFFFE5FE0...).
        - "v1+": doc phan cao 16-bit cua offset (chi khi format 1..3 va header_size hop ly)."""
        hdr = self._read_at(base, 208)
        if len(hdr) < 32 or hdr[:4] != b"MPQ\x1a":
            return None
        hsize, asize, fmt, shift, hoff, boff, hcnt, bcnt = struct.unpack_from("<IIHHIIII", hdr, 4)
        variants = [("v0/wrap", hoff, boff, True, 0)]
        if fmt in (1, 2, 3) and hsize in (44, 208) and len(hdr) >= 44:
            hi_block, hhi, bhi = struct.unpack_from("<QHH", hdr, 32)
            if hhi or bhi or hi_block:
                variants.append(("v1+", hoff | (hhi << 32), boff | (bhi << 32), False, hi_block))
        best = None
        for vname, ho, bo, wrap, hi_block in variants:
            c = self._try_tables(base, hsize, asize, fmt, shift, ho, bo, hcnt, bcnt, wrap, hi_block)
            if c is None:
                continue
            c.variant = vname
            if fmt not in (0, 1, 2, 3) or hsize not in (32, 44, 208):
                c.warnings.append("header MPQ co truong rac (header_size=%d, format=%d) -> doc kieu Warcraft III (v0)"
                                  % (hsize, fmt))
            if best is None or c.score > best.score:
                best = c
        return best

    def _abs(self, base, off, wrap):
        return (base + off) & M32 if wrap else base + off

    def _try_tables(self, base, hsize, asize, fmt, shift, hoff, boff, hcnt, bcnt, wrap, hi_block):
        c = _Candidate()
        c.base = base
        c.wrap = wrap
        c.header_size, c.archive_size, c.format_version, c.shift = hsize, asize, fmt, shift
        c.warnings = []
        if shift > 15:
            c.warnings.append("block_size shift bat thuong (%d) -> dung 3" % shift)
            shift = 3
        c.sector_size = 512 << shift
        c.hi_block_off = hi_block
        c.hash_off, c.block_off, c.hash_cnt_hdr, c.block_cnt_hdr = hoff, boff, hcnt, bcnt
        # --- hash table
        habs = self._abs(base, hoff, wrap)
        avail_h = self.file_size - habs
        if avail_h < 16:
            return None
        n = min(hcnt, avail_h // 16)
        if n != hcnt:
            c.warnings.append("hash table bi cat: %d -> %d entry" % (hcnt, n))
        raw = self._read_at(habs, n * 16)
        raw = decrypt_block(raw, hash_string("(hash table)", 3))
        c.hash = [struct.unpack_from("<IIHHI", raw, i * 16) for i in range(len(raw) // 16)]
        # --- block table
        babs = self._abs(base, boff, wrap)
        avail_b = self.file_size - babs
        if avail_b < 16:
            return None
        m = min(bcnt, avail_b // 16)
        if m != bcnt:
            c.warnings.append("block table bi cat: %d -> %d entry" % (bcnt, m))
        raw = self._read_at(babs, m * 16)
        raw = decrypt_block(raw, hash_string("(block table)", 3))
        c.blocks = [struct.unpack_from("<IIII", raw, i * 16) for i in range(len(raw) // 16)]
        if wrap and (habs < base or babs < base):
            c.warnings.append("bang hash/block nam truoc header MPQ (offset am 32-bit: hash 0x%X, block 0x%X)" % (habs, babs))
        # hi-block table (v1+)
        c.hi = None
        if hi_block and not wrap:
            raw = self._read_at(base + hi_block, len(c.blocks) * 2)
            if len(raw) == len(c.blocks) * 2:
                c.hi = struct.unpack("<%dH" % len(c.blocks), raw)
        # --- score
        nb = len(c.blocks)
        valid = sum(1 for h in c.hash if h[4] < nb)
        empty = sum(1 for h in c.hash if h[4] in (HASH_EMPTY, HASH_DELETED))
        c.valid_hash = valid
        c.score = valid * 1 + (empty * 0.01)
        # block hop ly (offset nam trong file, size <= 1GB)
        sane = sum(1 for (o, cs, fs, fl) in c.blocks
                   if fl & FLAG_EXISTS and fs <= 0x40000000 and self._abs(base, o, wrap) + min(cs, 1) <= self.file_size)
        c.score += sane * 0.5
        # probe: ten chuan co trong hash khong?
        c.index = self._build_index(c)
        probes = ("war3map.w3i", "war3map.j", "war3map.lua", "war3map.wts", "(listfile)", "war3map.w3e",
                  "war3map.doo", "war3map.wtg", "scripts\\war3map.j", "war3map.w3u")
        hits = 0
        for p in probes:
            if (hash_string(p, 1), hash_string(p, 2)) in c.index:
                hits += 1
        c.probe_hits = hits
        c.score += hits * 1000
        if nb == 0 or valid == 0:
            c.score -= 1e6
        return c

    @staticmethod
    def _build_index(c):
        idx = {}
        nb = len(c.blocks)
        for i, (a, b, loc, plat, bi) in enumerate(c.hash):
            if bi < nb:
                idx.setdefault((a, b), []).append((i, loc, plat, bi))
        return idx

    def _open(self, max_candidates):
        cands = []
        for off in self._candidate_offsets(max_candidates):
            try:
                c = self._try_candidate(off)
            except (struct.error, MemoryError, OverflowError, ValueError):
                c = None
            if c is not None:
                cands.append(c)
        if not cands:
            raise MPQError("khong tim thay header MPQ hop le trong file")
        cands.sort(key=lambda c: -c.score)
        best = cands[0]
        if len(cands) > 1:
            self.notes.append("co %d header MPQ ung vien; chon offset 0x%X (probe_hits=%d)" %
                              (len(cands), best.base, best.probe_hits))
        if best.base not in (0, 512):
            self.notes.append("MPQ header o offset bat thuong 0x%X (header gia/bi doi cho?)" % best.base)
        for w in best.warnings:
            self.notes.append(w)
        self.base = best.base
        self.wrap32 = best.wrap
        self.variant = getattr(best, "variant", "")
        self.sector_size = best.sector_size
        self.format_version = best.format_version
        self.hash_table = best.hash
        self.blocks = best.blocks
        self.hi_blocks = best.hi
        self._index = best.index
        self.header = {
            "offset": best.base, "header_size": best.header_size, "archive_size": best.archive_size,
            "format_version": best.format_version, "sector_size": best.sector_size,
            "hash_entries": len(best.hash), "block_entries": len(best.blocks),
            "hash_entries_in_header": best.hash_cnt_hdr, "block_entries_in_header": best.block_cnt_hdr,
            "valid_hash_entries": best.valid_hash, "variant": getattr(best, "variant", ""),
        }

    # ---- lookup
    def find_blocks(self, name):
        """Tra ve list (hash_index, locale, platform, block_index) khop ten (moi locale)."""
        key = (hash_string(name, 1), hash_string(name, 2))
        return list(self._index.get(key, []))

    def has_file(self, name):
        return bool(self.find_blocks(name))

    # ---- block reading
    def block_info(self, bi):
        off, csize, fsize, flags = self.blocks[bi]
        if self.hi_blocks:
            off |= self.hi_blocks[bi] << 32
        return {"block": bi, "offset": off, "compressed_size": csize, "size": fsize, "flags": flags}

    def _key_candidates(self, name, off32, fsize, flags):
        base = name.replace("/", "\\").split("\\")[-1]
        k = hash_string(base, 3)
        adj = ((k + off32) & M32) ^ fsize
        return [adj, k] if flags & FLAG_FIX_KEY else [k, adj]

    def read_block(self, bi, name=None, notes=None):
        """Doc va giai nen 1 block. name can neu file bi ma hoa. Tra ve bytes."""
        if notes is None:
            notes = []
        if bi < 0 or bi >= len(self.blocks):
            raise MPQError("block index %d ngoai bang" % bi)
        off32, csize, fsize, flags = self.blocks[bi]
        off = off32 | ((self.hi_blocks[bi] << 32) if self.hi_blocks else 0)
        if not flags & FLAG_EXISTS:
            notes.append("block khong co co EXISTS")
        if flags & FLAG_DELETE:
            notes.append("block danh dau DELETE")
        if flags & FLAG_PATCH:
            raise MPQUnsupported("file patch (khong ho tro)")
        if fsize == 0:
            return b""
        if fsize > 0x40000000:
            raise MPQError("kich thuoc file khong hop ly: %d" % fsize)
        abs_off = self._abs(self.base, off, self.wrap32 and not self.hi_blocks)
        avail = self.file_size - abs_off
        if avail <= 0:
            raise MPQError("offset file nam ngoai archive (0x%X)" % abs_off)
        enc = bool(flags & FLAG_ENCRYPTED)
        keys = [0]
        if enc:
            if not name:
                raise MPQError("file ma hoa nhung khong biet ten (khong tinh duoc key)")
            keys = self._key_candidates(name, off32, fsize, flags)
        compressed = bool(flags & (FLAG_COMPRESS | FLAG_IMPLODE))
        implode_only = bool(flags & FLAG_IMPLODE) and not flags & FLAG_COMPRESS
        last_err = None
        for ki, key in enumerate(keys):
            try:
                if flags & FLAG_SINGLE_UNIT:
                    data = self._read_single(abs_off, csize, avail, fsize, flags, enc, key, compressed,
                                             implode_only, notes)
                else:
                    data = self._read_sectors(abs_off, csize, avail, fsize, flags, enc, key, compressed,
                                              implode_only, notes)
                if enc and ki > 0:
                    notes.append("dung key thay the #%d (FIX_KEY khong khop quy uoc)" % ki)
                if len(data) != fsize:
                    notes.append("kich thuoc giai nen %d khac khai bao %d" % (len(data), fsize))
                return data
            except MPQUnsupported:
                raise
            except MPQError as e:
                last_err = e
                continue
        raise last_err or MPQError("khong doc duoc block")

    def _read_single(self, abs_off, csize, avail, fsize, flags, enc, key, compressed, implode_only, notes):
        n = csize if 0 < csize <= avail else avail
        if csize > avail:
            notes.append("compressed size %d lon hon du lieu con lai %d" % (csize, avail))
        raw = self._read_at(abs_off, n)
        if enc:
            raw = decrypt_block(raw, key)
        if compressed and len(raw) < fsize or (compressed and csize != fsize):
            try:
                return decompress_sector(raw, fsize, implode_only)
            except MPQUnsupported:
                raise
            except MPQError:
                # compressed size co the sai: thu doc nhieu hon
                if n < avail and not enc:
                    raw2 = self._read_at(abs_off, min(avail, max(csize * 2, fsize + 64)))
                    notes.append("compressed size sai; doc rong hon")
                    return decompress_sector(raw2, fsize, implode_only)
                raise
        return raw[:fsize]

    def _read_sectors(self, abs_off, csize, avail, fsize, flags, enc, key, compressed, implode_only, notes):
        ss = self.sector_size
        nsec = (fsize + ss - 1) // ss
        if not compressed:
            raw = self._read_at(abs_off, min(fsize, avail))
            if len(raw) < fsize:
                notes.append("file bi cat: %d/%d byte" % (len(raw), fsize))
            if enc:
                parts = []
                for i in range(nsec):
                    parts.append(decrypt_block(raw[i * ss:(i + 1) * ss], (key + i) & M32))
                raw = b"".join(parts)
            return raw
        ntab = nsec + 1 + (1 if flags & FLAG_SECTOR_CRC else 0)
        tab = self._read_at(abs_off, ntab * 4)
        if len(tab) < ntab * 4:
            raise MPQError("sector offset table bi cat")
        if enc:
            tab = decrypt_block(tab, (key - 1) & M32)
        offs = list(struct.unpack("<%dI" % ntab, tab))
        ok = offs[0] in (ntab * 4, (nsec + 1) * 4) and all(offs[i] <= offs[i + 1] for i in range(nsec)) \
            and offs[nsec] <= avail
        if not ok and enc:
            # key sai -> that bai de thu key khac
            raise MPQError("sector table khong hop le (key sai?)")
        if not ok:
            notes.append("sector offset table khong hop le -> quet tuan tu")
            return self._read_sectors_sequential(abs_off, avail, fsize, nsec, flags, implode_only, notes)
        out = []
        for i in range(nsec):
            s, e = offs[i], offs[i + 1]
            expected = min(ss, fsize - i * ss)
            chunk = self._read_at(abs_off + s, e - s)
            if enc:
                chunk = decrypt_block(chunk, (key + i) & M32)
            try:
                out.append(decompress_sector(chunk, expected, implode_only))
            except MPQUnsupported:
                raise
            except MPQError as ex:
                if enc:
                    raise MPQError("sector %d: %s" % (i, ex))
                raise MPQError("sector %d loi: %s" % (i, ex))
        return b"".join(out)

    def _read_sectors_sequential(self, abs_off, avail, fsize, nsec, flags, implode_only, notes):
        """Khi bang sector hong: giai nen lien tiep, dung unused_data de tim sector ke tiep."""
        ss = self.sector_size
        hdr = 4 * (nsec + 1 + (1 if flags & FLAG_SECTOR_CRC else 0))
        data = self._read_at(abs_off + hdr, min(avail - hdr, fsize + nsec * 64 + 65536)) if avail > hdr else b""
        pos = 0
        out = []
        for i in range(nsec):
            expected = min(ss, fsize - i * ss)
            if pos >= len(data):
                raise MPQError("quet tuan tu: het du lieu o sector %d" % i)
            if implode_only:
                raise MPQError("quet tuan tu khong ho tro implode")
            mask = data[pos]
            got = None
            if mask == 0x02:
                d = zlib.decompressobj()
                try:
                    got = d.decompress(data[pos + 1:]) + d.flush()
                    consumed = len(data) - (pos + 1) - len(d.unused_data)
                    pos += 1 + consumed
                except zlib.error:
                    got = None
            elif mask == 0x10:
                d = bz2.BZ2Decompressor()
                try:
                    got = d.decompress(data[pos + 1:])
                    pos += 1 + (len(data) - pos - 1 - len(d.unused_data))
                except (OSError, ValueError):
                    got = None
            if got is None or len(got) != expected:
                # co the la sector khong nen
                raw = data[pos:pos + expected]
                if len(raw) == expected and not (mask in (0x02, 0x10)):
                    got = raw
                    pos += expected
                else:
                    raise MPQError("quet tuan tu that bai o sector %d" % i)
            out.append(got)
        return b"".join(out)

    # ---- public file API
    def read_file_ex(self, name, validator=None):
        """Doc file theo ten. Thu moi hash entry khop (moi locale). Tra ve (bytes, info)."""
        cands = self.find_blocks(name)
        if not cands:
            raise MPQError("khong co trong hash table: %s" % name)
        errors = []
        seen_blocks = set()
        for (hi, loc, plat, bi) in cands:
            if bi in seen_blocks:
                continue
            seen_blocks.add(bi)
            notes = []
            try:
                data = self.read_block(bi, name, notes)
            except MPQError as e:
                errors.append("block %d (locale %d): %s" % (bi, loc, e))
                continue
            if validator and not validator(data):
                errors.append("block %d (locale %d): noi dung khong hop le" % (bi, loc))
                continue
            info = self.block_info(bi)
            info.update({"name": name, "locale": loc, "platform": plat, "notes": notes})
            return data, info
        raise MPQError("; ".join(errors))

    def read_file(self, name):
        return self.read_file_ex(name)[0]

    # ---- listfile & orphans
    def listfile(self):
        """Doc (listfile) neu co; tra ve list ten (co the rong)."""
        if self._cache_listfile is not None:
            return self._cache_listfile
        names = []
        try:
            data, _ = self.read_file_ex("(listfile)")
            text = data.decode("utf-8", "replace")
            for line in text.replace("\r", "\n").split("\n"):
                line = line.strip().strip(";")
                if line:
                    names.append(line)
        except MPQError:
            pass
        self._cache_listfile = names
        return names

    def named_blocks(self, names):
        """Tap block index khop voi 1 danh sach ten."""
        s = set()
        for n in names:
            for (_, _, _, bi) in self.find_blocks(n):
                s.add(bi)
        return s

    def read_unnamed_encrypted(self, bi):
        """v4.24: doc block ma hoa khong biet ten bang cach do key tu sector table (chi file nhieu sector, co nen).
        Tra ve bytes hoac raise MPQError."""
        off32, csize, fsize, flags = self.blocks[bi]
        if not flags & FLAG_ENCRYPTED:
            return self.read_block(bi)
        if flags & FLAG_SINGLE_UNIT or not flags & (FLAG_COMPRESS | FLAG_IMPLODE):
            raise MPQError("khong do duoc key (file 1 khoi / khong nen)")
        info = self.block_info(bi)
        abs_off = self._abs(self.base, info["offset"], self.wrap32 and not self.hi_blocks)
        raw = self._read_at(abs_off, 8)
        if len(raw) < 8:
            raise MPQError("block qua ngan")
        e0, e1 = struct.unpack("<2I", raw)
        nsec = (fsize + self.sector_size - 1) // self.sector_size
        last = None
        for d0 in ((nsec + 1) * 4, (nsec + 2) * 4):
            k = detect_file_key(e0, e1, self.sector_size, d0)
            if k is None:
                continue
            try:
                return self._read_sectors(abs_off, csize, self.file_size - abs_off, fsize, flags, True, k, True,
                                          bool(flags & FLAG_IMPLODE) and not flags & FLAG_COMPRESS, [])
            except MPQError as e:
                last = e
        raise last or MPQError("khong do duoc key")

    def recover_orphans(self, known_names=(), max_size=64 * 1024 * 1024, keep_types=None, progress=None):
        """Doc moi block khong khop ten nao; nhan dang bang noi dung.
        Tra ve list dict {block, guess, size, data(optional)}. Chi doc block khong ma hoa."""
        taken = self.named_blocks(known_names)
        res = []
        for bi, (off, csize, fsize, flags) in enumerate(self.blocks):
            if bi in taken or fsize == 0 or fsize > max_size:
                continue
            if not flags & FLAG_EXISTS:
                continue
            if flags & FLAG_ENCRYPTED:
                res.append({"block": bi, "guess": None, "size": fsize, "error": "ma hoa, khong biet ten", "data": None})
                continue
            try:
                data = self.read_block(bi, None, [])
            except MPQError as e:
                res.append({"block": bi, "guess": None, "size": fsize, "error": str(e), "data": None})
                continue
            g = sniff_content(data)
            keep = keep_types is None or g in keep_types
            res.append({"block": bi, "guess": g, "size": len(data), "error": None, "data": data if keep else None})
            if progress:
                progress(bi, len(self.blocks))
        return res
