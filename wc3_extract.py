#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
wc3_extract.py - Loi trich xuat & phan tich map Warcraft 3 (.w3x/.w3m).

Dung:
    python wc3_extract.py map.w3x                 # CLI
    python wc3_extract.py map.w3x -o ket_qua --all --deep

Import:
    from wc3_extract import analyze
    res = analyze("map.w3x", output_root="wc3_output", log=print)
    res.script_text, res.objects, res.files, res.output_dir ...

Chien luoc doc MPQ: bo doc tu viet (wc3_mpq) truoc, neu that bai thi thu mpyq (neu da cai).
"""
import argparse
import io
import json
import os
import re
import hashlib
import sys
import time

import wc3_mpq
import wc3_objdata as od
import wc3_slk
import wc3_lists
import wc3_icons

try:  # mpyq la tuy chon (fallback)
    from mpyq import MPQArchive as _MpyqArchive
except Exception:  # pragma: no cover
    _MpyqArchive = None

VERSION = "4.8"

SCRIPT_CANDIDATES = [
    "war3map.lua", "war3map.j",
    "Scripts\\war3map.j", "scripts\\war3map.j", "Scripts\\war3map.lua", "scripts\\war3map.lua",
    "Scripts/war3map.j", "scripts/war3map.j",
]
OBJECT_FILES = {"war3map." + k: v for k, v in od.KIND_LABELS.items()}
# Reforged: skin / bien the (file doi khi co hau to)
SKIN_FILES = ["war3mapSkin.w3u", "war3mapSkin.w3t", "war3mapSkin.w3a", "war3mapSkin.w3b",
              "war3mapSkin.w3d", "war3mapSkin.w3h", "war3mapSkin.w3q"]

# Danh sach ten file da biet - tra bang hash, khong can (listfile)
KNOWN_FILES = (
    SCRIPT_CANDIDATES
    + list(OBJECT_FILES) + SKIN_FILES
    + [
        "war3map.wts", "war3map.w3i", "war3map.imp", "war3mapSkin.txt", "war3mapMisc.txt", "war3mapExtra.txt",
        "war3map.wtg", "war3map.wct", "war3map.w3s", "war3map.w3c", "war3map.w3r", "war3map.w3o",
        "war3map.w3e", "war3map.shd", "war3map.mmp", "war3map.wpm", "war3map.doo", "war3mapUnits.doo",
        "war3mapMap.blp", "war3mapMap.tga", "war3mapPreview.tga", "war3mapPath.tga", "war3map.mmp",
        "war3mapMisc.txt", "war3campaign.w3u", "war3campaign.w3t", "war3campaign.w3a", "war3campaign.w3b",
        "war3campaign.w3d", "war3campaign.w3h", "war3campaign.w3q", "war3campaign.w3f", "war3campaign.imp",
        "war3mapImported\\war3map.j", "Scripts\\Blizzard.j", "Scripts\\common.j", "Scripts\\common.ai",
        "blizzard.j", "common.j", "(listfile)", "(attributes)", "(signature)", "(user data)",
        "war3map.w3f", "war3mapSkin.txt", "war3map.wai", "war3mapPreview.blp", "war3map.w3x",
    ]
    + ["Units\\" + n for n in (
        "UnitData.slk", "UnitBalance.slk", "UnitAbilities.slk", "UnitUI.slk", "UnitWeapons.slk", "UnitMetaData.slk",
        "ItemData.slk", "AbilityData.slk", "AbilityMetaData.slk", "UpgradeData.slk", "UpgradeMetaData.slk",
        "DestructableData.slk", "DestructableMetaData.slk", "DoodadMetaData.slk", "Doodads.slk", "AbilityBuffData.slk",
        "AbilityBuffMetaData.slk", "MiscData.txt", "MiscGame.txt", "CampaignUnitFunc.txt", "CampaignUnitStrings.txt",
        "CampaignAbilityFunc.txt", "CampaignAbilityStrings.txt", "CampaignUpgradeFunc.txt", "CampaignUpgradeStrings.txt",
        "CommonAbilityFunc.txt", "CommonAbilityStrings.txt", "ItemFunc.txt", "ItemStrings.txt",
        "HumanUnitFunc.txt", "HumanUnitStrings.txt", "OrcUnitFunc.txt", "OrcUnitStrings.txt",
        "UndeadUnitFunc.txt", "UndeadUnitStrings.txt", "NightElfUnitFunc.txt", "NightElfUnitStrings.txt",
        "NeutralUnitFunc.txt", "NeutralUnitStrings.txt", "HumanAbilityFunc.txt", "OrcAbilityFunc.txt",
        "UndeadAbilityFunc.txt", "NightElfAbilityFunc.txt", "NeutralAbilityFunc.txt",
        "HumanUpgradeFunc.txt", "OrcUpgradeFunc.txt", "UndeadUpgradeFunc.txt", "NightElfUpgradeFunc.txt",
        "ItemAbilityFunc.txt", "ItemAbilityStrings.txt", "UnitGlobalStrings.txt", "UnitSkin.txt", "ItemSkin.txt",
        "AbilitySkin.txt", "UpgradeSkin.txt",
    )]
)
# giu thu tu, bo trung (khong phan biet hoa thuong)
_seen = set()
KNOWN_FILES = [n for n in KNOWN_FILES if not (n.lower() in _seen or _seen.add(n.lower()))]

ORPHAN_KEEP = {"war3map.j", "war3map.lua", "war3map.wts", "war3map.w3i?", "data.slk", "profile.txt"}
TEXT_EXT = (".j", ".lua", ".txt", ".wts", ".ai", ".slk", ".ini", ".fdf", ".toc")


def app_dir():
    """Thu muc cua chuong trinh: canh file .exe khi da dong goi (PyInstaller), nguoc lai la thu muc hien hanh."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.getcwd()


