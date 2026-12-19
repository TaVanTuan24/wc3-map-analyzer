import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("WC3TR_HOME", tempfile.mkdtemp())

import wc3_translate as T   # noqa: E402

LONG_SRC = "暴击率满100%，溢出不会获得其他增益\n" * 12
LONG_VI = ("Tỷ lệ chí mạng đủ 100%, phần vượt không nhận thêm bất kỳ lợi ích khác nào cả\n" * 12)
SHORT_VI = "Chí mạng tối đa 100%, phần dư vô ích\n" * 12


class FakeClient:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def chat(self, messages):
        self.calls.append(messages)
        return self.replies.pop(0) if self.replies else "{}"


def _setup():
    proj = T.Project(os.path.join(tempfile.mkdtemp(), "m.w3x"), root=tempfile.mkdtemp())
    e_long = T.Entry(key="j1", text=LONG_SRC, group="script", cls="text", hint="", sids=["war3map.j|j:10"])
    e_tip = T.Entry(key="t1", text=LONG_SRC, group="tip", cls="text", hint="", sids=["Units\\ItemStrings.txt|ini:1:0"])
    e_ok = T.Entry(key="j2", text="你好", group="script", cls="text", hint="", sids=["war3map.j|j:11"])
    proj.set_tr("j1", LONG_SRC, LONG_VI)
    proj.set_tr("t1", LONG_SRC, LONG_VI)
    proj.set_tr("j2", "你好", "Xin chào")
    return proj, {e.key: e for e in (e_long, e_tip, e_ok)}


class TestJassLimit415(unittest.TestCase):
    def test_detect_only_script_over_limit(self):
        proj, ents = _setup()
        self.assertGreater(T._jass_bytes(LONG_VI), T.JASS_LIT_MAX)
        self.assertEqual([e.key for e, _, _ in T.overlong_entries(ents, proj)], ["j1"])

    def test_shortened_by_ai(self):
        proj, ents = _setup()
        c = FakeClient([json.dumps({"s0": SHORT_VI}, ensure_ascii=False)])
        st = T.fit_jass_limit(ents, proj, client=c)
        self.assertEqual((st["over"], st["shortened"], st["reverted"], st["requests"]), (1, 1, 0, 1))
        self.assertEqual(proj.row("j1")["vi"], SHORT_VI)
        self.assertNotEqual(proj.row("j1").get("st"), "r")
        self.assertIn("max_bytes", c.calls[0][1]["content"])
        self.assertEqual(T.overlong_entries(ents, proj), [])
        self.assertEqual(proj.row("t1")["vi"], LONG_VI)          # mo ta (khong phai script) khong bi dung

    def test_retry_then_fallback_to_original(self):
        proj, ents = _setup()
        bad_code = "|cffff0000" + SHORT_VI                     # them ma mau -> sai ma
        c = FakeClient([json.dumps({"s0": LONG_VI}, ensure_ascii=False), json.dumps({"s0": bad_code}, ensure_ascii=False)])
        st = T.fit_jass_limit(ents, proj, client=c, rounds=2)
        self.assertEqual((st["shortened"], st["reverted"], st["requests"]), (0, 1, 2))
        self.assertEqual(proj.row("j1")["st"], "r")
        view = {v["e"].key: v for v in T.review_view(ents, proj)}
        self.assertEqual(view["j1"]["st"], "r")                 # bi bo -> luu giu chuoi goc

    def test_second_round_succeeds_with_tighter_budget(self):
        proj, ents = _setup()
        c = FakeClient(["not json at all", json.dumps({"s0": SHORT_VI}, ensure_ascii=False)])
        st = T.fit_jass_limit(ents, proj, client=c, rounds=2)
        self.assertEqual((st["shortened"], st["reverted"], st["requests"]), (1, 0, 2))
        b1 = json.loads(c.calls[0][1]["content"].split("\n", 1)[1])["s0"]["max_bytes"]
        b2 = json.loads(c.calls[1][1]["content"].split("\n", 1)[1])["s0"]["max_bytes"]
        self.assertLess(b2, b1)
        self.assertLessEqual(b1, T.JASS_LIT_MAX)

    def test_no_client_reverts(self):
        proj, ents = _setup()
        st = T.fit_jass_limit(ents, proj, mock=True)
        self.assertEqual((st["shortened"], st["reverted"]), (0, 1))
        self.assertEqual(proj.row("j1")["st"], "r")

    def test_nothing_over_limit_no_request(self):
        proj, ents = _setup()
        proj.set_tr("j1", LONG_SRC, SHORT_VI)
        c = FakeClient([])
        st = T.fit_jass_limit(ents, proj, client=c)
        self.assertEqual((st["over"], st["requests"]), (0, 0))
        self.assertEqual(c.calls, [])

    def test_runner_reports_and_reverts_in_mock(self):
        proj, ents = _setup()
        proj.set_tr("j1", LONG_SRC, LONG_VI)
        cfg = T.provider_cfg(dict(T.load_settings(), provider="grok_cli"), None, mock=True)
        cfg["cost_cap"] = 0
        r = T.Runner(proj, cfg, mock=True)
        res = r.run([])                                         # khong co gi de dich, van kiem tra 1023
        self.assertEqual(res["jass_limit"]["over"], 0)          # todo rong -> chi xet cac muc cua lan chay
        res = r.run(list(ents.values()))
        self.assertIn("jass_limit", res)
        self.assertFalse(T.overlong_entries(ents, proj))


if __name__ == "__main__":
    unittest.main()
