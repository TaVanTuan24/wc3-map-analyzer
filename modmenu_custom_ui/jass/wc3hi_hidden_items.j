// ============================================================================
// wc3hi - Bang Tim Do An (Hidden Item Finder) - v8.55 (UI kieu Balo: luoi o item + cot chi tiet, re chuot = chi so item)
// DLL (wc3_inv18.dll) doc war3map.j tu file .w3x cua tran (MPQ), parse bang roi do
// cua tung vat pha huy / don vi, tra ve JASS qua cau 7826000+ (UnitDropItemSlot + UnitInventorySize).
// Panel chi la UI + camera/ping cuc bo (GetLocalPlayer) -> an toan desync, khong doi gameplay.
// ============================================================================

function wc3hi_Bridge takes integer qcode returns integer
    call UnitDropItemSlot(null, null, qcode)
    return UnitInventorySize(null)
endfunction

function wc3hi_Icon takes integer raw returns string
    local string s = BlzGetAbilityIcon(raw)
    if s == null or s == "" then
        return wc3hi_DEFICON
    endif
    return s
endfunction

function wc3hi_DestEnum takes nothing returns nothing
    if GetDestructableTypeId(GetEnumDestructable()) == wc3hi_qType and GetWidgetLife(GetEnumDestructable()) > 0.405 then
        set wc3hi_alive = true
    endif
endfunction

function wc3hi_KillEnum takes nothing returns nothing
    if GetDestructableTypeId(GetEnumDestructable()) == wc3hi_qType and GetWidgetLife(GetEnumDestructable()) > 0.405 then
        call KillDestructable(GetEnumDestructable())
    endif
endfunction

function wc3hi_IsAlive takes integer kind, integer raw, real x, real y returns boolean
    local unit u
    set wc3hi_alive = false
    set wc3hi_qType = raw
    call SetRect(wc3hi_rc, x - 96.0, y - 96.0, x + 96.0, y + 96.0)
    if kind == 1 then
        call EnumDestructablesInRect(wc3hi_rc, null, function wc3hi_DestEnum)
    else
        call GroupEnumUnitsInRect(wc3hi_grp, wc3hi_rc, null)
        loop
            set u = FirstOfGroup(wc3hi_grp)
            exitwhen u == null
            if GetUnitTypeId(u) == raw and GetWidgetLife(u) > 0.405 then
                set wc3hi_alive = true
            endif
            call GroupRemoveUnit(wc3hi_grp, u)
        endloop
    endif
    return wc3hi_alive
endfunction

// Sap xep theo khoang cach toi tam camera (cuc bo, chi dung de hien thi). Counting sort theo bucket.
function wc3hi_BuildOrder takes nothing returns nothing
    local integer i = 0
    local integer b
    local real cx = GetCameraTargetPositionX()
    local real cy = GetCameraTargetPositionY()
    local real dx
    local real dy
    local real dmax = 1.0
    loop
        exitwhen i >= wc3hi_n
        set dx = wc3hi_x[i] - cx
        set dy = wc3hi_y[i] - cy
        set wc3hi_dist[i] = SquareRoot(dx * dx + dy * dy)
        if wc3hi_dist[i] > dmax then
            set dmax = wc3hi_dist[i]
        endif
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i > wc3hi_NB
        set wc3hi_cnt[i] = 0
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= wc3hi_n
        set b = R2I(wc3hi_dist[i] / dmax * (wc3hi_NB - 1))
        if b < 0 then
            set b = 0
        endif
        if b > wc3hi_NB - 1 then
            set b = wc3hi_NB - 1
        endif
        set wc3hi_bucket[i] = b
        set wc3hi_cnt[b] = wc3hi_cnt[b] + 1
        set i = i + 1
    endloop
    set i = 1
    set wc3hi_pos[0] = 0
    loop
        exitwhen i >= wc3hi_NB
        set wc3hi_pos[i] = wc3hi_pos[i - 1] + wc3hi_cnt[i - 1]
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= wc3hi_n
        set b = wc3hi_bucket[i]
        set wc3hi_order[wc3hi_pos[b]] = i
        set wc3hi_pos[b] = wc3hi_pos[b] + 1
        set i = i + 1
    endloop
endfunction

// ---------------------------------------------------------------------------
// UI helpers. Moi frame duoc neo 2 diem (TOPLEFT + BOTTOMRIGHT) nen kich thuoc lay
// tu diem neo; BlzFrameSetScale chi doi co chu, khong lam lech vung bam.
// ---------------------------------------------------------------------------

// Neo theo goc tren-trai cua panel: x, y tinh tu goc tren-trai (y duong = di xuong).
function wc3hi_PlaceT takes framehandle f, real x, real y, real w, real h returns nothing
    call BlzFrameClearAllPoints(f)
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3hi_panel, FRAMEPOINT_TOPLEFT, x, -y)
    call BlzFrameSetPoint(f, FRAMEPOINT_BOTTOMRIGHT, wc3hi_panel, FRAMEPOINT_TOPLEFT, x + w, -(y + h))
endfunction

// Neo theo goc duoi-trai cua panel: x tu mep trai, yb tu mep duoi (y duong = di len).
// Panel co gian chieu cao thi hang nut + dong trang thai tu dong di theo mep duoi.
function wc3hi_PlaceB takes framehandle f, real x, real yb, real w, real h returns nothing
    call BlzFrameClearAllPoints(f)
    call BlzFrameSetPoint(f, FRAMEPOINT_BOTTOMLEFT, wc3hi_panel, FRAMEPOINT_BOTTOMLEFT, x, yb)
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPRIGHT, wc3hi_panel, FRAMEPOINT_BOTTOMLEFT, x + w, yb + h)
endfunction

