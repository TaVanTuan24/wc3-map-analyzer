//===========================================================================
// wc3mm Mod Menu - Custom UI "Warcraft Classic RPG" (Warcraft III 1.31.1)
// Can UI\wc3mm.toc + UI\wc3mm.fdf + UI\wc3mm\*.tga (Local Files).
// KHONG doi frame level (crash 1.31.1). Khung neo tao truoc nut tab/X.
//===========================================================================

function wc3mm_B36Byte takes integer d returns integer
    if d < 10 then
        return 48 + d
    endif
    return 55 + d
endfunction

function wc3mm_B36Char takes integer d returns string
    return SubString("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ", d, d + 1)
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

function wc3mm_AddI takes integer id, string rc, string name, boolean bi returns nothing
    local integer i
    if bi then
        if wc3mm_iBN >= wc3mm_MAX_BUILTIN then
            return
        endif
        set i = wc3mm_BI_BASE + wc3mm_iBN
        set wc3mm_iBN = wc3mm_iBN + 1
    else
        if wc3mm_iN >= wc3mm_MAX_CUSTOM then
            return
        endif
        set i = wc3mm_iN
        set wc3mm_iN = wc3mm_iN + 1
    endif
    set wc3mm_iId[i] = id
    set wc3mm_iCode[i] = rc
    set wc3mm_iName[i] = name
    set wc3mm_iKey[i] = StringCase(rc + " " + name, false)
endfunction

function wc3mm_AddU takes integer id, string rc, string name, boolean bi returns nothing
    local integer i
    if bi then
        if wc3mm_uBN >= wc3mm_MAX_BUILTIN then
            return
        endif
        set i = wc3mm_BI_BASE + wc3mm_uBN
        set wc3mm_uBN = wc3mm_uBN + 1
    else
        if wc3mm_uN >= wc3mm_MAX_CUSTOM then
            return
        endif
        set i = wc3mm_uN
        set wc3mm_uN = wc3mm_uN + 1
    endif
    set wc3mm_uId[i] = id
    set wc3mm_uCode[i] = rc
    set wc3mm_uName[i] = name
    set wc3mm_uKey[i] = StringCase(rc + " " + name, false)
    set wc3mm_uHero[i] = IsHeroUnitId(id)
    if wc3mm_uHero[i] then
        set wc3mm_uHeroN = wc3mm_uHeroN + 1
    endif
endfunction

// Job quet: tien to 2 ky tu (b0,b1); mode 0 = ky tu 3/4 trong 0-9A-Z (1296 ma), mode 1 = ky tu 4 la a-z (936 ma)
// kind: 0 item, 1 unit, 2 item can xac minh bang CreateItem (tien to khong chuan)
function wc3mm_AddJob takes integer kind, integer b0, integer b1, integer mode returns nothing
    set wc3mm_jKind[wc3mm_jN] = kind
    set wc3mm_jBase[wc3mm_jN] = (b0 * 256 + b1) * 65536
    set wc3mm_jMode[wc3mm_jN] = mode
    if mode == 0 then
        set wc3mm_scTotal = wc3mm_scTotal + 1296
    else
        set wc3mm_scTotal = wc3mm_scTotal + 936
    endif
    set wc3mm_jN = wc3mm_jN + 1
endfunction

function wc3mm_TryObj takes integer kind, integer raw, boolean bi returns boolean
    local string nm = GetObjectName(raw)
    local item it
    if nm == null or StringLength(nm) == 0 or nm == "Default string" then
        return false
    endif
    if kind == 2 then
        set it = CreateItem(raw, wc3mm_probeX, wc3mm_probeY)
        if it == null then
            return false
        endif
        call RemoveItem(it)
        set it = null
        set kind = 0
    endif
    if kind == 0 then
        call wc3mm_AddI(raw, wc3mm_Id2S(raw), nm, bi)
    else
        call wc3mm_AddU(raw, wc3mm_Id2S(raw), nm, bi)
    endif
    return true
endfunction

function wc3mm_CatN takes integer mode returns integer
    if mode == 0 then
        return wc3mm_iN + wc3mm_iBN
    endif
    return wc3mm_uN + wc3mm_uBN
endfunction

// chi so ao v (0..CatN-1) -> chi so mang that: muc custom truoc, muc goc WC3 (luu tu wc3mm_BI_BASE) sau
function wc3mm_Real takes integer mode, integer v returns integer
    local integer n = wc3mm_uN
    if mode == 0 then
        set n = wc3mm_iN
    endif
    if v < n then
        return v
    endif
    return wc3mm_BI_BASE + v - n
endfunction

function wc3mm_ValidIdx takes integer mode, integer idx returns boolean
    if mode == 0 then
        return (idx >= 0 and idx < wc3mm_iN) or (idx >= wc3mm_BI_BASE and idx < wc3mm_BI_BASE + wc3mm_iBN)
    endif
    return (idx >= 0 and idx < wc3mm_uN) or (idx >= wc3mm_BI_BASE and idx < wc3mm_BI_BASE + wc3mm_uBN)
endfunction

function wc3mm_TypeName takes integer pid returns string
    if wc3mm_utype[pid] == 1 then
        return "Loại: |cffffd700Hero|r"
    elseif wc3mm_utype[pid] == 2 then
        return "Loại: |cff9ec5feUnit|r"
    endif
    return "Loại: Tất cả"
endfunction

function wc3mm_FilterChunk takes nothing returns nothing
    local integer v = wc3mm_fPos
    local integer e = wc3mm_fPos + 100
    local integer n = wc3mm_CatN(wc3mm_fMode)
    local integer r
    local string k
    if e > n then
        set e = n
    endif
    loop
        exitwhen v >= e
        set r = wc3mm_Real(wc3mm_fMode, v)
        if wc3mm_fMode == 0 then
            set k = wc3mm_iKey[r]
        else
            set k = wc3mm_uKey[r]
        endif
        if wc3mm_fType == 0 or (wc3mm_fType == 1 and wc3mm_uHero[r]) or (wc3mm_fType == 2 and not wc3mm_uHero[r]) then
            if wc3mm_Contains(k, wc3mm_fNeedle) then
                set wc3mm_fRes[wc3mm_fN] = r
                set wc3mm_fN = wc3mm_fN + 1
            endif
        endif
        set v = v + 1
    endloop
endfunction

function wc3mm_Refilter takes integer pid, integer mode returns nothing
    local string needle = StringCase(wc3mm_filt[pid * 2 + mode], false)
    local integer ut = 0
    local string key
    local integer n = wc3mm_CatN(mode)
    if mode == 1 then
        set ut = wc3mm_utype[pid]
    endif
    set key = I2S(mode) + "|" + I2S(ut) + "|" + needle
    if key == wc3mm_fKey then
        return
    endif
    set wc3mm_fKey = key
    set wc3mm_fMode = mode
    set wc3mm_fType = ut
    set wc3mm_fNeedle = needle
    set wc3mm_fN = 0
    set wc3mm_fPos = 0
    loop
        exitwhen wc3mm_fPos >= n
        call ExecuteFunc("wc3mm_FilterChunk")
        set wc3mm_fPos = wc3mm_fPos + 100
    endloop
endfunction

function wc3mm_NoFilter takes integer pid, integer mode returns boolean
    return StringLength(wc3mm_filt[pid * 2 + mode]) == 0 and (mode == 0 or wc3mm_utype[pid] == 0)
endfunction

function wc3mm_ListCount takes integer pid, integer mode returns integer
    if wc3mm_NoFilter(pid, mode) then
        return wc3mm_CatN(mode)
    endif
    call wc3mm_Refilter(pid, mode)
    return wc3mm_fN
endfunction

function wc3mm_ListIdx takes integer pid, integer mode, integer k returns integer
    if wc3mm_NoFilter(pid, mode) then
        return wc3mm_Real(mode, k)
    endif
    call wc3mm_Refilter(pid, mode)
    return wc3mm_fRes[k]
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

function wc3mm_ScanLabel takes nothing returns string
    if wc3mm_scDone then
        return "|cff7fd17fĐã quét xong|r"
    endif
    if wc3mm_scTotal <= 0 then
        return "|cff999999Đang quét...|r"
    endif
    return "|cff999999Đang quét " + I2S(wc3mm_scProc * 100 / wc3mm_scTotal) + "%|r"
endfunction

function wc3mm_RenderTitle takes integer pid returns nothing
    local string t = "|cffe8c46aMod Menu|r  -  " + wc3mm_UnitLabel(wc3mm_GetSel(pid)) + "   |cffb8a27a(F7)|r   " + wc3mm_ScanLabel()
    if wc3mm_title != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_title, t)
    endif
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
    local boolean hero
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
        set hero = false
        if vis then
            set idx = wc3mm_ListIdx(pid, mode, wc3mm_page[pid] * 40 + k)
            if mode == 0 then
                set id = wc3mm_iId[idx]
            else
                set id = wc3mm_uId[idx]
                set hero = wc3mm_uHero[idx]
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
            if wc3mm_custom then
                if hero then
                    call BlzFrameSetText(wc3mm_slotBtn[k], "|cffffd700H|r")
                    call BlzFrameSetTexture(wc3mm_slotBg[k], "UI\\wc3mm\\slot_bg_hero.tga", 0, true)
                else
                    call BlzFrameSetText(wc3mm_slotBtn[k], "")
                    call BlzFrameSetTexture(wc3mm_slotBg[k], "UI\\wc3mm\\slot_bg.tga", 0, true)
                endif
            endif
            call BlzFrameSetVisible(wc3mm_slotBtn[k], vis)
        endif
        set k = k + 1
    endloop
    set s = "Trang " + I2S(wc3mm_page[pid] + 1) + "/" + I2S(pages) + "  (" + I2S(cnt) + " kết quả)"
    if not wc3mm_scDone then
        set s = s + "  " + wc3mm_ScanLabel()
    endif
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_pageTxt, s)
    endif
    set s = "Chủ: " + wc3mm_OwnerName(pid)
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_ownerBtn, s)
        call BlzFrameSetVisible(wc3mm_ownerBtn, mode == 1)
    endif
    set s = wc3mm_TypeName(pid)
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_typeBtn, s)
        call BlzFrameSetVisible(wc3mm_typeBtn, mode == 1)
    endif
endfunction

function wc3mm_Render takes integer pid returns nothing
    local integer tab = wc3mm_tab[pid]
    local integer i = 1
    if wc3mm_panel == null then
        return
    endif
    call wc3mm_HideTip(pid)
    call wc3mm_RenderTitle(pid)
    if GetLocalPlayer() == Player(pid) then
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

