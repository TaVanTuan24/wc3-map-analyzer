# -*- coding: utf-8 -*-
"""v4.6 Ghep do: trich cong thuc ghep do + nguon item (shop/roi/quest/trigger) tu map.

Backend tinh (khong AI):
  * JASS (map GUI kieu Dota): dung cay if/loop, go ham dieu kien, gom khoi "cho item" + "xoa item"
    -> cong thuc (combine / upgrade / use / dynamic). Script duoc chuan hoa \\r\\n va \\r le -> \\n truoc khi tach.
  * Tooltip (map kieu KVCT): ability/item nhieu level, moi level la 1 "item"; dong "Cong thuc:" + "- nguyen lieu".
    Tach level bang dau phay co ngoac kep (wc3_slk.split_levels).
  * Nguon: shop (w3u 'usei' + AddItemToStock), roi (RandomDistAddItem / UnitDropItem), quest/trigger (CreateItem...),
    dat san tren map, text Untip ("Roi tu", "Mua tai").
Ket qua: CraftDB (item, cong thuc, nguon, cay, tong nguyen lieu goc, dung de che) + lop sua tay luu theo map
  (craft_recipes.json trong wc3_output/<map>_data/)."""
import collections
import hashlib
import json
import os
import re
import time

import wc3_slk

FORMAT_VERSION = 1
MANUAL_FILE = "craft_recipes.json"

ROLE_ING, ROLE_CAT, ROLE_SCROLL = "ingredient", "catalyst", "recipe_scroll"
ROLE_LABEL = {ROLE_ING: "Nguyên liệu (mất)", ROLE_CAT: "Xúc tác (không mất)", ROLE_SCROLL: "Cuộn công thức"}
CAT_LABEL = {"combine": "Nhặt đủ → ghép", "upgrade": "Nâng cấp / đổi trạng thái", "use": "Dùng item (khu vực / quest)",
             "dynamic": "Ngẫu nhiên / pool", "table": "Bảng công thức (script đăng ký)", "other": "Khác", "tooltip": "Theo tooltip (công thức trong mô tả)",
             "manual": "Sửa tay", "shop": "Mua nút ở shop → đổi / rèn",
             "rule": "Quy tắc động (theo ô / cấp / thuộc tính item)"}
ORIGIN_LABEL = {"backend": "Backend", "tooltip": "Tooltip", "ai": "AI", "manual": "Sửa tay"}
SRC_LABEL = {"shop": "SHOP", "drop": "RƠI", "quest": "QUEST", "trigger": "TRIGGER", "map": "TRÊN MAP",
             "craft": "GHÉP", "text": "GHI CHÚ"}


# ================================================================================================ tien ich
def norm_newlines(text):
    """\\r\\n va \\r le -> \\n (sua loi tach dong: script co \\r rieng le lan voi \\n)."""
    return (text or "").replace("\r\n", "\n").replace("\r", "\n")


def compact_gui_ws(text):
    """v8.15: bo khoang trang/tab GUI World Editor ngay sau '(' va ngay truoc ')',
    ngoai chuoi, rawcode va chu thich //. Giu nguyen so dong."""
    if not text:
        return text
    out = []
    i, n = 0, len(text)
    prev = ""
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            if j < 0:
                out.append(text[i:])
                break
            out.append(text[i:j])
            i = j
            prev = "/"
            continue
        if c == '"' or c == "'":
            j = i + 1
            while j < n and text[j] != "\n":
                if text[j] == "\\" and c == '"':
                    j += 2
                    continue
                if text[j] == c:
                    j += 1
                    break
                j += 1
            out.append(text[i:j])
            prev = c
            i = j
            continue
        if c == " " or c == "\t":
            j = i
            while j < n and text[j] in " \t":
                j += 1
            nxt = text[j] if j < n else ""
            if prev == "(" or nxt in "),":   # sau "(" / truoc ")" / truoc ","; giu khoang trang sau ","
                i = j
                continue
            out.append(text[i:j])
            i = j
            continue
        out.append(c)
        prev = c
        i += 1
    return "".join(out)


def strip_codes(s):
    s = re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", str(s or ""))
    return s.replace("|n", "\n").replace("|N", "\n").strip()


def lit_id(tok):
    """'I00A' / $49303041 -> 'I00A'; khac -> None."""
    tok = (tok or "").strip()
    m = re.fullmatch(r"'(.{4})'", tok)
    if m:
        return m.group(1)
    m = re.fullmatch(r"\$([0-9A-Fa-f]{1,8})|0x([0-9A-Fa-f]{1,8})", tok)
    if m:
        v = int(m.group(1) or m.group(2), 16)
        if v >= 0x01010101:
            b = v.to_bytes(4, "big")
            if all(48 <= c < 127 for c in b):
                return b.decode()
    m = re.fullmatch(r"gg_item_(\w{4})_\d+", tok)       # item dat san: gg_item_mgtk_0418 -> mgtk
    if m:
        return m.group(1)
    return None


def unparen(c):
    c = c.strip()
    while c.startswith("(") and c.endswith(")"):
        d = 0
        ok = True
        for i, ch in enumerate(c):
            if ch == "(":
                d += 1
            elif ch == ")":
                d -= 1
                if d == 0 and i < len(c) - 1:
                    ok = False
                    break
        if not ok:
            break
        c = c[1:-1].strip()
    return c


def split_args(s):
    """'a,f(b,c),"x,y")rest' -> (['a','f(b,c)','"x,y"'], 'rest')"""
    args, cur, d, q, i = [], "", 0, False, 0
    while i < len(s):
        c = s[i]
        if q:
            cur += c
            if c == "\\" and i + 1 < len(s):
                cur += s[i + 1]
                i += 1
            elif c == '"':
                q = False
        elif c == '"':
            q = True
            cur += c
        elif c == "(":
            d += 1
            cur += c
        elif c == ")":
            if d == 0:
                args.append(cur.strip())
                return args, s[i + 1:]
            d -= 1
            cur += c
        elif c == "," and d == 0:
            args.append(cur.strip())
            cur = ""
        else:
            cur += c
        i += 1
    args.append(cur.strip())
    return args, ""


# ================================================================================================ JASS
FUNC_RE = re.compile(r"^(?:constant\s+)?function\s+(\w+)\s+takes\s+(.*?)\s+returns\s+(\w+)\s*$")
GRANT_FN = re.compile(r"\b(UnitAddItemByIdSwapped|UnitAddItemById|CreateItemLoc|CreateItem|UnitAddItemToSlotById|"
                      r"UnitAddItemToSlotByIdSwapped)\s*\(")
REMOVE_FN = re.compile(r"\b(RemoveItem|UnitRemoveItemSwapped|UnitRemoveItemFromSlotSwapped|UnitRemoveItem)\s*\(")
NOISE_RE = re.compile(r"\b(AddSpecialEffect\w*|DestroyEffect\w*|PlaySound\w*|StartSound\w*|CreateTextTag\w*|SetTextTag\w*|"
                      r"DisplayTextToForce|DisplayTimedTextToForce|DisplayTextToPlayer|DisplayTimedTextToPlayer|"
                      r"PingMinimap\w*|SetSoundVolume\w*|AddLightning\w*|DestroyLightning\w*)\s*\(")


def split_funcs(text):
    """-> ({name: (start_line, params, ret, [lines])}, [order]). Script phai da chuan hoa xuong dong."""
    lines = text.split("\n")
    funcs, order, cur = {}, [], None
    for i, l in enumerate(lines):
        t = l.strip()
        if cur is None:
            m = FUNC_RE.match(t)
            if m:
                cur = [m.group(1), i + 1, m.group(2), m.group(3), []]
        elif t == "endfunction":
            funcs[cur[0]] = (cur[1], cur[2], cur[3], cur[4])
            order.append(cur[0])
            cur = None
        else:
            cur[4].append(l)
    return funcs, order


def parse_block(lines, i, enders):
    out = []
    while i < len(lines):
        ln, t = lines[i]
        t = t.strip()
        if not t:
            i += 1
            continue
        w = re.match(r"(endif|else|elseif|endloop)\b", t)
        if w and w.group(1) in enders:
            return out, i
        if re.match(r"if\s*[\(\w]", t) and t.endswith("then"):
            root = {"k": "if", "cond": unparen(t[2:-4]), "line": ln, "then": None, "else": None}
            node = root
            node["then"], i = parse_block(lines, i + 1, ("else", "elseif", "endif"))
            while i < len(lines):
                t2 = lines[i][1].strip()
                if t2.startswith("elseif"):
                    sub = {"k": "if", "cond": unparen(t2[6:-4]), "line": lines[i][0], "then": None, "else": None}
                    sub["then"], i = parse_block(lines, i + 1, ("else", "elseif", "endif"))
                    node["else"] = [sub]
                    node = sub
                elif t2 == "else":
                    node["else"], i = parse_block(lines, i + 1, ("endif",))
                else:
                    break
            i += 1
            out.append(root)
        elif t == "loop":
            body, i = parse_block(lines, i + 1, ("endloop",))
            out.append({"k": "loop", "body": body, "line": ln})
            i += 1
        else:
            out.append({"k": "stmt", "text": t, "line": ln})
            i += 1
    return out, i


ITEM_BJ_NAMES = ("UnitHasItemOfTypeBJ", "GetItemOfTypeFromUnitBJ", "GetInventoryIndexOfItemTypeBJ")


def item_bj_aliases(F):
    """v4.10: ham boc bi doi ten (map toi uu/obfuscate: BJu, BJZ...) co than giong het BJ chuan
    (duyet UnitItemInSlot so GetItemTypeId voi tham so) -> {ten: ten BJ chuan}."""
    out = {}
    for name, (_st, params, ret, lines) in F.items():
        if name in ITEM_BJ_NAMES or name.startswith("YDWE"):
            continue
        m = re.fullmatch(r"\s*unit\s+(\w+)\s*,\s*integer\s+(\w+)\s*", params or "")
        if not m or len(lines) > 25:
            continue
        u, i = m.group(1), m.group(2)
        body = "\n".join(l.strip() for l in lines)
        if not re.search(r"UnitItemInSlot\(\s*%s\s*," % re.escape(u), body):
            continue
        if not re.search(r"GetItemTypeId\([^\n]*\)\s*==\s*%s\b|\b%s\s*==\s*GetItemTypeId\(" % (re.escape(i), re.escape(i)), body):
            continue
        if re.search(r"\b(?:Remove|Set|Create|Unit(?:Add|Remove|Drop))\w*\(", body):
            continue                              # co tac dung phu -> khong phai ham tra cuu
        if ret == "boolean" and re.search(r"^return true$", body, re.M):
            out[name] = "UnitHasItemOfTypeBJ"
        elif ret == "item" and re.search(r"^return \w+$", body, re.M):
            out[name] = "GetItemOfTypeFromUnitBJ"
        elif ret == "integer" and re.search(r"^return \w+\s*\+\s*1$", body, re.M):
            out[name] = "GetInventoryIndexOfItemTypeBJ"
    return out


def item_consume_fns(F):
    """v4.10: ham cua map 'tru N cai/charge cua loai item' (vd XG_RemoveUnitItem(u, loai, n)):
    takes unit, integer loai, integer n; duyet UnitItemInSlot so GetItemTypeId==loai; RemoveItem/SetItemCharges."""
    out = set()
    for name, (_st, params, _ret, lines) in F.items():
        m = re.fullmatch(r"\s*unit\s+(\w+)\s*,\s*integer\s+(\w+)\s*,\s*integer\s+(\w+)\s*", params or "")
        if not m or len(lines) > 60:
            continue
        u, it, n = m.groups()
        body = "\n".join(l.strip() for l in lines)
        if re.search(r"UnitItemInSlot\(\s*%s\s*," % re.escape(u), body) and \
                re.search(r"GetItemTypeId\([^\n]*\)\s*==\s*%s\b" % re.escape(it), body) and \
                "RemoveItem(" in body and "GetItemCharges(" in body and re.search(r"\b%s\b" % re.escape(n), body):
            out.add(name)
    return out


class Script:
    """JASS da tach ham + AST lazy + bang trigger (event / action / condition)."""

    def __init__(self, text):
        self.text = compact_gui_ws(norm_newlines(text))   # v8.15: khoang trang GUI World Editor
        self.lines = self.text.split("\n")
        self.F, self.order = split_funcs(self.text)
        self.aliases = item_bj_aliases(self.F)
        if self.aliases:                          # v4.10: doi ten goi ham boc ve ten BJ chuan (giu nguyen so dong)
            rx = re.compile(r"\b(" + "|".join(map(re.escape, sorted(self.aliases, key=len, reverse=True))) + r")\s*\(")
            self.text = rx.sub(lambda m: self.aliases[m.group(1)] + "(", self.text)
            self.lines = self.text.split("\n")
            self.F, self.order = split_funcs(self.text)
        self.consume = item_consume_fns(self.F)
        self.ast = {}
        self.trig = self._triggers()

    def body(self, name):
        if name not in self.ast:
            start, _params, _ret, lines = self.F[name]
            L = [(start + 1 + k, l) for k, l in enumerate(lines)]
            L = [(a, b) for a, b in L if not b.strip().startswith(("local", "//"))]
            self.ast[name] = parse_block(L, 0, ())[0]
        return self.ast[name]

    def _triggers(self):
        T = collections.defaultdict(lambda: {"events": [], "actions": [], "conds": []})
        for n in self.order:
            for ln in self.F[n][3]:
                if "TriggerRegister" in ln:
                    m = re.search(r"TriggerRegister(\w+)Event\w*\((\w+(?:\[[^\]]*\])?)\s*,?\s*([^)]*)\)?", ln)
                    if m:
                        T[m.group(2)]["events"].append((m.group(1), m.group(3)[:60]))
                        continue
                if "TriggerAdd" in ln:
                    m = re.search(r"TriggerAddAction\((\w+(?:\[[^\]]*\])?),\s*function (\w+)\)", ln)
                    if m:
                        T[m.group(1)]["actions"].append(m.group(2))
                    m = re.search(r"TriggerAddCondition\((\w+(?:\[[^\]]*\])?),\s*Condition\(function (\w+)\)\)", ln)
                    if m:
                        T[m.group(1)]["conds"].append(m.group(2))
        return T

    def fn_events(self):
        d = collections.defaultdict(list)
        for t in self.trig.values():
            ev = [e[0] + ":" + e[1] for e in t["events"]]
            for f in t["actions"] + t["conds"]:
                d[f] += ev
        return d


def cond_items(expr):
    ids = []
    for args in call_args(expr, r"UnitHasItemOfTypeBJ(?:Null)?"):   # v4.10: tach ngoac long nhau (LoadUnitHandle(...))
        if len(args) >= 2:
            ids.append(args[-1].strip())          # v4.8: gom ca YDWEUnitHasItemOfTypeBJNull (YDWE)
    for m in re.finditer(r"GetItemTypeId\(((?:[^()]|\([^()]*\))*)\)\s*==\s*('.{4}'|\$[0-9A-Fa-f]+|\w+(?:\[\w+\])?)", expr):
        if "GetSoldItem" in m.group(1):          # v4.8: nut mua trong shop khong phai nguyen lieu
            continue
        ids.append(m.group(2))
    for m in re.finditer(r"(?:CountItemsOfType\w*|GetUnitItemCountOfType\w*)\(.*?,\s*('.{4}'|\$[0-9A-Fa-f]+)\)", expr):
        ids.append(m.group(1))
    # v4.9: IsItemOwned(GetItemOfTypeFromUnitBJ(u,'x'))==true / GetItemOfTypeFromUnitBJ(u,'x')!=null (GUI "item owned")
    for m in re.finditer(r"GetItemCharges\(\s*(?:YDWE)?GetItemOfTypeFromUnitBJ(?:Null)?\(", expr):
        args, rest = split_args(expr[m.end():])     # v4.10: GetItemCharges(GetItemOfType(u,'x'))>=N -> can 'x'
        if len(args) >= 2 and lit_id(args[-1]) and re.match(r"\s*\)\s*(>=|>|==)\s*\d+", rest):
            ids.append(args[-1].strip())
    for m in re.finditer(r"(?:IsItemOwned\(\s*)?GetItemOfTypeFromUnitBJ(?:Null)?\(", expr):
        args, rest = split_args(expr[m.end():])
        if len(args) >= 2 and lit_id(args[-1]) and re.match(r"\s*\)?\s*(==\s*true|!=\s*null)", rest):
            ids.append(args[-1].strip())
    return ids


def cond_charges(expr):
    """v4.10: GetItemCharges(GetItemOfTypeFromUnitBJ(u,'x'))>=N -> {'x': N} (so luong can khi map xoa ca item theo o)"""
    out = {}
    for m in re.finditer(r"GetItemCharges\(\s*(?:YDWE)?GetItemOfTypeFromUnitBJ(?:Null)?\(", expr):
        args, rest = split_args(expr[m.end():])
        mm = re.match(r"\s*\)\s*(>=|>|==)\s*(\d+)", rest)
        if len(args) >= 2 and lit_id(args[-1]) and mm:
            n = int(mm.group(2)) + (1 if mm.group(1) == ">" else 0)
            out[lit_id(args[-1])] = max(1, n)
    return out


def resolve_cond(sc, expr, depth=0):
    expr = unparen(expr)
    m = re.fullmatch(r"(\w+)\(\s*\)", expr)
    if m and m.group(1) in sc.F and sc.F[m.group(1)][2] == "boolean" and depth < 5:
        return resolve_boolfn(sc, m.group(1), depth + 1)
    return [expr]


def resolve_boolfn(sc, name, depth=0):
    """guard: if(not(X))then return false ... -> [X]; OR: if(X)then return true -> ANY(X|..); return expr -> [expr]"""
    out = []
    for node in sc.body(name):
        if node["k"] == "if":
            c = node["cond"]
            m = re.fullmatch(r"not\s*\((.*)\)", c) or re.fullmatch(r"not\s+(\w+\(\s*\))", c)   # v4.9: not F()
            body = node["then"]
            if m and len(body) == 1 and body[0].get("text") == "return false" and not node["else"]:
                out += resolve_cond(sc, m.group(1), depth)
            elif len(body) == 1 and body[0].get("text") == "return true":
                out.append("{any:%s}" % c)
            else:
                out.append("{complex:%s}" % c[:80])
        elif node["k"] == "stmt" and node["text"].startswith("return ") and node["text"] not in ("return true", "return false"):
            out += resolve_cond(sc, node["text"][7:], depth)
    anys = [o for o in out if o.startswith("{any:")]
    if anys:
        out = [o for o in out if not o.startswith("{any:")] + ["ANY(" + " | ".join(a[5:-1] for a in anys) + ")"]
    return out


def _idtok(s):
    s = s.strip()
    i = lit_id(s)
    return i if i else ("?" + s[:120])


def call_args(expr, fn_re):
    """v4.10: moi lan goi ham khop fn_re (ket thuc truoc '(') -> list args (tach ngoac long nhau dung)."""
    out = []
    for m in re.finditer(fn_re + r"\s*\(", expr):
        args, _rest = split_args(expr[m.end():])
        out.append(args)
    return out


ITEM_OF_TYPE_FN = r"GetItemOfTypeFromUnitBJ(?:Null)?"


def _removed_id(arg0, loc=None):
    a = arg0.strip()
    if loc:                                    # v4.10: bien cuc bo YDWE: LoadItemHandle(YDLOC,H,K) -> bieu thuc da Save
        m = re.fullmatch(r"LoadItemHandle\((.*)\)", a)
        if m:
            args, _ = split_args(m.group(1) + ")")
            k = tuple(re.sub(r"\s+", "", x) for x in args[:3])
            if k in loc:
                a = loc[k]
    ca = call_args(a, ITEM_OF_TYPE_FN)
    if ca and len(ca[0]) >= 2:
        return _idtok(ca[0][-1])
    m = re.search(r"UnitItemInSlotBJ\(([^,]+),\s*([^)]+)\)", a)
    if m:
        return "?slot(%s)" % m.group(2).strip()
    i = lit_id(a)
    return i if i else "?" + a[:120]


def _granted_id(fn, args):
    if not args:
        return "?"
    if fn in ("UnitAddItemByIdSwapped", "CreateItemLoc", "CreateItem"):
        return _idtok(args[0])
    if fn in ("UnitAddItemById", "UnitAddItemToSlotById") and len(args) > 1:
        return _idtok(args[1])
    if fn == "UnitAddItemToSlotByIdSwapped":
        return _idtok(args[0])
    return "?"


COST_RE = re.compile(r"\bAdjustPlayerStateBJ\(\s*-\s*(\d+)\s*,.*?PLAYER_STATE_RESOURCE_(GOLD|LUMBER)\s*\)")
RND_SET_RE = re.compile(r"^set\s+(\w+(?:\[[^\]]*\])?)\s*=\s*GetRandomInt\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\s*$")
RND_CMP_RE = re.compile(r"^(\w+(?:\[[^\]]*\])?)\s*(<=|<|==|>=|>)\s*(-?\d+)$")
RND_INL_RE = re.compile(r"^GetRandomInt\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\s*(<=|<|>=|>)\s*(-?\d+)$")


def split_and(expr):
    """'A and (B or C) and D' -> ['A', '(B or C)', 'D'] (chi tach 'and' o ngoai ngoac)."""
    parts, cur, d, q, i = [], "", 0, False, 0
    expr = expr.strip()
    while i < len(expr):
        c = expr[i]
        if c == '"':
            q = not q
        elif not q:
            if c == "(":
                d += 1
            elif c == ")":
                d -= 1
            elif d == 0 and re.match(r"\s+and\s+", expr[i:]):
                parts.append(cur.strip())
                cur = ""
                i += re.match(r"\s+and\s+", expr[i:]).end()
                continue
        cur += c
        i += 1
    parts.append(cur.strip())
    return [p for p in parts if p]


def _narrow(lo, hi, op, k, neg=False):
    """Thu hep khoang [lo,hi] theo 'x op k' (neg: nhanh else). None neu khong the (== o else)."""
    if neg:
        op = {"<=": ">", "<": ">=", ">=": "<", ">": "<="}.get(op)
        if op is None:
            return None
    if op == "<=":
        hi = min(hi, k)
    elif op == "<":
        hi = min(hi, k - 1)
    elif op == ">=":
        lo = max(lo, k)
    elif op == ">":
        lo = max(lo, k + 1)
    elif op == "==":
        lo, hi = max(lo, k), min(hi, k)
    return lo, hi


def chance_marks(cond, rng, neg=False):
    """v4.8: dieu kien ngau nhien kieu 'set V=GetRandomInt(1,N)' ... 'if V<=K' -> danh dau 'CHANCE:V:cl:ch:lo:hi'
    (khoang con lai cua V / khoang goc). rng: {V: [lo, hi, cl, ch]} cua nhanh hien tai (duoc cap nhat tai cho)."""
    out = []
    clauses = split_and(cond) if not neg else [cond.strip()]
    for cl in clauses:
        cl = unparen(cl)
        m = RND_CMP_RE.match(cl)
        if m and m.group(1) in rng:
            lo, hi, cl_, ch_ = rng[m.group(1)]
            r = _narrow(cl_, ch_, m.group(2), int(m.group(3)), neg)
            if r is None:
                continue
            rng[m.group(1)] = [lo, hi, r[0], r[1]]
            out.append("CHANCE:%s:%d:%d:%d:%d" % (m.group(1), r[0], r[1], lo, hi))
            continue
        m = RND_INL_RE.match(cl)
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
            r = _narrow(lo, hi, m.group(3), int(m.group(4)), neg)
            if r is not None:
                out.append("CHANCE:#%s:%d:%d:%d:%d" % (hashlib.md5(cl.encode()).hexdigest()[:6], r[0], r[1], lo, hi))
    return out


def chance_pct(conds):
    """cac danh dau CHANCE:* -> xac suat (%) hoac None. Moi bien lay danh dau cuoi (khoang hep nhat)."""
    last = {}
    for c in conds:
        if c.startswith("CHANCE:"):
            f = c.split(":")
            last[f[1]] = (int(f[2]), int(f[3]), int(f[4]), int(f[5]))
    if not last:
        return None
    p = 1.0
    for cl, ch, lo, hi in last.values():
        p *= max(0, ch - cl + 1) / float(max(1, hi - lo + 1))
    return round(p * 100, 1)


LOC_SAVE_RE = re.compile(r"SaveItemHandle\s*\(")


def _walk(sc, nodes, ctx, out, fname, depth, seen):
    blk_removes, blk_grants, blk_costs, calls = [], [], [], []
    in_chance = any(c.startswith("CHANCE:") for c in ctx["conds"])
    loc = dict(ctx.get("loc", {}))           # v4.10: SaveItemHandle(YDLOC,H,K,expr) -> {(YDLOC,H,K): expr}
    rm_seen = set()
    for nd in nodes:
        if nd["k"] != "stmt" or not nd["text"].startswith("call "):
            continue
        body = nd["text"][5:]
        if body.startswith("SaveItemHandle"):
            args, _ = split_args(body[LOC_SAVE_RE.match(body).end():]) if LOC_SAVE_RE.match(body) else ([], "")
            if len(args) == 4:
                loc[tuple(re.sub(r"\s+", "", x) for x in args[:3])] = args[3]
            # khong 'continue': SaveItemHandle(..., CreateItem(...)) van la lenh tao item
        m = GRANT_FN.search(body)
        if m:
            args, _ = split_args(body[m.end():])
            blk_grants.append((_granted_id(m.group(1), args), nd["line"], m.group(1)))
            continue
        m = re.match(r"(\w+)\s*\(", body)
        if m and m.group(1) in getattr(sc, "consume", ()):   # v4.10: tru N cai/charge cua loai item
            args, _ = split_args(body[m.end():])
            if len(args) == 3:
                a1 = args[1].strip()
                mm = re.fullmatch(r"GetItemTypeId\((.*)\)", a1)
                iid = _removed_id(mm.group(1), loc) if mm else _idtok(a1)
                try:
                    n = max(1, min(999, int(args[2].strip())))
                except ValueError:
                    n = 1
                for _ in range(n):
                    blk_removes.append((iid, nd["line"], in_chance))
                continue
        m = REMOVE_FN.search(body)
        if m:
            args, _ = split_args(body[m.end():])
            k0 = re.sub(r"\s+", "", args[0]) if args else "?"
            if m.group(1) == "RemoveItem" and k0 in rm_seen:
                rm_seen.discard(k0)
                continue                     # v4.10: UnitRemoveItemSwapped(x,u) roi RemoveItem(x) = 1 item, khong phai 2
            if m.group(1) != "RemoveItem":
                rm_seen.add(k0)
            blk_removes.append((_removed_id(args[0], loc) if args else "?", nd["line"], in_chance))
            continue
        m = COST_RE.search(body)
        if m:
            blk_costs.append((m.group(2).lower(), int(m.group(1))))
            continue
        m = re.match(r"(\w+)\(\)$", body)
        if m and m.group(1) in sc.F and depth < 4 and m.group(1) not in seen:
            calls.append(m.group(1))
    costs = ctx.get("costs", []) + blk_costs
    for cf in calls:
        _walk(sc, sc.body(cf), {"conds": ctx["conds"], "removes": ctx["removes"] + blk_removes, "costs": costs,
                                "rng": ctx.get("rng", {}), "via": ctx.get("via", []) + [cf], "loc": loc},
              out, fname, depth + 1, seen | {cf})
    if blk_grants:
        out.append({"fn": fname, "grants": blk_grants, "removes": ctx["removes"] + blk_removes, "costs": costs,
                    "conds": list(ctx["conds"]), "via": ctx.get("via", [])})
    rng = {k: list(v) for k, v in ctx.get("rng", {}).items()}
    for nd in nodes:
        if nd["k"] == "stmt":
            m = RND_SET_RE.match(nd["text"])
            if m:
                lo, hi = int(m.group(2)), int(m.group(3))
                rng[m.group(1)] = [lo, hi, lo, hi]
        elif nd["k"] == "if":
            cs = resolve_cond(sc, nd["cond"])
            base = {"removes": ctx["removes"] + blk_removes, "costs": costs, "via": ctx.get("via", []), "loc": loc}
            r_then = {k: list(v) for k, v in rng.items()}
            cm = []
            for c in cs:
                cm += chance_marks(c, r_then)
            _walk(sc, nd["then"], dict(base, conds=ctx["conds"] + cs + cm, rng=r_then), out, fname, depth, seen)
            if nd["else"]:
                r_else = {k: list(v) for k, v in rng.items()}
                em = []
                if len(cs) == 1:
                    em = chance_marks(cs[0], r_else, neg=True)      # else: khoang con lai cua bien (else-if lien tiep dung)
                _walk(sc, nd["else"], dict(base, conds=ctx["conds"] + ["ELSE-of:" + nd["cond"][:60]] + em, rng=r_else),
                      out, fname, depth, seen)
        elif nd["k"] == "loop":
            _walk(sc, nd["body"], {"conds": ctx["conds"] + ["LOOP"], "removes": ctx["removes"] + blk_removes, "costs": costs,
                                   "rng": {k: list(v) for k, v in rng.items()}, "via": ctx.get("via", []), "loc": loc},
                  out, fname, depth, seen)


def _trigger_conds_for(sc, fn):
    out = []
    for t in sc.trig.values():
        if fn in t["actions"]:
            for c in t["conds"]:
                if c in sc.F:
                    out += resolve_boolfn(sc, c)
    return out


def jass_candidates(sc):
    """Moi khoi co lenh cho item -> ung vien {fn, grants, removes, conds, via, events}."""
    fev = sc.fn_events()
    callees = set()
    for n in sc.order:
        for l in sc.F[n][3]:
            for m in re.finditer(r"\bcall (\w+)\(\)\s*$", l.strip()):
                callees.add(m.group(1))
    cands, tcache = [], {}
    for n in sc.order:
        if n in callees and n not in fev:
            continue
        text = "\n".join(sc.F[n][3])
        if not (GRANT_FN.search(text) or any(GRANT_FN.search("\n".join(sc.F[c][3]))
                                             for c in re.findall(r"call (\w+)\(\)", text) if c in sc.F)):
            continue
        out = []
        _walk(sc, sc.body(n), {"conds": [], "removes": []}, out, n, 0, {n})
        if n not in tcache:
            tcache[n] = _trigger_conds_for(sc, n)
        for o in out:
            o["events"] = fev.get(n, [])
            o["conds"] = tcache[n] + o["conds"]
            cands.append(o)
    return cands


def _base_name(n):
    n = re.sub(r"\s*\(.*?\)", "", n or "")
    n = re.sub(r"\s*\d+$", "", n)
    return n.strip().lower()


_ID_TOK = r"('.{4}'|\$[0-9A-Fa-f]{8})"
SOLD_RE = re.compile(r"GetItemTypeId\(\s*GetSoldItem\(\)\s*\)\s*==\s*" + _ID_TOK)
SELLER_RE = re.compile(r"GetUnitTypeId\(\s*GetSellingUnit\(\)\s*\)\s*==\s*" + _ID_TOK)
LEVEL_COND_RE = re.compile(r"(?:GetUnitLevel|GetHeroLevel)\([^()]*(?:\([^()]*\))?[^()]*\)\s*>=\s*(\d+)")
STATE_COND_RE = re.compile(r"GetPlayerState\(.*?PLAYER_STATE_RESOURCE_(GOLD|LUMBER)\s*\)\s*>=\s*(\d+)")
DYING_RE = re.compile(r"GetUnitTypeId\(\s*Get(?:Dying|Killing)Unit\(\)\s*\)\s*==\s*" + _ID_TOK)
# menh de "rac" khi hien dieu kien: da the hien o cot khac (shop/nut/vang/go/cap/ti le/nguyen lieu) hoac vo nghia
JUNK_CLAUSE = re.compile(r"GetSoldItem|GetSellingUnit|PLAYER_STATE_RESOURCE_(?:GOLD|LUMBER)|UnitHasItemOfTypeBJ|"
                         r"GetUnitLevel|GetHeroLevel|IsUnitType\(.*UNIT_TYPE_HERO\)\s*==\s*true|^true$")


def clean_conds(conds, all_conds=None):
    """dieu kien con lai de doc (bo CHANCE/ELSE/LOOP va menh de da tach rieng: shop, vang, go, cap, bien ngau nhien)."""
    rv = {c.split(":")[1] for c in (all_conds or conds) if c.startswith("CHANCE:")}
    out = []
    for c in conds:
        if c.startswith(("ELSE-of", "LOOP", "CHANCE:")):
            continue
        keep = []
        for p in split_and(c):
            u = unparen(p)
            m = RND_CMP_RE.match(u)
            if JUNK_CLAUSE.search(u) or (m and m.group(1) in rv):
                continue
            keep.append(p)
        if keep:
            t = " and ".join(keep)
            if t not in out:
                out.append(t)
    return out


