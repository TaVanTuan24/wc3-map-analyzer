# -*- coding: utf-8 -*-
"""v4.6/4.7 Ghep do - quet AI ca map + doi chieu backend (v4.7: model chinh + du phong, mo phong 0 USD).

Dung lai wc3tr (llm.Client: Grok CLI / xAI / DeepSeek / tuy chinh; llm.Usage; llm.Cache SQLite) va
wc3_translate (cai dat nha cung cap, KeyStore DPAPI). Tran chi phi kiem tra TRUOC moi request.
Chia doan theo FEASIBILITY_CRAFT.md:
  * map ma (JASS): cat theo khoi quanh moi lenh cho/xoa item (+-40 dong, bo hieu ung/am thanh/chu noi),
    kem ham dieu kien (moi ham 1 lan / request) + bang id -> ten chi cho ID co trong doan.
  * map tooltip (kieu KVCT): ban ghi "#id ten | mo ta | nguon" theo lo ~12k ky tu.
Kiem tra: ID that cua map VA co trong doan da gui; ten khop bang ten; qty 1..99; evidence la chuoi con cua doan;
  ten ham co trong doan. Vi pham -> REJECT.
Doi chieu: CONFIRMED (trung) / CONFLICT (khac: giu backend) / AI_ONLY (AI them, tran tin cay 0,7) / REJECT.
mock=True: gia lap (doc doan bang regex), KHONG goi mang, KHONG ton tien - dung cho test."""
import hashlib
import collections
import json
import re
import threading
import time

import wc3_craft as C
from wc3tr import llm

PROMPT_VERSION = "craft-v3"
CHUNK_CHARS = 12000
CONTEXT_LINES = 40
REGISTRY_FRAC = 0.35     # doan bang dang ky: ~60 dong/lan -> dau ra ~8k token (moi dong = 1 cong thuc JSON)
EST_OUT_PER_RECIPE = 130
SYS_TOKENS = 800

SYSTEM_PROMPT = """You analyse a Warcraft III custom map and extract ITEM CRAFTING RECIPES (combining, upgrading, transforming items).
You receive JSON: "map", "names" (item id -> item name, ONLY ids that occur in the chunks), "chunks" (each {"id","kind","text"}; kind "code" = JASS excerpt, kind "lua" = Lua source excerpt (map logic written in Lua; item ids appear as 'I000' / "I000" strings), kind "tooltip" = item records "#<id> <name> | <description> | <source>").
Return ONLY one JSON object: {"recipes": [ ... ]} with one entry per recipe found, no commentary:
{"result": {"id": "<item id or null>", "name": "<name>", "qty": 1},
 "ingredients": [{"id": "<item id or null>", "name": "<name>", "qty": 1, "consumed": true, "role": "ingredient|catalyst|recipe_scroll"}],
 "requirements": {"gold": 0, "lumber": 0, "level": 0, "hero": "", "region": "", "chance_pct": 100, "other": ""},
 "mechanism": "<short: pickup combine / use item in region / upgrade / random ...>",
 "where": {"function": "<JASS function name or tooltip id>", "line": 0},
 "evidence": "<<=200 chars copied VERBATIM from the chunk that proves the recipe>",
 "confidence": 0.0-1.0,
 "unresolved": ["<anything you could not resolve>"]}
Rules: use ONLY item ids present in "names" or in the chunk text; never invent ids or items; if an item is only known by name use id null.
Quantities are integers 1..99 (count repeated removals of the same item). An item that is checked but not removed is a catalyst (consumed false).
Items whose name contains "(Recipe)" that are removed are role recipe_scroll. Ignore effects, sounds, floating text.
Some maps register recipes as DATA instead of pickup triggers, e.g. call ADD(ADD(REG(<result id>),<ingredient id>,<qty>),<ingredient id>,<qty>)
(REG creates a recipe for the result item, each ADD appends one ingredient with its quantity; the helper definitions are given).
Return EVERY such registration line as one recipe (mechanism "recipe table"), evidence = that call line verbatim.
YDWE maps declare auto-combine recipes as call YDWENewItemsFormula(<item1>,<n1>,<item2>,<n2>,...,<item6>,<n6>,<result>):
picking up all listed items (n = count or charges) combines them into <result>; slots with n 0 or item 'ches' are empty.
Return EVERY such line as one recipe (mechanism "pickup combine (YDWE formula)"), evidence = that call line verbatim.
Lines written as L.Unit[k] / L.Item[k] / set L.X[k]=v are shortened YDWE local variables (L.X[k] = local slot k of type X).
You have NO tools: never plan or announce work, answer with the final JSON object in this single reply.
If a chunk contains no recipe, return nothing for it. Evidence MUST be an exact substring of the chunk text."""


# ================================================================================================ chia doan
def _compact(line):
    t = line.strip()
    if not t or t.startswith("//") or C.NOISE_RE.search(t):
        return None
    return t


LEAN_CHARS = 250000      # v4.9: map lon -> gui ban gon (bo dong nhieu, it ngu canh hon)
LEAN_CONTEXT = 18
AI_NOISE = re.compile(r"^(?:call\s+)?(?:SaveItemHandle|SaveUnitHandle|SaveReal|SaveStr|SaveBoolean|SaveEffectHandle|SaveTimerHandle|"
                      r"FlushChildHashtable|TimerStart|DestroyTimer|PauseTimer|SetUnitState|ModifyHeroStat|SetHeroStr|SetHeroAgi|SetHeroInt|"
                      r"Xg_DamPlus\w*|XG_UI_\w*|SetUnitAnimation\w*|SetUnitVertexColor\w*|SetUnitTimeScale\w*|SetUnitScale\w*|"
                      r"DisplayTimedTextToPlayer|DisplayTextToPlayer|DisplayTextToForce|DisplayTimedTextToForce|QuestMessageBJ|"
                      r"AddSpecialEffect\w*|DestroyEffect|PlaySound\w*|StartSound|CreateTextTag\w*|SetTextTag\w*|"
                      r"DzFrame\w*|DzSetUnit\w*|YDWESetUnit\w*|SetUnitPosition\w*|SetUnitFacing\w*|IssueImmediateOrder\w*)\(")
_LIT_ID = re.compile(r"'.{4}'|\$[0-9A-Fa-f]{8}|0x[0-9A-Fa-f]{8}")


_YDH = r"\w+,GetHandleId\((?:GetTriggeringTrigger|GetExpiredTimer)\(\)\)(?:\*ydl_localvar_step)?,"
_YD_LOAD = re.compile(r"Load(\w+?)(?:Handle)?\(" + _YDH + r"([^,()]+)\)")
_YD_SAVE = re.compile(r"^call Save(\w+?)(?:Handle)?\(" + _YDH + r"([^,()]+),(.*)\)$")