// Chi so unit: tao tam 1 unit o goc ngoai cung cua ban do (ngoai vung choi), doc chi so, xoa ngay.
// Moi rawcode chi do 1 lan, ket qua luu cache trong wc3mm_ht (khoa cha = rawcode, khoa con 7).
// Goi NGOAI moi khoi GetLocalPlayer() (dong bo cho tat ca nguoi choi).
function wc3mm_UnitStats takes integer id returns string
    local unit u
    local string s = ""
    local integer b
    local integer dn
    local integer ds
    if HaveSavedString(wc3mm_ht, id, 7) then
        return LoadStr(wc3mm_ht, id, 7)
    endif
    set u = CreateUnit(Player(PLAYER_NEUTRAL_PASSIVE), id, wc3mm_probeX, wc3mm_probeY, 0.0)
    if u != null then
        set b = BlzGetUnitBaseDamage(u, 0)
        set dn = BlzGetUnitDiceNumber(u, 0)
        set ds = BlzGetUnitDiceSides(u, 0)
        set s = "|cffe8c46aHP:|r " + I2S(BlzGetUnitMaxHP(u)) + "    |cffe8c46aMP:|r " + I2S(BlzGetUnitMaxMana(u))
        if b + dn > 0 then
            set s = s + "|n|cffe8c46aSát thương:|r " + I2S(b + dn) + " - " + I2S(b + dn * ds)
        else
            set s = s + "|n|cffe8c46aSát thương:|r 0"
        endif
        set s = s + "    |cffe8c46aTốc đánh:|r " + R2SW(BlzGetUnitAttackCooldown(u, 0), 1, 2) + "s"
        set s = s + "|n|cffe8c46aGiáp:|r " + R2SW(BlzGetUnitArmor(u), 1, 1) + "    |cffe8c46aTốc chạy:|r " + I2S(R2I(GetUnitDefaultMoveSpeed(u)))
        if IsUnitType(u, UNIT_TYPE_HERO) then
            set s = s + "|n|cffe8c46aSTR / AGI / INT:|r " + I2S(GetHeroStr(u, false)) + " / " + I2S(GetHeroAgi(u, false)) + " / " + I2S(GetHeroInt(u, false))
        endif
        call RemoveUnit(u)
        set u = null
    endif
    call SaveStr(wc3mm_ht, id, 7, s)
    return s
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
    local string tag
    local string st = ""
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
        set tag = "|cffb8a27a[ITEM]|r"
    else
        set id = wc3mm_uId[idx]
        set nm = wc3mm_uName[idx]
        set rc = wc3mm_uCode[idx]
        if wc3mm_uHero[idx] then
            set tag = "|cffffd700[HERO]|r"
        else
            set tag = "|cff9ec5fe[UNIT]|r"
        endif
        set st = wc3mm_UnitStats(id)
    endif
    set ic = wc3mm_Icon(id)
    set body = BlzGetAbilityExtendedTooltip(id, 0)
    if body == null or StringLength(body) == 0 then
        set body = BlzGetAbilityTooltip(id, 0)
    endif
    if body == null or StringLength(body) == 0 then
        set body = "Không có mô tả chi tiết."
    endif
    if StringLength(st) > 0 then
        set body = st + "|n|n" + body
    endif
    if mode == 0 then
        set body = body + "|n|n|cff8c8c8cClick: tạo item tại unit đang chọn|r"
    else
        set body = body + "|n|n|cff8c8c8cClick: tạo unit (" + wc3mm_OwnerName(pid) + ")|r"
    endif
    set title = "|cffffcc00" + nm + "|r|n|cff99aacc[" + rc + "]|r  " + tag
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
        if wc3mm_open[p] then
            call wc3mm_RenderTitle(p)
            if wc3mm_tab[p] >= 2 then
                call wc3mm_RenderList(p)
            endif
        endif
        set p = p + 1
    endloop
endfunction

function wc3mm_ScanDoneMsg takes nothing returns nothing
    local integer p = 0
    local string s = "|cffe8c46a[Mod Menu]|r Đã quét xong: |cffffffff" + I2S(wc3mm_iN + wc3mm_iBN) + "|r item, |cffffffff" + I2S(wc3mm_uN + wc3mm_uBN) + "|r unit (|cffffd700" + I2S(wc3mm_uHeroN) + "|r hero). Bấm F7 để mở."
    loop
        exitwhen p >= bj_MAX_PLAYERS
        if GetPlayerController(Player(p)) == MAP_CONTROL_USER and GetPlayerSlotState(Player(p)) == PLAYER_SLOT_STATE_PLAYING then
            call DisplayTimedTextToPlayer(Player(p), 0, 0, 6.0, s)
        endif
        set p = p + 1
    endloop
endfunction

// Moi tick 0.01s quet wc3mm_SCAN_BUDGET ma: (1) danh sach item/unit goc WC3, (2) cac job tien to
// quet DU 1296 (hoac 936) ma moi tien to, KHONG dung som.
function wc3mm_ScanStep takes nothing returns nothing
    local integer budget = wc3mm_SCAN_BUDGET
    local integer j
    local integer pos
    local integer raw
    local integer n
    local integer kind
    local boolean hit = false
    loop
        exitwhen budget <= 0
        if wc3mm_blPos < wc3mm_blN then
            set kind = 1
            if wc3mm_blPos < wc3mm_blItemN then
                set kind = 0
            endif
            if wc3mm_TryObj(kind, wc3mm_blId[wc3mm_blPos], true) then
                set hit = true
            endif
            set wc3mm_blPos = wc3mm_blPos + 1
        else
            set j = wc3mm_scJob
            if j >= wc3mm_jN then
                set wc3mm_scDone = true
                call PauseTimer(wc3mm_scTmr)
                call DestroyTimer(wc3mm_scTmr)
                set wc3mm_scTmr = null
                set wc3mm_fKey = "#"
                call wc3mm_ScanRefresh()
                call wc3mm_ScanDoneMsg()
                return
            endif
            set pos = wc3mm_scPos
            if wc3mm_jMode[j] == 0 then
                set n = 1296
                set raw = wc3mm_jBase[j] + wc3mm_B36Byte(pos / 36) * 256 + wc3mm_B36Byte(pos - (pos / 36) * 36)
            else
                set n = 936
                set raw = wc3mm_jBase[j] + wc3mm_B36Byte(pos / 26) * 256 + 97 + pos - (pos / 26) * 26
            endif
            if wc3mm_TryObj(wc3mm_jKind[j], raw, false) then
                set hit = true
            endif
            set wc3mm_scPos = pos + 1
            if wc3mm_scPos >= n then
                set wc3mm_scJob = j + 1
                set wc3mm_scPos = 0
            endif
        endif
        set wc3mm_scProc = wc3mm_scProc + 1
        set budget = budget - 1
    endloop
    if hit then
        set wc3mm_fKey = "#"
    endif
    set wc3mm_scTick = wc3mm_scTick + 1
    if wc3mm_scTick - (wc3mm_scTick / 20) * 20 == 0 then
        call wc3mm_ScanRefresh()
    endif
endfunction

