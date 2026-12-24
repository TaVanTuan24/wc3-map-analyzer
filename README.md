# WC3 RPG Map Analyzer v4.25


Công cụ Python phân tích map Warcraft 3 tùy chỉnh (`.w3x` / `.w3m`, chủ yếu map RPG):
trích xuất script (`war3map.j` / `war3map.lua`), object data (`w3u`, `w3t`, `w3a`, `w3b`, `w3d`, `w3h`, `w3q`),
chuỗi (`war3map.wts`), thông tin map (`war3map.w3i`), các file SLK/txt dữ liệu, rồi **đọc hiểu** object data thành JSON + TXT dễ đọc.

v3 nâng cấp từ `wc3_rpg_analyzer.py` v2 (kết quả vẫn ở `wc3_output/<tên_map>_data/`), thêm bộ đọc MPQ tự viết chịu được map bị bảo vệ.
**v4: giao diện mới PySide6 (Qt) phong cách Warcraft vàng - đen** (mock-up 2). Giao diện tkinter cũ vẫn giữ làm dự phòng
(`wc3_rpg_analyzer_tk.py` hoặc `python wc3_rpg_analyzer.py --tk`).
**v4.1: hiện icon thật của unit / item / ability** (lấy trong map) — xem mục *Icon*.
**v4.2: đóng gói sẵn icon + dữ liệu gốc của Warcraft III 1.31.1** → icon/tên của object gốc (vd. `Amic` Call To Arms, `Abdl`, `Argl`)
hiện ngay, không cần cài game — xem mục *Gói icon + dữ liệu gốc đi kèm*.
**v4.3: sửa map trực tiếp** — chỉ số unit / item / ability (kể cả object gốc của game) và script `war3map.j`, rồi lưu thành
**map mới** (không ghi đè map gốc) — xem mục *Sửa map (v4.3)*.

**v4.3.1:** sửa được chỉ số thật của item/kỹ năng ở map lưu object bằng SLK (kiểu w3x2lni, vd *The Sacrifice*),
thẻ item/unit có mục **Chỉ số từ ability gắn kèm** (sửa ngay sát thương/hồi máu…), DataA…I của ability có tên thật theo
AbilityMetaData, gợi ý khi giá trị được tính trong script, ô tìm kiếm lọc ngay khi gõ.

**v4.25: Mod Menu trong game** — tab **🎮 Mod Menu** (và CLI `--mod-menu`) nhúng một menu vào **bản sao** của map (map gốc không bị sửa) để test map / chơi solo: sửa chỉ số unit đang chọn, tạo item / unit bất kỳ của map tại vị trí unit đang chọn. Hỗ trợ **Warcraft III 1.31.1** (cửa sổ Frame UI, phím tắt mặc định **F7**) và **1.27 DZ** (menu Dialog, mở bằng **ESC** hoặc chat `-mod`). Xem mục *Mod Menu (v4.25)*.

**v4.24:** (1) **Ghép đồ: nhận ra bảng công thức đăng ký kiểu "thêm nguyên liệu"** (map *Masin RPG Newborn v1.53*, script đã bị W3x2lni rút gọn tên): công thức là dữ liệu đăng ký một lần trong hàm khởi tạo, `ud(kết_quả, nguyên_liệu)` (hàm void lưu hashtable: `SaveInteger(H,KEY(kq),0,n)` + `SaveInteger(H,KEY(kq),n,nl)`) và các hàm bọc `ue/uf/ug/uh/ui(kết_quả, n1..nk)`. Trước đây `registry_recipes` chỉ hiểu mẫu REG/ADD (hàm integer, có handle + số lượng) nên Masin ra 32 "công thức" rác; nay ra **295 công thức thật** (nhận theo HÌNH DẠNG hàm, không theo tên; nguyên liệu lặp lại = số lượng; lời gọi có tham số là biến bị bỏ qua, không đoán). Chống rác: chỉ nhận khi kết quả/nguyên liệu là ID item của map (bảng rơi, kho hàng, danh sách unit dùng cùng mẫu bị loại) và có ≥ 5 công thức. Dữ liệu này cũng được gửi cho **Quét AI** (`registry_chunks` nhận thêm mẫu này; trước đó AI không thấy bảng nào: Masin 6 → 9 lượt gửi). Có `tests/test_v424_append_registry.py` (9 test). Các map REG/ADD (The World RPG), YDWE, CSV… không đổi kết quả (đã so sánh 13 map). (2) Các thay đổi v4.24 đã có sẵn trong cây mã: nhà cung cấp OpenAI Codex CLI (đăng nhập ChatGPT, không key), giám sát treo cho Grok CLI theo lô, tìm key khối MPQ mã hóa không tên (map KKWE), kiểu dịch tên gốc tiếng Trung thuanviet | hanviet | english.

**v4.23:** Quét AI ghép đồ không còn "im lặng ra 0 công thức": khi model/key/mạng lỗi (HTTP 4xx/5xx, hết hạn mức, không thấy grok CLI), câu trả lời bị cắt vì hết max_tokens, trả về rỗng, sai JSON, bị loại hết khi kiểm tra, chạm trần chi phí hoặc AI không thấy công thức nào, hộp thoại Quét AI hiện dòng cảnh báo đỏ + hộp thông báo nêu rõ lý do và lỗi đầu tiên (chi tiết từng lượt trong tab Log). Có thêm 6 test.

**v4.22:** (gộp các sửa lỗi v4.21d → v4.21h, rút ra từ việc dịch hàng loạt map thật) (1) Dịch AI: chuỗi có byte UTF-8 hỏng (surrogate lẻ, vd chuỗi bị cắt cụt cuối wts) được **khóa** — giữ nguyên từng byte, không gửi cho AI (không còn lỗi `UnicodeEncodeError`) (v4.21d); chuỗi Lua `require(...)` cũng được khóa (v4.21f). (2) `normalize_colors` và kiểm tra màu (verify) được sửa: gộp các đoạn cùng màu liền kề, bỏ span rỗng vô hình (v4.21e). (3) Map "Lua-host" (`war3map.j` chỉ là vỏ, logic game nằm trong các khối Lua không tên trong MPQ): các khối Lua không tên nay được đưa vào Ghép đồ và quét AI (v4.21g). (4) `parse_wts` giữ UTF-8 khi chỉ vài byte hỏng (trước đây cả file bị đọc lại bằng latin-1 làm hỏng toàn bộ tên item), và sửa bước đối chiếu tên khi tên khác ngôn ngữ (map đã dịch) (v4.21h). Có thêm test; bộ test 245 bài đều đạt, 5 map chuẩn (Sunken 130, KVCT 50, MocKiem 323, TWRPG 533, Sacrifice 243) không đổi.

**v4.21:** (gộp các sửa lỗi từ v4.14 → v4.21) (1) Ghép đồ: hiểu bảng hằng `SaveIntegerBJ(giá_trị, khóa2, khóa1, ht)` với khóa là biến gán số + vòng lặp nâng cấp (v4.15); đọc công thức dạng **chuỗi CSV** `call X('I00C',"!W08,0,I00C,1,...")` (v4.19b); nhận ra **chuỗi nâng cấp theo chỉ số HP của item** (HP item = chỉ số trong mảng, `GetItemLifeBJ(X)+1`) (v4.21). (2) Dịch AI: giữ lại tag màu rỗng `|cXXXXXXXX|r` (v4.19); ngoặc toàn chiều 【】 không còn bị nhận nhầm là phím tắt (v4.20/4.20b); cải thiện dịch theo lô, Grok CLI, chuỗi nhiều cấp `*Lv` (v4.16–4.18). Có `tests/test_v414.py` … `tests/test_v421_lifeidx.py`.

**v4.13:** (1) Ghép đồ AI hiểu **bảng hằng số hashtable** kiểu YDWE: `SaveInteger(YDHT, n, key, 'I02T')` ghi sẵn lúc khởi tạo rồi công thức đọc `LoadInteger(YDHT, n, key)` (kể cả trong vòng lặp `ydul_m`) — nay thay bằng ID item thật, hoặc thêm chú thích "constant table" liệt kê từng n → ID để AI tra; khóa được ghi ở nhiều hàm khác nhau chỉ liệt kê các khả năng (`'I000'|'I02W'`), không tự chọn. Map *小偷作战TD*: 14 công thức trước chỉ có nguyên liệu `~ydht[n]` nay ra đúng ID/tên item. (2) Bảng thông tin chi tiết ở tab Ghép đồ luôn cao bằng cả vùng cây, nội dung dài thì cuộn bên trong. Có `tests/test_v413.py` và `tests/test_popup_height413.py`.

**v4.12:** thử với 7 map RPG tải từ kk-fetcher (1.27 DZ): (1) map KKWE có `war3map.j` chỉ là stub + nhiều script "mồ côi" không tên —
nay chọn đúng script JASS thật (ưu tiên JASS có `function main`, trước Lua rò rỉ/loader); (2) các file Lua không tên (mồ côi) được đưa
vào Ghép đồ và quét AI; (3) bộ kiểm tra kết quả AI chấp nhận ID có thật khi tên AI trả về khớp duy nhất tên trong DB và có trong
văn bản đã gửi (trước đó từ chối oan 34/35 công thức ở *Dao Dao Ci Sha*). (4) Dịch AI: đọc được JSON khi Grok CLI nói thêm lời giải thích/suy nghĩ (trước đó lô bị chia nhỏ thử lại mãi → chậm, tốn tiền), ghi log khi phản hồi lỗi; bỏ dấu cách AI chèn sau xuống dòng `|n`; ước tính chi phí Grok CLI hiệu chỉnh theo 5 lần chạy thật (~17k token cố định mỗi lần gọi + token suy nghĩ). (5) Ghép đồ AI: công thức AI bị loại chỉ vì bằng chứng không trích nguyên văn nhưng giống hệt công thức backend (cùng kết quả, nguyên liệu, số lượng) → tính là XÁC NHẬN. Có `tests/test_v412.py` (20 test).

**v4.11:** sơ đồ ghép đồ kéo & phóng to được — **kéo chuột trái** (chỗ trống hoặc bắt đầu trên icon, quá ~6 px) để di chuyển cây
(con trỏ bàn tay mở/nắm), **lăn chuột** để phóng to/thu nhỏ quanh con trỏ (20%–400%; Shift+lăn = cuộn ngang). Thanh zoom góc
dưới-trái: − / % / + / **Vừa khung** / **100%**; phím Ctrl+= / Ctrl+− / Ctrl+0 (100%) / Ctrl+9 (vừa khung); **nháy đúp chỗ trống** = vừa khung.
Bấm icon (không kéo) vẫn mở bảng thông tin; zoom/vị trí giữ nguyên khi bảng neo bên phải mở, về 100% khi đổi item gốc.
Xuất PNG luôn là cả cây ở 100% bất kể đang zoom. Thanh cuộn và phím mũi tên vẫn dùng được.

