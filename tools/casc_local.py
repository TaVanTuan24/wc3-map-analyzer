"""Doc CASC cuc bo (Data/data/*.idx + data.NNN) cua Warcraft III 1.30+/Reforged - chi dung luc DEV de dung goi icon.
Khong nam trong exe. Dung:  python casc_local.py <thu muc game> <lenh>   (xem cuoi file)"""
import glob
import hashlib
import os
import struct
import zlib


def blte_decode(b):
    assert b[:4] == b"BLTE", b[:4]
    hs = struct.unpack(">I", b[4:8])[0]
    pos = 8
    chunks = []
    if hs == 0:
        chunks = [(None, None)]
        data_pos = 8
    else:
        flags_cnt = struct.unpack(">I", b[8:12])[0]
        cnt = flags_cnt & 0xFFFFFF
        pos = 12
        for _ in range(cnt):
            csz, dsz = struct.unpack(">II", b[pos:pos + 8])
            chunks.append((csz, dsz))
            pos += 24
        data_pos = hs
    out = bytearray()
    p = data_pos
    for csz, dsz in chunks:
        blk = b[p:p + csz] if csz is not None else b[p:]
        p += len(blk)
        t = blk[:1]
        body = blk[1:]
        if t == b"N":
            out += body
        elif t == b"Z":
            out += zlib.decompress(body)
        else:
            raise ValueError("BLTE kieu %r chua ho tro" % t)
    return bytes(out)


class Casc:
    def __init__(self, game_dir):
        self.root_dir = game_dir
        self.data_dir = os.path.join(game_dir, "Data", "data")
        self.idx = {}
        best = {}
        for f in glob.glob(os.path.join(self.data_dir, "*.idx")):
            n = os.path.basename(f)
            bucket, ver = n[:2], int(n[2:10], 16)
            if bucket not in best or ver > best[bucket][0]:
                best[bucket] = (ver, f)
        for _, f in best.values():
            self._load_idx(f)
        self._fh = {}
        info = open(os.path.join(game_dir, ".build.info"), encoding="utf-8").read().splitlines()
        hdr = [h.split("!")[0] for h in info[0].split("|")]
        row = dict(zip(hdr, info[1].split("|")))
        self.build_key = row["Build Key"]
        self.version = row.get("Version")
        cfg = self._config(self.build_key)
        self.root_ckey = bytes.fromhex(cfg["root"].split()[0])
        enc = cfg["encoding"].split()
        self.enc_ckey, self.enc_ekey = bytes.fromhex(enc[0]), bytes.fromhex(enc[1])
        self._load_encoding()

    def _config(self, key):
        p = os.path.join(self.root_dir, "Data", "config", key[:2], key[2:4], key)
        d = {}
        for line in open(p, encoding="utf-8"):
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                d[k.strip()] = v.strip()
        return d

    def _load_idx(self, f):
        d = open(f, "rb").read()
        blk = struct.unpack("<I", d[0x20:0x24])[0]
        pos = 0x28
        end = pos + blk
        while pos + 18 <= end:
            ek = d[pos:pos + 9]
            off5 = int.from_bytes(d[pos + 9:pos + 14], "big")
            size = struct.unpack("<I", d[pos + 14:pos + 18])[0]
            if size:
                self.idx[ek] = (off5 >> 30, off5 & 0x3FFFFFFF, size)
            pos += 18

    def read_ekey(self, ekey):
        ent = self.idx.get(bytes(ekey[:9]))
        if not ent:
            return None
        ai, off, size = ent
        fh = self._fh.get(ai)
        if fh is None:
            fh = self._fh[ai] = open(os.path.join(self.data_dir, "data.%03d" % ai), "rb")
        fh.seek(off)
        raw = fh.read(size)
        return blte_decode(raw[30:])

    def _load_encoding(self):
        d = self.read_ekey(self.enc_ekey)
        assert d[:2] == b"EN", d[:4]
        _, ver, ck_sz, ek_sz, cpage_kb, _epage_kb, cpages, _epages, _, esz = struct.unpack(">2sBBBHHIIBI", d[:22])
        pos = 22 + esz
        hdrs = []
        for _ in range(cpages):
            hdrs.append(d[pos:pos + ck_sz + 16])
            pos += ck_sz + 16
        self.c2e = {}
        psz = cpage_kb * 1024
        for i in range(cpages):
            page = d[pos + i * psz: pos + (i + 1) * psz]
            p = 0
            while p + 6 + ck_sz <= len(page):
                kc = page[p]
                if kc == 0:
                    break
                fsz = int.from_bytes(page[p + 1:p + 6], "big")
                ck = page[p + 6:p + 6 + ck_sz]
                eks = [page[p + 6 + ck_sz + j * ek_sz: p + 6 + ck_sz + (j + 1) * ek_sz] for j in range(kc)]
                self.c2e[ck] = eks[0]
                p += 6 + ck_sz + kc * ek_sz

    def read_ckey(self, ckey):
        ek = self.c2e.get(bytes(ckey))
        return self.read_ekey(ek) if ek else None

    def root_data(self):
        return self.read_ckey(self.root_ckey)
