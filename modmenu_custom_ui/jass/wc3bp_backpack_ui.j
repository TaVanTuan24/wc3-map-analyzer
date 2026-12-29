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
            call BlzFrameSetVisible(wc3bp_sSel[k], wc3bp_sel[pid] == pg * wc3bp_PER_PAGE + k)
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
            if IsItemPawnable(d) then
                set pr = wc3bp_Price(d)
                if pr > 0 then
                    set body = "|cffffd700Giá bán: " + I2S(pr) + " vàng|r|n" + body
                endif
            endif
            call BlzFrameSetText(wc3bp_body, body)
        endif
        if wc3bp_sellOn[pid] then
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
        call wc3bp_Msg(pid, "Kho chính + kho phụ đầy: đã cất |cffffd700" + GetItemName(it) + "|r vào Balo (" + I2S(wc3bp_Count(pid)) + "/90). Mở bằng nút Balo (bật trong F7 > Tiện ích) hoặc gõ -balo.")
        call wc3bp_Render(pid)
        return true
    endif
    return false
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
        call wc3bp_Compact(pid)
        set wc3bp_sel[pid] = -1
        call wc3bp_Msg(pid, "Đã sắp xếp Balo (" + I2S(wc3bp_Count(pid)) + "/90).")
    elseif a == 3 then
        set wc3bp_sellOn[pid] = not wc3bp_sellOn[pid]
        set wc3bp_sel[pid] = -1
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
    set wc3bp_body = wc3bp_MkText("WC3MM_TooltipBody", "", 0.300, -0.096, 0.296, 0.136)
    set wc3bp_actBtn[0] = wc3bp_MkBtn("WC3MM_ActionButton", "-> Kho chính", 0.300, -0.240, 0.096, 0.026, 20)
    set wc3bp_actBtn[1] = wc3bp_MkBtn("WC3MM_ActionButton", "-> Kho phụ", 0.400, -0.240, 0.096, 0.026, 21)
    set wc3bp_actBtn[2] = wc3bp_MkBtn("WC3MM_ActionButton", "Thả ra đất", 0.500, -0.240, 0.096, 0.026, 22)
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

function wc3bp_Init takes nothing returns nothing
    local trigger k = CreateTrigger()
    local trigger c = CreateTrigger()
    local trigger o = CreateTrigger()
    local trigger s = CreateTrigger()
    local trigger ds = CreateTrigger()
    local trigger e = CreateTrigger()
    local trigger b = CreateTrigger()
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
        call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_ORDER, null)
        call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER, null)
        call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_POINT_ORDER, null)
        call TriggerRegisterPlayerUnitEvent(s, Player(i), EVENT_PLAYER_UNIT_SELECTED, null)
        call TriggerRegisterPlayerUnitEvent(ds, Player(i), EVENT_PLAYER_UNIT_DESELECTED, null)
        call BlzTriggerRegisterPlayerKeyEvent(e, Player(i), OSKEY_ESCAPE, 0, true)
        set wc3bp_page[i] = 0
        set wc3bp_sel[i] = -1
        set wc3bp_hov[i] = -1
        set wc3bp_status[i] = "Nút Balo (F7 > Tiện ích) / -balo: bật/tắt Balo · Sắp xếp: dồn đồ lên đầu"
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
            set u = wc3mm_GetSel(pid)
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
        set wc3bp_btnCnt[i] = -1
        set i = i + 1
    endloop
endfunction
