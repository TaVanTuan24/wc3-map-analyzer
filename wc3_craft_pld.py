# -*- coding: utf-8 -*-
r"""WC3 RPG Map Analyzer v7.0 - xuat cong thuc ghep do ra file Preloader (.pld) cho "So Tay Ghep Do" trong game (phim F8).

v8.3: ability "cho" ban ghi: 'Agyv' (mac dinh). Map toi uu SLK (Units\AbilityData.slk rieng, xoa ability khong dung -
vd The Sacrifice RPG khong con 'Agyv') -> BlzSet/GetAbilityTooltip('Agyv') khong co tac dung, F8 nap 0 ban ghi.
v8.4: ability cho phai (1) con trong AbilityData.slk cua map VA (2) co tooltip that (Tip= khong rong trong *AbilityStrings.txt /
*AbilityFunc.txt / war3mapSkin.txt cua map, hoac atp1 trong war3map.w3a). WC3 1.31.1 chi luu duoc BlzSetAbilityTooltip(.., 0)
tren ability co bang Tip (so cap = so phan tu Tip): 'Aloc'/'Avul'/'Aatk'/'Amov'/'AInv' KHONG co Tip -> set/get tra ve rong
(ly do v8.3 chon 'Aloc' cho The Sacrifice RPG van nap 0 dong). Chon ability dau tien trong CARRIERS dat ca 2 dieu kien;
khong co -> ability bat ky cua map (vd custom 'A00X') co Tip, bao cho JASS qua dong dau
  call SetPlayerName(Player(27), "wc3cg#A00X") + ExecuteFunc("wc3cg_CarHdr")   (JASS thu ghi/doc roi tra lai ten).
JASS (wc3cg_CarProbe/wc3cg_Take) quet dung danh sach CARRIERS nay (+ 1 o dong tu dong dau file).

File .pld duoc Warcraft III 1.31.1 doc bang  call Preloader("wc3mm_craft.pld")  tu <WC3_DIR>\CustomMapData\.
Moi dong du lieu = 1 lan  BlzSetAbilityTooltip('Agyv', "<ban ghi>", 0)  + 1 lan  ExecuteFunc("wc3cg_Take");
JASS (wc3cg_Take) doc lai tooltip va tach ban ghi theo dau '|'.

Ban ghi (phan cach '|', moi truong da thay '|' -> '/'):
  H|<ten map>|<so cong thuc>
  I|<id>|<ten>|<nguon ngan>[|<uids>]                         (item duoc nhac toi trong cong thuc)
  R|<id ket qua>|<ten>|<tier F/M/O>|<id:sl:vai,...>|<dieu kien>|<id cha,...>
  B|<id ket qua>|<id:sl,...>                                 (tong nguyen lieu goc cua cong thuc R ngay truoc)
  <id> = rawcode 4 ky tu that (vd I06I) hoac id tong hop "~<so>" (cong thuc doc tu tooltip, khong co rawcode).
  vai: I = nguyen lieu (mat), C = xuc tac (khong mat), S = cuon cong thuc.
  <uids> (v8.2, tuy chon) = rawcode unit nguon: "S:n001,D:n00A" (S: Shop ban, D: quai/Boss roi), toi da MAX_UIDS;
  file cu 4 truong van doc duoc (JASS cu tach toi da 4 truong nen bo qua truong 5).

Dung nhanh:  python3 wc3_craft_pld.py <map.w3x> <out.pld>
"""
import collections
import os
import re
import sys

import wc3_craft as C

CALLBACK = "wc3cg_Take"
ABIL = "'Agyv'"
# v8.4: phai cung thu tu voi wc3cg_CarProbe (modmenu_custom_ui/jass/wc3cg_craft_ui.j).
# Chi ability chuan CO Tip= trong du lieu goc cua game (hay giu lai trong map RPG: shop ban/chon hero, item...).
# KHONG dung 'Aloc','Avul','Aatk','Amov','AInv' (khong co Tip -> BlzSetAbilityTooltip vo tac dung).
CARRIERS = ("Agyv", "Asid", "Aneu", "Ane2", "Sloa", "Amrf", "Aetl", "Aihn", "Ahar", "Arep", "AHhb", "AHbz", "AHtb", "AHtc", "AOcr", "AEev")
NO_TIP = ("Aloc", "Avul", "Aatk", "Amov", "AInv", "Apit")
DYN_PLAYER = 27            # Player(27) = PLAYER_NEUTRAL_PASSIVE (1.31): ten tam "wc3cg#XXXX" bao ability cho tu chon
DYN_TAG = "wc3cg#"
DYN_CALLBACK = "wc3cg_CarHdr"
ABIL_SLK = "Units\\AbilityData.slk"
# file profile ability ma map co the ghi de (map toi uu SLK gop het vao vai file, lam rong cac file con lai)
ABIL_TXT = tuple("Units\\%s%s.txt" % (r, k) for k in ("AbilityStrings", "AbilityFunc")
                 for r in ("", "Common", "Campaign", "Human", "Orc", "Undead", "NightElf", "Neutral", "Item"))