**v4.10:** sửa lỗi thoát mã 9 (luồng nền còn chạy khi đóng — nay dừng/chờ hết luồng, xoá file chương campaign tạm);
tách chuỗi Dịch AI trên script xuống dòng kiểu CR (campaign cũ) từ ~115 s còn <1 s; Ghép đồ: nâng cấp trong vòng lặp duyệt
người chơi (YDWE `loop … X[i]`) được tính **chắc chắn** (Con Đường Chinh Trình 1809 dòng medium → high); nhận hàm bọc bị đổi
tên (map tối ưu: `BJu`/`BJZ` = UnitHasItemOfTypeBJ/GetItemOfTypeFromUnitBJ), xoá theo ô sau khi kiểm tra item → nguyên liệu
là item đã kiểm tra (độ tin vừa, ghi chú ô), biến cục bộ YDWE `SaveItemHandle/LoadItemHandle`, hàm trừ N charge của map
(vd `XG_RemoveUnitItem`), `UnitRemoveItemSwapped`+`RemoveItem` cùng item chỉ tính 1; đối chiếu AI không còn báo "mâu thuẫn"
khi backend chỉ có công thức động hoặc AI chỉ mô tả / thêm cách khác (Kiếp Nạn TPT3: 42 → 1, Chinh Trình Chi Lộ 3: 22 → 4).

**v4.9 Ghép đồ (thử trên 50 map):** gom các nhánh "động" (nguyên liệu chưa rõ) của cùng một hàm thành **Quy tắc động**
(liệt kê các kết quả có thể) thay vì hàng trăm dòng "?"; nhận `IsItemOwned(GetItemOfTypeFromUnitBJ(...))`, `not F()`,
mảng hằng `set udg_X[k]='ID'` + `GetManipulatedItem()`; Quét AI gửi riêng các dòng `YDWENewItemsFormula`, rút gọn code
(lean: bỏ dòng nhiễu, `LoadInteger(...)` → `L.Integer[k]`) — Chinh Trình Chi Lộ 3 từ 98 xuống 47 request; map viết bằng
**Lua** (plugin_main.lua / `exec-lua:`) được tìm file Lua theo `require`/`package.path` và gửi cho AI, tab Ghép đồ cảnh báo
khi logic nằm trong Lua; thanh trạng thái hiện **ước tính số request Quét AI**; mở được **campaign .w3n** (chọn chương).

**v4.8 Ghép đồ:** nhận thêm công thức kiểu YDWE / đổi đồ ở shop (tỉ lệ, vàng, gỗ) / SLK Sellitems, và **bảng công thức đăng ký
trong script** kiểu *The World RPG* (`call ADD(ADD(REG(kết quả), nguyên liệu, số lượng), …)`, vJASS struct Recipe đã rút gọn tên) —
backend nhận dạng theo hình dạng hàm nên không phụ thuộc tên hàm. Quét AI gửi luôn bảng này (rawcode `$49303055` → `'I00U'`,
hằng số id được thay giá trị), Grok CLI được nhắc không dùng tool (tránh lỗi hết lượt), chi phí lấy đúng số CLI báo,
danh sách model Grok CLI đọc từ `grok models`.

**v4.7: ⚙ Tuỳ chọn → "✦ Cài đặt AI…"** — một chỗ duy nhất để cấu hình nhà cung cấp, API key, model và giá:
- **Nhà cung cấp & key:** Grok CLI (có sẵn, không xoá được), xAI API, DeepSeek (W&B), Tuỳ chỉnh (OpenAI-compatible).
  Được thêm **nhiều tài khoản cùng loại** (vd "xAI API", "xAI API 2"), mỗi tài khoản một key riêng, mã hoá Windows DPAPI
  trong hồ sơ người dùng (%APPDATA%\WC3RPGAnalyzer\ai_keys). Chỉ hiện **4 ký tự cuối** (••••a1b2). Key không bao giờ ghi
  vào file cài đặt, log hay map. Mỗi tài khoản có danh sách model + giá in/out (USD / 1M token) riêng, lấy danh sách
  model bằng GET /models (không tốn tiền), nút "Thử kết nối".
- **Model cho từng việc:** Dịch map và Quét ghép đồ có **model chính + model dự phòng** riêng và **trần chi phí mặc định**
  riêng (Dịch 2 USD, Ghép đồ 1 USD; sửa được cho từng lần chạy). Model chính lỗi (hết hạn mức 402, giới hạn tốc độ 429,
  lỗi máy chủ 5xx, lỗi mạng, key sai, model không tồn tại) → thử lại tối đa 2 lần (429 chờ theo Retry-After, tối đa 30 s)
  rồi **tự chuyển sang dự phòng** cho phần còn lại của lần chạy, ghi dòng "CHUYỂN SANG MODEL DỰ PHÒNG" vào log.
  Trần chi phí tính trên tổng cả hai model; bản dịch / kết quả quét của cả hai model đều dùng lại từ cache.
- Trang Dịch AI và hộp thoại Quét AI chỉ hiện một dòng gọn (model · key ••••xxxx · giá · dự phòng) + "⚙ Đổi trong Cài đặt AI".
- **Mô phỏng = 0 USD** (không gọi AI, không tính tiền giả lập).
- Bản 4.7 bắt đầu cài đặt mới, **không** nhập cài đặt / key của bản 4.5–4.6.
- Ghép đồ: dấu "✓ AI xác nhận" được lưu vào craft_recipes.json (mở lại map vẫn còn); bảng thông tin trên cây rộng
  (vd KVCT) tự neo sang cột bên phải khi không có chỗ nổi mà không che node.

**v4.6: tab "⚒ Ghép đồ"** — sơ đồ hoá công thức ghép đồ: cây từ thành phẩm xuống nguyên liệu (node = biểu tượng item),
bấm biểu tượng để xem nguồn (shop / rơi / quest / trigger), tổng nguyên liệu gốc và "dùng để chế"; xuất PNG; quét AI cả map
và đối chiếu với backend; sửa tay lưu theo map — xem mục *Ghép đồ (v4.6)*.

**v4.5: tab "✦ Dịch AI"** — dịch chữ trong map sang tiếng Việt bằng AI (Grok CLI, xAI API, DeepSeek hoặc API tương thích OpenAI),
duyệt từng dòng rồi lưu thành **`<tên map>_VI.w3x`** (không bao giờ ghi đè map gốc); chạy được cả map GRT như KVCT — xem mục *Dịch AI (v4.5)*.

**v4.4.3:** mở được map "mã hoá" kiểu **Protect by GRT** (vd. *Kiếm Vũ Cửu Thiên v3.195*): header MPQ bị ghi rác
(`header_size`, `format_version`=54, `archive_size` sai), có user-data header `MPQ\x1b` giả, header thật dời vào giữa file,
bảng block đặt **trước** header (offset "âm" 32-bit), thêm 1 header giả ở cuối, không có `(listfile)`. Tool giờ đọc header như
chính Warcraft III (chỉ dùng trường 32-bit, cộng offset modulo 2³²) nên phân tích / sửa / lưu bình thường; map lưu ra là MPQ chuẩn
(mọi file, kể cả file chưa biết tên, được chép nguyên). Lưu ý: script vẫn bị *đổi tên biến/hàm* (obfuscate) — đó không phải mã hoá
nên không khôi phục được tên gốc, nhưng vẫn đọc/tìm/sửa được.

**v4.4.2:** trang ability có mục **Dùng bởi (N)** ở cuối trang (cả chế độ Xem và Chỉnh sửa): mọi hero / unit / item gắn
ability đó (item qua `iabi`, unit qua `uabi`, hero qua `uhab`), mỗi dòng có icon · tên · ID · loại — bấm để mở object đó ở tab
Unit / Item (giữ nguyên chế độ đang xem / sửa). Các ID trong cảnh báo *“⚠ Ability này dùng chung cho …”* và trong thẻ ability
gắn kèm của item cũng bấm được. Sửa lỗi nội dung giữa bị tràn sang phải / nằm dưới thanh cuộn ở cửa sổ hẹp (dòng đường dẫn icon
dài nay rút gọn “…”, di chuột để xem đủ); ô ability của unit gọn hơn để cột phải không tràn ở 1280 px.

**v4.4.1: giao diện vừa màn hình nhỏ / Windows phóng to (125–150%)** — mở toàn màn hình, vừa 1920×1080 @150% (1280×720),
1536×864, 1024×640: hàng tab không còn 2 nút trượt ◂ ▸, tên tab không bị cắt (“Tệp trong map” → “Tệp map”); **Xuất đầy đủ /
Quét sâu / Mở thư mục kết quả** gom vào nút **⚙ Tuỳ chọn** trên header; công tắc **Xem | ✎ Chỉnh sửa** chuyển lên header.
Trang sửa tự co: thanh công cụ xuống dòng, ô chỉ số tự đổi số cột, cột trái/phải hẹp lại khi cửa sổ < 1200 px, không ô nào
bị cắt ngang; ô trống hiện “—”. **Bỏ các nút chỉnh nhanh** (−/+, −10% / +10% / ×2 / = gốc, × Nhân %) — chỉ gõ giá trị (ô nhập
rộng hơn); vẫn giữ Điền dần, Chép cấp, Dán Excel, Hoàn tác, Xem trước. Bảng Thay đổi hiện chữ sạch (bỏ mã màu `|c…|r`).
Sửa nhanh ability: khối “Áp dụng cho / Điền dần” xếp thẳng cột; ability 1 cấp ẩn biểu đồ.

**v4.4: trang sửa mới** (kết hợp 3 mock-up) — hero dạng "bảng nhân vật" (STR/AGI/INT, ô chỉ số), lưới cấp cho
ability (field × cấp, sửa nhanh nhiều cấp, điền dần, biểu đồ), item hiện ability gắn kèm + tổng chỉ số + gợi ý sửa tooltip,
bảng **Thay đổi** chung bên phải (cũ → mới, hoàn tác từng dòng, chặn lưu khi còn giá trị lỗi) — xem mục *Trang sửa (v4.4)*.


## Mod Menu (v4.25)

