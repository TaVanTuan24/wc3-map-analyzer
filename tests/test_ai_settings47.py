"""v4.7: Cai dat AI (nhieu tai khoan, key DPAPI chi hien 4 ky tu cuoi, model chinh + du phong tung viec),
failover (429 / 402 -> du phong), tran chi phi tinh tren ca 2 model, cache, mock 0 USD, 'AI xac nhan' luu lai.
Khong goi API that: may chu HTTP gia tren 127.0.0.1."""
import http.server
import json
import os
import sys
import tempfile
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
os.environ.setdefault("WC3TR_HOME", tempfile.mkdtemp(prefix="wc3ai47_home_"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import wc3_translate as T          # noqa: E402
import wc3_ai_settings as A        # noqa: E402
import wc3_craft as C              # noqa: E402
import wc3_craft_ai as CA          # noqa: E402
from wc3tr import llm              # noqa: E402

SECRET_P = "sk-primary-SECRET-0000-aaaa1111"
SECRET_F = "sk-fallback-SECRET-9999-bbbb2222"


class _Mem:
    """kho key trong RAM (thay DPAPI tren Linux) - cung giao dien AccountKeys"""
    def __init__(self):
        self.d = {}

    def set(self, a, k):
        self.d[a] = k

    def get(self, a):
        return self.d.get(a, "")

    def has(self, a):
        return bool(self.d.get(a))

    def delete(self, a):
        self.d.pop(a, None)

    def masked(self, a):
        return A.mask(self.d.get(a))

    def status(self, acc):
        return ("ok", self.masked(acc["id"])) if self.has(acc["id"]) else ("none", "")


# ------------------------------------------------------------------ may chu gia
class FakeAPI:
    """/p = model chinh (tra loi theo self.p_codes), /f = du phong (luon 200, dich gia)"""
    def __init__(self):
        self.p_codes = []           # vd [429, 429, 429] -> tra lan luot; het danh sach -> 200
        self.hits = {"p": 0, "f": 0}
        self.auth = []
        api = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n).decode("utf-8"))
                who = self.path.strip("/").split("/")[0]
                api.hits[who] = api.hits.get(who, 0) + 1
                api.auth.append(self.headers.get("Authorization"))
                if who == "p" and api.p_codes:
                    code = api.p_codes.pop(0)
                    if code != 200:
                        msg = {"error": "insufficient credits" if code == 402 else "rate limited"}
                        b = json.dumps(msg).encode()
                        self.send_response(code)
                        self.send_header("Retry-After", "0")
                        self.send_header("Content-Length", str(len(b)))
                        self.end_headers()
                        self.wfile.write(b)
                        return
                user = [m for m in body["messages"] if m["role"] == "user"][-1]["content"]
                out = {}
                try:
                    pl = json.loads(user[user.index("{"):])
                    for it in pl.get("items", []):
                        t = it["text"]
                        core = t.strip()
                        out[str(it["id"])] = t[:len(t) - len(t.lstrip())] + "ạ " + core + t[len(t.rstrip()):]
                except ValueError:
                    out = {"ok": True}
                j = {"choices": [{"message": {"content": json.dumps(out, ensure_ascii=False)}}],
                     "usage": {"prompt_tokens": 1000, "completion_tokens": 1000}}
                b = json.dumps(j, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def url(self, who):
        return "http://127.0.0.1:%d/%s" % (self.port, who)

    def close(self):
        self.srv.shutdown()


def _settings_with_two(api, fb=True, p_price=(1.0, 2.0), f_price=(3.0, 4.0)):
    st = A.AiSettings(A.default_settings(), path=os.path.join(tempfile.mkdtemp(), A.SETTINGS_FILE))
    keys = _Mem()
    a1 = st.add_account("xai")
    a2 = st.add_account("xai")
    a1["base_url"], a2["base_url"] = api.url("p"), api.url("f")
    st.set_model(a1["id"], "m-primary", *p_price, show=True)
    st.set_model(a2["id"], "m-fallback", *f_price, show=True)
    keys.set(a1["id"], SECRET_P)
    keys.set(a2["id"], SECRET_F)
    st.set_slot("translate", "primary", a1["id"], "m-primary")
    st.set_slot("craft", "primary", a1["id"], "m-primary")
    if fb:
        st.set_slot("translate", "fallback", a2["id"], "m-fallback")
        st.set_slot("craft", "fallback", a2["id"], "m-fallback")
    return st, keys, a1, a2


# ------------------------------------------------------------------ cai dat
class TestSettings(unittest.TestCase):
    def test_mask(self):
        self.assertEqual(A.mask("sk-abcdefgh1234"), "••••1234")
        self.assertEqual(A.mask(""), "")
        self.assertEqual(A.mask("abc"), "••••")             # key qua ngan: khong lo ky tu nao
        self.assertNotIn("abcdefgh", A.mask("sk-abcdefgh1234"))

    def test_defaults_grok_fixed_and_caps(self):
        st = A.AiSettings(A.default_settings())
        self.assertEqual([a["id"] for a in st.accounts], [A.GROK_ID])
        self.assertEqual(st.cap("translate"), 2.0)
        self.assertEqual(st.cap("craft"), 1.0)
        with self.assertRaises(ValueError):
            st.remove_account(A.GROK_ID)
        with self.assertRaises(ValueError):
            st.add_account("grok_cli")
        self.assertIsNotNone(st.account(A.GROK_ID))
        st.set_cap("craft", 0.25)
        self.assertEqual(st.cap("craft"), 0.25)
        self.assertEqual(st.cap("translate"), 2.0)           # tran rieng tung viec

    def test_multi_accounts_same_type_and_no_key_in_file(self):
        api = FakeAPI()
        try:
            st, keys, a1, a2 = _settings_with_two(api)
            self.assertEqual(a1["type"], a2["type"])
            self.assertNotEqual(a1["id"], a2["id"])
            self.assertNotEqual(a1["name"], a2["name"])         # "xAI API" / "xAI API 2"
            st.account(a1["id"])["api_key"] = SECRET_P            # co tinh nhet key -> save phai loc bo
            st.save()
            raw = open(st.path, encoding="utf-8").read()
            self.assertNotIn(SECRET_P, raw)
            self.assertNotIn(SECRET_F, raw)
            self.assertNotIn("api_key", raw)
            st2 = A.AiSettings.load(st.path)
            self.assertEqual(len([a for a in st2.accounts if a["type"] == "xai"]), 2)
            self.assertEqual(st2.task("translate")["fallback"]["model"], "m-fallback")
            d = st2.describe("translate", keys)
            self.assertEqual(d["primary"]["key"], "••••1111")
            self.assertEqual(d["fallback"]["key"], "••••2222")
            st2.remove_account(a2["id"], keys)
            self.assertIsNone(st2.account(a2["id"]))
            self.assertEqual(st2.task("translate")["fallback"]["account"], "")
            self.assertFalse(keys.has(a2["id"]))                 # xoa tai khoan -> xoa key
        finally:
            api.close()

    def test_no_v45_import(self):
        """v4.7 bat dau moi: khong doc settings.json / key cua v4.5"""
        home = os.environ["WC3TR_HOME"]
        with open(os.path.join(home, "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"provider": "xai", "cap": 7.5, "models": {"xai": "old-model"}}, f)
        p = os.path.join(tempfile.mkdtemp(), A.SETTINGS_FILE)
        st = A.AiSettings.load(p)
        self.assertEqual(st.task("translate")["primary"]["account"], A.GROK_ID)
        self.assertEqual(st.cap("translate"), 2.0)
        self.assertNotIn("old-model", json.dumps(st.d))
        os.remove(os.path.join(home, "settings.json"))

    def test_chain_and_problems(self):
        api = FakeAPI()
        try:
            st, keys, a1, a2 = _settings_with_two(api)
            pr, fb = st.chain("translate", keys)
            self.assertEqual(pr["model"], "m-primary")
            self.assertEqual(fb["model"], "m-fallback")
            self.assertEqual(pr["api_key"], SECRET_P)
            self.assertEqual(fb["api_key"], SECRET_F)
            self.assertLessEqual(pr["max_retries"], 2)          # co du phong -> it lan thu hon
            self.assertEqual(pr["batch_size"], fb["batch_size"])
            self.assertEqual(pr["cost_cap"], 2.0)
            pr2, fb2 = st.chain("craft", keys, mock=True)
            self.assertNotIn("api_key", pr2)                      # mock: khong lay key
            self.assertEqual(pr2["cost_cap"], 1.0)
            self.assertFalse([x for x in st.problems("translate", keys) if x[0] == "err"])
            keys.delete(a1["id"])
            self.assertTrue(any(lv == "err" for lv, _ in st.problems("translate", keys)))
        finally:
            api.close()


# ------------------------------------------------------------------ du phong
def _entries(n=6):
    return [T.Entry(key="k%d" % i, text="Hello brave hero number %d" % i, group="tip", cls="text", hint="", sids=[])
            for i in range(n)]


class TestFailover(unittest.TestCase):
    def setUp(self):
        self.api = FakeAPI()
        self.st, self.keys, self.a1, self.a2 = _settings_with_two(self.api)
        self.logs = []

    def tearDown(self):
        self.api.close()

    def _client(self):
        pr, fb = self.st.chain("translate", self.keys)
        pr["retry_after_max"] = fb["retry_after_max"] = 0.01
        u = llm.Usage(pr["price_in"], pr["price_out"])
        return llm.FailoverClient(pr, fb, u, self.logs.append), u

    def test_429_switches(self):
        self.api.p_codes = [429] * 10
        c, u = self._client()
        out = c.chat([{"role": "user", "content": "hi"}])
        self.assertTrue(out)
        self.assertTrue(c.switched)
        self.assertEqual(c.switch_reason, "rate")
        self.assertEqual(c.model, "m-fallback")
        self.assertLessEqual(self.api.hits["p"], 3)               # retries_before_fallback = 2 -> 3 lan
        self.assertTrue(any("CHUYỂN SANG MODEL DỰ PHÒNG" in m for m in self.logs))
        # gia sau khi chuyen = gia du phong: 1000 tok in * 3 + 1000 tok out * 4 = 0.007
        self.assertAlmostEqual(u.cost(), 0.007, places=6)
        c.chat([{"role": "user", "content": "again"}])
        self.assertEqual(self.api.hits["p"], 3)                   # da chuyen thi khong quay lai model chinh

    def test_402_switches_immediately(self):
        self.api.p_codes = [402]
        c, u = self._client()
        c.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(self.api.hits["p"], 1)                   # het tien: khong thu lai
        self.assertEqual(c.switch_reason, "quota")

    def test_no_fallback_raises(self):
        st, keys, a1, _ = _settings_with_two(self.api, fb=False)
        pr, fb = st.chain("translate", keys)
        self.assertIsNone(fb)
        self.api.p_codes = [402]
        c = llm.FailoverClient(pr, fb, llm.Usage(), self.logs.append)
        with self.assertRaises(llm.ApiError) as cm:
            c.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(cm.exception.kind, "quota")

    def test_runner_cap_across_models_cache_and_no_key_in_log(self):
        d = tempfile.mkdtemp()
        proj = T.Project(os.path.join(d, "x.w3x"), root=tempfile.mkdtemp())
        pr, fb = self.st.chain("translate", self.keys)
        for c in (pr, fb):
            c["retry_after_max"] = 0.01
            c["concurrency"] = 1
            c["batch_size"] = 1
        # 1 lo = 0.003 (chinh) hoac 0.007 (du phong); tran 0.02 -> khong bao gio vuot
        pr["cost_cap"] = fb["cost_cap"] = 0.02
        self.api.p_codes = [200, 429, 429, 429] + [429] * 20
        logs = []
        r = T.Runner(proj, pr, mock=False, log=logs.append, fallback_cfg=fb)
        res = r.run(_entries(8))
        self.assertTrue(res.get("switched"))
        self.assertIn("m-fallback", res.get("active_model"))
        self.assertEqual(res["stop_reason"], "cap")
        self.assertLessEqual(res["cost"], 0.02 + 1e-9)
        self.assertGreater(res["translated"], 1)
        blob = "\n".join(logs) + json.dumps(res, ensure_ascii=False, default=str)
        for root, _ds, fs in list(os.walk(proj.dir)) + list(os.walk(os.environ["WC3TR_HOME"])):
            for f in fs:
                try:
                    blob += open(os.path.join(root, f), encoding="utf-8", errors="ignore").read()
                except OSError:
                    pass
        self.assertNotIn(SECRET_P, blob)
        self.assertNotIn(SECRET_F, blob)
        # chay lai: cac chuoi da dich (ca cua du phong) lay tu cache, khong goi lai
        hits0 = dict(self.api.hits)
        pr["cost_cap"] = fb["cost_cap"] = 0
        done = [e for e in _entries(8)][:res["translated"]]
        r2 = T.Runner(proj, pr, mock=False, log=logs.append, fallback_cfg=fb)
        res2 = r2.run(done)
        self.assertEqual(self.api.hits, hits0)
        self.assertEqual(res2["cost"], 0)


# ------------------------------------------------------------------ mock 0 USD + AI xac nhan
class TestCraft47(unittest.TestCase):
    def test_mock_zero_and_confirm_persist(self):
        from test_craft46 import _Res, SCRIPT, ITEMS
        out = tempfile.mkdtemp(prefix="craft47_")
        res = _Res(SCRIPT, items=ITEMS, out=out)
        db = C.build(res, out)
        cfg = dict(T.provider_cfg(T.load_settings(), mock=True), price_in=5.0, price_out=10.0)
        rows, summ, _ = CA.scan(db, cfg, mock=True)
        self.assertEqual(summ["cost"], 0)
        conf = [r for r in rows if r["status"] == "CONFIRMED"]
        self.assertTrue(conf)
        for r in rows:
            r["accept"] = r["status"] == "CONFIRMED"
        n = CA.apply_rows(db, rows, by="m-test")
        self.assertEqual(n, len(conf))
        db.save_manual()
        db2 = C.build(res, out)
        r2 = db2.recipes_for(conf[0]["backend"]["result"])[0]
        self.assertIn("AI xác nhận", r2["note"])
        self.assertEqual(r2["ai_confirmed"]["by"], "m-test")
        db3 = C.build(res, out)                          # khong nhan doi ghi chu khi nap lai
        self.assertEqual(db3.recipes_for(conf[0]["backend"]["result"])[0]["note"].count("AI xác nhận"), 1)


# ------------------------------------------------------------------ UI
class TestUi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_dialog_and_model_line(self):
        import wc3_ai_settings_ui as AU
        line = AU.ModelLine("translate", None)
        txt = line.text_for_test() if hasattr(line, "text_for_test") else ""
        self.assertTrue(hasattr(line, "mock"))
        d = AU.AiSettingsDialog(None)
        n0 = len(d.s.accounts)
        d.add_account("xai")
        d.add_account("xai")
        self.assertEqual(len(d.s.accounts), n0 + 2)
        for i in range(d.tabs.count()):
            d.tabs.setCurrentIndex(i)
            self.app.processEvents()
        d.reject()
        self.assertIsInstance(txt, str)
        line2 = AU.ModelLine("craft", None, compact=True)
        self.assertTrue(line2.mock is not None)


if __name__ == "__main__":
    unittest.main()
