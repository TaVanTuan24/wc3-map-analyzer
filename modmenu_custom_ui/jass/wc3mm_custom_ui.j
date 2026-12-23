//===========================================================================
// wc3mm Mod Menu - Custom UI "Warcraft Classic RPG" (Warcraft III 1.31.1)
// Can UI\wc3mm.toc + UI\wc3mm.fdf + UI\wc3mm\*.tga (Local Files).
// KHONG doi frame level (crash 1.31.1). Khung neo tao truoc nut tab/X.
//===========================================================================

function wc3mm_AddI takes integer id, string rc, string name returns nothing
    set wc3mm_iId[wc3mm_iN] = id
    set wc3mm_iCode[wc3mm_iN] = rc
    set wc3mm_iName[wc3mm_iN] = name
    set wc3mm_iKey[wc3mm_iN] = StringCase(rc + " " + name, false)
    set wc3mm_iN = wc3mm_iN + 1
endfunction

function wc3mm_AddU takes integer id, string rc, string name returns nothing
    set wc3mm_uId[wc3mm_uN] = id
    set wc3mm_uCode[wc3mm_uN] = rc
    set wc3mm_uName[wc3mm_uN] = name
    set wc3mm_uKey[wc3mm_uN] = StringCase(rc + " " + name, false)
    set wc3mm_uN = wc3mm_uN + 1
endfunction

function wc3mm_AddScanPrefix takes integer kind, integer b0, integer b1, string pre returns nothing
    set wc3mm_spKind[wc3mm_spN] = kind
    set wc3mm_spB0[wc3mm_spN] = b0
    set wc3mm_spB1[wc3mm_spN] = b1
    set wc3mm_spPre[wc3mm_spN] = pre
    set wc3mm_spN = wc3mm_spN + 1
endfunction

function wc3mm_B36Byte takes integer d returns integer
    if d < 10 then
        return 48 + d
    endif
    return 55 + d
endfunction

function wc3mm_B36Char takes integer d returns string
    return SubString("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ", d, d + 1)
endfunction

function wc3mm_TryObj takes integer kind, integer raw, string rc returns boolean
    local string nm = GetObjectName(raw)
    if nm == null or StringLength(nm) == 0 or nm == "Default string" then
        return false
    endif
    if kind == 0 then
        if wc3mm_iN < 30000 then
            call wc3mm_AddI(raw, rc, nm)
        endif
    else
        if wc3mm_uN < 30000 then
            call wc3mm_AddU(raw, rc, nm)
        endif
    endif
    return true
endfunction

function wc3mm_Contains takes string hay, string needle returns boolean
    local integer n = StringLength(needle)
    local integer h = StringLength(hay)
    local integer i = 0
    if n == 0 then
        return true
    endif
    loop
        exitwhen i + n > h
        if SubString(hay, i, i + n) == needle then
            return true
        endif
        set i = i + 1
    endloop
    return false
endfunction

function wc3mm_CatN takes integer mode returns integer
    if mode == 0 then
        return wc3mm_iN
    endif
    return wc3mm_uN
endfunction

function wc3mm_FilterChunk takes nothing returns nothing
    local integer i = wc3mm_fPos
    local integer e = wc3mm_fPos + 100
    local integer n = wc3mm_CatN(wc3mm_fMode)
    local string k
    if e > n then
        set e = n
    endif
    loop
        exitwhen i >= e
        if wc3mm_fMode == 0 then
            set k = wc3mm_iKey[i]
        else
            set k = wc3mm_uKey[i]
        endif
        if wc3mm_Contains(k, wc3mm_fNeedle) then
            set wc3mm_fRes[wc3mm_fN] = i
            set wc3mm_fN = wc3mm_fN + 1
        endif
        set i = i + 1
    endloop
endfunction

function wc3mm_Refilter takes integer pid, integer mode returns nothing
    local string needle = StringCase(wc3mm_filt[pid * 2 + mode], false)
    local string key = I2S(mode) + "|" + needle
    local integer n = wc3mm_CatN(mode)
    if key == wc3mm_fKey then
        return
    endif
    set wc3mm_fKey = key
    set wc3mm_fMode = mode
    set wc3mm_fNeedle = needle
    set wc3mm_fN = 0
    set wc3mm_fPos = 0
    loop
        exitwhen wc3mm_fPos >= n
        call ExecuteFunc("wc3mm_FilterChunk")
        set wc3mm_fPos = wc3mm_fPos + 100
    endloop
endfunction

function wc3mm_ListCount takes integer pid, integer mode returns integer
    if StringLength(wc3mm_filt[pid * 2 + mode]) == 0 then
        return wc3mm_CatN(mode)
    endif
    call wc3mm_Refilter(pid, mode)
    return wc3mm_fN
endfunction

function wc3mm_ListIdx takes integer pid, integer mode, integer k returns integer
    if StringLength(wc3mm_filt[pid * 2 + mode]) == 0 then
        return k
    endif
    call wc3mm_Refilter(pid, mode)
    return wc3mm_fRes[k]
endfunction

function wc3mm_Id2S takes integer id returns string
    local string cs = " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~"
    local string s = ""
    local integer i = 0
    local integer c
    loop
        exitwhen i >= 4
        set c = id - (id / 256) * 256
        set id = id / 256
        if c >= 32 and c < 127 then
            set s = SubString(cs, c - 32, c - 31) + s
        else
            set s = "?" + s
        endif
        set i = i + 1
    endloop
    return s
endfunction

function wc3mm_GetSel takes integer pid returns unit
    local group g
    if wc3mm_sel[pid] == null or GetUnitTypeId(wc3mm_sel[pid]) == 0 then
        set g = CreateGroup()
        call GroupEnumUnitsSelected(g, Player(pid), null)
        set wc3mm_sel[pid] = FirstOfGroup(g)
        call DestroyGroup(g)
        set g = null
    endif
    return wc3mm_sel[pid]
endfunction

function wc3mm_UnitLabel takes unit u returns string
    if u == null then
        return "(chưa chọn unit)"
    endif
    return GetUnitName(u) + " [" + wc3mm_Id2S(GetUnitTypeId(u)) + "]"
endfunction

function wc3mm_OwnerP takes integer pid returns player
    if wc3mm_owner[pid] == 1 then
        return Player(PLAYER_NEUTRAL_AGGRESSIVE)
    elseif wc3mm_owner[pid] == 2 then
        return Player(PLAYER_NEUTRAL_PASSIVE)
    endif
    return Player(pid)
endfunction

function wc3mm_OwnerName takes integer pid returns string
    if wc3mm_owner[pid] == 1 then
        return "Neutral Hostile"
    elseif wc3mm_owner[pid] == 2 then
        return "Neutral Passive"
    endif
    return "Người chơi"
