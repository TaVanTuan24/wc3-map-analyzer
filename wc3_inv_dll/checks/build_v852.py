#!/usr/bin/env python3
"""v8.46 release build (v8.45 + Kho chung: do trong tui unit ra nguyen ban / vo / chan, sua tui 'AInv' 0 o).
v8.45 (v8.44 + Kho chung cho moi map - wc3kc).
v8.45: module JASS moi wc3kc_shared_vault.j (+ wc3kc_globals.j); cac ham moi chen ngay SAU wc3uv_SyncModalHud
(can goi wc3uv_* / wc3bp_*), khong nam truoc wc3mm_BootOnce. Kho chung luu CustomMapData/WC3SharedVault/kc_0.pld, kc_1.pld.
DLL giu nguyen code v8.44 (chi doi banner).
v8.44 (v8.43 + bo ghi code .text ben bi, sua loi 87 tren Windows that).
v8.42: v8.41 + Khong gioi han food. Older doc:
v8.36 release build: goi v8.35 + module repo doi so voi 15d97ed (thu hoach x N cho moi toc, xay / nghien cuu / tao nhanh) + banner v8.36.

Thu hoach: DLL ghi Ahar +0x198/+0x19C/+0x1DC, Ahrl +0x19C/+0x1DC, Awha +0x1A8, Aegm/Abgm +0x94 = so cua map x N.
Nhanh: DLL thay ham he so toc do 0xFD94C0 (x100 cho cong trinh da dang ky cua nguoi choi bat -fast).

Dung: python3 build_v836.py
Tao /workspace/wc3_inv_dll/v7/WC3_Inv18_x86_v8.36.zip, ..._update.zip va thu muc pkg_v836.
"""
from pathlib import Path
import re
import sys
import tempfile
import zipfile

import build_v831 as v831
from build_v823 import CHECKS, REPO, V7, SCRIPT, pjass, run

BASE = V7 / "WC3_Inv18_x86_v8.51.zip"
REVISION = "2222335"
VER = "v8.52"
PREV = "v8.51"
KC_ANCHOR = "wc3uv_SyncModalHud"


# v8.35 bo han cong bu v8.34: ham va bien sau khong con trong repo -> go khoi ban da phat hanh + ban git cu truoc khi va
REMOVED_FUNCS = ()
REMOVED_GLOBALS = ()


def drop_removed(text, strict):
    for name in REMOVED_FUNCS:
        m = re.search(r"(?ms)^function %s takes.*?^endfunction\n" % name, text)
        if m:
            text = text[:m.start()] + text[m.end():].lstrip("\n")
        elif strict:
            raise ValueError(f"{name} not found in the shipped script")
    lines = text.split("\n")
    kept = [l for l in lines if l not in REMOVED_GLOBALS]
    if strict and len(lines) - len(kept) != len(REMOVED_GLOBALS):
        raise ValueError("v8.34 harvest globals not found in the shipped script")
    return "\n".join(kept)


def build_script(raw):
    v831.REVISION = REVISION
    newline = "\r\n" if b"\r\n" in raw else "\n"
    raw = drop_removed(raw.decode("utf-8").replace("\r\n", "\n"), True).replace("\n", newline).encode("utf-8")
    git = v831.git
    def git_without_removed(*args):
        out = git(*args)
        return drop_removed(out, False) if args and args[0] == "show" else out
    v831.git = git_without_removed
    try:
        s = v831.patch_script(raw)
    finally:
        v831.git = git
    if b"wc3mm_HvInit" not in s:
        raise ValueError("Harvest module code missing")
    return move_kc(s)


def move_kc(raw):
    """v8.45: ham moi cua wc3kc (khong co ham cu de neo) bi patch_script dat truoc wc3mm_BootOnce -> chuyen ra sau KC_ANCHOR."""
    newline = "\r\n" if b"\r\n" in raw else "\n"
    script = raw.decode("utf-8").replace("\r\n", "\n")
    fns = v831.functions([script])
    names = [n for n in fns if n.startswith("wc3kc_") or n == "wc3sl_ResetKC"]
    if not names:
        raise ValueError("wc3kc module missing")
    order = [m[1] for m in v831.FUNCTION.finditer(script)]
    if order.index(names[0]) > order.index(KC_ANCHOR):
        return raw  # da nam sau neo (ban dung tren v8.45 tro di)
    block = []
    for n in [m for m in order if m in names]:
        text = fns[n]
        if script.count(text) != 1:
            raise ValueError(f"wc3kc function {n} not unique")
        script = script.replace(text + "\n\n", "", 1) if (text + "\n\n") in script else script.replace(text, "", 1)
        block.append(text)
    anchor = v831.functions([script])[KC_ANCHOR]
    script = v831.replace_once(script, anchor, anchor + "\n\n" + "\n\n".join(block), KC_ANCHOR)
    order = [m[1] for m in v831.FUNCTION.finditer(script)]
    if order.index(names[0]) < order.index("wc3uv_Close") or order.index(names[0]) < order.index("wc3bp_StoreFrom"):
        raise ValueError("wc3kc placed before wc3uv / wc3bp")
    return script.replace("\n", newline).encode("utf-8")


