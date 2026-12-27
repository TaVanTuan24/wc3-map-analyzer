# WC3 Craft optimizer - nhật ký

## Vòng 1 (2026-12-27 18:48:41 UTC+7)

Mục tiêu: nút Tìm của F8 không thấy Boss rớt đồ trên các map có hệ thống rớt đồ riêng (The World RPG, LOF World RPG...), và nhận diện ghép đồ trên map RPG thường.

Mỗi ô: uid_items (item có Boss/Shop cho nút Tìm) / drop_items (item có nguồn rơi) / n_drop_src (số bản ghi nguồn rơi).

| Map | EpicWar ID | Trước | Sau vòng 1 (after2) | Chốt v8.8 |
|---|---|---|---|---|
| Daemonic Sword ORPG 6.79 | 324635 | 138 / 0 / 0 | 257 / 296 / 296 | 257 / 296 / 296 |
| Ragnarok RPG 2.2 | 333965 | 5 / 0 / 0 | 37 / 251 / 251 | 37 / 251 / 251 |
| The Black Road RPG 1.39b3.5 | 354022 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| The World RPG v0.72d2 | 345730 | 3 / 0 / 0 | 232 / 351 / 791 | 232 / 351 / 791 |
| Gaias Retaliation ORPG v1.3A | 348177 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| The World RPG v0.77d | - | 236 / 351 / 401 | 236 / 351 / 791 | 236 / 351 / 791 |
| LOF World RPG v0.74c2 | 359015 | 5 / 0 / 0 | 264 / 379 / 891 | 264 / 379 / 891 |
| The Sacrifice RPG v1.19.29.2 | - | 140 / 93 / 102 | 182 / 139 / 232 | 182 / 139 / 153 |
| Mộc Kiếm Anh Hùng Truyện v1.7.2 | - | 71 / 1022 / 3425 | 71 / 1022 / 4447 | 71 / 1022 / 3425 |

Tất cả 9 map: pjass 0/0 (strict + thường), số công thức không đổi.

### Thay đổi kỹ thuật (wc3_craft.py)
- `registry_drops`: hiểu đối số bọc ngoặc thừa `('I009')`, hằng ký tự `'d'` (=100), hex `$F`/`0x` (=15) — LOF World RPG.
- `registry_drops`: nhận hàm dùng chung bảng drop (`FQM('otau',0)` đứng ngay sau bảng của unit trước) và gán bảng đó cho unit dùng chung — TWRPG v0.77d.
- `registry_drops` + `global_id_consts`: rawcode unit khai báo bằng hằng toàn cục (`constant integer dL=$6E303359`).
- `death_drops` (mới): trigger chết kiểu GUI/JASS — điều kiện `GetUnitTypeId(GetTriggerUnit())=='n08A'` hoặc `GetTriggerUnit()==udg_Unit_Bosses[i]` (biến unit -> loại qua CreateNUnitsAtLoc/gg_unit_), hành động `CreateItemLoc` / `UnitAddItemByIdSwapped`, kể cả `udg_ItemDrop_Type[GetRandomInt(a,b)]`.
- `playable_hero_types` (mới): loại hero người chơi chọn trong mảng pick-hero bị bỏ khỏi death_drops; boss `[HERO]` vẫn giữ.
- Khử trùng nguồn rơi: death_drops bỏ các unit đã có nguồn rơi từ bộ dò cũ. Phát hiện khi chạy cả bộ test (`test_craft48` fail vì thêm dòng "Rơi từ Bandit, Bandit" trùng). Sau sửa, Mộc Kiếm n_drop_src 4447 -> 3425 và Sacrifice 232 -> 153 (chỉ bỏ bản ghi trùng), uid_items/drop_items giữ nguyên.

### Kiểm thử
- Thêm `tests/test_craft_drops_v88.py` (6 test).
- `pytest -q tests/test_craft_pld.py tests/test_craft_registry48.py tests/test_craft_drops_v88.py`: 34 passed.

### Còn tồn
- Black Road 1.39b3.5 và Gaias 1.3A vẫn 0 item có Boss/Shop và rất ít công thức -> ưu tiên vòng 2.


## Vòng 2 (2026-12-27 12:53:05 UTC+7) - v8.9

Mỗi ô: recipes / items (I| trong .pld) / uid_items / drop_items / n_drop_src. shop_items không đổi ở mọi map.

| Map | EpicWar ID | Trước (r3_before, v8.8) | Sau v8.9 |
|---|---|---|---|
| Daemonic Sword ORPG 6.79 | 324635 | 283 / 466 / 257 / 296 / 296 | 283 / 651 / 442 / 296 / 296 |
| Ragnarok RPG 2.2 | 333965 | 13 / 47 / 37 / 251 / 251 | 13 / 341 / 331 / 251 / 251 |
| The Black Road RPG 1.39b3.5 | 354022 | 3 / 54 / 0 / 0 / 0 | 3 / 231 / 177 / 0 / 0 |
| The World RPG v0.72d2 | 345730 | 515 / 712 / 232 / 351 / 791 | 515 / 913 / 433 / 351 / 791 |
| Gaias Retaliation ORPG v1.3A | 348177 | 1 / 5 / 0 / 0 / 0 | 1 / 45 / 1 / 0 / 0 |
| The World RPG v0.77d | - | 533 / 733 / 236 / 351 / 791 | 533 / 928 / 429 / 351 / 791 |
| LOF World RPG v0.74c2 | 359015 | 522 / 750 / 264 / 379 / 891 | 522 / 944 / 458 / 379 / 891 |
| The Sacrifice RPG v1.19.29.2 | - | 243 / 425 / 182 / 139 / 153 | 243 / 696 / 453 / 139 / 153 |
| Mộc Kiếm Anh Hùng Truyện v1.7.2 | - | 323 / 291 / 71 / 1022 / 3425 | 323 / 1421 / 1201 / 1022 / 3425 |
| Kiếm Thế v5.3 | 156258 | 0 / 0 / 0 / 25 / 25 | 50 / 174 / 124 / 25 / 25 |
| Thiên Kiếm v6.5 | 192923 | 1 / 2 / 0 / 54 / 54 | 37 / 205 / 155 / 54 / 54 |
| Master Crafters ORPG 2.7 | 71041 | 160 / 176 / 16 / 175 / 175 | 160 / 345 / 185 / 175 / 175 |
| Legend Of The Dragon v1000 | 87069 | 87 / 167 / 74 / 0 / 120 | 87 / 214 / 130 / 50 / 120 |

13 map: pjass 0/0 (strict + thường); không chỉ số nào giảm.

### Thay đổi kỹ thuật
- (A) `wc3_craft.recipe_sig_fns` / `sig_recipes`: nhận RecipeSYS theo hình dạng hàm — `takes integer x6, integer result, ...`, thân ghi 6 tham số nguyên liệu vào ô mảng liên tiếp (`A[b]`..`A[b+5]`) và tham số kết quả vào mảng khác. Mọi lời gọi literal -> công thức (nguyên liệu = rawcode khác 0, kết quả = tham số 7). Kiếm Thế 0 -> 50, Thiên Kiếm 1 -> 37 công thức.
- (B) `wc3_craft.unit_death_actions`: quét tuần tự trong từng hàm, theo dõi `set u=CreateUnit/CreateUnitAtLoc/BlzCreateUnitWithSkin(p,'XXXX',..)`, `TriggerRegisterUnitEvent(t,u,EVENT_UNIT_DEATH)` rồi `TriggerAddAction(t,function F)` (reset khi t/u bị gán lại). Gắn uid (và đổi text "Rơi từ fd (6%)" -> tên quái nếu không trùng) cho nguồn rơi ref=F. Legend of the Dragon drop_items 0 -> 50, n_drop_src giữ 120. Test âm: Trig_init_Actions (Master Crafters) không sinh nguồn rơi.
- (C) `wc3_craft_pld.build_records`: xuất thêm I| cho item có nguồn rơi/shop dù không thuộc công thức -> items/uid_items tăng ở mọi map.

### Kiểm thử
- Thêm 4 test v8.9 vào `tests/test_craft_pld.py` (fixture JASS nhỏ: chữ ký hàm, death-trigger biến unit + chỉ EVENT_UNIT_DEATH, test âm MC, I| ngoài công thức).
- `pytest -q tests/test_craft_pld.py tests/test_craft_drops_v88.py tests/test_craft46.py tests/test_craft48.py tests/test_craft49.py tests/test_craft_registry48.py`: 67 passed.
- Exe rebuild (Wine + PyInstaller 6.11.1): `/workspace/wc3_inv_dll/v7/WC3_Craft_F8_Export.exe` sha256 3f75861a…; chạy thử Kiếm Thế: 50 công thức, 124 item có Shop/Boss.

### Còn tồn (vòng sau)
- Black Road 354022: id dạng số thập phân, BlzCreateUnitWithSkin, item pool, hashtable JJLL.
- Gaias 348177: action dạng code-variable, hashtable kW.


## Vòng 3 (2026-12-27 20:28:17 UTC+7) - v8.10

Mỗi ô: recipes / items / uid_items / drop_items / n_drop_src (18/18 map pjass 0/0, 0 map tụt chỉ số).

| Map | EpicWar ID | Trước (v8.9) | Sau v8.10 |
|---|---|---|---|
| Gaias Retaliation ORPG v1.3A | 348177 | 1 / 45 / 1 / 0 / 0 | **100** / 544 / **388** / **387** / **1157** |
| The Black Road RPG 1.39b3.5 | 354022 | 3 / 231 / 177 / 0 / 0 | **46** / 330 / **231** / **63** / **63** |
| Twilight's Eve Evo RPG v7.44b | 359135 | 63 / 374 / 320 / 2 / 2 | **225** / 599 / 320 / 2 / 2 |
| Kiếm Thế v5.3 | 156258 | 50 / 174 / 124 / 25 / 25 | 50 / 181 / **131** / **32** / **32** |
| Thiên Kiếm v6.5 | 192923 | 37 / 205 / 155 / 54 / 54 | 37 / 212 / **162** / **61** / **61** |

5 map mới tải vòng 3: Twilight's Eve Evo v7.44b (359135), TKoK Eastern Kingdom 3.5.15 (341005), WarChasers Total Edition Final (355750), Nickba's ORPG v5.04b (350931), Defi4nc3's ORPG v0.18F (256667). Các map còn lại giữ nguyên chỉ số.

### Thay đổi kỹ thuật (wc3_craft.py)
- Rawcode thập phân (`dec_id`/`id_of`): giải mã số nguyên 9-10 chữ số chỉ khi khớp item/unit thật, hỗ trợ `death_drops`, mảng item toàn cục, `BlzCreateUnitWithSkin`.
- `plist_recipes` & `plist_drops`: hàm đăng ký công thức (kết quả, thợ, nút công thức, cặp nguyên liệu/số lượng, nguyên liệu lẻ) và hàm đăng ký rớt đồ (unit, cặp tỉ lệ/item) kiểu Gaias.
- `parallel_array_recipes`, `item_create_wrappers`, `item_pools`, `ht_unit_groups`: mảng song song cùng chỉ số (bỏ qua vòng lặp ForLoop), wrapper `CreateItem`/`PlaceRandomItem`, ItemPool và nhóm unit trong hashtable kiểu Black Road.
- `setcall_recipes`: chuỗi gán biến toàn cục ngay trước hàm đăng ký 0 tham số kiểu Twilight's Eve Evo.

### Kiểm thử & Build
- Thêm `tests/test_craft_v810.py` (6 test); `pytest` 7 file craft: **73/73 passed**.
- Rebuild `/workspace/wc3_inv_dll/v7/WC3_Craft_F8_Export.exe` (7.595.025 bytes, sha256 `c27330312272983cb54776cd6ecf276f5204056418825878d5c95708bfdb339c`).


## Vòng 4 (2026-12-27 20:54:00 UTC+7) - v8.11

Mỗi ô: recipes / items / uid_items / drop_items / n_drop_src (23/23 map pjass 0/0, 0 map tụt chỉ số).

