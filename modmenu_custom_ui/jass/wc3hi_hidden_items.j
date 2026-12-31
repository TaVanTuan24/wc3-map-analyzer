// ============================================================================
// wc3hi - Bang Tim Do An (Hidden Item Finder) - v8.54 (UI: nen duc, cot ro, co gian theo so dong, hover)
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

function wc3hi_HideRows takes integer from returns nothing
    local integer k = from
    loop
        exitwhen k >= wc3hi_ROWS
        call BlzFrameSetVisible(wc3hi_rowBtn[k], false)
        call BlzFrameSetVisible(wc3hi_rowTxt[k], false)
        call BlzFrameSetVisible(wc3hi_rowSrc[k], false)
        call BlzFrameSetVisible(wc3hi_rowDist[k], false)
        call BlzFrameSetVisible(wc3hi_rowIcon[k], false)
        call BlzFrameSetVisible(wc3hi_rowBg[k], false)
        call BlzFrameSetVisible(wc3hi_rowHi[k], false)
        if wc3hi_hovRow == k then
            set wc3hi_hovRow = -1
        endif
        set wc3hi_rowRec[k] = -1
        set k = k + 1
    endloop
endfunction

// Trang thai khong co dong nao: thong bao nam giua vung danh sach, panel co ve MINROWS dong.
function wc3hi_ShowMsg takes string s, string status returns nothing
    call wc3hi_HideRows(0)
    call wc3hi_ShowHeader(false)
    call BlzFrameSetText(wc3hi_msg, s)
    call BlzFrameSetVisible(wc3hi_msg, true)
    call BlzFrameSetText(wc3hi_info, status)
    call wc3hi_SetRowsShown(wc3hi_MINROWS)
endfunction

