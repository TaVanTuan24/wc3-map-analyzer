// =====================================================================================================
// wc3qol v8.14 - Tien ich chien dau (v8.13 + hook native kieu Project_ts qua wc3_inv18.dll, JASS 7801 / 78020..78040):
//   1) So cooldown tren 12 o ky nang (TEXT con GAME_UI, cung luoi 4x3 voi vien vang wc3ac_, khong chan chuot), cap nhat 0.10s
//   2) So mau HIEN TAI (khong hien mau toi da) tren dau toi da 35 unit gan camera - CHI khi so mau native (thanh mau goc) khong chay (35 TextTag tao 1 lan, dung lai mai - de lai 65 cho so damage cua map)
//   4) v8.14: moi 0.03s goi DLL 7801 (native tick tren luong game + trang thai); native dang chay -> an chu JASS tuong ung (khong ve 2 lan)
//   3) Cau noi wc3_inv18.dll cho phim tat + QuickCast (wc3_hotkeys.ini): bat / tat, nap lai INI, bao cua so modal / chat / skill khong muc tieu
// F5 (tu v8.34; truoc do F7 > Tien ich): 667 So Cooldown, 668 So mau Unit, 669 Phim tat, 670 QuickCast, 671 Nap lai INI (goi qua ExecuteFunc("wc3qol_UtilReq"))
// =====================================================================================================

function wc3qol_Msg takes integer pid, string s returns nothing
    call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Tiện ích]|r " + s)
endfunction

function wc3qol_OnOff takes boolean on returns string
    if on then
        return "|cff00ff00BẬT|r"
    endif
    return "|cffff4040TẮT|r"
endfunction

function wc3qol_Bit takes boolean b returns integer
    if b then
        return 1
    endif
    return 0
endfunction

// so gon: < 10000 -> nguyen; < 100K -> 12.5K; < 1M -> 120K; < 100M -> 1.2M; con lai 250M
function wc3qol_Fmt takes integer v returns string
    if v < 10000 then
        return I2S(v)
    elseif v < 100000 then
        return R2SW(I2R(v) / 1000.0, 1, 1) + "K"
    elseif v < 1000000 then
        return I2S(v / 1000) + "K"
    elseif v < 100000000 then
        return R2SW(I2R(v) / 1000000.0, 1, 1) + "M"
    endif
    return I2S(v / 1000000) + "M"
endfunction

// giay hoi chieu: >= 10 -> so nguyen (12); < 10 -> 1 so le (3.5 / 0.8)
function wc3qol_FmtCd takes real r returns string
    if r >= 9.95 then
        return I2S(R2I(r + 0.5))
    endif
    return R2SW(r, 1, 1)
endfunction

// goi DLL (chi trong ngu canh cuc bo); 0 = khong co DLL / DLL cu, 999 = thieu wc3_hotkeys.ini, 1000 + N = N phim da nap
function wc3qol_DllCall takes integer c returns integer
    call UnitDropItemSlot(null, null, c)
    return UnitInventorySize(null)
endfunction

// ---------------------------------------------------------------- 1) so cooldown
function wc3qol_BuildCd takes nothing returns nothing
    local framehandle g = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local framehandle f
    local integer i = 0
    local integer c
    local integer r
    if wc3mm_uiCooldownTimer != null then
        call DestroyTimer(wc3mm_uiCooldownTimer)
        set wc3mm_uiCooldownTimer = null
    endif
    if wc3qol_cdBuilt then
        set g = null
        return
    endif
    loop
        exitwhen i >= 12
        set c = ModuloInteger(i, 4)
        set r = i / 4
        set f = BlzCreateFrameByType("TEXT", "wc3qolCd" + I2S(i), g, "", 0)
        call BlzFrameSetAbsPoint(f, FRAMEPOINT_BOTTOMLEFT, wc3ac_GRID_X0 + I2R(c) * wc3ac_GRID_DX, wc3ac_GRID_YT - I2R(r) * wc3ac_GRID_DY - wc3ac_GRID_BH)
        call BlzFrameSetSize(f, wc3ac_GRID_BW, wc3ac_GRID_BH)
        call BlzFrameSetFont(f, "Fonts\\FRIZQT__.TTF", wc3qol_CD_FONT, 0)
        call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_CENTER)
        call BlzFrameSetEnable(f, false)
        call BlzFrameSetText(f, "")
        call BlzFrameSetVisible(f, false)
        set wc3qol_CdTxt[i] = f
        set i = i + 1
    endloop
    set wc3qol_cdBuilt = true
    set g = null
    set f = null
endfunction

// (dong bo) unit tren khung ky nang cua pid + skill o tung o 0..11
function wc3qol_ResolveSlots takes integer pid returns nothing
    local unit u = wc3ac_FocusUnit(pid)
    local integer s = 0
    local integer b = pid * 12
    if u != null and IsUnitHidden(u) then
        set u = null
    endif
    set wc3qol_SlotUnit[pid] = u
    loop
        exitwhen s >= 12
        if u != null then
            set wc3qol_SlotAbil[b + s] = wc3ac_FindAbilForSlot(u, s)
        else
            set wc3qol_SlotAbil[b + s] = 0
        endif
        set s = s + 1
    endloop
    set u = null
endfunction

// (cuc bo) ve so giay hoi chieu cho nguoi choi o may nay
function wc3qol_CdDraw takes nothing returns nothing
    local integer lp = GetPlayerId(GetLocalPlayer())
    local integer s = 0
    local integer a
    local real rem
    local unit u
    local boolean on
    if not wc3mm_uiReady then
        return
    endif
    if not wc3qol_cdBuilt or lp < 0 or lp >= bj_MAX_PLAYERS then
        return
    endif
    if wc3qol_natCdOn or wc3qol_fbHold then
        // v8.14: cooldown native (chu la con cua nut ky nang) dang chay -> an het 12 nhan JASS, khong ve 2 lan
        set s = 0
        loop
            exitwhen s >= 12
            call BlzFrameSetVisible(wc3qol_CdTxt[s], false)
            set s = s + 1
        endloop
        return
    endif
    set u = wc3qol_SlotUnit[lp]
    set on = (not wc3mm_cdNumOff[lp]) and u != null and GetWidgetLife(u) > 0.405 and not IsUnitHidden(u)
    loop
        exitwhen s >= 12
        set rem = 0.0
        if on then
            set a = wc3qol_SlotAbil[lp * 12 + s]
            if a != 0 then
                set rem = BlzGetUnitAbilityCooldownRemaining(u, a)
            endif
        endif
        if rem > 0.05 then
            call BlzFrameSetText(wc3qol_CdTxt[s], "|cFFFFE040" + wc3qol_FmtCd(rem) + "|r")
            call BlzFrameSetVisible(wc3qol_CdTxt[s], true)
        else
            call BlzFrameSetVisible(wc3qol_CdTxt[s], false)
        endif
        set s = s + 1
    endloop
    set u = null
endfunction

// ---------------------------------------------------------------- 3) cau noi DLL (cuc bo)
// ---------------------------------------------------------------- v8.29 phim tat F5 (trinh sua + chuc nang)
// Chuc nang: 0 nhat do | 1 -pull | 2 -unpull | 3 Balo | 4 Kho Unit | 5 -respawn | 6 -unrespawn | 7 Super Move bat/tat | 8 cat unit dang chon vao Kho (v8.41)
function wc3qol_HkVkName takes integer vk returns string
    if vk >= 65 and vk <= 90 then
        return SubString("ABCDEFGHIJKLMNOPQRSTUVWXYZ", vk - 65, vk - 64)
    elseif vk >= 48 and vk <= 57 then
        return I2S(vk - 48)
    elseif vk >= 112 and vk <= 123 then
        return "F" + I2S(vk - 111)
    elseif vk >= 96 and vk <= 105 then
        return "Num" + I2S(vk - 96)
    elseif vk == 106 then
        return "Num*"
    elseif vk == 107 then
        return "Num+"
    elseif vk == 109 then
        return "Num-"
    elseif vk == 110 then
        return "Num."
    elseif vk == 111 then
        return "Num/"
    elseif vk == 32 then
        return "Space"
    elseif vk == 9 then
        return "Tab"
    elseif vk == 8 then
        return "Backspace"
    elseif vk == 20 then
        return "CapsLock"
    elseif vk == 45 then
        return "Insert"
    elseif vk == 46 then
        return "Delete"
    elseif vk == 36 then
        return "Home"
    elseif vk == 35 then
        return "End"
    elseif vk == 33 then
        return "PageUp"
    elseif vk == 34 then
        return "PageDown"
    elseif vk == 5 then
        return "Chuột 4"
    elseif vk == 6 then
        return "Chuột 5"
    elseif vk == 192 then
        return "~"
    elseif vk == 189 then
        return "-"
    elseif vk == 187 then
        return "="
    elseif vk == 219 then
        return "["
    elseif vk == 221 then
        return "]"
    elseif vk == 220 then
        return "\\"
    elseif vk == 186 then
        return ";"
    elseif vk == 222 then
        return "'"
    elseif vk == 188 then
        return ","
    elseif vk == 190 then
        return "."
    elseif vk == 191 then
        return "/"
    endif
    return "Phím " + I2S(vk)