def default_output_root():
    """wc3_output/ canh .exe (khi dong goi) - KHONG nam trong thu muc giai nen tam _MEIxxxx."""
    if getattr(sys, "frozen", False):
        return os.path.join(app_dir(), "wc3_output")
    return "wc3_output"


def _script_valid(data):
    return len(data) > 20 and (b"function" in data or b"globals" in data)


def _orphan_script_rank(kind, data):
    """diem de chon script chinh trong cac block mo coi (cao hon = tot hon)"""
    jass = kind == "war3map.j"
    main = bool(re.search(rb"function\s+main\s+takes\s+nothing", data)) if jass else bool(re.search(rb"function\s+main\b", data))
    cfg = b"function config takes" in data
    return (jass and main, jass and cfg, main, jass, len(data))


def safe_name(path):
    base = os.path.splitext(os.path.basename(path))[0]
    return "".join(c if c.isalnum() or c in "._- " else "_" for c in base).strip() or "map"


SOURCE_MARKER = ".wc3_map_source.json"      # ghi duong dan map so huu thu muc _data (de tach map trung ten)
GENERATED_MANIFEST = ".wc3_generated.json"   # danh sach file do tool ghi lan truoc (chi xoa nhung file nay)


def canonical_map_path(path):
    """Duong dan tuyet doi, giai symlink; Windows: khong phan biet hoa/thuong."""
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def map_path_hash(path, n=8):
    return hashlib.sha1(canonical_map_path(path).encode("utf-8", "surrogateescape")).hexdigest()[:n]


def _read_marker(d):
    try:
        with open(os.path.join(d, SOURCE_MARKER), encoding="utf-8") as fh:
            v = json.load(fh)
        return v.get("map") if isinstance(v, dict) else None
    except (OSError, ValueError):
        return None


def output_dir_for(map_path, output_root="wc3_output"):
    """Thu muc ket qua ON DINH cho 1 map.
    - Thu muc cu <ten>_data (ban truoc v4.25): dung lai neu da duoc danh dau la cua CHINH map nay, hoac chua co
      dau va chua bi map khac cung ten chiem (tuong thich nguoc: giu cache / craft_recipes.json cu).
    - Neu <ten>_data thuoc map khac (2 map cung ten file o 2 thu muc) -> <ten>__<hash duong dan>_data.
    Cung 1 map (cung duong dan) luon ra cung 1 thu muc; 2 map khac duong dan khong bao gio dung chung."""
    name = safe_name(map_path)
    me = canonical_map_path(map_path)
    legacy = os.path.join(output_root, "%s_data" % name)
    if not os.path.exists(legacy):
        return legacy
    if os.path.isdir(legacy):
        owner = _read_marker(legacy)
        if owner is None or owner == me:
            return legacy
    for n in (8, 12, 16, 40):
        cand = os.path.join(output_root, "%s__%s_data" % (name, map_path_hash(map_path, n)))
        if not os.path.isdir(cand):
            return cand
        owner = _read_marker(cand)
        if owner is None or owner == me:
            return cand
    return cand


class FileResult:
    def __init__(self, name):
        self.name = name
        self.status = "missing"     # ok | missing | failed
        self.size = None
        self.backend = None
        self.error = None
        self.notes = []
        self.flags = None
        self.data = None

    def to_dict(self):
        return {"name": self.name, "status": self.status, "size": self.size, "backend": self.backend,
                "error": self.error, "notes": self.notes,
                "flags": ("0x%08X" % self.flags) if self.flags is not None else None}


def line_count(text):
    """So dong that: \r\n, \n va \r le deu la xuong dong (v4.6: script co \r rieng le bi dem thieu dong)."""
    if not text:
        return 0
    return text.count("\n") + text.count("\r") - text.count("\r\n") + 1


class AnalysisResult:
    def __init__(self):
        self.map_path = None
        self.output_dir = None
        self.files = []            # list[FileResult]
        self.script_name = None
        self.script_text = ""
        self.script_lossy = False
        self.objects = {}          # kind -> parsed
        self.object_text = {}      # kind -> readable text
        self.wts = {}
        self.w3i = None
        self.summary_text = ""
        self.report_text = ""
        self.archive_info = {}
        self.orphans = []
        self.errors = []
        self.log_lines = []
        self.written_files = []
        self.list_stats = {}
        self.lists = None          # {'item'|'unit'|'ability': [ {id,name,description,icon} ]}
        self.icon_data = {}        # {duong_dan_icon_lower: bytes BLP/DDS lay tu map}
        self.game_icons = None     # wc3_icons.GameIcons (icon goc cua game) neu co thu muc Warcraft III

    @property
    def found_files(self):
        return [f for f in self.files if f.status == "ok"]

    def full_object_text(self):
        return "\n\n".join(self.object_text[k] for k in self.object_text)


class _MpyqBackend:
    """Fallback: dung mpyq. mpyq tu quet header MPQ o boi so 512 byte."""

    def __init__(self, path):
        if _MpyqArchive is None:
            raise RuntimeError("mpyq chua cai")
        fh = open(path, "rb")
        try:
            self.arc = _MpyqArchive(fh, listfile=False)
        except Exception:
            fh.close()   # mpyq loi khi doc header -> khong de ro ri file
            raise

    def read(self, name):
        data = self.arc.read_file(name)
        if data is None:
            raise wc3_mpq.MPQError("mpyq: khong co file")
        return data


def analyze(map_path, output_root="wc3_output", log=None, extract_all=False, deep=False,
            fields_json=None, use_mpyq=True, save=True, progress=None, game_dir=None):
    """Phan tich 1 map. Tra ve AnalysisResult. log(msg) nhan chuoi.
    game_dir: thu muc Warcraft III (icon goc cua game) - None = khong dung."""
    holder = []
    try:
        return _analyze(map_path, output_root, log, extract_all, deep, fields_json, use_mpyq, save, progress,
                        holder, game_dir)
    finally:
        for h in holder:
            try:
                h()
            except Exception:
                pass


