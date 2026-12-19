import unittest, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wc3tr import llm
import wc3_translate as T

CFG = T.provider_cfg(dict(T.load_settings(), provider="grok_cli"), None, mock=True)
TIP = "|cffffcc00施放快速治疗可提高目标|r" + "攻击速度提高百分之三十持续八秒" * 12     # long Chinese tooltip (~190 chars)
NAME = "苍狼护腕"


def job(t, i, cls="text", unit="u"):
    return dict(key="k%d" % i, text=t, cls=cls, unit=unit, hint="tip")


class AdaptiveBatching(unittest.TestCase):
    def test_short_items_still_batch_by_count(self):
        b = llm.plan_batches([job("攻击+%d" % i, i, "name") for i in range(1000)], CFG)
        self.assertEqual([len(x) for x in b], [400, 400, 200])

    def test_long_tips_capped_by_output_bytes(self):
        jobs = [job(TIP, i) for i in range(375)]          # old plan: 1 batch of ~70k chars... (chars cap 30000 -> 3)
        b = llm.plan_batches(jobs, CFG)
        for x in b:
            self.assertLessEqual(sum(llm.est_out_bytes(j["text"]) for j in x), CFG["batch_out_bytes_long"])
            self.assertLessEqual(len(x), CFG["batch_size_long"])
        self.assertGreater(len(b), 3)
        self.assertEqual(sum(len(x) for x in b), 375)

    def test_out_estimate_han_vs_latin(self):
        self.assertGreater(llm.est_out_bytes("攻击力" * 10), 4 * 30)
        self.assertLess(llm.est_out_bytes("abc" * 10), 2 * 30 + 13)

    def test_single_huge_item_alone(self):
        b = llm.plan_batches([job("长" * 20000, 0), job(NAME, 1)], CFG)
        self.assertEqual([len(x) for x in b], [1, 1])

    def test_estimate_uses_adaptive_plan(self):
        class E: pass
        ents = []
        for i in range(375):
            e = E(); e.text = TIP; ents.append(e)
        est = T.estimate(ents, CFG)
        self.assertEqual(est["batches"], len(llm.plan_batches([job(TIP, i) for i in range(375)], CFG)))

    def test_no_out_cap_keeps_old_behaviour(self):
        cfg = dict(batch_size=400, batch_chars=30000)
        b = llm.plan_batches([job(TIP, i) for i in range(375)], cfg)
        self.assertEqual(len(b), -(-375 * len(TIP) // 30000) if len(TIP) * 375 > 30000 else 1)


class SplitOnBilledError(unittest.TestCase):
    def test_big_prompt_error_raises_split_without_resend(self):
        calls = []
        cfg = dict(CFG, max_retries=3)
        c = llm.Client(cfg, llm.Usage(), lambda m: None)
        if c is None:
            self.skipTest("no Client class")
        import subprocess
        real = subprocess.run
        def fake(cmd, **kw):
            calls.append(1)
            class R: pass
            r = R(); r.returncode = 0; r.stderr = ""
            r.stdout = json.dumps(dict(is_error=True, subtype="error_max_tokens", result="truncated",
                                       usage=dict(input_tokens=1, output_tokens=1), total_cost_usd=0.1))
            return r
        llm.subprocess.run = fake
        slp = llm.time.sleep; llm.time.sleep = lambda x: None
        old = llm.grok_exe
        llm.grok_exe = lambda cfg: "/bin/true"
        try:
            with self.assertRaises(llm.ApiError) as cm:
                c.chat([{"role": "system", "content": "s"}, {"role": "user", "content": "x" * 20000}])
            self.assertEqual(cm.exception.kind, "split")
            self.assertEqual(len(calls), 1)
            calls.clear()
            with self.assertRaises(llm.ApiError):
                c.chat([{"role": "system", "content": "s"}, {"role": "user", "content": "x" * 100}])
            self.assertEqual(len(calls), 4)                  # small prompt: normal retries
        finally:
            llm.subprocess.run = real; llm.grok_exe = old; llm.time.sleep = slp


if __name__ == "__main__":
    unittest.main()