endfunction

function wc3qol_HkCodeName takes integer kc returns string
    local integer m = kc / 256
    local string s = ""
    if kc <= 0 then
        return ""
    endif
    if ModuloInteger(m, 2) == 1 then
        set s = "ALT+"
    endif
    if ModuloInteger(m / 2, 2) == 1 then
        set s = s + "CTRL+"
    endif
    if ModuloInteger(m / 4, 2) == 1 then
        set s = s + "SHIFT+"
    endif
    return s + wc3qol_HkVkName(ModuloInteger(kc, 256))
endfunction

// ly do khong cho gan ("" = duoc): phim cua mod / cua game
function wc3qol_HkReserved takes integer kc returns string
    local integer vk = ModuloInteger(kc, 256)
    if vk == 116 or vk == 118 or vk == 119 then
        return "F5 / F7 / F8 là phím mở menu của mod."
    elseif vk == 121 or vk == 120 or vk == 122 or vk == 123 then
        return "F9 - F12 là phím menu của game."
    elseif vk == 13 then
        return "Enter dùng để chat."
    elseif vk == 27 then
        return "ESC dùng để đóng menu."
    elseif vk >= 37 and vk <= 40 then
        return "Phím mũi tên đang dùng cho camera / di chuyển của mod."
    elseif vk == 86 and kc < 256 then
        return "V đang là phím của mod (Player 1). Dùng kèm ALT / CTRL / SHIFT nếu muốn."
    elseif vk == 16 or vk == 17 or vk == 18 or vk == 91 or vk == 92 then
        return "Cần thêm 1 phím thường (ALT / CTRL / SHIFT chỉ là phím phụ)."
    endif
    return ""
endfunction

// v8.41: dong a -> so chuc nang trong DLL / ma dong bo (8 la F5 mo / dong trang nen dong 8 = 9)
function wc3qol_HkDllA takes integer a returns integer
    if a >= 8 then
        return a + 1
    endif
    return a
endfunction

// gui phim chuc nang a cho DLL (chi may cuc bo)
function wc3qol_HkSend takes integer lp, integer a returns nothing
    if wc3qol_dll then
        call wc3qol_DllCall(8000000 + wc3qol_HkDllA(a) * 4096 + wc3qol_hkKey[lp * wc3qol_HK_ROWS + a])
    endif
endfunction

function wc3qol_HkSendAll takes nothing returns nothing
    local integer lp = GetPlayerId(GetLocalPlayer())
    local integer a = 0
    if lp < 0 or lp >= bj_MAX_PLAYERS then
        return
    endif
    loop
        exitwhen a >= wc3qol_HK_ROWS
        call wc3qol_HkSend(lp, a)
        set a = a + 1
    endloop
endfunction

function wc3qol_HkDefaults takes integer lp returns nothing
    local integer a = 0
    loop
        exitwhen a >= wc3qol_HK_ROWS
        set wc3qol_hkKey[lp * wc3qol_HK_ROWS + a] = 0
        set a = a + 1
    endloop
    // mac dinh chi Nhat do = X (cac chuc nang khac de trong de khong trung phim cua map)
    set wc3qol_hkKey[lp * wc3qol_HK_ROWS] = 88
endfunction

// ghi CustomMapData\wc3mm_hotkeys.pld (file cuc bo cua may nay)
function wc3qol_HkSave takes integer lp returns nothing
    local integer a = 0
    if GetLocalPlayer() != Player(lp) then
        return
    endif
    call PreloadGenClear()
    call PreloadGenStart()
    loop
        exitwhen a >= wc3qol_HK_ROWS
        call Preload("\")\ncall SetPlayerName(Player(27), \"wc3hk" + I2S(a) + "=" + I2S(wc3qol_hkKey[lp * wc3qol_HK_ROWS + a]) + "\")\ncall ExecuteFunc(\"wc3qol_HkTake\")\n//")
        set a = a + 1
    endloop
    call PreloadGenEnd(wc3qol_HK_FILE)
endfunction

// goi tu file .pld (Preloader): ten Player(27) = "wc3hk<a>=<ma>"
function wc3qol_HkTake takes nothing returns nothing
    local string s = GetPlayerName(Player(27))
    local integer lp = GetPlayerId(GetLocalPlayer())
    local integer a
    local integer c
    if lp >= 0 and lp < bj_MAX_PLAYERS and SubString(s, 0, 5) == "wc3hk" and SubString(s, 6, 7) == "=" then
        set a = S2I(SubString(s, 5, 6))
        set c = S2I(SubString(s, 7, StringLength(s)))
        if a >= 0 and a < wc3qol_HK_ROWS and c >= 0 and c < 2048 then
            set wc3qol_hkKey[lp * wc3qol_HK_ROWS + a] = c
        endif
    endif
    set s = null
endfunction

// nap phim da luu (moi may nap file cua minh vao o cua minh; khong anh huong trang thai dong bo)
function wc3qol_HkLoad takes nothing returns nothing
    local integer lp = GetPlayerId(GetLocalPlayer())
    local string old
    call DestroyTimer(GetExpiredTimer())
    if lp < 0 or lp >= bj_MAX_PLAYERS then
        return
    endif
    call wc3qol_HkDefaults(lp)
    set old = GetPlayerName(Player(27))
    call Preloader(wc3qol_HK_FILE)
    if GetPlayerName(Player(27)) != old then
        call SetPlayerName(Player(27), old)
    endif
    set wc3qol_hkSent = false
    set old = null
endfunction

function wc3qol_HkMkText takes string tpl, string txt, real x, real y, real w, real h returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, wc3qol_hkPanel, 0, 0)
    else
        set f = BlzCreateFrameByType("TEXT", "wc3qolHkText", wc3qol_hkPanel, "", 0)
        if tpl == "WC3MM_LabelCenter" then
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_CENTER)
        else
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_LEFT)
        endif
    endif
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3qol_hkPanel, FRAMEPOINT_TOPLEFT, x, y)
    call BlzFrameSetSize(f, w, h)
    call BlzFrameSetEnable(f, false)
    call BlzFrameSetText(f, txt)
    return f
endfunction

function wc3qol_HkMkBtn takes string tpl, string txt, real x, real y, real w, real h, integer act returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, wc3qol_hkPanel, 0, 0)
    else
        set f = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3qolHkBtn", wc3qol_hkPanel, "ScriptDialogButton", 0)
    endif
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3qol_hkPanel, FRAMEPOINT_TOPLEFT, x, y)
    call BlzFrameSetSize(f, w, h)
    call BlzFrameSetText(f, txt)
    call BlzTriggerRegisterFrameEvent(wc3qol_hkClickTrig, f, FRAMEEVENT_CONTROL_CLICK)
    call SaveInteger(wc3mm_ht, GetHandleId(f), 2, act)
    return f
endfunction

function wc3qol_HkRender takes integer pid returns nothing
    local integer a = 0
    local integer c
    if wc3qol_hkPanel == null or not wc3qol_hkOpen[pid] or GetLocalPlayer() != Player(pid) then
        return
    endif
    loop
        exitwhen a >= wc3qol_HK_ROWS
        set c = wc3qol_hkKey[pid * wc3qol_HK_ROWS + a]
        if wc3qol_hkCap[pid] == a then
            call BlzFrameSetText(wc3qol_hkKeyBtn[a], "|cffffcc00Nhấn phím...|r")
        elseif c > 0 then
            call BlzFrameSetText(wc3qol_hkKeyBtn[a], "|cffffd700" + wc3qol_HkCodeName(c) + "|r")
        else
            call BlzFrameSetText(wc3qol_hkKeyBtn[a], "|cff808080(chưa gán)|r")
        endif
        set a = a + 1
    endloop
    if wc3qol_dll then
        call BlzFrameSetText(wc3qol_hkDllTxt, "|cff80ff80wc3_inv18.dll đã nạp|r - phím tắt không chạy khi đang chat, khi F7 / F8 / F5 đang mở.")
    else
        call BlzFrameSetText(wc3qol_hkDllTxt, "|cffff7777Chưa nạp wc3_inv18.dll:|r phím tắt chưa chạy (lệnh chat và nút vẫn dùng được).")
    endif
    call BlzFrameSetText(wc3qol_hkStatusTxt, wc3qol_hkStatus)
    // v8.34: nhom Chien dau & phim tat
    call wc3mm_CombatRender(pid)
