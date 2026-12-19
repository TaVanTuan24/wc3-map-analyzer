"""Ghi lai map (.w3x/.w3m) sau khi sua: MPQ v1 moi, giu nguyen moi file khong sua.

Nguyen tac:
 - Header HM3W 512 byte giu nguyen (ten map, co, so nguoi choi).
 - Moi block KHONG sua duoc chep nguyen byte (giu nen / ma hoa / co) - tru file ma hoa FIX_KEY (key phu thuoc offset):
   biet ten -> giai ma roi ma hoa lai theo offset moi; khong biet ten -> chep nguyen + canh bao.
 - Bang hash giu nguyen tung entry (ke ca entry cua file khong biet ten) -> block index khong doi.
 - File sua: nen zlib theo sector (giu co ma hoa cua ban goc neu co).
 - (attributes): cap nhat CRC32/MD5 cua block da sua (neu dung dinh dang). (listfile): chi them ten khi them file moi
   va map da co (listfile); khong tu tao (listfile) moi (giu "bao ve" cua map).
 - Chu ky NGIS / du lieu sau archive bi bo (chu ky khong con dung sau khi sua).
"""
import hashlib
import os
import struct
import zlib

import wc3_mpq as mq
from wc3_mpq import (FLAG_COMPRESS, FLAG_ENCRYPTED, FLAG_EXISTS, FLAG_FIX_KEY, FLAG_IMPLODE, FLAG_SINGLE_UNIT,
                     HASH_DELETED, HASH_EMPTY, decrypt_block, encrypt_block, hash_string)

M32 = 0xFFFFFFFF


class MPQWriteError(Exception):
    """Loi ghi map - thong diep tieng Viet cho nguoi dung."""


def _file_key(name, rel_off, fsize, flags):
    k = hash_string(name.replace("/", "\\").split("\\")[-1], 3)
    if flags & FLAG_FIX_KEY:
        k = ((k + rel_off) & M32) ^ fsize
    return k


def pack_file(data, name, rel_off, sector_size, template_flags=0):
    """-> (block_bytes, csize, fsize, flags). Nen zlib (0x02) tung sector; giu co ma hoa/single-unit cua ban goc."""
    fsize = len(data)
    if fsize == 0:
        return b"", 0, 0, FLAG_EXISTS
    enc = template_flags & (FLAG_ENCRYPTED | FLAG_FIX_KEY)
    if enc and not name:
        raise MPQWriteError("Không mã hoá được file vì không biết tên")
    flags = FLAG_EXISTS | FLAG_COMPRESS | enc
    key = _file_key(name, rel_off, fsize, flags) if enc else 0

    def comp(chunk):
        c = zlib.compress(chunk, 9)
        return b"\x02" + c if len(c) + 1 < len(chunk) else bytes(chunk)

    if template_flags & FLAG_SINGLE_UNIT:
        flags |= FLAG_SINGLE_UNIT
        body = comp(data)
        if enc:
            body = encrypt_block(body, key)
        return body, len(body), fsize, flags
    secs = [comp(data[i:i + sector_size]) for i in range(0, fsize, sector_size)]
    n = len(secs)
    offs = [4 * (n + 1)]
    for s in secs:
        offs.append(offs[-1] + len(s))
    table = struct.pack("<%dI" % (n + 1), *offs)
    if enc:
        table = encrypt_block(table, (key - 1) & M32)
        secs = [encrypt_block(s, (key + i) & M32) for i, s in enumerate(secs)]
    body = table + b"".join(secs)
    return body, len(body), fsize, flags


# ------------------------------------------------------------------ (attributes)
def update_attributes(attr, nblocks, changed):
    """attr: bytes (attributes) goc; changed: {block_index: bytes moi}. -> bytes moi hoac None neu khong hieu dinh dang."""
    if len(attr) < 8:
        return None
    ver, fl = struct.unpack_from("<II", attr, 0)
    if ver != 100:
        return None
    parts, pos = {}, 8
    sizes = [(1, 4), (2, 8), (4, 16)]
    for bit, sz in sizes:
        if fl & bit:
            parts[bit] = bytearray(attr[pos:pos + sz * nblocks])
            if len(parts[bit]) != sz * nblocks:
                return None
            pos += sz * nblocks
    rest = attr[pos:]
    if fl & 8:   # patch bits: (nblocks+7)//8
        need = (nblocks + 7) // 8
        if len(rest) < need:
            return None
    for bi, data in changed.items():
        if bi >= nblocks:
            continue
        if 1 in parts:
            struct.pack_into("<I", parts[1], bi * 4, zlib.crc32(data) & M32)
        if 4 in parts:
            parts[4][bi * 16:bi * 16 + 16] = hashlib.md5(data).digest()
    out = bytearray(attr[:8])
    for bit, sz in sizes:
        if bit in parts:
            out += parts[bit]
    return bytes(out + rest)


