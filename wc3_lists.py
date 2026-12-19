# -*- coding: utf-8 -*-
"""
wc3_lists.py - Gop & chuan hoa danh sach toi gian (id, name, description) cho item / unit / ability.

Nguon (uu tien tu thap -> cao, nguon sau ghi de):
  1. SLK (UnitData/UnitUI/... , AbilityData, ItemData) - chu yeu de lay danh sach ID (+ ten noi bo cua unit)
  2. *Strings.txt / *Func.txt (Name, Tip, Ubertip, Description)
  3. war3map.w3u / w3t / w3a (unam/anam, utip/atp1, utub/aub1, ides) - ke ca custom object
TRIGSTR_xxx duoc giai bang war3map.wts (neu co).

API:
    lists = build_lists(analysis_result)      # {"item": [rec], "unit": [...], "ability": [...]}
    rec = {"id": "I000", "name": "...", "description": "..."}     (da lam sach, giu |n thanh '\\n')
    to_csv(recs) / to_txt(recs)
"""
import csv
import io
import re

import wc3_objdata as od
import wc3_slk

LIST_CATS = [
    # (key, kind, slk files, strings-file regex, label)
    ("item", "w3t", ["ItemData.slk"],
     re.compile(r"^units\\(ItemStrings|ItemFunc|ItemSkin)\.txt$", re.I), "Item"),
    ("unit", "w3u", ["UnitData.slk", "UnitUI.slk", "UnitBalance.slk", "UnitWeapons.slk", "UnitAbilities.slk"],
     re.compile(r"^units\\(\w*UnitStrings|\w*UnitFunc|UnitSkin)\.txt$", re.I), "Unit"),
    ("ability", "w3a", ["AbilityData.slk"],
     re.compile(r"^units\\(\w*AbilityStrings|\w*AbilityFunc|AbilitySkin)\.txt$", re.I), "Ability"),
]

# field id trong object data
OD_NAME = {"w3u": ("unam",), "w3t": ("unam", "inam"), "w3a": ("anam",)}
OD_UBER = {"w3u": ("utub",), "w3t": ("utub", "iutb"), "w3a": ("aub1",)}
OD_TIP = {"w3u": ("utip",), "w3t": ("utip", "itip"), "w3a": ("atp1",)}
OD_DESC = {"w3u": (), "w3t": ("ides",), "w3a": ()}
OD_ART = {"w3u": ("uico",), "w3t": ("uico", "iico"), "w3a": ("aart",)}   # duong dan icon (BTN...blp)

_COLOR = re.compile(r"\|c[0-9a-fA-F]{8}|\|r", re.I)
_NL = re.compile(r"\|n|\\n|\r\n|\r|\n", re.I)


def clean_text(s, newline="\n"):
    """Bo ma mau |cAARRGGBB / |r, |n va \\n -> newline (hoac ' '), gom khoang trang, bo ngoac kep bao ngoai."""
    if s is None:
        return ""
    s = str(s).strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    s = _COLOR.sub("", s)
    lines = [re.sub(r"[ \t\u00a0]+", " ", ln).strip() for ln in _NL.split(s)]
    # bo dong trong (de moi record trong TXT la 1 khoi lien, cach nhau bang 1 dong trong)
    out = [ln for ln in lines if ln]
    if newline == "\n":
        return "\n".join(out)
    return re.sub(r"\s+", " ", " ".join(l for l in out if l)).strip()


def first_level_value(v, leveled=False):
    """Gia tri txt dang "lv1","lv2" -> lv1. leveled=True (Tip/Ubertip cua ability): dau phay ngoai ngoac kep cung
    tach level (nhu game). Dau phay trong ngoac kep va '""' duoc giu dung (v4.6: sua loi tooltip KVCT)."""
    if v is None:
        return None
    v = v.strip()
    if v.startswith('"') or leveled:
        parts = wc3_slk.split_levels(v)
        return parts[0] if parts else ""
    return v


def _trig(v, wts):
    if isinstance(v, str) and wts:
        r = od.resolve_trigstr_value(v, wts)
        if r is not None:
            return r
    return v