NOTE34 = ("THAY ĐỔI Ở BẢN v8.36\n"
          "- Thu hoạch x10 cho mọi tộc (thay số 100 cố định của v8.35): vàng / gỗ mỗi lượt, gỗ mỗi nhát chặt (1 -> 10, nên một lượt 100 gỗ nhanh như lượt 10 gỗ cũ), "
          "Wisp hút gỗ 5 -> 50 mỗi nhịp, mỏ vàng Entangled (Wisp) / Haunted (Acolyte) của bạn 10 -> 100 vàng mỗi nhịp. Mặc định x10, chỉ người chơi thật, máy (AI) giữ như map.\n"
          "  F7 > Tiện ích > \"Thu hoạch\" (bật / tắt, hiện số thợ / mỏ đang áp dụng; nút - / + đổi x1, x2, x5, x10, x20, x50, x100), hoặc gõ -harvest, -harvest 20, -harvest off.\n"
          "- Xây / nghiên cứu / tạo nhanh: nút mới ở F7 > Tiện ích (mặc định TẮT) hoặc gõ -fast / -fast on / -fast off. Khi BẬT, công trình của bạn xây, nâng cấp, nghiên cứu "
          "và huấn luyện nhanh gấp 100 lần (gần như tức thì); máy (AI) không bị ảnh hưởng. Giữ nguyên sau khi lưu / tải (F10).\n"
          "- Cả hai cần wc3_inv18.dll v8.36 (Warcraft III 1.31.1.12164). Chơi mạng: mọi máy trong trận phải cùng có DLL này, nếu không sẽ lệch (desync).\n\n")


NOTE39 = ("THAY ĐỔI Ở BẢN v8.39\n"
          "- Số máu native trên thanh máu: quân của bạn hiện chữ trắng (màu HpColor), quân của phe khác hiện theo màu của phe đó (kể cả quái trung lập). "
          "Chỉ đổi màu chữ số máu, thanh máu giữ nguyên. Quân bị cướp / đổi chủ đổi màu trong khoảng nửa giây. Mỗi máy tự tô theo người chơi của máy đó (không lệch khi chơi mạng).\n"
          "- Màu rất tối (than, nâu, xanh lá đậm, tím) được làm sáng hơn một chút cho dễ đọc. Tắt tính năng: wc3_hotkeys.ini > [Native] > HpPlayerColor=0.\n\n")


NOTE40 = ("THAY ĐỔI Ở BẢN v8.40\n"
          "- Kho Unit (nút \"Kho X/90\" trên minimap) giờ đi theo hero qua các chapter của campaign, giống Balo: khi campaign lưu hero (StoreUnitBJ) "
          "thì các unit trong Kho Unit của người chơi đó cũng được lưu; khi chapter sau khôi phục hero, các unit được tạo lại trong kho "
          "(cùng loại, cùng ô, % máu / mana, tên riêng, đồ trong túi kèm số lần dùng).\n"
          "- Không mang theo: buff / hiệu ứng, kỹ năng hay chỉ số map thêm bằng trigger, user data. Loại unit không có trong map chapter sau thì bỏ qua và báo tên.\n"
          "- Lưu / tải F10 trong cùng một màn thì Kho Unit vẫn giữ nguyên như trước (unit thật được game lưu).\n\n")


NOTE41 = ("THAY ĐỔI Ở BẢN v8.41\n"
          "- Phím tắt mới trong F5: \"Cất unit vào Kho\" - cất các unit đang chọn vào Kho Unit (cùng luật nút \"Cất đang chọn\": chỉ unit của bạn, "
          "không cất Hero / công trình, tối đa 90). Mặc định chưa gán phím: mở F5, bấm ô phím của dòng này rồi nhấn phím muốn dùng (có thể kèm ALT / CTRL / SHIFT).\n"
          "- Sau khi cất, game báo số unit đã cất và số bị bỏ qua kèm lý do (Hero, công trình, không phải của bạn, kho đầy...).\n"
          "- Nút \"Mặc định\" / \"Bỏ hết\" của trang F5 chuyển sang cột phải. Cần wc3_inv18.dll v8.41.\n\n")


NOTE42 = ("THAY ĐỔI Ở BẢN v8.42\n"
          "- Không giới hạn food (mặc định BẬT cho người chơi thật): trần food riêng và food tối đa của bạn được đặt lên 10000, wc3_inv18.dll nâng trần food toàn cục của engine từ 100 lên 10000, "
          "nên bạn tạo được quân vượt 100 food mà không cần xây thêm farm. Xây / phá farm không làm food tối đa tụt xuống. Máy (AI) vẫn bị giới hạn 100 như cũ.\n"
          "- Ô food trên thanh tài nguyên chỉ hiện số food đang dùng (ví dụ 90 thay cho 90/100).\n"
          "- Bật / tắt: F7 > Tiện ích > Không giới hạn food (nút Thu hoạch và các nút - / xN / + thu hoạch nằm cùng một hàng), hoặc gõ -nofood, -nofood on, -nofood off. "
          "Khi TẮT, food trở về theo farm và giới hạn của map, ô food hiện lại dạng x/y.\n"
          "- Giữ nguyên sau khi lưu / tải (F10). Cần wc3_inv18.dll v8.42 (Warcraft III 1.31.1.12164). Chơi mạng: mọi máy trong trận phải cùng có DLL này, nếu không sẽ lệch (desync).\n\n")


