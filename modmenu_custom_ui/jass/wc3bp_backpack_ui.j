//===========================================================================
// wc3bp Balo 90 o (nut "Balo X/90" tren minimap / -balo / -bp) - v8.0; v8.12: bo phim F6 (trung Quick Save cua mot so map)
//  - 3 trang x 30 o, chi chua do (an item that: giu nguyen so lan dung / thuoc tinh / handle, KHONG cong chi so)
//  - Chuyen 1 cham: Balo <-> 6 o chinh (C1..C6) <-> 8 o phu (P1..P8, can wc3_inv18.dll)
//  - Nhat do khi 6 o chinh day: tran 6 chinh -> 8 phu -> 90 Balo, khong con "Inventory is full."
//  - Mua do khi 6 o chinh day: tam cat 1 o chinh luc dang chon cua hang, do mua vao kho phu / Balo
//  - v8.6: nut 'Ban do: TAT/BAT' -> bam o Balo / C / P = ban ngay qua shop tam an (gia vang / go chuan cua map)
//  Moi trang thai doi trong su kien dong bo; ve UI chi trong GetLocalPlayer() == Player(pid).
//===========================================================================

function wc3bp_ItemAlive takes item it returns boolean
    return it != null and GetItemTypeId(it) != 0 and GetWidgetLife(it) > 0.405
endfunction

function wc3bp_HideItem takes item it returns nothing
    call SetItemPosition(it, wc3bp_hideX, wc3bp_hideY)
    call SetItemVisible(it, false)
endfunction

// v8.30: sau khi tai save, item an cua Balo hien lai o goc ban do (trang thai an khong duoc luu) -> an lai.
function wc3sl_RehideBP takes nothing returns nothing
    local integer i = 0
    local integer n = bj_MAX_PLAYERS * wc3bp_SLOTS
    local item it
    loop
        exitwhen i >= n
        set it = wc3bp_items[i]
        if it != null and wc3bp_ItemAlive(it) and not IsItemOwned(it) then
            call wc3bp_HideItem(it)
        endif
        set i = i + 1
    endloop
    // v8.32 (review #8): item dang tam cat khi mua / ban do (wc3bp_park, wc3bp_spItem) cung bi hien lai sau khi tai -> an lai
    set i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set it = wc3bp_park[i]
        if it != null and wc3bp_ItemAlive(it) and not IsItemOwned(it) then
            call wc3bp_HideItem(it)
        endif
        set it = wc3bp_spItem[i]
        if it != null and wc3bp_ItemAlive(it) and not IsItemOwned(it) then
            call wc3bp_HideItem(it)
        endif
        set i = i + 1
    endloop
    set it = null
endfunction

// item o Balo pid, o s (0..89); null neu trong / da bi map xoa / da bi trigger dua cho unit khac (ham thuan, khong doi trang thai)
function wc3bp_Get takes integer pid, integer s returns item
    local integer i = pid * wc3bp_SLOTS + s
    if s < 0 or s >= wc3bp_SLOTS then
        return null
    endif
    if wc3bp_ItemAlive(wc3bp_items[i]) and not IsItemOwned(wc3bp_items[i]) then
        return wc3bp_items[i]
    endif
    return null
endfunction

function wc3bp_FreeSlot takes integer pid returns integer
    local integer s = 0
    loop
        exitwhen s >= wc3bp_SLOTS
        if wc3bp_Get(pid, s) == null then
            return s
        endif
        set s = s + 1
    endloop
    return -1
endfunction

function wc3bp_Count takes integer pid returns integer
    local integer s = 0
    local integer c = 0
    loop
        exitwhen s >= wc3bp_SLOTS
        if wc3bp_Get(pid, s) != null then
            set c = c + 1
        endif
        set s = s + 1
    endloop
    return c
endfunction

// so luong item loai raw trong Balo (+ item dang tam cat khi mua do) - cho So Tay Ghep Do F8
function wc3bp_CountType takes integer pid, integer raw returns integer
    local integer s = 0
    local integer c = 0
    local item it
    loop
        exitwhen s > wc3bp_SLOTS
        if s == wc3bp_SLOTS then
            set it = wc3bp_park[pid]
            if not wc3bp_ItemAlive(it) or IsItemOwned(it) then
                set it = null
            endif
        else
            set it = wc3bp_Get(pid, s)
        endif
        if it != null and GetItemTypeId(it) == raw then
            if GetItemCharges(it) > 1 then
                set c = c + GetItemCharges(it)
            else
                set c = c + 1
            endif
        endif
        set s = s + 1
    endloop
    set it = null
    return c
endfunction

// don cac o tro toi item da mat (dong bo)
function wc3bp_Sweep takes integer pid returns nothing
    local integer s = 0
    loop
        exitwhen s >= wc3bp_SLOTS
        if wc3bp_items[pid * wc3bp_SLOTS + s] != null and wc3bp_Get(pid, s) == null then
            set wc3bp_items[pid * wc3bp_SLOTS + s] = null
        endif
        set s = s + 1
    endloop
endfunction

// don item ve dau Balo (0..count-1), giu thu tu
function wc3bp_Compact takes integer pid returns nothing
    local integer s = 0
    local integer d = 0
    local integer b = pid * wc3bp_SLOTS
    call wc3bp_Sweep(pid)
    loop
        exitwhen s >= wc3bp_SLOTS
        if wc3bp_items[b + s] != null then
            if s != d then
                set wc3bp_items[b + d] = wc3bp_items[b + s]
                set wc3bp_invul[b + d] = wc3bp_invul[b + s]
                set wc3bp_items[b + s] = null
            endif
            set d = d + 1
        endif
        set s = s + 1
    endloop
endfunction

// ---------------------------------------------------------------- Hero
function wc3bp_ValidHero takes unit u, integer pid returns boolean
    return u != null and GetUnitTypeId(u) != 0 and GetOwningPlayer(u) == Player(pid) and UnitInventorySize(u) > 0
endfunction

// Hero dung cho Balo: unit dang chon (cua minh, co tui do); neu dang chon cua hang / unit khac thi dung Hero chon gan nhat.
// Chi goi trong su kien dong bo (wc3mm_GetSel co the cap nhat wc3mm_sel).
function wc3bp_Hero takes integer pid returns unit
    if wc3bp_ValidHero(wc3mm_GetSel(pid), pid) then
        set wc3bp_lastHero[pid] = wc3mm_sel[pid]
    endif
    if wc3bp_ValidHero(wc3bp_lastHero[pid], pid) then
        return wc3bp_lastHero[pid]
    endif
    return null
endfunction

// so o chinh that (6, hoac it hon voi unit tui nho)
function wc3bp_PhysN takes unit u returns integer
    local integer n = UnitInventorySize(u)
    if n > 6 then
        return 6
    endif
    return n
endfunction

function wc3bp_HasExt takes unit u returns boolean
    return u != null and UnitInventorySize(u) == 6 + wc3mm_INV_EXT
endfunction

function wc3bp_FreePhys takes unit u returns integer
    local integer s = 0
    local integer n = wc3bp_PhysN(u)
    loop
        exitwhen s >= n
        if UnitItemInSlot(u, s) == null then
            return s
        endif
        set s = s + 1
    endloop
    return -1
endfunction

function wc3bp_FreeExt takes unit u returns integer
    if not wc3bp_HasExt(u) then
        return -1
    endif
    return wc3mm_InvFreeExt(u)
endfunction

function wc3bp_SlotOf takes unit u, item it returns integer
    local integer k = 0
    local integer n = UnitInventorySize(u)
    if u == null or it == null then
        return -1
    endif
    if n > 6 + wc3mm_INV_EXT then
        set n = 6 + wc3mm_INV_EXT
    endif
    loop
        exitwhen k >= n
        if UnitItemInSlot(u, k) == it then
            return k
        endif
        set k = k + 1
    endloop
    return -1
endfunction

function wc3bp_CanOverflow takes unit u, integer pid returns boolean
    return wc3bp_FreeExt(u) >= 0 or wc3bp_FreeSlot(pid) >= 0
endfunction

function wc3bp_SlotLabel takes integer s returns string
    if s >= 6 then
        return "P" + I2S(s - 5)
    endif
    return "C" + I2S(s + 1)
endfunction

// ---------------------------------------------------------------- thong bao
function wc3bp_Msg takes integer pid, string s returns nothing
    set wc3bp_status[pid] = s
    if wc3mm_bpOpen[pid] then
        if wc3mm_uiReady and wc3bp_statusTxt != null and GetLocalPlayer() == Player(pid) then
            call BlzFrameSetText(wc3bp_statusTxt, s)
        endif
    else
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 4.0, "|cffe8c46a[Balo]|r " + s)
    endif
endfunction

// ket thuc moi thao tac kho phu dang do dang cua wc3mm (dung item / ban / dang cam) truoc khi chuyen do
function wc3bp_Settle takes integer pid returns nothing
    if wc3mm_invPendHero[pid] != null then
        call wc3mm_InvPendFinish(pid)
    endif
    if wc3mm_invSellHero[pid] != null then
        call wc3mm_InvSellRestore(pid)
    endif
    if wc3mm_invCarry[pid] >= 0 then
        call wc3mm_InvClearCarry(pid)
    endif
endfunction

// ---------------------------------------------------------------- cat / lay
// Cat it vao o trong dau tien cua Balo. u != null: neu u dang cam it thi go ra truoc (UnitRemoveItem: o 0..5 la native;
// o 6..13 thi wc3_inv18.dll unstash -> go chi so / ability cua o phu, dat item hien ra canh Hero) roi moi an di.
function wc3bp_StoreFrom takes integer pid, unit u, item it returns boolean
    local integer s
    local integer i
    if pid < 0 or pid >= bj_MAX_PLAYERS or not wc3bp_ItemAlive(it) or IsItemPowerup(it) then
        return false
    endif
    set s = wc3bp_FreeSlot(pid)
    if s < 0 then
        return false
    endif
    if u != null and UnitHasItem(u, it) then
        call UnitRemoveItem(u, it)
    endif
    // trigger cua map co the da xoa / nhat lai item trong su kien DROP_ITEM
    if not wc3bp_ItemAlive(it) or IsItemOwned(it) then
        return false
    endif
    set i = pid * wc3bp_SLOTS + s
    set wc3bp_invul[i] = IsItemInvulnerable(it)
    call SetItemInvulnerable(it, true)
    call wc3bp_HideItem(it)
    set wc3bp_items[i] = it
    return true
endfunction

function wc3bp_StoreItem takes integer pid, item it returns boolean
    return wc3bp_StoreFrom(pid, wc3bp_lastHero[pid], it)
endfunction

// dua item o Balo (chi so mang i) ra canh Hero u, bo khoi Balo, tra lai co bat tu goc
function wc3bp_Unhide takes integer i, item it, unit u returns nothing
    set wc3bp_items[i] = null
    call SetItemInvulnerable(it, wc3bp_invul[i])
    call SetItemPosition(it, GetUnitX(u), GetUnitY(u))
    call SetItemVisible(it, true)
endfunction

// cat lai it vao dung o i (khi dua len Hero that bai)
function wc3bp_Rehide takes integer i, item it returns nothing
    if wc3bp_ItemAlive(it) and not IsItemOwned(it) then
        set wc3bp_invul[i] = IsItemInvulnerable(it)
        call SetItemInvulnerable(it, true)
        call wc3bp_HideItem(it)
        set wc3bp_items[i] = it
    endif
endfunction

// Lay o Balo bs ra Hero. dst: -1 = o chinh trong dau tien, -2 = o phu trong dau tien, -3 = tu dong (chinh roi phu),
// 0..13 = dung o do (phai dang trong). DLL: UnitAddItem lap o 0..5 truoc, day thi o 6..13; UnitDropItemSlot(u, it, 6..13) chuyen sang o phu.
function wc3bp_TakeTo takes integer pid, integer bs, integer dst returns boolean
    local unit u = wc3bp_Hero(pid)
    local item it = wc3bp_Get(pid, bs)
    local integer i = pid * wc3bp_SLOTS + bs
    local integer fp
    local integer fe
    local integer want = -1
    local integer at
    local string nm
    if it == null then
        set wc3bp_items[i] = null
        call wc3bp_Msg(pid, "Ô Balo này đang trống.")
        set u = null
        return false
    endif
    if u == null or GetWidgetLife(u) <= 0.405 then
        call wc3bp_Msg(pid, "|cffff7777Hãy chọn Hero (còn sống) của bạn trước.|r")
        set u = null
        set it = null
        return false
    endif
    call wc3bp_Settle(pid)
    set fp = wc3bp_FreePhys(u)
    set fe = wc3bp_FreeExt(u)
    if dst >= 0 then
        if UnitItemInSlot(u, dst) != null or (dst >= 6 and not wc3bp_HasExt(u)) or (dst < 6 and dst >= wc3bp_PhysN(u)) then
            call wc3bp_Msg(pid, "Ô " + wc3bp_SlotLabel(dst) + " không trống.")
            set u = null
            set it = null
            return false
        endif
        set want = dst
    elseif dst == -1 then
        if fp < 0 then
            call wc3bp_Msg(pid, "|cffff7777Kho chính đã đầy!|r")
            set u = null
            set it = null
            return false
        endif
    elseif dst == -2 then
        if fe < 0 then
            if wc3bp_HasExt(u) then
                call wc3bp_Msg(pid, "|cffff7777Kho phụ đã đầy!|r")
            else
                call wc3bp_Msg(pid, "|cffff7777Chưa có kho phụ (cần nạp wc3_inv18.dll).|r")
            endif
            set u = null
            set it = null
            return false
        endif
        set want = fe
    else
        if fp < 0 and fe < 0 then
            call wc3bp_Msg(pid, "|cffff7777Kho chính và kho phụ đều đã đầy!|r")
            set u = null
            set it = null
            return false
        endif
        if fp < 0 then
            set want = fe
        endif
    endif
    set nm = GetItemName(it)
    call wc3bp_Unhide(i, it, u)
    if not UnitAddItem(u, it) or not UnitHasItem(u, it) then
        if wc3bp_ItemAlive(it) and not IsItemOwned(it) then
            call wc3bp_Rehide(i, it)
            call wc3bp_Msg(pid, "|cffff7777Không đưa được " + nm + " lên Hero (map chặn nhặt item này).|r")
            set u = null
            set it = null
            return false
        endif
        // item da bi trigger cua map gop / xu ly khi nhat (khong mat)
        call wc3bp_Msg(pid, "Đã lấy " + nm + " ra Hero.")
        set u = null
        set it = null
        return true
    endif
    set at = wc3bp_SlotOf(u, it)
    if want >= 0 and at != want and UnitItemInSlot(u, want) == null then
        call UnitDropItemSlot(u, it, want)
        set at = wc3bp_SlotOf(u, it)
    endif
    if at >= 6 then
        call wc3bp_Msg(pid, "Đã lấy |cffffd700" + nm + "|r ra Kho phụ (" + wc3bp_SlotLabel(at) + ").")
    else
        call wc3bp_Msg(pid, "Đã lấy |cffffd700" + nm + "|r ra Kho chính (" + wc3bp_SlotLabel(at) + ").")
    endif
    set u = null
    set it = null
    return true
endfunction

function wc3bp_TakeToMain takes integer pid, integer bs returns boolean
    return wc3bp_TakeTo(pid, bs, -1)
endfunction

function wc3bp_TakeToExt takes integer pid, integer bs returns boolean
    return wc3bp_TakeTo(pid, bs, -2)
endfunction

function wc3bp_TakeAuto takes integer pid, integer bs returns boolean
    return wc3bp_TakeTo(pid, bs, -3)
endfunction

function wc3bp_DropItem takes integer pid, integer bs returns boolean
    local unit u = wc3bp_Hero(pid)
    local item it = wc3bp_Get(pid, bs)
    if it == null then
        call wc3bp_Msg(pid, "Ô Balo này đang trống.")
        set u = null
        return false
    endif
    if u == null then
        call wc3bp_Msg(pid, "|cffff7777Hãy chọn Hero của bạn trước.|r")
        set it = null
        return false
    endif
    call wc3bp_Unhide(pid * wc3bp_SLOTS + bs, it, u)
    call wc3bp_Msg(pid, "Đã thả " + GetItemName(it) + " xuống đất cạnh Hero.")
    set u = null
    set it = null
    return true
endfunction

// Cat item o Hero (o hs = 0..13) vao Balo; Balo day ma dang chon 1 o Balo -> doi cho 2 item
function wc3bp_StashHero takes integer pid, integer hs returns nothing
    local unit u = wc3bp_Hero(pid)
    local item h
    local item b
    local integer bs = wc3bp_sel[pid]
    local integer i
    local string nm
    if u == null or GetWidgetLife(u) <= 0.405 then
        call wc3bp_Msg(pid, "|cffff7777Hãy chọn Hero (còn sống) của bạn trước.|r")
        set u = null
        return
    endif
    call wc3bp_Settle(pid)
    set h = UnitItemInSlot(u, hs)
    if h == null then
        // o Hero trong + dang chon o Balo -> lay dung vao o nay
        if bs >= 0 and wc3bp_Get(pid, bs) != null then
            if wc3bp_TakeTo(pid, bs, hs) then
                set wc3bp_sel[pid] = -1
            endif
        else
            call wc3bp_Msg(pid, "Ô " + wc3bp_SlotLabel(hs) + " trống. Chọn 1 ô Balo rồi bấm ô này để lấy đồ vào đúng chỗ.")
        endif
        set u = null
        return
    endif
    set nm = GetItemName(h)
    if not BlzGetItemBooleanField(h, ITEM_BF_CAN_BE_DROPPED) then
        call wc3bp_Msg(pid, "|cffff7777" + nm + " là đồ không thể bỏ ra (map khóa), không cất vào Balo.|r")
        set u = null
        set h = null
        return
    endif
    if wc3bp_FreeSlot(pid) >= 0 then
        if wc3bp_StoreFrom(pid, u, h) then
            call wc3bp_Msg(pid, "Đã cất |cffffd700" + nm + "|r (" + wc3bp_SlotLabel(hs) + ") vào Balo (" + I2S(wc3bp_Count(pid)) + "/90).")
        else
            call wc3bp_Msg(pid, "|cffff7777Không cất được " + nm + ".|r")
        endif
    elseif bs >= 0 and wc3bp_Get(pid, bs) != null then
        // Balo day: doi item Hero o hs <-> item Balo o bs
        set b = wc3bp_Get(pid, bs)
        set i = pid * wc3bp_SLOTS + bs
        call UnitRemoveItem(u, h)
        if UnitHasItem(u, h) then
            call wc3bp_Msg(pid, "|cffff7777Không gỡ được " + nm + " khỏi Hero.|r")
        else
            call wc3bp_Unhide(i, b, u)
            if UnitAddItem(u, b) and UnitHasItem(u, b) then
                if wc3bp_SlotOf(u, b) != hs and UnitItemInSlot(u, hs) == null then
                    call UnitDropItemSlot(u, b, hs)
                endif
            elseif wc3bp_ItemAlive(b) and not IsItemOwned(b) then
                // khong dua len duoc: tra ca 2 ve cho cu
                call wc3bp_Rehide(i, b)
                call UnitAddItem(u, h)
                if wc3bp_SlotOf(u, h) != hs and UnitItemInSlot(u, hs) == null then
                    call UnitDropItemSlot(u, h, hs)
                endif
                call wc3bp_Msg(pid, "|cffff7777Không đổi chỗ được (map chặn nhặt item).|r")
                set u = null
                set h = null
                set b = null
                return
            endif
            if wc3bp_ItemAlive(h) and not IsItemOwned(h) then
                set wc3bp_invul[i] = IsItemInvulnerable(h)
                call SetItemInvulnerable(h, true)
                call wc3bp_HideItem(h)
                set wc3bp_items[i] = h
            endif
            set wc3bp_sel[pid] = -1
            call wc3bp_Msg(pid, "Đã đổi chỗ " + nm + " (" + wc3bp_SlotLabel(hs) + ") với " + GetItemName(b) + " trong Balo.")
        endif
    else
        call wc3bp_Msg(pid, "|cffff7777Balo đã đầy (90/90)!|r Chọn 1 ô Balo rồi bấm ô Hero để đổi chỗ.")
    endif
    set u = null
    set h = null
    set b = null
endfunction

// ---------------------------------------------------------------- ve UI (chi doc du lieu, chi doi frame cua nguoi choi tai cho)
function wc3bp_SetSlot takes integer k, item it returns nothing
    if it == null then
        call BlzFrameSetVisible(wc3bp_sIcon[k], false)
        call BlzFrameSetText(wc3bp_sChg[k], "")
    else
        call BlzFrameSetTexture(wc3bp_sIcon[k], wc3mm_InvItemIcon(it), 0, true)
        call BlzFrameSetVisible(wc3bp_sIcon[k], true)
        if GetItemCharges(it) > 0 then
            call BlzFrameSetText(wc3bp_sChg[k], I2S(GetItemCharges(it)))
        else
            call BlzFrameSetText(wc3bp_sChg[k], "")
        endif
    endif
endfunction