def _analyze(map_path, output_root, log, extract_all, deep, fields_json, use_mpyq, save, progress, holder,
             game_dir=None):
    res = AnalysisResult()
    res.map_path = map_path

    def L(msg):
        res.log_lines.append(msg)
        if log:
            log(msg)

    t0 = time.time()
    out_dir = output_dir_for(map_path, output_root)
    res.output_dir = out_dir
    L("[*] Phan tich: %s" % os.path.basename(map_path))

    # ---- mo archive
    arc = None
    try:
        arc = wc3_mpq.MPQArchive(map_path)
        holder.append(arc.close)
    except (wc3_mpq.MPQError, OSError) as e:
        L("[!] Bo doc MPQ tu viet that bai: %s" % e)
        res.errors.append("open: %s" % e)
    mpyq_b = None
    if use_mpyq and _MpyqArchive is not None:
        try:
            mpyq_b = _MpyqBackend(map_path)
            holder.append(lambda: mpyq_b.arc.file.close())
        except Exception as e:
            if arc is None:
                L("[!] mpyq cung that bai: %s" % e)
    if arc is None and mpyq_b is None:
        L("[!] Khong mo duoc map. File co the khong phai MPQ / bi hong / bi ma hoa dac biet.")
        return res
    if arc is not None:
        res.archive_info = dict(arc.header)
        res.archive_info["hm3w"] = arc.hm3w
        res.archive_info["notes"] = list(arc.notes)
        L("[*] MPQ header @0x%X, sector %d, hash=%d, block=%d" % (
            arc.header["offset"], arc.header["sector_size"], arc.header["hash_entries"], arc.header["block_entries"]))
        for n in arc.notes:
            L("    ! " + n)
        if arc.hm3w:
            L("[*] HM3W: %s" % re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", arc.hm3w["name"]))
    else:
        L("[*] Dung mpyq (bo doc tu viet khong mo duoc)")

    def fetch(fname, validator=None):
        fr = FileResult(fname)
        own_missing = False
        if arc is not None:
            try:
                data, info = arc.read_file_ex(fname, validator)
                fr.status, fr.data, fr.size, fr.backend = "ok", data, len(data), "wc3_mpq"
                fr.notes = info["notes"]
                fr.flags = info["flags"]
                return fr
            except wc3_mpq.MPQError as e:
                msg = str(e)
                own_missing = msg.startswith("khong co trong hash table")
                fr.error = msg
                if not own_missing:
                    fr.status = "failed"
        if mpyq_b is not None and (not own_missing or arc is None):
            try:
                data = mpyq_b.read(fname)
                if data and (not validator or validator(data)):
                    fr.status, fr.data, fr.size, fr.backend, fr.error = "ok", data, len(data), "mpyq", None
                    return fr
            except Exception as e:
                if arc is None:
                    fr.status = "failed"
                    fr.error = "mpyq: %s" % e
        return fr

    # ---- 1) tat ca ten da biet
    names = list(KNOWN_FILES)
    listed = []
    lf = fetch("(listfile)")
    if lf.status == "ok":
        listed = [n for n in (arc.listfile() if arc else []) if n.lower() not in _seen]
        if listed:
            L("[+] (listfile) co %d ten" % len(listed))
    for n in listed:
        if n.lower() not in {x.lower() for x in names}:
            names.append(n)

    results = {}
    total = len(names)
    heavy_ext = (".mdx", ".mdl", ".blp", ".tga", ".mp3", ".wav", ".ogg", ".dds", ".png")
    for i, n in enumerate(names):
        if progress:
            progress(i, total)
        if n.lower() in {k.lower() for k in results}:
            continue
        low = n.lower()
        if n in listed and not extract_all and low.endswith(heavy_ext):
            continue
        if n in listed and not extract_all and not (low.endswith(TEXT_EXT) or low.startswith("war3map")):
            continue
        validator = _script_valid if low.endswith((".j", ".lua")) and low.startswith(("war3map", "scripts")) else None
        results[n] = fetch(n, validator)
    # sort: ok first then failed, rest missing in KNOWN order
    # ---- 1b) file trong war3map.imp
    imp = results.get("war3map.imp")
    imported = []
    if imp is not None and imp.status == "ok":
        imported = parse_imp(imp.data)
        L("[+] war3map.imp liet ke %d file import" % len(imported))
        if extract_all:
            for n in imported:
                if n not in results:
                    results[n] = fetch(n)
        else:
            # chi doc cac file text-like trong imp
            for n in imported:
                if n not in results and n.lower().endswith(TEXT_EXT):
                    results[n] = fetch(n)

    # ---- 2) script
    script = None
    for cand in SCRIPT_CANDIDATES:
        r = results.get(cand)
        if r is not None and r.status == "ok":
            script = r
            break
    orphan_note = ""
    need_deep = deep or script is None
    if need_deep and arc is not None:
        L("[*] %s -> quet cac block khong co ten (nhan dang theo noi dung)..." %
          ("Che do deep" if deep else "Khong tim thay script bang ten"))
        known_ok = [n for n, r in results.items() if r.status == "ok"]
        orphan_scripts = []
        orphans = arc.recover_orphans(known_ok, keep_types=ORPHAN_KEEP, progress=None)
        res.orphans = [{k: v for k, v in o.items() if k != "data"} for o in orphans]
        by = {}
        for o in orphans:
            by[o["guess"] or o.get("error") or "unknown"] = by.get(o["guess"] or o.get("error") or "unknown", 0) + 1
        L("    block mo coi: %d  %s" % (len(orphans), dict(sorted(by.items(), key=lambda kv: -kv[1])[:8])))
        for o in orphans:
            if o["data"] is None:
                continue
            g = o["guess"]
            if g in ORPHAN_KEEP:
                nm = "orphan_block%d_%s" % (o["block"], g.rstrip("?"))
                if g in ("data.slk", "profile.txt"):
                    nm = "orphan_block%d.%s" % (o["block"], g.split(".")[1])
                fr = FileResult(nm)
                fr.status, fr.data, fr.size, fr.backend = "ok", o["data"], len(o["data"]), "wc3_mpq(orphan)"
                fr.notes = ["block %d khong co ten - nhan dang theo noi dung" % o["block"]]
                results[nm] = fr
                if g in ("war3map.j", "war3map.lua") and _script_valid(o["data"]):
                    orphan_scripts.append((o["block"], g, fr, nm))
        # v4.12: nhieu block mo coi giong script (map KKWE: war3map.j that bi doi ten, con co file Lua phu nhu
        # "leak detector"): chon script chinh = co `function main takes` (JASS) > Lua entry > con lai theo kich thuoc
        if script is None and orphan_scripts:
            blk, g, fr, nm = max(orphan_scripts, key=lambda t: _orphan_script_rank(t[1], t[2].data))
            script = fr
            script.name = nm
            L("[+] Phuc hoi script tu block %d (%s)%s" % (blk, g, (" - chon trong %d ung vien" % len(orphan_scripts))
                                                          if len(orphan_scripts) > 1 else ""))
    res.files = list(results.values())

    # ---- script
    if script is not None:
        res.script_name = script.name
        txt = script.data
        for enc in ("utf-8",):
            try:
                res.script_text = txt.decode(enc)
                break
            except UnicodeDecodeError:
                res.script_text = txt.decode("utf-8", "replace")
                res.script_lossy = True      # co byte khong phai UTF-8 -> khong cho ghi lai script
        L("[+] Script: %s (%s byte, %d dong) [%s]" % (script.name, format(script.size, ","),
                                                      line_count(res.script_text), script.backend))
    else:
        L("[-] Khong tim thay script (war3map.j / war3map.lua)")

    # ---- wts, w3i
    wr = results.get("war3map.wts")
    if wr is not None and wr.status == "ok":
        res.wts = od.parse_wts(wr.data)
        L("[+] war3map.wts: %d chuoi" % len(res.wts))
    elif wr is not None and wr.status == "failed":
        L("[!] war3map.wts loi: %s" % wr.error)
    else:
        for r in res.files:
            if r.name.endswith("war3map.wts") and r.status == "ok":
                res.wts = od.parse_wts(r.data)
    wi = results.get("war3map.w3i")
    if wi is not None and wi.status == "ok":
        res.w3i = od.parse_w3i(wi.data)
        if res.w3i and res.wts:
            for k in ("name", "author", "description"):
                v = res.w3i.get(k)
                rv = od.resolve_trigstr_value(v, res.wts)
                if rv is not None:
                    res.w3i[k] = rv

    # ---- object data
    fields = od.FieldTable(fields_json)
    summary = []
    for fname, label in OBJECT_FILES.items():
        r = results.get(fname)
        if r is None or r.status != "ok":
            if r is not None and r.status == "failed":
                L("[!] %s: khong doc duoc: %s" % (fname, r.error))
            else:
                L("[-] Khong co %s" % fname)
            continue
        kind = fname.rsplit(".", 1)[1]
        parsed = od.parse_object_file(r.data, kind)
        n_res = od.resolve_trigstr(parsed, res.wts) if res.wts else 0
        od.annotate_fields(parsed, fields)
        res.objects[kind] = parsed
        res.object_text[kind] = od.format_objects_text(parsed, fields)
        if parsed.get("error"):
            L("[!] %s: %s" % (label, parsed["error"]))
        else:
            L("[+] %s: Original=%d, Custom=%d%s%s" % (
                label, len(parsed["original"]), len(parsed["custom"]),
                (", TRIGSTR giai=%d" % n_res) if n_res else "",
                "  (!)" if parsed["warnings"] else ""))
            for w in parsed["warnings"]:
                L("    ! " + w)
        summary.extend(od.objects_summary_lines(parsed))
        summary.append("")
    res.summary_text = "\n".join(summary)
    try:
        res.lists = wc3_lists.build_lists(res)
        L("[+] Danh sach: %s" % ", ".join("%s=%d" % (k, len(v)) for k, v in res.lists.items()))
        hs = res.list_stats.get("hero", {})
        L("[+] Hero: %d%s" % (hs.get("heroes", 0), "" if not (hs.get("by_id_only") or hs.get("by_attr_only")) else
                              "  (!) lech: ID-hoa-nhung-khong-co-thuoc-tinh=%s, co-thuoc-tinh-nhung-ID-thuong=%s" %
                              (hs.get("by_id_only")[:10], hs.get("by_attr_only")[:10])))
    except Exception as e:  # khong de loi gop danh sach lam hong phan tich
        res.lists = {"item": [], "unit": [], "ability": []}
        L("[!] Loi tao danh sach: %s" % e)

    # icon: lay tu map (biet ten nen khong can listfile); icon goc -> thu muc game (neu co)
    try:
        def _read_icon(name):
            if arc is not None:
                try:
                    if arc.has_file(name):
                        return arc.read_file(name)
                except wc3_mpq.MPQError:
                    pass
            if mpyq_b is not None:
                try:
                    return mpyq_b.read(name)
                except Exception:
                    return None
            return None
        res.icon_data, ist = wc3_icons.collect_map_icons(_read_icon, res.lists or {})
        if game_dir:
            gi = wc3_icons.GameIcons(game_dir)
            res.game_icons = gi
            holder.append(gi.close)
            if not gi.ok:
                L("[!] Thu muc Warcraft III: %s" % gi.error)
        cnt = {"map": 0, "game": 0, "bundled": 0, None: 0}
        for key in ("unit", "item", "ability"):
            for r in res.lists.get(key, []):
                if r.get("icon"):
                    cnt[wc3_icons.resolve(r["icon"], res.icon_data, res.game_icons)[0]] += 1
        ist["bundled"], ist["unresolved"] = cnt["bundled"], cnt[None]
        if res.game_icons is not None and res.game_icons.ok:
            ist["builtin_found"] = cnt["game"]
        res.list_stats["icons"] = ist
        L("[+] Icon: %d/%d object co duong dan icon: %d tu map (%d file) | %d tu goi icon dong goc (WC3 1.31.1)%s | %d chua co" % (
            ist["with_path"], ist["objects"], ist["in_map"], ist["unique_in_map"], cnt["bundled"],
            (" | %d tu thu muc game" % cnt["game"]) if "builtin_found" in ist else "", cnt[None]))
    except Exception as e:
        L("[!] Loi lay icon: %s" % e)

    res.report_text = build_report(res, arc, time.time() - t0)
    if save:
        write_outputs(res, fields, full=extract_all, output_root=output_root)
        L("[*] Da luu: %s" % os.path.abspath(out_dir))
    L("[*] Hoan tat (%.1fs)" % (time.time() - t0))
    return res


def parse_imp(data):
    """war3map.imp -> list ten file import (thu ca ten tho va 'war3mapImported\\<ten>')."""
    import struct
    names = []
    try:
        _ver, cnt = struct.unpack_from("<II", data, 0)
        off = 8
        for _ in range(min(cnt, 100000)):
            off += 1  # flag: 0/5/8/10 (kieu duong dan)
            end = data.index(b"\x00", off)
            nm = data[off:end].decode("utf-8", "replace")
            off = end + 1
            if nm:
                names.append(nm)
                if "\\" not in nm and "/" not in nm:
                    names.append("war3mapImported\\" + nm)
    except (struct.error, ValueError, IndexError):
        pass
    return names


def build_report(res, arc, elapsed):
    L = []
    L.append("BAO CAO PHAN TICH  -  WC3 RPG Map Analyzer v%s" % VERSION)
    L.append("Map: %s" % os.path.basename(res.map_path))
    L.append("Thoi gian: %.1fs" % elapsed)
    L.append("")
    if res.archive_info:
        h = res.archive_info
        L.append("[MPQ] offset=0x%X  format=%s  sector=%s  hash=%s/%s  block=%s/%s" % (
            h.get("offset", 0), h.get("format_version"), h.get("sector_size"),
            h.get("hash_entries"), h.get("hash_entries_in_header"),
            h.get("block_entries"), h.get("block_entries_in_header")))
        for n in h.get("notes", []):
            L.append("  ! " + n)
        if h.get("hm3w"):
            L.append("[HM3W] ten=%s  max_players=%s" % (re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", h["hm3w"]["name"]),
                                                      h["hm3w"]["max_players"]))
    if res.w3i and not res.w3i.get("error"):
        L.append("[w3i] ten=%s | tac gia=%s | players=%s" % (
            re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", str(res.w3i.get("name"))), res.w3i.get("author"),
            res.w3i.get("recommended_players")))
    L.append("")
    ok = [f for f in res.files if f.status == "ok"]
    failed = [f for f in res.files if f.status == "failed"]
    L.append("FILE TRICH XUAT DUOC (%d):" % len(ok))
    for f in ok:
        L.append("  + %-34s %12s byte  [%s]%s" % (f.name, format(f.size, ","), f.backend,
                                                  ("  ! " + "; ".join(f.notes)) if f.notes else ""))
    if failed:
        L.append("")
        L.append("FILE CO TRONG MAP NHUNG LOI (%d):" % len(failed))
        for f in failed:
            L.append("  x %-34s %s" % (f.name, f.error))
    miss = [f.name for f in res.files if f.status == "missing"]
    L.append("")
    L.append("KHONG CO TRONG MAP (%d): %s" % (len(miss), ", ".join(miss[:60]) + (" ..." if len(miss) > 60 else "")))
    if res.orphans:
        L.append("")
        c = {}
        for o in res.orphans:
            k = o.get("guess") or ("loi: " + o["error"] if o.get("error") else "khong ro")
            c[k] = c.get(k, 0) + 1
        L.append("BLOCK KHONG CO TEN (%d): %s" % (len(res.orphans), c))
    L.append("")
    L.append("SCRIPT: %s" % (res.script_name or "KHONG TIM THAY"))
    L.append("")
    L.append("OBJECT DATA:")
    L.append(res.summary_text or "  (khong co)")
    return "\n".join(L)


def _safe_rel(name):
    parts = [re.sub(r'[<>:"|?*\x00-\x1f]', "_", p) for p in re.split(r"[\\/]+", name) if p not in ("", ".", "..")]
    return os.path.join(*parts) if parts else "unnamed"


# --- nhom file cho che do gon (mac dinh) ---
CATEGORIES = [
    # (thu muc, kind object data, ten file parsed, SLK, regex ten file *Strings/*Func txt)
    ("unit", "w3u", "units", ["UnitData.slk", "UnitBalance.slk", "UnitUI.slk", "UnitWeapons.slk", "UnitAbilities.slk"],
     re.compile(r"^units\\(\w*UnitStrings|\w*UnitFunc|UnitSkin)\.txt$", re.I)),
    ("ability", "w3a", "abilities", ["AbilityData.slk"],
     re.compile(r"^units\\(\w*AbilityStrings|\w*AbilityFunc|AbilitySkin)\.txt$", re.I)),
    ("item", "w3t", "items", ["ItemData.slk"],
     re.compile(r"^units\\(ItemStrings|ItemFunc|ItemSkin)\.txt$", re.I)),
]


def _file_map(res):
    return {f.name.lower(): f for f in res.files if f.status == "ok" and f.data is not None}


def merge_slks(slk_blobs):
    """[(ten, bytes)] -> (header, rows) gop theo cot dau (ID). Cot trung ten o file sau -> 'cot@File'."""
    header = []
    col_index = {}
    rows = {}
    order = []
    for fname, data in slk_blobs:
        tab = wc3_slk.parse_slk(data)
        if not tab:
            continue
        head = tab[0]
        stem = os.path.splitext(fname)[0]
        mapping = []
        for ci, col in enumerate(head):
            if ci == 0:
                if not header:
                    header.append(col or "ID")
                    col_index[header[0]] = 0
                mapping.append(0)
                continue
            name = col or ("col%d" % ci)
            if name in col_index:
                name = "%s@%s" % (name, stem)
            if name not in col_index:
                col_index[name] = len(header)
                header.append(name)
            mapping.append(col_index[name])
        for r in tab[1:]:
            if not r or not r[0]:
                continue
            key = r[0]
            if key not in rows:
                rows[key] = {}
                order.append(key)
            for ci, v in enumerate(r):
                if ci and v != "" and ci < len(mapping):
                    rows[key].setdefault(mapping[ci], v)
    out = []
    for k in order:
        row = [""] * len(header)
        row[0] = k
        for ci, v in rows[k].items():
            row[ci] = v
        out.append(row)
    return header, out


def _write_csv(path, header, rows):
    import csv
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def _load_manifest(out):
    try:
        with open(os.path.join(out, GENERATED_MANIFEST), encoding="utf-8") as fh:
            v = json.load(fh)
        fs = v.get("files") if isinstance(v, dict) else None
        return [f for f in fs if isinstance(f, str)] if isinstance(fs, list) else None
    except (OSError, ValueError):
        return None


def _inside(out_abs, rel):
    p = os.path.abspath(os.path.join(out_abs, rel))
    return p if p != out_abs and os.path.commonpath([p, out_abs]) == out_abs else None


_remove_skip = (SOURCE_MARKER, GENERATED_MANIFEST)


def _remove_stale_generated(out, previous, current):
    """Xoa file tool da ghi o lan truoc nhung lan nay khong con ghi (vd. chay --all roi chay gon).
    KHONG BAO GIO xoa file khac: file nguoi dung tu them, craft_recipes.json (sua tay), ... deu giu nguyen.
    Thu muc cu khong co manifest (tao boi ban cu): khong xoa gi ca."""
    if not previous:
        return []
    out_abs = os.path.abspath(out)
    cur = {c.replace(os.sep, "/") for c in current}
    removed, dirs = [], set()
    for rel in previous:
        rel = rel.replace(chr(92), "/")
        if rel in cur or rel in _remove_skip:
            continue
        p = _inside(out_abs, rel)
        if p is None:
            continue
        try:
            if os.path.islink(p) or os.path.isfile(p):
                os.remove(p)
                removed.append(rel)
                d = os.path.dirname(p)
                while d != out_abs and os.path.commonpath([d, out_abs]) == out_abs:
                    dirs.add(d)
                    d = os.path.dirname(d)
        except OSError:
            pass
    for d in sorted(dirs, key=len, reverse=True):
        try:
            if os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)          # chi xoa thu muc RONG
        except OSError:
            pass
    return removed


