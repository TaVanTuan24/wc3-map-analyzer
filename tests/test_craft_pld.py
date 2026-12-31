# -*- coding: utf-8 -*-
"""v7.0: xuat cong thuc ghep do ra .pld (Preloader) cho So Tay Ghep Do F8 trong WC3 1.31.1 + chen JASS wc3cg_*."""
import os
import re
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUI = os.path.join(ROOT, "modmenu_custom_ui")
sys.path.insert(0, CUI)
sys.path.insert(0, ROOT)
os.environ.setdefault("WC3TR_HOME", tempfile.mkdtemp(prefix="wc3pld_home_"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="wc3pld_cfg_"))

import wc3_craft as C          # noqa: E402
import wc3_craft_pld as P      # noqa: E402

DATA = os.path.join(ROOT, "wc3tr", "data")
PJASS = os.path.join(DATA, "pjass")
COMMON = os.path.join(DATA, "common_1311.j")
HAS_PJASS = os.path.isfile(PJASS) and os.access(PJASS, os.X_OK) and os.path.isfile(COMMON)
STRICT = ["+shadow", "+rb", "+filter", "+checklongnames", "+checknumberliterals", "+checkstringlength"]
MAPS = os.environ.get("WC3_TEST_MAPS") or "/workspace/wc3_maps"
MOCKIEM = os.path.join(MAPS, "MocKiem_v1.7.2.w3x")


