# -*- coding: utf-8 -*-
"""v4.21h: wts co 1 byte UTF-8 hong khong duoc lam ca file roi ve latin-1; AI ten khac ngon ngu khong bi loai."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_objdata as od
import wc3_craft_ai as A


class T(unittest.TestCase):
    def test_one_bad_byte_keeps_utf8(self):
        body = "".join("STRING %d\r\n{\r\nTên vật phẩm số %d\r\n}\r\n\r\n" % (i, i) for i in range(3, 40))
        data = ("\ufeff" + body + "STRING 1\r\n{\r\nDũng Giả Trượng\r\n}\r\n\r\nSTRING 2\r\n{\r\n|cFF99D6FF炼|r").encode("utf-8") + b"\xe7\r\n}\r\n"
        w = od.parse_wts(data)
        self.assertEqual(w[1], "Dũng Giả Trượng")
        self.assertTrue(w[2].startswith("|cFF99D6FF炼|r"))

    def test_gbk_fallback(self):
        data = "STRING 1\r\n{\r\n勇者之仗\r\n}\r\n".encode("gbk")
        self.assertEqual(od.parse_wts(data)[1], "勇者之仗")

    def test_has_cjk(self):
        self.assertTrue(A._has_cjk("勇者之仗"))
        self.assertFalse(A._has_cjk("Dũng Giả Trượng"))


if __name__ == "__main__":
    unittest.main()