endfunction

function wc3qol_HkSetStatus takes integer pid, string s returns nothing
    if GetLocalPlayer() == Player(pid) then
        set wc3qol_hkStatus = s
    endif
    call wc3qol_HkRender(pid)
endfunction

function wc3qol_HkClose takes integer pid returns nothing
    set wc3qol_hkOpen[pid] = false
    if GetLocalPlayer() == Player(pid) then
        if wc3qol_hkCap[pid] >= 0 and wc3qol_dll then
            call wc3qol_DllCall(8100001)
        endif
        set wc3qol_hkCap[pid] = -1
        if wc3qol_hkPanel != null then
            call BlzFrameSetVisible(wc3qol_hkPanel, false)
        endif
    endif
endfunction

function wc3qol_HkOpen takes integer pid returns nothing
    if not wc3mm_uiReady then
        return
    endif
    if wc3qol_hkPanel == null then
        call wc3qol_Msg(pid, "Trang phím tắt chưa sẵn sàng, thử lại sau 1 giây.")
        return
    endif
    // khong chong len F7 / F8 / Balo / Kho Unit
    if wc3mm_open[pid] then
        call wc3mm_Close(pid)
    endif
    if wc3mm_cgOpen[pid] then
        call wc3cg_Close(pid)
    endif
    if wc3mm_bpOpen[pid] then
        call wc3bp_Close(pid)
    endif
    if wc3uv_open[pid] then
        call wc3uv_Close(pid)
    endif
    set wc3qol_hkOpen[pid] = true
    if GetLocalPlayer() == Player(pid) then
        set wc3qol_hkCap[pid] = -1
        set wc3qol_hkStatus = "Bấm vào ô phím của 1 dòng rồi nhấn phím mới (có thể kèm ALT / CTRL / SHIFT). ESC = hủy."
        call BlzFrameSetVisible(wc3qol_hkPanel, true)
    endif
    call wc3qol_HkRender(pid)
endfunction

function wc3qol_HkToggle takes integer pid returns nothing
    if wc3qol_hkOpen[pid] then
        call wc3qol_HkClose(pid)
    else
        call wc3qol_HkOpen(pid)
    endif
endfunction

// F5 (DLL action 8 hoac OSKEY_F5 du phong): bo qua lan bam thu 2 trong 0.3 s de khong mo roi dong ngay
function wc3qol_HkToggleDb takes integer pid returns nothing
    local real t = TimerGetElapsed(wc3qol_hkClock)
    if t - wc3qol_hkTogT[pid] < 0.30 and wc3qol_hkTogT[pid] > 0.0 then
        return
    endif
    set wc3qol_hkTogT[pid] = t
    call wc3qol_HkToggle(pid)
endfunction

// ket qua bat phim (chi may cuc bo): ESC = huy, phim cam / trung wc3_hotkeys.ini = tu choi, trung chuc nang khac = doi cho
function wc3qol_HkApply takes integer lp, integer a, integer kc returns nothing
    local integer vk = ModuloInteger(kc, 256)
    local integer old = wc3qol_hkKey[lp * wc3qol_HK_ROWS + a]
    local integer j = 0
    local integer sw = -1
    local integer r
    local string why
    set wc3qol_hkCap[lp] = -1
    if a < 0 or a >= wc3qol_HK_ROWS then
        return
    endif
    if vk == 27 then
        call wc3qol_HkSetStatus(lp, "Đã hủy đổi phím.")
        return
    endif
    set why = wc3qol_HkReserved(kc)
    if why != "" then
        call wc3qol_HkSetStatus(lp, "|cffff7777Không gán được " + wc3qol_HkCodeName(kc) + ":|r " + why)
        set why = null
        return
    endif
    set r = wc3qol_DllCall(8200000 + kc)
    if r > 1000 and r <= 1012 then
        call wc3qol_HkSetStatus(lp, "|cffff7777" + wc3qol_HkCodeName(kc) + " đang dùng cho Skill ô " + I2S(r - 1000) + " trong wc3_hotkeys.ini.|r Chọn phím khác.")
        return
    elseif r > 1012 and r <= 1018 then
        call wc3qol_HkSetStatus(lp, "|cffff7777" + wc3qol_HkCodeName(kc) + " đang dùng cho ô đồ " + I2S(r - 1012) + " trong wc3_hotkeys.ini.|r Chọn phím khác.")
        return
    endif
    loop
        exitwhen j >= wc3qol_HK_ROWS
        if j != a and wc3qol_hkKey[lp * wc3qol_HK_ROWS + j] == kc then
            set wc3qol_hkKey[lp * wc3qol_HK_ROWS + j] = old
            call wc3qol_HkSend(lp, j)
            set sw = j
        endif
        set j = j + 1
    endloop
    set wc3qol_hkKey[lp * wc3qol_HK_ROWS + a] = kc
    call wc3qol_HkSend(lp, a)
    call wc3qol_HkSave(lp)
    if sw >= 0 and old > 0 then
        call wc3qol_HkSetStatus(lp, "Đã gán |cffffd700" + wc3qol_HkCodeName(kc) + "|r cho " + wc3qol_hkName[a] + ". Phím này đang dùng ở " + wc3qol_hkName[sw] + " -> đã đổi chỗ (" + wc3qol_hkName[sw] + " = " + wc3qol_HkCodeName(old) + ").")
    elseif sw >= 0 then
        call wc3qol_HkSetStatus(lp, "Đã gán |cffffd700" + wc3qol_HkCodeName(kc) + "|r cho " + wc3qol_hkName[a] + " (bỏ khỏi " + wc3qol_hkName[sw] + ").")
    else
        call wc3qol_HkSetStatus(lp, "Đã gán |cffffd700" + wc3qol_HkCodeName(kc) + "|r cho " + wc3qol_hkName[a] + ". Đã lưu.")
    endif
endfunction

// su kien bam (dong bo); trang thai phim chi doi tren may cua nguoi bam
// Ma: 1 dong | 2 mac dinh | 3 bo het | 100 + a cho phim moi | 200 + a xoa phim
function wc3qol_HkOnClick takes nothing returns nothing
    local framehandle f = BlzGetTriggerFrame()
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act = LoadInteger(wc3mm_ht, GetHandleId(f), 2)
    local integer a
    if GetLocalPlayer() == GetTriggerPlayer() then
        call BlzFrameSetEnable(f, false)
        call BlzFrameSetEnable(f, true)
    endif
    set f = null
    if act == 1 then
        call wc3qol_HkClose(pid)
        return
    endif
    // v8.34: nhom Chien dau & phim tat (chuyen tu F7 Tien ich): chay tren moi may (dong bo) nhu nut F7 cu
    if act >= 667 and act <= 671 then
        set wc3mm_qolReqPid = pid
        set wc3mm_qolReqAct = act
        call ExecuteFunc("wc3qol_UtilReq")
        call wc3qol_HkRender(pid)
        return
    endif
    if GetLocalPlayer() != Player(pid) then
        return
    endif
    if act == 2 or act == 3 then
        if wc3qol_hkCap[pid] >= 0 and wc3qol_dll then
            call wc3qol_DllCall(8100001)
        endif
        set wc3qol_hkCap[pid] = -1
        call wc3qol_HkDefaults(pid)
        if act == 3 then
            set wc3qol_hkKey[pid * wc3qol_HK_ROWS] = 0
        endif
        call wc3qol_HkSendAll()
        call wc3qol_HkSave(pid)
        if act == 2 then
            call wc3qol_HkSetStatus(pid, "Đã khôi phục mặc định: Nhặt đồ = X, các chức năng khác chưa gán. Đã lưu.")
        else
            call wc3qol_HkSetStatus(pid, "Đã bỏ hết phím tắt. Đã lưu.")
        endif
    elseif act >= 100 and act < 100 + wc3qol_HK_ROWS then
        set a = act - 100
        if not wc3qol_dll then
            call wc3qol_HkSetStatus(pid, "|cffff7777Chưa nạp wc3_inv18.dll|r - không bắt được phím. Chạy install_inv18.bat rồi mở lại game.")
        else
            set wc3qol_hkCap[pid] = a
            call wc3qol_DllCall(8100000)
            call wc3qol_HkSetStatus(pid, "Nhấn phím mới cho |cffffd700" + wc3qol_hkName[a] + "|r (có thể kèm ALT / CTRL / SHIFT). ESC = hủy.")
        endif
    elseif act >= 200 and act < 200 + wc3qol_HK_ROWS then
        set a = act - 200
        if wc3qol_hkCap[pid] >= 0 and wc3qol_dll then
            call wc3qol_DllCall(8100001)
        endif
        set wc3qol_hkCap[pid] = -1
        set wc3qol_hkKey[pid * wc3qol_HK_ROWS + a] = 0
        call wc3qol_HkSend(pid, a)
        call wc3qol_HkSave(pid)
        call wc3qol_HkSetStatus(pid, "Đã xóa phím của " + wc3qol_hkName[a] + ". Đã lưu.")
    endif