function wc3hi_Render takes nothing returns nothing
    local integer pid = GetPlayerId(GetLocalPlayer())
    local integer oi
    local integer step
    local integer rec
    local integer base
    local integer skipped = 0
    local integer shown = 0
    local real cx
    local real cy
    local real d
    if not wc3hi_uiBuilt or not wc3hi_open[pid] then
        return
    endif
    if wc3hi_filterDead[pid] then
        call BlzFrameSetText(wc3hi_filterBtn, "Loc: Con song")
    else
        call BlzFrameSetText(wc3hi_filterBtn, "Loc: Tat ca")
    endif
    if wc3hi_sortFar[pid] then
        call BlzFrameSetText(wc3hi_sortBtn, "Xa -> Gan")
    else
        call BlzFrameSetText(wc3hi_sortBtn, "Gan -> Xa")
    endif
    if wc3hi_status == 1 then
        call wc3hi_ShowMsg("|cffd0d0d0Dang doc bang roi do...|r", "")
        return
    endif
    if wc3hi_status == 3 then
        call wc3hi_ShowMsg("|cffff8080Map nay khong doc duoc bang roi do|r", "")
        return
    endif
    if not wc3hi_loaded then
        return
    endif
    if wc3hi_n == 0 then
        call wc3hi_ShowMsg("|cffffcc00Map nay khong co mon nao roi chac chan 100%|r", "|cffb0b0b00 mon|r")
        return
    endif
    call wc3hi_BuildOrder()
    set cx = GetCameraTargetPositionX()
    set cy = GetCameraTargetPositionY()
    set base = wc3hi_page[pid] * wc3hi_ROWS
    if wc3hi_sortFar[pid] then
        set oi = wc3hi_n - 1
        set step = -1
    else
        set oi = 0
        set step = 1
    endif
    loop
        exitwhen oi < 0 or oi >= wc3hi_n or shown >= wc3hi_ROWS
        set rec = wc3hi_order[oi]
        set oi = oi + step
        if (not wc3hi_filterDead[pid]) or wc3hi_IsAlive(wc3hi_srcKind[rec], wc3hi_srcRaw[rec], wc3hi_x[rec], wc3hi_y[rec]) then
            if skipped < base then
                set skipped = skipped + 1
            else
                set d = SquareRoot((wc3hi_x[rec] - cx) * (wc3hi_x[rec] - cx) + (wc3hi_y[rec] - cy) * (wc3hi_y[rec] - cy))
                call BlzFrameSetTexture(wc3hi_rowIcon[shown], wc3hi_Icon(wc3hi_itemRaw[rec]), 0, true)
                call BlzFrameSetText(wc3hi_rowTxt[shown], "|cffffd700" + GetObjectName(wc3hi_itemRaw[rec]) + "|r")
                call BlzFrameSetText(wc3hi_rowSrc[shown], "|cffc8c8c8" + GetObjectName(wc3hi_srcRaw[rec]) + "|r")
                call BlzFrameSetText(wc3hi_rowDist[shown], "|cff8fc0e8" + I2S(R2I(d / 128.0)) + "|r")
                call BlzFrameSetVisible(wc3hi_rowBg[shown], ModuloInteger(shown, 2) == 1)
                call BlzFrameSetVisible(wc3hi_rowHi[shown], wc3hi_hovRow == shown)
                call BlzFrameSetVisible(wc3hi_rowIcon[shown], true)
                call BlzFrameSetVisible(wc3hi_rowTxt[shown], true)
                call BlzFrameSetVisible(wc3hi_rowSrc[shown], true)
                call BlzFrameSetVisible(wc3hi_rowDist[shown], true)
                call BlzFrameSetVisible(wc3hi_rowBtn[shown], true)
                set wc3hi_rowRec[shown] = rec
                set shown = shown + 1
            endif
        endif
    endloop
    call wc3hi_HideRows(shown)
    if shown == 0 then
        if wc3hi_page[pid] > 0 then
            call wc3hi_ShowMsg("|cffd0d0d0Het danh sach - bam < Truoc|r", "Trang " + I2S(wc3hi_page[pid] + 1) + "  -  " + I2S(wc3hi_n) + " mon")
        else
            call wc3hi_ShowMsg("|cffd0d0d0Khong con nguon nao song|r", "|cffb0b0b0Bam 'Loc' de xem tat ca|r")
        endif
        return
    endif
    call BlzFrameSetVisible(wc3hi_msg, false)
    call wc3hi_ShowHeader(true)
    call wc3hi_SetRowsShown(shown)
    call BlzFrameSetText(wc3hi_info, "Trang " + I2S(wc3hi_page[pid] + 1) + "  -  " + I2S(wc3hi_n) + " mon   |cffb0b0b0(bam dong de toi vi tri)|r")
endfunction

// Hover: chi doi hien thi o may cua nguoi dang re chuot.
function wc3hi_OnHover takes nothing returns nothing
    local framehandle f = BlzGetTriggerFrame()
    local integer k = LoadInteger(wc3mm_ht, GetHandleId(f), 1) - 100
    local boolean enter = BlzGetTriggerFrameEvent() == FRAMEEVENT_MOUSE_ENTER
    set f = null
    if k < 0 or k >= wc3hi_ROWS or GetLocalPlayer() != GetTriggerPlayer() then
        return
    endif
    if enter and wc3hi_rowRec[k] >= 0 then
        if wc3hi_hovRow >= 0 and wc3hi_hovRow != k then
            call BlzFrameSetVisible(wc3hi_rowHi[wc3hi_hovRow], false)
        endif
        set wc3hi_hovRow = k
        call BlzFrameSetVisible(wc3hi_rowHi[k], true)
    else
        if wc3hi_hovRow == k then
            set wc3hi_hovRow = -1
        endif
        call BlzFrameSetVisible(wc3hi_rowHi[k], false)
    endif
endfunction

function wc3hi_OnClick takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local framehandle f = BlzGetTriggerFrame()
    local integer act = LoadInteger(wc3mm_ht, GetHandleId(f), 1)
    local integer rec
    call BlzFrameSetEnable(f, false)
    call BlzFrameSetEnable(f, true)
    if act == 1 then
        set wc3hi_open[pid] = false
        if GetLocalPlayer() == Player(pid) then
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
    elseif act >= 100 then
        set rec = wc3hi_rowRec[act - 100]
        if rec >= 0 and GetLocalPlayer() == Player(pid) then
            call PanCameraToTimed(wc3hi_x[rec], wc3hi_y[rec], 0.5)
            call PingMinimapEx(wc3hi_x[rec], wc3hi_y[rec], 3.0, 255, 220, 40, false)
        endif
    endif
    set f = null
    call wc3hi_Render()
