# -*- coding: utf-8 -*-
"""
wc3_icons.py - Lay & giai ma icon (BLP1 / BLP2 / DDS / TGA) cho unit, item, ability.

- candidates(path): cac bien the ten file can thu (nguyen ban, doi .blp <-> .dds, them duoi, war3mapImported\\).
- decode_icon(data) -> PIL.Image RGBA.
    * BLP1 JPEG: du lieu 4 kenh luu nhu CMYK; giai ma tho (khong qua chuyen doi CMYK->RGB), dao bit neu can
      (tu nhan dang qua kenh alpha), roi doi thu tu BGRA -> RGBA. Giu dung mau + alpha.
    * BLP1/BLP2 bang mau (palettized, alpha 0/1/4/8 bit), BLP2 BGRA tho: bo giai ma rieng (nhanh, khong phu thuoc Pillow).
    * BLP2 DXT1/3/5, DDS, TGA, PNG: Pillow.
- GameIcons(dir): icon goc cua game tu thu muc Warcraft III:
    * ban classic 1.2x: War3Patch.mpq > War3xLocal.mpq > War3x.mpq > War3Local.mpq > War3.mpq (doc bang wc3_mpq);
    * thu muc da giai nen san (vd. xuat tu CascView): file roi theo duong dan ReplaceableTextures\\...;
    * Reforged (CASC, co .build.info): CHUA ho tro doc truc tiep -> bao 'casc'.
- Cau hinh: wc3_analyzer_config.json canh .exe (hoac thu muc hien hanh khi chay .py): {"wc3_dir": "..."}.
"""
import io
import json
import os
import struct
import sys

CONFIG_NAME = "wc3_analyzer_config.json"
GAME_MPQS = ["War3Patch.mpq", "War3xLocal.mpq", "War3x.mpq", "War3Local.mpq", "War3.mpq"]


# ---------------------------------------------------------------------------- cau hinh
def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.getcwd()


def config_path():
    return os.path.join(app_dir(), CONFIG_NAME)


def load_config():
    try:
        with open(config_path(), "r", encoding="utf-8") as fh:
            d = json.load(fh)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(cfg):
    p = config_path()
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, p)
    return p


# ---------------------------------------------------------------------------- ten file
def norm_path(p):
    return (p or "").strip().strip('"').replace("/", "\\")


def candidates(path):
    p = norm_path(path)
    if not p:
        return []
    out = [p]
    root, ext = os.path.splitext(p)
    e = ext.lower()
    if e == ".blp":
        out.append(root + ".dds")
    elif e == ".dds":
        out.append(root + ".blp")
    elif e in (".tga", ".png", ".jpg"):      # WC3 1.31+/Reforged ghi Art la .tga nhung file that la .blp
        out += [root + ".blp", root + ".dds"]
    else:
        out += [p + ".blp", p + ".dds"]
    base = p.rsplit("\\", 1)[-1]
    if "\\" not in p:
        out += ["war3mapImported\\" + c for c in list(out)]
    elif p.lower().startswith("war3mapimported\\"):
        out.append(base)
    seen, res = set(), []
    for c in out:
        if c.lower() not in seen:
            seen.add(c.lower())
            res.append(c)
    return res


# ---------------------------------------------------------------------------- giai ma
class IconDecodeError(Exception):
    pass