| Map | Trước (v8.10) | Sau v8.11 |
|---|---|---|
| 156258_Kiem The v5.3.w3x | 50 / 181 / 131 / 32 / 32 | 50 / 181 / 131 / 32 / 32 |
| 192923_Thien Kiem v6.5.w3x | 37 / 212 / 162 / 61 / 61 | 37 / 212 / 162 / 61 / 61 |
| 256667_Defi4nc3's ORPG! V0.18F!.w3x | 10 / 175 / 163 / 97 / 97 | 10 / 175 / 163 / 97 / 97 |
| 315645_GoH_RPG_v1.35d_fixed_prot.w3x | 406 / 547 / 209 / 0 / 0 | 406 / 547 / 209 / 0 / 0 |
| 324635_DarkyDaemonic Sword ORPG 6.79.w3x | 283 / 651 / 442 / 296 / 296 | 283 / 651 / 442 / 296 / 296 |
| 333965_U9_Ragnarok2.2_translated.w3x | 13 / 341 / 331 / 251 / 251 | 13 / 341 / 331 / 251 / 251 |
| 340027_Fantasy Life v3.2C .w3x | 17 / 174 / 147 / 14 / 14 | 17 / 174 / 147 / 14 / 14 |
| 341005_TKoK_Eastern-3515-8d.w3x | 23 / 435 / 408 / 0 / 0 | **23 / 763 / 736 / 345 / 345** |
| 344790_Reforged_Masin2Rpg5.36_translated.w3x | 27 / 501 / 1 / 0 / 0 | 27 / 501 / 1 / 0 / 0 |
| 345730_twrpgv0.72d2_eng.w3x | 515 / 913 / 433 / 351 / 791 | 515 / 913 / 433 / 351 / 791 |
| 347622_wowr4.5.w3x | 8 / 153 / 143 / 36 / 37 | 8 / 153 / 143 / 36 / 37 |
| 348177_GaiasORPG_v1_3A(6).w3x | 100 / 544 / 388 / 387 / 1157 | 100 / 544 / 388 / 387 / 1157 |
| 350931_Nickbas ORPG v5.04b.w3x | 12 / 106 / 92 / 33 / 33 | 12 / 106 / 92 / 33 / 33 |
| 354022_TheBlackRoadRPGv139b35_2.w3x | 46 / 330 / 231 / 63 / 63 | 46 / 330 / 231 / 63 / 63 |
| 355750_WarChasers Edition Final.w3x | 0 / 17 / 17 / 0 / 0 | 0 / 17 / 17 / 0 / 0 |
| 356460_FFERPG_0.9.7.4_FIX.w3x | 63 / 359 / 215 / 113 / 220 | 63 / 359 / 215 / 113 / 220 |
| 359135_Twilight's Eve Evo RPG v7.44b.w3x | 225 / 599 / 320 / 2 / 2 | 225 / 599 / 320 / 2 / 2 |
| 71041_Master Crafters ORPG 2.7.w3x | 160 / 345 / 185 / 175 / 175 | 160 / 345 / 185 / 175 / 175 |
| 87069_Legend Of The Dragon v1000.w3x | 87 / 214 / 130 / 50 / 120 | 87 / 214 / 130 / 50 / 120 |
| LOF WORLD RPGv0.74c2_eng.w3x | 522 / 944 / 458 / 379 / 891 | 522 / 944 / 458 / 379 / 891 |
| MocKiem_v1.7.2.w3x | 323 / 1421 / 1201 / 1022 / 3425 | 323 / 1421 / 1201 / 1022 / 3425 |
| The Sacrifice RPG v1.19.29.2.w3x | 243 / 696 / 453 / 139 / 153 | 243 / 696 / 453 / 139 / 153 |
| twrpgv0.77d_eng.w3x | 533 / 928 / 429 / 351 / 791 | 533 / 928 / 429 / 351 / 791 |

5 map mới tải vòng 4 (EpicWar): Masin rpg 2 5.36 (344790), Final Fantasy Epic RPG 0.9.7.4 FIX (356460), Fantasy Life v3.2C (340027), Guilds of Hyppos RPG v1.35d FIXED (315645), World of Warcraft Reforged 4.5 (347622). Danh sách 23 map ghi trong BENCH_MAPS của /workspace/wc3_craft_bench/bench.py.

### Thay đổi kỹ thuật (wc3_craft.py)
- `layered_drops`: bảng rơi nhiều lớp kiểu TKoK, nhận theo cấu trúc:
  - mảng chỉ số item `set ARR[k]=FN(.., rawcode thập phân)`; pool `set POOL[i]=ARR[k]`; nhóm 2 chiều `set TBL[(g)*W+i]=ARR[k]` (kèm sao chép nhóm và pool lấy từ nhóm).
  - mảng đăng ký unit `set REG[s]=FN(unittype, loại, s)` + bí danh `set ALIAS[id]=s`.
  - trigger chết Boss `set FIELD[REG[ALIAS[id]]]=trig`; action của trig gọi hàm chọn nhóm `SEL(k)` đọc `TBL[(k*M+c)*W+..]`.
  - rơi theo loại quái: `if/elseif CAT[REG[..]]==N` (hoặc khoảng) rồi `POOL[GetRandomInt(..)]`.
- TKoK 3.5.15: item có nguồn rơi 0 -> 345, item có Boss/Shop (nút Tìm) 408 -> 736.

### Kiểm thử & Build
- Thêm `tests/test_craft_v811.py` (3 test); pytest 8 file craft: **76/76 passed**. Toàn bộ tests/: 411 passed, 2 skipped, 3 failed ở test_modmenu_custom_ui (đã fail sẵn ở ff5a617).
- Rebuild `/workspace/wc3_inv_dll/v7/WC3_Craft_F8_Export.exe` (10.328.187 bytes, sha256 `7f312222646100c450e8515f51e47eb025932927d46cbb9e3db7dc9c6e64cb5a`), spec giữ assets/wc3_builtin.zip. Smoke-test Wine trên TKoK, GoH, Masin 2: file .pld giống hệt từng byte với Linux Python.

### Còn tồn (vòng sau)
- Masin 2: bảng rơi nạp lúc chạy từ unit/item đặt sẵn trong rect (cần đọc .doo).
- GoH: RandomDistAddItem khi widget chết, chưa gắn được Boss.
- Defi4nc3, Nickba, WarChasers, Black Road, Fantasy Life, WoW Reforged, FF Epic RPG: khảo sát tiếp.

## Vòng 5 (2026-12-27 21:07:41 UTC+7) - v8.12

Mỗi ô: recipes / items / uid_items / drop_items / n_drop_src (26/26 map pjass 0/0, 0 map tụt chỉ số).

| Map | Trước (v8.11) | Sau v8.12 |
|---|---|---|
| 156258_Kiem The v5.3.w3x | 50 / 181 / 131 / 32 / 32 | 50 / 181 / 131 / 32 / 32 |
| 192923_Thien Kiem v6.5.w3x | 37 / 212 / 162 / 61 / 61 | 37 / 212 / 162 / 61 / 61 |
| 256667_Defi4nc3's ORPG! V0.18F!.w3x | 10 / 175 / 163 / 97 / 97 | 10 / 175 / 163 / 97 / 97 |
| 315645_GoH_RPG_v1.35d_fixed_prot.w3x | 406 / 547 / 209 / 0 / 0 | 406 / 547 / 209 / 0 / 0 |
| 324635_DarkyDaemonic Sword ORPG 6.79.w3x | 283 / 651 / 442 / 296 / 296 | 283 / 651 / 442 / 296 / 296 |
| 333965_U9_Ragnarok2.2_translated.w3x | 13 / 341 / 331 / 251 / 251 | 13 / 341 / 331 / 251 / 251 |
| 340027_Fantasy Life v3.2C .w3x | 17 / 174 / 147 / 14 / 14 | **17 / 174 / 147 / 14 / 22** |
| 341005_TKoK_Eastern-3515-8d.w3x | 23 / 763 / 736 / 345 / 345 | 23 / 763 / 736 / 345 / 345 |
| 344790_Reforged_Masin2Rpg5.36_translated.w3x | 27 / 501 / 1 / 0 / 0 | 27 / 501 / 1 / 0 / 0 |
| 345730_twrpgv0.72d2_eng.w3x | 515 / 913 / 433 / 351 / 791 | 515 / 913 / 433 / 351 / 791 |
| 347622_wowr4.5.w3x | 8 / 153 / 143 / 36 / 37 | **8 / 153 / 143 / 36 / 48** |
| 348177_GaiasORPG_v1_3A(6).w3x | 100 / 544 / 388 / 387 / 1157 | 100 / 544 / 388 / 387 / 1157 |
| 350931_Nickbas ORPG v5.04b.w3x | 12 / 106 / 92 / 33 / 33 | 12 / 106 / 92 / 33 / 33 |
| 354022_TheBlackRoadRPGv139b35_2.w3x | 46 / 330 / 231 / 63 / 63 | 46 / 330 / 231 / 63 / 63 |
| 355750_WarChasers Edition Final.w3x | 0 / 17 / 17 / 0 / 0 | **0 / 19 / 19 / 6 / 6** |
| 356460_FFERPG_0.9.7.4_FIX.w3x | 63 / 359 / 215 / 113 / 220 | **63 / 373 / 231 / 133 / 256** |
| 359135_Twilight's Eve Evo RPG v7.44b.w3x | 225 / 599 / 320 / 2 / 2 | 225 / 599 / 320 / 2 / 2 |
| 71041_Master Crafters ORPG 2.7.w3x | 160 / 345 / 185 / 175 / 175 | 160 / 345 / 185 / 175 / 175 |
| 87069_Legend Of The Dragon v1000.w3x | 87 / 214 / 130 / 50 / 120 | **87 / 233 / 163 / 83 / 203** |
| twrpgv0.77d_eng.w3x | 533 / 928 / 429 / 351 / 791 | 533 / 928 / 429 / 351 / 791 |
| LOF WORLD RPGv0.74c2_eng.w3x | 522 / 944 / 458 / 379 / 891 | 522 / 944 / 458 / 379 / 891 |
| The Sacrifice RPG v1.19.29.2.w3x | 243 / 696 / 453 / 139 / 153 | 243 / 696 / 453 / 139 / 153 |
| MocKiem_v1.7.2.w3x | 323 / 1421 / 1201 / 1022 / 3425 | 323 / 1421 / 1201 / 1022 / 3425 |
| 892_TheImagicaRPGv3.8.w3x | 0 / 177 / 177 / 0 / 0 | **0 / 177 / 177 / 35 / 35** |
| 2265_LEGENDS Divinity.w3x | 36 / 61 / 52 / 0 / 0 | **36 / 70 / 61 / 19 / 19** |
| 102619_Tr1NiTY's ORPG v1.3 -P-.w3x | 14 / 187 / 163 / 88 / 111 | 14 / 187 / 163 / 88 / 111 |

3 map mới tải vòng 5 (EpicWar): The Imagica RPG v3.8 (892), LEGENDS Divinity (2265), Tr1NiTY's ORPG v1.3 (102619). Ứng viên không chọn (Golden Gods 2.5/2.6, PhoenixICE, Gladiators v8) chuyển sang /workspace/wc3_craft_bench/maps_r5_unused/. Danh sách 26 map ghi trong BENCH_MAPS của bench.py.

### Thay đổi kỹ thuật (wc3_craft.py)
- `we_unit_death_drops`: unit đặt sẵn tạo bằng CreateUnit/gg_unit_* rồi gắn `TriggerRegisterUnitEvent(..., EVENT_UNIT_DEATH)` + `TriggerAddAction` tới hàm chứa `RandomDistAddItem` / thả item kiểu World Editor -> nguồn rơi unit -> item. Bỏ hero người chơi chọn và item không có trong danh sách item.
- `parse_units_doo` + `doo_unit_drops`: đọc war3mapUnits.doo (v7/v8, subversion 9 và 11, có hoặc không có skin id của Reforged), lấy drop set gắn sẵn trên unit. Tự thử hai bố cục và chỉ nhận khi đọc hết file.
- Chưa làm: giải mã rawcode dạng phép cộng/trừ chuỗi 4 byte của Masin 2 (script Masin bị giải mã lossy vì rawcode chứa byte không phải UTF-8) và lưới rect udg_locationMD.

### Kiểm thử
- Thêm tests/test_craft_v812.py (5 test); pytest tests/test_craft*.py: 81/81 passed.

- Rebuild `/workspace/wc3_inv_dll/v7/WC3_Craft_F8_Export.exe` (10.335.449 bytes, sha256 `63ac9135a676a90e1087a4ecc9d9899a31127fc2151484cfe5f381925a80c436`), spec giữ assets/wc3_builtin.zip. Smoke-test Wine: LEGENDS Divinity và Legend of the Dragon khớp từng byte với Linux Python. Imagica RPG có 0 công thức nên exe không ghi .pld (cảnh báo có sẵn), nhưng log exe vẫn nhận 34 item từ trigger chết unit đặt sẵn và 1 item từ .doo.
- Commit `06b4e31` đã push lên `feat/inv18`.

### Còn tồn (vòng sau)
- Masin 2: rawcode bị tách bằng phép cộng chuỗi, script giải mã lossy; lưới rect udg_locationMD.
- Guilds of Hyppos: RandomDistAddItem gắn vào destructable chết, chưa có nguồn Boss.
- Tr1NiTY, Defi4nc3, Nickba: chưa tăng.

## Vòng 6 (2026-12-27 14:25:12 UTC+7) - v8.13

Mỗi ô: recipes / items / uid_items / drop_items / n_drop_src (29/29 map pjass 0/0, 0 map tụt chỉ số).