Nhúng một **Mod Menu** vào map (chỉ map JASS đọc được `war3map.j`; map Lua / map mã hóa nặng không có tên script sẽ báo lỗi rõ ràng). Map xuất ra là file mới, mặc định `wc3_output/<tên_map>_data/<tên_map>_MOD_1311.w3x` (hoặc `_MOD_127.w3x`); map gốc không bị ghi đè (tool kiểm tra SHA-1 trước/sau). Chỉ dành cho **chơi solo / test map** — map có trigger chống gian lận riêng vẫn có thể phát hiện.

**Giao diện:** mở map → tab **🎮 Mod Menu** → chọn *Phiên bản WC3* (`1.31.1 (Frame UI)` / `1.27 DZ (Dialog)`), *Phím tắt* (1.31.1: F5–F12, INSERT, HOME, END, DELETE, PAGEUP, PAGEDOWN, TAB; mặc định F7), tùy chọn *Thêm item/unit gốc của WC3* (cần `assets/wc3_builtin.zip`) và *Chữ không dấu* (khi font game không hiện được tiếng Việt) → xem số item/unit → **Xuất map có Mod Menu**.

**CLI:**

```
python wc3_modmenu.py MAP.w3x --version 1311 --hotkey F7 [--builtin] [--ascii-ui] [-o OUT.w3x]
python wc3_rpg_analyzer.py --cli MAP.w3x --mod-menu 127 [--mod-builtin] [--mod-ascii] [--mod-out OUT.w3x]
```

| | 1.31.1 (Frame UI) | 1.27 DZ (Dialog) |
|---|---|---|
| Mở / đóng | phím tắt (mặc định F7) hoặc chat `-mod` | ESC hoặc chat `-mod` |
| Chỉ số unit đang chọn | HP tối đa, Mana tối đa, Sát thương cơ bản, Tốc độ đánh (thời gian hồi đòn, ≥ 0,05 s), Giáp, Tốc độ chạy (0–522), STR/AGI/INT/Level (chỉ Hero). Nút `-`/`+` theo *Bước* (1/10/100/1000) hoặc nhập số rồi **Đặt**/Enter; giá trị hiện tại đọc lại ngay | STR/AGI/INT/Level (Hero), Tốc độ chạy (nút cộng/trừ theo Bước), Hồi đầy HP & Mana. HP/Mana tối đa, sát thương, tốc độ đánh, giáp **cần native Blz\* của 1.31.1** nên không có trên 1.27 |
| Item / Unit | toàn bộ danh mục, 10 dòng/trang, ô lọc theo tên hoặc rawcode; bấm dòng = `CreateItem` / `CreateUnit` tại vị trí unit đang chọn; Unit có chọn chủ (Người chơi / Neutral Hostile / Neutral Passive) | 7 dòng/trang; lọc bằng chat `-mod item <từ khóa>` / `-mod unit <từ khóa>` |
| Chat nhanh | `-mod stats`, `-mod item <từ>`, `-mod unit <từ>`, `-mod owner`, `-mod str/agi/int/lvl/ms <số>`, `-mod hp/mp <số>` (= HP/Mana tối đa), `-mod dmg/cd/armor <số>` | giống bên trái; `-mod hp/mp <số>` đặt HP/Mana **hiện tại** |