endfunction

function wc3hi_BuildUI takes nothing returns nothing
    local integer i = 0
    local real ry
    local real cw = wc3hi_W - 2.0 * wc3hi_PAD
    local real xName = wc3hi_PAD + 0.032
    local real xSrc = wc3hi_PAD + 0.220
    local real xDist = wc3hi_PAD + 0.356
    local framehandle f
    if wc3hi_uiBuilt then
        return
    endif
    set wc3hi_par = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    set wc3hi_panel = BlzCreateFrame("EscMenuBackdrop", wc3hi_par, 0, 0)
    call BlzFrameSetAbsPoint(wc3hi_panel, FRAMEPOINT_TOP, 0.4, wc3hi_TOPY)
    call BlzFrameSetSize(wc3hi_panel, wc3hi_W, wc3hi_LISTTOP + wc3hi_MINROWS * wc3hi_RH + wc3hi_FOOT)
    // Nen duc: tao truoc tien de nam duoi moi frame con khac; neo 2 goc nen tu co gian theo panel.
    set wc3hi_bg = wc3hi_MkFill("wc3hiBg", 0, wc3hi_BGTEX1, 255)
    call BlzFrameSetPoint(wc3hi_bg, FRAMEPOINT_TOPLEFT, wc3hi_panel, FRAMEPOINT_TOPLEFT, wc3hi_INSET, -wc3hi_INSET)
    call BlzFrameSetPoint(wc3hi_bg, FRAMEPOINT_BOTTOMRIGHT, wc3hi_panel, FRAMEPOINT_BOTTOMRIGHT, -wc3hi_INSET, wc3hi_INSET)
    set wc3hi_bg2 = wc3hi_MkFill("wc3hiBg2", 0, wc3hi_BGTEX2, 255)
    call BlzFrameSetPoint(wc3hi_bg2, FRAMEPOINT_TOPLEFT, wc3hi_panel, FRAMEPOINT_TOPLEFT, wc3hi_INSET, -wc3hi_INSET)
    call BlzFrameSetPoint(wc3hi_bg2, FRAMEPOINT_BOTTOMRIGHT, wc3hi_panel, FRAMEPOINT_BOTTOMRIGHT, -wc3hi_INSET, wc3hi_INSET)
    // Tieu de: chu to, rieng 1 hang, khong chong len danh sach
    set wc3hi_title = wc3hi_MkText("wc3hiTitle", 0, 1.45, TEXT_JUSTIFY_LEFT)
    call wc3hi_PlaceT(wc3hi_title, wc3hi_PAD, 0.016, 0.240, 0.030)
    call BlzFrameSetText(wc3hi_title, "|cffffcc00Do an trong map|r")
    set wc3hi_hint = wc3hi_MkText("wc3hiHint", 0, 1.0, TEXT_JUSTIFY_RIGHT)
    call wc3hi_PlaceT(wc3hi_hint, wc3hi_W - wc3hi_PAD - 0.040 - 0.130, 0.016, 0.124, 0.030)
    call BlzFrameSetText(wc3hi_hint, "|cff8a7a5aF11 / -timdo|r")
    set wc3hi_closeBtn = wc3hi_MkBtn("X", 1)
    call wc3hi_PlaceT(wc3hi_closeBtn, wc3hi_W - wc3hi_PAD - 0.034, 0.016, 0.034, 0.030)
    // Hang tieu de cot + vach ke
    set wc3hi_hdrName = wc3hi_MkText("wc3hiHdr", 0, 1.0, TEXT_JUSTIFY_LEFT)
    call wc3hi_PlaceT(wc3hi_hdrName, xName, 0.052, 0.180, 0.016)
    call BlzFrameSetText(wc3hi_hdrName, "|cffb8a27aMon do|r")
    set wc3hi_hdrSrc = wc3hi_MkText("wc3hiHdr", 1, 1.0, TEXT_JUSTIFY_LEFT)
    call wc3hi_PlaceT(wc3hi_hdrSrc, xSrc, 0.052, 0.130, 0.016)
    call BlzFrameSetText(wc3hi_hdrSrc, "|cffb8a27aNguon roi|r")
    set wc3hi_hdrDist = wc3hi_MkText("wc3hiHdr", 2, 1.0, TEXT_JUSTIFY_RIGHT)
    call wc3hi_PlaceT(wc3hi_hdrDist, xDist, 0.052, wc3hi_PAD + cw - 0.006 - xDist, 0.016)
    call BlzFrameSetText(wc3hi_hdrDist, "|cffb8a27aCach|r")
    set wc3hi_hdrLine = wc3hi_MkFill("wc3hiLine", 0, wc3hi_LINETEX, 110)
    call wc3hi_PlaceT(wc3hi_hdrLine, wc3hi_PAD, wc3hi_LISTTOP - 0.004, cw, 0.0015)
    // Cac dong: soc nen | hover | icon | ten | nguon | khoang cach | nut vo hinh (tao sau cung = tren cung)
    loop
        exitwhen i >= wc3hi_ROWS
        set ry = wc3hi_LISTTOP + i * wc3hi_RH
        set wc3hi_rowBg[i] = wc3hi_MkFill("wc3hiRowBg", i, wc3hi_STRIPETEX, 28)
        call wc3hi_PlaceT(wc3hi_rowBg[i], wc3hi_PAD, ry, cw, wc3hi_RH)
        // ScriptDialogButton that (giong ban cu) de click an; GLUETEXTBUTTON alpha 0 bi xuyen chuot.
        set f = BlzCreateFrame("ScriptDialogButton", wc3hi_panel, 0, i)
        call BlzFrameSetText(f, "")
        call wc3hi_PlaceT(f, wc3hi_PAD, ry, cw, wc3hi_RH)
        call BlzTriggerRegisterFrameEvent(wc3hi_clickTrig, f, FRAMEEVENT_CONTROL_CLICK)
        call BlzTriggerRegisterFrameEvent(wc3hi_hoverTrig, f, FRAMEEVENT_MOUSE_ENTER)
        call BlzTriggerRegisterFrameEvent(wc3hi_hoverTrig, f, FRAMEEVENT_MOUSE_LEAVE)
        call SaveInteger(wc3mm_ht, GetHandleId(f), 1, 100 + i)
        set wc3hi_rowBtn[i] = f
        set wc3hi_rowHi[i] = wc3hi_MkFill("wc3hiRowHi", i, wc3hi_HOVTEX, 60)
        call wc3hi_PlaceT(wc3hi_rowHi[i], wc3hi_PAD, ry, cw, wc3hi_RH)
        set wc3hi_rowIcon[i] = BlzCreateFrameByType("BACKDROP", "wc3hiIcon", wc3hi_panel, "", i)
        call wc3hi_PlaceT(wc3hi_rowIcon[i], wc3hi_PAD + 0.004, ry + 0.003, wc3hi_RH - 0.006, wc3hi_RH - 0.006)
        call BlzFrameSetEnable(wc3hi_rowIcon[i], false)
        set wc3hi_rowTxt[i] = wc3hi_MkText("wc3hiRowTxt", i, 1.0, TEXT_JUSTIFY_LEFT)
        call wc3hi_PlaceT(wc3hi_rowTxt[i], xName, ry, xSrc - xName - 0.008, wc3hi_RH)
        set wc3hi_rowSrc[i] = wc3hi_MkText("wc3hiRowSrc", i, 1.0, TEXT_JUSTIFY_LEFT)
        call wc3hi_PlaceT(wc3hi_rowSrc[i], xSrc, ry, xDist - xSrc - 0.004, wc3hi_RH)
        set wc3hi_rowDist[i] = wc3hi_MkText("wc3hiRowDist", i, 1.0, TEXT_JUSTIFY_RIGHT)
        call wc3hi_PlaceT(wc3hi_rowDist[i], xDist, ry, wc3hi_PAD + cw - 0.006 - xDist, wc3hi_RH)
        set wc3hi_rowRec[i] = -1
        set i = i + 1
    endloop
    // Thong bao trang thai (rong / dang doc / loi): giua vung danh sach
    set wc3hi_msg = wc3hi_MkText("wc3hiMsg", 0, 1.3, TEXT_JUSTIFY_CENTER)
    call wc3hi_PlaceT(wc3hi_msg, wc3hi_PAD, wc3hi_LISTTOP, cw, wc3hi_MINROWS * wc3hi_RH)
    call BlzFrameSetVisible(wc3hi_msg, false)
    // Chan trang (neo mep duoi): dong trang thai rieng 1 hang, ben duoi la hang nut
    set wc3hi_info = wc3hi_MkText("wc3hiInfo", 0, 1.15, TEXT_JUSTIFY_CENTER)
    call wc3hi_PlaceB(wc3hi_info, wc3hi_PAD, 0.056, cw, 0.020)
    set wc3hi_prevBtn = wc3hi_MkBtn("< Truoc", 2)
    call wc3hi_PlaceB(wc3hi_prevBtn, wc3hi_PAD, 0.022, 0.076, 0.030)
    set wc3hi_nextBtn = wc3hi_MkBtn("Sau >", 3)
    call wc3hi_PlaceB(wc3hi_nextBtn, wc3hi_PAD + 0.082, 0.022, 0.076, 0.030)
    set wc3hi_sortBtn = wc3hi_MkBtn("Gan -> Xa", 5)
    call wc3hi_PlaceB(wc3hi_sortBtn, wc3hi_W - wc3hi_PAD - 0.096, 0.022, 0.096, 0.030)
    set wc3hi_filterBtn = wc3hi_MkBtn("Loc: Con song", 4)
    call wc3hi_PlaceB(wc3hi_filterBtn, wc3hi_W - wc3hi_PAD - 0.096 - 0.006 - 0.122, 0.022, 0.122, 0.030)
    call wc3hi_HideRows(0)
    call BlzFrameSetVisible(wc3hi_panel, false)
    set f = null
    set wc3hi_uiBuilt = true