endfunction

// tao trang phim tat (1 lan; lai sau khi tai save qua wc3sl_Rebuild). Khong doi frame level.
function wc3qol_HkBuildUI takes nothing returns nothing
    local framehandle g = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local framehandle h
    local integer a = 0
    local real y
    if wc3qol_hkBuildTimer != null then
        call DestroyTimer(wc3qol_hkBuildTimer)
        set wc3qol_hkBuildTimer = null
    endif
    if wc3qol_hkPanel != null then
        set g = null
        return
    endif
    if wc3mm_ht == null then
        set wc3mm_ht = InitHashtable()
    endif
    set wc3qol_hkClickTrig = CreateTrigger()
    call TriggerAddAction(wc3qol_hkClickTrig, function wc3qol_HkOnClick)
    if wc3mm_custom then
        set wc3qol_hkPanel = BlzCreateFrame("WC3MM_Panel", g, 0, 0)
    else
        set wc3qol_hkPanel = BlzCreateFrameByType("BACKDROP", "wc3qolHkPanel", g, "EscMenuBackdrop", 0)
    endif
    // v8.34: rong 0.400 -> 0.580 (them cot phai Chien dau & phim tat, chuyen tu F7 Tien ich)
    call BlzFrameSetAbsPoint(wc3qol_hkPanel, FRAMEPOINT_TOPLEFT, 0.110, 0.560)
    call BlzFrameSetSize(wc3qol_hkPanel, 0.580, 0.400)
    if wc3mm_custom then
        set h = BlzCreateFrame("WC3MM_Header", wc3qol_hkPanel, 0, 0)
        call BlzFrameSetPoint(h, FRAMEPOINT_TOPLEFT, wc3qol_hkPanel, FRAMEPOINT_TOPLEFT, 0.014, -0.014)
        call BlzFrameSetSize(h, 0.552, 0.032)
        call BlzFrameSetEnable(h, false)
    endif
    call wc3qol_HkMkText("WC3MM_Title", "Phím tắt |cffb8a27a(F5 / -phim)|r", 0.026, -0.019, 0.300, 0.022)
    call wc3qol_HkMkBtn("WC3MM_CloseButton", "X", 0.526, -0.016, 0.030, 0.028, 1)
    call wc3qol_HkMkText("WC3MM_Label", "|cffe8c46aChức năng|r", 0.026, -0.054, 0.170, 0.016)
    call wc3qol_HkMkText("WC3MM_Label", "|cffe8c46aPhím (bấm để đổi)|r", 0.200, -0.054, 0.120, 0.016)
    loop
        exitwhen a >= wc3qol_HK_ROWS
        set y = -0.074 - I2R(a) * 0.030
        call wc3qol_HkMkText("WC3MM_Label", wc3qol_hkName[a], 0.026, y, 0.170, 0.026)
        set wc3qol_hkKeyBtn[a] = wc3qol_HkMkBtn("WC3MM_ActionButton", "", 0.200, y, 0.112, 0.026, 100 + a)
        call wc3qol_HkMkBtn("WC3MM_ActionButton", "Xóa", 0.316, y, 0.060, 0.026, 200 + a)
        set a = a + 1
    endloop
    // v8.41: 9 dong -> "Mac dinh" / "Bo het" sang cot phai (duoi nhan wc3_hotkeys.ini)
    call wc3qol_HkMkBtn("WC3MM_ActionButton", "Mặc định", 0.392, -0.286, 0.083, 0.026, 2)
    call wc3qol_HkMkBtn("WC3MM_ActionButton", "Bỏ hết", 0.479, -0.286, 0.083, 0.026, 3)
    // ---- v8.34: cot phai - Chien dau & phim tat (act 667..671, truoc day o F7 Tien ich) ----
    call wc3qol_HkMkText("WC3MM_Label", "|cffe8c46aChiến đấu & phím tắt|r", 0.392, -0.054, 0.170, 0.016)
    set wc3mm_utilCdBtn = wc3qol_HkMkBtn("WC3MM_ActionButton", "Số Cooldown: BẬT", 0.392, -0.074, 0.170, 0.026, 667)
    set wc3mm_utilHpBtn = wc3qol_HkMkBtn("WC3MM_ActionButton", "Số máu Unit: BẬT", 0.392, -0.104, 0.170, 0.026, 668)
    set wc3mm_utilHkBtn = wc3qol_HkMkBtn("WC3MM_ActionButton", "Phím tắt: BẬT", 0.392, -0.134, 0.170, 0.026, 669)
    set wc3mm_utilQcBtn = wc3qol_HkMkBtn("WC3MM_ActionButton", "QuickCast: BẬT", 0.392, -0.164, 0.170, 0.026, 670)
    call wc3qol_HkMkBtn("WC3MM_ActionButton", "Nạp lại INI", 0.392, -0.194, 0.170, 0.026, 671)
    set wc3mm_utilHkTxt = wc3qol_HkMkText("WC3MM_Value", "", 0.392, -0.226, 0.170, 0.030)
    call wc3qol_HkMkText("WC3MM_Label", "|cffb8a27awc3_inv18\\wc3_hotkeys.ini|r", 0.392, -0.260, 0.170, 0.016)
    set wc3qol_hkDllTxt = wc3qol_HkMkText("WC3MM_Label", "", 0.026, -0.350, 0.536, 0.016)
    set wc3qol_hkStatusTxt = wc3qol_HkMkText("WC3MM_Label", "", 0.026, -0.368, 0.536, 0.022)
    call BlzFrameSetVisible(wc3qol_hkPanel, false)
    set g = null
    set h = null
endfunction

// chuc nang da bam (qua BlzSendSyncData, chay tren moi may cho nguoi bam)
function wc3qol_HkOnSync takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer a = S2I(BlzGetTriggerSyncData())
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    if a == 8 then
        call wc3qol_HkToggleDb(pid)
        return
    endif
    if wc3qol_hkOpen[pid] then
        return
    endif
    if a == 0 then
        call wc3bp_QuickPick(pid)
    elseif a == 1 then
        call wc3mm_UtilClick(pid, 620)
    elseif a == 2 then
        call wc3mm_UtilClick(pid, 621)
    elseif a == 3 then
        if wc3mm_uiReady then
            call wc3bp_Toggle(pid)
        endif
    elseif a == 4 then
        if wc3mm_uiReady then
            call wc3uv_Toggle(pid)
        endif
    elseif a == 5 then
        call wc3mm_UtilClick(pid, 672)
    elseif a == 6 then
        call wc3mm_UtilClick(pid, 673)
    elseif a == 7 then
        call wc3mm_UtilClick(pid, 610)
    elseif a == 9 then
        // v8.41: cat unit dang chon vao Kho Unit (cung luat nut "Cat dang chon")
        call wc3uv_StoreMany(pid, 0)
        call wc3uv_Render(pid)
    endif
endfunction