**Kỹ thuật:** mọi biến/hàm sinh ra có tiền tố `wc3mm_`; globals chèn trước `endglobals`, các hàm chèn ngay trước `function main`, cuối `main()` thêm `call ExecuteFunc("wc3mm_Init")` (luồng mới, không dồn op-limit của main). Danh mục item/unit lấy từ object data `w3t`/`w3u` + SLK/txt của map (tên TRIGSTR giải bằng `wts`, bỏ mã màu `|c…|r`, escape `"`/`\`), chia thành các hàm 150 mục nạp bằng `ExecuteFunc`; lọc/tìm kiếm cũng chạy theo khối 100 mục → map 1.000–5.000 item/unit không chạm op-limit. Giới hạn mảng JASS: 1.27 tối đa 8.000 mục/loại, 1.31.1 tối đa 30.000. Bản 1.31.1 dựng toàn bộ giao diện bằng `BlzCreateFrameByType` (template có sẵn `EscMenuBackdrop`, `ScriptDialogButton`, `EscMenuEditBoxTemplate`) nên không cần file `.fdf`/`.toc`. Trên Linux, code sinh ra được kiểm tra bằng `pjass` (`wc3tr/data/pjass` + `common/blizzard` của 1.31.1 hoặc 1.27). Test: `tests/test_modmenu.py`.

**Thử trong game:** (1) xuất map với phiên bản đúng với game đang chơi; (2) chép map vào `Maps\Download` (hoặc thư mục map của nền tảng DZ) rồi chơi solo / Test Map; (3) chọn 1 unit → 1.31.1 bấm **F7** (hoặc gõ `-mod`), 1.27 bấm **ESC** (hoặc gõ `-mod`); (4) thử sửa chỉ số, tạo item/unit, lọc danh sách.

## Dùng bản .exe (không cần cài Python)

File `WC3_RPG_Analyzer.exe` (~26.6 MB, 1 file duy nhất, đã đóng gói sẵn Python 3.11 + PySide6/Qt 6.8 (chỉ QtCore/QtGui/QtWidgets) + mpyq
+ Pillow 11.3 (chỉ phần giải mã ảnh) + `assets\wc3_builtin.zip` (icon + dữ liệu gốc WC3 1.31.1, ~3.2 MB)
+ `wc3_fields.json` + font). Bản exe chỉ có giao diện Qt mới (không kèm tkinter).

- **Mở giao diện**: nhấp đúp `WC3_RPG_Analyzer.exe` → *Chọn map* → *⚔ PHÂN TÍCH*.
- **Kéo thả**: kéo file `.w3x`/`.w3m` thả lên biểu tượng exe **hoặc thả thẳng vào cửa sổ đang mở** → tự phân tích map đó.
- **Dòng lệnh** (không mở cửa sổ):

  ```
  WC3_RPG_Analyzer.exe --cli "D:\Maps\map.w3x"
  WC3_RPG_Analyzer.exe --cli "D:\Maps\map.w3x" --all      (xuất đầy đủ)
  ```
  Các tuỳ chọn CLI giống `wc3_extract.py` (`--all`, `--deep`, `-o thư_mục`, `--fields file.json`...).
  Vì exe là ứng dụng cửa sổ, nếu không thấy log in ra console thì xem `wc3_output\last_cli_log.txt`.
- **Kết quả** được lưu trong thư mục `wc3_output\` **cạnh file exe** (không phải thư mục tạm), ví dụ
  `D:\Tools\wc3_output\<tên_map>_data\`. Hãy để exe ở thư mục bạn có quyền ghi (không để trong `C:\Program Files`).
- **Sửa bảng tên field**: đặt một file `wc3_fields.json` cạnh exe — file này được ưu tiên hơn bản đóng gói bên trong.
- Lần chạy đầu mất vài giây (exe một file phải tự giải nén vào thư mục tạm trước khi chạy).

**Windows SmartScreen**: exe không có chữ ký số nên Windows có thể hiện "Windows protected your PC".
Bấm **More info** (Thông tin thêm) → **Run anyway** (Vẫn chạy).

**Phần mềm diệt virus báo nhầm**: exe tạo bằng PyInstaller chế độ `--onefile` đôi khi bị một số antivirus báo nhầm
(false positive) vì cơ chế tự giải nén. Mã nguồn đầy đủ nằm trong gói này; nếu lo ngại, hãy chạy bằng Python
(`run_gui.bat`) hoặc tự build lại exe như dưới đây, và có thể thêm thư mục chứa exe vào danh sách loại trừ của antivirus.

### Tự build lại exe trên Windows

Cần Python 3.11/3.12 (64-bit) trong PATH. Trong thư mục tool, chạy:

```
build_exe.bat
```
Script sẽ `pip install pyinstaller mpyq PySide6-Essentials==6.8.3 Pillow==11.3.0` rồi build theo `WC3_RPG_Analyzer.spec` (onefile, windowed, icon `assets\wc3.ico`,
kèm `wc3_fields.json` và `assets\fonts`; bỏ các module Qt không dùng, translations, opengl32sw, OpenSSL để exe nhỏ).
Ghim PySide6 6.8.3 vì Qt ≥ 6.9 cần `icuuc.dll` của Windows 10 1903+ (không có trên Wine/Windows cũ); 6.8.3 chạy được cả hai. Kết quả: `exe_out\WC3_RPG_Analyzer.exe`.
Lệnh tương đương: `python -m PyInstaller --clean --noconfirm --distpath exe_out --workpath exe_work WC3_RPG_Analyzer.spec`.

**`assets/wc3_builtin.zip` là tuỳ chọn khi build.** Clone sạch từ GitHub **không có** file này (gói chứa icon + dữ liệu gốc của game,
không đưa vào repo; `*.zip` nằm trong `.gitignore`). `WC3_RPG_Analyzer.spec` kiểm tra file trước khi đóng gói:

- **Không có** → build vẫn chạy bình thường; PyInstaller in cảnh báo
  `[spec] CANH BAO: khong co assets/wc3_builtin.zip (tuy chon) -> build tiep KHONG co goi icon goc ...` kèm lệnh tạo gói.
  Exe tạo ra vẫn chạy; icon gốc của game hiện bằng chữ cái, GUI ghi *không có gói icon gốc đi kèm (tùy chọn)* ở thanh icon.
- **Có** → gói được đóng gói vào exe như trước, spec in `[spec] assets/wc3_builtin.zip: co -> dong goi ...`.

Muốn exe có icon gốc: tự tạo gói từ bản Warcraft III 1.31.1 **của bạn** (xem mục *Gói icon + dữ liệu gốc đi kèm*):

```
python tools/build_builtin_pack.py "D:\Games\Warcraft 1.31.1" assets/wc3_builtin.zip
```

rồi build lại. **Không** commit / đưa gói này lên repo.

## Cài đặt (Windows) — chạy từ mã nguồn Python

1. Cài Python 3.9+ từ <https://www.python.org/downloads/> (tick **Add python.exe to PATH**).
   Cài giao diện mới: `pip install -r requirements.txt` (PySide6-Essentials + mpyq + Pillow). Không cài PySide6 thì tool tự dùng giao diện tkinter cũ; không cài Pillow thì không có icon (hiện chữ cái).
2. (Tuỳ chọn) cài `mpyq` làm bộ đọc dự phòng:

   ```
   pip install mpyq
   ```

   Tool **vẫn chạy khi không có mpyq** (bộ đọc MPQ tự viết `wc3_mpq.py` chỉ dùng thư viện chuẩn).

## Chạy

**GUI** — bấm đúp `run_gui.bat`, hoặc:

```
python wc3_rpg_analyzer.py          (giao diện Qt mới; tự lùi về tkinter nếu chưa cài PySide6)
python wc3_rpg_analyzer.py --tk     (ép dùng giao diện tkinter cũ = python wc3_rpg_analyzer_tk.py)
```
Chọn map (hoặc kéo-thả file `.w3x`/`.w3m` vào cửa sổ) → **⚔ PHÂN TÍCH** → xem các tab:

| Tab | Nội dung |
|---|---|
| Unit · N | danh sách bên trái (chữ cái đầu, tag **HERO**, ô tìm theo ID/tên/mô tả, nút **Chỉ hero**, sắp xếp ID / Tên / Số ability); thẻ chi tiết bên phải: ô chỉ số (Máu, Mana, Giáp, Sát thương, Hồi chiêu, Tầm, Tốc chạy, Thuộc tính chính), thanh **STR/AGI/INT** (độ dài theo tỉ lệ), **kỹ năng hero** + **ability thường** dạng thẻ `RAWID Tên` + mô tả — **bấm thẻ để nhảy tới ability đó** |
| Item · N | danh sách + thẻ mô tả (dòng `[+25] ATTACK`… tô vàng) |
| Ability · N | danh sách + mô tả + **các unit có ability này** (bấm để mở unit) |
| Script | xem script (QPlainTextEdit, mượt với file 4 MB), số dòng, tô màu JASS, tự **thụt lề** khi hiển thị (file xuất ra không đổi); ô tìm: Enter = kết quả tiếp, Shift+Enter = trước, `Aa`, `Regex`, `Nguyên từ`, nút ‹ ›, hiển thị `n / tổng · dòng` |
| Tệp map | file tìm thấy / lỗi (tuỳ chọn hiện cả file không có), kích thước, bộ đọc, ghi chú |
| Báo cáo | báo cáo trích xuất đầy đủ |
| Nhật ký | log tiến trình, cảnh báo |

Mỗi thẻ Unit/Item/Ability có mục **TRONG SCRIPT**: số lần rawcode xuất hiện trong script (cả dạng `'A02B'` và `$41303242`)
và nút **Tìm trong Script ›**. Header hiển thị tên map với màu gốc trong game (`|cFFRRGGBB`) và tác giả; thanh dưới cùng
hiện trạng thái, số dòng/hàm của script và thư mục kết quả. Nút **Mở thư mục kết quả** mở thư mục output.
Phân tích chạy trong **QThread** nên cửa sổ không bị đơ (sau khi xong, nạp dữ liệu vào các tab mất ~0,5 s).
Hai tuỳ chọn (nút **⚙ Tuỳ chọn** trên header): *Xuất đầy đủ* (tắt mặc định — xem phần output) và *Quét sâu* (khôi phục block không có tên).

Font nhúng sẵn trong `assets/fonts` (giấy phép SIL OFL 1.1 / DejaVu, xem `assets/fonts/README_FONTS.txt`):
Alegreya SC cho nhãn tiếng Việt, Alegreya Sans cho nội dung, Cinzel chỉ cho chữ Latin không dấu (Cinzel không có dấu tiếng Việt),
IBM Plex Mono cho script/raw ID, "WC3 Symbols" (subset DejaVu Sans) cho ký hiệu ⚔ ⚑ ❖ ✓.

**CLI**

```
python wc3_extract.py map.w3x
python wc3_extract.py map.w3x -o ket_qua --all --deep --fields wc3_fields.json
```
Hoặc kéo-thả map lên `run_cli.bat`. Tuỳ chọn: `-o` thư mục gốc output (mặc định `wc3_output`), `--all` xuất đầy đủ (mọi file, kể cả import),
`--deep` quét block không tên, `--fields` file JSON dịch field ID thêm, `--no-mpyq`, `-q`.

## Cấu trúc output

**Mặc định (chế độ gọn)** — chỉ danh sách tối giản, dễ đọc:

```
wc3_output/<tên_map>_data/
├─ summary.txt                  tóm tắt ngắn: tên map, script, số item/unit/ability, danh sách file
├─ script/war3map.j             (và/hoặc war3map.lua)
├─ item/items.csv   items.txt
├─ unit/units.csv   units.txt
└─ ability/abilities.csv   abilities.txt
```

Mỗi danh sách có **đúng 3 trường: `id`, `name` (tên), `description` (mô tả)**, mỗi raw ID một dòng, sắp theo ID:

- **CSV**: UTF-8 có BOM, cột `id,name,description,icon` (mở thẳng bằng Excel); xuống dòng trong mô tả thành dấu cách.
  Cột cuối `icon` = đường dẫn icon (vd. `ReplaceableTextures\CommandButtons\BTNMage.blp`); file TXT không có icon.
- **TXT**: mỗi mục một khối, cách nhau một dòng trống:
  ```
  [I004] Iron Sword [Sword LvL - 1]
    An equipment used in human wars
    [+25] ATTACK
  ```

**Riêng danh sách unit** có thêm chỉ số, ability và đánh dấu hero (vẫn gọn, trường rỗng/0 vô nghĩa bị ẩn):

```
[H00X] [HERO] Tier 1 - Mage Class
  HP 100 | Giáp 0 | Dmg 2-8 | CD 1 | Range 150 | Speed 440
  STR 1 | AGI 1 | INT 1 | Chính: AGI
  Ability: AInv Inventory, A02B The Mage
  Hero ability: A02A Thunder Strike, A02Q Ice Shield, A02R Fire Driving, A02P Astral Destruction
  Mystical Hero, adept at ranged assaults. ...
```

- `units.csv` cột: `id,name,hero,hp,mana,armor,damage,cooldown,range,speed,str,agi,int,primary,abilities,ability_ids,hero_abilities,hero_ability_ids,description,icon`
  (`hero` = Có/Không; `str/agi/int` dạng `22 (+2.7)` = gốc (+mỗi cấp)).
- Nguồn chỉ số (object data `w3u` ghi đè SLK; unit custom kế thừa từ unit gốc):

  | Chỉ số | SLK (cột) | object data |
  |---|---|---|
  | HP | UnitBalance `HP` | `uhpm` |
  | Mana | UnitBalance `manaN` | `umpm` |
  | Giáp | UnitBalance `def` | `udef` |
  | Dmg (min–max) | UnitWeapons `dmgplus1 + dice1` … `dmgplus1 + dice1×sides1` | `ua1b`, `ua1d`, `ua1s` |
  | CD / Range | UnitWeapons `cool1` / `rangeN1` | `ua1c` / `ua1r` |
  | Speed / Lv | UnitBalance `spd` / `level` (Lv chỉ hiện cho unit thường) | `umvs` / `ulev` |
  | STR/AGI/INT (+mỗi cấp), Chính | UnitBalance `STR,AGI,INT,STRplus,AGIplus,INTplus,Primary` | `ustr,uagi,uint,ustp,uagp,uinp,upra` |
  | Ability / Hero ability | UnitAbilities `abilList` / `heroAbilList` | `uabi` / `uhab` |

  Dmg là sát thương gốc trong dữ liệu (chưa cộng thuộc tính chính của hero / upgrade).
- Tên ability lấy từ danh sách ability đã gộp của map (+ vài ability mặc định như `AInv Inventory`); ID không tìm được tên thì hiện ID thô.
- **Hero**: chữ cái đầu của raw ID (của unit gốc nếu là unit custom) viết hoa — quy ước WC3 — **và** có thuộc tính hero
  (STR/AGI/INT hoặc Primary) trong SLK/object data. Trường hợp hai cách lệch nhau được ghi trong Log.
- GUI: bảng Unit có thêm cột Hero, HP, Mana, Dmg, Giáp, ô **Chỉ hero**; bấm 1 dòng để xem chỉ số + ability đầy đủ.

Cách gộp mỗi ID (nguồn sau ghi đè nguồn trước):
1. SLK (`ItemData.slk`, `UnitData/UnitUI/UnitBalance/UnitWeapons/UnitAbilities.slk`, `AbilityData.slk`) — lấy danh sách ID;
2. `Units\*Strings.txt` / `*Func.txt` — `Name`, `Ubertip`, `Tip`, `Description` (giá trị nhiều cấp `"lv1","lv2"` → lấy cấp 1);
3. object data `war3map.w3t / w3u / w3a` — tên (`unam` / `anam`), tooltip mở rộng (`utub` / `aub1`), tooltip (`utip` / `atp1`), `ides`;
   ability lấy cấp 1; object custom kế thừa tên/mô tả của object gốc nếu không sửa. `TRIGSTR_xxx` được giải bằng `war3map.wts`.

Mô tả ưu tiên tooltip mở rộng (Ubertip) → Description → Tip. Bỏ hậu tố editor (EditorSuffix/`ansf`).
Văn bản được làm sạch: bỏ mã màu `|cAARRGGBB` / `|r`, `|n` và `\n` thành xuống dòng (TXT) hoặc dấu cách (CSV), gộp khoảng trắng, bỏ ngoặc kép bao ngoài;
giữ nguyên số và placeholder kiểu `<A001,DataA1>`. Mục không có cả tên lẫn mô tả bị bỏ.

**Chế độ đầy đủ** (GUI: ⚙ Tuỳ chọn → **Xuất đầy đủ**; CLI: `--all`) — thêm vào cấu trúc trên:

```
├─ item/chi_tiet/  unit/chi_tiet/  ability/chi_tiet/
│     war3map.w3t|w3u|w3a                file object data thô
│     <loại>_objectdata.json / .txt      object data đã parse đầy đủ (mọi field, level, data pointer)
│     <loại>_slk.csv                     các SLK liên quan gộp theo ID (mọi cột)
│     <loại>_strings.json                *Strings.txt / *Func.txt gộp theo ID (mọi khoá)
├─ raw/                 MỌI file trích được (giữ đường dẫn): terrain, doo, shd, wpm, blp, tga, file import…
├─ other/               w3b/w3d/w3h/w3q (json+txt), wts.json, w3i.json, slk/*.csv (mọi SLK)
├─ icons/unit|item|ability/<id>.png   icon PNG 64×64 của từng object (xem mục Icon)
├─ report.txt           báo cáo trích xuất chi tiết
└─ report.json          báo cáo dạng máy đọc
```

Mỗi lần phân tích, trong thư mục kết quả của **riêng map đó** chỉ những file do tool ghi ở lần trước mà lần này không còn ghi
mới bị xoá (theo danh sách ẩn `.wc3_generated.json`), nên không còn file cũ lẫn vào
(các thư mục/map khác trong `wc3_output` không bị đụng). Tên thư mục lấy từ tên file map (ký tự lạ → `_`);
`wc3_output` tính theo thư mục hiện hành, giống v2.

**File bạn tự thêm được giữ nguyên (v4.25):** file bạn tự bỏ vào thư mục kết quả (ghi chú, bản xuất riêng…), `craft_recipes.json`
(công thức sửa tay) và mọi file không phải do tool ghi **không bao giờ bị xoá** khi phân tích lại. Thư mục kết quả tạo bởi bản cũ
(chưa có `.wc3_generated.json`) thì lần phân tích đầu bằng bản mới không xoá gì cả.

**Hai map cùng tên file (v4.25):** trước đây `A\MyMap.w3x` và `B\MyMap.w3x` cùng ghi vào `wc3_output/MyMap_data/`, map phân tích sau
xoá/ghi đè kết quả của map trước. Nay mỗi map có **một thư mục kết quả ổn định riêng**:

- Map đầu tiên được phân tích (hoặc thư mục cũ chưa có dấu chủ sở hữu) dùng `wc3_output/<tên_map>_data/` như trước, nên cache /
  `craft_recipes.json` cũ vẫn được dùng lại.
- Nếu `<tên_map>_data/` đã thuộc **map khác** (ghi trong file ẩn `.wc3_map_source.json` = đường dẫn đầy đủ của map), map thứ hai dùng
  `wc3_output/<tên_map>__<mã băm đường dẫn>_data/` (8 ký tự đầu của SHA-1 đường dẫn tuyệt đối; dài hơn nếu hiếm khi trùng).
- Cùng một map (cùng đường dẫn) luôn ra cùng một thư mục, dù phân tích bao nhiêu lần hay theo thứ tự nào. Tab Ghép đồ và các tab khác
  cũng dùng chung quy tắc này.

## Ghép đồ (v4.6)
* **Backend tĩnh** (`wc3_craft.py`): map JASS kiểu GUI/Dota — dựng cây if/loop, gỡ hàm điều kiện, gom khối "cho item" + "xoá item"
  → công thức (nhặt đủ → ghép / dùng item ở khu vực / nâng cấp / ngẫu nhiên), đếm đúng số lượng (2× cùng loại), gắn độ tin cậy.
  Mô tả cuộn "(Recipe)" dùng để đối chiếu. Map kiểu KVCT (item là level của ability, công thức trong tooltip "Công thức:")
  — đọc tooltip nhiều level (tách dấu phẩy có ngoặc kép), chuỗi "X cấp k" → sản phẩm "X cấp k+1" (suy luận, "cần xác nhận").
* **Nguồn item:** shop (`usei` trong w3u, `AddItemToStock`), rơi (`RandomDistAddItem`/`UnitDropItem`), quest/trigger
  (`CreateItem…`), đặt sẵn trên map, text `Untip` ("Rơi từ…", "Mua tại…").
* **Tab:** danh sách (Thành phẩm / Trung gian / Cần xác nhận / Tất cả + tìm), cây biểu tượng (nháy đúp mở/thu nhánh,
  chuột phải: sửa / chọn công thức khác), bảng nổi tự chọn chỗ ít che node nhất, **⬇ Xuất PNG** toàn bộ cây.
* **✦ Quét AI…** (`wc3_craft_ai.py`): dùng chung nhà cung cấp / key (DPAPI, nhập ở tab Dịch AI) / cache SQLite với Dịch AI;
  cắt đoạn theo khối quanh lệnh cho/xoá item (hoặc bản ghi tooltip), ước tính chi phí, **trần chi phí kiểm tra trước mỗi lượt**.
  Kết quả AI bị loại nếu ID không có thật trong map hoặc không có trong đoạn đã gửi, tên không khớp, số lượng ngoài 1–99,
  bằng chứng không phải trích nguyên văn. Bảng đối chiếu: Trùng / Khác / AI bổ sung / Bị loại / AI không thấy, chọn nhận rồi áp dụng.
  "Mô phỏng" = không gọi AI, không tốn tiền.
* **Sửa tay:** lưu ở `wc3_output/<tên map>_data/craft_recipes.json`; tự nạp lại khi mở map; bản sửa tay luôn thắng
  khi quét lại / quét AI; "Khôi phục bản backend" để bỏ.
* Sửa lỗi: đếm dòng script có `\r` rời; tooltip ability nhiều level bị gộp thành một khối.

## Dịch AI (v4.5)

Tab **✦ Dịch AI** (sau tab Nhật ký) là wizard 4 bước. Mở map bằng nút *Chọn map* + *Phân tích* như thường, tab tự tách chuỗi.
Huy hiệu cạnh tên map cho biết kiểu MPQ (vd. **GRT · đọc kiểu WC3** với KVCT). Toàn bộ đọc/ghi MPQ dùng bộ đọc/ghi của tool nên map bảo vệ GRT vẫn dịch được.
Phần tách chuỗi / kiểm tra mã dùng các module của **WC3-Viet-Translator** (nhúng trong thư mục `wc3tr/`).

**Bước 1 — Cấu hình**
- *Nhà cung cấp*: **Grok CLI** (dùng lệnh `grok` đã đăng nhập sẵn bằng `grok login`; tool chỉ gọi lệnh, không đọc thông tin đăng nhập; hiện trạng thái "có/không thấy grok trên PATH"),
  **xAI API**, **DeepSeek**, **Tùy chỉnh** (nhập Base URL kiểu OpenAI `…/v1`). Mỗi nhà cung cấp có ô *Model* riêng. Nút *Kiểm tra kết nối* **không tốn tiền** (chỉ gọi `/models` hoặc `grok --version`).
- *API key*: gõ vào ô (ẩn ký tự) rồi *Lưu key*. Key **không bao giờ hiện lại**, chỉ hiện trạng thái "đã lưu". Lưu theo từng nhà cung cấp trong thư mục hồ sơ của bạn
  (Windows: `%APPDATA%\WC3RPGAnalyzer\keys`, mã hoá bằng **Windows DPAPI** — chỉ tài khoản Windows này giải mã được). Không có DPAPI (Linux/Wine…) thì lưu file thường quyền 600 và tool nói rõ.
  Key **không bao giờ** nằm trong thư mục map / output / báo cáo / file cài đặt. Có thể dùng biến môi trường `XAI_API_KEY`, `DEEPSEEK_API_KEY`, `WC3TR_API_KEY` thay thế.
- *Nội dung cần dịch* (4 công tắc, có số chuỗi / ký tự): **Tooltip / mô tả**, **Tên** (unit, item, ability, hero), **Text trong script** (thông báo, quest, hội thoại), **Mô tả map / loading**.
  Chuỗi trông như mã/ID/khoá/đường dẫn/lệnh chat/chuỗi so sánh trong trigger (vd `expuplv`, `cBac: `, `-kill`, tên unit mà script so sánh) **luôn giữ nguyên, không gửi AI**.
- *Ngôn ngữ nguồn*: tự nhận Anh / Trung. Nguồn Trung: chọn tên **Hán-Việt** hoặc **Tiếng Anh**.
- *Kiểm tra JASS*: **1.27 DZ** và **1.31.1** (mặc định cả hai), dùng kiểm tra JASS riêng của tool (mã ngoài chuỗi giữ nguyên, số chuỗi, giới hạn 1023 byte/chuỗi,
  hàm gọi so với `common.j`/`blizzard.j` của từng bản). Có `pjass` (bản Linux đi kèm trong `wc3tr/data`, hoặc biến `PJASS_BIN`) thì kiểm tra thêm; **bản .exe Windows không có pjass** và giao diện ghi rõ điều đó.
- *Ước tính*: số chuỗi, ký tự, token, số lô, **khoảng chi phí**. *Trần chi phí*: chạm trần là **dừng hẳn** (kiểm tra trước mỗi lô: đã dùng + ước tính lô tiếp theo > trần thì không gửi).
  Giá $/1M token chỉnh được (giá DeepSeek mặc định chỉ là số tạm — hãy nhập giá thật). Giá = 0 thì trần không tính được (giao diện cảnh báo).
- *Chạy thử N chuỗi*: dịch N chuỗi rải đều để xem chất lượng trước khi chạy toàn bộ.
- *Chế độ thử (mock)*: tick ô này để chạy **không gọi AI, không tốn tiền** (bản dịch giả có thêm "ạ " để kiểm tra luồng). Dùng để thử toàn bộ quy trình.

**Bước 2 — Chạy dịch**: tiến độ, lô, token, thử lại/lỗi, chi phí so với trần, nhật ký, bản dịch mới nhất, tiến độ theo nhóm; *Tạm dừng / Tiếp tục* và *Dừng (giữ phần đã dịch)*. Chạy trong luồng riêng, giao diện không đứng.

**Bước 3 — Duyệt**: bảng *Gốc* / *Bản dịch* (nhấp đúp để sửa), lọc nhanh (⚠ Sai mã, ↔ Quá dài, ≡ Chưa dịch, ⌘ Mã/khoá, Chưa duyệt, Đã bỏ) + lọc theo nhóm + tìm.
Cảnh báo: sai mã màu `|c…|r`/placeholder/khoảng trắng đầu-cuối (**dòng sai mã không được ghi**), quá dài, chưa dịch. ✓ duyệt / ✕ bỏ (giữ bản gốc) từng dòng hoặc hàng loạt; *Dịch lại mục đã chọn*.
**Thuật ngữ** (glossary) sửa trực tiếp, *Nhập/Xuất CSV*; sửa thuật ngữ thì nút *Dịch lại N chuỗi* cho biết có bao nhiêu chuỗi liên quan. Dòng bạn tự sửa không bị dịch lại ghi đè.
Trạng thái duyệt + cache + glossary lưu **theo từng map** (`%APPDATA%\WC3RPGAnalyzer\translate\<map>-<mã>\`), mở lại map là làm tiếp được.

**Bước 4 — Kiểm tra & lưu**: kiểm tra mã/placeholder, JASS 1.27 DZ + 1.31.1, danh sách file, rồi ghi file xuất (cạnh map gốc, đổi được; hỏi trước khi ghi đè bản cũ) và **đọc lại** để so sánh từng chuỗi.
Từ v4.25 có **hai nút xuất tách bạch**:

| Nút | Ghi gì | File mặc định |
|---|---|---|
| **⬇ Chỉ xuất dòng đã duyệt** | Chỉ các dòng **đã duyệt** (✓). Dòng đã dịch nhưng **chưa duyệt** giữ nguyên chữ gốc. | `<map>_VI.w3x` (ô *File xuất*) |
| **📝 Xuất bản nháp** | Dòng đã duyệt **và** dòng đã dịch nhưng chưa duyệt — để xem trước bản dịch. | `<map>_VI_nhap.w3x` (tên trong ô *File xuất* + `_nhap`), luôn là file riêng, không đè bản `_VI` |

- Dòng bị ✕ bỏ, dòng chưa dịch, dòng sai mã và dòng bị khoá đều giữ chữ gốc ở cả hai chế độ.
- Ở chế độ *Chỉ xuất dòng đã duyệt*, lỗi mã của dòng chưa duyệt không chặn việc lưu (vì dòng đó không được ghi).
- **Cả hai chế độ không bao giờ sửa hay ghi đè map gốc**; không cho chọn map gốc làm file xuất, và bản đã duyệt không được đặt tên kết thúc bằng `_nhap`.
Ghi ra file tạm `.partial`, chỉ đổi tên khi mọi kiểm tra đạt. Tuỳ chọn xuất báo cáo CSV (`_bao_cao.csv`).

*Phạm vi*: chữ trong `war3map.wts`, `war3map.j`/`.lua`, object data (`w3u/w3t/w3a/w3h/w3q/w3b/w3d`), `war3map.w3i`, `war3mapSkin.txt`, `war3mapMisc.txt`, `Units\*Strings.txt`.
Map kiểu SLK (KVCT, The Sacrifice) để chữ hiển thị trong `Units\*Strings.txt` nên được dịch đủ; các file `.slk` chỉ chứa số liệu/ID nên **không dịch và giữ nguyên**.
*Giới hạn*: không dịch chuỗi tạo động trong script (ghép chuỗi), không dịch text trong model/bản đồ ảnh, chi phí ước tính chỉ là ước lượng (Grok CLI báo chi phí thật), tên bị script so sánh được giữ nguyên.
Kiểm thử bằng `--selftest-translate <thư mục>` (mock, không gọi AI).

## Sửa map (v4.3)

> ⚠ **Luôn giữ bản sao lưu map gốc.** Tool không bao giờ ghi đè map đang mở, nhưng hãy chép map gốc ra chỗ khác trước khi sửa,
> và **thử map đã sửa trong game** trước khi phát hành. Các bản build hiện tại **chưa được thử trong Warcraft III** (chỉ kiểm tra
> bằng bộ đọc của tool, mpyq và StormLib).

### Trong giao diện
1. Phân tích map như bình thường.
2. Ở tab **Unit / Item / Ability**, chọn object → bấm **✎ Chỉnh sửa** ở góc thẻ chi tiết.
   - **Thông số chính** (form thân thiện):
     - Unit: tên, mô tả, máu, mana, giáp, sát thương (cơ bản + số xúc xắc + mặt xúc xắc), hồi chiêu đánh, tầm đánh, tốc chạy,
       STR/AGI/INT (+ mỗi cấp), thuộc tính chính, danh sách ability và kỹ năng hero.
     - Item: tên, mô tả, tooltip, giá vàng, ability, số lần dùng.
     - Ability: tên, tooltip, mô tả, hồi chiêu, mana, vùng ảnh hưởng, thời gian. Field theo cấp sửa theo ô **Cấp** ở trên.
   - **Tất cả field**: bảng mọi field áp dụng cho object (ID, tên, giá trị, giá trị gốc trong map; lọc theo ID/tên,
     "Chỉ field đã sửa"). Nhấp đúp ô *Giá trị* để sửa — sửa được cả DataA…DataI của ability.
   - Gõ giá trị rồi **Enter** (hoặc rời ô) để áp dụng. Giá trị sai kiểu (vd chữ vào ô số, raw ID không đủ 4 ký tự) bị từ chối
     kèm thông báo đỏ. Danh sách ability: raw ID cách nhau dấu phẩy (`AInv,A02B`) — thêm/bớt bằng cách sửa danh sách.
   - Ô **viền vàng** = đã sửa; **↺** cạnh ô = hoàn tác field đó; **↺ Hoàn tác object** = bỏ mọi thay đổi của object.
     Gõ lại đúng giá trị gốc cũng tính là hoàn tác.
3. Tab **Script** → **✎ Sửa script**: sửa trực tiếp (vẫn có tô màu, tìm kiếm). Thanh phụ có **Thay** / **Thay tất cả**
   (thay nguyên văn kết quả đang tìm, dùng được với Regex/Aa/Nguyên từ), **Đến dòng**, **Kiểm tra JASS**.
   Khi sửa, chế độ *Thụt lề* tự tắt để file lưu ra chỉ khác ở những dòng bạn sửa (giữ nguyên kiểu xuống dòng CRLF của map).
4. Chân cửa sổ hiện **● Có thay đổi chưa lưu**. Bấm **Lưu map…** (góc trên phải) → chọn tên (mặc định `<map>_edited.w3x`, nếu đã có thì
   `_edited2`…). Nếu script có cảnh báo JASS (thiếu `endif`/`endfunction`…) tool hỏi lại trước khi lưu (chỉ cảnh báo, không chặn).
   Sau khi lưu có thể mở ngay map mới để kiểm tra. Đóng tool / mở map khác khi còn thay đổi chưa lưu sẽ được hỏi xác nhận.

### Trang sửa (v4.4)
Bật bằng nút **Xem | ✎ Chỉnh sửa** trên header (từ v4.4.1 chạy được từ 980 px rộng). Danh sách bên trái thu hẹp, bên phải có cột
**Kỹ năng / Sửa nhanh | Thay đổi (N)**. Header hiện **● N thay đổi chưa lưu**, **Lưu thành…** và **Lưu map**.
- **Unit / hero:** khối **STR / AGI / INT** (màu đỏ / xanh lá / xanh dương) có ô nhập và ô *mỗi cấp*, nhãn **♛ Chính**
  (bấm ☆ để đổi thuộc tính chính); dòng **Sát thương** = gốc + xúc xắc × mặt, hiện khoảng (vd `= 2 – 8`); các ô chỉ số
  (máu, mana, hồi máu, giáp, hồi chiêu đánh, tầm đánh, tốc chạy, tầm nhìn, giá…) gõ số, dòng dưới hiện ~~cũ~~ → mới ↺.
  Cột phải: ô icon **Kỹ năng hero** (`uhab`) và **Ability thường** (`uabi`) — bấm một ô để sửa nhanh ability đó ngay bên dưới
  (theo cấp), **Mở trang ability ▸** để mở lưới cấp; **+ Thêm** để thêm raw ID.
- **Ability:** **lưới cấp** (hàng = field có tên thật, cột = Cấp 1…N). Gõ / nhấp đúp để sửa. Ô vàng = đã sửa (số gốc gạch ngang
  phía trên), ô đỏ = giá trị lỗi, ô gạch chéo = map không đặt giá trị cho cấp đó. Cột **Sửa nhanh**: áp dụng cho *chỉ cấp đang chọn /
  khoảng cấp a→b / tất cả cấp*, **Điền dần** từ cấp a (giá trị x) đến cấp b (giá trị y) có **Xem trước**,
  biểu đồ gốc (nét đứt) – mới (vàng). Thanh thao tác: *Điền dần*, *Chép cấp* (chép ô cho cả hàng), *Dán Excel*
  (dán các ô cách nhau Tab/xuống dòng từ ô đang chọn). Tick *Hiện mọi field theo cấp* để xem đủ field.
- **Item:** ô giá vàng / số lần dùng / cấp item / máu item, tên – mô tả – tooltip, rồi **Ability gắn kèm**: mỗi ability một thẻ
  (× số lần gắn, mã gốc, cảnh báo **dùng chung với …** kèm tên object khác), bảng *Thuộc tính · Field · Gốc · Giá trị* sửa tại chỗ.
  Dòng **Σ Tổng … khi cầm** (vd `+25 → +45 (10×2 + 5 → 20×2 + 5)`). Khi tổng đổi mà tooltip vẫn ghi số cũ → gợi ý
  **Cập nhật tooltip** / **Bỏ qua**. Bấm vào ô giá trị mở ngăn **Sửa nhanh** phía dưới với **xem trước tooltip trong game** (màu `|c…`).
- **Bảng Thay đổi (cột phải):** gom theo object (icon, tên), mỗi dòng *field · ~~cũ~~ → mới · ↺*; bấm dòng để nhảy tới ô đó;
  **↺ Tất cả** bỏ mọi thay đổi. Dòng lỗi màu đỏ; khi còn lỗi nút **Lưu map / Lưu thành…** bị khoá và có hộp lỗi đỏ.
- **Kiểm tra giá trị:** sai kiểu (chữ vào ô số…), nhỏ hơn 0 ở field có tối thiểu 0, **tốc chạy > 522** (giới hạn của game) → lỗi đỏ,
  giữ nguyên chữ bạn gõ để sửa tiếp, **chặn lưu**. Vượt mức tối đa của World Editor (vd máu > 500000) chỉ là cảnh báo vàng — vẫn lưu được
  (map RPG hay vượt mức này).
- **Field thô:** nút **⚙ Field thô (N)** mở bảng mọi field, chuyển **Nhãn dễ đọc ↔ Field ID thô**, lọc, *Chỉ field đã sửa*.
- **Gợi ý script:** nếu rawcode xuất hiện trong `war3map.j`, thẻ hiện *Giá trị này có thể được tính trong script* (kèm số dòng)
  và nút **Xem trong Script ›**; với ability còn ghi field = 0 trong data (vd Thunder Strike: sát thương do trigger tính).
- **Lưu map** lưu thẳng ra `<map>_edited.w3x` (hoặc file đã lưu lần trước trong phiên), **Lưu thành…** chọn tên; không bao giờ ghi đè map gốc.

### Chỉ số thật của item / kỹ năng (v4.3.1)
- Chỉ số của **item** (vd "+25 ATTACK", "Health +500") **không nằm trong item** mà trong **ability gắn vào item** (`iabi`):
  vd kiếm *Iron Sword* `I004` = `A008` ×2 (Damage +10, gốc `AIat`) + `A009` (Damage +5) → sửa field **Tăng sát thương (`Iatt`)**
  của ability đó. Thẻ item ở chế độ sửa có mục **Chỉ số từ ability gắn kèm**: mỗi ability gắn kèm kèm các field có ý nghĩa
  (tên lấy theo mã gốc trong AbilityMetaData: *Tăng sát thương*, *Hồi máu*, *Tăng giáp*…), sửa trực tiếp; **Mở ›** để sửa đủ field/cấp khác.
  Thẻ unit cũng có mục này cho các ability của unit.
- Ability dùng chung nhiều object được cảnh báo **⚠ dùng chung N object** — sửa sẽ đổi tất cả (vd `A008` dùng cho 3 item).
- **Chỉ sửa mô tả/tooltip không đổi chỉ số** trong game. Tick **Cập nhật số trong mô tả** để khi sửa số (vd 500 → 1000) tool
  thay luôn số cũ trong tên/tooltip/mô tả của object đó (báo "Đã thay N chỗ"; chỉ thay số đứng riêng, không thay `1500`).
- Ability: DataA…DataI hiện tên thật theo mã gốc (vd `Ocl1` = *Damage per Target* của Chain Lightning).
- Nếu rawcode của object xuất hiện trong script, thẻ sửa hiện ghi chú *trigger có thể tính thêm/ghi đè giá trị* + nút **Xem trong Script ›**
  (vd *Thunder Strike* `A02A`: sát thương trong dữ liệu = 0, sát thương thật do trigger tính → phải sửa trong script).
- Field theo cấp: SLK của game chỉ có 4 cột cấp, cấp 5+ luôn ghi vào `war3map.w3a` (như w3x2lni). Ô trống = map không có
  dữ liệu cho cấp đó (game dùng 0/mặc định).

### Dòng lệnh
```
python wc3_extract.py map.w3x --apply-edits edits.json [--save-map map_moi.w3x]
WC3_RPG_Analyzer.exe --cli map.w3x --apply-edits edits.json --save-map map_moi.w3x
python wc3_extract.py map.w3x --save-map ban_sao.w3x        (không sửa gì: lưu lại nguyên vẹn - để kiểm tra)
```
`edits.json` (field ID là mã 4 ký tự của World Editor; field theo cấp ghi `{"cấp": giá trị}`):
```json
{"unit":    {"H00X": {"uhpm": 777, "ustr": 42, "uabi": "AInv,A02B"}},
 "item":    {"I00S": {"unam": "Kiếm mới", "igol": 1234}},
 "ability": {"A02A": {"acdn": {"1": 3.5, "2": 3.0}, "Hbz2": {"1": 50}}},
 "script_replace": [["dòng cũ", "dòng mới"]],
 "script": "(tuỳ chọn) toàn bộ script mới"}
```
Kiểm tra map mới: `python tools/verify_edit.py map_goc.w3x map_moi.w3x` (so từng file, kèm đọc bằng mpyq);
`python tools/verify_stormlib.py libstorm.so map_moi.w3x` nếu có StormLib.

### Cách tool ghi map
- Mỗi field được ghi **đúng nơi game đang đọc nó** (cột "Lưu tại" trong bảng *Tất cả field*):
  - đã có trong object data `war3map.w3u / w3t / w3a` → sửa ở đó (bộ ghi riêng, giữ **nguyên byte** mọi field khác);
  - map định nghĩa object bằng SLK/txt (kiểu w3x2lni, vd `Units\AbilityData.slk`, `Units\ItemStrings.txt`) → sửa thẳng ô/khoá đó
    (giữ nguyên các dòng khác; cấp 5+ vào w3a);
  - object gốc của game (vd `hfoo`) → ghi "modification" vào object data. Chuỗi ghi thẳng (không cần `war3map.wts`).
  (v4.3 luôn ghi object data, nên với map kiểu SLK chỉ số có thể không đổi — đã sửa ở v4.3.1.)
- Ghi lại MPQ: **mọi file khác chép nguyên byte** (giữ nén, mã hoá, cờ, thứ tự block, bảng hash — kể cả file không tên của map
  bảo vệ). Chỉ file đã sửa được nén lại (zlib, giữ cờ mã hoá). Header `HM3W` (tên map, số người chơi) giữ nguyên.
  Lưu không sửa gì → file giống hệt map gốc (đã thử với *The Sacrifice RPG*).
- `(listfile)`: không tạo mới nếu map không có; chỉ thêm tên khi phải thêm file mới và map đã có listfile.
  `(attributes)`: cập nhật CRC32/MD5 của file đã sửa (nếu đúng định dạng chuẩn).
- Chữ ký số (strong signature) ở cuối file nếu có sẽ bị bỏ (chữ ký không còn đúng sau khi sửa). Byte rác trước header bị bỏ.
- Map hỏng nhẹ (bảng hash sai kích thước, header MPQ giả, rác ở đầu) vẫn lưu được; map không đọc được báo lỗi tiếng Việt,
  không tạo file dở dang (ghi ra `.tmp` rồi mới đổi tên).

### Giới hạn khi sửa
- **Chưa thử trong game.** Hãy mở map đã sửa trong World Editor / game để chắc chắn.
- Chỉ sửa unit / item / ability (`w3u/w3t/w3a`) và script JASS. Chưa sửa buff, doodad, upgrade, destructable, trigger GUI (`wtg`),
  script Lua, terrain, chuỗi trong `war3map.wts` (tên có dạng `TRIGSTR_xxx` khi sửa sẽ thay bằng chuỗi trực tiếp).
- Map bảo vệ: nếu script không có tên trong bảng hash (chỉ tìm được dạng block mồ côi) thì không ghi lại script được;
  script có byte không phải UTF-8 cũng bị từ chối ghi (vẫn sửa object được). File mã hoá FIX_KEY không biết tên mà phải dời chỗ
  sẽ được chép nguyên kèm cảnh báo.
- Không thêm/xoá object, không tạo object custom mới (chỉ sửa object đã có trong map hoặc trong dữ liệu gốc).
- Field theo cấp vượt quá số cấp hiện tại (`alev`) vẫn ghi được nhưng game sẽ bỏ qua.
- Kiểm tra JASS chỉ đếm cặp `function/if/loop/globals` — không phải trình biên dịch (lỗi cú pháp khác vẫn có thể làm map không chạy).

## Icon của unit / item / ability (v4.1–4.2)

**Đường dẫn icon** của mỗi object được gộp giống các trường khác (SLK → `*Func.txt`/`*Strings.txt` khoá `Art` →
object data `uico` (unit), `iico`/`uico` (item), `aart` (ability) ghi đè; object custom kế thừa icon của object gốc).

**Lấy ảnh icon** theo thứ tự:
1. **Trong map** (file import, vd. `war3mapImported\BTNxxx.blp` hoặc `ReplaceableTextures\CommandButtons\...`): thử đúng tên,
   đổi đuôi `.blp`↔`.dds`, thêm/bỏ tiền tố `war3mapImported\`.
2. **Gói icon đi kèm** `assets/wc3_builtin.zip` (icon gốc WC3 1.31.1, có sẵn trong exe) — dùng tự động.
3. Không tìm thấy → ô chữ cái như cũ. Tool **không** tải gì từ Internet khi chạy.

Đường dẫn kiểu 1.31+/Reforged ghi đuôi `.tga` (file thật là `.blp`) cũng được nhận.

Giải mã: BLP1 (JPEG và palette, alpha 1/4/8 bit), BLP2 (palette, BGRA, DXT1/3/5), DDS, TGA, PNG (dùng Pillow; BLP JPEG
và palette được tự giải mã để đúng màu/alpha — Pillow đọc BLP-JPEG bị lệch màu và mất alpha).

**Hiển thị trong GUI**: icon ở danh sách (34 px), ảnh lớn ở thẻ chi tiết (76 px) và các thẻ ability / unit (32 px);
dưới tên object ghi nguồn icon (*Icon trong map* / *Icon gốc của game (gói đi kèm)* / *Không tìm thấy icon*). Thanh dưới cùng hiện thống kê,
vd. `Icon: 1544 từ map · 953 từ gói đi kèm`. Icon chỉ được giải mã khi cần vẽ và được cache, nên cuộn vẫn mượt.

**Xuất file**: chế độ gọn (mặc định) **không** xuất ảnh, chỉ có cột `icon` trong CSV. Chế độ đầy đủ (`--all` / *Xuất đầy đủ*)
xuất `icons/unit|item|ability/<id>.png` (64×64) cho mọi object tìm được icon (trong map hoặc gói đi kèm).
Raw ID khác nhau chỉ ở chữ hoa/thường (vd. `h000` và `H000`) được đặt tên `<id>_<hex>.png` để không đè nhau trên Windows.

Ví dụ map *The Sacrifice RPG v1.19.29.2*: 2583 object, 2497 có đường dẫn icon; **1544 object lấy được icon trong map** (865 file,
giải mã 100%); 953 object còn lại dùng icon gốc của game (106 file) → **v4.2: cả 953 đều lấy được từ gói đi kèm, 0 thiếu**.

## Gói icon + dữ liệu gốc đi kèm (v4.2)

> **Lưu ý bản quyền**: icon và file dữ liệu trong `assets/wc3_builtin.zip` được trích từ bản **Warcraft III 1.31.1 của chính bạn**;
> đây là tài sản của **Blizzard Entertainment**, chỉ dùng cho mục đích **cá nhân**. Đừng phát tán / đăng công khai exe hay gói này.

- Nội dung (~3.2 MB, nạp lazy — chỉ đọc mục cần dùng):
  - `icons/commandbuttons/*.jpg`, `icons/passivebuttons/*.jpg`: 1152 icon 64×64 (JPEG q88; bỏ icon DIS*/CommandButtonsDisabled).
  - `data/Units/*`: 39 file gốc — `UnitData/unitUI/UnitBalance/UnitWeapons/UnitAbilities.slk`, `AbilityData.slk`, `ItemData.slk`,
    `*UnitFunc/*UnitStrings`, `*AbilityFunc/*AbilityStrings`, `ItemFunc/ItemStrings`, `CommandFunc/CommandStrings`.
    Lớp: `War3.w3mod:Units` → đè bằng `_Balance/Custom_V0` (cân bằng cổ điển cho map custom) → chuỗi `_Locales/enUS`.
  - `meta.json`: nguồn (bản 1.31.1.12173), số lượng.