// <<WC3MM_GENERATED_BEGIN>>
// Danh sach rawcode item (282) + unit (842) goc WC3 - quet truoc tien, hien sau muc custom
function wc3mm_BL0 takes nothing returns nothing
    set wc3mm_blId[0] = 'TALT'
    set wc3mm_blId[1] = 'TWN1'
    set wc3mm_blId[2] = 'TWN2'
    set wc3mm_blId[3] = 'TWN3'
    set wc3mm_blId[4] = 'afac'
    set wc3mm_blId[5] = 'ajen'
    set wc3mm_blId[6] = 'amrc'
    set wc3mm_blId[7] = 'anfg'
    set wc3mm_blId[8] = 'ankh'
    set wc3mm_blId[9] = 'arsc'
    set wc3mm_blId[10] = 'arsh'
    set wc3mm_blId[11] = 'asbl'
    set wc3mm_blId[12] = 'axas'
    set wc3mm_blId[13] = 'azhr'
    set wc3mm_blId[14] = 'belv'
    set wc3mm_blId[15] = 'bfhr'
    set wc3mm_blId[16] = 'bgst'
    set wc3mm_blId[17] = 'blba'
    set wc3mm_blId[18] = 'brac'
    set wc3mm_blId[19] = 'brag'
    set wc3mm_blId[20] = 'bspd'
    set wc3mm_blId[21] = 'btst'
    set wc3mm_blId[22] = 'bzbe'
    set wc3mm_blId[23] = 'bzbf'
    set wc3mm_blId[24] = 'ccmd'
    set wc3mm_blId[25] = 'ches'
    set wc3mm_blId[26] = 'ciri'
    set wc3mm_blId[27] = 'ckng'
    set wc3mm_blId[28] = 'clfm'
    set wc3mm_blId[29] = 'clsd'
    set wc3mm_blId[30] = 'cnhn'
    set wc3mm_blId[31] = 'cnob'
    set wc3mm_blId[32] = 'cosl'
    set wc3mm_blId[33] = 'crdt'
    set wc3mm_blId[34] = 'crys'
    set wc3mm_blId[35] = 'desc'
    set wc3mm_blId[36] = 'dkfw'
    set wc3mm_blId[37] = 'dphe'
    set wc3mm_blId[38] = 'drph'
    set wc3mm_blId[39] = 'dsum'
    set wc3mm_blId[40] = 'dthb'
    set wc3mm_blId[41] = 'dtsb'
    set wc3mm_blId[42] = 'dust'
    set wc3mm_blId[43] = 'engs'
    set wc3mm_blId[44] = 'envl'
    set wc3mm_blId[45] = 'esaz'
    set wc3mm_blId[46] = 'evtl'
    set wc3mm_blId[47] = 'fgdg'
    set wc3mm_blId[48] = 'fgfh'
    set wc3mm_blId[49] = 'fgrd'
    set wc3mm_blId[50] = 'fgrg'
    set wc3mm_blId[51] = 'fgsk'
    set wc3mm_blId[52] = 'fgun'
    set wc3mm_blId[53] = 'flag'
    set wc3mm_blId[54] = 'frgd'
    set wc3mm_blId[55] = 'frhg'
    set wc3mm_blId[56] = 'fwss'
    set wc3mm_blId[57] = 'gcel'
    set wc3mm_blId[58] = 'gemt'
    set wc3mm_blId[59] = 'gfor'
    set wc3mm_blId[60] = 'gldo'
    set wc3mm_blId[61] = 'glsk'
    set wc3mm_blId[62] = 'gmfr'
    set wc3mm_blId[63] = 'gobm'
    set wc3mm_blId[64] = 'gold'
    set wc3mm_blId[65] = 'gomn'
    set wc3mm_blId[66] = 'gopr'
    set wc3mm_blId[67] = 'grsl'
    set wc3mm_blId[68] = 'gsou'
    set wc3mm_blId[69] = 'guvi'
    set wc3mm_blId[70] = 'gvsm'
    set wc3mm_blId[71] = 'hbth'
    set wc3mm_blId[72] = 'hcun'
    set wc3mm_blId[73] = 'hlst'
    set wc3mm_blId[74] = 'horl'
    set wc3mm_blId[75] = 'hslv'
    set wc3mm_blId[76] = 'hval'
    set wc3mm_blId[77] = 'infs'
    set wc3mm_blId[78] = 'iwbr'
    set wc3mm_blId[79] = 'jdrn'
    set wc3mm_blId[80] = 'jpnt'
    set wc3mm_blId[81] = 'k3m1'
    set wc3mm_blId[82] = 'k3m2'
    set wc3mm_blId[83] = 'k3m3'
    set wc3mm_blId[84] = 'kgal'
    set wc3mm_blId[85] = 'klmm'
    set wc3mm_blId[86] = 'kpin'
    set wc3mm_blId[87] = 'ktrm'
    set wc3mm_blId[88] = 'kybl'
    set wc3mm_blId[89] = 'kygh'
    set wc3mm_blId[90] = 'kymn'
    set wc3mm_blId[91] = 'kysn'
    set wc3mm_blId[92] = 'ledg'
    set wc3mm_blId[93] = 'lgdh'
    set wc3mm_blId[94] = 'lhst'
    set wc3mm_blId[95] = 'lmbr'
    set wc3mm_blId[96] = 'lnrn'
    set wc3mm_blId[97] = 'lure'
    set wc3mm_blId[98] = 'manh'
    set wc3mm_blId[99] = 'mcou'
    set wc3mm_blId[100] = 'mcri'
    set wc3mm_blId[101] = 'mdpb'
    set wc3mm_blId[102] = 'mgtk'
    set wc3mm_blId[103] = 'mlst'
    set wc3mm_blId[104] = 'mnsf'
    set wc3mm_blId[105] = 'mnst'
    set wc3mm_blId[106] = 'modt'
    set wc3mm_blId[107] = 'moon'
    set wc3mm_blId[108] = 'mort'
    set wc3mm_blId[109] = 'nflg'
    set wc3mm_blId[110] = 'nspi'
    set wc3mm_blId[111] = 'ocor'
    set wc3mm_blId[112] = 'odef'
    set wc3mm_blId[113] = 'ofir'
    set wc3mm_blId[114] = 'oflg'
    set wc3mm_blId[115] = 'ofr2'
    set wc3mm_blId[116] = 'ofro'
    set wc3mm_blId[117] = 'oli2'
    set wc3mm_blId[118] = 'olig'
    set wc3mm_blId[119] = 'oslo'
    set wc3mm_blId[120] = 'oven'
    set wc3mm_blId[121] = 'pams'
    set wc3mm_blId[122] = 'pclr'
    set wc3mm_blId[123] = 'pdiv'
    set wc3mm_blId[124] = 'penr'
    set wc3mm_blId[125] = 'pghe'
    set wc3mm_blId[126] = 'pgin'
    set wc3mm_blId[127] = 'pgma'
    set wc3mm_blId[128] = 'phea'
    set wc3mm_blId[129] = 'phlt'
    set wc3mm_blId[130] = 'pinv'
    set wc3mm_blId[131] = 'plcl'
    set wc3mm_blId[132] = 'pman'
    set wc3mm_blId[133] = 'pmna'
    set wc3mm_blId[134] = 'pnvl'
    set wc3mm_blId[135] = 'pnvu'
    set wc3mm_blId[136] = 'pomn'
    set wc3mm_blId[137] = 'pres'
    set wc3mm_blId[138] = 'prvt'
    set wc3mm_blId[139] = 'pspd'
    set wc3mm_blId[140] = 'rag1'
    set wc3mm_blId[141] = 'ram1'
    set wc3mm_blId[142] = 'ram2'
    set wc3mm_blId[143] = 'ram3'
    set wc3mm_blId[144] = 'ram4'
    set wc3mm_blId[145] = 'rat3'
    set wc3mm_blId[146] = 'rat6'
    set wc3mm_blId[147] = 'rat9'
    set wc3mm_blId[148] = 'ratc'
    set wc3mm_blId[149] = 'ratf'
    set wc3mm_blId[150] = 'rde0'
    set wc3mm_blId[151] = 'rde1'
    set wc3mm_blId[152] = 'rde2'
    set wc3mm_blId[153] = 'rde3'
    set wc3mm_blId[154] = 'rde4'
    set wc3mm_blId[155] = 'rdis'
    set wc3mm_blId[156] = 'rej1'
    set wc3mm_blId[157] = 'rej2'
    set wc3mm_blId[158] = 'rej3'
    set wc3mm_blId[159] = 'rej4'
    set wc3mm_blId[160] = 'rej5'
    set wc3mm_blId[161] = 'rej6'
    set wc3mm_blId[162] = 'rhe1'
    set wc3mm_blId[163] = 'rhe2'
    set wc3mm_blId[164] = 'rhe3'
    set wc3mm_blId[165] = 'rhth'
    set wc3mm_blId[166] = 'rin1'
    set wc3mm_blId[167] = 'ritd'
    set wc3mm_blId[168] = 'rlif'
    set wc3mm_blId[169] = 'rma2'
    set wc3mm_blId[170] = 'rman'
    set wc3mm_blId[171] = 'rnec'
    set wc3mm_blId[172] = 'rnsp'
    set wc3mm_blId[173] = 'rots'
    set wc3mm_blId[174] = 'rre1'
    set wc3mm_blId[175] = 'rre2'
    set wc3mm_blId[176] = 'rreb'
    set wc3mm_blId[177] = 'rres'
    set wc3mm_blId[178] = 'rspd'
    set wc3mm_blId[179] = 'rspl'
    set wc3mm_blId[180] = 'rsps'
    set wc3mm_blId[181] = 'rst1'
    set wc3mm_blId[182] = 'rugt'
    set wc3mm_blId[183] = 'rump'
    set wc3mm_blId[184] = 'rwat'
    set wc3mm_blId[185] = 'rwiz'
    set wc3mm_blId[186] = 'sand'
    set wc3mm_blId[187] = 'sbch'
    set wc3mm_blId[188] = 'sbok'
    set wc3mm_blId[189] = 'schl'
    set wc3mm_blId[190] = 'sclp'
    set wc3mm_blId[191] = 'scul'
    set wc3mm_blId[192] = 'sehr'
    set wc3mm_blId[193] = 'sfog'
    set wc3mm_blId[194] = 'shar'
    set wc3mm_blId[195] = 'shas'
    set wc3mm_blId[196] = 'shcw'
    set wc3mm_blId[197] = 'shdt'
    set wc3mm_blId[198] = 'shea'
    set wc3mm_blId[199] = 'shen'
    set wc3mm_blId[200] = 'shhn'
    set wc3mm_blId[201] = 'shrs'
    set wc3mm_blId[202] = 'shtm'
    set wc3mm_blId[203] = 'shwd'
    set wc3mm_blId[204] = 'silk'
    set wc3mm_blId[205] = 'skrt'
    set wc3mm_blId[206] = 'sksh'
    set wc3mm_blId[207] = 'skul'
    set wc3mm_blId[208] = 'sman'
    set wc3mm_blId[209] = 'sneg'
    set wc3mm_blId[210] = 'sor1'
    set wc3mm_blId[211] = 'sor2'
    set wc3mm_blId[212] = 'sor3'
    set wc3mm_blId[213] = 'sor4'
    set wc3mm_blId[214] = 'sor5'
    set wc3mm_blId[215] = 'sor6'
    set wc3mm_blId[216] = 'sor7'
    set wc3mm_blId[217] = 'sor8'
    set wc3mm_blId[218] = 'sor9'
    set wc3mm_blId[219] = 'sora'
    set wc3mm_blId[220] = 'sorf'
    set wc3mm_blId[221] = 'soul'
    set wc3mm_blId[222] = 'spre'
    set wc3mm_blId[223] = 'sprn'
    set wc3mm_blId[224] = 'spro'
    set wc3mm_blId[225] = 'spsh'
    set wc3mm_blId[226] = 'spur'
    set wc3mm_blId[227] = 'srbd'
    set wc3mm_blId[228] = 'sreg'
    set wc3mm_blId[229] = 'sres'
    set wc3mm_blId[230] = 'sror'
    set wc3mm_blId[231] = 'srrc'
    set wc3mm_blId[232] = 'srtl'
    set wc3mm_blId[233] = 'ssan'
    set wc3mm_blId[234] = 'ssil'
    set wc3mm_blId[235] = 'stel'
    set wc3mm_blId[236] = 'stpg'
    set wc3mm_blId[237] = 'stre'
    set wc3mm_blId[238] = 'stwa'
    set wc3mm_blId[239] = 'stwp'
    set wc3mm_blId[240] = 'tbak'
    set wc3mm_blId[241] = 'tbar'
    set wc3mm_blId[242] = 'tbsm'
    set wc3mm_blId[243] = 'tcas'
    set wc3mm_blId[244] = 'tdex'
    set wc3mm_blId[245] = 'tdx2'
    set wc3mm_blId[246] = 'tels'
    set wc3mm_blId[247] = 'texp'
    set wc3mm_blId[248] = 'tfar'
    set wc3mm_blId[249] = 'tgrh'
    set wc3mm_blId[250] = 'tgxp'
    set wc3mm_blId[251] = 'thdm'
    set wc3mm_blId[252] = 'thle'
    set wc3mm_blId[253] = 'tin2'
    set wc3mm_blId[254] = 'tint'
    set wc3mm_blId[255] = 'tkno'
    set wc3mm_blId[256] = 'tlum'
    set wc3mm_blId[257] = 'tmmt'
    set wc3mm_blId[258] = 'tmsc'
    set wc3mm_blId[259] = 'totw'
    set wc3mm_blId[260] = 'tpow'
    set wc3mm_blId[261] = 'tret'
    set wc3mm_blId[262] = 'tsct'
    set wc3mm_blId[263] = 'tst2'
    set wc3mm_blId[264] = 'tstr'
    set wc3mm_blId[265] = 'uflg'
    set wc3mm_blId[266] = 'vamp'
    set wc3mm_blId[267] = 'vddl'
    set wc3mm_blId[268] = 'war2'
    set wc3mm_blId[269] = 'ward'
    set wc3mm_blId[270] = 'wcyc'
    set wc3mm_blId[271] = 'whwd'
    set wc3mm_blId[272] = 'wild'
    set wc3mm_blId[273] = 'will'
    set wc3mm_blId[274] = 'wlsd'
    set wc3mm_blId[275] = 'wneg'
    set wc3mm_blId[276] = 'wneu'
    set wc3mm_blId[277] = 'wolg'
    set wc3mm_blId[278] = 'woms'
    set wc3mm_blId[279] = 'wshs'
    set wc3mm_blId[280] = 'wswd'
    set wc3mm_blId[281] = 'wtlg'
    set wc3mm_blId[282] = 'Ecen'
    set wc3mm_blId[283] = 'Edem'
    set wc3mm_blId[284] = 'Edmm'
    set wc3mm_blId[285] = 'Eevi'
    set wc3mm_blId[286] = 'Eevm'
    set wc3mm_blId[287] = 'Efur'
    set wc3mm_blId[288] = 'Eidm'
    set wc3mm_blId[289] = 'Eill'
    set wc3mm_blId[290] = 'Eilm'
    set wc3mm_blId[291] = 'Ekee'
    set wc3mm_blId[292] = 'Ekgg'
    set wc3mm_blId[293] = 'Emfr'
    set wc3mm_blId[294] = 'Emns'
    set wc3mm_blId[295] = 'Emoo'
    set wc3mm_blId[296] = 'Etyr'
    set wc3mm_blId[297] = 'Ewar'
    set wc3mm_blId[298] = 'Ewrd'
    set wc3mm_blId[299] = 'HERO'
endfunction