// 0.03 s, chi may cuc bo, khi co DLL: gui phim / trang thai cua so co o nhap, doc ket qua bat phim, doc chuc nang da bam
function wc3qol_HkPoll takes nothing returns nothing
    local integer lp = GetPlayerId(GetLocalPlayer())
    local integer v = 0
    if lp < 0 or lp >= bj_MAX_PLAYERS or not wc3qol_dll then
        return
    endif
    if not wc3qol_hkSent then
        set wc3qol_hkSent = true
        call wc3qol_HkSendAll()
    endif
    if wc3mm_open[lp] or wc3mm_cgOpen[lp] or wc3qol_hkOpen[lp] then
        set v = 1
    endif
    if v != wc3qol_hkTmodalSent then
        set wc3qol_hkTmodalSent = v
        call wc3qol_DllCall(77982 + v)
    endif
    if wc3qol_hkCap[lp] >= 0 then
        set v = wc3qol_DllCall(8100002)
        if v >= 0x40000000 then
            call wc3qol_HkApply(lp, wc3qol_hkCap[lp], v - 0x40000000)
        endif
    else
        set v = wc3qol_DllCall(8100003)
        if v >= 0x40000000 then
            set v = v - 0x40000000
            if v >= 0 and v <= 9 then
                call BlzSendSyncData(wc3qol_HKSYNC, I2S(v))
            endif
        endif
    endif
endfunction

// 0.10 s (dong bo): dong trang phim tat khi menu khac mo; ve lai trang thai DLL
function wc3qol_HkTick takes nothing returns nothing
    local integer i = 0
    // v8.56: timer luu trong save -> khong cham frame F5 truoc khi UI dung lai sau khi tai
    if not wc3mm_uiReady then
        return
    endif
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if wc3qol_hkOpen[i] then
            if wc3mm_open[i] or wc3mm_cgOpen[i] or wc3mm_bpOpen[i] or wc3uv_open[i] then
                call wc3qol_HkClose(i)
            elseif GetLocalPlayer() == Player(i) then
                call wc3qol_HkRender(i)
            endif
        endif
        set i = i + 1
    endloop
endfunction

function wc3qol_HkOnKey takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    if BlzGetTriggerPlayerIsKeyDown() then
        if not wc3qol_hkF5Held[pid] then
            set wc3qol_hkF5Held[pid] = true
            call wc3qol_HkToggleDb(pid)
        endif
    else
        set wc3qol_hkF5Held[pid] = false
    endif
endfunction

function wc3qol_HkOnChat takes nothing returns nothing
    call wc3qol_HkToggle(GetPlayerId(GetTriggerPlayer()))
endfunction

function wc3qol_HkOnEsc takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    if wc3qol_hkOpen[pid] then
        call wc3qol_HkClose(pid)
    endif
endfunction

function wc3qol_HkInit takes nothing returns nothing
    local trigger k = CreateTrigger()
    local trigger c = CreateTrigger()
    local trigger e = CreateTrigger()
    local trigger sy = CreateTrigger()
    local integer i = 0
    set wc3qol_hkName[0] = "Nhặt đồ quanh Hero"
    set wc3qol_hkName[1] = "Kéo quái (-pull)"
    set wc3qol_hkName[2] = "Bỏ kéo (-unpull)"
    set wc3qol_hkName[3] = "Mở / đóng Balo"
    set wc3qol_hkName[4] = "Mở / đóng Kho Unit"
    set wc3qol_hkName[5] = "Hồi sinh tại Hero (-respawn)"
    set wc3qol_hkName[6] = "Bỏ hồi sinh (-unrespawn)"
    set wc3qol_hkName[7] = "Super Move bật / tắt"
    set wc3qol_hkName[8] = "Cất unit vào Kho"
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call BlzTriggerRegisterPlayerKeyEvent(k, Player(i), OSKEY_F5, 0, true)
        call BlzTriggerRegisterPlayerKeyEvent(k, Player(i), OSKEY_F5, 0, false)
        call BlzTriggerRegisterPlayerKeyEvent(e, Player(i), OSKEY_ESCAPE, 0, true)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-phim", true)
        call BlzTriggerRegisterPlayerSyncEvent(sy, Player(i), wc3qol_HKSYNC, false)
        set wc3qol_hkOpen[i] = false
        set wc3qol_hkCap[i] = -1
        set wc3qol_hkF5Held[i] = false
        set i = i + 1
    endloop
    call TriggerAddAction(k, function wc3qol_HkOnKey)
    call TriggerAddAction(c, function wc3qol_HkOnChat)
    call TriggerAddAction(e, function wc3qol_HkOnEsc)
    call TriggerAddAction(sy, function wc3qol_HkOnSync)
    call TimerStart(CreateTimer(), 0.60, false, function wc3qol_HkLoad)
    call TimerStart(CreateTimer(), 0.10, true, function wc3qol_HkTick)
    set wc3qol_hkClock = CreateTimer()
    call TimerStart(wc3qol_hkClock, 1000000.0, false, null)
    set wc3qol_hkBuildTimer = CreateTimer()
    call TimerStart(wc3qol_hkBuildTimer, 0.45, false, function wc3qol_HkBuildUI)
    set k = null
    set c = null
    set e = null
    set sy = null
endfunction

function wc3qol_DllSendState takes nothing returns nothing
    local integer lp = GetPlayerId(GetLocalPlayer())
    if lp < 0 or lp >= bj_MAX_PLAYERS or not wc3qol_dll then
        return
    endif
    call wc3qol_DllCall(77950 + wc3qol_Bit(not wc3mm_hkOff[lp]))
    call wc3qol_DllCall(77960 + wc3qol_Bit(not wc3mm_qcOff[lp]))
    // v8.14: cong tac F7 "So mau Unit" / "So Cooldown" -> native 78020/1, 78030/1
    call wc3qol_DllCall(78020 + wc3qol_Bit(not wc3mm_hpNumOff[lp]))
    call wc3qol_DllCall(78030 + wc3qol_Bit(not wc3mm_cdNumOff[lp]))
    set wc3qol_modalSent = -1
    set wc3qol_maskSent = -1
endfunction

function wc3qol_DllSync takes nothing returns nothing
    local integer lp = GetPlayerId(GetLocalPlayer())
    local integer m = 0
    local integer s = 0
    local integer bit = 1
    local integer a
    local integer v
    if lp < 0 or lp >= bj_MAX_PLAYERS then
        return
    endif
    if not wc3qol_dll then
        // DLL thuong duoc nap SAU khi vao tran (wc3_inv18_attach.exe) -> do lai moi 2 giay
        // v8.26: dang cho DLL (vao tran / sau khi tai save) -> do moi 0.1 s, sau do moi 0.5 s
        set wc3qol_probeT = wc3qol_probeT + 1
        if wc3qol_probeT < 5 and not wc3qol_fbHold then
            return
        endif
        set wc3qol_probeT = 0
        set v = wc3qol_DllCall(7798)
        if v < 999 then
            return
        endif
        set wc3qol_dll = true
        set wc3mm_hkCount = v - 1000
        call wc3qol_DllSendState()
        // v8.30: sau khi tai save -> moi may gui lai trang thai Kho phu +chi so cho DLL (qua kenh dong bo wc3inv)
        if wc3mm_loadCount > 0 then
            call BlzSendSyncData(wc3mm_INV_SYNC, "ext")
        endif
        // v8.29: gui lai phim tat F5 + trang thai cua so co o nhap
        set wc3qol_hkSent = false
        set wc3qol_hkTmodalSent = -1
    endif
    if wc3mm_open[lp] or wc3mm_bpOpen[lp] or wc3mm_cgOpen[lp] or wc3uv_open[lp] or wc3qol_hkOpen[lp] then
        set m = 1
    endif
    if m != wc3qol_modalSent then
        set wc3qol_modalSent = m
        call wc3qol_DllCall(77980 + m)
    endif
    set m = 0
    if wc3qol_SlotUnit[lp] != null then
        loop
            exitwhen s >= 12
            set a = wc3qol_SlotAbil[lp * 12 + s]
            if a != 0 and LoadInteger(wc3ac_ht, a, wc3ac_KEY_TYPE) == 1 then
                set m = m + bit
            endif
            set bit = bit * 2
            set s = s + 1
        endloop
    endif
    if m != wc3qol_maskSent then
        set wc3qol_maskSent = m
        call wc3qol_DllCall(780000 + m)
    endif
endfunction

function wc3qol_CdTick takes nothing returns nothing
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if udh_IsActiveHumanPlayer(Player(i)) and ((not wc3mm_cdNumOff[i]) or not (wc3mm_hkOff[i] or wc3mm_qcOff[i])) then
            call wc3qol_ResolveSlots(i)
        endif
        set i = i + 1
    endloop
    call wc3qol_CdDraw()
    call wc3qol_DllSync()