function wc3hi_MkText takes string name, integer ctx, real scale, textaligntype horz returns framehandle
    local framehandle f = BlzCreateFrameByType("TEXT", name, wc3hi_panel, "", ctx)
    call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, horz)
    call BlzFrameSetScale(f, scale)
    call BlzFrameSetEnable(f, false)
    set wc3hi_tmpF = f
    set f = null
    return wc3hi_tmpF
endfunction

function wc3hi_MkFill takes string name, integer ctx, string tex, integer alpha returns framehandle
    local framehandle f = BlzCreateFrameByType("BACKDROP", name, wc3hi_panel, "", ctx)
    call BlzFrameSetTexture(f, tex, 0, true)
    call BlzFrameSetAlpha(f, alpha)
    call BlzFrameSetEnable(f, false)
    set wc3hi_tmpF = f
    set f = null
    return wc3hi_tmpF
endfunction

function wc3hi_MkBtn takes string label, integer act returns framehandle
    local framehandle f = BlzCreateFrame("ScriptDialogButton", wc3hi_panel, 0, 0)
    call BlzFrameSetText(f, label)
    call BlzTriggerRegisterFrameEvent(wc3hi_clickTrig, f, FRAMEEVENT_CONTROL_CLICK)
    call SaveInteger(wc3mm_ht, GetHandleId(f), 1, act)
    set wc3hi_tmpF = f
    set f = null
    return wc3hi_tmpF
endfunction

// Co chieu cao panel theo so dong vr (chi goi trong ngu canh cuc bo).
function wc3hi_SetRowsShown takes integer vr returns nothing
    call BlzFrameSetSize(wc3hi_panel, wc3hi_W, wc3hi_LISTTOP + vr * wc3hi_RH + wc3hi_FOOT)
endfunction

function wc3hi_ShowHeader takes boolean b returns nothing
    call BlzFrameSetVisible(wc3hi_hdrName, b)
    call BlzFrameSetVisible(wc3hi_hdrSrc, b)
    call BlzFrameSetVisible(wc3hi_hdrDist, b)
    call BlzFrameSetVisible(wc3hi_hdrLine, b)
endfunction

// ---------------------------------------------------------------------------
// v8.55: giao dien kieu Balo (cung khung WC3MM_Panel 0.62 x 0.40, cung vi tri, cung o item 0.040 / buoc 0.044,
// cung nut WC3MM_ActionButton / WC3MM_CloseButton, cung cot chi tiet ben phai). Toa do (x, y) tinh tu goc
// tren-trai panel, y duong = di xuong (wc3hi_PlaceT). Khong co wc3mm.toc -> frame thuong (giong Balo).
// ---------------------------------------------------------------------------
function wc3hi_Txt takes string tpl, string txt, real x, real y, real w, real h returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, wc3hi_panel, 0, 0)
    else
        set f = BlzCreateFrameByType("TEXT", "wc3hiText", wc3hi_panel, "", 0)
        if tpl == "WC3MM_LabelCenter" then
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_CENTER)
        elseif tpl == "WC3MM_TooltipBody" then
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_TOP, TEXT_JUSTIFY_LEFT)
        else
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_LEFT)
        endif
    endif
    call wc3hi_PlaceT(f, x, y, w, h)
    call BlzFrameSetEnable(f, false)
    call BlzFrameSetText(f, txt)
    set wc3hi_tmpF = f
    set f = null
    return wc3hi_tmpF
endfunction

function wc3hi_Btn takes string tpl, string txt, real x, real y, real w, real h, integer act returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, wc3hi_panel, 0, 0)
    else
        set f = BlzCreateFrame("ScriptDialogButton", wc3hi_panel, 0, 0)
    endif
    call wc3hi_PlaceT(f, x, y, w, h)
    call BlzFrameSetText(f, txt)
    call BlzTriggerRegisterFrameEvent(wc3hi_clickTrig, f, FRAMEEVENT_CONTROL_CLICK)
    call SaveInteger(wc3mm_ht, GetHandleId(f), 1, act)
    set wc3hi_tmpF = f
    set f = null
    return wc3hi_tmpF
endfunction

