# -*- coding: utf-8 -*-
"""So sanh logic v2 (mpyq) va v3 tren cung 1 map. Chay: python compare_v2_v3.py map.w3x"""
import sys, os, importlib.util, struct, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wc3_extract as ex, wc3_mpq as mq

def load_v2():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "v2_original", "wc3_rpg_analyzer.py")
    spec = importlib.util.spec_from_file_location("v2mod", p); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def run(path):
    v2 = load_v2()
    names = ex.KNOWN_FILES
    res2, err2 = {}, None
    try:
        arc2 = v2.open_map(path)
    except Exception as e:
        arc2, err2 = None, "%s: %s" % (type(e).__name__, e)
    t = time.time()
    for n in names:
        if arc2 is None: res2[n] = None; continue
        res2[n] = v2.extract_file(arc2, n)
    t2 = time.time() - t
    t = time.time()
    r3 = ex.analyze(path, save=False, log=None, use_mpyq=False)
    t3 = time.time() - t
    res3 = {f.name: f for f in r3.files}
    v2_objs = {}
    if arc2 is not None:
        for fn in v2.OBJECT_FILES:
            d = res2.get(fn)
            if d:
                p = v2.parse_object_data(d)
                v2_objs[fn] = (len(p.get("original", [])), len(p.get("custom", [])), sum(len(o["modifications"]) for t in ("original","custom") for o in p.get(t, [])))
    v3_objs = {"war3map."+k: (len(p["original"]), len(p["custom"]), sum(len(o["modifications"]) for t in ("original","custom") for o in p[t])) for k, p in r3.objects.items()}
    return names, res2, err2, res3, v2_objs, v3_objs, t2, t3, r3

def table(path):
    names, res2, err2, res3, o2, o3, t2, t3, r3 = run(path)
    L = ["### %s" % os.path.basename(path), ""]
    if err2: L.append("v2 mo map that bai: `%s`" % err2); L.append("")
    L.append("| File | v2 (mpyq) | v3 (wc3_mpq) | Ghi chu |"); L.append("|---|---|---|---|")
    for n in names:
        a = res2.get(n); f = res3.get(n)
        if a is None and (f is None or f.status == "missing"): continue
        s2 = ("%s B" % format(len(a), ",")) if a is not None else "FAIL/none"
        s3 = ("%s B" % format(f.size, ",")) if f is not None and f.status == "ok" else ("LOI: %s" % f.error if f is not None and f.status == "failed" else "-")
        note = ""
        if a is not None and f is not None and f.status == "ok":
            note = "giong het" if a == f.data else "KHAC noi dung"
        elif a is None and f is not None and f.status == "ok":
            note = "chi v3 doc duoc" + (("; " + "; ".join(f.notes)) if f.notes else "")
        elif a is not None and (f is None or f.status != "ok"):
            note = "chi v2 doc duoc"
        L.append("| `%s` | %s | %s | %s |" % (n, s2, s3, note))
    orph = [f for f in r3.files if f.name.startswith("orphan_")]
    for f in orph: L.append("| `%s` | - | %s B | phuc hoi tu block khong ten |" % (f.name, format(f.size, ",")))
    L.append(""); L.append("Object data (original, custom, tong so modification):")
    L.append(""); L.append("| File | v2 | v3 |"); L.append("|---|---|---|")
    for k in sorted(set(o2) | set(o3)):
        L.append("| %s | %s | %s |" % (k, o2.get(k, "-"), o3.get(k, "-")))
    L.append(""); L.append("Thoi gian: v2 %.2fs (chi doc file), v3 %.2fs (doc + parse)" % (t2, t3)); L.append("")
    return "\n".join(L)

if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(table(p))