// v8.22: gia ban (vang) cua item theo dung engine (wc3_inv18.dll 7810: goldcost x PawnItemRate cua map x charge).
// Chi doc, goi trong khoi GetLocalPlayer: cache theo handle + so charge. Khong co DLL -> gia ban that da nhan tu lan ban
// truoc (cung loai + cung so charge) neu co, khong thi -1 (khong hien).
function wc3bp_Price takes item it returns integer
    local integer h = GetHandleId(it)
    local integer c = GetItemCharges(it)
    local integer t = GetItemTypeId(it)
    local integer v
    if wc3bp_ph == null or it == null or t == 0 then
        return -1
    endif
    if HaveSavedInteger(wc3bp_ph, h, 0) and LoadInteger(wc3bp_ph, h, 1) == c and LoadInteger(wc3bp_ph, h, 2) == t then
        return LoadInteger(wc3bp_ph, h, 0)
    endif
    call UnitDropItemSlot(null, it, 7810)
    set v = UnitInventorySize(null)
    if v >= 0x40000000 then
        set v = v - 0x40000000
        call SaveInteger(wc3bp_ph, h, 0, v)
        call SaveInteger(wc3bp_ph, h, 1, c)
        call SaveInteger(wc3bp_ph, h, 2, t)
        return v
    endif
    if HaveSavedInteger(wc3bp_ph, t, c) then
        return LoadInteger(wc3bp_ph, t, c)
    endif
    return -1
endfunction

// ---------------------------------------------------------------- v8.29 sap xep A-Z
function wc3bp_SrtB takes string s, integer v returns nothing
    local integer h = StringHash(s)
    if HaveSavedInteger(wc3bp_srtH, 0, h) and LoadInteger(wc3bp_srtH, 0, h) != v then
        set wc3bp_srtColl = wc3bp_srtColl + 1
    endif
    call SaveInteger(wc3bp_srtH, 0, h, v)
endfunction

// Bang ky tu: (0, StringHash(1 byte)) -> byte (ASCII cach / so / chu; byte tiep theo UTF-8 0x80..0xBF);
// (1, ma ASCII) -> thu tu; (2, StringHash(chu co dau 2 / 3 byte)) -> thu tu (StringHash khong phan biet hoa / thuong).
// 1.31: SubString cua 1 byte dau UTF-8 dung rieng bi hong (moi byte dau cho cung 1 hash) -> doc ca ky tu 2 / 3 byte.
function wc3bp_SrtInit takes nothing returns nothing
    local string s = " 0123456789abcdefghijklmnopqrstuvwxyz"
    local integer i = 0
    local integer v
    if wc3bp_srtH != null then
        set s = null
        return
    endif
    set wc3bp_srtH = InitHashtable()
    loop
        exitwhen i >= 37
        if i == 0 then
            set v = 32
        elseif i <= 10 then
            set v = 47 + i
        else
            set v = 86 + i
        endif
        call wc3bp_SrtB(SubString(s, i, i + 1), v)
        set i = i + 1
    endloop
    set s = "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖ×ØÙÚÛÜÝÞßàáâãäåæçèéêëìíîïðñòóôõö÷øùúûüýþÿ"
    set wc3bp_srtByteMode = StringLength(s) == 128
    set i = 0
    loop
        exitwhen i >= 64 or not wc3bp_srtByteMode
        call wc3bp_SrtB(SubString(s, 2 * i + 1, 2 * i + 2), 128 + i)
        set i = i + 1
    endloop
    call SaveInteger(wc3bp_srtH, 1, 32, 1)
    call SaveInteger(wc3bp_srtH, 1, 48, 10)
    call SaveInteger(wc3bp_srtH, 1, 49, 11)
    call SaveInteger(wc3bp_srtH, 1, 50, 12)
    call SaveInteger(wc3bp_srtH, 1, 51, 13)
    call SaveInteger(wc3bp_srtH, 1, 52, 14)
    call SaveInteger(wc3bp_srtH, 1, 53, 15)
    call SaveInteger(wc3bp_srtH, 1, 54, 16)
    call SaveInteger(wc3bp_srtH, 1, 55, 17)
    call SaveInteger(wc3bp_srtH, 1, 56, 18)
    call SaveInteger(wc3bp_srtH, 1, 57, 19)
    call SaveInteger(wc3bp_srtH, 1, 97, 100)
    call SaveInteger(wc3bp_srtH, 1, 98, 104)
    call SaveInteger(wc3bp_srtH, 1, 99, 108)
    call SaveInteger(wc3bp_srtH, 1, 100, 112)
    call SaveInteger(wc3bp_srtH, 1, 101, 116)
    call SaveInteger(wc3bp_srtH, 1, 102, 120)
    call SaveInteger(wc3bp_srtH, 1, 103, 124)
    call SaveInteger(wc3bp_srtH, 1, 104, 128)
    call SaveInteger(wc3bp_srtH, 1, 105, 132)
    call SaveInteger(wc3bp_srtH, 1, 106, 136)
    call SaveInteger(wc3bp_srtH, 1, 107, 140)
    call SaveInteger(wc3bp_srtH, 1, 108, 144)
    call SaveInteger(wc3bp_srtH, 1, 109, 148)
    call SaveInteger(wc3bp_srtH, 1, 110, 152)
    call SaveInteger(wc3bp_srtH, 1, 111, 156)
    call SaveInteger(wc3bp_srtH, 1, 112, 160)
    call SaveInteger(wc3bp_srtH, 1, 113, 164)
    call SaveInteger(wc3bp_srtH, 1, 114, 168)
    call SaveInteger(wc3bp_srtH, 1, 115, 172)
    call SaveInteger(wc3bp_srtH, 1, 116, 176)
    call SaveInteger(wc3bp_srtH, 1, 117, 180)
    call SaveInteger(wc3bp_srtH, 1, 118, 184)
    call SaveInteger(wc3bp_srtH, 1, 119, 188)
    call SaveInteger(wc3bp_srtH, 1, 120, 192)
    call SaveInteger(wc3bp_srtH, 1, 121, 196)
    call SaveInteger(wc3bp_srtH, 1, 122, 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("À"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Á"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Â"), 102)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ã"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ä"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Å"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ç"), 108)
    call SaveInteger(wc3bp_srtH, 2, StringHash("È"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("É"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ê"), 117)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ë"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ì"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Í"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Î"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ï"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ñ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ò"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ó"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ô"), 157)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Õ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ö"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ù"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ú"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Û"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ü"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ý"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("à"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("á"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("â"), 102)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ã"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ä"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("å"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ç"), 108)
    call SaveInteger(wc3bp_srtH, 2, StringHash("è"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("é"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ê"), 117)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ë"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ì"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("í"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("î"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ï"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ñ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ò"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ó"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ô"), 157)
    call SaveInteger(wc3bp_srtH, 2, StringHash("õ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ö"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ù"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ú"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("û"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ü"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ý"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ÿ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ā"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ā"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ă"), 101)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ă"), 101)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ą"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ą"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ć"), 108)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ć"), 108)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ĉ"), 108)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ĉ"), 108)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ċ"), 108)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ċ"), 108)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Č"), 108)
    call SaveInteger(wc3bp_srtH, 2, StringHash("č"), 108)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ď"), 112)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ď"), 112)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Đ"), 113)
    call SaveInteger(wc3bp_srtH, 2, StringHash("đ"), 113)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ē"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ē"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ĕ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ĕ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ė"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ė"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ę"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ę"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ě"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ě"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ĝ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ĝ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ğ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ğ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ġ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ġ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ģ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ģ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ĥ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ĥ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ĩ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ĩ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ī"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ī"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ĭ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ĭ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Į"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("į"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("İ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ĵ"), 136)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ĵ"), 136)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ķ"), 140)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ķ"), 140)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ĺ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ĺ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ļ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ļ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ľ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ľ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ń"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ń"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ņ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ņ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ň"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ň"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ō"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ō"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ŏ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ŏ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ő"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ő"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ŕ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ŕ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ŗ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ŗ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ř"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ř"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ś"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ś"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ŝ"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ŝ"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ş"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ş"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Š"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("š"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ţ"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ţ"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ť"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ť"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ũ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ũ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ū"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ū"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ŭ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ŭ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ů"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ů"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ű"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ű"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ų"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ų"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ŵ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ŵ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ŷ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ŷ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ÿ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ź"), 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ź"), 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ż"), 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ż"), 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ž"), 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ž"), 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ơ"), 158)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ơ"), 158)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ư"), 181)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ư"), 181)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǎ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǎ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǐ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǐ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǒ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǒ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǔ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǔ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǖ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǖ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǘ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǘ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǚ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǚ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǜ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǜ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǟ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǟ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǡ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǡ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǧ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǧ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǩ"), 140)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǩ"), 140)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǫ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǫ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǭ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǭ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǰ"), 136)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǵ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǵ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǹ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǹ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ǻ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ǻ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȁ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȁ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȃ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȃ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȅ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȅ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȇ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȇ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȉ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȉ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȋ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȋ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȍ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȍ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȏ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȏ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȑ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȑ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȓ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȓ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȕ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȕ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȗ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȗ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ș"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ș"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ț"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ț"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȟ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȟ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȧ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȧ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȩ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȩ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȫ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȫ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȭ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȭ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȯ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȯ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȱ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȱ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ȳ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ȳ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḁ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḁ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḃ"), 104)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḃ"), 104)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḅ"), 104)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḅ"), 104)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḇ"), 104)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḇ"), 104)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḉ"), 108)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḉ"), 108)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḋ"), 112)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḋ"), 112)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḍ"), 112)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḍ"), 112)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḏ"), 112)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḏ"), 112)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḑ"), 112)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḑ"), 112)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḓ"), 112)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḓ"), 112)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḕ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḕ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḗ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḗ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḙ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḙ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḛ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḛ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḝ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḝ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḟ"), 120)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḟ"), 120)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḡ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḡ"), 124)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḣ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḣ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḥ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḥ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḧ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḧ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḩ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḩ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḫ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḫ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḭ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḭ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḯ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḯ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḱ"), 140)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḱ"), 140)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḳ"), 140)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḳ"), 140)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḵ"), 140)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḵ"), 140)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḷ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḷ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḹ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḹ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḻ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḻ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḽ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḽ"), 144)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ḿ"), 148)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ḿ"), 148)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṁ"), 148)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṁ"), 148)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṃ"), 148)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṃ"), 148)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṅ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṅ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṇ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṇ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṉ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṉ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṋ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṋ"), 152)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṍ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṍ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṏ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṏ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṑ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṑ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṓ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṓ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṕ"), 160)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṕ"), 160)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṗ"), 160)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṗ"), 160)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṙ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṙ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṛ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṛ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṝ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṝ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṟ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṟ"), 168)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṡ"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṡ"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṣ"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṣ"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṥ"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṥ"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṧ"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṧ"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṩ"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṩ"), 172)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṫ"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṫ"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṭ"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṭ"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṯ"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṯ"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṱ"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṱ"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṳ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṳ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṵ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṵ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṷ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṷ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṹ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṹ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṻ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṻ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṽ"), 184)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṽ"), 184)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ṿ"), 184)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ṿ"), 184)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẁ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẁ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẃ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẃ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẅ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẅ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẇ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẇ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẉ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẉ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẋ"), 192)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẋ"), 192)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẍ"), 192)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẍ"), 192)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẏ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẏ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẑ"), 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẑ"), 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẓ"), 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẓ"), 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẕ"), 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẕ"), 200)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẖ"), 128)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẗ"), 176)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẘ"), 188)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẙ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ạ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ạ"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ả"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ả"), 100)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ấ"), 102)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ấ"), 102)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ầ"), 102)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ầ"), 102)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẩ"), 102)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẩ"), 102)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẫ"), 102)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẫ"), 102)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ậ"), 102)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ậ"), 102)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ắ"), 101)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ắ"), 101)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ằ"), 101)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ằ"), 101)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẳ"), 101)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẳ"), 101)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẵ"), 101)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẵ"), 101)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ặ"), 101)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ặ"), 101)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẹ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẹ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẻ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẻ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ẽ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ẽ"), 116)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ế"), 117)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ế"), 117)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ề"), 117)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ề"), 117)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ể"), 117)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ể"), 117)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ễ"), 117)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ễ"), 117)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ệ"), 117)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ệ"), 117)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ỉ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ỉ"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ị"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ị"), 132)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ọ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ọ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ỏ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ỏ"), 156)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ố"), 157)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ố"), 157)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ồ"), 157)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ồ"), 157)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ổ"), 157)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ổ"), 157)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ỗ"), 157)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ỗ"), 157)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ộ"), 157)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ộ"), 157)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ớ"), 158)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ớ"), 158)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ờ"), 158)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ờ"), 158)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ở"), 158)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ở"), 158)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ỡ"), 158)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ỡ"), 158)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ợ"), 158)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ợ"), 158)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ụ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ụ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ủ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ủ"), 180)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ứ"), 181)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ứ"), 181)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ừ"), 181)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ừ"), 181)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ử"), 181)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ử"), 181)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ữ"), 181)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ữ"), 181)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ự"), 181)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ự"), 181)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ỳ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ỳ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ỵ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ỵ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ỷ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ỷ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("Ỹ"), 196)
    call SaveInteger(wc3bp_srtH, 2, StringHash("ỹ"), 196)
    set s = null
endfunction

function wc3bp_SrtByte takes string s, integer i returns integer
    local integer h = StringHash(SubString(s, i, i + 1))
    if HaveSavedInteger(wc3bp_srtH, 0, h) then
        return LoadInteger(wc3bp_srtH, 0, h)
    endif
    return -1
endfunction

// khoa ten item t: toi da 16 ky tu co nghia, 2 ky tu / so nguyen (15 bit moi ky tu) -> wc3bp_srtK[t * 8 .. t * 8 + 7]
// thu tu: cach 1, so 10..19, chu 100 + 4 x chu cai + bien the (a < ă < â, d < đ, e < ê, o < ô < ơ, u < ư; bo dau thanh),
// ky tu 2 byte khac 600.., ky tu 3 byte (chu Han...) 1000 + 12 bit thap cua ma; ky hieu ASCII bo qua
function wc3bp_SrtKey takes integer t, string s returns nothing
    local integer n = StringLength(s)
    local integer i = 0
    local integer j
    local integer k = 0
    local integer w = 0
    local integer b
    local integer h
    local integer o
    local string c
    loop
        exitwhen w >= wc3bp_SRT_W
        set wc3bp_srtK[t * wc3bp_SRT_W + w] = 0
        set w = w + 1
    endloop
    loop
        exitwhen i >= n or k >= 2 * wc3bp_SRT_W
        set c = SubString(s, i, i + 1)
        set o = -1
        if c == "|" then
            set c = StringCase(SubString(s, i + 1, i + 2), false)
            if c == "c" then
                set i = i + 10
            elseif c == "r" or c == "n" then
                set i = i + 2
            else
                set i = i + 1
            endif
        else
            set b = wc3bp_SrtByte(s, i)
            if b >= 0 and b < 128 then
                set o = LoadInteger(wc3bp_srtH, 1, b)
                set i = i + 1
            elseif b >= 128 then
                set i = i + 1
            else
                // byte dau UTF-8 (hoac ky hieu ASCII): do dai = 1 + so byte tiep theo
                set j = i + 1
                loop
                    exitwhen j >= n or j >= i + 4 or wc3bp_SrtByte(s, j) < 128
                    set j = j + 1
                endloop
                set h = StringHash(SubString(s, i, j))
                if HaveSavedInteger(wc3bp_srtH, 2, h) then
                    set o = LoadInteger(wc3bp_srtH, 2, h)
                elseif j - i == 2 then
                    set o = 600 + wc3bp_SrtByte(s, i + 1) - 128
                elseif j - i == 3 then
                    set o = 1000 + (wc3bp_SrtByte(s, i + 1) - 128) * 64 + wc3bp_SrtByte(s, i + 2) - 128
                elseif j - i == 4 then
                    set o = 5200
                endif
                set i = j
            endif
        endif
        if o > 0 then
            set w = t * wc3bp_SRT_W + k / 2
            if ModuloInteger(k, 2) == 0 then
                set wc3bp_srtK[w] = o * 32768
            else
                set wc3bp_srtK[w] = wc3bp_srtK[w] + o
            endif
            set k = k + 1
        endif
    endloop
    set c = null
endfunction

// ExecuteFunc (luong rieng, ngan sach lenh JASS rieng): khoa cho item wc3bp_srtFrom .. wc3bp_srtTo - 1
function wc3bp_SrtKeys takes nothing returns nothing
    local integer t = wc3bp_srtFrom
    loop
        exitwhen t >= wc3bp_srtTo
        call wc3bp_SrtKey(t, GetItemName(wc3bp_srtI[t]))
        set t = t + 1
    endloop
endfunction

function wc3bp_SrtLess takes integer a, integer b returns boolean
    local integer w = 0
    local integer ka
    local integer kb
    if wc3bp_srtG[a] != wc3bp_srtG[b] then
        return wc3bp_srtG[a] < wc3bp_srtG[b]
    endif
    loop
        exitwhen w >= wc3bp_SRT_W
        set ka = wc3bp_srtK[a * wc3bp_SRT_W + w]
        set kb = wc3bp_srtK[b * wc3bp_SRT_W + w]
        if ka != kb then
            return ka < kb
        endif
        set w = w + 1
    endloop
    if wc3bp_srtT[a] != wc3bp_srtT[b] then
        return wc3bp_srtT[a] < wc3bp_srtT[b]
    endif
    return a < b
endfunction

// ExecuteFunc: sap xep chen (on dinh) tren wc3bp_srtO[0 .. wc3bp_srtN - 1]
// v8.32 (review #3): moi lan chi chen cac phan tu wc3bp_srtFrom .. wc3bp_srtTo - 1 (1 doan / 1 luong); xong doan -> wc3bp_srtDone = wc3bp_srtTo
function wc3bp_SrtRun takes nothing returns nothing
    local integer i = wc3bp_srtFrom
    local integer j
    local integer v
    if i < 1 then
        set i = 1
    endif
    loop
        exitwhen i >= wc3bp_srtTo
        set v = wc3bp_srtO[i]
        set j = i - 1
        loop
            exitwhen j < 0
            exitwhen not wc3bp_SrtLess(v, wc3bp_srtO[j])
            set wc3bp_srtO[j + 1] = wc3bp_srtO[j]
            set j = j - 1
        endloop
        set wc3bp_srtO[j + 1] = v
        set i = i + 1
    endloop
    set wc3bp_srtDone = wc3bp_srtTo
endfunction

// Sap xep ca 90 o: do ban duoc (IsItemPawnable) truoc, roi theo ten A-Z (bo ma mau), cung loai canh nhau. Giu wc3bp_invul + dau Huy do.
function wc3bp_SortAll takes integer pid returns nothing
    local integer b = pid * wc3bp_SLOTS
    local integer s = 0
    local integer n = 0
    local integer t
    local item it
    local boolean ok = true
    call wc3bp_Sweep(pid)
    if wc3bp_srtH == null then
        call ExecuteFunc("wc3bp_SrtInit")
    endif
    loop
        exitwhen s >= wc3bp_SLOTS
        set it = wc3bp_items[b + s]
        if it != null then
            set wc3bp_srtI[n] = it
            set wc3bp_srtV[n] = wc3bp_invul[b + s]
            set wc3bp_srtM[n] = wc3bp_delIt[b + s] == it
            if IsItemPawnable(it) then
                set wc3bp_srtG[n] = 0
            else
                set wc3bp_srtG[n] = 1
            endif
            set wc3bp_srtT[n] = GetItemTypeId(it)
            set wc3bp_srtO[n] = n
            set n = n + 1
        endif
        set s = s + 1
    endloop
    set wc3bp_srtN = n
    set wc3bp_srtFrom = 0
    loop
        exitwhen wc3bp_srtFrom >= n
        set wc3bp_srtTo = wc3bp_srtFrom + 30
        if wc3bp_srtTo > n then
            set wc3bp_srtTo = n
        endif
        call ExecuteFunc("wc3bp_SrtKeys")
        set wc3bp_srtFrom = wc3bp_srtTo
    endloop
    // v8.32 (review #3): sap xep chi so theo doan 10 mon (moi doan 1 luong ExecuteFunc). Chi ghi lai wc3bp_items khi moi doan
    // da xong va wc3bp_srtO dung la hoan vi -> luong bi ngat giua chung (gioi han thao tac) khong lam mat / nhan doi mon.
    set wc3bp_srtFrom = 0
    loop
        exitwhen wc3bp_srtFrom >= n or not ok
        set wc3bp_srtTo = wc3bp_srtFrom + 10
        if wc3bp_srtTo > n then
            set wc3bp_srtTo = n
        endif
        set wc3bp_srtDone = -1
        call ExecuteFunc("wc3bp_SrtRun")
        set ok = wc3bp_srtDone == wc3bp_srtTo
        set wc3bp_srtFrom = wc3bp_srtTo
    endloop
    if ok then
        set s = 0
        set t = 0
        loop
            exitwhen s >= n or not ok
            set ok = wc3bp_srtO[s] >= 0 and wc3bp_srtO[s] < n
            set t = t + wc3bp_srtO[s] - s
            set s = s + 1
        endloop
        set ok = ok and t == 0
    endif
    if not ok then
        set s = 0
        loop
            exitwhen s >= n
            set wc3bp_srtI[s] = null
            set s = s + 1
        endloop
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Balo]|r |cffff7777Sắp xếp thất bại, Balo giữ nguyên thứ tự cũ.|r")
        set it = null
        return
    endif
    set s = 0
    loop
        exitwhen s >= wc3bp_SLOTS
        if s < n then
            set t = wc3bp_srtO[s]
            set wc3bp_items[b + s] = wc3bp_srtI[t]
            set wc3bp_invul[b + s] = wc3bp_srtV[t]
            if wc3bp_srtM[t] then
                set wc3bp_delIt[b + s] = wc3bp_srtI[t]
            else
                set wc3bp_delIt[b + s] = null
            endif
        else
            set wc3bp_items[b + s] = null
            set wc3bp_invul[b + s] = false
            set wc3bp_delIt[b + s] = null
        endif
        set s = s + 1
    endloop
    set s = 0
    loop
        exitwhen s >= n
        set wc3bp_srtI[s] = null
        set s = s + 1
    endloop
    set it = null