- Cách dùng dữ liệu gốc: chỉ làm **lớp nền** — điền tên / mô tả / icon / chỉ số còn thiếu cho object **đã có trong map**
  (kể cả object custom kế thừa từ object gốc, và tên ability trong danh sách ability của unit). Dữ liệu của map luôn được ưu tiên;
  object gốc không dùng tới **không** bị thêm vào danh sách.
- Ví dụ The Sacrifice: `Abdl` Blight Dispel Large, `Abds` Blight Dispel Small, `Amic` Call To Arms, `Argl` Return Gold and Lumber
  (trước đây không có tên). Một số ability gốc (vd. `AInv`, `Abdl`, `Argl`) không khai báo icon trong dữ liệu game → vẫn hiện chữ cái.
- Không có file `wc3_builtin.zip` (vd. clone sạch từ GitHub, hoặc chạy mã nguồn đã xoá file này) → tool vẫn chạy như v4.1.
  Gói là **tuỳ chọn** cả khi chạy lẫn khi build exe (v4.25, xem mục *Tự build lại exe trên Windows*).
- **Tạo lại gói** (bản 1.31.1 dùng **CASC**, không có `War3.mpq`): giải nén game rồi chạy
  ```
  python tools/build_builtin_pack.py "D:\Games\Warcraft 1.31.1" assets/wc3_builtin.zip
  ```
  `tools/casc_local.py` là bộ đọc CASC cục bộ tối giản (đọc `.build.info`, `Data/config`, `Data/data/*.idx`, `data.NNN`, BLTE nén zlib,
  file encoding và root dạng văn bản của WC3). Chỉ dùng lúc tạo gói, không nằm trong exe. Đã thử với 1.31.1; bản Reforged mới hơn chưa thử.