def _cond_requirements(c):
    """v4.8: vang/go (uu tien so tru that AdjustPlayerStateBJ), cap hero, shop + nut mua, ti le."""
    req = {}
    for kind, n in c.get("costs", []):
        req[kind] = req.get(kind, 0) + n
    for s in c["conds"]:
        for m in STATE_COND_RE.finditer(s):
            k = m.group(1).lower()
            if k not in req:
                req[k] = int(m.group(2))
        for m in LEVEL_COND_RE.finditer(s):
            req["level"] = max(req.get("level", 0), int(m.group(1)))
        m = SOLD_RE.search(s)
        if m:
            req["button"] = lit_id(m.group(1))
        m = SELLER_RE.search(s)
        if m:
            req["shop"] = lit_id(m.group(1))
    p = chance_pct(c["conds"])
    if p is not None and p < 100:
        req["chance_pct"] = int(p) if float(p).is_integer() else p
    return req


PER_UNIT_CHECK_RE = re.compile(r"(?:UnitHasItemOfTypeBJ(?:Null)?|GetItemOfTypeFromUnitBJ(?:Null)?)\(\s*\w+\[\s*(\w+)\s*\]\s*,")


def _per_unit_loop(c, rem, needs):
    """v4.10: vong lap chi de duyet nguoi choi/unit (kieu YDWE 'loop exitwhen i>4 ... X[i]'): nguyen lieu la id hang,
    bi xoa dung loai (RemoveItem(GetItemOfTypeFromUnitBJ(X[i],'id'))), so luong 1, kiem tra tren X[i] -> cong thuc chac chan.
    Vong lap theo o do (UnitItemInSlot) cho ra id '?...' nen khong lot vao day."""
    if not rem or any(k.startswith("?") for k in rem) or any(v != 1 for v in rem.values()):
        return False
    if dict(needs) != dict(rem):
        return False
    hit = False
    for s in c["conds"]:
        if not cond_items(s):
            continue
        if "UnitItemInSlot" in s:
            return False
        if PER_UNIT_CHECK_RE.search(s):
            hit = True
        else:
            return False
    return hit


def jass_recipes(sc, names):
    """-> (recipes, grants_without_ingredients). names: {id: ten item}."""
    recs, plain = [], []
    for c in jass_candidates(sc):
        rem = collections.Counter(r[0] for r in c["removes"])
        if "?GetManipulatedItem()" in rem:
            lits = []
            for s in c["conds"]:
                for m in re.finditer(r"GetItemTypeId\(GetManipulatedItem\(\)\)\s*==\s*('.{4}'|\$[0-9A-Fa-f]+)", s):
                    lits.append(lit_id(m.group(1)))
            if lits and lits[-1]:
                q = rem.pop("?GetManipulatedItem()")
                rem[lits[-1]] += q
            else:
                # v4.9: kieu "nhat theo thu tu bat ky": ANY(F1()|F2()) voi Fi kiem tra GetItemTypeId(GetManipulatedItem())=='X'
                ml = _manip_lits(sc, c["conds"])
                miss = [x for x in ml if x not in rem]
                if ml and len(miss) <= 1 and len(ml) <= 8:     # danh sach dai = "nhat 1 trong N item" -> khong phai cong thuc
                    rem.pop("?GetManipulatedItem()")
                    for x in miss:
                        rem[x] += 1
        arr = _fn_array_consts(sc, c["fn"])
        if arr:                                   # v4.9: set udg_ItemComponents[0]='I0AN' ... trong cung ham
            for k in [k for k in list(rem) if k.startswith("?") and k[1:] in arr]:
                rem[arr[k[1:]]] += rem.pop(k)
        res = collections.Counter(g[0] for g in c["grants"])
        res2 = collections.Counter({k: v for k, v in res.items() if k not in rem})
        needs = collections.Counter(_idtok(t) for s in c["conds"] if not s.startswith(("ELSE-of", "ANY(")) for t in cond_items(s))
        slot_assumed = []
        slots = [k for k in rem if k.startswith("?slot(")]
        if slots and not [k for k in rem if k.startswith("?") and k not in slots] and all(rem[k] == 1 for k in slots) \
                and not any("UnitItemInSlot" in s for s in c["conds"]):      # o duoc xet theo cap/thuoc tinh -> van dong
            # v4.10: "co item A va B" roi xoa o 1, o 2 -> nguyen lieu la A, B (map gia dinh chung nam o cac o do)
            free = [k for k in needs if not k.startswith("?") and k not in rem]
            if free and len(free) == len(slots) and all(needs[k] == 1 for k in free):
                slot_assumed = sorted(x[6:-1] for x in slots)
                for k in slots:
                    rem.pop(k)
                chg = {}
                for s_ in c["conds"]:
                    chg.update(cond_charges(s_))
                for k in free:
                    rem[k] += chg.get(k, 1)
        if arr:
            needs = collections.Counter({(arr.get(k[1:], k) if k.startswith("?") else k): v for k, v in needs.items()})
            res2 = collections.Counter({(arr.get(k[1:], k) if k.startswith("?") else k): v for k, v in res2.items()})
        other = clean_conds([s for s in c["conds"] if not cond_items(s)], c["conds"])
        ev = ",".join(e.split(":", 1)[1].replace("EVENT_PLAYER_UNIT_", "") for e in c["events"] if ":" in e)
        line = c["grants"][0][1]
        req = _cond_requirements(c)
        # nguyen lieu mat ca khi that bai (xoa truoc / ngoai nhanh ngau nhien) vs chi mat khi thanh cong
        lost_on_fail = sorted({r[0] for r in c["removes"] if not r[2]}) if "chance_pct" in req else []
        drop_units = sorted({lit_id(m.group(1)) for s in c["conds"] for m in DYING_RE.finditer(s)} - {None})
        info = dict(fn=c["fn"], line=line, events=sorted(set(c["events"])), results=dict(res2),
                    ingredients=dict(rem), needs=dict(needs), other_conds=other[:6], via=c.get("via", []),
                    in_else=any(s.startswith("ELSE-of") for s in c["conds"]), in_loop="LOOP" in c["conds"], ev=ev,
                    req=req, lost_on_fail=lost_on_fail, drop_units=drop_units, slot_assumed=slot_assumed)
        if slot_assumed:
            req["other"] = ((req.get("other") + "; ") if req.get("other") else "") + \
                "nguyên liệu phải nằm ở ô %s (map xoá theo ô)" % ", ".join(slot_assumed)
        if not res2:
            continue
        if not rem:
            plain.append(info)
            continue
        dyn = any(k.startswith("?") for k in list(res2) + list(rem))
        rb = {_base_name(names.get(k, k)) for k in res2}
        ib = {_base_name(names.get(k, k)) for k in rem}
        if dyn:
            cat = "dynamic"
        elif req.get("button") or req.get("shop"):
            cat = "shop"                     # v4.8: mua "nut" trong shop -> doi / ren (kieu map 1.27 DZ / YDWE)
        elif rb <= ib and len(rem) <= 2:
            cat = "upgrade"
        elif "PICKUP_ITEM" in ev and len(rem) >= 2:
            cat = "combine"
        elif "USE_ITEM" in ev:
            cat = "use"
        else:
            cat = "other"
        conf = "high"
        if dyn:
            conf = "low"
        elif set(needs) != set(rem) or info["slot_assumed"] or (info["in_loop"] and not _per_unit_loop(c, rem, needs)):
            conf = "medium"
        info.update(cat=cat, conf=conf)
        recs.append(info)
    recs += ydwe_formulas(sc)
    recs = expand_table_recipes(sc, recs)
    return collapse_rules(recs), plain


# v4.15: bang hang trong hashtable ghi bang SaveIntegerBJ(gia_tri, khoa2, khoa1, ht) / SaveInteger(ht, khoa1, khoa2, gia_tri),
# khoa co the la bien vua gan so nguyen trong cung ham (set QK=1 ... SaveIntegerBJ($49313648,0,QK,e3) ... set QK=2 ...)
_HTBJ_SAVE = re.compile(r"\bSaveIntegerBJ\(\s*([^,()]+?)\s*,\s*([^,()]+?)\s*,\s*([^,()]+?)\s*,\s*(\w+)\s*\)")
_HTN_SAVE = re.compile(r"\bSaveInteger\(\s*(\w+)\s*,\s*([^,()]+?)\s*,\s*([^,()]+?)\s*,\s*([^\n]*?)\)\s*$")
_SET_INT = re.compile(r"^set\s+(\w+)\s*=\s*(-?\d+)$")
_SET_ANY = re.compile(r"^set\s+(\w+)\s*=")


def _ht_key(tok, env):
    t = (tok or "").strip()
    if re.fullmatch(r"'.{4}'", t):
        return t
    try:
        if t.startswith("$"):
            return int(t[1:], 16)
        if re.fullmatch(r"-?\d+|0x[0-9A-Fa-f]+", t):
            return int(t, 0)
    except ValueError:
        return None
    if re.fullmatch(r"[A-Za-z_]\w*", t) and t in env:
        return env[t]
    return None


def ht_tables(sc):
    """-> {(ht, khoa1, khoa2): 'I02W' | ('I02W','I02X',...)}. Chi giu o ma MOI lan ghi deu la rawcode. Khoa la bien chi
    duoc thay khi bien vua duoc gan so nguyen trong cung ham va dong ghi KHONG nam trong vong lap (an toan)."""
    cached = getattr(sc, "_ht_tables", None)
    if cached is not None:
        return cached
    seen = collections.defaultdict(list)
    for fn in sc.order:
        env, depth = {}, 0
        for l in sc.F[fn][3]:
            t = l.strip()
            if t == "loop":
                depth += 1
                continue
            if t == "endloop":
                depth = max(0, depth - 1)
                continue
            m = _SET_INT.match(t)
            if m:
                env[m.group(1)] = int(m.group(2))
                continue
            m = _SET_ANY.match(t)
            if m:
                env.pop(m.group(1), None)
            e = env if depth == 0 else {}
            if "SaveIntegerBJ" in t:
                for m in _HTBJ_SAVE.finditer(t):
                    k1, k2 = _ht_key(m.group(3), e), _ht_key(m.group(2), e)
                    if k1 is not None and k2 is not None:
                        seen[(m.group(4), k1, k2)].append((m.group(1).strip(), fn))
            elif "SaveInteger(" in t:
                m = _HTN_SAVE.search(t)
                if m:
                    k1, k2 = _ht_key(m.group(2), e), _ht_key(m.group(3), e)
                    if k1 is not None and k2 is not None:
                        seen[(m.group(1), k1, k2)].append((m.group(4).strip(), fn))
    out = {}
    for k, vals in seen.items():
        if all(lit_id(v) for v, _ in vals):
            if len({f for _, f in vals}) == 1:
                out[k] = lit_id(vals[-1][0])
            else:
                alts = []
                for v, _ in vals:
                    if lit_id(v) not in alts:
                        alts.append(lit_id(v))
                out[k] = tuple(alts) if len(alts) > 1 else alts[0]
    try:
        sc._ht_tables = out
    except AttributeError:
        pass
    return out


_E = r"(-?\d+|[A-Za-z_]\w*(?:[+-]\d+)?)"
_REF_BJ = re.compile(r"^\?LoadIntegerBJ\(" + _E + "," + _E + r",(\w+)\)$")
_REF_N = re.compile(r"^\?LoadInteger\((\w+)," + _E + "," + _E + r"\)$")
TABLE_MAX_COMBOS = 5000


def _ref_parse(k):
    m = _REF_BJ.match(k.replace(" ", ""))
    if m:
        return m.group(3), m.group(2), m.group(1)
    m = _REF_N.match(k.replace(" ", ""))
    if m:
        return m.group(1), m.group(2), m.group(3)
    return None


def _ev(e, env):
    m = re.fullmatch(r"(-?\d+)", e)
    if m:
        return int(e)
    m = re.fullmatch(r"([A-Za-z_]\w*)([+-]\d+)?", e)
    if m and m.group(1) in env:
        return env[m.group(1)] + int(m.group(2) or 0)
    return None


def _loop_bounds(sc, fn, var):
    """'set V=a' ... 'loop' ... 'exitwhen V>b' (hoac >=) trong ham -> range; khong thay -> None."""
    if fn not in sc.F:
        return None
    lines = [l.strip() for l in sc.F[fn][3]]
    for i, t in enumerate(lines):
        m = re.fullmatch(r"exitwhen\s+%s\s*(>=?)\s*(-?\d+)" % re.escape(var), t)
        if not m:
            continue
        for j in range(i - 1, max(-1, i - 6), -1):
            m2 = re.fullmatch(r"set\s+%s\s*=\s*(-?\d+)" % re.escape(var), lines[j])
            if m2:
                a, b = int(m2.group(1)), int(m.group(2))
                return range(a, b if m.group(1) == ">=" else b + 1)
    return None


def expand_table_recipes(sc, recs):
    """v4.15: cong thuc 'dynamic' ma MOI id chua biet deu la o cua 1 bang hang hashtable, chi so la bien vong lap
    (vd nang cap than binh: LoadIntegerBJ(QL,QK,e3) + LoadIntegerBJ(22,QK,e3) + LoadIntegerBJ(23,QK,e3) -> LoadIntegerBJ(QL+1,QK,e3))
    -> trai ra thanh cac cong thuc that theo bang (gioi han vong lap lay tu 'set V=a / exitwhen V>b')."""
    tab = None
    out = []
    # o hang dung lam NGUYEN LIEU co dinh (vd o 21..26 = vat lieu) trong cung ham + bang: chi so bien khong duoc roi vao
    # (tranh 'cap toi da + 1' trung o vat lieu khi map chan bang dieu kien khac)
    seen = set()          # cung 1 cong thuc tu 2 trigger giong nhau (vd 2 nut hoi thoai) -> chi giu 1
    fixed = collections.defaultdict(set)
    for r in recs:
        if r.get("cat") == "dynamic":
            for k in r.get("ingredients") or {}:
                p = _ref_parse(k) if k.startswith("?") else None
                if p and re.fullmatch(r"-?\d+", p[2]):
                    fixed[(r["fn"], p[0])].add(int(p[2]))
    for r in recs:
        if r.get("cat") != "dynamic":
            out.append(r)
            continue
        keys = [k for k in list(r.get("results") or {}) + list(r.get("ingredients") or {}) if k.startswith("?")]
        refs = {k: _ref_parse(k) for k in keys}
        if not keys or any(v is None for v in refs.values()) or len({v[0] for v in refs.values()}) != 1:
            out.append(r)
            continue
        if tab is None:
            tab = {k: v for k, v in ht_tables(sc).items() if isinstance(v, str)}
        ht = next(iter(refs.values()))[0]
        cells = {(k1, k2): v for (h, k1, k2), v in tab.items() if h == ht and isinstance(k1, int) and isinstance(k2, int)}
        if not cells:
            out.append(r)
            continue
        vars_ = sorted({re.match(r"[A-Za-z_]\w*", e).group(0) for v in refs.values() for e in v[1:]
                        if re.match(r"[A-Za-z_]", e)})
        if not vars_ or len(vars_) > 2:
            out.append(r)
            continue
        doms = []
        for var in vars_:
            rg = _loop_bounds(sc, r["fn"], var)
            if rg is None:
                vals = set()
                for v in refs.values():
                    for pos, e in ((0, v[1]), (1, v[2])):
                        m = re.fullmatch(r"%s([+-]\d+)?" % re.escape(var), e)
                        if m:
                            off = int(m.group(1) or 0)
                            vals |= {c[pos] - off for c in cells}
                rg = sorted(vals)
            doms.append(list(rg))
        combos = [{}]
        for var, dom in zip(vars_, doms):
            combos = [dict(c, **{var: x}) for c in combos for x in dom]
            if len(combos) > TABLE_MAX_COMBOS:
                break
        if len(combos) > TABLE_MAX_COMBOS:
            out.append(r)
            continue
        made, hit = [], False
        for env in combos:
            ids = {}
            fx = fixed.get((r["fn"], ht), set())
            for k, (_h, e1, e2) in refs.items():
                a, b = _ev(e1, env), _ev(e2, env)
                ok = a is not None and b is not None and not (b in fx and not re.fullmatch(r"-?\d+", e2))
                ids[k] = cells.get((a, b)) if ok else None
            if not all(ids.values()):
                continue
            res = collections.Counter()
            for k, q in r["results"].items():
                res[ids.get(k, k)] += q
            ing = collections.Counter()
            for k, q in r["ingredients"].items():
                ing[ids.get(k, k)] += q
            if set(res) & set(ing):
                continue
            hit = True
            sig = (tuple(sorted(res.items())), tuple(sorted(ing.items())))
            if sig in seen:
                continue
            seen.add(sig)
            made.append(dict(r, results=dict(res), ingredients=dict(ing), needs={}, cat="table", conf="medium",
                             table=ht, table_vars=dict(env),
                             mech="Bảng hashtable %s (%s)" % (ht, ", ".join("%s=%s" % kv for kv in sorted(env.items())))))
        out += made if hit else [r]
    return out


RULE_MIN = 2
_ARR_SET = re.compile(r"^set\s+(udg_\w+\[\s*\d+\s*\])\s*=\s*('.{4}'|\$[0-9A-Fa-f]{8})\s*$")


def _fn_array_consts(sc, fn):
    """v4.9: 'set udg_X[0]='I0AN'' trong ham -> {'udg_X[0]': 'I0AN'} (chi khi moi o duoc gan dung 1 gia tri)."""
    if fn not in sc.F:
        return {}
    out, bad = {}, set()
    for l in sc.F[fn][3]:
        m = _ARR_SET.match(l.strip())
        if m:
            k = re.sub(r"\s+", "", m.group(1))
            v = lit_id(m.group(2))
            if v is None or (k in out and out[k] != v):
                bad.add(k)
            else:
                out[k] = v
    return {k: v for k, v in out.items() if k not in bad}


def _manip_lits(sc, conds, depth=0):
    """id trong GetItemTypeId(GetManipulatedItem())=='X' o cac ham dieu kien duoc goi (de quy, toi da 4 tang)."""
    out = []
    seen = set()

    def walk(text, d):
        for m in re.finditer(r"GetItemTypeId\(GetManipulatedItem\(\)\)\s*==\s*('.{4}'|\$[0-9A-Fa-f]{8})", text):
            i = lit_id(m.group(1))
            if i and i not in out:
                out.append(i)
        if d >= 4:
            return
        for m in re.finditer(r"\b(\w+)\(\)", text):
            f = m.group(1)
            if f in sc.F and f not in seen and sc.F[f][2] == "boolean":
                seen.add(f)
                walk("\n".join(sc.F[f][3]), d + 1)
    for s_ in conds:
        walk(s_, depth)
    return out
LUA_HINT = re.compile(r"exec-lua:")


def _has_plugin_main(path):
    try:
        import wc3_mpq
        a = wc3_mpq.MPQArchive(path)
        for n in ("plugin_main.lua", "main.lua"):
            try:
                a.read_file(n)
                return True
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001
        pass
    return False


def collapse_rules(recs, names=None):
    """v4.9: cong thuc 'dynamic' ma MOI nguyen lieu deu khong biet id (?slot(1), ?bien...) -> gop theo ham thanh 1
    muc "Quy tac dong" (vd luyen hoa: o 1 + o 2 -> item ngau nhien theo cap). Tranh hang tram muc rac tren cay."""
    groups = collections.OrderedDict()
    keep = []
    for r in recs:
        ings = list(r.get("ingredients") or {})
        if r.get("cat") == "dynamic" and ings and all(k.startswith("?") for k in ings):
            groups.setdefault(r["fn"], []).append(r)
        else:
            keep.append(r)
    for fn, rs in groups.items():
        if len(rs) < RULE_MIN:
            keep += rs
            continue
        ings = collections.Counter()
        for r in rs:
            for k, q in r["ingredients"].items():
                ings[k] = max(ings[k], q)
        outs = []
        for r in rs:
            for k in r["results"]:
                if k not in outs:
                    outs.append(k)
        first = min(rs, key=lambda r: r["line"])
        other = []
        for r in rs:
            for o in r.get("other_conds") or []:
                if o not in other:
                    other.append(o)
        keep.append(dict(first, results={"?rule:" + fn: 1}, ingredients=dict(ings), needs={}, cat="rule", conf="low",
                         other_conds=other[:6], outcomes=outs, n_branches=len(rs),
                         mech="Quy tắc động: %d nhánh, %d kết quả có thể" % (len(rs), len(outs))))
    return keep


YDWE_PLACEHOLDER = {"ches"}          # o trong cua YDWENewItemsFormula ($63686573) / so luong 0


def ydwe_formulas(sc):
    """v4.8: 'call YDWENewItemsFormula(t1,n1,...,t6,n6,ketqua)' (YDWE 'tao cong thuc ghep item'): nhat du -> tu ghep.
    So luong n = so item (item co charges: tinh theo charges). O trong: loai 'ches' hoac n=0."""
    out = []
    fev = sc.fn_events()
    for n in sc.order:
        if n == "YDWENewItemsFormula":
            continue
        start = sc.F[n][0]
        for k, l in enumerate(sc.F[n][3]):
            t = l.strip()
            if not t.startswith("call YDWENewItemsFormula("):
                continue
            args, _ = split_args(t[len("call YDWENewItemsFormula("):])
            if len(args) < 3 or len(args) % 2 == 0:
                continue
            res = lit_id(args[-1])
            ings = collections.Counter()
            bad = False
            for j in range(0, len(args) - 1, 2):
                iid = lit_id(args[j])
                try:
                    q = int(args[j + 1])
                except ValueError:
                    bad = True
                    break
                if q <= 0 or iid in YDWE_PLACEHOLDER or args[j].strip() in ("0", "null"):
                    continue
                if iid is None:
                    bad = True
                    break
                ings[iid] += q
            if bad or not res or not ings:
                continue
            out.append(dict(fn=n, line=start + 1 + k, events=sorted(set(fev.get(n, []))), results={res: 1},
                            ingredients=dict(ings), needs=dict(ings), other_conds=[], via=[], in_else=False, in_loop=False,
                            ev="PICKUP_ITEM", req={}, lost_on_fail=[], drop_units=[], cat="combine", conf="high",
                            mech="Nhặt đủ → tự ghép (công thức YDWE)"))
    return out


# ------------------------------------------------------------------ v4.7.1: bang cong thuc dang ky (vJASS struct Recipe...)
# Map kieu The World RPG: script (vJASS da toi uu, ten bi rut gon) khong co trigger "nhat do -> xoa -> tao" nao;
# cong thuc la DU LIEU dang ky luc khoi tao:  call ADD(ADD(REG($49303055),$49303145,1),$49303131,1)
#   REG(ket_qua) -> handle ; ADD(handle, nguyen_lieu, so_luong) -> handle.  Co the qua ham boc (wrapper) hoac bien:
#   set r=REG('I00U')  /  call ADD(r,'I01E',1).  Nhan dang theo HINH DANG ham (khong theo ten) nen ap dung duoc map khac.
_SET_ARR = re.compile(r"^set\s+\w+\[[^\]]+\]\s*=\s*(\w+)\s*$")
_GLOBAL_CONST = re.compile(r"^\s*constant\s+integer\s+(\w+)\s*=\s*(\S+)\s*$", re.M)


def _params(p):
    out = []
    for a in (p or "").split(","):
        a = a.strip().split()
        if len(a) == 2:
            out.append((a[0], a[1]))
    return out


_SAVE_INT = re.compile(r"^call\s+SaveInteger\((.*)\)\s*$")


def _strip_parens(x):
    x = x.strip()
    while x.startswith("(") and x.endswith(")"):
        d, ok = 0, True
        for i, ch in enumerate(x):
            d += ch == "("
            d -= ch == ")"
            if d == 0 and i < len(x) - 1:
                ok = False
                break
        if not ok:
            break
        x = x[1:-1].strip()
    return x


def _hash_adder(ps, body):
    """v8.3: ham them nguyen lieu luu vao HASHTABLE (vd LOF World RPG 'LNx'):
        function ADD takes integer h, integer ing, integer qty returns integer
            call SaveInteger(ht, key[h], 2*cnt[h],   ing)
            call SaveInteger(ht, key[h], 2*cnt[h]+1, qty)
            set cnt[h] = cnt[h] + 1
            return h
    Dieu kien chat (tranh nham ham xu ly list/ClosetItem...): ca 2 tham so ing/qty duoc luu NGUYEN VAN
    (gia tri SaveInteger = dung ten tham so), key cua ca 2 lenh co [h], co bo dem cnt[h]=cnt[h]+1,
    return h la lenh return duy nhat, khong co loop/if."""
    h, a, b = ps[0][1], ps[1][1], ps[2][1]
    rets = [l for l in body if l == "return" or l.startswith("return ") or l.startswith("return(")]
    if rets != ["return %s" % h]:
        return False
    if any(l == "loop" or l.startswith("if ") or l.startswith("if(") for l in body):
        return False
    idx = re.compile(r"\[\s*\(?\s*%s\s*\)?\s*\]" % re.escape(h))
    stored = set()
    for l in body:
        m = _SAVE_INT.match(l)
        if not m:
            continue
        args, _ = split_args(m.group(1) + ")")
        if len(args) != 4:
            continue
        v = _strip_parens(args[3])
        if v in (a, b) and (idx.search(args[1]) or idx.search(args[2])):
            stored.add(v)
    if stored != {a, b}:
        return False
    inc = re.compile(r"^set\s+(\w+)\s*\[\s*%s\s*\]\s*=\s*\(?\s*(\w+)\s*\[\s*%s\s*\]\s*\+\s*1\s*\)?$"
                     % (re.escape(h), re.escape(h)))
    return any((lambda m: m and m.group(1) == m.group(2))(inc.match(l)) for l in body)


def _registry_fns(sc):
    """-> (reg_fns {name}, add_fns {name})"""
    reg, add = set(), set()
    for n in sc.order:
        _st, params, ret, lines = sc.F[n]
        if ret != "integer":
            continue
        ps = _params(params)
        body = [l.strip() for l in lines if l.strip()]
        sets = {m.group(1) for l in body for m in [_SET_ARR.match(l)] if m}
        if len(ps) == 3 and all(t == "integer" for t, _ in ps):
            if ps[1][1] in sets and ps[2][1] in sets and ("return %s" % ps[0][1]) in body:
                add.add(n)
            elif _hash_adder(ps, body):
                add.add(n)
        elif len(ps) == 1 and ps[0][0] == "integer" and ps[0][1] in sets:
            reg.add(n)
    # ham boc: takes integer X ... = REG(X) ... return
    for _ in range(2):
        for n in sc.order:
            _st, params, ret, lines = sc.F[n]
            ps = _params(params)
            if n in reg or ret != "integer" or len(ps) != 1 or ps[0][0] != "integer":
                continue
            txt = "\n".join(lines)
            if any(re.search(r"\b%s\(\s*%s\s*\)" % (r, ps[0][1]), txt) for r in reg):
                reg.add(n)
    return reg, add


def registry_recipes(sc, names, min_calls=5):
    """Cong thuc dang ky kieu builder. -> list dict cung dang voi jass_recipes()."""
    reg, add = _registry_fns(sc)
    if not reg or not add:
        return []
    consts = {}
    for m in _GLOBAL_CONST.finditer(sc.text[:4000000] if len(sc.text) > 4000000 else sc.text):
        consts[m.group(1)] = m.group(2)

    def tok_id(t):
        t = (t or "").strip()
        return lit_id(t) or (lit_id(consts[t]) if t in consts else None)

    def tok_int(t):
        t = (t or "").strip()
        if t in consts:
            t = consts[t].strip()
        try:
            if t[:1] == "$":                      # v8.3: so hex JASS ($2, $0A) - vJASS toi uu hay dung
                return int(t[1:], 16)
            if t[:2].lower() == "0x":
                return int(t[2:], 16)
            return int(t)
        except ValueError:
            return None

    call_re = re.compile(r"^(\w+)\((.*)$", re.S)

    def parse(expr, env):
        """-> [result_id, [(ing, qty)], reg_fn] hoac None"""
        expr = unparen(expr.strip()) if expr.strip().startswith("(") else expr.strip()
        if expr in env:
            return env[expr]
        m = call_re.match(expr)
        if not m:
            return None
        f, (args, rest) = m.group(1), split_args(m.group(2))
        if rest.strip():
            return None
        if f in reg and len(args) == 1:
            rid = tok_id(args[0])
            return [rid or "?" + args[0].strip()[:24], [], f] if rid or args[0].strip() else None
        if f in add and len(args) == 3:
            inner = parse(args[0], env)
            if inner is None:
                return None
            iid, q = tok_id(args[1]), tok_int(args[2])
            inner[1].append((iid or "?" + args[1].strip()[:24], q if q is not None else 1))
            return inner
        return None

    recs, uses = [], 0
    for n in sc.order:
        start, _p, _r, lines = sc.F[n]
        if not any(f + "(" in "\n".join(lines) for f in add):
            continue
        env, built = {}, []
        for k, raw in enumerate(lines):
            l = raw.strip()
            m = re.match(r"^(?:local\s+integer\s+|set\s+)(\w+)\s*=\s*(.+)$", l)
            if m:
                r = parse(m.group(2), env)
                if r is not None:
                    if r not in built:
                        built.append((r, start + 1 + k))
                    env[m.group(1)] = r
                continue
            m = re.match(r"^call\s+(.+)$", l)
            if m:
                r = parse(m.group(1), env)
                if r is not None and not any(r is b for b, _ in built):
                    built.append((r, start + 1 + k))
        for r, line in built:
            rid, ings, rf = r
            if not ings or rid.startswith("?"):
                continue
            uses += 1
            ing = collections.Counter()
            for i, q in ings:
                ing[i] += q
            dyn = any(i.startswith("?") for i in ing)
            recs.append(dict(fn=n, line=line, events=[], results={rid: 1}, ingredients=dict(ing), needs={},
                             other_conds=[], via=[rf], in_else=False, in_loop=False, ev="",
                             cat="table", conf="low" if dyn else "high", reg_fn=rf))
    if uses < min_calls:
        return []
    # ham dang ky co chuoi "Recipe"/"recipe" -> chac chan; neu khong -> medium
    sure = any(re.search(r"recipe|craft|combine|material", "\n".join(sc.F[f][3]), re.I) for f in reg | add)
    if not sure:
        for r in recs:
            if r["conf"] == "high":
                r["conf"] = "medium"
    return recs


# ------------------------------------------------------------------ v4.24: bang cong thuc dang ky kieu "them nguyen lieu" (void)
# Map Masin RPG Newborn (W3x2lni da rut gon ten): 295 cong thuc nam trong 1 ham khoi tao, dang ky bang
#   ud(ket_qua, nguyen_lieu)            -- void, luu hashtable: SaveInteger(H,KEY(ket_qua),0,n) + SaveInteger(H,KEY(ket_qua),n,nguyen_lieu)
#   ue/uf/ug/uh/ui(ket_qua, n1..nk)     -- ham boc void: chi gom 'call ud(ket_qua, ni)'
# Khac mau REG/ADD o tren (ham integer, co handle + so luong) nen _registry_fns() tra rong. Nhan dang theo HINH DANG ham, khong theo ten.
# Nguyen lieu lap lai = so luong. Chi nhan khi ket qua/nguyen lieu la ID item that cua map (tranh nham bang roi / kho hang / danh sach unit).
_APPEND_SAVE = re.compile(r"^call\s+SaveInteger\(\s*(\w+)\s*,\s*(.+)\s*,\s*([^,]+?)\s*,\s*(\w+)\s*\)$")


def _append_registry_fns(sc):
    """-> (add {name: (param_ket_qua, param_nguyen_lieu)}, wrappers {name: so_nguyen_lieu}). Ca hai rong neu khong co mau nay."""
    cached = getattr(sc, "_append_reg", None)
    if cached is not None:
        return cached
    add, wr = {}, {}
    for n in sc.order:
        _st, params, ret, lines = sc.F[n]
        ps = _params(params)
        if ret != "nothing" or len(ps) != 2 or any(t != "integer" for t, _ in ps):
            continue
        R, I = ps[0][1], ps[1][1]
        body = [l.strip() for l in lines if l.strip()]
        by_key = collections.defaultdict(list)
        for l in body:
            m = _APPEND_SAVE.match(l)
            if m:
                by_key[(m.group(1), m.group(2).strip())].append((m.group(3).strip(), m.group(4)))
        for (_h, key), sl in by_key.items():
            cnt = [c for i, c in sl if i == "0"]       # SaveInteger(H,KEY,0,n): o 0 = bo dem
            if cnt and any(i == cnt[0] and c == I for i, c in sl) and re.search(r"\b%s\b" % re.escape(R), key):
                add[n] = (R, I)                          # ... va SaveInteger(H,KEY,n,nguyen_lieu): them vao cuoi danh sach
                break
    if add:
        for _ in range(2):                               # ham boc co the boc ham boc
            for n in sc.order:
                if n in add or n in wr:
                    continue
                _st, params, ret, lines = sc.F[n]
                ps = _params(params)
                if ret != "nothing" or len(ps) < 3 or any(t != "integer" for t, _ in ps):
                    continue
                body = [l.strip() for l in lines if l.strip()]
                cs = [re.fullmatch(r"call\s+(\w+)\(\s*(\w+)\s*,\s*(\w+)\s*\)", l) for l in body]
                if cs and all(cs) and all(m.group(1) in add or m.group(1) in wr for m in cs) \
                        and all(m.group(2) == ps[0][1] for m in cs) and [m.group(3) for m in cs] == [p[1] for p in ps[1:]]:
                    wr[n] = len(ps) - 1
    sc._append_reg = (add, wr)
    return add, wr