// 1 o item giong wc3bp_MkSlot: nen o + icon + nut trong suot (bam / re chuot) + vien sang + so khoang cach.
function wc3hi_MkSlot takes integer k, real x, real y, real sz returns nothing
    local integer ctx = 7600 + k
    if wc3mm_custom then
        set wc3hi_sBg[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3hi_panel, 0, ctx)
        set wc3hi_sIcon[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3hi_panel, 0, ctx + 1000)
        set wc3hi_sBtn[k] = BlzCreateFrame("WC3MM_InvHit", wc3hi_panel, 0, ctx)
        set wc3hi_sSel[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3hi_panel, 0, ctx + 2000)
    else
        set wc3hi_sBg[k] = BlzCreateFrameByType("BACKDROP", "wc3hiBg", wc3hi_panel, "EscMenuBackdrop", 0)
        set wc3hi_sIcon[k] = BlzCreateFrameByType("BACKDROP", "wc3hiIcon", wc3hi_panel, "", 0)
        set wc3hi_sBtn[k] = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3hiSlot", wc3hi_panel, "ScriptDialogButton", 0)
        call BlzFrameSetAlpha(wc3hi_sBtn[k], 0)
        set wc3hi_sSel[k] = BlzCreateFrameByType("BACKDROP", "wc3hiSel", wc3hi_panel, "", 0)
    endif
    call wc3hi_PlaceT(wc3hi_sBg[k], x, y, sz, sz)
    call BlzFrameSetEnable(wc3hi_sBg[k], false)
    call BlzFrameSetPoint(wc3hi_sIcon[k], FRAMEPOINT_TOPLEFT, wc3hi_sBg[k], FRAMEPOINT_TOPLEFT, 0.002, -0.002)
    call BlzFrameSetPoint(wc3hi_sIcon[k], FRAMEPOINT_BOTTOMRIGHT, wc3hi_sBg[k], FRAMEPOINT_BOTTOMRIGHT, -0.002, 0.002)
    call BlzFrameSetEnable(wc3hi_sIcon[k], false)
    call BlzFrameSetVisible(wc3hi_sIcon[k], false)
    call BlzFrameSetAllPoints(wc3hi_sBtn[k], wc3hi_sBg[k])
    call BlzFrameSetText(wc3hi_sBtn[k], "")
    call BlzTriggerRegisterFrameEvent(wc3hi_clickTrig, wc3hi_sBtn[k], FRAMEEVENT_CONTROL_CLICK)
    call BlzTriggerRegisterFrameEvent(wc3hi_hoverTrig, wc3hi_sBtn[k], FRAMEEVENT_MOUSE_ENTER)
    call BlzTriggerRegisterFrameEvent(wc3hi_hoverTrig, wc3hi_sBtn[k], FRAMEEVENT_MOUSE_LEAVE)
    call SaveInteger(wc3mm_ht, GetHandleId(wc3hi_sBtn[k]), 1, 100 + k)
    call BlzFrameSetTexture(wc3hi_sSel[k], "UI\\wc3mm\\slot_hover.tga", 0, true)
    call BlzFrameSetPoint(wc3hi_sSel[k], FRAMEPOINT_TOPLEFT, wc3hi_sBg[k], FRAMEPOINT_TOPLEFT, -0.002, 0.002)
    call BlzFrameSetPoint(wc3hi_sSel[k], FRAMEPOINT_BOTTOMRIGHT, wc3hi_sBg[k], FRAMEPOINT_BOTTOMRIGHT, 0.002, -0.002)
    call BlzFrameSetEnable(wc3hi_sSel[k], false)
    call BlzFrameSetVisible(wc3hi_sSel[k], false)
    set wc3hi_sDist[k] = BlzCreateFrameByType("TEXT", "wc3hiDist", wc3hi_panel, "", 0)
    call BlzFrameSetPoint(wc3hi_sDist[k], FRAMEPOINT_BOTTOMRIGHT, wc3hi_sBg[k], FRAMEPOINT_BOTTOMRIGHT, -0.003, 0.003)
    call BlzFrameSetSize(wc3hi_sDist[k], sz - 0.006, 0.011)
    call BlzFrameSetTextAlignment(wc3hi_sDist[k], TEXT_JUSTIFY_BOTTOM, TEXT_JUSTIFY_RIGHT)
    call BlzFrameSetEnable(wc3hi_sDist[k], false)
    call BlzFrameSetText(wc3hi_sDist[k], "")
    set wc3hi_slotRec[k] = -1
    set wc3hi_slotDead[k] = false
endfunction

// Mo ta mo rong (Ubertip) theo ma item: doc thang object data, khong tao item (khong doi trang thai game).
function wc3hi_Tip takes integer raw returns string
    local string s = BlzGetAbilityExtendedTooltip(raw, 0)
    if s == null or s == "" then
        set s = BlzGetAbilityTooltip(raw, 0)
    endif
    if s == null or s == "" then
        set s = "|cff808080(Map khong co mo ta cho mon nay)|r"
    endif
    return s
endfunction

// Cot chi tiet ben phai (giong Balo): o dang re chuot, khong thi o da bam gan nhat. Chi chay cuc bo.
function wc3hi_RenderDetail takes nothing returns nothing
    local integer pid = GetPlayerId(GetLocalPlayer())
    local integer k = 0
    local integer rec = -1
    local integer hv = wc3hi_hovSlot
    local boolean dead = false
    local string info
    local string body
    local real dx
    local real dy
    if not wc3hi_uiBuilt then
        return
    endif
    loop
        exitwhen k >= wc3hi_SLOTS
        call BlzFrameSetVisible(wc3hi_sSel[k], wc3hi_slotRec[k] >= 0 and (k == hv or wc3hi_slotRec[k] == wc3hi_selRec[pid]))
        set k = k + 1
    endloop
    if hv >= 0 and hv < wc3hi_SLOTS and wc3hi_slotRec[hv] >= 0 then
        set rec = wc3hi_slotRec[hv]
        set dead = wc3hi_slotDead[hv]
    elseif wc3hi_selRec[pid] >= 0 and wc3hi_selRec[pid] < wc3hi_n and wc3hi_loaded then
        set rec = wc3hi_selRec[pid]
        set dead = not wc3hi_IsAlive(wc3hi_srcKind[rec], wc3hi_srcRaw[rec], wc3hi_x[rec], wc3hi_y[rec])
    endif
    if rec < 0 then
        call BlzFrameSetVisible(wc3hi_selIcon, false)
        call BlzFrameSetText(wc3hi_selName, "|cffb8a27aChưa chọn món|r")
        call BlzFrameSetText(wc3hi_selInfo, "")
        call BlzFrameSetText(wc3hi_body, "Rê chuột vào 1 ô để xem chỉ số của món đồ.|nBấm ô = camera bay tới nguồn rơi.")
        return
    endif
    set dx = wc3hi_x[rec] - GetCameraTargetPositionX()
    set dy = wc3hi_y[rec] - GetCameraTargetPositionY()
    call BlzFrameSetTexture(wc3hi_selIcon, wc3hi_Icon(wc3hi_itemRaw[rec]), 0, true)
    call BlzFrameSetVisible(wc3hi_selIcon, true)
    call BlzFrameSetText(wc3hi_selName, "|cffffd700" + GetObjectName(wc3hi_itemRaw[rec]) + "|r")
    set info = "Nguồn: |cffffffff" + GetObjectName(wc3hi_srcRaw[rec]) + "|r · Cách " + I2S(R2I(SquareRoot(dx * dx + dy * dy) / 128.0))
    if dead then
        set info = info + "  |cffff5050(đã phá)|r"
    endif
    call BlzFrameSetText(wc3hi_selInfo, "|cffb8a27a" + info + "|r")
    set body = wc3mm_Fit(wc3hi_Tip(wc3hi_itemRaw[rec]), 60)
    call BlzFrameSetText(wc3hi_body, "|cff80ff80Rơi chắc chắn 100% khi phá / giết nguồn.|r|n" + body)
