# Mod Menu Custom UI – "Warcraft Classic RPG" (WC3 1.31.1, Local Files)

| File | Vai trò |
|---|---|
| `UI/wc3mm.toc` | Liệt kê `UI\wc3mm.fdf` (kết thúc bằng dòng trống – bắt buộc ở 1.31.1) |
| `UI/wc3mm.fdf` | Template: `WC3MM_Panel`, `WC3MM_Header`, `WC3MM_TooltipPanel`, `WC3MM_SlotBackdrop`, `WC3MM_TabButton(Active)`, `WC3MM_ActionButton`, `WC3MM_CloseButton`, `WC3MM_IconSlot`, `WC3MM_EditBox`, `WC3MM_Label/LabelCenter/Value/Title`, `WC3MM_TooltipTitle/Body` |
| `UI/wc3mm/*.tga` | Texture TGA 32-bit RGBA không nén, kích thước lũy thừa 2; `*_border.tga` = dải `BackdropEdgeFile` 8 ô N×N (Left, Right, Top, Bottom, TL, TR, BL, BR; Top/Bottom lưu xoay 90° ngược chiều kim đồng hồ) |
| `gen_textures.py` | Sinh lại toàn bộ texture: `python3 gen_textures.py [thư_mục_ra]` |
| `jass/wc3mm_globals.j`, `jass/wc3mm_custom_ui.j` | Biến toàn cục + hàm Mod Menu (scanner GetObjectName, 3 tab, lưới 8×5, tooltip hover) |
| `gen_jass_tables.py` + `builtin_ids.json` | Sinh khối JASS tự động: 977 rawcode item/unit gốc WC3 (đã bỏ 147 building; --refresh đọc lại từ assets/wc3_builtin.zip) + 151 job quét thích ứng (16 tiền tố hot + G* quét đủ, 130 tiền tố hiếm thăm dò 39 mã), quét trễ 3 s, 72 mã/0,02 s |
| `build_package.py` | Chèn vào blizzard.j gốc (giữ nguyên mọi hàm khác), kiểm tra pjass, đóng zip |
| `HUONG_DAN_CAI_DAT.txt` | Hướng dẫn cài đặt tiếng Việt (đi kèm zip) |

```
python3 build_package.py --base <blizzard.j gốc> --out <thư_mục> --zip WC3_ModMenu_CustomUI_1311.zip
```

Quy tắc 1.31.1: không gọi `BlzFrameSetLevel`; khung neo `wc3mmStatBox`/`wc3mmListBox` (0.001×0.001) tạo trước header/tab/nút X;
`BlzLoadTOCFile` gọi cho mọi người chơi (ngoài `GetLocalPlayer`); nếu trả về `false` → cảnh báo chat và dùng template mặc định của game.