def append_registry_recipes(sc, names, min_calls=5):
    """Cong thuc dang ky kieu void 'them nguyen lieu' (xem chu thich tren). -> list dict cung dang voi registry_recipes()."""
    add, wr = _append_registry_fns(sc)
    if not add:
        return []
    fns = set(add) | set(wr)
    call_re = re.compile(r"^call\s+(\w+)\((.*)\)\s*$")
    acc = collections.OrderedDict()
    where = {}
    ncalls = 0
    for n in sc.order:
        if n in fns:
            continue
        start, _p, _r, lines = sc.F[n]
        for k, raw in enumerate(lines):
            m = call_re.match(raw.strip())
            if not m or m.group(1) not in fns:
                continue
            args, rest = split_args(m.group(2))
            if rest.strip() or len(args) < 2:
                continue
            rid, ids = lit_id(args[0]), [lit_id(a) for a in args[1:]]
            if not rid or not all(ids):                  # tham so la bien (vd 'call ud(aL,aI[Gb])'): bo qua, khong doan
                continue
            if len(args) - 1 != (wr.get(m.group(1)) or 1):
                continue
            ncalls += 1
            e = acc.setdefault(rid, collections.Counter())
            where.setdefault(rid, (n, start + 1 + k, m.group(1)))
            for i in ids:
                e[i] += 1                                # nguyen lieu lap lai -> so luong
    if ncalls < min_calls or len(acc) < min_calls:
        return []
    if names:                                            # chong rac: bang roi / kho hang / danh sach unit cung dung mau nay
        ids_all = [r for r in acc] + [i for e in acc.values() for i in e]
        ratio = sum(1 for i in ids_all if i in names) / float(len(ids_all))
        if ratio < 0.5:
            return []
        acc = collections.OrderedDict((r, e) for r, e in acc.items()
                                      if r in names and sum(1 for i in e if i in names) * 2 >= len(e) and r not in e)
        if len(acc) < min_calls:
            return []
    else:
        ratio = 1.0
    conf = "high" if (ratio >= 0.9 and len(acc) >= 10) else "medium"
    recs = []
    for rid, ing in acc.items():
        fn, line, rf = where[rid]
        recs.append(dict(fn=fn, line=line, events=[], results={rid: 1}, ingredients=dict(ing), needs={}, other_conds=[],
                         via=[rf], in_else=False, in_loop=False, ev="", cat="table", conf=conf, reg_fn=rf))
    return recs


_CSV_RECIPE = re.compile(r'^"([A-Za-z0-9!]{4}),(\d+)((?:,[A-Za-z0-9!]{4},\d+)+)"$')


# ------------------------------------------------------------------ v8.9: RecipeSYS theo HINH DANG ham (khong theo ten)
# function X takes integer i1..i6, integer result, ... : than ghi i1..i6 vao o mang lien tiep A[base..base+5]
# va 'result' vao mang khac B[..] (vd s__recipe_create Thien Kiem; ban doi ten 'fw' Kiem The).
# Moi loi goi X('a','b',0,0,0,0,'r',...) -> cong thuc: nguyen lieu = rawcode khac 0, ket qua = tham so thu 7.
_SIG_SET = re.compile(r"^set\s+(\w+)\s*\[(.+)\]\s*=\s*(\w+)\s*$")


def recipe_sig_fns(sc):
    """-> {ten_ham: True} cac ham co chu ky integer x6 + integer ket qua va than ghi mang nhu tren."""
    out = set()
    for n in sc.order:
        _st, params, _ret, lines = sc.F[n]
        ps = _params(params)
        if len(ps) < 7 or any(t != "integer" for t, _ in ps[:7]):
            continue
        ing = [v for _, v in ps[:6]]
        res = ps[6][1]
        arr_of, idx_of, res_arr = {}, {}, None
        for raw in lines:
            m = _SIG_SET.match(raw.strip())
            if not m:
                continue
            arr, idx, val = m.group(1), re.sub(r"\s+", "", m.group(2)), m.group(3)
            if val in ing and val not in arr_of:
                arr_of[val], idx_of[val] = arr, idx
            elif val == res and res_arr is None:
                res_arr = arr
        if len(arr_of) != 6 or len(set(arr_of.values())) != 1 or not res_arr or res_arr in arr_of.values():
            continue
        base = idx_of[ing[0]]
        ok = all(idx_of[ing[k]] in (base + "+%d" % k, "%d" % k if base == "0" else None) for k in range(1, 6))
        if not ok:          # chi so lien tiep dang hang so: 0..5 / n..n+5
            try:
                nums = [int(idx_of[v]) for v in ing]
                ok = nums == list(range(nums[0], nums[0] + 6))
            except ValueError:
                ok = False
        if ok:
            out.add(n)
    return out


def sig_recipes(sc, names, min_calls=2):
    fns = recipe_sig_fns(sc)
    if not fns:
        return []
    rx = re.compile(r"\b(" + "|".join(map(re.escape, sorted(fns, key=len, reverse=True))) + r")\s*\(")
    recs = []
    for n in sc.order:
        if n in fns:
            continue
        start, _p, _r, lines = sc.F[n]
        for k, raw in enumerate(lines):
            for m in rx.finditer(raw):
                if m.start() > 0 and (raw[m.start() - 1].isalnum() or raw[m.start() - 1] == "_"):
                    continue
                args, _rest = split_args(raw[m.end():])
                if len(args) < 7:
                    continue
                a = [unparen(x) for x in args[:7]]
                rid = lit_id(a[6])
                if not rid:
                    continue
                ing = collections.Counter()
                bad = False
                for x in a[:6]:
                    if x in ("0", "null"):
                        continue
                    i = lit_id(x)
                    if not i:
                        bad = True
                        break
                    ing[i] += 1
                if bad or not ing:
                    continue
                recs.append(dict(fn=n, line=start + 1 + k, events=[], results={rid: 1}, ingredients=dict(ing), needs={},
                                 other_conds=[], via=[m.group(1)], in_else=False, in_loop=False, ev="",
                                 cat="table", conf="high", reg_fn=m.group(1)))
    return recs if len(recs) >= min_calls else []


# ------------------------------------------------------------------ v8.9: death-trigger theo BIEN unit
_DT_CREATE = re.compile(r"^set\s+(\w+)\s*=\s*(?:CreateUnit|CreateUnitAtLoc|BlzCreateUnitWithSkin)\(\s*[^,]+,\s*('.{4}'|\$[0-9A-Fa-f]+|\d{9,10})")
_DT_SET = re.compile(r"^set\s+(\w+)\s*=")
_DT_REG = re.compile(r"^call\s+TriggerRegisterUnitEvent\(\s*(\w+)\s*,\s*(\w+)\s*,\s*EVENT_UNIT_DEATH\s*\)")
_DT_ACT = re.compile(r"^call\s+TriggerAddAction\(\s*(\w+)\s*,\s*function\s+(\w+)\s*\)")


def unit_death_actions(sc, uvars=None, unit_names=None):
    """-> {ham_action: [uid]}: set u=CreateUnit(p,'XXXX',..) ; TriggerRegisterUnitEvent(t,u,EVENT_UNIT_DEATH) ;
    TriggerAddAction(t,function F) (truoc khi t bi CreateTrigger lai). Quet tuan tu trong tung ham."""
    out = collections.defaultdict(list)
    for n in sc.order:
        uvar, pend = {}, {}
        for raw in sc.F[n][3]:
            t = raw.strip()
            m = _DT_CREATE.match(t)
            if m:
                uvar[m.group(1)] = id_of(m.group(2), unit_names) if unit_names else lit_id(m.group(2))
                continue
            m = _DT_SET.match(t)
            if m:
                v = m.group(1)
                uvar.pop(v, None)
                pend.pop(v, None)          # t bi gan lai (CreateTrigger / khac) -> bo
                continue
            m = _DT_REG.match(t)
            if m:
                u = uvar.get(m.group(2)) or (uvars or {}).get(m.group(2))
                if u:
                    pend.setdefault(m.group(1), [])
                    if u not in pend[m.group(1)]:
                        pend[m.group(1)].append(u)
                continue
            m = _DT_ACT.match(t)
            if m and pend.get(m.group(1)):
                for u in pend[m.group(1)]:
                    if u and u not in out[m.group(2)]:
                        out[m.group(2)].append(u)
    return dict(out)


def csv_recipes(sc, names, min_calls=5, min_known=0.8):
    """v4.19: recipe table registered as CSV strings, e.g. IS9RPG:
    call F('I00C',"!W08,0,I00C,1,!W07,1,I00F,20")  ->  result !W08 (2nd field = flag) from I00C×1 + !W07×1 + I00F×20.
    Groups by called function; needs >= min_calls such strings and >= min_known of the ids being map items.
    -> list dict cung dang voi registry_recipes() (cat 'table')."""
    call_re = re.compile(r"^call\s+(\w+)\((.*)\)\s*$")
    groups = collections.defaultdict(list)
    for n in sc.order:
        start, _p, _r, lines = sc.F[n]
        for k, raw in enumerate(lines):
            l = raw.strip()
            if '",' not in l and ',"' not in l and '"' not in l:
                continue
            m = call_re.match(l)
            if not m:
                continue
            args, rest = split_args(m.group(2) + ")")
            if rest.strip() not in ("", ")"):
                continue
            for a in args:
                mm = _CSV_RECIPE.match(a.strip())
                if not mm:
                    continue
                toks = mm.group(3).split(",")[1:]
                ings = [(toks[i], int(toks[i + 1])) for i in range(0, len(toks) - 1, 2)]
                groups[m.group(1)].append((n, start + 1 + k, mm.group(1), ings))
    recs = []
    seen = set()
    for f, rows in groups.items():
        if len(rows) < min_calls:
            continue
        ids = [r[2] for r in rows] + [i for r in rows for i, _q in r[3]]
        known = sum(1 for i in ids if i in names)
        if not ids or known < min_known * len(ids):
            continue
        body = "\n".join(sc.F[f][3]) if f in sc.F else ""
        sure = bool(re.search(r"recipe|craft|combine|formula|合成|配方", body, re.I))
        for fn, line, rid, ings in rows:
            ing = collections.Counter()
            for i, q in ings:
                ing[i if i in names else "?" + i] += max(1, q)
            sig = (rid, tuple(sorted(ing.items())))
            if sig in seen:
                continue
            seen.add(sig)
            allk = rid in names and not any(i.startswith("?") for i in ing)
            recs.append(dict(fn=fn, line=line, events=[], results={rid: 1}, ingredients=dict(ing), needs={},
                             other_conds=[], via=[f], in_else=False, in_loop=False, ev="",
                             cat="table", conf=("high" if sure else "medium") if allk else "low", reg_fn=f))
    return recs


_LIFE_RX = re.compile(r"R2I\(\s*(?:GetItemLifeBJ|GetWidgetLife)\(")
_LIFE_ARR_SET = re.compile(r"^\s*set\s+(udg_\w+)\[\s*(\d+)\s*\]\s*=\s*'([A-Za-z0-9!_]{4})'\s*$")
_CREATE_ARR = re.compile(r"\b(?:CreateItem|CreateItemLoc|UnitAddItemById|UnitAddItemToSlotById)\s*\(\s*(?:[^,()]*(?:\([^()]*\))?[^,()]*,\s*)?(udg_\w+)\[")


def _close_paren(s, i):
    """i = index just after an opening '(' -> index of its matching ')' (or -1)."""
    d = 1
    while i < len(s):
        c = s[i]
        if c == "(":
            d += 1
        elif c == ")":
            d -= 1
            if d == 0:
                return i
        i += 1
    return -1


def _life_plus1(line):
    """True if the line holds R2I(GetItemLifeBJ(x)) + 1 (item hit points used as an index, next entry)."""
    for m in _LIFE_RX.finditer(line):
        j = _close_paren(line, line.index("(", m.start()) + 1)
        if j < 0:
            continue
        if re.match(r"\s*\+\s*1(?![\d.])", line[j + 1:]):
            return True
    return False


def item_stats(res):
    """{item id: {'hp': float, 'level': int}} from Units\\ItemData.slk, overlaid by war3map.w3t ihtp / ilev."""
    out = {}
    try:
        import wc3_lists
        for iid, d in wc3_lists.slk_rows(res.files or [], ["ItemData.slk"]).items():
            e = out.setdefault(iid, {})
            for k, col in (("hp", "HP"), ("level", "Level")):
                try:
                    e[k] = float(str(d.get(col)).strip())
                except (TypeError, ValueError):
                    pass
    except Exception:  # noqa: BLE001
        pass
    parsed = (getattr(res, "objects", None) or {}).get("w3t") or {}
    for grp in ("original", "custom"):
        for o in parsed.get(grp) or []:
            iid = (o.get("new_id") or o.get("old_id")) if grp == "custom" else o.get("old_id")
            if not iid:
                continue
            e = out.setdefault(iid, dict(out.get(o.get("old_id"), {})))
            for m in o.get("modifications") or []:
                k = {"ihtp": "hp", "ilev": "level"}.get(m.get("id"))
                if k:
                    try:
                        e[k] = float(m.get("value"))
                    except (TypeError, ValueError):
                        pass
    return out


def life_index_upgrades(sc, names, stats, min_entries=20, min_match=0.8):
    """v4.21: upgrade chain indexed by item hit points, e.g. 梦境神域3 升级装备:
         set k = R2I(GetItemLifeBJ(it)) + 1 ; RemoveItem(it) ; CreateItem(udg_Item[k], ...)
    where every item's HP equals its own index in a constant array udg_Item[1..N] (set udg_Item[n]='I0xx').
    Safeguards: the CreateItem index must come from the HP+1 value (direct, via a saved hashtable key or a
    variable), the function must remove an item, the array needs >= min_entries constant entries of which
    >= min_match have HP == index, and a step n -> n+1 is only taken when both items match and the item level
    rises (so the last tier of one family never 'upgrades' into the next family).
    -> list dict cung dang voi registry_recipes() (cat 'upgrade')."""
    arrays = collections.defaultdict(dict)
    for l in sc.lines:
        if "set udg_" not in l:
            continue
        m = _LIFE_ARR_SET.match(l)
        if m:
            arrays[m.group(1)].setdefault(int(m.group(2)), m.group(3))
    if not arrays:
        return []
    good = {}
    for arr, ent in arrays.items():
        if len(ent) < min_entries:
            continue
        hits = [k for k, iid in ent.items()
                if iid in names and stats.get(iid, {}).get("hp") is not None and abs(stats[iid]["hp"] - k) < 1e-6]
        if len(hits) >= min_entries and len(hits) >= min_match * len(ent):
            good[arr] = set(hits)
    if not good:
        return []
    found = collections.OrderedDict()      # (arr) -> list of (fn, line, cost)
    for n in sc.order:
        start, _p, _r, lines = sc.F[n]
        body = "\n".join(lines)
        if "GetItemLifeBJ" not in body and "GetWidgetLife" not in body:
            continue
        if not re.search(r"\b(?:RemoveItem|UnitRemoveItem\w*)\s*\(", body):
            continue
        keys, vars_, direct = set(), set(), False
        for l in lines:
            if not _life_plus1(l):
                continue
            ls = l.strip()
            m = re.match(r"call\s+SaveInteger\((.*)$", ls)
            if m:
                args, _rest = split_args(m.group(1))
                if len(args) >= 4:
                    keys.add(re.sub(r"\s+", "", args[2]))
                continue
            m = re.match(r"set\s+(\w+)\s*=", ls)
            if m:
                vars_.add(m.group(1))
                continue
            direct = True
        if not keys and not vars_ and not direct:
            continue
        for k, l in enumerate(lines):
            for m in _CREATE_ARR.finditer(l):
                arr = m.group(1)
                if arr not in good:
                    continue
                # index may hold nested [] (LoadInteger(...)) – take up to the bracket that balances
                depth, q = 1, m.end()
                while q < len(l) and depth:
                    if l[q] == "[":
                        depth += 1
                    elif l[q] == "]":
                        depth -= 1
                    q += 1
                idx = l[m.end():q - 1]
                ok = (_life_plus1(idx)
                      or any(re.search(r"\b%s\b" % re.escape(v), idx) for v in vars_)
                      or ("LoadInteger" in idx and any(kk in re.sub(r"\s+", "", idx) for kk in keys)))
                if not ok:
                    continue
                cost = None
                for res_name in ("LUMBER", "GOLD"):
                    if "PLAYER_STATE_RESOURCE_" + res_name in body:
                        mm = re.search(r"\(\s*(\d+)\s*\*\s*R2I\(\s*Pow\(\s*2(?:\.0*)?\s*,", body)
                        per = None
                        if mm and "GetItemLevel" in body:
                            per = ("pow2", int(mm.group(1)))
                        cost = (res_name.lower(), per)
                        break
                found.setdefault(arr, []).append((n, start + 1 + k, cost))
    recs = []
    seen = set()
    for arr, fns in found.items():
        ent, hits = arrays[arr], good[arr]
        fns = sorted(fns, key=lambda t: (t[2] is None or t[2][1] is None, t[1]))
        fn, line, cost = fns[0]
        alt = sorted({f for f, _l, _c in fns[1:] if f != fn})
        for k in sorted(hits):
            if k + 1 not in hits:
                continue
            a, b = ent[k], ent[k + 1]
            la, lb = stats.get(a, {}).get("level"), stats.get(b, {}).get("level")
            if la is None or lb is None or not lb > la or a == b:
                continue
            if (a, b) in seen:
                continue
            seen.add((a, b))
            req, other = {}, []
            if cost:
                if cost[1] and cost[1][0] == "pow2":
                    req[cost[0]] = int(cost[1][1] * 2 ** (int(la) - 1))
                else:
                    other.append("tốn %s" % ("gỗ" if cost[0] == "lumber" else "vàng"))
            if alt:
                other.append("cũng nâng được qua: %s" % ", ".join(alt[:4]))
            recs.append(dict(fn=fn, line=line, events=[], results={b: 1}, ingredients={a: 1}, needs={},
                             other_conds=other, via=[fn], in_else=False, in_loop=False, ev="",
                             cat="upgrade", conf="high", reg_fn=fn, req=req,
                             mech="Nâng cấp theo chuỗi (máu item = số thứ tự trong %s)" % arr))
    return recs


def _num(expr):
    """'100*1.' / '2.5' / '60' -> float | None (chi so + - * /)"""
    e = (expr or "").strip()
    if not re.fullmatch(r"[\d.\s*/+\-()]+", e) or not re.search(r"\d", e):
        return None
    try:
        return float(eval(re.sub(r"(\d)\.(?!\d)", r"\1.0", e), {"__builtins__": {}}, {}))  # noqa: S307 - chi so
    except Exception:  # noqa: BLE001
        return None


_CHAR_LIT = re.compile(r"'([^'\\])'")
_HEX_LIT = re.compile(r"\$([0-9A-Fa-f]{1,8})\b|\b0x([0-9A-Fa-f]{1,8})\b")


def _num_ex(expr):
    """v8.8: nhu _num nhung hieu them hang JASS do trinh toi uu sinh ra: ky tu 'd' (=100), $F / 0x0F (=15), ngoac (( ))."""
    e = unparen(expr or "")
    if not e:
        return None
    e = _CHAR_LIT.sub(lambda m: str(ord(m.group(1))), e)
    e = _HEX_LIT.sub(lambda m: str(int(m.group(1) or m.group(2), 16)), e)
    return _num(e)


def _lit_arg(tok):
    """v8.8: rawcode trong ngoac thua: ('I009') / (('I009')) / ($49303039) -> 'I009'."""
    return lit_id(unparen(tok or ""))


_GCONST_RE = re.compile(r"^\s*(?:constant\s+)?integer\s+(\w+)\s*=\s*(\S+)\s*$")


def global_id_consts(sc):
    """v8.8: hang/bien toan cuc gan rawcode trong globals: 'constant integer dL=$6E303359' -> {'dL': 'n03Y'}
    (trinh toi uu/vJass doi 'n03Y' thanh ten hang -> FQL(dL,2,0,..) / if Ec==dL)."""
    cache = getattr(sc, "_gid_consts", None)
    if cache is not None:
        return cache
    out, inside = {}, False
    for l in sc.lines:
        t = l.strip()
        if t == "globals":
            inside = True
            continue
        if t == "endglobals":
            inside = False
            continue
        if inside:
            m = _GCONST_RE.match(t)
            if m:
                v = lit_id(unparen(m.group(2)))
                if v:
                    out[m.group(1)] = v
    try:
        sc._gid_consts = out
    except Exception:  # noqa: BLE001
        pass
    return out


def registry_drops(sc, unit_names, item_ids, min_calls=10):
    """v4.8: bang roi dang ky kieu The World RPG:
         call BEGIN('n005',0,15)          <- unit id (bat dau bang roi cua quai)
         call ADDDROP(pg,'I009',100*1.)   <- (bang, item, % roi)
    -> {item: [(unit, pct)]}. Nhan theo hinh dang: ham co arg dau la unit id, theo sau la cac lenh (x, item, so).
    v8.8 (LOF World RPG / ban TWRPG qua trinh toi uu khac):
      - doi so boc ngoac thua + hang ky tu/hex: lDx(vq,('I009'),(('d')*1.)) = ADDDROP(pg,'I009',100.)
      - ham 'dung chung bang' (vd FQM('otau',0) ngay sau bang cua 'oshm'): ham bat dau KHONG BAO GIO co lenh roi
        di kem o moi lan goi + luon dung ngay sau 1 bang co roi -> unit do dung chung bang roi cua unit truoc."""
    call = re.compile(r"^call (\w+)\((.*)\)\s*$")
    gconst = global_id_consts(sc)

    def _lit_arg(tok):
        t = unparen(tok or "")
        return lit_id(t) or gconst.get(t)

    cand = collections.Counter()
    seqs = []
    starts = []                      # (fn_start, unit, table_owner_truoc, co_lenh_roi_sau)
    starter_fns = collections.Counter()  # ham bat dau bang (arg dau la unit id) -> goi voi arg bien (FQL(dL,..)) = bang khac
    for n in sc.order:
        for raw in sc.F[n][3]:
            m = call.match(raw.strip())
            if m:
                args, rest = split_args(m.group(2) + ")")
                if args and len(args) <= 5 and _lit_arg(args[0]) in unit_names:
                    starter_fns[m.group(1)] += 1
    starter_fns = {f for f, c in starter_fns.items() if c >= 3}
    for n in sc.order:
        cur, seq = None, []
        prev_owner, cur_has = None, False
        for raw in sc.F[n][3]:
            m = call.match(raw.strip())
            if not m:
                continue
            args, rest = split_args(m.group(2) + ")")
            if not args:
                continue
            a0 = _lit_arg(args[0])
            if a0 and a0 in unit_names and len(args) <= 5:
                if cur is not None:
                    starts[-1][3] = cur_has
                    if cur_has:
                        prev_owner = cur
                starts.append([m.group(1), a0, prev_owner, False])
                cur, cur_has = a0, False
                continue
            if m.group(1) in starter_fns and len(args) <= 5:       # bang cua unit khong doc duoc (bien) -> dong bang
                if cur is not None:
                    starts[-1][3] = cur_has
                    if cur_has:
                        prev_owner = cur
                cur, cur_has = None, False
                continue
            if cur and len(args) == 3:
                iid = _lit_arg(args[1])
                pct = _num_ex(args[2])
                if iid in item_ids and pct is not None and 0 < pct <= 100:
                    seq.append((m.group(1), cur, iid, pct))
                    cur_has = True
        if cur is not None and starts:
            starts[-1][3] = cur_has
        if seq:
            seqs += seq
            cand.update(f for f, *_ in seq)
    good = {f for f, c in cand.items() if c >= min_calls}
    out = collections.defaultdict(list)
    table = collections.defaultdict(list)
    for f, u, i, p in seqs:
        if f in good:
            out[i].append((u, p))
            table[u].append((i, p))
    # ham 'dung chung bang': moi lan goi deu khong co lenh roi va (>=80%) dung ngay sau 1 bang co roi
    by_fn = collections.defaultdict(list)
    for f, u, owner, has in starts:
        by_fn[f].append((u, owner, has))
    for f, lst in by_fn.items():
        if len(lst) < 2 or any(has for _, _, has in lst):
            continue
        linked = [(u, o) for u, o, _ in lst if o and o in table]
        if len(linked) < 0.8 * len(lst):
            continue
        for u, o in linked:
            if u == o:
                continue
            for i, p in table[o]:
                if (u, p) not in out[i]:
                    out[i].append((u, p))
    return out


_DEATH_EV = re.compile(r"UNIT_DEATH\b")
_GGU_RE = re.compile(r"\bgg_unit_([A-Za-z0-9]{4})_\d+\b")
_ANY_ARR_SET = re.compile(r"^set\s+(\w+)\[\s*(\d+)\s*\]\s*=\s*(\S+)\s*$")
_UVAR_SET = re.compile(r"^set\s+(\w+(?:\[\s*\d+\s*\])?)\s*=\s*(.+?)\s*$")
_CREATE_U = re.compile(r"\bCreate(?:N?Units?\w*|UnitAtLoc\w*)\((.*)$")
_RND_IDX = re.compile(r"^(\w+)\[\s*GetRandomInt\(\s*(\d+)\s*,\s*(\d+)\s*\)\s*\]$")
_FIX_IDX = re.compile(r"^(\w+)\[\s*(\d+)\s*\]$")
_DEATH_ALIAS = re.compile(r"^\s*(?:local\s+unit\s+|set\s+)(\w+)\s*=\s*(?:GetTriggerUnit|GetDyingUnit)\(\)\s*$")
_REG_LINE = re.compile(r"TriggerRegister\w*\((\w+(?:\[[^\]]*\])?)\s*,(.*)$")


def global_item_arrays(sc, item_ids):
    """v8.8: bang item toan cuc kieu GUI: set udg_ItemDrop_Type[316]='I0AB' (chi lay o gan dung 1 rawcode item)."""
    cache = getattr(sc, "_g_item_arr", None)
    if cache is not None:
        return cache
    vals, bad = {}, set()
    for n in sc.order:
        for l in sc.F[n][3]:
            m = _ANY_ARR_SET.match(l.strip())
            if not m:
                continue
            k = (m.group(1), int(m.group(2)))
            v = id_of(unparen(m.group(3)), item_ids)
            if v is None:
                if "GetItemTypeId(null)" not in m.group(3):
                    bad.add(k)
                continue
            if v is None or v not in item_ids or (k in vals and vals[k] != v):
                bad.add(k)
            else:
                vals[k] = v
    out = {k: v for k, v in vals.items() if k not in bad}
    try:
        sc._g_item_arr = out
    except Exception:  # noqa: BLE001
        pass
    return out


def _unit_type_of(expr, unit_names, gconst=None):
    """rawcode unit tu doi so CreateUnit/CreateNUnitsAtLoc: doi so dau tien la rawcode unit."""
    args, _ = split_args(expr)
    for a in args:
        t = unparen(a)
        v = id_of(t, unit_names) or (gconst or {}).get(t)
        if v and v in unit_names:
            return v
    return None


def unit_var_types(sc, unit_names):
    """v8.8: bien unit -> rawcode: set udg_Boss=gg_unit_n00A_0012 / =CreateUnit(p,'n00A',..) /
    CreateNUnitsAtLoc(1,'n00A',..) + set udg_Bosses[3]=GetLastCreatedUnit(). Chi giu bien luon nhan dung 1 loai."""
    cache = getattr(sc, "_uvar_types", None)
    if cache is not None:
        return cache
    gconst = global_id_consts(sc)
    vals, bad = {}, set()
    for n in sc.order:
        last = None
        for l in sc.F[n][3]:
            t = l.strip()
            mc = _CREATE_U.search(t)
            if mc:
                last = _unit_type_of(mc.group(1), unit_names, gconst)
            m = _UVAR_SET.match(t)
            if not m:
                continue
            k, v = re.sub(r"\s+", "", m.group(1)), m.group(2).strip()
            g = _GGU_RE.fullmatch(v)
            if g:
                typ = g.group(1)
            elif re.fullmatch(r"GetLastCreatedUnit\(\)|bj_lastCreatedUnit", v):
                typ = last
            elif re.match(r"(?:Blz)?CreateUnit\w*\(", v):
                typ = _unit_type_of(v[v.index("(") + 1:], unit_names, gconst)
            else:
                continue
            if typ is None or (k in vals and vals[k] != typ):
                bad.add(k)
            else:
                vals[k] = typ
    out = {k: v for k, v in vals.items() if k not in bad}
    try:
        sc._uvar_types = out
    except Exception:  # noqa: BLE001
        pass
    return out


def playable_hero_types(sc, unit_names):
    """v8.8: loai hero nguoi choi chon: rawcode nam trong mang ma phan tu mang duoc dung lam loai unit khi tao unit
    cho nguoi choi (vd CreateNUnitsAtLoc(1,XK[i],GetTriggerPlayer(),..)). Hero chet (Trig_Revive_Hero) co the tao item
    nhung khong phai Boss/quai roi do -> death_drops bo qua."""
    cache = getattr(sc, "_playable_heroes", None)
    if cache is not None:
        return cache
    gconst = global_id_consts(sc)
    arr = collections.defaultdict(set)
    for n in sc.order:
        for l in sc.F[n][3]:
            m = _ANY_ARR_SET.match(l.strip())
            if m:
                t = unparen(m.group(3))
                v = lit_id(t) or gconst.get(t)
                if v and v in unit_names:
                    arr[m.group(1)].add(v)
    out = set()
    if arr:
        for n in sc.order:
            for l in sc.F[n][3]:
                m = _CREATE_U.search(l.strip())
                if not m:
                    continue
                args, _ = split_args(m.group(1))
                if len(args) < 2 or not any("GetTriggerPlayer()" in a for a in args):
                    continue
                for a in args:
                    mm = re.match(r"^\s*(\w+)\s*\[", a)
                    if mm and mm.group(1) in arr:
                        out |= arr[mm.group(1)]
    try:
        sc._playable_heroes = out
    except Exception:  # noqa: BLE001
        pass
    return out