endfunction

function wc3hi_HideRows takes integer from returns nothing
    local integer k = from
    if not wc3hi_uiBuilt then
        return
    endif
    loop
        exitwhen k >= wc3hi_SLOTS
        call BlzFrameSetVisible(wc3hi_sIcon[k], false)
        call BlzFrameSetVisible(wc3hi_sSel[k], false)
        call BlzFrameSetText(wc3hi_sDist[k], "")
        if wc3hi_hovSlot == k then
            set wc3hi_hovSlot = -1
        endif
        set wc3hi_slotRec[k] = -1
        set wc3hi_slotDead[k] = false
        set k = k + 1
    endloop
endfunction

// Trang thai khong co o nao: an luoi, thong bao nam giua vung luoi.
function wc3hi_ShowMsg takes string s, string status returns nothing
    local integer k = 0
    call wc3hi_HideRows(0)
    loop
        exitwhen k >= wc3hi_SLOTS
        call BlzFrameSetVisible(wc3hi_sBg[k], false)
        set k = k + 1
    endloop
    call BlzFrameSetText(wc3hi_msg, s)
    call BlzFrameSetVisible(wc3hi_msg, true)
    call BlzFrameSetText(wc3hi_info, status)
    call wc3hi_RenderDetail()
endfunction

function wc3hi_Render takes nothing returns nothing
    local integer pid = GetPlayerId(GetLocalPlayer())
    local integer oi
    local integer step
    local integer rec
    local integer base
    local integer skipped = 0
    local integer shown = 0
    local boolean more = false
    local boolean alive
    local real cx
    local real cy
    local real d
    if not wc3hi_uiBuilt or not wc3hi_open[pid] then
        return
    endif
    if wc3hi_filterDead[pid] then
        call BlzFrameSetText(wc3hi_filterBtn, "Lọc: Còn sống")
    else
        call BlzFrameSetText(wc3hi_filterBtn, "Lọc: Tất cả")
    endif
    if wc3hi_sortFar[pid] then
        call BlzFrameSetText(wc3hi_sortBtn, "Xa -> Gần")
    else
        call BlzFrameSetText(wc3hi_sortBtn, "Gần -> Xa")
    endif
    if wc3hi_status == 1 then
        call BlzFrameSetText(wc3hi_title, "Đồ ẩn |cffb8a27a(F11)|r")
        call wc3hi_ShowMsg("|cffd0d0d0Đang đọc bảng rơi đồ...|r", "")
        return
    endif
    if wc3hi_status == 3 then
        call BlzFrameSetText(wc3hi_title, "Đồ ẩn |cffb8a27a(F11)|r")
        call wc3hi_ShowMsg("|cffff8080Map này không đọc được bảng rơi đồ|r", "")
        return
    endif
    if not wc3hi_loaded then
        return
    endif
    call BlzFrameSetText(wc3hi_title, "Đồ ẩn |cffb8a27a(F11)|r  |cffffffff" + I2S(wc3hi_n) + " món|r")
    if wc3hi_n == 0 then
        call wc3hi_ShowMsg("|cffffcc00Map này không có món nào rơi chắc chắn 100%|r", "|cffb0b0b00 món|r")
        return
    endif
    call wc3hi_BuildOrder()
    set cx = GetCameraTargetPositionX()
    set cy = GetCameraTargetPositionY()
    set base = wc3hi_page[pid] * wc3hi_SLOTS
    if wc3hi_sortFar[pid] then
        set oi = wc3hi_n - 1
        set step = -1
    else
        set oi = 0
        set step = 1
    endif
    loop
        exitwhen oi < 0 or oi >= wc3hi_n or more
        set rec = wc3hi_order[oi]
        set oi = oi + step
        set alive = wc3hi_IsAlive(wc3hi_srcKind[rec], wc3hi_srcRaw[rec], wc3hi_x[rec], wc3hi_y[rec])
        if alive or not wc3hi_filterDead[pid] then
            if skipped < base then
                set skipped = skipped + 1
            elseif shown >= wc3hi_SLOTS then
                set more = true
            else
                set d = SquareRoot((wc3hi_x[rec] - cx) * (wc3hi_x[rec] - cx) + (wc3hi_y[rec] - cy) * (wc3hi_y[rec] - cy))
                call BlzFrameSetTexture(wc3hi_sIcon[shown], wc3hi_Icon(wc3hi_itemRaw[rec]), 0, true)
                if alive then
                    call BlzFrameSetAlpha(wc3hi_sIcon[shown], 255)
                    call BlzFrameSetText(wc3hi_sDist[shown], I2S(R2I(d / 128.0)))
                else
                    call BlzFrameSetAlpha(wc3hi_sIcon[shown], 90)
                    call BlzFrameSetText(wc3hi_sDist[shown], "|cffff5050x|r")
                endif
                call BlzFrameSetVisible(wc3hi_sBg[shown], true)
                call BlzFrameSetVisible(wc3hi_sIcon[shown], true)
                set wc3hi_slotRec[shown] = rec
                set wc3hi_slotDead[shown] = not alive
                set shown = shown + 1
            endif
        endif
    endloop
    call wc3hi_HideRows(shown)
    if shown == 0 then
        if wc3hi_page[pid] > 0 then
            call wc3hi_ShowMsg("|cffd0d0d0Hết danh sách - bấm < Trước|r", "Trang " + I2S(wc3hi_page[pid] + 1))
        else
            call wc3hi_ShowMsg("|cffd0d0d0Không còn nguồn nào chưa phá|r", "|cffb0b0b0Bấm 'Lọc' để xem tất cả|r")
        endif
        return
    endif
    set oi = shown
    loop
        exitwhen oi >= wc3hi_SLOTS
        call BlzFrameSetVisible(wc3hi_sBg[oi], true)
        set oi = oi + 1
    endloop
    call BlzFrameSetVisible(wc3hi_msg, false)
    if more then
        call BlzFrameSetText(wc3hi_info, "Trang " + I2S(wc3hi_page[pid] + 1) + " · còn trang sau (Sau >) · " + I2S(wc3hi_n) + " món trong map")
    else
        call BlzFrameSetText(wc3hi_info, "Trang " + I2S(wc3hi_page[pid] + 1) + " · " + I2S(wc3hi_n) + " món trong map")
    endif
    call wc3hi_RenderDetail()
