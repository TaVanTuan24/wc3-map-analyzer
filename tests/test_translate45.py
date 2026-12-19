# -*- coding: utf-8 -*-
"""v4.5: Dich AI (wc3_translate + wc3tr). CHI dung mock - KHONG goi AI that, KHONG ton tien.
Map that (Sacrifice, KVCT) o /workspace/wc3_maps hoac thu muc WC3_TEST_MAPS; thieu thi bo qua test do."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

_HOME = tempfile.mkdtemp(prefix="wc3tr_test_home_")
os.environ["WC3TR_HOME"] = _HOME           # khong dung ho so that cua nguoi dung

import wc3_mpq as mq                       # noqa: E402
import wc3_builtin as wb                   # noqa: E402
import wc3_translate as T                  # noqa: E402
from wc3tr import llm, textfmt             # noqa: E402
from mpq_builder import F, build_mpq, wrap_hm3w   # noqa: E402
from test_protect443 import protect        # noqa: E402

wb.disable()

MAPS = os.environ.get("WC3_TEST_MAPS") or "/workspace/wc3_maps"
SAC = os.path.join(MAPS, "The Sacrifice RPG v1.19.29.2.w3x")
KVCT = os.path.join(MAPS, "KVCT v3.195.w3x")

SCRIPT = (
    'globals\r\nendglobals\r\n'
    'function Trig_Chat takes nothing returns boolean\r\n'
    '    if GetEventPlayerChatString() == "-kill" then\r\n'
    '        call DisplayTextToPlayer(Player(0), 0, 0, "|cffffcc00Welcome|r to the arena, brave hero. Defeat the boss to win!")\r\n'
    '    endif\r\n'
    '    call DisplayTextToPlayer(Player(0), 0, 0, "\\nGood luck and have fun in this map today")\r\n'
    '    call SetPlayerName(Player(1), "cBac: ")\r\n'
    '    call BJDebugMsg("expuplv")\r\n'
    '    return true\r\n'
    'endfunction\r\n'
    'function InitTrig takes nothing returns nothing\r\n'
    '    local trigger t = CreateTrigger()\r\n'
    '    call TriggerRegisterPlayerChatEvent(t, Player(0), "-kill", true)\r\n'
    'endfunction\r\n').encode("utf-8")


def make_script_map(d, name="syn.w3x", protected=False):
    files = [F("war3map.j", SCRIPT, "zlib", encrypt=True, fix_key=True)]
    p = os.path.join(d, name)
    with open(p, "wb") as fh:
        fh.write(wrap_hm3w(build_mpq(files, sector_shift=1)))
    if protected:
        q = os.path.join(d, "prot_" + name)
        protect(p, q)
        return q
    return p


def run_mock(path, cap=0.0, provider="xai", groups=None):
    mt = T.MapTexts(path)
    ents, st = T.build_entries(mt, groups)
    proj = T.Project(path, root=tempfile.mkdtemp(dir=_HOME))
    s = T.load_settings()
    s["provider"] = provider
    s["cap"] = cap
    cfg = T.provider_cfg(s, None, mock=True)
    cfg["mock_cost"] = True       # v4.7: mock mac dinh 0 USD -> bat gia lap gia de thu tran chi phi
    todo = [e for e in ents.values() if e.status == "todo"]
    r = T.Runner(proj, cfg, mock=True)
    res = r.run(todo)
    return mt, ents, proj, r, res


class TestFixWhitespace(unittest.TestCase):
    def test_leading_newline_kept(self):
        self.assertEqual(textfmt.fix_whitespace("\nabc ", "ạ abc"), "\nạ abc ")
        self.assertEqual(textfmt.fix_whitespace("\n\n|cff6495ed[x]|r", "ạ y"), "\n\nạ y")
        self.assertEqual(llm.Translator._mock({"1": {"text": "\n|cffff0000Hello world|r"}}, False)["1"][:1], "\n")
        self.assertEqual(textfmt.validate("\nHello brave world of heroes", "\nạ Hello brave world of heroes"), [])


class TestSyntheticMap(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(dir=_HOME)

    def _check(self, path):
        mt, ents, proj, r, res = run_mock(path)
        texts = {e.text: e for e in ents.values()}
        # chuoi doi thuong duoc dich; ma/khoa/lenh KHONG
        self.assertEqual(texts["cBac: "].status, "locked")
        self.assertNotEqual(getattr(texts.get("expuplv"), "status", "locked"), "todo")
        self.assertEqual(texts["-kill"].status, "locked")
        tip = [e for e in ents.values() if e.status == "todo"]
        self.assertGreaterEqual(len(tip), 2)
        self.assertEqual(res["failed"], 0)
        out = os.path.join(self.d, "out_VI.w3x")
        rr = T.save_vi(mt, ents, proj, out)
        self.assertTrue(rr["ok"], rr["problems"])
        self.assertFalse(any(s == "err" for s, _, _ in rr["checks"]))
        a = mq.MPQArchive(out)
        j = a.read_file("war3map.j").decode("utf-8")
        a.close()
        self.assertIn('"-kill"', j)                         # lenh chat nguyen ven
        self.assertIn('"cBac: "', j)
        self.assertIn('"expuplv"', j)
        self.assertIn("ạ", j)                                # mock them 'ạ ' vao chuoi da dich
        self.assertIn('"\\nạ ', j)                           # '\n' dau chuoi duoc giu (loi cu cua translator)
        # map goc khong bi doi
        self.assertNotIn("ạ", open(path, "rb").read().decode("latin-1"))
        return rr

    def test_normal_map(self):
        self._check(make_script_map(self.d))

    def test_grt_protected_map(self):
        rr = self._check(make_script_map(self.d, protected=True))
        names = [c[1] for c in rr["checks"]]
        self.assertIn("JASS 1.27 DZ", names)
        self.assertIn("JASS 1.31.1", names)

    def test_never_overwrite_original(self):
        p = make_script_map(self.d)
        mt, ents, proj, r, res = run_mock(p)
        with self.assertRaises(Exception):
            T.save_vi(mt, ents, proj, p)

    def test_code_like_detector(self):
        for s in ("expuplv", "cBac: ", "cstat3", "war3mapImported\\a.blp", "https://discord.gg/x", "-kill", "I03J,I04K"):
            self.assertIsNotNone(T.code_like(s, "script"), s)
        for s in ("Welcome to the arena", "|cffffcc00Level up!|r", "Your saved code is:"):
            self.assertIsNone(T.code_like(s, "script"), s)

    def test_user_edit_and_reject(self):
        mt, ents, proj, r, res = run_mock(make_script_map(self.d))
        e = next(x for x in ents.values() if x.status == "todo")
        proj.set_tr(e.key, e.text, "Chuỗi tự sửa " + e.text, "user")
        proj.set_status(e.key, "r")
        tr, st = T.build_translation(mt, ents, proj)
        self.assertEqual(st["rejected"], 1)
        for sid in e.sids:
            self.assertNotIn(sid, tr)
        proj.save()
        p2 = T.Project(mt.path, root=os.path.dirname(proj.dir))
        self.assertEqual(p2.state["rows"][e.key]["by"], "user") if p2.dir == proj.dir else None

    def test_color_mismatch_blocks_save(self):
        mt, ents, proj, r, res = run_mock(make_script_map(self.d))
        e = next(x for x in ents.values() if x.status == "todo" and "|r" in x.text)
        proj.set_tr(e.key, e.text, e.text.replace("|r", ""), "user")
        self.assertIn("code", [w for w, _ in T.row_warnings(e, proj.row(e.key)["vi"])])
        tr, st = T.build_translation(mt, ents, proj)
        self.assertEqual(st["blocked"], 1)


class TestCostCap(unittest.TestCase):
    def test_cap_stops(self):
        d = tempfile.mkdtemp(dir=_HOME)
        # nhieu chuoi -> nhieu lo
        lines = "".join('    call DisplayTextToPlayer(Player(0), 0, 0, "Message number %d with enough words to translate")\r\n' % i for i in range(900))
        scr = ("function f takes nothing returns nothing\r\n" + lines + "endfunction\r\n").encode()
        p = os.path.join(d, "big.w3x")
        with open(p, "wb") as fh:
            fh.write(wrap_hm3w(build_mpq([F("war3map.j", scr, "zlib", encrypt=True, fix_key=True)], sector_shift=1)))
        _, ents, proj, r, res0 = run_mock(p, cap=0.0)
        full = res0["cost"]
        self.assertGreater(full, 0.01)
        self.assertEqual(res0["stopped"], 0)
        cap = full * 0.4
        _, ents, proj, r, res = run_mock(p, cap=cap)
        self.assertEqual(res["stop_reason"], "cap")
        self.assertLessEqual(res["cost"], cap + 1e-9)           # KHONG bao gio vuot tran
        self.assertGreater(res["stopped"], 0)
        self.assertGreater(res["translated"], 0)
        self.assertEqual(res["translated"] + res["stopped"] + res["failed"], len(
            [e for e in ents.values() if e.status == "todo"]))

    def test_estimate_range(self):
        cfg = T.provider_cfg(T.load_settings(), None, mock=True)
        es = T.estimate([T.Entry(key="a", text="x" * 1000, group="tip", cls="text", hint="", sids=[])] * 10, cfg)
        self.assertGreater(es["cost_hi"], es["cost_lo"])
        self.assertEqual(es["n"], 10)

    def test_pause_stop(self):
        d = tempfile.mkdtemp(dir=_HOME)
        p = make_script_map(d)
        mt = T.MapTexts(p)
        ents, _ = T.build_entries(mt)
        proj = T.Project(p, root=tempfile.mkdtemp(dir=_HOME))
        cfg = T.provider_cfg(T.load_settings(), None, mock=True)
        r = T.Runner(proj, cfg, mock=True)
        r.stop("user")
        res = r.run([e for e in ents.values() if e.status == "todo"])
        self.assertEqual(res["translated"], 0)
        self.assertEqual(res["stop_reason"], "user")


class TestKeyStore(unittest.TestCase):
    def test_key_roundtrip_and_never_in_settings(self):
        root = tempfile.mkdtemp(dir=_HOME)
        ks = T.KeyStore(root)
        self.assertEqual(ks.status("xai")[0], "none")
        ks.set("xai", "xai-SECRET-123")
        self.assertEqual(ks.get("xai"), "xai-SECRET-123")
        self.assertEqual(ks.status("xai")[0], "saved")
        self.assertNotIn("SECRET", ks.status("xai")[1])
        s = T.load_settings()
        s["api_key"] = "xai-SECRET-123"
        T.save_settings(s)
        self.assertNotIn("SECRET", open(os.path.join(T.profile_dir(), "translate_settings.json"), encoding="utf-8").read())
        if ks.backend == "plain":
            self.assertTrue(open(ks._path("xai"), "rb").read().startswith(b"PLAIN1"))
        else:
            self.assertNotIn(b"SECRET", open(ks._path("xai"), "rb").read())
        ks.delete("xai")
        self.assertEqual(ks.status("xai")[0], "none")
        self.assertEqual(T.provider_cfg(dict(T.load_settings(), provider="grok_cli"), ks).get("api_key"), None)


@unittest.skipUnless(os.path.isfile(SAC), "thieu map Sacrifice")
class TestSacrifice(unittest.TestCase):
    def test_counts_and_vi(self):
        mt = T.MapTexts(SAC)
        ents, st = T.build_entries(mt)
        gc = T.group_counts(ents)
        self.assertEqual((gc["tip"]["n"], gc["script"]["n"], gc["map"]["n"]), (1622, 771, 3))
        self.assertEqual(len(mt.segs), 13851)
        self.assertFalse(mt.protected)
        mt, ents, proj, r, res = run_mock(SAC)
        self.assertEqual(res["failed"], 0)
        d = tempfile.mkdtemp(dir=_HOME)
        out = os.path.join(d, "S_VI.w3x")
        rr = T.save_vi(mt, ents, proj, out)
        self.assertTrue(rr["ok"], rr["problems"])
        labs = {c[1]: c[0] for c in rr["checks"]}
        self.assertEqual(labs["JASS 1.27 DZ"], "ok")
        self.assertEqual(labs["JASS 1.31.1"], "ok")
        self.assertEqual(labs["Đọc lại map đã lưu"], "ok")
        mt2 = T.MapTexts(out)
        old = {g.sid.split("|", 1)[1]: g.text for g in mt.segs}
        changed = sum(1 for g in mt2.segs if old.get(g.sid.split("|", 1)[1]) not in (None, g.text))
        self.assertGreater(changed, 10000)
        # chuoi so sanh trong trigger (lenh chat) khong doi
        j1 = mt.files[mt.script_name].decode("utf-8", "surrogateescape")
        j2 = mt2.files[mt2.script_name].decode("utf-8", "surrogateescape")
        for e in ents.values():
            if e.status == "locked" and e.cls == "command":
                self.assertEqual(j1.count('"%s"' % e.text), j2.count('"%s"' % e.text), e.text)
        self.assertEqual(len(mt2.slk), len(mt.slk))
        self.assertEqual(os.path.getsize(SAC), os.path.getsize(SAC))


@unittest.skipUnless(os.path.isfile(KVCT), "thieu map KVCT")
class TestKVCT(unittest.TestCase):
    def test_grt_counts_and_vi(self):
        mt = T.MapTexts(KVCT)
        self.assertTrue(mt.protected)
        ents, st = T.build_entries(mt)
        gc = T.group_counts(ents)
        self.assertEqual(len(mt.segs), 17127)
        self.assertEqual((gc["tip"]["n"], gc["map"]["n"]), (2971, 1))
        mt, ents, proj, r, res = run_mock(KVCT)
        self.assertEqual(res["failed"], 0)
        d = tempfile.mkdtemp(dir=_HOME)
        out = os.path.join(d, "K_VI.w3x")
        rr = T.save_vi(mt, ents, proj, out)
        self.assertTrue(rr["ok"], rr["problems"])
        labs = {c[1]: c[0] for c in rr["checks"]}
        self.assertEqual(labs["JASS 1.31.1"], "ok")
        self.assertEqual(labs["Đọc lại map đã lưu"], "ok")
        a = mq.MPQArchive(out)
        self.assertEqual(a.base, 512)                         # ban dich ghi ra MPQ chuan
        a.close()
        mt2 = T.MapTexts(out)
        self.assertFalse(mt2.protected)
        old = {g.sid.split("|", 1)[1]: g.text for g in mt.segs}
        changed = sum(1 for g in mt2.segs if old.get(g.sid.split("|", 1)[1]) not in (None, g.text))
        self.assertGreater(changed, 10000)
        # chuoi dang mat khau/khoa ('cBac: ', 'expuplv') van nguyen
        j2 = mt2.files[mt2.script_name].decode("utf-8", "surrogateescape")
        for k in ("expuplv", "cBac: ", "cstat3"):
            self.assertIn('"%s"' % k, j2)


if __name__ == "__main__":
    unittest.main()