function wc3mm_BL1 takes nothing returns nothing
    set wc3mm_blId[300] = 'Hamg'
    set wc3mm_blId[301] = 'Hant'
    set wc3mm_blId[302] = 'Hapm'
    set wc3mm_blId[303] = 'Harf'
    set wc3mm_blId[304] = 'Hart'
    set wc3mm_blId[305] = 'Hblm'
    set wc3mm_blId[306] = 'Hdgo'
    set wc3mm_blId[307] = 'Hgam'
    set wc3mm_blId[308] = 'Hhkl'
    set wc3mm_blId[309] = 'Hjai'
    set wc3mm_blId[310] = 'Hkal'
    set wc3mm_blId[311] = 'Hlgr'
    set wc3mm_blId[312] = 'Hmbr'
    set wc3mm_blId[313] = 'Hmgd'
    set wc3mm_blId[314] = 'Hmkg'
    set wc3mm_blId[315] = 'Hpal'
    set wc3mm_blId[316] = 'Hpb1'
    set wc3mm_blId[317] = 'Hpb2'
    set wc3mm_blId[318] = 'Huth'
    set wc3mm_blId[319] = 'Hvsh'
    set wc3mm_blId[320] = 'Hvwd'
    set wc3mm_blId[321] = 'Naka'
    set wc3mm_blId[322] = 'Nal2'
    set wc3mm_blId[323] = 'Nal3'
    set wc3mm_blId[324] = 'Nalc'
    set wc3mm_blId[325] = 'Nalm'
    set wc3mm_blId[326] = 'Nbbc'
    set wc3mm_blId[327] = 'Nbrn'
    set wc3mm_blId[328] = 'Nbst'
    set wc3mm_blId[329] = 'Nfir'
    set wc3mm_blId[330] = 'Nkjx'
    set wc3mm_blId[331] = 'Nklj'
    set wc3mm_blId[332] = 'Nmag'
    set wc3mm_blId[333] = 'Nman'
    set wc3mm_blId[334] = 'Nngs'
    set wc3mm_blId[335] = 'Npbm'
    set wc3mm_blId[336] = 'Npld'
    set wc3mm_blId[337] = 'Nplh'
    set wc3mm_blId[338] = 'Nrob'
    set wc3mm_blId[339] = 'Nsjs'
    set wc3mm_blId[340] = 'Ntin'
    set wc3mm_blId[341] = 'Obla'
    set wc3mm_blId[342] = 'Ocb2'
    set wc3mm_blId[343] = 'Ocbh'
    set wc3mm_blId[344] = 'Odrt'
    set wc3mm_blId[345] = 'Ofar'
    set wc3mm_blId[346] = 'Ogld'
    set wc3mm_blId[347] = 'Ogrh'
    set wc3mm_blId[348] = 'Opgh'
    set wc3mm_blId[349] = 'Orex'
    set wc3mm_blId[350] = 'Orkn'
    set wc3mm_blId[351] = 'Osam'
    set wc3mm_blId[352] = 'Oshd'
    set wc3mm_blId[353] = 'Otcc'
    set wc3mm_blId[354] = 'Otch'
    set wc3mm_blId[355] = 'Othr'
    set wc3mm_blId[356] = 'Uanb'
    set wc3mm_blId[357] = 'Ubal'
    set wc3mm_blId[358] = 'Uclc'
    set wc3mm_blId[359] = 'Ucrl'
    set wc3mm_blId[360] = 'Udea'
    set wc3mm_blId[361] = 'Udre'
    set wc3mm_blId[362] = 'Udth'
    set wc3mm_blId[363] = 'Uear'
    set wc3mm_blId[364] = 'Uktl'
    set wc3mm_blId[365] = 'Ulic'
    set wc3mm_blId[366] = 'Umal'
    set wc3mm_blId[367] = 'Usyl'
    set wc3mm_blId[368] = 'Utic'
    set wc3mm_blId[369] = 'Uvar'
    set wc3mm_blId[370] = 'Uvng'
    set wc3mm_blId[371] = 'Uwar'
    set wc3mm_blId[372] = 'eaoe'
    set wc3mm_blId[373] = 'eaom'
    set wc3mm_blId[374] = 'eaow'
    set wc3mm_blId[375] = 'earc'
    set wc3mm_blId[376] = 'eate'
    set wc3mm_blId[377] = 'ebal'
    set wc3mm_blId[378] = 'ebsh'
    set wc3mm_blId[379] = 'echm'
    set wc3mm_blId[380] = 'edcm'
    set wc3mm_blId[381] = 'eden'
    set wc3mm_blId[382] = 'edes'
    set wc3mm_blId[383] = 'edob'
    set wc3mm_blId[384] = 'edoc'
    set wc3mm_blId[385] = 'edos'
    set wc3mm_blId[386] = 'edot'
    set wc3mm_blId[387] = 'edry'
    set wc3mm_blId[388] = 'edtm'
    set wc3mm_blId[389] = 'efdr'
    set wc3mm_blId[390] = 'efon'
    set wc3mm_blId[391] = 'egol'
    set wc3mm_blId[392] = 'ehip'
    set wc3mm_blId[393] = 'ehpr'
    set wc3mm_blId[394] = 'eilw'
    set wc3mm_blId[395] = 'emow'
    set wc3mm_blId[396] = 'emtg'
    set wc3mm_blId[397] = 'enec'
    set wc3mm_blId[398] = 'ensh'
    set wc3mm_blId[399] = 'esen'
    set wc3mm_blId[400] = 'eshd'
    set wc3mm_blId[401] = 'eshy'
    set wc3mm_blId[402] = 'espv'
    set wc3mm_blId[403] = 'etoa'
    set wc3mm_blId[404] = 'etoe'
    set wc3mm_blId[405] = 'etol'
    set wc3mm_blId[406] = 'etrp'
    set wc3mm_blId[407] = 'etrs'
    set wc3mm_blId[408] = 'even'
    set wc3mm_blId[409] = 'ewsp'
    set wc3mm_blId[410] = 'halt'
    set wc3mm_blId[411] = 'harm'
    set wc3mm_blId[412] = 'haro'
    set wc3mm_blId[413] = 'hars'
    set wc3mm_blId[414] = 'hatw'
    set wc3mm_blId[415] = 'hbar'
    set wc3mm_blId[416] = 'hbew'
    set wc3mm_blId[417] = 'hbla'
    set wc3mm_blId[418] = 'hbot'
    set wc3mm_blId[419] = 'hbsh'
    set wc3mm_blId[420] = 'hcas'
    set wc3mm_blId[421] = 'hcth'
    set wc3mm_blId[422] = 'hctw'
    set wc3mm_blId[423] = 'hdes'
    set wc3mm_blId[424] = 'hdhw'
    set wc3mm_blId[425] = 'hfoo'
    set wc3mm_blId[426] = 'hgra'
    set wc3mm_blId[427] = 'hgry'
    set wc3mm_blId[428] = 'hgtw'
    set wc3mm_blId[429] = 'hgyr'
    set wc3mm_blId[430] = 'hhdl'
    set wc3mm_blId[431] = 'hhes'
    set wc3mm_blId[432] = 'hhou'
    set wc3mm_blId[433] = 'hkee'
    set wc3mm_blId[434] = 'hkni'
    set wc3mm_blId[435] = 'hlum'
    set wc3mm_blId[436] = 'hmil'
    set wc3mm_blId[437] = 'hmpr'
    set wc3mm_blId[438] = 'hmtm'
    set wc3mm_blId[439] = 'hmtt'
    set wc3mm_blId[440] = 'hpea'
    set wc3mm_blId[441] = 'hphx'
    set wc3mm_blId[442] = 'hprt'
    set wc3mm_blId[443] = 'hpxe'
    set wc3mm_blId[444] = 'hrdh'
    set wc3mm_blId[445] = 'hrif'
    set wc3mm_blId[446] = 'hrtt'
    set wc3mm_blId[447] = 'hshy'
    set wc3mm_blId[448] = 'hsor'
    set wc3mm_blId[449] = 'hspt'
    set wc3mm_blId[450] = 'htow'
    set wc3mm_blId[451] = 'hvlt'
    set wc3mm_blId[452] = 'hwat'
    set wc3mm_blId[453] = 'hwt2'
    set wc3mm_blId[454] = 'hwt3'
    set wc3mm_blId[455] = 'hwtw'
    set wc3mm_blId[456] = 'nadk'
    set wc3mm_blId[457] = 'nadr'
    set wc3mm_blId[458] = 'nadw'
    set wc3mm_blId[459] = 'nahy'
    set wc3mm_blId[460] = 'nalb'
    set wc3mm_blId[461] = 'nanb'
    set wc3mm_blId[462] = 'nanc'
    set wc3mm_blId[463] = 'nane'
    set wc3mm_blId[464] = 'nanm'
    set wc3mm_blId[465] = 'nano'
    set wc3mm_blId[466] = 'nanw'
    set wc3mm_blId[467] = 'narg'
    set wc3mm_blId[468] = 'nass'
    set wc3mm_blId[469] = 'nba2'
    set wc3mm_blId[470] = 'nbal'
    set wc3mm_blId[471] = 'nban'
    set wc3mm_blId[472] = 'nbda'
    set wc3mm_blId[473] = 'nbdk'
    set wc3mm_blId[474] = 'nbdm'
    set wc3mm_blId[475] = 'nbdo'
    set wc3mm_blId[476] = 'nbdr'
    set wc3mm_blId[477] = 'nbds'
    set wc3mm_blId[478] = 'nbdw'
    set wc3mm_blId[479] = 'nbee'
    set wc3mm_blId[480] = 'nbel'
    set wc3mm_blId[481] = 'nbfl'
    set wc3mm_blId[482] = 'nbld'
    set wc3mm_blId[483] = 'nbnb'
    set wc3mm_blId[484] = 'nbot'
    set wc3mm_blId[485] = 'nbrg'
    set wc3mm_blId[486] = 'nbse'
    set wc3mm_blId[487] = 'nbsm'
    set wc3mm_blId[488] = 'nbsp'
    set wc3mm_blId[489] = 'nbsw'
    set wc3mm_blId[490] = 'nbt1'
    set wc3mm_blId[491] = 'nbt2'
    set wc3mm_blId[492] = 'nbwd'
    set wc3mm_blId[493] = 'nbwm'
    set wc3mm_blId[494] = 'nbzd'
    set wc3mm_blId[495] = 'nbzk'
    set wc3mm_blId[496] = 'nbzw'
    set wc3mm_blId[497] = 'ncap'
    set wc3mm_blId[498] = 'ncat'
    set wc3mm_blId[499] = 'ncaw'
    set wc3mm_blId[500] = 'ncb0'
    set wc3mm_blId[501] = 'ncb1'
    set wc3mm_blId[502] = 'ncb2'
    set wc3mm_blId[503] = 'ncb3'
    set wc3mm_blId[504] = 'ncb4'
    set wc3mm_blId[505] = 'ncb5'
    set wc3mm_blId[506] = 'ncb6'
    set wc3mm_blId[507] = 'ncb7'
    set wc3mm_blId[508] = 'ncb8'
    set wc3mm_blId[509] = 'ncb9'
    set wc3mm_blId[510] = 'ncba'
    set wc3mm_blId[511] = 'ncbb'
    set wc3mm_blId[512] = 'ncbc'
    set wc3mm_blId[513] = 'ncbd'
    set wc3mm_blId[514] = 'ncbe'
    set wc3mm_blId[515] = 'ncbf'
    set wc3mm_blId[516] = 'ncea'
    set wc3mm_blId[517] = 'ncen'
    set wc3mm_blId[518] = 'ncer'
    set wc3mm_blId[519] = 'ncfs'
    set wc3mm_blId[520] = 'ncg1'
    set wc3mm_blId[521] = 'ncg2'
    set wc3mm_blId[522] = 'ncg3'
    set wc3mm_blId[523] = 'ncgb'
    set wc3mm_blId[524] = 'nchg'
    set wc3mm_blId[525] = 'nchp'
    set wc3mm_blId[526] = 'nchr'
    set wc3mm_blId[527] = 'nchw'
    set wc3mm_blId[528] = 'ncim'
    set wc3mm_blId[529] = 'nckb'
    set wc3mm_blId[530] = 'ncks'
    set wc3mm_blId[531] = 'ncmw'
    set wc3mm_blId[532] = 'ncnk'
    set wc3mm_blId[533] = 'ncnt'
    set wc3mm_blId[534] = 'ncop'
    set wc3mm_blId[535] = 'ncp2'
    set wc3mm_blId[536] = 'ncp3'
    set wc3mm_blId[537] = 'ncpn'
    set wc3mm_blId[538] = 'ncrb'
    set wc3mm_blId[539] = 'nct1'
    set wc3mm_blId[540] = 'nct2'
    set wc3mm_blId[541] = 'ncta'
    set wc3mm_blId[542] = 'ncte'
    set wc3mm_blId[543] = 'nctl'
    set wc3mm_blId[544] = 'ndch'
    set wc3mm_blId[545] = 'nder'
    set wc3mm_blId[546] = 'ndfl'
    set wc3mm_blId[547] = 'ndgt'
    set wc3mm_blId[548] = 'ndh0'
    set wc3mm_blId[549] = 'ndh1'
    set wc3mm_blId[550] = 'ndh2'
    set wc3mm_blId[551] = 'ndh3'
    set wc3mm_blId[552] = 'ndh4'
    set wc3mm_blId[553] = 'ndke'
    set wc3mm_blId[554] = 'ndkw'
    set wc3mm_blId[555] = 'ndmg'
    set wc3mm_blId[556] = 'ndmu'
    set wc3mm_blId[557] = 'ndog'
    set wc3mm_blId[558] = 'ndqn'
    set wc3mm_blId[559] = 'ndqp'
    set wc3mm_blId[560] = 'ndqs'
    set wc3mm_blId[561] = 'ndqt'
    set wc3mm_blId[562] = 'ndqv'
    set wc3mm_blId[563] = 'ndr1'
    set wc3mm_blId[564] = 'ndr2'
    set wc3mm_blId[565] = 'ndr3'
    set wc3mm_blId[566] = 'ndrb'
    set wc3mm_blId[567] = 'ndrd'
    set wc3mm_blId[568] = 'ndrf'
    set wc3mm_blId[569] = 'ndrg'
    set wc3mm_blId[570] = 'ndrh'
    set wc3mm_blId[571] = 'ndrj'
    set wc3mm_blId[572] = 'ndrk'
    set wc3mm_blId[573] = 'ndrl'
    set wc3mm_blId[574] = 'ndrm'
    set wc3mm_blId[575] = 'ndrn'
    set wc3mm_blId[576] = 'ndro'
    set wc3mm_blId[577] = 'ndrp'
    set wc3mm_blId[578] = 'ndrr'
    set wc3mm_blId[579] = 'ndrs'
    set wc3mm_blId[580] = 'ndrt'
    set wc3mm_blId[581] = 'ndru'
    set wc3mm_blId[582] = 'ndrv'
    set wc3mm_blId[583] = 'ndrw'
    set wc3mm_blId[584] = 'ndrz'
    set wc3mm_blId[585] = 'ndsa'
    set wc3mm_blId[586] = 'ndt1'
    set wc3mm_blId[587] = 'ndt2'
    set wc3mm_blId[588] = 'ndtb'
    set wc3mm_blId[589] = 'ndth'
    set wc3mm_blId[590] = 'ndtp'
    set wc3mm_blId[591] = 'ndtr'
    set wc3mm_blId[592] = 'ndtt'
    set wc3mm_blId[593] = 'ndtw'
    set wc3mm_blId[594] = 'ndwm'
    set wc3mm_blId[595] = 'nech'
    set wc3mm_blId[596] = 'necr'
    set wc3mm_blId[597] = 'nef0'
    set wc3mm_blId[598] = 'nef1'
    set wc3mm_blId[599] = 'nef2'
