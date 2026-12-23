#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sinh bo texture "Warcraft Classic RPG" cho Mod Menu WC3 1.31.1 (Local Files).

Tat ca texture la TGA 32-bit RGBA KHONG NEN (image type 2, rle=False),
kich thuoc luy thua 2.  Cac file *_border.tga theo dung dinh dang
BackdropEdgeFile cua Warcraft: dai ngang 8 o vuong N x N (tong 8N x N):
  [0] Left   (canh ngoai ben trai)
  [1] Right  (canh ngoai ben phai)
  [2] Top    (luu xoay 90 do nguoc chieu kim dong ho -> canh ngoai nam ben trai o)
  [3] Bottom (luu xoay 90 do nguoc chieu kim dong ho -> canh ngoai nam ben phai o)
  [4] TopLeft  [5] TopRight  [6] BottomLeft  [7] BottomRight

Dung:  python3 gen_textures.py [thu_muc_ra]   (mac dinh: ./UI/wc3mm)
"""
import math
import os
import random
import struct
import sys

from PIL import Image, ImageDraw, ImageFilter

STONE = (0x16, 0x13, 0x10)
GOLD = (0xC8, 0x9B, 0x3C)
GOLD_LIGHT = (0xF6, 0xD9, 0x8A)
GOLD_DARK = (0x6E, 0x4C, 0x16)
BRONZE = (0x7A, 0x5C, 0x26)
OUTLINE = (0x12, 0x0C, 0x06)


def lerp(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))


def tileable_noise(size, cells, seed):
    """Nhieu muot lap lien mach (tile) gia tri 0..1."""
    rnd = random.Random(seed)
    small = Image.new("L", (cells, cells))
    small.putdata([rnd.randint(0, 255) for _ in range(cells * cells)])
    big = Image.new("L", (cells * 3, cells * 3))
    for i in range(3):
        for j in range(3):
            big.paste(small, (i * cells, j * cells))
    big = big.resize((size * 3, size * 3), Image.BICUBIC)
    return big.crop((size, size, size * 2, size * 2))


def save_tga(img, path):
    img = img.convert("RGBA")
    img.save(path, format="TGA", rle=False)
    with open(path, "rb") as f:
        hdr = f.read(18)
    idlen, cmap, itype = hdr[0], hdr[1], hdr[2]
    w, h, bpp, desc = struct.unpack("<HHBB", hdr[12:18])
    assert itype == 2 and cmap == 0 and bpp == 32 and (desc & 0x0F) == 8, path
    assert w & (w - 1) == 0 and h & (h - 1) == 0, (path, w, h)
    return w, h


# ---------------------------------------------------------------- backgrounds
def stone_bg(size, base, alpha, seed, dark=0.0):
    n1 = tileable_noise(size, 8, seed)
    n2 = tileable_noise(size, 32, seed + 1)
    rnd = random.Random(seed + 2)
    img = Image.new("RGBA", (size, size))
    p1, p2 = n1.load(), n2.load()
    px = img.load()
    for y in range(size):
        for x in range(size):
            v = (p1[x, y] - 128) / 128.0 * 7 + (p2[x, y] - 128) / 128.0 * 4 + rnd.uniform(-3, 3)
            c = tuple(max(0, min(255, int(ch * (1 - dark) + v))) for ch in base)
            px[x, y] = c + (alpha,)
    return img


def vgrad(w, h, top, bottom, alpha=255, noise=3, seed=5):
    rnd = random.Random(seed)
    img = Image.new("RGBA", (w, h))
    px = img.load()
    for y in range(h):
        c = lerp(top, bottom, y / (h - 1))
        for x in range(w):
            v = rnd.uniform(-noise, noise)
            px[x, y] = tuple(max(0, min(255, int(ch + v))) for ch in c) + (alpha,)
    return img


def add_line(img, y0, y1, color):
    d = ImageDraw.Draw(img)
    d.rectangle([0, y0, img.width - 1, y1], fill=color)
    return img


# ---------------------------------------------------------------- edge strips
def make_edge(n, profile, corner_deco=None, seed=11):
    """profile(d) -> RGBA voi d = khoang cach (px) tu mep ngoai vao trong."""
    rnd = random.Random(seed)

    def pix(d):
        c = profile(d)
        if c[3] == 0:
            return c
        v = rnd.uniform(-5, 5)
        return tuple(max(0, min(255, int(c[i] + v))) for i in range(3)) + (c[3],)

    left = Image.new("RGBA", (n, n))
    lp = left.load()
    for y in range(n):
        for x in range(n):
            lp[x, y] = pix(x)
    right = left.transpose(Image.FLIP_LEFT_RIGHT)
    top = Image.new("RGBA", (n, n))
    tp = top.load()
    for y in range(n):
        for x in range(n):
            tp[x, y] = pix(y)
    bottom = top.transpose(Image.FLIP_TOP_BOTTOM)
    tl = Image.new("RGBA", (n, n))
    cp = tl.load()
    for y in range(n):
        for x in range(n):
            cp[x, y] = pix(min(x, y))
    if corner_deco:
        corner_deco(tl)
    tr = tl.transpose(Image.FLIP_LEFT_RIGHT)
    bl = tl.transpose(Image.FLIP_TOP_BOTTOM)
    br = tl.transpose(Image.ROTATE_180)
    strip = Image.new("RGBA", (8 * n, n), (0, 0, 0, 0))
    # Top/Bottom luu xoay 90 do nguoc chieu kim dong ho (PIL rotate(+90) = CCW)
    tiles = [left, right, top.rotate(90), bottom.rotate(90), tl, tr, bl, br]
    for i, t in enumerate(tiles):
        strip.paste(t, (i * n, 0))
    return strip


def bevel(t):
    """Do sang cua vien vang dap noi: sang o 30%, toi o hai mep."""
    return math.exp(-((t - 0.32) ** 2) / 0.045)


def panel_profile(n):
    s = n / 64.0

    def f(d):
        d = d / s
        if d < 2:
            return OUTLINE + (255,)
        if d < 14:
            t = (d - 2) / 12.0
            return lerp(GOLD_DARK, GOLD_LIGHT, bevel(t)) + (255,)
        if d < 16:
            return (0x24, 0x19, 0x0C, 255)
        if d < 20:
            return lerp((0x4A, 0x40, 0x36), (0x2C, 0x25, 0x1E), (d - 16) / 4.0) + (255,)
        if d < 21.5:
            return (0xB0, 0x86, 0x3A, 230)
        if d < 30:
            return (0, 0, 0, int(130 * (1 - (d - 21.5) / 8.5)))
        return (0, 0, 0, 0)
    return f


def thin_profile(n, outer, light, dark, inner_line=True):
    s = n / 32.0

    def f(d):
        d = d / s
        if d < 1.2:
            return OUTLINE + (255,)
        if d < 7:
            t = (d - 1.2) / 5.8
            return lerp(dark, light, bevel(t)) + (255,)
        if d < 8:
            return (0x1E, 0x15, 0x0A, 255)
        if inner_line and d < 9.2:
            return outer + (200,)
        if d < 14:
            return (0, 0, 0, int(110 * (1 - (d - 9.2) / 4.8)))
        return (0, 0, 0, 0)
    return f


def rivet(img, cx, cy, r, plate=0):
    d = ImageDraw.Draw(img)
    if plate:
        # tam ke goc vang hinh tam giac (giong mockup)
        d.polygon([(0, 0), (plate, 0), (0, plate)], fill=GOLD + (255,), outline=OUTLINE + (255,))
        d.line([(2, plate - 3), (plate - 3, 2)], fill=GOLD_LIGHT + (255,), width=max(1, plate // 14))
    sup = 4
    big = Image.new("RGBA", (int(r * 2 * sup + 4), int(r * 2 * sup + 4)), (0, 0, 0, 0))
    bp = big.load()
    R = r * sup
    c = big.width / 2
    for y in range(big.height):
        for x in range(big.width):
            dx, dy = x - c, y - c
            dist = math.hypot(dx, dy)
            if dist <= R:
                hl = max(0.0, 1 - math.hypot(dx + R * 0.35, dy + R * 0.35) / (R * 1.1))
                col = lerp((0x5C, 0x3E, 0x12), (0xFF, 0xEC, 0xB0), 0.25 + 0.75 * hl)
                if dist > R - sup * 1.3:
                    col = (0x2A, 0x1A, 0x08)
                bp[x, y] = col + (255,)
    big = big.resize((big.width // sup, big.height // sup), Image.LANCZOS)
    img.alpha_composite(big, (int(cx - big.width / 2), int(cy - big.height / 2)))


# ---------------------------------------------------------------- slots
def slot_bg(size=128, hero=False):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    rnd = random.Random(21)
    for y in range(size):
        for x in range(size):
            d = min(x, y, size - 1 - x, size - 1 - y)
            if d < 3:
                c = OUTLINE + (255,)
            elif d < 11:
                if hero:
                    c = lerp((0x8A, 0x5C, 0x10), (0xFF, 0xE2, 0x7A), bevel((d - 3) / 8.0)) + (255,)
                else:
                    c = lerp(GOLD_DARK, (0xB0, 0x8A, 0x45), bevel((d - 3) / 8.0)) + (255,)
            elif d < 13:
                c = (0x1A, 0x12, 0x08, 255)
            else:
                sh = max(0.0, 1 - (d - 13) / 18.0)
                base = lerp((0x14, 0x10, 0x0B), (0x05, 0x04, 0x03), sh * 0.8)
                if hero:
                    base = lerp((0x3A, 0x2A, 0x0A), (0x08, 0x06, 0x03), sh * 0.8)
                v = rnd.uniform(-2, 2)
                c = tuple(max(0, int(ch + v)) for ch in base) + (255,)
            px[x, y] = c
    return img


def slot_hover(size=128):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    for y in range(size):
        for x in range(size):
            d = min(x, y, size - 1 - x, size - 1 - y)
            if d < 2:
                c = (0x3A, 0x26, 0x08, 255)
            elif d < 8:
                c = lerp((0xFF, 0xF0, 0xB8), GOLD, (d - 2) / 6.0) + (255,)
            elif d < 30:
                a = int(170 * (1 - (d - 8) / 22.0) ** 1.6)
                c = (0xFF, 0xC8, 0x50, a)
            else:
                c = (0, 0, 0, 0)
            px[x, y] = c
    return img


def glow(w, h, color, a_center, a_edge):
    img = Image.new("RGBA", (w, h))
    px = img.load()
    for y in range(h):
        for x in range(w):
            dx = (x - w / 2) / (w / 2)
            dy = (y - h / 2) / (h / 2)
            t = min(1.0, math.hypot(dx * 0.8, dy))
            px[x, y] = color + (int(a_center + (a_edge - a_center) * t),)
    return img


def header_bar(w=256, h=64):
    img = vgrad(w, h, (0x3E, 0x2F, 0x1A), (0x1E, 0x17, 0x0F), 255, 3, 31)
    g = glow(w, h, (0xFF, 0xD2, 0x80), 38, 0)
    img.alpha_composite(g)
    add_line(img, h - 5, h - 4, (0x24, 0x18, 0x0A, 255))
    add_line(img, h - 3, h - 1, GOLD + (255,))
    add_line(img, 0, 1, (0x5A, 0x46, 0x26, 255))
    return img


def build(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    tex = {}
    tex["panel_bg"] = stone_bg(256, STONE, 238, 101)
    tex["tooltip_bg"] = stone_bg(128, (0x12, 0x0F, 0x0C), 246, 202)
    tex["panel_border"] = make_edge(64, panel_profile(64), lambda im: rivet(im, 15, 15, 7.5, plate=30), 301)
    tex["tooltip_border"] = make_edge(32, thin_profile(32, (0xB0, 0x86, 0x3A), GOLD_LIGHT, GOLD_DARK),
                                      lambda im: rivet(im, 7, 7, 3.6), 302)
    tex["btn_border"] = make_edge(32, thin_profile(32, (0x6A, 0x50, 0x22), (0xC4, 0x9A, 0x50), (0x4A, 0x34, 0x14), False),
                                  None, 303)
    tex["tab_border_active"] = make_edge(32, thin_profile(32, GOLD, GOLD_LIGHT, GOLD_DARK, True), None, 304)
    tex["close_border"] = make_edge(32, thin_profile(32, (0xD0, 0x60, 0x40), (0xE8, 0x9A, 0x70), (0x5A, 0x14, 0x0C), False), None, 305)
    tex["header"] = header_bar()
    tex["btn_bg"] = vgrad(64, 64, (0x3A, 0x2E, 0x1E), (0x1C, 0x16, 0x0F), 255, 3, 41)
    tex["btn_bg_pushed"] = vgrad(64, 64, (0x14, 0x10, 0x0B), (0x2A, 0x22, 0x18), 255, 3, 42)
    tex["btn_hover"] = glow(64, 64, (0xFF, 0xC8, 0x6E), 95, 35)
    tex["tab_bg"] = vgrad(64, 64, (0x2C, 0x23, 0x18), (0x17, 0x12, 0x0C), 255, 3, 43)
    act = vgrad(64, 64, (0x52, 0x40, 0x24), (0x2C, 0x21, 0x14), 255, 3, 44)
    act.alpha_composite(glow(64, 64, (0xFF, 0xD7, 0x7A), 45, 0))
    add_line(act, 56, 59, GOLD_LIGHT + (255,))
    tex["tab_active_bg"] = act
    tex["close_bg"] = vgrad(64, 64, (0xB8, 0x38, 0x2A), (0x6A, 0x18, 0x10), 255, 3, 45)
    tex["close_bg_pushed"] = vgrad(64, 64, (0x5A, 0x14, 0x0C), (0x8E, 0x26, 0x1A), 255, 3, 46)
    tex["edit_bg"] = vgrad(64, 64, (0x05, 0x04, 0x03), (0x10, 0x0D, 0x0A), 250, 2, 47)
    tex["slot_bg"] = slot_bg()
    tex["slot_bg_hero"] = slot_bg(hero=True)
    tex["slot_hover"] = slot_hover()
    info = {}
    for name, img in tex.items():
        info[name] = save_tga(img, os.path.join(out_dir, name + ".tga"))
    return info


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "UI", "wc3mm")
    for k, (w, h) in sorted(build(out).items()):
        print("%-20s %4dx%-4d TGA 32-bit RGBA uncompressed" % (k + ".tga", w, h))
