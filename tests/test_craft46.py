# -*- coding: utf-8 -*-
"""v4.6 Ghep do: backend tinh (JASS / tooltip), nguon item, sua tay luu theo map, AI (CHI mock - khong goi AI that),
tab Ghep do (bang noi khong che node, xuat PNG). Map that o /workspace/wc3_maps hoac WC3_TEST_MAPS; thieu thi bo qua."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
os.environ.setdefault("WC3TR_HOME", tempfile.mkdtemp(prefix="wc3craft_home_"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import wc3_slk                    # noqa: E402
import wc3_lists                  # noqa: E402
import wc3_extract as ex          # noqa: E402
import wc3_craft as C             # noqa: E402
import wc3_craft_ai as CA         # noqa: E402
import wc3_translate as T         # noqa: E402

MAPS = os.environ.get("WC3_TEST_MAPS") or "/workspace/wc3_maps"
KVCT = os.path.join(MAPS, "KVCT v3.195.w3x")
SUNKEN = os.environ.get("WC3_SUNKEN") or next((p for p in (
    os.path.join(MAPS, "Sunken City v2.4.4.w3x"),
    "/home/box/agent-data/agents/1b4cf042-fd7d-421b-84f0-167b08d7be94/attachments/"
    "d56f8c7119614b8bfb0e1d1f3837b8975d413ad91221d8f476da7c4204cee517.w3x") if os.path.isfile(p)), "")

SCRIPT = (
    "globals\rendglobals\r"
    "function Trig_Rage_Conditions takes nothing returns boolean\r"
    "    if ( not ( UnitHasItemOfTypeBJ(GetTriggerUnit(), 'I001') == true ) ) then\r"
    "        return false\r    endif\r"
    "    if ( not ( UnitHasItemOfTypeBJ(GetTriggerUnit(), 'I002') == true ) ) then\r"
    "        return false\r    endif\r"
    "    return true\rendfunction\r\n"
    "function Trig_Rage_Actions takes nothing returns nothing\n"
    "    call AddSpecialEffectTargetUnitBJ(\"origin\", GetTriggerUnit(), \"x.mdl\")\n"
    "    call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(), 'I001'))\n"
    "    call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(), 'I002'))\n"
    "    call RemoveItem(GetItemOfTypeFromUnitBJ(GetTriggerUnit(), 'I002'))\n"
    "    call UnitAddItemByIdSwapped('I003', GetTriggerUnit())\n"
    "endfunction\n"
    "function Unit000_DropItems takes nothing returns nothing\n"
    "    call RandomDistReset()\n    call RandomDistAddItem('I001', 25)\n    call RandomDistAddItem(-1, 75)\n"
    "    set itemID=RandomDistChoose()\n    call UnitDropItem(u, itemID)\nendfunction\n"
    "function InitTrig_Rage takes nothing returns nothing\n"
    "    set gg_trg_Rage = CreateTrigger()\n"
    "    call TriggerRegisterAnyUnitEventBJ(gg_trg_Rage, EVENT_PLAYER_UNIT_PICKUP_ITEM)\n"
    "    call TriggerAddCondition(gg_trg_Rage, Condition(function Trig_Rage_Conditions))\n"
    "    call TriggerAddAction(gg_trg_Rage, function Trig_Rage_Actions)\n"
    "    call AddItemToStockBJ('I002', gg_unit_n001_0007, 1, 1)\n"
    "endfunction\n")


class _F:
    def __init__(self, name, data):
        self.name, self.data, self.status = name, data, "ok"


class _Res:
    def __init__(self, script="", files=(), items=(), units=(), out=None):
        self.map_path = "/tmp/fake.w3x"
        self.script_text = script
        self.script_name = "war3map.j"
        self.files = list(files)
        self.lists = {"item": list(items), "unit": list(units), "ability": []}
        self.objects = {}
        self.wts = {}
        self.output_dir = out


ITEMS = [dict(id="I001", name="Ogre Axe", icon=""), dict(id="I002", name="Quickblade", icon=""),
         dict(id="I003", name="Rage Plate", icon=""), dict(id="I004", name="Rage Plate (Recipe)", icon="",
                                                          description="Requires:\n-Ogre Axe (Strength Items)\n-2x Quickblade")]


class TestBugs(unittest.TestCase):
    def test_line_count_lone_cr(self):
        self.assertEqual(ex.line_count("a\rb\r\nc\nd"), 4)
        self.assertEqual(ex.line_count(""), 0)
        self.assertEqual(C.norm_newlines("a\rb\r\nc"), "a\nb\nc")

    def test_split_levels(self):
        self.assertEqual(wc3_slk.split_levels('a,b,"c, d",""'), ["a", "b", "c, d", ""])
        self.assertEqual(wc3_slk.split_levels('"say ""hi"", ok",x'), ['say "hi", ok', "x"])
        self.assertEqual(wc3_lists.first_level_value("Loại: A|nB,Loại: C", leveled=True), "Loại: A|nB")
        self.assertEqual(wc3_lists.first_level_value("Deals 5, slows", leveled=False), "Deals 5, slows")
        self.assertEqual(wc3_lists.first_level_value('"x, y","z"'), "x, y")


class TestStatic(unittest.TestCase):
    def setUp(self):
        self.out = tempfile.mkdtemp(prefix="craft_out_")
        self.res = _Res(SCRIPT, items=ITEMS, units=[dict(id="n001", name="Goblin Merchant")], out=self.out)
        self.db = C.build(self.res, self.out)

    def test_recipe_qty_and_cr(self):
        rs = self.db.recipes_for("I003")
        self.assertEqual(len(rs), 1)
        r = rs[0]
        self.assertEqual(r["origin"], "backend")
        self.assertEqual(r["cat"], "combine")
        q = {i["id"]: i["qty"] for i in r["ingredients"]}
        self.assertEqual(q, {"I001": 1, "I002": 2})
        self.assertEqual(r["conf"], "high")
        self.assertIn("Khớp mô tả", r["note"])       # mo ta cuon "(Recipe)" xac nhan backend

    def test_sources_tree_used(self):
        kinds = {s["kind"] for s in self.db.item_sources("I001")}
        self.assertIn("drop", kinds)
        self.assertTrue(any("Goblin Merchant" in s["text"] for s in self.db.item_sources("I002")))
        tot, _ = self.db.base_materials("I003")
        self.assertEqual(dict(tot), {"I001": 1, "I002": 2})
        self.assertEqual([r["result"] for r in self.db.used_in["I002"]], ["I003"])
        self.assertIn("I003", self.db.finals())

    def test_manual_persist(self):
        r = self.db.recipes_for("I003")[0]
        m = dict(r, ingredients=[dict(id="I001", name="Ogre Axe", qty=3, role=C.ROLE_ING)])
        self.db.set_manual(m, replaces=[r["key"]])
        p = self.db.save_manual()
        self.assertEqual(p, os.path.join(self.out, C.MANUAL_FILE))
        db2 = C.build(self.res, self.out)
        rs = db2.recipes_for("I003")
        self.assertEqual(len(rs), 1)
        self.assertEqual(rs[0]["origin"], "manual")
        self.assertEqual(rs[0]["ingredients"][0]["qty"], 3)
        db2.restore_backend("I003")
        self.assertEqual(db2.recipes_for("I003")[0]["origin"], "backend")
        db2.delete_recipe(db2.recipes_for("I003")[0]["key"])
        self.assertEqual(db2.recipes_for("I003"), [])
        d = json.load(open(p, encoding="utf-8"))
        self.assertEqual(d["version"], 1)

    def test_tooltip_parser(self):
        p = C.parse_recipe_text("Loại: đồ phổ\nCấp: 3\nChế tạo yêu cầu danh vọng: 500 - Cấp 1\n\nCông thức:\n- Kiếm cấp 2\n- 2x Da Hươu")
        self.assertEqual(p[0], [("Kiếm cấp 2", 1), ("Da Hươu", 2)])
        self.assertEqual(p[2], 3)
        self.assertTrue(p[1])


class TestAiMock(unittest.TestCase):
    def setUp(self):
        self.res = _Res(SCRIPT, items=ITEMS, out=None)
        self.db = C.build(self.res, None)
        self.cfg = T.provider_cfg(T.load_settings(), mock=True)

    def test_validate_rules(self):
        req = CA.build_requests(self.db, "all")[0]
        good = {"result": {"id": "I003", "name": "Rage Plate", "qty": 1},
                "ingredients": [{"id": "I001", "name": "Ogre Axe", "qty": 1}, {"id": "I002", "name": "Quickblade", "qty": 2}],
                "evidence": "call UnitAddItemByIdSwapped('I003', GetTriggerUnit())", "where": {"function": "Trig_Rage_Actions"},
                "confidence": 0.9}
        rec, why = CA.validate(good, req, self.db)
        self.assertEqual(why, [])
        self.assertTrue(rec["key"].startswith("ai:"))
        for bad, frag in (({"result": {"id": "ZZZZ", "name": "X"}}, "không có trong map"),
                          ({"evidence": "call Fake()"}, "nguyên văn"),
                          ({"ingredients": [{"id": "I001", "name": "Ogre Axe", "qty": 500}]}, "1–99"),
                          ({"where": {"function": "NoSuchFn"}}, "NoSuchFn"),
                          ({"result": {"id": "I003", "name": "Something Else"}}, "không khớp")):
            r2, why2 = CA.validate(dict(good, **bad), req, self.db)
            self.assertIsNone(r2)
            self.assertTrue(any(frag in w for w in why2), (frag, why2))

    def test_scan_cache_cap_crosscheck(self):
        cache = os.path.join(tempfile.mkdtemp(), "c.sqlite")
        rows, summ, sc = CA.scan(self.db, self.cfg, mock=True, cache_path=cache)
        st = {r["status"] for r in rows}
        self.assertIn("CONFIRMED", st)
        self.assertIn("REJECT", st)            # mock co 1 cong thuc bia
        self.assertEqual(summ["cost"], 0)       # v4.7: mo phong = 0 USD
        rows2, summ2, _ = CA.scan(self.db, self.cfg, mock=True, cache_path=cache)
        self.assertEqual(summ2["cached"], summ2["total"])
        self.assertEqual(summ2["usage"]["requests"], 0)
        cfg = dict(self.cfg, cost_cap=1e-9, mock_cost=True)    # tran chi phi (gia lap gia): dung truoc request dau
        _r, s3, _ = CA.scan(self.db, cfg, mock=True)
        self.assertEqual(s3["stop"], "cap")
        self.assertEqual(s3["usage"]["requests"], 0)

    def test_apply_ai_only(self):
        ai = dict(result="I004", result_name="x", qty=1, ingredients=[dict(id="I001", name="Ogre Axe", qty=1, role="ingredient")],
                  origin="ai", conf="medium", cat="ai", key="ai:test", where={}, evidence="", requirements={})
        rows = CA.crosscheck(self.db, [ai])
        r = next(x for x in rows if x["status"] == "AI_ONLY")
        self.assertLessEqual(r["ai"]["ai_confidence"], 0.7)
        self.assertEqual(CA.apply_rows(self.db, rows), 1)
        self.assertEqual(self.db.recipes_for("I004")[0]["origin"], "ai")


@unittest.skipUnless(os.path.isfile(KVCT), "thieu map KVCT")
class TestKVCT(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = ex.analyze(KVCT, output_root=tempfile.mkdtemp(), log=lambda m: None)
        cls.db = C.build(cls.res, None)

    def test_counts(self):
        self.assertEqual(self.db.mode, "tooltip")
        self.assertEqual(len([r for r in self.db.auto if r["origin"] == "tooltip"]), 50)
        self.assertEqual(len([i for i in self.db.items.values() if i.get("kind") == "tooltip"]), 581)
        ab = next(r for r in self.res.lists["ability"] if r["id"] == "A0NB")
        self.assertNotIn(",Loại", ab["description"])          # tooltip nhieu level khong con bi gop

    def test_mock_crosscheck(self):
        cfg = T.provider_cfg(T.load_settings(), mock=True)
        reqs = CA.build_requests(self.db, "all")
        self.assertLessEqual(len(reqs), 12)                    # chi ban ghi tooltip, khong gui ma bi che
        rows, summ, _ = CA.scan(self.db, cfg, mock=True)
        cnt = {}
        for r in rows:
            cnt[r["status"]] = cnt.get(r["status"], 0) + 1
        self.assertEqual(cnt.get("CONFIRMED"), 50, cnt)
        self.assertEqual(cnt.get("REJECT"), 1)
        self.assertFalse(cnt.get("MISSING"))


@unittest.skipUnless(SUNKEN, "thieu map Sunken City")
class TestSunken(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = ex.analyze(SUNKEN, output_root=tempfile.mkdtemp(), log=lambda m: None)
        cls.db = C.build(cls.res, None)

    def test_counts(self):
        back = [r for r in self.db.auto if r["origin"] == "backend"]
        self.assertGreaterEqual(len(back), 125)      # v4.9: 10 muc 'dynamic' (o/slot) gop thanh 'quy tac dong'
        self.assertGreaterEqual(sum(1 for r in back if r["conf"] == "high"), 115)
        self.assertEqual(sum(1 for r in back if r["cat"] == "combine"), 80)
        self.assertGreater(ex.line_count(self.res.script_text), 90000)   # \r le: ~91.560 dong
        hammer = next(i for i in self.db.by_result if self.db.name(i) == "Titanforged Hammer")
        self.assertGreaterEqual(self.db.depth(hammer), 4)

    def test_tab_popup_png(self):
        from PySide6.QtWidgets import QApplication
        import wc3_qt_gui as G
        import wc3_craft_ui as U
        app = G.make_app()
        tab = U.CraftTab(None)
        tab.resize(1500, 700)          # cay (~890px) + bang noi (320px) vua khung: phai khong che node nao
        tab.show()
        tab.set_map(SUNKEN, self.res)
        hammer = next(i for i in self.db.by_result if self.db.name(i) == "Titanforged Hammer")
        tab.select_item(hammer)
        app.processEvents()
        n = next(x for x in tab.canvas.visible_nodes() if x.depth == 1)
        tab.canvas.click_node(n)
        app.processEvents()
        self.assertTrue(tab.popup.isVisible())
        self.assertEqual(tab.popup_covers_nodes(), 0)
        self.assertTrue(tab._area().contains(tab.popup.geometry()))
        tab.resize(1250, 600)          # 1280x720 logic: cay + bang noi khong vua -> khong che node da bam, nam trong khung
        app.processEvents()
        tab.canvas.click_node(n)
        app.processEvents()
        nr = tab.canvas.icon_rect(n)
        from PySide6.QtCore import QRect
        nr = QRect(tab.canvas.mapTo(tab, nr.topLeft()), nr.size())
        self.assertFalse(tab.popup.geometry().intersects(nr))
        self.assertTrue(tab._area().contains(tab.popup.geometry()))
        p = tab.export_png(os.path.join(tempfile.mkdtemp(), "t.png"))
        self.assertTrue(os.path.getsize(p) > 5000)
        tab.close()


if __name__ == "__main__":
    unittest.main()