endfunction

function wc3mm_StatName takes integer idx returns string
    if idx == 0 then
        return "HP tối đa"
    elseif idx == 1 then
        return "Mana tối đa"
    elseif idx == 2 then
        return "Sát thương cơ bản"
    elseif idx == 3 then
        return "Tốc độ đánh (s)"
    elseif idx == 4 then
        return "Giáp"
    elseif idx == 5 then
        return "Tốc độ chạy"
    elseif idx == 6 then
        return "STR"
    elseif idx == 7 then
        return "AGI"
    elseif idx == 8 then
        return "INT"
    elseif idx == 9 then
        return "Level"
    elseif idx == 10 then
        return "HP hiện tại"
    endif
    return "Mana hiện tại"
endfunction

function wc3mm_IsHeroStat takes integer idx returns boolean
    return idx >= 6 and idx <= 9
endfunction

function wc3mm_StatOk takes unit u, integer idx returns boolean
    if u == null or idx < 0 or idx > 11 then
        return false
    endif
    if wc3mm_IsHeroStat(idx) then
        return IsUnitType(u, UNIT_TYPE_HERO)
    endif
    return true
endfunction

function wc3mm_StatStep takes integer idx, integer st returns real
    if idx == 3 then
        return st * 0.01
    endif
    return I2R(st)
endfunction

function wc3mm_StatFmt takes integer idx, real v returns string
    if idx == 3 or idx == 4 then
        return R2SW(v, 1, 2)
    endif
    return I2S(R2I(v))
endfunction

function wc3mm_GetStat takes unit u, integer idx returns real
    if idx == 0 then
        return I2R(BlzGetUnitMaxHP(u))
    elseif idx == 1 then
        return I2R(BlzGetUnitMaxMana(u))
    elseif idx == 2 then
        return I2R(BlzGetUnitBaseDamage(u, 0))
    elseif idx == 3 then
        return BlzGetUnitAttackCooldown(u, 0)
    elseif idx == 4 then
        return BlzGetUnitArmor(u)
    endif
    if idx == 0 then
        return GetUnitState(u, UNIT_STATE_MAX_LIFE)
    elseif idx == 1 then
        return GetUnitState(u, UNIT_STATE_MAX_MANA)
    elseif idx == 5 then
        return GetUnitMoveSpeed(u)
    elseif idx == 6 then
        return I2R(GetHeroStr(u, false))
    elseif idx == 7 then
        return I2R(GetHeroAgi(u, false))
    elseif idx == 8 then
        return I2R(GetHeroInt(u, false))
    elseif idx == 9 then
        return I2R(GetHeroLevel(u))
    elseif idx == 10 then
        return GetUnitState(u, UNIT_STATE_LIFE)
    elseif idx == 11 then
        return GetUnitState(u, UNIT_STATE_MANA)
    endif
    return 0.0
endfunction

function wc3mm_SetStat takes unit u, integer idx, real v returns nothing
    local real pct = 1.0
    local integer lv
    local integer cur
    if idx == 0 then
        if v < 1 then
            set v = 1
        endif
        if GetUnitState(u, UNIT_STATE_MAX_LIFE) > 0 then
            set pct = GetUnitState(u, UNIT_STATE_LIFE) / GetUnitState(u, UNIT_STATE_MAX_LIFE)
        endif
        call BlzSetUnitMaxHP(u, R2I(v))
        call SetUnitState(u, UNIT_STATE_LIFE, RMaxBJ(1.0, GetUnitState(u, UNIT_STATE_MAX_LIFE) * pct))
        return
    elseif idx == 1 then
        if v < 0 then
            set v = 0
        endif
        if GetUnitState(u, UNIT_STATE_MAX_MANA) > 0 then
            set pct = GetUnitState(u, UNIT_STATE_MANA) / GetUnitState(u, UNIT_STATE_MAX_MANA)
        endif
        call BlzSetUnitMaxMana(u, R2I(v))
        call SetUnitState(u, UNIT_STATE_MANA, GetUnitState(u, UNIT_STATE_MAX_MANA) * pct)
        return
    elseif idx == 2 then
        if v < 0 then
            set v = 0
        endif
        call BlzSetUnitBaseDamage(u, R2I(v), 0)
        return
    elseif idx == 3 then
        if v < 0.05 then
            set v = 0.05
        endif
        call BlzSetUnitAttackCooldown(u, v, 0)
        return
    elseif idx == 4 then
        call BlzSetUnitArmor(u, v)
        return
    endif
    if idx == 5 then
        if v < 0 then
            set v = 0
        elseif v > 522 then
            set v = 522
        endif
        call SetUnitMoveSpeed(u, v)
    elseif idx == 6 then
        if v < 0 then
            set v = 0
        endif
        call SetHeroStr(u, R2I(v), true)
    elseif idx == 7 then
        if v < 0 then
            set v = 0
        endif
        call SetHeroAgi(u, R2I(v), true)
    elseif idx == 8 then
        if v < 0 then
            set v = 0
        endif
        call SetHeroInt(u, R2I(v), true)
    elseif idx == 9 then
        set lv = R2I(v)
        if lv < 1 then
            set lv = 1
        endif
        set cur = GetHeroLevel(u)
        if lv > cur then
            call SetHeroLevel(u, lv, false)
        elseif lv < cur then
            call UnitStripHeroLevel(u, cur - lv)
        endif
    elseif idx == 10 then
        if v < 1 then
            set v = 1
        endif
        call SetUnitState(u, UNIT_STATE_LIFE, v)
    elseif idx == 11 then
        if v < 0 then
            set v = 0
        endif
        call SetUnitState(u, UNIT_STATE_MANA, v)
    endif
endfunction


function wc3mm_Msg takes integer pid, string s returns nothing
    set wc3mm_status[pid] = s
    if wc3mm_statusTxt != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_statusTxt, s)
    endif
    if not wc3mm_open[pid] then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r " + s)
    endif
endfunction

function wc3mm_Icon takes integer id returns string
    local string s = BlzGetAbilityIcon(id)
    if s == null or StringLength(s) == 0 then
        return "ReplaceableTextures\\CommandButtons\\BTNSelectHeroOn.blp"
    endif
    return s
endfunction

function wc3mm_HideTip takes integer pid returns nothing
    set wc3mm_hover[pid] = -1
    if wc3mm_tipBox != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3mm_tipBox, false)
    endif
endfunction

