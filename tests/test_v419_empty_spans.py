import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wc3tr.textfmt import restore_empty_spans as R


class TestEmptySpans(unittest.TestCase):
    def test_prefix_restored(self):
        self.assertEqual(R('|c15600000|r赤兔.魂', 'Xích Thố.Hồn'), '|c15600000|rXích Thố.Hồn')

    def test_ai_space_removed(self):
        self.assertEqual(R('|c15100000|r斗战胜佛', '|c15100000|r Đấu Chiến Thắng Phật'), '|c15100000|rĐấu Chiến Thắng Phật')

    def test_per_level(self):
        src = '|c17100000|r天行健 - 1,|c27200000|r天行健 - 2,|c37300000|r天行健 - 3'
        dst = 'Thiên Hành Kiện - 1,Thiên Hành Kiện - 2,Thiên Hành Kiện - 3'
        self.assertEqual(R(src, dst), '|c17100000|rThiên Hành Kiện - 1,|c27200000|rThiên Hành Kiện - 2,|c37300000|rThiên Hành Kiện - 3')

    def test_level_count_mismatch_whole_prefix_only(self):
        self.assertEqual(R('|c00000003|r浑身是胆,a', 'Toàn thân, là gan, a'), '|c00000003|rToàn thân, là gan, a')

    def test_untouched(self):
        self.assertEqual(R('|cffffcc00A|r B', '|cffffcc00X|r Y'), '|cffffcc00X|r Y')
        self.assertEqual(R('abc', 'x'), 'x')
        self.assertEqual(R('|c15600000|r赤兔', '|c15600000|rXích'), '|c15600000|rXích')

    def test_tail(self):
        self.assertEqual(R('名字|cffffff00|r', 'Tên'), 'Tên|cffffff00|r')


if __name__ == '__main__':
    unittest.main()
