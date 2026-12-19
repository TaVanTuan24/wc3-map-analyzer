# -*- coding: utf-8 -*-
"""v4.23: ket qua Quet AI nhung san trong map (wc3rpg\\craft_ai.json) - nap khi chua co craft_recipes.json."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
os.environ.setdefault("WC3TR_HOME", tempfile.mkdtemp(prefix="wc3emb_home_"))

import wc3_mpq as mq              # noqa: E402
import wc3_craft as C             # noqa: E402
import wc3_craft_embed as E       # noqa: E402
from mpq_builder import F, build_mpq, wrap_hm3w   # noqa: E402
from test_craft46 import SCRIPT, ITEMS, _Res      # noqa: E402


def _scan(db):
    b = db.recipes_for("I003")[0]
    ai_only = dict(result="I004", result_name="X", qty=1, key="ai:abc", cat="ai", origin="ai", conf="high",
                   ingredients=[dict(id="I001", name="Ogre Axe", qty=1, role="ingredient"),
                                dict(id="I003", name="Rage Plate", qty=1, role="ingredient")])
    conflict = dict(ai_only, key="ai:conf", result="I003")
    return dict(summ=dict(active_model="Grok CLI · test"), rows=[
        dict(status="CONFIRMED", accept=True, result="I003", backend=b, ai=dict(b, key="ai:x")),
        dict(status="AI_ONLY", accept=True, result="I004", ai=ai_only, backend=None),
        dict(status="AI_ONLY", accept=False, result="I005", ai=dict(ai_only, key="ai:no", result="I005"), backend=None),
        dict(status="CONFLICT", accept=False, result="I003", ai=conflict, backend=b),
        dict(status="REJECT", accept=False, result="I009", ai=None, backend=None),
        dict(status="MISSING", accept=False, result="I008", ai=None, backend=b)])


class TestEmbed(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="emb_")
        self.src = os.path.join(self.tmp, "m.w3x")
        files = [F("war3map.j", SCRIPT.encode()), F("war3map.w3i", b"\x19\0\0\0" + b"x" * 60),
                 F("(listfile)", b"war3map.j\r\nwar3map.w3i\r\n")]
        open(self.src, "wb").write(wrap_hm3w(build_mpq(files)))
        self.res = _Res(SCRIPT, items=ITEMS, out=None)
        self.res.map_path = self.src
        self.db0 = C.build(self.res, None)
        self.payload = E.payload_from_scan(_scan(self.db0), model="Grok CLI · test", scan_date="2026-12-11 15:00",
                                           tool_version="4.23", map_title="m")
        self.out = os.path.join(self.tmp, "m_emb.w3x")
        E.embed_into_map(self.src, self.out, self.payload, known_names=["war3map.j", "war3map.w3i"])

    def test_payload_counts(self):
        c = self.payload["counts"]
        self.assertEqual((c["ai_confirmed"], c["confirmed"], c["ai_only"], c["conflict_not_applied"]), (2, 1, 1, 1))
        self.assertEqual(self.payload["format"], E.FORMAT)
        self.assertEqual(self.payload["model"], "Grok CLI · test")
        self.assertEqual([r["key"] for r in self.payload["ai"]], ["ai:abc"])      # accept=False bo qua
        b = self.db0.recipes_for("I003")[0]
        self.assertIn(b["key"], self.payload["confirmed"])
        self.assertIn("sig:" + C.recipe_sig(b), self.payload["confirmed"])

    def test_mpq_roundtrip(self):
        a = mq.MPQArchive(self.out)
        try:
            self.assertEqual(a.read_file("war3map.j"), SCRIPT.encode())
            self.assertIn(E.EMBED_NAME, a.read_file("(listfile)").decode())
            self.assertEqual(len(a.blocks), len(mq.MPQArchive(self.src).blocks) + 1)
        finally:
            a.close()
        self.assertEqual(open(self.out, "rb").read(4), b"HM3W")
        self.assertEqual(E.read_embedded(self.out), json.loads(E.dumps(self.payload)))
        self.assertIsNone(E.read_embedded(self.src))
        # nhung lai lan 2 -> thay file cu, khong them block
        out2 = os.path.join(self.tmp, "m_emb2.w3x")
        E.embed_into_map(self.out, out2, self.payload, known_names=["war3map.j"])
        self.assertEqual(len(mq.MPQArchive(out2).blocks), len(mq.MPQArchive(self.out).blocks))

    def test_build_loads_embedded(self):
        self.res.map_path = self.out
        logs = []
        db = C.build(self.res, None, log=logs.append)
        self.assertTrue(db.embedded_ai)
        self.assertEqual(db.embedded_ai["model"], "Grok CLI · test")
        r = db.recipes_for("I003")[0]
        self.assertTrue(r.get("ai_confirmed"))
        self.assertIn(E.NOTE, r["note"])
        self.assertTrue(any(x["origin"] == "ai" for x in db.recipes_for("I004")))
        self.assertEqual(db.recipes_for("I005"), [])
        self.assertTrue(any(E.NOTE in m for m in logs))

    def test_local_manual_wins(self):
        self.res.map_path = self.out
        od = tempfile.mkdtemp(prefix="emb_out_")
        json.dump(dict(version=1, recipes=[], hidden=[], ai=[], confirmed={}), open(os.path.join(od, C.MANUAL_FILE), "w"))
        db = C.build(self.res, od)
        self.assertIsNone(db.embedded_ai)
        self.assertFalse(db.recipes_for("I003")[0].get("ai_confirmed"))
        # chua co file -> nap nhung san; luu (sua tay) -> file local chua luon ket qua AI
        od2 = tempfile.mkdtemp(prefix="emb_out2_")
        db2 = C.build(self.res, od2)
        self.assertTrue(db2.embedded_ai)
        db2.save_manual()
        db3 = C.build(self.res, od2)
        self.assertIsNone(db3.embedded_ai)
        self.assertTrue(db3.recipes_for("I003")[0].get("ai_confirmed"))

    def test_fallback_unmatched_backend(self):
        p = json.loads(E.dumps(self.payload))
        b = dict(p["confirmed_recipes"][0], key="backend:Other:1:I007", result="I007")
        p["confirmed_recipes"] = [b]
        p["confirmed"] = {b["key"]: dict(by="x")}
        n = E.apply_embedded(self.db0, p)
        rs = self.db0.recipes_for("I007")
        self.assertEqual(len(rs), 1)
        self.assertTrue(rs[0]["key"].startswith("ai-emb:"))
        self.assertTrue(rs[0].get("ai_confirmed"))
        self.assertEqual(self.db0.embedded_ai["fallback"], 1)
        self.assertGreaterEqual(n, 2)

    def test_unreadable_listfile_kept(self):
        """map bao ve: (listfile) gia/hong -> writer giu nguyen block, van them file nhung (khong them ten)."""
        from unittest import mock
        real = mq.MPQArchive.read_file

        def bad(self_, name):
            if name == "(listfile)":
                raise mq.MPQError("sector table khong hop le (key sai?)")
            return real(self_, name)
        out3 = os.path.join(self.tmp, "m_emb3.w3x")
        with mock.patch.object(mq.MPQArchive, "read_file", bad):
            rep = E.embed_into_map(self.src, out3, self.payload, known_names=["war3map.j"])
        self.assertTrue(any("(listfile)" in w for w in rep["warnings"]))
        self.assertEqual(E.read_embedded(out3)["counts"]["ai_confirmed"], 2)
        a = mq.MPQArchive(out3)
        try:
            self.assertNotIn(E.EMBED_NAME, a.read_file("(listfile)").decode())
            self.assertEqual(a.read_file("war3map.j"), SCRIPT.encode())
        finally:
            a.close()

    def test_parse_rejects(self):
        self.assertIsNone(E.parse(b"not json"))
        self.assertIsNone(E.parse(json.dumps(dict(format="x", version=1)).encode()))
        self.assertIsNone(E.parse(json.dumps(dict(format=E.FORMAT, version=E.FORMAT_VERSION + 1)).encode()))
        self.assertIsNotNone(E.parse(E.dumps(self.payload)))


if __name__ == "__main__":
    unittest.main()