def _od_fields(obj, kind):
    """-> dict name/uber/tip/desc tu modifications (ability: level thap nhat)."""
    found = {}
    for key, ids in (("name", OD_NAME[kind]), ("uber", OD_UBER[kind]), ("tip", OD_TIP[kind]),
                     ("desc", OD_DESC[kind]), ("art", OD_ART[kind])):
        best = None
        for m in obj["modifications"]:
            if m["id"] in ids and m["type"] == 3:
                lvl = m.get("level") or 0
                if best is None or lvl < best[0] or (lvl == best[0] and best[0] == 0):
                    # uu tien level 1 (hoac thap nhat); level 0 va 1 coi nhu nhau
                    best = (lvl if lvl > 0 else 1, m.get("value_resolved", m["value"]))
        if best is not None:
            found[key] = best[1]
    return found


def _empty():
    return {"name": None, "uber": None, "tip": None, "desc": None, "art": None}


def clean_art(v):
    """'"BTNa.blp,BTNb.blp"' -> 'BTNa.blp' (icon dau tien), bo ngoac kep / khoang trang, '/' -> '\\'."""
    if not v:
        return ""
    v = str(v).strip().strip('"').split(",")[0].strip().strip('"')
    return "" if v in _EMPTY_ART else v.replace("/", "\\")


_EMPTY_ART = ("", "_", "-", "none")


def collect_recs(file_list, slks, txt_re, kind, wts):
    """Buoc 1-2: SLK (danh sach ID, slkname) + *Strings/*Func.txt -> {id: rec}. Dung cho file cua map lan du lieu goc."""
    recs = {}
    files = {f.name.lower(): f for f in file_list if f.status == "ok" and f.data is not None}
    # 1) SLK
    for s in slks:
        f = files.get("units\\" + s.lower())
        if f is None or not f.data:
            continue
        try:
            tab = wc3_slk.parse_slk(f.data)
        except Exception:
            continue
        if not tab:
            continue
        head = tab[0]
        ni = head.index("name") if (kind == "w3u" and "name" in head) else None
        for r in tab[1:]:
            if not r or not r[0]:
                continue
            rec = recs.setdefault(r[0], _empty())
            if ni is not None and ni < len(r) and r[ni] and not rec.get("slkname"):
                rec["slkname"] = r[ni]
    # 2) strings / func txt
    for f in file_list:
        if f.status != "ok" or not f.data or not txt_re.match(f.name):
            continue
        prof = wc3_slk.parse_profile_txt(f.data)
        for oid, kv in prof.items():
            rec = recs.setdefault(oid, _empty())
            for src, dst in (("Name", "name"), ("Ubertip", "uber"), ("Tip", "tip"), ("Description", "desc"),
                             ("Art", "art")):
                v = kv.get(src)
                if v:
                    v = _trig(first_level_value(v, leveled=(kind == "w3a" and src in ("Tip", "Ubertip"))), wts)
                    if v and not rec.get(dst):
                        rec[dst] = v
    return recs


_FILL_KEYS = ("name", "uber", "tip", "desc", "art", "slkname")


def _fill_stock(rec, stock):
    """Dien cac truong con thieu tu du lieu goc cua game (lop co ban duoi du lieu cua map)."""
    if stock:
        for k in _FILL_KEYS:
            if not rec.get(k) and stock.get(k):
                rec[k] = stock[k]


def build_category(res, key, kind, slks, txt_re, fmap=None):
    import wc3_builtin
    wts = res.wts or {}
    recs = collect_recs(res.files, slks, txt_re, kind, wts)
    stock = wc3_builtin.stock_records(key)          # {} neu khong co goi du lieu
    for oid, rec in recs.items():
        _fill_stock(rec, stock.get(oid))
    # 3) object data (ghi de)
    parsed = res.objects.get(kind)
    if parsed:
        for o in parsed.get("original", []):
            rec = recs.setdefault(o["old_id"], _empty())
            _fill_stock(rec, stock.get(o["old_id"]))
            for k, v in _od_fields(o, kind).items():
                if v:
                    rec[k] = v
        for o in parsed.get("custom", []):
            nid = o["new_id"] or o["old_id"]
            base = recs.get(o["old_id"]) or stock.get(o["old_id"]) or {}
            rec = recs.setdefault(nid, _empty())
            for k in ("name", "uber", "tip", "desc", "art"):  # ke thua tu object goc neu thieu
                if not rec.get(k) and base.get(k):
                    rec[k] = base[k]
            for k, v in _od_fields(o, kind).items():
                if v:
                    rec[k] = v
    out = []
    for oid in sorted(recs):
        r = recs[oid]
        name = r.get("name") or r.get("slkname")
        desc = r.get("uber") or r.get("desc") or r.get("tip")
        name_c = clean_text(_trig(name, wts), " ")
        desc_c = clean_text(_trig(desc, wts), "\n")
        if not name_c and not desc_c:
            continue
        out.append({"id": oid.strip() or oid, "name": name_c, "description": desc_c,
                    "icon": clean_art(_trig(r.get("art"), wts))})
    return out