function wc3mm_RenderStats takes integer pid returns nothing
    local unit u = wc3mm_GetSel(pid)
    local integer r = 0
    local string nm
    local string v
    loop
        exitwhen r > 9
        set nm = wc3mm_StatName(r)
        if u == null then
            set v = "|cff808080-|r"
        elseif wc3mm_StatOk(u, r) then
            set v = "|cffffffff" + wc3mm_StatFmt(r, wc3mm_GetStat(u, r)) + "|r"
        else
            set v = "|cff808080(chỉ Hero)|r"
        endif
        if GetLocalPlayer() == Player(pid) then
            call BlzFrameSetText(wc3mm_statTxt[r], nm)
            call BlzFrameSetText(wc3mm_statVal[r], v)
        endif
        set r = r + 1
    endloop
    set v = "Bước: " + I2S(wc3mm_step[pid])
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_stepBtn, v)
    endif
    set u = null
endfunction

function wc3mm_RenderList takes integer pid returns nothing
    local integer mode = wc3mm_tab[pid] - 2
    local integer cnt
    local integer pages
    local integer k = 0
    local integer idx
    local integer id
    local string ic
    local string s
    local boolean vis
    if mode < 0 or wc3mm_panel == null then
        return
    endif
    set cnt = wc3mm_ListCount(pid, mode)
    set pages = (cnt + 39) / 40
    if pages < 1 then
        set pages = 1
    endif
    if wc3mm_page[pid] >= pages then
        set wc3mm_page[pid] = pages - 1
    endif
    if wc3mm_page[pid] < 0 then
        set wc3mm_page[pid] = 0
    endif
    loop
        exitwhen k >= 40
        set vis = wc3mm_page[pid] * 40 + k < cnt
        set ic = ""
        if vis then
            set idx = wc3mm_ListIdx(pid, mode, wc3mm_page[pid] * 40 + k)
            if mode == 0 then
                set id = wc3mm_iId[idx]
            else
                set id = wc3mm_uId[idx]
            endif
            set ic = wc3mm_Icon(id)
        endif
        if GetLocalPlayer() == Player(pid) then
            if vis then
                call BlzFrameSetTexture(wc3mm_slotIcon[k], ic, 0, true)
                if wc3mm_slotIconP[k] != null then
                    call BlzFrameSetTexture(wc3mm_slotIconP[k], ic, 0, true)
                endif
            endif
            call BlzFrameSetVisible(wc3mm_slotBtn[k], vis)
        endif
        set k = k + 1
    endloop
    set s = "Trang " + I2S(wc3mm_page[pid] + 1) + "/" + I2S(pages) + "  (" + I2S(cnt) + " kết quả)"
    if not wc3mm_scDone then
        set s = s + "  |cff999999đang quét...|r"
    endif
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_pageTxt, s)
    endif
    set s = "Chủ: " + wc3mm_OwnerName(pid)
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_ownerBtn, s)
        call BlzFrameSetVisible(wc3mm_ownerBtn, mode == 1)
    endif
endfunction

function wc3mm_Render takes integer pid returns nothing
    local integer tab = wc3mm_tab[pid]
    local integer i = 1
    local string t
    if wc3mm_panel == null then
        return
    endif
    set t = "|cffe8c46aMod Menu|r  -  " + wc3mm_UnitLabel(wc3mm_GetSel(pid)) + "   |cffb8a27a(F7)|r"
    call wc3mm_HideTip(pid)
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_title, t)
        loop
            exitwhen i > 3
            call BlzFrameSetVisible(wc3mm_tabBtn[i], i != tab)
            call BlzFrameSetVisible(wc3mm_tabOn[i], i == tab)
            set i = i + 1
        endloop
        call BlzFrameSetVisible(wc3mm_statBox, tab == 1)
        call BlzFrameSetVisible(wc3mm_listBox, tab != 1)
        call BlzFrameSetText(wc3mm_statusTxt, wc3mm_status[pid])
    endif
    if tab == 1 then
        call wc3mm_RenderStats(pid)
    else
        call wc3mm_RenderList(pid)
    endif
endfunction

function wc3mm_ShowTip takes integer pid, integer k returns nothing
    local integer mode = wc3mm_tab[pid] - 2
    local integer i
    local integer idx
    local integer id
    local string nm
    local string rc
    local string ic
    local string body
    local string title
    if mode < 0 or wc3mm_tipBox == null or not wc3mm_open[pid] then
        return
    endif
    set i = wc3mm_page[pid] * 40 + k
    if k < 0 or k >= 40 or i >= wc3mm_ListCount(pid, mode) then
        call wc3mm_HideTip(pid)
        return
    endif
    set idx = wc3mm_ListIdx(pid, mode, i)
    if mode == 0 then
        set id = wc3mm_iId[idx]
        set nm = wc3mm_iName[idx]
        set rc = wc3mm_iCode[idx]
    else
        set id = wc3mm_uId[idx]
        set nm = wc3mm_uName[idx]
        set rc = wc3mm_uCode[idx]
    endif
    set ic = wc3mm_Icon(id)
    set body = BlzGetAbilityExtendedTooltip(id, 0)
    if body == null or StringLength(body) == 0 then
        set body = BlzGetAbilityTooltip(id, 0)
    endif
    if body == null or StringLength(body) == 0 then
        set body = "Không có mô tả chi tiết."
    endif
    if mode == 0 then
        set body = body + "|n|n|cff8c8c8cClick: tạo item tại unit đang chọn|r"
    else
        set body = body + "|n|n|cff8c8c8cClick: tạo unit (" + wc3mm_OwnerName(pid) + ")|r"
    endif
    set title = "|cffffcc00" + nm + "|r|n|cff99aacc[" + rc + "]|r"
    set wc3mm_hover[pid] = k
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetTexture(wc3mm_tipIcon, ic, 0, true)
        call BlzFrameSetText(wc3mm_tipTitle, title)
        call BlzFrameSetText(wc3mm_tipBody, body)
        call BlzFrameSetVisible(wc3mm_tipBox, true)
    endif
endfunction

function wc3mm_ScanRefresh takes nothing returns nothing
    local integer p = 0
    loop
        exitwhen p >= bj_MAX_PLAYERS
        if wc3mm_open[p] and wc3mm_tab[p] >= 2 then
            call wc3mm_RenderList(p)
        endif
        set p = p + 1
    endloop
endfunction