NOTE43 = ("THAY ĐỔI Ở BẢN v8.43\n"
          "- Chọn tối đa 24 unit cùng lúc (thay vì 12), mặc định BẬT: kéo chuột, Shift+click, Ctrl+số (nhóm) đều nhận tới 24 unit; "
          "chuột phải / tấn công / patrol / stop / hold và kỹ năng ra cho cả 24. Khung chân dung dưới màn hình vẫn chỉ hiện 12 ô (giới hạn giao diện), Tab vẫn chuyển nhóm con.\n"
          "- wc3_inv18.dll đổi giới hạn 12 trong engine thành 24 và chạy mỗi lệnh theo 2 đợt 12 unit (đội hình khi di chuyển có thể hơi khác bản gốc). "
          "Lệnh chỉ cho 1 unit (ví dụ một số phép chọn mục tiêu) chỉ áp dụng cho nhóm 12 đầu.\n"
          "- Bật / tắt: F7 > Tiện ích > \"Chọn 24 unit\" (cạnh nút Mở Map), hoặc gõ -sel24, -sel24 on, -sel24 off. Giữ sau khi lưu / tải (F10).\n"
          "- Nếu máy không cho DLL sửa code game (ví dụ lỗi VirtualProtect 998), tính năng tự tắt sạch, game báo \"Chọn 24 unit: không bật được, xem wc3_inv18.log\" và vẫn chọn tối đa 12 như cũ.\n"
          "- Cần wc3_inv18.dll v8.43 (Warcraft III 1.31.1.12164). Chơi mạng: mọi máy trong trận phải cùng có DLL này, nếu không sẽ lệch (desync).\n\n")


NOTE46 = ("THAY ĐỔI Ở BẢN v8.46\n"
          "- Kho chung - unit có túi đồ: đồ trong túi giờ được lưu đầy đủ (tên, icon, chỉ số). Lấy ra ở map khác: đồ map có (cùng tên) ra nguyên bản, đồ map không có ra bản vỏ, "
          "đồ cùng mã nhưng khác định nghĩa bị chặn và game báo tên món bị chặn. Bản v8.45 chỉ lấy lại đồ nguyên bản, bỏ qua các món khác.\n"
          "- Sửa lỗi unit lấy ra mất hết đồ trong túi ở map cho unit sẵn kỹ năng túi đồ nhưng 0 ô: Kho chung tự gỡ rồi gắn lại túi đồ trước khi trả đồ.\n"
          "- Ô unit trong Kho chung hiện tên đồ mang theo, món bị chặn có dấu (X). Không cần DLL.\n\n")


NOTE45 = ("THAY ĐỔI Ở BẢN v8.45\n"
          "- Kho chung cho mọi map (chỉ khi chơi một mình): F7 > Tiện ích > \"Kho chung\" (hoặc gõ -khochung). Khi BẬT, nút / phím Kho Unit và Balo (-balo) mở Kho chung "
          "(tab Unit / Item, 90 + 90 ô); gõ -kc để mở / đóng. Dữ liệu lưu ở Documents\\Warcraft III\\CustomMapData\\WC3SharedVault\\ (2 file kc_0.pld / kc_1.pld xoay vòng, có checksum; "
          "một file hỏng thì tự dùng bản dự phòng).\n"
          "- Chép (sao chép, đồ trong map giữ nguyên): unit đang chọn / cả Kho Unit của map; đồ trong túi unit đang chọn / cả Balo của map. Không nhận Hero và công trình.\n"
          "- Lấy ra: tạo bản sao ở map hiện tại, ô trong Kho chung vẫn giữ (dùng tiếp cho map khác). \"Xóa ô\" (bấm 2 lần) để xóa hẳn.\n"
          "- Map hiện tại có cùng loại (cùng mã và cùng tên): lấy ra nguyên bản. Map không có loại đó: lấy ra \"bản vỏ\" gần đúng (unit Footman / Rifleman / Gryphon Rider hoặc item Cheese "
          "mang tên, icon, mô tả, HP / mana, công, giáp, tốc đánh, chỉ số cộng đo lúc chép). Cùng mã nhưng khác tên: chặn, ô hiện mờ với dấu X \"Khác định nghĩa\".\n"
          "- Bản vỏ không mang theo kỹ năng riêng, hiệu ứng trigger, model và icon tự thêm của map gốc. Không cần DLL.\n\n")



