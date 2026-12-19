import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wc3tr.textfmt import validate


class TestFullWidthBracketParen(unittest.TestCase):
    SRC = '[|cffff99cc属性|r]|n|cff00ff00·|r所有玩家移动速度 + 【|cff00ff001|r】'

    def test_paren_ok(self):
        dst = '[|cffff99ccThuộc tính|r]|n|cff00ff00·|rTốc độ di chuyển của tất cả người chơi + (|cff00ff001|r)'
        self.assertFalse([e for e in validate(self.SRC, dst) if 'hotkey' in e])

    def test_ascii_ok(self):
        dst = '[|cffff99ccThuộc tính|r]|n|cff00ff00·|rTốc độ di chuyển của tất cả người chơi + [|cff00ff001|r]'
        self.assertFalse([e for e in validate(self.SRC, dst) if 'hotkey' in e])

    def test_extra_hotkey_rejected(self):
        dst = '[|cffff99ccThuộc tính|r]|n|cff00ff00·|rTốc độ [|cffffcc00Q|r] + (|cff00ff001|r)'
        self.assertTrue([e for e in validate(self.SRC, dst) if 'hotkey' in e])

    def test_ascii_hotkey_must_survive(self):
        self.assertTrue([e for e in validate('学习[|cffffcc00Q|r]【|cff00ff001|r】', 'Học [|cff00ff001|r]') if 'hotkey' in e])


if __name__ == '__main__':
    unittest.main()