def death_drops(sc, unit_names, item_ids, max_range=80, max_group=12, max_ctx=40, max_wrap_ctx=16):
    """v8.8: roi do qua trigger chet kieu GUI / JASS thuong (Ragnarok, Daemonic Sword, TWRPG doi cu ...):
         E: TriggerRegisterAnyUnitEventBJ(t, EVENT_PLAYER_UNIT_DEATH) | TriggerRegisterUnitEvent(t, gg_unit_n00A_0012, EVENT_UNIT_DEATH)
         C: GetUnitTypeId(GetTriggerUnit()|GetDyingUnit()|u)=='n00A'  /  GetTriggerUnit()==udg_Boss[3] (bien -> loai)
         A: CreateItemLoc('I0BM', ..) | UnitAddItemByIdSwapped(udg_ItemDrop_Type[GetRandomInt(316,319)], ..)
    -> {item: [unit]}: loai unit o khoi if gan nhat (hoac dieu kien trigger) = quai/Boss roi mon do."""
    gconst = global_id_consts(sc)
    uvars = unit_var_types(sc, unit_names)
    garr = global_item_arrays(sc, item_ids)
    idtok = r"('.{4}'|\$[0-9A-Fa-f]{8}|\w+)"

    def dying_rx(alias):
        return r"(?:GetTriggerUnit\(\)|GetDyingUnit\(\)" + "".join(r"|\b" + re.escape(a) + r"\b" for a in alias) + ")"

    def ids_in(text, alias, depth=0, seen=None):
        seen = seen if seen is not None else set()
        d = dying_rx(alias)
        out = set()
        for rx in (r"GetUnitTypeId\(\s*" + d + r"\s*\)\s*==\s*" + idtok, idtok + r"\s*==\s*GetUnitTypeId\(\s*" + d + r"\s*\)"):
            for m in re.finditer(rx, text):
                v = id_of(m.group(1), unit_names) or gconst.get(m.group(1))
                if v and v in unit_names:
                    out.add(v)
        out |= {u for u in _arr_cond_units(sc, text, d) if u in unit_names}
        for m in re.finditer(r"HaveSavedInteger\(\s*(\w+)\s*,\s*\(*\s*(\w+)\s*\)*\s*,\s*GetUnitTypeId\(\s*" + d + r"\s*\)\s*\)", text):
            g = htg.get((m.group(1), m.group(2)), set())
            if len(g) <= max_group:        # nhom Boss nho; nhom quai thuong (hang chuc loai) -> bo, tranh nhieu
                out |= g
        for m in re.finditer(d + r"\s*==\s*(\w+(?:\[\s*\d+\s*\])?)|(\w+(?:\[\s*\d+\s*\])?)\s*==\s*" + d, text):
            k = re.sub(r"\s+", "", m.group(1) or m.group(2))
            g = _GGU_RE.fullmatch(k)
            if g and g.group(1) in unit_names:
                out.add(g.group(1))
            elif k in uvars:
                out.add(uvars[k])
        if depth < 3:
            for f in re.findall(r"\b(\w+)\(\)", text):
                if f in sc.F and f not in seen and not f.startswith(("Get", "Is")):
                    seen.add(f)
                    out |= ids_in("\n".join(sc.F[f][3]), _aliases(f), depth + 1, seen)
        return out

    def grant_ids(fn, args):
        a = None
        if fn in ("UnitAddItemByIdSwapped", "CreateItemLoc", "CreateItem", "UnitAddItemToSlotByIdSwapped"):
            a = args[0] if args else None
        elif fn in ("UnitAddItemById", "UnitAddItemToSlotById") and len(args) > 1:
            a = args[1]
        if a is None:
            return []
        return item_arg(a)

    def item_arg(a):
        a = re.sub(r"\s+", "", unparen(a))
        v = id_of(a, item_ids) or gconst.get(a)
        if v:
            return [v] if v in item_ids else []
        m = _RND_IDX.match(a)
        if m:
            lo, hi = int(m.group(2)), int(m.group(3))
            if 0 <= hi - lo <= max_range:
                return [garr[(m.group(1), i)] for i in range(lo, hi + 1) if (m.group(1), i) in garr]
            return []
        m = _FIX_IDX.match(a)
        if m and (m.group(1), int(m.group(2))) in garr:
            return [garr[(m.group(1), int(m.group(2)))]]
        return []

    acache = {}

    def _aliases(f):
        if f not in acache:
            acache[f] = tuple(m.group(1) for l in sc.F[f][3] for m in [_DEATH_ALIAS.match(l)] if m)
        return acache[f]

    heroes = playable_hero_types(sc, unit_names)
    out = collections.defaultdict(set)
    htg = ht_unit_groups(sc, unit_names)
    wraps = item_create_wrappers(sc)
    pools = item_pools(sc, item_ids)
    wrx = re.compile(r"\b(" + "|".join(map(re.escape, sorted(wraps, key=len, reverse=True))) + r"|PlaceRandomItem)\s*\(") if wraps or pools else None

    def wrap_ids(t):
        res = []
        for m in wrx.finditer(t):
            if m.start() > 0 and (t[m.start() - 1].isalnum() or t[m.start() - 1] == "_"):
                continue
            args, _ = split_args(t[m.end():])
            kind, k = wraps.get(m.group(1), ("pool", 0))
            if k >= len(args):
                continue
            if kind == "id":
                res += item_arg(args[k])
            else:
                res += pools.get(re.sub(r"\s+", "", unparen(args[k])), [])
        return res

    def walk(nodes, ctx, alias, depth, seen):
        for nd in nodes:
            if nd["k"] == "if":
                u = ids_in(nd["cond"], alias)
                walk(nd["then"] or [], u or ctx, alias, depth, seen)
                walk(nd["else"] or [], ctx, alias, depth, seen)
            elif nd["k"] == "loop":
                walk(nd["body"], ctx, alias, depth, seen)
            else:
                t = nd["text"]
                m = GRANT_FN.search(t)
                if m and ctx and len(ctx) <= max_ctx:
                    args, _ = split_args(t[m.end():])
                    for iid in grant_ids(m.group(1), args):
                        out[iid] |= set(ctx)
                if wrx is not None and ctx and len(ctx) <= max_wrap_ctx:   # v8.10: pool/wrapper cho ca nhom quai thuong -> bo
                    for iid in wrap_ids(t):
                        out[iid] |= set(ctx)
                if depth < 4:
                    for f in re.findall(r"function\s+(\w+)|\bcall\s+(\w+)\(\)", t):
                        f = f[0] or f[1]
                        if f in sc.F and f not in seen:
                            seen.add(f)
                            walk(sc.body(f), ctx, alias + _aliases(f), depth + 1, seen)

    dev = collections.defaultdict(list)          # trigger -> doi so dang ky su kien chet (ke ca Player(12) co ngoac)
    for n in sc.order:
        for l in sc.F[n][3]:
            if "TriggerRegister" in l and _DEATH_EV.search(l):
                m = _REG_LINE.search(l.strip())
                if m:
                    dev[m.group(1)].append(m.group(2))
    ncreate = collections.Counter(m.group(1) for l in sc.lines
                                  for m in [re.match(r"\s*set\s+(\w+(?:\[[^\]]*\])?)\s*=\s*CreateTrigger\(\)", l)] if m)
    dconds = set()            # v8.10: bien trigger dung lai -> chi lay dieu kien gan cung khoi co su kien chet
    for n in sc.order:
        blk = {}
        for l in sc.F[n][3] + ["<end>"]:
            m = re.match(r"\s*set\s+(\w+(?:\[[^\]]*\])?)\s*=\s*CreateTrigger\(\)", l)
            if m or l == "<end>":
                for T, (dth, cs) in list(blk.items()):
                    if (m is None or T == m.group(1)) and dth:
                        dconds |= {(T, c) for c in cs}
                if m:
                    blk[m.group(1)] = [False, []]
                continue
            m = re.match(r"\s*call\s+TriggerAddCondition\(\s*(\w+(?:\[[^\]]*\])?)\s*,\s*Condition\(\s*function\s+(\w+)", l)
            if m and m.group(1) in blk:
                blk[m.group(1)][1].append(m.group(2))
            elif "TriggerRegister" in l and _DEATH_EV.search(l):
                m = _REG_LINE.search(l.strip())
                if m and m.group(1) in blk:
                    blk[m.group(1)][0] = True
    for tname, t in sc.trig.items():
        evs = dev.get(tname)
        if not evs:
            continue
        base = set()
        for e in evs:
            for g in _GGU_RE.finditer(e or ""):
                if g.group(1) in unit_names:
                    base.add(g.group(1))
            ev = re.sub(r"\s+", "", (e or "").split(",")[0])
            if ev in uvars and ncreate.get(tname, 0) <= 1:     # bien trigger dung lai nhieu lan -> bo (tranh ghep nham)
                base.add(uvars[ev])
        for c in (t["conds"] if ncreate.get(tname, 0) <= 1 else [c for c in t["conds"] if (tname, c) in dconds]):
            if c in sc.F:
                base |= ids_in("\n".join(sc.F[c][3]), _aliases(c))
        for a in t["actions"]:
            if a in sc.F:
                walk(sc.body(a), base, _aliases(a), 0, {a})
    done = {a for t in sc.trig.values() for a in t["actions"]}
    for f, us in unit_death_actions(sc, uvars, unit_names).items():       # v8.10: trigger local + bien unit toan cuc
        if f in sc.F and f not in done:
            walk(sc.body(f), {u for u in us if u in unit_names}, _aliases(f), 0, {f})
    res = {}
    for k, v in out.items():
        v = sorted(set(v) - heroes)
        if v:
            res[k] = v
    return res


# ================================================================ v8.10: rawcode thap phan, bang tham so, mang song song, set+call
_DEC_RE = re.compile(r"-?\d{9,10}")


def dec_id(tok, valid):
    """v8.10: so nguyen thap phan 32-bit -> rawcode 4 ky tu (1227894832 -> 'I000'), CHI khi thuoc 'valid'."""
    tok = (tok or "").strip()
    if not valid or not _DEC_RE.fullmatch(tok):
        return None
    v = int(tok)
    if v < 0:
        v += 1 << 32
    if not 0x20202020 <= v <= 0x7E7E7E7E:
        return None
    b = v.to_bytes(4, "big")
    if not all(0x20 <= c <= 0x7E for c in b):
        return None
    s = b.decode("ascii")
    return s if s in valid else None


def id_of(tok, valid):
    """lit_id + so thap phan (chi chap nhan rawcode thuoc 'valid')."""
    v = lit_id(tok)
    if v is not None:
        return v if (valid is None or v in valid) else None
    return dec_id(tok, valid)


_CALL_LINE = re.compile(r"^\s*call\s+(\w+)\s*\((.*)\)\s*$")
_NUM_LIT = re.compile(r"-?(?:\d+\.?\d*|\.\d+)")


def _repeated_calls(sc, min_calls=5, min_args=3):
    """{ham: [(fn_goi, dong, [doi so])]} cho ham script duoc goi lap lai voi >= min_args doi so."""
    cache = getattr(sc, "_rep_calls", None)
    if cache is None:
        cache = collections.defaultdict(list)
        for n in sc.order:
            start = sc.F[n][0]
            for k, raw in enumerate(sc.F[n][3]):
                if "call " not in raw or "," not in raw:
                    continue
                m = _CALL_LINE.match(raw)
                if not m or m.group(1) not in sc.F:
                    continue
                args, _ = split_args(m.group(2) + ")")
                if len(args) >= 3:
                    cache[m.group(1)].append((n, start + 1 + k, [re.sub(r"\s+", "", unparen(a)) for a in args]))
        try:
            sc._rep_calls = cache
        except Exception:  # noqa: BLE001
            pass
    return {f: v for f, v in cache.items() if len(v) >= min_calls and len(v[0][2]) >= min_args}


def _zero(t):
    return t in ("0", "0.", "0.0", ".0", "null", "-1")


def plist_recipes(sc, names, unit_names, min_calls=5, min_args=8, min_ok=0.8):
    """v8.10 (kieu Gaias goD): call F(ket_qua, unit_tho|0, item_cong_thuc|0, ng1, sl1, ng2, sl2, ..., [ng_le ...]).
    Cap (nguyen lieu item, so luong 1..99) hoac (0,0); cuoi co the co nguyen lieu le (so luong 1)."""
    recs = []
    for f, calls in _repeated_calls(sc, min_calls, min_args).items():
        rows = []
        for n, line, a in calls:
            if len(a) < min_args:
                continue
            rid = id_of(a[0], names)
            if not rid:
                continue
            shop = id_of(a[1], unit_names)
            btn = id_of(a[2], names)
            if (not shop and a[1] != "0") or (not btn and a[2] != "0"):
                continue
            ing, i, ok, singles = collections.Counter(), 3, True, False
            while i < len(a):
                x = a[i]
                y = a[i + 1] if i + 1 < len(a) else None
                xi = id_of(x, names)
                if not singles and y is not None and xi and re.fullmatch(r"\d{1,2}", y) and 1 <= int(y) <= 99:
                    ing[xi] += int(y)
                    i += 2
                elif not singles and y is not None and x == "0" and y == "0":
                    i += 2
                elif xi:
                    singles = True
                    ing[xi] += 1
                    i += 1
                elif x == "0":
                    singles = True
                    i += 1
                else:
                    ok = False
                    break
            if not ok or not ing or rid in ing:
                continue
            rows.append((n, line, rid, shop, btn, dict(ing)))
        if len(rows) < min_calls or len(rows) < min_ok * len(calls):
            continue
        for n, line, rid, shop, btn, ing in rows:
            req = {}
            if shop:
                req["shop"] = shop
            if btn:
                req["button"] = btn
            recs.append(dict(fn=n, line=line, events=[], results={rid: 1}, ingredients=ing, needs={}, other_conds=[],
                             via=[f], in_else=False, in_loop=False, ev="", cat="table", conf="high", reg_fn=f, req=req))
    return recs


def plist_drops(sc, unit_names, item_ids, min_calls=5, min_ok=0.8):
    """v8.10 (kieu Gaias eQI): call F(unit, ti_le1, item1, ti_le2, item2, ...) (hoac item, ti_le) -> {item: [(unit, pct)]}."""
    out = collections.defaultdict(list)
    for f, calls in _repeated_calls(sc, min_calls, 3).items():
        best = None
        for order in ("pi", "ip"):
            rows = []
            for _n, _l, a in calls:
                u = id_of(a[0], unit_names)
                if not u or len(a) % 2 == 0:
                    continue
                got, ok = [], True
                for j in range(1, len(a) - 1, 2):
                    p, it = (a[j], a[j + 1]) if order == "pi" else (a[j + 1], a[j])
                    if _zero(p) and _zero(it):
                        continue
                    iid = id_of(it, item_ids)
                    if not iid or not _NUM_LIT.fullmatch(p):
                        ok = False
                        break
                    pv = float(p)
                    if pv <= 0:
                        continue
                    if pv > 100:
                        ok = False
                        break
                    got.append((iid, pv))
                if ok and got:
                    rows.append((u, got))
            if len(rows) >= min_calls and len(rows) >= min_ok * len(calls) and (best is None or len(rows) > len(best)):
                best = rows
        for u, got in best or []:
            for iid, pv in got:
                if (u, pv) not in out[iid]:
                    out[iid].append((u, pv))
    return dict(out)


_ARR_LIT_SET = re.compile(r"^set\s+(\w+)\[\s*(\d+)\s*\]\s*=\s*\(*\s*('.{4}'|\$[0-9A-Fa-f]{8}|\d{9,10})\s*\)*\s*$")


def parallel_array_recipes(sc, names, min_shared=10):
    """v8.10: mang song song cung chi so: R[i]=ket qua (co CreateItem(R[..]) / UnitAddItemById(u,R[..])),
    A[i], B[i].. = nguyen lieu (>= 2 mang, >= min_shared chi so chung, duoc doc trong ham tao item)."""
    arrs, bad = collections.defaultdict(dict), set()
    where = {}
    for n in sc.order:
        start = sc.F[n][0]
        for k, raw in enumerate(sc.F[n][3]):
            m = _ARR_LIT_SET.match(raw.strip())
            if not m:
                continue
            a, i = m.group(1), int(m.group(2))
            v = id_of(m.group(3), names)
            if v is None or (i in arrs[a] and arrs[a][i] != v):
                bad.add((a, i))
                continue
            arrs[a][i] = v
            where.setdefault(a, start + 1 + k)
    for a, i in bad:
        arrs[a].pop(i, None)
    arrs = {a: d for a, d in arrs.items() if len(d) >= min_shared}
    if len(arrs) < 3:
        return []
    rx = re.compile(r"\b(?:CreateItem(?:Loc)?|UnitAddItemByIdSwapped)\(\s*(\w+)\[\s*(\w+)\s*\]|\bUnitAddItem(?:ToSlot)?ById\(\s*[^,]+,\s*(\w+)\[\s*(\w+)\s*\]")
    recs = []
    for n in sc.order:
        body = "\n".join(sc.F[n][3])
        for m in rx.finditer(body):
            R, ix = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
            if R not in arrs or re.fullmatch(r"\d+|bj_forLoop\w*", ix):
                continue
            # nguyen lieu phai duoc DOC cung bien chi so voi mang ket qua (vd set tmp[0]=A[idx]) trong ham tao item
            reads = set(re.findall(r"\b(\w+)\[\s*" + re.escape(ix) + r"\s*\]", re.sub(r"(?m)^\s*set\s+\w+\[[^\]]*\]\s*=", "=", body)))
            ings = [A for A in arrs if A != R and A in reads
                    and len(set(arrs[A]) & set(arrs[R])) >= min_shared
                    and len(set(arrs[A]) & set(arrs[R])) >= 0.5 * len(arrs[A])]
            if len(ings) < 2:
                continue
            made = []
            for i, rid in sorted(arrs[R].items()):
                ing = collections.Counter(arrs[A][i] for A in ings if i in arrs[A])
                ing.pop(rid, None)
                if ing:
                    made.append(dict(fn=n, line=where.get(R, sc.F[n][0] + 1), events=[], results={rid: 1}, ingredients=dict(ing),
                                     needs={}, other_conds=[], via=[R] + ings, in_else=False, in_loop=False, ev="",
                                     cat="table", conf="medium", reg_fn="%s[]" % R))
            if len(made) >= min_shared:
                recs += made
                arrs.pop(R, None)          # moi mang ket qua chi lay 1 lan
    return recs


_SET_ANY = re.compile(r"^set\s+(\w+)\s*(?:\[\s*(\d+)\s*\])?\s*=\s*(.*?)\s*$")
_CALL0 = re.compile(r"^call\s+(\w+)\s*\(\s*\)\s*$")


def setcall_recipes(sc, names, min_calls=5, min_ok=0.8):
    """v8.10 (kieu Twilight's Eve): set ING[1..n]=item ; set RES=item ; [set KEY=item] ; call REG()  (REG 0 tham so).
    Chi dung cac lenh 'set' ngay truoc moi 'call REG()' (block lien tiep sau lan goi truoc)."""
    blocks = collections.defaultdict(list)
    for n in sc.order:
        start = sc.F[n][0]
        cur = []
        for k, raw in enumerate(sc.F[n][3]):
            t = raw.strip()
            m = _SET_ANY.match(t)
            if m:
                cur.append((m.group(1), m.group(2), unparen(m.group(3))))
                continue
            m = _CALL0.match(t)
            if m and m.group(1) in sc.F and not _params(sc.F[m.group(1)][1]) and cur:
                blocks[m.group(1)].append((n, start + 1 + k, cur))
            cur = []
    recs = []
    for reg, bl in blocks.items():
        if len(bl) < min_calls:
            continue
        arr_cnt, sca_cnt = collections.Counter(), collections.Counter()
        for _n, _l, cur in bl:
            seen_a, seen_s = set(), set()
            for v, idx, val in cur:
                if id_of(val, names):
                    (seen_a if idx is not None else seen_s).add(v)
            arr_cnt.update(seen_a)
            sca_cnt.update(seen_s)
        need = min_ok * len(bl)
        A = [v for v, c in arr_cnt.items() if c >= need]
        S = [v for v, c in sca_cnt.items() if c >= need]
        if len(A) != 1 or not 1 <= len(S) <= 2:
            continue
        A = A[0]
        rows = []
        for n, line, cur in bl:
            ing, sc_v = collections.Counter(), {}
            for v, idx, val in cur:
                iid = id_of(val, names)
                if v == A and idx is not None and iid:
                    ing[iid] += 1
                elif v in S and idx is None and iid:
                    sc_v[v] = iid
            if ing and len(sc_v) == len(S):
                rows.append((n, line, dict(ing), sc_v))
        if len(rows) < min_calls or len(rows) < need:
            continue
        all_ing = {i for r in rows for i in r[2]}
        if len(S) == 2:                    # bien ket qua = bien co gia tri tung lam nguyen lieu nhieu hon (chuoi nang cap)
            ov = {s: sum(1 for r in rows if r[3][s] in all_ing) for s in S}
            res_v = max(S, key=lambda s: (ov[s], -S.index(s)))
            key_v = next(s for s in S if s != res_v)
        else:
            res_v, key_v = S[0], None
        if len({r[3][res_v] for r in rows}) < 0.5 * len(rows):
            continue
        for n, line, ing, sc_v in rows:
            rid = sc_v[res_v]
            if rid in ing:
                continue
            req = {"button": sc_v[key_v]} if key_v and sc_v.get(key_v) and sc_v[key_v] not in ing else {}
            recs.append(dict(fn=n, line=line, events=[], results={rid: 1}, ingredients=ing, needs={}, other_conds=[],
                             via=[reg], in_else=False, in_loop=False, ev="", cat="table", conf="high", reg_fn=reg, req=req))
    return recs


def item_create_wrappers(sc, max_lines=60):
    """v8.10: ham boc 1 lenh tao item: F(integer id, ..) -> CreateItem(id,..) | F(itempool p, ..) -> PlaceRandomItem(p,..).
    -> {ten_ham: ('id'|'pool', vi_tri_tham_so)}."""
    cache = getattr(sc, "_item_wrappers", None)
    if cache is not None:
        return cache
    out = {}
    for n in sc.order:
        _s, params, _r, lines = sc.F[n]
        if len(lines) > max_lines:
            continue
        ps = _params(params)
        if not ps:
            continue
        body = "\n".join(lines)
        for k, (t, v) in enumerate(ps):
            if t == "integer" and re.search(r"\b(?:CreateItem(?:Loc)?|UnitAddItemByIdSwapped)\(\s*" + re.escape(v) + r"\s*[,)]", body):
                out[n] = ("id", k)
                break
            if t == "itempool" and re.search(r"\bPlaceRandomItem\(\s*" + re.escape(v) + r"\s*,", body):
                out[n] = ("pool", k)
                break
    try:
        sc._item_wrappers = out
    except Exception:  # noqa: BLE001
        pass
    return out


def item_pools(sc, item_ids):
    """v8.10: ItemPoolAddItemType(pool, item, w) -> {bien_pool: [item]}."""
    out = collections.defaultdict(list)
    for l in sc.lines:
        if "ItemPoolAddItemType" not in l:
            continue
        for m in re.finditer(r"\bItemPoolAddItemType\(\s*(\w+(?:\[\s*\d+\s*\])?)\s*,\s*\(*\s*([^,()\s]+)\s*\)*\s*,", l):
            iid = id_of(m.group(2), item_ids)
            k = re.sub(r"\s+", "", m.group(1))
            if iid and iid not in out[k]:
                out[k].append(iid)
    return dict(out)


def ht_unit_groups(sc, unit_names):
    """v8.10: SaveInteger(ht, nhom, unit_id, ..) -> {(ht, nhom): {unit}} (nhom quai dung HaveSavedInteger(ht,nhom,GetUnitTypeId(u)))."""
    out = collections.defaultdict(set)
    for l in sc.lines:
        if "SaveInteger" not in l and "SaveBoolean" not in l:
            continue
        for m in re.finditer(r"\bSave(?:Integer|Boolean)\(\s*(\w+)\s*,\s*\(*\s*(\w+)\s*\)*\s*,\s*\(*\s*([^,()\s]+)\s*\)*\s*,", l):
            u = id_of(m.group(3), unit_names)
            if u:
                out[(m.group(1), m.group(2))].add(u)
    return dict(out)


def _evidence(sc, line, before=3, after=1):
    a = max(0, line - 1 - before)
    return "\n".join(l.strip() for l in sc.lines[a:line + after] if l.strip())[:400]


# ================================================================================================ tooltip (KVCT)
RECIPE_MARK = re.compile(r"(?:Công thức|Cong thuc|Nguyên liệu ghép|Ghép từ|Recipe|Combine|Requires|Ingredients)\s*:", re.I)
LEVEL_RE = re.compile(r"^(?:Cấp|Level|Lv)\s*[:.]?\s*(\d+)", re.I | re.M)
REQ_RE = re.compile(r"(?:yêu cầu|requires?)\s+([^:\n]+):\s*([^\n]+)", re.I)
QTY_RE = re.compile(r"^(?:(\d+)\s*[x×]\s*(.+)|(.+?)\s*[x×]\s*(\d+))$", re.I)
GENERIC_RE = re.compile(r"^(.+?)\s+\[?\s*cấp\s*(\d+)\s*\]?$", re.I)




# ================================================================ v8.12: drop gan tren unit dat san (WE) + war3mapUnits.doo

_WE_CREATE = re.compile(r"^\s*set\s+(\w+)\s*=\s*(CreateUnit|CreateUnitAtLoc|BlzCreateUnitWithSkin|CreateUnitAtLocSaveLast)\s*\((.*)\)\s*$")
_WE_TCREATE = re.compile(r"^\s*set\s+(\w+)\s*=\s*CreateTrigger\s*\(")
_WE_REG = re.compile(r"^\s*call\s+TriggerRegisterUnitEvent\s*\(\s*(\w+)\s*,\s*([^,]+?)\s*,\s*EVENT_UNIT_DEATH\s*\)")
_WE_ADD = re.compile(r"^\s*call\s+TriggerAddAction\s*\(\s*(\w+)\s*,\s*function\s+(\w+)\s*\)")
_WE_GGUNIT = re.compile(r"^gg_unit_(.{4})_\d+$")
_RD_ADD = re.compile(r"\bRandomDistAddItem\s*\(")
_DROP_CALL = re.compile(r"\b(UnitDropItem\w*|CreateItem(?:Loc)?|WidgetDropItem)\s*\(")


def _we_item_token(tok, item_ids):
    tok = (tok or "").strip()
    if tok in ("-1", "0"):
        return None
    v = id_of(tok, item_ids)
    if v and v in item_ids:
        return v
    return None


def _we_unit_token(tok, unit_names):
    tok = (tok or "").strip()
    m = _WE_GGUNIT.match(tok)
    if m:
        return m.group(1)
    v = id_of(tok, unit_names)
    if v and (not unit_names or v in unit_names):
        return v
    return None


def _drop_fn_items(sc, fn, item_ids, depth=0, seen=None):
    """Item roi trong ham action chet kieu World Editor (RandomDistAddItem / UnitDropItem / CreateItem)."""
    if fn not in sc.F or depth > 2:
        return []
    seen = seen if seen is not None else set()
    if fn in seen:
        return []
    seen.add(fn)
    out = []
    body = sc.F[fn][3]
    text = "\n".join(body)
    we_style = "RandomDistAddItem" in text or "bj_lastDyingWidget" in text or fn.endswith("_DropItems")
    for l in body:
        s = l.strip()
        if s.startswith("//"):
            continue
        for m in _RD_ADD.finditer(s):
            args, _ = split_args(s[m.end():])
            if args:
                it = _we_item_token(args[0], item_ids)
                if it:
                    out.append(it)
        if we_style:
            for m in _DROP_CALL.finditer(s):
                args, _ = split_args(s[m.end():])
                if not args:
                    continue
                cand = args[0]
                if m.group(1).startswith("UnitDropItem") and len(args) >= 2:
                    cand = args[1]
                it = _we_item_token(cand, item_ids)
                if it:
                    out.append(it)
            m = re.match(r"^call\s+(\w+)\s*\(", s)
            if m and m.group(1) in sc.F and m.group(1) != fn and "DropItem" in m.group(1):
                out.extend(_drop_fn_items(sc, m.group(1), item_ids, depth + 1, seen))
    return list(dict.fromkeys(out))


def we_unit_death_drops(sc, unit_names, item_ids):
    """v8.12: unit dat san (CreateUnit / gg_unit_*) duoc gan EVENT_UNIT_DEATH -> ham chua RandomDistAddItem.
    -> {item_id: [unit_id]}"""
    drop_fns = {}
    for fn in sc.order:
        its = _drop_fn_items(sc, fn, item_ids)
        if its:
            drop_fns[fn] = its
    if not drop_fns:
        return {}
    heroes = set()
    try:
        heroes = set(playable_hero_types(sc, unit_names) or ())
    except Exception:  # noqa: BLE001
        heroes = set()
    out = collections.defaultdict(list)
    var_type = {}
    trig_units = collections.defaultdict(list)
    for raw in sc.lines:
        l = raw.strip()
        m = _WE_CREATE.match(raw)
        if m:
            args, _ = split_args(m.group(3))
            if len(args) >= 2:
                ut = _we_unit_token(args[1], unit_names)
                if ut:
                    var_type[m.group(1)] = ut
                else:
                    var_type.pop(m.group(1), None)
            continue
        m = _WE_TCREATE.match(raw)
        if m:
            trig_units[m.group(1)] = []
            continue
        m = _WE_REG.match(raw)
        if m:
            uv = m.group(2).strip()
            ut = var_type.get(uv) or _we_unit_token(uv, unit_names)
            if ut:
                trig_units[m.group(1)].append(ut)
            continue
        m = _WE_ADD.match(raw)
        if m and m.group(2) in drop_fns:
            for ut in trig_units.get(m.group(1), []):
                if ut in heroes:
                    continue
                if unit_names and ut not in unit_names:
                    continue
                for it in drop_fns[m.group(2)]:
                    if ut not in out[it]:
                        out[it].append(ut)
    return dict(out)


def _doo_parse_units(d, skin):
    import struct
    if not d or d[:4] != b"W3do" or len(d) < 16:
        raise ValueError("magic")
    ver, sub, n = struct.unpack_from("<iii", d, 4)
    if n < 0 or n > 200000:
        raise ValueError("count")
    o = 16
    units = []

    def i32():
        nonlocal o
        v = struct.unpack_from("<i", d, o)[0]
        o += 4
        return v

    for _ in range(n):
        uid = d[o:o + 4].decode("latin1")
        o += 4
        o += 32  # variation, x, y, z, angle, scale x3
        if skin:
            o += 4
        o += 1 + 4 + 2 + 4 + 4  # flags, player, unused, hp, mana
        tbl = -1
        if sub >= 11:
            tbl = i32()
        ns = i32()
        if not 0 <= ns <= 64:
            raise ValueError("sets")
        sets = []
        for _s in range(ns):
            k = i32()
            if not 0 <= k <= 128:
                raise ValueError("set size")
            st = []
            for _k in range(k):
                iid = d[o:o + 4].decode("latin1")
                ch = struct.unpack_from("<i", d, o + 4)[0]
                o += 8
                st.append((iid, ch))
            sets.append(st)
        o += 12  # gold, acquisition, level
        if sub >= 11:
            o += 12  # hero str/agi/int
        ni = i32()
        if not 0 <= ni <= 16:
            raise ValueError("inventory")
        o += ni * 8
        na = i32()
        if not 0 <= na <= 128:
            raise ValueError("abilities")
        o += na * 12
        flag = i32()
        if flag == 0:
            if ver < 8:
                o += 3  # RoC: level, item class, ?
        elif flag == 1:
            o += 8
        elif flag == 2:
            k = i32()
            if not 0 <= k <= 128:
                raise ValueError("random")
            o += k * 8
        else:
            raise ValueError("random flag")
        if sub >= 11:
            o += 4  # truong them cua ban subversion 11
        o += 12  # custom color, waygate, creation number
        if o > len(d):
            raise ValueError("truncated")
        units.append(dict(id=uid, item_table=tbl, sets=sets))
    if not 0 <= len(d) - o <= 4:
        raise ValueError("leftover %d" % (len(d) - o))
    return dict(ver=ver, sub=sub, units=units)


def parse_units_doo(d):
    """Doc war3mapUnits.doo (RoC/TFT v7/v8 sub 9, Reforged sub 11, co/khong skin id). None neu khong doc duoc het file."""
    best = None
    for skin in (False, True):
        try:
            p = _doo_parse_units(d, skin)
        except Exception:  # noqa: BLE001
            continue
        best = p
        break
    return best


def _w3i_item_tables(d):
    """Bang random item trong war3map.w3i -> {index: [item_id]}. Tra ve {} neu khong doc duoc."""
    import struct
    try:
        ver = struct.unpack_from("<I", d, 0)[0]
        o = 4
        if ver >= 28:
            o += 8
        def cstr():
            nonlocal o
            e = d.index(b"\x00", o)
            o = e + 1
        def i32():
            nonlocal o
            v = struct.unpack_from("<i", d, o)[0]
            o += 4
            return v
        for _ in range(4):
            cstr()
        o += 32  # camera bounds
        o += 16  # margins
        o += 8   # width height
        o += 4   # flags
        o += 1   # tileset
        o += 4   # campaign background
        if ver >= 25:
            cstr(); cstr(); cstr()
            o += 4
        cstr()   # loading text? 
        # This path is fragile; fall back to scanning below if it fails.
    except Exception:  # noqa: BLE001
        pass
    return {}


def _read_map_file(map_path, name):
    if not map_path or not os.path.isfile(map_path):
        return None
    try:
        import wc3_mpq as M
        arc = M.MPQArchive(map_path)
        return arc.read_file(name)
    except Exception:  # noqa: BLE001
        return None


def doo_unit_drops(map_path, unit_names, item_ids, heroes=None):
    """v8.12: drop set gan san tren unit trong war3mapUnits.doo -> {item_id: [unit_id]}."""
    d = _read_map_file(map_path, "war3mapUnits.doo")
    if not d:
        return {}
    p = parse_units_doo(d)
    if not p:
        return {}
    heroes = set(heroes or ())
    tables = {}
    if any(u["item_table"] >= 0 for u in p["units"]):
        w3i = _read_map_file(map_path, "war3map.w3i")
        if w3i:
            tables = _w3i_item_tables(w3i) or {}
    out = collections.defaultdict(list)
    for u in p["units"]:
        uid = u["id"]
        if uid in heroes or uid in ("sloc",):
            continue
        if unit_names and uid not in unit_names:
            continue
        items = []
        for st in u["sets"]:
            for iid, _ch in st:
                items.append(iid)
        if u["item_table"] >= 0:
            items.extend(tables.get(u["item_table"], []))
        for iid in items:
            if iid in item_ids and uid not in out[iid]:
                out[iid].append(uid)
    return dict(out)


# ================================================================ v8.11: bang roi nhieu lop (chi so item -> pool/nhom -> trigger chet Boss / loai quai -> bang unit)
_L_SET_CALL = re.compile(r"^set\s+(\w+)\s*\[(.*)\]\s*=\s*(\w+)\s*\((.*)\)\s*$")
_L_SET_REF = re.compile(r"^set\s+(\w+)\s*\[(.*)\]\s*=\s*(\w+)\s*\[(.*)\]\s*$")
_L_SET_VAR = re.compile(r"^set\s+(\w+)\s*=\s*(.+?)\s*$")
_L_GRP = re.compile(r"^\(\s*(.+?)\s*\)\s*\*\s*\(?\s*([^\s()]+)\s*\)?\s*\+\s*(.+)$")
_L_ALIAS = re.compile(r"^set\s+(\w+)\s*\[\s*(\w+)\s*\]\s*=\s*(\w+)\s*$")
_L_BIND = re.compile(r"^set\s+(\w+)\s*\[\s*(\w+)\s*\[\s*(.*?)\s*\]\s*\]\s*=\s*(\w+)\s*$")
_L_ADD = re.compile(r"TriggerAdd(?:Action|Condition)\(\s*(\w+)\s*,\s*(?:Condition\()?function\s+(\w+)\)")
_L_NEWTRIG = re.compile(r"^set\s+(\w+)\s*=\s*CreateTrigger\(\)")
_L_IDX1 = re.compile(r"^(\w+)\s*\[\s*(\w+)\s*\]$")