endfunction

// ---------------------------------------------------------------- v8.29 Huy do (che do BAT: danh dau nhieu o Balo, ca 3 trang)
// dau hop le khi wc3bp_delIt[o] == item dang o o do (item roi Balo / doi cho -> dau tu mat)
function wc3bp_DelMarked takes integer pid, integer s returns boolean
    local item it = wc3bp_delIt[pid * wc3bp_SLOTS + s]
    local boolean ok = it != null and it == wc3bp_Get(pid, s)
    set it = null
    return ok
endfunction

// so mon dang danh dau (ham thuan, dung khi ve)
function wc3bp_DelCount takes integer pid returns integer
    local integer s = 0
    local integer c = 0
    loop
        exitwhen s >= wc3bp_SLOTS
        if wc3bp_delIt[pid * wc3bp_SLOTS + s] != null and wc3bp_DelMarked(pid, s) then
            set c = c + 1
        endif
        set s = s + 1
    endloop
    return c
endfunction

function wc3bp_DelClear takes integer pid returns nothing
    local integer s = 0
    loop
        exitwhen s >= wc3bp_SLOTS
        set wc3bp_delIt[pid * wc3bp_SLOTS + s] = null
        set s = s + 1
    endloop
endfunction

// bo dau cua item da roi Balo (dong bo)
function wc3bp_DelSweep takes integer pid returns nothing
    local integer s = 0
    loop
        exitwhen s >= wc3bp_SLOTS
        if wc3bp_delIt[pid * wc3bp_SLOTS + s] != null and not wc3bp_DelMarked(pid, s) then
            set wc3bp_delIt[pid * wc3bp_SLOTS + s] = null
        endif
        set s = s + 1
    endloop
endfunction

function wc3bp_DelConfirm takes integer pid returns nothing
    local integer s = 0
    local integer c = 0
    local integer b = pid * wc3bp_SLOTS
    local item it
    if not wc3bp_delOn[pid] then
        call wc3bp_Msg(pid, "Bật |cffff5050Hủy đồ|r trước, bấm các ô Balo cần hủy rồi bấm Xác nhận hủy.")
        return
    endif
    loop
        exitwhen s >= wc3bp_SLOTS
        if wc3bp_delIt[b + s] != null then
            if wc3bp_DelMarked(pid, s) then
                set it = wc3bp_items[b + s]
                set wc3bp_items[b + s] = null
                set wc3bp_invul[b + s] = false
                call RemoveItem(it)
                set c = c + 1
            endif
            set wc3bp_delIt[b + s] = null
        endif
        set s = s + 1
    endloop
    set wc3bp_sel[pid] = -1
    if c == 0 then
        call wc3bp_Msg(pid, "Chưa đánh dấu món nào. Bấm các ô Balo cần hủy (ô có dấu |cffff2020X|r đỏ) rồi bấm Xác nhận hủy.")
    else
        call wc3bp_Msg(pid, "|cffff5050Đã hủy vĩnh viễn " + I2S(c) + " món|r khỏi Balo (" + I2S(wc3bp_Count(pid)) + "/90).")
    endif
    set it = null
endfunction

function wc3bp_Render takes integer pid returns nothing
    local unit u
    local item it
    local item d = null
    local integer k = 0
    local integer pg
    local integer hv
    local string body
    local string info = ""
    local integer pr
    if not wc3mm_uiReady then
        return
    endif
    if wc3bp_panel == null or not wc3mm_bpOpen[pid] then
        return
    endif
    if GetLocalPlayer() == Player(pid) then
        set pg = wc3bp_page[pid]
        set u = wc3bp_lastHero[pid]
        if not wc3bp_ValidHero(u, pid) then
            set u = null
        endif
        call BlzFrameSetText(wc3bp_title, "Balo |cffb8a27a(-balo)|r  |cffffffff" + I2S(wc3bp_Count(pid)) + "/90|r")
        loop
            exitwhen k >= wc3bp_PAGES
            if k == pg then
                call BlzFrameSetText(wc3bp_pageBtn[k], "|cffffd700Trang " + I2S(k + 1) + "|r")
            else
                call BlzFrameSetText(wc3bp_pageBtn[k], "Trang " + I2S(k + 1))
            endif
            set k = k + 1
        endloop
        // luoi 30 o cua trang dang xem
        set k = 0
        loop
            exitwhen k >= wc3bp_PER_PAGE
            call wc3bp_SetSlot(k, wc3bp_Get(pid, pg * wc3bp_PER_PAGE + k))
            call BlzFrameSetVisible(wc3bp_sSel[k], wc3bp_sel[pid] == pg * wc3bp_PER_PAGE + k and not wc3bp_delOn[pid])
            if wc3bp_sDel[k] != null then
                call BlzFrameSetVisible(wc3bp_sDel[k], wc3bp_delOn[pid] and wc3bp_DelMarked(pid, pg * wc3bp_PER_PAGE + k))
                call BlzFrameSetVisible(wc3bp_sDelX[k], wc3bp_delOn[pid] and wc3bp_DelMarked(pid, pg * wc3bp_PER_PAGE + k))
            endif
            set k = k + 1
        endloop
        // 14 o Hero: 100..105 = C1..C6, 106..113 = P1..P8
        set k = 0
        loop
            exitwhen k >= 6 + wc3mm_INV_EXT
            set it = null
            if u != null and ((k < 6 and k < wc3bp_PhysN(u)) or (k >= 6 and wc3bp_HasExt(u))) then
                set it = UnitItemInSlot(u, k)
            endif
            call wc3bp_SetSlot(100 + k, it)
            set k = k + 1
        endloop
        if u == null then
            call BlzFrameSetText(wc3bp_heroTxt, "|cffff7777Chưa có Hero:|r chọn Hero của bạn (có túi đồ) để chuyển đồ.")
        elseif wc3bp_HasExt(u) then
            call BlzFrameSetText(wc3bp_heroTxt, "Hero: |cffffd700" + GetUnitName(u) + "|r   |cffb8a27aBấm ô C / P = cất vào Balo|r")
        else
            call BlzFrameSetText(wc3bp_heroTxt, "Hero: |cffffd700" + GetUnitName(u) + "|r   |cffb8a27a(chưa có 8 ô phụ - cần wc3_inv18.dll)|r")
        endif
        // chi tiet: o dang re chuot, khong thi o dang chon
        set hv = wc3bp_hov[pid]
        if hv >= 0 and hv < wc3bp_PER_PAGE then
            set d = wc3bp_Get(pid, pg * wc3bp_PER_PAGE + hv)
            set info = "Balo · Trang " + I2S(pg + 1) + " · Ô " + I2S(hv + 1)
        elseif hv >= 100 and u != null then
            set d = UnitItemInSlot(u, hv - 100)
            set info = "Hero · " + wc3bp_SlotLabel(hv - 100)
        endif
        if d == null and wc3bp_sel[pid] >= 0 then
            set d = wc3bp_Get(pid, wc3bp_sel[pid])
            set info = "Đang chọn · Trang " + I2S(wc3bp_sel[pid] / wc3bp_PER_PAGE + 1) + " · Ô " + I2S(wc3bp_sel[pid] - (wc3bp_sel[pid] / wc3bp_PER_PAGE) * wc3bp_PER_PAGE + 1)
        endif
        if d == null then
            call BlzFrameSetVisible(wc3bp_selIcon, false)
            call BlzFrameSetText(wc3bp_selName, "|cffb8a27aChưa chọn item|r")
            call BlzFrameSetText(wc3bp_selInfo, "")
            call BlzFrameSetText(wc3bp_body, "Bấm 1 ô Balo để chọn, rồi dùng 3 nút bên dưới. Bấm lại lần 2 vào ô đang chọn = lấy nhanh ra Kho chính (Kho chính đầy thì Kho phụ).")
        else
            call BlzFrameSetTexture(wc3bp_selIcon, wc3mm_InvItemIcon(d), 0, true)
            call BlzFrameSetVisible(wc3bp_selIcon, true)
            call BlzFrameSetText(wc3bp_selName, "|cffffd700" + GetItemName(d) + "|r")
            if GetItemCharges(d) > 0 then
                set info = info + " · Số lượng " + I2S(GetItemCharges(d))
            endif
            call BlzFrameSetText(wc3bp_selInfo, "|cffb8a27a" + info + "|r")
            set body = BlzGetItemExtendedTooltip(d)
            if body == null or body == "" then
                set body = BlzGetAbilityExtendedTooltip(GetItemTypeId(d), 0)
            endif
            if body == null then
                set body = ""
            endif
            // v8.32: chua cho dong "Gia ban" (~45 byte): tong < wc3mm_STR_SAFE
            set body = wc3mm_Fit(body, 60)
            if IsItemPawnable(d) then
                set pr = wc3bp_Price(d)
                if pr > 0 then
                    set body = "|cffffd700Giá bán: " + I2S(pr) + " vàng|r|n" + body
                endif
            endif
            call BlzFrameSetText(wc3bp_body, body)
        endif
        // v8.29: Huy do BAT/TAT + so mon da danh dau
        set k = wc3bp_DelCount(pid)
        if wc3bp_delOn[pid] then
            call BlzFrameSetText(wc3bp_delBtn, "|cffff5050Hủy đồ: BẬT|r")
            call BlzFrameSetText(wc3bp_delOkBtn, "|cffff5050Xác nhận hủy (" + I2S(k) + ")|r")
        else
            call BlzFrameSetText(wc3bp_delBtn, "Hủy đồ: TẮT")
            call BlzFrameSetText(wc3bp_delOkBtn, "|cff808080Xác nhận hủy|r")
        endif
        if wc3bp_delOn[pid] then
            call BlzFrameSetText(wc3bp_sellBtn, "Bán đồ: TẮT")
            call BlzFrameSetText(wc3bp_hint, "|cffff7777Hủy đồ BẬT:|r bấm ô Balo (cả 3 trang) để đánh dấu / bỏ dấu.|n|cffffd700Đã chọn " + I2S(k) + " món.|r|nBấm |cffff5050Xác nhận hủy|r = xóa vĩnh viễn.")
        elseif wc3bp_sellOn[pid] then
            call BlzFrameSetText(wc3bp_sellBtn, "|cffff5050Bán đồ: BẬT|r")
            call BlzFrameSetText(wc3bp_hint, "|cffff7777Bán đồ BẬT:|r bấm ô Balo / C / P = bán ngay cho Shop (giá của map).|nĐồ không bán được: giữ lại.|nBấm nút lần nữa = TẮT.")
        else
            call BlzFrameSetText(wc3bp_sellBtn, "Bán đồ: TẮT")
            call BlzFrameSetText(wc3bp_hint, "|cffe8c46aBấm ô C/P:|r cất vào Balo.|n|cffe8c46aBấm ô Balo 2 lần:|r lấy nhanh ra Hero.|nBalo đầy: chọn 1 ô Balo rồi bấm ô C/P để đổi chỗ.")
        endif
        call BlzFrameSetText(wc3bp_statusTxt, wc3bp_status[pid])
    endif
    set u = null
    set it = null
    set d = null
    set body = null
endfunction

// ---------------------------------------------------------------- nhat do khi 6 o chinh day (khong patch .text)
// Dua item mat dat it vao u theo thu tu: o chinh trong -> o phu (DLL) -> Balo. true neu da nhat.
function wc3bp_PickInto takes unit u, item it returns boolean
    local integer pid = GetPlayerId(GetOwningPlayer(u))
    if u == null or not wc3bp_ItemAlive(it) or IsItemOwned(it) or not IsItemVisible(it) then
        return false
    endif
    if wc3bp_FreePhys(u) >= 0 or IsItemPowerup(it) or wc3bp_FreeExt(u) >= 0 then
        return UnitAddItem(u, it)
    endif
    if pid >= 0 and pid < bj_MAX_PLAYERS and wc3bp_StoreFrom(pid, null, it) then
        if wc3bp_qpQuiet then
            return true
        endif
        call wc3bp_Msg(pid, "Kho chính + kho phụ đầy: đã cất |cffffd700" + GetItemName(it) + "|r vào Balo (" + I2S(wc3bp_Count(pid)) + "/90). Mở bằng nút Balo (bật trong F7 > Tiện ích) hoặc gõ -balo.")
        call wc3bp_Render(pid)
        return true
    endif
    return false
endfunction

// ---------------------------------------------------------------- v8.29 nhat do nhanh quanh Hero (nut Balo / -nhat / phim tat F5, mac dinh X)
function wc3bp_QpFilter takes nothing returns boolean
    local item it = GetFilterItem()
    local real dx
    local real dy
    if wc3bp_qpN < wc3bp_QP_MAX and wc3bp_ItemAlive(it) and IsItemVisible(it) and not IsItemOwned(it) then
        set dx = GetItemX(it) - wc3bp_qpX
        set dy = GetItemY(it) - wc3bp_qpY
        if dx * dx + dy * dy <= wc3bp_QP_RANGE * wc3bp_QP_RANGE then
            set wc3bp_qpI[wc3bp_qpN] = it
            set wc3bp_qpN = wc3bp_qpN + 1
        endif
    endif
    set it = null
    return false
endfunction

// Nhat moi item mat dat (hien, chua co chu, khong phai item mod dang an) trong 800 quanh Hero: kho chinh -> kho phu -> Balo
function wc3bp_QuickPick takes integer pid returns nothing
    local unit h
    local rect r
    local integer i = 0
    local integer got = 0
    local integer fail = 0
    local integer bp0
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    set h = wc3bp_Hero(pid)
    if h == null or GetWidgetLife(h) <= 0.405 then
        set h = KEOQUAI_FirstHero(Player(pid))
    endif
    if h == null or GetUnitTypeId(h) == 0 or GetWidgetLife(h) <= 0.405 or UnitInventorySize(h) <= 0 then
        call wc3bp_Msg(pid, "Nhặt đồ: không có Hero còn sống (có túi đồ) để nhặt.")
        set h = null
        return
    endif
    set wc3bp_qpX = GetUnitX(h)
    set wc3bp_qpY = GetUnitY(h)
    set wc3bp_qpN = 0
    set r = Rect(wc3bp_qpX - wc3bp_QP_RANGE, wc3bp_qpY - wc3bp_QP_RANGE, wc3bp_qpX + wc3bp_QP_RANGE, wc3bp_qpY + wc3bp_QP_RANGE)
    call EnumItemsInRect(r, Filter(function wc3bp_QpFilter), null)
    call RemoveRect(r)
    set bp0 = wc3bp_Count(pid)
    set wc3bp_qpQuiet = true
    loop
        exitwhen i >= wc3bp_qpN
        if wc3bp_ItemAlive(wc3bp_qpI[i]) and not IsItemOwned(wc3bp_qpI[i]) and IsItemVisible(wc3bp_qpI[i]) then
            if wc3bp_PickInto(h, wc3bp_qpI[i]) then
                set got = got + 1
            else
                set fail = fail + 1
            endif
        endif
        set wc3bp_qpI[i] = null
        set i = i + 1
    endloop
    set wc3bp_qpQuiet = false
    set wc3bp_qpN = 0
    if got == 0 and fail == 0 then
        call wc3bp_Msg(pid, "Nhặt đồ: không có đồ dưới đất trong bán kính 800 quanh |cffffd700" + GetUnitName(h) + "|r.")
    else
        set i = wc3bp_Count(pid) - bp0
        if fail > 0 then
            call wc3bp_Msg(pid, "Nhặt đồ: đã nhặt |cffffd700" + I2S(got) + "|r món (vào Balo: " + I2S(i) + "). |cffff7777Còn " + I2S(fail) + " món không nhặt được (đầy).|r")
        else
            call wc3bp_Msg(pid, "Nhặt đồ: đã nhặt |cffffd700" + I2S(got) + "|r món (vào Balo: " + I2S(i) + ").")
        endif
    endif
    call wc3bp_Render(pid)
    set h = null
    set r = null
endfunction

// dich ExecuteFunc (module khac nam truoc wc3bp)
function wc3bp_QuickPickReq takes nothing returns nothing
    local integer pid = wc3bp_qpReqPid
    set wc3bp_qpReqPid = -1
    call wc3bp_QuickPick(pid)
endfunction

function wc3bp_OnPickChat takes nothing returns nothing
    call wc3bp_QuickPick(GetPlayerId(GetTriggerPlayer()))
endfunction

function wc3bp_PkRemove takes integer i returns nothing
    set wc3mm_pkN = wc3mm_pkN - 1
    set wc3mm_pkU[i] = wc3mm_pkU[wc3mm_pkN]
    set wc3mm_pkI[i] = wc3mm_pkI[wc3mm_pkN]
    set wc3mm_pkMoved[i] = wc3mm_pkMoved[wc3mm_pkN]
    set wc3mm_pkT[i] = wc3mm_pkT[wc3mm_pkN]
    set wc3mm_pkU[wc3mm_pkN] = null
    set wc3mm_pkI[wc3mm_pkN] = null
endfunction

// timer 0.00s sau su kien ra lenh: doi lenh nhat goc (smart -> item) thanh "move" toi item, hoac "stop" neu da nhat ngay.
// (ra lenh moi ngay trong su kien ISSUED_ORDER thuong bi engine bo qua)
function wc3bp_PkKick takes nothing returns nothing
    local integer i = 0
    local unit u
    local item it
    loop
        exitwhen i >= wc3mm_pkN
        if not wc3mm_pkMoved[i] then
            set wc3mm_pkMoved[i] = true
            set u = wc3mm_pkU[i]
            set it = wc3mm_pkI[i]
            if GetUnitTypeId(u) != 0 and GetWidgetLife(u) > 0.405 and wc3bp_ItemAlive(it) and not IsItemOwned(it) then
                set wc3mm_pkSelf = true
                call IssuePointOrder(u, "move", GetItemX(it), GetItemY(it))
                set wc3mm_pkSelf = false
            endif
        endif
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= wc3bp_stopN
        set u = wc3bp_stopU[i]
        // da nhat ngay trong su kien: dung lenh nhat goc (dang nham toi item da an) - nguoi choi ra lenh moi thi da bi go khoi danh sach
        if GetUnitTypeId(u) != 0 then
            set wc3mm_pkSelf = true
            call IssueImmediateOrder(u, "stop")
            set wc3mm_pkSelf = false
        endif
        set wc3bp_stopU[i] = null
        set i = i + 1
    endloop
    set wc3bp_stopN = 0
    set u = null
    set it = null
endfunction