endfunction

// ---------------------------------------------------------------- 2) so mau tren dau unit
function wc3qol_BuildTags takes nothing returns nothing
    local texttag tt
    call DestroyTimer(GetExpiredTimer())
    loop
        exitwhen wc3qol_TagN >= wc3qol_HP_MAX
        set tt = CreateTextTag()
        exitwhen tt == null
        call SetTextTagPermanent(tt, true)
        call SetTextTagVelocity(tt, 0.0, 0.0)
        call SetTextTagText(tt, "", wc3qol_HP_SIZE)
        call SetTextTagVisibility(tt, false)
        set wc3qol_Tag[wc3qol_TagN] = tt
        set wc3qol_TagU[wc3qol_TagN] = null
        set wc3qol_TagHp[wc3qol_TagN] = -1
        set wc3qol_TagN = wc3qol_TagN + 1
    endloop
    set tt = null
endfunction

function wc3qol_HpEligible takes unit u, player lp returns boolean
    if u == null or GetWidgetLife(u) <= 0.405 or IsUnitHidden(u) then
        return false
    endif
    if BlzGetUnitMaxHP(u) <= 0 or GetUnitAbilityLevel(u, 'Aloc') > 0 or GetUnitTypeId(u) == 'ngme' then
        return false
    endif
    if IsUnitType(u, UNIT_TYPE_STRUCTURE) then
        return false
    endif
    return IsUnitVisible(u, lp)
endfunction

// 0 = phe minh / dong minh (xanh), 1 = Hero / Boss dich (vang cam), 2 = dich thuong (do)
function wc3qol_HpKind takes unit u, player lp returns integer
    if GetOwningPlayer(u) == lp or IsUnitAlly(u, lp) then
        return 0
    endif
    if IsUnitType(u, UNIT_TYPE_HERO) or GetUnitLevel(u) >= 10 or BlzGetUnitMaxHP(u) >= 10000 then
        return 1
    endif
    return 2
endfunction

function wc3qol_HpAdd takes unit u, integer kind returns nothing
    local integer k = wc3qol_TagUsed
    if k >= wc3qol_TagN or k >= wc3qol_HP_MAX or IsUnitInGroup(u, wc3qol_Used) then
        return
    endif
    call GroupAddUnit(wc3qol_Used, u)
    if wc3qol_TagU[k] != u or wc3qol_TagKind[k] != kind then
        set wc3qol_TagHp[k] = -1
    endif
    set wc3qol_TagU[k] = u
    set wc3qol_TagKind[k] = kind
    set wc3qol_TagUsed = k + 1
endfunction

// (cuc bo) cap nhat chu + vi tri 35 TextTag dang dung
function wc3qol_HpDraw takes nothing returns nothing
    local player lp = GetLocalPlayer()
    local integer i = 0
    local integer hp
    local integer kd
    local unit u
    local texttag tt
    if wc3qol_natHpOn or wc3qol_fbHold then
        // v8.14: so mau native gan tren thanh mau goc dang chay -> an het TextTag JASS (v8.26: ca khi dang cho DLL)
        loop
            exitwhen i >= wc3qol_TagN
            call SetTextTagVisibility(wc3qol_Tag[i], false)
            set i = i + 1
        endloop
        set lp = null
        return
    endif
    loop
        exitwhen i >= wc3qol_TagUsed
        set u = wc3qol_TagU[i]
        set tt = wc3qol_Tag[i]
        if u == null or GetWidgetLife(u) <= 0.405 or IsUnitHidden(u) or not IsUnitVisible(u, lp) then
            call SetTextTagVisibility(tt, false)
        else
            set hp = R2I(GetWidgetLife(u) + 0.5)
            if hp < 1 then
                set hp = 1
            endif
            // v8.14: chi hien mau HIEN TAI (giong Project_ts), khong hien mau toi da
            if hp != wc3qol_TagHp[i] then
                set wc3qol_TagHp[i] = hp
                set wc3qol_TagS[i] = wc3qol_Fmt(hp)
                call SetTextTagText(tt, wc3qol_TagS[i], wc3qol_HP_SIZE)
                set kd = wc3qol_TagKind[i]
                if kd == 0 then
                    call SetTextTagColor(tt, 90, 255, 110, 255)
                elseif kd == 1 then
                    call SetTextTagColor(tt, 255, 200, 50, 255)
                else
                    call SetTextTagColor(tt, 255, 95, 95, 255)
                endif
            endif
            call SetTextTagPos(tt, GetUnitX(u) - I2R(StringLength(wc3qol_TagS[i])) * wc3qol_HP_CHARW, GetUnitY(u), wc3qol_hpZ + GetUnitFlyHeight(u))
            call SetTextTagVisibility(tt, true)
        endif
        set i = i + 1
    endloop
    set lp = null
    set u = null
    set tt = null
endfunction

// (cuc bo) chon toi da 35 unit: 1) dang chon + Hero cua minh, 2) Hero / Boss khac phe, 3) unit gan tam camera nhat
function wc3qol_HpPick takes nothing returns nothing
    local player lp = GetLocalPlayer()
    local integer pid = GetPlayerId(lp)
    local integer old = wc3qol_TagUsed
    local integer i
    local integer n
    local integer best
    local real bd
    local real cx
    local real cy
    local real dx
    local real dy
    local unit u
    if wc3qol_TagN <= 0 or pid < 0 or pid >= bj_MAX_PLAYERS then
        set lp = null
        return
    endif
    set wc3qol_TagUsed = 0
    call GroupClear(wc3qol_Used)
    if wc3qol_natHpOn or wc3qol_fbHold then
        // v8.14: native dang ve so mau tren thanh mau goc -> khong chon unit, an het TextTag JASS
        set i = 0
        loop
            exitwhen i >= wc3qol_TagN
            call SetTextTagVisibility(wc3qol_Tag[i], false)
            set wc3qol_TagU[i] = null
            set i = i + 1
        endloop
        set lp = null
        return
    endif
    if not wc3mm_hpNumOff[pid] then
        if wc3ac_SelGrp[pid] != null then
            set n = BlzGroupGetSize(wc3ac_SelGrp[pid])
            set i = 0
            loop
                exitwhen i >= n
                set u = BlzGroupUnitAt(wc3ac_SelGrp[pid], i)
                if wc3qol_HpEligible(u, lp) then
                    call wc3qol_HpAdd(u, wc3qol_HpKind(u, lp))
                endif
                set i = i + 1
            endloop
        endif
        set cx = GetCameraTargetPositionX()
        set cy = GetCameraTargetPositionY()
        call GroupClear(wc3qol_G)
        call GroupEnumUnitsInRange(wc3qol_G, cx, cy, wc3qol_HP_RADIUS, null)
        set n = BlzGroupGetSize(wc3qol_G)
        set wc3qol_CandN = 0
        set wc3qol_BossN = 0
        set i = 0
        loop
            exitwhen i >= n
            set u = BlzGroupUnitAt(wc3qol_G, i)
            if not IsUnitInGroup(u, wc3qol_Used) and wc3qol_HpEligible(u, lp) then
                if GetOwningPlayer(u) == lp and IsUnitType(u, UNIT_TYPE_HERO) then
                    call wc3qol_HpAdd(u, 0)
                elseif wc3qol_HpKind(u, lp) == 1 then
                    if wc3qol_BossN < wc3qol_CAND_MAX then
                        set wc3qol_BossU[wc3qol_BossN] = u
                        set wc3qol_BossN = wc3qol_BossN + 1
                    endif
                elseif wc3qol_CandN < wc3qol_CAND_MAX then
                    set dx = GetUnitX(u) - cx
                    set dy = GetUnitY(u) - cy
                    set wc3qol_CandU[wc3qol_CandN] = u
                    set wc3qol_CandD[wc3qol_CandN] = dx * dx + dy * dy
                    set wc3qol_CandK[wc3qol_CandN] = wc3qol_HpKind(u, lp)
                    set wc3qol_CandN = wc3qol_CandN + 1
                endif
            endif
            set i = i + 1
        endloop
        set i = 0
        loop
            exitwhen i >= wc3qol_BossN
            call wc3qol_HpAdd(wc3qol_BossU[i], 1)
            set wc3qol_BossU[i] = null
            set i = i + 1
        endloop
        loop
            exitwhen wc3qol_TagUsed >= wc3qol_TagN or wc3qol_CandN <= 0
            set best = 0
            set bd = wc3qol_CandD[0]
            set i = 1
            loop
                exitwhen i >= wc3qol_CandN
                if wc3qol_CandD[i] < bd then
                    set bd = wc3qol_CandD[i]
                    set best = i
                endif
                set i = i + 1
            endloop
            call wc3qol_HpAdd(wc3qol_CandU[best], wc3qol_CandK[best])
            set wc3qol_CandN = wc3qol_CandN - 1
            set wc3qol_CandU[best] = wc3qol_CandU[wc3qol_CandN]
            set wc3qol_CandD[best] = wc3qol_CandD[wc3qol_CandN]
            set wc3qol_CandK[best] = wc3qol_CandK[wc3qol_CandN]
            set wc3qol_CandU[wc3qol_CandN] = null
        endloop
        set i = 0
        loop
            exitwhen i >= wc3qol_CandN
            set wc3qol_CandU[i] = null
            set i = i + 1
        endloop
        set wc3qol_CandN = 0
        call GroupClear(wc3qol_G)
    endif
    set i = wc3qol_TagUsed
    loop
        exitwhen i >= old
        call SetTextTagVisibility(wc3qol_Tag[i], false)
        set wc3qol_TagU[i] = null
        set wc3qol_TagHp[i] = -1
        set i = i + 1
    endloop
    call wc3qol_HpDraw()
    set lp = null
    set u = null
