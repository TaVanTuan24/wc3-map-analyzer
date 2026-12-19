# -*- coding: utf-8 -*-
"""Tao MPQ/W3X gia lap de test (co the tao cac kieu 'bao ve')."""
import bz2
import lzma
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_mpq as mq

M32 = 0xFFFFFFFF


def _bits_to_bytes(bits):
    out = bytearray((len(bits) + 7) // 8)
    for i, b in enumerate(bits):
        if b:
            out[i >> 3] |= 1 << (i & 7)
    return bytes(out)


def _find_code(table, symbol):
    for ln in range(1, 14):
        for v in range(1 << ln):
            bits = [(v >> i) & 1 for i in range(ln)]
            br = mq._PKBits(_bits_to_bytes(bits + [0] * 16))
            try:
                if mq._pk_decode(br, table) == symbol and br.pos == ln:
                    return bits
            except mq.MPQError:
                pass
    raise ValueError


def pk_implode_literals(data):
    """PKWARE stream chi gom literal (khong ma hoa) + end code. Hop le cho pk_explode."""
    bits = []
    for b in data:
        bits.append(0)
        bits.extend((b >> i) & 1 for i in range(8))
    bits.append(1)
    bits.extend(_find_code(mq._PK_LEN, 15))
    bits.extend([1] * 8)  # extra bits: 264+255 = 519 => end
    return bytes([0, 4]) + _bits_to_bytes(bits)


def sparse_compress(data):
    out = bytearray(struct.pack(">I", len(data)))
    i = 0
    while i < len(data):
        if data[i] == 0:
            j = i
            while j < len(data) and data[j] == 0 and j - i < 130:
                j += 1
            if j - i >= 3:
                out.append(j - i - 3)
                i = j
                continue
        j = i
        while j < len(data) and j - i < 128 and not (data[j] == 0 and data[j:j + 3] == b"\0\0\0"):
            j += 1
        if j == i:
            j = i + 1
        out.append(0x80 | (j - i - 1))
        out += data[i:j]
        i = j
    return bytes(out)


def lzma_payload(data):
    c = lzma.compress(data, format=lzma.FORMAT_ALONE)
    # FORMAT_ALONE: props(5) size(8) stream ; MPQ wants: filter(0) + that
    return b"\x00" + c


def _compress_chunk(chunk, method):
    """tra ve bytes co mask (hoac pk-only khi method='implode')."""
    if method == "zlib":
        return b"\x02" + zlib.compress(chunk)
    if method == "bz2":
        return b"\x10" + bz2.compress(chunk)
    if method == "pk":
        return b"\x08" + pk_implode_literals(chunk)
    if method == "implode":
        return pk_implode_literals(chunk)
    if method == "sparse":
        return b"\x20" + sparse_compress(chunk)
    if method == "sparse+zlib":
        return b"\x22" + zlib.compress(sparse_compress(chunk))
    if method == "lzma":
        return b"\x12" + lzma_payload(chunk)
    raise ValueError(method)


class F:
    def __init__(self, name, data, method="zlib", encrypt=False, fix_key=False, single=False,
                 in_hash=True, locale=0, bad_csize=None, break_sector_table=False, crc=False, key_name=None):
        self.__dict__.update(locals())
        del self.__dict__["self"]


def build_mpq(files, sector_shift=3, hash_size=32, extra_hash=(), header_hash_count=None,
              header_block_count=None, listfile=False):
    ss = 512 << sector_shift
    files = list(files)
    if listfile:
        files.append(F("(listfile)", "\r\n".join(f.name for f in files).encode() + b"\r\n", "zlib"))
    body = bytearray()
    HDR = 32
    blocks = []
    for f in files:
        data = f.data
        method = f.method
        off = HDR + len(body)
        flags = mq.FLAG_EXISTS
        if method != "none":
            flags |= mq.FLAG_IMPLODE if method == "implode" else mq.FLAG_COMPRESS
        if f.encrypt:
            flags |= mq.FLAG_ENCRYPTED
            if f.fix_key:
                flags |= mq.FLAG_FIX_KEY
        if f.single:
            flags |= mq.FLAG_SINGLE_UNIT
        if f.crc:
            flags |= mq.FLAG_SECTOR_CRC
        fsize = len(data)
        base_key = mq.hash_string((f.key_name or f.name).replace("/", "\\").split("\\")[-1], 3)
        key = (((base_key + off - HDR + HDR) & M32) ^ fsize) if f.fix_key else base_key
        # NB: block offset stored = off (relative to MPQ start)
        key = (((base_key + off) & M32) ^ fsize) if f.fix_key else base_key
        if f.single:
            blob = data
            if method != "none":
                c = _compress_chunk(data, method)
                if len(c) < len(data):
                    blob = c
            if f.encrypt:
                blob = mq.encrypt_block(blob, key)
            csize = len(blob)
        else:
            nsec = (fsize + ss - 1) // ss
            chunks = []
            for i in range(nsec):
                ch = data[i * ss:(i + 1) * ss]
                if method != "none":
                    c = _compress_chunk(ch, method)
                    if len(c) < len(ch):
                        ch = c
                if f.encrypt:
                    ch = mq.encrypt_block(ch, (key + i) & M32)
                chunks.append(ch)
            if method != "none":
                ntab = nsec + 1 + (1 if f.crc else 0)
                offs = [ntab * 4]
                for ch in chunks:
                    offs.append(offs[-1] + len(ch))
                tab = struct.pack("<%dI" % (nsec + 1), *offs)
                if f.crc:
                    tab += struct.pack("<I", offs[-1] + 4 * nsec)
                if f.break_sector_table:
                    tab = bytes(len(tab))
                elif f.encrypt:
                    tab = mq.encrypt_block(tab, (key - 1) & M32)
                blob = tab + b"".join(chunks)
                if f.crc:
                    blob += bytes(4 * nsec)
            else:
                blob = b"".join(chunks)
            csize = len(blob)
        body += blob
        blocks.append((off, f.bad_csize if f.bad_csize is not None else csize, fsize, flags))
    # hash table
    hsize = hash_size
    hashes = [(HASH_E, HASH_E, 0xFFFF, 0xFFFF, HASH_E) for _ in range(hsize)]

    def put(name, loc, bi):
        h0 = mq.hash_string(name, 0) & (hsize - 1)
        a, b = mq.hash_string(name, 1), mq.hash_string(name, 2)
        i = h0
        while hashes[i][4] != HASH_E:
            i = (i + 1) % hsize
        hashes[i] = (a, b, loc, 0, bi)

    for bi, f in enumerate(files):
        if f.in_hash:
            put(f.name, f.locale, bi)
    for (name, loc, bi) in extra_hash:
        put(name, loc, bi)
    hoff = HDR + len(body)
    hraw = b"".join(struct.pack("<IIHHI", *h) for h in hashes)
    hraw = mq.encrypt_block(hraw, mq.hash_string("(hash table)", 3))
    boff = hoff + len(hraw)
    braw = b"".join(struct.pack("<IIII", *b) for b in blocks)
    braw = mq.encrypt_block(braw, mq.hash_string("(block table)", 3))
    total = boff + len(braw)
    hdr = b"MPQ\x1a" + struct.pack("<IIHHIIII", HDR, total, 0, sector_shift, hoff, boff,
                                   header_hash_count if header_hash_count is not None else hsize,
                                   header_block_count if header_block_count is not None else len(blocks))
    return hdr + bytes(body) + hraw + braw


HASH_E = 0xFFFFFFFF


def wrap_hm3w(mpq, name=b"Test Map", prefix_pad=0):
    h = bytearray(512)
    h[0:4] = b"HM3W"
    h[8:8 + len(name)] = name
    struct.pack_into("<II", h, 8 + len(name) + 1, 0, 12)
    return bytes(h) + b"\x00" * prefix_pad + mpq