def _l_int(tok, env=None):
    tok = (tok or "").strip()
    v = _num_ex(tok)
    if v is None and env is not None and tok in env:
        return env[tok]
    if v is None:
        return None
    return int(v) if float(v).is_integer() else None


def _l_step_env(l, env):
    m = _L_SET_VAR.match(l)
    if not m:
        return
    var, v = m.group(1), m.group(2)
    mm = re.fullmatch(r"(\w+)\s*\+\s*1", v)
    if mm and mm.group(1) == var:
        env[var] = env.get(var, 0) + 1
        return
    iv = _l_int(v)
    if iv is not None:
        env[var] = iv
    else:
        env.pop(var, None)


def _layered_item_tables(sc, item_ids, min_regs=20):
    """mang chi so item: set ARR[k]=FN(...) voi dung 1 doi so la rawcode item (>= min_regs lan)."""
    regs = collections.Counter()
    for n in sc.order:
        for l in sc.F[n][3]:
            m = _L_SET_CALL.match(l.strip())
            if not m:
                continue
            args, _ = split_args(m.group(4) + ")")
            if len(args) < 2:
                continue
            ids = [x for x in (id_of(a, item_ids) for a in args) if x]
            if len(ids) == 1:
                regs[(m.group(1), m.group(3))] += 1
    out = collections.defaultdict(set)
    for (arr, fn), c in regs.items():
        if c >= min_regs:
            out[arr].add(fn)
    return out


def _layered_members(sc, item_ids, arr, fns):
    """-> pools {pool: set(item)}, groups {tbl: {g: set(item)}}.
    Thanh vien duoc ghi ngay sau khi dang ky item: set POOL[i]=ARR[k] / set TBL[(g)*W+i]=ARR[k];
    sao chep nhom: set TBL[(a)*W+i]=TBL[(b)*W+j]; pool lay tu nhom: set POOL[i]=TBL[(g)*W+j]."""
    env, cur = {}, None
    pools = collections.defaultdict(set)
    groups = collections.defaultdict(lambda: collections.defaultdict(set))
    for n in sc.order:
        for raw in sc.F[n][3]:
            l = raw.strip()
            m = _L_SET_CALL.match(l)
            if m and m.group(1) == arr and m.group(3) in fns:
                args, _ = split_args(m.group(4) + ")")
                ids = [x for x in (id_of(a, item_ids) for a in args) if x]
                cur = ids[0] if len(ids) == 1 else None
                continue
            m = _L_SET_REF.match(l)
            if m:
                dst, di, src, si = [x.strip() for x in m.groups()]
                if src == arr and cur and dst != arr:
                    g = _L_GRP.match(di)
                    if g:
                        gi = _l_int(g.group(1), env)
                        if gi is not None:
                            groups[dst][gi].add(cur)
                    else:
                        pools[dst].add(cur)
                    continue
                gs, gd = _L_GRP.match(si), _L_GRP.match(di)
                if src == dst and gs and gd and src in groups:
                    a, b = _l_int(gd.group(1), env), _l_int(gs.group(1), env)
                    if a is not None and b is not None and a != b:
                        groups[dst][a] |= set(groups[src][b])
                    continue
                if gs and not gd and src in groups:
                    b = _l_int(gs.group(1), env)
                    if b is not None:
                        pools[dst] |= set(groups[src][b])
                    continue
            _l_step_env(l, env)
    return pools, groups


def _layered_unit_tables(sc, unit_names, min_regs=20):
    regs = collections.Counter()
    for n in sc.order:
        for l in sc.F[n][3]:
            m = _L_SET_CALL.match(l.strip())
            if not m:
                continue
            args, _ = split_args(m.group(4) + ")")
            if len(args) >= 2 and id_of(args[0], unit_names):
                regs[(m.group(1), m.group(3))] += 1
    return {k: c for k, c in regs.items() if c >= min_regs}


def _layered_units(sc, unit_names, reg, fn):
    """-> serial {s: (unit, cat)}, binds [(serial, trigger_var, [actions luc gan])]."""
    serial, alias, binds = {}, {}, []
    trig_actions = collections.defaultdict(list)
    for n in sc.order:
        env = {}
        for raw in sc.F[n][3]:
            l = raw.strip()
            m = _L_NEWTRIG.match(l)
            if m:
                trig_actions[m.group(1)] = []
                continue
            m = _L_ADD.search(l)
            if m:
                trig_actions[m.group(1)].append(m.group(2))
                continue
            m = _L_ALIAS.match(l)
            if m and m.group(3) in env and m.group(2) in env:
                alias[(m.group(1), env[m.group(2)])] = env[m.group(3)]
                continue
            m = _L_SET_CALL.match(l)
            if m and m.group(1) == reg and m.group(3) == fn:
                args, _ = split_args(m.group(4) + ")")
                u = id_of(args[0], unit_names)
                idx = m.group(2).strip()
                s = env.get(idx) if idx in env else None
                if s is None:
                    mm = _L_IDX1.match(idx)
                    if mm:
                        s = alias.get((mm.group(1), env.get(mm.group(2))))
                    else:
                        s = _l_int(idx)
                cat = _l_int(args[1], env) if len(args) > 1 else None
                if s is not None and u:
                    serial[s] = (u, cat)
                continue
            m = _L_BIND.match(l)
            if m and m.group(2) == reg:
                inner = m.group(3).strip()
                s = env.get(inner) if inner in env else None
                if s is None:
                    mm = _L_IDX1.match(inner)
                    if mm:
                        s = alias.get((mm.group(1), _l_int(mm.group(2), env)))
                    else:
                        s = _l_int(inner)
                tv = m.group(4)
                if s is not None and trig_actions.get(tv):
                    binds.append((s, tv, list(trig_actions[tv])))
                continue
            _l_step_env(l, env)
    return serial, binds


def _layered_selectors(sc, groups):
    """ham chon nhom: local x = P*M ; doc TBL[(x)*W+..] va TBL[(x+c)*W+..] -> {fn: (tbl, param_idx, M, offsets)}"""
    sel = {}
    for n in sc.order:
        params = [p.strip().split()[-1] for p in sc.F[n][1].split(",") if p.strip() and p.strip() != "nothing"]
        if not params:
            continue
        lines = [l.strip() for l in sc.F[n][3]]
        for t in groups:
            mult = {}
            for l in lines:
                m = re.match(r"^(?:local\s+integer\s+|set\s+)(\w+)\s*=\s*(\w+)\s*\*\s*(\S+)\s*$", l)
                if m and m.group(2) in params:
                    mv = _l_int(m.group(3))
                    if mv:
                        mult[m.group(1)] = (params.index(m.group(2)), mv)
            if not mult:
                continue
            offs = collections.defaultdict(set)
            plus = {}
            for _pass in range(3):          # SRM=SQM+1 ; SSM=SRM+1 -> SSM = SQM+2
                for l in lines:
                    m = re.match(r"^(?:local\s+integer\s+|set\s+)(\w+)\s*=\s*(\w+)\s*\+\s*(\S+)\s*$", l)
                    if not m:
                        continue
                    c = _l_int(m.group(3))
                    if c is None:
                        continue
                    if m.group(2) in mult:
                        plus[m.group(1)] = (m.group(2), c)
                    elif m.group(2) in plus:
                        b, c0 = plus[m.group(2)]
                        plus[m.group(1)] = (b, c0 + c)
            for l in lines:
                for m in re.finditer(re.escape(t) + r"\s*\[\s*\(\s*(\w+)\s*\)\s*\*", l):
                    v = m.group(1)
                    if v in mult:
                        offs[v].add(0)
                    elif v in plus:
                        offs[plus[v][0]].add(plus[v][1])
            for base, os_ in offs.items():
                pidx, mv = mult[base]
                sel[n] = (t, pidx, mv, sorted(os_))
                break
            if n in sel:
                break
    return sel


def _layered_calls(sc):
    calls = collections.defaultdict(set)
    rx = re.compile(r"\b(\w+)\s*\(")
    for n in sc.order:
        for l in sc.F[n][3]:
            for m in rx.finditer(l):
                if m.group(1) in sc.F:
                    calls[n].add(m.group(1))
    return calls


def _layered_reach(calls, f, depth=3):
    seen, fr = {f}, [f]
    for _ in range(depth):
        nx = []
        for g in fr:
            for h in calls.get(g, ()):
                if h not in seen:
                    seen.add(h)
                    nx.append(h)
        fr = nx
    return seen


def _layered_selector_args(sc, sel):
    """{ham goi: set((selector, literal))} cho loi goi selector voi doi so hang."""
    out = collections.defaultdict(set)
    if not sel:
        return out
    rx = re.compile(r"\b(" + "|".join(map(re.escape, sel)) + r")\s*\((.*)\)\s*$")
    for n in sc.order:
        if n in sel:
            continue
        for l in sc.F[n][3]:
            m = rx.search(l.strip())
            if not m:
                continue
            args, _ = split_args(m.group(2) + ")")
            pidx = sel[m.group(1)][1]
            if len(args) > pidx:
                k = _l_int(args[pidx])
                if k is not None:
                    out[n].add((m.group(1), k))
    return out


def _layered_category_pools(sc, reg, pools, unit_names):
    """ham roi theo loai: nhanh if/elseif CAT[REG[..]] == N / >= A and <= B roi tao item tu POOL[random]
    -> {cat: set(pool)}"""
    out = collections.defaultdict(set)
    pool_rx = re.compile(r"\b(" + "|".join(map(re.escape, sorted(pools, key=len, reverse=True))) + r")\s*\[\s*GetRandomInt") if pools else None
    if not pool_rx:
        return out
    cat_rx = re.compile(r"(\w+)\s*\[\s*" + re.escape(reg) + r"\s*\[[^\]]*\]\s*\]\s*(==|>=|<=)\s*(\S+)")
    for n in sc.order:
        lines = [l.strip() for l in sc.F[n][3]]
        body = "\n".join(lines)
        if reg + "[" not in body or not pool_rx.search(body):
            continue
        cats = None
        for l in lines:
            if l.startswith(("if ", "elseif ")):
                found = cat_rx.findall(l)
                if found:
                    eqs = [_l_int(v) for _, op, v in found if op == "=="]
                    lo = [_l_int(v) for _, op, v in found if op == ">="]
                    hi = [_l_int(v) for _, op, v in found if op == "<="]
                    if eqs:
                        cats = {e for e in eqs if e is not None}
                    elif lo and hi and lo[0] is not None and hi[0] is not None and 0 <= hi[0] - lo[0] <= 8:
                        cats = set(range(lo[0], hi[0] + 1))
                    else:
                        cats = None
                elif l.startswith("elseif "):
                    cats = None
            elif l == "else":
                cats = None
            elif cats:
                for m in pool_rx.finditer(l):
                    for c in cats:
                        out[c].add(m.group(1))
    return out


def layered_drops(sc, unit_names, item_ids):
    """v8.11: bang roi nhieu lop kieu TKoK:
      - dang ky item: set B8[k]=FN(.., rawcode thap phan) ; pool set H8[i]=B8[k] ; nhom set TBL[(g)*W+i]=B8[k]
      - dang ky unit: set REG[s]=FN(unittype, loai, s) (+ bi danh set ALIAS[id]=s)
      - trigger chet Boss: set FIELD[REG[ALIAS[id]]]=trig ; action cua trig goi ham chon nhom SEL(k) doc TBL[(k*M+c)*W+..]
      - roi theo loai quai: if CAT[REG[..]]==N then ... POOL[GetRandomInt(..)]
    -> {item: [unit]}"""
    out = collections.defaultdict(list)
    itabs = _layered_item_tables(sc, item_ids)
    if not itabs:
        return out
    utabs = _layered_unit_tables(sc, unit_names)
    if not utabs:
        return out
    heroes = playable_hero_types(sc, unit_names)
    pools, groups = collections.defaultdict(set), collections.defaultdict(lambda: collections.defaultdict(set))
    for arr, fns in itabs.items():
        p, g = _layered_members(sc, item_ids, arr, fns)
        for k, v in p.items():
            pools[k] |= v
        for t, gg in g.items():
            for gi, v in gg.items():
                groups[t][gi] |= v
    pools = {k: v for k, v in pools.items() if v}
    groups = {k: v for k, v in groups.items() if v}
    if not pools and not groups:
        return out
    sel = _layered_selectors(sc, groups)
    sel_calls = _layered_selector_args(sc, sel)
    calls = _layered_calls(sc) if sel_calls else {}

    def add(item, unit):
        if unit and unit not in heroes and unit not in out[item]:
            out[item].append(unit)

    for (reg, fn) in utabs:
        serial, binds = _layered_units(sc, unit_names, reg, fn)
        if not serial:
            continue
        # Boss: trigger chet -> ham chon nhom
        for s, tv, acts in binds:
            u = serial.get(s, (None,))[0]
            if not u:
                continue
            for a in acts:
                for f in _layered_reach(calls, a) if calls else ():
                    for sname, k in sel_calls.get(f, ()):
                        t, _, mv, offs = sel[sname]
                        for c in offs:
                            for it in groups.get(t, {}).get(k * mv + c, ()):
                                add(it, u)
        # loai quai -> pool
        catp = _layered_category_pools(sc, reg, pools, unit_names)
        if catp:
            for s, (u, cat) in serial.items():
                for p in catp.get(cat, ()):
                    for it in pools.get(p, ()):
                        add(it, u)
    return out


# ================================================================ v8.14: boss chet nap pool item vao mang roi tao CreateItem(mang[ngau nhien])
_PD_SET = re.compile(r"^set\s+(\w+)\s*\[([^\]]+)\]\s*=\s*(.+)$")
_PD_CREATE = re.compile(r"\b(?:CreateItem\w*|UnitAddItemById\w*|CreateItemLoc)\s*\(\s*(\w+)\s*\[")
_PD_UT = re.compile(r"GetUnitTypeId\s*\(\s*(GetTriggerUnit\s*\(\s*\)|GetDyingUnit\s*\(\s*\))\s*\)\s*==\s*('[^']{4}'|\$[0-9A-Fa-f]+)")
_PD_UT2 = re.compile(r"('[^']{4}'|\$[0-9A-Fa-f]+)\s*==\s*GetUnitTypeId\s*\(\s*(GetTriggerUnit\s*\(\s*\)|GetDyingUnit\s*\(\s*\))\s*\)")
_PD_CALL = re.compile(r"\b(\w+)\s*\(")
_PD_FNREF = re.compile(r"\bfunction\s+(\w+)")


def _pd_lines(sc, fn):
    return [l.strip() for l in sc.F[fn][3]] if fn in sc.F else []


def _unit_type_arrays(sc):
    """v8.18: mang loai unit toan cuc: set arr[k]='nwwf' -> {arr: {k: rawcode}}; o bi gan 2 gia tri khac nhau thi bo."""
    cache = getattr(sc, "_ut_arr_cache", None)
    if cache is not None:
        return cache
    vals = collections.defaultdict(lambda: collections.defaultdict(set))
    for l in sc.lines:
        m = re.match(r"^\s*set\s+(\w+)\s*\[\s*(\d+|'[^']')\s*\]\s*=\s*(.+?)\s*$", l)
        if m:
            v = lit_id(m.group(3).strip())
            if v:
                k = m.group(2)
                k = int(k) if k.isdigit() else ord(k[1])
                vals[m.group(1)][k].add(v)
    out = {a: {k: next(iter(s)) for k, s in sorted(ent.items()) if len(s) == 1} for a, ent in vals.items()}
    try:
        sc._ut_arr_cache = out
    except Exception:  # noqa: BLE001
        pass
    return out


def _arr_cond_units(sc, text, dpat):
    """v8.18: GetUnitTypeId(<quai chet>) == arr[k] (hoac nguoc lai) -> loai unit tu mang hang so."""
    if "[" not in text or "GetUnitTypeId" not in text:
        return set()
    arrs = _unit_type_arrays(sc)
    ty = r"GetUnitTypeId\s*\(\s*" + dpat + r"\s*\)"
    ref = r"(\w+)\s*\[\s*(\d+|'[^']')\s*\]"
    out = set()
    for rx in (ty + r"\s*==\s*" + ref, ref + r"\s*==\s*" + ty):
        for m in re.finditer(rx, text):
            k = m.group(2)
            k = int(k) if k.isdigit() else ord(k[1])
            v = arrs.get(m.group(1), {}).get(k)
            if v:
                out.add(v)
    return out


def _pd_cond_units(sc, expr, depth=0, seen=None):
    """Loai unit chet ma bieu thuc dieu kien (hoac ham boolean duoc goi) kiem tra bang ==."""
    seen = seen if seen is not None else set()
    out = set()
    for m in _PD_UT.finditer(expr):
        v = lit_id(m.group(2))
        if v:
            out.add(v)
    for m in _PD_UT2.finditer(expr):
        v = lit_id(m.group(1))
        if v:
            out.add(v)
    out |= _arr_cond_units(sc, expr, r"(?:GetTriggerUnit\s*\(\s*\)|GetDyingUnit\s*\(\s*\))")
    if depth < 3:
        for m in _PD_CALL.finditer(expr):
            f = m.group(1)
            if f in sc.F and f not in seen and sc.F[f][2].strip() == "boolean":
                seen.add(f)
                for l in _pd_lines(sc, f):
                    if "GetUnitTypeId" in l or "()" in l:
                        out |= _pd_cond_units(sc, l, depth + 1, seen)
    return out


def _pd_scan(sc, fn, guard, item_ids, depth, state):
    """Duyet ham voi ngan xep nhanh if; ghi (mang, item, guard) va (ham goi, guard)."""
    if depth > 4 or (fn, tuple(sorted(guard))) in state["seen"]:
        return
    state["seen"].add((fn, tuple(sorted(guard))))
    stack = []
    for l in _pd_lines(sc, fn):
        if l.startswith("if"):
            g = _pd_cond_units(sc, l)
            stack.append(g if g and not re.match(r"^if\s*\(?\s*not\b", l) else None)
            continue
        if l.startswith("elseif"):
            if stack:
                g = _pd_cond_units(sc, l)
                stack[-1] = g if g and " not" not in l else None
            continue
        if l.startswith("else"):
            if stack:
                stack[-1] = None
            continue
        if l.startswith("endif"):
            if stack:
                stack.pop()
            continue
        cur = guard
        for g in reversed(stack):
            if g:
                cur = g
                break
        m = _PD_SET.match(l)
        if m:
            v = lit_id(unparen(m.group(3)))
            if v and v in item_ids:
                state["sets"].append((m.group(1), v, frozenset(cur)))
            continue
        for m in _PD_CREATE.finditer(l):
            state["reads"].add(m.group(1))
        refs = set(_PD_FNREF.findall(l))
        mc = re.match(r"call\s+(\w+)\s*\(", l)
        if mc:
            refs.add(mc.group(1))
        for f in refs:
            if f in sc.F and f != fn:
                _pd_scan(sc, f, cur, item_ids, depth + 1, state)


def pool_death_drops(sc, unit_names, item_ids):
    """v8.14: Boss chet -> nap danh sach item vao mang (set P[k]='Ixxx' ... set N=k) -> tao
    CreateItem(P[GetRandomInt(1,N)]) (truc tiep hoac trong ham callback ForForce/ForGroup).
    Trigger chet co the bat nhieu loai unit (vd cac dang bien hinh), nhung pool chi nam trong nhanh
    if kiem tra dung loai Boss -> gan pool cho loai unit cua nhanh do; khong co nhanh thi dung dieu kien trigger.
    -> {item: [unit]}"""
    out = collections.defaultdict(list)
    heroes = playable_hero_types(sc, unit_names)
    death_actions = []
    death_trigs = set()
    for n in sc.order:
        for l in sc.F[n][3]:
            if "TriggerRegister" in l and _DEATH_EV.search(l):
                m = _REG_LINE.search(l.strip())
                if m:
                    death_trigs.add(m.group(1))
    for tv, t in sc.trig.items():
        if tv not in death_trigs:
            continue
        units = set()
        for c in t["conds"]:
            units |= _pd_cond_units(sc, " ".join(_pd_lines(sc, c)))
        units = {u for u in units if u in unit_names and u not in heroes}
        if not units:
            continue
        for a in t["actions"]:
            death_actions.append((a, units))
    for act, units in death_actions:
        state = dict(seen=set(), sets=[], reads=set())
        _pd_scan(sc, act, frozenset(), item_ids, 0, state)
        if not state["reads"]:
            continue
        for arr, it, g in state["sets"]:
            if arr not in state["reads"]:
                continue
            us = [u for u in sorted(g) if u in units] if g else []
            if not us:
                us = sorted(units)
            for u in us:
                if u not in out[it]:
                    out[it].append(u)
    return out


# ================================================================ v8.14: mang toan cuc item + CreateItem(arr[GetRandomInt(lo, hi)]) trong trigger chet
_RP_READ = re.compile(r"\b(?:CreateItem\w*|UnitAddItemById\w*|BlzCreateItemWithSkin)\s*\(\s*(\w+)\s*\[\s*GetRandomInt\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)\s*\]")
_RP_SET = re.compile(r"^set\s+(\w+)\s*\[\s*(\d+)\s*\]\s*=\s*(.+)$")


def range_pool_drops(sc, unit_names, item_ids):
    """v8.14: mang item toan cuc kieu GUI (ham khoi tao: set arr[k]='Ixxx'), trigger chet cua Boss/quai
    (dieu kien co GetUnitTypeId(GetTriggerUnit()/GetDyingUnit())=='u') tao
    CreateItemLoc(arr[GetRandomInt(lo, hi)], ...) -> item arr[lo..hi] roi tu unit do.
    Trigger chet chung khong neu loai unit (vd roi theo level) bi bo qua vi khong co uid nguon.
    -> {item: [unit]}"""
    out = collections.defaultdict(list)
    table = collections.defaultdict(dict)
    for n in sc.order:
        for l in sc.F[n][3]:
            m = _RP_SET.match(l.strip())
            if m:
                v = lit_id(unparen(m.group(3)))
                if v and v in item_ids:
                    table[m.group(1)].setdefault(int(m.group(2)), v)
    if not table:
        return out
    heroes = playable_hero_types(sc, unit_names)
    death_trigs = set()
    for n in sc.order:
        for l in sc.F[n][3]:
            if "TriggerRegister" in l and _DEATH_EV.search(l):
                m = _REG_LINE.search(l.strip())
                if m:
                    death_trigs.add(m.group(1))
    for tv, t in sc.trig.items():
        if tv not in death_trigs:
            continue
        units = set()
        for c in t["conds"]:
            units |= _pd_cond_units(sc, " ".join(_pd_lines(sc, c)))
        units = {u for u in units if u in unit_names and u not in heroes}
        if not units:
            continue
        for a in t["actions"]:
            state = dict(seen=set(), sets=[], reads=set())
            _pd_scan(sc, a, frozenset(), item_ids, 0, state)
            reach = {f for f, _g in state["seen"]}
            reach.add(a)
            for f in reach:
                for l in _pd_lines(sc, f):
                    for m in _RP_READ.finditer(l):
                        arr, lo, hi = m.group(1), int(m.group(2)), int(m.group(3))
                        if arr not in table or hi < lo or hi - lo > 400:
                            continue
                        for k in range(lo, hi + 1):
                            it = table[arr].get(k)
                            if not it:
                                continue
                            for u in sorted(units):
                                if u not in out[it]:
                                    out[it].append(u)
    return out


# ================================================================ v8.15: diem chet = GetUnitLoc(GetDyingUnit()) roi CreateItemLoc('Ixxx', diem)
_DL_SETPT = re.compile(r"^set\s+(\w+)\s*=\s*(.+)$")
_DL_DYINGLOC = re.compile(r"^GetUnitLoc\(\s*(GetDyingUnit\(\)|GetTriggerUnit\(\)|(\w+))\s*\)$")
_DL_ALIAS = re.compile(r"^(?:local\s+unit\s+|set\s+)(\w+)\s*=\s*(GetDyingUnit\(\)|GetTriggerUnit\(\))$")
_DL_XY = re.compile(r"^GetUnit[XY]\(\s*(GetDyingUnit\(\)|GetTriggerUnit\(\)|(\w+))\s*\)$")


def dying_loc_drops(sc, unit_names, item_ids):
    """v8.15: trigger chet luu vi tri quai chet vao bien diem (set P=GetUnitLoc(GetDyingUnit()))
    roi tao item tai diem do (CreateItemLoc('Ixxx',P)), hoac tao truc tiep tai GetUnitLoc(GetDyingUnit())
    / CreateItem('Ixxx',GetUnitX(GetDyingUnit()),GetUnitY(GetDyingUnit())).
    Nhanh if kiem tra loai unit -> gan loai do. Trigger chet chung khong neu loai unit -> nguon roi chung
    (unit = None). Bo hero nguoi choi. -> {item: [unit hoac None]}"""
    heroes = playable_hero_types(sc, unit_names)
    death_trigs = set()
    for n in sc.order:
        for l in sc.F[n][3]:
            if "TriggerRegister" in l and _DEATH_EV.search(l):
                m = _REG_LINE.search(l.strip())
                if m:
                    death_trigs.add(m.group(1))
    jobs = []
    for tv, t in sc.trig.items():
        if tv not in death_trigs:
            continue
        units = set()
        for c in t["conds"]:
            units |= _pd_cond_units(sc, " ".join(_pd_lines(sc, c)))
        units = {u for u in units if u in unit_names}
        jobs.append((t["actions"], units))
    out = collections.defaultdict(list)

    def add(item, units):
        if item not in item_ids:
            return
        us = sorted(u for u in units if u in unit_names and u not in heroes)
        if units and not us:
            return                      # chi hero nguoi choi -> bo
        vals = us if us else [None]
        for u in vals:
            if u not in out[item]:
                out[item].append(u)

    def is_dying_ref(tok, aliases):
        tok = tok.strip()
        return tok in ("GetDyingUnit()", "GetTriggerUnit()") or tok in aliases

    def scan(fn, base_units, depth, seen):
        if fn not in sc.F or depth > 4:
            return
        aliases = set()
        points = set()
        for l in _pd_lines(sc, fn):
            m = _DL_ALIAS.match(l)
            if m:
                aliases.add(m.group(1))

        def point_is_dying(expr):
            e = unparen(expr.strip())
            m = _DL_DYINGLOC.match(e)
            if m:
                return is_dying_ref(m.group(1), aliases)
            return e in points

        def created(text):
            res = []
            for fname in ("CreateItemLoc", "CreateItem"):
                for m in re.finditer(r"\b" + fname + r"\s*\(", text):
                    args, _ = split_args(text[m.end():])
                    if not args:
                        continue
                    iid = id_of(unparen(args[0].strip()), item_ids)
                    if not iid or iid not in item_ids:
                        continue
                    if fname == "CreateItemLoc" and len(args) >= 2 and point_is_dying(args[1]):
                        res.append(iid)
                    elif fname == "CreateItem" and len(args) >= 3:
                        mx = _DL_XY.match(unparen(args[1].strip()))
                        my = _DL_XY.match(unparen(args[2].strip()))
                        if mx and my and is_dying_ref(mx.group(1), aliases) and is_dying_ref(my.group(1), aliases):
                            res.append(iid)
            return res

        def walk(nodes, ctx):
            for nd in nodes:
                if nd["k"] == "if":
                    u = _pd_cond_units(sc, nd["cond"])
                    u = {x for x in u if x in unit_names}
                    walk(nd["then"] or [], u or ctx)
                    walk(nd["else"] or [], ctx)
                elif nd["k"] == "loop":
                    walk(nd["body"], ctx)
                else:
                    t = nd["text"]
                    ms = _DL_SETPT.match(t)
                    if ms:
                        var, rhs = ms.group(1), ms.group(2).strip()
                        md = _DL_DYINGLOC.match(unparen(rhs))
                        if md and is_dying_ref(md.group(1), aliases):
                            points.add(var)
                        elif var in points and not rhs.startswith("GetUnitLoc"):
                            points.discard(var)
                        elif var in points:
                            points.discard(var)
                        continue
                    for iid in created(t):
                        add(iid, ctx)
                    if depth < 4:
                        for f in re.findall(r"\bfunction\s+(\w+)|\bcall\s+(\w+)\(\)", t):
                            f = f[0] or f[1]
                            if f in sc.F and f not in seen and f != fn:
                                seen.add(f)
                                scan(f, ctx, depth + 1, seen)
        walk(sc.body(fn), set(base_units))

    for actions, units in jobs:
        for a in actions:
            scan(a, units, 0, {a})
    for k in list(out):
        out[k] = sorted(out[k], key=lambda u: (u is None, u or ""))
    return dict(out)


# ================================================================ v8.13: cong thuc qua chi so mang item + nang cap theo o hanh trang
def _v813_int(tok):
    tok = (tok or "").strip()
    while tok.startswith("(") and tok.endswith(")"):
        tok = tok[1:-1].strip()
    if re.fullmatch(r"-?\d+", tok):
        return int(tok)
    m = re.fullmatch(r"\$([0-9A-Fa-f]+)", tok)
    if m:
        return int(m.group(1), 16)
    m = re.fullmatch(r"'(.)'", tok)
    if m:
        return ord(m.group(1))
    return None


_V813_SET_IDX = re.compile(r"^\s*set\s+(\w+)\s*=\s*(\(?\s*-?\d+\s*\)?|\$[0-9A-Fa-f]+|'.')\s*$")
_V813_ARR_SET = re.compile(r"^\s*set\s+(\w+)\[\s*([^\]]+?)\s*\]\s*=\s*('[^']{4}'|\$[0-9A-Fa-f]{8})\s*$")
_V813_REM = re.compile(r"RemoveItem\(\s*GetItemOfTypeFromUnitBJ\(\s*[^,]+,\s*(\w+)\[\s*(\w+)\s*\]\s*\)\s*\)")
_V813_CRE = re.compile(r"(?:CreateItem(?:Loc)?|UnitAddItemById\w*)\(\s*(\w+)\[\s*(\w+)\s*\]")


def index_var_recipes(sc, names, min_recipes=3):
    """v8.13: cong thuc viet theo chi so cua mot mang item toan cuc (vd Golden Gods):
        set rv[1]='I007' ...
        set Sv=1 / set tv=81 / set Tv=2
        if(<co rv[Sv] va rv[tv]>)then
            call RemoveItem(GetItemOfTypeFromUnitBJ(u, rv[Sv]))
            call RemoveItem(GetItemOfTypeFromUnitBJ(u, rv[tv]))
            call CreateItemLoc(rv[Tv], ...)
    Moi khoi bat dau bang mot chuoi gan chi so; nguyen lieu = cac o mang bi xoa, ket qua = o mang duoc tao.
    Chi nhan khi chi so la hang so va o mang chua dung 1 rawcode item."""
    items = set(names)
    arr = collections.defaultdict(dict)
    bad = set()
    for n in sc.order:
        for l in sc.F[n][3]:
            m = _V813_ARR_SET.match(l)
            if not m:
                continue
            k = _v813_int(m.group(2))
            v = lit_id(m.group(3))
            if k is None or v is None or v not in items:
                continue
            key = (m.group(1), k)
            if key in arr[m.group(1)] and arr[m.group(1)][key] != v:
                bad.add(key)
            arr[m.group(1)][key] = v
    table = {}
    for a, d in arr.items():
        dd = {k[1]: v for k, v in d.items() if k not in bad}
        if len(dd) >= 5:
            table[a] = dd
    if not table:
        return []
    recs, seen = [], set()
    for fn in sc.order:
        start, _p, _r, lines = sc.F[fn]
        env = {}
        rem, res = [], []
        line0 = start

        def flush():
            if rem and len(res) == 1:
                ings = collections.Counter(rem)
                key = (res[0], tuple(sorted(ings.items())))
                if key not in seen and res[0] not in ings:
                    seen.add(key)
                    recs.append(dict(fn=fn, line=line0, events=[], results={res[0]: 1}, ingredients=dict(ings),
                                     needs={}, other_conds=[], via=[fn], in_else=False, in_loop=False, ev="",
                                     cat="combine", conf="high", reg_fn=fn,
                                     mech="Công thức theo chỉ số mảng item (gán chỉ số -> xóa nguyên liệu -> tạo kết quả)"))

        for k, l in enumerate(lines):
            m = _V813_SET_IDX.match(l)
            if m:
                if res:
                    flush()
                    rem, res = [], []
                env[m.group(1)] = _v813_int(m.group(2))
                if not rem and not res:
                    line0 = start + 1 + k
                continue
            for a, v in _V813_REM.findall(l):
                if a in table and v in env and env[v] in table[a]:
                    rem.append(table[a][env[v]])
            for a, v in _V813_CRE.findall(l):
                if a in table and v in env and env[v] in table[a]:
                    res.append(table[a][env[v]])
        if res:
            flush()
    return recs if len(recs) >= min_recipes else []


_V813_SLOT_COND = re.compile(
    r"GetItemTypeId\(\s*UnitItemInSlot(?:BJ)?\(\s*([^,]+?)\s*,\s*([^,\s]+)\s*\)\s*\)\s*==\s*('[^']{4}')")