def write_outputs(res, fields, full=False, output_root=None):
    out = res.output_dir
    previous = _load_manifest(out) if os.path.isdir(out) else None
    os.makedirs(out, exist_ok=True)
    try:
        with open(os.path.join(out, SOURCE_MARKER), "w", encoding="utf-8") as fh:
            json.dump({"map": canonical_map_path(res.map_path)}, fh, ensure_ascii=False, indent=1)
    except OSError:
        pass
    written = []

    def wbytes(rel, data):
        p = os.path.join(out, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(data)
        written.append(rel)

    def wtext(rel, text):
        wbytes(rel, text.encode("utf-8"))

    def wjson(rel, obj):
        wtext(rel, json.dumps(obj, indent=2, ensure_ascii=False))

    fmap = _file_map(res)
    # 1) script: moi script tim thay (war3map.j va/hoac war3map.lua)
    done_ext = set()
    prim = next((f for f in res.files if f.name == res.script_name), None)
    cands = ([prim] if prim else []) + [fmap.get(n.lower()) for n in SCRIPT_CANDIDATES]
    for f in cands:
        if f is None or f.status != "ok" or not _script_valid(f.data):
            continue
        ext = ".lua" if f.name.lower().endswith("lua") else ".j"
        if ext in done_ext:
            continue
        done_ext.add(ext)
        wbytes(os.path.join("script", "war3map" + ext), f.data)
    # 2) unit / ability / item: danh sach toi gian (id, name, description) - luon ghi
    lists = res.lists if res.lists is not None else wc3_lists.build_lists(res)
    res.lists = lists
    list_names = {"unit": "units", "ability": "abilities", "item": "items"}
    for key, recs in lists.items():
        if recs:
            wtext(os.path.join(key, list_names[key] + ".csv"), wc3_lists.to_csv(recs))
            wtext(os.path.join(key, list_names[key] + ".txt"), wc3_lists.to_txt(recs))
    # 2b) chi tiet (chi o che do day du) -> <loai>/chi_tiet/
    cat_info = {}
    for folder, kind, base, slks, txt_re in CATEGORIES:
        info = {"objects": None, "slk_rows": 0, "strings": 0, "records": len(lists.get(folder, []))}
        det = os.path.join(folder, "chi_tiet")
        parsed = res.objects.get(kind)
        if parsed is not None:
            info["objects"] = (len(parsed["original"]), len(parsed["custom"]))
        blobs = [(s, fmap["units\\" + s.lower()].data) for s in slks if ("units\\" + s.lower()) in fmap
                 and fmap["units\\" + s.lower()].data]
        if blobs:
            info["slk_files"] = [b[0] for b in blobs]
        if not full:
            cat_info[folder] = info
            continue
        raw = fmap.get("war3map." + kind)
        if raw is not None:
            wbytes(os.path.join(det, "war3map." + kind), raw.data)
        if parsed is not None:
            wjson(os.path.join(det, base + "_objectdata.json"), parsed)
            wtext(os.path.join(det, base + "_objectdata.txt"), res.object_text[kind])
        if blobs:
            try:
                header, rows = merge_slks(blobs)
                if rows:
                    _write_csv(os.path.join(out, det, base + "_slk.csv"), header, rows)
                    written.append(os.path.join(det, base + "_slk.csv"))
                    info["slk_rows"] = len(rows)
            except Exception as e:
                res.log_lines.append("[!] SLK %s: %s" % (folder, e))
        merged = {}
        for f in res.files:
            if f.status == "ok" and f.data and txt_re.match(f.name):
                for oid, kv in wc3_slk.parse_profile_txt(f.data).items():
                    d = merged.setdefault(oid, {})
                    for k, v in kv.items():
                        d.setdefault(k, v)
        if merged:
            wjson(os.path.join(det, base + "_strings.json"), merged)
            info["strings"] = len(merged)
        cat_info[folder] = info
    # 3) che do day du: moi thu con lai
    if full:
        for f in res.files:
            if f.status != "ok" or f.data is None:
                continue
            if f.name in ("(listfile)", "(attributes)", "(signature)", "(user data)"):
                rel = f.name.strip("()") + (".txt" if f.name == "(listfile)" else ".bin")
            else:
                rel = _safe_rel(f.name)
            wbytes(os.path.join("raw", rel), f.data)
        for kind, parsed in res.objects.items():
            if kind in ("w3u", "w3a", "w3t"):
                continue
            wjson(os.path.join("other", "%s.json" % kind), parsed)
            wtext(os.path.join("other", "%s.txt" % kind), res.object_text[kind])
        if res.wts:
            wjson(os.path.join("other", "wts.json"), {str(k): v for k, v in sorted(res.wts.items())})
        if res.w3i:
            wjson(os.path.join("other", "w3i.json"), res.w3i)
        for f in res.files:
            low = f.name.lower()
            if f.status == "ok" and f.data and low.endswith(".slk"):
                p = os.path.join(out, "other", "slk", os.path.basename(_safe_rel(f.name)) + ".csv")
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "w", encoding="utf-8-sig", newline="") as fh:
                    fh.write(wc3_slk.slk_to_csv(f.data))
                written.append(os.path.relpath(p, out))
        n_ic = write_icons(res, out, written)
        if n_ic:
            cat_info["icons"] = {"png": n_ic}
        wtext("report.txt", res.report_text)
        wjson("report.json", {"map": os.path.basename(res.map_path), "archive": res.archive_info,
                              "files": [f.to_dict() for f in res.files], "orphans": res.orphans,
                              "script": res.script_name, "log": res.log_lines})
    # 4) summary ngan
    wtext("summary.txt", build_short_summary(res, cat_info, written + ["summary.txt"], full))
    res.written_files = sorted(written + ["summary.txt"])
    _remove_stale_generated(out, previous, res.written_files)
    try:
        with open(os.path.join(out, GENERATED_MANIFEST), "w", encoding="utf-8") as fh:
            json.dump({"files": [w.replace(os.sep, "/") for w in res.written_files]}, fh, ensure_ascii=False, indent=0)
    except OSError:
        pass
    return res.written_files