SKIN_TXT = "war3mapSkin.txt"
_SLK_ID = re.compile(r'^C;(?:Y\d+;)?X1;(?:Y\d+;)?K"([^"\r\n]*)"', re.M)
MAX_PAYLOAD = 760          # byte UTF-8 cua chuoi da escape (dong .pld day du van <= 800 byte)
MAX_ITEM_LINE = 700
MAX_COND = 200
MAX_USED = 6
MAX_SRC = 300
MAX_UIDS = 10
DEFAULT_NAME = "wc3mm_craft.pld"
ROLE_CODE = {C.ROLE_ING: "I", C.ROLE_CAT: "C", C.ROLE_SCROLL: "S"}
_RAW_RE = re.compile(r"^[0-9A-Za-z]{4}$")
_CODES = re.compile(r"\|[cC][0-9a-fA-F]{8}|\|r|\|n")


def clean(s):
    """chuoi hien thi: bo ma mau WC3, xuong dong -> cach, '|' -> '/', bo ky tu dieu khien."""
    s = _CODES.sub(lambda m: " " if m.group(0) == "|n" else "", str(s or ""))
    s = s.replace("\r\n", " ").replace("\r", " ").replace("\n", " ").replace("\t", " ").replace("|", "/")
    s = "".join(ch for ch in s if ord(ch) >= 0x20 and ord(ch) != 0x7f)
    return re.sub(r" {2,}", " ", s).strip()


def jass_escape(s):
    """escape cho chuoi JASS trong dau nhay kep: \\ \" \r \n, bo moi ky tu < 0x20 con lai."""
    s = str(s or "").replace("\\", "\\\\").replace('"', '\\"').replace("\r", "\\r").replace("\n", "\\n")
    return "".join(ch for ch in s if ord(ch) >= 0x20)


def ebytes(s):
    return len(jass_escape(s).encode("utf-8"))


def cut(s, limit):
    """cat chuoi (theo byte da escape) khong lam vo ky tu UTF-8, them '…' khi cat."""
    s = clean(s)
    if ebytes(s) <= limit:
        return s
    while s and ebytes(s + "…") > limit:
        s = s[:-1]
    return s.rstrip() + "…"


def is_raw(iid):
    return bool(iid) and bool(_RAW_RE.match(iid))


class _Ids:
    """id that giu nguyen; id tong hop ('~ten', '?..', dai) -> '~1', '~2'... (ngan, khong bao gio dai 4 byte nham)."""

    def __init__(self):
        self.m = {}

    def __call__(self, iid):
        iid = iid or "?"
        if is_raw(iid):
            return iid
        if iid not in self.m:
            n = len(self.m) + 1
            self.m[iid] = "~%d" % n if len("~%d" % n) != 4 else "~0%d" % n
        return self.m[iid]


def _cond_text(r):
    req = r.get("requirements") or {}
    parts = []
    if req.get("gold"):
        parts.append("Vàng %s" % req["gold"])
    if req.get("lumber"):
        parts.append("Gỗ %s" % req["lumber"])
    if req.get("level"):
        parts.append("Cấp %s" % req["level"])
    if req.get("chance_pct") not in (None, ""):
        parts.append("Tỉ lệ %s%%" % req["chance_pct"])
    if req.get("shop"):
        parts.append("Shop: %s" % req["shop"])
    if req.get("region"):
        parts.append("Vùng: %s" % req["region"])
    if r.get("mechanism") and not parts:
        parts.append(str(r["mechanism"]))
    if req.get("other"):
        parts.append(str(req["other"]))
    if r.get("note"):
        parts.append(str(r["note"]))
    return cut("; ".join(clean(p) for p in parts if clean(p)), MAX_COND)


def _src_text(db, iid):
    out = []
    for s in db.item_sources(iid) or []:
        t = clean(s.get("text") if isinstance(s, dict) else s)
        if t and t not in out:
            out.append(t)
    return "; ".join(out)