_V813_SLOT_REM = re.compile(r"RemoveItem\(\s*UnitItemInSlot(?:BJ)?\(\s*([^,]+?)\s*,\s*([^,\s]+)\s*\)\s*\)")
_V813_CREATE_LIT = re.compile(r"(?:CreateItem(?:Loc)?|UnitAddItemById\w*)\(\s*('[^']{4}')")
_V813_IFC = re.compile(r"^\s*if\s*\(?\s*(\w+)\s*\(\s*\)\s*\)?\s*then\s*$")


def slot_upgrade_recipes(sc, names, min_recipes=3):
    """v8.13: nang cap / ghep theo o hanh trang (vd Defi4nc3 Upgrade_*):
        if(<dieu kien: GetItemTypeId(UnitItemInSlotBJ(u, slot))=='I03Q'>)then
            call RemoveItem(UnitItemInSlotBJ(u, slot))
            call CreateItemLoc('I03R', ...)
    Nguyen lieu = item o cac o duoc kiem tra va bi xoa trong cung nhanh if; ket qua = item duoc tao ngay sau do."""
    items = set(names)
    conds = {}
    for fn in sc.order:
        _s, _p, ret, lines = sc.F[fn]
        if "boolean" not in (ret or ""):
            continue
        b = "\n".join(lines)
        ms = _V813_SLOT_COND.findall(b)
        if ms and " or " not in b and b.count("return") <= 2:
            conds[fn] = [(u.strip(), s.strip(), lit_id(i)) for u, s, i in ms]
    if not conds:
        return []
    recs, seen = [], set()
    for fn in sc.order:
        start, _p, _r, lines = sc.F[fn]
        stack = []          # [condfn or None, [removed (unit, slot)]]
        for k, l in enumerate(lines):
            m = _V813_IFC.match(l)
            if m:
                stack.append([m.group(1), []])
                continue
            if re.match(r"^\s*if\b", l):
                stack.append([None, []])
                continue
            if re.match(r"^\s*else(if)?\b", l):
                if stack:
                    stack[-1] = [None, []]
                continue
            if re.match(r"^\s*endif\b", l):
                if stack:
                    stack.pop()
                continue
            m = _V813_SLOT_REM.search(l)
            if m:
                if stack:
                    stack[-1][1].append((m.group(1).strip(), m.group(2).strip()))
                continue
            m = _V813_CREATE_LIT.search(l)
            if not m or not stack:
                continue
            rid = lit_id(m.group(1))
            if rid not in items:
                continue
            for c, removed in reversed(stack):
                if c and c in conds and removed:
                    ings = collections.Counter()
                    for u, s, iid in conds[c]:
                        if iid in items and (u, s) in removed:
                            ings[iid] += 1
                    if ings and rid not in ings:
                        key = (rid, tuple(sorted(ings.items())))
                        if key not in seen:
                            seen.add(key)
                            recs.append(dict(fn=fn, line=start + 1 + k, events=[], results={rid: 1},
                                             ingredients=dict(ings), needs={}, other_conds=[], via=[fn],
                                             in_else=False, in_loop=False, ev="", cat="upgrade", conf="high",
                                             reg_fn=fn,
                                             mech="Nâng cấp theo ô hành trang (kiểm tra item trong ô -> xóa ô -> tạo item mới)"))
                    break
                if removed:
                    break
    return recs if len(recs) >= min_recipes else []



# ================================================================ v8.16: loai unit chet qua bien integer cuc bo + nhom hashtable + wrapper/mang cuc bo
_TA_DYING = r"(?:GetTriggerUnit\s*\(\s*\)|GetDyingUnit\s*\(\s*\))"
_TA_UALIAS = re.compile(r"^\s*(?:local\s+unit\s+|set\s+)(\w+)\s*=\s*" + _TA_DYING + r"\s*$")
_TA_SETARR = re.compile(r"^\s*set\s+(\w+)\s*\[\s*([^\]]+?)\s*\]\s*=\s*(.+?)\s*$")
_TA_IDTOK = r"('[^']{4}'|\$[0-9A-Fa-f]{1,8}|-?\d{6,10})"


def _ta_death_jobs(sc, unit_names):
    """-> {ham_action: [set(ham_condition), set(unit tu dang ky bien unit)]} cua trigger chet.
    Bien trigger dung lai nhieu lan (set l=CreateTrigger() lap lai): chi lay dieu kien duoc gan
    trong cung khoi tao trigger co dang ky su kien chet, tranh ghep dieu kien cua su kien khac."""
    blocks = []   # (trigger var, death?, [conds], [actions])
    for n in sc.order:
        cur = None
        for l in sc.F[n][3]:
            m = re.match(r"\s*set\s+(\w+(?:\[[^\]]*\])?)\s*=\s*CreateTrigger\(\)", l)
            if m:
                cur = [m.group(1), False, [], []]
                blocks.append(cur)
                continue
            if cur is None:
                continue
            if "TriggerRegister" in l and _DEATH_EV.search(l):
                mr = _REG_LINE.search(l.strip())
                if mr and mr.group(1) == cur[0]:
                    cur[1] = True
                continue
            m = re.search(r"TriggerAddCondition\(\s*(\w+(?:\[[^\]]*\])?)\s*,\s*Condition\(\s*function\s+(\w+)", l)
            if m and m.group(1) == cur[0]:
                cur[2].append(m.group(2))
                continue
            m = re.search(r"TriggerAddAction\(\s*(\w+(?:\[[^\]]*\])?)\s*,\s*function\s+(\w+)", l)
            if m and m.group(1) == cur[0]:
                cur[3].append(m.group(2))
    ncreate = collections.Counter(b[0] for b in blocks)
    jobs = {}
    death_trigs = set()
    for n in sc.order:
        for l in sc.F[n][3]:
            if "TriggerRegister" in l and _DEATH_EV.search(l):
                m = _REG_LINE.search(l.strip())
                if m:
                    death_trigs.add(m.group(1))
    seen_block_actions = set()
    for tv, dth, conds, acts in blocks:
        if not dth:
            continue
        for a in acts:
            j = jobs.setdefault(a, [set(), set()])
            j[0] |= set(conds)
            seen_block_actions.add(a)
    # trigger tao bang bien toan cuc gg_trg_* (khong qua set x=CreateTrigger trong ham): dung bang trigger
    for tv, t in sc.trig.items():
        if tv not in death_trigs or ncreate.get(tv, 0) > 1:
            continue
        for a in t["actions"]:
            if a in seen_block_actions:
                continue
            j = jobs.setdefault(a, [set(), set()])
            j[0] |= set(t["conds"])
    try:
        uvars = unit_var_types(sc, unit_names)
        for f, us in unit_death_actions(sc, uvars, unit_names).items():
            j = jobs.setdefault(f, [set(), set()])
            j[1] |= set(us)
    except Exception:  # noqa: BLE001
        pass
    return jobs


def _ta_aliases(lines):
    ualias = set()
    for l in lines:
        m = _TA_UALIAS.match(l)
        if m:
            ualias.add(m.group(1))
    dpat = "(?:" + _TA_DYING + "".join(r"|\b" + re.escape(a) + r"\b" for a in sorted(ualias)) + ")"
    ialias = set()
    rx = re.compile(r"^\s*(?:local\s+integer\s+|set\s+)(\w+)\s*=\s*GetUnitTypeId\s*\(\s*" + dpat + r"\s*\)\s*$")
    for l in lines:
        m = rx.match(l)
        if m:
            ialias.add(m.group(1))
    return dpat, ialias


def _ta_cond_units(sc, text, dpat, ialias, htg, unit_names, gconst, max_group, depth=0, seen=None):
    seen = seen if seen is not None else set()
    out = set()
    ty = "(?:GetUnitTypeId\\s*\\(\\s*" + dpat + r"\s*\)" + "".join(r"|\b" + re.escape(a) + r"\b" for a in sorted(ialias)) + ")"
    for rx in (ty + r"\s*==\s*" + _TA_IDTOK, _TA_IDTOK + r"\s*==\s*" + ty):
        for m in re.finditer(rx, text):
            v = id_of(m.group(1), unit_names) or gconst.get(m.group(1))
            if v and v in unit_names:
                out.add(v)
    out |= {u for u in _arr_cond_units(sc, text, ty) if u in unit_names}
    for m in re.finditer(r"HaveSaved(?:Integer|Boolean)\s*\(\s*(\w+)\s*,\s*\(*\s*(\w+)\s*\)*\s*,\s*\(*\s*" + ty + r"\s*\)*\s*\)", text):
        g = htg.get((m.group(1), m.group(2)), set())
        if 0 < len(g) <= max_group:
            out |= set(g)
    if depth < 3:
        for f in re.findall(r"\b(\w+)\s*\(\s*\)", text):
            if f in sc.F and f not in seen and not f.startswith(("Get", "Is", "Have")):
                seen.add(f)
                fl = sc.F[f][3]
                fd, fi = _ta_aliases(fl)
                out |= _ta_cond_units(sc, "\n".join(fl), fd, fi | ialias, htg, unit_names, gconst, max_group, depth + 1, seen)
    return out


def _ta_arg_items(a, item_ids, gconst, arr):
    a2 = re.sub(r"\s+", "", unparen(a or ""))
    v = id_of(a2, item_ids) or gconst.get(a2)
    if v:
        return {v} if v in item_ids else set()
    m = re.match(r"^(\w+)\[", a2)
    if m and m.group(1) in arr:
        return set(arr[m.group(1)].values())
    return set()


def _ta_created(l, item_ids, gconst, wraps, pools, arr):
    out = set()
    for m in re.finditer(r"\b(CreateItem|CreateItemLoc|UnitAddItemByIdSwapped|UnitAddItemById|BlzCreateItemWithSkin)\s*\(", l):
        args, _ = split_args(l[m.end():])
        k = 1 if m.group(1) == "UnitAddItemById" else 0
        if k < len(args):
            out |= _ta_arg_items(args[k], item_ids, gconst, arr)
    for m in re.finditer(r"\b(\w+)\s*\(", l):
        f = m.group(1)
        if f in wraps:
            kind, k = wraps[f]
            args, _ = split_args(l[m.end():])
            if k < len(args):
                if kind == "id":
                    out |= _ta_arg_items(args[k], item_ids, gconst, arr)
                else:
                    out |= set(pools.get(re.sub(r"\s+", "", unparen(args[k])), []))
        elif f == "PlaceRandomItem":
            args, _ = split_args(l[m.end():])
            if args:
                out |= set(pools.get(re.sub(r"\s+", "", unparen(args[0])), []))
    return {i for i in out if i in item_ids}


def typed_alias_drops(sc, unit_names, item_ids, max_group=40, max_ctx=48):
    """v8.16: trigger chet luu unit chet / loai unit chet vao bien cuc bo
    (local unit u=GetTriggerUnit(); local integer ut=GetUnitTypeId(u)) roi re nhanh theo
    ut=='xxxx' hoac HaveSavedInteger(ht, nhom, ut) (nhom toi da max_group loai). Trong nhanh,
    item duoc tao truc tiep, qua ham wrapper (F(id,..) -> CreateItem(id,..), F(pool,..) -> PlaceRandomItem)
    hoac qua mang cuc bo (set arr[k]='Ixxx' ... wrapper(arr[GetRandomInt(lo,hi)],..)).
    -> {item: [unit]} (bo hero nguoi choi, chi item thuoc item_ids, uid sap xep)."""
    heroes = playable_hero_types(sc, unit_names)
    htg = ht_unit_groups(sc, unit_names)
    wraps = item_create_wrappers(sc)
    pools = item_pools(sc, item_ids)
    gconst = global_id_consts(sc)
    out = collections.defaultdict(set)

    def scan(fn, base, depth, seen):
        if fn not in sc.F or depth > 3:
            return
        lines = sc.F[fn][3]
        dpat, ialias = _ta_aliases(lines)
        # stack: (units cua nhanh, nhanh co dieu kien loai unit rieng?)
        stack = [(set(base), False)]
        arr = collections.defaultdict(dict)
        for raw in lines:
            l = raw.strip()
            if not l or l.startswith("//"):
                continue
            if re.match(r"^if\b", l) and l.endswith("then"):
                neg = bool(re.match(r"^if\s*\(?\s*not\b", l))
                u = set() if neg else _ta_cond_units(sc, l, dpat, ialias, htg, unit_names, gconst, max_group)
                stack.append((u, True) if u else (set(stack[-1][0]), False))
                continue
            if l.startswith("elseif"):
                if len(stack) > 1:
                    neg = " not" in l
                    u = set() if neg else _ta_cond_units(sc, l, dpat, ialias, htg, unit_names, gconst, max_group)
                    stack[-1] = (u, True) if u else (set(), False)
                continue
            if l == "else":
                if len(stack) > 1:
                    # nhanh else cua dieu kien loai unit: khong gan loai do
                    parent = stack[-2][0]
                    stack[-1] = (set(), True) if stack[-1][1] else (set(parent), False)
                continue
            if l.startswith("endif"):
                if len(stack) > 1:
                    stack.pop()
                continue
            m = _TA_SETARR.match(l)
            if m:
                iid = id_of(unparen(m.group(3)).strip(), item_ids) or gconst.get(unparen(m.group(3)).strip())
                if iid and iid in item_ids:
                    arr[m.group(1)][m.group(2)] = iid
                else:
                    arr[m.group(1)].pop(m.group(2), None)
                continue
            ctx = set()
            for units, _own in reversed(stack):
                if units:
                    ctx = set(units)
                    break
            ctx -= heroes
            if ctx and len(ctx) <= max_ctx:
                for iid in sorted(_ta_created(l, item_ids, gconst, wraps, pools, arr)):
                    out[iid] |= ctx
            if depth < 3:
                refs = set(re.findall(r"\bfunction\s+(\w+)", l))
                mc = re.match(r"^call\s+(\w+)\s*\(", l)
                if mc:
                    refs.add(mc.group(1))
                for f in sorted(refs):
                    if f in sc.F and f not in seen and f not in wraps:
                        seen.add(f)
                        scan(f, ctx, depth + 1, seen)

    for fn in sorted(_ta_death_jobs(sc, unit_names)):
        conds, reg_units = _ta_death_jobs(sc, unit_names)[fn]
        if fn not in sc.F:
            continue
        lines = sc.F[fn][3]
        dpat, ialias = _ta_aliases(lines)
        base = {u for u in reg_units if u in unit_names}
        for c in sorted(conds):
            if c in sc.F:
                cl = sc.F[c][3]
                cd, ci = _ta_aliases(cl)
                base |= _ta_cond_units(sc, "\n".join(cl), cd, ci, htg, unit_names, gconst, max_group)
        scan(fn, base - heroes, 0, {fn})
    res = {}
    for k in sorted(out):
        v = sorted(u for u in out[k] if u not in heroes and is_raw_uid(u))
        if v:
            res[k] = v
    return res



# ================================================================ v8.17: bang roi dang ky vao hashtable theo loai unit
_HR_CREATE = re.compile(r"\b(CreateItem|CreateItemLoc|UnitAddItemById\w*|UnitDropItem\w*|PlaceRandomItem)\s*\(")

def _hr_params(sc, fn):
    p = sc.F[fn][1].strip()
    if p == "nothing" or not p:
        return []
    out = []
    for part in p.split(","):
        w = part.split()
        if len(w) >= 2:
            out.append(w[-1])
    return out

def _hr_calls(line):
    """-> list of (fn, [args]) for calls in a line"""
    res = []
    for m in re.finditer(r"\b(\w+)\s*\(", line):
        fn = m.group(1)
        if fn in ("if", "elseif", "return", "set", "loop", "exitwhen", "and", "or", "not"):
            continue
        args, rest = split_args(line[m.end():])
        res.append((fn, [a.strip() for a in args]))
    return res

def ht_registry_drops(sc, unit_names, item_ids):
    """v8.17: bang roi dang ky vao hashtable theo loai unit (Fantasy World RPG).
    Ham them muc: tang bo dem LoadInteger(HT, khoa, 0)+1 roi SaveInteger(HT, khoa, chi so, item).
    Chi nhan hashtable duoc doc lai trong trigger chet (EVENT_PLAYER_UNIT_DEATH / EVENT_UNIT_DEATH) theo
    GetUnitTypeId(GetTriggerUnit()/GetDyingUnit()) va gia tri doc ra duoc dua vao ham tao item.
    O chua item = chi so ma ham doc khi chet nap roi dua vao ham tao item (tranh nham o luu loai/ti le).
    Ham dang ky goi ham them muc -> suy ra vi tri tham so item / loai unit tu than ham.
    Loi goi dang ky call REG(ti le, 'Ixxx', 'uxxx') (thu tu tham so bat ky) -> {item: [unit]}.
    Loc item_ids, unit_names, bo hero nguoi choi, uid sap xep sorted."""
    out = collections.defaultdict(list)
    F = sc.F
    # 1) append helpers: LoadInteger(HT,K,0)+1 ; SaveInteger(HT,K,idx,ITEM)
    appends = {}   # helper -> (ht, key_param, item_param)
    for fn in sc.order:
        body = [l.strip() for l in F[fn][3]]
        ps = _hr_params(sc, fn)
        txt = "\n".join(body)
        for m in re.finditer(r"LoadInteger\(\s*(\w+)\s*,\s*(\w+)\s*,\s*0\s*\)\s*\+\s*1", txt):
            ht, key = m.group(1), m.group(2)
            if key not in ps:
                continue
            cnt = None
            mm = re.search(r"(?:local\s+integer\s+|set\s+)(\w+)\s*=\s*LoadInteger\(\s*" + ht + r"\s*,\s*" + key + r"\s*,\s*0\s*\)\s*\+\s*1", txt)
            if mm:
                cnt = mm.group(1)
            else:
                mm = re.search(r"SaveInteger\(\s*" + ht + r"\s*,\s*" + key + r"\s*,\s*0\s*,\s*LoadInteger\(\s*" + ht + r"\s*,\s*" + key + r"\s*,\s*0\s*\)\s*\+\s*1\s*\)", txt)
                cnt = "@slot0"
            if not cnt:
                continue
            for l in body:
                for cf, args in _hr_calls(l):
                    if cf == "SaveInteger" and len(args) == 4 and args[0] == ht and args[1] == key and args[3] in ps and args[3] != key:
                        idx = args[2]
                        if cnt == "@slot0":
                            ok = "LoadInteger" in idx
                        else:
                            ok = re.search(r"\b" + cnt + r"\b", idx) is not None
                        if ok and idx != "0":
                            appends.setdefault(fn, (ht, key, []))[2].append((idx, args[3], cnt))
    if not appends:
        return out
    # 2) hashtables read on death by unit type of dying unit, item created from loaded value
    death_fns = set()
    for tv, t in sc.trig.items():
        if any("Death" in e[0] or "DEATH" in e[1] for e in t["events"]):
            death_fns.update(t["actions"])
            death_fns.update(t["conds"])
    # include callees depth 2
    reach = set(death_fns)
    frontier = set(death_fns)
    for _ in range(2):
        nxt = set()
        for f in sorted(frontier):
            if f not in F:
                continue
            for l in F[f][3]:
                for cf, args in _hr_calls(l):
                    if cf in F and cf not in reach:
                        nxt.add(cf)
        reach |= nxt
        frontier = nxt
    creators = set()
    for fn in sc.order:
        if _HR_CREATE.search("\n".join(F[fn][3])):
            creators.add(fn)
    read_hts = set()
    for fn in sorted(reach):
        if fn not in F:
            continue
        body = [l.strip() for l in F[fn][3]]
        txt = "\n".join(body)
        aliases = set()
        for l in body:
            m = re.match(r"(?:local\s+unit\s+|set\s+)(\w+)\s*=\s*(GetTriggerUnit|GetDyingUnit)\(\)\s*$", l)
            if m:
                aliases.add(m.group(1))
        unitexpr = r"(?:GetTriggerUnit|GetDyingUnit)\(\)" + ("|" + "|".join(r"\b" + a + r"\b" for a in sorted(aliases)) if aliases else "")
        types = set()
        for l in body:
            m = re.match(r"(?:local\s+integer\s+|set\s+)(\w+)\s*=\s*GetUnitTypeId\(\s*(.+?)\s*\)\s*$", l)
            if m and re.search(unitexpr, m.group(2)):
                types.add(m.group(1))
        typeexpr = r"GetUnitTypeId\(\s*(?:" + unitexpr + r")\s*\)" + ("|" + "|".join(r"\b" + t + r"\b" for t in sorted(types)) if types else "")
        for l in body:
            for m in re.finditer(r"(?:LoadInteger|LoadReal|HaveSavedInteger|LoadStr)\(\s*(\w+)\s*,\s*([^,]+?)\s*,", l):
                if re.fullmatch(r"\s*(?:" + typeexpr + r")\s*", m.group(2)):
                    # must create items in this fn or callees
                    creates = fn in creators
                    if not creates:
                        for l2 in body:
                            for cf, args in _hr_calls(l2):
                                if cf in creators:
                                    creates = True
                    if creates:
                        read_hts.add(m.group(1))
    good_appends = {h: v for h, v in appends.items() if v[0] in read_hts}
    if not good_appends:
        return out
    # 2b) o (child key) cua hashtable duoc nap roi dua vao ham tao item trong ham doc khi chet
    item_slots = collections.defaultdict(list)   # ht -> [idx expr]
    for fn in sorted(reach):
        if fn not in F:
            continue
        body = [l.strip() for l in F[fn][3]]
        loaded = {}   # bien -> (ht, idx)
        for l in body:
            for cf, args in _hr_calls(l):
                if cf in creators and args:
                    a0 = args[0]
                    cands = []
                    if a0 in loaded:
                        cands.append(loaded[a0])
                    for m in re.finditer(r"LoadInteger\(\s*(\w+)\s*,\s*[^,]+?\s*,\s*(.+?)\s*\)$", a0):
                        cands.append((m.group(1), m.group(2)))
                    for ht, idx in cands:
                        item_slots[ht].append(idx)
            m = re.match(r"(?:local\s+integer\s+|set\s+)(\w+)\s*=\s*LoadInteger\(\s*(\w+)\s*,\s*[^,]+?\s*,\s*(.+?)\s*\)\s*$", l)
            if m:
                loaded[m.group(1)] = (m.group(2), m.group(3))
    def _shape(idx, cnt):
        x = idx.replace(" ", "")
        if cnt and cnt != "@slot0":
            x = re.sub(r"\b" + cnt + r"\b", "#", x)
        x = re.sub(r"LoadInteger\([^()]*\)", "#", x)
        return x
    resolved = {}
    for h, (ht, key, cands) in good_appends.items():
        slots = item_slots.get(ht) or []
        pick = None
        for idx, p, cnt in cands:
            shp = _shape(idx, cnt)
            for sidx in slots:
                ss = sidx.replace(" ", "")
                ss = re.sub(r"\b\w+\b(?=\*3)", "#", ss) if "*3" in ss else ss
                if "#" in shp and (ss == shp or ss.endswith(shp) ):
                    pick = p
        if pick is None and len(cands) == 1:
            pick = cands[0][1]
        if pick:
            resolved[h] = (ht, key, pick)
    good_appends = resolved
    if not good_appends:
        return out
    # 3) registration functions calling append helper
    regs = {}
    for h in good_appends:
        regs[h] = None
    for fn in sc.order:
        if fn in good_appends:
            continue
        ps = _hr_params(sc, fn)
        for l in F[fn][3]:
            for cf, args in _hr_calls(l.strip()):
                if cf in good_appends:
                    ht, key, itemp = good_appends[cf]
                    hp = _hr_params(sc, cf)
                    try:
                        ka = args[hp.index(key)]
                        ia = args[hp.index(itemp)]
                    except (ValueError, IndexError):
                        continue
                    if ka in ps and ia in ps and ka != ia:
                        regs[fn] = (ps.index(ia), ps.index(ka), cf)
    heroes = set()
    try:
        heroes = set(playable_hero_types(sc, unit_names) or ())
    except Exception:
        heroes = set()
    gconst = global_id_consts(sc)
    def lit(tok):
        t = unparen(tok or "")
        return lit_id(t) or gconst.get(t)
    for n in sc.order:
        for l in F[n][3]:
            s = l.strip()
            if not s.startswith("call "):
                continue
            m = re.match(r"call\s+(\w+)\s*\((.*)\)\s*$", s)
            if not m or m.group(1) not in regs:
                continue
            fn = m.group(1)
            args, _ = split_args(m.group(2) + ")")
            args = [a.strip() for a in args]
            if regs[fn] is None:
                hp = _hr_params(sc, fn)
                ht, key, itemp = good_appends[fn]
                ip, up = hp.index(itemp), hp.index(key)
            else:
                ip, up, _ = regs[fn]
            if max(ip, up) >= len(args):
                continue
            iid, uid = lit(args[ip]), lit(args[up])
            if not iid or not uid or iid not in item_ids or (unit_names is not None and uid not in unit_names) or uid in heroes:
                continue
            if uid not in out[iid]:
                out[iid].append(uid)
    res = {}
    for i in sorted(out):
        v = sorted(u for u in out[i] if is_raw_uid(u))
        if v:
            res[i] = v
    return res


# ================================================================ v8.19: mang item toan cuc doc theo chi so hang so / khoang GetRandomInt (chi so thap phan, hex $xx, ky tu JASS 'c')
def _ia_index(tok):
    """Chi so mang: 12 / $0C / 'c' -> int; khac -> None."""
    tok = (tok or "").strip()
    if re.fullmatch(r"\d+", tok):
        return int(tok)
    m = re.fullmatch(r"\$([0-9A-Fa-f]+)", tok)
    if m:
        return int(m.group(1), 16)
    m = re.fullmatch(r"'(.)'", tok)
    if m:
        return ord(m.group(1))
    return None


_IA_SET = re.compile(r"^set\s+(\w+)\s*\[([^\]]+)\]\s*=\s*(.+)$")
_IA_READ = re.compile(r"\b(?:CreateItem|CreateItemLoc|UnitAddItemById|UnitAddItemByIdSwapped|BlzCreateItemWithSkin)\s*\(")
_IA_ARG = re.compile(r"^(\w+)\s*\[\s*(?:GetRandomInt\s*\(\s*([^,]+),\s*([^()]+)\)|([^\[\]]+))\s*\]$")
_IA_UVAR = re.compile(r"(?:GetDyingUnit|GetTriggerUnit)\s*\(\s*\)\s*==\s*(\w+(?:\[[^\]]+\])?)"
                      r"|(\w+(?:\[[^\]]+\])?)\s*==\s*(?:GetDyingUnit|GetTriggerUnit)\s*\(\s*\)")


def indexed_array_drops(sc, unit_names, item_ids):
    """v8.19: mang item toan cuc (set arr[k]='Ixxx', k la so thap phan, hex $xx hoac ky tu JASS 'c').
    Trigger chet co dieu kien neu loai unit chet (GetUnitTypeId(GetDyingUnit()/GetTriggerUnit())=='u',
    ke ca qua mang loai unit) hoac so sanh unit chet voi bien unit (GetDyingUnit()==q[2], bien -> loai),
    va action (hoac ham duoc goi, sau <= 3 lop) tao item tu arr[chi so hang] hoac arr[GetRandomInt(lo, hi)]
    -> cac item arr[lo..hi] roi tu loai unit do. Chi nhan trigger co it nhat mot lan doc chi so dang hex/ky tu
    hoac dieu kien so sanh bien unit, de khong doi cac mau da xu ly truoc. Trigger chet chung khong neu loai
    unit bi bo. Bo hero nguoi choi, chi nhan item trong item_ids. -> {item: [unit]} (sorted)"""
    table = collections.defaultdict(dict)
    conflict = set()
    for n in sc.order:
        for l in sc.F[n][3]:
            m = _IA_SET.match(l.strip())
            if not m:
                continue
            k = _ia_index(m.group(2))
            if k is None:
                continue
            v = lit_id(unparen(m.group(3).strip()))
            if v and v in item_ids:
                old = table[m.group(1)].get(k)
                if old is not None and old != v:
                    conflict.add((m.group(1), k))
                table[m.group(1)][k] = v
    for a, k in conflict:
        table[a].pop(k, None)
    if not table:
        return {}
    uvars = unit_var_types(sc, unit_names)
    heroes = playable_hero_types(sc, unit_names)
    death = set()
    for n in sc.order:
        for l in sc.F[n][3]:
            if "TriggerRegister" in l and _DEATH_EV.search(l):
                m = _REG_LINE.search(l.strip())
                if m:
                    death.add(m.group(1))
    out = collections.defaultdict(set)
    for tv in sorted(sc.trig):
        if tv not in death:
            continue
        t = sc.trig[tv]
        units = set()
        uvar_hit = False
        for c in sorted(t["conds"]):
            txt = " ".join(_pd_lines(sc, c))
            units |= _pd_cond_units(sc, txt)
            texts = [txt]
            for f in re.findall(r"\b(\w+)\s*\(", txt):
                if f in sc.F and sc.F[f][2].strip() == "boolean":
                    texts.append(" ".join(_pd_lines(sc, f)))
            for tx in texts:
                if "!=" in tx:
                    continue
                for m in _IA_UVAR.finditer(tx):
                    v = re.sub(r"\s+", "", m.group(1) or m.group(2) or "")
                    if v in uvars:
                        units.add(uvars[v])
                        uvar_hit = True
        units = {u for u in units if u in unit_names and u not in heroes}
        if not units:
            continue
        items = set()
        special = uvar_hit
        seen = set()
        stack = [(a, 0) for a in t["actions"]]
        while stack:
            f, d = stack.pop()
            if f in seen or f not in sc.F or d > 3:
                continue
            seen.add(f)
            for l in _pd_lines(sc, f):
                for m in _IA_READ.finditer(l):
                    args, _ = split_args(l[m.end():])
                    if not args:
                        continue
                    mm = _IA_ARG.match(unparen(args[0].strip()))
                    if not mm or mm.group(1) not in table:
                        continue
                    arr = mm.group(1)
                    if mm.group(2) is not None:
                        lo, hi = _ia_index(mm.group(2)), _ia_index(mm.group(3))
                        if lo is None or hi is None or hi < lo or hi - lo > 400:
                            continue
                        toks = (mm.group(2), mm.group(3))
                    else:
                        lo = hi = _ia_index(mm.group(4))
                        if lo is None:
                            continue
                        toks = (mm.group(4),)
                    if any(not x.strip().isdigit() for x in toks):
                        special = True
                    for k in range(lo, hi + 1):
                        it = table[arr].get(k)
                        if it:
                            items.add(it)
                for c in re.findall(r"\bfunction\s+(\w+)|\bcall\s+(\w+)\s*\(", l):
                    c = c[0] or c[1]
                    if c in sc.F and c not in seen:
                        stack.append((c, d + 1))
        if items and special:
            for it in sorted(items):
                out[it] |= units
    return {it: sorted(out[it]) for it in sorted(out)}



def deferred_boss_drops(sc, unit_names, item_ids):
    """v8.20: Boss chet bat (EnableTrigger) mot trigger dang tat san, hoac dat co boolean = true ma trigger do
    kiem tra, roi trigger do (dang ky su kien unit vao rect, khong phai su kien chet) moi tao item tai vi tri
    unit vua vao rect (CreateItemLoc('Ixxx', GetUnitLoc(GetTriggerUnit()/GetEnteringUnit()))) -> item roi tu Boss.
    Loai unit lay tu dieu kien cua trigger chet (GetUnitTypeId(GetDyingUnit()/GetTriggerUnit())=='u', ke ca qua
    ham boolean con / mang loai unit). Dieu kien loai hero trong trigger roi la lop hero nhan thuong, khong phai
    nguon, nen khong dung. Trigger chet khong neu loai unit bi bo. Bo hero nguoi choi, chi nhan item trong
    item_ids; ket qua sap xep sorted. -> {item: [unit]}"""
    heroes = playable_hero_types(sc, unit_names)
    init = {}
    for n in sc.order:
        if n.startswith("InitTrig_"):
            init[n[9:]] = [l.strip() for l in sc.F[n][3]]
    deferred = {}
    for t in sorted(init):
        body = init[t]
        txt = "\n".join(body)
        if "UNIT_DEATH" in txt or "TriggerRegisterEnterRectSimple" not in txt:
            continue
        disabled = ("DisableTrigger(gg_trg_%s)" % t) in txt.replace(" ", "")
        flags = set()
        if not disabled:
            for l in body:
                m = re.search(r"TriggerAddCondition\(\s*gg_trg_\w+\s*,\s*Condition\(\s*function\s+(\w+)\s*\)\s*\)", l)
                if not m:
                    continue
                ct = " ".join(_pd_lines(sc, m.group(1))).strip()
                mf = re.fullmatch(r"return\s*\(?\s*(udg_\w+)\s*(?:==\s*true)?\s*\)?", ct)
                if mf:
                    flags.add(mf.group(1))
            if not flags:
                continue
        deferred[t] = dict(disabled=disabled, flags=flags)
    if not deferred:
        return {}
    flag_to_t = collections.defaultdict(set)
    for t in sorted(deferred):
        for fl in sorted(deferred[t]["flags"]):
            flag_to_t[fl].add(t)

    def items_of(t):
        items = set()
        seen = set()
        stack = [(a, 0) for a in sc.trig.get("gg_trg_" + t, {}).get("actions", [])]
        while stack:
            f, d = stack.pop()
            if f in seen or f not in sc.F or d > 2:
                continue
            seen.add(f)
            for l in _pd_lines(sc, f):
                for m in re.finditer(r"\b(?:CreateItemLoc|CreateItemLocBJ)\s*\(", l):
                    args, _ = split_args(l[m.end():])
                    if len(args) > 1 and re.fullmatch(
                            r"GetUnitLoc\(\s*(?:GetTriggerUnit|GetEnteringUnit)\s*\(\s*\)\s*\)", args[1].strip()):
                        v = lit_id(unparen(args[0].strip()))
                        if v and v in item_ids:
                            items.add(v)
                for c in re.findall(r"\bfunction\s+(\w+)|\bcall\s+(\w+)\s*\(", l):
                    c = c[0] or c[1]
                    if c in sc.F and c not in seen:
                        stack.append((c, d + 1))
        return items

    out = collections.defaultdict(set)
    for tv in sorted(sc.trig):
        t = sc.trig[tv]
        if not any("DEATH" in e[0] or "DEATH" in e[1] for e in t["events"]):
            continue
        units = set()
        for c in sorted(t["conds"]):
            units |= _pd_cond_units(sc, " ".join(_pd_lines(sc, c)))
        units = {u for u in units if u in unit_names and u not in heroes}
        if not units:
            continue
        targets = set()
        seen = set()
        stack = [(a, 0) for a in t["actions"]]
        while stack:
            f, d = stack.pop()
            if f in seen or f not in sc.F or d > 2:
                continue
            seen.add(f)
            for l in _pd_lines(sc, f):
                m = re.search(r"\bEnableTrigger\(\s*gg_trg_(\w+)\s*\)", l)
                if m and m.group(1) in deferred and deferred[m.group(1)]["disabled"]:
                    targets.add(m.group(1))
                m = re.match(r"set\s+(udg_\w+)\s*=\s*true\s*$", l)
                if m:
                    targets |= flag_to_t.get(m.group(1), set())
                for c in re.findall(r"\bfunction\s+(\w+)|\bcall\s+(\w+)\s*\(", l):
                    c = c[0] or c[1]
                    if c in sc.F and c not in seen and not c.startswith("InitTrig_"):
                        stack.append((c, d + 1))
        for tg in sorted(targets):
            for it in sorted(items_of(tg)):
                out[it] |= units
    return {it: sorted(out[it]) for it in sorted(out)}