endfunction

// Hover: chi doi hien thi o may cua nguoi dang re chuot (vien sang + cot chi tiet).
function wc3hi_OnHover takes nothing returns nothing
    local framehandle f = BlzGetTriggerFrame()
    local integer k = LoadInteger(wc3mm_ht, GetHandleId(f), 1) - 100
    local boolean enter = BlzGetTriggerFrameEvent() == FRAMEEVENT_MOUSE_ENTER
    set f = null
    if k < 0 or k >= wc3hi_SLOTS or GetLocalPlayer() != GetTriggerPlayer() then
        return
    endif
    if enter then
        set wc3hi_hovSlot = k
    elseif wc3hi_hovSlot == k then
        set wc3hi_hovSlot = -1
    endif
    call wc3hi_RenderDetail()
endfunction

function wc3hi_OnClick takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local framehandle f = BlzGetTriggerFrame()
    local integer act = LoadInteger(wc3mm_ht, GetHandleId(f), 1)
    local integer rec
    if not wc3hi_uiBuilt then
        set f = null
        return
    endif
    call BlzFrameSetEnable(f, false)
    call BlzFrameSetEnable(f, true)
    if act == 1 then
        set wc3hi_open[pid] = false
        if GetLocalPlayer() == Player(pid) then
            call wc3hi_HideRows(0)
            call BlzFrameSetVisible(wc3hi_panel, false)
        endif
    elseif act == 2 then
        if wc3hi_page[pid] > 0 then
            set wc3hi_page[pid] = wc3hi_page[pid] - 1
        endif
    elseif act == 3 then
        set wc3hi_page[pid] = wc3hi_page[pid] + 1
    elseif act == 4 then
        set wc3hi_filterDead[pid] = not wc3hi_filterDead[pid]
        set wc3hi_page[pid] = 0
    elseif act == 5 then
        set wc3hi_sortFar[pid] = not wc3hi_sortFar[pid]
        set wc3hi_page[pid] = 0
    elseif act >= 100 and act < 100 + wc3hi_SLOTS then
        // slotRec chi co nghia o may nguoi bam (sap theo camera cuc bo) -> moi xu ly trong khoi cuc bo.
        if GetLocalPlayer() == Player(pid) then
            set rec = wc3hi_slotRec[act - 100]
            if rec >= 0 then
                set wc3hi_selRec[pid] = rec
                call PanCameraToTimed(wc3hi_x[rec], wc3hi_y[rec], 0.5)
                call PingMinimapEx(wc3hi_x[rec], wc3hi_y[rec], 3.0, 255, 220, 40, false)
            endif
        endif
    endif
    set f = null
    call wc3hi_Render()
endfunction

