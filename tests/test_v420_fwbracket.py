import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wc3tr.textfmt import validate, normalize_punct


class TestFullWidthBracketHotkey(unittest.TestCase):
    SRC = '|cff00ff00·|r尊贵积分 + 【|cff00ff006|r】|n|cff00ff00·|r智力增幅 + 【|cff00ff000.4|r】|cff00ff00%|r'

    def test_ascii_brackets_ok(self):
        dst = '|cff00ff00·|r Điểm tôn quý + [|cff00ff006|r]|n|cff00ff00·|r Tăng trí tuệ + [|cff00ff000.4|r]|cff00ff00%|r'
        self.assertFalse([e for e in validate(self.SRC, dst) if 'hotkey' in e])

    def test_model_keeps_fullwidth_then_normalized(self):
        dst = normalize_punct(self.SRC, '|cff00ff00·|r Điểm tôn quý + 【|cff00ff006|r】|n|cff00ff00·|r Tăng trí tuệ + 【|cff00ff000.4|r】|cff00ff00%|r')
        self.assertFalse([e for e in validate(self.SRC, dst) if 'hotkey' in e])

    def test_real_hotkey_still_checked(self):
        self.assertTrue([e for e in validate('学习[|cffffcc00Q|r]火球', 'Học quả cầu lửa') if 'hotkey' in e])


if __name__ == '__main__':
    unittest.main()
