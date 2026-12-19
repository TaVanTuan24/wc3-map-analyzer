import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from wc3tr.textfmt import normalize_colors  # noqa: E402

TOK = re.compile(r'\|[cC]([0-9a-fA-F]{8})|\|[rR]')


def vis(s):
    cur, out, pos = None, [], 0
    for m in TOK.finditer(s):
        out += [(c, cur) for c in s[pos:m.start()] if not c.isspace()]
        pos = m.end()
        cur = m.group(1).lower() if m.group(0)[1] in 'cC' else None
    return out + [(c, cur) for c in s[pos:] if not c.isspace()]


class ColorNormalize(unittest.TestCase):
    def test_visual_equivalence(self):
        for t in ['|cff0000aa text |cff00ff00|r more|r', '|cff0000aa x|r|cff00ff00|r|n y', '|c11111111|r|c22222222|rabc',
                  'a|c11111111|r|c11111111|rb', '|cffAC59FFx|r|Cff8080ff|r|nz', '|cff00ff00a|r|cff00ff00b|r',
                  '|cffff0000red|cff00ff00|r default? |r|n end']:
            self.assertEqual(vis(t), vis(normalize_colors(t)), t)

    def test_empty_span_inside_open_run_kept(self):
        t = '|cff0000aa text |cff00ff00|r more|r'
        self.assertEqual(normalize_colors(t), t)

    def test_empty_span_at_default_state_dropped(self):
        self.assertEqual(normalize_colors('|cffAC59FFx|r|Cff8080ff|r|nz'), '|cffAC59FFx|r|nz')
        self.assertEqual(normalize_colors('a|c11111111|r|c22222222|rb'), 'ab')

    def test_split_runs_merged(self):
        self.assertEqual(normalize_colors('|cff00ff00a|r|cff00ff00b|r'), '|cff00ff00ab|r')


if __name__ == '__main__':
    unittest.main()


class LuaCallLock(unittest.TestCase):
    def test_lua_call_strings_locked(self):
        import wc3_translate as T
        for t in ["require('ffhl_full.ui_callback202').input(3)", "require('ffhl_full.ui_callback202').update()",
                  "require('ffhl_full.ui_callback202').frame("]:
            self.assertTrue(T.code_like(t, "script"), t)
        for t in ["Press (Q) to cast", "你好 require(", "Fate/Samurai-Remnant", "FFHL Full Lua "]:
            self.assertFalse(T.code_like(t, "script"), t)