// v8.55: bo cuc giong Balo (wc3bp_BuildUI): panel 0.62 x 0.40 tai (0.09, 0.585), tieu de + nut tren hang dau,
// luoi 6 x 5 o 0.040 (buoc 0.044) ben trai, cot chi tiet ben phai, goi y + trang thai ben duoi.
function wc3hi_BuildUI takes nothing returns nothing
    local integer k = 0
    local framehandle h
    if wc3hi_uiBuilt then
        return
    endif
    if not wc3mm_custom then
        set wc3mm_custom = BlzLoadTOCFile("UI\\wc3mm.toc")
    endif
    if wc3mm_ht == null then
        set wc3mm_ht = InitHashtable()
    endif
    set wc3hi_par = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    if wc3mm_custom then
        set wc3hi_panel = BlzCreateFrame("WC3MM_Panel", wc3hi_par, 0, 0)
    else
        set wc3hi_panel = BlzCreateFrameByType("BACKDROP", "wc3hiPanel", wc3hi_par, "EscMenuBackdrop", 0)
    endif
    call BlzFrameSetAbsPoint(wc3hi_panel, FRAMEPOINT_TOPLEFT, 0.09, 0.585)
    call BlzFrameSetSize(wc3hi_panel, 0.62, 0.40)
    // ---- tieu de: Do an (F11) N mon | < Truoc | Sau > | Gan -> Xa | Loc | X
    if wc3mm_custom then
        set h = BlzCreateFrame("WC3MM_Header", wc3hi_panel, 0, 0)
        call wc3hi_PlaceT(h, 0.014, 0.014, 0.592, 0.032)
        call BlzFrameSetEnable(h, false)
    endif
    set wc3hi_title = wc3hi_Txt("WC3MM_Title", "Đồ ẩn |cffb8a27a(F11)|r", 0.026, 0.019, 0.150, 0.022)
    set wc3hi_prevBtn = wc3hi_Btn("WC3MM_ActionButton", "< Trước", 0.184, 0.017, 0.062, 0.026, 2)
    set wc3hi_nextBtn = wc3hi_Btn("WC3MM_ActionButton", "Sau >", 0.250, 0.017, 0.062, 0.026, 3)
    set wc3hi_sortBtn = wc3hi_Btn("WC3MM_ActionButton", "Gần -> Xa", 0.316, 0.017, 0.080, 0.026, 5)
    set wc3hi_filterBtn = wc3hi_Btn("WC3MM_ActionButton", "Lọc: Còn sống", 0.400, 0.017, 0.106, 0.026, 4)
    set wc3hi_closeBtn = wc3hi_Btn("WC3MM_CloseButton", "X", 0.566, 0.016, 0.030, 0.028, 1)
    // ---- luoi 6 cot x 5 hang (30 o / trang), giong luoi Balo
    loop
        exitwhen k >= wc3hi_SLOTS
        call wc3hi_MkSlot(k, 0.026 + (k - (k / wc3hi_COLS) * wc3hi_COLS) * 0.044, 0.054 + (k / wc3hi_COLS) * 0.044, 0.040)
        set k = k + 1
    endloop
    // ---- cot phai: chi tiet mon dang re chuot / da chon (icon, ten, nguon + khoang cach, chi so)
    set wc3hi_selIcon = BlzCreateFrameByType("BACKDROP", "wc3hiSelIcon", wc3hi_panel, "", 0)
    call wc3hi_PlaceT(wc3hi_selIcon, 0.300, 0.054, 0.036, 0.036)
    call BlzFrameSetEnable(wc3hi_selIcon, false)
    call BlzFrameSetVisible(wc3hi_selIcon, false)
    set wc3hi_selName = wc3hi_Txt("WC3MM_Label", "", 0.342, 0.054, 0.254, 0.018)
    set wc3hi_selInfo = wc3hi_Txt("WC3MM_Label", "", 0.342, 0.072, 0.254, 0.018)
    set wc3hi_body = wc3hi_Txt("WC3MM_TooltipBody", "", 0.300, 0.096, 0.296, 0.174)
    // ---- thong bao (dang doc / map rong / het danh sach): giua vung luoi
    set wc3hi_msg = wc3hi_Txt("WC3MM_LabelCenter", "", 0.026, 0.054, 0.260, 0.216)
    call BlzFrameSetVisible(wc3hi_msg, false)
    // ---- goi y + dong trang thai (cung vi tri hang duoi cua Balo)
    set wc3hi_hint = wc3hi_Txt("WC3MM_TooltipBody", "|cffe8c46aRê chuột vào ô:|r xem chỉ số món đồ (cột bên phải).|n|cffe8c46aBấm ô:|r camera bay tới nguồn rơi + ping minimap (chỉ trên máy bạn).|n|cffe8c46aSố nhỏ trên ô:|r khoảng cách tới tâm camera (1 = 128). Ô mờ + x đỏ = nguồn đã phá.", 0.026, 0.286, 0.570, 0.076)
    set wc3hi_info = wc3hi_Txt("WC3MM_Label", "", 0.026, 0.376, 0.570, 0.016)
    call wc3hi_HideRows(0)
    call BlzFrameSetVisible(wc3hi_panel, false)
    set h = null
    set wc3hi_uiBuilt = true
endfunction

// v8.56: dau van tay map cho DLL (khu vuc choi ban dau = SetCameraBounds trong main + start location 0) de DLL
// chon dung chapter trong campaign .w3n va bo qua map khac dang mo. Gia tri + 2^23, gui 3 byte qua 7826200+b.
function wc3hi_SendVal takes integer slot, real r returns nothing
    local integer v = R2I(r) + 8388608
    if v < 0 then
        set v = 0
    endif
    call wc3hi_Bridge(7826101 + slot)
    call wc3hi_Bridge(7826200 + v / 65536)
    call wc3hi_Bridge(7826200 + ModuloInteger(v / 256, 256))
    call wc3hi_Bridge(7826200 + ModuloInteger(v, 256))
endfunction

function wc3hi_SendFp takes nothing returns nothing
    call wc3hi_Bridge(7826100)
    call wc3hi_SendVal(0, GetRectMinX(bj_mapInitialPlayableArea))
    call wc3hi_SendVal(1, GetRectMinY(bj_mapInitialPlayableArea))
    call wc3hi_SendVal(2, GetRectMaxX(bj_mapInitialPlayableArea))
    call wc3hi_SendVal(3, GetRectMaxY(bj_mapInitialPlayableArea))
    call wc3hi_SendVal(4, GetStartLocationX(0))
    call wc3hi_SendVal(5, GetStartLocationY(0))
    call wc3hi_Bridge(7826110)
endfunction