def _uids_text(db, iid):
    """v8.2: 'S:n001,D:n00A' - rawcode unit Shop ban (S) / quai-Boss roi (D) item nay, khong trung, toi da MAX_UIDS."""
    out, seen = [], set()
    for s in db.sources.get(iid, []) or []:
        if not isinstance(s, dict):
            continue
        kind = s.get("kind")
        if kind not in ("shop", "drop"):
            continue
        uids = list(s.get("uids") or [])
        if not uids and kind == "shop" and is_raw(s.get("ref") or ""):
            uids = [s["ref"]]
        for u in uids:
            if not is_raw(u):
                continue
            tok = ("S:" if kind == "shop" else "D:") + u
            if tok not in seen:
                seen.add(tok)
                out.append(tok)
    out.sort(key=lambda x: x[0] != "S")         # Shop truoc (on dinh, luon dung yen), roi quai/Boss
    return ",".join(out[:MAX_UIDS])


def _base_for(db, r):
    """tong nguyen lieu goc cua 1 cong thuc cu the (khong tinh xuc tac / cuon)."""
    tot = collections.Counter()
    for ing in r.get("ingredients", []):
        role = ing.get("role", C.ROLE_ING)
        q = int(ing.get("qty") or 1)
        if role != C.ROLE_ING:
            continue
        if db.recipes_for(ing["id"]) and ing["id"] != r["result"]:
            sub, _sc = db.base_materials(ing["id"])
            if sub:
                for i, n in sub:
                    tot[i] += n * q
                continue
        tot[ing["id"]] += q
    return sorted(tot.items(), key=lambda x: (-x[1], db.name(x[0])))


def _fit(fields, shrink):
    """ghep ban ghi; neu qua MAX_PAYLOAD thi lan luot rut gon cac truong theo thu tu shrink (index, toi thieu)."""
    rec = "|".join(fields)
    for idx, minimum in shrink:
        if ebytes(rec) <= MAX_PAYLOAD:
            break
        over = ebytes(rec) - MAX_PAYLOAD
        f = fields[idx]
        if "," in f and idx >= 4:            # danh sach csv: bo bot phan tu cuoi
            items = f.split(",")
            while items and ebytes(",".join(items)) > max(minimum, ebytes(f) - over):
                items.pop()
            fields[idx] = ",".join(items)
        else:
            fields[idx] = cut(f, max(minimum, ebytes(f) - over))
        rec = "|".join(fields)
    if ebytes(rec) > MAX_PAYLOAD:
        raise ValueError("ban ghi qua dai: %r" % rec[:120])
    return rec


def build_records(db, map_name=""):
    ids = _Ids()
    finals = set(db.finals())
    inter = set(db.intermediates())
    recs = list(db.recipes)
    used = set()
    for r in recs:
        used.add(r["result"])
        for i in r.get("ingredients", []):
            used.add(i["id"])
    # v8.9: item co nguon roi/shop (kem uid hoac text) du khong thuoc cong thuc nao -> van xuat I|
    for iid, lst in (getattr(db, "sources", None) or {}).items():
        if iid in used or not is_raw(iid):
            continue
        if any(isinstance(x, dict) and x.get("kind") in ("drop", "shop") for x in (lst or [])):
            used.add(iid)
    name = clean(map_name or os.path.splitext(db.map_name or "")[0] or "Map")
    out = ["|".join(["H", cut(name, 120), str(len(recs))])]
    order = sorted(used, key=lambda i: (not is_raw(i), i))
    for iid in order:
        nm = cut(db.name(iid), 160)
        src = cut(_src_text(db, iid), MAX_SRC)
        uids = _uids_text(db, iid)
        out.append(_fit(["I", ids(iid), nm, src] + ([uids] if uids else []), [(3, 0), (2, 20), (4, 0)]))
        assert ebytes(out[-1]) <= MAX_ITEM_LINE
    for r in recs:
        rid = r["result"]
        tier = "F" if rid in finals else ("M" if rid in inter else "O")
        ing = ",".join("%s:%d:%s" % (ids(i["id"]), int(i.get("qty") or 1), ROLE_CODE.get(i.get("role"), "I"))
                       for i in r.get("ingredients", []))
        parents = []
        for pr in db.used_in.get(rid, []):
            p = ids(pr["result"])
            if p not in parents and pr["result"] != rid:
                parents.append(p)
        rec = _fit(["R", ids(rid), cut(r.get("result_name") or db.name(rid), 160), tier, ing, _cond_text(r),
                    ",".join(parents[:MAX_USED])], [(5, 0), (6, 0), (2, 20), (4, 40)])
        out.append(rec)
        base = _base_for(db, r)
        if base:
            out.append(_fit(["B", ids(rid), ",".join("%s:%d" % (ids(i), q) for i, q in base)], [(2, 0)]))
    return out