endfunction

function wc3mm_BL2 takes nothing returns nothing
    set wc3mm_blId[600] = 'nef3'
    set wc3mm_blId[601] = 'nef4'
    set wc3mm_blId[602] = 'nef5'
    set wc3mm_blId[603] = 'nef6'
    set wc3mm_blId[604] = 'nef7'
    set wc3mm_blId[605] = 'nefm'
    set wc3mm_blId[606] = 'negf'
    set wc3mm_blId[607] = 'negm'
    set wc3mm_blId[608] = 'negt'
    set wc3mm_blId[609] = 'negz'
    set wc3mm_blId[610] = 'nehy'
    set wc3mm_blId[611] = 'nelb'
    set wc3mm_blId[612] = 'nele'
    set wc3mm_blId[613] = 'nemi'
    set wc3mm_blId[614] = 'nenc'
    set wc3mm_blId[615] = 'nenf'
    set wc3mm_blId[616] = 'nenp'
    set wc3mm_blId[617] = 'nepl'
    set wc3mm_blId[618] = 'nerd'
    set wc3mm_blId[619] = 'ners'
    set wc3mm_blId[620] = 'nerw'
    set wc3mm_blId[621] = 'net1'
    set wc3mm_blId[622] = 'net2'
    set wc3mm_blId[623] = 'nfa1'
    set wc3mm_blId[624] = 'nfa2'
    set wc3mm_blId[625] = 'nfac'
    set wc3mm_blId[626] = 'nfbr'
    set wc3mm_blId[627] = 'nfel'
    set wc3mm_blId[628] = 'nfgb'
    set wc3mm_blId[629] = 'nfgl'
    set wc3mm_blId[630] = 'nfgo'
    set wc3mm_blId[631] = 'nfgt'
    set wc3mm_blId[632] = 'nfgu'
    set wc3mm_blId[633] = 'nfh0'
    set wc3mm_blId[634] = 'nfh1'
    set wc3mm_blId[635] = 'nfnp'
    set wc3mm_blId[636] = 'nfod'
    set wc3mm_blId[637] = 'nfoh'
    set wc3mm_blId[638] = 'nfor'
    set wc3mm_blId[639] = 'nfot'
    set wc3mm_blId[640] = 'nfov'
    set wc3mm_blId[641] = 'nfpc'
    set wc3mm_blId[642] = 'nfpe'
    set wc3mm_blId[643] = 'nfpl'
    set wc3mm_blId[644] = 'nfps'
    set wc3mm_blId[645] = 'nfpt'
    set wc3mm_blId[646] = 'nfpu'
    set wc3mm_blId[647] = 'nfr1'
    set wc3mm_blId[648] = 'nfr2'
    set wc3mm_blId[649] = 'nfra'
    set wc3mm_blId[650] = 'nfrb'
    set wc3mm_blId[651] = 'nfre'
    set wc3mm_blId[652] = 'nfrg'
    set wc3mm_blId[653] = 'nfrl'
    set wc3mm_blId[654] = 'nfrm'
    set wc3mm_blId[655] = 'nfro'
    set wc3mm_blId[656] = 'nfrp'
    set wc3mm_blId[657] = 'nfrs'
    set wc3mm_blId[658] = 'nfrt'
    set wc3mm_blId[659] = 'nfsh'
    set wc3mm_blId[660] = 'nfsp'
    set wc3mm_blId[661] = 'nft1'
    set wc3mm_blId[662] = 'nft2'
    set wc3mm_blId[663] = 'nftb'
    set wc3mm_blId[664] = 'nftk'
    set wc3mm_blId[665] = 'nftr'
    set wc3mm_blId[666] = 'nftt'
    set wc3mm_blId[667] = 'nfv0'
    set wc3mm_blId[668] = 'nfv1'
    set wc3mm_blId[669] = 'nfv2'
    set wc3mm_blId[670] = 'nfv3'
    set wc3mm_blId[671] = 'nfv4'
    set wc3mm_blId[672] = 'ngad'
    set wc3mm_blId[673] = 'ngbl'
    set wc3mm_blId[674] = 'ngdk'
    set wc3mm_blId[675] = 'nggr'
    set wc3mm_blId[676] = 'ngh1'
    set wc3mm_blId[677] = 'ngh2'
    set wc3mm_blId[678] = 'ngir'
    set wc3mm_blId[679] = 'nglm'
    set wc3mm_blId[680] = 'ngme'
    set wc3mm_blId[681] = 'ngna'
    set wc3mm_blId[682] = 'ngnb'
    set wc3mm_blId[683] = 'ngnh'
    set wc3mm_blId[684] = 'ngni'
    set wc3mm_blId[685] = 'ngno'
    set wc3mm_blId[686] = 'ngns'
    set wc3mm_blId[687] = 'ngnv'
    set wc3mm_blId[688] = 'ngnw'
    set wc3mm_blId[689] = 'ngob'
    set wc3mm_blId[690] = 'ngol'
    set wc3mm_blId[691] = 'ngrd'
    set wc3mm_blId[692] = 'ngrk'
    set wc3mm_blId[693] = 'ngrw'
    set wc3mm_blId[694] = 'ngsp'
    set wc3mm_blId[695] = 'ngst'
    set wc3mm_blId[696] = 'ngt2'
    set wc3mm_blId[697] = 'ngwr'
    set wc3mm_blId[698] = 'ngz1'
    set wc3mm_blId[699] = 'ngz2'
    set wc3mm_blId[700] = 'ngz3'
    set wc3mm_blId[701] = 'ngz4'
    set wc3mm_blId[702] = 'ngza'
    set wc3mm_blId[703] = 'ngzc'
    set wc3mm_blId[704] = 'ngzd'
    set wc3mm_blId[705] = 'nhar'
    set wc3mm_blId[706] = 'nhcn'
    set wc3mm_blId[707] = 'nhdc'
    set wc3mm_blId[708] = 'nhea'
    set wc3mm_blId[709] = 'nheb'
    set wc3mm_blId[710] = 'nhef'
    set wc3mm_blId[711] = 'nhem'
    set wc3mm_blId[712] = 'nhew'
    set wc3mm_blId[713] = 'nhfp'
    set wc3mm_blId[714] = 'nhhr'
    set wc3mm_blId[715] = 'nhmc'
    set wc3mm_blId[716] = 'nhns'
    set wc3mm_blId[717] = 'nhrh'
    set wc3mm_blId[718] = 'nhrq'
    set wc3mm_blId[719] = 'nhrr'
    set wc3mm_blId[720] = 'nhrw'
    set wc3mm_blId[721] = 'nhyc'
    set wc3mm_blId[722] = 'nhyd'
    set wc3mm_blId[723] = 'nhyh'
    set wc3mm_blId[724] = 'nhym'
    set wc3mm_blId[725] = 'nico'
    set wc3mm_blId[726] = 'nina'
    set wc3mm_blId[727] = 'ninc'
    set wc3mm_blId[728] = 'ninf'
    set wc3mm_blId[729] = 'ninm'
    set wc3mm_blId[730] = 'nitb'
    set wc3mm_blId[731] = 'nith'
    set wc3mm_blId[732] = 'nitp'
    set wc3mm_blId[733] = 'nitr'
    set wc3mm_blId[734] = 'nits'
    set wc3mm_blId[735] = 'nitt'
    set wc3mm_blId[736] = 'nitw'
    set wc3mm_blId[737] = 'njg1'
    set wc3mm_blId[738] = 'njga'
    set wc3mm_blId[739] = 'njgb'
    set wc3mm_blId[740] = 'njks'
    set wc3mm_blId[741] = 'nkob'
    set wc3mm_blId[742] = 'nkog'
    set wc3mm_blId[743] = 'nkol'
    set wc3mm_blId[744] = 'nkot'
    set wc3mm_blId[745] = 'nlds'
    set wc3mm_blId[746] = 'nlkl'
    set wc3mm_blId[747] = 'nlpd'
    set wc3mm_blId[748] = 'nlpr'
    set wc3mm_blId[749] = 'nlps'
    set wc3mm_blId[750] = 'nlrv'
    set wc3mm_blId[751] = 'nlsn'
    set wc3mm_blId[752] = 'nltc'
    set wc3mm_blId[753] = 'nltl'
    set wc3mm_blId[754] = 'nlur'
    set wc3mm_blId[755] = 'nlv1'
    set wc3mm_blId[756] = 'nlv2'
    set wc3mm_blId[757] = 'nlv3'
    set wc3mm_blId[758] = 'nmam'
    set wc3mm_blId[759] = 'nmbg'
    set wc3mm_blId[760] = 'nmcf'
    set wc3mm_blId[761] = 'nmdm'
    set wc3mm_blId[762] = 'nmdr'
    set wc3mm_blId[763] = 'nmed'
    set wc3mm_blId[764] = 'nmer'
    set wc3mm_blId[765] = 'nmfs'
    set wc3mm_blId[766] = 'nmg0'
    set wc3mm_blId[767] = 'nmg1'
    set wc3mm_blId[768] = 'nmgd'
    set wc3mm_blId[769] = 'nmgr'
    set wc3mm_blId[770] = 'nmgv'
    set wc3mm_blId[771] = 'nmgw'
    set wc3mm_blId[772] = 'nmh0'
    set wc3mm_blId[773] = 'nmh1'
    set wc3mm_blId[774] = 'nmit'
    set wc3mm_blId[775] = 'nmmu'
    set wc3mm_blId[776] = 'nmoo'
    set wc3mm_blId[777] = 'nmpe'
    set wc3mm_blId[778] = 'nmpg'
    set wc3mm_blId[779] = 'nmr0'
    set wc3mm_blId[780] = 'nmr2'
    set wc3mm_blId[781] = 'nmr3'
    set wc3mm_blId[782] = 'nmr4'
    set wc3mm_blId[783] = 'nmr5'
    set wc3mm_blId[784] = 'nmr6'
    set wc3mm_blId[785] = 'nmr7'
    set wc3mm_blId[786] = 'nmr8'
    set wc3mm_blId[787] = 'nmr9'
    set wc3mm_blId[788] = 'nmra'
    set wc3mm_blId[789] = 'nmrb'
    set wc3mm_blId[790] = 'nmrc'
    set wc3mm_blId[791] = 'nmrd'
    set wc3mm_blId[792] = 'nmre'
    set wc3mm_blId[793] = 'nmrf'
    set wc3mm_blId[794] = 'nmrk'
    set wc3mm_blId[795] = 'nmrl'
    set wc3mm_blId[796] = 'nmrm'
    set wc3mm_blId[797] = 'nmrr'
    set wc3mm_blId[798] = 'nmrv'
    set wc3mm_blId[799] = 'nmsc'
    set wc3mm_blId[800] = 'nmsh'
    set wc3mm_blId[801] = 'nmsn'
    set wc3mm_blId[802] = 'nmtw'
    set wc3mm_blId[803] = 'nmyr'
    set wc3mm_blId[804] = 'nmys'
    set wc3mm_blId[805] = 'nnad'
    set wc3mm_blId[806] = 'nndk'
    set wc3mm_blId[807] = 'nndr'
    set wc3mm_blId[808] = 'nnfm'
    set wc3mm_blId[809] = 'nnht'
    set wc3mm_blId[810] = 'nnmg'
    set wc3mm_blId[811] = 'nnom'
    set wc3mm_blId[812] = 'nnrg'
    set wc3mm_blId[813] = 'nnrs'
    set wc3mm_blId[814] = 'nnsa'
    set wc3mm_blId[815] = 'nnsg'
    set wc3mm_blId[816] = 'nnsu'
    set wc3mm_blId[817] = 'nnsw'
    set wc3mm_blId[818] = 'nntg'
    set wc3mm_blId[819] = 'nntt'
    set wc3mm_blId[820] = 'nnwa'
    set wc3mm_blId[821] = 'nnwl'
    set wc3mm_blId[822] = 'nnwq'
    set wc3mm_blId[823] = 'nnwr'
    set wc3mm_blId[824] = 'nnws'
    set wc3mm_blId[825] = 'nnzg'
    set wc3mm_blId[826] = 'nobs'
    set wc3mm_blId[827] = 'noga'
    set wc3mm_blId[828] = 'nogl'
    set wc3mm_blId[829] = 'nogm'
    set wc3mm_blId[830] = 'nogn'
    set wc3mm_blId[831] = 'nogo'
    set wc3mm_blId[832] = 'nogr'
    set wc3mm_blId[833] = 'nomg'
    set wc3mm_blId[834] = 'now2'
    set wc3mm_blId[835] = 'now3'
    set wc3mm_blId[836] = 'nowb'
    set wc3mm_blId[837] = 'nowe'
    set wc3mm_blId[838] = 'nowk'
    set wc3mm_blId[839] = 'nowl'
    set wc3mm_blId[840] = 'npfl'
    set wc3mm_blId[841] = 'npfm'
    set wc3mm_blId[842] = 'npgf'
    set wc3mm_blId[843] = 'npgr'
    set wc3mm_blId[844] = 'npig'
    set wc3mm_blId[845] = 'nplb'
    set wc3mm_blId[846] = 'nplg'
    set wc3mm_blId[847] = 'npn1'
    set wc3mm_blId[848] = 'npn2'
    set wc3mm_blId[849] = 'npn3'
    set wc3mm_blId[850] = 'npn4'
    set wc3mm_blId[851] = 'npn5'
    set wc3mm_blId[852] = 'npn6'
    set wc3mm_blId[853] = 'npng'
    set wc3mm_blId[854] = 'npnw'
    set wc3mm_blId[855] = 'nqb1'
    set wc3mm_blId[856] = 'nqb2'
    set wc3mm_blId[857] = 'nqb3'
    set wc3mm_blId[858] = 'nqb4'
    set wc3mm_blId[859] = 'nqbh'
    set wc3mm_blId[860] = 'nrac'
    set wc3mm_blId[861] = 'nrat'
    set wc3mm_blId[862] = 'nrdk'
    set wc3mm_blId[863] = 'nrdr'
    set wc3mm_blId[864] = 'nrel'
    set wc3mm_blId[865] = 'nrog'
    set wc3mm_blId[866] = 'nrvd'
    set wc3mm_blId[867] = 'nrvf'
    set wc3mm_blId[868] = 'nrvi'
    set wc3mm_blId[869] = 'nrvl'
    set wc3mm_blId[870] = 'nrvs'
    set wc3mm_blId[871] = 'nrwm'
    set wc3mm_blId[872] = 'nrzb'
    set wc3mm_blId[873] = 'nrzg'
    set wc3mm_blId[874] = 'nrzm'
    set wc3mm_blId[875] = 'nrzs'
    set wc3mm_blId[876] = 'nrzt'
    set wc3mm_blId[877] = 'nsat'
    set wc3mm_blId[878] = 'nsbm'
    set wc3mm_blId[879] = 'nsbs'
    set wc3mm_blId[880] = 'nsc2'
    set wc3mm_blId[881] = 'nsc3'
    set wc3mm_blId[882] = 'nsca'
    set wc3mm_blId[883] = 'nscb'
    set wc3mm_blId[884] = 'nsce'
    set wc3mm_blId[885] = 'nsea'
    set wc3mm_blId[886] = 'nsel'
    set wc3mm_blId[887] = 'nser'
    set wc3mm_blId[888] = 'nsgb'
    set wc3mm_blId[889] = 'nsgg'
    set wc3mm_blId[890] = 'nsgh'
    set wc3mm_blId[891] = 'nsgn'
    set wc3mm_blId[892] = 'nsgt'
    set wc3mm_blId[893] = 'nsha'
    set wc3mm_blId[894] = 'nshe'
    set wc3mm_blId[895] = 'nshf'
    set wc3mm_blId[896] = 'nshp'
    set wc3mm_blId[897] = 'nshr'
    set wc3mm_blId[898] = 'nshw'
    set wc3mm_blId[899] = 'nska'