| Map | Trước (v8.12) | Sau v8.13 |
|---|---|---|
| 156258_Kiem The v5.3.w3x | 50 / 181 / 131 / 32 / 32 | 50 / 181 / 131 / 32 / 32 |
| 192923_Thien Kiem v6.5.w3x | 37 / 212 / 162 / 61 / 61 | 37 / 212 / 162 / 61 / 61 |
| 256667_Defi4nc3's ORPG! V0.18F!.w3x | 10 / 175 / 163 / 97 / 97 | **56 / 220 / 163 / 97 / 97** |
| 315645_GoH_RPG_v1.35d_fixed_prot.w3x | 406 / 547 / 209 / 0 / 0 | 406 / 547 / 209 / 0 / 0 |
| 324635_DarkyDaemonic Sword ORPG 6.79.w3x | 283 / 651 / 442 / 296 / 296 | 283 / 651 / 442 / 296 / 296 |
| 333965_U9_Ragnarok2.2_translated.w3x | 13 / 341 / 331 / 251 / 251 | 13 / 341 / 331 / 251 / 251 |
| 340027_Fantasy Life v3.2C .w3x | 17 / 174 / 147 / 14 / 22 | 17 / 174 / 147 / 14 / 22 |
| 341005_TKoK_Eastern-3515-8d.w3x | 23 / 763 / 736 / 345 / 345 | 23 / 763 / 736 / 345 / 345 |
| 344790_Reforged_Masin2Rpg5.36_translated.w3x | 27 / 501 / 1 / 0 / 0 | 27 / 501 / 1 / 0 / 0 |
| 345730_twrpgv0.72d2_eng.w3x | 515 / 913 / 433 / 351 / 791 | 515 / 913 / 433 / 351 / 791 |
| 347622_wowr4.5.w3x | 8 / 153 / 143 / 36 / 48 | 8 / 153 / 143 / 36 / 48 |
| 348177_GaiasORPG_v1_3A(6).w3x | 100 / 544 / 388 / 387 / 1157 | 100 / 544 / 388 / 387 / 1157 |
| 350931_Nickbas ORPG v5.04b.w3x | 12 / 106 / 92 / 33 / 33 | 12 / 106 / 92 / 33 / 33 |
| 354022_TheBlackRoadRPGv139b35_2.w3x | 46 / 330 / 231 / 63 / 63 | 46 / 330 / 231 / 63 / 63 |
| 355750_WarChasers Edition Final.w3x | 0 / 19 / 19 / 6 / 6 | 0 / 19 / 19 / 6 / 6 |
| 356460_FFERPG_0.9.7.4_FIX.w3x | 63 / 373 / 231 / 133 / 256 | 63 / 373 / 231 / 133 / 256 |
| 359135_Twilight's Eve Evo RPG v7.44b.w3x | 225 / 599 / 320 / 2 / 2 | 225 / 599 / 320 / 2 / 2 |
| 71041_Master Crafters ORPG 2.7.w3x | 160 / 345 / 185 / 175 / 175 | 160 / 345 / 185 / 175 / 175 |
| 87069_Legend Of The Dragon v1000.w3x | 87 / 233 / 163 / 83 / 203 | 87 / 233 / 163 / 83 / 203 |
| twrpgv0.77d_eng.w3x | 533 / 928 / 429 / 351 / 791 | 533 / 928 / 429 / 351 / 791 |
| LOF WORLD RPGv0.74c2_eng.w3x | 522 / 944 / 458 / 379 / 891 | 522 / 944 / 458 / 379 / 891 |
| The Sacrifice RPG v1.19.29.2.w3x | 243 / 696 / 453 / 139 / 153 | 243 / 696 / 453 / 139 / 153 |
| MocKiem_v1.7.2.w3x | 323 / 1421 / 1201 / 1022 / 3425 | 323 / 1421 / 1201 / 1022 / 3425 |
| 892_TheImagicaRPGv3.8.w3x | 0 / 177 / 177 / 35 / 35 | 0 / 177 / 177 / 35 / 35 |
| 2265_LEGENDS Divinity.w3x | 36 / 70 / 61 / 19 / 19 | 36 / 70 / 61 / 19 / 19 |
| 102619_Tr1NiTY's ORPG v1.3 -P-.w3x | 14 / 187 / 163 / 88 / 111 | 14 / 187 / 163 / 88 / 111 |
| 183869_Dacia Orpg 1.29 PROS.w3x | 80 / 337 / 234 / 195 / 209 | 80 / 337 / 234 / 195 / 209 |
| 321_Wars of Warcraft ORPG.w3x | 17 / 102 / 84 / 62 / 62 | 17 / 102 / 84 / 62 / 62 |
| 213259_Golden Gods Orpg v2.6 Prot.w3x | 22 / 79 / 33 / 15 / 15 | **106 / 165 / 33 / 15 / 15** |

3 map mới tải vòng 6 (EpicWar): Dacia ORPG 1.29 PROS (183869), Wars of Warcraft ORPG (321), Golden Gods ORPG 2.6 (213259). Danh sách 29 map ghi trong BENCH_MAPS của /workspace/wc3_craft_bench/bench.py.

### Thay đổi kỹ thuật
- index_var_recipes (wc3_craft.py): công thức theo chỉ số mảng item toàn cục — gán chỉ số hằng vào biến, xóa nguyên liệu bằng RemoveItem(GetItemOfTypeFromUnitBJ(u, arr[biến])), tạo kết quả bằng CreateItemLoc(arr[biến]). Golden Gods 2.6: công thức 22 → 106, item 79 → 165.
- slot_upgrade_recipes (wc3_craft.py): nâng cấp/ghép theo ô hành trang — nhánh if có điều kiện GetItemTypeId(UnitItemInSlotBJ(u, slot))=='Ixxx', xóa đúng ô đó rồi tạo item mới. Defi4nc3: công thức 10 → 56, item 175 → 220. Golden Gods: +3 (ghép 2 viên ngọc giống nhau).
- tools/wc3_craft_f8_export.py: map 0 công thức nhưng có item vẫn xuất .pld (Imagica 0 công thức / 177 item Boss/Shop; WarChasers 0 / 19), pjass 0/0. Chỉ từ chối khi không có cả công thức lẫn item.
- Masin 2: bỏ qua theo yêu cầu, để dành sau. Khảo sát trước đó: cộng 32-bit big-endian chỉ khớp 68/8190 biểu thức '....' + '....'; cộng từng byte mod 256 khớp khoảng 1359; lưới rect udg_locationMD dựng từ gg_rct_check_Location_S/R/F.

### Kiểm thử
- Thêm tests/test_craft_v813.py (5 test); pytest tests/test_craft*.py: 86 passed.
- Rebuild /workspace/wc3_inv_dll/v7/WC3_Craft_F8_Export.exe (10.340.594 bytes, sha256 9f1c7d59bb9ed85f3638c34bc0250768b6bba6d6c862b24a319cf3511fecd39c), spec giữ assets/wc3_builtin.zip. Smoke-test Wine: Golden Gods 2.6, Defi4nc3 và Imagica (0 công thức) khớp từng byte với Linux Python.

### Còn tồn (vòng sau)
- Masin 2: rawcode protector và lưới rect udg_locationMD.
- Guilds of Hyppos: RandomDistAddItem khi widget chết, chưa có nguồn Boss.
- Twilight's Eve Evo (2 drop_items), Nickba, Tr1NiTY, Black Road, Fantasy Life: boss-drop còn thiếu.

## Vòng 7 (2026-12-27 21:38:56 UTC+7) - v8.14

Mỗi ô: recipes / items / uid_items / drop_items / n_drop_src (32/32 map pjass 0/0, 0 map tụt chỉ số).

| Map | Trước (v8.13) | Sau v8.14 |
|---|---|---|
| 156258_Kiem The v5.3.w3x | 50 / 181 / 131 / 32 / 32 | 50 / 181 / 131 / 32 / 32 |
| 192923_Thien Kiem v6.5.w3x | 37 / 212 / 162 / 61 / 61 | 37 / 212 / 162 / 61 / 61 |
| 256667_Defi4nc3's ORPG! V0.18F!.w3x | 56 / 220 / 163 / 97 / 97 | 56 / 220 / 163 / 97 / 97 |
| 315645_GoH_RPG_v1.35d_fixed_prot.w3x | 406 / 547 / 209 / 0 / 0 | 406 / 547 / 209 / 0 / 0 |
| 324635_DarkyDaemonic Sword ORPG 6.79.w3x | 283 / 651 / 442 / 296 / 296 | **283 / 653 / 444 / 298 / 312** |
| 333965_U9_Ragnarok2.2_translated.w3x | 13 / 341 / 331 / 251 / 251 | 13 / 341 / 331 / 251 / 251 |
| 340027_Fantasy Life v3.2C .w3x | 17 / 174 / 147 / 14 / 22 | 17 / 174 / 147 / 14 / 22 |
| 341005_TKoK_Eastern-3515-8d.w3x | 23 / 763 / 736 / 345 / 345 | 23 / 763 / 736 / 345 / 345 |
| 344790_Reforged_Masin2Rpg5.36_translated.w3x | 27 / 501 / 1 / 0 / 0 | 27 / 501 / 1 / 0 / 0 |
| 345730_twrpgv0.72d2_eng.w3x | 515 / 913 / 433 / 351 / 791 | 515 / 913 / 433 / 351 / 791 |
| 347622_wowr4.5.w3x | 8 / 153 / 143 / 36 / 48 | 8 / 153 / 143 / 36 / 48 |
| 348177_GaiasORPG_v1_3A(6).w3x | 100 / 544 / 388 / 387 / 1157 | 100 / 544 / 388 / 387 / 1157 |
| 350931_Nickbas ORPG v5.04b.w3x | 12 / 106 / 92 / 33 / 33 | 12 / 106 / 92 / 33 / 33 |
| 354022_TheBlackRoadRPGv139b35_2.w3x | 46 / 330 / 231 / 63 / 63 | 46 / 330 / 231 / 63 / 63 |
| 355750_WarChasers Edition Final.w3x | 0 / 19 / 19 / 6 / 6 | 0 / 19 / 19 / 6 / 6 |
| 356460_FFERPG_0.9.7.4_FIX.w3x | 63 / 373 / 231 / 133 / 256 | 63 / 373 / 231 / 133 / 256 |
| 359135_Twilight's Eve Evo RPG v7.44b.w3x | 225 / 599 / 320 / 2 / 2 | **225 / 696 / 456 / 138 / 138** |
| 71041_Master Crafters ORPG 2.7.w3x | 160 / 345 / 185 / 175 / 175 | 160 / 345 / 185 / 175 / 175 |
| 87069_Legend Of The Dragon v1000.w3x | 87 / 233 / 163 / 83 / 203 | 87 / 233 / 163 / 83 / 203 |
| twrpgv0.77d_eng.w3x | 533 / 928 / 429 / 351 / 791 | 533 / 928 / 429 / 351 / 791 |
| LOF WORLD RPGv0.74c2_eng.w3x | 522 / 944 / 458 / 379 / 891 | 522 / 944 / 458 / 379 / 891 |
| The Sacrifice RPG v1.19.29.2.w3x | 243 / 696 / 453 / 139 / 153 | **243 / 703 / 473 / 160 / 174** |
| MocKiem_v1.7.2.w3x | 323 / 1421 / 1201 / 1022 / 3425 | 323 / 1421 / 1201 / 1022 / 3425 |
| 892_TheImagicaRPGv3.8.w3x | 0 / 177 / 177 / 35 / 35 | 0 / 177 / 177 / 35 / 35 |
| 2265_LEGENDS Divinity.w3x | 36 / 70 / 61 / 19 / 19 | 36 / 70 / 61 / 19 / 19 |
| 102619_Tr1NiTY's ORPG v1.3 -P-.w3x | 14 / 187 / 163 / 88 / 111 | 14 / 187 / 163 / 88 / 111 |
| 183869_Dacia Orpg 1.29 PROS.w3x | 80 / 337 / 234 / 195 / 209 | 80 / 337 / 234 / 195 / 209 |
| 321_Wars of Warcraft ORPG.w3x | 17 / 102 / 84 / 62 / 62 | 17 / 102 / 84 / 62 / 62 |
| 213259_Golden Gods Orpg v2.6 Prot.w3x | 106 / 165 / 33 / 15 / 15 | 106 / 165 / 33 / 15 / 15 |
| 9530_DeathRing's RPG 4.1b BETA.w3x | 7 / 108 / 98 / 74 / 195 | 7 / 108 / 98 / 74 / 195 |
| 11904_opt- CoT RPG v5.4.w3x | 5 / 172 / 167 / 30 / 42 | 5 / 172 / 167 / 30 / 42 |
| 14158_Ragos ORPG Illidan's Last Bastion (v4.20).w3x | 6 / 153 / 141 / 19 / 40 | 6 / 153 / 141 / 19 / 40 |

3 map mới tải vòng 7 (EpicWar): DeathRing's RPG 4.1b BETA (9530), CoT RPG v5.4 (11904), Ragos ORPG Illidan's Last Bastion v4.20 (14158). Cả 3 đọc được script + object data, không có dấu hiệu DZ. Danh sách 32 map ghi trong BENCH_MAPS của /workspace/wc3_craft_bench/bench.py.