def norm_name(n):
    n = strip_codes(n)
    n = re.sub(r"\s*\[?\s*[Cc]ấp\s*(\d+)\s*\]?", r" [cấp \1]", n)
    return re.sub(r"\s+", " ", n).strip().lower()


def parse_recipe_text(desc):
    """Mo ta item (da bo ma mau) -> (ingredients [(name, qty)], requirements [str], level) hoac None."""
    m = RECIPE_MARK.search(desc)
    if not m:
        return None
    head, tail = desc[:m.start()], desc[m.end():]
    ings = []
    lines = [l.strip() for l in tail.split("\n")]
    bullets = [l for l in lines if re.match(r"^[-•*+]\s*\S", l)]
    if bullets:
        for l in bullets:
            ings.append(l.lstrip("-•*+ ").strip())
    else:
        first = next((l for l in lines if l), "")
        ings = [x.strip() for x in re.split(r"\s+\+\s+|,\s*|\s+và\s+|\s+and\s+", first) if x.strip()]
    out = []
    for s in ings:
        s = s.rstrip(".;")
        q = QTY_RE.match(s)
        if q:
            if q.group(1):
                out.append((q.group(2).strip(), int(q.group(1))))
            else:
                out.append((q.group(3).strip(), int(q.group(4))))
        elif s:
            out.append((s, 1))
    if not out:
        return None
    lv = LEVEL_RE.search(head)
    reqs = [("%s: %s" % (a.strip(), b.strip())) for a, b in REQ_RE.findall(head)]
    return out, reqs, int(lv.group(1)) if lv else None