def lean_line(t):
    """v4.9: rut gon bien local YDWE: LoadUnitHandle(YDLOC,GetHandleId(GetTriggeringTrigger())*ydl_localvar_step,$911D5DC2)
    -> L.Unit[$911D5DC2]; call SaveX(...,k,v) -> set L.X[k]=v. Dong dem buoc ydl_localvar_step -> bo."""
    if '"' not in t:
        t = re.sub(r"\s*([,()=+*<>])\s*", r"\1", t)
        t = re.sub(r"\(\((.*)\)\)then$", r"(\1)then", t)
    if "ydl_localvar_step" in t and re.search(r"\$CFDE6C76|\$ECE825E7|ydl_localvar_step=ydl_localvar_step", t):
        return None
    for _ in range(4):
        t2 = _YD_LOAD.sub(lambda m: "L.%s[%s]" % (m.group(1), m.group(2)), t)
        if t2 == t:
            break
        t = t2
    m = _YD_SAVE.match(t)
    if m:
        t = "set L.%s[%s]=%s" % (m.group(1), m.group(2), m.group(3))
    return t


def _lean_keep(t):
    """dong co the bo khi gui ban gon: SaveInteger chi giu khi co id item."""
    if AI_NOISE.search(t):
        return False
    if re.match(r"(?:call\s+)?SaveInteger\(", t) and not _LIT_ID.search(t):
        return False
    return True