function wc3hi_ReadChunk takes nothing returns nothing
    local integer st = wc3hi_Bridge(7826001)
    local integer i = 0
    local integer rec
    set wc3hi_status = st
    if st == 1 then
        return
    endif
    // v8.56: DLL chua bat (marker match den sau, vd ngay sau khi tai save) hoac vua reset tran -> gui lai dau van tay + lenh doc
    if st == 0 and wc3hi_retry < 80 then
        // DLL reset giua chung -> doc lai tu ban ghi 0
        set wc3hi_loadIdx = 0
        set wc3hi_retry = wc3hi_retry + 1
        if ModuloInteger(wc3hi_retry, 10) == 0 then
            call wc3hi_SendFp()
            set wc3hi_status = wc3hi_Bridge(7826000)
        endif
        return
    endif
    // v8.56: het luot thu ma DLL van chua tra loi -> bao loi (status 3), khong coi la danh sach rong
    if st == 3 or st == 0 then
        set wc3hi_status = 3
        set wc3hi_loading = false
        set wc3hi_loaded = false
        call PauseTimer(wc3hi_loadTmr)
        return
    endif
    if wc3hi_loadIdx == 0 then
        set wc3hi_n = wc3hi_Bridge(7826002)
        if wc3hi_n > wc3hi_MAXN then
            set wc3hi_n = wc3hi_MAXN
        endif
        call wc3hi_Bridge(7826003)
    endif
    loop
        exitwhen i >= wc3hi_LOADCHUNK or wc3hi_loadIdx >= wc3hi_n
        set rec = wc3hi_loadIdx
        set wc3hi_srcKind[rec] = wc3hi_Bridge(7826015)
        set wc3hi_srcRaw[rec] = wc3hi_Bridge(7826010)
        set wc3hi_x[rec] = I2R(wc3hi_Bridge(7826011))
        set wc3hi_y[rec] = I2R(wc3hi_Bridge(7826012))
        set wc3hi_itemRaw[rec] = wc3hi_Bridge(7826013)
        set wc3hi_chance[rec] = wc3hi_Bridge(7826014)
        call wc3hi_Bridge(7826019)
        set wc3hi_loadIdx = wc3hi_loadIdx + 1
        set i = i + 1
    endloop
    if wc3hi_loadIdx >= wc3hi_n then
        set wc3hi_loaded = true
        set wc3hi_loading = false
        call PauseTimer(wc3hi_loadTmr)
        if wc3mm_uiReady then
            call wc3hi_Render()
        endif
    endif
endfunction

function wc3hi_StartLoad takes nothing returns nothing
    if wc3hi_loading or wc3hi_loaded then
        return
    endif
    set wc3hi_loading = true
    set wc3hi_loadIdx = 0
    set wc3hi_retry = 0
    call wc3hi_SendFp()
    set wc3hi_status = wc3hi_Bridge(7826000)
    if wc3hi_loadTmr == null then
        set wc3hi_loadTmr = CreateTimer()
    endif
    call TimerStart(wc3hi_loadTmr, 0.05, true, function wc3hi_ReadChunk)
endfunction

function wc3hi_Toggle takes integer pid returns nothing
    set wc3hi_open[pid] = not wc3hi_open[pid]
    if wc3hi_open[pid] then
        call wc3hi_StartLoad()
    endif
    // v8.56: sau khi tai save, frame cu khong con -> chi cham frame khi UI da dung lai
    if wc3hi_uiBuilt and wc3mm_uiReady and GetLocalPlayer() == Player(pid) then
        if not wc3hi_open[pid] then
            call wc3hi_HideRows(0)
        endif
        call BlzFrameSetVisible(wc3hi_panel, wc3hi_open[pid])
    endif
    if wc3mm_uiReady then
        call wc3hi_Render()
    endif
endfunction

function wc3hi_OnKey takes nothing returns nothing
    call wc3hi_Toggle(GetPlayerId(GetTriggerPlayer()))
endfunction

function wc3hi_DumpDbg takes nothing returns nothing
    local integer i = 0
    if not wc3hi_DEBUG then
        return
    endif
    call PreloadGenClear()
    call PreloadGenStart()
    call Preload("hi status=" + I2S(wc3hi_status) + " n=" + I2S(wc3hi_n) + " loaded=" + I2S(R2I(1.0)) + " method=" + I2S(wc3hi_Bridge(7826020)) + " cam=" + I2S(R2I(GetCameraTargetPositionX())) + "," + I2S(R2I(GetCameraTargetPositionY())))
    loop
        exitwhen i >= 5 or i >= wc3hi_n
        call Preload("row" + I2S(i) + " " + GetObjectName(wc3hi_itemRaw[i]) + " " + I2S(wc3hi_chance[i]) + "pm src=" + GetObjectName(wc3hi_srcRaw[i]) + " @" + I2S(R2I(wc3hi_x[i])) + "," + I2S(R2I(wc3hi_y[i])))
        set i = i + 1
    endloop
    call PreloadGenEnd("stk.txt")
endfunction

function wc3hi_OnChat takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string s = GetEventPlayerChatString()
    local integer rec
    if s == "-timdo" or s == "-hi" then
        call wc3hi_Toggle(pid)
        return
    endif
    if not wc3hi_DEBUG then
        return
    endif
    call wc3hi_StartLoad()
    if s == "-hidump" then
        call wc3hi_DumpDbg()
    elseif SubString(s, 0, 5) == "-higo" then
        set rec = S2I(SubString(s, 6, StringLength(s)))
        if rec >= 0 and rec < wc3hi_n and GetLocalPlayer() == Player(pid) then
            call PanCameraToTimed(wc3hi_x[rec], wc3hi_y[rec], 0.5)
            call PingMinimapEx(wc3hi_x[rec], wc3hi_y[rec], 3.0, 255, 220, 40, false)
        endif
    elseif s == "-hikill" then
        if wc3hi_n > 0 then
            set wc3hi_qType = wc3hi_srcRaw[0]
            call SetRect(wc3hi_rc, wc3hi_x[0] - 96.0, wc3hi_y[0] - 96.0, wc3hi_x[0] + 96.0, wc3hi_y[0] + 96.0)
            call EnumDestructablesInRect(wc3hi_rc, null, function wc3hi_KillEnum)
        endif
    endif