def tooltip_items(files, wts=None):
    """Ability/item trong *Strings.txt co nhieu level (Tip tach dau phay co ngoac kep) -> item ao moi level.
    -> {id: {id, name, desc, src, icon, abil, level}} voi id = 'A0NB#159'."""
    out = {}
    for f in files:
        if getattr(f, "status", "ok") != "ok" or not getattr(f, "data", None):
            continue
        if not re.search(r"(Ability|Item)(Strings|Func)\.txt$", f.name, re.I):
            continue
        prof = wc3_slk.parse_profile_txt(f.data)
        for oid, kv in prof.items():
            tips = wc3_slk.split_levels(kv.get("Tip", ""))
            ubs = wc3_slk.split_levels(kv.get("Ubertip", ""))
            if len(tips) < 8 or len(ubs) < 8:
                continue        # ability that: it level; chi xu ly ability dung lam "kho item" (nhieu level)
            uns = wc3_slk.split_levels(kv.get("Untip", ""))
            n_src = sum(1 for u in uns if (text_source(strip_codes(u)) or {}).get("kind") in ("drop", "shop", "craft"))
            if not any(RECIPE_MARK.search(u) for u in ubs) and n_src < max(3, len(tips) // 10):
                continue        # ability nhieu level nhung khong phai "kho item" (khong co cong thuc / nguon)
            arts = wc3_slk.split_levels(kv.get("Art", ""))
            for k, t in enumerate(tips):
                name = strip_codes(t)
                if not name:
                    continue
                iid = "%s#%d" % (oid, k + 1)
                out[iid] = dict(id=iid, name=name, desc=strip_codes(ubs[k]) if k < len(ubs) else "",
                                src=strip_codes(uns[k]) if k < len(uns) else "",
                                icon=(arts[k] if k < len(arts) and arts[k] else (arts[0] if arts else "")),
                                abil=oid, level=k + 1)
    return out


def tooltip_recipes(items, extra_items=None):
    """Cong thuc tu mo ta. items: {id: rec(name, desc)}; extra_items: item thuong cua map (de khop ten).
    Nguyen lieu "X cap k" khong co trong danh sach -> item ao '~x [cap k]' (chuoi trang bi);
    san pham: neu ten ban ve la "Do pho ..." co "Cap: N" va co nguyen lieu chuoi cap N-1 -> san pham ao "X cap N"."""
    idx = collections.defaultdict(list)
    for d in (extra_items or {}, items):
        for iid, r in d.items():
            idx[norm_name(r["name"])].append(iid)
    recs, unresolved = [], collections.Counter()
    for iid, r in items.items():
        p = parse_recipe_text(r.get("desc") or "")
        if not p:
            continue
        ings, reqs, lv = p
        ingl, chain = [], None
        for nm, q in ings:
            n = norm_name(nm)
            ids = idx.get(n)
            st = "exact" if ids and len(ids) == 1 else ("multi" if ids else None)
            if not ids:
                n2 = re.sub(r"\s*\([^()]*\)$", "", n)          # "Fusion Core (Unclassified Items)" -> "fusion core"
                if n2 != n and idx.get(n2):
                    ids = idx[n2]
                    st = "exact" if len(ids) == 1 else "multi"
            if not ids:
                fam = [x for k2, v in idx.items() if k2.startswith(n + " (") or k2.startswith(n + " [") for x in v]
                if fam:
                    ids, st = fam, "family"
            g = GENERIC_RE.match(strip_codes(nm))
            if not ids:
                st = "chain" if g else "unresolved"
                if not g:
                    unresolved[nm] += 1
            if g and lv and int(g.group(2)) == lv - 1 and not chain:
                chain = (g.group(1).strip(), lv)
            ingl.append(dict(id=ids[0] if ids else "~" + n, name=strip_codes(nm), qty=q, role=ROLE_ING, match=st,
                             alts=(ids[1:6] if ids else [])))
        title = r["name"]
        scroll = re.match(r"^(.+?)\s*\((?:recipe|công thức)\)$", title, re.I)
        sres = None
        if scroll:
            bn = norm_name(scroll.group(1))
            sres = [x for x in idx.get(bn, []) if x != iid] or \
                [x for k2, v in idx.items() if k2.startswith(bn + " (") and "(recipe)" not in k2 for x in v] or ["~" + bn]
        if sres:
            ingl.append(dict(id=iid, name=title, qty=1, role=ROLE_SCROLL, match="exact", alts=[]))
            res_id = next((x for x in sres if x != iid), sres[0])
            recs.append(dict(key="tooltip:%s" % iid, result=res_id, result_name=scroll.group(1), qty=1, ingredients=ingl,
                             cat="tooltip", conf="medium", origin="tooltip", mechanism="Theo mô tả cuộn công thức",
                             where=dict(function=iid, line=0), evidence=(r.get("desc") or "")[:300], requirements={},
                             note="", plain=True))
            continue
        if chain:
            res_id, res_name = "~" + norm_name("%s cấp %d" % chain), "%s cấp %d" % chain
            ingl.append(dict(id=iid, name=title, qty=1, role=ROLE_SCROLL, match="exact", alts=[]))
            mech = "Bản vẽ %s (Cấp %d) + nguyên liệu → %s (suy ra từ 'Cấp')" % (title, lv, res_name)
            conf = "medium"
        else:
            res_id, res_name, mech, conf = iid, title, "Theo mô tả item", "high" if all(
                i["match"] == "exact" for i in ingl) else "medium"
        recs.append(dict(key="tooltip:%s" % iid, result=res_id, result_name=res_name, qty=1, ingredients=ingl,
                         cat="tooltip", conf=conf, origin="tooltip", mechanism=mech,
                         where=dict(function=r.get("abil", ""), line=r.get("level", 0)),
                         evidence=(r.get("desc") or "")[:300], requirements=dict(other="; ".join(reqs)) if reqs else {},
                         note=""))
    return recs, unresolved


# ================================================================================================ nguon item
_UID_RE = re.compile(r"^[0-9A-Za-z]{4}$")


def is_raw_uid(u):
    """v8.2: rawcode unit 4 ky tu chu/so (dung de tim Shop / quai tren map trong game, F8 'Tim')."""
    return bool(u) and isinstance(u, str) and bool(_UID_RE.match(u))


def _merge_uids(e, uids):
    """v8.2: gop uids (khong trung, giu thu tu) vao 1 ban ghi nguon."""
    lst = e.setdefault("uids", [])
    for u in uids or []:
        if is_raw_uid(u) and u not in lst:
            lst.append(u)
    if not lst:
        e.pop("uids", None)


_TEXT_SRC_HEAD = re.compile(r"^(?:rơi từ|rơi ra từ|bán tại|mua tại|mua ở|dropped by|dropped from|drops? from|drop|sold at|sold by|buy at)\s*:?\s*", re.I)


def unit_name_index(lists):
    """v8.2: {ten unit (thuong, bo ma mau): [rawcode]} de doi nguon chu sang rawcode."""
    idx = {}
    for r in ((lists or {}).get("unit", []) if isinstance(lists, dict) else []):
        nm = strip_codes(r.get("name") or "").strip().lower()
        if nm and is_raw_uid(r.get("id")):
            idx.setdefault(nm, []).append(r["id"])
    return idx


def _text_uids(s, idx):
    """v8.2: nguon chu (tooltip) kieu 'Rơi từ Boss Rồng, Hổ Xà (5%)' -> s['uids'] = rawcode unit co ten khop dung."""
    if not isinstance(s, dict) or s.get("kind") not in ("shop", "drop") or s.get("uids") or not idx:
        return
    body = _TEXT_SRC_HEAD.sub("", strip_codes(s.get("text") or "").strip())
    body = re.sub(r"\([^)]*\)", " ", body)
    uids = []
    for part in re.split(r"\s*(?:,|;|/|\+| và | hoặc | or | and )\s*", body):
        part = part.strip(" .:-").lower()
        for u in idx.get(part, [])[:4]:
            if u not in uids:
                uids.append(u)
    if uids:
        s["uids"] = uids[:10]


def _unit_from_var(v):
    m = re.match(r"gg_unit_(\w{4})_\d+", v or "")
    return m.group(1) if m else None


def profile_shops(files, unit_names):
    """v4.8: 'Sellitems=' / 'Makeitems=' trong profile txt (map SLK 1.27: Units\\*UnitFunc.txt, *UnitStrings.txt,
    war3mapSkin.txt...) -> {unit_id: [item_id]}."""
    out = {}
    for f in files or []:
        name = (getattr(f, "name", "") or "").lower()
        data = getattr(f, "data", None)
        if not data or not name.endswith(".txt") or getattr(f, "status", "ok") != "ok":
            continue
        if b"ellitems" not in data and b"akeitems" not in data:
            continue
        try:
            prof = wc3_slk.parse_profile_txt(data)
        except Exception:  # noqa: BLE001
            continue
        for uid, kv in prof.items():
            for k, v in kv.items():
                if k.lower() in ("sellitems", "makeitems") and v:
                    lst = out.setdefault(uid, [])
                    for x in v.split(","):
                        x = x.strip().strip('"')
                        if len(x) == 4 and x not in lst:
                            lst.append(x)
    return out



# ================================================================ v8.18: RandomDistAddItem voi ti le la ky tu JASS / hex / bieu thuc
def _rd_chance(tok):
    """Ti le cua RandomDistAddItem(item, ti le) -> int > 0, -1 neu la bieu thuc khac 0 (khong ro gia tri), None neu 0/rong.
    Ky tu don JASS la ma ASCII: 'd' = 100, '2' = 50."""
    t = (tok or "").strip()
    while len(t) >= 2 and t[0] == "(" and t[-1] == ")":
        t = t[1:-1].strip()
    if not t:
        return None
    if re.fullmatch(r"\d+", t):
        v = int(t)
        return v if v > 0 else None
    m = re.fullmatch(r"'([^'\\\\]|\\\\.)'", t)
    if m:
        s = m.group(1)
        if len(s) == 2:
            v = {"n": 10, "t": 9, "r": 13}.get(s[1], ord(s[1]))
        else:
            v = ord(s)
        return v if v > 0 else None
    m = re.fullmatch(r"\$([0-9A-Fa-f]+)|0[xX]([0-9A-Fa-f]+)", t)
    if m:
        v = int(m.group(1) or m.group(2), 16)
        return v if v > 0 else None
    if t in ("-1", "false", "null"):
        return None
    return -1


def _rd_item_token(tok, item_ids=None):
    """Doi so item cua RandomDistAddItem: 'Ixxx', $hex, gg_item_*, hoac rawcode thap phan (chi khi thuoc item_ids)."""
    t = (tok or "").strip()
    if t in ("-1", "0", "- 1"):
        return None
    v = lit_id(t)
    if v:
        return v
    if item_ids:
        return dec_id(t, item_ids)
    return None


def _rd_item_ids(objects):
    w3t = (objects or {}).get("w3t") or {}
    out = set()
    for o in (w3t.get("custom") or []) + (w3t.get("original") or []):
        for k in ("new_id", "old_id"):
            if o.get(k):
                out.add(o[k])
    return out


def jass_sources(sc, objects, unit_names, plain_grants, recipe_fns, files=None):
    """-> {item_id: [ {kind, text, ref} ]}"""
    src = collections.defaultdict(list)

    def add(i, kind, text, ref="", uids=None):
        if not i or i.startswith("?"):
            return
        if uids is None and kind == "shop" and is_raw_uid(ref):      # v8.2: shop -> rawcode unit ban do
            uids = [ref]
        e = dict(kind=kind, text=text, ref=ref)
        old = next((x for x in src[i] if x["kind"] == kind and x["text"] == text), None)
        if old is None:                     # v4.8: gop dong trung (nhieu trigger)
            _merge_uids(e, uids)
            src[i].append(e)
        else:
            _merge_uids(old, uids)

    for uid, lst in profile_shops(files, unit_names).items():
        nm = strip_codes(unit_names.get(uid) or uid)
        for x in lst:
            add(x, "shop", "Bán tại %s" % nm, uid)

    # shop: w3u usei / Sellitems
    w3u = (objects or {}).get("w3u") or {}
    for o in (w3u.get("custom") or []) + (w3u.get("original") or []):
        mm = {m["id"]: m.get("value_resolved", m.get("value")) for m in o.get("modifications", [])}
        if "usei" in mm and mm["usei"]:
            uid = o.get("new_id") or o.get("old_id")
            nm = strip_codes(mm.get("unam") or unit_names.get(uid) or uid)
            for x in str(mm["usei"]).split(","):
                add(x.strip(), "shop", "Bán tại %s" % nm, uid)
    rd_items = _rd_item_ids(objects)
    F = sc.F
    fn2unit = collections.defaultdict(list)
    for n in sc.order:
        L = [l.strip() for l in F[n][3]]
        for i, t in enumerate(L):
            if "AddItemToStock" in t:
                m = re.search(r"AddItemToStock(?:BJ)?\(([^,]+),\s*([^,)]+)", t)
                if m:
                    a, b = m.group(1).strip(), m.group(2).strip()
                    iid, holder = (lit_id(a), b) if lit_id(a) else (lit_id(b), a)
                    ut = _unit_from_var(holder)
                    add(iid, "shop", "Bán tại %s" % (unit_names.get(ut, ut) if ut else holder), ut or "")
            m = re.match(r"set (\w+)\s*=\s*CreateUnit\(\w+(?:\([^)]*\))?,\s*('.{4}'|\$[0-9A-Fa-f]+)", t)
            if m:
                ut = lit_id(m.group(2))
                for t2 in L[i + 1:i + 8]:
                    m2 = re.match(r"call TriggerAddAction\(\w+,\s*function (\w+)\)", t2)
                    if m2:
                        fn2unit[m2.group(1)].append(ut)
    # roi: ham *_DropItems / ItemTable* + nhom RandomDist trong ham tao unit
    for n in sc.order:
        L = [l.strip() for l in F[n][3]]
        if "RandomDistAddItem" not in "\n".join(L) and "UnitDropItem" not in "\n".join(L):
            continue
        last_unit, cur = None, None
        for t in L:
            m = re.match(r"set \w+\s*=\s*CreateUnit\(\w+(?:\([^)]*\))?,\s*('.{4}'|\$[0-9A-Fa-f]+)", t)
            if m:
                last_unit = lit_id(m.group(1))
            if t.startswith("call RandomDistReset"):
                cur = []
            m = re.match(r"call\s+RandomDistAddItem\s*\(", t)
            if m and cur is not None:
                rd_args, _ = split_args(t[m.end():])
                if len(rd_args) >= 2:
                    ch = _rd_chance(rd_args[1])
                    if ch is not None:
                        cur.append((_rd_item_token(rd_args[0], rd_items), ch))
            if cur is not None and (t.startswith("call UnitDropItem") or "RandomDistChoose" in t):
                units = fn2unit.get(n) or ([last_unit] if last_unit else [])
                who = ", ".join(strip_codes(unit_names.get(u, u)) for u in units if u) or n
                for iid, ch in cur:
                    if iid:
                        txt = "Rơi từ %s (%d%%)" % (who, ch) if ch > 0 else "Rơi từ %s" % who
                        add(iid, "drop", txt, n, uids=[u for u in units if is_raw_uid(u)])
                cur = None
    # quest / trigger / dat san: lenh cho item khong tieu hao nguyen lieu
    for g in plain_grants:
        fn = g["fn"]
        if g.get("drop_units"):           # v4.8: if GetUnitTypeId(GetDyingUnit())==X [+ ti le] -> CreateItem
            wl = []
            for u in g["drop_units"]:
                w = strip_codes(unit_names.get(u, u))
                if w not in wl:
                    wl.append(w)
            who = ", ".join(wl[:3]) + (" +%d" % (len(wl) - 3) if len(wl) > 3 else "")
            ch = (g.get("req") or {}).get("chance_pct")
            text = "Rơi từ %s" % who + (" (%s%%)" % ch if ch else "")
            for iid in g["results"]:
                add(iid, "drop", text, "%s:%d" % (fn, g["line"]), uids=[u for u in g["drop_units"] if is_raw_uid(u)])
            continue
        if fn in ("main", "CreateAllItems") or fn.startswith("CreateAllItems") or fn.startswith("CreateItemsFor"):
            kind, text = "map", "Đặt sẵn trên map"
        elif re.search(r"quest|explore|reward|boss|loot|chest|secret|treasure", fn, re.I):
            kind, text = "quest", "Thưởng từ trigger %s" % fn
        else:
            kind, text = "trigger", "Tạo bởi trigger %s" % fn
        for iid in g["results"]:
            add(iid, kind, text, "%s:%d" % (fn, g["line"]))
    for n in sc.order:
        if n == "CreateAllItems" or n.startswith("CreateAllItems"):
            for t in F[n][3]:
                m = re.search(r"CreateItem\(\s*('.{4}'|\$[0-9A-Fa-f]+)", t)
                if m:
                    add(lit_id(m.group(1)), "map", "Đặt sẵn trên map", n)
    return src


def text_source(s):
    s = (s or "").strip()
    if not s or re.search(r"\.(blp|mdx|mdl|tga|dds)$", s, re.I):
        return None
    low = s.lower()
    if low.startswith(("rơi từ", "drop", "dropped")):
        kind = "drop"
    elif low.startswith(("mua tại", "bán tại", "sold", "buy")):
        kind = "shop"
    elif low.startswith(("ghép từ", "chế từ", "craft")):
        kind = "craft"
    elif "nhiệm vụ" in low or "quest" in low:
        kind = "quest"
    else:
        kind = "text"
    return dict(kind=kind, text=s, ref="Untip")


# ================================================================================================ CraftDB
def recipe_sig(r):
    ing = sorted((i.get("id") or "~" + norm_name(i.get("name", "")), int(i.get("qty") or 1)) for i in r.get("ingredients", [])
                 if i.get("role") != ROLE_CAT)
    return "%s|%s" % (r.get("result"), ";".join("%s*%d" % x for x in ing))


def _ing_role(iid, name):
    return ROLE_SCROLL if re.search(r"\((?:recipe|công thức)\)|^recipe\b|cuộn công thức", name or "", re.I) else ROLE_ING



_LUA_ITEM = re.compile(r"""\bid\s*=\s*(['"])([A-Za-z0-9]{3,4})\1\s*,\s*(?:--[^\n]*\n\s*)*name\s*=\s*(['"])((?:(?!\3).){1,80})\3""")


def lua_item_table(lua_files, min_items=20):
    """v4.14: {id: ten} tu cac bang Lua dang `{ id = 'A0A', name = '汉中*镇岳战刀', ... }` (id ngay truoc name).
    Chi tra ve khi co >= min_items muc (tranh nham bang le) va moi id chi co 1 ten."""
    out, bad = {}, set()
    for src in (lua_files or {}).values():
        if not isinstance(src, str) or "name" not in src:
            continue
        for m in _LUA_ITEM.finditer(src):
            iid, nm = m.group(2), m.group(4).strip()
            if not nm:
                continue
            if iid in out and out[iid] != nm:
                bad.add(iid)
            out.setdefault(iid, nm)
    for i in bad:
        out.pop(i, None)
    return out if len(out) >= min_items else {}

class CraftDB:
    def __init__(self):
        self.items = {}         # id -> {id, name, icon, kind}
        self.auto = []          # cong thuc tu backend (tinh)
        self.manual = {"recipes": [], "hidden": [], "ai": [], "confirmed": {}}
        self.sources = collections.defaultdict(list)
        self.map_name = ""
        self.map_path = ""
        self.script_sha1 = ""
        self.mode = ""          # 'jass' | 'tooltip' | 'mixed' | ''
        self.stats = {}
        self.unresolved = collections.Counter()
        self.sc = None
        self.manual_path = None
        self._rebuild()

    # ---------- truy cap
    def name(self, iid):
        it = self.items.get(iid)
        if it:
            return it["name"]
        if iid and iid.startswith("~"):
            return iid[1:]
        return iid or "?"

    def icon(self, iid):
        it = self.items.get(iid)
        return it.get("icon") if it else None

    def ensure_item(self, iid, name=None):
        if iid and iid not in self.items:
            self.items[iid] = dict(id=iid, name=name or (iid[1:] if iid.startswith("~") else iid), icon="",
                                   kind="virtual" if iid.startswith(("~", "?")) else "item")
        return self.items.get(iid)

    def _rebuild(self):
        conf = self.manual.get("confirmed") or {}
        for r in self.auto + self.manual.get("recipes", []) + self.manual.get("ai", []):
            c = conf.get(r.get("key")) or conf.get("sig:" + recipe_sig(r))
            if c:
                r["ai_confirmed"] = c
                if "AI xác nhận" not in (r.get("note") or ""):
                    r["note"] = (r.get("note") or "") + "AI xác nhận. "
        hidden = set(self.manual.get("hidden", []))
        replaced = set()
        for r in self.manual.get("recipes", []) + self.manual.get("ai", []):
            replaced.update(r.get("replaces") or [])
        eff = [r for r in self.auto if r["key"] not in hidden and r["key"] not in replaced]
        eff += [r for r in self.manual.get("ai", []) if r["key"] not in hidden and r["key"] not in replaced]
        eff += list(self.manual.get("recipes", []))
        self.recipes = eff
        self.by_result = collections.defaultdict(list)
        self.used_in = collections.defaultdict(list)
        for r in eff:
            self.ensure_item(r["result"], r.get("result_name"))
            self.by_result[r["result"]].append(r)
            for i in r.get("ingredients", []):
                self.ensure_item(i["id"], i.get("name"))
                if r not in self.used_in[i["id"]]:
                    self.used_in[i["id"]].append(r)
        order = {"manual": 0, "ai": 1, "backend": 2, "tooltip": 2}
        cr = {"high": 0, "medium": 1, "low": 2}
        for k in self.by_result:
            self.by_result[k].sort(key=lambda r: (order.get(r.get("origin"), 3), cr.get(r.get("conf"), 1)))

    def recipe(self, key):
        return next((r for r in self.recipes if r["key"] == key), None) or \
            next((r for r in self.auto if r["key"] == key), None)

    def recipes_for(self, iid):
        return self.by_result.get(iid, [])

    def finals(self):
        """thanh pham cuoi: la ket qua, khong la nguyen lieu (mat) cua cong thuc khac."""
        return [i for i in self.by_result if not any(x.get("role") != ROLE_CAT for r in self.used_in.get(i, [])
                                                     for x in r["ingredients"] if x["id"] == i)]

    def intermediates(self):
        return [i for i in self.by_result if i not in set(self.finals())]

    def uncertain(self):
        return [i for i, rs in self.by_result.items() if rs and rs[0].get("conf") != "high" and rs[0].get("origin") != "manual"]

    # ---------- cay / tong nguyen lieu
    def tree(self, iid, qty=1, depth=0, seen=None, max_depth=8, choice=None):
        """-> {id, qty, recipe(key|None), children[...], cycle}. choice: {result_id: recipe_key}"""
        seen = set(seen or ())
        node = dict(id=iid, qty=qty, recipe=None, children=[], cycle=iid in seen, role=ROLE_ING)
        if node["cycle"] or depth >= max_depth:
            return node
        rs = self.recipes_for(iid)
        if not rs:
            return node
        r = rs[0]
        if choice and choice.get(iid):
            r = next((x for x in rs if x["key"] == choice[iid]), r)
        node["recipe"] = r["key"]
        node["n_recipes"] = len(rs)
        for ing in r["ingredients"]:
            ch = self.tree(ing["id"], int(ing.get("qty") or 1), depth + 1, seen | {iid}, max_depth, choice)
            ch["role"] = ing.get("role", ROLE_ING)
            node["children"].append(ch)
        return node

    def base_materials(self, iid, choice=None):
        """tong nguyen lieu goc (khong tinh cuon cong thuc / xuc tac) -> [(id, qty)], [(scroll id, qty)]"""
        tot, scrolls = collections.Counter(), collections.Counter()

        def go(n, mul):
            for c in n["children"]:
                q = c["qty"] * mul
                if c["role"] == ROLE_SCROLL:
                    scrolls[c["id"]] += q
                elif c["role"] == ROLE_CAT:
                    continue
                elif c["children"]:
                    go(c, q)
                else:
                    tot[c["id"]] += q
        t = self.tree(iid, choice=choice)
        go(t, 1)
        return sorted(tot.items(), key=lambda x: (-x[1], self.name(x[0]))), sorted(scrolls.items())

    def depth(self, iid):
        def d(n):
            return 1 + max((d(c) for c in n["children"]), default=0) if n["children"] else 0
        return d(self.tree(iid))

    def item_sources(self, iid):
        out = list(self.sources.get(iid, []))
        for r in self.recipes_for(iid):
            nm = ", ".join(self.name(i["id"]) for i in r["ingredients"] if i.get("role") == ROLE_ING)
            out.insert(0, dict(kind="craft", text="Ghép từ %s" % nm if nm else "Ghép", ref=r["key"]))
        return out

    # ---------- sua tay (luu theo map)
    def load_manual(self, path):
        self.manual_path = path
        self.manual = {"recipes": [], "hidden": [], "ai": [], "confirmed": {}}
        if path and os.path.isfile(path):
            try:
                d = json.load(open(path, encoding="utf-8"))
                for k in ("recipes", "hidden", "ai"):
                    if isinstance(d.get(k), list):
                        self.manual[k] = d[k]
                if isinstance(d.get("confirmed"), dict):
                    self.manual["confirmed"] = d["confirmed"]
            except Exception:  # noqa: BLE001
                pass
        self._rebuild()

    def save_manual(self, path=None):
        path = path or self.manual_path
        if not path:
            return None
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        d = dict(version=FORMAT_VERSION, map=self.map_name, script_sha1=self.script_sha1, saved=time.strftime("%Y-%m-%d %H:%M:%S"),
                 note="Ghép đồ - công thức sửa tay / AI đã nhận. Bản sửa tay luôn thắng khi quét lại.", **self.manual)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(path + ".tmp", path)
        self.manual_path = path
        return path

    def set_manual(self, rec, replaces=None):
        rec = dict(rec)
        rec["origin"] = "manual"
        rec["conf"] = "high"
        rec.setdefault("cat", "manual")
        if not rec.get("key") or not rec["key"].startswith("manual:"):
            rec["key"] = "manual:%s" % hashlib.sha1(("%s|%s" % (recipe_sig(rec), time.time())).encode()).hexdigest()[:12]
        if replaces:
            rec["replaces"] = sorted(set((rec.get("replaces") or []) + [k for k in replaces if not k.startswith("manual:")]))
        self.manual["recipes"] = [r for r in self.manual["recipes"] if r["key"] != rec["key"]] + [rec]
        self._rebuild()
        return rec

    def delete_recipe(self, key):
        if key.startswith("manual:"):
            self.manual["recipes"] = [r for r in self.manual["recipes"] if r["key"] != key]
        elif key.startswith("ai:"):
            self.manual["ai"] = [r for r in self.manual["ai"] if r["key"] != key]
        elif key not in self.manual["hidden"]:
            self.manual["hidden"].append(key)
        self._rebuild()

    def restore_backend(self, result_id):
        """bo moi ban sua tay / an cho ket qua nay -> quay ve ban backend"""
        keys = {r["key"] for r in self.auto if r["result"] == result_id}
        self.manual["recipes"] = [r for r in self.manual["recipes"] if r["result"] != result_id]
        self.manual["hidden"] = [k for k in self.manual["hidden"] if k not in keys]
        self._rebuild()

    def confirm_ai(self, rec, by=""):
        """v4.7: danh dau 'AI xac nhan' cho cong thuc (backend / sua tay) - luu theo key VA chu ky nguyen lieu
        (key backend doi khi map doi nhung cong thuc giong het van giu dau)."""
        if not rec:
            return
        c = dict(at=time.strftime("%Y-%m-%d %H:%M:%S"), by=by or "")
        self.manual.setdefault("confirmed", {})[rec["key"]] = c
        self.manual["confirmed"]["sig:" + recipe_sig(rec)] = c
        rec["ai_confirmed"] = c
        if "AI xác nhận" not in (rec.get("note") or ""):
            rec["note"] = (rec.get("note") or "") + "AI xác nhận. "
        self._rebuild()

    def accept_ai(self, recs):
        have = {r["key"] for r in self.manual["ai"]}
        for r in recs:
            r = dict(r, origin="ai")
            if r["key"] not in have:
                self.manual["ai"].append(r)
        self._rebuild()

    def counts(self):
        rs = self.recipes
        return dict(total=len(rs), high=sum(1 for r in rs if r.get("conf") == "high"),
                    uncertain=sum(1 for r in rs if r.get("conf") != "high"),
                    manual=sum(1 for r in rs if r.get("origin") == "manual"),
                    ai=sum(1 for r in rs if r.get("origin") == "ai"),
                    finals=len(self.finals()), inter=len(self.intermediates()),
                    by_cat=dict(collections.Counter(r.get("cat") for r in rs)))


def _fail_note(r, names):
    """v4.8: ghi chu that bai mat nguyen lieu (ren co ti le)."""
    if not r.get("lost_on_fail"):
        return ""
    return "Thất bại vẫn mất: %s. " % ", ".join(names.get(i, i) for i in r["lost_on_fail"])


def manual_path_for(output_dir):
    return os.path.join(output_dir, MANUAL_FILE) if output_dir else None


def build(res, output_dir=None, log=None):
    """AnalysisResult -> CraftDB (backend tinh + lop sua tay neu co)."""
    log = log or (lambda m: None)
    db = CraftDB()
    lists = res.lists or {}
    db.map_name = os.path.basename(getattr(res, "map_path", "") or "")
    db.map_path = getattr(res, "map_path", "") or ""   # v8.3: wc3_craft_pld doc lai Units\AbilityData.slk (chon ability 'cho')
    text = norm_newlines(getattr(res, "script_text", "") or "")
    db.script_sha1 = hashlib.sha1(text.encode("utf-8", "replace")).hexdigest() if text else ""
    names = {}
    for r in lists.get("item", []):
        nm = strip_codes(r.get("name") or r["id"])
        db.items[r["id"]] = dict(id=r["id"], name=nm, icon=r.get("icon") or "", kind="item")
        names[r["id"]] = nm
    unit_names = {r["id"]: strip_codes(r.get("name") or r["id"]) for r in lists.get("unit", [])}
    auto = []
    # 1) JASS
    sname = (getattr(res, "script_name", "") or "").lower()
    if text and not sname.endswith(".lua") and "endfunction" in text:
        try:
            sc = Script(text)
            db.sc = sc
            recs, plain = jass_recipes(sc, names)
            treg = registry_recipes(sc, names)
            try:                    # v4.24: bang dang ky kieu void 'them nguyen lieu' (Masin RPG Newborn)
                tapp = append_registry_recipes(sc, names)
            except Exception as e:  # noqa: BLE001
                tapp = []
                log("[!] Ghép đồ (bảng đăng ký kiểu thêm nguyên liệu): %s" % e)
            if tapp:
                have = {(tuple(sorted(r["results"])), tuple(sorted(r["ingredients"].items()))) for r in recs + treg}
                tapp = [r for r in tapp if (tuple(sorted(r["results"])), tuple(sorted(r["ingredients"].items()))) not in have]
                if tapp:
                    log("[Ghép đồ] Bảng đăng ký kiểu 'thêm nguyên liệu': %d công thức (hàm %s)"
                        % (len(tapp), ", ".join(sorted({r["reg_fn"] for r in tapp}))))
                    treg = treg + tapp
            try:
                tcsv = csv_recipes(sc, names)
            except Exception as e:  # noqa: BLE001
                tcsv = []
                log("[!] Ghép đồ (bảng CSV): %s" % e)
            if tcsv:
                have = {(tuple(sorted(r["results"])), tuple(sorted(r["ingredients"].items()))) for r in recs + treg}
                tcsv = [r for r in tcsv if (tuple(sorted(r["results"])), tuple(sorted(r["ingredients"].items()))) not in have]
                log("[Ghép đồ] Bảng công thức dạng chuỗi CSV: %d công thức (hàm %s)"
                    % (len(tcsv), ", ".join(sorted({r["reg_fn"] for r in tcsv}))))
                treg = treg + tcsv
            try:
                tlife = life_index_upgrades(sc, names, item_stats(res))
            except Exception as e:  # noqa: BLE001
                tlife = []
                log("[!] Ghép đồ (chuỗi nâng cấp theo máu item): %s" % e)
            if tlife:
                have = {(tuple(sorted(r["results"])), tuple(sorted(r["ingredients"].items()))) for r in recs + treg}
                tlife = [r for r in tlife if (tuple(sorted(r["results"])), tuple(sorted(r["ingredients"].items()))) not in have]
                log("[Ghép đồ] Chuỗi nâng cấp theo máu item: %d công thức (hàm %s)"
                    % (len(tlife), ", ".join(sorted({r["reg_fn"] for r in tlife}))))
                recs += tlife
            try:                    # v8.9: RecipeSYS theo chu ky ham (integer x6 + ket qua)
                tsig = sig_recipes(sc, names)
            except Exception as e:  # noqa: BLE001
                tsig = []
                log("[!] Ghép đồ (RecipeSYS theo chữ ký hàm): %s" % e)
            if tsig:
                have = {(tuple(sorted(r["results"])), tuple(sorted(r["ingredients"].items()))) for r in recs + treg}
                tsig = [r for r in tsig if (tuple(sorted(r["results"])), tuple(sorted(r["ingredients"].items()))) not in have]
                if tsig:
                    log("[Ghép đồ] RecipeSYS theo chữ ký hàm: %d công thức (hàm %s)"
                        % (len(tsig), ", ".join(sorted({r["reg_fn"] for r in tsig}))))
                    treg = treg + tsig
            for lbl, fnx in (("bảng tham số (kết quả, thợ, công thức, cặp nguyên liệu/số lượng)",
                              lambda: plist_recipes(sc, names, unit_names)),
                             ("mảng song song cùng chỉ số", lambda: parallel_array_recipes(sc, names)),
                             ("gán biến + gọi hàm đăng ký", lambda: setcall_recipes(sc, names))):
                try:                # v8.10
                    tx = fnx()
                except Exception as e:  # noqa: BLE001
                    tx = []
                    log("[!] Ghép đồ (%s): %s" % (lbl, e))
                if tx:
                    have = {(tuple(sorted(r["results"])), tuple(sorted(r["ingredients"].items()))) for r in recs + treg}
                    tx = [r for r in tx if (tuple(sorted(r["results"])), tuple(sorted(r["ingredients"].items()))) not in have]
                    if tx:
                        log("[Ghép đồ] Công thức %s: %d công thức (hàm %s)"
                            % (lbl, len(tx), ", ".join(sorted({r["reg_fn"] for r in tx}))))
                        treg = treg + tx
            for lbl, fnx in (("theo chỉ số mảng item", lambda: index_var_recipes(sc, names)),
                             ("nâng cấp theo ô hành trang", lambda: slot_upgrade_recipes(sc, names))):
                try:                # v8.13
                    tx = fnx()
                except Exception as e:  # noqa: BLE001
                    tx = []
                    log("[!] Ghép đồ (công thức %s): %s" % (lbl, e))
                if tx:
                    have = {(tuple(sorted(r["results"])), tuple(sorted(r["ingredients"].items()))) for r in recs + treg}
                    tx = [r for r in tx if (tuple(sorted(r["results"])), tuple(sorted(r["ingredients"].items()))) not in have]
                    if tx:
                        log("[Ghép đồ] Công thức %s: %d công thức (hàm %s)"
                            % (lbl, len(tx), ", ".join(sorted({r["reg_fn"] for r in tx}))))
                        treg = treg + tx
            if treg:
                log("[Ghép đồ] Bảng công thức đăng ký trong script: %d công thức (hàm %s)"
                    % (len(treg), ", ".join(sorted({r["reg_fn"] for r in treg}))))
                recs += treg
            recipe_fns = set()
            for r in recs:
                recipe_fns.add(r["fn"])
                for rid, rq in r["results"].items():
                    ings = []
                    for iid, q in r["ingredients"].items():
                        nm = names.get(iid, iid if not iid.startswith("?") else iid[1:])
                        ings.append(dict(id=iid, name=nm, qty=q, role=_ing_role(iid, nm)))
                    for iid in r["needs"]:
                        if iid not in r["ingredients"] and iid not in r["results"] and not iid.startswith("?"):
                            ings.append(dict(id=iid, name=names.get(iid, iid), qty=1, role=ROLE_CAT))
                    req = {}
                    rq0 = r.get("req") or {}
                    for k in ("gold", "lumber", "level", "chance_pct"):
                        if rq0.get(k):
                            req[k] = rq0[k]
                    if rq0.get("shop") or rq0.get("button"):
                        sh = strip_codes(unit_names.get(rq0.get("shop"), rq0.get("shop") or "")) if rq0.get("shop") else ""
                        bt = names.get(rq0.get("button"), rq0.get("button") or "") if rq0.get("button") else ""
                        req["shop"] = sh + (" (nút: %s)" % bt if bt else "") if sh else ("nút: %s" % bt)
                        req["shop_id"], req["button_id"] = rq0.get("shop") or "", rq0.get("button") or ""
                    if r["other_conds"]:
                        req["other"] = "; ".join(r["other_conds"])[:240]
                    reg = next((m.group(0) for s in r["other_conds"] for m in [re.search(r"gg_rct_\w+", s)] if m), None)
                    if reg:
                        req["region"] = reg
                    if r.get("outcomes"):
                        known = [names.get(o, o) for o in r["outcomes"] if not o.startswith("?")]
                        req["outcomes"] = [o for o in r["outcomes"] if not o.startswith("?")][:60]
                        req["other"] = ("Kết quả có thể: " + ", ".join(known[:25]) + (" …" if len(known) > 25 else "")
                                        + ("; " + req["other"] if req.get("other") else ""))[:600]
                    auto.append(dict(key="backend:%s:%d:%s" % (r["fn"], r["line"], rid), result=rid,
                                     result_name=("Quy tắc động · %s" % r["fn"]) if rid.startswith("?rule:") else names.get(rid, rid), qty=rq, ingredients=ings, cat=r["cat"],
                                     conf=r["conf"], origin="backend", mechanism=r.get("mech") or CAT_LABEL.get(r["cat"], r["cat"]),
                                     where=dict(function=r["fn"], line=r["line"]), evidence=_evidence(sc, r["line"]),
                                     requirements=req, events=r["ev"], note=_fail_note(r, names)))
            for i, l in jass_sources(sc, res.objects, unit_names, plain, recipe_fns, files=res.files or []).items():
                db.sources[i] += l
            try:
                drops = registry_drops(sc, unit_names, set(names))
                try:                            # v8.10: ham dang ky roi do dang danh sach (unit, ti le, item, ...)
                    pd = plist_drops(sc, unit_names, set(names))
                except Exception as e:  # noqa: BLE001
                    pd = {}
                    log("[!] Ghép đồ (bảng rơi dạng tham số): %s" % e)
                if pd:
                    drops = {k: list(v) for k, v in drops.items()}
                    for i, lst in pd.items():
                        for x in lst:
                            if x not in drops.setdefault(i, []):
                                drops[i].append(x)
                    log("[Ghép đồ] Bảng rơi dạng tham số (unit, tỉ lệ, item ...): %d item" % len(pd))
                for i, lst in drops.items():
                    for u, p in lst:
                        t = "Rơi từ %s (%s%%)" % (unit_names.get(u, u), ("%g" % p))
                        old = next((x for x in db.sources[i] if x["text"] == t), None)
                        if old is None:
                            old = dict(kind="drop", text=t, ref=u)
                            db.sources[i].append(old)
                        _merge_uids(old, [u])       # v8.2: rawcode quai roi do (bang dang ky BEGIN/ADDDROP)
                if drops:
                    log("[Ghép đồ] Bảng rơi đăng ký trong script: %d item" % len(drops))
            except Exception as e:  # noqa: BLE001
                log("[!] Ghép đồ (bảng rơi): %s" % e)
            try:                                # v8.8: trigger chet GUI/JASS (loai unit chet -> tao item)
                dd = death_drops(sc, unit_names, set(names))
                for i, us in dd.items():
                    us = [u for u in us if is_raw_uid(u)]
                    # v8.8: bo unit da co nguon roi (kem % / cung trigger) -> tranh ghi trung "Roi tu ..."
                    known = {u for x in db.sources[i] if isinstance(x, dict) and x.get("kind") == "drop"
                             and x.get("ref") != "death-trigger" for u in (x.get("uids") or [])}
                    us = [u for u in us if u not in known]
                    if not us:
                        continue
                    wl = list(dict.fromkeys(strip_codes(unit_names.get(u, u)) for u in us))
                    t = "Rơi từ %s" % (", ".join(wl[:3]) + (" +%d" % (len(wl) - 3) if len(wl) > 3 else ""))
                    old_e = next((x for x in db.sources[i] if x.get("kind") == "drop" and x["text"] == t), None)
                    if old_e is None:
                        old_e = dict(kind="drop", text=t, ref="death-trigger")
                        db.sources[i].append(old_e)
                    _merge_uids(old_e, us)
                if dd:
                    log("[Ghép đồ] Trigger quái/Boss chết tạo item: %d item" % len(dd))
            except Exception as e:  # noqa: BLE001
                log("[!] Ghép đồ (trigger chết): %s" % e)
            try:                                # v8.11: bang roi nhieu lop (chi so item -> pool/nhom -> trigger chet Boss / loai quai)
                ld = layered_drops(sc, unit_names, set(names))
                n_ld = 0
                for i, us in ld.items():
                    us = [u for u in us if is_raw_uid(u)]
                    known = {u for x in db.sources[i] if isinstance(x, dict) and x.get("kind") == "drop"
                             for u in (x.get("uids") or [])}
                    us = [u for u in us if u not in known]
                    if not us:
                        continue
                    wl = list(dict.fromkeys(strip_codes(unit_names.get(u, u)) for u in us))
                    t = "Rơi từ %s" % (", ".join(wl[:3]) + (" +%d" % (len(wl) - 3) if len(wl) > 3 else ""))
                    old_e = next((x for x in db.sources[i] if x.get("kind") == "drop" and x["text"] == t), None)
                    if old_e is None:
                        old_e = dict(kind="drop", text=t, ref="layered-drop")
                        db.sources[i].append(old_e)
                    _merge_uids(old_e, us)
                    n_ld += 1
                if n_ld:
                    log("[Ghép đồ] Bảng rơi nhiều lớp (Boss/loại quái): %d item" % n_ld)
            except Exception as e:  # noqa: BLE001
                log("[!] Ghép đồ (bảng rơi nhiều lớp): %s" % e)
            for _lbl, _ref, _fnx in (("Unit dat san gan trigger chet (RandomDistAddItem)", "we-unit-death",
                                      lambda: we_unit_death_drops(sc, unit_names, set(names))),
                                     ("Drop set cua unit dat san (war3mapUnits.doo)", "doo-drop",
                                      lambda: doo_unit_drops(getattr(res, "map_path", None), unit_names, set(names),
                                                             playable_hero_types(sc, unit_names)))):
                try:                            # v8.12
                    wd = _fnx()
                    n_wd = 0
                    for i, us in wd.items():
                        if i not in names:
                            continue
                        us = [u for u in us if is_raw_uid(u)]
                        known = {u for x in db.sources[i] if isinstance(x, dict) and x.get("kind") == "drop"
                                 for u in (x.get("uids") or [])}
                        us = [u for u in us if u not in known]
                        if not us:
                            continue
                        wl = list(dict.fromkeys(strip_codes(unit_names.get(u, u)) for u in us))
                        t = "Rơi từ %s" % (", ".join(wl[:3]) + (" +%d" % (len(wl) - 3) if len(wl) > 3 else ""))
                        old_e = next((x for x in db.sources[i] if x.get("kind") == "drop" and x["text"] == t), None)
                        if old_e is None:
                            old_e = dict(kind="drop", text=t, ref=_ref)
                            db.sources[i].append(old_e)
                        _merge_uids(old_e, us)
                        n_wd += 1
                    if n_wd:
                        log("[Ghép đồ] %s: %d item" % (_lbl, n_wd))
                except Exception as e:  # noqa: BLE001
                    log("[!] Ghép đồ (%s): %s" % (_lbl, e))
            try:                                # v8.14: Boss chet nap pool item vao mang -> CreateItem(mang[ngau nhien])
                pdd = pool_death_drops(sc, unit_names, set(names))
                n_pdd = 0
                for i, us in pdd.items():
                    if i not in names:
                        continue
                    us = [u for u in us if is_raw_uid(u)]
                    known = {u for x in db.sources[i] if isinstance(x, dict) and x.get("kind") == "drop"
                             for u in (x.get("uids") or [])}
                    us = [u for u in us if u not in known]
                    if not us:
                        continue
                    wl = list(dict.fromkeys(strip_codes(unit_names.get(u, u)) for u in us))
                    t = "Rơi từ %s" % (", ".join(wl[:3]) + (" +%d" % (len(wl) - 3) if len(wl) > 3 else ""))
                    old_e = next((x for x in db.sources[i] if x.get("kind") == "drop" and x["text"] == t), None)
                    if old_e is None:
                        old_e = dict(kind="drop", text=t, ref="pool-death")
                        db.sources[i].append(old_e)
                    _merge_uids(old_e, us)
                    n_pdd += 1
                if n_pdd:
                    log("[Ghép đồ] Boss chết rơi đồ từ pool mảng: %d item" % n_pdd)
            except Exception as e:  # noqa: BLE001
                log("[!] Ghép đồ (pool mảng khi Boss chết): %s" % e)
            try:                                # v8.14: mang item toan cuc + CreateItem(arr[GetRandomInt(lo, hi)]) trong trigger chet
                pdd = range_pool_drops(sc, unit_names, set(names))
                n_pdd = 0
                for i, us in pdd.items():
                    if i not in names:
                        continue
                    us = [u for u in us if is_raw_uid(u)]
                    known = {u for x in db.sources[i] if isinstance(x, dict) and x.get("kind") == "drop"
                             for u in (x.get("uids") or [])}
                    us = [u for u in us if u not in known]
                    if not us:
                        continue
                    wl = list(dict.fromkeys(strip_codes(unit_names.get(u, u)) for u in us))
                    t = "Rơi từ %s" % (", ".join(wl[:3]) + (" +%d" % (len(wl) - 3) if len(wl) > 3 else ""))
                    old_e = next((x for x in db.sources[i] if x.get("kind") == "drop" and x["text"] == t), None)
                    if old_e is None:
                        old_e = dict(kind="drop", text=t, ref="range-pool")
                        db.sources[i].append(old_e)
                    _merge_uids(old_e, us)
                    n_pdd += 1
                if n_pdd:
                    log("[Ghép đồ] Boss/quái chết rơi đồ từ mảng toàn cục theo khoảng GetRandomInt: %d item" % n_pdd)
            except Exception as e:  # noqa: BLE001
                log("[!] Ghép đồ (mảng toàn cục theo khoảng): %s" % e)
            try:                                # v8.15: diem chet GetUnitLoc(GetDyingUnit()) -> CreateItemLoc('Ixxx', diem)
                dld = dying_loc_drops(sc, unit_names, set(names))
                n_dld = 0
                for i in sorted(dld):
                    if i not in names:
                        continue
                    vals = dld[i]
                    us = sorted(u for u in vals if u and is_raw_uid(u))
                    generic = any(u is None for u in vals)
                    if us:
                        known = {u for x in db.sources[i] if isinstance(x, dict) and x.get("kind") == "drop"
                                 for u in (x.get("uids") or [])}
                        us = [u for u in us if u not in known]
                        if us:
                            wl = list(dict.fromkeys(strip_codes(unit_names.get(u, u)) for u in us))
                            t = "Rơi từ %s" % (", ".join(wl[:3]) + (" +%d" % (len(wl) - 3) if len(wl) > 3 else ""))
                            old_e = next((x for x in db.sources[i] if x.get("kind") == "drop" and x["text"] == t), None)
                            if old_e is None:
                                old_e = dict(kind="drop", text=t, ref="dying-loc")
                                db.sources[i].append(old_e)
                            _merge_uids(old_e, us)
                            n_dld += 1
                    if generic and not any(isinstance(x, dict) and x.get("kind") == "drop" for x in db.sources[i]):
                        db.sources[i].append(dict(kind="drop", text="Rơi khi quái chết (bảng rơi chung)", ref="dying-loc"))
                        n_dld += 1
                if n_dld:
                    log("[Ghép đồ] Rơi đồ tại vị trí quái/Boss chết (biến điểm): %d item" % n_dld)
            except Exception as e:  # noqa: BLE001
                log("[!] Ghép đồ (điểm quái chết): %s" % e)
            try:                                # v8.16: loai unit chet qua bien integer cuc bo + nhom hashtable + wrapper/mang cuc bo
                tad = typed_alias_drops(sc, unit_names, set(names))
                n_tad = 0
                for i in sorted(tad):
                    if i not in names:
                        continue
                    us = sorted(u for u in tad[i] if is_raw_uid(u))
                    known = {u for x in db.sources[i] if isinstance(x, dict) and x.get("kind") == "drop"
                             for u in (x.get("uids") or [])}
                    us = [u for u in us if u not in known]
                    if not us:
                        continue
                    wl = list(dict.fromkeys(strip_codes(unit_names.get(u, u)) for u in us))
                    t = "Rơi từ %s" % (", ".join(wl[:3]) + (" +%d" % (len(wl) - 3) if len(wl) > 3 else ""))
                    old_e = next((x for x in db.sources[i] if x.get("kind") == "drop" and x["text"] == t), None)
                    if old_e is None:
                        old_e = dict(kind="drop", text=t, ref="typed-alias")
                        db.sources[i].append(old_e)
                    _merge_uids(old_e, us)
                    n_tad += 1
                if n_tad:
                    log("[Ghép đồ] Trigger chết theo biến loại unit / nhóm hashtable: %d item" % n_tad)
            except Exception as e:  # noqa: BLE001
                log("[!] Ghép đồ (biến loại unit chết): %s" % e)
            try:                                # v8.17: bang roi dang ky vao hashtable theo loai unit (doc lai khi chet)
                hrd = ht_registry_drops(sc, unit_names, set(names))
                n_hrd = 0
                for i in sorted(hrd):
                    if i not in names:
                        continue
                    us = sorted(u for u in hrd[i] if is_raw_uid(u))
                    known = {u for x in db.sources[i] if isinstance(x, dict) and x.get("kind") == "drop"
                             for u in (x.get("uids") or [])}
                    us = [u for u in us if u not in known]
                    if not us:
                        continue
                    wl = list(dict.fromkeys(strip_codes(unit_names.get(u, u)) for u in us))
                    t = "Rơi từ %s" % (", ".join(wl[:3]) + (" +%d" % (len(wl) - 3) if len(wl) > 3 else ""))
                    old_e = next((x for x in db.sources[i] if x.get("kind") == "drop" and x["text"] == t), None)
                    if old_e is None:
                        old_e = dict(kind="drop", text=t, ref="ht-registry")
                        db.sources[i].append(old_e)
                    _merge_uids(old_e, us)
                    n_hrd += 1
                if n_hrd:
                    log("[Ghép đồ] Bảng rơi đăng ký vào hashtable theo loại unit: %d item" % n_hrd)
            except Exception as e:  # noqa: BLE001
                log("[!] Ghép đồ (bảng rơi hashtable theo loại unit): %s" % e)
            try:                                # v8.19: mang item toan cuc doc theo chi so hex/ky tu hoac Boss so sanh qua bien unit
                iad = indexed_array_drops(sc, unit_names, set(names))
                n_iad = 0
                for i in sorted(iad):
                    if i not in names:
                        continue
                    us = sorted(u for u in iad[i] if is_raw_uid(u))
                    known = {u for x in db.sources[i] if isinstance(x, dict) and x.get("kind") == "drop"
                             for u in (x.get("uids") or [])}
                    us = [u for u in us if u not in known]
                    if not us:
                        continue
                    wl = list(dict.fromkeys(strip_codes(unit_names.get(u, u)) for u in us))
                    t = "Rơi từ %s" % (", ".join(wl[:3]) + (" +%d" % (len(wl) - 3) if len(wl) > 3 else ""))
                    old_e = next((x for x in db.sources[i] if x.get("kind") == "drop" and x["text"] == t), None)
                    if old_e is None:
                        old_e = dict(kind="drop", text=t, ref="indexed-array")
                        db.sources[i].append(old_e)
                    _merge_uids(old_e, us)
                    n_iad += 1
                if n_iad:
                    log("[Ghép đồ] Boss/quái chết rơi đồ từ mảng item theo chỉ số: %d item" % n_iad)
            except Exception as e:  # noqa: BLE001
                log("[!] Ghép đồ (mảng item theo chỉ số): %s" % e)
            try:                                # v8.20: Boss chet bat trigger roi do (vao rect) hoac dat co boolean cho trigger do
                dbd = deferred_boss_drops(sc, unit_names, set(names))
                n_dbd = 0
                for i in sorted(dbd):
                    if i not in names:
                        continue
                    us = sorted(u for u in dbd[i] if is_raw_uid(u))
                    known = {u for x in db.sources[i] if isinstance(x, dict) and x.get("kind") == "drop"
                             for u in (x.get("uids") or [])}
                    us = [u for u in us if u not in known]
                    if not us:
                        continue
                    wl = list(dict.fromkeys(strip_codes(unit_names.get(u, u)) for u in us))
                    t = "Rơi từ %s" % (", ".join(wl[:3]) + (" +%d" % (len(wl) - 3) if len(wl) > 3 else ""))
                    old_e = next((x for x in db.sources[i] if x.get("kind") == "drop" and x["text"] == t), None)
                    if old_e is None:
                        old_e = dict(kind="drop", text=t, ref="deferred-boss")
                        db.sources[i].append(old_e)
                    _merge_uids(old_e, us)
                    n_dbd += 1
                if n_dbd:
                    log("[Ghép đồ] Boss chết bật trigger rơi đồ khi vào vùng: %d item" % n_dbd)
            except Exception as e:  # noqa: BLE001
                log("[!] Ghép đồ (Boss bật trigger rơi đồ): %s" % e)
            try:                                # v8.9: death-trigger theo bien unit -> gan uid cho nguon roi ref=ham action
                fa = unit_death_actions(sc)
                nfix = 0
                for i, lst in db.sources.items():
                    for x in lst:
                        if isinstance(x, dict) and x.get("kind") == "drop" and not x.get("uids") and x.get("ref") in fa:
                            us = [u for u in fa[x["ref"]] if is_raw_uid(u)]
                            if not us:
                                continue
                            _merge_uids(x, us)
                            pre = "Rơi từ %s" % x["ref"]
                            if x["text"].startswith(pre + " ") or x["text"] == pre:
                                wl = list(dict.fromkeys(strip_codes(unit_names.get(u, u)) for u in us))
                                nt = "Rơi từ %s" % (", ".join(wl[:3]) + (" +%d" % (len(wl) - 3) if len(wl) > 3 else ""))                                     + x["text"][len(pre):]
                                if not any(y is not x and y.get("text") == nt for y in lst if isinstance(y, dict)):
                                    x["text"] = nt
                            nfix += 1
                if nfix:
                    log("[Ghép đồ] Trigger chết theo biến unit: gắn quái cho %d nguồn rơi" % nfix)
            except Exception as e:  # noqa: BLE001
                log("[!] Ghép đồ (trigger chết theo biến unit): %s" % e)
            log("[Ghép đồ] JASS: %d công thức, %d lệnh tạo item khác" % (len(recs), len(plain)))
            db.mode = "jass"
        except Exception as e:  # noqa: BLE001
            log("[!] Ghép đồ (JASS): %s" % e)
    # 2) tooltip (ability nhieu level / item co "Cong thuc:")
    try:
        titems = tooltip_items(res.files or [], getattr(res, "wts", None))
        uidx = unit_name_index(lists)
        plain_items = {i: dict(name=n, desc="") for i, n in names.items()}
        for r in lists.get("item", []):
            d = strip_codes(r.get("description") or "")
            if RECIPE_MARK.search(d):
                titems.setdefault(r["id"], dict(id=r["id"], name=names[r["id"]], desc=d, src="", icon=r.get("icon") or "",
                                                abil="", level=0))
        for iid, it in titems.items():
            if iid not in db.items:
                db.items[iid] = dict(id=iid, name=it["name"], icon=it.get("icon") or "", kind="tooltip",
                                     desc=it.get("desc", ""))
            s = text_source(it.get("src"))
            if s:
                _text_uids(s, uidx)              # v8.2: "Rơi từ <ten unit>" -> rawcode unit (neu ten khop dung 1 unit)
                db.sources[iid].append(s)
        trec, unres = tooltip_recipes({k: v for k, v in titems.items()},
                                      {k: v for k, v in plain_items.items() if k not in titems})
        db.unresolved = unres
        # mo ta cuon "(Recipe)" cua map JASS: dung de doi chieu backend; chi them khi backend khong co ket qua do
        by_res = collections.defaultdict(list)
        for r in auto:
            by_res[r["result"]].append(r)
        keep, n_ok, n_diff = [], 0, 0
        for t in trec:
            if t["result"] in by_res:
                ts = {i["id"] for i in t["ingredients"] if i["role"] == ROLE_ING}
                hit = next((b for b in by_res[t["result"]] if ts <= {i["id"] for i in b["ingredients"]}), None)
                if hit:
                    n_ok += 1
                    hit["note"] = (hit.get("note") or "") + "Khớp mô tả %s. " % db.name(t["where"]["function"])
                    if hit["conf"] == "medium":
                        hit["conf"] = "high"
                else:
                    n_diff += 1
                continue
            keep.append(t)
        if n_ok or n_diff:
            log("[Ghép đồ] Mô tả cuộn công thức: %d khớp backend, %d khác" % (n_ok, n_diff))
        db.stats_tooltip_check = dict(match=n_ok, diff=n_diff)
        trec = keep
        if trec:
            log("[Ghép đồ] Tooltip: %d công thức (%d tên nguyên liệu chưa khớp)" % (len(trec), sum(unres.values())))
            db.mode = "mixed" if auto else "tooltip"
        auto += trec
    except Exception as e:  # noqa: BLE001
        log("[!] Ghép đồ (tooltip): %s" % e)
    # 3) v4.9: map "Lua engine" -> logic trong file .lua (backend khong doc; gui cho Quet AI)
    db.lua_files, db.lua_missing, db.lua_entries = {}, [], []
    try:
        mp = getattr(res, "map_path", None)
        if mp and os.path.isfile(mp) and LUA_HINT.search(res.script_text or "") or (mp and _has_plugin_main(mp)):
            import wc3_lua
            db.lua_files, db.lua_missing, db.lua_entries = wc3_lua.discover_map(mp, res.script_text or "", log)
    except Exception as e:  # noqa: BLE001
        log("[!] Ghép đồ (Lua): %s" % e)
    # v4.12: file Lua khong co ten trong MPQ (map KKWE / DZ khong co (listfile), loader native) -> lay cac block mo coi
    # nhan dang la Lua (chi khi chua co diem vao, hoac map khong co cong thuc JASS nao)
    try:
        orph = [f for f in (getattr(res, "files", None) or []) if "orphan_block" in (f.name or "") and
                (f.name or "").lower().endswith("lua") and getattr(f, "data", None)]
        if orph and (db.lua_files or not auto):
            have = set(db.lua_files.values())
            n0 = len(db.lua_files)
            for f in orph:
                src = f.data.decode("utf-8", "replace")
                if src.startswith("\x1bLua") or src in have:
                    continue
                db.lua_files[f.name] = src
                have.add(src)
            if len(db.lua_files) > n0:
                log("[Lua] +%d file Lua không tên (block mồ côi) → %d file" % (len(db.lua_files) - n0, len(db.lua_files)))
    except Exception as e:  # noqa: BLE001
        log("[!] Ghép đồ (Lua mồ côi): %s" % e)
    # v4.21g: map "Lua host" (war3map.j chi la host, logic nam trong hang nghin block Lua khong ten, vd 189565) ->
    # doc truc tiep cac block khong ten giong Lua (chi khi chua co block mo coi Lua tu che do deep)
    try:
        mp = getattr(res, "map_path", None)
        has_orph = any("orphan_block" in k for k in db.lua_files)
        if mp and os.path.isfile(mp) and not has_orph and (db.lua_entries or (not auto and "endfunction" in text)):
            import wc3_lua
            if db.lua_entries or wc3_lua.is_lua_host(text):
                extra = wc3_lua.orphan_lua(mp, db.lua_files.values(), log)
                if extra:
                    db.lua_files.update(extra)
                    db.lua_host_orphans = len(extra)
    except Exception as e:  # noqa: BLE001
        log("[!] Ghép đồ (Lua host): %s" % e)
    # v4.14: item dinh nghia trong bang cau hinh Lua (vd EquipManager: { id = 'A0A', name = '...' }, ID 3 ky tu, item
    # tao luc chay tu 1 item mau) -> dang ky la item "lua" de AI tra ID/ten va bo kiem tra chap nhan
    try:
        n_lua = 0
        for iid, nm in lua_item_table(db.lua_files).items():
            if iid not in db.items:
                db.items[iid] = dict(id=iid, name=nm, icon="", kind="lua")
                n_lua += 1
        if n_lua:
            log("[Lua] +%d item từ bảng cấu hình Lua (id = '...', name = '...')" % n_lua)
    except Exception as e:  # noqa: BLE001
        log("[!] Ghép đồ (item Lua): %s" % e)
    db.auto = auto
    db.stats = dict(auto=len(auto), by_cat=dict(collections.Counter(r["cat"] for r in auto)),
                    conf=dict(collections.Counter(r["conf"] for r in auto)), lua_files=len(db.lua_files))
    mpath = manual_path_for(output_dir or getattr(res, "output_dir", None))
    db.load_manual(mpath)
    db.embedded_ai = None
    # v4.23: chua co craft_recipes.json canh map -> nap ket qua AI nhung san trong map (wc3rpg\craft_ai.json)
    if not (mpath and os.path.isfile(mpath)):
        try:
            import wc3_craft_embed as E
            emb = E.read_embedded(getattr(res, "map_path", None))
            if emb:
                n = E.apply_embedded(db, emb)
                log("[Ghép đồ] Nạp %s: %d công thức AI xác nhận (model %s, quét %s)"
                    % (E.NOTE, n, emb.get("model") or "?", emb.get("scan_date") or "?"))
        except Exception as e:  # noqa: BLE001
            log("[!] Ghép đồ (kết quả AI nhúng sẵn): %s" % e)
    return db
