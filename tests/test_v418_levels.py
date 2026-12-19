import unittest, sys, os, re, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wc3tr import llm
import wc3_translate as T

CFG = T.provider_cfg(dict(T.load_settings(), provider="grok_cli"), None, mock=True)
LV_A = "|cffffff93全属性+ 5000*Lv|n主要属性+ 6000*Lv|n防御+ 1000*Lv|r"
LV_B = "|cffffff93全属性+ 9000*Lv|n防御+ 2000*Lv|r"
LONG = ",".join([LV_A] * 20 + [LV_B] * 5)          # 25 levels, 2 distinct, ~1.3k chars


def fake_tr(t):
    return re.sub(r'[\u4e00-\u9fff]+', lambda m: 'Toàn' if m.group(0).startswith('全') else 'Phòng', t)


class Tr:
    def __init__(self, fail_texts=()):
        self.cache = llm.Cache(os.path.join(tempfile.mkdtemp(), 'c.sqlite'))
        self.t = llm.Translator(dict(CFG, max_retries=1), self.cache, None, lambda m: None, mock=True)
        self.sent = []; self.got = []
        fail = set(fail_texts)
        def req(grp, title, errors, ctx):
            self.sent.extend(j['text'] for j in grp)
            ids = {str(i + 1): j for i, j in enumerate(grp)}
            return ids, {k: fake_tr(j['text']) for k, j in ids.items() if j['text'] not in fail}
        self.t._request = req
        self.t.on_result = lambda got: self.got.extend(got)


def job(key, text, cls="text"):
    return dict(key=key, text=text, cls=cls, unit="u", hint="tip")


class RepeatedLevels(unittest.TestCase):
    def test_split_detects_only_long_repeated_lists(self):
        self.assertEqual(len(llm.Translator.split_levels(LONG)), 25)
        self.assertIsNone(llm.Translator.split_levels("盖茨,力克特,美卡,特克,普拉格,拉斯特"))       # short name list
        self.assertIsNone(llm.Translator.split_levels(",".join("等级%d的效果描述" % i * 8 for i in range(20))))  # all distinct
        self.assertIsNone(llm.Translator.split_levels(LV_A * 30))                                     # no comma

    def test_distinct_levels_sent_once_and_rejoined(self):
        x = Tr(); res = x.t.run([job("k1", LONG), job("k2", "攻击力")])
        self.assertEqual(sorted(x.sent), sorted([LV_A, LV_B, "攻击力"]))
        self.assertEqual(res["k1"], ",".join([fake_tr(LV_A)] * 20 + [fake_tr(LV_B)] * 5))
        self.assertEqual(set(res), {"k1", "k2"})
        keys = [k for k, _, _ in x.got]
        self.assertIn("k1", keys); self.assertFalse(any(llm.Translator.SUB in k for k in keys))
        self.assertEqual(dict((k, s) for k, s, _ in x.got)["k1"], LONG)
        self.assertEqual(x.t.failures, {}); self.assertEqual(x.t.stopped, set())

    def test_failed_level_marks_parent_failed_only(self):
        x = Tr(fail_texts={LV_B}); res = x.t.run([job("k1", LONG)])
        self.assertNotIn("k1", res)
        self.assertEqual(list(x.t.failures), ["k1"])
        self.assertEqual(x.t.failures["k1"]["text"], LONG)
        self.assertFalse(any(llm.Translator.SUB in k for k, _, _ in x.got))


if __name__ == "__main__":
    unittest.main()