## Bộ đọc MPQ (`wc3_mpq.py`) — xử lý map bảo vệ

- Header `HM3W` 512 byte; nếu header MPQ bị dời/giả: quét mọi `MPQ\x1a` (và `MPQ\x1b` user-data), chấm điểm từng ứng viên
  (bao nhiêu tên file chuẩn tra được trong hash table) rồi chọn cái đúng.
- Header có trường rác (vd. `format_version` 54, `header_size` khổng lồ) → đọc kiểu Warcraft III (v1, 32-bit), offset bảng/file
  cộng modulo 2³² (bảng nằm trước header vẫn đọc được) (v4.4.3).
- Hash/block table bị cắt hoặc header khai báo số entry sai → tự co lại theo dung lượng thật.
- Tra file bằng hash (hashA/hashB), **quét toàn bảng**, bỏ qua locale/platform và thứ tự probe sai; thử mọi entry trùng tên.
- Không cần `(listfile)`: thử danh sách tên đã biết (script, object data, wts, w3i, imp, `Units\*.slk`, `*Func/Strings.txt`…) +
  `(listfile)`/`war3map.imp` nếu có.
- File mã hoá + `FIX_KEY`: thử cả hai cách tính key, kiểm tra bằng sector-offset-table.
- Kích thước nén sai / sector table hỏng: đọc rộng hơn, hoặc quét tuần tự từng sector zlib/bzip2.
- Nén hỗ trợ: **zlib, bzip2, PKWARE implode, sparse, LZMA**, và các tổ hợp (vd. sparse+zlib).
- Block "mồ côi" (không khớp tên nào): đọc và nhận dạng theo nội dung (JASS/Lua/wts/slk/blp/mdx/mp3…); nếu map không có script theo tên
  thì tự phục hồi script từ block này (`orphan_blockNNN_war3map.j`).