endfunction

function wc3mm_BL3 takes nothing returns nothing
    set wc3mm_blId[900] = 'nske'
    set wc3mm_blId[901] = 'nskf'
    set wc3mm_blId[902] = 'nskg'
    set wc3mm_blId[903] = 'nskk'
    set wc3mm_blId[904] = 'nskm'
    set wc3mm_blId[905] = 'nsko'
    set wc3mm_blId[906] = 'nslf'
    set wc3mm_blId[907] = 'nslh'
    set wc3mm_blId[908] = 'nsll'
    set wc3mm_blId[909] = 'nslm'
    set wc3mm_blId[910] = 'nsln'
    set wc3mm_blId[911] = 'nslr'
    set wc3mm_blId[912] = 'nslv'
    set wc3mm_blId[913] = 'nsno'
    set wc3mm_blId[914] = 'nsnp'
    set wc3mm_blId[915] = 'nsns'
    set wc3mm_blId[916] = 'nsoc'
    set wc3mm_blId[917] = 'nsog'
    set wc3mm_blId[918] = 'nspb'
    set wc3mm_blId[919] = 'nspc'
    set wc3mm_blId[920] = 'nspd'
    set wc3mm_blId[921] = 'nspg'
    set wc3mm_blId[922] = 'nspp'
    set wc3mm_blId[923] = 'nspr'
    set wc3mm_blId[924] = 'nsqa'
    set wc3mm_blId[925] = 'nsqe'
    set wc3mm_blId[926] = 'nsqo'
    set wc3mm_blId[927] = 'nsqt'
    set wc3mm_blId[928] = 'nsra'
    set wc3mm_blId[929] = 'nsrh'
    set wc3mm_blId[930] = 'nsrn'
    set wc3mm_blId[931] = 'nsrv'
    set wc3mm_blId[932] = 'nsrw'
    set wc3mm_blId[933] = 'nssn'
    set wc3mm_blId[934] = 'nssp'
    set wc3mm_blId[935] = 'nsth'
    set wc3mm_blId[936] = 'nstl'
    set wc3mm_blId[937] = 'nsts'
    set wc3mm_blId[938] = 'nstw'
    set wc3mm_blId[939] = 'nsty'
    set wc3mm_blId[940] = 'nsw1'
    set wc3mm_blId[941] = 'nsw2'
    set wc3mm_blId[942] = 'nsw3'
    set wc3mm_blId[943] = 'ntav'
    set wc3mm_blId[944] = 'nten'
    set wc3mm_blId[945] = 'nth0'
    set wc3mm_blId[946] = 'nth1'
    set wc3mm_blId[947] = 'nthl'
    set wc3mm_blId[948] = 'nthr'
    set wc3mm_blId[949] = 'ntka'
    set wc3mm_blId[950] = 'ntkc'
    set wc3mm_blId[951] = 'ntkf'
    set wc3mm_blId[952] = 'ntkh'
    set wc3mm_blId[953] = 'ntks'
    set wc3mm_blId[954] = 'ntkt'
    set wc3mm_blId[955] = 'ntkw'
    set wc3mm_blId[956] = 'ntn2'
    set wc3mm_blId[957] = 'ntnt'
    set wc3mm_blId[958] = 'ntor'
    set wc3mm_blId[959] = 'ntrd'
    set wc3mm_blId[960] = 'ntrg'
    set wc3mm_blId[961] = 'ntrh'
    set wc3mm_blId[962] = 'ntrs'
    set wc3mm_blId[963] = 'ntrt'
    set wc3mm_blId[964] = 'ntrv'
    set wc3mm_blId[965] = 'ntt1'
    set wc3mm_blId[966] = 'ntt2'
    set wc3mm_blId[967] = 'ntws'
    set wc3mm_blId[968] = 'ntx2'
    set wc3mm_blId[969] = 'nubk'
    set wc3mm_blId[970] = 'nubr'
    set wc3mm_blId[971] = 'nubw'
    set wc3mm_blId[972] = 'nvde'
    set wc3mm_blId[973] = 'nvdg'
    set wc3mm_blId[974] = 'nvdl'
    set wc3mm_blId[975] = 'nvdw'
    set wc3mm_blId[976] = 'nvil'
    set wc3mm_blId[977] = 'nvk2'
    set wc3mm_blId[978] = 'nvl2'
    set wc3mm_blId[979] = 'nvlk'
    set wc3mm_blId[980] = 'nvlw'
    set wc3mm_blId[981] = 'nvr0'
    set wc3mm_blId[982] = 'nvr1'
    set wc3mm_blId[983] = 'nvr2'
    set wc3mm_blId[984] = 'nvul'
    set wc3mm_blId[985] = 'nw2w'
    set wc3mm_blId[986] = 'nwad'
    set wc3mm_blId[987] = 'nwat'
    set wc3mm_blId[988] = 'nwc1'
    set wc3mm_blId[989] = 'nwc2'
    set wc3mm_blId[990] = 'nwe1'
    set wc3mm_blId[991] = 'nwe2'
    set wc3mm_blId[992] = 'nwe3'
    set wc3mm_blId[993] = 'nwen'
    set wc3mm_blId[994] = 'nwgs'
    set wc3mm_blId[995] = 'nwgt'
    set wc3mm_blId[996] = 'nwiz'
    set wc3mm_blId[997] = 'nwld'
    set wc3mm_blId[998] = 'nwlg'
    set wc3mm_blId[999] = 'nwlt'
    set wc3mm_blId[1000] = 'nwna'
    set wc3mm_blId[1001] = 'nwnr'
    set wc3mm_blId[1002] = 'nwns'
    set wc3mm_blId[1003] = 'nwrg'
    set wc3mm_blId[1004] = 'nws1'
    set wc3mm_blId[1005] = 'nws2'
    set wc3mm_blId[1006] = 'nwwd'
    set wc3mm_blId[1007] = 'nwwf'
    set wc3mm_blId[1008] = 'nwwg'
    set wc3mm_blId[1009] = 'nwzd'
    set wc3mm_blId[1010] = 'nwzg'
    set wc3mm_blId[1011] = 'nwzr'
    set wc3mm_blId[1012] = 'nzep'
    set wc3mm_blId[1013] = 'nzin'
    set wc3mm_blId[1014] = 'nzlc'
    set wc3mm_blId[1015] = 'nzom'
    set wc3mm_blId[1016] = 'oalt'
    set wc3mm_blId[1017] = 'oang'
    set wc3mm_blId[1018] = 'obar'
    set wc3mm_blId[1019] = 'obea'
    set wc3mm_blId[1020] = 'obot'
    set wc3mm_blId[1021] = 'ocat'
    set wc3mm_blId[1022] = 'ocbw'
    set wc3mm_blId[1023] = 'odes'
    set wc3mm_blId[1024] = 'odkt'
    set wc3mm_blId[1025] = 'odoc'
    set wc3mm_blId[1026] = 'oeye'
    set wc3mm_blId[1027] = 'ofor'
    set wc3mm_blId[1028] = 'ofrt'
    set wc3mm_blId[1029] = 'ogre'
    set wc3mm_blId[1030] = 'ogrk'
    set wc3mm_blId[1031] = 'ogru'
    set wc3mm_blId[1032] = 'ohun'
    set wc3mm_blId[1033] = 'ohwd'
    set wc3mm_blId[1034] = 'ojgn'
    set wc3mm_blId[1035] = 'okod'
    set wc3mm_blId[1036] = 'omtg'
    set wc3mm_blId[1037] = 'onzg'
    set wc3mm_blId[1038] = 'oosc'
    set wc3mm_blId[1039] = 'opeo'
    set wc3mm_blId[1040] = 'orai'
    set wc3mm_blId[1041] = 'orbr'
    set wc3mm_blId[1042] = 'oshm'
    set wc3mm_blId[1043] = 'oshy'
    set wc3mm_blId[1044] = 'osld'
    set wc3mm_blId[1045] = 'osp1'
    set wc3mm_blId[1046] = 'osp2'
    set wc3mm_blId[1047] = 'osp3'
    set wc3mm_blId[1048] = 'osp4'
    set wc3mm_blId[1049] = 'ospm'
    set wc3mm_blId[1050] = 'ospw'
    set wc3mm_blId[1051] = 'ostr'
    set wc3mm_blId[1052] = 'osw1'
    set wc3mm_blId[1053] = 'osw2'
    set wc3mm_blId[1054] = 'osw3'
    set wc3mm_blId[1055] = 'oswy'
    set wc3mm_blId[1056] = 'otau'
    set wc3mm_blId[1057] = 'otbk'
    set wc3mm_blId[1058] = 'otbr'
    set wc3mm_blId[1059] = 'otot'
    set wc3mm_blId[1060] = 'otrb'
    set wc3mm_blId[1061] = 'otto'
    set wc3mm_blId[1062] = 'ovlj'
    set wc3mm_blId[1063] = 'ovln'
    set wc3mm_blId[1064] = 'owar'
    set wc3mm_blId[1065] = 'ownr'
    set wc3mm_blId[1066] = 'owtw'
    set wc3mm_blId[1067] = 'owyv'
    set wc3mm_blId[1068] = 'uabc'
    set wc3mm_blId[1069] = 'uabo'
    set wc3mm_blId[1070] = 'uaco'
    set wc3mm_blId[1071] = 'uaod'
    set wc3mm_blId[1072] = 'uarb'
    set wc3mm_blId[1073] = 'uban'
    set wc3mm_blId[1074] = 'ubdd'
    set wc3mm_blId[1075] = 'ubdr'
    set wc3mm_blId[1076] = 'ubon'
    set wc3mm_blId[1077] = 'ubot'
    set wc3mm_blId[1078] = 'ubsp'
    set wc3mm_blId[1079] = 'ucrm'
    set wc3mm_blId[1080] = 'ucry'
    set wc3mm_blId[1081] = 'ucs1'
    set wc3mm_blId[1082] = 'ucs2'
    set wc3mm_blId[1083] = 'ucs3'
    set wc3mm_blId[1084] = 'ucsB'
    set wc3mm_blId[1085] = 'ucsC'
    set wc3mm_blId[1086] = 'udes'
    set wc3mm_blId[1087] = 'ufro'
    set wc3mm_blId[1088] = 'ugar'
    set wc3mm_blId[1089] = 'ugho'
    set wc3mm_blId[1090] = 'ugol'
    set wc3mm_blId[1091] = 'ugrm'
    set wc3mm_blId[1092] = 'ugrv'
    set wc3mm_blId[1093] = 'uktg'
    set wc3mm_blId[1094] = 'uktn'
    set wc3mm_blId[1095] = 'uloc'
    set wc3mm_blId[1096] = 'umtw'
    set wc3mm_blId[1097] = 'unec'
    set wc3mm_blId[1098] = 'unp1'
    set wc3mm_blId[1099] = 'unp2'
    set wc3mm_blId[1100] = 'unpl'
    set wc3mm_blId[1101] = 'uobs'
    set wc3mm_blId[1102] = 'uplg'
    set wc3mm_blId[1103] = 'usap'
    set wc3mm_blId[1104] = 'usep'
    set wc3mm_blId[1105] = 'ushd'
    set wc3mm_blId[1106] = 'ushp'
    set wc3mm_blId[1107] = 'uske'
    set wc3mm_blId[1108] = 'uskm'
    set wc3mm_blId[1109] = 'uslh'
    set wc3mm_blId[1110] = 'uswb'
    set wc3mm_blId[1111] = 'utod'
    set wc3mm_blId[1112] = 'utom'
    set wc3mm_blId[1113] = 'uubs'
    set wc3mm_blId[1114] = 'uzg1'
    set wc3mm_blId[1115] = 'uzg2'
    set wc3mm_blId[1116] = 'uzig'
    set wc3mm_blId[1117] = 'zcso'
    set wc3mm_blId[1118] = 'zhyd'
    set wc3mm_blId[1119] = 'zjug'
    set wc3mm_blId[1120] = 'zmar'
    set wc3mm_blId[1121] = 'zshv'
    set wc3mm_blId[1122] = 'zsmc'
    set wc3mm_blId[1123] = 'zzrg'