endfunction

// ---------------------------------------------------------------- 4) v8.14 native (cuc bo, moi 0.03s)
// DLL 7801: chay 1 nhip native tren luong game, tra 1000 + mask (bit0 mau, bit1 cooldown, bit2 click). 0 = khong co DLL / DLL cu.
// v8.26: trong luc cho DLL (vao tran / sau khi tai save) khong ve so mau / cooldown JASS du phong (tranh chu xanh lech roi doi sang native).
// Ket thuc khi DLL tra loi nhip native dau tien (wc3qol_natCleared) hoac sau 5 s (khong co DLL -> hien so du phong nhu cu).
function wc3qol_FbHoldEnd takes nothing returns nothing
    if wc3qol_fbTimer != null then
        call DestroyTimer(wc3qol_fbTimer)
        set wc3qol_fbTimer = null
    endif
    if not wc3qol_fbHold then
        return
    endif
    set wc3qol_fbHold = false
    call wc3qol_HpPick()
    call wc3qol_CdDraw()
endfunction

function wc3qol_FbHoldTick takes nothing returns nothing
    set wc3qol_fbTicks = wc3qol_fbTicks + 1
    if wc3qol_natCleared or wc3qol_fbTicks >= wc3qol_FB_HOLD_TICKS then
        call wc3qol_FbHoldEnd()
    endif
endfunction

function wc3qol_FbHoldStart takes nothing returns nothing
    if wc3qol_fbTimer != null then
        call DestroyTimer(wc3qol_fbTimer)
    endif
    set wc3qol_fbHold = true
    set wc3qol_fbTicks = 0
    set wc3qol_fbTimer = CreateTimer()
    call TimerStart(wc3qol_fbTimer, 0.25, true, function wc3qol_FbHoldTick)
endfunction

function wc3qol_NativeApply takes nothing returns nothing
    local boolean hp = ModuloInteger(wc3qol_nativeMask, 2) == 1
    local boolean cd = ModuloInteger(wc3qol_nativeMask / 2, 2) == 1
    if cd != wc3qol_natCdOn then
        set wc3qol_natCdOn = cd
        call wc3qol_CdDraw()
    endif
    if hp != wc3qol_natHpOn then
        set wc3qol_natHpOn = hp
        call wc3qol_HpPick()
    endif
endfunction

// v8.39: so mau native: quan cua minh mau trang (HpColor), quan phe khac theo mau nguoi choi do. Chi hien thi, cuc bo tung may.
// Moi nhip gui 1 o (0 .. bj_MAX_PLAYER_SLOTS - 1, gom ca trung lap thu dich / bi dong): UnitDropItemSlot(unit cua o do, null,
// 7823000 + o * 64 + (la minh ? 32 : 0) + chi so mau). DLL tu doi unit -> nguoi choi trong engine va to chu theo chu cua tung unit.
function wc3qol_HpColSync takes nothing returns nothing
    local integer i = wc3qol_hcIdx
    local player p = Player(i)
    local unit u
    local unit pick = null
    local integer c
    set wc3qol_hcIdx = i + 1
    if wc3qol_hcIdx >= bj_MAX_PLAYER_SLOTS then
        set wc3qol_hcIdx = 0
    endif
    call GroupEnumUnitsOfPlayer(wc3qol_hcG, p, null)
    loop
        set u = FirstOfGroup(wc3qol_hcG)
        exitwhen u == null or pick != null
        call GroupRemoveUnit(wc3qol_hcG, u)
        if GetUnitTypeId(u) != 0 and not IsUnitType(u, UNIT_TYPE_DEAD) then
            set pick = u
        endif
    endloop
    call GroupClear(wc3qol_hcG)
    if pick != null then
        set c = GetHandleId(GetPlayerColor(p))
        if c < 0 or c > 31 then
            set c = 0
        endif
        if p == GetLocalPlayer() then
            set c = c + 32
        endif
        call UnitDropItemSlot(pick, null, 7823000 + i * 64 + c)
    endif
    set p = null
    set u = null
    set pick = null
endfunction

function wc3qol_NativeTick takes nothing returns nothing
    local integer r
    local integer m = 0
    if not wc3mm_uiReady then
        return
    endif
    if not wc3qol_dll then
        // DLL chua nap (attach sau khi vao tran) hoac DLL cu: JASS tu ve nhu v8.13
        if wc3qol_nativeMask != 0 then
            set wc3qol_nativeMask = 0
            set wc3mm_nativeMask = -1
            call wc3qol_NativeApply()
        endif
        return
    endif
    if not wc3qol_natCleared then
        // tran moi: xoa trang thai fontstring native con sot tu tran truoc
        set wc3qol_natCleared = true
        call wc3qol_DllCall(78040)
        call wc3qol_DllSendState()
    endif
    set r = wc3qol_DllCall(7801)
    if wc3qol_natHpOn then
        call wc3qol_HpColSync()
    endif
    // v8.29: phim tat F5 (bat phim / chuc nang da bam)
    call wc3qol_HkPoll()
    if r >= 1000 and r <= 1007 then
        set m = r - 1000
    endif
    if m != wc3qol_nativeMask or wc3mm_nativeMask != m then
        set wc3qol_nativeMask = m
        set wc3mm_nativeMask = m
        call wc3qol_NativeApply()
    endif
endfunction