def code_chunks(sc, only_fns=None, mode="blocks", lean=False):
    """-> list {id, kind:'code', fn, text, line}. mode 'blocks' (khuyen dung) | 'functions' (ca ham, ton ~1,8x).
    lean (v4.9, map lon): bo dong nhieu (luu bien local YDWE, hieu ung, chu...), ngu canh ngan hon, bo doan trung."""
    out = []
    ctx = LEAN_CONTEXT if lean else CONTEXT_LINES
    seen = set()
    for n in sc.order:
        if only_fns is not None and n not in only_fns:
            continue
        start, _p, _r, lines = sc.F[n]
        hits = [k for k, l in enumerate(lines) if C.GRANT_FN.search(l) or C.REMOVE_FN.search(l)]
        if not hits:
            continue
        if only_fns is None and not _recipe_like(sc, n):
            continue        # chi tao item (dat san / bang roi) -> la nguon, khong phai cong thuc
        if mode == "functions":
            ranges = [(0, len(lines))]
        else:
            ranges = []
            for k in hits:
                a, b = max(0, k - ctx), min(len(lines), k + ctx // 4 + 1)
                if ranges and a <= ranges[-1][1]:
                    ranges[-1] = (ranges[-1][0], max(ranges[-1][1], b))
                else:
                    ranges.append((a, b))
        helpers = []
        for a, b in ranges:
            body = []
            for k in range(a, b):
                t = _compact(lines[k])
                if t is not None and lean:
                    t = lean_line(t)
                    if t is not None and not _lean_keep(t):
                        t = None
                if t is not None:
                    body.append(t)
                    for m in re.finditer(r"\b(\w+)\(\)", t):
                        f = m.group(1)
                        if f in sc.F and sc.F[f][2] == "boolean" and f not in helpers:
                            helpers.append(f)
            key = "\n".join(body)
            if key in seen:          # v4.9: doan trung y het (copy-paste trigger) -> gui 1 lan
                continue
            seen.add(key)
            text = rawcodes("// function %s (line %d)\n%s" % (n, start + 1 + a, "\n".join(body)))
            out.append(dict(id="c%d" % len(out), kind="code", fn=n, line=start + 1 + a, text=text, helpers=list(helpers)))
    return out


ITEM_COND = re.compile(r"UnitHasItemOfType|GetItemTypeId|CountItemsOfType|GetManipulatedItem")


def _recipe_like(sc, name, depth=0):
    """ham co xoa item hoac dieu kien item (ke ca ham dieu kien / ham con duoc goi)"""
    text = "\n".join(sc.F[name][3])
    if C.REMOVE_FN.search(text) or ITEM_COND.search(text):
        return True
    if depth < 2:
        for f in set(re.findall(r"\b(\w+)\(\)", text)):
            if f in sc.F and f != name and _recipe_like(sc, f, depth + 1):
                return True
    for t in sc.trig.values():
        if name in t["actions"]:
            for c in t["conds"]:
                if c in sc.F and ITEM_COND.search("\n".join(sc.F[c][3])):
                    return True
    return False


def helper_text(sc, name):
    start, params, ret, lines = sc.F[name]
    body = [rawcodes(t) for t in (_compact(l) for l in lines) if t is not None]
    return "function %s takes %s returns %s\n%s\nendfunction" % (name, params, ret, "\n".join(body))


_HEX_ID = re.compile(r"\$([0-9A-Fa-f]{8})\b")


def rawcodes(text):
    """$49303055 -> 'I00U' (rawcode doc duoc) de AI khong phai tu giai ma hex (Grok CLI se doi goi tool -> loi max-turns)"""
    def f(m):
        i = C.lit_id("$" + m.group(1))
        return "'%s'" % i if i else m.group(0)
    return _HEX_ID.sub(f, text)


def registry_chunks(sc, only_fns=None, limit=CHUNK_CHARS):
    """v4.7.1: ham chua bang cong thuc dang ky (REG/ADD kieu builder) -> chia doan theo dong, kem dinh nghia REG/ADD.
    Cac ham nay KHONG co lenh cho/xoa item nen code_chunks() bo qua -> truoc day AI khong bao gio thay bang cong thuc."""
    reg, add = C._registry_fns(sc)
    if not reg or not add:
        reg, add = set(), set()
    # v4.24: bang dang ky kieu void 'them nguyen lieu' (ud(kq,nl) + ham boc ue/uf/...): truoc day KHONG co chunk nao -> AI khong thay bang
    apd, wrp = C._append_registry_fns(sc)
    if not (reg and add) and not apd:
        return []
    add = set(add) | set(apd) | set(wrp)
    reg = set(reg)
    pat = re.compile(r"\b(?:%s)\(" % "|".join(sorted(add | reg)))

    consts = {}
    for m in C._GLOBAL_CONST.finditer(sc.text):
        i = C.lit_id(m.group(2))
        if i:
            consts[m.group(1)] = i
    cpat = re.compile(r"(?<=[(,])(%s)(?=[,)])" % "|".join(map(re.escape, sorted(consts, key=len, reverse=True)))) if consts else None
    out = []
    for n in sc.order:
        if only_fns is not None and n not in only_fns:
            continue
        if n in reg or n in add:
            continue
        start, _p, _r, lines = sc.F[n]
        idx = [k for k, l in enumerate(lines) if pat.search(l) and re.search(r"\b(?:%s)\(" % "|".join(sorted(add)), l)]
        if len(idx) < 3:
            continue
        cur, size, first = [], 0, None
        for k in idx:
            t = lines[k].strip()
            if cur and size + len(t) + 1 > limit * REGISTRY_FRAC:
                out.append((n, start + 1 + first, cur))
                cur, size, first = [], 0, None
            if first is None:
                first = k
            t = rawcodes(t)
            if cpat is not None:        # hang so id (constant integer Js=$49304844) -> 'I0HD' de AI va kiem tra thay id
                t = cpat.sub(lambda m: "'%s'" % consts[m.group(1)], t)
            cur.append(t)
            size += len(t) + 1
        if cur:
            out.append((n, start + 1 + first, cur))
    helpers = [f for f in sc.order if f in add or (f in reg and len(sc.F[f][3]) <= 14)]
    return [dict(id="r%d" % i, kind="code", fn=n, line=ln,
                 text="// function %s (line %d) - recipe registration table\n%s" % (n, ln, "\n".join(body)),
                 helpers=[h for h in helpers if any(h + "(" in l for l in body)])
            for i, (n, ln, body) in enumerate(out)]


def ydwe_chunks(sc, only_fns=None, limit=CHUNK_CHARS):
    """v4.9: cac dong 'call YDWENewItemsFormula(...)' (khong co lenh cho/xoa item -> code_chunks bo qua) -> doan kieu bang."""
    out = []
    for n in sc.order:
        if (only_fns is not None and n not in only_fns) or n == "YDWENewItemsFormula":
            continue
        start, _p, _r, lines = sc.F[n]
        cur, size, first = [], 0, None
        for k, l in enumerate(lines):
            t = l.strip()
            if not t.startswith("call YDWENewItemsFormula("):
                continue
            if cur and size + len(t) + 1 > limit * REGISTRY_FRAC:
                out.append((n, start + 1 + first, cur))
                cur, size, first = [], 0, None
            if first is None:
                first = k
            t = rawcodes(t)
            cur.append(t)
            size += len(t) + 1
        if cur:
            out.append((n, start + 1 + first, cur))
    return [dict(id="ry%d" % i, kind="code", fn=n, line=ln,
                 text="// function %s (line %d) - YDWENewItemsFormula recipes\n%s" % (n, ln, "\n".join(body)), helpers=[])
            for i, (n, ln, body) in enumerate(out)]


def tooltip_chunks(db, only_ids=None):
    out = []
    for iid, it in db.items.items():
        if it.get("kind") != "tooltip" or (only_ids is not None and iid not in only_ids):
            continue
        src = next((s["text"] for s in db.sources.get(iid, []) if s.get("ref") == "Untip"), "")
        desc = (it.get("desc") or "").replace("\n", " / ")
        out.append(dict(id="t%d" % len(out), kind="tooltip", fn=iid, line=0,
                        text="#%s %s | %s | %s" % (iid, it["name"], desc, src), helpers=[]))
    return out


_LUA_ID = re.compile(r"""['"]([A-Za-z0-9]{3})['"]""")
ID_IN_TEXT = re.compile(r"'(.{4})'|\$([0-9A-Fa-f]{8})|#(\w{4}#\d+)|gg_item_(\w{4})_\d+|\"(\w{4})\"")


def ids_in(text):
    s = set()
    for m in ID_IN_TEXT.finditer(text):
        if m.group(1):
            s.add(m.group(1))
        elif m.group(2):
            i = C.lit_id("$" + m.group(2))
            if i:
                s.add(i)
        elif m.group(3):
            s.add(m.group(3))
        elif m.group(4):
            s.add(m.group(4))
        elif m.group(5):
            s.add(m.group(5))
    return s


LUA_BUDGET = 240000      # v4.9: map Lua lon (hang nghin file) -> chi gui cac doan lien quan nhat (~20 request)
LUA_STRONG = re.compile(r"合成|材料|配方|升级|进阶|打造|锻造|ghép|Ghép|hợp thành|Hợp thành|nguyên liệu|Nguyên liệu|công thức|Công thức|"
                        r"recipe|Recipe|combine|Combine|craft|Craft|RemoveItem|UnitAddItem")


ORPH_PER_FILE = 3


def lua_request_chunks(db, budget=LUA_BUDGET):
    import wc3_lua
    files = getattr(db, "lua_files", None) or {}
    if not files:
        return []
    ch = wc3_lua.lua_chunks(files)
    scored = []
    for c in ch:
        strong = len(LUA_STRONG.findall(c["text"]))
        ids = len([i for i in ids_in(c["text"]) if i in db.items])
        if strong == 0 and ids < 3:
            continue
        scored.append((strong * 5 + ids, c))
    scored.sort(key=lambda x: -x[0])
    out, size = [], 0
    per_file = {}
    for _sc, c in scored:
        if size + len(c["text"]) > budget:
            continue
        # v4.21g: block Lua khong ten (map Lua host, hang tram module) -> toi da ORPH_PER_FILE doan / file, de 1 bang
        # du lieu lon (vd catalog tooltip 500 KB) khong chiem het ngan sach request
        if "orphan_block" in c["fn"]:
            if per_file.get(c["fn"], 0) >= ORPH_PER_FILE:
                continue
            per_file[c["fn"]] = per_file.get(c["fn"], 0) + 1
        out.append(c)
        size += len(c["text"])
    out.sort(key=lambda c: (c["fn"], c["line"]))
    for k, c in enumerate(out):
        c["id"] = "l%d" % k
    return out


def _registry_item(sc, fns, item_id, limit):
    """scope 'item': chi gui cac dong dang ky co nhac toi item nay"""
    out = []
    for ch in registry_chunks(sc, fns, limit):
        head, *body = ch["text"].split("\n")
        keep = [l for l in body if item_id and item_id in ids_in(l)]
        if keep:
            ch["text"] = "\n".join([head] + keep)
            out.append(ch)
    return out



_HT_SAVE = re.compile(r"\bSaveInteger\(\s*(\w+)\s*,\s*('.{4}'|-?\d+|0x[0-9A-Fa-f]+|\$[0-9A-Fa-f]+)\s*,\s*(0x[0-9A-Fa-f]+|\$[0-9A-Fa-f]+|-?\d+)\s*,\s*([^\n]*?)\)\s*$", re.M)


def _ht_num(t):
    t = t.strip()
    if t.startswith("'"):
        return t
    try:
        return int(t[1:], 16) if t.startswith("$") else int(t, 0)
    except ValueError:
        return t


def ht_consts(sc):
    """v4.13: bang hang trong hashtable kieu YDWE: SaveInteger(YDHT, 101, 0x8D5545E2, 'I02W') ghi DUNG 1 lan voi rawcode
    -> {(ht, key1, key2): 'I02W'}. Cap khoa bi ghi >1 lan hoac ghi gia tri khong phai rawcode -> bo (khong chac)."""
    cached = getattr(sc, "_ht_consts", None)
    if cached is not None:
        return cached
    if hasattr(C, "ht_tables") and getattr(sc, "F", None) is not None:      # v4.15: + SaveIntegerBJ, khoa la bien gan so
        out = C.ht_tables(sc)
        try:
            sc._ht_consts = out
        except AttributeError:
            pass
        return out
    seen = collections.defaultdict(list)
    starts = sorted((sc.F[n][0], n) for n in sc.order)
    import bisect
    keys = [a for a, _ in starts]
    for m in _HT_SAVE.finditer(sc.text):
        ln = sc.text.count("\n", 0, m.start())
        i = bisect.bisect_right(keys, ln) - 1
        seen[(m.group(1), _ht_num(m.group(2)), _ht_num(m.group(3)))].append((m.group(4).strip(), starts[i][1] if i >= 0 else None))
    out = {}
    for k, vals in seen.items():
        if all(C.lit_id(v) for v, _ in vals):
            if len({f for _, f in vals}) == 1:
                out[k] = C.lit_id(vals[-1][0])      # ghi de trong cung 1 ham khoi tao -> gia tri cuoi co hieu luc
            else:                                   # ghi o nhieu ham -> khong chac, chi liet ke cac kha nang
                alts = []
                for v, _ in vals:
                    if C.lit_id(v) not in alts:
                        alts.append(C.lit_id(v))
                out[k] = tuple(alts) if len(alts) > 1 else alts[0]
    try:
        sc._ht_consts = out
    except AttributeError:
        pass
    return out


_HT_LOAD_BJ = re.compile(r"\bLoadIntegerBJ\(\s*([^,()]+?)\s*,\s*([^,()]+?)\s*,\s*(\w+)\s*\)")
_HT_LOAD = re.compile(r"\bLoadInteger\(\s*(\w+)\s*,\s*([^,()]+?)\s*,\s*(0x[0-9A-Fa-f]+|\$[0-9A-Fa-f]+|-?\d+)\s*\)")


def ht_resolve(sc, text):
    """v4.13: LoadInteger(YDHT, 101, 0x8D5545E2) -> 'I02W' khi la hang trong bang; khoa 1 la bien (vd ydul_m trong vong lap)
    -> them chu thich liet ke bang (toi da 40 muc) de AI thay id that thay vi 'YDHT[101]'."""
    tab = ht_consts(sc)
    if not tab:
        return text
    var_keys = []

    def f(m):
        h, a, b = m.group(1), _ht_num(m.group(2)), _ht_num(m.group(3))
        if isinstance(tab.get((h, a, b)), str):
            return "'%s'" % tab[(h, a, b)]
        if (h, b) not in var_keys and ((h, a, b) in tab or (isinstance(a, str) and not a.startswith("'")
                                                             and any(k[0] == h and k[2] == b for k in tab))):
            var_keys.append((h, b))
        return m.group(0)
    text = _HT_LOAD.sub(f, text)
    bj_tabs = []

    def fbj(m):       # v4.15: LoadIntegerBJ(khoa2, khoa1, ht) == LoadInteger(ht, khoa1, khoa2)
        b, a, h = _ht_num(m.group(1)), _ht_num(m.group(2)), m.group(3)
        if isinstance(tab.get((h, a, b)), str):
            return "'%s'" % tab[(h, a, b)]
        if h not in bj_tabs and any(k[0] == h for k in tab):
            bj_tabs.append(h)
        return m.group(0)
    text = _HT_LOAD_BJ.sub(fbj, text)
    notes = []
    for h in bj_tabs:
        rows = collections.defaultdict(list)
        for (hh, a, b), v in tab.items():
            if hh == h:
                rows[a].append((b, v))
        parts, n = [], 0
        for a in sorted(rows, key=lambda x: (isinstance(x, str), x if isinstance(x, int) else 0, str(x))):
            cells = sorted(rows[a], key=lambda x: (isinstance(x[0], str), x[0] if isinstance(x[0], int) else 0, str(x[0])))
            parts.append("k1=%s: %s" % (a, ", ".join("%s=%s" % (b, "'%s'" % v if isinstance(v, str) else "|".join("'%s'" % x for x in v)) for b, v in cells)))
            n += len(cells)
            if n >= 240:
                parts.append("...")
                break
        notes.append("// constant table LoadIntegerBJ(k2, k1, %s): %s" % (h, "; ".join(parts)))
    for h, b in var_keys:
        rows = sorted(((k[1], v) for k, v in tab.items() if k[0] == h and k[2] == b), key=lambda x: (isinstance(x[0], str), x[0] if isinstance(x[0], int) else 0, str(x[0])))
        notes.append("// constant table LoadInteger(%s, n, %s): %s%s" % (h, hex(b) if isinstance(b, int) else b,
                     ", ".join("%s=%s" % (a, "'%s'" % v if isinstance(v, str) else "|".join("'%s'" % x for x in v)) for a, v in rows[:40]), " ..." if len(rows) > 40 else ""))
    return text + ("\n" + "\n".join(notes) if notes else "")


def build_requests(db, scope="all", mode="blocks", item_id=None, limit=CHUNK_CHARS):
    """scope: 'all' (ca map) | 'uncertain' (cong thuc backend chua chac) | 'item' (1 item dang chon).
    -> list request {idx, chunks:[...], helpers:{name:text}, names:{id:name}, text (toan bo noi dung gui), chars}"""
    chunks = []
    sc = db.sc
    if scope == "item" and item_id:
        rs = [r for r in db.auto if r["result"] == item_id or any(i["id"] == item_id for i in r["ingredients"])]
        fns = {r["where"]["function"] for r in rs if r["origin"] == "backend"}
        tids = {r["where"]["function"] for r in rs if r["origin"] == "tooltip"} | {item_id}
        if sc is not None and fns:
            chunks += registry_chunks(sc, fns, limit) if scope == "uncertain" else _registry_item(sc, fns, item_id, limit)
            chunks += code_chunks(sc, fns, mode)
        chunks += tooltip_chunks(db, tids)
    elif scope == "uncertain":
        rs = [r for r in db.auto if r.get("conf") != "high"]
        fns = {r["where"]["function"] for r in rs if r["origin"] == "backend"}
        tids = {r["where"]["function"] for r in rs if r["origin"] == "tooltip"}
        if sc is not None and fns:
            chunks += registry_chunks(sc, fns, limit) if scope == "uncertain" else _registry_item(sc, fns, item_id, limit)
            chunks += ydwe_chunks(sc, fns, limit)
            chunks += code_chunks(sc, fns, mode)
        chunks += tooltip_chunks(db, tids)
    else:
        if sc is not None and db.mode != "tooltip":       # ma bi che (KVCT): khong dang gui (chi phi cao, de bia)
            chunks += registry_chunks(sc, None, limit)
            chunks += ydwe_chunks(sc, None, limit)
            cc = code_chunks(sc, None, mode)
            if sum(len(c["text"]) for c in cc) > LEAN_CHARS:
                cc = code_chunks(sc, None, mode, lean=True)
            chunks += cc
        chunks += lua_request_chunks(db)
        chunks += tooltip_chunks(db)
    if sc is not None and ht_consts(sc):            # v4.13: thay hang hashtable bang id that
        for ch in chunks:
            if ch.get("kind") == "code":
                ch["text"] = ht_resolve(sc, ch["text"])
    reqs, cur, size = [], [], 0
    for ch in chunks:
        n = len(ch["text"]) + sum(len(helper_text(sc, h)) for h in ch["helpers"] if sc is not None) // 2
        if ch["id"].startswith("r"):          # bang dang ky: dau ra ~ 1 cong thuc/dong -> 1 doan = 1 request
            n = max(n, limit)
        if cur and size + n > limit:
            reqs.append(cur)
            cur, size = [], 0
        cur.append(ch)
        size += n
    if cur:
        reqs.append(cur)
    out = []
    for k, grp in enumerate(reqs):
        helpers = {}
        for ch in grp:
            for h in ch["helpers"]:
                if sc is not None and h not in helpers:
                    helpers[h] = helper_text(sc, h)
        text = "\n\n".join(ch["text"] for ch in grp) + ("\n\n" + "\n\n".join(helpers.values()) if helpers else "")
        ids = ids_in(text)
        if any(it.get("kind") == "lua" for it in db.items.values()):     # v4.14: item cau hinh Lua, ID 3 ky tu
            ids |= {m for m in _LUA_ID.findall(text) if (db.items.get(m) or {}).get("kind") == "lua"}
        names = {i: db.name(i) for i in sorted(ids) if i in db.items}
        out.append(dict(idx=k, chunks=grp, helpers=helpers, names=names, text=text, chars=len(text),
                        n_grants=sum(len(C.GRANT_FN.findall(ch["text"])) for ch in grp if C.REMOVE_FN.search(ch["text"])) +
                        sum(1 for ch in grp if ch["kind"] == "tooltip" and C.RECIPE_MARK.search(ch["text"])) +
                        sum(ch["text"].count("\n") for ch in grp if ch["id"].startswith("r"))))
    return out


def messages_for(req, map_title=""):
    payload = dict(map=map_title, names=req["names"],
                   chunks=[dict(id=ch["id"], kind=ch["kind"], text=ch["text"]) for ch in req["chunks"]] +
                   ([dict(id="helpers", kind="code", text="\n\n".join(req["helpers"].values()))] if req["helpers"] else []))
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}]