// Moi lenh cua unit nguoi choi: bo hang doi nhat cu; lenh smart (chuot phai) vao item mat dat khi 6 o chinh day
// va con cho o phu / Balo -> chan truoc khi game kip bao "Inventory is full."
function wc3bp_OnOrder takes nothing returns nothing
    local unit u = GetTriggerUnit()
    local item it = GetOrderTargetItem()
    local integer pid = GetPlayerId(GetOwningPlayer(u))
    local integer i = 0
    local real dx
    local real dy
    if wc3mm_pkSelf or wc3mm_invSelfOrder or u == null then
        set u = null
        set it = null
        return
    endif
    loop
        exitwhen i >= wc3mm_pkN
        if wc3mm_pkU[i] == u then
            call wc3bp_PkRemove(i)
        else
            set i = i + 1
        endif
    endloop
    // lenh moi cua nguoi choi -> khong "stop" de len lenh nay
    set i = 0
    loop
        exitwhen i >= wc3bp_stopN
        if wc3bp_stopU[i] == u then
            set wc3bp_stopN = wc3bp_stopN - 1
            set wc3bp_stopU[i] = wc3bp_stopU[wc3bp_stopN]
            set wc3bp_stopU[wc3bp_stopN] = null
        else
            set i = i + 1
        endif
    endloop
    if it == null or GetIssuedOrderId() != 851971 or pid < 0 or pid >= bj_MAX_PLAYERS then
        set u = null
        set it = null
        return
    endif
    if GetPlayerController(Player(pid)) != MAP_CONTROL_USER or GetWidgetLife(u) <= 0.405 or UnitInventorySize(u) <= 0 then
        set u = null
        set it = null
        return
    endif
    // con o chinh / item tu dung (sach, tome) / het ca 104 o -> de game xu ly nhu binh thuong
    if IsItemOwned(it) or not IsItemVisible(it) or IsItemPowerup(it) or wc3bp_FreePhys(u) >= 0 or not wc3bp_CanOverflow(u, pid) then
        set u = null
        set it = null
        return
    endif
    set dx = GetItemX(it) - GetUnitX(u)
    set dy = GetItemY(it) - GetUnitY(u)
    if dx * dx + dy * dy <= wc3bp_PICK_NEAR * wc3bp_PICK_NEAR then
        // dung sat item: nhat ngay trong su kien -> lenh nhat goc khong con item de bao day
        if wc3bp_PickInto(u, it) and wc3bp_stopN < 64 then
            set wc3bp_stopU[wc3bp_stopN] = u
            set wc3bp_stopN = wc3bp_stopN + 1
        endif
    elseif wc3mm_pkN < 64 then
        set wc3mm_pkU[wc3mm_pkN] = u
        set wc3mm_pkI[wc3mm_pkN] = it
        set wc3mm_pkMoved[wc3mm_pkN] = false
        set wc3mm_pkT[wc3mm_pkN] = 0.0
        set wc3mm_pkN = wc3mm_pkN + 1
    endif
    call TimerStart(wc3bp_kickTmr, 0.0, false, function wc3bp_PkKick)
    set u = null
    set it = null
endfunction

// 0.05s: Hero dang "move" toi item -> toi gan (<= 160) thi nhat vao o phu / Balo va dung lai
function wc3bp_PkTick takes nothing returns nothing
    local integer i = 0
    local unit u
    local item it
    local real dx
    local real dy
    local boolean done
    loop
        exitwhen i >= wc3mm_pkN
        set u = wc3mm_pkU[i]
        set it = wc3mm_pkI[i]
        set done = true
        if GetUnitTypeId(u) != 0 and GetWidgetLife(u) > 0.405 and wc3bp_ItemAlive(it) and not IsItemOwned(it) and IsItemVisible(it) then
            set dx = GetItemX(it) - GetUnitX(u)
            set dy = GetItemY(it) - GetUnitY(u)
            set wc3mm_pkT[i] = wc3mm_pkT[i] + 0.05
            if dx * dx + dy * dy <= wc3bp_PICK_RANGE * wc3bp_PICK_RANGE then
                if wc3bp_PickInto(u, it) and GetUnitCurrentOrder(u) == 851986 then
                    set wc3mm_pkSelf = true
                    call IssueImmediateOrder(u, "stop")
                    set wc3mm_pkSelf = false
                endif
            elseif wc3mm_pkT[i] < 20.0 and (not wc3mm_pkMoved[i] or GetUnitCurrentOrder(u) == 851986) then
                set done = false
            endif
        endif
        if done then
            call wc3bp_PkRemove(i)
        else
            set i = i + 1
        endif
    endloop
    set u = null
    set it = null
endfunction

// ---------------------------------------------------------------- mua do khi 6 o chinh day
function wc3bp_IsShop takes unit s, integer pid returns boolean
    if s == null or GetUnitTypeId(s) == 0 then
        return false
    endif
    // unit co tui do cua chinh minh (Hero...) khong phai cua hang
    if GetOwningPlayer(s) == Player(pid) and UnitInventorySize(s) > 0 then
        return false
    endif
    if wc3mm_InvIsShop(s, Player(pid)) then
        return true
    endif
    return GetUnitAbilityLevel(s, 'Aall') > 0 and GetWidgetLife(s) > 0.405 and not IsUnitEnemy(s, Player(pid))
endfunction

// Hero se mua do: Hero chon gan nhat neu trong tam cua hang, khong thi unit co tui do cua minh gan cua hang nhat
function wc3bp_ShopHero takes integer pid, unit shop returns unit
    local unit c = wc3bp_lastHero[pid]
    local unit best = null
    local real bd = wc3bp_SHOP_RANGE * wc3bp_SHOP_RANGE + 1.0
    local real dx
    local real dy
    if wc3bp_ValidHero(c, pid) and GetWidgetLife(c) > 0.405 then
        set dx = GetUnitX(c) - GetUnitX(shop)
        set dy = GetUnitY(c) - GetUnitY(shop)
        if dx * dx + dy * dy < bd then
            set c = null
            return wc3bp_lastHero[pid]
        endif
    endif
    call GroupEnumUnitsInRange(wc3bp_grp, GetUnitX(shop), GetUnitY(shop), wc3bp_SHOP_RANGE, null)
    loop
        set c = FirstOfGroup(wc3bp_grp)
        exitwhen c == null
        call GroupRemoveUnit(wc3bp_grp, c)
        if wc3bp_ValidHero(c, pid) and GetWidgetLife(c) > 0.405 then
            set dx = GetUnitX(c) - GetUnitX(shop)
            set dy = GetUnitY(c) - GetUnitY(shop)
            if dx * dx + dy * dy < bd then
                set bd = dx * dx + dy * dy
                set best = c
            endif
        endif
    endloop
    set wc3bp_shopHero[pid] = best
    set best = null
    set c = null
    return wc3bp_shopHero[pid]
endfunction

// Tam cat 1 item o chinh (o cuoi bo duoc, thuong la o 6) vao bo dem an -> 1 o chinh trong de cua hang ban duoc.
function wc3bp_Park takes integer pid, unit h returns nothing
    local item it = null
    local integer s
    local real l0
    local real m0
    if wc3bp_park[pid] != null or h == null or GetWidgetLife(h) <= 0.405 then
        return
    endif
    if wc3bp_FreePhys(h) >= 0 or not wc3bp_CanOverflow(h, pid) then
        return
    endif
    set s = wc3bp_PhysN(h) - 1
    loop
        exitwhen s < 0
        set it = UnitItemInSlot(h, s)
        exitwhen it != null and BlzGetItemBooleanField(it, ITEM_BF_CAN_BE_DROPPED)
        set it = null
        set s = s - 1
    endloop
    if it == null then
        return
    endif
    call wc3bp_Settle(pid)
    set l0 = GetWidgetLife(h)
    set m0 = GetUnitState(h, UNIT_STATE_MANA)
    call UnitRemoveItem(h, it)
    if UnitHasItem(h, it) or not wc3bp_ItemAlive(it) or IsItemOwned(it) then
        set it = null
        return
    endif
    // mau / mana bi mat do go item (+HP / +MP) se duoc tra lai khi dat item ve
    set wc3bp_parkL[pid] = RMaxBJ(0.0, l0 - GetWidgetLife(h))
    set wc3bp_parkM[pid] = RMaxBJ(0.0, m0 - GetUnitState(h, UNIT_STATE_MANA))
    set wc3bp_parkSlot[pid] = s
    set wc3bp_parkInv[pid] = IsItemInvulnerable(it)
    set wc3bp_parkX[pid] = GetUnitX(h)
    set wc3bp_parkY[pid] = GetUnitY(h)
    call SetItemInvulnerable(it, true)
    call wc3bp_HideItem(it)
    set wc3bp_park[pid] = it
    set wc3bp_parkHero[pid] = h
    call DisplayTimedTextToPlayer(Player(pid), 0, 0, 4.0, "|cffe8c46a[Balo]|r Đang mua đồ: tạm cất |cffffd700" + GetItemName(it) + "|r (" + wc3bp_SlotLabel(s) + ") để mua được khi đầy 6 ô. Đồ mua sẽ vào kho phụ / Balo; rời cửa hàng sẽ trả lại.")
    set it = null
endfunction

// Dat item dang tam cat ve dung o cu. Hero chet / mat / het cho -> cat vao Balo; Balo day -> tha xuong dat. Khong bao gio mat item.
function wc3bp_Unpark takes integer pid returns nothing
    local item it = wc3bp_park[pid]
    local unit h = wc3bp_parkHero[pid]
    local integer s = wc3bp_parkSlot[pid]
    local real x = wc3bp_parkX[pid]
    local real y = wc3bp_parkY[pid]
    if it == null then
        set h = null
        return
    endif
    set wc3bp_park[pid] = null
    set wc3bp_parkHero[pid] = null
    if not wc3bp_ItemAlive(it) or IsItemOwned(it) then
        set it = null
        set h = null
        return
    endif
    call SetItemInvulnerable(it, wc3bp_parkInv[pid])
    if h != null and GetUnitTypeId(h) != 0 and GetWidgetLife(h) > 0.405 then
        set x = GetUnitX(h)
        set y = GetUnitY(h)
        call SetItemPosition(it, x, y)
        call SetItemVisible(it, true)
        if UnitAddItem(h, it) and UnitHasItem(h, it) then
            if wc3bp_SlotOf(h, it) != s and s >= 0 and s < 6 and UnitItemInSlot(h, s) == null then
                call UnitDropItemSlot(h, it, s)
            endif
            call SetWidgetLife(h, GetWidgetLife(h) + wc3bp_parkL[pid])
            call SetUnitState(h, UNIT_STATE_MANA, GetUnitState(h, UNIT_STATE_MANA) + wc3bp_parkM[pid])
            set it = null
            set h = null
            return
        endif
        if not wc3bp_ItemAlive(it) or IsItemOwned(it) then
            set it = null
            set h = null
            return
        endif
    endif
    if wc3bp_StoreFrom(pid, null, it) then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 8.0, "|cffe8c46a[Balo]|r Không trả được |cffffd700" + GetItemName(it) + "|r về Hero (Hero chết / đầy) - đã cất vào Balo (-balo).")
    else
        call SetItemPosition(it, x, y)
        call SetItemVisible(it, true)
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 10.0, "|cffe8c46a[Balo]|r Không trả được |cffffd700" + GetItemName(it) + "|r về Hero và Balo đã đầy - đã thả xuống đất chỗ Hero.")
    endif
    set it = null
    set h = null
endfunction

function wc3bp_TryPark takes integer pid returns nothing
    local unit h
    if wc3bp_shop[pid] == null or not wc3bp_shopArm[pid] or wc3bp_park[pid] != null then
        return
    endif
    if wc3mm_open[pid] or wc3mm_cgOpen[pid] or wc3mm_bpOpen[pid] then
        return
    endif
    set h = wc3bp_ShopHero(pid, wc3bp_shop[pid])
    if h != null then
        set wc3bp_shopHero[pid] = h
        call wc3bp_Park(pid, h)
    endif
    set h = null
endfunction

// Cua hang vua ban item cho unit cua nguoi choi (xu ly sau 0.00s khi engine da dat item vao tui)
function wc3bp_ProcessBuys takes nothing returns nothing
    local integer pid = 0
    local unit h
    local item it
    local integer s
    local integer fe
    loop
        exitwhen pid >= bj_MAX_PLAYERS
        if wc3bp_buyItem[pid] != null then
            set h = wc3bp_buyHero[pid]
            set it = wc3bp_buyItem[pid]
            set wc3bp_buyItem[pid] = null
            set wc3bp_buyHero[pid] = null
            if wc3bp_park[pid] != null and h == wc3bp_parkHero[pid] and wc3bp_ItemAlive(it) and not IsItemPowerup(it) and UnitHasItem(h, it) then
                set s = wc3bp_SlotOf(h, it)
                if s >= 0 and s < 6 then
                    set fe = wc3bp_FreeExt(h)
                    if fe >= 0 then
                        call UnitDropItemSlot(h, it, fe)
                        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 3.0, "|cffe8c46a[Balo]|r Đã mua |cffffd700" + GetItemName(it) + "|r -> Kho phụ (" + wc3bp_SlotLabel(fe) + ").")
                    elseif wc3bp_StoreFrom(pid, h, it) then
                        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 3.0, "|cffe8c46a[Balo]|r Đã mua |cffffd700" + GetItemName(it) + "|r -> Balo (" + I2S(wc3bp_Count(pid)) + "/90).")
                    endif
                endif
                if not wc3bp_CanOverflow(h, pid) then
                    call wc3bp_Unpark(pid)
                    call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Balo]|r Kho phụ và Balo đã đầy - đã trả lại đồ tạm cất về kho chính.")
                endif
            endif
            // vua mua vao o chinh cuoi cung -> tam cat san cho lan mua sau
            call wc3bp_TryPark(pid)
            call wc3bp_Render(pid)
        endif
        set pid = pid + 1
    endloop
    set h = null
    set it = null
endfunction

function wc3bp_OnSell takes nothing returns nothing
    local unit b = GetBuyingUnit()
    local item it = GetSoldItem()
    local integer pid
    if b == null or it == null then
        set b = null
        set it = null
        return
    endif
    set pid = GetPlayerId(GetOwningPlayer(b))
    if pid >= 0 and pid < bj_MAX_PLAYERS then
        if wc3bp_buyItem[pid] != null then
            call wc3bp_ProcessBuys()
        endif
        set wc3bp_buyItem[pid] = it
        set wc3bp_buyHero[pid] = b
        call TimerStart(wc3bp_buyTmr, 0.0, false, function wc3bp_ProcessBuys)
    endif
    set b = null
    set it = null
endfunction

// ---------------------------------------------------------------- v8.6: ban do truc tiep trong Balo
// Shop tam (Neutral Passive, trong suot, 0.01 scale, khong chan duong, bat tu) dung ngay cho Hero; Hero UnitDropItemTarget
// -> game tu ban: dung gia vang / go cua map, am thanh, EVENT_PLAYER_UNIT_PAWN_ITEM cho trigger cua map. Khong bao gio xoa item tay.
function wc3bp_SlTryType takes integer t, real x, real y returns boolean
    if t == 0 then
        return false
    endif
    set wc3bp_slTmp = CreateUnit(Player(PLAYER_NEUTRAL_PASSIVE), t, x, y, 270.0)
    if wc3bp_slTmp == null then
        return false
    endif
    if GetUnitAbilityLevel(wc3bp_slTmp, 'Apit') <= 0 then
        call UnitAddAbility(wc3bp_slTmp, 'Apit')
    endif
    if GetUnitAbilityLevel(wc3bp_slTmp, 'Apit') <= 0 then
        call RemoveUnit(wc3bp_slTmp)
        set wc3bp_slTmp = null
        return false
    endif
    call SetUnitPathing(wc3bp_slTmp, false)
    call SetUnitX(wc3bp_slTmp, x)
    call SetUnitY(wc3bp_slTmp, y)
    call SetUnitInvulnerable(wc3bp_slTmp, true)
    call SetUnitVertexColor(wc3bp_slTmp, 255, 255, 255, 0)
    call SetUnitScale(wc3bp_slTmp, 0.01, 0.01, 0.01)
    set wc3bp_slType = t
    return true
endfunction

// tao shop tam -> wc3bp_slTmp. Thu: loai da dung lan truoc, 'ngme' Goblin Merchant, 'nmrk' Marketplace, 'ngad' Goblin Laboratory,
// roi quet map tim unit co san co Apit / Asid / Aneu / Ane2 (map toi uu SLK da xoa 'ngme') va nhan ban loai cua no.
function wc3bp_SlMakeShop takes real x, real y returns boolean
    local group gr
    local unit c
    local integer t
    local boolean ok = false
    set wc3bp_slTmp = null
    if wc3bp_SlTryType(wc3bp_slType, x, y) or wc3bp_SlTryType('ngme', x, y) or wc3bp_SlTryType('nmrk', x, y) or wc3bp_SlTryType('ngad', x, y) then
        return true
    endif
    set gr = CreateGroup()
    call GroupEnumUnitsInRect(gr, bj_mapInitialPlayableArea, null)
    loop
        set c = FirstOfGroup(gr)
        exitwhen c == null or ok
        call GroupRemoveUnit(gr, c)
        set t = GetUnitTypeId(c)
        if t != 0 and not IsUnitType(c, UNIT_TYPE_HERO) and (GetUnitAbilityLevel(c, 'Apit') > 0 or GetUnitAbilityLevel(c, 'Asid') > 0 or GetUnitAbilityLevel(c, 'Aneu') > 0 or GetUnitAbilityLevel(c, 'Ane2') > 0) then
            set ok = wc3bp_SlTryType(t, x, y)
        endif
    endloop
    call DestroyGroup(gr)
    set gr = null
    set c = null
    return ok
endfunction

// 6 o chinh day: tam cat o chinh cuoi cung bo ra duoc (thuong C6) de dua item can ban len o chinh. true neu da co 1 o chinh trong.
function wc3bp_SlPark takes integer pid, unit h returns boolean
    local item it = null
    local integer s = wc3bp_PhysN(h) - 1
    local real l0
    local real m0
    loop
        exitwhen s < 0
        set it = UnitItemInSlot(h, s)
        exitwhen it != null and BlzGetItemBooleanField(it, ITEM_BF_CAN_BE_DROPPED)
        set it = null
        set s = s - 1
    endloop
    if it == null then
        return false
    endif
    set l0 = GetWidgetLife(h)
    set m0 = GetUnitState(h, UNIT_STATE_MANA)
    call UnitRemoveItem(h, it)
    if UnitHasItem(h, it) then
        set it = null
        return false
    endif
    if wc3bp_ItemAlive(it) and not IsItemOwned(it) then
        set wc3bp_spL[pid] = RMaxBJ(0.0, l0 - GetWidgetLife(h))
        set wc3bp_spM[pid] = RMaxBJ(0.0, m0 - GetUnitState(h, UNIT_STATE_MANA))
        set wc3bp_spSlot[pid] = s
        set wc3bp_spInv[pid] = IsItemInvulnerable(it)
        call SetItemInvulnerable(it, true)
        call wc3bp_HideItem(it)
        set wc3bp_spItem[pid] = it
        set wc3bp_spHero[pid] = h
    endif
    set it = null
    return wc3bp_FreePhys(h) >= 0
endfunction

// tra item tam cat ve dung o cu (Hero chet / day -> Balo, Balo day -> tha xuong dat). Khong bao gio mat item.
function wc3bp_SlUnpark takes integer pid returns nothing
    local item it = wc3bp_spItem[pid]
    local unit h = wc3bp_spHero[pid]
    local integer s = wc3bp_spSlot[pid]
    set wc3bp_spItem[pid] = null
    set wc3bp_spHero[pid] = null
    if it == null or not wc3bp_ItemAlive(it) or IsItemOwned(it) then
        set it = null
        set h = null
        return
    endif
    call SetItemInvulnerable(it, wc3bp_spInv[pid])
    if h != null and GetUnitTypeId(h) != 0 and GetWidgetLife(h) > 0.405 then
        call SetItemPosition(it, GetUnitX(h), GetUnitY(h))
        call SetItemVisible(it, true)
        if UnitAddItem(h, it) and UnitHasItem(h, it) then
            if wc3bp_SlotOf(h, it) != s and s >= 0 and s < 6 and UnitItemInSlot(h, s) == null then
                call UnitDropItemSlot(h, it, s)
            endif
            call SetWidgetLife(h, GetWidgetLife(h) + wc3bp_spL[pid])
            call SetUnitState(h, UNIT_STATE_MANA, GetUnitState(h, UNIT_STATE_MANA) + wc3bp_spM[pid])
            set it = null
            set h = null
            return
        endif
        if not wc3bp_ItemAlive(it) or IsItemOwned(it) then
            set it = null
            set h = null
            return
        endif
    endif
    if not wc3bp_StoreFrom(pid, null, it) then
        if h != null and GetUnitTypeId(h) != 0 then
            call SetItemPosition(it, GetUnitX(h), GetUnitY(h))
        endif
        call SetItemVisible(it, true)
    endif
    set it = null
    set h = null
endfunction