## Dùng module trong tool riêng (tích hợp)

```python
import wc3_mpq, wc3_objdata as od, wc3_extract

arc = wc3_mpq.MPQArchive("map.w3x")
data, info = arc.read_file_ex("war3map.j")        # info: block, flags, notes ...
parsed = od.parse_object_file(arc.read_file("war3map.w3u"), "w3u")
od.resolve_trigstr(parsed, od.parse_wts(arc.read_file("war3map.wts")))
od.annotate_fields(parsed, od.FieldTable())
print(od.format_objects_text(parsed))

res = wc3_extract.analyze("map.w3x", output_root="wc3_output", log=print)   # toàn bộ pipeline
res.lists["item"]   # [{"id": "I000", "name": "...", "description": "..."}, ...]  (wc3_lists.build_lists)
```
`wc3_rpg_analyzer.analyze_map(path, log_callback)` vẫn trả `(output_dir, script_text, summary, "")` như v2.

## Mở rộng bảng dịch field ID

Sửa `wc3_fields.json` (cùng thư mục) hoặc truyền `--fields file.json`:

```json
{ "*": {"abcd": "Tên chung"}, "w3u": {"uxyz": "Tên field của unit"}, "w3a": {"Hxx1": "Tên data A"} }
```
Bảng dựng sẵn chỉ gồm các field phổ biến (unam, uhpm, umpm, ua1b, anam, aher, iabi, igol…) và **chưa đầy đủ / một số tên chưa kiểm chứng với Object Editor**;
field lạ được hiện bằng chính ID. Với w3a/w3d/w3q mỗi mod có `level` và `data pointer` (1→Data A … 9→Data I).