function wc3mm_ScanStep takes nothing returns nothing
    local integer idx = wc3mm_scIdx
    local integer kind
    local integer base
    local integer b2
    local integer d3 = 0
    local integer found = 0
    local string p2
    if idx >= wc3mm_spN then
        set wc3mm_scDone = true
        call PauseTimer(wc3mm_scTmr)
        call DestroyTimer(wc3mm_scTmr)
        set wc3mm_scTmr = null
        set wc3mm_fKey = "#"
        call wc3mm_ScanRefresh()
        return
    endif
    set kind = wc3mm_spKind[idx]
    set b2 = wc3mm_B36Byte(wc3mm_scD2)
    set base = ((wc3mm_spB0[idx] * 256 + wc3mm_spB1[idx]) * 256 + b2) * 256
    set p2 = wc3mm_spPre[idx] + wc3mm_B36Char(wc3mm_scD2)
    loop
        exitwhen d3 >= 36
        if wc3mm_TryObj(kind, base + wc3mm_B36Byte(d3), p2 + wc3mm_B36Char(d3)) then
            set found = found + 1
        endif
        set d3 = d3 + 1
    endloop
    if found > 0 then
        set wc3mm_scMiss = 0
        set wc3mm_fKey = "#"
    else
        set wc3mm_scMiss = wc3mm_scMiss + 1
    endif
    set wc3mm_scD2 = wc3mm_scD2 + 1
    if wc3mm_scD2 >= 36 or wc3mm_scMiss >= 4 then
        set wc3mm_scIdx = wc3mm_scIdx + 1
        set wc3mm_scD2 = 0
        set wc3mm_scMiss = 0
    endif
    set wc3mm_scTick = wc3mm_scTick + 1
    if wc3mm_scTick - (wc3mm_scTick / 25) * 25 == 0 then
        call wc3mm_ScanRefresh()
    endif
endfunction

function wc3mm_InitCatalog takes nothing returns nothing
    // Custom Item prefixes (World Editor / YDWE)
    call wc3mm_AddScanPrefix(0, 73, 48, "I0")
    call wc3mm_AddScanPrefix(0, 73, 49, "I1")
    call wc3mm_AddScanPrefix(0, 73, 50, "I2")
    call wc3mm_AddScanPrefix(0, 105, 48, "i0")
    // Custom Unit & Hero prefixes (Human, Elf, Orc, Undead, Neutral)
    call wc3mm_AddScanPrefix(1, 72, 48, "H0")
    call wc3mm_AddScanPrefix(1, 104, 48, "h0")
    call wc3mm_AddScanPrefix(1, 104, 49, "h1")
    call wc3mm_AddScanPrefix(1, 69, 48, "E0")
    call wc3mm_AddScanPrefix(1, 101, 48, "e0")
    call wc3mm_AddScanPrefix(1, 79, 48, "O0")
    call wc3mm_AddScanPrefix(1, 111, 48, "o0")
    call wc3mm_AddScanPrefix(1, 85, 48, "U0")
    call wc3mm_AddScanPrefix(1, 117, 48, "u0")
    call wc3mm_AddScanPrefix(1, 78, 48, "N0")
    call wc3mm_AddScanPrefix(1, 110, 48, "n0")
    call wc3mm_AddScanPrefix(1, 110, 49, "n1")
    set wc3mm_scIdx = 0
    set wc3mm_scD2 = 0
    set wc3mm_scMiss = 0
    set wc3mm_scDone = false
    set wc3mm_scTmr = CreateTimer()
    call TimerStart(wc3mm_scTmr, 0.01, true, function wc3mm_ScanStep)
endfunction


function wc3mm_SetTab takes integer pid, integer tab returns nothing
    local string f = ""
    set wc3mm_tab[pid] = tab
    set wc3mm_page[pid] = 0
    if tab >= 2 then
        set f = wc3mm_filt[pid * 2 + tab - 2]
        if GetLocalPlayer() == Player(pid) then
            call BlzFrameSetText(wc3mm_filterEdit, f)
        endif
    endif
    call wc3mm_Render(pid)
endfunction

function wc3mm_Open takes integer pid, integer tab returns nothing
    if wc3mm_panel == null then
        call wc3mm_Msg(pid, "Giao diện Mod Menu chưa sẵn sàng, thử lại sau 1 giây.")
        return
    endif
    set wc3mm_open[pid] = true
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3mm_panel, true)
    endif
    call wc3mm_SetTab(pid, tab)
endfunction

function wc3mm_Close takes integer pid returns nothing
    call wc3mm_HideTip(pid)
    set wc3mm_open[pid] = false
    if wc3mm_panel != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3mm_panel, false)
    endif
endfunction

function wc3mm_Toggle takes integer pid returns nothing
    if wc3mm_open[pid] then
        call wc3mm_Close(pid)
    else
        call wc3mm_Open(pid, wc3mm_tab[pid])
    endif
endfunction

function wc3mm_Refresh takes integer pid returns nothing
    if wc3mm_open[pid] then
        call wc3mm_Render(pid)
    endif
endfunction

// Vi tri tao: unit dang chon; neu chua chon -> tam camera (choi don) hoac diem xuat phat (nhieu nguoi, tranh desync)
function wc3mm_SpawnPos takes integer pid returns boolean
    local unit u = wc3mm_GetSel(pid)
    if u != null then
        set wc3mm_sx = GetUnitX(u)
        set wc3mm_sy = GetUnitY(u)
        set u = null
        return true
    endif
    if bj_isSinglePlayer then
        set wc3mm_sx = GetCameraTargetPositionX()
        set wc3mm_sy = GetCameraTargetPositionY()
    else
        set wc3mm_sx = GetStartLocationX(GetPlayerStartLocation(Player(pid)))
        set wc3mm_sy = GetStartLocationY(GetPlayerStartLocation(Player(pid)))
    endif
    return false
endfunction

function wc3mm_PosNote takes boolean hasSel returns string
    if hasSel then
        return ""
    elseif bj_isSinglePlayer then
        return " |cffffcc00(chưa chọn unit: tạo tại tâm camera)|r"
    endif
    return " |cffffcc00(chưa chọn unit: tạo tại điểm xuất phát)|r"
endfunction

function wc3mm_SpawnItem takes integer pid, integer idx returns nothing
    local boolean hasSel
    if idx < 0 or idx >= wc3mm_iN then
        return
    endif
    set hasSel = wc3mm_SpawnPos(pid)
    call CreateItem(wc3mm_iId[idx], wc3mm_sx, wc3mm_sy)
    call wc3mm_Msg(pid, "Đã tạo item |cffffcc00" + wc3mm_iName[idx] + "|r [" + wc3mm_iCode[idx] + "]" + wc3mm_PosNote(hasSel))
endfunction