// ket thuc 1 lan ban: sold = game da mua item. Chua ban -> huy lenh, tra item ve dung cho cu (Balo / C / P). Luon tra o C tam cat.
function wc3bp_SellEnd takes integer pid, boolean sold returns nothing
    local unit u = wc3bp_slHero[pid]
    local item it = wc3bp_slItem[pid]
    local integer src = wc3bp_slSrc[pid]
    local integer k = wc3bp_slIdx[pid]
    local integer dg = GetPlayerState(Player(pid), PLAYER_STATE_RESOURCE_GOLD) - wc3bp_slG0[pid]
    local integer dl = GetPlayerState(Player(pid), PLAYER_STATE_RESOURCE_LUMBER) - wc3bp_slL0[pid]
    local string m
    set wc3bp_slHero[pid] = null
    set wc3bp_slItem[pid] = null
    if not sold and u != null and GetUnitTypeId(u) != 0 and wc3bp_slOrd[pid] != 0 and GetUnitCurrentOrder(u) == wc3bp_slOrd[pid] then
        // lenh ban con treo (Hero choang / dang niem): huy truoc khi tra item
        set wc3mm_invSelfOrder = true
        call IssueImmediateOrder(u, "stop")
        set wc3mm_invSelfOrder = false
    endif
    if wc3bp_slShop[pid] != null then
        call RemoveUnit(wc3bp_slShop[pid])
        set wc3bp_slShop[pid] = null
    endif
    if not sold and wc3bp_ItemAlive(it) then
        if src == 0 then
            if u != null and UnitHasItem(u, it) then
                call UnitRemoveItem(u, it)
            endif
            if wc3bp_ItemAlive(it) and not IsItemOwned(it) then
                if wc3bp_Get(pid, k - pid * wc3bp_SLOTS) == null then
                    call wc3bp_Rehide(k, it)
                elseif not wc3bp_StoreFrom(pid, null, it) and u != null then
                    call SetItemPosition(it, GetUnitX(u), GetUnitY(u))
                    call SetItemVisible(it, true)
                endif
            endif
        elseif u != null and GetUnitTypeId(u) != 0 then
            if not IsItemOwned(it) then
                call SetItemVisible(it, true)
                call UnitAddItem(u, it)
            endif
            if k >= 6 and UnitHasItem(u, it) and wc3bp_SlotOf(u, it) != k and UnitItemInSlot(u, k) == null then
                call UnitDropItemSlot(u, it, k)
            endif
        endif
    endif
    call wc3bp_SlUnpark(pid)
    if sold then
        if wc3bp_ph != null and wc3bp_slItype[pid] != 0 and dg > 0 then
            call SaveInteger(wc3bp_ph, wc3bp_slItype[pid], wc3bp_slChg[pid], dg)
        endif
        set m = "Đã bán |cffffd700" + wc3bp_slName[pid] + "|r (+" + I2S(IMaxBJ(dg, 0)) + "g"
        if dl > 0 then
            set m = m + ", +" + I2S(dl) + "l"
        endif
        call wc3bp_Msg(pid, m + ").")
    elseif u != null and GetUnitTypeId(u) != 0 and GetWidgetLife(u) <= 0.405 then
        call wc3bp_Msg(pid, "|cffff7777Hero đang chết, không bán được.|r")
    else
        call wc3bp_Msg(pid, "|cffff7777Hero đang bận/choáng, thử bấm bán lại.|r")
    endif
    set wc3bp_slName[pid] = null
    call wc3mm_InvRenderLocal(pid)
    call wc3bp_Render(pid)
    set u = null
    set it = null
    set m = null
endfunction

// 0.05s: kiem tra game da mua item chua (item bi xoa / thuoc ve unit khac), lenh bi ngat, Hero chet, qua 1.0s
function wc3bp_SellTick takes nothing returns nothing
    local integer pid = 0
    local unit u
    local item it
    loop
        exitwhen pid >= bj_MAX_PLAYERS
        set it = wc3bp_slItem[pid]
        if it != null then
            set u = wc3bp_slHero[pid]
            set wc3bp_slT[pid] = wc3bp_slT[pid] + 0.05
            if not wc3bp_ItemAlive(it) or (IsItemOwned(it) and not UnitHasItem(u, it)) then
                call wc3bp_SellEnd(pid, true)
            elseif GetUnitTypeId(u) == 0 or GetWidgetLife(u) <= 0.405 or not UnitHasItem(u, it) then
                call wc3bp_SellEnd(pid, false)
            elseif (wc3bp_slT[pid] >= 0.30 and GetUnitCurrentOrder(u) != wc3bp_slOrd[pid]) or (wc3bp_slT[pid] >= 0.50 and wc3bp_slOrd[pid] == 0) or wc3bp_slT[pid] >= 1.00 then
                call wc3bp_SellEnd(pid, false)
            endif
        endif
        set pid = pid + 1
    endloop
    set u = null
    set it = null
endfunction

// Ban item: src 0 = o Balo s (0..89), src 1 = o Hero s (0..5 C, 6..13 P)
function wc3bp_SellBegin takes integer pid, integer src, integer s returns nothing
    local unit u
    local item it = null
    local integer i = s
    local integer fp
    local integer at
    local string nm
    local boolean ok
    if wc3bp_slItem[pid] != null then
        call wc3bp_Msg(pid, "Đang bán món trước, đợi chút rồi bấm lại.")
        return
    endif
    set u = wc3bp_Hero(pid)
    if src == 0 then
        set i = pid * wc3bp_SLOTS + s
        set it = wc3bp_Get(pid, s)
    elseif u != null and ((s < 6 and s < wc3bp_PhysN(u)) or (s >= 6 and wc3bp_HasExt(u))) then
        set it = UnitItemInSlot(u, s)
    endif
    if it == null then
        call wc3bp_Msg(pid, "Ô này đang trống.")
        set u = null
        return
    endif
    if not IsItemPawnable(it) then
        call wc3bp_Msg(pid, "|cffff7777Món này không bán được (không thể bán cho Shop).|r")
        set u = null
        set it = null
        return
    endif
    if u == null then
        call wc3bp_Msg(pid, "|cffff7777Hãy chọn Hero của bạn trước.|r")
        set it = null
        return
    endif
    if GetWidgetLife(u) <= 0.405 then
        call wc3bp_Msg(pid, "|cffff7777Hero đang chết, không bán được.|r")
        set u = null
        set it = null
        return
    endif
    call wc3bp_Settle(pid)
    set nm = GetItemName(it)
    // dua item can ban vao 1 o chinh (game chi ban duoc item o 6 o chinh)
    if src == 0 or s >= 6 then
        set fp = wc3bp_FreePhys(u)
        if fp < 0 then
            if not wc3bp_SlPark(pid, u) then
                call wc3bp_SlUnpark(pid)
                call wc3bp_Msg(pid, "|cffff7777Kho chính đầy đồ không tháo ra được - không bán được.|r")
                set u = null
                set it = null
                return
            endif
            set fp = wc3bp_FreePhys(u)
        endif
        if src == 0 then
            call wc3bp_Unhide(i, it, u)
            if not UnitAddItem(u, it) or not UnitHasItem(u, it) then
                if wc3bp_ItemAlive(it) and not IsItemOwned(it) then
                    call wc3bp_Rehide(i, it)
                endif
                call wc3bp_SlUnpark(pid)
                call wc3bp_Msg(pid, "|cffff7777Không đưa được " + nm + " lên Hero để bán (map chặn nhặt item này).|r")
                set u = null
                set it = null
                return
            endif
        endif
        set at = wc3bp_SlotOf(u, it)
        if at >= 6 and UnitItemInSlot(u, fp) == null then
            call UnitDropItemSlot(u, it, fp)
            set at = wc3bp_SlotOf(u, it)
        endif
        if at < 0 or at >= 6 then
            if src == 0 then
                if UnitHasItem(u, it) then
                    call UnitRemoveItem(u, it)
                endif
                call wc3bp_Rehide(i, it)
            elseif at >= 0 and at != s and UnitItemInSlot(u, s) == null then
                call UnitDropItemSlot(u, it, s)
            endif
            call wc3bp_SlUnpark(pid)
            call wc3bp_Msg(pid, "|cffff7777Không chuyển được " + nm + " sang kho chính để bán.|r")
            set u = null
            set it = null
            return
        endif
    endif
    if not wc3bp_SlMakeShop(GetUnitX(u), GetUnitY(u)) then
        set wc3bp_slHero[pid] = u
        set wc3bp_slItem[pid] = it
        set wc3bp_slSrc[pid] = src
        set wc3bp_slIdx[pid] = i
        set wc3bp_slOrd[pid] = 0
        call wc3bp_SellEnd(pid, false)
        call wc3bp_Msg(pid, "|cffff7777Map này đã xoá mọi loại cửa hàng - không tạo được Shop tạm để bán.|r")
        set u = null
        set it = null
        return
    endif
    set wc3bp_slShop[pid] = wc3bp_slTmp
    set wc3bp_slTmp = null
    set wc3bp_slHero[pid] = u
    set wc3bp_slItem[pid] = it
    set wc3bp_slSrc[pid] = src
    set wc3bp_slIdx[pid] = i
    set wc3bp_slName[pid] = nm
    set wc3bp_slItype[pid] = GetItemTypeId(it)
    set wc3bp_slChg[pid] = GetItemCharges(it)
    set wc3bp_slG0[pid] = GetPlayerState(Player(pid), PLAYER_STATE_RESOURCE_GOLD)
    set wc3bp_slL0[pid] = GetPlayerState(Player(pid), PLAYER_STATE_RESOURCE_LUMBER)
    set wc3bp_slT[pid] = 0.0
    set wc3mm_invSelfOrder = true
    set ok = UnitDropItemTarget(u, it, wc3bp_slShop[pid])
    set wc3mm_invSelfOrder = false
    set wc3bp_slOrd[pid] = GetUnitCurrentOrder(u)
    if not wc3bp_ItemAlive(it) or (IsItemOwned(it) and not UnitHasItem(u, it)) then
        call wc3bp_SellEnd(pid, true)
    elseif not ok then
        call wc3bp_SellEnd(pid, false)
    else
        call wc3bp_Msg(pid, "Đang bán |cffffd700" + nm + "|r...")
    endif
    set u = null
    set it = null
    set nm = null
endfunction

// ---------------------------------------------------------------- v8.12: nut nho "Balo X/90" (thay phim F6)
// ve chu nut + tooltip (chi frame cua nguoi choi tai cho)
function wc3bp_DrawToggle takes integer pid, integer n returns nothing
    if not wc3mm_uiReady then
        return
    endif
    if wc3bp_toggle == null or GetLocalPlayer() != Player(pid) then
        return
    endif
    call BlzFrameSetText(wc3bp_toggle, "|cffffd700Balo|r " + I2S(n) + "/90")
    if wc3bp_tipTxt != null then
        call BlzFrameSetText(wc3bp_tipTxt, "Balo đồ (" + I2S(n) + "/90) - Bấm để mở/đóng")
    endif
    set wc3bp_btnCnt[pid] = n
endfunction

// hien / an nut theo lua chon F7 cua nguoi choi tai cho (goi o moi may; chi doi frame cuc bo)
function wc3bp_ApplyBtnLocal takes nothing returns nothing
    local integer lp = GetPlayerId(GetLocalPlayer())
    if wc3bp_toggle == null or lp < 0 or lp >= bj_MAX_PLAYERS then
        return
    endif
    // v8.17: F7 / F8 dang mo -> nut van an (bat/tat trong F7 > Tien ich chi doi co; dong F7 moi hien theo co)
    call BlzFrameSetVisible(wc3bp_toggle, (not wc3mm_bpBtnOff[lp]) and (not wc3mm_IsModalOpen(lp)))
    if (wc3mm_bpBtnOff[lp] or wc3mm_IsModalOpen(lp)) and wc3bp_tip != null then
        call BlzFrameSetVisible(wc3bp_tip, false)
    endif
endfunction

// bat / tat nut "Balo X/90" cho nguoi choi p (goi trong luong dong bo)
function wc3bp_SetBtnVisible takes player p, boolean on returns nothing
    local integer pid = GetPlayerId(p)
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    set wc3mm_bpBtnOff[pid] = not on
    if GetLocalPlayer() == p then
        call wc3bp_ApplyBtnLocal()
    endif
    if on then
        call wc3bp_Msg(pid, "Nút Balo: |cff00ff00BẬT|r - nút \"Balo X/90\" hiện phía trên minimap (bên trái).")
    else
        call wc3bp_Msg(pid, "Nút Balo: |cffff4040TẮT|r - bật lại trong Menu F7 > Tiện ích (hoặc gõ -balo).")
    endif
endfunction

// dich ExecuteFunc tu F7 (wc3mm_UtilClick act 666)
function wc3bp_BtnToggleReq takes nothing returns nothing
    local integer pid = wc3mm_bpReqPid
    set wc3mm_bpReqPid = -1
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    call wc3bp_SetBtnVisible(Player(pid), wc3mm_bpBtnOff[pid])
endfunction

// ---------------------------------------------------------------- mo / dong (Balo khong mo cung F7 / F8)
function wc3bp_Close takes integer pid returns nothing
    set wc3mm_bpOpen[pid] = false
    set wc3bp_sellOn[pid] = false
    set wc3bp_delOn[pid] = false
    call wc3bp_DelClear(pid)
    set wc3bp_hov[pid] = -1
    if wc3bp_panel != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3bp_panel, false)
    endif
endfunction

function wc3bp_Open takes integer pid returns nothing
    if wc3bp_panel == null then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Balo]|r Giao diện chưa sẵn sàng, thử lại sau 1 giây.")
        return
    endif
    if wc3mm_open[pid] then
        call wc3mm_Close(pid)
    endif
    if wc3mm_cgOpen[pid] then
        set wc3mm_cgOpen[pid] = false
        if wc3mm_cgPanel != null and GetLocalPlayer() == Player(pid) then
            call BlzFrameSetVisible(wc3mm_cgPanel, false)
        endif
    endif
    // dang tam cat do de mua -> tra ve truoc (Balo hien dung 14 o that cua Hero)
    call wc3bp_Unpark(pid)
    set wc3bp_shopArm[pid] = false
    call wc3bp_Hero(pid)
    call wc3bp_Sweep(pid)
    set wc3mm_bpOpen[pid] = true
    set wc3bp_sellOn[pid] = false
    set wc3bp_delOn[pid] = false
    call wc3bp_DelClear(pid)
    set wc3bp_hov[pid] = -1
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3bp_panel, true)
    endif
    call wc3bp_Render(pid)
    // v8.17: mo Balo da dong F7 / F8 (neu dang mo) -> hien lai kho phu 8 o + nut Balo / Kho Unit
    // (ham dong bo nam cuoi file nay, SAU wc3bp_Open -> goi qua ExecuteFunc)
    call wc3mm_SyncModalHudReq(pid)
endfunction

function wc3bp_Toggle takes integer pid returns nothing
    // v8.45: Kho chung BAT -> mo / dong tab Item cua Kho chung (wc3kc nam sau -> ExecuteFunc)
    if wc3mm_kcOn[pid] and wc3mm_kcReady then
        if wc3mm_bpOpen[pid] then
            call wc3bp_Close(pid)
        endif
        set wc3mm_kcReqPid = pid
        set wc3mm_kcReqTab = 1
        call ExecuteFunc("wc3kc_ToggleUI")
        return
    endif
    if wc3mm_bpOpen[pid] then
        call wc3bp_Close(pid)
    else
        call wc3bp_Open(pid)
    endif
endfunction

// ---------------------------------------------------------------- su kien (dong bo)
// Ma: 1 dong | 2 sap xep | 3 Ban do TAT/BAT (v8.6) | 10..12 trang | 20 -> kho chinh | 21 -> kho phu | 22 tha ra dat
//     100..129 o Balo (trang dang xem) | 200..213 o Hero C1..C6, P1..P8
function wc3bp_OnClick takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer a
    local integer s
    local item it
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set a = LoadInteger(wc3mm_ht, GetHandleId(f), 2)
    if GetLocalPlayer() == GetTriggerPlayer() then
        call BlzFrameSetEnable(f, false)
        call BlzFrameSetEnable(f, true)
    endif
    if a == 5 then
        // v8.12: nut nho "Balo X/90" tren minimap
        call wc3bp_Toggle(pid)
    elseif a == 1 then
        call wc3bp_Close(pid)
    elseif a == 2 then
        // v8.29: sap xep that: do ban duoc truoc, ten A-Z, cung loai canh nhau (truoc day chi don o trong)
        if wc3bp_slItem[pid] != null then
            call wc3bp_Msg(pid, "Đang bán món trước, đợi chút rồi bấm Sắp xếp lại.")
        else
            call wc3bp_SortAll(pid)
            set wc3bp_sel[pid] = -1
            call wc3bp_Msg(pid, "Đã sắp xếp Balo: đồ bán được lên đầu, theo tên A-Z, đồ giống nhau cạnh nhau (" + I2S(wc3bp_Count(pid)) + "/90).")
        endif
    elseif a == 23 then
        // v8.29: Huy do BAT/TAT (tat Ban do; bat / tat deu xoa dau cu)
        set wc3bp_delOn[pid] = not wc3bp_delOn[pid]
        call wc3bp_DelClear(pid)
        set wc3bp_sel[pid] = -1
        if wc3bp_delOn[pid] then
            set wc3bp_sellOn[pid] = false
            call wc3bp_Msg(pid, "|cffff5050Hủy đồ: BẬT|r - bấm các ô Balo cần hủy (cả 3 trang), rồi bấm Xác nhận hủy. Tắt / đóng Balo = bỏ hết dấu.")
        else
            call wc3bp_Msg(pid, "Hủy đồ: TẮT (đã bỏ hết dấu).")
        endif
    elseif a == 25 then
        call wc3bp_DelConfirm(pid)
    elseif a == 24 then
        call wc3bp_QuickPick(pid)
    elseif wc3bp_delOn[pid] and a >= 100 and a < 100 + wc3bp_PER_PAGE then
        set s = wc3bp_page[pid] * wc3bp_PER_PAGE + a - 100
        set it = wc3bp_Get(pid, s)
        if it == null then
            call wc3bp_Msg(pid, "Ô này đang trống.")
        elseif wc3bp_DelMarked(pid, s) then
            set wc3bp_delIt[pid * wc3bp_SLOTS + s] = null
            call wc3bp_Msg(pid, "Bỏ dấu |cffffd700" + GetItemName(it) + "|r. Đã chọn " + I2S(wc3bp_DelCount(pid)) + " món.")
        else
            set wc3bp_delIt[pid * wc3bp_SLOTS + s] = it
            call wc3bp_Msg(pid, "Đánh dấu hủy |cffffd700" + GetItemName(it) + "|r. |cffff5050Đã chọn " + I2S(wc3bp_DelCount(pid)) + " món.|r")
        endif
    elseif wc3bp_delOn[pid] and a >= 200 and a < 200 + 6 + wc3mm_INV_EXT then
        call wc3bp_Msg(pid, "Hủy đồ chỉ chọn được ô Balo. Cất đồ của Hero vào Balo trước (tắt Hủy đồ rồi bấm ô C / P).")
    elseif a == 3 then
        set wc3bp_sellOn[pid] = not wc3bp_sellOn[pid]
        set wc3bp_sel[pid] = -1
        if wc3bp_sellOn[pid] and wc3bp_delOn[pid] then
            set wc3bp_delOn[pid] = false
            call wc3bp_DelClear(pid)
        endif
        if wc3bp_sellOn[pid] then
            call wc3bp_Msg(pid, "|cffff5050Bán đồ: BẬT|r - bấm 1 ô Balo / C / P để bán ngay (giá của map). Đóng Balo sẽ tự TẮT.")
        else
            call wc3bp_Msg(pid, "Bán đồ: TẮT.")
        endif
    elseif a >= 10 and a < 10 + wc3bp_PAGES then
        set wc3bp_page[pid] = a - 10
    elseif wc3bp_sellOn[pid] and a >= 100 and a < 100 + wc3bp_PER_PAGE then
        call wc3bp_SellBegin(pid, 0, wc3bp_page[pid] * wc3bp_PER_PAGE + a - 100)
    elseif wc3bp_sellOn[pid] and a >= 200 and a < 200 + 6 + wc3mm_INV_EXT then
        call wc3bp_SellBegin(pid, 1, a - 200)
    elseif a >= 20 and a <= 22 then
        set s = wc3bp_sel[pid]
        if s < 0 or wc3bp_Get(pid, s) == null then
            call wc3bp_Msg(pid, "Hãy bấm chọn 1 ô có đồ trong Balo trước.")
        elseif a == 20 then
            if wc3bp_TakeToMain(pid, s) then
                set wc3bp_sel[pid] = -1
            endif
        elseif a == 21 then
            if wc3bp_TakeToExt(pid, s) then
                set wc3bp_sel[pid] = -1
            endif
        elseif wc3bp_DropItem(pid, s) then
            set wc3bp_sel[pid] = -1
        endif
    elseif a >= 100 and a < 100 + wc3bp_PER_PAGE then
        set s = wc3bp_page[pid] * wc3bp_PER_PAGE + a - 100
        set it = wc3bp_Get(pid, s)
        if it == null then
            if wc3bp_sel[pid] >= 0 and wc3bp_Get(pid, wc3bp_sel[pid]) != null then
                // chuyen item dang chon sang o trong nay (sap xep tay)
                set wc3bp_items[pid * wc3bp_SLOTS + s] = wc3bp_items[pid * wc3bp_SLOTS + wc3bp_sel[pid]]
                set wc3bp_invul[pid * wc3bp_SLOTS + s] = wc3bp_invul[pid * wc3bp_SLOTS + wc3bp_sel[pid]]
                set wc3bp_items[pid * wc3bp_SLOTS + wc3bp_sel[pid]] = null
                call wc3bp_Msg(pid, "Đã chuyển item sang ô " + I2S(a - 99) + " (trang " + I2S(wc3bp_page[pid] + 1) + ").")
            endif
            set wc3bp_sel[pid] = -1
        elseif wc3bp_sel[pid] == s then
            // bam lan 2 vao o dang chon = lay nhanh (kho chinh, day thi kho phu)
            if wc3bp_TakeAuto(pid, s) then
                set wc3bp_sel[pid] = -1
            endif
        else
            set wc3bp_sel[pid] = s
            call wc3bp_Msg(pid, "Đã chọn |cffffd700" + GetItemName(it) + "|r. Bấm lại lần nữa = lấy nhanh ra Hero.")
        endif
    elseif a >= 200 and a < 200 + 6 + wc3mm_INV_EXT then
        call wc3bp_StashHero(pid, a - 200)
    endif
    call wc3bp_Render(pid)
    set f = null
    set it = null