def estimate(reqs, cfg):
    """Uoc tinh theo mo hinh chi phi cua tool (nhu tab Dich AI). -> dict(n_req, tok_in, tok_out, cost_lo, cost_hi)"""
    chars = sum(r["chars"] + 200 + 30 * len(r["names"]) for r in reqs)
    n_rec = sum(max(1, r["n_grants"]) for r in reqs)
    tin = chars / 3.2 + len(reqs) * SYS_TOKENS
    tout = n_rec * EST_OUT_PER_RECIPE
    pin, pout = float(cfg.get("price_in") or 0), float(cfg.get("price_out") or 0)
    base = (tin * pin + tout * pout) / 1e6
    hi = (tin * 1.25 * pin + tout * (1.8 if cfg.get("reasoning_effort") or cfg.get("provider") == "grok_cli" else 1.3) * pout) / 1e6
    return dict(n_req=len(reqs), chars=chars, tok_in=int(tin), tok_out=int(tout), cost_lo=base, cost_hi=hi)


def est_request_hi(req, cfg):
    e = estimate([req], cfg)
    return e["cost_hi"]


# ================================================================================================ mock
def mock_reply(req, fake_first=True):
    """Gia lap AI tu noi dung doan (regex), co 1 cong thuc "bia" o request dau de thu kiem tra -> REJECT."""
    recs = []
    for ch in req["chunks"]:
        if ch["kind"] == "code" and ch["id"].startswith("r"):        # v4.8: bang dang ky REG/ADD
            for l in ch["text"].split("\n")[1:]:
                ids = re.findall(r"'(.{4})'", l)
                ings = re.findall(r",'(.{4})',(\d+)\)", l)
                if not ids or not ings:
                    continue
                recs.append({"result": {"id": ids[0], "name": req["names"].get(ids[0], ids[0]), "qty": 1},
                             "ingredients": [{"id": i, "name": req["names"].get(i, i), "qty": int(q), "consumed": True,
                                              "role": "ingredient"} for i, q in ings],
                             "requirements": {}, "mechanism": "mock recipe table", "where": {"function": ch["fn"], "line": 0},
                             "evidence": l.strip()[:200], "confidence": 0.9, "unresolved": []})
            continue
        if ch["kind"] == "code":
            lines = ch["text"].split("\n")
            removes = []
            for l in lines:
                m = C.REMOVE_FN.search(l)
                if m:
                    a, _ = C.split_args(l[m.end():])
                    i = C._removed_id(a[0]) if a else None
                    if i and not i.startswith("?"):
                        removes.append(i)
                m = C.GRANT_FN.search(l)
                if m:
                    a, _ = C.split_args(l[m.end():])
                    g = C._granted_id(m.group(1), a)
                    if g and not g.startswith("?") and removes and g not in removes:
                        cnt = {}
                        for x in removes:
                            cnt[x] = cnt.get(x, 0) + 1
                        recs.append({"result": {"id": g, "name": req["names"].get(g, g), "qty": 1},
                                     "ingredients": [{"id": x, "name": req["names"].get(x, x), "qty": q, "consumed": True,
                                                      "role": "recipe_scroll" if "(recipe)" in req["names"].get(x, "").lower()
                                                      else "ingredient"} for x, q in cnt.items()],
                                     "requirements": {}, "mechanism": "mock", "where": {"function": ch["fn"], "line": 0},
                                     "evidence": l.strip()[:200], "confidence": 0.8, "unresolved": []})
                    removes = []
        else:
            m = re.match(r"#(\S+) (.*?) \| (.*?) \| ", ch["text"])
            if not m:
                continue
            p = C.parse_recipe_text(m.group(3).replace(" / ", "\n"))
            if p:
                recs.append({"result": {"id": m.group(1), "name": m.group(2), "qty": 1},
                             "ingredients": [{"id": None, "name": n, "qty": q, "consumed": True, "role": "ingredient"}
                                             for n, q in p[0]],
                             "requirements": {}, "mechanism": "mock tooltip", "where": {"function": m.group(1), "line": 0},
                             "evidence": m.group(2)[:200], "confidence": 0.7, "unresolved": []})
    if fake_first and req["idx"] == 0:
        recs.append({"result": {"id": "ZZZZ", "name": "Zul'jin's Axe", "qty": 1},
                     "ingredients": [{"id": "ZZZY", "name": "Troll Tusk", "qty": 1, "consumed": True, "role": "ingredient"}],
                     "requirements": {}, "mechanism": "mock (bịa để thử kiểm tra)", "where": {"function": "NoSuchFn", "line": 1},
                     "evidence": "call UnitAddItemByIdSwapped('ZZZZ',u)", "confidence": 0.9, "unresolved": []})
    return json.dumps({"recipes": recs}, ensure_ascii=False)