def build_lists(res):
    lists = {key: build_category(res, key, kind, slks, rx) for key, kind, slks, rx, _ in LIST_CATS}
    import wc3_builtin
    names = dict(BUILTIN_ABILITY_NAMES)
    names.update({oid: clean_text(r.get("name"), " ") for oid, r in wc3_builtin.stock_records("ability").items()
                  if r.get("name")})
    names.update({r["id"]: r["name"] for r in lists["ability"] if r["name"]})
    enrich_units(res, lists["unit"], names)
    return lists


# ----------------------------------------------------------------------------
# Unit: chi so, ability, hero
# ----------------------------------------------------------------------------
# Ten mot so ability mac dinh cua game (map thuong khong co trong strings). Chi nhung ID chac chan.
BUILTIN_ABILITY_NAMES = {
    "AInv": "Inventory", "Aloc": "Locust", "Avul": "Invulnerable", "Asid": "Sell Items",
    "Asud": "Sell Units", "Apit": "Purchase Item", "Aneu": "Select User", "Ane2": "Select Hero",
    "Aall": "Shop Sharing", "Aatk": "Attack", "Amov": "Move", "Ahar": "Harvest", "Arep": "Repair",
    "Ashm": "Shadowmeld", "Agho": "Ghost", "AHer": "Hero",
}

# (khoa, cot SLK, field object data)
UNIT_STAT_SRC = [
    ("hp", "HP", "uhpm"), ("mana", "manaN", "umpm"), ("armor", "def", "udef"),
    ("dmgplus", "dmgplus1", "ua1b"), ("dice", "dice1", "ua1d"), ("sides", "sides1", "ua1s"),
    ("cooldown", "cool1", "ua1c"), ("range", "rangeN1", "ua1r"), ("speed", "spd", "umvs"),
    ("level", "level", "ulev"), ("weapsOn", "weapsOn", "uaen"),
    ("str", "STR", "ustr"), ("agi", "AGI", "uagi"), ("int", "INT", "uint"),
    ("strplus", "STRplus", "ustp"), ("agiplus", "AGIplus", "uagp"), ("intplus", "INTplus", "uinp"),
    ("primary", "Primary", "upra"),
    ("abilities", "abilList", "uabi"), ("hero_abilities", "heroAbilList", "uhab"),
]
UNIT_STAT_SLKS = ["UnitBalance.slk", "UnitWeapons.slk", "UnitData.slk", "UnitAbilities.slk"]
_EMPTY = ("", "_", "-", "none", '""')


def _num(v):
    if v is None:
        return None
    try:
        return float(str(v).strip().rstrip("."))
    except ValueError:
        return None


def fmt_num(v):
    f = _num(v)
    if f is None:
        return str(v)
    if abs(f - round(f)) < 1e-6:
        return str(int(round(f)))
    return ("%.2f" % f).rstrip("0").rstrip(".")


def _unit_rows(res):
    """{unitID: {slk_col: value}} gop tu cac SLK unit: du lieu goc cua game lam nen, SLK cua map de len."""
    import wc3_builtin
    rows = wc3_builtin.stock_unit_rows()
    for uid, d in slk_rows(res.files, UNIT_STAT_SLKS).items():
        rows.setdefault(uid, {}).update(d)
    return rows


def slk_rows(file_list, slk_names):
    """{id: {cot: gia tri}} tu cac SLK (cot gap truoc thang)."""
    files = {f.name.lower(): f for f in file_list if f.status == "ok" and f.data}
    rows = {}
    for s in slk_names:
        f = files.get("units\\" + s.lower())
        if f is None:
            continue
        try:
            tab = wc3_slk.parse_slk(f.data)
        except Exception:
            continue
        if not tab:
            continue
        head = tab[0]
        for r in tab[1:]:
            if not r or not r[0]:
                continue
            d = rows.setdefault(r[0], {})
            for i in range(1, min(len(head), len(r))):
                v = r[i].strip() if isinstance(r[i], str) else r[i]
                if v not in _EMPTY and head[i] not in d:
                    d[head[i]] = v
    return rows