// ---------------------------------------------------------------- F7 > Tien ich + chat
// (dong bo, tu su kien bam nut F7) act 667 So Cooldown, 668 So mau Unit, 669 Phim tat, 670 QuickCast, 671 Nap lai INI
function wc3qol_UtilReq takes nothing returns nothing
    local integer pid = wc3mm_qolReqPid
    local integer act = wc3mm_qolReqAct
    local integer v
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    if act == 667 then
        set wc3mm_cdNumOff[pid] = not wc3mm_cdNumOff[pid]
        call wc3qol_Msg(pid, "Số Cooldown trên ô kỹ năng: " + wc3qol_OnOff(not wc3mm_cdNumOff[pid]))
        if GetLocalPlayer() == Player(pid) and wc3qol_dll then
            call wc3qol_DllCall(78030 + wc3qol_Bit(not wc3mm_cdNumOff[pid]))
        endif
        call wc3qol_CdDraw()
    elseif act == 668 then
        set wc3mm_hpNumOff[pid] = not wc3mm_hpNumOff[pid]
        call wc3qol_Msg(pid, "Số máu trên đầu Unit: " + wc3qol_OnOff(not wc3mm_hpNumOff[pid]))
        if GetLocalPlayer() == Player(pid) and wc3qol_dll then
            call wc3qol_DllCall(78020 + wc3qol_Bit(not wc3mm_hpNumOff[pid]))
        endif
        call wc3qol_HpPick()
    elseif act == 669 then
        set wc3mm_hkOff[pid] = not wc3mm_hkOff[pid]
        call wc3qol_Msg(pid, "Phím tắt (wc3_hotkeys.ini): " + wc3qol_OnOff(not wc3mm_hkOff[pid]))
        if GetLocalPlayer() == Player(pid) then
            if wc3qol_dll then
                call wc3qol_DllCall(77950 + wc3qol_Bit(not wc3mm_hkOff[pid]))
            else
                call wc3qol_Msg(pid, "|cffffcc00Chưa nạp wc3_inv18.dll|r - chạy lại install_inv18.bat rồi mở lại game.")
            endif
        endif
    elseif act == 670 then
        set wc3mm_qcOff[pid] = not wc3mm_qcOff[pid]
        call wc3qol_Msg(pid, "QuickCast: " + wc3qol_OnOff(not wc3mm_qcOff[pid]))
        if GetLocalPlayer() == Player(pid) then
            if wc3qol_dll then
                call wc3qol_DllCall(77960 + wc3qol_Bit(not wc3mm_qcOff[pid]))
            else
                call wc3qol_Msg(pid, "|cffffcc00Chưa nạp wc3_inv18.dll|r - chạy lại install_inv18.bat rồi mở lại game.")
            endif
        endif
    elseif act == 671 then
        if GetLocalPlayer() == Player(pid) then
            set v = wc3qol_DllCall(7797)
            if v >= 1000 then
                set wc3qol_dll = true
                set wc3mm_hkCount = v - 1000
                call wc3qol_DllSendState()
                call wc3qol_Msg(pid, "Đã nạp lại wc3_hotkeys.ini (|cffffcc00" + I2S(v - 1000) + "|r phím)")
            elseif v == 999 then
                set wc3qol_dll = true
                set wc3mm_hkCount = -1
                call wc3qol_DllSendState()
                call wc3qol_Msg(pid, "|cffff4040Không tìm thấy wc3_hotkeys.ini|r cạnh wc3_inv18.dll (thư mục wc3_inv18\\).")
            else
                call wc3qol_Msg(pid, "|cffffcc00Chưa nạp wc3_inv18.dll|r - chạy lại install_inv18.bat rồi mở lại game.")
            endif
        endif
    endif
endfunction

// moi tin nhan chat cua nguoi choi may nay -> o chat da dong (DLL ngung chan phim tat ngay)
function wc3qol_OnChatAny takes nothing returns nothing
    if GetTriggerPlayer() == GetLocalPlayer() and wc3qol_dll then
        call wc3qol_DllCall(7799)
    endif
endfunction

// -hpz <so>: chinh do cao so mau (0..500, mac dinh 100) - chi tren may nguoi go
function wc3qol_OnHpZ takes nothing returns nothing
    local string s = GetEventPlayerChatString()
    local real z
    if SubString(s, 0, 5) != "-hpz " then
        set s = null
        return
    endif
    set z = S2R(SubString(s, 5, StringLength(s)))
    if z < 0.0 then
        set z = 0.0
    elseif z > 500.0 then
        set z = 500.0
    endif
    if GetTriggerPlayer() == GetLocalPlayer() then
        set wc3qol_hpZ = z
    endif
    call wc3qol_Msg(GetPlayerId(GetTriggerPlayer()), "Độ cao số máu: " + I2S(R2I(z)))
    set s = null
endfunction

function wc3qol_OnHkReload takes nothing returns nothing
    set wc3mm_qolReqPid = GetPlayerId(GetTriggerPlayer())
    set wc3mm_qolReqAct = 671
    call wc3qol_UtilReq()
endfunction

// v8.20: marker cho wc3_inv18_attach.exe / x86\version.dll - ghi CustomMapData\wc3inv18_match.pld (v8.26: 0.05 s sau khi tran bat dau, 0.30 s sau khi tai save)
// (file cuc bo cua tung may, khong dong bo mang). attach.exe chi nap wc3_inv18.dll khi thay marker moi nay.
function wc3qol_MatchMarker takes nothing returns nothing
    if wc3mm_uiMarkerTimer != null then
        call DestroyTimer(wc3mm_uiMarkerTimer)
        set wc3mm_uiMarkerTimer = null
    endif
    call PreloadGenClear()
    call PreloadGenStart()
    call Preload("wc3inv18 match running")
    call PreloadGenEnd("wc3inv18_match.pld")
endfunction

function wc3qol_Init takes nothing returns nothing
    local trigger c = CreateTrigger()
    local trigger z = CreateTrigger()
    local trigger r = CreateTrigger()
    local integer i = 0
    if wc3qol_G == null then
        set wc3qol_G = CreateGroup()
    endif
    if wc3qol_Used == null then
        set wc3qol_Used = CreateGroup()
    endif
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call TriggerRegisterPlayerChatEvent(c, Player(i), "", false)
        call TriggerRegisterPlayerChatEvent(z, Player(i), "-hpz ", false)
        call TriggerRegisterPlayerChatEvent(r, Player(i), "-hkreload", true)
        // mac dinh BAT ca 4 tinh nang
        set wc3mm_cdNumOff[i] = false
        set wc3mm_hpNumOff[i] = false
        set wc3mm_hkOff[i] = false
        set wc3mm_qcOff[i] = false
        set i = i + 1
    endloop
    call TriggerAddAction(c, function wc3qol_OnChatAny)
    call TriggerAddAction(z, function wc3qol_OnHpZ)
    call TriggerAddAction(r, function wc3qol_OnHkReload)
    set wc3mm_qolReady = true
    // v8.29: trang phim tat F5 / -phim
    call wc3qol_HkInit()
    // v8.14: native tick 0.03s (chi may cuc bo goi DLL); 78040 xoa trang thai tran truoc o nhip dau tien DLL san sang
    set wc3qol_nativeMask = 0
    set wc3qol_natCleared = false
    set wc3qol_natHpOn = false
    set wc3qol_natCdOn = false
    set wc3mm_nativeMask = -1
    call TimerStart(CreateTimer(), 0.03, true, function wc3qol_NativeTick)
    set wc3mm_uiMarkerTimer = CreateTimer()
    call TimerStart(wc3mm_uiMarkerTimer, 0.05, false, function wc3qol_MatchMarker)
    call wc3qol_FbHoldStart()
    set wc3mm_uiCooldownTimer = CreateTimer()
    call TimerStart(wc3mm_uiCooldownTimer, 0.40, false, function wc3qol_BuildCd)
    call TimerStart(CreateTimer(), 0.50, false, function wc3qol_BuildTags)
    call TimerStart(CreateTimer(), wc3qol_CD_TICK, true, function wc3qol_CdTick)
    call TimerStart(CreateTimer(), wc3qol_HP_PICK, true, function wc3qol_HpPick)
    call TimerStart(CreateTimer(), wc3qol_HP_POS, true, function wc3qol_HpDraw)
    set c = null
    set z = null
    set r = null
endfunction

function wc3sl_ResetQOL takes nothing returns nothing
    local integer i
    if wc3mm_uiCooldownTimer != null then
        call DestroyTimer(wc3mm_uiCooldownTimer)
        set wc3mm_uiCooldownTimer = null
    endif
    set i = 0
    loop
        exitwhen i >= 12
        set wc3qol_CdTxt[i] = null
        set i = i + 1
    endloop
    set wc3qol_cdBuilt = false
    set wc3qol_natCleared = false
    set wc3qol_dll = false
    set wc3qol_probeT = 19
    // v8.26: wc3sl_ResetQOL nam truoc cac ham wc3qol_* trong blizzard.j -> goi qua ExecuteFunc
    call ExecuteFunc("wc3qol_FbHoldStart")
    set wc3qol_modalSent = -1
    set wc3qol_maskSent = -1
    // v8.29: trang phim tat F5 tao lai trong wc3sl_Rebuild
    if wc3qol_hkBuildTimer != null then
        call DestroyTimer(wc3qol_hkBuildTimer)
        set wc3qol_hkBuildTimer = null
    endif
    if wc3qol_hkClickTrig != null then
        call DestroyTrigger(wc3qol_hkClickTrig)
        set wc3qol_hkClickTrig = null
    endif
    set wc3qol_hkPanel = null
    set wc3qol_hkStatusTxt = null
    set wc3qol_hkDllTxt = null
    set i = 0
    loop
        exitwhen i >= wc3qol_HK_ROWS
        set wc3qol_hkKeyBtn[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set wc3qol_hkOpen[i] = false
        set wc3qol_hkCap[i] = -1
        set wc3qol_hkF5Held[i] = false
        set i = i + 1
    endloop
    set wc3qol_hkSent = false
    set wc3qol_hkTmodalSent = -1
endfunction