def _extend_attributes(attr, old_n, new_n):
    """Them entry 0 cho block moi them (attributes co mang theo so block)."""
    ver, fl = struct.unpack_from("<II", attr, 0)
    pos = 8
    out = bytearray(attr[:8])
    for bit, sz in ((1, 4), (2, 8), (4, 16)):
        if fl & bit:
            out += attr[pos:pos + sz * old_n] + bytes(sz * (new_n - old_n))
            pos += sz * old_n
    if fl & 8:
        bits = bytearray(attr[pos:pos + (old_n + 7) // 8])
        bits += bytes((new_n + 7) // 8 - len(bits))
        out += bits
        pos += (old_n + 7) // 8
    return bytes(out + attr[pos:])


# ------------------------------------------------------------------ hash table
def _fix_hash_size(entries, nblocks):
    """Bang hash cua game phai co so entry la luy thua cua 2. Map bi sua dem (bao ve) co the sai -> tim kich thuoc dung."""
    n = len(entries)
    if n and n & (n - 1) == 0:
        return list(entries)
    valid = sum(1 for e in entries if e[4] < nblocks)
    p = 1
    while p * 2 <= n:
        p *= 2
    while p >= 16:
        if sum(1 for e in entries[:p] if e[4] < nblocks) == valid:
            return list(entries[:p])
        p //= 2
    raise MPQWriteError("Bảng hash của map có kích thước bất thường (%d entry) - không dựng lại được an toàn" % n)


def _insert_hash(entries, name, bi):
    size = len(entries)
    a, b = hash_string(name, 1), hash_string(name, 2)
    start = hash_string(name, 0) & (size - 1)
    for k in range(size):
        i = (start + k) & (size - 1)
        if entries[i][4] in (HASH_EMPTY, HASH_DELETED):
            entries[i] = (a, b, 0, 0, bi)
            return
    raise MPQWriteError("Bảng hash đã đầy - không thêm được file %s" % name)


# ------------------------------------------------------------------ rebuild
def rebuild_map(src, out_path, replace, known_names=(), log=None):
    """src: duong dan map goc. replace: {ten_file: bytes moi}. known_names: ten file da biet (de xu ly FIX_KEY).
    Ghi out_path (khong bao gio ghi de src). Tra ve report dict."""
    L = log or (lambda s: None)
    if os.path.abspath(out_path) == os.path.abspath(src):
        raise MPQWriteError("Không được ghi đè lên map gốc - hãy chọn tên file khác")
    try:
        arc = mq.MPQArchive(src)
    except mq.MPQError as e:
        raise MPQWriteError("Không mở được map gốc: %s" % e)
    try:
        return _rebuild(arc, src, out_path, dict(replace), list(known_names), L)
    finally:
        arc.close()


def _rebuild(arc, src, out_path, replace, known_names, L):
    rep = {"copied": 0, "repacked": 0, "replaced": [], "added": [], "warnings": [], "dropped_tail": 0}
    ss = arc.sector_size
    shift = 0
    while (512 << shift) < ss:
        shift += 1
    nb0 = len(arc.blocks)
    blocks = list(arc.blocks)
    hashes = _fix_hash_size(arc.hash_table, nb0)
    if len(hashes) != len(arc.hash_table):
        rep["warnings"].append("bảng hash %d -> %d entry (sửa kích thước sai)" % (len(arc.hash_table), len(hashes)))
    # ten -> block
    name_of = {}
    for n in list(known_names) + list(arc.listfile()) + list(replace):
        for (_, _, _, bi) in arc.find_blocks(n):
            name_of.setdefault(bi, n)
    new_data = {}            # block -> bytes moi (file sua)
    for name, data in replace.items():
        bl = arc.find_blocks(name)
        if bl:
            for (_, _, _, bi) in bl:
                new_data[bi] = (name, data)
            rep["replaced"].append(name)
        else:
            bi = len(blocks)
            blocks.append((0, 0, 0, 0))
            new_data[bi] = (name, data)
            _insert_hash(hashes, name, bi)
            name_of[bi] = name
            rep["added"].append(name)
    # listfile: chi them ten moi neu map da co (listfile)
    if rep["added"] and arc.has_file("(listfile)") and "(listfile)" not in replace:
        try:
            lf = arc.read_file("(listfile)")
        except mq.MPQError as e:      # v4.23: (listfile) gia / hong (map bao ve) -> giu nguyen block, khong them ten
            lf = None
            rep["warnings"].append("(listfile) không đọc được (%s) - giữ nguyên, không thêm tên file mới" % e)
        if lf is not None:
            lf = lf.rstrip(b"\r\n") + b"\r\n" + b"\r\n".join(n.encode("utf-8") for n in rep["added"]) + b"\r\n"
            for (_, _, _, bi) in arc.find_blocks("(listfile)"):
                new_data[bi] = ("(listfile)", lf)
    # (attributes)
    if arc.has_file("(attributes)") and "(attributes)" not in replace:
        try:
            attr = arc.read_file("(attributes)")
            if len(blocks) != nb0:
                attr = _extend_attributes(attr, nb0, len(blocks))
            changed = {bi: d for bi, (n, d) in new_data.items()}
            upd = update_attributes(attr, len(blocks), changed)
            if upd is None:
                rep["warnings"].append("(attributes) không đúng định dạng chuẩn - giữ nguyên")
            else:
                for (_, _, _, bi) in arc.find_blocks("(attributes)"):
                    new_data[bi] = ("(attributes)", upd)
        except mq.MPQError as e:
            rep["warnings"].append("không đọc được (attributes): %s" % e)
    # ---- du lieu
    hm3w = None
    for pos in (arc.base - 512, 0):     # header HM3W thuong nam ngay truoc MPQ (co map co rac o dau file)
        if pos >= 0 and arc._read_at(pos, 4) == b"HM3W":
            hm3w = arc._read_at(pos, 512)
            if pos:
                rep["warnings"].append("bỏ %d byte rác trước header HM3W" % pos)
            break
    if hm3w is None:
        rep["warnings"].append("map không có header HM3W - tạo header tối thiểu")
        hm3w = b"HM3W" + bytes(508)
    body = bytearray()
    out_blocks = []
    dedup = {}
    for bi, (off32, csize, fsize, flags) in enumerate(blocks):
        rel = 32 + len(body)
        if bi in new_data:
            name, data = new_data[bi]
            raw, cs, fs, fl = pack_file(data, name, rel, ss, flags if bi < nb0 else 0)
            body += raw
            out_blocks.append((rel, cs, fs, fl))
            continue
        off = off32 | ((arc.hi_blocks[bi] << 32) if arc.hi_blocks else 0)
        absoff = arc._abs(arc.base, off, getattr(arc, "wrap32", False) and not arc.hi_blocks)
        if not flags & FLAG_EXISTS or absoff + csize > arc.file_size or (csize == 0 and fsize):
            out_blocks.append((rel, 0, 0, 0))     # block hong/khong dung: giu cho de khong lech chi so
            continue
        if flags & FLAG_ENCRYPTED and flags & FLAG_FIX_KEY and off != rel:   # cung offset -> key khong doi, chep nguyen
            nm = name_of.get(bi)
            if nm:
                data = arc.read_block(bi, nm)
                raw, cs, fs, fl = pack_file(data, nm, rel, ss, flags)
                body += raw
                out_blocks.append((rel, cs, fs, fl))
                rep["repacked"] += 1
                continue
            rep["warnings"].append("block %d mã hoá FIX_KEY nhưng không biết tên - chép nguyên (có thể không đọc được)" % bi)
        k = (absoff, csize)
        if k in dedup:
            r0 = dedup[k]
            out_blocks.append((r0, csize, fsize, flags))
            continue
        dedup[k] = rel
        body += arc._read_at(absoff, csize)
        out_blocks.append((rel, csize, fsize, flags))
        rep["copied"] += 1
    hash_off = 32 + len(body)
    hraw = b"".join(struct.pack("<IIHHI", *e) for e in hashes)
    body += encrypt_block(hraw, hash_string("(hash table)", 3))
    block_off = 32 + len(body)
    braw = b"".join(struct.pack("<IIII", *b) for b in out_blocks)
    body += encrypt_block(braw, hash_string("(block table)", 3))
    arch_size = 32 + len(body)
    if arch_size > 0xFFFFFFFF:
        raise MPQWriteError("Map quá lớn (> 4 GB)")
    hdr = struct.pack("<4sIIHHIIII", b"MPQ\x1a", 32, arch_size, 0, shift, hash_off, block_off, len(hashes), len(out_blocks))
    asz = arc.header.get("archive_size") or 0
    if asz > arc.file_size or arc.header.get("variant") == "v0/wrap" and arc.header.get("format_version", 0) > 3:
        asz = 0     # archive_size rac (map bao ve) -> khong tinh "tail"
    tail = arc.file_size - (arc.base + asz)
    if asz and arc.base + asz < arc.file_size and tail > 0:
        rep["dropped_tail"] = tail
    tmp = out_path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(hm3w[:512].ljust(512, b"\0"))
        fh.write(hdr)
        fh.write(body)
    os.replace(tmp, out_path)
    rep["size"] = os.path.getsize(out_path)
    rep["blocks"] = len(out_blocks)
    rep["hash_entries"] = len(hashes)
    L("[+] Ghi map: %s (%s byte, %d block, sửa %d file, thêm %d)" % (
        out_path, format(rep["size"], ","), len(out_blocks), len(rep["replaced"]), len(rep["added"])))
    return rep