# ================================================================================================ kiem tra
def _ws(s):
    return re.sub(r"\s+", " ", s or "").strip()


def _id_in_evidence(iid, ev, wtext):
    """v4.21g: map Lua (bang tooltip, vd 《I03Z》+《I02Q》=《I041》) ghi ID khong co dau nhay -> chap nhan ID that khi no nam
    nguyen the (khong dinh chu/so khac) trong bang chung (evidence) AI trich va bang chung do co nguyen van trong doan da gui."""
    if not iid or not ev or ev not in wtext:
        return False
    return re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(iid), ev) is not None


_CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")


def _has_cjk(s):
    return bool(_CJK_RE.search(s or ""))


def validate(raw, req, db):
    """-> (recipe dict | None, [ly do]). Recipe da chuan hoa (key 'ai:...', origin 'ai')."""
    why = []
    text = req["text"]
    wtext = _ws(text)
    real = {i for i, it in db.items.items() if it.get("kind") != "virtual"}
    names_norm = {}
    for i in real:
        names_norm.setdefault(C.norm_name(db.name(i)), []).append(i)

    raw_ev = _ws(raw.get("evidence") or "")

    def fix(obj, what):
        iid = (obj or {}).get("id")
        nm = (obj or {}).get("name") or ""
        if iid:
            if iid not in real:
                why.append("%s: ID %s không có trong map" % (what, iid))
                return None
            if iid not in req["names"] and iid not in ids_in(text) and not _id_in_evidence(iid, raw_ev, wtext):
                # v4.12: map Lua / bang du lieu goi item theo TEN (khong co id trong ma): chap nhan khi ID co that, ten AI
                # khop dung ten item do (duy nhat trong map) va ten xuat hien nguyen van trong doan da gui
                nn = C.norm_name(nm)
                if not (nm and len(nn) >= 2 and nn == C.norm_name(db.name(iid)) and names_norm.get(nn) == [iid]
                        and C.norm_name(wtext).find(nn) >= 0):
                    why.append("%s: ID %s không có trong đoạn đã gửi" % (what, iid))
                    return None
            if nm and C.norm_name(nm) != C.norm_name(db.name(iid)) and C.norm_name(nm) not in C.norm_name(db.name(iid)) \
                    and _has_cjk(nm) == _has_cjk(db.name(iid)):
                # v4.21h: ten khac ngon ngu (map da dich: item tieng Viet, bang Lua/tooltip con tieng Trung) -> khong so ten,
                # ID that + nam trong doan/bang chung da du
                why.append("%s: tên '%s' không khớp ID %s (%s)" % (what, nm, iid, db.name(iid)))
                return None
            return iid
        cand = names_norm.get(C.norm_name(nm))
        if cand and len(cand) == 1:
            return cand[0]
        if not nm:
            why.append("%s: thiếu ID và tên" % what)
            return None
        return "~" + C.norm_name(nm)

    res = raw.get("result") or {}
    rid = fix(res, "Kết quả")
    try:
        rq = int(res.get("qty") or 1)
    except (TypeError, ValueError):
        rq = 0
    if not 1 <= rq <= 99:
        why.append("Kết quả: số lượng %r ngoài 1–99" % res.get("qty"))
    ings = []
    for k, ing in enumerate(raw.get("ingredients") or []):
        iid = fix(ing, "Nguyên liệu %d" % (k + 1))
        try:
            q = int(ing.get("qty") or 1)
        except (TypeError, ValueError):
            q = 0
        qmax = 9999 if (db.items.get(iid) or {}).get("kind") == "lua" else 99   # v4.14: vat lieu Lua xep chong (vd 150)
        if not 1 <= q <= qmax:
            why.append("Nguyên liệu %d: số lượng %r ngoài 1–%d" % (k + 1, ing.get("qty"), qmax))
        role = ing.get("role") if ing.get("role") in C.ROLE_LABEL else C.ROLE_ING
        if ing.get("consumed") is False and role == C.ROLE_ING:
            role = C.ROLE_CAT
        if iid:
            ings.append(dict(id=iid, name=db.name(iid) if not iid.startswith("~") else ing.get("name"), qty=q, role=role))
    if not ings:
        why.append("Không có nguyên liệu")
    ev = (raw.get("evidence") or "").strip()
    if not ev:
        why.append("Thiếu bằng chứng (evidence)")
    elif _ws(ev) not in wtext:
        why.append(EV_NOT_VERBATIM)
    fn = ((raw.get("where") or {}).get("function") or "").strip()
    if fn and fn not in text:
        why.append("Hàm '%s' không có trong đoạn đã gửi" % fn)
    try:
        conf = float(raw.get("confidence") or 0)
    except (TypeError, ValueError):
        conf = 0.0
    if why:
        return None, why
    rec = dict(result=rid, result_name=db.name(rid) if not rid.startswith("~") else res.get("name"), qty=rq, ingredients=ings,
               cat="ai", origin="ai", ai_confidence=round(max(0.0, min(1.0, conf)), 2),
               conf="high" if conf >= 0.85 else ("medium" if conf >= 0.5 else "low"),
               mechanism=(raw.get("mechanism") or "")[:120], where=dict(function=fn, line=int((raw.get("where") or {}).get("line") or 0)),
               evidence=ev[:200], requirements={k: v for k, v in (raw.get("requirements") or {}).items() if v not in (None, "", 0, 100)},
               unresolved=list(raw.get("unresolved") or [])[:6], note="")
    rec["key"] = "ai:" + hashlib.sha1(C.recipe_sig(rec).encode("utf-8")).hexdigest()[:12]
    return rec, []


