"""v4.24 (WMA-28): (1) kieu dich ten tieng Trung 'thuanviet' (mac dinh) uu tien tu thuan Viet;
(2) MPQ: do key block ma hoa khong ten (sector table) + nhan dien script KKWE ma hoa (ten cua hang do trigger tao)."""
import unittest, sys, os, json, struct, tempfile, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wc3tr import llm, glossary
import wc3_translate as T
import wc3_mpq as mq

CFG = T.provider_cfg(dict(T.load_settings(), provider="grok_cli"), None, mock=True)
KK_MAP = "/workspace/wc3_maps/kk/MuZhuangGeCaoShengCun_212723_v1.0.10.w3x"


class FakeClient:
    model = "grok-4.7"
    switched = False
    switch_reason = None
    fallback = None
    active_cfg = {"provider": "custom", "model": "grok-4.7"}
    def __init__(self):
        self.msgs = []

    def chat(self, msgs):
        self.msgs.append(msgs)
        items = json.loads(msgs[1]["content"].split("\n", 1)[1])["items"]
        return json.dumps({it["id"]: "Tiệm Tạp Hóa" for it in items}, ensure_ascii=False)


def make(mode):
    d = tempfile.mkdtemp()
    cfg = dict(CFG, max_retries=1, concurrency=1)
    if mode is not None:
        cfg["cjk_names"] = mode
    fc = FakeClient()
    t = llm.Translator(cfg, llm.Cache(os.path.join(d, "c.sqlite")), glossary.Glossary(os.path.join(d, "g.csv")),
                       lambda m: None, mock=False, client=fc)
    return t, fc


def job(key, text, cls, hint):
    return dict(key=key, cls=cls, hint=hint, text=text, ctx="", unit="map", order=(0, 0), sids=[key])


class ThuanVietMode(unittest.TestCase):
    def test_default_mode_is_thuanviet(self):
        self.assertEqual(llm.cjk_mode({}), "thuanviet")
        self.assertEqual(llm.cjk_mode({"cjk_names": None}), "thuanviet")
        self.assertEqual(llm.cjk_mode({"cjk_names": "hanviet"}), "hanviet")
        self.assertEqual(llm.cjk_mode({"cjk_names": "lạ"}), "thuanviet")

    def test_load_settings_default(self):
        import inspect
        self.assertIn('setdefault("cjk_names", "thuanviet")', inspect.getsource(T.load_settings))

    def test_name_prompt_thuanviet(self):
        t, fc = make("thuanviet")
        t.run([job("a", "杂货店", "cjkname", "unit_name")])
        sysp = fc.msgs[0][0]["content"]
        self.assertIs(sysp, llm.NAME_PROMPT_TV)
        self.assertIn("THUẦN VIỆT", sysp)
        self.assertIn("Kiếm Sĩ Bóng Tối", sysp)
        self.assertIn("Tiệm Tạp Hóa", sysp)

    def test_text_prompt_gets_thuanviet_rules(self):
        t, fc = make(None)          # khong cau hinh -> thuanviet
        t.run([job("b", "建造出一个能出售物品的商店。", "text", "tooltip_extended")])
        sysp = fc.msgs[0][0]["content"]
        self.assertIn(llm.CJK_THUANVIET_RULES.strip()[:60], sysp)

    def test_hanviet_mode_unchanged(self):
        t, fc = make("hanviet")
        t.run([job("a", "杂货店", "cjkname", "unit_name"), ])
        self.assertIs(fc.msgs[0][0]["content"], llm.NAME_PROMPT)
        t2, fc2 = make("hanviet")
        t2.run([job("b", "建造出一个能出售物品的商店。", "text", "tooltip_extended")])
        self.assertNotIn("THUẦN VIỆT", fc2.msgs[0][0]["content"])

    def test_cache_not_shared_between_styles(self):
        d = tempfile.mkdtemp()
        cache = llm.Cache(os.path.join(d, "c.sqlite"))
        gl = glossary.Glossary(os.path.join(d, "g.csv"))
        fc1 = FakeClient()
        llm.Translator(dict(CFG, max_retries=1, concurrency=1, cjk_names="hanviet"), cache, gl, lambda m: None,
                       client=fc1).run([job("a", "杂货店", "cjkname", "unit_name")])
        fc2 = FakeClient()
        llm.Translator(dict(CFG, max_retries=1, concurrency=1, cjk_names="thuanviet"), cache, gl, lambda m: None,
                       client=fc2).run([job("a", "杂货店", "cjkname", "unit_name")])
        self.assertEqual(len(fc2.msgs), 1, "ban dich Han Viet cu khong duoc dung lai cho kieu thuan Viet")


class UnnamedEncryptedBlock(unittest.TestCase):
    def test_detect_file_key_roundtrip(self):
        rnd = random.Random(7)
        for _ in range(30):
            key = rnd.getrandbits(32)
            nsec = rnd.randint(1, 40)
            ss = 4096
            offs = [(nsec + 1) * 4]
            for _i in range(nsec):
                offs.append(offs[-1] + rnd.randint(50, ss))
            tab = struct.pack("<%dI" % len(offs), *offs)
            enc = mq.encrypt_block(tab, (key - 1) & 0xFFFFFFFF)
            e0, e1 = struct.unpack("<2I", enc[:8])
            self.assertEqual(mq.detect_file_key(e0, e1, ss, (nsec + 1) * 4), key)

    def test_detect_file_key_wrong_size(self):
        self.assertIsNone(mq.detect_file_key(0x12345678, 0x9ABCDEF0, 4096, 0))

    @unittest.skipUnless(os.path.exists(KK_MAP), "map KKWE mau khong co tren may")
    def test_kkwe_encrypted_script_note(self):
        mt = T.MapTexts(KK_MAP)
        self.assertTrue(mt.kkwe_encrypted)
        self.assertIn(T.KKWE_NOTE, mt.notes)

    def test_plain_stub_is_not_flagged(self):
        class A:
            blocks = []
        self.assertFalse(T.kkwe_encrypted_script(A(), {"war3map.j": b"function main takes nothing returns nothing\nendfunction\n"}))


if __name__ == "__main__":
    unittest.main()