def write_icons(res, out, written, size=64):
    """icons/<unit|item|ability>/<id>.png (64x64). Tra ve so file da ghi."""
    n = 0
    cache, used = {}, set()
    for key in ("unit", "item", "ability"):
        for r in (res.lists or {}).get(key, []):
            p = r.get("icon")
            if not p:
                continue
            k = wc3_icons.norm_path(p).lower()
            if k not in cache:
                d = wc3_icons.resolve(p, res.icon_data, res.game_icons)[1]
                png = None
                if d:
                    try:
                        png = wc3_icons.to_png_bytes(wc3_icons.decode_icon(d), size)
                    except Exception:
                        png = None
                cache[k] = png
            png = cache[k]
            if not png:
                continue
            base = re.sub(r'[\\/:*?"<>|]', "_", r["id"])
            rel = os.path.join("icons", key, base + ".png")
            if rel.lower() in used:   # rawcode phan biet hoa/thuong, Windows thi khong
                rel = os.path.join("icons", key, "%s_%s.png" % (base, r["id"].encode("latin-1", "replace").hex()))
            used.add(rel.lower())
            fp = os.path.join(out, rel)
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp, "wb") as fh:
                fh.write(png)
            written.append(rel)
            n += 1
    return n


def build_short_summary(res, cat_info, written, full):
    strip = lambda s: re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", str(s or ""))
    L = ["WC3 RPG Map Analyzer v%s - %s" % (VERSION, os.path.basename(res.map_path))]
    if res.w3i and not res.w3i.get("error"):
        L.append("Ten map : %s" % strip(res.w3i.get("name")))
        L.append("Tac gia : %s" % strip(res.w3i.get("author")))
    sf = next((f for f in res.files if f.name == res.script_name), None)
    L.append("Script  : %s" % (("%s (%s byte, %d dong)" % (res.script_name, format(sf.size, ","),
                                                           line_count(res.script_text))) if sf else "KHONG TIM THAY"))
    lab = {"item": "Item   ", "unit": "Unit   ", "ability": "Ability"}
    for folder in ("item", "unit", "ability"):
        i = cat_info.get(folder, {})
        parts = ["%d muc" % i.get("records", 0)]
        if folder == "unit" and res.lists:
            nh = sum(1 for r in res.lists.get("unit", []) if r.get("hero"))
            parts[0] += " (%d hero, %d co ability)" % (
                nh, sum(1 for r in res.lists["unit"] if r.get("abilities") or r.get("hero_abilities")))
        src = []
        if i.get("objects"):
            src.append("object data %d+%d" % i["objects"])
        if i.get("slk_files"):
            src.append("SLK")
        if src:
            parts.append("co: " + ", ".join(src))
        L.append("%s : %s" % (lab[folder], " | ".join(parts)))
    ist = (res.list_stats or {}).get("icons")
    if ist:
        L.append("Icon    : %d object lay icon tu map (%d file), %d tu goi icon dong goc (WC3 1.31.1)%s, %d chua co" % (
            ist["in_map"], ist["unique_in_map"], ist.get("bundled", 0),
            (", %d tu thu muc game" % ist["builtin_found"]) if "builtin_found" in ist else "", ist.get("unresolved", 0)))
    failed = [f for f in res.files if f.status == "failed"]
    if failed:
        L.append("File loi: " + ", ".join("%s (%s)" % (f.name, f.error) for f in failed[:10]))
    L.append("Che do  : %s" % ("day du (--all)" if full else "gon (mac dinh) - bat 'Xuat day du' / --all de lay moi file"))
    L.append("")
    L.append("File da ghi:")
    icons = [w for w in written if w.replace(os.sep, "/").startswith("icons/")]
    for w in sorted(w for w in written if w not in icons):
        L.append("  " + w.replace(os.sep, "/"))
    if icons:
        L.append("  icons/<unit|item|ability>/<id>.png  (%d file PNG 64x64)" % len(icons))
    return "\n".join(L) + "\n"