NOTE49 = ('THAY ĐỔI Ở BẢN v8.49\n'
          '- Tùy chọn THỬ NGHIỆM để "Chọn 24 unit" (và "Xây / nghiên cứu nhanh") chạy được trên máy Windows thật. Mặc định TẮT - không đổi gì so với v8.48.\n'
          '- Vì sao cần: trên Windows thật, game 1.31 tự mã hóa rồi "remap" vùng code (.text) lúc khởi động và khóa quyền bằng cờ SEC_NO_CHANGE, nên mọi cách VirtualProtect đều lỗi 87 -> mod không ghi được .text -> "Chọn 24 unit" tự lùi về 12.\n'
          '- Cách bật: chạy install_earlyhook_inv18.bat (cài proxy x86\\ClientSdk.dll, tự sao lưu bản gốc thành ClientSdk_orig.dll, và đặt biến môi trường WC3INV18_EARLY_HOOK=1). Đóng hết cửa sổ rồi mở lại game. Vào trận bật "Chọn 24 unit" như thường (F7 > Tiện ích, hoặc gõ -sel24).\n'
          '- Cách hoạt động: proxy ClientSdk.dll nạp TRƯỚC khi game remap, chèn hook vào ntdll!NtCreateSection; khi game tạo section ảnh-sao (kích thước = SizeOfImage) thì bỏ cờ SEC_NO_CHANGE và nới quyền tối đa lên RWX, nhờ đó mod ghi được .text bình thường. KHÔNG dùng lại cách remap nguy hiểm của v8.47.\n'
          '- Gỡ / tắt: chạy uninstall_earlyhook_inv18.bat (trả lại ClientSdk.dll gốc, xóa biến môi trường). Không có biến môi trường thì phần thử nghiệm KHÔNG chạy.\n'
          '- Đây là bản THỬ NGHIỆM, có thể không chạy trên mọi máy. Nếu game lỗi khi mở, chạy uninstall_earlyhook_inv18.bat. Gửi log wc3_inv18\\wc3_inv18_early.log (dòng [early]) và x86\\wc3_inv18.log (dòng [sel]) nếu vẫn lỗi.\n'
          '- Cần wc3_inv18.dll v8.49 (Warcraft III 1.31.1.12164). Chơi mạng: mọi máy phải cùng có DLL này.\n\n')

NOTE50 = ('THAY ĐỔI Ở BẢN v8.50\n'
          '- "Chọn 24 unit" nay đổi tên thành "Chọn unit" và cho phép đổi mức tối đa NGAY TRONG TRẬN giữa 12 / 24 / 36 / 48.\n'
          '- F7 > Tiện ích > nút "Chọn unit: N": mỗi lần bấm xoay vòng 12 -> 24 -> 36 -> 48 -> 12 (nhãn hiện mức hiện tại). Hoặc gõ -sel 12 | -sel 24 | -sel 36 | -sel 48. Vẫn giữ -sel24 (bật/tắt nhanh 24 <-> 12) cho quen tay. Giữ sau khi lưu / tải (F10).\n'
          '- Khung chân dung vẫn hiển thị tối đa 12; lệnh (di chuyển / dừng / đánh...) chạy theo từng đợt 12 unit nên vẫn tới hết nhóm đã chọn.\n'
          '- Chơi mạng: mức áp dụng = mức CAO NHẤT trong các người chơi thật (để mọi máy giống nhau, tránh lệch). Mặc định 24.\n'
          '- Cần máy ghi được code game (.text): trên Windows thật hãy bật tùy chọn THỬ NGHIỆM như v8.49 (install_earlyhook_inv18.bat). Nếu không ghi được, tính năng tự lùi về 12 như cũ và báo trong game.\n'
          '- Cần wc3_inv18.dll v8.50 (Warcraft III 1.31.1.12164). Chơi mạng: mọi máy phải cùng có DLL này.\n\n')

NOTE51 = ('THAY ĐỔI Ở BẢN v8.51\n'
          '- Sửa số máu vẽ trên đầu unit thỉnh thoảng nháy sai sang số/màu của unit khác (ví dụ Tauren vàng 1300 máu lại hiện "120" màu cam khi rê chuột qua unit bên dưới): nguyên nhân là engine dùng chung và gán lại thanh máu cho unit khác khi rê/chọn chuột, nên khung chữ máu bám nhầm unit trong vài khung hình. Nay DLL chỉ vẽ số khi thanh máu đã gắn ổn định đúng unit (giống khung trước), còn trong lúc đang bị gán lại thì tạm để trống thay vì hiện nhầm; màu và số luôn lấy từ cùng một unit. Màu quân của bạn vẫn trắng (HpColor) như cũ.\n'
          '- Sửa thanh food (đùi gà) thỉnh thoảng hiện "đang dùng / tối đa" (ví dụ 15/1000) thay vì chỉ số đang dùng: HUD nay cập nhật liên tục và chỉ ghi lại khi game vẽ đè, nên luôn chỉ hiện số food đang dùng (chỉ là hiển thị cục bộ, không ảnh hưởng chơi mạng).\n'
          '- Cần wc3_inv18.dll v8.51 (Warcraft III 1.31.1.12164). Chơi mạng: mọi máy phải cùng có DLL này.\n\n')