### Thay đổi kỹ thuật
- pool_death_drops (wc3_craft.py): Boss chết nạp pool item vào mảng (`set P[k]='Ixxx'`) rồi tạo `CreateItem(P[ngẫu nhiên])`, trực tiếp hoặc trong callback ForForce/ForGroup. Nếu trigger chết bắt nhiều loại unit nhưng pool nằm trong nhánh `if` kiểm tra đúng loại Boss thì chỉ gán cho loại đó (Twilight's Eve: bỏ các dạng Dire Frost Wolf, giữ Crypt Lord). Twilight's Eve Evo: drop_items 2 → 138, item 599 → 696, Boss/Shop 320 → 456. The Sacrifice: drop_items 139 → 160.
- range_pool_drops (wc3_craft.py): mảng item toàn cục kiểu GUI (`set arr[k]='Ixxx'`) + `CreateItemLoc(arr[GetRandomInt(lo, hi)], ...)` trong trigger chết có điều kiện loại unit. Bỏ trigger chết chung không nêu loại unit, bỏ hero người chơi, chỉ nhận item trong item_ids. DarkyDaemonic Sword: drop_items 296 → 298, n_drop_src 296 → 312, item 651 → 653. Tr1NiTY's ORPG: mẫu này đã được nhận từ trước (35 item pool đã có đủ nguồn), không đổi.

### Kiểm thử
- Thêm tests/test_craft_v814.py (4 test); pytest tests/test_craft*.py: 90 passed.

- Sửa thứ tự uid ổn định trong pool_death_drops (duyệt sorted thay vì set) để .pld không đổi giữa các lần chạy: trước khi sửa, The Sacrifice cho .pld khác nhau giữa các lần chạy do thứ tự set phụ thuộc hash seed.
- Rebuild /workspace/wc3_inv_dll/v7/WC3_Craft_F8_Export.exe (10.346.161 bytes, sha256 1e54dd653416e2f97bb60cd1d1de8e88534857f7924a5a3c0e9104aa1a645445), spec giữ assets/wc3_builtin.zip. Smoke-test Wine (chạy 2 lần mỗi map): Twilight' Eve Evo v7.44b, The Sacrifice RPG và DarkyDaemonic Sword khớp từng byte với Linux Python.
- Commit e5a683d + a696497 đã push lên feat/inv18.

### Còn tồn (vòng sau)
- Masin 2: rawcode protector và lưới rect.
- Guilds of Hyppos: chưa có nguồn Boss.
- Nickba, Fantasy Life, Black Road, DeathRing (77 CreateItemLoc tại udg_A_Point), CoT RPG, Ragos: boss-drop/công thức còn thiếu.

## Vòng 8 (2026-12-27 22:12:34 UTC+7) - v8.15

Mỗi ô: recipes / items / uid_items / drop_items / n_drop_src (35/35 map pjass 0/0, 0 map tụt chỉ số).

| Map | Trước (v8.14) | Sau v8.15 |
|---|---|---|
| 156258_Kiem The v5.3.w3x | 50 / 181 / 131 / 32 / 32 | 50 / 181 / 131 / 32 / 32 |
| 192923_Thien Kiem v6.5.w3x | 37 / 212 / 162 / 61 / 61 | 37 / 212 / 162 / 61 / 61 |
| 256667_Defi4nc3's ORPG! V0.18F!.w3x | 56 / 220 / 163 / 97 / 97 | 56 / 220 / 163 / 97 / 97 |
| 315645_GoH_RPG_v1.35d_fixed_prot.w3x | 406 / 547 / 209 / 0 / 0 | 406 / 547 / 209 / 0 / 0 |
| 324635_DarkyDaemonic Sword ORPG 6.79.w3x | 283 / 653 / 444 / 298 / 312 | 283 / 653 / 444 / 298 / 312 |
| 333965_U9_Ragnarok2.2_translated.w3x | 13 / 341 / 331 / 251 / 251 | 13 / 341 / 331 / 251 / 251 |
| 340027_Fantasy Life v3.2C .w3x | 17 / 174 / 147 / 14 / 22 | **17 / 175 / 147 / 14 / 23** |
| 341005_TKoK_Eastern-3515-8d.w3x | 23 / 763 / 736 / 345 / 345 | 23 / 763 / 736 / 345 / 345 |
| 344790_Reforged_Masin2Rpg5.36_translated.w3x | 27 / 501 / 1 / 0 / 0 | 27 / 501 / 1 / 0 / 0 |
| 345730_twrpgv0.72d2_eng.w3x | 515 / 913 / 433 / 351 / 791 | 515 / 913 / 433 / 351 / 791 |
| 347622_wowr4.5.w3x | 8 / 153 / 143 / 36 / 48 | **8 / 156 / 143 / 36 / 51** |
| 348177_GaiasORPG_v1_3A(6).w3x | 100 / 544 / 388 / 387 / 1157 | 100 / 544 / 388 / 387 / 1157 |
| 350931_Nickbas ORPG v5.04b.w3x | 12 / 106 / 92 / 33 / 33 | 12 / 106 / 92 / 33 / 33 |
| 354022_TheBlackRoadRPGv139b35_2.w3x | 46 / 330 / 231 / 63 / 63 | 46 / 330 / 231 / 63 / 63 |
| 355750_WarChasers Edition Final.w3x | 0 / 19 / 19 / 6 / 6 | **0 / 36 / 35 / 27 / 110** |
| 356460_FFERPG_0.9.7.4_FIX.w3x | 63 / 373 / 231 / 133 / 256 | **63 / 392 / 231 / 133 / 276** |
| 359135_Twilight's Eve Evo RPG v7.44b.w3x | 225 / 696 / 456 / 138 / 138 | 225 / 696 / 456 / 138 / 138 |
| 71041_Master Crafters ORPG 2.7.w3x | 160 / 345 / 185 / 175 / 175 | 160 / 345 / 185 / 175 / 175 |
| 87069_Legend Of The Dragon v1000.w3x | 87 / 233 / 163 / 83 / 203 | 87 / 233 / 163 / 83 / 203 |
| twrpgv0.77d_eng.w3x | 533 / 928 / 429 / 351 / 791 | 533 / 928 / 429 / 351 / 791 |
| LOF WORLD RPGv0.74c2_eng.w3x | 522 / 944 / 458 / 379 / 891 | 522 / 944 / 458 / 379 / 891 |
| The Sacrifice RPG v1.19.29.2.w3x | 243 / 703 / 473 / 160 / 174 | 243 / 703 / 473 / 160 / 174 |
| MocKiem_v1.7.2.w3x | 323 / 1421 / 1201 / 1022 / 3425 | 323 / 1421 / 1201 / 1022 / 3425 |
| 892_TheImagicaRPGv3.8.w3x | 0 / 177 / 177 / 35 / 35 | **0 / 183 / 183 / 41 / 153** |
| 2265_LEGENDS Divinity.w3x | 36 / 70 / 61 / 19 / 19 | **36 / 116 / 61 / 20 / 107** |
| 102619_Tr1NiTY's ORPG v1.3 -P-.w3x | 14 / 187 / 163 / 88 / 111 | **14 / 189 / 163 / 88 / 113** |
| 183869_Dacia Orpg 1.29 PROS.w3x | 80 / 337 / 234 / 195 / 209 | 80 / 337 / 234 / 195 / 209 |
| 321_Wars of Warcraft ORPG.w3x | 17 / 102 / 84 / 62 / 62 | **17 / 109 / 92 / 70 / 100** |
| 213259_Golden Gods Orpg v2.6 Prot.w3x | 106 / 165 / 33 / 15 / 15 | **106 / 165 / 33 / 15 / 17** |
| 9530_DeathRing's RPG 4.1b BETA.w3x | 7 / 108 / 98 / 74 / 195 | **7 / 124 / 98 / 74 / 220** |
| 11904_opt- CoT RPG v5.4.w3x | 5 / 172 / 167 / 30 / 42 | **5 / 175 / 167 / 30 / 45** |
| 14158_Ragos ORPG Illidan's Last Bastion (v4.20).w3x | 6 / 153 / 141 / 19 / 40 | 6 / 153 / 141 / 19 / 40 |
| 661_FFOpenRPG4.1.w3x | 20 / 128 / 120 / 29 / 29 | **20 / 161 / 155 / 74 / 269** |
| 511_WOA Remix.w3x | 23 / 103 / 87 / 66 / 66 | **23 / 118 / 104 / 83 / 184** |
| 4597_Julian's_RPG_1.1.w3x | 10 / 171 / 156 / 149 / 149 | **10 / 171 / 156 / 149 / 405** |

3 map mới tải vòng 8 (EpicWar): Final Fantasy Open RPG 4.1 (661), Wars of Azeroth ORPG Remix (511), Julian's RPG 1.1 (4597). Cả 3 đọc được script + object data, không có dấu hiệu DZ. Danh sách 35 map ghi trong BENCH_MAPS của /workspace/wc3_craft_bench/bench.py.

Lưu ý chỉ số: drop_items trong bench.py chỉ đếm item có nguồn rơi kèm rawcode unit (uids). Nguồn rơi chung "Rơi khi quái chết (bảng rơi chung)" không có uid nên làm tăng items và n_drop_src, không tăng drop_items.

### Thay đổi kỹ thuật
- compact_gui_ws (wc3_craft.py, áp dụng khi tạo Script): bỏ khoảng trắng/tab kiểu GUI World Editor ngay sau "(", ngay trước ")" và ngay trước ",", giữ khoảng trắng sau "," (để bằng chứng AI vẫn khớp nguyên văn), không đụng chuỗi, rawcode và chú thích. Nhờ đó TriggerRegisterAnyUnitEventBJ( t, EVENT_PLAYER_UNIT_DEATH ), TriggerAddAction( t, function F ), TriggerAddCondition( t, Condition( function C ) ) và các lời gọi có khoảng trắng trong ngoặc được nhận như script xuất thường. FF Open RPG 4.1: drop_items 29 -> 74, Boss/Shop 120 -> 155, item 128 -> 161. WOA Remix: drop_items 66 -> 83, Boss/Shop 87 -> 104. Julian's RPG: n_drop_src 149 -> 405. WarChasers: drop_items 6 -> 27, Boss/Shop 19 -> 35. Imagica: drop_items 35 -> 41. LEGENDS Divinity: item 70 -> 116. Wars of Warcraft: drop_items 62 -> 70.
- dying_loc_drops (wc3_craft.py): trigger chết lưu vị trí quái chết (set P = GetUnitLoc(GetDyingUnit()/GetTriggerUnit())) rồi CreateItemLoc('Ixxx', P), hoặc tạo trực tiếp tại GetUnitLoc(GetDyingUnit()) / CreateItem('Ixxx', GetUnitX(GetDyingUnit()), GetUnitY(GetDyingUnit())). Nhánh if kiểm tra loại unit thì gắn loại đó (bỏ hero người chơi); trigger chết chung không nêu loại unit thì ghi nguồn rơi chung khi quái chết, chỉ khi item chưa có nguồn rơi nào. Chỉ nhận item trong item_ids, duyệt sorted. DeathRing 4.1b: item 108 -> 124, n_drop_src 195 -> 220. CoT RPG 5.4: item 172 -> 175, n_drop_src 42 -> 45. Thêm nguồn cho Fantasy Life, WoW Reforged 4.5, FF Epic RPG, Tr1NiTY, Golden Gods.
- Ragos ORPG v4.20: không đổi; các lệnh CreateItemLoc rawcode của trigger Boss chết đã được nhận từ trước, phần item còn thiếu không nằm trong các lệnh tạo item bằng rawcode.

### Kiểm thử
- Thêm tests/test_craft_v815.py (6 test); pytest tests/test_craft*.py: 96 passed.
- .pld của 35 map giống nhau giữa 2 lần chạy (deterministic).

- Rebuild /workspace/wc3_inv_dll/v7/WC3_Craft_F8_Export.exe (10351613 bytes, sha256 a2775e32e3b0fbe80c1992b063c5673958a41df1861ca7cfbe38bd84032753d8), spec giữ assets/wc3_builtin.zip. Smoke-test Wine (2 lần mỗi map): FF Open RPG 4.1, WOA Remix, Julian's RPG 1.1 và DeathRing 4.1b khớp từng byte với Linux Python (cùng tên map không đuôi .w3x như exe đặt).
- Commit 54e7a02 đã push lên feat/inv18.
- Cập nhật exe: 2026-12-27 22:12:47 UTC+7

## Vòng 9 (2026-12-27 22:47:37 UTC+7) - v8.16

Mỗi ô: recipes / items / uid_items / drop_items / n_drop_src (38/38 map pjass 0/0, 0 map tụt chỉ số).

| Map | Trước (v8.15) | Sau v8.16 |
|---|---|---|
| 156258_Kiem The v5.3.w3x | 50 / 181 / 131 / 32 / 32 | 50 / 181 / 131 / 32 / 32 |
| 192923_Thien Kiem v6.5.w3x | 37 / 212 / 162 / 61 / 61 | 37 / 212 / 162 / 61 / 61 |
| 256667_Defi4nc3's ORPG! V0.18F!.w3x | 56 / 220 / 163 / 97 / 97 | 56 / 220 / 163 / 97 / 97 |
| 315645_GoH_RPG_v1.35d_fixed_prot.w3x | 406 / 547 / 209 / 0 / 0 | 406 / 547 / 209 / 0 / 0 |
| 324635_DarkyDaemonic Sword ORPG 6.79.w3x | 283 / 653 / 444 / 298 / 312 | **283 / 653 / 444 / 298 / 316** |
| 333965_U9_Ragnarok2.2_translated.w3x | 13 / 341 / 331 / 251 / 251 | 13 / 341 / 331 / 251 / 251 |
| 340027_Fantasy Life v3.2C .w3x | 17 / 175 / 147 / 14 / 23 | 17 / 175 / 147 / 14 / 23 |
| 341005_TKoK_Eastern-3515-8d.w3x | 23 / 763 / 736 / 345 / 345 | 23 / 763 / 736 / 345 / 345 |
| 344790_Reforged_Masin2Rpg5.36_translated.w3x | 27 / 501 / 1 / 0 / 0 | 27 / 501 / 1 / 0 / 0 |
| 345730_twrpgv0.72d2_eng.w3x | 515 / 913 / 433 / 351 / 791 | 515 / 913 / 433 / 351 / 791 |
| 347622_wowr4.5.w3x | 8 / 156 / 143 / 36 / 51 | 8 / 156 / 143 / 36 / 51 |
| 348177_GaiasORPG_v1_3A(6).w3x | 100 / 544 / 388 / 387 / 1157 | 100 / 544 / 388 / 387 / 1157 |
| 350931_Nickbas ORPG v5.04b.w3x | 12 / 106 / 92 / 33 / 33 | 12 / 106 / 92 / 33 / 33 |
| 354022_TheBlackRoadRPGv139b35_2.w3x | 46 / 330 / 231 / 63 / 63 | **46 / 376 / 296 / 165 / 201** |
| 355750_WarChasers Edition Final.w3x | 0 / 36 / 35 / 27 / 110 | 0 / 36 / 35 / 27 / 110 |
| 356460_FFERPG_0.9.7.4_FIX.w3x | 63 / 392 / 231 / 133 / 276 | 63 / 392 / 231 / 133 / 276 |
| 359135_Twilight's Eve Evo RPG v7.44b.w3x | 225 / 696 / 456 / 138 / 138 | 225 / 696 / 456 / 138 / 138 |
| 71041_Master Crafters ORPG 2.7.w3x | 160 / 345 / 185 / 175 / 175 | 160 / 345 / 185 / 175 / 175 |
| 87069_Legend Of The Dragon v1000.w3x | 87 / 233 / 163 / 83 / 203 | 87 / 233 / 163 / 83 / 203 |
| twrpgv0.77d_eng.w3x | 533 / 928 / 429 / 351 / 791 | 533 / 928 / 429 / 351 / 791 |
| LOF WORLD RPGv0.74c2_eng.w3x | 522 / 944 / 458 / 379 / 891 | 522 / 944 / 458 / 379 / 891 |
| The Sacrifice RPG v1.19.29.2.w3x | 243 / 703 / 473 / 160 / 174 | 243 / 703 / 473 / 160 / 174 |
| MocKiem_v1.7.2.w3x | 323 / 1421 / 1201 / 1022 / 3425 | 323 / 1421 / 1201 / 1022 / 3425 |
| 892_TheImagicaRPGv3.8.w3x | 0 / 183 / 183 / 41 / 153 | 0 / 183 / 183 / 41 / 153 |
| 2265_LEGENDS Divinity.w3x | 36 / 116 / 61 / 20 / 107 | 36 / 116 / 61 / 20 / 107 |
| 102619_Tr1NiTY's ORPG v1.3 -P-.w3x | 14 / 189 / 163 / 88 / 113 | 14 / 189 / 163 / 88 / 113 |
| 183869_Dacia Orpg 1.29 PROS.w3x | 80 / 337 / 234 / 195 / 209 | 80 / 337 / 234 / 195 / 209 |
| 321_Wars of Warcraft ORPG.w3x | 17 / 109 / 92 / 70 / 100 | 17 / 109 / 92 / 70 / 100 |
| 213259_Golden Gods Orpg v2.6 Prot.w3x | 106 / 165 / 33 / 15 / 17 | 106 / 165 / 33 / 15 / 17 |
| 9530_DeathRing's RPG 4.1b BETA.w3x | 7 / 124 / 98 / 74 / 220 | 7 / 124 / 98 / 74 / 220 |
| 11904_opt- CoT RPG v5.4.w3x | 5 / 175 / 167 / 30 / 45 | 5 / 175 / 167 / 30 / 45 |
| 14158_Ragos ORPG Illidan's Last Bastion (v4.20).w3x | 6 / 153 / 141 / 19 / 40 | 6 / 153 / 141 / 19 / 40 |
| 661_FFOpenRPG4.1.w3x | 20 / 161 / 155 / 74 / 269 | 20 / 161 / 155 / 74 / 269 |
| 511_WOA Remix.w3x | 23 / 118 / 104 / 83 / 184 | 23 / 118 / 104 / 83 / 184 |
| 4597_Julian's_RPG_1.1.w3x | 10 / 171 / 156 / 149 / 405 | 10 / 171 / 156 / 149 / 405 |
| 11921_COT RPG Plains of Medea v2.4x.w3x | 7 / 187 / 178 / 37 / 40 | 7 / 187 / 178 / 37 / 40 |
| 33972_Ragos ORPG (7.50).w3x | 8 / 195 / 183 / 70 / 207 | 8 / 195 / 183 / 70 / 207 |
| 359157_Fantasy_World_RPG_15.03_F4_Reforged.w3x | 129 / 562 / 343 / 11 / 11 | **129 / 564 / 345 / 13 / 13** |

3 map mới tải vòng 9 (EpicWar): Fantasy World RPG v15.03 F4 (359157), Ragos ORPG 7.50 (33972), COT RPG Plains of Medea v2.4x (11921). Cả 3 đọc được script + object data, không có lời gọi Dz. Danh sách 38 map ghi trong BENCH_MAPS của /workspace/wc3_craft_bench/bench.py.

### Thay đổi kỹ thuật
- typed_alias_drops (wc3_craft.py): trigger chết lưu unit chết vào biến unit cục bộ (local unit u=GetTriggerUnit()/GetDyingUnit()) rồi lưu loại unit vào biến integer cục bộ (local integer ut=GetUnitTypeId(u)). Nhánh if/elseif so sánh ut=='xxxx' (hoặc GetUnitTypeId trực tiếp) hoặc HaveSavedInteger/HaveSavedBoolean(ht, nhóm, ut) thì gắn các loại unit đó. Nhóm hashtable được nhận tới 40 loại (death_drops cũ bỏ nhóm > 12), nên nhóm Boss/quái 13-24 loại của Black Road không bị bỏ. Trong nhánh, nhận item tạo trực tiếp, qua hàm wrapper (F(id,..) -> CreateItem, F(pool,..) -> PlaceRandomItem) và qua mảng item cục bộ (set arr[k]='Ixxx' rồi wrapper(arr[GetRandomInt(lo,hi)],..); mảng bị gán giá trị không phải item thì xóa ô đó). Nhánh else của điều kiện loại unit không kế thừa loại đó; nhánh if phủ định không gắn loại unit. Điều kiện trigger chỉ lấy trong cùng khối set <biến>=CreateTrigger() có đăng ký sự kiện chết, tránh ghép điều kiện của sự kiện khác khi biến trigger bị dùng lại (Fantasy World dùng lại một biến trigger cho nhiều sự kiện; nếu không tách khối thì hero người chơi bị gắn nhầm làm nguồn rơi). Bỏ hero người chơi, chỉ nhận item trong item_ids, uid sắp xếp sorted.
- Kết quả: The Black Road 1.39b3.5 item 330 -> 376, Boss/Shop 231 -> 296, drop_items 63 -> 165, n_drop_src 63 -> 201. Fantasy World RPG 15.03 item 562 -> 564, Boss/Shop 343 -> 345, drop_items 11 -> 13. DarkyDaemonic Sword 6.79 n_drop_src 312 -> 316.
- Cải tiến #2 không làm riêng: cùng bộ nhận diện đã áp dụng cho map mới Fantasy World RPG; pool theo cấp độ quái của Black Road không nêu loại unit nên không gắn được uid nếu không suy từ object data.

### Kiểm thử
- Thêm tests/test_craft_v816.py (6 test); pytest tests/test_craft*.py: 102 passed.
- .pld của 38 map giống nhau giữa 2 lần chạy (deterministic).

- Rebuild /workspace/wc3_inv_dll/v7/WC3_Craft_F8_Export.exe (10358967 bytes, sha256 d9201d4fa1a06fd4bdfe4a62185c17f12a74809c550731ba3c402e86a781dd73), spec giữ assets/wc3_builtin.zip. Smoke-test Wine (2 lần mỗi map): The Black Road 1.39b3.5, Fantasy World RPG 15.03 và DarkyDaemonic Sword 6.79 khớp từng byte với Linux Python (cùng tên map không đuôi .w3x như exe đặt).

## Vòng 10 (2026-12-27 23:49:17 UTC+7) - v8.17

Mỗi ô: recipes / items / uid_items / drop_items / n_drop_src (41/41 map pjass [0, 0], 0 map tụt chỉ số).

| Map | Trước (r10_before, v8.16) | Sau v8.17 |
|---|---|---|
| 156258_Kiem The v5.3.w3x | 50 / 181 / 131 / 32 / 32 | 50 / 181 / 131 / 32 / 32 |
| 192923_Thien Kiem v6.5.w3x | 37 / 212 / 162 / 61 / 61 | 37 / 212 / 162 / 61 / 61 |
| 256667_Defi4nc3's ORPG! V0.18F!.w3x | 56 / 220 / 163 / 97 / 97 | 56 / 220 / 163 / 97 / 97 |
| 315645_GoH_RPG_v1.35d_fixed_prot.w3x | 406 / 547 / 209 / 0 / 0 | 406 / 547 / 209 / 0 / 0 |
| 324635_DarkyDaemonic Sword ORPG 6.79.w3x | 283 / 653 / 444 / 298 / 316 | 283 / 653 / 444 / 298 / 316 |
| 333965_U9_Ragnarok2.2_translated.w3x | 13 / 341 / 331 / 251 / 251 | 13 / 341 / 331 / 251 / 251 |
| 340027_Fantasy Life v3.2C .w3x | 17 / 175 / 147 / 14 / 23 | 17 / 175 / 147 / 14 / 23 |
| 341005_TKoK_Eastern-3515-8d.w3x | 23 / 763 / 736 / 345 / 345 | 23 / 763 / 736 / 345 / 345 |
| 344790_Reforged_Masin2Rpg5.36_translated.w3x | 27 / 501 / 1 / 0 / 0 | 27 / 501 / 1 / 0 / 0 |
| 345730_twrpgv0.72d2_eng.w3x | 515 / 913 / 433 / 351 / 791 | 515 / 913 / 433 / 351 / 791 |
| 347622_wowr4.5.w3x | 8 / 156 / 143 / 36 / 51 | 8 / 156 / 143 / 36 / 51 |
| 348177_GaiasORPG_v1_3A(6).w3x | 100 / 544 / 388 / 387 / 1157 | 100 / 544 / 388 / 387 / 1157 |
| 350931_Nickbas ORPG v5.04b.w3x | 12 / 106 / 92 / 33 / 33 | 12 / 106 / 92 / 33 / 33 |
| 354022_TheBlackRoadRPGv139b35_2.w3x | 46 / 376 / 296 / 165 / 201 | 46 / 376 / 296 / 165 / 201 |
| 355750_WarChasers Edition Final.w3x | 0 / 36 / 35 / 27 / 110 | 0 / 36 / 35 / 27 / 110 |
| 356460_FFERPG_0.9.7.4_FIX.w3x | 63 / 392 / 231 / 133 / 276 | 63 / 392 / 231 / 133 / 276 |
| 359135_Twilight's Eve Evo RPG v7.44b.w3x | 225 / 696 / 456 / 138 / 138 | 225 / 696 / 456 / 138 / 138 |
| 71041_Master Crafters ORPG 2.7.w3x | 160 / 345 / 185 / 175 / 175 | 160 / 345 / 185 / 175 / 175 |
| 87069_Legend Of The Dragon v1000.w3x | 87 / 233 / 163 / 83 / 203 | 87 / 233 / 163 / 83 / 203 |
| twrpgv0.77d_eng.w3x | 533 / 928 / 429 / 351 / 791 | 533 / 928 / 429 / 351 / 791 |
| LOF WORLD RPGv0.74c2_eng.w3x | 522 / 944 / 458 / 379 / 891 | 522 / 944 / 458 / 379 / 891 |
| The Sacrifice RPG v1.19.29.2.w3x | 243 / 703 / 473 / 160 / 174 | 243 / 703 / 473 / 160 / 174 |
| MocKiem_v1.7.2.w3x | 323 / 1421 / 1201 / 1022 / 3425 | 323 / 1421 / 1201 / 1022 / 3425 |
| 892_TheImagicaRPGv3.8.w3x | 0 / 183 / 183 / 41 / 153 | 0 / 183 / 183 / 41 / 153 |
| 2265_LEGENDS Divinity.w3x | 36 / 116 / 61 / 20 / 107 | 36 / 116 / 61 / 20 / 107 |
| 102619_Tr1NiTY's ORPG v1.3 -P-.w3x | 14 / 189 / 163 / 88 / 113 | 14 / 189 / 163 / 88 / 113 |
| 183869_Dacia Orpg 1.29 PROS.w3x | 80 / 337 / 234 / 195 / 209 | 80 / 337 / 234 / 195 / 209 |
| 321_Wars of Warcraft ORPG.w3x | 17 / 109 / 92 / 70 / 100 | 17 / 109 / 92 / 70 / 100 |
| 213259_Golden Gods Orpg v2.6 Prot.w3x | 106 / 165 / 33 / 15 / 17 | 106 / 165 / 33 / 15 / 17 |
| 9530_DeathRing's RPG 4.1b BETA.w3x | 7 / 124 / 98 / 74 / 220 | 7 / 124 / 98 / 74 / 220 |
| 11904_opt- CoT RPG v5.4.w3x | 5 / 175 / 167 / 30 / 45 | 5 / 175 / 167 / 30 / 45 |
| 14158_Ragos ORPG Illidan's Last Bastion (v4.20).w3x | 6 / 153 / 141 / 19 / 40 | 6 / 153 / 141 / 19 / 40 |
| 661_FFOpenRPG4.1.w3x | 20 / 161 / 155 / 74 / 269 | 20 / 161 / 155 / 74 / 269 |
| 511_WOA Remix.w3x | 23 / 118 / 104 / 83 / 184 | 23 / 118 / 104 / 83 / 184 |
| 4597_Julian's_RPG_1.1.w3x | 10 / 171 / 156 / 149 / 405 | 10 / 171 / 156 / 149 / 405 |
| 11921_COT RPG Plains of Medea v2.4x.w3x | 7 / 187 / 178 / 37 / 40 | 7 / 187 / 178 / 37 / 40 |
| 33972_Ragos ORPG (7.50).w3x | 8 / 195 / 183 / 70 / 207 | 8 / 195 / 183 / 70 / 207 |
| 359157_Fantasy_World_RPG_15.03_F4_Reforged.w3x | 129 / 564 / 345 / 13 / 13 | **129 / 797 / 663 / 347 / 348** |
| 359139_Rise of the Horde RPG 1.21.w3x | 2 / 193 / 155 / 74 / 197 | 2 / 193 / 155 / 74 / 197 |
| 91165_Final Fantasy ORPG 1.18.w3x | 20 / 166 / 160 / 79 / 122 | 20 / 166 / 160 / 79 / 122 |
| 18828_Ragos ORPG The Frozen Throne (6.00).w3x | 8 / 147 / 133 / 13 / 26 | 8 / 147 / 133 / 13 / 26 |
| **Tổng 41 map** | 4247 / 14839 / 10048 / 5682 / 12008 | **4247 / 15072 / 10366 / 6016 / 12343** |

3 map mới tải vòng 10 (EpicWar): Rise of the Horde RPG 1.21 (359139), Final Fantasy ORPG 1.18 (91165), Ragos ORPG The Frozen Throne 6.00 (18828).

### Thay đổi kỹ thuật
- ht_registry_drops (wc3_craft.py, gắn vào build sau typed_alias_drops, ref ht-registry): nhận bảng rơi được đăng ký vào hashtable theo loại unit. Hàm thêm mục tăng LoadInteger(HT, khóa, 0)+1 rồi SaveInteger(HT, khóa, chỉ số, item). Chỉ nhận hashtable được đọc lại trong trigger chết (EVENT_PLAYER_UNIT_DEATH / EVENT_UNIT_DEATH) theo GetUnitTypeId(GetTriggerUnit()/GetDyingUnit()), và giá trị đọc ra được đưa vào hàm tạo item. Ô chứa item là chỉ số mà hàm đọc khi chết đưa vào hàm tạo item, nên ô loại unit (chỉ số * 3) không bị lấy nhầm làm item. Hàm đăng ký gọi hàm thêm mục thì suy ra vị trí tham số item và loại unit, kể cả khi thứ tự tham số khác nhau giữa các hàm đăng ký.
- Lọc item_ids và unit_names, bỏ playable_hero_types; danh sách item và uid luôn sorted để kết quả deterministic. Không ghi lại uid đã có ở nguồn rơi khác.
- Không sửa jass_sources trong đợt này để giữ nguyên n_drop_src trên Ragos. Cải tiến #2 (gắn unit cho ItemTable*_DropItems của Ragos) không làm theo yêu cầu chốt gọn: các hàm đó không được gọi trong script và map không có war3mapUnits.doo.
- Kết quả: chỉ Fantasy World RPG 15.03 đổi: items 564 -> 797, uid_items 345 -> 663, drop_items 13 -> 347, n_drop_src 13 -> 348, recipes giữ 129. ht_registry_drops trả 335 item / 537 cặp / 165 loại unit trên map này.
- Soi mẫu Fantasy World: I008 Old Orc Sword[Normal] Rơi từ Orc D:o003; I0ER Hell Orc Eyeball Rơi từ Hell Orc D:u02E; I0IJ Sword of Darkness[Divine] Rơi từ Knight of Darkness D:u03O; I004 Crude Armor[Normal] Rơi từ Orc D:o003. 165 loại unit nguồn đều là quái/boss theo tên. playable_hero_types trả về rỗng. u049, u0A9, u0AC có lệnh tạo cho Player(12) hoặc PLAYER_NEUTRAL_AGGRESSIVE nên là quái/boss (Watcher of the Boundary...), không phải hero người chơi.

### Kiểm thử
- Thêm tests/test_craft_v817.py (6 test: thứ tự tham số khác nhau, ô loại không bị lấy làm item, không có hàm đọc khi chết, hàm đọc khi chết không tạo item, lọc item/unit/hero người chơi, deterministic sorted); pytest tests/test_craft*.py: 108 passed.
- .pld của 41 map giống nhau giữa 2 lần chạy (deterministic).

- Rebuild /workspace/wc3_inv_dll/v7/WC3_Craft_F8_Export.exe (10365670 bytes, sha256 a147384c1ef8c8d3ee3ebc4a9a291afb7670eed45532108e6d6e4c68834e02ea), spec giữ assets/wc3_builtin.zip. Smoke-test Wine (2 lần mỗi map): Fantasy World RPG 15.03 (177705 bytes), Rise of the Horde RPG 1.21 (35995 bytes) và The Black Road 1.39b3.5 (76929 bytes) khớp từng byte với Linux Python (cùng tên map không đuôi .w3x). So với .pld của bench chỉ khác dòng tiêu đề H| vì bench truyền tên file kèm .w3x.

## Vòng 11 (2026-12-28 00:43:44 UTC+7) - v8.18

Mỗi ô: recipes / items / uid_items / drop_items / n_drop_src (44/44 map pjass [0, 0], 0 map tụt chỉ số).

| Map | Trước (r11_before, v8.17) | Sau v8.18 |
|---|---|---|
| 156258_Kiem The v5.3.w3x | 50 / 181 / 131 / 32 / 32 | 50 / 181 / 131 / 32 / 32 |
| 192923_Thien Kiem v6.5.w3x | 37 / 212 / 162 / 61 / 61 | 37 / 212 / 162 / 61 / 61 |
| 256667_Defi4nc3's ORPG! V0.18F!.w3x | 56 / 220 / 163 / 97 / 97 | 56 / 220 / 163 / 97 / 97 |
| 315645_GoH_RPG_v1.35d_fixed_prot.w3x | 406 / 547 / 209 / 0 / 0 | **406 / 547 / 209 / 0 / 14** |
| 324635_DarkyDaemonic Sword ORPG 6.79.w3x | 283 / 653 / 444 / 298 / 316 | 283 / 653 / 444 / 298 / 316 |
| 333965_U9_Ragnarok2.2_translated.w3x | 13 / 341 / 331 / 251 / 251 | 13 / 341 / 331 / 251 / 251 |
| 340027_Fantasy Life v3.2C .w3x | 17 / 175 / 147 / 14 / 23 | 17 / 175 / 147 / 14 / 23 |
| 341005_TKoK_Eastern-3515-8d.w3x | 23 / 763 / 736 / 345 / 345 | 23 / 763 / 736 / 345 / 345 |
| 344790_Reforged_Masin2Rpg5.36_translated.w3x | 27 / 501 / 1 / 0 / 0 | **27 / 502 / 1 / 0 / 2** |
| 345730_twrpgv0.72d2_eng.w3x | 515 / 913 / 433 / 351 / 791 | 515 / 913 / 433 / 351 / 791 |
| 347622_wowr4.5.w3x | 8 / 156 / 143 / 36 / 51 | 8 / 156 / 143 / 36 / 51 |
| 348177_GaiasORPG_v1_3A(6).w3x | 100 / 544 / 388 / 387 / 1157 | 100 / 544 / 388 / 387 / 1157 |
| 350931_Nickbas ORPG v5.04b.w3x | 12 / 106 / 92 / 33 / 33 | 12 / 106 / 92 / 33 / 33 |
| 354022_TheBlackRoadRPGv139b35_2.w3x | 46 / 376 / 296 / 165 / 201 | 46 / 376 / 296 / 165 / 201 |
| 355750_WarChasers Edition Final.w3x | 0 / 36 / 35 / 27 / 110 | 0 / 36 / 35 / 27 / 110 |
| 356460_FFERPG_0.9.7.4_FIX.w3x | 63 / 392 / 231 / 133 / 276 | **63 / 392 / 231 / 133 / 336** |
| 359135_Twilight's Eve Evo RPG v7.44b.w3x | 225 / 696 / 456 / 138 / 138 | 225 / 696 / 456 / 138 / 138 |
| 71041_Master Crafters ORPG 2.7.w3x | 160 / 345 / 185 / 175 / 175 | 160 / 345 / 185 / 175 / 175 |
| 87069_Legend Of The Dragon v1000.w3x | 87 / 233 / 163 / 83 / 203 | **87 / 233 / 163 / 83 / 238** |
| twrpgv0.77d_eng.w3x | 533 / 928 / 429 / 351 / 791 | 533 / 928 / 429 / 351 / 791 |
| LOF WORLD RPGv0.74c2_eng.w3x | 522 / 944 / 458 / 379 / 891 | 522 / 944 / 458 / 379 / 891 |
| The Sacrifice RPG v1.19.29.2.w3x | 243 / 703 / 473 / 160 / 174 | 243 / 703 / 473 / 160 / 174 |
| MocKiem_v1.7.2.w3x | 323 / 1421 / 1201 / 1022 / 3425 | 323 / 1421 / 1201 / 1022 / 3425 |
| 892_TheImagicaRPGv3.8.w3x | 0 / 183 / 183 / 41 / 153 | 0 / 183 / 183 / 41 / 153 |
| 2265_LEGENDS Divinity.w3x | 36 / 116 / 61 / 20 / 107 | 36 / 116 / 61 / 20 / 107 |
| 102619_Tr1NiTY's ORPG v1.3 -P-.w3x | 14 / 189 / 163 / 88 / 113 | 14 / 189 / 163 / 88 / 113 |
| 183869_Dacia Orpg 1.29 PROS.w3x | 80 / 337 / 234 / 195 / 209 | 80 / 337 / 234 / 195 / 209 |
| 321_Wars of Warcraft ORPG.w3x | 17 / 109 / 92 / 70 / 100 | 17 / 109 / 92 / 70 / 100 |
| 213259_Golden Gods Orpg v2.6 Prot.w3x | 106 / 165 / 33 / 15 / 17 | 106 / 165 / 33 / 15 / 17 |
| 9530_DeathRing's RPG 4.1b BETA.w3x | 7 / 124 / 98 / 74 / 220 | **7 / 124 / 98 / 74 / 222** |
| 11904_opt- CoT RPG v5.4.w3x | 5 / 175 / 167 / 30 / 45 | **5 / 179 / 169 / 32 / 70** |
| 14158_Ragos ORPG Illidan's Last Bastion (v4.20).w3x | 6 / 153 / 141 / 19 / 40 | 6 / 153 / 141 / 19 / 40 |
| 661_FFOpenRPG4.1.w3x | 20 / 161 / 155 / 74 / 269 | 20 / 161 / 155 / 74 / 269 |
| 511_WOA Remix.w3x | 23 / 118 / 104 / 83 / 184 | 23 / 118 / 104 / 83 / 184 |
| 4597_Julian's_RPG_1.1.w3x | 10 / 171 / 156 / 149 / 405 | 10 / 171 / 156 / 149 / 405 |
| 11921_COT RPG Plains of Medea v2.4x.w3x | 7 / 187 / 178 / 37 / 40 | **7 / 190 / 181 / 41 / 86** |
| 33972_Ragos ORPG (7.50).w3x | 8 / 195 / 183 / 70 / 207 | **8 / 195 / 183 / 70 / 215** |
| 359157_Fantasy_World_RPG_15.03_F4_Reforged.w3x | 129 / 797 / 663 / 347 / 348 | 129 / 797 / 663 / 347 / 348 |
| 359139_Rise of the Horde RPG 1.21.w3x | 2 / 193 / 155 / 74 / 197 | **2 / 193 / 159 / 78 / 199** |
| 91165_Final Fantasy ORPG 1.18.w3x | 20 / 166 / 160 / 79 / 122 | 20 / 166 / 160 / 79 / 122 |
| 18828_Ragos ORPG The Frozen Throne (6.00).w3x | 8 / 147 / 133 / 13 / 26 | 8 / 147 / 133 / 13 / 26 |
| 119359_Dragon Heart's ORPG 1.4b.w3x | 12 / 113 / 95 / 63 / 67 | 12 / 113 / 95 / 63 / 67 |
| 67637_Forlorn ORPG v.3.1.1.w3x | 13 / 197 / 178 / 133 / 133 | 13 / 197 / 178 / 133 / 133 |
| 213_WaugriffsCOTRPG3.1.w3x | 1 / 166 / 163 / 38 / 85 | 1 / 166 / 163 / 38 / 85 |
| **Tổng 44 map** | 4273 / 15548 / 10802 / 6250 / 12628 | **4273 / 15556 / 10811 / 6260 / 12822** |

3 map mới vòng 11 (EpicWar, đã tải ở vòng 10 nhưng chưa đưa vào benchmark): Dragon Heart's ORPG 1.4b (119359), Forlorn ORPG v3.1.1 (67637), Waugriff's COT RPG 3.1 (213). Cả 3 đọc được script + object data, không có lời gọi DzAPI. Danh sách 44 map ghi trong BENCH_MAPS của /workspace/wc3_craft_bench/bench.py. Mục tiêu dừng ở 50 map.

### Thay đổi kỹ thuật
- RandomDistAddItem với tỉ lệ ký tự JASS (wc3_craft.py, jass_sources): đối số thứ 2 trước đây chỉ nhận số thập phân (\d+). Nay nhận ký tự đơn JASS ('d' = 100, '2' = 50, 'x' = 120), số hex $.. / 0x.., số trong ngoặc, và biểu thức khác 0 (ghi nguồn không kèm %). Tỉ lệ 0 / -1 bị bỏ. Đối số item nhận thêm rawcode thập phân khi thuộc danh sách item của war3map.w3t. Hàm World Editor *_DropItems của CoT/Medea hay ghi tỉ lệ 100% bằng 'd', nên các dòng đó bị bỏ qua trước đây; nguồn rơi được ghi với ref = tên hàm rồi unit_death_actions gắn uid quái/boss.
- we_unit_death_drops / _drop_fn_items đã đọc item qua id_of (có rawcode thập phân) và không phụ thuộc tỉ lệ, nên không cần sửa.
- Mảng loại unit toàn cục (_unit_type_arrays + _arr_cond_units): GetUnitTypeId(GetDyingUnit()/GetTriggerUnit()) == arr[k] hoặc ngược lại, với set arr[k]='xxxx'; ô bị gán hai giá trị khác nhau thì bỏ. Gắn vào _pd_cond_units (pool_death_drops, range_pool_drops, dying_loc_drops), death_drops và typed_alias_drops. Lọc unit_names; danh sách sắp xếp sorted.
- Soi mẫu: COT Plains of Medea: I02I Berzerks blood lust Rơi từ Othr (100%); I041 Key of Valor Rơi từ Nbbc (100%); I04B Jewel of the Horde Rơi từ Opgh (100%). CoT RPG 5.4: drop_items 30 -> 32, n_drop_src 45 -> 70. Rise of the Horde 1.21: I00X Shadow Orb Fragment Rơi từ Berserk Elemental (n005); I05F Druid Pouch Rơi từ Frost Wolf, Giant Frost Wolf (n032, nwwg); I04I Enchanted Gemstone Rơi từ Orc Warlock, Raider, Grunt; I05Z Druid Pouch Rơi từ Blue Dragon, Elder Hydra.
- GoH RPG: 14 nguồn rơi mới không có uid (hàm jjii11i gắn vào destructable chết, rawcode item thập phân), nên drop_items vẫn 0.

### Kiểm thử
- Thêm tests/test_craft_v818.py (8 test: dạng tỉ lệ, tỉ lệ 0 bị bỏ, rawcode thập phân, jass_sources với 'd'/0x, số thập phân giữ nguyên, tra mảng loại unit + ô xung đột, không nhận unit không phải quái chết, deterministic); pytest tests/test_craft*.py: 116 passed.
- .pld của 44 map giống nhau giữa 2 lần chạy (deterministic).

## Vòng 12 (2026-12-28 01:21:25 UTC+7) - v8.19

Mỗi ô: recipes / items / uid_items / drop_items / n_drop_src (47/47 map pjass [0, 0], 0 map tụt chỉ số).

| Map | Trước (r12_before, v8.18) | Sau v8.19 |
|---|---|---|
| 156258_Kiem The v5.3.w3x | 50 / 181 / 131 / 32 / 32 | 50 / 181 / 131 / 32 / 32 |
| 192923_Thien Kiem v6.5.w3x | 37 / 212 / 162 / 61 / 61 | 37 / 212 / 162 / 61 / 61 |
| 256667_Defi4nc3's ORPG! V0.18F!.w3x | 56 / 220 / 163 / 97 / 97 | 56 / 220 / 163 / 97 / 97 |
| 315645_GoH_RPG_v1.35d_fixed_prot.w3x | 406 / 547 / 209 / 0 / 14 | 406 / 547 / 209 / 0 / 14 |
| 324635_DarkyDaemonic Sword ORPG 6.79.w3x | 283 / 653 / 444 / 298 / 316 | 283 / 653 / 444 / 298 / 316 |
| 333965_U9_Ragnarok2.2_translated.w3x | 13 / 341 / 331 / 251 / 251 | 13 / 341 / 331 / 251 / 251 |
| 340027_Fantasy Life v3.2C .w3x | 17 / 175 / 147 / 14 / 23 | 17 / 175 / 147 / 14 / 23 |
| 341005_TKoK_Eastern-3515-8d.w3x | 23 / 763 / 736 / 345 / 345 | 23 / 763 / 736 / 345 / 345 |
| 344790_Reforged_Masin2Rpg5.36_translated.w3x | 27 / 502 / 1 / 0 / 2 | 27 / 502 / 1 / 0 / 2 |
| 345730_twrpgv0.72d2_eng.w3x | 515 / 913 / 433 / 351 / 791 | 515 / 913 / 433 / 351 / 791 |
| 347622_wowr4.5.w3x | 8 / 156 / 143 / 36 / 51 | 8 / 156 / 143 / 36 / 51 |
| 348177_GaiasORPG_v1_3A(6).w3x | 100 / 544 / 388 / 387 / 1157 | 100 / 544 / 388 / 387 / 1157 |
| 350931_Nickbas ORPG v5.04b.w3x | 12 / 106 / 92 / 33 / 33 | 12 / 106 / 92 / 33 / 33 |
| 354022_TheBlackRoadRPGv139b35_2.w3x | 46 / 376 / 296 / 165 / 201 | 46 / 376 / 296 / 165 / 201 |
| 355750_WarChasers Edition Final.w3x | 0 / 36 / 35 / 27 / 110 | 0 / 36 / 35 / 27 / 110 |
| 356460_FFERPG_0.9.7.4_FIX.w3x | 63 / 392 / 231 / 133 / 336 | 63 / 392 / 231 / 133 / 336 |
| 359135_Twilight's Eve Evo RPG v7.44b.w3x | 225 / 696 / 456 / 138 / 138 | 225 / 696 / 456 / 138 / 138 |
| 71041_Master Crafters ORPG 2.7.w3x | 160 / 345 / 185 / 175 / 175 | 160 / 345 / 185 / 175 / 175 |
| 87069_Legend Of The Dragon v1000.w3x | 87 / 233 / 163 / 83 / 238 | 87 / 233 / 163 / 83 / 238 |
| twrpgv0.77d_eng.w3x | 533 / 928 / 429 / 351 / 791 | 533 / 928 / 429 / 351 / 791 |
| LOF WORLD RPGv0.74c2_eng.w3x | 522 / 944 / 458 / 379 / 891 | 522 / 944 / 458 / 379 / 891 |
| The Sacrifice RPG v1.19.29.2.w3x | 243 / 703 / 473 / 160 / 174 | 243 / 703 / 473 / 160 / 174 |
| MocKiem_v1.7.2.w3x | 323 / 1421 / 1201 / 1022 / 3425 | 323 / 1421 / 1201 / 1022 / 3425 |
| 892_TheImagicaRPGv3.8.w3x | 0 / 183 / 183 / 41 / 153 | 0 / 183 / 183 / 41 / 153 |
| 2265_LEGENDS Divinity.w3x | 36 / 116 / 61 / 20 / 107 | 36 / 116 / 61 / 20 / 107 |
| 102619_Tr1NiTY's ORPG v1.3 -P-.w3x | 14 / 189 / 163 / 88 / 113 | 14 / 189 / 163 / 88 / 113 |
| 183869_Dacia Orpg 1.29 PROS.w3x | 80 / 337 / 234 / 195 / 209 | 80 / 337 / 234 / 195 / 209 |
| 321_Wars of Warcraft ORPG.w3x | 17 / 109 / 92 / 70 / 100 | 17 / 109 / 92 / 70 / 100 |
| 213259_Golden Gods Orpg v2.6 Prot.w3x | 106 / 165 / 33 / 15 / 17 | **106 / 207 / 87 / 69 / 71** |
| 9530_DeathRing's RPG 4.1b BETA.w3x | 7 / 124 / 98 / 74 / 222 | 7 / 124 / 98 / 74 / 222 |
| 11904_opt- CoT RPG v5.4.w3x | 5 / 179 / 169 / 32 / 70 | 5 / 179 / 169 / 32 / 70 |
| 14158_Ragos ORPG Illidan's Last Bastion (v4.20).w3x | 6 / 153 / 141 / 19 / 40 | 6 / 153 / 141 / 19 / 40 |
| 661_FFOpenRPG4.1.w3x | 20 / 161 / 155 / 74 / 269 | 20 / 161 / 155 / 74 / 269 |
| 511_WOA Remix.w3x | 23 / 118 / 104 / 83 / 184 | 23 / 118 / 104 / 83 / 184 |
| 4597_Julian's_RPG_1.1.w3x | 10 / 171 / 156 / 149 / 405 | 10 / 171 / 156 / 149 / 405 |
| 11921_COT RPG Plains of Medea v2.4x.w3x | 7 / 190 / 181 / 41 / 86 | 7 / 190 / 181 / 41 / 86 |
| 33972_Ragos ORPG (7.50).w3x | 8 / 195 / 183 / 70 / 215 | 8 / 195 / 183 / 70 / 215 |
| 359157_Fantasy_World_RPG_15.03_F4_Reforged.w3x | 129 / 797 / 663 / 347 / 348 | 129 / 797 / 663 / 347 / 348 |
| 359139_Rise of the Horde RPG 1.21.w3x | 2 / 193 / 159 / 78 / 199 | 2 / 193 / 159 / 78 / 199 |
| 91165_Final Fantasy ORPG 1.18.w3x | 20 / 166 / 160 / 79 / 122 | 20 / 166 / 160 / 79 / 122 |
| 18828_Ragos ORPG The Frozen Throne (6.00).w3x | 8 / 147 / 133 / 13 / 26 | 8 / 147 / 133 / 13 / 26 |
| 119359_Dragon Heart's ORPG 1.4b.w3x | 12 / 113 / 95 / 63 / 67 | 12 / 113 / 95 / 63 / 67 |
| 67637_Forlorn ORPG v.3.1.1.w3x | 13 / 197 / 178 / 133 / 133 | 13 / 197 / 178 / 133 / 133 |
| 213_WaugriffsCOTRPG3.1.w3x | 1 / 166 / 163 / 38 / 85 | 1 / 166 / 163 / 38 / 85 |
| 230131_Legion of Heroes ORPG 2.6c.w3x | 0 / 38 / 38 / 30 / 101 | 0 / 38 / 38 / 30 / 101 |
| 38936_Ragnarok ORPG v1.7 -Protected-.w3x | 19 / 74 / 61 / 24 / 29 | 19 / 74 / 61 / 24 / 29 |
| 8429_Kill.Undead's ORPG V1.31.w3x | 0 / 65 / 65 / 55 / 112 | 0 / 65 / 65 / 55 / 112 |
| **Tổng 47 map** | 4292 / 15733 / 10975 / 6369 / 13064 | **4292 / 15775 / 11029 / 6423 / 13118** |

3 map mới vòng 12 (EpicWar, đã tải ở vòng 10 nhưng chưa đưa vào benchmark): Legion of Heroes ORPG 2.6c (230131), Ragnarok ORPG v1.7 -Protected- (38936), Kill.Undead's ORPG V1.31 (8429). Cả 3 đọc được script + object data, không có lời gọi DzAPI, đều có boss/quái rớt đồ (Ragnarok có thêm 19 công thức). Không chọn Diablo 2 Tristram RPG (không có war3map.w3t). Danh sách 47 map ghi trong BENCH_MAPS của /workspace/wc3_craft_bench/bench.py. Mục tiêu dừng ở 50 map.

### Thay đổi kỹ thuật
- indexed_array_drops (wc3_craft.py, ref indexed-array, gắn vào build sau ht_registry_drops): mảng item toàn cục `set arr[k]='Ixxx'` với chỉ số k là số thập phân, hex `$xx` hoặc ký tự JASS `'c'`. Trigger chết có điều kiện nêu loại unit chết (GetUnitTypeId(GetDyingUnit()/GetTriggerUnit())=='u', kể cả qua hàm boolean con) hoặc so sánh unit chết với biến unit (`GetDyingUnit()==q[2]`, loại unit lấy từ unit_var_types), và action hoặc hàm được gọi (sâu tối đa 3 lớp) tạo item bằng `arr[chỉ số hằng]` hoặc `arr[GetRandomInt(lo, hi)]`, kể cả khi item được tạo tại tâm rect thay vì vị trí quái chết. Chỉ nhận trigger có ít nhất một lần đọc chỉ số dạng hex/ký tự hoặc điều kiện so sánh biến unit, để không đổi các mẫu đã xử lý trước. Bỏ trigger chết chung không nêu loại unit, bỏ hero người chơi, chỉ nhận item trong item_ids, ô mảng bị gán hai item khác nhau thì bỏ; kết quả sắp xếp sorted.
- Kết quả: chỉ Golden Gods Orpg v2.6 đổi: items 165 -> 207, uid_items 33 -> 87, drop_items 15 -> 69, n_drop_src 17 -> 71, recipes giữ 106. 46 map còn lại giữ nguyên .pld từng byte.
- Soi mẫu Golden Gods: I02Y Casco Ice Rơi từ Pandarean (h00O); I033 Armadura Undead Rơi từ Señor de la Cripta (h00P); I038 Armadura Desert Rơi từ Señor del Foso (h00Q); I03I Armadura Holy Rơi từ Thor (n01C); I048 Armadura Satyr Rơi từ Satiro Mutado (n01E); I04J Anillo Apocalipsis Rơi từ Apocalipsis (n01S); I047 Armadura Hades Rơi từ Hades (n01M). 13 loại unit nguồn đều là boss (Pandarean, Señor de la Cripta, Señor del Foso, Akama, Thor, Satiro Mutado, Hades, Zeus, Apocalipsis, Aquiles, Hefesto, Dragon, Centauro), không trùng hero người chơi.

### Kiểm thử
- Thêm tests/test_craft_v819.py (9 test: dạng chỉ số, chỉ số hex/ký tự + khoảng GetRandomInt ký tự, điều kiện Boss qua biến unit, chỉ số thập phân không có biến unit bị bỏ, trigger chết chung không điều kiện bị bỏ, trigger không phải chết bị bỏ, lọc item_ids và hero người chơi, ô mảng xung đột, deterministic sorted); pytest tests/test_craft*.py: 125 passed.
- .pld của 47 map giống nhau giữa 2 lần chạy (deterministic).

- Rebuild /workspace/wc3_inv_dll/v7/WC3_Craft_F8_Export.exe (10372511 bytes, sha256 bada2105261fdf4174bd109d12c37363c0a782120cf9a8320cb4720c8401b2fb), spec giữ assets/wc3_builtin.zip, bản trước lưu ở f8_export_build/WC3_Craft_F8_Export_v8.18_backup.exe. Smoke-test Wine (2 lần mỗi map): Golden Gods Orpg v2.6 (71622 bytes) và Legion of Heroes ORPG 2.6c (9164 bytes) khớp từng byte với Linux Python (cùng tên map không đuôi .w3x). So với .pld của bench chỉ khác dòng tiêu đề H| vì bench truyền tên file kèm .w3x.

## Vòng 13 (cuối, 2026-12-28 01:47:00 UTC+7) - v8.20

Mỗi ô: recipes / items / uid_items / drop_items / n_drop_src (50/50 map pjass [0, 0], 0 map tụt chỉ số).

| Map | Trước (r13_before, v8.19) | Sau v8.20 |
|---|---|---|
| 156258_Kiem The v5.3.w3x | 50 / 181 / 131 / 32 / 32 | 50 / 181 / 131 / 32 / 32 |
| 192923_Thien Kiem v6.5.w3x | 37 / 212 / 162 / 61 / 61 | 37 / 212 / 162 / 61 / 61 |
| 256667_Defi4nc3's ORPG! V0.18F!.w3x | 56 / 220 / 163 / 97 / 97 | 56 / 220 / 163 / 97 / 97 |
| 315645_GoH_RPG_v1.35d_fixed_prot.w3x | 406 / 547 / 209 / 0 / 14 | 406 / 547 / 209 / 0 / 14 |
| 324635_DarkyDaemonic Sword ORPG 6.79.w3x | 283 / 653 / 444 / 298 / 316 | 283 / 653 / 444 / 298 / 316 |
| 333965_U9_Ragnarok2.2_translated.w3x | 13 / 341 / 331 / 251 / 251 | 13 / 341 / 331 / 251 / 251 |
| 340027_Fantasy Life v3.2C .w3x | 17 / 175 / 147 / 14 / 23 | 17 / 175 / 147 / 14 / 23 |
| 341005_TKoK_Eastern-3515-8d.w3x | 23 / 763 / 736 / 345 / 345 | 23 / 763 / 736 / 345 / 345 |
| 344790_Reforged_Masin2Rpg5.36_translated.w3x | 27 / 502 / 1 / 0 / 2 | 27 / 502 / 1 / 0 / 2 |
| 345730_twrpgv0.72d2_eng.w3x | 515 / 913 / 433 / 351 / 791 | 515 / 913 / 433 / 351 / 791 |
| 347622_wowr4.5.w3x | 8 / 156 / 143 / 36 / 51 | 8 / 156 / 143 / 36 / 51 |
| 348177_GaiasORPG_v1_3A(6).w3x | 100 / 544 / 388 / 387 / 1157 | 100 / 544 / 388 / 387 / 1157 |
| 350931_Nickbas ORPG v5.04b.w3x | 12 / 106 / 92 / 33 / 33 | 12 / 106 / 92 / 33 / 33 |
| 354022_TheBlackRoadRPGv139b35_2.w3x | 46 / 376 / 296 / 165 / 201 | 46 / 376 / 296 / 165 / 201 |
| 355750_WarChasers Edition Final.w3x | 0 / 36 / 35 / 27 / 110 | 0 / 36 / 35 / 27 / 110 |
| 356460_FFERPG_0.9.7.4_FIX.w3x | 63 / 392 / 231 / 133 / 336 | 63 / 392 / 231 / 133 / 336 |
| 359135_Twilight's Eve Evo RPG v7.44b.w3x | 225 / 696 / 456 / 138 / 138 | 225 / 696 / 456 / 138 / 138 |
| 71041_Master Crafters ORPG 2.7.w3x | 160 / 345 / 185 / 175 / 175 | 160 / 345 / 185 / 175 / 175 |
| 87069_Legend Of The Dragon v1000.w3x | 87 / 233 / 163 / 83 / 238 | 87 / 233 / 163 / 83 / 238 |
| twrpgv0.77d_eng.w3x | 533 / 928 / 429 / 351 / 791 | 533 / 928 / 429 / 351 / 791 |
| LOF WORLD RPGv0.74c2_eng.w3x | 522 / 944 / 458 / 379 / 891 | 522 / 944 / 458 / 379 / 891 |
| The Sacrifice RPG v1.19.29.2.w3x | 243 / 703 / 473 / 160 / 174 | 243 / 703 / 473 / 160 / 174 |
| MocKiem_v1.7.2.w3x | 323 / 1421 / 1201 / 1022 / 3425 | 323 / 1421 / 1201 / 1022 / 3425 |
| 892_TheImagicaRPGv3.8.w3x | 0 / 183 / 183 / 41 / 153 | 0 / 183 / 183 / 41 / 153 |
| 2265_LEGENDS Divinity.w3x | 36 / 116 / 61 / 20 / 107 | 36 / 116 / 61 / 20 / 107 |
| 102619_Tr1NiTY's ORPG v1.3 -P-.w3x | 14 / 189 / 163 / 88 / 113 | 14 / 189 / 163 / 88 / 113 |
| 183869_Dacia Orpg 1.29 PROS.w3x | 80 / 337 / 234 / 195 / 209 | 80 / 337 / 234 / 195 / 209 |
| 321_Wars of Warcraft ORPG.w3x | 17 / 109 / 92 / 70 / 100 | 17 / 109 / 92 / 70 / 100 |
| 213259_Golden Gods Orpg v2.6 Prot.w3x | 106 / 207 / 87 / 69 / 71 | 106 / 207 / 87 / 69 / 71 |
| 9530_DeathRing's RPG 4.1b BETA.w3x | 7 / 124 / 98 / 74 / 222 | 7 / 124 / 98 / 74 / 222 |
| 11904_opt- CoT RPG v5.4.w3x | 5 / 179 / 169 / 32 / 70 | 5 / 179 / 169 / 32 / 70 |
| 14158_Ragos ORPG Illidan's Last Bastion (v4.20).w3x | 6 / 153 / 141 / 19 / 40 | 6 / 153 / 141 / 19 / 40 |
| 661_FFOpenRPG4.1.w3x | 20 / 161 / 155 / 74 / 269 | 20 / 161 / 155 / 74 / 269 |
| 511_WOA Remix.w3x | 23 / 118 / 104 / 83 / 184 | 23 / 118 / 104 / 83 / 184 |
| 4597_Julian's_RPG_1.1.w3x | 10 / 171 / 156 / 149 / 405 | 10 / 171 / 156 / 149 / 405 |
| 11921_COT RPG Plains of Medea v2.4x.w3x | 7 / 190 / 181 / 41 / 86 | 7 / 190 / 181 / 41 / 86 |
| 33972_Ragos ORPG (7.50).w3x | 8 / 195 / 183 / 70 / 215 | 8 / 195 / 183 / 70 / 215 |
| 359157_Fantasy_World_RPG_15.03_F4_Reforged.w3x | 129 / 797 / 663 / 347 / 348 | 129 / 797 / 663 / 347 / 348 |
| 359139_Rise of the Horde RPG 1.21.w3x | 2 / 193 / 159 / 78 / 199 | 2 / 193 / 159 / 78 / 199 |
| 91165_Final Fantasy ORPG 1.18.w3x | 20 / 166 / 160 / 79 / 122 | 20 / 166 / 160 / 79 / 122 |
| 18828_Ragos ORPG The Frozen Throne (6.00).w3x | 8 / 147 / 133 / 13 / 26 | 8 / 147 / 133 / 13 / 26 |
| 119359_Dragon Heart's ORPG 1.4b.w3x | 12 / 113 / 95 / 63 / 67 | 12 / 113 / 95 / 63 / 67 |
| 67637_Forlorn ORPG v.3.1.1.w3x | 13 / 197 / 178 / 133 / 133 | 13 / 197 / 178 / 133 / 133 |
| 213_WaugriffsCOTRPG3.1.w3x | 1 / 166 / 163 / 38 / 85 | 1 / 166 / 163 / 38 / 85 |
| 230131_Legion of Heroes ORPG 2.6c.w3x | 0 / 38 / 38 / 30 / 101 | 0 / 38 / 38 / 30 / 101 |
| 38936_Ragnarok ORPG v1.7 -Protected-.w3x | 19 / 74 / 61 / 24 / 29 | 19 / 74 / 61 / 24 / 29 |
| 8429_Kill.Undead's ORPG V1.31.w3x | 0 / 65 / 65 / 55 / 112 | 0 / 65 / 65 / 55 / 112 |
| 146297_Heroes Of Light Orpg v2.9f.w3x | 12 / 76 / 58 / 2 / 2 | **12 / 141 / 123 / 67 / 67** |
| 9917_Naruto Rpg  4[.0].w3x | 0 / 151 / 151 / 17 / 24 | 0 / 151 / 151 / 17 / 24 |
| 170043_PoKeMoN ORPG v0.2d.w3x | 52 / 86 / 64 / 0 / 18 | 52 / 86 / 64 / 0 / 18 |
| **Tổng 50 map** | 4356 / 16088 / 11302 / 6442 / 13162 | **4356 / 16153 / 11367 / 6507 / 13227** |

3 map mới cuối vòng 13 (EpicWar, đã tải ở các vòng trước nhưng chưa đưa vào benchmark): Heroes Of Light Orpg v2.9f (146297), Naruto Rpg 4[.0] (9917), PoKeMoN ORPG v0.2d (170043). Cả 3 đọc được script + object data, không có lời gọi DzAPI, đều có ghép đồ hoặc boss/quái rớt đồ. Danh sách 50 map ghi trong BENCH_MAPS của /workspace/wc3_craft_bench/bench.py. **Đã đạt mốc 50/50 map; đây là vòng cuối, chiến dịch tối ưu dừng tại đây theo yêu cầu của người dùng.**

### Thay đổi kỹ thuật
- deferred_boss_drops (wc3_craft.py, ref deferred-boss, gắn vào build sau indexed_array_drops): Boss chết bật (EnableTrigger) một trigger rơi đồ đang tắt sẵn (DisableTrigger lúc khởi tạo), hoặc đặt cờ boolean = true mà điều kiện của trigger đó kiểm tra (return udg_X). Trigger rơi đồ đăng ký sự kiện unit vào rect (không phải sự kiện chết) rồi tạo item tại vị trí unit vừa vào rect: CreateItemLoc('Ixxx', GetUnitLoc(GetTriggerUnit()/GetEnteringUnit())). Loại unit nguồn lấy từ điều kiện của trigger chết. Điều kiện lớp hero trong trigger rơi đồ là hero nhận thưởng nên không dùng làm nguồn. Chỉ nhận item tạo tại vị trí unit vào rect (bỏ item đặt tại tâm rect, thường là phần thưởng nhiệm vụ), trigger vào rect không tắt sẵn và không có cờ thì bỏ. Trigger chết không nêu loại unit bị bỏ. Bỏ hero người chơi, chỉ nhận item trong item_ids; kết quả sắp xếp sorted.
- Kết quả: chỉ Heroes Of Light Orpg v2.9f đổi: items 76 -> 141, uid_items 58 -> 123, drop_items 2 -> 67, n_drop_src 2 -> 67, recipes giữ 12. 49 map còn lại giữ nguyên .pld từng byte.
- Soi mẫu Heroes Of Light: I004 Helm Kobold's Shard Rơi từ Kobold Lord (n01B); I01B Spiked Heavy Armor Rơi từ Spider Queen (nnwq); I00X Helm of Battle Rơi từ Naga Siren Storm Queen (n00Q); I010 Shield of Honor Rơi từ Fallen One (Desert) (n00C); I01V Helm Skeleton King Heavy Rơi từ Skeleton King (n00T); I035 Nether Helm Rơi từ Tyrannosaur T-Rex (n01M). 65 item mới, 6 loại unit nguồn đều là Boss (Kobold Lord 17, Skeleton King 18, Tyrannosaur T-Rex 11, Naga Siren Storm Queen 8, Fallen One 8, Spider Queen 3), không trùng hero người chơi.

### Kiểm thử
- Thêm tests/test_craft_v820.py (11 test: EnableTrigger + chỉ nhận item tại vị trí unit vào rect, cờ boolean, cờ đặt false bị bỏ, trigger vào rect không tắt sẵn và không có cờ bị bỏ, chỉ tạo item tại tâm rect bị bỏ, trigger chết không nêu loại unit bị bỏ, trigger bật không phải sự kiện chết bị bỏ, trigger được bật có sự kiện chết bị bỏ, lọc unit không rõ và hero người chơi, điều kiện lớp hero không thành nguồn, deterministic sorted); pytest tests/test_craft*.py: 136 passed.
- .pld của 50 map giống nhau giữa 2 lần chạy (deterministic).

- Rebuild /workspace/wc3_inv_dll/v7/WC3_Craft_F8_Export.exe (10375606 bytes, sha256 6675f98786e52aaac8a9a78c6dc7974c3e26440a888f6ddf5ef560505f24241b), spec giữ assets/wc3_builtin.zip, bản trước lưu ở f8_export_build/WC3_Craft_F8_Export_v8.19_backup.exe. Smoke-test Wine (2 lần mỗi map): Heroes Of Light Orpg v2.9f (29043 bytes) và Naruto Rpg 4[.0] (21302 bytes) khớp từng byte với Linux Python (cùng tên map không đuôi .w3x). So với .pld của bench chỉ khác dòng tiêu đề H| vì bench truyền tên file kèm .w3x.
