# -*- coding: utf-8 -*-
"""v4.23: quet AI ghep do ra 0 cong thuc phai co ly do ro rang (khong im lang)."""
import os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import wc3_craft_ai as A
from wc3tr import llm


class _Req(dict):
    pass


class FakeClient:
    def __init__(self, replies, finish=None, exc=None):
        self.replies = list(replies); self.last_finish = finish; self.exc = exc
        self.switched = False; self.fallback = None; self.switch_reason = None; self.model = "m"; self.active_cfg = {}
    def chat(self, msgs):
        if self.exc: raise self.exc
        return self.replies.pop(0)
    def label(self): return "Fake · m"


class FakeDB:
    items = {}; recipes = []; map_name = "x"
    def name(self, i): return i


def _scan(client):
    sc = A.Scanner(FakeDB(), dict(provider="custom", model="m", price_in=0, price_out=0), None, mock=False)
    sc.client = client
    reqs = [dict(idx=k, text="t%d" % k, chunks=[], helpers={}, names={}, chars=10, n_grants=1) for k in range(3)]
    return sc.run(reqs)


class ZeroReason(unittest.TestCase):
    def test_http_error_fatal(self):
        s = _scan(FakeClient([], exc=llm.ApiError("HTTP 400 from x: bad arg", fatal=True, kind="bad")))
        r = A.zero_reason(s)
        self.assertIn("HTTP 400", r); self.assertIn("dừng", r)

    def test_empty_reply(self):
        s = _scan(FakeClient(["", "", ""], finish="length"))
        self.assertIn("rỗng", A.zero_reason(s)); self.assertEqual(len(s["errors"]), 3)

    def test_truncated(self):
        s = _scan(FakeClient(['{"recipes": [{"result"'] * 3, finish="length"))
        self.assertIn("max_tokens", A.zero_reason(s))

    def test_bad_json(self):
        s = _scan(FakeClient(["xin chao"] * 3, finish="stop"))
        self.assertIn("không đúng JSON", A.zero_reason(s))

    def test_empty_recipes(self):
        s = _scan(FakeClient(['{"recipes": []}'] * 3, finish="stop"))
        self.assertEqual(s["empty"], 3); self.assertIn("không thấy công thức", A.zero_reason(s))

    def test_cap_and_none(self):
        self.assertIn("trần chi phí", A.zero_reason(dict(recipes=0, total=5, done=1, stop="cap", errors=[])))
        self.assertIsNone(A.zero_reason(dict(recipes=3, total=5, done=5)))
        self.assertIn("Không có đoạn", A.zero_reason(dict(recipes=0, total=0, done=0)))


if __name__ == "__main__":
    unittest.main()