function wc3mm_SpawnUnit takes integer pid, integer idx returns nothing
    local boolean hasSel
    if idx < 0 or idx >= wc3mm_uN then
        return
    endif
    set hasSel = wc3mm_SpawnPos(pid)
    call CreateUnit(wc3mm_OwnerP(pid), wc3mm_uId[idx], wc3mm_sx, wc3mm_sy, bj_UNIT_FACING)
    call wc3mm_Msg(pid, "Đã tạo unit |cffffcc00" + wc3mm_uName[idx] + "|r [" + wc3mm_uCode[idx] + "] - " + wc3mm_OwnerName(pid) + wc3mm_PosNote(hasSel))
endfunction

function wc3mm_ApplyStat takes integer pid, integer idx, real v returns nothing
    if wc3mm_GetSel(pid) == null then
        call wc3mm_Msg(pid, "Chưa chọn unit - hãy chọn 1 unit trước.")
        return
    endif
    if not wc3mm_StatOk(wc3mm_sel[pid], idx) then
        if wc3mm_IsHeroStat(idx) then
            call wc3mm_Msg(pid, wc3mm_StatName(idx) + ": unit đang chọn không phải Hero.")
        else
            call wc3mm_Msg(pid, wc3mm_StatName(idx) + ": cần Warcraft III 1.31.1 (Blz natives), không có trên 1.27.")
        endif
        return
    endif
    call wc3mm_SetStat(wc3mm_sel[pid], idx, v)
    call wc3mm_Msg(pid, wc3mm_StatName(idx) + " = " + wc3mm_StatFmt(idx, wc3mm_GetStat(wc3mm_sel[pid], idx)))
    call wc3mm_Refresh(pid)
endfunction

function wc3mm_StepStat takes integer pid, integer idx, integer dir returns nothing
    if wc3mm_GetSel(pid) == null then
        call wc3mm_Msg(pid, "Chưa chọn unit - hãy chọn 1 unit trước.")
        return
    endif
    call wc3mm_ApplyStat(pid, idx, wc3mm_GetStat(wc3mm_sel[pid], idx) + dir * wc3mm_StatStep(idx, wc3mm_step[pid]))
endfunction

function wc3mm_NextStep takes integer st returns integer
    if st >= 1000 then
        return 1
    endif
    return st * 10
endfunction

function wc3mm_StatIdx takes string c returns integer
    if c == "hp" then
        return 0
    elseif c == "mp" or c == "mana" then
        return 1
    elseif c == "maxhp" then
        return 0
    elseif c == "maxmp" then
        return 1
    elseif c == "dmg" or c == "damage" then
        return 2
    elseif c == "cd" or c == "cooldown" then
        return 3
    elseif c == "armor" or c == "def" then
        return 4
    elseif c == "ms" or c == "speed" then
        return 5
    elseif c == "str" then
        return 6
    elseif c == "agi" then
        return 7
    elseif c == "int" then
        return 8
    elseif c == "lvl" or c == "level" then
        return 9
    endif
    return -1
endfunction

function wc3mm_OnChat takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string s = GetEventPlayerChatString()
    local integer n = StringLength(s)
    local integer i = 5
    local integer idx
    local string cmd
    local string arg = ""
    if StringCase(SubString(s, 0, 4), false) != "-mod" then
        return
    endif
    if n <= 4 then
        call wc3mm_Toggle(pid)
        return
    endif
    if SubString(s, 4, 5) != " " then
        return
    endif
    loop
        exitwhen i >= n
        exitwhen SubString(s, i, i + 1) == " "
        set i = i + 1
    endloop
    set cmd = StringCase(SubString(s, 5, i), false)
    if i < n then
        set arg = SubString(s, i + 1, n)
    endif
    if cmd == "item" or cmd == "items" then
        set wc3mm_filt[pid * 2] = arg
        call wc3mm_Open(pid, 2)
        return
    elseif cmd == "unit" or cmd == "units" then
        set wc3mm_filt[pid * 2 + 1] = arg
        call wc3mm_Open(pid, 3)
        return
    elseif cmd == "stat" or cmd == "stats" then
        call wc3mm_Open(pid, 1)
        return
    elseif cmd == "owner" then
        set wc3mm_owner[pid] = wc3mm_owner[pid] + 1
        if wc3mm_owner[pid] > 2 then
            set wc3mm_owner[pid] = 0
        endif
        call wc3mm_Msg(pid, "Chủ: " + wc3mm_OwnerName(pid))
        call wc3mm_Refresh(pid)
        return
    endif
    set idx = wc3mm_StatIdx(cmd)
    if idx >= 0 then
        if StringLength(arg) == 0 then
            call wc3mm_Msg(pid, "Thiếu giá trị, ví dụ: -mod str 100")
            return
        endif
        call wc3mm_ApplyStat(pid, idx, S2R(arg))
        return
    endif
    call wc3mm_Msg(pid, "Lệnh: -mod | -mod stats | -mod item <từ khóa> | -mod unit <từ khóa> | -mod owner | -mod str/agi/int/lvl/ms/hp/mp <số>")
endfunction

function wc3mm_OnSelect takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    set wc3mm_sel[pid] = GetTriggerUnit()
    if wc3mm_open[pid] then
        call wc3mm_Refresh(pid)
    endif
endfunction

function wc3mm_ApplyInput takes integer pid, integer r returns nothing
    local string s = wc3mm_inp[pid * 10 + r]
    if s == null or StringLength(s) == 0 then
        call wc3mm_Msg(pid, "Nhập số vào ô trước rồi bấm Đặt (hoặc Enter).")
        return
    endif
    call wc3mm_ApplyStat(pid, r, S2R(s))
endfunction


function wc3mm_OnClick takes nothing returns nothing
    local framehandle f = BlzGetTriggerFrame()
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act = LoadInteger(wc3mm_ht, GetHandleId(f), 0)
    local integer mode = wc3mm_tab[pid] - 2
    local integer r
    local integer op
    local integer i
    if GetLocalPlayer() == GetTriggerPlayer() then
        call BlzFrameSetEnable(f, false)
        call BlzFrameSetEnable(f, true)
    endif
    set f = null
    if act == 1 then
        call wc3mm_Close(pid)
    elseif act >= 2 and act <= 4 then
        call wc3mm_SetTab(pid, act - 1)
    elseif act >= 100 and act < 200 then
        set r = (act - 100) / 10
        set op = act - 100 - r * 10
        if op == 0 then
            call wc3mm_StepStat(pid, r, -1)
        elseif op == 1 then
            call wc3mm_StepStat(pid, r, 1)
        else
            call wc3mm_ApplyInput(pid, r)
        endif
        call wc3mm_Render(pid)
    elseif act >= 200 and act < 240 and mode >= 0 then
        set i = wc3mm_page[pid] * 40 + act - 200
        if i < wc3mm_ListCount(pid, mode) then
            if mode == 0 then
                call wc3mm_SpawnItem(pid, wc3mm_ListIdx(pid, mode, i))
            else
                call wc3mm_SpawnUnit(pid, wc3mm_ListIdx(pid, mode, i))
            endif
        endif
    elseif act == 300 then
        call wc3mm_HideTip(pid)
        set wc3mm_page[pid] = wc3mm_page[pid] - 1
        call wc3mm_RenderList(pid)
    elseif act == 301 then
        call wc3mm_HideTip(pid)
        set wc3mm_page[pid] = wc3mm_page[pid] + 1
        call wc3mm_RenderList(pid)
    elseif act == 302 then
        set wc3mm_owner[pid] = wc3mm_owner[pid] + 1
        if wc3mm_owner[pid] > 2 then
            set wc3mm_owner[pid] = 0
        endif
        call wc3mm_RenderList(pid)
    elseif act == 303 then
        set wc3mm_step[pid] = wc3mm_NextStep(wc3mm_step[pid])
        call wc3mm_RenderStats(pid)
    endif