# ================================================================================================ doi chieu
_DB = [None]


EV_NOT_VERBATIM = "Bằng chứng không phải trích nguyên văn từ đoạn đã gửi"


def _exact_backend(raw, by_res):
    """v4.12: cong thuc AI bi loai CHI vi bang chung khong nguyen van -> backend co cong thuc giong het
    (cung id ket qua + so luong, cung tap {id nguyen lieu: so luong})? -> cong thuc backend do, khong thi None."""
    if not isinstance(raw, dict):
        return None
    res = raw.get("result") or {}
    try:
        rq = int(res.get("qty") or 1)
        ings = sorted((str(i.get("id")), int(i.get("qty") or 1)) for i in raw.get("ingredients") or [])
    except (TypeError, ValueError, AttributeError):
        return None
    if not ings:
        return None
    for b in by_res.get(res.get("id"), []):
        if int(b.get("qty") or 1) == rq and sorted((i["id"], int(i.get("qty") or 1)) for i in b["ingredients"]) == ings:
            return b
    return None


def _ingset(r, with_scroll=True):
    """so sanh theo ten chuan hoa (ID ao '~ten' / nhieu bien the cung ten van khop)"""
    db = _DB[0]
    return {(C.norm_name(i.get("name") or (db.name(i["id"]) if db else i["id"])), int(i.get("qty") or 1)) for i in r.get("ingredients", [])
            if i.get("role") != C.ROLE_CAT and (with_scroll or i.get("role") != C.ROLE_SCROLL)}


def _placeholder(a):
    """AI chi mo ta nguyen lieu (id ao '~...'), khong co id that"""
    ings = a.get("ingredients") or []
    return bool(ings) and all(str(i.get("id") or "~").startswith("~") for i in ings)


def _concrete(bs):
    """cong thuc backend da biet het id nguyen lieu (khong '?', khong phai quy tac dong)"""
    return [b for b in bs if b.get("cat") not in ("dynamic", "rule") and
            not any(str(i.get("id") or "?").startswith("?") for i in b.get("ingredients", []))]