endfunction

function wc3mm_InitCatalog takes nothing returns nothing
    call wc3mm_BL0()
    call wc3mm_BL1()
    call wc3mm_BL2()
    call wc3mm_BL3()
    set wc3mm_blItemN = 282
    set wc3mm_blN = 1124
    set wc3mm_scTotal = wc3mm_blN
    call wc3mm_AddJob(0, 73, 48, 0)  // I0
    call wc3mm_AddJob(0, 73, 49, 0)  // I1
    call wc3mm_AddJob(0, 73, 50, 0)  // I2
    call wc3mm_AddJob(0, 73, 51, 0)  // I3
    call wc3mm_AddJob(0, 105, 48, 0)  // i0
    call wc3mm_AddJob(1, 72, 48, 0)  // H0
    call wc3mm_AddJob(1, 104, 48, 0)  // h0
    call wc3mm_AddJob(1, 104, 49, 0)  // h1
    call wc3mm_AddJob(1, 78, 48, 0)  // N0
    call wc3mm_AddJob(1, 110, 48, 0)  // n0
    call wc3mm_AddJob(1, 110, 49, 0)  // n1
    call wc3mm_AddJob(1, 69, 48, 0)  // E0
    call wc3mm_AddJob(1, 101, 48, 0)  // e0
    call wc3mm_AddJob(1, 79, 48, 0)  // O0
    call wc3mm_AddJob(1, 111, 48, 0)  // o0
    call wc3mm_AddJob(1, 85, 48, 0)  // U0
    call wc3mm_AddJob(1, 117, 48, 0)  // u0
    call wc3mm_AddJob(0, 73, 52, 0)  // I4
    call wc3mm_AddJob(0, 73, 53, 0)  // I5
    call wc3mm_AddJob(0, 73, 54, 0)  // I6
    call wc3mm_AddJob(0, 73, 55, 0)  // I7
    call wc3mm_AddJob(0, 73, 56, 0)  // I8
    call wc3mm_AddJob(0, 73, 57, 0)  // I9
    call wc3mm_AddJob(0, 73, 65, 0)  // IA
    call wc3mm_AddJob(0, 73, 66, 0)  // IB
    call wc3mm_AddJob(0, 73, 67, 0)  // IC
    call wc3mm_AddJob(0, 73, 68, 0)  // ID
    call wc3mm_AddJob(0, 73, 69, 0)  // IE
    call wc3mm_AddJob(0, 73, 70, 0)  // IF
    call wc3mm_AddJob(0, 73, 71, 0)  // IG
    call wc3mm_AddJob(0, 73, 72, 0)  // IH
    call wc3mm_AddJob(0, 73, 73, 0)  // II
    call wc3mm_AddJob(0, 73, 74, 0)  // IJ
    call wc3mm_AddJob(0, 73, 75, 0)  // IK
    call wc3mm_AddJob(0, 73, 76, 0)  // IL
    call wc3mm_AddJob(0, 73, 77, 0)  // IM
    call wc3mm_AddJob(0, 73, 78, 0)  // IN
    call wc3mm_AddJob(0, 73, 79, 0)  // IO
    call wc3mm_AddJob(0, 73, 80, 0)  // IP
    call wc3mm_AddJob(0, 73, 81, 0)  // IQ
    call wc3mm_AddJob(0, 73, 82, 0)  // IR
    call wc3mm_AddJob(0, 73, 83, 0)  // IS
    call wc3mm_AddJob(0, 73, 84, 0)  // IT
    call wc3mm_AddJob(0, 73, 85, 0)  // IU
    call wc3mm_AddJob(0, 73, 86, 0)  // IV
    call wc3mm_AddJob(0, 73, 87, 0)  // IW
    call wc3mm_AddJob(0, 73, 88, 0)  // IX
    call wc3mm_AddJob(0, 73, 89, 0)  // IY
    call wc3mm_AddJob(0, 73, 90, 0)  // IZ
    call wc3mm_AddJob(0, 105, 49, 0)  // i1
    call wc3mm_AddJob(0, 105, 50, 0)  // i2
    call wc3mm_AddJob(0, 105, 51, 0)  // i3
    call wc3mm_AddJob(0, 105, 52, 0)  // i4
    call wc3mm_AddJob(0, 105, 53, 0)  // i5
    call wc3mm_AddJob(0, 105, 54, 0)  // i6
    call wc3mm_AddJob(0, 105, 55, 0)  // i7
    call wc3mm_AddJob(0, 105, 56, 0)  // i8
    call wc3mm_AddJob(0, 105, 57, 0)  // i9
    call wc3mm_AddJob(2, 71, 48, 0)  // G0
    call wc3mm_AddJob(2, 71, 69, 0)  // GE
    call wc3mm_AddJob(2, 71, 81, 0)  // GQ
    call wc3mm_AddJob(2, 71, 82, 0)  // GR
    call wc3mm_AddJob(2, 71, 87, 0)  // GW
    call wc3mm_AddJob(1, 72, 49, 0)  // H1
    call wc3mm_AddJob(1, 72, 50, 0)  // H2
    call wc3mm_AddJob(1, 72, 51, 0)  // H3
    call wc3mm_AddJob(1, 72, 52, 0)  // H4
    call wc3mm_AddJob(1, 72, 53, 0)  // H5
    call wc3mm_AddJob(1, 72, 54, 0)  // H6
    call wc3mm_AddJob(1, 72, 55, 0)  // H7
    call wc3mm_AddJob(1, 72, 56, 0)  // H8
    call wc3mm_AddJob(1, 72, 57, 0)  // H9
    call wc3mm_AddJob(1, 104, 50, 0)  // h2
    call wc3mm_AddJob(1, 104, 51, 0)  // h3
    call wc3mm_AddJob(1, 104, 52, 0)  // h4
    call wc3mm_AddJob(1, 104, 53, 0)  // h5
    call wc3mm_AddJob(1, 104, 54, 0)  // h6
    call wc3mm_AddJob(1, 104, 55, 0)  // h7
    call wc3mm_AddJob(1, 104, 56, 0)  // h8
    call wc3mm_AddJob(1, 104, 57, 0)  // h9
    call wc3mm_AddJob(1, 78, 49, 0)  // N1
    call wc3mm_AddJob(1, 78, 50, 0)  // N2
    call wc3mm_AddJob(1, 78, 51, 0)  // N3
    call wc3mm_AddJob(1, 78, 52, 0)  // N4
    call wc3mm_AddJob(1, 78, 53, 0)  // N5
    call wc3mm_AddJob(1, 78, 54, 0)  // N6
    call wc3mm_AddJob(1, 78, 55, 0)  // N7
    call wc3mm_AddJob(1, 78, 56, 0)  // N8
    call wc3mm_AddJob(1, 78, 57, 0)  // N9
    call wc3mm_AddJob(1, 110, 50, 0)  // n2
    call wc3mm_AddJob(1, 110, 51, 0)  // n3
    call wc3mm_AddJob(1, 110, 52, 0)  // n4
    call wc3mm_AddJob(1, 110, 53, 0)  // n5
    call wc3mm_AddJob(1, 110, 54, 0)  // n6
    call wc3mm_AddJob(1, 110, 55, 0)  // n7
    call wc3mm_AddJob(1, 110, 56, 0)  // n8
    call wc3mm_AddJob(1, 110, 57, 0)  // n9
    call wc3mm_AddJob(1, 69, 49, 0)  // E1
    call wc3mm_AddJob(1, 69, 50, 0)  // E2
    call wc3mm_AddJob(1, 69, 51, 0)  // E3
    call wc3mm_AddJob(1, 69, 52, 0)  // E4
    call wc3mm_AddJob(1, 69, 53, 0)  // E5
    call wc3mm_AddJob(1, 69, 54, 0)  // E6
    call wc3mm_AddJob(1, 69, 55, 0)  // E7
    call wc3mm_AddJob(1, 69, 56, 0)  // E8
    call wc3mm_AddJob(1, 69, 57, 0)  // E9
    call wc3mm_AddJob(1, 101, 49, 0)  // e1
    call wc3mm_AddJob(1, 101, 50, 0)  // e2
    call wc3mm_AddJob(1, 101, 51, 0)  // e3
    call wc3mm_AddJob(1, 101, 52, 0)  // e4
    call wc3mm_AddJob(1, 101, 53, 0)  // e5
    call wc3mm_AddJob(1, 101, 54, 0)  // e6
    call wc3mm_AddJob(1, 101, 55, 0)  // e7
    call wc3mm_AddJob(1, 101, 56, 0)  // e8
    call wc3mm_AddJob(1, 101, 57, 0)  // e9
    call wc3mm_AddJob(1, 79, 49, 0)  // O1
    call wc3mm_AddJob(1, 79, 50, 0)  // O2
    call wc3mm_AddJob(1, 79, 51, 0)  // O3
    call wc3mm_AddJob(1, 79, 52, 0)  // O4
    call wc3mm_AddJob(1, 79, 53, 0)  // O5
    call wc3mm_AddJob(1, 79, 54, 0)  // O6
    call wc3mm_AddJob(1, 79, 55, 0)  // O7
    call wc3mm_AddJob(1, 79, 56, 0)  // O8
    call wc3mm_AddJob(1, 79, 57, 0)  // O9
    call wc3mm_AddJob(1, 111, 49, 0)  // o1
    call wc3mm_AddJob(1, 111, 50, 0)  // o2
    call wc3mm_AddJob(1, 111, 51, 0)  // o3
    call wc3mm_AddJob(1, 111, 52, 0)  // o4
    call wc3mm_AddJob(1, 111, 53, 0)  // o5
    call wc3mm_AddJob(1, 111, 54, 0)  // o6
    call wc3mm_AddJob(1, 111, 55, 0)  // o7
    call wc3mm_AddJob(1, 111, 56, 0)  // o8
    call wc3mm_AddJob(1, 111, 57, 0)  // o9
    call wc3mm_AddJob(1, 85, 49, 0)  // U1
    call wc3mm_AddJob(1, 85, 50, 0)  // U2
    call wc3mm_AddJob(1, 85, 51, 0)  // U3
    call wc3mm_AddJob(1, 85, 52, 0)  // U4
    call wc3mm_AddJob(1, 85, 53, 0)  // U5
    call wc3mm_AddJob(1, 85, 54, 0)  // U6
    call wc3mm_AddJob(1, 85, 55, 0)  // U7
    call wc3mm_AddJob(1, 85, 56, 0)  // U8
    call wc3mm_AddJob(1, 85, 57, 0)  // U9
    call wc3mm_AddJob(1, 117, 49, 0)  // u1
    call wc3mm_AddJob(1, 117, 50, 0)  // u2
    call wc3mm_AddJob(1, 117, 51, 0)  // u3
    call wc3mm_AddJob(1, 117, 52, 0)  // u4
    call wc3mm_AddJob(1, 117, 53, 0)  // u5
    call wc3mm_AddJob(1, 117, 54, 0)  // u6
    call wc3mm_AddJob(1, 117, 55, 0)  // u7
    call wc3mm_AddJob(1, 117, 56, 0)  // u8
    call wc3mm_AddJob(1, 117, 57, 0)  // u9
    call wc3mm_AddJob(0, 73, 48, 1)  // I0 +a-z
    call wc3mm_AddJob(0, 73, 49, 1)  // I1 +a-z
    call wc3mm_AddJob(0, 73, 50, 1)  // I2 +a-z
    call wc3mm_AddJob(0, 73, 51, 1)  // I3 +a-z
    call wc3mm_AddJob(0, 105, 48, 1)  // i0 +a-z
    call wc3mm_AddJob(1, 72, 48, 1)  // H0 +a-z
    call wc3mm_AddJob(1, 104, 48, 1)  // h0 +a-z
    call wc3mm_AddJob(1, 104, 49, 1)  // h1 +a-z
    call wc3mm_AddJob(1, 78, 48, 1)  // N0 +a-z
    call wc3mm_AddJob(1, 110, 48, 1)  // n0 +a-z
    call wc3mm_AddJob(1, 110, 49, 1)  // n1 +a-z
    call wc3mm_AddJob(1, 69, 48, 1)  // E0 +a-z
    call wc3mm_AddJob(1, 101, 48, 1)  // e0 +a-z
    call wc3mm_AddJob(1, 79, 48, 1)  // O0 +a-z
    call wc3mm_AddJob(1, 111, 48, 1)  // o0 +a-z
    call wc3mm_AddJob(1, 85, 48, 1)  // U0 +a-z
    call wc3mm_AddJob(1, 117, 48, 1)  // u0 +a-z
    set wc3mm_blPos = 0
    set wc3mm_scJob = 0
    set wc3mm_scPos = 0
    set wc3mm_scProc = 0
    set wc3mm_scDone = false
    set wc3mm_scTmr = CreateTimer()
    call TimerStart(wc3mm_scTmr, 0.01, true, function wc3mm_ScanStep)