def _split_ids(v):
    if not v:
        return []
    v = str(v).strip().strip('"')
    return [x.strip() for x in v.split(",") if x.strip() and x.strip() not in _EMPTY]


def enrich_units(res, unit_recs, ability_names):
    rows = _unit_rows(res)
    parsed = res.objects.get("w3u") or {}
    od_vals, base_of = {}, {}
    for table in ("original", "custom"):
        for o in parsed.get(table, []):
            oid = (o["new_id"] or o["old_id"]) if table == "custom" else o["old_id"]
            if table == "custom":
                base_of[oid] = o["old_id"]
            d = od_vals.setdefault(oid, {})
            for m in o["modifications"]:
                v = m.get("value_resolved", m["value"])
                if m["id"] not in d or (m.get("level") or 0) <= 1:
                    d[m["id"]] = v
    hero_stats = {"heroes": 0, "by_id_only": [], "by_attr_only": []}
    for rec in unit_recs:
        uid = rec["id"]
        base = base_of.get(uid, uid)
        slk = dict(rows.get(base, {}))
        slk.update(rows.get(uid, {}))
        odv = dict(od_vals.get(base, {})) if base != uid else {}
        odv.update(od_vals.get(uid, {}))
        st = {}
        for key, col, fid in UNIT_STAT_SRC:
            v = odv.get(fid)
            if v is None or (isinstance(v, str) and v.strip() in _EMPTY):
                v = slk.get(col)
            if v is not None and not (isinstance(v, str) and v.strip() in _EMPTY):
                st[key] = v
        # hero: chu cai dau (cua ID goc) viet hoa + co chi so thuoc tinh
        by_id = base[:1].isupper()
        prim = str(st.get("primary", "")).strip().upper()
        by_attr = prim in ("STR", "AGI", "INT") or any(_num(st.get(k)) for k in ("str", "agi", "int"))
        hero = by_id and (by_attr or not rows)  # khong co SLK -> tin quy uoc ID
        if by_id and not by_attr and rows:
            hero_stats["by_id_only"].append(uid)
        if by_attr and not by_id:
            hero_stats["by_attr_only"].append(uid)
        if hero:
            hero_stats["heroes"] += 1
        rec["hero"] = hero
        rec["stats"] = st
        rec["abilities"] = [(a, ability_names.get(a, "")) for a in _split_ids(st.get("abilities"))]
        rec["hero_abilities"] = [(a, ability_names.get(a, "")) for a in _split_ids(st.get("hero_abilities"))]
    res_stats = getattr(res, "list_stats", None)
    if isinstance(res_stats, dict):
        res_stats["hero"] = hero_stats
    else:
        try:
            res.list_stats = {"hero": hero_stats}
        except Exception:
            pass
    return hero_stats


def unit_stat_parts(rec):
    """-> (dong chi so, dong thuoc tinh hero hoac None) da bo truong rong/vo nghia."""
    st = rec.get("stats", {})
    parts = []
    hp, mana = _num(st.get("hp")), _num(st.get("mana"))
    if hp:
        parts.append("HP " + fmt_num(hp))
    if mana:
        parts.append("Mana " + fmt_num(mana))
    if st.get("armor") is not None and _num(st.get("armor")) is not None:
        parts.append("Giáp " + fmt_num(st["armor"]))
    dmg = unit_damage(rec)
    if dmg:
        parts.append("Dmg " + dmg)
        if _num(st.get("cooldown")):
            parts.append("CD " + fmt_num(st["cooldown"]))
        if _num(st.get("range")):
            parts.append("Range " + fmt_num(st["range"]))
    if _num(st.get("speed")):
        parts.append("Speed " + fmt_num(st["speed"]))
    if not rec.get("hero") and _num(st.get("level")):
        parts.append("Lv " + fmt_num(st["level"]))
    hero_line = None
    if rec.get("hero"):
        hp_ = []
        for k, lab in (("str", "STR"), ("agi", "AGI"), ("int", "INT")):
            b, pl = _num(st.get(k)), _num(st.get(k + "plus"))
            if b is None and pl is None:
                continue
            hp_.append("%s %s%s" % (lab, fmt_num(b or 0), (" (+%s)" % fmt_num(pl)) if pl else ""))
        prim = str(st.get("primary", "")).strip().upper()
        if prim in ("STR", "AGI", "INT"):
            hp_.append("Chính: " + prim)
        hero_line = " | ".join(hp_) if hp_ else None
    return " | ".join(parts), hero_line