def _unpack_alpha(raw, n, bits):
    """alpha bit-packed (1/4/8 bit, LSB truoc) -> bytes n phan tu 0..255."""
    if bits == 8:
        a = bytes(raw[:n])
        return a + b"\xff" * (n - len(a))
    out = bytearray(n)
    per = 8 // bits
    mask = (1 << bits) - 1
    scale = 255 // mask
    for i in range(n):
        byte = raw[i // per] if i // per < len(raw) else 0xFF
        out[i] = ((byte >> ((i % per) * bits)) & mask) * scale
    return bytes(out)


def _palettized(data, pal_off, idx_off, w, h, alpha_bits):
    from PIL import Image
    n = w * h
    pal = data[pal_off:pal_off + 1024]
    if len(pal) < 1024:
        pal = pal + b"\0" * (1024 - len(pal))
    idx = data[idx_off:idx_off + n]
    if len(idx) < n:
        raise IconDecodeError("du lieu index bi cat")
    # BGRA palette -> RGB qua lut
    lut_r = bytes(pal[i * 4 + 2] for i in range(256))
    lut_g = bytes(pal[i * 4 + 1] for i in range(256))
    lut_b = bytes(pal[i * 4] for i in range(256))
    r = idx.translate(lut_r)
    g = idx.translate(lut_g)
    b = idx.translate(lut_b)
    a = _unpack_alpha(data[idx_off + n:], n, alpha_bits) if alpha_bits in (1, 4, 8) else b"\xff" * n
    bands = [Image.frombytes("L", (w, h), x) for x in (r, g, b, a)]
    return Image.merge("RGBA", bands)


def _jpeg_bgra(jpeg_bytes, alpha_bits):
    """JPEG 4 kenh cua BLP -> RGBA. Doc kenh tho (khong qua CMYK->RGB cua Pillow)."""
    from PIL import Image, ImageChops
    from PIL.JpegImagePlugin import JpegImageFile
    im = JpegImageFile(io.BytesIO(jpeg_bytes))
    if im.mode == "CMYK":
        t = im.tile[0]
        im.tile = [t._replace(args=(t.args[0], "CMYK"))]   # kenh tho, khong dao Adobe
        im.load()
        c0, c1, c2, c3 = im.split()
        # Quy uoc BLP: 4 kenh = B,G,R,A. Phan lon file (ke ca file trong map test) luu dang dao bit
        # (gia tri tho = 255 - BGRA). Nhan dang qua kenh alpha: icon gan nhu luon dac (alpha ~255).
        mean_a = sum(i * v for i, v in enumerate(c3.histogram())) / max(1, c3.width * c3.height)
        if mean_a < 128:
            c0, c1, c2, c3 = (ImageChops.invert(x) for x in (c0, c1, c2, c3))
        a = c3 if alpha_bits else Image.new("L", im.size, 255)
        return Image.merge("RGBA", (c2, c1, c0, a))
    # JPEG 3 kenh (hiem): coi la BGR
    im = im.convert("RGB")
    b_, g_, r_ = im.split()
    return Image.merge("RGBA", (r_, g_, b_, Image.new("L", im.size, 255)))


def _pillow(data):
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    im.load()
    return im.convert("RGBA")


def decode_icon(data):
    """bytes BLP1/BLP2/DDS/TGA/PNG -> PIL.Image RGBA (mipmap 0). Loi -> IconDecodeError."""
    if not data or len(data) < 16:
        raise IconDecodeError("du lieu rong")
    magic = data[:4]
    try:
        if magic == b"BLP1":
            comp, alpha_bits, w, h, ptype, _mips = struct.unpack("<6I", data[4:28])
            offs = struct.unpack("<16I", data[28:92])
            lens = struct.unpack("<16I", data[92:156])
            if not (0 < w <= 4096 and 0 < h <= 4096):
                raise IconDecodeError("kich thuoc BLP1 la: %dx%d" % (w, h))
            if comp == 0:
                hs = struct.unpack("<I", data[156:160])[0]
                head = data[160:160 + hs]
                return _jpeg_bgra(head + data[offs[0]:offs[0] + lens[0]], alpha_bits)
            if comp == 1:
                ab = alpha_bits if ptype in (3, 4) or alpha_bits else 0
                return _palettized(data, 156, offs[0], w, h, ab)
            raise IconDecodeError("BLP1 nen la: %d" % comp)
        if magic == b"BLP2":
            btype, enc, adepth, aenc, _mips = struct.unpack("<IBBBB", data[4:12])
            w, h = struct.unpack("<II", data[12:20])
            offs = struct.unpack("<16I", data[20:84])
            if not (0 < w <= 4096 and 0 < h <= 4096):
                raise IconDecodeError("kich thuoc BLP2 la: %dx%d" % (w, h))
            if btype == 1 and enc == 1:
                return _palettized(data, 148, offs[0], w, h, adepth)
            if btype == 1 and enc == 3:
                from PIL import Image
                raw = data[offs[0]:offs[0] + w * h * 4]
                im = Image.frombytes("RGBA", (w, h), raw, "raw", "BGRA")
                return im
            return _pillow(data)   # DXT1/3/5
        return _pillow(data)       # DDS / TGA / PNG ...
    except IconDecodeError:
        raise
    except Exception as e:  # Pillow / struct loi
        raise IconDecodeError("%s: %s" % (type(e).__name__, e))


def resolve(path, map_data, game=None):
    """Tim bytes icon theo thu tu: map -> thu muc game cua nguoi dung (ghi de) -> goi icon dong goc san.
    -> ('map'|'game'|'bundled', bytes) hoac (None, None)."""
    if not path:
        return None, None
    d = (map_data or {}).get(norm_path(path).lower())
    if d:
        return "map", d
    if game is not None and getattr(game, "ok", False):
        d = game.get(path)
        if d:
            return "game", d
    import wc3_builtin
    d = wc3_builtin.icon_bytes(path)
    if d:
        return "bundled", d
    return None, None


def to_png_bytes(im, size=None):
    if size and im.size != (size, size):
        from PIL import Image
        im = im.resize((size, size), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=False)
    return buf.getvalue()


# ---------------------------------------------------------------------------- tim trong map
def find_in_archive(read, path):
    """read(name)->bytes|None. -> (ten_that, bytes) hoac (None, None)."""
    for c in candidates(path):
        try:
            d = read(c)
        except Exception:
            d = None
        if d:
            return c, d
    return None, None


def collect_map_icons(read, lists):
    """Lay bytes icon trong map cho moi record co 'icon'. -> (icon_data {path_lower: bytes}, stats)."""
    data, miss = {}, set()
    stats = {"objects": 0, "with_path": 0, "in_map": 0, "builtin": 0, "unique_in_map": 0, "unique_builtin": 0}
    for key in ("unit", "item", "ability"):
        for r in lists.get(key, []):
            stats["objects"] += 1
            p = r.get("icon")
            if not p:
                continue
            stats["with_path"] += 1
            k = norm_path(p).lower()
            if k not in data and k not in miss:
                name, d = find_in_archive(read, p)
                if d:
                    data[k] = d
                else:
                    miss.add(k)
            if k in data:
                stats["in_map"] += 1
            else:
                stats["builtin"] += 1
    stats["unique_in_map"] = len(data)
    stats["unique_builtin"] = len(miss)
    return data, stats


# ---------------------------------------------------------------------------- icon goc cua game
def detect_game_dir(d):
    """-> ('mpq', [file mpq]) | ('loose', dir) | ('casc', dir) | (None, ly do)."""
    if not d or not os.path.isdir(d):
        return None, "không phải thư mục"
    try:
        names = {n.lower(): n for n in os.listdir(d)}
    except OSError as e:
        return None, str(e)
    mpqs = [os.path.join(d, names[m.lower()]) for m in GAME_MPQS if m.lower() in names]
    if mpqs:
        return "mpq", mpqs
    if "replaceabletextures" in names:
        return "loose", d
    if ".build.info" in names or ("data" in names and os.path.isdir(os.path.join(d, names["data"], "data"))):
        return "casc", d
    return None, "không thấy War3.mpq / War3Patch.mpq / thư mục ReplaceableTextures"


class GameIcons:
    def __init__(self, d):
        self.dir = d
        self.kind, info = detect_game_dir(d)
        self.archives = []
        self.loose = None
        self.error = None
        if self.kind == "mpq":
            import wc3_mpq
            for p in info:
                try:
                    self.archives.append(wc3_mpq.MPQArchive(p))
                except Exception as e:
                    self.error = "%s: %s" % (os.path.basename(p), e)
        elif self.kind == "loose":
            self.loose = info
        elif self.kind == "casc":
            self.error = "Reforged (CASC) chưa được hỗ trợ - hãy giải nén thư mục ReplaceableTextures ra (vd. bằng CascView) rồi chọn thư mục đó"
        else:
            self.error = info
        self._cache = {}

    @property
    def ok(self):
        return bool(self.archives or self.loose)

    def _read(self, name):
        if self.loose:
            p = os.path.join(self.loose, *name.split("\\"))
            if os.path.isfile(p):
                with open(p, "rb") as fh:
                    return fh.read()
            return None
        for a in self.archives:
            try:
                if a.has_file(name):
                    return a.read_file(name)
            except Exception:
                continue
        return None

    def get(self, path):
        k = norm_path(path).lower()
        if k not in self._cache:
            self._cache[k] = find_in_archive(self._read, path)[1] if self.ok else None
        return self._cache[k]

    def close(self):
        for a in self.archives:
            try:
                a.close()
            except Exception:
                pass
        self.archives = []