endfunction

function wc3mm_OnHover takes nothing returns nothing
    local framehandle f = BlzGetTriggerFrame()
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act = LoadInteger(wc3mm_ht, GetHandleId(f), 0)
    local boolean enter = BlzGetTriggerFrameEvent() == FRAMEEVENT_MOUSE_ENTER
    set f = null
    if act < 200 or act >= 240 then
        return
    endif
    if enter then
        call wc3mm_ShowTip(pid, act - 200)
    elseif wc3mm_hover[pid] == act - 200 then
        call wc3mm_HideTip(pid)
    endif
endfunction

function wc3mm_OnEdit takes nothing returns nothing
    local framehandle f = BlzGetTriggerFrame()
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act = LoadInteger(wc3mm_ht, GetHandleId(f), 0)
    local string txt = BlzGetTriggerFrameText()
    local boolean enter = BlzGetTriggerFrameEvent() == FRAMEEVENT_EDITBOX_ENTER
    set f = null
    if txt == null then
        set txt = ""
    endif
    if act == 500 then
        if wc3mm_tab[pid] >= 2 then
            if txt != wc3mm_filt[pid * 2 + wc3mm_tab[pid] - 2] then
                set wc3mm_filt[pid * 2 + wc3mm_tab[pid] - 2] = txt
                set wc3mm_page[pid] = 0
                call wc3mm_HideTip(pid)
            endif
            if wc3mm_open[pid] then
                call wc3mm_RenderList(pid)
            endif
        endif
    elseif act >= 400 and act < 410 then
        set wc3mm_inp[pid * 10 + act - 400] = txt
        if enter then
            call wc3mm_ApplyInput(pid, act - 400)
        endif
    endif
endfunction

function wc3mm_OnKey takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    if BlzGetTriggerPlayerIsKeyDown() then
        if not wc3mm_keyHeld[pid] then
            set wc3mm_keyHeld[pid] = true
            call wc3mm_Toggle(pid)
        endif
    else
        set wc3mm_keyHeld[pid] = false
    endif
endfunction

function wc3mm_Place takes framehandle f, real x, real y, real w, real h returns nothing
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3mm_panel, FRAMEPOINT_TOPLEFT, x, y)
    call BlzFrameSetSize(f, w, h)
endfunction


function wc3mm_MkText takes framehandle parent, string tpl, string txt, real x, real y, real w, real h returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, parent, 0, 0)
    else
        set f = BlzCreateFrameByType("TEXT", "wc3mmText", parent, "", 0)
        if tpl == "WC3MM_LabelCenter" then
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_CENTER)
        elseif tpl == "WC3MM_Value" then
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_RIGHT)
        else
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_LEFT)
        endif
    endif
    call wc3mm_Place(f, x, y, w, h)
    call BlzFrameSetEnable(f, false)
    call BlzFrameSetText(f, txt)
    return f
endfunction

function wc3mm_MkBtn takes framehandle parent, string tpl, string txt, real x, real y, real w, real h, integer act returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, parent, 0, 0)
    else
        set f = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3mmBtn", parent, "ScriptDialogButton", 0)
    endif
    call wc3mm_Place(f, x, y, w, h)
    call BlzFrameSetText(f, txt)
    call BlzTriggerRegisterFrameEvent(wc3mm_clickTrig, f, FRAMEEVENT_CONTROL_CLICK)
    call SaveInteger(wc3mm_ht, GetHandleId(f), 0, act)
    return f
endfunction

function wc3mm_MkEdit takes framehandle parent, real x, real y, real w, real h, integer act returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame("WC3MM_EditBox", parent, 0, 0)
    else
        set f = BlzCreateFrameByType("EDITBOX", "wc3mmEdit", parent, "EscMenuEditBoxTemplate", 0)
    endif
    call wc3mm_Place(f, x, y, w, h)
    call BlzTriggerRegisterFrameEvent(wc3mm_editTrig, f, FRAMEEVENT_EDITBOX_TEXT_CHANGED)
    call BlzTriggerRegisterFrameEvent(wc3mm_editTrig, f, FRAMEEVENT_EDITBOX_ENTER)
    call SaveInteger(wc3mm_ht, GetHandleId(f), 0, act)
    return f
endfunction

function wc3mm_MkBox takes string name returns framehandle
    local framehandle f = BlzCreateFrameByType("FRAME", name, wc3mm_panel, "", 0)
    call wc3mm_Place(f, 0.0, -0.084, 0.001, 0.001)
    return f
endfunction

// O icon k (0..39): nen o (BACKDROP) tao TRUOC, nut icon tao SAU de nhan click/hover
function wc3mm_MkSlot takes integer k, real x, real y returns nothing
    local framehandle b
    if wc3mm_custom then
        set wc3mm_slotBg[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3mm_listBox, 0, k)
        call wc3mm_Place(wc3mm_slotBg[k], x, y, 0.042, 0.042)
        call BlzFrameSetEnable(wc3mm_slotBg[k], false)
        set b = BlzCreateFrame("WC3MM_IconSlot", wc3mm_listBox, 0, k)
        set wc3mm_slotIcon[k] = BlzGetFrameByName("WC3MM_IconSlotIcon", k)
        set wc3mm_slotIconP[k] = BlzGetFrameByName("WC3MM_IconSlotIconPushed", k)
        call wc3mm_Place(b, x + 0.003, y - 0.003, 0.036, 0.036)
    else
        set wc3mm_slotBg[k] = null
        set b = BlzCreateFrame("ScoreScreenBottomButtonTemplate", wc3mm_listBox, 0, k)
        set wc3mm_slotIcon[k] = BlzGetFrameByName("ScoreScreenButtonBackdrop", k)
        set wc3mm_slotIconP[k] = null
        call wc3mm_Place(b, x + 0.002, y - 0.002, 0.038, 0.038)
    endif
    set wc3mm_slotBtn[k] = b
    call BlzTriggerRegisterFrameEvent(wc3mm_clickTrig, b, FRAMEEVENT_CONTROL_CLICK)
    call BlzTriggerRegisterFrameEvent(wc3mm_hoverTrig, b, FRAMEEVENT_MOUSE_ENTER)
    call BlzTriggerRegisterFrameEvent(wc3mm_hoverTrig, b, FRAMEEVENT_MOUSE_LEAVE)
    call SaveInteger(wc3mm_ht, GetHandleId(b), 0, 200 + k)
    set b = null
