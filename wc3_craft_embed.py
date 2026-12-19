# -*- coding: utf-8 -*-
"""v4.23: ket qua Quet AI ghep do NHUNG SAN trong map (file rieng cua tool, game bo qua).

File trong MPQ: wc3rpg\\craft_ai.json (JSON UTF-8). Cau truc = dung lop "AI da nhan" ma nut "Ap dung" ghi vao
craft_recipes.json:  confirmed {key|sig: {...}}  +  ai [cong thuc AI bo sung]  (+ confirmed_recipes: ban sao backend
da xac nhan, de van hien khi backend tren may nguoi dung tao key/sig khac).
Khi map KHONG co craft_recipes.json canh map -> tool nap file nay va hien "AI xac nhan" (ghi chu: ket qua AI nhung san).
"""
import json
import os
import time

EMBED_NAME = "wc3rpg\\craft_ai.json"
FORMAT = "wc3rpg-craft-ai"
FORMAT_VERSION = 1
NOTE = "kết quả AI nhúng sẵn"


def payload_from_scan(scan, model="", scan_date="", tool_version="", map_title="", script_sha1=""):
    """scan: dict giong ai.json cua pipeline / Quet AI (rows = crosscheck). Chi lay dong accept: CONFIRMED, AI_ONLY
    (cung tap ma GUI ap dung mac dinh). CONFLICT/REJECT/MISSING khong ap dung (CONFLICT giu lai de tham khao)."""
    import wc3_craft as C
    rows = scan.get("rows") or []
    by = "%s (%s%s)" % (NOTE, model or "AI", (", " + scan_date) if scan_date else "")
    conf_mark = dict(at=scan_date or "", by=by, embedded=True)
    confirmed, conf_recs, ai, conflicts = {}, [], [], []
    seen_ai = set()
    for r in rows:
        st = r.get("status")
        if st == "CONFIRMED" and r.get("accept") and r.get("backend"):
            b = r["backend"]
            confirmed[b["key"]] = dict(conf_mark)
            confirmed["sig:" + C.recipe_sig(b)] = dict(conf_mark)
            conf_recs.append({k: v for k, v in b.items() if k not in ("ai_confirmed",)})
        elif st == "AI_ONLY" and r.get("accept") and r.get("ai"):
            a = dict(r["ai"], origin="ai")
            if a.get("key") in seen_ai:
                continue
            seen_ai.add(a.get("key"))
            ai.append(a)
        elif st == "CONFLICT" and r.get("ai"):
            conflicts.append(dict(r["ai"], replaces=[(r.get("backend") or {}).get("key")]))
    n_conf = len(conf_recs)
    return dict(format=FORMAT, version=FORMAT_VERSION, tool=tool_version, map=map_title, script_sha1=script_sha1,
                scan_date=scan_date, model=model, embedded_at=time.strftime("%Y-%m-%d %H:%M:%S %z"),
                counts=dict(ai_confirmed=n_conf + len(ai), confirmed=n_conf, ai_only=len(ai), conflict_not_applied=len(conflicts),
                            rejected=sum(1 for r in rows if r.get("status") == "REJECT"),
                            missing=sum(1 for r in rows if r.get("status") == "MISSING")),
                confirmed=confirmed, confirmed_recipes=conf_recs, ai=ai, conflicts=conflicts,
                note="Kết quả Quét AI ghép đồ (chỉ dùng cho WC3 RPG Analyzer; game bỏ qua file này).")


def dumps(payload):
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")


def parse(data):
    """bytes -> payload hoac None (sai dinh dang)."""
    try:
        d = json.loads(bytes(data).decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(d, dict) or d.get("format") != FORMAT or not isinstance(d.get("version"), int):
        return None
    if d["version"] > FORMAT_VERSION:
        return None
    if not isinstance(d.get("confirmed", {}), dict) or not isinstance(d.get("ai", []), list):
        return None
    return d


def read_embedded(map_path):
    """Doc wc3rpg\\craft_ai.json trong map. -> payload | None (khong co / loi)."""
    if not map_path or not os.path.isfile(map_path):
        return None
    try:
        import wc3_mpq as mq
        arc = mq.MPQArchive(map_path)
        try:
            if not arc.has_file(EMBED_NAME):
                return None
            return parse(arc.read_file(EMBED_NAME))
        finally:
            arc.close()
    except Exception:  # noqa: BLE001
        return None


def apply_embedded(db, payload):
    """Nap payload vao lop manual cua CraftDB (nhu sau khi bam Ap dung). Cong thuc backend da xac nhan ma backend
    hien tai khong tao ra (key + sig deu khong khop) -> them nhu cong thuc AI. Tra ve so cong thuc AI xac nhan dang hien."""
    import wc3_craft as C
    conf = dict(payload.get("confirmed") or {})
    keys = {r["key"] for r in db.auto}
    sigs = {"sig:" + C.recipe_sig(r) for r in db.auto}
    ai = [dict(r, origin="ai") for r in payload.get("ai") or [] if isinstance(r, dict) and r.get("key")]
    extra = 0
    for b in payload.get("confirmed_recipes") or []:
        if not isinstance(b, dict) or not b.get("key"):
            continue
        if b["key"] in keys or ("sig:" + C.recipe_sig(b)) in sigs:
            continue
        r = dict(b, key="ai-emb:%s" % b["key"], origin="ai", cat=b.get("cat") or "ai")
        r["note"] = (r.get("note") or "") + "Backend bản này không thấy - theo %s. " % NOTE
        conf[r["key"]] = dict((payload.get("confirmed") or {}).get(b["key"]) or {}, by=NOTE)
        ai.append(r)
        extra += 1
    db.manual = {"recipes": [], "hidden": [], "ai": ai, "confirmed": conf}
    db.embedded_ai = dict(model=payload.get("model") or "", scan_date=payload.get("scan_date") or "",
                          counts=payload.get("counts") or {}, fallback=extra,
                          script_changed=bool(payload.get("script_sha1") and db.script_sha1 and
                                              payload["script_sha1"] != db.script_sha1))
    db._rebuild()
    for r in db.recipes:
        if r.get("ai_confirmed") and NOTE not in (r.get("note") or ""):
            r["note"] = (r.get("note") or "") + "(%s) " % NOTE
    return sum(1 for r in db.recipes if r.get("ai_confirmed") or r.get("origin") == "ai")


def embed_into_map(src, out_path, payload, known_names=(), log=None):
    """Ghi map moi = src + wc3rpg\\craft_ai.json (qua wc3_mpq_writer, giong luu sua map). -> report."""
    import wc3_mpq_writer as mw
    return mw.rebuild_map(src, out_path, {EMBED_NAME: dumps(payload)}, known_names=known_names, log=log)