NOTE52 = ('THAY ĐỔI Ở BẢN v8.52\n'
          '- Sửa lỗi: sau khi bật "Chọn 24/36/48 unit" rồi Thoát nhiệm vụ (Quit Mission) và vào lại đúng map đó thì báo "không bật được". Nguyên nhân: khi kết thúc trận, mod trả 19 hằng số giới hạn chọn trong code game về sai giá trị (0x00 thay vì 0x0C gốc), nên lần vào sau mod kiểm tra thấy code khác -> tự tắt và báo lỗi. Nay trả đúng byte gốc 0x0C và chặn tuyệt đối việc ghi giá trị < 12 vào code game, nên đổi giới hạn chọn hoạt động ở mọi lần vào lại map (kể cả map khác, và sau khi F10 nạp save). Food / số máu / xây nhanh vẫn hoạt động bình thường khi vào lại.\n'
          '- Cần wc3_inv18.dll v8.52 (Warcraft III 1.31.1.12164). Chơi mạng: mọi máy phải cùng có DLL này.\n\n')

NOTE44 = 'THAY ĐỔI Ở BẢN v8.44\n- Sửa lỗi một số máy Windows 10/11 không bật được "Chọn 24 unit" (và "Xây / nghiên cứu nhanh"): khi game từ chối cho sửa code theo kiểu vừa ghi vừa chạy (VirtualProtect báo lỗi 87), DLL nay thử lần lượt nhiều cách khác (PAGE_TARGETS_NO_UPDATE, PAGE_EXECUTE_WRITECOPY, NtProtectVirtualMemory, và cuối cùng tạm hạ xuống PAGE_READWRITE để ghi rồi trả lại protect cũ), và ghi vào wc3_inv18.log phương án nào thành công.\n- Nếu vẫn không ghi được, tính năng tự tắt sạch như trước, game báo rõ và vẫn chọn tối đa 12 như cũ.\n- Cần wc3_inv18.dll v8.44 (Warcraft III 1.31.1.12164). Chơi mạng: mọi máy trong trận phải cùng có DLL này, nếu không sẽ lệch (desync).\n\n'


NOTE47 = 'THAY ĐỔI Ở BẢN v8.47\n- Sửa tiếp lỗi "Chọn 24 unit" / "Xây nhanh" không bật được trên một số máy: vùng code (.text) của game được nạp kiểu đặc biệt (MEM_MAPPED, quyền tối đa chỉ đọc+chạy) nên không cách VirtualProtect nào ghi được (lỗi 87). DLL nay sẽ ánh xạ lại (remap) vùng đó sang bộ nhớ riêng ghi được, đúng địa chỉ cũ, rồi vá bình thường.\n- Chỉ làm khi mọi cách ghi khác đều thất bại; ghi log chi tiết từng bước. Nếu không remap được thì tự tắt sạch như cũ, game vẫn chọn tối đa 12.\n- Cần wc3_inv18.dll v8.47 (Warcraft III 1.31.1.12164). Chơi mạng: mọi máy phải cùng có DLL này.\n\n'


NOTE48 = 'THAY ĐỔI Ở BẢN v8.48\n- Sửa an toàn "Chọn 24 unit" trên máy Windows của bạn: ở máy này vùng code (.text) của game được nạp kiểu MEM_MAPPED chỉ-đọc, không cách nào ghi được, và cách "remap" ở v8.47 làm GAME THOÁT ngay khi vào trận (sau khi remap, .text không còn là vùng ảnh (IMAGE) nên cơ chế xử lý ngoại lệ/DEP của Windows từ chối -> crash).\n- Từ v8.48, remap BỊ TẮT MẶC ĐỊNH. Khi không ghi được .text, "Chọn 24 unit" tự lùi về tối đa 12 như cũ, hiện thông báo trong game và ghi log rõ ràng - KHÔNG còn crash vào trận. Các tính năng khác (bỏ giới hạn food, Kho chung, v.v.) không bị ảnh hưởng.\n- Remap vẫn giữ lại dạng THỬ NGHIỆM (rủi ro cao): chỉ chạy khi đặt biến môi trường WC3INV18_REMAP=1, và ghi log từng bước (kể cả ngay trước bước nguy hiểm nhất) để nếu có crash thì biết dừng ở đâu.\n- Cần wc3_inv18.dll v8.48 (Warcraft III 1.31.1.12164). Chơi mạng: mọi máy phải cùng có DLL này.\n\n'