def slk_ability_ids(slk_text):
    """Units\\AbilityData.slk -> tap rawcode ability (cot 1 = alias)."""
    if isinstance(slk_text, bytes):
        slk_text = slk_text.decode("latin-1")
    return set(_SLK_ID.findall(slk_text or ""))


_SEC_RE = re.compile(r"^\s*\[([^\]\r\n]+)\]\s*$")


def tip_ability_ids(*texts):
    """noi dung profile .txt (AbilityStrings/AbilityFunc/war3mapSkin) -> (tap id co Tip= khong rong, tap id co section)."""
    tips, secs = set(), set()
    for txt in texts:
        if not txt:
            continue
        if isinstance(txt, bytes):
            txt = txt.decode("utf-8", "replace")
        cur = None
        for line in txt.splitlines():
            m = _SEC_RE.match(line)
            if m:
                cur = m.group(1).strip()
                secs.add(cur)
                continue
            if cur and "=" in line:
                k, v = line.split("=", 1)
                if k.strip().lower() == "tip" and v.strip().strip('"').strip(","):
                    tips.add(cur)
    return tips, secs


def w3a_tip_ids(data):
    """war3map.w3a -> tap id ability co sua 'atp1' (Tooltip - Normal) khong rong."""
    out = set()
    if not data:
        return out
    try:
        import wc3_objdata as O
        res = O.parse_object_file(data, "w3a")
    except Exception:
        return out
    for o in (res.get("original") or []) + (res.get("custom") or []):
        for m in o.get("modifications") or []:
            if m.get("id") == "atp1" and str(m.get("value") or "").strip():
                out.add(o.get("new_id") or o.get("old_id"))
    return out


def pick_carrier(slk_text=None, tip_ids=None, overridden=False, sections=None):
    """-> (rawcode ability cho, ly do).
    slk_text: Units\\AbilityData.slk cua map (None = map dung slk goc cua game -> 'Agyv').
    tip_ids: tap id co Tip= that trong file profile cua map (+ atp1 trong war3map.w3a).
    overridden: map co ghi de it nhat 1 file *AbilityStrings/*AbilityFunc (map toi uu SLK) -> chi tin tip_ids;
                khong ghi de -> ability chuan trong CARRIERS van co Tip goc cua game.
    sections: id co section trong profile cua map (co section ma khong co Tip -> loai, vd [Aloc])."""
    tip_ids = set(tip_ids or ())
    sections = set(sections or ())

    def has_tip(c):
        if c in tip_ids:
            return True
        if c in NO_TIP or overridden or c in sections:
            return False
        return c in CARRIERS                # Tip goc cua game

    ids = slk_ability_ids(slk_text) if slk_text else None
    if not slk_text:
        return "Agyv", "map dung AbilityData.slk goc"
    if not ids:
        return "Agyv", "khong doc duoc AbilityData.slk cua map"
    ids = set(ids) - {"alias"}
    for c in CARRIERS:
        if c in ids and has_tip(c):
            if c == "Agyv":
                return c, "AbilityData.slk cua map con 'Agyv' (co Tip)"
            src = "Tip trong file chuoi cua map" if c in tip_ids else "Tip goc cua game"
            return c, "map toi uu SLK (%d ability, %s) -> dung '%s' (%s)" % (
                len(ids), "khong co 'Agyv'" if "Agyv" not in ids else "'Agyv' khong co Tip", c, src)
    # ability bat ky cua map co Tip (uu tien ability chuan, roi custom) -> dong dau SetPlayerName bao cho JASS
    dyn = sorted(i for i in ids & tip_ids if _RAW_RE.match(i) and i not in NO_TIP)
    dyn.sort(key=lambda i: (not i[:1].isupper() or i[1:2].isdigit(), i))
    if dyn:
        return dyn[0], "map toi uu SLK khong con ability cho chuan nao co Tip -> dung '%s' cua map (bao qua dong dau)" % dyn[0]
    return "Agyv", "AbilityData.slk cua map khong co ability nao co Tip (%d ability)" % len(ids)


def map_carrier_info(map_path):
    """doc tu map: (slk_text|None, tip_ids, overridden, sections)."""
    from wc3_mpq import MPQArchive
    a = MPQArchive(map_path)
    try:
        slk = a.read_file(ABIL_SLK) if a.has_file(ABIL_SLK) else None
        texts, overridden = [], False
        for n in ABIL_TXT:
            if a.has_file(n):
                overridden = True
                try:
                    texts.append(a.read_file(n))
                except Exception:
                    pass
        if a.has_file(SKIN_TXT):
            try:
                texts.append(a.read_file(SKIN_TXT))
            except Exception:
                pass
        w3a = None
        if a.has_file("war3map.w3a"):
            try:
                w3a = a.read_file("war3map.w3a")
            except Exception:
                w3a = None
    finally:
        a.close()
    tips, secs = tip_ability_ids(*texts)
    tips |= w3a_tip_ids(w3a)
    return slk, tips, overridden, secs


