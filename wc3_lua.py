# -*- coding: utf-8 -*-
"""v4.9: map "Lua engine" (YDWE/KK: plugin_main.lua, AbilityId("exec-lua:...")) -> logic nam trong file .lua trong MPQ.
Map khong co (listfile) -> tim ten file bang cach di theo require '...' va package.path (script\\?.lua ...).
Backend ghep do khong doc Lua; cac file nay duoc gui cho Quet AI."""
import re

import wc3_mpq

BASE_TEMPLATES = ["?.lua", "?\\init.lua", "script\\?.lua", "script\\?\\init.lua", "scripts\\?.lua", "scripts\\?\\init.lua",
                  "lua\\?.lua", "lua\\?\\init.lua"]
ENTRY_GUESS = ("plugin_main", "main", "war3map")
MAX_FILES = 3000
MAX_BYTES = 40 * 1024 * 1024
EXEC_RE = re.compile(r'exec-lua:([^"]+)"')
REQ_RE = re.compile(r'''require\s*\(?\s*['"]([^'"]+)['"]''')
STR_RE = re.compile(r'''['"]([^'"\s\\/:]{1,60})['"]''')
PATH_RE = re.compile(r'"([^"]*?)\?(?:\\\\init)?\.lua')


def entries_from_jass(jass_text):
    # v4.14: "exec-lua: xmload" (co khoang trang sau dau :) -> bo khoang trang, bo trung
    out = []
    for e in EXEC_RE.findall(jass_text or ""):
        e = e.strip()
        if e and e not in out:
            out.append(e)
    return out


def is_lua_map(jass_text, reader):
    """-> danh sach diem vao (rong = khong phai map Lua engine)."""
    ent = entries_from_jass(jass_text)
    if not ent:
        ent = [n for n in ENTRY_GUESS[:2] if reader(n + ".lua") is not None]
    return ent