endfunction

function wc3bp_OnHover takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer a
    local integer h = -1
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set a = LoadInteger(wc3mm_ht, GetHandleId(f), 2)
    if a == 5 then
        // v8.12: tooltip nut nho "Balo X/90"
        if wc3bp_tip != null and GetLocalPlayer() == Player(pid) then
            call BlzFrameSetText(wc3bp_tipTxt, "Balo đồ (" + I2S(wc3bp_Count(pid)) + "/90) - Bấm để mở/đóng")
            call BlzFrameSetVisible(wc3bp_tip, BlzGetTriggerFrameEvent() == FRAMEEVENT_MOUSE_ENTER and not wc3mm_bpBtnOff[pid] and not wc3mm_IsModalOpen(pid))
        endif
        set f = null
        return
    endif
    if a >= 100 and a < 100 + wc3bp_PER_PAGE then
        set h = a - 100
    elseif a >= 200 and a < 200 + 6 + wc3mm_INV_EXT then
        set h = a - 100
    endif
    if BlzGetTriggerFrameEvent() == FRAMEEVENT_MOUSE_ENTER then
        set wc3bp_hov[pid] = h
    elseif wc3bp_hov[pid] == h then
        set wc3bp_hov[pid] = -1
    endif
    call wc3bp_Render(pid)
    set f = null
endfunction

function wc3bp_OnKey takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    if not wc3mm_uiReady then
        return
    endif
    if BlzGetTriggerPlayerIsKeyDown() then
        if not wc3bp_keyHeld[pid] then
            set wc3bp_keyHeld[pid] = true
            call wc3bp_Toggle(pid)
        endif
    else
        set wc3bp_keyHeld[pid] = false
    endif
endfunction

function wc3bp_OnChat takes nothing returns nothing
    if not wc3mm_uiReady then
        return
    endif
    call wc3bp_Toggle(GetPlayerId(GetTriggerPlayer()))
endfunction

function wc3bp_OnEsc takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    if not wc3mm_uiReady then
        return
    endif
    call wc3bp_Unpark(pid)
    set wc3bp_shopArm[pid] = false
    if wc3mm_bpOpen[pid] then
        call wc3bp_Close(pid)
    endif
endfunction

function wc3bp_OnSelect takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local unit u = GetTriggerUnit()
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        set u = null
        return
    endif
    if wc3bp_ValidHero(u, pid) then
        set wc3bp_lastHero[pid] = u
    endif
    if wc3bp_IsShop(u, pid) then
        if wc3bp_shop[pid] != u then
            call wc3bp_Unpark(pid)
        endif
        set wc3bp_shop[pid] = u
        set wc3bp_shopArm[pid] = true
        call wc3bp_TryPark(pid)
    elseif wc3bp_shop[pid] != null then
        set wc3bp_shop[pid] = null
        call wc3bp_Unpark(pid)
    endif
    call wc3bp_Render(pid)
    set u = null
endfunction

function wc3bp_OnDeselect takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    if pid >= 0 and pid < bj_MAX_PLAYERS and wc3bp_shop[pid] != null and GetTriggerUnit() == wc3bp_shop[pid] then
        set wc3bp_shop[pid] = null
        call wc3bp_Unpark(pid)
    endif
endfunction

// 0.25s (dong bo): tra do tam cat khi roi cua hang / Hero chet / mo menu; tam cat lai khi Hero vua day 6 o luc dang chon cua hang
function wc3bp_Tick takes nothing returns nothing
    local integer pid = 0
    local unit h
    local unit s
    local real dx
    local real dy
    local boolean leave
    local integer n
    set wc3bp_sweepT = wc3bp_sweepT + 1
    loop
        exitwhen pid >= bj_MAX_PLAYERS
        if wc3bp_sweepT >= 8 then
            call wc3bp_Sweep(pid)
        endif
        if wc3bp_delOn[pid] then
            call wc3bp_DelSweep(pid)
        endif
        set s = wc3bp_shop[pid]
        if s != null and (GetUnitTypeId(s) == 0 or GetWidgetLife(s) <= 0.405) then
            set wc3bp_shop[pid] = null
            set s = null
        endif
        if wc3mm_open[pid] or wc3mm_cgOpen[pid] or wc3mm_bpOpen[pid] then
            set wc3bp_shopArm[pid] = false
        endif
        if wc3bp_park[pid] != null then
            set h = wc3bp_parkHero[pid]
            set leave = s == null or not wc3bp_shopArm[pid] or h == null or GetUnitTypeId(h) == 0 or GetWidgetLife(h) <= 0.405
            if not leave then
                set wc3bp_parkX[pid] = GetUnitX(h)
                set wc3bp_parkY[pid] = GetUnitY(h)
                set dx = GetUnitX(h) - GetUnitX(s)
                set dy = GetUnitY(h) - GetUnitY(s)
                set leave = dx * dx + dy * dy > wc3bp_SHOP_LEAVE * wc3bp_SHOP_LEAVE
            endif
            if leave then
                call wc3bp_Unpark(pid)
            endif
        elseif s != null then
            call wc3bp_TryPark(pid)
        endif
        if wc3mm_bpOpen[pid] then
            call wc3bp_Render(pid)
        endif
        // v8.12: so do tren nut nho "Balo X/90" (dem trong luong dong bo, ve chi may cua pid)
        set n = wc3bp_Count(pid)
        if n != wc3bp_btnCnt[pid] and GetLocalPlayer() == Player(pid) then
            call wc3bp_DrawToggle(pid, n)
        endif
        set pid = pid + 1
    endloop
    if wc3bp_sweepT >= 8 then
        set wc3bp_sweepT = 0
    endif
    set h = null
    set s = null
endfunction

// ---------------------------------------------------------------- tao UI (1 lan, ~230 frame, khong doi frame level - crash 1.31.1)
function wc3bp_Place takes framehandle f, real x, real y, real w, real h returns nothing
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3bp_panel, FRAMEPOINT_TOPLEFT, x, y)
    call BlzFrameSetSize(f, w, h)
endfunction

function wc3bp_MkText takes string tpl, string txt, real x, real y, real w, real h returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, wc3bp_panel, 0, 0)
    else
        set f = BlzCreateFrameByType("TEXT", "wc3bpText", wc3bp_panel, "", 0)
        if tpl == "WC3MM_LabelCenter" then
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_CENTER)
        elseif tpl == "WC3MM_TooltipBody" then
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_TOP, TEXT_JUSTIFY_LEFT)
        else
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_LEFT)
        endif
    endif
    call wc3bp_Place(f, x, y, w, h)
    call BlzFrameSetEnable(f, false)
    call BlzFrameSetText(f, txt)
    return f
endfunction

function wc3bp_MkBtn takes string tpl, string txt, real x, real y, real w, real h, integer act returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, wc3bp_panel, 0, 0)
    else
        set f = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3bpBtn", wc3bp_panel, "ScriptDialogButton", 0)
    endif
    call wc3bp_Place(f, x, y, w, h)
    call BlzFrameSetText(f, txt)
    call BlzTriggerRegisterFrameEvent(wc3bp_clickTrig, f, FRAMEEVENT_CONTROL_CLICK)
    call SaveInteger(wc3mm_ht, GetHandleId(f), 2, act)
    return f
endfunction

// 1 o item: nen + icon + nut trong suot (bam / re chuot) + vien chon + so luong. k: 0..29 Balo, 100..113 Hero
function wc3bp_MkSlot takes integer k, real x, real y, real sz, integer act returns nothing
    local integer ctx = 7000 + k
    if wc3mm_custom then
        set wc3bp_sBg[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3bp_panel, 0, ctx)
        set wc3bp_sIcon[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3bp_panel, 0, ctx + 1000)
        set wc3bp_sBtn[k] = BlzCreateFrame("WC3MM_InvHit", wc3bp_panel, 0, ctx)
        set wc3bp_sSel[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3bp_panel, 0, ctx + 2000)
    else
        set wc3bp_sBg[k] = BlzCreateFrameByType("BACKDROP", "wc3bpBg", wc3bp_panel, "EscMenuBackdrop", 0)
        set wc3bp_sIcon[k] = BlzCreateFrameByType("BACKDROP", "wc3bpIcon", wc3bp_panel, "", 0)
        set wc3bp_sBtn[k] = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3bpSlot", wc3bp_panel, "ScriptDialogButton", 0)
        call BlzFrameSetAlpha(wc3bp_sBtn[k], 0)
        set wc3bp_sSel[k] = BlzCreateFrameByType("BACKDROP", "wc3bpSel", wc3bp_panel, "", 0)
    endif
    call wc3bp_Place(wc3bp_sBg[k], x, y, sz, sz)
    call BlzFrameSetEnable(wc3bp_sBg[k], false)
    call BlzFrameSetPoint(wc3bp_sIcon[k], FRAMEPOINT_TOPLEFT, wc3bp_sBg[k], FRAMEPOINT_TOPLEFT, 0.002, -0.002)
    call BlzFrameSetPoint(wc3bp_sIcon[k], FRAMEPOINT_BOTTOMRIGHT, wc3bp_sBg[k], FRAMEPOINT_BOTTOMRIGHT, -0.002, 0.002)
    call BlzFrameSetEnable(wc3bp_sIcon[k], false)
    call BlzFrameSetVisible(wc3bp_sIcon[k], false)
    call BlzFrameSetAllPoints(wc3bp_sBtn[k], wc3bp_sBg[k])
    call BlzFrameSetText(wc3bp_sBtn[k], "")
    call BlzTriggerRegisterFrameEvent(wc3bp_clickTrig, wc3bp_sBtn[k], FRAMEEVENT_CONTROL_CLICK)
    call BlzTriggerRegisterFrameEvent(wc3bp_hoverTrig, wc3bp_sBtn[k], FRAMEEVENT_MOUSE_ENTER)
    call BlzTriggerRegisterFrameEvent(wc3bp_hoverTrig, wc3bp_sBtn[k], FRAMEEVENT_MOUSE_LEAVE)
    call SaveInteger(wc3mm_ht, GetHandleId(wc3bp_sBtn[k]), 2, act)
    call BlzFrameSetTexture(wc3bp_sSel[k], "UI\\wc3mm\\slot_hover.tga", 0, true)
    call BlzFrameSetPoint(wc3bp_sSel[k], FRAMEPOINT_TOPLEFT, wc3bp_sBg[k], FRAMEPOINT_TOPLEFT, -0.002, 0.002)
    call BlzFrameSetPoint(wc3bp_sSel[k], FRAMEPOINT_BOTTOMRIGHT, wc3bp_sBg[k], FRAMEPOINT_BOTTOMRIGHT, 0.002, -0.002)
    call BlzFrameSetEnable(wc3bp_sSel[k], false)
    call BlzFrameSetVisible(wc3bp_sSel[k], false)
    set wc3bp_sChg[k] = BlzCreateFrameByType("TEXT", "wc3bpChg", wc3bp_panel, "", 0)
    call BlzFrameSetPoint(wc3bp_sChg[k], FRAMEPOINT_BOTTOMRIGHT, wc3bp_sBg[k], FRAMEPOINT_BOTTOMRIGHT, -0.003, 0.003)
    call BlzFrameSetSize(wc3bp_sChg[k], sz - 0.010, 0.011)
    call BlzFrameSetTextAlignment(wc3bp_sChg[k], TEXT_JUSTIFY_BOTTOM, TEXT_JUSTIFY_RIGHT)
    call BlzFrameSetEnable(wc3bp_sChg[k], false)
    call BlzFrameSetText(wc3bp_sChg[k], "")
    // v8.29: dau Huy do (chi o Balo): lop do mo + chu X do
    if k < 100 then
        set wc3bp_sDel[k] = BlzCreateFrameByType("BACKDROP", "wc3bpDel", wc3bp_panel, "", 0)
        call BlzFrameSetAllPoints(wc3bp_sDel[k], wc3bp_sBg[k])
        call BlzFrameSetTexture(wc3bp_sDel[k], "ReplaceableTextures\\TeamColor\\TeamColor00.blp", 0, true)
        call BlzFrameSetAlpha(wc3bp_sDel[k], 110)
        call BlzFrameSetEnable(wc3bp_sDel[k], false)
        call BlzFrameSetVisible(wc3bp_sDel[k], false)
        set wc3bp_sDelX[k] = BlzCreateFrameByType("TEXT", "wc3bpDelX", wc3bp_panel, "", 0)
        call BlzFrameSetAllPoints(wc3bp_sDelX[k], wc3bp_sBg[k])
        call BlzFrameSetTextAlignment(wc3bp_sDelX[k], TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_CENTER)
        call BlzFrameSetScale(wc3bp_sDelX[k], 2.0)
        call BlzFrameSetText(wc3bp_sDelX[k], "|cffff2020X|r")
        call BlzFrameSetEnable(wc3bp_sDelX[k], false)
        call BlzFrameSetVisible(wc3bp_sDelX[k], false)
    endif
endfunction

// Cua so 0.62 x 0.40 (x = 0.09..0.71, y = 0.185..0.585): nam tren thanh 8 o phu (y <= 0.1825), cung vung F7 / F8.
// Toa do (x, y, w, h) tinh tu goc tren-trai cua panel; da kiem tra khong chong lan bang check_layout_v80.py.
// v8.12: nut nho "Balo X/90" = cung kieu / co voi nut "Kho X/90" (WC3MM_ActionButton vien vang 0.066 x 0.022), nam TREN MINIMAP ben trai:
// x 0.014..0.080, y 0.1628..0.1848 (trong vung 4:3 0..0.8 -> luon hien; tren tuong da bao minimap y ~0.162, duoi khung ghim F8 y >= 0.213,
// ben trai thanh 8 o phu x >= 0.218). Tooltip ngay phia tren, can trai theo nut.
function wc3bp_MkToggle takes framehandle g returns nothing
    if wc3mm_custom then
        set wc3bp_toggle = BlzCreateFrame("WC3MM_ActionButton", g, 0, 0)
    else
        set wc3bp_toggle = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3bpToggle", g, "ScriptDialogButton", 0)
    endif
    call BlzFrameSetAbsPoint(wc3bp_toggle, FRAMEPOINT_BOTTOMLEFT, 0.014, 0.1628)
    call BlzFrameSetSize(wc3bp_toggle, 0.066, 0.022)
    call BlzFrameSetText(wc3bp_toggle, "|cffffd700Balo|r 0/90")
    call BlzTriggerRegisterFrameEvent(wc3bp_clickTrig, wc3bp_toggle, FRAMEEVENT_CONTROL_CLICK)
    call BlzTriggerRegisterFrameEvent(wc3bp_hoverTrig, wc3bp_toggle, FRAMEEVENT_MOUSE_ENTER)
    call BlzTriggerRegisterFrameEvent(wc3bp_hoverTrig, wc3bp_toggle, FRAMEEVENT_MOUSE_LEAVE)
    call SaveInteger(wc3mm_ht, GetHandleId(wc3bp_toggle), 2, 5)
    if wc3mm_custom then
        set wc3bp_tip = BlzCreateFrame("WC3MM_TooltipPanel", g, 0, 0)
        set wc3bp_tipTxt = BlzCreateFrame("WC3MM_LabelCenter", wc3bp_tip, 0, 0)
    else
        set wc3bp_tip = BlzCreateFrameByType("BACKDROP", "wc3bpTip", g, "EscMenuBackdrop", 0)
        set wc3bp_tipTxt = BlzCreateFrameByType("TEXT", "wc3bpTipTxt", wc3bp_tip, "", 0)
        call BlzFrameSetTextAlignment(wc3bp_tipTxt, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_CENTER)
    endif
    call BlzFrameSetPoint(wc3bp_tip, FRAMEPOINT_BOTTOMLEFT, wc3bp_toggle, FRAMEPOINT_TOPLEFT, 0.0, 0.0015)
    call BlzFrameSetSize(wc3bp_tip, 0.230, 0.022)
    call BlzFrameSetPoint(wc3bp_tipTxt, FRAMEPOINT_TOPLEFT, wc3bp_tip, FRAMEPOINT_TOPLEFT, 0.006, -0.003)
    call BlzFrameSetPoint(wc3bp_tipTxt, FRAMEPOINT_BOTTOMRIGHT, wc3bp_tip, FRAMEPOINT_BOTTOMRIGHT, -0.006, 0.003)
    call BlzFrameSetEnable(wc3bp_tip, false)
    call BlzFrameSetEnable(wc3bp_tipTxt, false)
    call BlzFrameSetText(wc3bp_tipTxt, "Balo đồ (0/90) - Bấm để mở/đóng")
    call BlzFrameSetVisible(wc3bp_tip, false)
endfunction

function wc3bp_BuildUI takes nothing returns nothing
    local framehandle g = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local framehandle h
    local integer k = 0
    if wc3mm_uiBackpackTimer != null then
        call DestroyTimer(wc3mm_uiBackpackTimer)
        set wc3mm_uiBackpackTimer = null
    endif
    if wc3bp_panel != null then
        set g = null
        return
    endif
    if not wc3mm_custom then
        set wc3mm_custom = BlzLoadTOCFile("UI\\wc3mm.toc")
    endif
    if wc3mm_ht == null then
        set wc3mm_ht = InitHashtable()
    endif
    set wc3bp_clickTrig = CreateTrigger()
    set wc3bp_hoverTrig = CreateTrigger()
    call TriggerAddAction(wc3bp_clickTrig, function wc3bp_OnClick)
    call TriggerAddAction(wc3bp_hoverTrig, function wc3bp_OnHover)
    if wc3mm_custom then
        set wc3bp_panel = BlzCreateFrame("WC3MM_Panel", g, 0, 0)
    else
        set wc3bp_panel = BlzCreateFrameByType("BACKDROP", "wc3bpPanel", g, "EscMenuBackdrop", 0)
    endif
    call BlzFrameSetAbsPoint(wc3bp_panel, FRAMEPOINT_TOPLEFT, 0.09, 0.585)
    call BlzFrameSetSize(wc3bp_panel, 0.62, 0.40)
    set wc3mm_bpPanel = wc3bp_panel
    // ---- tieu de: Balo (x/90) | Trang 1 2 3 | Sap xep | X
    if wc3mm_custom then
        set h = BlzCreateFrame("WC3MM_Header", wc3bp_panel, 0, 0)
        call wc3bp_Place(h, 0.014, -0.014, 0.592, 0.032)
        call BlzFrameSetEnable(h, false)
    endif
    set wc3bp_title = wc3bp_MkText("WC3MM_Title", "Balo |cffb8a27a(-balo)|r", 0.026, -0.019, 0.150, 0.022)
    set wc3bp_pageBtn[0] = wc3bp_MkBtn("WC3MM_ActionButton", "Trang 1", 0.184, -0.017, 0.062, 0.026, 10)
    set wc3bp_pageBtn[1] = wc3bp_MkBtn("WC3MM_ActionButton", "Trang 2", 0.250, -0.017, 0.062, 0.026, 11)
    set wc3bp_pageBtn[2] = wc3bp_MkBtn("WC3MM_ActionButton", "Trang 3", 0.316, -0.017, 0.062, 0.026, 12)
    call wc3bp_MkBtn("WC3MM_ActionButton", "Sắp xếp", 0.386, -0.017, 0.072, 0.026, 2)
    set wc3bp_sellBtn = wc3bp_MkBtn("WC3MM_ActionButton", "Bán đồ: TẮT", 0.464, -0.017, 0.096, 0.026, 3)
    call wc3bp_MkBtn("WC3MM_CloseButton", "X", 0.566, -0.016, 0.030, 0.028, 1)
    // ---- luoi Balo 6 cot x 5 hang (30 o / trang)
    // layout-loop k 0 30
    loop
        exitwhen k >= wc3bp_PER_PAGE
        call wc3bp_MkSlot(k, 0.026 + (k - (k / 6) * 6) * 0.044, -0.054 - (k / 6) * 0.044, 0.040, 100 + k)
        set k = k + 1
    endloop
    // layout-end
    // ---- cot phai: chi tiet item + 3 nut chuyen
    set wc3bp_selIcon = BlzCreateFrameByType("BACKDROP", "wc3bpSelIcon", wc3bp_panel, "", 0)
    call wc3bp_Place(wc3bp_selIcon, 0.300, -0.054, 0.036, 0.036)
    call BlzFrameSetEnable(wc3bp_selIcon, false)
    call BlzFrameSetVisible(wc3bp_selIcon, false)
    set wc3bp_selName = wc3bp_MkText("WC3MM_Label", "", 0.342, -0.054, 0.254, 0.018)
    set wc3bp_selInfo = wc3bp_MkText("WC3MM_Label", "", 0.342, -0.072, 0.254, 0.018)
    set wc3bp_body = wc3bp_MkText("WC3MM_TooltipBody", "", 0.300, -0.096, 0.296, 0.108)
    set wc3bp_actBtn[0] = wc3bp_MkBtn("WC3MM_ActionButton", "-> Kho chính", 0.300, -0.210, 0.096, 0.026, 20)
    set wc3bp_actBtn[1] = wc3bp_MkBtn("WC3MM_ActionButton", "-> Kho phụ", 0.400, -0.210, 0.096, 0.026, 21)
    set wc3bp_actBtn[2] = wc3bp_MkBtn("WC3MM_ActionButton", "Thả ra đất", 0.500, -0.210, 0.096, 0.026, 22)
    // v8.29: Huy do BAT/TAT | Xac nhan huy | Nhat do quanh Hero
    set wc3bp_delBtn = wc3bp_MkBtn("WC3MM_ActionButton", "Hủy đồ: TẮT", 0.300, -0.240, 0.096, 0.026, 23)
    set wc3bp_delOkBtn = wc3bp_MkBtn("WC3MM_ActionButton", "Xác nhận hủy", 0.400, -0.240, 0.096, 0.026, 25)
    set wc3bp_pickBtn = wc3bp_MkBtn("WC3MM_ActionButton", "Nhặt đồ (800)", 0.500, -0.240, 0.096, 0.026, 24)
    // ---- 14 o cua Hero: hang C1..C6 (kho chinh), hang P1..P8 (kho phu)
    set wc3bp_heroTxt = wc3bp_MkText("WC3MM_Label", "", 0.026, -0.276, 0.570, 0.016)
    call wc3bp_MkText("WC3MM_Label", "Kho chính", 0.026, -0.296, 0.064, 0.036)
    call wc3bp_MkText("WC3MM_Label", "Kho phụ", 0.026, -0.336, 0.064, 0.036)
    set k = 0
    // layout-loop k 0 6
    loop
        exitwhen k >= 6
        call wc3bp_MkSlot(100 + k, 0.096 + k * 0.040, -0.296, 0.036, 200 + k)
        set k = k + 1
    endloop
    // layout-end
    // layout-loop k 6 14
    loop
        exitwhen k >= 6 + wc3mm_INV_EXT
        call wc3bp_MkSlot(100 + k, 0.096 + (k - 6) * 0.040, -0.336, 0.036, 200 + k)
        set k = k + 1
    endloop
    // layout-end
    set wc3bp_hint = wc3bp_MkText("WC3MM_TooltipBody", "|cffe8c46aBấm ô C/P:|r cất vào Balo.|n|cffe8c46aBấm ô Balo 2 lần:|r lấy nhanh ra Hero.|nBalo đầy: chọn 1 ô Balo rồi bấm ô C/P để đổi chỗ.", 0.424, -0.296, 0.172, 0.076)
    set wc3bp_statusTxt = wc3bp_MkText("WC3MM_Label", "", 0.026, -0.376, 0.570, 0.016)
    call BlzFrameSetVisible(wc3bp_panel, false)
    // v8.12: nut nho "Balo X/90" tren minimap (an / hien theo F7, mac dinh TAT)
    call wc3bp_MkToggle(g)
    call wc3bp_ApplyBtnLocal()
    set g = null
    set h = null