def crosscheck(db, ai_recs, rejected=()):
    """-> list row {status, result, ai, backend, detail, accept(default)}. status: CONFIRMED|CONFLICT|AI_ONLY|REJECT|MISSING"""
    rows = []
    _DB[0] = db
    seen_keys = set()
    backend = [r for r in db.recipes if r.get("origin") in ("backend", "tooltip", "manual")]
    by_res = {}
    for r in backend:
        by_res.setdefault(r["result"], []).append(r)
    matched = set()            # v4.10: cong thuc backend da co ban AI giong het
    for a in ai_recs:
        for b in by_res.get(a["result"], []):
            if _ingset(b) == _ingset(a) or _ingset(b, False) == _ingset(a, False):
                matched.add(id(b))
    for a in ai_recs:
        if a["key"] in seen_keys:
            continue
        seen_keys.add(a["key"])
        bs = by_res.get(a["result"], [])
        same = next((b for b in bs if _ingset(b) == _ingset(a) or _ingset(b, False) == _ingset(a, False)), None)
        if not same:
            # map tooltip: AI coi ban ve la ket qua, backend coi ban ve la cuon cong thuc -> so nguyen lieu
            for b in backend:
                if any(i["id"] == a["result"] and i.get("role") == C.ROLE_SCROLL for i in b["ingredients"]) and \
                        _ingset(b, False) == _ingset(a, False):
                    same = b
                    break
            if same:
                a = dict(a, result=same["result"], result_name=same.get("result_name"))
        if same:
            rows.append(dict(status="CONFIRMED", result=a["result"], ai=a, backend=same, accept=True,
                             detail="giống"))
        elif bs and _concrete(bs) and not _placeholder(a) and not all(id(b) in matched for b in _concrete(bs)):
            rows.append(dict(status="CONFLICT", result=a["result"], ai=a, backend=_concrete(bs)[0], accept=False,
                             detail="khác backend"))
        elif bs:
            # v4.10: backend chi co cong thuc dong/quy tac (nguyen lieu '?') -> AI giai nghia, khong phai mau thuan
            real = all(not str(i.get("id") or "~").startswith(("~", "?")) for i in a.get("ingredients", [])) and a.get("ingredients")
            a = dict(a, conf="medium" if a.get("conf") == "high" else a.get("conf"),
                     ai_confidence=min(0.7, a.get("ai_confidence", 0.7)))
            if not real:
                det = "AI chỉ mô tả (chưa có id)"
            elif _concrete(bs):
                det = "AI thêm một cách khác ra cùng kết quả (cách của backend đã được AI xác nhận)"
            else:
                det = "AI làm rõ công thức động của backend"
            rows.append(dict(status="AI_ONLY", result=a["result"], ai=a, backend=bs[0], accept=bool(real), detail=det))
        else:
            a = dict(a, conf="medium" if a.get("conf") == "high" else a.get("conf"),
                     ai_confidence=min(0.7, a.get("ai_confidence", 0.7)))
            rows.append(dict(status="AI_ONLY", result=a["result"], ai=a, backend=None, accept=True, detail="AI bổ sung"))
    confirmed = {id(r["backend"]) for r in rows if r["status"] == "CONFIRMED" and r.get("backend")}
    for raw, why, req_idx in rejected:
        res = (raw.get("result") or {}) if isinstance(raw, dict) else {}
        b = _exact_backend(raw, by_res) if list(why) == [EV_NOT_VERBATIM] else None
        if b is not None:
            # v4.12: AI tim ra dung cong thuc backend, chi dien giai bang chung (vd dien lai dieu kien lap) -> xac nhan
            if id(b) not in confirmed:
                confirmed.add(id(b))
                a = dict(b, key="ai-ev:%s" % b.get("key"), origin="ai", evidence=raw.get("evidence"),
                         where=raw.get("where") or b.get("where"))
                rows.append(dict(status="CONFIRMED", result=b["result"], ai=a, backend=b, accept=True, req=req_idx,
                                 detail="giống backend (bằng chứng AI diễn giải, không trích nguyên văn)"))
            continue
        rows.append(dict(status="REJECT", result=res.get("id") or "~" + C.norm_name(res.get("name") or "?"),
                         ai=None, raw=raw, backend=None, accept=False, detail="; ".join(why), req=req_idx))
    found = {r["result"] for r in rows if r.get("ai")} | {r["result"] for r in ai_recs}
    for b in backend:
        if b["result"] not in found and b.get("origin") != "manual":
            rows.append(dict(status="MISSING", result=b["result"], ai=None, backend=b, accept=False,
                             detail="AI không thấy (giữ backend)"))
    order = {"CONFLICT": 0, "AI_ONLY": 1, "REJECT": 2, "CONFIRMED": 3, "MISSING": 4}
    rows.sort(key=lambda r: (order[r["status"]], db.name(r["result"]).lower()))
    return rows


def apply_rows(db, rows, by=""):
    """Nhan cac dong da chon: CONFIRMED -> backend 'AI xac nhan'; CONFLICT -> ban AI thay backend; AI_ONLY -> them."""
    n = 0
    add = []
    for r in rows:
        if not r.get("accept"):
            continue
        if r["status"] == "CONFIRMED":
            db.confirm_ai(r["backend"], by=by)      # v4.7: luu vao craft_recipes.json
            n += 1
        elif r["status"] == "CONFLICT":
            add.append(dict(r["ai"], replaces=[r["backend"]["key"]]))
            n += 1
        elif r["status"] == "AI_ONLY":
            add.append(dict(r["ai"]))
            n += 1
    if add:
        db.accept_ai(add)
    return n