def main():
    jass = REPO / v831.MODULES
    run(sys.executable, V7 / "check_layout_v80.py", jass / "wc3bp_backpack_ui.j")
    run(sys.executable, CHECKS / "check_layout_v87.py", jass / "wc3cg_craft_ui.j", jass / "wc3cg_globals.j")
    run(sys.executable, CHECKS / "check_layout_f7_v847.py", jass / "wc3mm_custom_ui.j")
    run(sys.executable, CHECKS / "check_layout_f5_v841.py", jass / "wc3qol_qol.j", jass / "wc3qol_globals.j")

    with zipfile.ZipFile(BASE) as archive:
        names = archive.namelist()
        if archive.testzip() is not None or len(set(names)) != len(names):
            raise ValueError("Invalid v8.34 base archive")
        entries = {name: archive.read(name) for name in names}
    entries[SCRIPT] = build_script(entries[SCRIPT])

    with tempfile.TemporaryDirectory(prefix="v849-cc-", dir=V7) as cc:
        cc = Path(cc)
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "wc3_inv18.dll", v831.SRC / "wc3_inv18_standalone.c", "-lversion", "-s")
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "version.dll", v831.SRC / "wc3_inv18_proxy.c", v831.SRC / "wc3_inv18_proxy.def",
            "-Wl,--enable-stdcall-fixup", "-s")
        entries[v831.DLL] = (cc / "wc3_inv18.dll").read_bytes()
        run("i686-w64-mingw32-gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-static-libgcc",
            "-o", cc / "ClientSdk.dll", v831.SRC / "wc3_inv18_clientsdk_early.c", v831.SRC / "wc3_inv18_clientsdk_early.def", "-s")
        entries[v831.PROXY] = (cc / "version.dll").read_bytes()
        entries["wc3_inv18/earlyhook/ClientSdk.dll"] = (cc / "ClientSdk.dll").read_bytes()
    if f"wc3_inv18 {VER} ".encode() not in entries[v831.DLL] or "WC3INV18_RESIDENT".encode("utf-16-le") not in entries[v831.DLL]:
        raise ValueError("Missing v8.36 DLL banner / resident mode")
    if b"[native] hpcol slot" not in entries[v831.DLL] or b".?AVCAbilityWispHarvest@@" not in entries[v831.DLL]:
        raise ValueError("DLL v8.36 harvest / fast build code missing")
    if b"[harvest] unit %08X" not in entries[v831.DLL] or b".?AVCAbilityHarvest@@" not in entries[v831.DLL] or b"[hvp]" in entries[v831.DLL]:
        raise ValueError("DLL harvest patch missing or research probe left in")
    if b"[sel] bao 6 ham lenh" not in entries[v831.DLL] or b"[sel] diag: ghi code that bai" not in entries[v831.DLL] or b"[sel] diag: da tat chon 24" not in entries[v831.DLL]:
        raise ValueError("DLL v8.44 select-24 code / diagnostics missing")
    if (b"ghi code thanh cong bang phuong an" not in entries[v831.DLL] or b"PAGE_READWRITE (bo execute)" not in entries[v831.DLL]
            or b"NtProtectVirtualMemory truc tiep" not in entries[v831.DLL] or b"ControlFlowGuard" not in entries[v831.DLL]):
        raise ValueError("DLL v8.44 robust code-writer strings / CFG diag missing")
    if (b"remap: THANH CONG" not in entries[v831.DLL] or b"code_wr tung phuong an" not in entries[v831.DLL]
            or b"NtUnmapViewOfSection" not in entries[v831.DLL] or b"map lai tai base" not in entries[v831.DLL]):
        raise ValueError("DLL v8.47 MEM_MAPPED remap strings missing")
    if (b"REMAP BI TAT MAC DINH" not in entries[v831.DLL] or b"DIEM RUI RO NHAT" not in entries[v831.DLL]
            or "WC3INV18_REMAP".encode("utf-16-le") not in entries[v831.DLL]):
        raise ValueError("DLL v8.48 remap-off-by-default / opt-in strings missing")
    if f"WC3_Inv18 {VER} proxy".encode() not in entries[v831.PROXY]:
        raise ValueError("Missing v8.36 proxy banner")
    cs = entries["wc3_inv18/earlyhook/ClientSdk.dll"]
    if (b"NtCreateSection" not in cs or "WC3INV18_EARLY_HOOK".encode("utf-16-le") not in cs
            or b"hook NtCreateSection CAI DAT OK" not in cs or b"SizeOfImage" not in cs):
        raise ValueError("ClientSdk v8.49 early-hook proxy strings missing")
    for name in v831.BATS:
        data = (REPO / "wc3_inv_dll" / name).read_bytes()
        live = b"\n".join(l for l in data.split(b"\n") if not l.lower().startswith(b"rem "))
        if VER.encode() not in data or PREV.encode() in live:
            raise ValueError(f"{name}: version banner is not {VER}")
        entries[name] = data
    for name in ("install_inv18.bat", "install_autoload_inv18.bat"):
        if b'if defined V_FAIL (' not in entries[name]:
            raise ValueError(f"{name}: missing version.dll copy check")
    for name in ("install_earlyhook_inv18.bat", "uninstall_earlyhook_inv18.bat"):
        data = (REPO / "wc3_inv_dll" / name).read_bytes()
        if VER.encode() not in data:
            raise ValueError(f"{name}: version banner is not {VER}")
        if b"WC3INV18_EARLY_HOOK" not in data or b"ClientSdk" not in data:
            raise ValueError(f"{name}: missing early-hook content")
        entries[name] = data

    ini = [n for n in entries if n.lower().endswith("wc3_hotkeys.ini")]
    if len(ini) != 1:
        raise ValueError(f"wc3_hotkeys.ini entries: {ini}")
    entries[ini[0]] = (REPO / "wc3_inv_dll" / "wc3_hotkeys.ini").read_bytes()
    if b"HpPlayerColor=1" not in entries[ini[0]] or b"HpColor=" not in entries[ini[0]]:
        raise ValueError("wc3_hotkeys.ini without HpPlayerColor")
    guide = entries[v831.GUIDE].decode("utf-8-sig")
    if "THAY ĐỔI Ở BẢN v8.52" not in guide:
        note = NOTE52.replace("\n", "\r\n") if "\r\n" in guide else NOTE52
        bom = b"\xef\xbb\xbf" if entries[v831.GUIDE].startswith(b"\xef\xbb\xbf") else b""
        entries[v831.GUIDE] = bom + note.encode("utf-8") + guide.encode("utf-8")

    bj = entries[SCRIPT].decode("utf-8")
    for need in ("function wc3mm_UpkInit", "function wc3mm_UpkApply", "function wc3mm_UpkRecalc", "function wc3mm_UpkReload",
                 "PLAYER_STATE_GOLD_UPKEEP_RATE, GREATER_THAN", "call wc3mm_UpkInit()", 'call ExecuteFunc("wc3mm_UpkReload")',
                 "elseif act == 675 then", "set wc3mm_utilUpkBtn = null", "boolean array wc3mm_upkOff",
                 "function wc3mm_HvSweep", "function wc3qol_HpColSync", "function wc3mm_NfInit", "function wc3mm_SelInit", "function wc3mm_SelDll", "function wc3mm_SelReload", "call wc3mm_SelInit()", 'call ExecuteFunc("wc3mm_SelReload")', "elseif act == 680 then", "elseif act == 681 then", "UnitDropItemSlot(null, null, 7825000 + eff)", "UnitDropItemSlot(null, null, 7825001)", "UnitDropItemSlot(null, null, 7825002)", "Chọn nhiều unit: |cffff4040không bật được|r", "boolean array wc3mm_selOff", "integer array wc3mm_selLim", "function wc3mm_SelEff", "function wc3mm_SelNext", "function wc3mm_SelSet", "-sel 48", "-sel 36", "function wc3mm_NfApply", "function wc3mm_NfRestore", "function wc3mm_NfReload", "function wc3mm_NfHud", "call wc3mm_NfInit()", 'call ExecuteFunc("wc3mm_NfReload")', "elseif act == 680 then", "ResourceBarSupplyText", "framehandle wc3mm_nfSupplyF", "BlzFrameGetText(f) != want", "TimerStart(CreateTimer(), 0.03, true, function wc3mm_NfHud)", "boolean array wc3mm_nfOff", "function wc3uv_CcStore", "function wc3qol_HkDllA", 'set wc3qol_hkName[8] = "Cất unit vào Kho"', "function wc3uv_SkipWhy", "constant integer wc3qol_HK_ROWS = 9", "function wc3uv_CcRestore", 'call ExecuteFunc("wc3uv_CcStore")', 'call ExecuteFunc("wc3uv_CcRestore")', "boolean array wc3uv_ccDone", "call wc3qol_HpColSync()", "function wc3mm_HvApply", "function wc3mm_FastSet", "function wc3mm_FastApply", "UnitDropItemSlot(u, null, 7822010 + pid)", "elseif act == 679 then", "UnitDropItemSlot(u, null, 7820000 + n)", "function wc3mm_HvInit", "call wc3mm_HvInit()", "function wc3mm_CombatRender",
                 "call wc3mm_CombatRender(pid)", "set wc3mm_utilCdBtn = wc3qol_HkMkBtn", "elseif act == 676 then",
                 # v8.32 pieces must survive
                 "function wc3kc_Init", "function wc3kc_PutUnitItems", "function wc3kc_EnsureInv", 'call ExecuteFunc("wc3kc_PutUnitX")', "function wc3kc_Load", "function wc3kc_Save", "function wc3sl_ResetKC", 'call ExecuteFunc("wc3kc_Init")',
                 'call ExecuteFunc("wc3kc_ToggleUI")', 'call ExecuteFunc("wc3kc_ToggleReq")', 'call ExecuteFunc("wc3sl_ResetKC")', 'call ExecuteFunc("wc3kc_BuildUI")',
                 "elseif act == 685 then", "set wc3mm_utilKcBtn = null", "boolean array wc3mm_kcOn", "WC3SharedVault",
                 "function udh_ScanUnits", "KEOQUAI_world", "function wc3bp_CcRestore", "function wc3mm_FreshStr",
                 "function wc3qol_HkBuildUI", "udh_SelectedUnit", "function KEOQUAI_Init", "function wc3sl_RehideBP"):
        if need not in bj:
            raise ValueError(f"Missing v8.36 piece: {need}")
    if "function wc3mm_HvTick" in bj or "wc3mm_HV_BASE" in bj:
        raise ValueError("v8.34 harvest top-up still present")
    code = re.sub(r"(?m)//.*$", "", bj)
    if re.search(r"\bBlzFrameSetLevel\s*\(", code):
        raise ValueError("Unexpected BlzFrameSetLevel call")
    # chuoi JASS >= 1024 byte lam hong file save F10 (v8.32)
    longest = max((len(m.group(0).encode("utf-8")) for m in re.finditer(r'"(?:[^"\\\n]|\\.)*"', code)), default=0)
    if longest >= 1000:
        raise ValueError(f"JASS string literal too long: {longest} bytes")
    order = [m[1] for m in re.finditer(r"(?m)^function (\w+) takes", bj)]
    def mod(name):
        m = re.match(r"(wc3(?:mm|bp|cg|uv|ac|qol|sl)|udh|KEOQUAI)_", name)
        return m[1] if m else None
    blocks = []
    for name in order:
        m = mod(name)
        if m and m != "wc3sl" and (not blocks or blocks[-1] != m):
            blocks.append(m)
    dup = sorted({m for m in blocks if blocks.count(m) > 1})
    print(f"module blocks: {blocks} (split: {dup or 'none'}); longest string literal {longest} bytes")
    # v8.32 da co 1 khoi wc3mm_SyncModalHud* giua wc3bp va wc3cg (co tu truoc); v8.34 khong duoc tach them khoi nao
    if blocks != ["udh", "KEOQUAI", "wc3mm", "wc3bp", "wc3mm", "wc3cg", "wc3uv", "wc3ac", "wc3qol"]:
        raise ValueError(f"Module prefix blocks changed: {blocks}")
    main_mm = order[order.index("wc3mm_B36Byte"):order.index("wc3mm_BootArm") + 1]
    for fn in ("wc3mm_UpkHuman", "wc3mm_SelAnyOn", "wc3mm_SelDll", "wc3mm_SelSet", "wc3mm_SelOnChat", "wc3mm_SelTick", "wc3mm_SelReload", "wc3mm_SelInit", "wc3mm_UpkApply", "wc3mm_UpkSet", "wc3mm_UpkOnChat", "wc3mm_UpkInit", "wc3mm_UpkReload",
               "wc3mm_HvApply", "wc3mm_HvSweep", "wc3mm_HvSet", "wc3mm_FastApply", "wc3mm_FastSet", "wc3mm_FastOnChat", "wc3mm_FastKickAll", "wc3mm_HvStep", "wc3mm_HvOnChat", "wc3mm_HvInit", "wc3mm_CombatRender"):
        if fn not in main_mm:
            raise ValueError(f"{fn} is outside the main wc3mm block")

    for stale in (v831.ATTACH, "Play_WC3_Inv18.bat", "AutoAttach_WC3_Inv18.bat"):
        entries.pop(stale, None)
    forbidden = v831.FORBIDDEN + (b"work832", b"work833", b"work834", b"work835", b"work836", b"work837", b"work838", b"work839", b"work840", b"work841", b"work842", b"work843", b"work844", b"work845", b"work846", b"work847", b"work848", b"work849", b"work850", b"work851", b"work852", b"seltest", b"diagbug", b"text_write_87", b"remaptest", b"shared_vault", b"kc_shots", b"-kcq", b"kct_", b"-kct", b"wc3_kc_test", b"selection_limit", b"text_write_87", b"sp_out", b"-s24", b"-fp ", b"-cctuv", b"-hkt", b"hv_probe", b"[hvq]", b"u_mine", b"-uinfo", b"h_tick", b"-hwood")
    for name, data in entries.items():
        if any(token in data.lower() or token in name.lower().encode() for token in forbidden):
            raise ValueError(f"Test harness content in {name}")

    with tempfile.TemporaryDirectory(prefix="v852-", dir=V7) as temp:
        temp = Path(temp)
        package = temp / "pkg_v852"
        for name, data in entries.items():
            path = package / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        pjass(package / SCRIPT)
        pjass(package / "mau_ghep_do/wc3mm_craft.pld")
        run(sys.executable, "-m", "pytest", "-q", REPO / "tests/test_craft_pld.py")
        full = temp / "WC3_Inv18_x86_v8.52.zip"
        update = temp / "WC3_Inv18_x86_v8.52_update.zip"
        v831.write_zip(full, entries)
        v831.write_zip(update, dict(entries))
        target = V7 / package.name
        target.mkdir(exist_ok=True)
        for name in entries:
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            (package / name).replace(path)
        full.replace(V7 / full.name)
        update.replace(V7 / update.name)
    print(f"ALL OK {V7 / full.name} and {V7 / update.name}")


if __name__ == "__main__":
    main()