def pjass_ok(path):
    out = []
    for flags in (STRICT, []):
        p = subprocess.run([PJASS, COMMON] + flags + [path], capture_output=True)
        out.append((p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")))
    return out


def fake_db():
    db = C.CraftDB()
    db.map_name = 'Thử "Map" | v1.w3x'
    db.items = {
        "I001": dict(id="I001", name='Kiếm "Rồng" | Lửa\\Băng', icon="", kind="item"),
        "I002": dict(id="I002", name="Đá\r\nThần\tBí", icon="", kind="item"),
        "I003": dict(id="I003", name="Xúc tác\x01\x07", icon="", kind="item"),
        "~Ngọc Tím": dict(id="~Ngọc Tím", name="Ngọc Tím", icon="", kind="virtual"),
        "I009": dict(id="I009", name="Cuộn công thức (Thần Kiếm)", icon="", kind="item"),
        "I00X": dict(id="I00X", name="Thần Kiếm " + "Siêu Dài " * 60, icon="", kind="item"),
    }
    db.sources["I002"].append(dict(kind="drop", text="Rơi từ Boss|Rồng (5%)\nđêm", uids=["n00A", "n00B", "bad|", "n00A"]))
    db.sources["I003"].append(dict(kind="shop", text="Bán tại Lò rèn", ref="n001"))       # v8.2: ref-only shop
    db.sources["I003"].append(dict(kind="quest", text="Thưởng từ trigger X", ref="h999"))  # khong phai shop/drop
    db.sources["~Ngọc Tím"].append(dict(kind="shop", text="Shop \"Ngọc\" " + "rất xa " * 200))
    db.auto = [
        dict(key="k1", result="I001", result_name='Kiếm "Rồng" | Lửa\\Băng', qty=1, cat="combine", conf="high",
             origin="backend", note="ghi chú\nxuống dòng",
             requirements=dict(gold=1000, lumber=5, chance_pct=50, shop="Lò rèn | Bắc"),
             ingredients=[dict(id="I002", qty=2, role=C.ROLE_ING), dict(id="~Ngọc Tím", qty=1, role=C.ROLE_ING),
                          dict(id="I003", qty=1, role=C.ROLE_CAT)]),
        dict(key="k2", result="I00X", result_name=db.items["I00X"]["name"], qty=1, cat="combine", conf="high",
             origin="backend", note="x" * 900, requirements=dict(other="y" * 900),
             ingredients=[dict(id="I001", qty=1, role=C.ROLE_ING), dict(id="I009", qty=1, role=C.ROLE_SCROLL)]),
    ]
    db._rebuild()
    return db


def parse_like_jass(path):
    """mo phong wc3cg_Take: doc tung chuoi BlzSetAbilityTooltip('Agyv', "...", 0) -> ban ghi; tach theo '|'."""
    txt = open(path, encoding="utf-8").read()
    lits = re.findall(r"call BlzSetAbilityTooltip\('[0-9A-Za-z]{4}', \"((?:[^\"\\]|\\.)*)\", 0\)\r?\n\tcall ExecuteFunc\(\"wc3cg_Take\"\)", txt)
    recs = [re.sub(r"\\(.)", lambda m: {"n": "\n", "r": "\r"}.get(m.group(1), m.group(1)), s) for s in lits]
    items, recipes = {}, []
    for r in recs:
        f = r.split("|")
        if f[0] == "I":
            assert len(f) in (4, 5), r                     # v8.2: truong 5 <uids> tuy chon
            if len(f) == 5:
                assert f[4] and all(re.fullmatch(r"[SD]:[0-9A-Za-z]{4}", x) for x in f[4].split(",")), r
            items[f[1]] = f
        elif f[0] == "R":
            assert len(f) == 7, r
            recipes.append(f)
        elif f[0] == "B":
            assert len(f) == 3, r
        else:
            assert f[0] == "H" and len(f) == 3, r
    return recs, items, recipes


def test_escape_and_clean():
    assert P.jass_escape('a"b\\c\r\nd\x01e') == 'a\\"b\\\\c\\r\\nde'
    assert P.clean("A|B\r\nC\tD |cffff0000Đỏ|r") == "A/B C D Đỏ"
    assert P.clean("Boss|Rồng") == "Boss/Rồng"
    assert P.clean("Kiếm Thánh Độc Cô") == "Kiếm Thánh Độc Cô"
    s = P.cut("Độc Cô " * 300, 100)
    assert P.ebytes(s) <= 100 and s.endswith("…")
    s.encode("utf-8")       # khong vo ky tu UTF-8
    assert P.is_raw("I06I") and not P.is_raw("~12") and not P.is_raw("~Ngọc")


def test_fake_db_export(tmp_path):
    db = fake_db()
    out = str(tmp_path / "wc3mm_craft.pld")
    st = P.export_craft_pld(db, out)
    assert st["recipe_count"] == 2 and st["item_count"] == 6
    assert st["max_line_bytes"] <= 800 and st["max_payload_bytes"] <= P.MAX_PAYLOAD
    raw = open(out, "rb").read()
    for line in raw.split(b"\r\n"):
        assert len(line) <= 800
        assert not any(b < 0x20 and b != 0x09 for b in line), line
    recs, items, recipes = parse_like_jass(out)
    assert recs[0].startswith("H|Thử \"Map\" / v1|2")
    r1 = next(r for r in recipes if r[1] == "I001")
    assert r1[2] == 'Kiếm "Rồng" / Lửa\\Băng'          # quote + backslash giu nguyen, '|' -> '/'
    assert r1[3] == "M"                                   # I001 la ket qua VA nguyen lieu cua I00X
    ing = [x.split(":") for x in r1[4].split(",")]
    assert [x[2] for x in ing] == ["I", "I", "C"]
    syn = ing[1][0]
    assert syn.startswith("~") and len(syn.encode()) != 4 and syn in items and items[syn][2] == "Ngọc Tím"
    assert "Vàng 1000" in r1[5] and "Tỉ lệ 50%" in r1[5] and "Lò rèn / Bắc" in r1[5] and "\n" not in r1[5]
    assert r1[6] == "I00X"
    rx = next(r for r in recipes if r[1] == "I00X")
    assert rx[3] == "F" and P.ebytes(rx[5]) <= P.MAX_COND and rx[4].endswith(":S")
    assert items["I002"][2] == "Đá Thần Bí" and "Boss/Rồng" in items["I002"][3]
    assert items["I002"][4] == "D:n00A,D:n00B"           # v8.2: uids quai roi (bo trung / sai dang)
    assert items["I003"][4] == "S:n001"                  # shop: lay tu ref khi khong co uids
    assert len(items["I001"]) == 4 and len(items["I009"]) == 4   # khong co nguon unit -> giu 4 truong (tuong thich)
    if HAS_PJASS:
        for rc, txt in pjass_ok(out):
            assert rc == 0, txt


@pytest.fixture(scope="module")
def mockiem_db():
    if not os.path.isfile(MOCKIEM):
        pytest.skip("thieu map MocKiem_v1.7.2.w3x")
    return P.db_from_map(MOCKIEM)


def test_real_map_export_pjass(mockiem_db, tmp_path):
    out = str(tmp_path / "wc3mm_craft.pld")
    st = P.export_craft_pld(mockiem_db, out)
    assert st["recipe_count"] == len(mockiem_db.recipes) >= 300
    assert st["max_line_bytes"] <= 800
    recs, items, recipes = parse_like_jass(out)
    assert len(recipes) == st["recipe_count"]
    for r in recipes:                                   # moi id nguyen lieu / ket qua deu co ban ghi I
        assert r[1] in items
        for x in r[4].split(","):
            assert x.split(":")[0] in items
        assert r[3] in ("F", "M", "O")
    assert sum(1 for r in recipes if r[3] == "F") > 0 and sum(1 for r in recipes if r[3] == "M") > 0
    if HAS_PJASS:
        for rc, txt in pjass_ok(out):
            assert rc == 0, txt


def test_cli(mockiem_db, tmp_path):
    out = str(tmp_path / "cli.pld")
    p = subprocess.run([sys.executable, os.path.join(ROOT, "wc3_craft_pld.py"), MOCKIEM, out], capture_output=True,
                       timeout=600, cwd=ROOT)
    assert p.returncode == 0, p.stderr.decode("utf-8", "replace")
    assert os.path.getsize(out) > 10000


def test_craft_tab_button_export(mockiem_db, tmp_path):
    import wc3_qt_gui as G
    import wc3_craft_ui as U
    app = G.make_app()
    tab = U.CraftTab(None)
    tab.db = mockiem_db
    tab.map_path = MOCKIEM
    tab._set_enabled(True)
    assert tab.b_pld.text() == "Xuất vào game (F8)" and tab.b_pld.isEnabled()
    assert "CustomMapData\\wc3mm_craft.pld" in tab.b_pld.toolTip() and "F8" in tab.b_pld.toolTip()
    out = str(tmp_path / "CustomMapData" / "wc3mm_craft.pld")
    st = tab.export_pld(out, quiet=True)
    assert st and st["recipe_count"] == len(mockiem_db.recipes) and st["map_name"] == "MocKiem_v1.7.2"
    assert tab.default_pld_path() == os.path.abspath(out)      # nho duong dan lan truoc
    app.processEvents()


@pytest.mark.skipif(not HAS_PJASS, reason="khong co pjass")
def test_blizzard_inject_with_crafting_guide(tmp_path):
    import build_package as bp
    # blizzard.j that cua nguoi dung (co udh_* / KEOQUAI_* ma tab Tien ich v6.x goi) - dung ban v6.2 da dong goi:
    # inject() phai thay sach khoi wc3mm cu roi chen lai F7 + F8
    src = os.environ.get("WC3_BASE_BLIZZARD") or "/workspace/wc3_inv_dll/v6.2/pkg/Scripts/blizzard.j"
    if not os.path.isfile(src):
        pytest.skip("thieu blizzard.j goc cua nguoi dung (WC3_BASE_BLIZZARD)")
    base = open(src, encoding="utf-8").read()
    g, f = bp.read_sources()
    assert "wc3cg_Init" in f and "wc3mm_cgOpen" in g
    out = bp.inject(base, g, f)
    assert bp.inject(out, g, f) == out                          # chen lai khong doi
    bp.check_preserved(base, out)
    for fn in ("wc3mm_Init", "wc3mm_InvInit", "wc3cg_Init"):
        assert out.count('call ExecuteFunc("%s")' % fn) == 1
    # v8.3: khoi dong 1 lan qua wc3mm_BootOnce (cuoi InitBlizzard + moc du phong trong ham con)
    ib = re.search(r"^function InitBlizzard takes.*?^endfunction", out, re.S | re.M).group(0)
    assert ib.split("\n")[1] == "    set wc3mm_inIB = true"
    assert ib.rstrip().endswith("    set wc3mm_inIB = false\n    call wc3mm_BootOnce()\nendfunction")
    for fn, line in bp.BOOT_HOOKS:
        body = re.search(r"^function %s takes.*?^endfunction" % fn, out, re.S | re.M).group(0)
        assert body.rstrip().endswith("    %s\nendfunction" % line) and body.count("wc3mm_") == 1, fn
    assert "BlzFrameSetLevel" not in out
    cg = open(os.path.join(CUI, "jass", "wc3cg_craft_ui.j"), encoding="utf-8").read()
    assert "OSKEY_F8" in cg and '"-ghep"' in cg and '"-craft"' in cg
    assert "function wc3cg_Take takes nothing" in cg and P.CALLBACK == "wc3cg_Take"
    # v8.3: ability 'cho' (thu tu = P.CARRIERS) luu truoc (CarProbe) / tra lai ngay sau Preloader
    ld = re.search(r"^function wc3cg_LoadFromPreloader.*?^endfunction", cg, re.S | re.M).group(0)
    assert ld.index("call wc3cg_CarProbe()") < ld.index("call Preloader(") < ld.index("call BlzSetAbilityTooltip(wc3cg_car[c], wc3cg_carOld[c], 0)")
    pr = re.search(r"^function wc3cg_CarProbe.*?^endfunction", cg, re.S | re.M).group(0)
    assert re.findall(r"set wc3cg_car\[\d+\] = '(\w{4})'", pr) == list(P.CARRIERS)
    assert not set(P.CARRIERS) & set(P.NO_TIP)                   # v8.4: khong ability khong co Tip
    ld2 = ld.index("call Preloader(")
    assert ld.index("set wc3cg_pnOld = GetPlayerName(Player(27))") < ld2 < ld.index("call SetPlayerName(Player(27), wc3cg_pnOld)")
    assert "exitwhen c > wc3cg_CAR_N" in ld                           # tra lai ca o tu dong
    hd = re.search(r"^function wc3cg_CarHdr.*?^endfunction", cg, re.S | re.M).group(0)
    assert 'SubString(s, 0, 6) != "%s"' % P.DYN_TAG in hd and "call SetPlayerName(Player(27), wc3cg_pnOld)" in hd
    assert P.DYN_CALLBACK == "wc3cg_CarHdr" and P.DYN_PLAYER == 27
    tk = re.search(r"^function wc3cg_Take.*?^endfunction", cg, re.S | re.M).group(0)
    assert "set wc3cg_takeN = wc3cg_takeN + 1" in tk and "exitwhen c > wc3cg_CAR_N or s != null" in tk
    rl = re.search(r"^function wc3cg_Reload.*?^endfunction", cg, re.S | re.M).group(0)
    assert "wc3cg_CarDiag()" in rl and "wc3cg_takeN == 0" in rl
    assert "constant integer wc3cg_CAR_N = %d" % len(P.CARRIERS) in g
    # frame chi tao trong BuildUI (khong tao khi bam / lat trang)
    for m in re.finditer(r"^function (wc3cg_\w+) takes.*?^endfunction", cg, re.S | re.M):
        if "BlzCreateFrame" in m.group(0):
            assert m.group(1) in ("wc3cg_BuildUI", "wc3cg_MkText", "wc3cg_MkBtn", "wc3cg_MkIcon", "wc3cg_MkSlot", "wc3cg_MkHit"), m.group(1)
    # v8.5: wc3cg_MkHit (vung keo vo hinh) chi duoc goi trong BuildUI
    for m in re.finditer(r"^function (wc3cg_\w+) takes.*?^endfunction", cg, re.S | re.M):
        if "wc3cg_MkHit(" in m.group(0) and m.group(1) != "wc3cg_MkHit":
            assert m.group(1) == "wc3cg_BuildUI", m.group(1)
    # template dung trong wc3cg phai co trong FDF
    fdf = open(os.path.join(CUI, "UI", "wc3mm.fdf"), encoding="utf-8").read()
    for t in set(re.findall(r'"(WC3MM_\w+)"', cg)):
        assert '"%s"' % t in fdf, t
    p = str(tmp_path / "blizzard.j")
    open(p, "wb").write(out.encode("utf-8"))
    for rc, txt in pjass_ok(p):
        assert rc == 0, txt


def test_export_direct_write_fallback_when_tmp_blocked(tmp_path, monkeypatch):
    """v7.1: Windows Defender CFA / OneDrive chan tao .tmp (FileNotFoundError) -> ghi thang vao file dich."""
    db = fake_db()
    ref = str(tmp_path / "ref" / "wc3mm_craft.pld")
    P.export_craft_pld(db, ref)
    want = open(ref, "rb").read()

    real_open = open

    def blocked_open(path, mode="r", *a, **k):
        if str(path).endswith(".tmp") and "w" in mode:
            raise FileNotFoundError(2, "No such file or directory", str(path))
        return real_open(path, mode, *a, **k)

    monkeypatch.setattr("builtins.open", blocked_open)
    out = str(tmp_path / "docs" / "Warcraft III" / "CustomMapData" / "wc3mm_craft.pld")
    st = P.export_craft_pld(db, out)
    monkeypatch.undo()
    assert open(out, "rb").read() == want
    assert st["out_path"] == os.path.abspath(out) and st["recipe_count"] == 2
    assert not os.path.exists(out + ".tmp")

    # .tmp ghi duoc nhung os.replace bi chan + con sot file .tmp -> don dep va ghi thang
    out2 = str(tmp_path / "docs2" / "wc3mm_craft.pld")

    def blocked_replace(src, dst):
        raise PermissionError(13, "Permission denied", str(dst))

    monkeypatch.setattr(P.os, "replace", blocked_replace)
    P.export_craft_pld(db, out2)
    monkeypatch.undo()
    assert open(out2, "rb").read() == want
    assert not os.path.exists(out2 + ".tmp")


def test_uids_field_v82(tmp_path):
    """v8.2: I|id|ten|nguon|S:xxxx,D:yyyy - Shop truoc, toi da MAX_UIDS, nguon dai bi rut gon truoc uids."""
    db = fake_db()
    db.sources["I001"].append(dict(kind="drop", text="Rơi từ " + "Quái rất xa " * 80,
                                   uids=["m%03d" % i for i in range(15)]))
    db.sources["I001"].append(dict(kind="shop", text="Bán tại Shop A", ref="n0SA", uids=["n0SA"]))
    recs = P.build_records(db)
    f = next(r for r in recs if r.startswith("I|I001|")).split("|")
    toks = f[4].split(",")
    assert toks[0] == "S:n0SA" and len(toks) == P.MAX_UIDS and all(x.startswith("D:m") for x in toks[1:])
    assert P.ebytes("|".join(f)) <= P.MAX_ITEM_LINE and f[3].endswith("…")     # nguon bi cat, uids con nguyen
    # _fit: uids chi bi bo bot phan tu cuoi (khong cat giua rawcode) khi van qua dai
    rec = P._fit(["I", "I0ZZ", "x" * 400, "y" * 400, ",".join("D:m%03d" % i for i in range(100))], [(3, 0), (2, 20), (4, 0)])
    g = rec.split("|")
    assert P.ebytes(rec) <= P.MAX_PAYLOAD and all(re.fullmatch(r"D:m\d{3}", x) for x in g[4].split(","))
    # file .pld cu 4 truong van doc duoc nhu cu
    old = tmp_path / "old.pld"
    old.write_text(P.render_pld(["H|Cu|0", "I|I001|Kiếm|Rơi từ Boss"]), encoding="utf-8")
    _recs, items, _r = parse_like_jass(str(old))
    assert items["I001"] == ["I", "I001", "Kiếm", "Rơi từ Boss"]
    # wc3_craft: jass_sources gan uids cho shop (w3u usei) + gop uids khi trung dong
    e = dict(kind="drop", text="t")
    C._merge_uids(e, ["n001", "n001", "x", "n002"])
    assert e["uids"] == ["n001", "n002"]
    idx = C.unit_name_index({"unit": [dict(id="n00A", name="|cffff0000Boss Rồng|r"), dict(id="h001", name="Hổ Xà")]})
    s = dict(kind="drop", text="Rơi từ Boss Rồng, Hổ Xà (5%)", ref="Untip")
    C._text_uids(s, idx)
    assert s["uids"] == ["n00A", "h001"]
    out = str(tmp_path / "wc3mm_craft.pld")
    P.export_craft_pld(db, out)
    if HAS_PJASS:
        for rc, txt in pjass_ok(out):
            assert rc == 0, txt


def test_real_map_uids(mockiem_db):
    """v8.2: map that co bang roi -> nhieu item co D:<rawcode quai>."""
    recs = P.build_records(mockiem_db)
    with_u = [r.split("|") for r in recs if r.startswith("I|") and len(r.split("|")) == 5]
    assert len(with_u) >= 30
    assert any("D:" in f[4] for f in with_u)



# ------------------------------------------------------------------ v8.3: Errno 9 EBADF + hashtable ingredient-adder
def _load_exporter():
    import importlib.util
    spec = importlib.util.spec_from_file_location("wc3_craft_f8_export_t", os.path.join(ROOT, "tools", "wc3_craft_f8_export.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_ebadf_documents_falls_back_beside_exe(tmp_path, monkeypatch, capsys):
    """v8.3: OneDrive / Controlled Folder Access tra ve OSError(EBADF) khi ghi vao Documents -> xuat du phong canh .exe."""
    import errno
    E = _load_exporter()
    db = fake_db()
    want_path = str(tmp_path / "ref.pld")
    P.export_craft_pld(db, want_path, map_name="map")
    want = open(want_path, "rb").read()

    docs = tmp_path / "OneDrive" / "Documents"
    (docs / "Warcraft III" / "CustomMapData").mkdir(parents=True)
    exe_dir = tmp_path / "exe"
    exe_dir.mkdir()
    monkeypatch.chdir(exe_dir)
    monkeypatch.setattr(E, "documents_candidates", lambda: [str(docs)])
    monkeypatch.setattr(P, "db_from_map", lambda path, log=None: db)
    real_open = open

    def ebadf_open(path, mode="r", *a, **k):
        if str(docs) in os.path.abspath(str(path)) and ("w" in mode or "a" in mode):
            raise OSError(errno.EBADF, "Bad file descriptor")
        return real_open(path, mode, *a, **k)

    monkeypatch.setattr("builtins.open", ebadf_open)
    mp = tmp_path / "map.w3x"
    mp.write_bytes(b"x")
    rc = E.main([str(mp), "--no-pause"])
    monkeypatch.undo()
    out = capsys.readouterr().out
    fb = exe_dir / "wc3mm_craft.pld"
    assert rc == 0, out
    assert fb.read_bytes() == want
    assert "Bad file descriptor" in out and "ĐÃ XUẤT XONG" in out
    assert not os.listdir(str(docs / "Warcraft III" / "CustomMapData"))   # khong sot .tmp

    # os.makedirs trong default_out_path bi EBADF -> fallback_out_path() gon gang
    def bad_makedirs(*a, **k):
        raise OSError(errno.EBADF, "Bad file descriptor")

    monkeypatch.chdir(exe_dir)
    monkeypatch.setattr(E, "documents_candidates", lambda: [str(tmp_path / "nodocs")])
    monkeypatch.setattr(E.os, "makedirs", bad_makedirs)
    assert E.default_out_path() == os.path.join(str(exe_dir), "wc3mm_craft.pld")
    monkeypatch.undo()

    # loi o noi khac -> in 'Tai: file:dong in ham'
    def boom(path, log=None):
        raise OSError(errno.EBADF, "Bad file descriptor")

    monkeypatch.setattr(P, "db_from_map", boom)
    rc = E.main([str(mp), str(tmp_path / "o.pld"), "--no-pause"])
    out = capsys.readouterr().out
    assert rc == 5 and "Lý do: OSError" in out and "Tại: test_craft_pld.py:" in out and "in boom" in out


def test_pld_ebadf_on_tmp_write_direct_fallback(tmp_path, monkeypatch):
    import errno
    db = fake_db()
    ref = str(tmp_path / "ref.pld")
    P.export_craft_pld(db, ref)
    real_open = open

    def ebadf_tmp(path, mode="r", *a, **k):
        if str(path).endswith(".tmp") and "w" in mode:
            raise OSError(errno.EBADF, "Bad file descriptor")
        return real_open(path, mode, *a, **k)

    monkeypatch.setattr("builtins.open", ebadf_tmp)
    out = str(tmp_path / "d" / "wc3mm_craft.pld")
    P.export_craft_pld(db, out)
    monkeypatch.undo()
    assert open(out, "rb").read() == open(ref, "rb").read()
    assert not os.path.exists(out + ".tmp")


HASH_JASS = r'''globals
hashtable Nv=InitHashtable()
integer gq=0
integer array Dq
integer array fq
integer array Fq
integer array LB
integer array mB
integer array qU
endglobals
function oOx takes nothing returns integer
set gq=gq
return gq+100
endfunction
function Lbx takes integer iyx returns integer
local integer xbx=gq+1
set Dq[xbx]=iyx
set fq[xbx]=oOx()
set Fq[xbx]=0
set gq=xbx
return xbx
endfunction
function LNx takes integer xbx,integer iIx,integer xhx returns integer
call SaveInteger(Nv,(fq[xbx]),(2*Fq[xbx]),(iIx))
call SaveInteger(Nv,(fq[xbx]),(2*Fq[xbx]+1),(xhx))
set Fq[xbx]=Fq[xbx]+1
return xbx
endfunction
function X_x takes integer xbx,integer Xpx,integer xhx returns integer
loop
exitwhen Xpx>=mB[xbx]
call SaveInteger(Nv,(LB[xbx]),(Xpx-xhx),(LoadInteger(Nv,(LB[xbx]),(Xpx))))
set Xpx=Xpx+1
endloop
return xbx
endfunction
function Tax takes integer xbx,integer bWx,integer Tnx returns integer
if Tnx<=0 then
return 0
endif
call SaveInteger(Nv,(qU[xbx]),(bWx),(Tnx))
set mB[xbx]=mB[xbx]+1
return xbx
endfunction
function Dec takes integer xbx,integer a,integer b returns integer
call SaveInteger(Nv,(qU[xbx]),(a),(b))
call SaveInteger(Nv,(qU[xbx]),(b),(a))
return xbx
endfunction
function LBx takes nothing returns nothing
call LNx(LNx(Lbx('I00U'),'I01E',1),'I011',1)
call LNx(LNx(LNx(Lbx('I00V'),'I01E',2),'I012',1),'I013',3)
call LNx(Lbx('I00W'),'I014',1)
call LNx(LNx(Lbx('I00X'),'I015',1),'I016',$2)
call LNx(LNx(Lbx('I00Y'),'I017',1),'I018',1)
call LNx(LNx(Lbx('I00Z'),'I019',1),'I01A',1)
call X_x(1,2,3)
call Tax(1,2,3)
call Dec(1,2,3)
endfunction
'''


def test_hashtable_ingredient_adder_registry():
    """v8.3: LOF World RPG - Lbx(ket_qua) + LNx(h, nguyen_lieu, so_luong) luu bang SaveInteger vao hashtable."""
    sc = C.Script(HASH_JASS)
    reg, add = C._registry_fns(sc)
    assert "Lbx" in reg
    assert add == {"LNx"}            # X_x / Tax / Dec khong bi nham
    recs = C.registry_recipes(sc, {})
    got = {tuple(sorted(r["results"])): r["ingredients"] for r in recs}
    assert len(recs) == 6, recs
    assert got[("I00U",)] == {"I01E": 1, "I011": 1}
    assert got[("I00V",)] == {"I01E": 2, "I012": 1, "I013": 3}
    assert got[("I00X",)] == {"I015": 1, "I016": 2}


LOF_MAP = os.environ.get("WC3_LOF_MAP") or "/workspace/tmp_epicwar_359012/LOF WORLD RPGv0.74c1_eng.w3x"


@pytest.mark.skipif(not os.path.isfile(LOF_MAP), reason="khong co map LOF World RPG")
def test_lof_world_rpg_522_recipes(tmp_path):
    db = P.db_from_map(LOF_MAP)
    out = str(tmp_path / "wc3mm_craft.pld")
    st = P.export_craft_pld(db, out, "LOF WORLD RPGv0.74c1_eng")
    assert st["recipe_count"] >= 522, st
    if HAS_PJASS:
        for rc, txt in pjass_ok(out):
            assert rc == 0, txt


# ---------------- v8.3: map toi uu SLK xoa 'Agyv' (The Sacrifice RPG) -> ability 'cho' du phong
SLK_HEAD = 'ID;PWXL;N;E\r\nB;X3;Y4;D0\r\nC;Y1;X1;K"alias"\r\nC;X2;K"code"\r\n'


def test_pick_carrier_rules():
    assert P.pick_carrier(None)[0] == "Agyv"                    # map dung slk goc cua game
    assert P.pick_carrier(b"")[0] == "Agyv"
    slk = SLK_HEAD + 'C;Y2;X1;K"Agyv"\r\nC;Y3;X1;K"Aloc"\r\n'
    assert P.pick_carrier(slk)[0] == "Agyv"
    slk = SLK_HEAD + 'C;Y2;X1;K"AHbz"\r\nC;X2;K"Agyv"\r\nC;Y3;X1;K"Avul"\r\nC;Y4;X1;K"Aloc"\r\n'
    # 'Agyv' chi o cot code (X2) khong tinh
    assert P.slk_ability_ids(slk) == {"alias", "AHbz", "Avul", "Aloc"}
    # v8.4: Aloc/Avul khong co Tip -> KHONG chon; AHbz (Blizzard, Tip goc cua game) duoc chon khi map khong ghi de file chuoi
    assert P.pick_carrier(slk.encode("latin-1"))[0] == "AHbz"
    for bad in P.NO_TIP:
        assert bad not in P.CARRIERS
        assert P.pick_carrier(SLK_HEAD + 'C;Y2;X1;K"%s"\r\n' % bad)[0] == "Agyv"   # khong co cai nao -> giu mac dinh


def test_tip_ability_ids_parse():
    tips, secs = P.tip_ability_ids(b"[Aloc]\r\nName=Locust\r\n[Asid]\r\nTip=Sell Items\r\n[Aneu]\r\ntip=\"Select Hero\"\r\n[A000]\r\nTip=\r\n",
                                   "[A001]\nTip=,\n[A002]\nTip=Lv1,Lv2\n")
    assert tips == {"Asid", "Aneu", "A002"} and secs == {"Aloc", "Asid", "Aneu", "A000", "A001", "A002"}


# cau truc that cua The Sacrifice RPG v1.19.29.2 (epicwar.com/maps/356154): AbilityData.slk 930 dong, khong 'Agyv';
# ability chuan con lai gom Aloc/Avul/AInv/Aatk/Amov (section [..] trong CampaignAbilityStrings.txt KHONG co Tip)
# + Asid (Tip=Sell Items), Aneu (Tip=Select Hero); cac file *AbilityStrings.txt khac bi lam rong (map toi uu SLK).
SAC_STD = ("ACsp AEbu AGbu AHbu AHer AInv AItf ANbu AObu ARal AUbu Aalr Aatk Abdt Adda Aetl Afih Afin Afio Afir Afiu Aihn "
           "Aloc Amnz Amov Amrf Aneu Apit Arev Argd Asid Avul Awan Sloa").split()


def _sac_like(keep=("Asid", "Aneu")):
    slk = SLK_HEAD + "".join('C;Y%d;X1;K"%s"\r\n' % (i + 2, a) for i, a in enumerate(SAC_STD + ["A000", "A0AB"]))
    strings = "".join("[%s]\r\nName=%s\r\n" % (a, a) for a in SAC_STD if a not in keep)
    strings += "".join("[%s]\r\nTip=%s tip\r\n" % (a, a) for a in keep)
    strings += "[A000]\r\nName=x\r\n[A0AB]\r\nTip=Custom Skill\r\n"
    return slk, strings


def test_sacrifice_356154_structure_regression():
    slk, strings = _sac_like()
    tips, secs = P.tip_ability_ids(strings, "")
    car, why = P.pick_carrier(slk, tips, True, secs)
    assert car == "Asid", why                                  # v8.3 chon 'Aloc' (khong co Tip) -> F8 nap 0 dong
    assert "Aloc" in P.slk_ability_ids(slk) and "Aloc" in secs and "Aloc" not in tips
    # khong con Asid -> Aneu
    slk2, strings2 = _sac_like(keep=("Aneu",))
    t2, s2 = P.tip_ability_ids(strings2)
    assert P.pick_carrier(slk2, t2, True, s2)[0] == "Aneu"
    # khong con ability chuan nao co Tip -> ability custom cua map co Tip (dong dau SetPlayerName)
    slk3, strings3 = _sac_like(keep=())
    t3, s3 = P.tip_ability_ids(strings3)
    car3, why3 = P.pick_carrier(slk3, t3, True, s3)
    assert car3 == "A0AB", why3
    # map ghi de file chuoi: ability chuan co section ma khong co Tip -> khong tin "Tip goc cua game"
    assert P.pick_carrier(SLK_HEAD + 'C;Y2;X1;K"AHbz"\r\n', set(), True, {"AHbz"})[0] == "Agyv"
    assert P.pick_carrier(SLK_HEAD + 'C;Y2;X1;K"AHbz"\r\n', set(), False, set())[0] == "AHbz"


def test_dynamic_carrier_header(tmp_path):
    db = fake_db()
    out = str(tmp_path / "wc3mm_craft.pld")
    st = P.export_craft_pld(db, out, "map", carrier="A0AB")
    txt = open(out, encoding="utf-8").read()
    lines = txt.splitlines()
    assert lines[2] == '\tcall SetPlayerName(Player(27), "wc3cg#A0AB")' and lines[3] == '\tcall ExecuteFunc("wc3cg_CarHdr")'
    assert txt.count("BlzSetAbilityTooltip('A0AB', ") == st["record_count"]
    recs, items, recipes = parse_like_jass(out)
    assert len(recs) == st["record_count"] and recipes
    if HAS_PJASS:
        for rc, o in pjass_ok(out):
            assert rc == 0, o


def test_render_and_parse_with_fallback_carrier(tmp_path):
    db = fake_db()
    out = str(tmp_path / "wc3mm_craft.pld")
    st = P.export_craft_pld(db, out, "map", carrier="Asid")
    txt = open(out, encoding="utf-8").read()
    assert st["carrier"] == "Asid" and "'Agyv'" not in txt and txt.count("BlzSetAbilityTooltip('Asid', ") == st["record_count"]
    assert "SetPlayerName" not in txt                           # ability chuan trong CARRIERS: khong can dong dau
    recs, items, recipes = parse_like_jass(out)
    assert len(recs) == st["record_count"]
    assert recipes and items
    with pytest.raises(AssertionError):
        P.render_pld(["H|x|0"], "Aloc")                         # v8.4: ability khong co Tip -> cam
    if HAS_PJASS:
        for rc, txt in pjass_ok(out):
            assert rc == 0, txt


def test_export_auto_detects_carrier_from_map_path(tmp_path, monkeypatch):
    db = fake_db()
    db.map_path = "/x/map.w3x"
    monkeypatch.setattr(P, "detect_carrier", lambda mp: ("Aneu", "test %s" % mp))
    st = P.export_craft_pld(db, str(tmp_path / "a.pld"))
    assert st["carrier"] == "Aneu" and "/x/map.w3x" in st["carrier_reason"]
    db.map_path = ""
    monkeypatch.undo()
    st = P.export_craft_pld(db, str(tmp_path / "b.pld"))
    assert st["carrier"] == "Agyv"


SACRIFICE = os.path.join(MAPS, "The Sacrifice RPG v1.19.29.2.w3x")


@pytest.mark.skipif(not os.path.isfile(SACRIFICE), reason="khong co map The Sacrifice RPG")
def test_sacrifice_map_has_no_agyv_uses_asid():
    # v8.4: epicwar.com/maps/356154 - 'Aloc' co trong slk nhung khong co Tip -> phai chon 'Asid' (Tip=Sell Items)
    car, why = P.detect_carrier(SACRIFICE)
    assert car == "Asid", why
    slk, tips, overridden, secs = P.map_carrier_info(SACRIFICE)
    ids = P.slk_ability_ids(slk)
    assert "Agyv" not in ids and {"Aloc", "Asid", "Aneu"} <= ids and overridden
    assert "Aloc" in secs and "Aloc" not in tips and {"Asid", "Aneu"} <= tips
    if os.path.isfile(MOCKIEM):
        assert P.detect_carrier(MOCKIEM)[0] == "Agyv"


def test_v85_pin_drag_cursor_bridge():
    """v8.5: keo-tha / co gian khung ghim qua wc3_inv18.dll (UnitDropItemSlot(null, null, 7790..7792) -> UnitInventorySize(null))."""
    import math
    cg = open(os.path.join(CUI, "jass", "wc3cg_craft_ui.j"), encoding="utf-8").read()
    g = open(os.path.join(CUI, "jass", "wc3cg_globals.j"), encoding="utf-8").read()
    csrc = open(os.path.join(ROOT, "wc3_inv_dll", "src", "wc3_inv18_standalone.c"), encoding="utf-8").read()
    # DLL: chi nhanh moi trong 2 hook da co, khong dung bo nho game, khong ghi file
    # v8.10: cung nhanh nay nhan them 7793 (chuot phai tren khung ky nang)
    assert ("if (!u && !it && s >= 7790 && s <= 7792) { g_mouse_poll_armed = BR_CURSOR + (LONG)(s - 7790); return 0; }" in csrc
            or "if (!u && !it && s >= 7790 && s <= 7793) { g_mouse_poll_armed = BR_CURSOR + (LONG)(s - 7790); return 0; }" in csrc
            or "if (!u && !it && s >= 7790 && s <= 7794) { g_mouse_poll_armed = BR_CURSOR + (LONG)(s - 7790); return 0; }" in csrc)   # v8.12: + 7794 chuot trai
    bq = re.search(r"static u32 bridge_query\(LONG mode\) \{.*?\n\}", csrc, re.S).group(0)
    gc = re.search(r"static int game_client\(.*?\n\}", csrc, re.S).group(0)
    for bad in ("rd(", "safe_write", "WriteProcessMemory", "VirtualProtect", "fopen", "g_prev_lbtn", "g_prev_rbtn"):
        assert bad not in bq and bad not in gc, bad
    assert "if (mode == BR_PING) return 8500;" in bq
    # JASS: giai ma khop voi cong thuc DLL (sai so <= 1/10000 UI)
    def enc(px, py, W, H, L):
        uy = 0.6 * (1.0 - py / H); ux = 0.4 + ((px - W * 0.5) / H) * 0.6
        cq = lambda v: max(0, min(16383, int(v + 0.5) if v >= 0 else 0))
        return 0x40000000 | (L << 28) | (cq((ux + 1.0) * 5000.0) << 14) | cq(uy * 20000.0), ux, uy
    def dec(v):          # = wc3cg_PinCursor
        v -= 1073741824; L = v // 268435456; v -= L * 268435456; q = v // 16384
        return L, q / 5000.0 - 1.0, (v - q * 16384) / 20000.0
    for W, H in ((1920, 1080), (1680, 1050), (2560, 1080), (1024, 768), (1280, 1024)):
        for px, py in ((0, 0), (W - 1, H - 1), (W // 2, H // 2), (37, 911)):
            for L in (0, 1):
                v, ux, uy = enc(px, py, W, H, L)
                assert 0 < v < 2 ** 31
                l2, x2, y2 = dec(v)
                uy = min(max(uy, 0.0), 16383 / 20000.0)      # ngoai cua so -> kep 0..0.819 (JASS kep khung trong man hinh)
                assert l2 == L and abs(x2 - ux) <= 1e-4 + 1e-12 and abs(y2 - uy) <= 1e-4 + 1e-12, (W, H, px, py)
    pc = re.search(r"^function wc3cg_PinCursor takes.*?^endfunction", cg, re.S | re.M).group(0)
    assert "call UnitDropItemSlot(null, null, 7790)" in pc and "if v < 1073741824 then" in pc and "v / 268435456" in pc and "v / 16384" in pc
    pm = re.search(r"^function wc3cg_PinMouse takes.*?^endfunction", cg, re.S | re.M).group(0)
    assert "call UnitDropItemSlot(null, null, 7792)" in pm and "if UnitInventorySize(null) != 8500 then" in pm
    assert "if not wc3cg_pinShown then" in pm and "elseif not down then" in pm and "set wc3cg_pinDrag = 0" in pm
    assert "Preloader" not in pm and "PreloadGen" not in pm and "BlzSendSyncData" not in pm   # 0 ghi file, 0 dong bo 40 lan/giay
    assert "call TimerStart(CreateTimer(), 0.025, true, function wc3cg_PinMouse)" in cg
    # reset
    for s in ('"-ghim reset", true', '"-pin reset", true', 'low == "-ghim reset" or low == "-pin reset"', "elseif act == 421 then"):
        assert s in cg, s
    rs = re.search(r"^function wc3cg_PinReset takes.*?^endfunction", cg, re.S | re.M).group(0)
    for s in ("set wc3cg_pinX = wc3cg_PIN_X", "set wc3cg_pinY = wc3cg_PIN_Y", "set wc3cg_pinW = wc3cg_PIN_W", "set wc3cg_pinP = wc3cg_PIN_P"):
        assert s in rs
    for s in ("constant real wc3cg_PIN_X = 0.005", "constant real wc3cg_PIN_Y = 0.460", "constant real wc3cg_PIN_W = 0.181",
              "constant real wc3cg_PIN_WMIN = 0.160", "constant real wc3cg_PIN_WMAX = 0.360"):
        assert s in g, s
    assert "BlzFrameSetLevel" not in cg


def test_v86_balo_sell_and_no_goblin():
    jd = os.path.join(CUI, "jass")
    bp = open(os.path.join(jd, "wc3bp_backpack_ui.j"), encoding="utf-8").read()
    gb = open(os.path.join(jd, "wc3bp_globals.j"), encoding="utf-8").read()
    mm = open(os.path.join(jd, "wc3mm_custom_ui.j"), encoding="utf-8").read()
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    # F7: Shop Goblin da bo
    assert "function wc3mm_UtilGoblin" not in mm and "act == 630" not in mm and '"Gọi Shop Goblin' not in mm
    # F6: nut Ban do (act 3) giua 'Sap xep' va 'X'
    assert 'set wc3bp_sellBtn = wc3bp_MkBtn("WC3MM_ActionButton", "Bán đồ: TẮT", 0.464, -0.017, 0.096, 0.026, 3)' in bp
    assert "boolean array wc3bp_sellOn" in gb and "item array wc3bp_spItem" in gb
    assert "set wc3bp_sellOn[pid] = false" in fn(bp, "wc3bp_Close") and "set wc3bp_sellOn[pid] = false" in fn(bp, "wc3bp_Open")
    oc = fn(bp, "wc3bp_OnClick")
    assert oc.index("elseif wc3bp_sellOn[pid] and a >= 100") < oc.index("elseif a >= 100 and a < 100 + wc3bp_PER_PAGE then")
    sb = fn(bp, "wc3bp_SellBegin")
    assert sb.index("if wc3bp_slItem[pid] != null then") < sb.index("if not IsItemPawnable(it) then") < sb.index("UnitDropItemTarget(")
    assert "Món này không bán được (không thể bán cho Shop)." in sb and "Hero đang chết, không bán được." in sb
    se = fn(bp, "wc3bp_SellEnd")
    assert "call wc3bp_SlUnpark(pid)" in se and "Hero đang bận/choáng, thử bấm bán lại." in se and "call RemoveUnit(wc3bp_slShop[pid])" in se
    allsell = "".join(fn(bp, n) for n in ("wc3bp_SlTryType", "wc3bp_SlMakeShop", "wc3bp_SlPark", "wc3bp_SlUnpark", "wc3bp_SellEnd", "wc3bp_SellTick", "wc3bp_SellBegin"))
    assert "RemoveItem(" not in allsell.replace("UnitRemoveItem(", "")      # khong bao gio xoa item bang tay
    tt = fn(bp, "wc3bp_SlTryType")
    assert "PauseUnit" not in tt and "ShowUnit" not in tt and "UnitAddAbility(wc3bp_slTmp, 'Apit')" in tt
    ms = fn(bp, "wc3bp_SlMakeShop")
    assert "'ngme'" in ms and "'nmrk'" in ms and "bj_mapInitialPlayableArea" in ms
    assert "BlzFrameSetLevel" not in bp


def test_v86_sources_loaded():
    sys.path.insert(0, CUI)
    import build_package as B
    gl, fu = B.read_sources()
    # pjass strict tren blizzard.j that: wc3_inv_dll/checks/build_v86.py
    assert "function wc3bp_SellBegin" in fu and "wc3bp_sellOn" in gl

def test_v87_pin_fullscreen_and_no_pinned_find():
    jd = os.path.join(CUI, "jass")
    cg = open(os.path.join(jd, "wc3cg_craft_ui.j"), encoding="utf-8").read()
    g = open(os.path.join(jd, "wc3cg_globals.j"), encoding="utf-8").read()
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    # nut 'Tim' tren the ghim da bo sach; F8 van giu 6 nut Tim (act 210..215)
    for s in ("pcFind", "act >= 430", "wc3cg_PinLocate", "wc3cg_PinLocItem"):
        assert s not in cg and s not in g, s
    bu = fn(cg, "wc3cg_BuildUI")
    assert '"Tìm", 0.556, y, 0.038, 0.024, 210 + k)' in bu and "call wc3cg_FindAndPan(" in fn(cg, "wc3cg_OnClick")
    lay = fn(cg, "wc3cg_PinLayout")
    assert "call wc3cg_PinPut(wc3cg_pcBtn[k], 0.005, y, w - 0.030, p - 0.003)" in lay
    assert "call wc3cg_PinPut(wc3cg_pcTitle[k], 0.026, y - 0.001, w - 0.053, 0.017)" in lay
    assert "call wc3cg_PinPut(wc3cg_pcBody[k], 0.008, y - 0.019, w - 0.035, p - 0.024)" in lay
    # cha toan man hinh: Leaderboard rieng (1.31.1 khong co ConsoleUIBackdrop), fallback GAME_UI
    mk = fn(cg, "wc3cg_PinRootMake")
    assert mk.index("BlzFrameIsVisible(mb)") < mk.index("CreateLeaderboard()") < mk.index("call BlzFrameSetVisible(mb, true)")
    assert "set wc3cg_pinLbF = g" in mk and "ConsoleUIBackdrop" not in mk
    assert bu.index("set wc3cg_pinLbF = wc3cg_PinRootMake(g)") < bu.index('"wc3cgPinPanel", wc3cg_pinLbF, "", 0)')
    assert "call wc3cg_PinRootHeal()" in fn(cg, "wc3cg_PinDraw") and "not bj_cineModeAlreadyIn" in fn(cg, "wc3cg_PinRootHeal")
    pv = fn(cg, "wc3cg_PinView")
    assert "if wc3cg_pinWide or 0.4 - half > 0.0 then" in pv and "set wc3cg_pinXL = 0.4 - half + 0.002" in pv and "set wc3cg_pinXR = 0.4 + half - 0.002" in pv
    mv = fn(cg, "wc3cg_PinMoveTo")
    assert "set y = 0.598" in mv and "set y = h + 0.002" in mv
    assert "leaderboard wc3cg_pinLb = null" in g and "real wc3cg_pinXL = 0.002" in g
    assert "BlzFrameSetLevel" not in cg and "BlzFrameSetParent" not in cg



def test_v88_unit_vault_sources():
    jd = os.path.join(CUI, "jass")
    uv = open(os.path.join(jd, "wc3uv_unit_vault.j"), encoding="utf-8").read()
    g = open(os.path.join(jd, "wc3uv_globals.j"), encoding="utf-8").read()
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    assert "constant integer wc3uv_SLOTS = 90" in g and "constant integer wc3uv_PER_PAGE = 30" in g and "boolean array wc3uv_autoRev" in g
    el = fn(uv, "wc3uv_IsEligible")
    for s in ("GetOwningPlayer(u) != p", "UNIT_TYPE_STRUCTURE", "UNIT_TYPE_HERO", "'Aloc'", "'ngme'", "wc3uv_IsStored(u)"):
        assert s in el, s
    st = fn(uv, "wc3uv_StoreUnit")
    assert "ShowUnit(u, false)" in st and "PauseUnit(u, true)" in st and "SetUnitInvulnerable(u, true)" in st
    rl = fn(uv, "wc3uv_ReleaseSlot")
    assert "ShowUnit(u, true)" in rl and "PauseUnit(u, false)" in rl and "SetUnitPosition(u" in rl and "MassTeleportTarget.mdl" in rl
    assert "GroupEnumUnitsSelected(g, p, null)" in fn(uv, "wc3uv_StoreMany") and "GroupEnumUnitsOfPlayer(g, p, null)" in fn(uv, "wc3uv_StoreMany")
    assert "wc3uv_autoRev[pid]" in fn(uv, "wc3uv_OnRevived")
    # v8.12: nut "Kho X/90" chuyen len tren minimap (ben phai nut "Balo X/90")
    assert "BlzFrameSetAbsPoint(wc3uv_toggle, FRAMEPOINT_BOTTOMLEFT, 0.084, 0.1628)" in fn(uv, "wc3uv_MkToggle")
    assert uv.index("function wc3uv_Render takes") < uv.index("function wc3uv_OnRevived takes")
    assert "call BlzFrameSetLevel" not in uv
    for k in ("OSKEY_F6", "OSKEY_F7", "OSKEY_F8"):
        assert k not in uv


def test_v89_autocast_sources():
    jd = os.path.join(CUI, "jass")
    ac = open(os.path.join(jd, "wc3ac_autocast.j"), encoding="utf-8").read()
    g = open(os.path.join(jd, "wc3ac_globals.j"), encoding="utf-8").read()
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    assert "hashtable wc3ac_ht = null" in g and "group wc3ac_ActiveGroup = null" in g and "integer array wc3ac_LearnedAbils" in g
    ini = fn(ac, "wc3ac_Init")
    for s_ in ("EVENT_PLAYER_UNIT_ISSUED_ORDER", "EVENT_PLAYER_UNIT_ISSUED_POINT_ORDER", "EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER",
               "EVENT_PLAYER_UNIT_SPELL_CAST", "EVENT_PLAYER_UNIT_SPELL_EFFECT", "EVENT_PLAYER_UNIT_SPELL_CHANNEL",
               "EVENT_PLAYER_UNIT_SPELL_ENDCAST", "EVENT_PLAYER_UNIT_SELECTED", "EVENT_PLAYER_UNIT_DESELECTED", "EVENT_PLAYER_MOUSE_DOWN"):
        assert s_ in ini, s_
    sp = fn(ac, "wc3ac_OnSpell")
    for s_ in ("GetSpellAbilityId()", "GetSpellTargetUnit()", "GetUnitCurrentOrder(u)"):
        assert s_ in sp, s_
    # v8.12: o ky nang tinh trong wc3ac_ObjSlot (field cua ability tren unit + BlzGetAbilityPosX/Y) / gan bang chuot trai
    osl = fn(ac, "wc3ac_ObjSlot")
    for s_ in ("BlzGetAbilityPosX(a)", "BlzGetAbilityPosY(a)", "py * 4 + px", "ABILITY_IF_BUTTON_POSITION_NORMAL_X"):
        assert s_ in osl, s_
    md = fn(ac, "wc3ac_OnMouseDown")
    assert "MOUSE_BUTTON_TYPE_RIGHT" in md and "wc3ac_HoverSlot[pid] >= 0" in md
    pu = fn(ac, "wc3ac_ProcessUnit")
    # v8.11: dieu kien lenh tach ra wc3ac_OrderAllows (them smart vao dich), mana tach ra wc3ac_ManaOk
    assert "if not wc3ac_OrderAllows(hid, ord) then" in pu and "IsUnitHidden(u)" in pu and "IsUnitPaused(u)" in pu
    tc = fn(ac, "wc3ac_TryCast")
    assert "BlzGetUnitAbilityManaCost(u, abilId, lvl - 1)" in fn(ac, "wc3ac_ManaOk") and "IssueImmediateOrderById(u, ord)" in tc
    assert "GetRandomInt(1, n) == 1" in fn(ac, "wc3ac_PickTarget")
    bu = fn(ac, "wc3ac_BuildUI")
    assert "ORIGIN_FRAME_COMMAND_BUTTON" in bu and "BlzFrameSetEnable(gl, false)" in bu
    assert "GetLocalPlayer() == Player(pid)" in fn(ac, "wc3ac_UpdateGlow")
    assert "call BlzFrameSetLevel" not in ac
    for k in ("OSKEY_F6", "OSKEY_F7", "OSKEY_F8"):
        assert k not in ac


# ---------------------------------------------------------------- v8.9
_V89_SIG = """function fw takes integer i1,integer i2,integer i3,integer i4,integer i5,integer i6,integer FS,string hS,boolean gw returns integer
local integer i=jP()
set Wf[yf[i]]=i1
set Wf[yf[i]+1]=i2
set Wf[yf[i]+2]=i3
set Wf[yf[i]+3]=i4
set Wf[yf[i]+4]=i5
set Wf[yf[i]+5]=i6
set Yf[i]=FS
return i
endfunction
function nope takes integer a,integer b,integer c,integer d,integer e,integer f,integer g returns nothing
set X[a]=g
endfunction
function init takes nothing returns nothing
call fw(('I03O'),('I00Y'),(0),(0),(0),(0),('I03N'),("x"),false)
call fw('I001','I001','I002',0,0,0,'I003',"",true)
call fw(udg_x,'I001',0,0,0,0,'I004',"",true)
call nope('I001','I002',0,0,0,0,'I009')
endfunction
"""


def test_v89_recipe_by_signature():
    sc = C.Script(_V89_SIG)
    assert C.recipe_sig_fns(sc) == {"fw"}
    rs = C.sig_recipes(sc, {})
    got = sorted((list(r["results"])[0], sorted(r["ingredients"].items())) for r in rs)
    assert got == [("I003", [("I001", 2), ("I002", 1)]), ("I03N", [("I00Y", 1), ("I03O", 1)])]
    assert all(r["reg_fn"] == "fw" for r in rs)


_V89_DEATH = """function fd takes nothing returns nothing
call RandomDistReset()
call RandomDistAddItem('I025',6)
call RandomDistAddItem('I026',4)
call UnitDropItem(GetTriggerUnit(),RandomDistChoose())
endfunction
function gd takes nothing returns nothing
call RandomDistReset()
call RandomDistAddItem('I027',5)
call UnitDropItem(GetTriggerUnit(),RandomDistChoose())
endfunction
function S2 takes nothing returns nothing
local trigger t
local unit u
local player p=Player(12)
set u=CreateUnit(p,'n001',0.,0.,0.)
call SetUnitState(u,UNIT_STATE_LIFE,100.)
call SelectHeroSkill(u,'A000')
call SelectHeroSkill(u,'A000')
call SelectHeroSkill(u,'A000')
call SelectHeroSkill(u,'A000')
call SelectHeroSkill(u,'A000')
call SelectHeroSkill(u,'A000')
set t=CreateTrigger()
call TriggerRegisterUnitEvent(t,u,EVENT_UNIT_DEATH)
call TriggerRegisterUnitEvent(t,u,EVENT_UNIT_CHANGE_OWNER)
call TriggerAddAction(t,function fd)
set u=CreateUnitAtLoc(p,'n002',GetRectCenter(bj_mapInitialPlayableArea),0.)
set t=CreateTrigger()
call TriggerRegisterUnitEvent(t,u,EVENT_UNIT_SELECTED)
call TriggerAddAction(t,function gd)
endfunction
"""


def test_v89_death_trigger_by_unit_var():
    sc = C.Script(_V89_DEATH)
    assert C.unit_death_actions(sc) == {"fd": ["n001"]}   # chi EVENT_UNIT_DEATH (gd: SELECTED -> khong)
    from types import SimpleNamespace
    res = SimpleNamespace(lists={"item": [dict(id=i, name="It" + i) for i in ("I025", "I026", "I027")],
                                 "unit": [dict(id="n001", name="Rong Lua"), dict(id="n002", name="Soi")]},
                          map_path="", script_text=_V89_DEATH, script_name="war3map.j", objects={}, files=[], wts=None)
    db = C.build(res)
    d = [x for x in db.sources["I025"] if x.get("kind") == "drop"]
    assert d and d[0].get("uids") == ["n001"] and "Rong Lua" in d[0]["text"]
    g = [x for x in db.sources["I027"] if x.get("kind") == "drop"]
    assert g and not g[0].get("uids")


def test_v89_negative_mc_init_no_death_source():
    p = "/workspace/wc3_craft_bench/maps_x/mc/war3map.j"
    if not os.path.isfile(p):
        pytest.skip("khong co script Master Crafters")
    sc = C.Script(open(p, encoding="utf-8", errors="replace").read())
    assert "Trig_init_Actions" not in C.unit_death_actions(sc)


def test_v89_records_include_drop_shop_items_outside_recipes():
    db = fake_db()
    db.items["I0ZZ"] = dict(id="I0ZZ", name="Kiem Roi", icon="", kind="item")
    db.items["I0ZY"] = dict(id="I0ZY", name="Giap Shop", icon="", kind="item")
    db.items["I0ZX"] = dict(id="I0ZX", name="Khong nguon", icon="", kind="item")
    db.sources["I0ZZ"].append(dict(kind="drop", text="Rơi từ Rong (5%)", ref="fd", uids=["n001"]))
    db.sources["I0ZY"].append(dict(kind="shop", text="Bán tại Tiem", ref="n00S"))
    recs = P.build_records(db, "T")
    ids = [r.split("|")[2] for r in recs if r.startswith("I|")]
    names = "\n".join(r for r in recs if r.startswith("I|"))
    assert "Kiem Roi" in names and "Giap Shop" in names and "Khong nguon" not in names
    assert any("D:n001" in r for r in recs if r.startswith("I|")) and any("S:n00S" in r for r in recs if r.startswith("I|"))
    assert len(ids) == len(set(ids))


def test_v810_rightclick_bridge_dll_kept():
    """v8.10: chuot phai tren khung ky nang qua DLL 7793 (da chay dung trong game, giu nguyen o v8.11)."""
    jd = os.path.join(CUI, "jass")
    ac = open(os.path.join(jd, "wc3ac_autocast.j"), encoding="utf-8").read()
    csrc = open(os.path.join(ROOT, "wc3_inv_dll", "src", "wc3_inv18_standalone.c"), encoding="utf-8").read()
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    assert ("s <= 7793" in csrc or "s <= 7794" in csrc) and "static u32 rcard_poll(void)" in csrc and "g_prev_rcard" in csrc
    rc = re.search(r"static u32 rcard_poll\(void\) \{.*?\n\}", csrc, re.S).group(0)
    for bad in ("rd(", "WriteProcessMemory", "VirtualProtect", "fopen", "g_prev_rbtn", "g_prev_lbtn"):
        assert bad not in rc, bad
    assert "function wc3ac_ToggleSlotForPlayer takes player p, integer slot returns nothing" in ac
    dp = fn(ac, "wc3ac_DllPoll")
    assert "call UnitDropItemSlot(null, null, 7793)" in dp and "BlzSendSyncData(wc3ac_SYNC" in dp
    assert "call TimerStart(CreateTimer(), 0.03, true, function wc3ac_DllPoll)" in fn(ac, "wc3ac_Init")


def test_v811_autocast_fix_glow_revert_and_f7_kho_toggle():
    """v8.11: tu cast that su (smart / niem chu / vong quet), vien vang theo luoi o ky nang, nut Kho + khung ghim ve v8.9, nut F7 bat/tat Kho."""
    import subprocess
    jd = os.path.join(CUI, "jass")
    rd = lambda n: open(os.path.join(jd, n), encoding="utf-8").read()
    ac, acg, uv, ug, mm, mg = rd("wc3ac_autocast.j"), rd("wc3ac_globals.j"), rd("wc3uv_unit_vault.j"), rd("wc3uv_globals.j"), rd("wc3mm_custom_ui.j"), rd("wc3mm_globals.j")
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    # Auto-Cast
    oa = fn(ac, "wc3ac_OrderAllows")
    assert "ord == 0 or ord == 851983 or ord == 851993 or ord == 851972" in oa and "ord == 851971" in oa and "wc3ac_U_MOVING" in oa
    oi = fn(ac, "wc3ac_OnIssued")
    assert "GetOrderTargetUnit()" in oi and "IsUnitEnemy(tg, GetOwningPlayer(u))" in oi
    pu = fn(ac, "wc3ac_ProcessUnit")
    assert "wc3ac_U_CHANORD" in pu and "< 20.0" in pu
    assert "wc3ac_U_CHANORD, GetUnitCurrentOrder(u)" in fn(ac, "wc3ac_OnChannel")
    tk = fn(ac, "wc3ac_Tick")
    assert "FirstOfGroup" not in tk and "ForGroup(wc3ac_ActiveGroup, function wc3ac_TickCollect)" in tk and 'ExecuteFunc("wc3ac_ProcessCur")' in tk
    ia = fn(ac, "wc3ac_IssueAt")
    assert ia.count("IssueTargetOrderById") == 2 and ia.count("IssuePointOrderById") == 2 and "return IssueImmediateOrderById(u, ord)" in ia
    assert "c < 0 or c > 100000" in fn(ac, "wc3ac_ManaOk")
    assert '"-acinfo"' in fn(ac, "wc3ac_Init")
    # vien vang
    bu = fn(ac, "wc3ac_BuildUI")
    assert "BlzFrameSetAllPoints" not in bu and "ORIGIN_FRAME_GAME_UI" in bu and "BlzFrameSetAbsPoint(gl, FRAMEPOINT_BOTTOMLEFT" in bu
    G = {k: float(v) for k, v in re.findall(r"constant real (wc3ac_\w+) = ([0-9.]+)", acg)}
    px = lambda p: 0.4 + (p - 960.0) / 1080.0 * 0.6
    py = lambda p: 0.6 * (1.0 - p / 1080.0)
    for c, (xa, xb) in enumerate([(1350, 1422), (1429, 1500), (1507, 1578), (1585, 1657)]):
        for r, (ya, yb) in enumerate([(840, 908), (919, 990), (997, 1068)]):
            x0 = G["wc3ac_GRID_X0"] + c * G["wc3ac_GRID_DX"]; yt = G["wc3ac_GRID_YT"] - r * G["wc3ac_GRID_DY"]
            assert abs(x0 - px(xa)) < 0.0015 and abs(x0 + G["wc3ac_GRID_BW"] - px(xb)) < 0.0015
            assert abs(yt - py(ya)) < 0.0015 and abs(yt - G["wc3ac_GRID_BH"] - py(yb)) < 0.0015
    # nut Kho + khung ghim = v8.9
    v89 = lambda f: subprocess.run(["git", "-C", ROOT, "show", "d0921f3:modmenu_custom_ui/jass/%s" % f], capture_output=True, text=True, encoding="utf-8").stdout
    if v89("wc3cg_craft_ui.j"):
        before = v89("wc3cg_craft_ui.j")
        after = rd("wc3cg_craft_ui.j")
        for helper in ("wc3cg_PinRootMake", "wc3cg_PinLayout", "wc3cg_PinMoveTo"):
            assert fn(after, helper) == fn(before, helper)
        assert rd("wc3cg_globals.j") == v89("wc3cg_globals.j")
    # v8.12: nut Kho chuyen len tren minimap (xem test_v812_*); van khong co code widescreen v8.10
    assert "PlaceToggle" not in uv and "wc3uv_cliW" not in ug and "BlzFrameSetAbsPoint(wc3uv_toggle, FRAMEPOINT_BOTTOMLEFT, 0.084, 0.1628)" in uv
    # F7 bat / tat nut Kho
    assert "boolean array wc3mm_uvBtnOff" in mg and "framehandle wc3mm_utilKhoBtn = null" in mg
    assert not re.search(r"wc3uv_w+", mm.replace('"wc3uv_BtnToggleReq"', ""))   # F7 khong phu thuoc module wc3uv
    assert '"Nút Kho Unit: TẮT", 0.356, -0.134, 0.118, 0.026, 665)' in fn(mm, "wc3mm_UtilBuildUI")   # v8.12: mac dinh TAT
    assert 'ExecuteFunc("wc3uv_BtnToggleReq")' in fn(mm, "wc3mm_UtilClick")
    assert "set wc3mm_uvBtnOff[i] = true" in fn(uv, "wc3uv_Init") and "set wc3mm_uvReady = true" in fn(uv, "wc3uv_Init")   # v8.12: mac dinh TAT
    ab_uv = fn(uv, "wc3uv_ApplyBtnLocal")
    assert ("BlzFrameSetVisible(wc3uv_toggle, not wc3mm_uvBtnOff[lp])" in ab_uv
            or "BlzFrameSetVisible(wc3uv_toggle, (not wc3mm_uvBtnOff[lp]) and (not wc3mm_IsModalOpen(lp)))" in ab_uv)
    assert "call BlzFrameSetLevel" not in ac + uv + mm


def test_v812_balo_button_minimap_f7_default_off_and_autocast_learn():
    """v8.12: bo F6 cua Balo -> nut "Balo X/90"; 2 nut tren minimap, mac dinh TAT, bat/tat o F7; Auto-Cast hoc skill / o chac chan; DLL 7794."""
    jd = os.path.join(CUI, "jass")
    rd = lambda n: open(os.path.join(jd, n), encoding="utf-8").read()
    ac, acg, bp, bg, uv, mm, mg = rd("wc3ac_autocast.j"), rd("wc3ac_globals.j"), rd("wc3bp_backpack_ui.j"), rd("wc3bp_globals.j"), rd("wc3uv_unit_vault.j"), rd("wc3mm_custom_ui.j"), rd("wc3mm_globals.j")
    csrc = open(os.path.join(ROOT, "wc3_inv_dll", "src", "wc3_inv18_standalone.c"), encoding="utf-8").read()
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    nocom = lambda s: "\n".join(l.split("//")[0] for l in s.splitlines())
    # 1) F6 bo, nut Balo
    assert "OSKEY_F6" not in bp + uv + mm + ac
    assert '"-balo"' in fn(bp, "wc3bp_Init") and '"-bp"' in fn(bp, "wc3bp_Init")
    mt = fn(bp, "wc3bp_MkToggle")
    assert 'BlzCreateFrame("WC3MM_ActionButton", g, 0, 0)' in mt and "SaveInteger(wc3mm_ht, GetHandleId(wc3bp_toggle), 2, 5)" in mt
    assert "call wc3bp_Toggle(pid)" in fn(bp, "wc3bp_OnClick") and "Balo đồ (" in fn(bp, "wc3bp_OnHover")
    assert "call wc3bp_DrawToggle(pid, n)" in fn(bp, "wc3bp_Tick")
    # 2) vi tri: 2 nut cung co, canh nhau, tren minimap, trong 0..0.8
    box = lambda f, v: tuple(map(float, re.search(r"BlzFrameSetAbsPoint\(%s, FRAMEPOINT_BOTTOMLEFT, ([\d.]+), ([\d.]+)\)" % v, f).groups()
                                + re.search(r"BlzFrameSetSize\(%s, ([\d.]+), ([\d.]+)\)" % v, f).groups()))
    bx, by, bw, bh = box(mt, "wc3bp_toggle")
    kx, ky, kw, kh = box(fn(uv, "wc3uv_MkToggle"), "wc3uv_toggle")
    assert (bw, bh) == (kw, kh) == (0.066, 0.022) and by == ky
    assert bx + bw < kx and kx + kw <= 0.153 and bx >= 0.0056 and by >= 0.1622 and by + bh < 0.213
    # 3) mac dinh TAT + F7
    assert "set wc3mm_bpBtnOff[i] = true" in fn(bp, "wc3bp_Init") and "set wc3mm_uvBtnOff[i] = true" in fn(uv, "wc3uv_Init")
    assert "call wc3bp_ApplyBtnLocal()" in fn(bp, "wc3bp_BuildUI") and "boolean array wc3mm_bpBtnOff" in mg
    ub = fn(mm, "wc3mm_UtilBuildUI")
    assert '"Nút Balo: TẮT", 0.254, -0.134, 0.098, 0.026, 666)' in ub and '"Nút Kho Unit: TẮT", 0.356, -0.134, 0.118, 0.026, 665)' in ub
    assert 'ExecuteFunc("wc3bp_BtnToggleReq")' in fn(mm, "wc3mm_UtilClick") and "function wc3bp_BtnToggleReq takes nothing returns nothing" in bp
    assert not re.search(r"\bwc3bp_\w+", re.sub(r'"[^"\n]*"', '""', nocom(mm)))
    # 4) Auto-Cast
    assert "ABILITY_BF_ITEM_ABILITY" not in nocom(ac)
    sp = fn(ac, "wc3ac_OnSpell")
    assert "if cur != 0 and not wc3ac_IsBasicOrder(cur) then" in sp and "wc3ac_ORD_TTL" in sp and "call wc3ac_Bind(tid, abilId, slot)" in sp
    assert "EVENT_PLAYER_UNIT_SPELL_CHANNEL, null)" in fn(ac, "wc3ac_Init").split("call TriggerRegisterPlayerUnitEvent(sp, Player(i), EVENT_PLAYER_UNIT_SPELL_EFFECT, null)")[1].split("\n")[2]
    assert "call UnitDropItemSlot(null, null, 7794)" in fn(ac, "wc3ac_DllPoll") and 'SubString(d, 0, 1) == "L"' in fn(ac, "wc3ac_OnSync")
    assert "LoadInteger(wc3ac_tht, tid, slot)" in fn(ac, "wc3ac_AbilAtSlot") and "hashtable wc3ac_tht = null" in acg
    assert "StringHash(base)" in fn(ac, "wc3ac_AddNativeOrd")
    assert "s >= 7790 && s <= 7794" in csrc and "static u32 lcard_poll(void)" in csrc and "#define BR_LCARD  6" in csrc
    lc = re.search(r"static u32 lcard_poll\(void\) \{.*?\n\}", csrc, re.S).group(0)
    for bad in ("WriteProcessMemory", "VirtualProtect", "fopen", "g_prev_lbtn", "g_prev_rcard"):
        assert bad not in lc, bad
    assert "call BlzFrameSetLevel" not in ac + bp + uv + mm


def test_v813_qol_sources():
    """v8.13: so cooldown 12 o ky nang, so mau tren dau toi da 35 unit, wc3_hotkeys.ini + QuickCast (DLL), F7 667..671."""
    jd = os.path.join(CUI, "jass")
    rd = lambda n: open(os.path.join(jd, n), encoding="utf-8").read()
    q, qg, ac, mm, mg = rd("wc3qol_qol.j"), rd("wc3qol_globals.j"), rd("wc3ac_autocast.j"), rd("wc3mm_custom_ui.j"), rd("wc3mm_globals.j")
    csrc = open(os.path.join(ROOT, "wc3_inv_dll", "src", "wc3_inv18_standalone.c"), encoding="utf-8").read()
    ini = open(os.path.join(ROOT, "wc3_inv_dll", "wc3_hotkeys.ini"), "rb").read()
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    nocom = lambda s: "\n".join(l.split("//")[0] for l in s.splitlines())
    # 1) cooldown: 12 nhan TEXT tren luoi wc3ac_, khong chan chuot, 0.10s, skill = wc3ac_FindAbilForSlot
    bc = fn(q, "wc3qol_BuildCd")
    assert "exitwhen i >= 12" in bc and '"TEXT", "wc3qolCd" + I2S(i), g' in bc and "BlzFrameSetEnable(f, false)" in bc
    assert "wc3ac_GRID_X0 + I2R(c) * wc3ac_GRID_DX" in bc and "BlzFrameSetSize(f, wc3ac_GRID_BW, wc3ac_GRID_BH)" in bc
    assert "return wc3ac_AbilAtSlot(u, slot, false)" in fn(ac, "wc3ac_FindAbilForSlot")
    assert "wc3ac_FindAbilForSlot(u, s)" in fn(q, "wc3qol_ResolveSlots")
    cd = fn(q, "wc3qol_CdDraw")
    assert "BlzGetUnitAbilityCooldownRemaining(u, a)" in cd and "rem > 0.05" in cd and "wc3mm_cdNumOff[lp]" in cd
    assert "constant real wc3qol_CD_TICK = 0.10" in qg
    # 2) so mau: 35 TextTag tao 1 lan, khong huy / tao lai
    assert "constant integer wc3qol_HP_MAX = 35" in qg
    assert nocom(q).count("CreateTextTag(") == 1 and "DestroyTextTag" not in nocom(q)
    assert "exitwhen wc3qol_TagN >= wc3qol_HP_MAX" in fn(q, "wc3qol_BuildTags")
    assert "k >= wc3qol_TagN or k >= wc3qol_HP_MAX" in fn(q, "wc3qol_HpAdd")
    hp = fn(q, "wc3qol_HpPick")
    assert hp.index("wc3ac_SelGrp[pid]") < hp.index("GroupEnumUnitsInRange") < hp.index("wc3qol_BossU[i], 1)")
    el = fn(q, "wc3qol_HpEligible")
    for s in ("'Aloc'", "'ngme'", "UNIT_TYPE_STRUCTURE", "IsUnitVisible(u, lp)", "IsUnitHidden(u)"):
        assert s in el, s
    dr = fn(q, "wc3qol_HpDraw")
    assert "SetTextTagColor(tt, 90, 255, 110, 255)" in dr and "SetTextTagColor(tt, 255, 200, 50, 255)" in dr and "SetTextTagColor(tt, 255, 95, 95, 255)" in dr
    # 3) 667..671 qua ExecuteFunc, mac dinh BAT (v8.34: nut nam o trang F5 wc3qol_HkBuildUI, 664..666 van o F7 Tien ich)
    ub = fn(mm, "wc3mm_UtilBuildUI")
    for act in ("666)", "665)", "664)"):
        assert act in ub, act
    hb = fn(q, "wc3qol_HkBuildUI")
    for act in ("667)", "668)", "669)", "670)", "671)"):
        assert act in hb, act
    assert 'ExecuteFunc("wc3qol_UtilReq")' in fn(mm, "wc3mm_UtilClick") and "boolean array wc3mm_hkOff" in mg
    assert "call BlzFrameSetSize(wc3mm_panel, 0.50, 0.52)" in fn(mm, "wc3mm_BuildUI")
    assert not re.search(r"\bwc3qol_\w+", re.sub(r'"[^"\n]*"', '""', nocom(mm)))
    ini_ = fn(q, "wc3qol_Init")
    for v in ("cdNumOff", "hpNumOff", "hkOff", "qcOff"):
        assert "set wc3mm_%s[i] = false" % v in ini_
    assert "OSKEY_F6" not in q + mm
    # 4) DLL: ma JASS, INI canh DLL, chan chat / modal, khong hook ban phim toan cuc
    assert "if (!u && !it && hk_jass_code(s)) return 0;" in csrc and "case 7797:" in csrc and "s >= 780000 && s <= 784095" in csrc
    assert 'wcscat(path, L"wc3_hotkeys.ini");' in csrc and "GetModuleFileNameW(g_self, path, MAX_PATH)" in csrc
    ha = re.search(r"static int hk_active\(void\) \{.*?\n\}", csrc, re.S).group(0)
    for s in ("g_hk_modal", "g_hk_chat", "g_hk_jass_on", "g_hk_last_jass"):
        assert s in ha, s
    assert "SetWindowsHookEx" not in csrc and "s >= 7790 && s <= 7794" in csrc
    # INI: UTF-8 BOM, 4 muc, mac dinh Q W E R + Alt+Q..X
    t = ini.decode("utf-8-sig")
    for s in ("[General]", "[Skills]", "[Inventory]", "[QuickCast]", "Slot8=Q", "Slot11=R", "Item0=ALT+Q", "Item5=ALT+X", "Enabled=1", "QuickCast=1"):
        assert s in t, s
    assert ini.startswith(b"\xef\xbb\xbf")


def test_v814_native_sources():
    """v8.14: native 1.31.1.12164 (AOB + RTTI, luong chinh qua JASS 7801): so mau HIEN TAI tren thanh mau goc,
    cooldown 12 o doc CAbility, click native CSimpleButton::Click; JASS fallback chi hien mau hien tai."""
    jd = os.path.join(CUI, "jass")
    rd = lambda n: open(os.path.join(jd, n), encoding="utf-8").read()
    q, qg, mm = rd("wc3qol_qol.j"), rd("wc3qol_globals.j"), rd("wc3mm_custom_ui.j")
    csrc = open(os.path.join(ROOT, "wc3_inv_dll", "src", "wc3_inv18_standalone.c"), encoding="utf-8").read()
    ini = open(os.path.join(ROOT, "wc3_inv_dll", "wc3_hotkeys.ini"), "rb").read().decode("utf-8-sig")
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    # 1) 18 mau AOB (17 cua v8.14 + FrameCtor cua v8.16) khop dung 1 lan tren 12164 (va 12173 neu co dump)
    assert len(re.findall(r'^\s*AOBDEF\(\s*"[^"]+"\s*,\s*"[^"]+"\s*\)\s*,?\s*$', csrc, re.M)) == 28   # v8.23: nine native inventory signatures
    vp = os.path.join(ROOT, "wc3_inv_dll", "checks", "verify_offsets_v814.py")
    p = subprocess.run([sys.executable, vp], capture_output=True, text=True)
    assert p.returncode == 0 and "verify_offsets_v814: PASS" in p.stdout, p.stdout + p.stderr
    assert p.stdout.count("  [OK] ") >= 17 and "[FAIL]" not in p.stdout
    assert "1.31.1.12164" in p.stdout and "TimeDateStamp=5CF8737A" in p.stdout
    # 2) JASS: mask native tu 7801 (1000 + mask), gui cong tac 78020/78030, xoa 78040
    assert "integer wc3qol_nativeMask = 0" in qg
    nt = fn(q, "wc3qol_NativeTick")
    assert "if not wc3qol_dll then" in nt and "r >= 1000 and r <= 1007" in nt
    assert "set m = r - 1000" in nt and "set wc3qol_nativeMask = m" in nt and "wc3qol_DllCall(7801)" in nt
    assert "wc3qol_DllCall(78040)" in nt and nt.index("78040") < nt.index("wc3qol_DllCall(7801)")
    assert "TimerStart(CreateTimer(), 0.03, true, function wc3qol_NativeTick)" in fn(q, "wc3qol_Init")
    ds = fn(q, "wc3qol_DllSendState")
    assert "wc3qol_DllCall(78020 + wc3qol_Bit(not wc3mm_hpNumOff[lp]))" in ds
    assert "wc3qol_DllCall(78030 + wc3qol_Bit(not wc3mm_cdNumOff[lp]))" in ds
    na = fn(q, "wc3qol_NativeApply")
    assert "ModuloInteger(wc3qol_nativeMask, 2) == 1" in na and "ModuloInteger(wc3qol_nativeMask / 2, 2) == 1" in na
    assert "if wc3qol_natHpOn or wc3qol_fbHold then" in fn(q, "wc3qol_HpDraw") and "if wc3qol_natCdOn or wc3qol_fbHold then" in fn(q, "wc3qol_CdDraw")
    # 3) DLL: ma JASS native, ClickMode, khong ghi .text trong phan native v8.14
    for c in ("7801", "78020", "78021", "78030", "78031", "78040"):
        assert ("case %s:" % c) in csrc, c
    assert "ClickMode" in csrc and 'else if (!_strnicmp(line, "[Native]", 8)) sec = 5;' in csrc
    ns = csrc.index("v8.14: NATIVE engine features")
    ne = csrc.index("v8.13: wc3_hotkeys.ini", ns)
    nat = re.sub(r"/\*.*?\*/", "", csrc[ns:ne], flags=re.S)
    nat = "\n".join(l.split("//")[0] for l in nat.splitlines())
    assert "nat_tick_entry" in nat and "nat_resolve" in nat
    for bad in ("WriteProcessMemory", "VirtualProtect", "safe_write_u32", "FlushInstructionCache"):
        assert bad not in nat, bad
    # 4) INI: ClickMode=native + muc [Native]
    assert re.search(r"^ClickMode=native\r?$", ini, re.M) and "[Native]" in ini
    for k in ("HpText=1", "CooldownText=1", "HpPosition=center"):
        assert k in ini, k
    # 5) JASS fallback: chi hien mau HIEN TAI, khong hien mau toi da
    dr = fn(q, "wc3qol_HpDraw")
    assert "set wc3qol_TagS[i] = wc3qol_Fmt(hp)" in dr
    assert '"/" + wc3qol_Fmt' not in q and "wc3qol_Fmt(mx)" not in q and "GetUnitState(u, UNIT_STATE_MAX_LIFE)" not in dr
    assert "|nNative: " in fn(mm, "wc3mm_CombatRender")  # v8.34: F5


def test_v815_native_show_and_defaults():
    """v8.15: CSimpleFontString ctor show=1, RTTI CSimpleGlueFrame/CSpriteFrame, HpFontSize mac dinh 0.0095, chuoi v8.15."""
    csrc = open(os.path.join(ROOT, "wc3_inv_dll", "src", "wc3_inv18_standalone.c"), encoding="utf-8").read()
    ini = open(os.path.join(ROOT, "wc3_inv_dll", "wc3_hotkeys.ini"), "rb").read().decode("utf-8-sig")
    assert "n_fsctor(mem, (void *)parent, layer, 1)" in csrc
    assert ".?AVCSimpleGlueFrame@@" in csrc and ".?AVCSpriteFrame@@" in csrc
    assert "static float g_ni_hp_h = 0.0095f" in csrc and "ihh = 0.0095f" in csrc
    assert "g_ni_cd_h = 0.0155f" in csrc
    assert 'L("wc3_inv18 v8.48 ' in csrc
    assert re.search(r"^HpFontSize=0\.0095\r?$", ini, re.M)
    assert re.search(r"^CdFontSize=0\.0155\r?$", ini, re.M)
    vp = os.path.join(ROOT, "wc3_inv_dll", "checks", "verify_offsets_v815.py")
    p = subprocess.run([sys.executable, vp], capture_output=True, text=True)
    assert p.returncode == 0 and "verify_offsets_v815: PASS" in p.stdout, p.stdout + p.stderr
    assert "RTTI .?AVCSimpleGlueFrame@@" in p.stdout and "RTTI .?AVCSpriteFrame@@" in p.stdout
    assert "[FAIL]" not in p.stdout


def test_v817_modal_hud_zorder():
    """v8.17: F7 / F8 dang mo -> an thanh kho phu 8 o + nut/bang Balo / Kho Unit; khong dung BlzFrameSetLevel.
    Bat/tat Nut Balo / Nut Kho Unit khi F7 mo van giu nut an cho den khi F7 dong."""
    jd = os.path.join(CUI, "jass")
    rd = lambda n: open(os.path.join(jd, n), encoding="utf-8").read()
    mm, bp, cg, uv = rd("wc3mm_custom_ui.j"), rd("wc3bp_backpack_ui.j"), rd("wc3cg_craft_ui.j"), rd("wc3uv_unit_vault.j")
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    nocom = lambda s: "\n".join(l.split("//")[0] for l in s.splitlines())
    blob = nocom(mm + bp + cg + uv)
    assert not re.search(r"^\s*call\s+BlzFrameSetLevel", blob, re.M)
    iso = nocom(fn(mm, "wc3mm_IsModalOpen"))
    assert "return wc3mm_open[pid] or wc3mm_cgOpen[pid]" in iso
    # F7 mo / dong dong bo qua ExecuteFunc (wc3bp nam sau wc3mm)
    assert "call wc3mm_SyncModalHudReq(pid)" in nocom(fn(mm, "wc3mm_Open"))
    assert "call wc3mm_SyncModalHudReq(pid)" in nocom(fn(mm, "wc3mm_Close"))
    req = nocom(fn(mm, "wc3mm_SyncModalHudReq"))
    assert 'ExecuteFunc("wc3mm_SyncModalHud")' in req and "set wc3mm_modalPid = pid" in req
    # F8 mo / dong cung dong bo HUD
    for name in ("wc3cg_Open", "wc3cg_Close"):
        body = nocom(fn(cg, name))
        assert "wc3mm_SyncModalHudFor(pid)" in body or "wc3mm_SyncModalHudReq(pid)" in body, name
    sy = nocom(fn(bp, "wc3mm_SyncModalHudFor"))
    assert "set modal = wc3mm_IsModalOpen(pid)" in sy
    assert "call BlzFrameSetVisible(wc3mm_invPanel, show)" in sy and "set show = false" in sy
    assert "call BlzFrameSetVisible(wc3bp_toggle, (not wc3mm_bpBtnOff[pid]) and (not modal))" in sy
    assert "set wc3mm_bpOpen[pid] = false" in sy and "BlzFrameSetVisible(wc3bp_panel, false)" in sy
    assert 'ExecuteFunc("wc3uv_SyncModalHud")' in sy and "wc3mm_uvReady" in sy
    uvh = nocom(fn(uv, "wc3uv_SyncModalHud"))
    assert "call wc3uv_Close(pid)" in uvh and "call wc3uv_ApplyBtnLocal()" in uvh
    assert "wc3mm_IsModalOpen(pid)" in uvh
    # tick 0.20s khong hien lai thanh kho phu khi F7 / F8 mo
    assert 'ExecuteFunc("wc3mm_InvDraw")' in nocom(fn(mm, "wc3mm_InvRender"))
    assert "if show and wc3mm_IsModalOpen(pid) then" in nocom(fn(mm, "wc3mm_InvDraw"))
    # bat/tat nut trong F7 > Tien ich chi doi co; nut van an khi modal
    assert "BlzFrameSetVisible(wc3bp_toggle, (not wc3mm_bpBtnOff[lp]) and (not wc3mm_IsModalOpen(lp)))" in nocom(fn(bp, "wc3bp_ApplyBtnLocal"))
    assert "BlzFrameSetVisible(wc3uv_toggle, (not wc3mm_uvBtnOff[lp]) and (not wc3mm_IsModalOpen(lp)))" in nocom(fn(uv, "wc3uv_ApplyBtnLocal"))


def test_v818_auto_attach_and_rehook():
    """v8.18 -> v8.19: tu dong nap DLL (--launch / --watch, Play_WC3_Inv18.bat / AutoAttach_WC3_Inv18.bat)
    va DLL tu kich hoat khi vao tran Custom Game (khong can F9). Tu v8.19 viec kich hoat duoc chan boi CGameUI:
    o Main Menu / Custom Game DLL dung yen, khong con monitor quet heap cua v8.18."""
    d = os.path.join(ROOT, "wc3_inv_dll")
    rd = lambda *a: open(os.path.join(d, *a), encoding="utf-8").read()
    att = rd("src", "wc3_inv18_attach.c")
    assert '"--launch"' in att and '"--watch"' in att
    assert "launch_mode(dll_path)" in att and "watch_mode(dll_path)" in att and "manual_attach(dll_path)" in att
    assert 'L"wc3_inv18.dll"' in att
    # v8.28: bo Play_WC3_Inv18.bat / AutoAttach_WC3_Inv18.bat; install_inv18.bat tu bat autoload x86\version.dll
    assert not os.path.exists(os.path.join(d, "Play_WC3_Inv18.bat")) and not os.path.exists(os.path.join(d, "AutoAttach_WC3_Inv18.bat"))
    ins = rd("install_inv18.bat")
    assert "v8.48" in ins and "autoload_on.txt" in ins and "autoload\\version.dll" in ins
    assert "Play_WC3_Inv18.bat AutoAttach_WC3_Inv18.bat" in rd("uninstall_inv18.bat")
    csrc = rd("src", "wc3_inv18_standalone.c")
    assert 'L("wc3_inv18 v8.48 ' in csrc
    it = csrc[csrc.index("static DWORD WINAPI init_thread"):]
    # monitor v8.18 (quet heap nen moi 0.5 s) da bi bo
    for old in ("hooks_still_valid", "same_records", "native table not ready yet", "---- monitor"):
        assert old not in csrc, old
    # v8.20: DLL chi song trong tran (CGameUI on dinh 1 s), kich hoat 1 lan, F9 = thu lai thu cong
    # v8.28: on dinh 300 ms (marker da chung minh tran dang chay); vong trong tran nam trong match_session()
    ms = csrc[csrc.index("static int match_session("):csrc.index("static unsigned long long self_ctime(")]
    assert "wait_stable_ui(300, 8000)" in it and "Sleep(250);" in ms
    assert "activate_with_retries(ui," in ms and "hooks installed: %d/%d" in csrc
    assert "VK_F9" in ms


def test_v819_cgameui_gated_idle():
    """v8.19: sua crash v8.18 khi mo Custom Game. CGameUI = (encoded + add) ^ key giai ma tu ma may GetGameUI;
    khong quet heap nen khi dung yen (CGameUI = 0) hay khi dang trong tran; --launch cho cua so chinh roi moi nap DLL."""
    d = os.path.join(ROOT, "wc3_inv_dll")
    csrc = open(os.path.join(d, "src", "wc3_inv18_standalone.c"), encoding="utf-8").read()
    att = open(os.path.join(d, "src", "wc3_inv18_attach.c"), encoding="utf-8").read()
    # 1) giai ma CGameUI tu GetGameUI (encoded, key, add), khong hardcode dia chi
    gl = csrc[csrc.index("static void gameui_locate(void)"):csrc.index("static uintptr_t gameui_read(void)")]
    assert "AOK(A_GAMEUI)" in gl
    assert "b[3] != 0x8B || b[4] != 0x15" in gl and "b[12] != 0xA1" in gl and "b[17] != 0x8D || b[18] != 0x8A" in gl
    assert "memcpy(&enc, b + 5, 4); memcpy(&key, b + 13, 4); memcpy(&add, b + 19, 4);" in gl
    assert "in_data_img(enc)" in gl and "in_data_img(key)" in gl
    gr = csrc[csrc.index("static uintptr_t gameui_read(void)"):csrc.index("static void log_optional_once")]
    assert "(enc + g_gui_add) ^ key" in gr and "VirtualQuery" not in gr
    # 2) (v8.20 thay the vong cho o menu cua v8.19) init_thread khong tu quet heap; quet chi trong activate_match
    it = csrc[csrc.index("static DWORD WINAPI init_thread"):]
    assert "scan_natives" not in it and "VirtualQuery" not in it
    am = csrc[csrc.index("static int activate_match("):csrc.index("static int activate_with_retries(")]
    assert "scan_natives()" in am and "install_hooks();" in am
    assert "if (gameui_read() != ui)" in am                              # tran ket thuc giua luc quet -> khong hook
    assert "[match] CGameUI=%08X -> hooks installed: %d/%d" in am
    # 4) offset: GetGameUI + giai ma CGameUI khop tren 12164 / 12173
    p = subprocess.run([sys.executable, os.path.join(d, "checks", "verify_offsets_v819.py")], capture_output=True, text=True)
    assert p.returncode == 0 and "verify_offsets_v819: PASS" in p.stdout and "[FAIL]" not in p.stdout, p.stdout + p.stderr
    assert p.stdout.count("CGameUI decode:") == 2


def test_v820_match_scoped_dll():
    """v8.20: sua crash Custom Game (log nguoi dung dung o 'waiting for match' khi DLL nam trong game o menu).
    DLL chi duoc nap khi JASS ghi marker CustomMapData\\wc3inv18_match.pld (~2 s sau khi tran bat dau), DLL tu go
    (FreeLibraryAndExitThread) khi het tran sau khi tra 12 native goc, go subclass, go VEH, dung luong phim tat.
    Quet bang native 1 luot co gioi han, khong gioi han 8 chuoi, chong lan ranh gioi 64 KB, dia chi LAA."""
    d = os.path.join(ROOT, "wc3_inv_dll")
    csrc = open(os.path.join(d, "src", "wc3_inv18_standalone.c"), encoding="utf-8").read()
    att = open(os.path.join(d, "src", "wc3_inv18_attach.c"), encoding="utf-8").read()
    qol = open(os.path.join(CUI, "jass", "wc3qol_qol.j"), encoding="utf-8").read()
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    # JASS marker: 2 s sau khi tran bat dau, ghi file cuc bo
    mk = fn(qol, "wc3qol_MatchMarker")
    assert "PreloadGenClear()" in mk and "PreloadGenStart()" in mk and 'PreloadGenEnd("wc3inv18_match.pld")' in mk
    assert "call TimerStart(wc3mm_uiMarkerTimer, 0.05, false, function wc3qol_MatchMarker)" in fn(qol, "wc3qol_Init")
    sl = open(os.path.join(CUI, "jass", "wc3sl_saveload.j"), encoding="utf-8").read()
    assert "call TimerStart(wc3mm_uiMarkerTimer, 0.30, false, function wc3sl_MatchMarker)" in fn(sl, "wc3sl_OnLoaded")
    assert 'ExecuteFunc("wc3qol_MatchMarker")' in fn(sl, "wc3sl_MatchMarker")
    # launcher: thu muc lam viec x86, khong nap luc khoi dong, chi nap khi marker moi hon process
    lm = att[att.index("static int launch_mode("):att.index("static int watch_mode(")]
    # v8.21: --launch khong con tu tao tien trinh game bang CreateProcess (gay crash tren may nguoi dung), mo qua Explorer
    assert "CreateProcessW(NULL, cmd, NULL, NULL, FALSE, 0, NULL, x86dir, &si, &pi)" not in lm
    assert "shell_dispatch_execute(" in lm
    assert "inject_dll(" not in lm and "poll_game(&g, marker_mtime(), dll_path)" in lm
    assert "g.handled = marker_mtime();" in lm and "FreeConsole();" in lm
    pg = att[att.index("static void poll_game("):att.index("static int launch_mode(")]
    assert "m <= g->ctime || m <= g->handled" in pg and "inject_dll(g->pid, dll_path, 0)" in pg
    assert "SHGetKnownFolderPath(&FID_Docs" in att and "wc3inv18_match.pld" in att and "wc3_inv18_attach.log" in att
    assert "poll_game(&w[idx], m, dll_path)" in att[att.index("static int watch_mode("):]
    assert "manual_attach(dll_path)" in att
    # DLL: chi song trong tran
    it = csrc[csrc.index("static DWORD WINAPI init_thread"):]
    assert it.index("wait_stable_ui(300, 8000)") < it.index("match_session(ui,")
    assert 'unload_self("not in a match")' in it and 'unload_self("match ended")' in it
    de = csrc[csrc.index("static int deactivate("):csrc.index("typedef HRESULT (WINAPI *sgkfp_t)")]
    assert "restore_hooks();" in de and "unsubclass()" in de and "veh_disarm();" in de and "g_quit = 1;" in de
    assert "FreeLibraryAndExitThread(g_self, 0);" in csrc
    assert "AddVectoredExceptionHandler(1, nat_veh)" in csrc[csrc.index("static int veh_arm("):csrc.index("static void veh_disarm(")]
    assert csrc.count("AddVectoredExceptionHandler(") == 1                  # VEH chi gan trong tran (veh_arm)
    assert "if (!g_match_active) return CallWindowProcW(g_hk_oldproc, h, msg, wp, lp);" in csrc
    assert "if (g_quit) return 0;" in csrc
    dm = csrc[csrc.index("BOOL WINAPI DllMain("):]
    assert "hk_thread" not in dm.split("/*")[0] or "CreateThread(NULL, 0, hk_thread" not in dm
    # toi da 3 lan / tran, cach 1.5 s
    ar = csrc[csrc.index("static int activate_with_retries("):csrc.index("static uintptr_t wait_stable_ui(")]
    assert "t <= 3" in ar and "Sleep(1500);" in ar and "giving up for this match" in ar
    # quet bang native: khong gioi han 8, overlap, LAA, gioi han thoi gian, log native thieu
    sc = csrc[csrc.index("static int scan_natives(void)"):csrc.index("static int g_rebuilds;")]
    assert "ns[k] < 8" not in sc and "strs[" not in sc
    assert "0x10000 + 12" in sc and "g_addr_hi" in sc and "15000" in sc and "NOT found" in sc
    assert "(mbi.Protect & 0xFF) == PAGE_READWRITE" in sc
    assert "static int pok(uintptr_t p) { return p >= 0x10000 && p < g_addr_hi && !(p & 3); }" in csrc
    assert "0x7FFE0000" not in csrc and "0x7FFF0000" not in csrc.replace("g_addr_hi = 0x7FFF0000", "")
    assert "lpMaximumApplicationAddress" in csrc
    assert not re.search(r"0x0?0400000", csrc)                           # khong gia dinh base 0x400000
    # log co gio
    assert "lt.wHour, lt.wMinute, lt.wSecond, lt.wMilliseconds" in csrc


def test_v821_explorer_launch():
    """v8.21: sua crash khi mo bang Play_WC3_Inv18.bat (DLL chua nap, game la tien trinh con cua launcher v8.20).
    --launch nho Explorer dang chay mo game (IShellDispatch2::ShellExecute, du phong explorer.exe "<file>"),
    dung lai tham so shortcut .lnk tro toi dung x86\\Warcraft III.exe. DLL + blizzard.j giu nguyen v8.20.
    Sau review: khoa khoi dong chong mo game 2 lan, --watch cho thay vi thoat, giu nguyen dau nhay tham so."""
    d = os.path.join(ROOT, "wc3_inv_dll")
    rd = lambda *a: open(os.path.join(d, *a), encoding="utf-8").read()
    att = rd("src", "wc3_inv18_attach.c")
    lm = att[att.index("static int launch_mode("):att.index("static int watch_mode(")]
    assert '[v8.21 --launch]' in lm
    assert "IShellDispatch2" in att and "FindWindowSW(psw, &ve, &ve, SWC_DESKTOP" in att and "ShellExecute(psd, bf, va, vd, vo, vs)" in att
    assert "ok = (hr == S_OK);" in att
    assert 'explorer.exe' in att and "explorer_exe_open(f)" in lm
    assert "x86dir, &si, &pi" not in lm                                  # khong CreateProcess game voi thu muc x86
    assert "find_user_shortcut()" in lm and "parse_lnk_file(" in att and "wc3_inv18_launch.lnk" in att
    assert "--shortcut" in att and "same_path(X.target, g_exe)" in lm
    # khong nap DLL luc khoi dong, chi khi marker tran
    assert "inject_dll(" not in lm and "poll_game(&g, marker_mtime(), dll_path)" in lm
    # review: chong mo game hai lan + khoa theo doi co so huu + --watch cho
    assert "acquire_start_lock();" in lm and lm.index("acquire_start_lock();") < lm.index("list_install_pids(before, MAX_PIDS)")
    assert "WC3Inv18_LaunchStart" in att and "WAIT_ABANDONED" in att
    wm = att[att.index("static int watch_mode("):]
    assert 'wait_instance_mutex(L"--watch")' in wm and "mark_watch_mode();" in wm
    assert "watch_mode_active()" in lm and "goto watch_game;" in lm
    assert "wcscpy(override_args, rest);" in lm and "wcslen(rest) >= 2048" in lm
    assert "n + 9 <= MAX_PATH" in att
    # v8.28: bo Play_WC3_Inv18.bat / AutoAttach_WC3_Inv18.bat / wc3_inv18_attach.exe khoi goi
    assert not os.path.exists(os.path.join(d, "Play_WC3_Inv18.bat")) and not os.path.exists(os.path.join(d, "AutoAttach_WC3_Inv18.bat"))
    assert "version_backup_truoc_inv18.dll" in rd("uninstall_inv18.bat")
    assert "v8.48" in rd("install_inv18.bat")
    assert "wc3_inv18_launch.lnk" in rd("uninstall_inv18.bat")
    assert "THAY ĐỔI Ở BẢN v8.21" in rd("HUONG_DAN_CAI_DAT.txt")
    assert 'L("wc3_inv18 v8.48 ' in rd("src", "wc3_inv18_standalone.c")
    z = "/workspace/wc3_inv_dll/v7/WC3_Inv18_x86_v8.21.zip"
    if os.path.exists(z):
        import zipfile
        z21, z20 = zipfile.ZipFile(z), zipfile.ZipFile("/workspace/wc3_inv_dll/v7/WC3_Inv18_x86_v8.20.zip")
        assert z21.read("wc3_inv18/wc3_inv18.dll") == z20.read("wc3_inv18/wc3_inv18.dll")
        assert z21.read("Scripts/blizzard.j") == z20.read("Scripts/blizzard.j")
        assert z21.read("wc3_inv18/wc3_inv18_attach.exe") != z20.read("wc3_inv18/wc3_inv18_attach.exe")
        assert b"v8.21" in z21.read("Play_WC3_Inv18.bat")   # v8.22: repo bat doi nhan phien ban, zip v8.21 giu nguyen


def test_v822_extra_slot_stats_and_sell_price():
    """v8.22: hook thu 13 UnitRemoveAbility + ghi lai / phat lai bonus trigger bo do khi chuyen do sang kho phu;
    sua chi so kho phu (boolean AL, toc do danh tong, AIrm, RTTI, giap, ability trung); Balo hien gia ban qua 7810."""
    import zipfile
    d = os.path.join(ROOT, "wc3_inv_dll")
    rdb = lambda *a: open(os.path.join(d, *a), "rb").read()
    csrc = rdb("src", "wc3_inv18_standalone.c").decode("utf-8")
    jd = os.path.join(CUI, "jass")
    bp = open(os.path.join(jd, "wc3bp_backpack_ui.j"), encoding="utf-8").read()
    bg = open(os.path.join(jd, "wc3bp_globals.j"), encoding="utf-8").read()
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    # 13 hook: 12 cu + UnitRemoveAbility
    enum = csrc[csrc.index("  N_UnitInventorySize, N_UnitItemInSlot"):csrc.index("  N_HOOKS_END,")]
    enum = re.sub(r"/\*.*?\*/", "", enum, flags=re.S)
    names = [n.strip().split()[0] for n in enum.replace("\n", " ").split(",") if n.strip()]
    assert len(names) == 13 and names[-1] == "N_UnitRemoveAbility", names
    hooks = csrc[csrc.index("static void *HOOKS[N_HOOKS_END] = {"):]
    hooks = hooks[:hooks.index("};")]
    assert hooks.count("(void*)h_") == 13 and "(void*)h_UnitRemoveAbility" in hooks
    assert "static u32 CD h_UnitRemoveAbility(u32 u, u32 a)" in csrc
    assert "hook every live record of the 13 natives" in csrc
    # ghi lai / phat lai trigger bo do
    for sym in ("cap_set_active", "cap_release", "#define CAPMAX 12"):
        assert sym in csrc, sym
    # boolean native: chi lay byte thap
    assert "v8.22: x86 boolean natives return in AL" in csrc
    # gia ban: AOB PawnGold + cau noi 7810
    assert 'AOBDEF("PawnGold"' in csrc and "if (!u && it && s == 7810)" in csrc and "#define BR_PRICE 9" in csrc
    assert 'L("wc3_inv18 v8.48 ' in csrc and csrc.startswith("// wc3_inv18 v8.48 ")
    # JASS Balo: gia ban
    pr = fn(bp, "wc3bp_Price")
    assert "call UnitDropItemSlot(null, it, 7810)" in pr and "set v = UnitInventorySize(null)" in pr and "v >= 0x40000000" in pr
    rd_ = fn(bp, "wc3bp_Render")
    assert "if IsItemPawnable(d) then" in rd_ and "set pr = wc3bp_Price(d)" in rd_ and '"|cffffd700Giá bán: " + I2S(pr) + " vàng|r|n"' in rd_
    assert "hashtable wc3bp_ph = null" in bg and "wc3bp_" in [l for l in bg.splitlines() if "v8.22" in l][0]
    assert "THAY ĐỔI Ở BẢN v8.22" in rdb("HUONG_DAN_CAI_DAT.txt").decode("utf-8")
    z = "/workspace/wc3_inv_dll/v7/WC3_Inv18_x86_v8.22.zip"
    if os.path.exists(z):
        z22, z21 = zipfile.ZipFile(z), zipfile.ZipFile("/workspace/wc3_inv_dll/v7/WC3_Inv18_x86_v8.21.zip")
        assert z22.namelist() == z21.namelist()
        assert z22.read("wc3_inv18/wc3_inv18_attach.exe") == z21.read("wc3_inv18/wc3_inv18_attach.exe")
        assert z22.read("wc3_inv18/wc3_inv18.dll") != z21.read("wc3_inv18/wc3_inv18.dll")
        bj = z22.read("Scripts/blizzard.j").decode("utf-8")
        assert bj != z21.read("Scripts/blizzard.j").decode("utf-8") and "function wc3bp_Price takes item it returns integer" in bj
        assert b"wc3_inv18 v8.22 " in z22.read("wc3_inv18/wc3_inv18.dll")
        for n in ("Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat", "install_inv18.bat", "uninstall_inv18.bat", "HUONG_DAN_CAI_DAT.txt"):
            historical = subprocess.check_output(["git", "show", f"a12fb18:wc3_inv_dll/{n}"], cwd=ROOT)
            assert z22.read(n) == historical, n
        historical_ini = subprocess.check_output(
            ["git", "show", "a12fb18:wc3_inv_dll/wc3_hotkeys.ini"], cwd=ROOT)
        assert z22.read("wc3_inv18/wc3_hotkeys.ini") == historical_ini
        assert not any("test822" in n for n in z22.namelist())


def test_v826_resident_proxy_and_fallback_hold():
    """v8.28: x86\\version.dll tuy chon nap wc3_inv18.dll ngay khi mo game (resident, ngu yen o menu), marker 0.05 s /
    0.30 s sau khi tai save, an so mau / cooldown JASS du phong toi da 5 s trong luc cho DLL."""
    d = os.path.join(ROOT, "wc3_inv_dll")
    csrc = open(os.path.join(d, "src", "wc3_inv18_standalone.c"), encoding="utf-8").read()
    px = open(os.path.join(d, "src", "wc3_inv18_proxy.c"), encoding="utf-8").read()
    qol = open(os.path.join(CUI, "jass", "wc3qol_qol.j"), encoding="utf-8").read()
    glb = open(os.path.join(CUI, "jass", "wc3qol_globals.j"), encoding="utf-8").read()
    fn = lambda t, n: re.search(r"^function %s takes.*?^endfunction" % n, t, re.S | re.M).group(0)
    # proxy: resident mac dinh, che do marker / tat bang file, khong nap 2 lan
    assert 'SetEnvironmentVariableW(L"WC3INV18_RESIDENT", L"1")' in px and 'SetEnvironmentVariableW(L"WC3INV18_RESIDENT", NULL)' in px
    assert 'GetModuleHandleW(L"wc3_inv18.dll")' in px and "proxy_marker_mode.txt" in px and "proxy_off.txt" in px
    assert "Sleep(100);" in px and "Sleep(1000)" not in px and "LoadLibraryW(g_moddll)" in px
    # DLL resident: o menu chi doc thoi gian file marker, kich hoat theo marker, het tran -> ngu lai (khong unload)
    rl = csrc[csrc.index("static void resident_loop("):csrc.index("static DWORD WINAPI init_thread")]
    dorm = rl[rl.index("for (;;) { Sleep(100);"):rl.index("handled = m;")]
    assert "marker_mtime()" in dorm and "resolve_once" not in dorm and "scan" not in dorm
    assert rl.index("resolve_once();") > rl.index("for (;;) { Sleep(100);") and "unload_self" not in rl
    assert "match_session(ui," in rl
    it = csrc[csrc.index("static DWORD WINAPI init_thread"):csrc.index("BOOL WINAPI DllMain(")]
    assert it.index("if (g_resident) { resident_loop(); return 0; }") < it.index("resolve_once();")
    assert 'GetEnvironmentVariableW(L"WC3INV18_RESIDENT"' in csrc[csrc.index("BOOL WINAPI DllMain("):]
    assert 'LoadLibraryW(L"shell32.dll")' in csrc
    # JASS: giu so du phong
    assert "constant integer wc3qol_FB_HOLD_TICKS = 20" in glb and "boolean wc3qol_fbHold = false" in glb
    assert "call wc3qol_FbHoldStart()" in fn(qol, "wc3qol_Init") and 'call ExecuteFunc("wc3qol_FbHoldStart")' in fn(qol, "wc3sl_ResetQOL")
    tk = fn(qol, "wc3qol_FbHoldTick")
    assert "wc3qol_natCleared or wc3qol_fbTicks >= wc3qol_FB_HOLD_TICKS" in tk
    en = fn(qol, "wc3qol_FbHoldEnd")
    assert "call wc3qol_HpPick()" in en and "call wc3qol_CdDraw()" in en and "set wc3qol_fbHold = false" in en
    assert "if wc3qol_natHpOn or wc3qol_fbHold then" in fn(qol, "wc3qol_HpPick")
    assert "if wc3qol_probeT < 5 and not wc3qol_fbHold then" in fn(qol, "wc3qol_DllSync")
    code = re.sub(r"(?m)//.*$", "", qol)
    assert "BlzFrameSetLevel" not in code

def test_v829_backpack_tools_and_f5_hotkeys():
    """v8.29: Balo sap xep A-Z (do ban duoc truoc), Huy do BAT/TAT (danh dau nhieu o + Xac nhan huy), nhat do nhanh, trang phim tat F5."""
    import re as _re
    J = os.path.join(CUI, "jass")
    rd = lambda n: open(os.path.join(J, n), encoding="utf-8").read()
    bp, bg, q, qg, sl = rd("wc3bp_backpack_ui.j"), rd("wc3bp_globals.j"), rd("wc3qol_qol.j"), rd("wc3qol_globals.j"), rd("wc3sl_saveload.j")
    fn = lambda s, n: _re.search(r"^function %s takes.*?^endfunction" % n, s, _re.S | _re.M).group(0)
    oc = fn(bp, "wc3bp_OnClick")
    assert "call wc3bp_SortAll(pid)" in oc and "call wc3bp_Compact(pid)" not in oc
    sa = fn(bp, "wc3bp_SortAll")
    assert "IsItemPawnable(it)" in sa and 'ExecuteFunc("wc3bp_SrtKeys")' in sa and 'ExecuteFunc("wc3bp_SrtRun")' in sa
    assert "set wc3bp_invul[b + s] = wc3bp_srtV[t]" in sa
    assert "call RemoveItem(it)" in fn(bp, "wc3bp_DelConfirm")
    assert "call wc3bp_DelClear(pid)" in fn(bp, "wc3bp_Close") and "set wc3bp_delOn[pid] = false" in fn(bp, "wc3bp_Close")
    assert "wc3bp_DelSweep(pid)" in fn(bp, "wc3bp_Tick")
    qp = fn(bp, "wc3bp_QpFilter")
    assert "IsItemVisible(it)" in qp and "not IsItemOwned(it)" in qp
    assert "wc3bp_PickInto(h, wc3bp_qpI[i])" in fn(bp, "wc3bp_QuickPick") and "KEOQUAI_FirstHero" in fn(bp, "wc3bp_QuickPick")
    assert "constant real wc3bp_QP_RANGE = 800.0" in bg and '"-nhat"' in bp
    assert "OSKEY_F5" in q and '"-phim"' in q and 'call ExecuteFunc("wc3qol_HkBuildUI")' in sl
    assert "wc3qol_HK_FILE = \"wc3mm_hotkeys.pld\"" in qg
    ap = fn(q, "wc3qol_HkApply")
    assert "wc3qol_HkReserved(kc)" in ap and "8200000 + kc" in ap and "call wc3qol_HkSave(lp)" in ap
    rs = fn(q, "wc3qol_HkReserved")
    for vk in ("116", "118", "119", "121", "27", "13"):
        assert "vk == %s" % vk in rs, vk
    assert "BlzSendSyncData(wc3qol_HKSYNC" in fn(q, "wc3qol_HkPoll")
    assert "wc3qol_hkKey[lp * wc3qol_HK_ROWS] = 88" in fn(q, "wc3qol_HkDefaults")
    for s in (bp, q):
        assert not _re.search(r"\bBlzFrameSetLevel\s*\(", _re.sub(r"(?m)//.*$", "", s))
    c = open(os.path.join(os.path.dirname(CUI), "wc3_inv_dll", "src", "wc3_inv18_standalone.c"), encoding="utf-8").read()
    assert "8100000u" in c and "BR_ACTQ" in c and "act_active()" in c and "g_hk_tmodal" in c


def test_v830_save_load_f7_strings_balo_extstats():
    """v8.30: chuoi loc luu trong save tao lai truoc BlzFrameSetText(editbox) (crash F7 tab Item / Unit sau khi tai save),
    an lai item Balo sau khi tai save, gui lai trang thai Kho phu +chi so cho DLL sau khi tai save."""
    import re as _re
    J = os.path.join(CUI, "jass")
    rd = lambda n: open(os.path.join(J, n), encoding="utf-8").read()
    mm, bp, q, sl = rd("wc3mm_custom_ui.j"), rd("wc3bp_backpack_ui.j"), rd("wc3qol_qol.j"), rd("wc3sl_saveload.j")
    fn = lambda s, n: _re.search(r"^function %s takes.*?^endfunction" % n, s, _re.S | _re.M).group(0)
    fs = fn(mm, "wc3mm_FreshStr")
    assert 'return ""' in fs and "SubString(s, 0, n)" in fs
    st = fn(mm, "wc3mm_SetTab")
    assert "set f = wc3mm_FreshStr(wc3mm_filt[pid * 2 + tab - 2])" in st
    assert st.index("wc3mm_FreshStr") < st.index("BlzFrameSetText(wc3mm_filterEdit, f)")
    assert mm.index("function wc3mm_FreshStr") < mm.index("function wc3mm_SetTab")
    rs = fn(mm, "wc3sl_ResetMM")
    assert "set wc3mm_filt[i * 2] = wc3mm_FreshStr(wc3mm_filt[i * 2])" in rs
    assert "set wc3mm_filt[i * 2 + 1] = wc3mm_FreshStr(wc3mm_filt[i * 2 + 1])" in rs
    # moi BlzFrameSetText vao o nhap (filterEdit) chi nhan chuoi da tao lai
    assert len(_re.findall(r"BlzFrameSetText\(wc3mm_filterEdit,", mm)) == 1
    rh = fn(bp, "wc3sl_RehideBP")
    assert "bj_MAX_PLAYERS * wc3bp_SLOTS" in rh and "call wc3bp_HideItem(it)" in rh and "not IsItemOwned(it)" in rh
    assert bp.index("function wc3bp_HideItem") < bp.index("function wc3sl_RehideBP") < bp.index("function wc3bp_Get ")
    rb = fn(sl, "wc3sl_Rebuild")
    assert 'call ExecuteFunc("wc3sl_RehideBP")' in rb
    os_ = fn(mm, "wc3mm_InvOnSync")
    assert 'elseif d == "ext" then' in os_ and "UnitItemInSlot(null, -18023)" in os_ and "UnitItemInSlot(null, -18022)" in os_
    assert os_.index('d == "ext"') < os_.index("elseif wc3mm_invSyncOk[pid] then")
    ds = fn(q, "wc3qol_DllSync")
    assert 'if wc3mm_loadCount > 0 then\n            call BlzSendSyncData(wc3mm_INV_SYNC, "ext")' in ds
    for s in (mm, bp, q, sl):
        assert not _re.search(r"\bBlzFrameSetLevel\s*\(", _re.sub(r"(?m)//.*$", "", s))


def test_v831_campaign_carry_balo_extra_slots():
    """v8.31: StoreUnitBJ / RestoreUnitLocFacingAngleBJ (patch trong build_v831.py) luu / tao lai Balo + 8 o kho phu qua chapter
    trong cung gamecache cua map; doc khong xoa du lieu; Balo 1 lan / nguoi choi / tran; kho phu 1 lan / ban ghi."""
    import re as _re
    J = os.path.join(CUI, "jass")
    rd = lambda n: open(os.path.join(J, n), encoding="utf-8").read()
    bp, g = rd("wc3bp_backpack_ui.j"), rd("wc3bp_globals.j")
    fn = lambda s, n: _re.search(r"^function %s takes.*?^endfunction" % n, s, _re.S | _re.M).group(0)
    st = fn(bp, "wc3bp_CcStore")
    assert 'StoreInteger(gc, mx, key + "#v", 1)' in st and 'StoreInteger(gc, mx, key + "#p", pid)' in st
    assert "UnitItemInSlot(u, 6 + k)" in st and 'StoreInteger(gc, bm, key + "#n", n)' in st
    assert "wc3bp_invul[pid * wc3bp_SLOTS + s]" in st and "set wc3bp_ccBpDone[pid] = true" not in st
    # review H1: Balo luu theo tung ban ghi hero + the he; H2: mon dang cho trong hang doi cung duoc luu
    assert 'call wc3bp_CcPut(gc, bm, key + "#" + I2S(n), it' in st and 'call wc3bp_CcPutQ(gc, bm, key + "#" + I2S(n), i)' in st
    assert 'StoreInteger(gc, mx, key + "#g", wc3bp_ccGen)' in st
    rs = fn(bp, "wc3bp_CcRestore")
    assert "not wc3bp_ccBpDone[pid]" in rs and 'LoadBoolean(wc3mm_ht, StringHash("wc3bp#ccD"), h)' in rs
    assert 'GetStoredInteger(gc, mx, key + "#g") != wc3bp_ccGen' in rs and 'call wc3bp_CcEnq(gc, bm, b' in rs
    assert "wc3bp_ccTicks = 0" not in rs
    assert "wc3bp_CcUser(pid)" in rs
    # doc khong xoa du lieu cua cache (choi lai / restart chapter)
    code = _re.sub(r"(?m)//.*$", "", bp)
    assert not _re.search(r"\bFlush(Stored\w*|GameCache)\s*\(", code)
    tr = fn(bp, "wc3bp_CcTry")
    assert "UnitAddItemToSlotById(u, wc3bp_ccQt[i], s)" in tr and "call wc3bp_CcToBP(pid, it, -1, invul)" in tr
    assert "wc3bp_CC_WAIT" in tr and "GetUnitTypeId(src) != 0" in tr
    # mon cu duoi dat chi bi xoa khi dung la mon cu va khong nam trong Balo; DLL da nhan mon thi khong tao ban sao
    assert "wc3bp_CcInBP(old)" in tr and "wc3bp_CcSameOld(i, old)" in tr and "IsItemVisible(old)" in tr
    assert tr.index("wc3bp_CC_WAIT then") < tr.index("call RemoveItem(old)")
    assert "wc3bp_FreeExt(u)" in tr
    assert 'call ExecuteFunc("wc3bp_CcPre")' in b if (b := open(os.path.join(os.path.dirname(J), "..", "wc3_inv_dll", "checks", "build_v831.py"), encoding="utf-8").read()) else False
    nw = fn(bp, "wc3bp_CcNew")
    assert "SetItemCharges(it, wc3bp_ccQc[i])" in nw and "return null" in nw
    assert bp.index("function wc3bp_CcPut") < bp.index("function wc3bp_CcStore") < bp.index("function wc3bp_CcRestore") < bp.index("function wc3bp_Init ")
    for name in ("wc3bp_ccCache", "wc3bp_ccMk", "wc3bp_ccKey", "wc3bp_ccUnit", "wc3bp_ccBpDone", "wc3bp_CC_QMAX", "wc3bp_ccTmr"):
        assert name in g
    assert g.index("wc3bp_ccCache") < g.index("// ===== end wc3bp =====")
    b = open(os.path.join(os.path.dirname(J), "..", "wc3_inv_dll", "checks", "build_v831.py"), encoding="utf-8").read()
    assert 'call ExecuteFunc("wc3bp_CcStore")' in b and 'call ExecuteFunc("wc3bp_CcRestore")' in b
    assert "def patch_campaign" in b and 'BASE = V7 / "WC3_Inv18_x86_v8.30.zip"' in b
    assert not _re.search(r"\bBlzFrameSetLevel\s*\(", code)


def test_v840_unit_vault_campaign_carry_over():
    """v8.40: Kho Unit di cung ban ghi hero qua chapter (wc3uv_CcStore / wc3uv_CcRestore goi tu wc3bp_CcStore / wc3bp_CcRestore)."""
    from pathlib import Path
    j = Path(__file__).resolve().parents[1] / "modmenu_custom_ui" / "jass"
    uv = (j / "wc3uv_unit_vault.j").read_text(encoding="utf-8")
    bp = (j / "wc3bp_backpack_ui.j").read_text(encoding="utf-8")
    g = (j / "wc3uv_globals.j").read_text(encoding="utf-8")
    assert "boolean array wc3uv_ccDone" in g
    for fn in ("wc3uv_CcStore", "wc3uv_CcRestore"):
        assert "function %s takes nothing returns nothing" % fn in uv
        assert 'call ExecuteFunc("%s")' % fn in bp
    st = uv[uv.index("function wc3uv_CcStore"):uv.index("function wc3uv_CcRestore")]
    rs = uv[uv.index("function wc3uv_CcRestore"):]
    assert '"wc3mm#u#" + wc3bp_ccMk' in st and 'key + "#n", n)' in st
    for f in ('"#t"', '"#s"', '"#h"', '"#m"', '"#v"', '"#nm"', '"#c"'):
        assert f in st and f in rs
    # generation guard + once per player, recreated units hidden / paused / invulnerable like a manual store
    assert "GetStoredInteger(gc, mx, key + \"#g\") == wc3bp_ccGen" in rs and "set wc3uv_ccDone[pid] = true" in rs
    for need in ("call ShowUnit(v, false)", "call PauseUnit(v, true)", "call SetUnitInvulnerable(v, true)", "wc3uv_KEY_STORED, true)"):
        assert need in rs
    # items the recreated unit cannot hold (no inventory in this chapter) go to the Balo instead of being lost
    assert "call wc3bp_CcToBP(pid, it, -1, false)" in rs
    # hook order: vault stored after the hero / Balo record, restored before the item queue timer starts
    cs = bp[bp.index("function wc3bp_CcStore"):bp.index("function wc3bp_CcEnq")]
    assert cs.index('call StoreInteger(gc, bm, key + "#n", n)') < cs.index('call ExecuteFunc("wc3uv_CcStore")')
    cr = bp[bp.index("function wc3bp_CcRestore"):bp.index("function wc3bp_Init")]
    assert cr.index('call ExecuteFunc("wc3uv_CcRestore")') < cr.index("if wc3bp_ccQn > q0 then")


def test_v841_store_selected_hotkey():
    """v8.41: dong F5 thu 9 "Cat unit vao Kho" -> chuc nang DLL 9 -> wc3uv_StoreMany(pid, 0) qua BlzSendSyncData."""
    from pathlib import Path
    import re
    root = Path(__file__).resolve().parents[1]
    j = root / "modmenu_custom_ui" / "jass"
    q = (j / "wc3qol_qol.j").read_text(encoding="utf-8")
    g = (j / "wc3qol_globals.j").read_text(encoding="utf-8")
    uv = (j / "wc3uv_unit_vault.j").read_text(encoding="utf-8")
    c = (root / "wc3_inv_dll" / "src" / "wc3_inv18_standalone.c").read_text(encoding="utf-8", errors="replace")
    assert "constant integer wc3qol_HK_ROWS = 9" in g and "constant integer wc3qol_HK_N = 8" in g
    assert "wc3qol_HK_N" not in q
    assert 'set wc3qol_hkName[8] = "Cất unit vào Kho"' in q
    assert "call wc3qol_DllCall(8000000 + wc3qol_HkDllA(a) * 4096 + wc3qol_hkKey[lp * wc3qol_HK_ROWS + a])" in q
    sync = q[q.index("function wc3qol_HkOnSync"):q.index("function wc3qol_HkPoll")]
    assert "elseif a == 9 then" in sync and "call wc3uv_StoreMany(pid, 0)" in sync
    assert sync.index("if wc3qol_hkOpen[pid] then") < sync.index("elseif a == 9 then")
    assert "if v >= 0 and v <= 9 then" in q and "call BlzSendSyncData(wc3qol_HKSYNC, I2S(v))" in q
    assert re.search(r"#define ACT_N 10\b", c) and "act_push(8)" in c
    sm = uv[uv.index("function wc3uv_StoreMany"):]
    sm = sm[:sm.index("endfunction")]
    for w in ('"Hero"', '"công trình"', '"không phải của bạn"', '"đã chết"', 'kho đầy|r"', '" Bỏ qua "'):
        assert w in sm
    assert "function wc3uv_SkipWhy takes player p, unit u returns integer" in uv