endfunction

// ---------------------------------------------------------------- v8.31 mang Balo + kho phu qua chapter campaign
// blizzard.j: StoreUnitBJ (sau StoreUnit) va RestoreUnitLocFacingAngleBJ (sau RestoreUnit; ...PointBJ goi ham nay) dat
// wc3bp_ccCache / ccMk / ccKey / ccUnit roi ExecuteFunc("wc3bp_CcStore" / "wc3bp_CcRestore") (luong rieng, ngan sach rieng).
// Du lieu nam trong CUNG gamecache cua map -> theo dung vong doi cua hero trong cache (save campaign / choi lai chapter):
//   mission "wc3mm#x#" + mk: key + "#v" (1), key + "#p" (pid luc luu), key + "#k#t|c|d|f|n" (k = 0..7 = P1..P8, t = 0: o trong)
//   mission "wc3mm#b#" + mk: key + "#n" (so mon Balo luc luu ban ghi nay), key + "#i#s|t|c|d|f|n" (Balo luu theo tung ban ghi hero)
//   mission "wc3mm#x#" + mk: key + "#g" (so the he = lan choi thu may trong cache; mission "wc3mm#bp" key "gen")
//   t = loai item, c = so lan dung, d = user data, f = bit0 bat tu (goc), bit1 ban duoc, n = ten.
// Doc KHONG xoa du lieu (choi lai / restart chapter tu cung cache van mang sang). Trong 1 tran: Balo chi khoi phuc 1 lan / nguoi choi
// (va khong khoi phuc neu tran nay da luu hero cua nguoi choi do = Balo dang la ban moi nhat); kho phu 1 lan / ban ghi
// (bo qua neu unit goc da luu trong tran nay van con).
function wc3bp_CcPut takes gamecache gc, string ms, string k, item it, boolean invul returns nothing
    local integer f = 0
    if invul then
        set f = 1
    endif
    if IsItemPawnable(it) then
        set f = f + 2
    endif
    call StoreInteger(gc, ms, k + "#t", GetItemTypeId(it))
    call StoreInteger(gc, ms, k + "#c", GetItemCharges(it))
    call StoreInteger(gc, ms, k + "#d", GetItemUserData(it))
    call StoreInteger(gc, ms, k + "#f", f)
    call StoreString(gc, ms, k + "#n", GetItemName(it))
endfunction

function wc3bp_CcUser takes integer pid returns boolean
    return pid >= 0 and pid < bj_MAX_PLAYERS and GetPlayerController(Player(pid)) == MAP_CONTROL_USER
endfunction

// v8.31 (review M1): goi TRUOC StoreUnit: tra item dang tam cat (mua do khi 6 o day / ban do) ve hero / Balo de duoc luu cung
function wc3bp_CcPre takes nothing returns nothing
    local unit u = wc3bp_ccUnit
    local integer pid
    if u == null or GetUnitTypeId(u) == 0 then
        set u = null
        return
    endif
    set pid = GetPlayerId(GetOwningPlayer(u))
    if wc3bp_CcUser(pid) then
        if wc3bp_park[pid] != null then
            call wc3bp_Unpark(pid)
        endif
        if wc3bp_spItem[pid] != null then
            call wc3bp_SlUnpark(pid)
        endif
    endif
    set u = null
endfunction

// ghi 1 mon tu hang doi (chua kip tao lai) vao cache, giong wc3bp_CcPut
function wc3bp_CcPutQ takes gamecache gc, string ms, string k, integer i returns nothing
    call StoreInteger(gc, ms, k + "#t", wc3bp_ccQt[i])
    call StoreInteger(gc, ms, k + "#c", wc3bp_ccQc[i])
    call StoreInteger(gc, ms, k + "#d", wc3bp_ccQd[i])
    call StoreInteger(gc, ms, k + "#f", wc3bp_ccQf[i])
    call StoreString(gc, ms, k + "#n", wc3bp_ccQnm[i])
endfunction

function wc3bp_CcStore takes nothing returns nothing
    local gamecache gc = wc3bp_ccCache
    local unit u = wc3bp_ccUnit
    local string mx = "wc3mm#x#" + wc3bp_ccMk
    local string bm = "wc3mm#b#" + wc3bp_ccMk
    local string key = wc3bp_ccKey
    local integer h = StringHash(wc3bp_ccMk + "|" + key)
    local integer pid
    local integer k = 0
    local integer n = 0
    local integer s
    local integer i
    local integer qk
    local boolean ext
    local boolean hero
    local item it
    if gc == null or u == null or GetUnitTypeId(u) == 0 then
        set gc = null
        set u = null
        return
    endif
    set pid = GetPlayerId(GetOwningPlayer(u))
    set ext = wc3bp_HasExt(u)
    set hero = wc3mm_bpReady and wc3bp_CcUser(pid) and IsUnitType(u, UNIT_TYPE_HERO)
    // the he cua lan choi nay trong cache (tang 1 o lan luu dau tien moi tran)
    if wc3bp_ccGen == 0 then
        set wc3bp_ccGen = GetStoredInteger(gc, "wc3mm#bp", "gen") + 1
        call StoreInteger(gc, "wc3mm#bp", "gen", wc3bp_ccGen)
    endif
    call StoreInteger(gc, mx, key + "#g", wc3bp_ccGen)
    call StoreInteger(gc, mx, key + "#v", 1)
    call StoreInteger(gc, mx, key + "#p", pid)
    loop
        exitwhen k >= wc3mm_INV_EXT
        set it = null
        if ext then
            set it = UnitItemInSlot(u, 6 + k)
        endif
        if wc3mm_ht == null then
            set wc3mm_ht = InitHashtable()
        endif
        if it != null and GetItemTypeId(it) != 0 then
            call wc3bp_CcPut(gc, mx, key + "#" + I2S(k), it, IsItemInvulnerable(it))
            // handle cua mon nay trong tran hien tai (luu -> xoa hero -> khoi phuc cung tran: DLL tha mon cu xuong dat)
            call SaveItemHandle(wc3mm_ht, StringHash("wc3bp#ccI" + I2S(k)), h, it)
        else
            call StoreInteger(gc, mx, key + "#" + I2S(k) + "#t", 0)
            call RemoveSavedHandle(wc3mm_ht, StringHash("wc3bp#ccI" + I2S(k)), h)
        endif
        set k = k + 1
    endloop
    // tran nay da luu unit nay: RestoreUnit cung tran khi unit goc con ton tai -> khong tao lai do kho phu
    call SaveUnitHandle(wc3mm_ht, StringHash("wc3bp#ccU"), h, u)
    call RemoveSavedBoolean(wc3mm_ht, StringHash("wc3bp#ccD"), h)
    if hero then
        set s = 0
        loop
            exitwhen s >= wc3bp_SLOTS
            set it = wc3bp_Get(pid, s)
            if it != null then
                call StoreInteger(gc, bm, key + "#" + I2S(n) + "#s", s)
                call wc3bp_CcPut(gc, bm, key + "#" + I2S(n), it, wc3bp_invul[pid * wc3bp_SLOTS + s])
                set n = n + 1
            endif
            set s = s + 1
        endloop
    endif
    // v8.31 (review H2): mon dang cho trong hang doi khoi phuc (chua tao lai) cung phai duoc luu
    set i = 0
    loop
        exitwhen i >= wc3bp_ccQn
        if wc3bp_ccQp[i] == pid then
            if wc3bp_ccQs[i] < 100 then
                if hero and n < wc3bp_SLOTS then
                    call StoreInteger(gc, bm, key + "#" + I2S(n) + "#s", wc3bp_ccQs[i])
                    call wc3bp_CcPutQ(gc, bm, key + "#" + I2S(n), i)
                    set n = n + 1
                endif
            elseif wc3bp_ccQu[i] == u then
                set qk = wc3bp_ccQs[i] - 100
                if qk >= 0 and qk < wc3mm_INV_EXT and GetStoredInteger(gc, mx, key + "#" + I2S(qk) + "#t") == 0 then
                    call wc3bp_CcPutQ(gc, mx, key + "#" + I2S(qk), i)
                endif
            endif
        endif
        set i = i + 1
    endloop
    if hero then
        call StoreInteger(gc, bm, key + "#n", n)
    endif
    // v8.40: Kho Unit 90 o cua nguoi choi di cung ban ghi hero (mission "wc3mm#u#" + mk, luong rieng)
    call ExecuteFunc("wc3uv_CcStore")
    set gc = null
    set u = null
    set it = null
endfunction

// doc 1 mon tu cache vao hang doi (slot: 0..89 = o Balo goc, 100 + k = o phu P(k+1) cua unit u)
function wc3bp_CcEnq takes gamecache gc, string ms, string b, unit u, unit src, item old, integer pid, integer slot, boolean same returns nothing
    local integer i = wc3bp_ccQn
    local integer t = GetStoredInteger(gc, ms, b + "#t")
    if t == 0 or i >= wc3bp_CC_QMAX then
        return
    endif
    set wc3bp_ccQt[i] = t
    set wc3bp_ccQc[i] = GetStoredInteger(gc, ms, b + "#c")
    set wc3bp_ccQd[i] = GetStoredInteger(gc, ms, b + "#d")
    set wc3bp_ccQf[i] = GetStoredInteger(gc, ms, b + "#f")
    set wc3bp_ccQnm[i] = GetStoredString(gc, ms, b + "#n")
    set wc3bp_ccQu[i] = u
    set wc3bp_ccQsrc[i] = src
    set wc3bp_ccQold[i] = old
    set wc3bp_ccQoldX[i] = 0.0
    set wc3bp_ccQoldY[i] = 0.0
    if wc3bp_ItemAlive(old) then
        set wc3bp_ccQoldX[i] = GetItemX(old)
        set wc3bp_ccQoldY[i] = GetItemY(old)
    endif
    set wc3bp_ccQp[i] = pid
    set wc3bp_ccQs[i] = slot
    set wc3bp_ccQw[i] = wc3bp_ccTicks
    set wc3bp_ccQsame[i] = same
    set wc3bp_ccQn = i + 1
endfunction

// tao item tu ban ghi i tai (x, y); null = loai item khong co trong map nay (CreateItem tra ve null)
function wc3bp_CcNew takes integer i, real x, real y returns item
    local item it = CreateItem(wc3bp_ccQt[i], x, y)
    local integer f = wc3bp_ccQf[i]
    local integer pid = wc3bp_ccQp[i]
    if it == null or GetItemTypeId(it) == 0 then
        set wc3bp_ccNS[pid] = wc3bp_ccNS[pid] + 1
        if wc3bp_ccNS[pid] <= 6 then
            if wc3bp_ccNS[pid] > 1 then
                set wc3bp_ccSk[pid] = wc3bp_ccSk[pid] + ", "
            endif
            if wc3bp_ccQnm[i] != "" then
                set wc3bp_ccSk[pid] = wc3bp_ccSk[pid] + wc3mm_Clip(wc3bp_ccQnm[i], 60)
            else
                set wc3bp_ccSk[pid] = wc3bp_ccSk[pid] + "#" + I2S(wc3bp_ccQt[i])
            endif
        endif
        set it = null
        return null
    endif
    call SetItemCharges(it, wc3bp_ccQc[i])
    // v8.31 (review L2): user data cua item thuong la chi so / co cuc bo cua map (item indexer, bo dem chapter) -> chi giu khi
    // ban ghi duoc luu trong chinh tran nay; qua chapter thi de 0 nhu item moi tao de map tu gan lai
    if wc3bp_ccQsame[i] then
        call SetItemUserData(it, wc3bp_ccQd[i])
    endif
    call SetItemPawnable(it, f / 2 - f / 4 * 2 == 1)
    if wc3bp_ccQnm[i] != "" and wc3bp_ccQnm[i] != GetItemName(it) then
        call BlzSetItemName(it, wc3bp_ccQnm[i])
    endif
    return it
endfunction

// dua item moi tao vao Balo pid (uu tien o pref); Balo day -> de duoi dat canh Hero
function wc3bp_CcToBP takes integer pid, item it, integer pref, boolean invul returns nothing
    local integer s = -1
    local unit h
    if pref >= 0 and pref < wc3bp_SLOTS and wc3bp_Get(pid, pref) == null then
        set s = pref
    elseif pref < 0 then
        // do o phu khong dat duoc -> tim o trong tu cuoi Balo, giu cac o dau cho Balo khoi phuc theo o goc
        set s = wc3bp_SLOTS - 1
        loop
            exitwhen s < 0 or wc3bp_Get(pid, s) == null
            set s = s - 1
        endloop
    else
        set s = wc3bp_FreeSlot(pid)
    endif
    if s < 0 or not wc3mm_bpReady then
        set h = wc3bp_lastHero[pid]
        if h == null or GetUnitTypeId(h) == 0 then
            set h = KEOQUAI_FirstHero(Player(pid))
        endif
        call SetItemInvulnerable(it, invul)
        if h != null then
            call SetItemPosition(it, GetUnitX(h), GetUnitY(h))
        else
            call SetItemPosition(it, GetStartLocationX(GetPlayerStartLocation(Player(pid))), GetStartLocationY(GetPlayerStartLocation(Player(pid))))
        endif
        set wc3bp_ccNO[pid] = wc3bp_ccNO[pid] + 1
        set h = null
        return
    endif
    set wc3bp_invul[pid * wc3bp_SLOTS + s] = invul
    call SetItemInvulnerable(it, true)
    call wc3bp_HideItem(it)
    set wc3bp_items[pid * wc3bp_SLOTS + s] = it
    if wc3bp_ccBOn then
        call SaveBoolean(wc3bp_ccBH, 0, GetHandleId(it), true)
    endif
    set wc3bp_ccNB[pid] = wc3bp_ccNB[pid] + 1
endfunction

function wc3bp_CcCopy takes integer i, integer j returns nothing
    set wc3bp_ccQt[j] = wc3bp_ccQt[i]
    set wc3bp_ccQc[j] = wc3bp_ccQc[i]
    set wc3bp_ccQd[j] = wc3bp_ccQd[i]
    set wc3bp_ccQf[j] = wc3bp_ccQf[i]
    set wc3bp_ccQnm[j] = wc3bp_ccQnm[i]
    set wc3bp_ccQs[j] = wc3bp_ccQs[i]
    set wc3bp_ccQp[j] = wc3bp_ccQp[i]
    set wc3bp_ccQu[j] = wc3bp_ccQu[i]
    set wc3bp_ccQsrc[j] = wc3bp_ccQsrc[i]
    set wc3bp_ccQold[j] = wc3bp_ccQold[i]
    set wc3bp_ccQoldX[j] = wc3bp_ccQoldX[i]
    set wc3bp_ccQoldY[j] = wc3bp_ccQoldY[i]
    set wc3bp_ccQw[j] = wc3bp_ccQw[i]
    set wc3bp_ccQsame[j] = wc3bp_ccQsame[i]
endfunction

// v8.32 (review #2): ExecuteFunc tu wc3bp_CcTick: danh dau moi item dang trong Balo (24 x 90 o) 1 lan moi nhip,
// wc3bp_CcInBP tra cuu bang thay vi quet 2160 o cho moi ban ghi (tranh vuot gioi han thao tac khi khoi phuc chapter)
function wc3bp_CcMarkBP takes nothing returns nothing
    local integer i = 0
    local integer n = bj_MAX_PLAYERS * wc3bp_SLOTS
    call FlushChildHashtable(wc3bp_ccBH, 0)
    loop
        exitwhen i >= n
        if wc3bp_items[i] != null then
            call SaveBoolean(wc3bp_ccBH, 0, GetHandleId(wc3bp_items[i]), true)
        endif
        set i = i + 1
    endloop
    set wc3bp_ccBOn = true
endfunction

// item it dang nam trong Balo cua nguoi choi nao do (item Balo bi an, khong thuoc unit nao)
function wc3bp_CcInBP takes item it returns boolean
    local integer i = 0
    local integer n = bj_MAX_PLAYERS * wc3bp_SLOTS
    if wc3bp_ccBOn then
        return it != null and HaveSavedBoolean(wc3bp_ccBH, 0, GetHandleId(it)) and wc3bp_ItemAlive(it)
    endif
    loop
        exitwhen i >= n
        if wc3bp_items[i] == it and wc3bp_ItemAlive(it) then
            return true
        endif
        set i = i + 1
    endloop
    return false
endfunction

// old co dung la mon da luu o ban ghi i khong (so loai, so lan dung, user data, ten)
function wc3bp_CcSameOld takes integer i, item old returns boolean
    if GetItemTypeId(old) != wc3bp_ccQt[i] or GetItemCharges(old) != wc3bp_ccQc[i] or GetItemUserData(old) != wc3bp_ccQd[i] then
        return false
    endif
    return wc3bp_ccQnm[i] == "" or GetItemName(old) == wc3bp_ccQnm[i]
endfunction

