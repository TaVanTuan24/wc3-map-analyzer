#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dong goi Mod Menu Custom UI (Warcraft Classic RPG) cho WC3 1.31.1 - Local Files.

  python3 build_package.py --base <blizzard.j cua ban> [--out <thu_muc>] [--zip <file.zip>]

- Chen jass/wc3mm_globals.j + jass/wc3mm_custom_ui.j vao blizzard.j goc:
  xoa ban wc3mm cu (neu co), giu nguyen 100% moi phan khac (udh_*, KEOQUAI_*...).
- v8.3: khoi dong qua wc3mm_BootOnce() (1 lan): cuoi InitBlizzard + moc du phong trong DetectGameStarted /
  InitQueuedTriggers / InitMapRects / ConfigureNeutralVictim (map toi uu chep InitBlizzard vao main()).
- Kiem tra pjass voi common_1311.j (0 loi), sinh texture, dong zip:
    Scripts/blizzard.j, UI/wc3mm.toc, UI/wc3mm.fdf, UI/wc3mm/*.tga, HUONG_DAN_CAI_DAT.txt
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)

INIT_CALL = '    call ExecuteFunc("wc3mm_Init")'
FUNC_RE = re.compile(r"^function\s+(\w+)\s+takes.*?^endfunction[ \t]*\r?\n", re.S | re.M)
# v7.0: cac khoi do tool chen vao: Mod Menu F7 / Kho do phu (wc3mm_) + So Tay Ghep Do F8 (wc3cg_)
# v8.0: + Balo 90 o F6 / tran do khi nhat - mua (wc3bp_)
OURS = ("wc3mm_", "wc3bp_", "wc3cg_", "wc3sl_")
MARKERS = ("===== wc3mm Mod Menu", "===== end wc3mm =====", "===== wc3bp ", "===== end wc3bp =====",
           "===== wc3cg ", "===== end wc3cg =====")
EXTRA_INITS = ("wc3mm_InvInit", "wc3bp_Init", "wc3cg_Init")
# v8.3: moc khoi dong. Ham BJ goc nam TRUOC khoi ham cua tool -> goi bang ExecuteFunc (khong can khai bao truoc).
#  DetectGameStarted = ham con cuoi cung cua InitBlizzard -> khoi dong ngay; 3 ham con som hon -> chi hen gio 0s du phong.
BOOT_HOOKS = (("DetectGameStarted", 'call ExecuteFunc("wc3mm_BootLate")'),
              ("InitQueuedTriggers", 'call ExecuteFunc("wc3mm_BootArm")'),
              ("InitMapRects", 'call ExecuteFunc("wc3mm_BootArm")'),
              ("ConfigureNeutralVictim", 'call ExecuteFunc("wc3mm_BootArm")'))
IB_HEAD = "    set wc3mm_inIB = true"
IB_TAIL = ("    set wc3mm_inIB = false", "    call wc3mm_BootOnce()")


def _ours_line(l):
    return any(p in l for p in OURS) or any(m in l for m in MARKERS)


def _read(p):
    with open(p, "rb") as fh:
        return fh.read().decode("utf-8")


def strip_old(text):
    """Bo phan wc3mm cu. -> (text, vi_tri_globals, vi_tri_functions)"""
    lines = text.split("\n")
    g0 = next(i for i, l in enumerate(lines) if l.strip() == "globals")
    g1 = next(i for i, l in enumerate(lines) if l.strip() == "endglobals")
    gpos = None
    keep = []
    for i, l in enumerate(lines):
        if g0 < i < g1 and _ours_line(l):
            if gpos is None:
                gpos = len(keep)
            continue
        keep.append(l)
    if gpos is None:
        gpos = next(i for i, l in enumerate(keep) if l.strip() == "globals") + 1
    text = "\n".join(keep)
    # cac ham wc3mm_* cu: phai nam lien mot khoi
    funcs = [m for m in FUNC_RE.finditer(text) if m.group(1).startswith(OURS)]
    if funcs:
        a, b = funcs[0].start(), funcs[-1].end()
        between = FUNC_RE.sub("", text[a:b])
        if re.search(r"^\s*function\s", between, re.M) or any(
                not m.group(1).startswith(OURS) for m in FUNC_RE.finditer(text[a:b])):
            raise SystemExit("Khoi ham wc3mm cu khong lien mach - khong the thay the an toan.")
        # bo ca dong comment header cua khoi moi (neu chen lan truoc)
        head = text.rfind("\n//===========================================================================\n// wc3mm Mod Menu", 0, a)
        if head != -1 and text[head:a].count("function ") == 0:
            a = head + 1
        text = text[:a] + text[b:]
        fpos = a
    else:
        m = re.search(r"^(//=+\r?\n)?function InitBlizzard takes", text, re.M)
        fpos = m.start()
    return text, gpos, fpos


def _unhook(text):
    """bo moi dong cua tool (wc3mm_/wc3bp_/wc3cg_) nam TRONG cac ham goc (InitBlizzard, moc khoi dong cu...)."""
    out, pos = [], 0
    for m in FUNC_RE.finditer(text):
        if m.group(1).startswith(OURS):
            continue
        body = m.group(0)
        if not any(_ours_line(l) for l in body.split("\n")[1:]):
            continue
        out.append(text[pos:m.start()])
        lines = body.split("\n")
        out.append("\n".join([lines[0]] + [l for l in lines[1:] if not _ours_line(l)]))
        pos = m.end()
    out.append(text[pos:])
    return "".join(out)


def _hook_end(text, fn, line):
    """chen 'line' ngay truoc endfunction cua ham fn (1 lan)."""
    m = re.search(r"^function\s+%s\s+takes.*?^endfunction" % fn, text, re.S | re.M)
    if not m:
        return text
    assert not re.search(r"^\s*return\b", m.group(0), re.M), "%s co 'return' giua ham" % fn
    end = m.end() - len("endfunction")
    return text[:end] + "    " + line + "\n" + text[end:]


def inject(base_text, globals_j, funcs_j):
    # bo moc cu trong ham goc TRUOC strip_old (fpos tinh tren van ban da bo moc)
    text, gpos, fpos = strip_old(_unhook(base_text))
    # chen ham truoc (khong lam lech chi so dong globals vi globals o truoc)
    text = text[:fpos] + funcs_j.rstrip("\n") + "\n" + text[fpos:]
    lines = text.split("\n")
    lines[gpos:gpos] = globals_j.rstrip("\n").split("\n")
    text = "\n".join(lines)
    if re.search(r"^function\s+wc3mm_BootOnce\s+takes", funcs_j, re.M):
        # v8.3: InitBlizzard: co inIB (cac moc con bo qua) + wc3mm_BootOnce() o cuoi (ExecuteFunc wc3mm_Init/InvInit/wc3bp/wc3cg)
        m = re.search(r"^function InitBlizzard takes[^\n]*\n", text, re.M)
        text = text[:m.end()] + IB_HEAD + "\n" + text[m.end():]
        m = re.search(r"^function InitBlizzard takes.*?^endfunction", text, re.S | re.M)
        end = m.end() - len("endfunction")
        text = text[:end] + "\n".join(IB_TAIL) + "\n" + text[end:]
        for fn, line in BOOT_HOOKS:
            text = _hook_end(text, fn, line)
        return text
    # (ban cu khong co wc3mm_BootOnce) ExecuteFunc truc tiep cuoi InitBlizzard
    m = re.search(r"^function InitBlizzard takes.*?^endfunction", text, re.S | re.M)
    end = m.end() - len("endfunction")
    calls = [INIT_CALL] + ['    call ExecuteFunc("%s")' % fn for fn in EXTRA_INITS
                           if re.search(r"^function\s+%s\s+takes" % fn, funcs_j, re.M)]
    return text[:end] + "\n".join(calls) + "\n" + text[end:]


def read_sources(with_craft=True):
    """-> (globals_j, funcs_j): Mod Menu F7 + Kho do phu + Balo F6 (wc3bp_*.j) (+ So Tay Ghep Do F8 neu co file wc3cg_*.j).

    Thu tu ham: wc3mm_* -> wc3bp_* (dung ham wc3mm_) -> wc3cg_* (dem ca do trong Balo)."""
    g = _read(os.path.join(HERE, "jass", "wc3mm_globals.j"))
    f = _read(os.path.join(HERE, "jass", "wc3mm_custom_ui.j"))
    bp_g = os.path.join(HERE, "jass", "wc3bp_globals.j")
    bp_f = os.path.join(HERE, "jass", "wc3bp_backpack_ui.j")
    if os.path.isfile(bp_g) and os.path.isfile(bp_f):
        g = g.rstrip("\n") + "\n" + _read(bp_g)
        f = f.rstrip("\n") + "\n\n" + _read(bp_f)
    cg_g = os.path.join(HERE, "jass", "wc3cg_globals.j")
    cg_f = os.path.join(HERE, "jass", "wc3cg_craft_ui.j")
    if with_craft and os.path.isfile(cg_g) and os.path.isfile(cg_f):
        g = g.rstrip("\n") + "\n" + _read(cg_g)
        f = f.rstrip("\n") + "\n\n" + _read(cg_f)
    lifecycle = _read(os.path.join(HERE, "jass", "wc3sl_saveload.j"))
    f = f.replace("function wc3mm_BootOnce takes",
                  lifecycle.rstrip("\n") + "\n\nfunction wc3mm_BootOnce takes", 1)
    return g, f


def check_preserved(base_text, out_text):
    """Moi ham khong phai wc3mm trong file goc phai con nguyen van (sau khi bo cac dong moc cua tool)."""
    def table(t):
        return {m.group(1): "\n".join(l for l in m.group(0).split("\n") if not _ours_line(l))
                for m in FUNC_RE.finditer(t) if not m.group(1).startswith(OURS)}
    a, b = table(base_text), table(out_text)
    missing = [k for k in a if k not in b]
    changed = [k for k in a if k in b and a[k] != b[k]]
    if missing or changed:
        raise SystemExit("Ham goc bi mat/thay doi: %s %s" % (missing[:5], changed[:5]))
    ga = [l for l in base_text.split("endglobals")[0].split("\n") if not _ours_line(l)]
    gb = [l for l in out_text.split("endglobals")[0].split("\n") if not _ours_line(l)]
    if ga != gb:
        raise SystemExit("Khoi globals goc bi thay doi")
    return len(a)


def pjass(path):
    data = os.path.join(REPO, "wc3tr", "data")
    exe = os.path.join(data, "pjass")
    common = os.path.join(data, "common_1311.j")
    try:
        from wc3_modmenu import PJASS_STRICT
    except Exception:
        PJASS_STRICT = []
    res = []
    for flags in (list(PJASS_STRICT), []):
        p = subprocess.run([exe, common] + flags + [path], capture_output=True)
        out = (p.stdout + p.stderr).decode("utf-8", "replace").strip()
        res.append((flags, p.returncode, out))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="blizzard.j goc (1.31.1)")
    ap.add_argument("--out", default=os.path.join(HERE, "_package"))
    ap.add_argument("--zip", default=None)
    a = ap.parse_args()

    base = _read(a.base)
    out_text = inject(base, *read_sources())
    assert "call BlzFrameSetLevel" not in out_text
    n = check_preserved(base, out_text)

    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(os.path.join(a.out, "Scripts"))
    os.makedirs(os.path.join(a.out, "UI", "wc3mm"))
    bj = os.path.join(a.out, "Scripts", "blizzard.j")
    with open(bj, "wb") as fh:
        fh.write(out_text.encode("utf-8"))

    import gen_textures
    gen_textures.build(os.path.join(a.out, "UI", "wc3mm"))
    for f in ("wc3mm.toc", "wc3mm.fdf"):
        shutil.copyfile(os.path.join(HERE, "UI", f), os.path.join(a.out, "UI", f))
    toc = open(os.path.join(a.out, "UI", "wc3mm.toc"), "rb").read()
    assert toc.endswith(b"\r\n\r\n") or toc.endswith(b"\n\n"), "TOC phai ket thuc bang dong trong"
    shutil.copyfile(os.path.join(HERE, "HUONG_DAN_CAI_DAT.txt"), os.path.join(a.out, "HUONG_DAN_CAI_DAT.txt"))

    ok = True
    for flags, rc, out in pjass(bj):
        print("pjass %s -> rc=%d | %s" % (" ".join(flags) or "(mac dinh)", rc, out.replace("\n", " / ")))
        bad = [l for l in out.splitlines() if l.strip() and not l.startswith("Parse successful")]
        ok = ok and rc == 0 and not bad
    print("Ham goc giu nguyen: %d ham (udh_*, KEOQUAI_*, Blizzard...)" % n)
    if not ok:
        raise SystemExit("pjass FAILED")

    if a.zip:
        if os.path.exists(a.zip):
            os.remove(a.zip)
        with zipfile.ZipFile(a.zip, "w", zipfile.ZIP_DEFLATED) as z:
            for root, _, files in os.walk(a.out):
                for f in sorted(files):
                    full = os.path.join(root, f)
                    z.write(full, os.path.relpath(full, a.out).replace(os.sep, "/"))
        print("ZIP:", a.zip)


if __name__ == "__main__":
    main()