endfunction
// <<WC3MM_GENERATED_END>>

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
    if not wc3mm_ValidIdx(0, idx) then
        return
    endif
    set hasSel = wc3mm_SpawnPos(pid)
    call CreateItem(wc3mm_iId[idx], wc3mm_sx, wc3mm_sy)
    call wc3mm_Msg(pid, "Đã tạo item |cffffcc00" + wc3mm_iName[idx] + "|r [" + wc3mm_iCode[idx] + "]" + wc3mm_PosNote(hasSel))
endfunction

function wc3mm_SpawnUnit takes integer pid, integer idx returns nothing
    local boolean hasSel
    if not wc3mm_ValidIdx(1, idx) then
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
    elseif act == 304 then
        set wc3mm_utype[pid] = wc3mm_utype[pid] + 1
        if wc3mm_utype[pid] > 2 then
            set wc3mm_utype[pid] = 0
        endif
        set wc3mm_page[pid] = 0
        call wc3mm_HideTip(pid)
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
    set wc3mm_filterEdit = wc3mm_MkEdit(wc3mm_listBox, 0.062, -0.09, 0.15, 0.028, 500)
    set wc3mm_typeBtn = wc3mm_MkBtn(wc3mm_listBox, "WC3MM_ActionButton", "Loại: Tất cả", 0.218, -0.09, 0.11, 0.028, 304)
    set wc3mm_ownerBtn = wc3mm_MkBtn(wc3mm_listBox, "WC3MM_ActionButton", "Chủ", 0.333, -0.09, 0.141, 0.028, 302)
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
    local rect wb = GetWorldBounds()
    set wc3mm_ht = InitHashtable()
    // diem do chi so / xac minh item: goc ngoai cung cua ban do (ngoai vung choi)
    set wc3mm_probeX = GetRectMaxX(wb) - 64.0
    set wc3mm_probeY = GetRectMaxY(wb) - 64.0
    call RemoveRect(wb)
    set wb = null
    call wc3mm_InitCatalog()
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call TriggerRegisterPlayerUnitEvent(t, Player(i), EVENT_PLAYER_UNIT_SELECTED, null)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-mod", false)
        set wc3mm_step[i] = 10
        set wc3mm_tab[i] = 1
        set wc3mm_hover[i] = -1
        set wc3mm_utype[i] = 0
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