endfunction

// Tooltip ben phai khung: chieu cao tu co gian theo noi dung (khung bam vao TEXT body)
function wc3mm_BuildTip takes nothing returns nothing
    if wc3mm_custom then
        set wc3mm_tipBox = BlzCreateFrame("WC3MM_TooltipPanel", wc3mm_panel, 0, 0)
        set wc3mm_tipTitle = BlzCreateFrame("WC3MM_TooltipTitle", wc3mm_tipBox, 0, 0)
        set wc3mm_tipBody = BlzCreateFrame("WC3MM_TooltipBody", wc3mm_tipBox, 0, 0)
    else
        set wc3mm_tipBox = BlzCreateFrameByType("BACKDROP", "wc3mmTip", wc3mm_panel, "EscMenuBackdrop", 0)
        set wc3mm_tipTitle = BlzCreateFrameByType("TEXT", "wc3mmTipTitle", wc3mm_tipBox, "", 0)
        set wc3mm_tipBody = BlzCreateFrameByType("TEXT", "wc3mmTipBody", wc3mm_tipBox, "", 0)
        call BlzFrameSetTextAlignment(wc3mm_tipTitle, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_LEFT)
        call BlzFrameSetTextAlignment(wc3mm_tipBody, TEXT_JUSTIFY_TOP, TEXT_JUSTIFY_LEFT)
    endif
    set wc3mm_tipIcon = BlzCreateFrameByType("BACKDROP", "wc3mmTipIcon", wc3mm_tipBox, "", 0)
    call BlzFrameSetAbsPoint(wc3mm_tipIcon, FRAMEPOINT_TOPLEFT, 0.570, 0.491)
    call BlzFrameSetSize(wc3mm_tipIcon, 0.036, 0.036)
    call BlzFrameSetTexture(wc3mm_tipIcon, "ReplaceableTextures\\CommandButtons\\BTNSelectHeroOn.blp", 0, true)
    call BlzFrameSetAbsPoint(wc3mm_tipTitle, FRAMEPOINT_TOPLEFT, 0.612, 0.491)
    call BlzFrameSetSize(wc3mm_tipTitle, 0.172, 0.036)
    call BlzFrameSetAbsPoint(wc3mm_tipBody, FRAMEPOINT_TOPLEFT, 0.570, 0.447)
    call BlzFrameSetSize(wc3mm_tipBody, 0.212, 0.0)
    call BlzFrameSetAbsPoint(wc3mm_tipBox, FRAMEPOINT_TOPLEFT, 0.556, 0.505)
    call BlzFrameSetPoint(wc3mm_tipBox, FRAMEPOINT_BOTTOMRIGHT, wc3mm_tipBody, FRAMEPOINT_BOTTOMRIGHT, 0.014, -0.014)
    call BlzFrameSetEnable(wc3mm_tipBox, false)
    call BlzFrameSetEnable(wc3mm_tipIcon, false)
    call BlzFrameSetEnable(wc3mm_tipTitle, false)
    call BlzFrameSetEnable(wc3mm_tipBody, false)
    call BlzFrameSetText(wc3mm_tipTitle, "")
    call BlzFrameSetText(wc3mm_tipBody, "")
    call BlzFrameSetVisible(wc3mm_tipBox, false)
endfunction

function wc3mm_WarnTOC takes nothing returns nothing
    local integer i = 0
    call DestroyTimer(GetExpiredTimer())
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if GetPlayerController(Player(i)) == MAP_CONTROL_USER and GetPlayerSlotState(Player(i)) == PLAYER_SLOT_STATE_PLAYING then
            call DisplayTimedTextToPlayer(Player(i), 0, 0, 20.0, "|cffe8c46a[Mod Menu]|r Không tải được |cffffffffUI\\wc3mm.toc|r. Hãy bật |cffffffffAllow Local Files = 1|r (Registry) và chép thư mục |cffffffffUI|r vào thư mục gốc Warcraft III 1.31.1. Tạm dùng giao diện mặc định của game.")
        endif
        set i = i + 1
    endloop
endfunction