def unit_damage(rec):
    st = rec.get("stats", {})
    if str(st.get("weapsOn", "1")).strip() == "0":
        return ""
    base = _num(st.get("dmgplus")) or 0
    dice = _num(st.get("dice")) or 0
    sides = _num(st.get("sides")) or 0
    if not dice and not base:
        return ""
    if not _num(st.get("cooldown")) and not dice:
        return ""
    lo = base + dice * 1
    hi = base + dice * sides if sides else lo
    return fmt_num(lo) if lo == hi else "%s-%s" % (fmt_num(lo), fmt_num(hi))


def _abil_str(lst):
    return ", ".join(("%s %s" % (a, n)) if n else a for a, n in lst)


def unit_block(rec):
    head = "[%s]%s %s" % (rec["id"], " [HERO]" if rec.get("hero") else "", rec["name"])
    lines = [head.rstrip()]
    stats, hero_line = unit_stat_parts(rec)
    if stats:
        lines.append("  " + stats)
    if hero_line:
        lines.append("  " + hero_line)
    if rec.get("abilities"):
        lines.append("  Ability: " + _abil_str(rec["abilities"]))
    if rec.get("hero_abilities"):
        lines.append("  Hero ability: " + _abil_str(rec["hero_abilities"]))
    for ln in (rec["description"] or "").split("\n"):
        if ln:
            lines.append("  " + ln)
    return "\n".join(lines)


UNIT_CSV_COLS = ["id", "name", "hero", "hp", "mana", "armor", "damage", "cooldown", "range", "speed",
                 "str", "agi", "int", "primary", "abilities", "ability_ids", "hero_abilities",
                 "hero_ability_ids", "description", "icon"]


def unit_csv_row(rec):
    st = rec.get("stats", {})
    dmg = unit_damage(rec)

    def n(k, zero_ok=False):
        v = _num(st.get(k))
        if v is None or (not v and not zero_ok):
            return ""
        return fmt_num(v)

    def attr(k):
        if not rec.get("hero"):
            return ""
        b, pl = _num(st.get(k)), _num(st.get(k + "plus"))
        if b is None and pl is None:
            return ""
        return fmt_num(b or 0) + ((" (+%s)" % fmt_num(pl)) if pl else "")

    prim = str(st.get("primary", "")).strip().upper()
    return [rec["id"], rec["name"], "Có" if rec.get("hero") else "Không", n("hp"), n("mana"),
            n("armor", True), dmg, n("cooldown") if dmg else "", n("range") if dmg else "", n("speed"),
            attr("str"), attr("agi"), attr("int"), prim if rec.get("hero") and prim in ("STR", "AGI", "INT") else "",
            "; ".join(("%s %s" % (a, nm)) if nm else a for a, nm in rec.get("abilities", [])),
            ",".join(a for a, _ in rec.get("abilities", [])),
            "; ".join(("%s %s" % (a, nm)) if nm else a for a, nm in rec.get("hero_abilities", [])),
            ",".join(a for a, _ in rec.get("hero_abilities", [])),
            clean_text(rec["description"], " "), rec.get("icon", "")]


def to_csv(recs):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    if recs and "stats" in recs[0]:
        w.writerow(UNIT_CSV_COLS)
        for r in recs:
            w.writerow(unit_csv_row(r))
        return "\ufeff" + buf.getvalue()
    w.writerow(["id", "name", "description", "icon"])
    for r in recs:
        w.writerow([r["id"], r["name"], clean_text(r["description"], " "), r.get("icon", "")])
    return "\ufeff" + buf.getvalue()


def to_txt(recs):
    blocks = []
    if recs and "stats" in recs[0]:
        blocks = [unit_block(r) for r in recs]
        return "\n\n".join(blocks) + "\n"
    for r in recs:
        head = "[%s] %s" % (r["id"], r["name"]) if r["name"] else "[%s]" % r["id"]
        body = "\n".join("  " + ln if ln else "" for ln in r["description"].split("\n")) if r["description"] else ""
        blocks.append(head + ("\n" + body if body else ""))
    return "\n\n".join(blocks) + ("\n" if blocks else "")