def detect_carrier(map_path):
    """doc Units\\AbilityData.slk + file chuoi ability trong map -> (ability cho, ly do). Loi -> 'Agyv'."""
    if not map_path or not os.path.isfile(map_path):
        return "Agyv", "khong co duong dan map"
    try:
        slk, tips, overridden, secs = map_carrier_info(map_path)
    except Exception as e:   # map bao ve / loi doc -> giu mac dinh
        return "Agyv", "khong doc duoc map (%s)" % e.__class__.__name__
    return pick_carrier(slk, tips, overridden, secs)


def render_pld(records, carrier="Agyv"):
    assert carrier in CARRIERS or (_RAW_RE.match(carrier or "") and carrier not in NO_TIP), carrier
    abil = "'%s'" % carrier
    lines = ["function PreloadFiles takes nothing returns nothing", "\tcall PreloadStart()"]
    if carrier not in CARRIERS:
        # v8.4: ability cho rieng cua map -> bao JASS truoc (wc3cg_CarHdr doc ten Player(27), thu ghi/doc, tra lai ten)
        lines.append('\tcall SetPlayerName(Player(%d), "%s%s")' % (DYN_PLAYER, DYN_TAG, carrier))
        lines.append('\tcall ExecuteFunc("%s")' % DYN_CALLBACK)
    for rec in records:
        lines.append('\tcall BlzSetAbilityTooltip(%s, "%s", 0)' % (abil, jass_escape(rec)))
        lines.append('\tcall ExecuteFunc("%s")' % CALLBACK)
    lines += ["\tcall PreloadEnd(0.0)", "endfunction", ""]
    return "\r\n".join(lines)


def export_craft_pld(db, out_path, map_name="", carrier=None):
    """CraftDB -> file .pld. -> dict thong ke. carrier=None: tu chon theo Units\\AbilityData.slk cua map (db.map_path)."""
    recs = build_records(db, map_name)
    if carrier:
        why = "chi dinh"
    else:
        carrier, why = detect_carrier(getattr(db, "map_path", "") or "")
    text = render_pld(recs, carrier)
    d = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(d, exist_ok=True)
    data = text.encode("utf-8")
    tmp = out_path + ".tmp"
    try:
        # ghi nguyen tu: .tmp roi doi ten
        with open(tmp, "wb") as fh:
            fh.write(data)
        os.replace(tmp, out_path)
    except OSError:
        # Windows Defender Controlled Folder Access / OneDrive co the chan tao/doi ten file .tmp
        # (FileNotFoundError, PermissionError, Errno 9 EBADF ...) -> xoa .tmp (bo qua loi) roi ghi thang file dich
        try:
            os.unlink(tmp)
        except OSError:
            pass
        with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    lines = text.split("\r\n")
    return dict(recipe_count=sum(1 for r in recs if r.startswith("R|")),
                item_count=sum(1 for r in recs if r.startswith("I|")),
                uid_item_count=sum(1 for r in recs if r.startswith("I|") and r.count("|") >= 4),
                record_count=len(recs), line_count=len([l for l in lines if l]),
                max_line_bytes=max(len(l.encode("utf-8")) for l in lines),
                max_payload_bytes=max(ebytes(r) for r in recs),
                size_bytes=len(data), out_path=os.path.abspath(out_path), carrier=carrier, carrier_reason=why,
                map_name=recs[0].split("|")[1])


def db_from_map(map_path, log=None):
    import tempfile
    import wc3_extract as ex
    log = log or (lambda m: None)
    res = ex.analyze(map_path, output_root=tempfile.mkdtemp(prefix="wc3pld_"), log=log)
    return C.build(res, None, log=log)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 1:
        print("Dung: python3 wc3_craft_pld.py <map.w3x> [out.pld] [ten_map]")
        return 2
    out = argv[1] if len(argv) > 1 else DEFAULT_NAME
    db = db_from_map(argv[0])
    st = export_craft_pld(db, out, argv[2] if len(argv) > 2 else "")
    print("Da xuat %(recipe_count)d cong thuc, %(item_count)d item -> %(out_path)s (%(size_bytes)d byte, "
          "dong dai nhat %(max_line_bytes)d byte, ability cho '%(carrier)s': %(carrier_reason)s)" % st)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    raise SystemExit(main())