endfunction

function wc3hi_ReadChunk takes nothing returns nothing
    local integer st = wc3hi_Bridge(7826001)
    local integer i = 0
    local integer rec
    set wc3hi_status = st
    if st == 1 then
        return
    endif
    if st == 3 then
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
        call wc3hi_Render()
    endif
endfunction

function wc3hi_StartLoad takes nothing returns nothing
    if wc3hi_loading or wc3hi_loaded then
        return
    endif
    set wc3hi_loading = true
    set wc3hi_loadIdx = 0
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
    if GetLocalPlayer() == Player(pid) then
        if not wc3hi_open[pid] then
            call wc3hi_HideRows(0)
        endif
        call BlzFrameSetVisible(wc3hi_panel, wc3hi_open[pid])
    endif
    call wc3hi_Render()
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
    call wc3hi_Render()
endfunction

function wc3hi_Init takes nothing returns nothing
    local trigger kk = CreateTrigger()
    local trigger cc = CreateTrigger()
    local integer i = 0
    set wc3hi_clickTrig = CreateTrigger()
    set wc3hi_hoverTrig = CreateTrigger()
    set wc3hi_rc = Rect(0.0, 0.0, 1.0, 1.0)
    set wc3hi_grp = CreateGroup()
    call TriggerAddAction(wc3hi_clickTrig, function wc3hi_OnClick)
    call TriggerAddAction(wc3hi_hoverTrig, function wc3hi_OnHover)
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
        set i = i + 1
    endloop
    call TriggerAddAction(kk, function wc3hi_OnKey)
    call TriggerAddAction(cc, function wc3hi_OnChat)
    call wc3hi_BuildUI()
    set wc3hi_rndTmr = CreateTimer()
    call TimerStart(wc3hi_rndTmr, 0.75, true, function wc3hi_RenderTick)
    set kk = null
    set cc = null
endfunction