def _cli_edit(a):
    import json
    import wc3_edit
    log = None if a.quiet else print
    res = analyze(a.map, a.output or default_output_root(), log=None, save=False, use_mpyq=not a.no_mpyq)
    if not res.files:
        print("[!] Khong doc duoc map")
        return 1
    ed = wc3_edit.MapEditor(res)
    try:
        if a.apply_edits:
            with open(a.apply_edits, encoding="utf-8-sig") as fh:
                n = ed.apply_json(json.load(fh))
            if log:
                log("[+] Ap dung %d sua doi" % n)
            if ed.script_text is not None:
                for w in wc3_edit.jass_check(ed.script_text)[:20]:
                    print("[!] JASS: " + w)
        out = a.save_map or wc3_edit.default_out_path(a.map)
        rep = ed.save(out, log=log)
    except (wc3_edit.EditError, OSError, ValueError) as e:
        print("[!] Loi: %s" % e)
        return 1
    for w in rep.get("warnings", []):
        print("[!] " + w)
    return 0


def _cli_mod_menu(a):
    import wc3_modmenu
    args = [a.map, "--version", a.mod_menu, "--hotkey", a.mod_hotkey]
    if a.mod_builtin:
        args.append("--builtin")
    if a.mod_ascii:
        args.append("--ascii-ui")
    if a.mod_out:
        args += ["--out", a.mod_out]
    if a.output:
        args += ["--output-root", a.output]
    if a.quiet:
        args.append("-q")
    return wc3_modmenu.main(args)