function wc3mm_BuildUI takes nothing returns nothing
    local framehandle g = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local integer r = 0
    local real y
    call DestroyTimer(GetExpiredTimer())
    // Nap TOC cho TAT CA nguoi choi (khong nam trong GetLocalPlayer)
    set wc3mm_custom = BlzLoadTOCFile("UI\\wc3mm.toc")
    if not wc3mm_custom then
        call TimerStart(CreateTimer(), 2.0, false, function wc3mm_WarnTOC)
    endif
    set wc3mm_clickTrig = CreateTrigger()
    set wc3mm_editTrig = CreateTrigger()
    set wc3mm_hoverTrig = CreateTrigger()
    call TriggerAddAction(wc3mm_clickTrig, function wc3mm_OnClick)
    call TriggerAddAction(wc3mm_editTrig, function wc3mm_OnEdit)
    call TriggerAddAction(wc3mm_hoverTrig, function wc3mm_OnHover)
    if wc3mm_custom then
        set wc3mm_panel = BlzCreateFrame("WC3MM_Panel", g, 0, 0)
    else
        set wc3mm_panel = BlzCreateFrameByType("BACKDROP", "wc3mmPanel", g, "EscMenuBackdrop", 0)
    endif
    call BlzFrameSetAbsPoint(wc3mm_panel, FRAMEPOINT_TOPLEFT, 0.05, 0.575)
    call BlzFrameSetSize(wc3mm_panel, 0.50, 0.44)
    // Khung neo 0.001 x 0.001 tao TRUOC thanh tieu de / tab / nut X (khong che click)
    set wc3mm_statBox = wc3mm_MkBox("wc3mmStatBox")
    set wc3mm_listBox = wc3mm_MkBox("wc3mmListBox")
    if wc3mm_custom then
        set wc3mm_header = BlzCreateFrame("WC3MM_Header", wc3mm_panel, 0, 0)
        call wc3mm_Place(wc3mm_header, 0.014, -0.014, 0.472, 0.032)
        call BlzFrameSetEnable(wc3mm_header, false)
    endif
    set wc3mm_title = wc3mm_MkText(wc3mm_panel, "WC3MM_Title", "Mod Menu", 0.026, -0.019, 0.40, 0.022)
    call wc3mm_MkBtn(wc3mm_panel, "WC3MM_CloseButton", "X", 0.446, -0.016, 0.03, 0.028, 1)
    set wc3mm_tabBtn[1] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButton", "Chỉ số", 0.026, -0.052, 0.12, 0.03, 2)
    set wc3mm_tabBtn[2] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButton", "Item", 0.151, -0.052, 0.12, 0.03, 3)
    set wc3mm_tabBtn[3] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButton", "Unit", 0.276, -0.052, 0.12, 0.03, 4)
    if wc3mm_custom then
        set wc3mm_tabOn[1] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButtonActive", "Chỉ số", 0.026, -0.052, 0.12, 0.03, 2)
        set wc3mm_tabOn[2] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButtonActive", "Item", 0.151, -0.052, 0.12, 0.03, 3)
        set wc3mm_tabOn[3] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButtonActive", "Unit", 0.276, -0.052, 0.12, 0.03, 4)
    else
        set wc3mm_tabOn[1] = wc3mm_MkBtn(wc3mm_panel, "", "> Chỉ số <", 0.026, -0.052, 0.12, 0.03, 2)
        set wc3mm_tabOn[2] = wc3mm_MkBtn(wc3mm_panel, "", "> Item <", 0.151, -0.052, 0.12, 0.03, 3)
        set wc3mm_tabOn[3] = wc3mm_MkBtn(wc3mm_panel, "", "> Unit <", 0.276, -0.052, 0.12, 0.03, 4)
    endif
    // ---- Tab 1: Chi so ----
    loop
        exitwhen r > 9
        set y = -0.094 - r * 0.0255
        set wc3mm_statTxt[r] = wc3mm_MkText(wc3mm_statBox, "WC3MM_Label", "", 0.026, y, 0.135, 0.024)
        set wc3mm_statVal[r] = wc3mm_MkText(wc3mm_statBox, "WC3MM_Value", "", 0.16, y, 0.07, 0.024)
        call wc3mm_MkBtn(wc3mm_statBox, "WC3MM_ActionButton", "-", 0.236, y, 0.028, 0.024, 100 + r * 10)
        call wc3mm_MkBtn(wc3mm_statBox, "WC3MM_ActionButton", "+", 0.267, y, 0.028, 0.024, 101 + r * 10)
        set wc3mm_statEdit[r] = wc3mm_MkEdit(wc3mm_statBox, 0.3, y, 0.085, 0.024, 400 + r)
        call wc3mm_MkBtn(wc3mm_statBox, "WC3MM_ActionButton", "Đặt", 0.39, y, 0.084, 0.024, 102 + r * 10)
        set r = r + 1
    endloop
    set wc3mm_stepBtn = wc3mm_MkBtn(wc3mm_statBox, "WC3MM_ActionButton", "Bước: 10", 0.026, -0.358, 0.12, 0.028, 303)
    call wc3mm_MkText(wc3mm_statBox, "WC3MM_Label", "|cffb8a27a-/+ theo Bước; nhập số rồi Đặt/Enter|r", 0.152, -0.36, 0.32, 0.024)
    // ---- Tab 2/3: Item / Unit (luoi 8x5 = 40 icon) ----
    call wc3mm_MkText(wc3mm_listBox, "WC3MM_Label", "Lọc:", 0.026, -0.092, 0.035, 0.024)
    set wc3mm_filterEdit = wc3mm_MkEdit(wc3mm_listBox, 0.062, -0.09, 0.2, 0.028, 500)
    set wc3mm_ownerBtn = wc3mm_MkBtn(wc3mm_listBox, "WC3MM_ActionButton", "Chủ", 0.3, -0.09, 0.174, 0.028, 302)
    set r = 0
    loop
        exitwhen r >= 40
        call wc3mm_MkSlot(r, 0.04175 + ModuloInteger(r, 8) * 0.0535, -0.126 - (r / 8) * 0.048)
        set r = r + 1
    endloop
    call wc3mm_MkBtn(wc3mm_listBox, "WC3MM_ActionButton", "< Trước", 0.026, -0.366, 0.09, 0.026, 300)
    set wc3mm_pageTxt = wc3mm_MkText(wc3mm_listBox, "WC3MM_LabelCenter", "", 0.12, -0.367, 0.26, 0.024)
    call wc3mm_MkBtn(wc3mm_listBox, "WC3MM_ActionButton", "Sau >", 0.384, -0.366, 0.09, 0.026, 301)
    // ---- Dong trang thai + tooltip ----
    set wc3mm_statusTxt = wc3mm_MkText(wc3mm_panel, "WC3MM_Label", "", 0.026, -0.402, 0.448, 0.022)
    call wc3mm_BuildTip()
    call BlzFrameSetVisible(wc3mm_listBox, false)
    call BlzFrameSetVisible(wc3mm_panel, false)
    set g = null
endfunction

function wc3mm_InitUI takes nothing returns nothing
    local trigger t = CreateTrigger()
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call BlzTriggerRegisterPlayerKeyEvent(t, Player(i), OSKEY_F7, 0, true)
        call BlzTriggerRegisterPlayerKeyEvent(t, Player(i), OSKEY_F7, 0, false)
        set i = i + 1
    endloop
    call TriggerAddAction(t, function wc3mm_OnKey)
    call TimerStart(CreateTimer(), 0.0, false, function wc3mm_BuildUI)
    set t = null
endfunction


function wc3mm_Init takes nothing returns nothing
    local trigger t = CreateTrigger()
    local trigger c = CreateTrigger()
    local integer i = 0
    set wc3mm_ht = InitHashtable()
    call wc3mm_InitCatalog()
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call TriggerRegisterPlayerUnitEvent(t, Player(i), EVENT_PLAYER_UNIT_SELECTED, null)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-mod", false)
        set wc3mm_step[i] = 10
        set wc3mm_tab[i] = 1
        set wc3mm_hover[i] = -1
        set wc3mm_filt[i * 2] = ""
        set wc3mm_filt[i * 2 + 1] = ""
        set wc3mm_status[i] = ""
        set i = i + 1
    endloop
    call TriggerAddAction(t, function wc3mm_OnSelect)
    call TriggerAddAction(c, function wc3mm_OnChat)
    call wc3mm_InitUI()
    set t = null
    set c = null
endfunction