## Kiểm thử

```
python -m unittest discover -s tests -v
```
(89 test, 1 bỏ qua — gồm v4.5: Dịch AI bằng mock (đếm chuỗi, dịch mock, ghi _VI trên map thường / GRT / Sacrifice / KVCT, đọc lại + kiểm tra JASS, chuỗi mã không bị dịch, trần chi phí dừng đúng, kho khoá, lỗi `\\n` đầu chuỗi; test map thật tự bỏ qua nếu thiếu map); v4.4.3: map bảo vệ kiểu GRT (header rác, bảng block trước header, header giả) mở / sửa / lưu / đọc lại; v4.4.2: nội dung giữa / cột phải không rộng hơn khung nhìn ở 1000×600 và 1024×640 (Xem + Sửa), mục Dùng bởi bấm mở item; v4.4.1: cửa sổ 1000×600 không tràn ngang / không nút trượt / không nút chỉnh nhanh; v4.4: kiểm tra giá trị / chặn lưu khi lỗi, bảng Thay đổi, tổng chỉ số + gợi ý tooltip, thẻ ability gắn kèm, lưới cấp + sửa nhanh, lưu bằng nút của bảng rồi đọc lại; v4.3.1: ghi SLK/txt giữ định dạng, map kiểu SLK (sát thương/hồi máu của item qua ability gắn kèm, cập nhật số trong mô tả, đọc lại), lọc/tìm real-time; sửa map v4.3 (bộ ghi object data giữ nguyên byte, ghi lại MPQ: giống hệt khi không sửa, file mã hoá/FIX_KEY,
(attributes), thêm file + (listfile), từ chối ghi đè; MapEditor + JSON + CLI `--apply-edits`; kiểm tra JASS; GUI chế độ sửa:
form, hoàn tác, field theo cấp, sửa/thay/đến dòng trong script, lưu map rồi đọc lại); gói icon/dữ liệu gốc đi kèm (tra icon, lớp nền dữ liệu, không có gói vẫn chạy), giải mã icon BLP1 JPEG/palette, BLP2 BGRA/DXT1 tự tạo, GUI không còn nút chọn thư mục game, xuất icon PNG, cache icon của GUI; smoke test giao diện Qt chạy offscreen (lọc, Chỉ hero, bấm thẻ ability, tìm rawcode trong script, nạp font) và GUI tkinter cũ; các mục: chỉ số/ability/hero của unit, danh sách tối giản (làm sạch văn bản, thứ tự ưu tiên nguồn, custom/TRIGSTR, ability cấp 1), chế độ gọn/đầy đủ, xoá file cũ đúng phạm vi, gộp SLK, giải nén các kiểu nén, mã hoá/FIX_KEY, header giả, bảng hỏng, orphan, parser object data v1/2/3, wts, SLK, GUI dựng được với Xvfb.)
`python compare_v2_v3.py map.w3x` so sánh logic v2 (mpyq) và v3 trên cùng một map; kết quả mẫu ở `docs/so_sanh_v2_v3.md`.

## Giới hạn đã biết

- **Chưa hỗ trợ**: nén Huffman (0x01) và ADPCM (0x40/0x80) — chỉ dùng cho file `.wav`, không ảnh hưởng script/object data;
  file patch MPQ; MPQ v3/v4.
- Map mã hoá file mà **không biết tên** (và không có trong danh sách tên đã biết) thì không tính được key → báo "mã hoá, không biết tên".
  Các protector xáo trộn/xoá hẳn hash table hoặc dùng mã hoá riêng ngoài MPQ không phục hồi được.
- Map bị "tối ưu"/bảo vệ có thể đã xoá `war3map.wts`, `.wtg`, `.wct`, `war3map.imp` — khi đó không có tên chuỗi / trigger GUI để khôi phục.
- Object data v3 (Reforged, "set flag"): parser tự dò layout (set count + flag) nhưng được kiểm thử bằng dữ liệu tổng hợp theo tài liệu cộng đồng,
  chưa có map Reforged thật; hãy báo nếu có cảnh báo "layout khác dự kiến".
- Không dịch ID object gốc của game (vd. `hfoo` = Footman) và không đọc `war3mapSkin.w3*` thành object (chỉ trích xuất file).
- Không giải mã/deobfuscate script đã bị làm rối (chỉ trích xuất nguyên văn).
- Bản `.exe` được build bằng PyInstaller 6.11 + Python 3.11.9 + PySide6 6.8.3 + Pillow 11.3 (Windows 64-bit) và đã kiểm thử GUI/CLI trên Wine 10,
  chưa thử trên Windows thật; chỉ chạy trên Windows 64-bit (Windows 10/11).
- Icon: icon gốc chỉ lấy từ gói 1.31.1 đi kèm (giao diện không còn chọn thư mục game; khoá `wc3_dir` cũ trong
  `wc3_analyzer_config.json`, nếu có, được bỏ qua). Icon chỉ có ở bản game mới hơn 1.31.1 sẽ hiện chữ cái.
  Dữ liệu gốc lấy cân bằng `Custom_V0` (cổ điển), không phải `Custom_V1`.
- BLP dạng JPEG: tool tự đoán file có lưu màu đảo hay không
  (dựa vào kênh alpha) — đúng với mọi icon của map thử, map lạ hiếm khi có thể lệch màu.
- Giao diện Qt: nạp script rất lớn (> vài chục MB) vào tab Script có thể mất vài giây; tô màu chỉ áp dụng cho các dòng đang hiển thị.