endfunction

function wc3hi_RenderTick takes nothing returns nothing
    // v8.56: timer duoc luu trong save -> sau khi tai co the chay truoc wc3sl_ResetHI; chi ve khi UI da dung lai
    if not wc3mm_uiReady then
        return
    endif
    call wc3hi_Render()
endfunction

function wc3hi_MkTrigs takes nothing returns nothing
    set wc3hi_clickTrig = CreateTrigger()
    set wc3hi_hoverTrig = CreateTrigger()
    call TriggerAddAction(wc3hi_clickTrig, function wc3hi_OnClick)
    call TriggerAddAction(wc3hi_hoverTrig, function wc3hi_OnHover)
endfunction

// v8.56: tai save -> frame cua bang F11 khong con (frame khong duoc luu trong save). Truoc day wc3hi khong nam trong
// wc3sl_OnLoaded/wc3sl_Rebuild nen timer 0.75 s / F11 / re chuot cham framehandle cu ngay sau khi load.
// Reset (goi trong wc3sl_OnLoaded) quen moi framehandle + trigger frame; wc3hi_Rebuild (trong wc3sl_Rebuild) dung lai.
function wc3sl_ResetHI takes nothing returns nothing
    local integer k = 0
    set wc3hi_uiBuilt = false
    if wc3hi_clickTrig != null then
        call DestroyTrigger(wc3hi_clickTrig)
        set wc3hi_clickTrig = null
    endif
    if wc3hi_hoverTrig != null then
        call DestroyTrigger(wc3hi_hoverTrig)
        set wc3hi_hoverTrig = null
    endif
    loop
        exitwhen k >= wc3hi_SLOTS
        set wc3hi_sBg[k] = null
        set wc3hi_sIcon[k] = null
        set wc3hi_sBtn[k] = null
        set wc3hi_sSel[k] = null
        set wc3hi_sDist[k] = null
        set wc3hi_slotRec[k] = -1
        set wc3hi_slotDead[k] = false
        set k = k + 1
    endloop
    set wc3hi_hovSlot = -1
    set wc3hi_tmpF = null
    set wc3hi_par = null
    set wc3hi_panel = null
    set wc3hi_bg = null
    set wc3hi_bg2 = null
    set wc3hi_title = null
    set wc3hi_hint = null
    set wc3hi_hdrName = null
    set wc3hi_hdrSrc = null
    set wc3hi_hdrDist = null
    set wc3hi_hdrLine = null
    set wc3hi_msg = null
    set wc3hi_info = null
    set wc3hi_prevBtn = null
    set wc3hi_nextBtn = null
    set wc3hi_filterBtn = null
    set wc3hi_sortBtn = null
    set wc3hi_closeBtn = null
    set wc3hi_selIcon = null
    set wc3hi_selName = null
    set wc3hi_selInfo = null
    set wc3hi_body = null
    // DLL bat dau tran moi sau khi tai: viec doc dang do (hoac loi) phai bat dau lai o lan mo F11 sau
    if not wc3hi_loaded or wc3hi_status == 3 then
        if wc3hi_loadTmr != null then
            call PauseTimer(wc3hi_loadTmr)
        endif
        set wc3hi_loading = false
        set wc3hi_loaded = false
        set wc3hi_status = 0
        set wc3hi_loadIdx = 0
    endif
endfunction

function wc3hi_Rebuild takes nothing returns nothing
    local integer pid = GetPlayerId(GetLocalPlayer())
    if wc3hi_uiBuilt then
        return
    endif
    call wc3hi_MkTrigs()
    call wc3hi_BuildUI()
    if wc3hi_open[pid] then
        call BlzFrameSetVisible(wc3hi_panel, true)
        if not wc3hi_loaded then
            call wc3hi_StartLoad()
        endif
    endif
    call wc3hi_Render()
endfunction

function wc3hi_Init takes nothing returns nothing
    local trigger kk = CreateTrigger()
    local trigger cc = CreateTrigger()
    local integer i = 0
    call wc3hi_MkTrigs()
    set wc3hi_rc = Rect(0.0, 0.0, 1.0, 1.0)
    set wc3hi_grp = CreateGroup()
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call BlzTriggerRegisterPlayerKeyEvent(kk, Player(i), OSKEY_F11, 0, true)
        call TriggerRegisterPlayerChatEvent(cc, Player(i), "-timdo", true)
        call TriggerRegisterPlayerChatEvent(cc, Player(i), "-hi", true)
        if wc3hi_DEBUG then
            // Lenh test chi dang ky khi wc3hi_DEBUG = true
            call TriggerRegisterPlayerChatEvent(cc, Player(i), "-hidump", true)
            call TriggerRegisterPlayerChatEvent(cc, Player(i), "-hikill", true)
            call TriggerRegisterPlayerChatEvent(cc, Player(i), "-higo", false)
        endif
        set wc3hi_open[i] = false
        set wc3hi_page[i] = 0
        set wc3hi_filterDead[i] = true
        set wc3hi_sortFar[i] = false
        set wc3hi_selRec[i] = -1
        set i = i + 1
    endloop
    call TriggerAddAction(kk, function wc3hi_OnKey)
    call TriggerAddAction(cc, function wc3hi_OnChat)
    call wc3hi_BuildUI()
    set wc3hi_ready = true
    set wc3hi_rndTmr = CreateTimer()
    call TimerStart(wc3hi_rndTmr, 0.75, true, function wc3hi_RenderTick)
    set kk = null
    set cc = null
endfunction