def discover(reader, jass_text, log=None):
    """reader(name) -> bytes|None. -> (files {ten_trong_mpq: source}, missing [ten module require ma khong thay], entries)"""
    entries = is_lua_map(jass_text, reader)
    if not entries:
        return {}, [], []
    templ = list(BASE_TEMPLATES)
    seen, files, missing, hard, soft = {}, {}, [], set(), set()
    todo = list(entries)
    total = 0
    ntempl = len(templ)
    while (todo or soft) and len(files) < MAX_FILES and total < MAX_BYTES:
        if not todo:
            todo = sorted(x for x in soft if x not in seen)
            soft.clear()
            if not todo:
                break
        n = todo.pop(0)
        if n in seen or n.startswith("jass."):
            continue
        key = n[:-4] if n.endswith(".lua") else n
        got = None
        for k in (key.replace(".", "\\"), key):
            for t in templ:
                c = t.replace("?", k)
                b = reader(c)
                if b is not None:
                    got = (c, b)
                    break
            if got:
                break
        seen[n] = got[0] if got else None
        if not got:
            if n in hard:
                missing.append(n)
            continue
        if got[0] in files:
            continue
        src = got[1].decode("utf-8", "replace")
        if src.startswith("\x1bLua"):
            src = "-- (bytecode Lua da bien dich, khong doc duoc)"
        files[got[0]] = src
        total += len(src)
        for m in PATH_RE.finditer(src):
            p = m.group(1).replace("\\\\", "\\")
            if ":" in p or len(p) > 80:
                continue
            for t in (p + "?.lua", p + "?\\init.lua"):
                if t not in templ:
                    templ.append(t)
        if len(templ) > ntempl:          # package.path moi -> thu lai cac ten da truot (thu tu khong phu thuoc set)
            ntempl = len(templ)
            for k2 in [k2 for k2, v in seen.items() if v is None]:
                del seen[k2]
                if k2 in hard:
                    todo.append(k2)
                else:
                    soft.add(k2)
        for m in REQ_RE.finditer(src):
            todo.append(m.group(1))
            hard.add(m.group(1))
        for m in STR_RE.finditer(src):
            if m.group(1) not in seen:
                soft.add(m.group(1))
    if log:
        log("[Lua] %d file Lua (%d KB), thiếu %d module" % (len(files), total // 1024, len(missing)))
    return files, missing, entries


def discover_map(path, jass_text, log=None):
    try:
        a = wc3_mpq.MPQArchive(path)
    except Exception:  # noqa: BLE001
        return {}, [], []

    def rd(n):
        try:
            return a.read_file(n)
        except Exception:  # noqa: BLE001
            return None
    return discover(rd, jass_text, log)


# v4.21g: map "Lua host" (vd 幻想风华录: war3map.j chi la host/adapter, loader rieng nap hang nghin module Lua khong ten
# trong MPQ, khong co (listfile)) -> doc block khong ten, nhan dang Lua theo noi dung, giu cac block lien quan item/ghep do.
LUA_HOST_RE = re.compile(r"exec-lua:|Full Lua|\bLua\b|\brequire\s*\(")
LUA_HEADS = (b"--", b"local ", b"return ")
ORPH_CRAFT = re.compile(r"合成|材料|配方|升级|进阶|打造|锻造|recipe|Recipe|combine|Combine|craft|Craft|RemoveItem|UnitAddItem|"
                        r"ghép|Ghép|hợp thành|nguyên liệu|công thức")
ORPH_ITEM = re.compile(r"'[A-Za-z0-9]{4}'|物品|装备|item|Item")


def is_lua_host(jass_text):
    """JASS chi la host goi Lua (exec-lua / 'Full Lua' / require(...))."""
    return bool(LUA_HOST_RE.search(jass_text or ""))


def looks_like_lua(data):
    """Block khong ten la ma nguon Lua dang chu (cung tieu chi dieu tra 189565: sniff 'war3map.lua' hoac bat dau bang
    '--' / 'local ' / 'return '). Bo bytecode, file nhi phan (NUL), JASS."""
    if not data or len(data) < 16 or data[:4] == b"\x1bLua":
        return False
    d = data[3:] if data[:3] == b"\xef\xbb\xbf" else data
    head = d[:65536]
    if b"\x00" in head[:4096] or b"endfunction" in head:
        return False
    if head[:60].lstrip().startswith(LUA_HEADS):
        return True
    return b"function main" in head or (b"function " in head and b"\nend" in head)


def orphan_lua(path, have=(), log=None, max_block=4 * 1024 * 1024, max_files=MAX_FILES, max_bytes=MAX_BYTES):
    """-> {'orphan_block<N>.lua': source} cho cac block khong ten giong Lua, lien quan item (uu tien nhieu tu khoa
    ghep do). have = cac source da co (bo trung)."""
    try:
        a = wc3_mpq.MPQArchive(path)
    except Exception:  # noqa: BLE001
        return {}
    have = set(have)
    taken = set()
    for n in ("war3map.j", "scripts\\war3map.j", "war3map.lua", "(listfile)", "(attributes)", "(signature)"):
        try:
            taken |= a.named_blocks([n])
        except Exception:  # noqa: BLE001
            pass
    cands, n_lua = [], 0
    for bi, (_off, _cs, fsize, flags) in enumerate(a.blocks):
        if bi in taken or fsize == 0 or fsize > max_block or not flags & wc3_mpq.FLAG_EXISTS or flags & wc3_mpq.FLAG_ENCRYPTED:
            continue
        try:
            data = a.read_block(bi, None, [])
        except Exception:  # noqa: BLE001
            continue
        if not looks_like_lua(data):
            continue
        n_lua += 1
        src = data.decode("utf-8", "replace")
        if src.startswith("\ufeff"):
            src = src[1:]
        if src in have:
            continue
        strong = len(ORPH_CRAFT.findall(src))
        items = len(ORPH_ITEM.findall(src))
        if strong == 0 and items < 3:
            continue
        have.add(src)
        cands.append((strong * 5 + min(items, 50), bi, src))
    cands.sort(key=lambda t: (-t[0], t[1]))
    out, total = {}, 0
    for _sc, bi, src in cands:
        if len(out) >= max_files or total + len(src) > max_bytes:
            continue
        out["orphan_block%d.lua" % bi] = src
        total += len(src)
    if log:
        log("[Lua] Block không tên dạng Lua: %d, liên quan item/ghép đồ: %d → lấy %d file (%d KB)"
            % (n_lua, len(cands), len(out), total // 1024))
    return out


LUA_ITEM_HINT = re.compile(r"'[A-Za-z0-9]{4}'|item|Item|物品|装备|合成|材料|升级|ghép|Ghép|công thức|nguyên liệu|hợp thành|UnitAddItem|RemoveItem")


def lua_chunks(files, limit=12000):
    """-> chunk {id:'l..', kind:'lua', fn: file, line, text}. Cat theo 'function' / dong trong; chi giu doan nhac den item."""
    out = []
    for fname, src in files.items():
        lines = src.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        blocks, cur, start = [], [], 0
        for k, l in enumerate(lines):
            if re.match(r"\s*(local\s+)?function\b|^\S.*=\s*function\b", l) and cur and sum(len(x) for x in cur) > 1500:
                blocks.append((start, cur))
                cur, start = [], k
            cur.append(l)
            if sum(len(x) for x in cur) > limit * 0.8:
                blocks.append((start, cur))
                cur, start = [], k + 1
        if cur:
            blocks.append((start, cur))
        for st, body in blocks:
            text = "\n".join(x.rstrip() for x in body if x.strip() and not x.strip().startswith("--"))
            if not text or not LUA_ITEM_HINT.search(text):
                continue
            out.append(dict(id="l%d" % len(out), kind="lua", fn=fname, line=st + 1,
                            text="-- file %s (line %d)\n%s" % (fname, st + 1, text), helpers=[]))
    return out