// xu ly ban ghi i; false = chua xu ly duoc (cho DLL gan kho phu cho hero), giu lai trong hang doi
function wc3bp_CcTry takes integer i returns boolean
    local integer slot = wc3bp_ccQs[i]
    local integer pid = wc3bp_ccQp[i]
    local boolean invul = wc3bp_ccQf[i] - wc3bp_ccQf[i] / 2 * 2 == 1
    local unit u = wc3bp_ccQu[i]
    local unit src = wc3bp_ccQsrc[i]
    local item old = wc3bp_ccQold[i]
    local item it
    local item got
    local integer s
    if slot < 100 then
        if not wc3mm_bpReady and wc3bp_ccTicks - wc3bp_ccQw[i] < wc3bp_CC_WAIT * 2 then
            set u = null
            set src = null
            return false
        endif
        set it = wc3bp_CcNew(i, wc3bp_hideX, wc3bp_hideY)
        if it != null then
            call wc3bp_CcToBP(pid, it, slot, invul)
        endif
        set it = null
        set u = null
        set src = null
        return true
    endif
    set s = slot - 100 + 6
    // RestoreUnit cung tran voi StoreUnit va unit goc van con -> do kho phu van nam tren unit goc
    if src != null and src != u and GetUnitTypeId(src) != 0 then
        set u = null
        set src = null
        set old = null
        return true
    endif
    // mon cu cua ban ghi (cung tran) con ton tai: dang o tren unit khac / trong Balo -> bo qua (khong tao lai)
    if old != null and GetItemTypeId(old) != 0 then
        if IsItemOwned(old) or wc3bp_CcInBP(old) then
            set u = null
            set src = null
            set old = null
            return true
        endif
    endif
    if u != null and GetUnitTypeId(u) != 0 and not wc3bp_HasExt(u) and wc3bp_ccTicks - wc3bp_ccQw[i] < wc3bp_CC_WAIT then
        set u = null
        set src = null
        set old = null
        return false
    endif
    // nam duoi dat (unit goc bi xoa): chi xoa khi dung la mon cu (cung loai, so lan dung, user data, ten, dang hien, khong thuoc Balo)
    // -> handle bi tai su dung cho mon khac thi khong xoa nham. Chi xoa khi da san sang tao lai.
    if wc3bp_ccQsame[i] and wc3bp_ItemAlive(old) then
        if not IsItemOwned(old) and not wc3bp_CcInBP(old) and IsItemVisible(old) and wc3bp_CcSameOld(i, old) then
            // mon da bi doi cho trong luc cho khoi phuc -> khong xoa (co the la mon khac dung lai handle)
            if GetItemX(old) == wc3bp_ccQoldX[i] and GetItemY(old) == wc3bp_ccQoldY[i] then
                call RemoveItem(old)
            endif
        endif
    endif
    set old = null
    if u == null or GetUnitTypeId(u) == 0 then
        set it = wc3bp_CcNew(i, wc3bp_hideX, wc3bp_hideY)
    else
        set it = wc3bp_CcNew(i, GetUnitX(u), GetUnitY(u))
    endif
    if it == null then
        set u = null
        set src = null
        return true
    endif
    // DLL: UnitAddItemToSlotById(u, id, 6..13) gan kho phu native cho hero (neu chua co) va dat item thang vao o
    // (su kien nhat do cua map van chay, giong 6 o chinh khi RestoreUnit; item khong hien ra dat)
    if u != null and GetUnitTypeId(u) != 0 and wc3bp_HasExt(u) and UnitItemInSlot(u, s) != null then
        // v8.31 (review L1): o goc da co do (map cho do luc dau) -> o phu trong khac
        set s = wc3bp_FreeExt(u)
    endif
    if u != null and GetUnitTypeId(u) != 0 and wc3bp_HasExt(u) and s >= 6 and UnitItemInSlot(u, s) == null and UnitAddItemToSlotById(u, wc3bp_ccQt[i], s) then
        // v8.31 (review H3): DLL da nhan mon -> khong bao gio tao ban sao vao Balo (trigger nhat do cua map co the da gop / doi cho mon)
        set got = UnitItemInSlot(u, s)
        if got != null and GetItemTypeId(got) == wc3bp_ccQt[i] then
            call SetItemCharges(got, GetItemCharges(it))
            call SetItemUserData(got, GetItemUserData(it))
            call SetItemPawnable(got, IsItemPawnable(it))
            if GetItemName(got) != GetItemName(it) then
                call BlzSetItemName(got, GetItemName(it))
            endif
            call SetItemInvulnerable(got, invul)
        endif
        call RemoveItem(it)
        set wc3bp_ccNE[pid] = wc3bp_ccNE[pid] + 1
        set it = null
        set got = null
        set u = null
        set src = null
        return true
    endif
    // khong co DLL / o phu da co do / dat that bai -> vao Balo
    call wc3bp_CcToBP(pid, it, -1, invul)
    set it = null
    set u = null
    set src = null
    return true
endfunction

function wc3bp_CcReport takes integer pid returns nothing
    local string m
    if wc3bp_ccNB[pid] + wc3bp_ccNE[pid] + wc3bp_ccNS[pid] + wc3bp_ccNO[pid] == 0 then
        return
    endif
    set m = "|cffe8c46a[Balo]|r Mang sang chapter: " + I2S(wc3bp_ccNB[pid]) + " món vào Balo, " + I2S(wc3bp_ccNE[pid]) + " món vào Kho phụ."
    if wc3bp_ccNO[pid] > 0 then
        set m = m + " " + I2S(wc3bp_ccNO[pid]) + " món để dưới đất cạnh Hero (Balo đầy)."
    endif
    call DisplayTimedTextToPlayer(Player(pid), 0, 0, 12.0, m)
    if wc3bp_ccNS[pid] > 0 then
        set m = "|cffe8c46a[Balo]|r |cffff7777Bỏ qua " + I2S(wc3bp_ccNS[pid]) + " món không có trong chapter này:|r " + wc3bp_ccSk[pid]
        if wc3bp_ccNS[pid] > 6 then
            set m = m + ", ..."
        endif
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 12.0, m)
    endif
    set wc3bp_ccNB[pid] = 0
    set wc3bp_ccNE[pid] = 0
    set wc3bp_ccNS[pid] = 0
    set wc3bp_ccNO[pid] = 0
    set wc3bp_ccSk[pid] = ""
endfunction

function wc3bp_CcTick takes nothing returns nothing
    local integer i = 0
    local integer j = 0
    local integer done = 0
    set wc3bp_ccTicks = wc3bp_ccTicks + 1
    // v8.32 (review #2): bang item trong Balo, lap 1 lan cho ca nhip (luong rieng)
    set wc3bp_ccBOn = false
    if wc3bp_ccQn > 0 then
        if wc3bp_ccBH == null then
            set wc3bp_ccBH = InitHashtable()
        endif
        call ExecuteFunc("wc3bp_CcMarkBP")
    endif
    loop
        // v8.31 (review M2): toi da 12 mon moi lan (v8.32: 24 -> 12), tranh vuot gioi han thao tac; mon da tao duoc go khoi hang doi ngay
        exitwhen i >= wc3bp_ccQn or done >= 12
        // 0.5 s dau: de trigger cua map xu ly hero vua khoi phuc xong
        if wc3bp_ccQold[i] != null then
            if not wc3bp_ItemAlive(wc3bp_ccQold[i]) then
                set wc3bp_ccQold[i] = null
            endif
        endif
        if wc3bp_ccTicks - wc3bp_ccQw[i] < 2 then
            if j != i then
                call wc3bp_CcCopy(i, j)
            endif
            set j = j + 1
        elseif not wc3bp_CcTry(i) then
            if j != i then
                call wc3bp_CcCopy(i, j)
            endif
            set j = j + 1
        endif
        set done = done + 1
        set i = i + 1
    endloop
    set wc3bp_ccBOn = false
    // phan chua xet toi trong lan nay: giu nguyen
    loop
        exitwhen i >= wc3bp_ccQn
        if j != i then
            call wc3bp_CcCopy(i, j)
        endif
        set j = j + 1
        set i = i + 1
    endloop
    loop
        exitwhen i <= j
        set i = i - 1
        set wc3bp_ccQu[i] = null
        set wc3bp_ccQsrc[i] = null
        set wc3bp_ccQold[i] = null
    endloop
    set wc3bp_ccQn = j
    if j == 0 then
        call PauseTimer(wc3bp_ccTmr)
        set i = 0
        loop
            exitwhen i >= bj_MAX_PLAYERS
            call wc3bp_CcReport(i)
            set i = i + 1
        endloop
    endif
endfunction

function wc3bp_CcRestore takes nothing returns nothing
    local gamecache gc = wc3bp_ccCache
    local unit u = wc3bp_ccUnit
    local string mx = "wc3mm#x#" + wc3bp_ccMk
    local string bm = "wc3mm#b#" + wc3bp_ccMk
    local string key = wc3bp_ccKey
    local integer h = StringHash(wc3bp_ccMk + "|" + key)
    local boolean fresh
    local integer pid
    local integer k = 0
    local integer n
    local string b
    local integer q0 = wc3bp_ccQn
    local boolean same = false
    local item old = null
    if gc == null or u == null or GetUnitTypeId(u) == 0 or not HaveStoredInteger(gc, mx, key + "#v") then
        set gc = null
        set u = null
        return
    endif
    set pid = GetPlayerId(GetOwningPlayer(u))
    if not wc3bp_CcUser(pid) then
        set gc = null
        set u = null
        return
    endif
    if wc3mm_ht == null then
        set wc3mm_ht = InitHashtable()
    endif
    // ban ghi luu trong chinh tran nay (cung the he) -> giu user data; qua chapter / choi lai -> bo user data
    set same = wc3bp_ccGen != 0 and HaveStoredInteger(gc, mx, key + "#g") and GetStoredInteger(gc, mx, key + "#g") == wc3bp_ccGen
    if not LoadBoolean(wc3mm_ht, StringHash("wc3bp#ccD"), h) then
        call SaveBoolean(wc3mm_ht, StringHash("wc3bp#ccD"), h, true)
        loop
            exitwhen k >= wc3mm_INV_EXT
            set old = null
            if same then
                set old = LoadItemHandle(wc3mm_ht, StringHash("wc3bp#ccI" + I2S(k)), h)
            endif
            call wc3bp_CcEnq(gc, mx, key + "#" + I2S(k), u, LoadUnitHandle(wc3mm_ht, StringHash("wc3bp#ccU"), h), old, pid, 100 + k, same)
            set k = k + 1
        endloop
    endif
    // v8.31 (review H1): Balo luu theo tung ban ghi hero; ban ghi luu trong chinh tran nay (cung the he) -> Balo hien tai la ban moi nhat, khong khoi phuc
    if not wc3bp_ccBpDone[pid] and IsUnitType(u, UNIT_TYPE_HERO) and HaveStoredInteger(gc, bm, key + "#n") and (not HaveStoredInteger(gc, mx, key + "#g") or GetStoredInteger(gc, mx, key + "#g") != wc3bp_ccGen) then
        set wc3bp_ccBpDone[pid] = true
        set n = GetStoredInteger(gc, bm, key + "#n")
        set k = 0
        loop
            exitwhen k >= n or k >= wc3bp_SLOTS
            set b = key + "#" + I2S(k)
            call wc3bp_CcEnq(gc, bm, b, null, null, null, pid, GetStoredInteger(gc, bm, b + "#s"), same)
            set k = k + 1
        endloop
    endif
    // v8.40: tao lai unit trong Kho Unit (1 lan / nguoi choi / tran; bo qua ban ghi luu trong chinh tran nay)
    call ExecuteFunc("wc3uv_CcRestore")
    if wc3bp_ccQn > q0 then
        if wc3bp_ccTmr == null then
            set wc3bp_ccTmr = CreateTimer()
        endif
        // chi khoi dong lai khi hang doi dang rong (timer tam dung); khong dat lai wc3bp_ccTicks (moc cho cua tung mon: wc3bp_ccQw)
        if q0 == 0 then
            call TimerStart(wc3bp_ccTmr, 0.25, true, function wc3bp_CcTick)
        endif
    endif
    set gc = null
    set u = null
    set old = null
endfunction

function wc3bp_Init takes nothing returns nothing
    local trigger k = CreateTrigger()
    local trigger c = CreateTrigger()
    local trigger o = CreateTrigger()
    local trigger s = CreateTrigger()
    local trigger ds = CreateTrigger()
    local trigger e = CreateTrigger()
    local trigger b = CreateTrigger()
    local trigger qp = CreateTrigger()
    local integer i = 0
    local rect wb = GetWorldBounds()
    // cho an item cua Balo: goc duoi-trai ngoai vung choi (khac goc do chi so wc3mm_probeX/Y o goc tren-phai)
    set wc3bp_hideX = GetRectMinX(wb) + 96.0
    set wc3bp_hideY = GetRectMinY(wb) + 96.0
    call RemoveRect(wb)
    set wb = null
    if wc3mm_ht == null then
        set wc3mm_ht = InitHashtable()
    endif
    if wc3bp_ph == null then
        set wc3bp_ph = InitHashtable()
    endif
    set wc3bp_grp = CreateGroup()
    set wc3bp_kickTmr = CreateTimer()
    set wc3bp_buyTmr = CreateTimer()
    loop
        exitwhen i >= bj_MAX_PLAYERS
        // v8.12: KHONG dang ky phim F6 nua (trung Quick Save cua mot so map) -> mo Balo bang nut "Balo X/90" / -balo / -bp
        set wc3mm_bpBtnOff[i] = true
        set wc3bp_btnCnt[i] = -1
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-balo", true)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-bp", true)
        call TriggerRegisterPlayerChatEvent(qp, Player(i), "-nhat", true)
        set wc3bp_delOn[i] = false
        call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_ORDER, null)
        call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER, null)
        call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_POINT_ORDER, null)
        call TriggerRegisterPlayerUnitEvent(s, Player(i), EVENT_PLAYER_UNIT_SELECTED, null)
        call TriggerRegisterPlayerUnitEvent(ds, Player(i), EVENT_PLAYER_UNIT_DESELECTED, null)
        call BlzTriggerRegisterPlayerKeyEvent(e, Player(i), OSKEY_ESCAPE, 0, true)
        set wc3bp_page[i] = 0
        set wc3bp_sel[i] = -1
        set wc3bp_hov[i] = -1
        set wc3bp_status[i] = "Nút Balo (F7 > Tiện ích) / -balo: bật/tắt Balo · Sắp xếp: đồ bán được trước, tên A-Z · -nhat: nhặt đồ quanh Hero"
        set wc3bp_shopArm[i] = false
        set i = i + 1
    endloop
    // cua hang ban item: su kien thuoc chu cua hang (Neutral Passive / dong minh / chinh minh)
    set i = 0
    loop
        exitwhen i >= bj_MAX_PLAYER_SLOTS
        call TriggerRegisterPlayerUnitEvent(b, Player(i), EVENT_PLAYER_UNIT_SELL_ITEM, null)
        set i = i + 1
    endloop
    // v8.12: trigger k (F6) khong con su kien nao
    call TriggerAddAction(k, function wc3bp_OnKey)
    // v8.12: bao cho F7 (wc3mm) biet co module Balo -> nut "Nut Balo: BAT / TAT" (act 666) goi duoc wc3bp_BtnToggleReq
    set wc3mm_bpReady = true
    call TriggerAddAction(c, function wc3bp_OnChat)
    call TriggerAddAction(o, function wc3bp_OnOrder)
    call TriggerAddAction(s, function wc3bp_OnSelect)
    call TriggerAddAction(ds, function wc3bp_OnDeselect)
    call TriggerAddAction(e, function wc3bp_OnEsc)
    call TriggerAddAction(b, function wc3bp_OnSell)
    call TriggerAddAction(qp, function wc3bp_OnPickChat)
    // v8.29: bang ky tu sap xep (luong rieng)
    call ExecuteFunc("wc3bp_SrtInit")
    call TimerStart(CreateTimer(), 0.05, true, function wc3bp_PkTick)
    call TimerStart(CreateTimer(), 0.05, true, function wc3bp_SellTick)
    call TimerStart(CreateTimer(), 0.25, true, function wc3bp_Tick)
    // UI sau wc3mm_BuildUI (0.0s, nap TOC), wc3mm_InvBuildUI (0.05s), wc3cg_BuildUI (0.10s)
    set wc3mm_uiBackpackTimer = CreateTimer()
    call TimerStart(wc3mm_uiBackpackTimer, 0.15, false, function wc3bp_BuildUI)
    set k = null
    set c = null
    set o = null
    set s = null
    set ds = null
    set e = null
    set b = null
    set qp = null
endfunction

// ---------------------------------------------------------------------------
// v8.17: F7 (Mod Menu) / F8 (So Tay Ghep Do) dang mo -> an thanh kho phu 8 o (+ tooltip), nut nho "Balo X/90",
// "Kho X/90" (+ tooltip) va dong bang Balo / Kho Unit 90 o neu dang mo, de chung khong de len F7 / F8 va khong an click.
// Khong doi frame level (gay crash 1.31.1). Dat o cuoi wc3bp (sau wc3mm) ; wc3mm / wc3bp_Open goi qua ExecuteFunc.
// Chi doi frame cua nguoi choi tai cho; co mo/dong la trang thai dong bo.
function wc3mm_SyncModalHudFor takes integer pid returns nothing
    local boolean modal
    local unit u
    local boolean show
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    set modal = wc3mm_IsModalOpen(pid)
    if modal then
        // bang Balo 90 o dang mo -> dong (giong wc3bp_Close)
        if wc3mm_bpOpen[pid] then
            set wc3mm_bpOpen[pid] = false
            set wc3bp_sellOn[pid] = false
            set wc3bp_delOn[pid] = false
            call wc3bp_DelClear(pid)
            set wc3bp_hov[pid] = -1
            if wc3bp_panel != null and GetLocalPlayer() == Player(pid) then
                call BlzFrameSetVisible(wc3bp_panel, false)
            endif
        endif
    endif
    // Kho Unit (wc3uv nam SAU wc3bp; co the khong co trong goi chi F7+Balo+F8): wc3uv_SyncModalHud dong bang 90 o neu modal,
    // va an / hien nut "Kho X/90" theo co. Chi goi khi wc3uv_Init da chay (wc3mm_uvReady).
    if wc3mm_uvReady then
        set wc3mm_modalPid = pid
        call ExecuteFunc("wc3uv_SyncModalHud")
    endif
    if GetLocalPlayer() != Player(pid) then
        return
    endif
    // nut nho "Balo X/90" / "Kho X/90": theo co bat/tat cua F7 > Tien ich, luon an khi F7 / F8 mo
    if wc3bp_toggle != null then
        call BlzFrameSetVisible(wc3bp_toggle, (not wc3mm_bpBtnOff[pid]) and (not modal))
        if (modal or wc3mm_bpBtnOff[pid]) and wc3bp_tip != null then
            call BlzFrameSetVisible(wc3bp_tip, false)
        endif
    endif
    // thanh kho phu 8 o (+ tooltip)
    if wc3mm_invUIReady and wc3mm_invPanel != null then
        if modal then
            set show = false
        else
            // dieu kien hien binh thuong giong wc3mm_InvHero / wc3mm_InvRender
            set u = wc3mm_GetSelRO(pid)
            set show = false
            if u != null then
                set show = GetOwningPlayer(u) == Player(pid) and UnitInventorySize(u) == 6 + wc3mm_INV_EXT
            endif
        endif
        set wc3mm_invShown = show
        call BlzFrameSetVisible(wc3mm_invPanel, show)
        if (not show) and wc3mm_invTip != null then
            call BlzFrameSetVisible(wc3mm_invTip, false)
        endif
    endif
    set u = null
endfunction

// dich ExecuteFunc tu wc3mm (wc3mm_SyncModalHudReq)
function wc3mm_SyncModalHud takes nothing returns nothing
    local integer pid = wc3mm_modalPid
    set wc3mm_modalPid = -1
    call wc3mm_SyncModalHudFor(pid)
endfunction

function wc3sl_ResetBP takes nothing returns nothing
    local integer i
    if wc3mm_uiBackpackTimer != null then
        call DestroyTimer(wc3mm_uiBackpackTimer)
        set wc3mm_uiBackpackTimer = null
    endif
    if wc3bp_clickTrig != null then
        call DestroyTrigger(wc3bp_clickTrig)
        set wc3bp_clickTrig = null
    endif
    if wc3bp_hoverTrig != null then
        call DestroyTrigger(wc3bp_hoverTrig)
        set wc3bp_hoverTrig = null
    endif
    set wc3bp_panel = null
    set wc3bp_title = null
    set wc3bp_selIcon = null
    set wc3bp_selName = null
    set wc3bp_selInfo = null
    set wc3bp_body = null
    set wc3bp_heroTxt = null
    set wc3bp_hint = null
    set wc3bp_statusTxt = null
    set wc3bp_sellBtn = null
    set wc3bp_delBtn = null
    set wc3bp_delOkBtn = null
    set wc3bp_pickBtn = null
    set wc3bp_toggle = null
    set wc3bp_tip = null
    set wc3bp_tipTxt = null
    set i = 0
    loop
        exitwhen i >= 3
        set wc3bp_pageBtn[i] = null
        set wc3bp_actBtn[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= wc3bp_PER_PAGE
        set wc3bp_sBg[i] = null
        set wc3bp_sIcon[i] = null
        set wc3bp_sBtn[i] = null
        set wc3bp_sSel[i] = null
        set wc3bp_sChg[i] = null
        set wc3bp_sDel[i] = null
        set wc3bp_sDelX[i] = null
        set i = i + 1
    endloop
    set i = 100
    loop
        exitwhen i >= 100 + 6 + wc3mm_INV_EXT
        set wc3bp_sBg[i] = null
        set wc3bp_sIcon[i] = null
        set wc3bp_sBtn[i] = null
        set wc3bp_sSel[i] = null
        set wc3bp_sChg[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set wc3bp_sel[i] = -1
        set wc3bp_hov[i] = -1
        set wc3bp_keyHeld[i] = false
        set wc3bp_sellOn[i] = false
        set wc3bp_delOn[i] = false
        set wc3bp_btnCnt[i] = -1
        set i = i + 1
    endloop
endfunction