def _safe_stdout():
    """Console Windows (cp1252...) khong in duoc tieng Viet -> thay ky tu loi thay vi crash."""
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(errors="replace")
        except Exception:  # noqa: BLE001
            pass


def main(argv=None):
    _safe_stdout()
    ap = argparse.ArgumentParser(description="Trich xuat script + object data tu map Warcraft 3 (.w3x/.w3m)")
    ap.add_argument("map", help="duong dan map .w3x/.w3m")
    ap.add_argument("-o", "--output", default=None,
                    help="thu muc goc de luu (mac dinh wc3_output; khi chay .exe: wc3_output canh file .exe)")
    ap.add_argument("--all", action="store_true",
                    help="xuat day du: moi file (raw/, terrain, import, w3b/w3d/w3h/w3q, report.json...)")
    ap.add_argument("--deep", action="store_true", help="quet block khong co ten de phuc hoi file")
    ap.add_argument("--fields", help="file JSON bang dich field ID bo sung")
    ap.add_argument("--no-mpyq", action="store_true", help="khong dung mpyq lam fallback")
    ap.add_argument("--wc3-dir", help=argparse.SUPPRESS)   # an: thu muc WC3 co dien (MPQ/thu muc giai nen) de uu tien hon goi dong goc
    ap.add_argument("--apply-edits", metavar="EDITS.json",
                    help="ap dung sua doi (JSON) roi ghi map moi (xem README muc Sua map)")
    ap.add_argument("--save-map", metavar="OUT.w3x",
                    help="ghi map moi (mac dinh <map>_edited.w3x canh map goc); khong co --apply-edits = luu lai nguyen ven")
    ap.add_argument("--mod-menu", metavar="VER", choices=["1311", "1.31.1", "127", "1.27"],
                    help="nhung Mod Menu vao map roi ghi map moi: 1311 = 1.31.1 Frame UI | 127 = 1.27 DZ Dialog")
    ap.add_argument("--mod-hotkey", default="F7", help="phim bat/tat Mod Menu (1.31.1), mac dinh F7")
    ap.add_argument("--mod-builtin", action="store_true", help="Mod Menu: them item/unit goc cua WC3")
    ap.add_argument("--mod-ascii", action="store_true", help="Mod Menu: chu trong menu khong dau")
    ap.add_argument("--mod-out", metavar="OUT.w3x", help="Mod Menu: duong dan map xuat ra")
    ap.add_argument("-q", "--quiet", action="store_true")
    a = ap.parse_args(argv)
    if a.mod_menu:
        return _cli_mod_menu(a)
    if a.apply_edits or a.save_map:
        return _cli_edit(a)
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    res = analyze(a.map, a.output or default_output_root(), log=None if a.quiet else print, extract_all=a.all, deep=a.deep,
                  fields_json=a.fields, use_mpyq=not a.no_mpyq,
                  game_dir=a.wc3_dir)
    return 0 if res.files and any(f.status == "ok" for f in res.files) else 1


if __name__ == "__main__":
    sys.exit(main())