# ================================================================================================ chay
class Scanner:
    """Gui cac request (tuan tu), cache SQLite, tran chi phi kiem tra truoc moi request, dung/tam dung."""

    def __init__(self, db, cfg, cache_path=None, mock=False, log=None, map_title="", fallback_cfg=None):
        self.db = db
        self.cfg = dict(cfg)
        self.fallback_cfg = dict(fallback_cfg) if fallback_cfg else None
        self.mock = mock
        self.log = log or (lambda s: None)
        self.map_title = map_title
        # v4.7: mo phong KHONG tinh tien (0 USD) - test co the bat cfg mock_cost de gia lap gia
        self.sim_cost = (not mock) or bool(self.cfg.get("mock_cost"))
        self.usage = llm.Usage(self.cfg.get("price_in", 0) if self.sim_cost else 0,
                               self.cfg.get("price_out", 0) if self.sim_cost else 0)
        self.client = None if mock else llm.FailoverClient(self.cfg, self.fallback_cfg, self.usage, lambda m: self.log(m))
        self.cache = llm.Cache(cache_path) if cache_path else None
        self.cap = float(self.cfg.get("cost_cap") or 0)
        self.stop_ev = threading.Event()
        self.stop_reason = None
        self.failed = []          # idx request loi
        self.cached = 0
        self.ai_recs = []
        self.rejected = []        # (raw, why, req_idx)
        self.errors = []          # v4.23: (idx, ly do) - hien trong hop thoai, khong de 'im lang = 0 cong thuc'
        self.empty = 0            # v4.23: so luot AI tra JSON hop le nhung recipes rong
        self.done = 0
        self.total = 0

    def _err(self, req, msg):
        self.failed.append(req["idx"])
        self.errors.append((req["idx"], msg))
        self.log("[!] Lượt %d lỗi: %s" % (req["idx"] + 1, msg))

    def stop(self, reason="user"):
        self.stop_reason = self.stop_reason or reason
        self.stop_ev.set()

    def _key(self, req, cfg=None):
        cfg = cfg or self.cfg
        model = "mock" if self.mock else "%s:%s" % (cfg.get("provider"), cfg.get("model"))
        return llm.Cache.key(model, PROMPT_VERSION, "craft", req["text"])

    def _est(self, req):
        """uoc tinh cao nhat 1 luot: chua chuyen du phong -> lay gia cao hon cua 2 model (co the chuyen giua chung)"""
        if not self.sim_cost:
            return 0.0
        e = est_request_hi(req, self.client.active_cfg if self.client is not None else self.cfg)
        if self.client is not None and self.client.fallback and not self.client.switched:
            e = max(e, est_request_hi(req, self.client.fallback))
        return e

    @property
    def switched(self):
        return bool(self.client is not None and self.client.switched)

    def _chat(self, req, msgs):
        if self.mock:
            tin = sum(len(m["content"]) for m in msgs) / 3.2
            out = mock_reply(req)
            self.usage.add(requests=1, prompt_tokens=int(tin), completion_tokens=int(len(out) / 2.2))
            return out
        return self.client.chat(msgs)

    def run(self, reqs, on_progress=None):
        self.total = len(reqs)
        self.done = 0
        self.failed = []
        for req in reqs:
            if self.stop_ev.is_set():
                break
            msgs = messages_for(req, self.map_title)
            k = self._key(req)
            txt = self.cache.get(k) if self.cache else None
            if txt is None and self.cache and self.fallback_cfg and not self.mock:
                txt = self.cache.get(self._key(req, self.fallback_cfg))     # ket qua cu cua model du phong
            if txt is not None:
                self.cached += 1
            else:
                est = self._est(req)
                spent = self.usage.cost()
                if self.cap > 0 and spent + est > self.cap:
                    self.stop("cap")
                    self.log("DỪNG: lượt tiếp theo (~$%.4f) sẽ vượt trần chi phí $%.2f (đã dùng $%.4f)" % (est, self.cap, spent))
                    break
                try:
                    txt = self._chat(req, msgs)
                except llm.ApiError as e:
                    self._err(req, str(e))
                    if e.fatal:
                        self.stop("fatal")
                        break
                    continue
                except Exception as e:  # noqa: BLE001
                    self._err(req, "%s: %s" % (type(e).__name__, e))
                    continue
            try:
                obj = llm.parse_json_obj(txt) if txt else None
            except Exception:  # noqa: BLE001
                obj = None
            if not isinstance(obj, dict) or not isinstance(obj.get("recipes"), list):
                fin = getattr(self.client, "last_finish", None) if self.client is not None else None
                if not (txt or "").strip():
                    why = "AI trả về nội dung rỗng" + (" (finish_reason=%s)" % fin if fin else "")
                elif fin == "length":
                    why = "câu trả lời bị cắt vì hết max_tokens (%s ký tự nhận được) - model suy luận dài, thử model khác" % len(txt)
                else:
                    why = "AI trả về không đúng JSON (đầu câu trả lời: %r)" % _ws(txt)[:80]
                self._err(req, why)
            else:
                if not obj["recipes"]:
                    self.empty += 1
                if self.cache and txt is not None:
                    self.cache.put(k, req["text"][:200], txt, "mock" if self.mock else self.client.model)
                for raw in obj["recipes"]:
                    if not isinstance(raw, dict):
                        continue
                    rec, why = validate(raw, req, self.db)
                    if rec:
                        if all(rec["key"] != x["key"] for x in self.ai_recs):
                            self.ai_recs.append(rec)
                    else:
                        self.rejected.append((raw, why, req["idx"]))
            self.done += 1
            if on_progress:
                on_progress(dict(done=self.done, total=self.total, cost=self.usage.cost(), cached=self.cached,
                                 recipes=len(self.ai_recs), rejected=len(self.rejected), failed=len(self.failed)))
            if self.cap > 0 and self.usage.cost() >= self.cap:
                self.stop("cap")
                self.log("DỪNG: đã chạm trần chi phí $%.2f" % self.cap)
                break
        return dict(done=self.done, total=self.total, cost=self.usage.cost(), usage=dict(self.usage.d), cached=self.cached,
                    recipes=len(self.ai_recs), rejected=len(self.rejected), failed=list(self.failed), stop=self.stop_reason,
                    errors=[(i, str(m)[:400]) for i, m in self.errors[:8]], empty=self.empty,
                    reject_why=[w for _, why, _ in self.rejected[:5] for w in why[:1]],
                    switched=self.switched, switch_reason=self.client.switch_reason if self.client is not None else None,
                    active_model=self.client.label() if self.client is not None else "mock")


def zero_reason(s):
    """v4.23: quet xong ma 0 cong thuc hop le -> cau giai thich ro (None neu co cong thuc). Khong chua key."""
    if not s or s.get("recipes"):
        return None
    total, done = s.get("total", 0), s.get("done", 0)
    errs = s.get("errors") or []
    first = errs[0][1] if errs else ""
    if total == 0:
        return "Không có đoạn mã/tooltip nào để gửi cho AI (map không có hàm ghép đồ đọc được)."
    if s.get("stop") == "cap":
        return ("Dừng vì chạm trần chi phí sau %d/%d lượt - tăng 'Trần lần này' rồi quét lại." % (done, total)
                + ((" Lỗi trước đó: " + first) if first else ""))
    if s.get("stop") == "user" and not errs:
        return "Đã dừng sau %d/%d lượt." % (done, total)
    if errs:
        return "%d/%d lượt lỗi%s, không nhận được công thức nào. Lỗi đầu tiên: %s" % (
            len(s.get("failed") or errs), total, " (dừng: lỗi không thử lại được)" if s.get("stop") == "fatal" else "", first)
    if s.get("rejected"):
        return "AI trả về %d công thức nhưng tất cả bị loại khi kiểm tra. Lý do đầu: %s" % (
            s["rejected"], "; ".join(s.get("reject_why") or []) or "?")
    return ("AI trả lời đúng định dạng nhưng không thấy công thức nào trong cả %d lượt (model %s). "
            "Thử model khác hoặc chế độ 'Cả hàm'." % (done, s.get("active_model") or "?"))


def scan(db, cfg, scope="all", mode="blocks", item_id=None, mock=False, cache_path=None, log=None, map_title="",
         on_progress=None, fallback_cfg=None):
    """tien ich: chia doan + chay + doi chieu -> (rows, summary, scanner)"""
    reqs = build_requests(db, scope, mode, item_id)
    sc = Scanner(db, cfg, cache_path, mock, log, map_title, fallback_cfg=fallback_cfg)
    summ = sc.run(reqs, on_progress)
    rows = crosscheck(db, sc.ai_recs, sc.rejected)
    return rows, summ, sc
