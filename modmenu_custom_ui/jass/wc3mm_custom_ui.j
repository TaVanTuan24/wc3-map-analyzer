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

// v8.32: cat chuoi s con <= n byte (cat o dau cach / '|' gan nhat trong 160 byte cuoi, them "|r.."). Dung truoc khi ghep tooltip / ten cua map
// vao chuoi khac: chuoi JASS >= 1024 byte lam hong file save F10 (load bao "unavailable or corrupted" roi crash 0x00F31D82).
function wc3mm_Clip takes string s, integer n returns string
    local integer i
    local integer lo
    if s == null then
        return ""
    endif
    if n < 16 then
        set n = 16
    endif
    if StringLength(s) <= n then
        return s
    endif
    set i = n - 4
    set lo = n - 160
    if lo < 8 then
        set lo = 8
    endif
    loop
        exitwhen i <= lo or SubString(s, i, i + 1) == " " or SubString(s, i, i + 1) == "|"
        set i = i - 1
    endloop
    if i <= lo then
        set i = n - 4
    endif
    return SubString(s, 0, i) + "|r.."
endfunction

// v8.32: cat body de body + reserve byte (phan ghep them) < wc3mm_STR_SAFE
function wc3mm_Fit takes string body, integer reserve returns string
    return wc3mm_Clip(body, wc3mm_STR_SAFE - reserve)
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
        // v8.32 (review #20): nhom tao san trong wc3mm_Init (khong tao handle moi khi duoc goi trong code cuc bo)
        if wc3mm_selGrp != null then
            call GroupEnumUnitsSelected(wc3mm_selGrp, Player(pid), null)
            set wc3mm_sel[pid] = FirstOfGroup(wc3mm_selGrp)
            call GroupClear(wc3mm_selGrp)
        else
            set g = CreateGroup()
            call GroupEnumUnitsSelected(g, Player(pid), null)
            set wc3mm_sel[pid] = FirstOfGroup(g)
            call DestroyGroup(g)
            set g = null
        endif
    endif
    return wc3mm_sel[pid]
endfunction

// v8.32 (review #20): ban chi doc cua wc3mm_GetSel cho code ve UI cuc bo (GetLocalPlayer): khong ghi wc3mm_sel, khong tao handle
function wc3mm_GetSelRO takes integer pid returns unit
    set wc3mm_selTmp = wc3mm_sel[pid]
    if (wc3mm_selTmp == null or GetUnitTypeId(wc3mm_selTmp) == 0) and wc3mm_selGrp != null then
        call GroupEnumUnitsSelected(wc3mm_selGrp, Player(pid), null)
        set wc3mm_selTmp = FirstOfGroup(wc3mm_selGrp)
        call GroupClear(wc3mm_selGrp)
    endif
    return wc3mm_selTmp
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

// Job quet: tien to 2 ky tu (b0,b1); kind 0 item, 1 unit, 2 item can xac minh CreateItem (chi khi co ten)
// full = true: quet du 1296 ma; false: tham do wc3mm_prbN ma truoc, co doi tuong moi quet du
function wc3mm_AddJob takes integer kind, integer b0, integer b1, boolean full returns nothing
    set wc3mm_jKind[wc3mm_jN] = kind
    set wc3mm_jBase[wc3mm_jN] = (b0 * 256 + b1) * 65536
    set wc3mm_jFull[wc3mm_jN] = full
    set wc3mm_jN = wc3mm_jN + 1
endfunction

// -> 0: khong ton tai; 1: da them; 2: ton tai nhung bo qua (building / khong phai item)
function wc3mm_TryObj takes integer kind, integer raw, boolean bi returns integer
    local string nm = GetObjectName(raw)
    local item it
    if nm == null or StringLength(nm) == 0 or nm == "Default string" then
        return 0
    endif
    if kind == 2 then
        set it = CreateItem(raw, wc3mm_probeX, wc3mm_probeY)
        if it == null then
            return 2
        endif
        call RemoveItem(it)
        set it = null
        set kind = 0
    endif
    if kind == 0 then
        call wc3mm_AddI(raw, wc3mm_Id2S(raw), nm, bi)
    else
        if IsUnitIdType(raw, UNIT_TYPE_STRUCTURE) then
            return 2
        endif
        call wc3mm_AddU(raw, wc3mm_Id2S(raw), nm, bi)
    endif
    return 1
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
    if wc3mm_uiReady and wc3mm_statusTxt != null and GetLocalPlayer() == Player(pid) then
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
    if not wc3mm_scStarted then
        // v7.2: chi quet khi nguoi choi bam nut Quet
        return "|cff999999Chưa quét|r"
    endif
    if wc3mm_blN + wc3mm_jN <= 0 then
        return "|cff999999Chờ quét...|r"
    endif
    return "|cff999999Đang quét " + I2S((wc3mm_blPos + wc3mm_scJob * 200) * 100 / (wc3mm_blN + wc3mm_jN * 200)) + "%|r"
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
    if not wc3mm_scStarted then
        // v7.2: chua bam Quet -> danh sach trong, bao ly do
        set s = "|cff999999Chưa quét — bấm nút Quét để quét Item & Unit|r"
    else
        set s = "Trang " + I2S(wc3mm_page[pid] + 1) + "/" + I2S(pages) + "  (" + I2S(cnt) + " kết quả)"
        if not wc3mm_scDone then
            set s = s + "  " + wc3mm_ScanLabel()
        endif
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

//===========================================================================
// wc3mm v6.1 - Trang "Tiện ích" (tab 4) trong Menu F7
// Đưa các chức năng custom gốc trong blizzard.j lên Menu F7, KHÔNG đổi lệnh chat / phím tắt gốc:
//   Auto Revive (-rev) | Super Move (-smove) | Kéo quái (-pull / -unpull / -unpull all)
//   (v8.6: bỏ Shop Goblin / phím V - bán đồ trong Balo F6) | 4 thao tác unit (4 phím mũi tên) | -create | -sitem / -sunit
// Mọi thao tác chạy cho GetTriggerPlayer() của sự kiện frame (đồng bộ cho mọi máy).
//===========================================================================

// Mã act của các nút / ô nhập trên trang Tiện ích
//   5 = tab Tiện ích
//   600 bật/tắt Auto Revive | 601 -10% | 602 +10% | 610 bật/tắt Super Move
//   620 Kéo loại chọn | 621 Bỏ loại chọn | 622 Tắt kéo hết
//   (630 Gọi Shop Goblin: đã bỏ ở v8.6)
//   640 -> | 641 <- | 642 lên | 643 xuống
//   650 Tạo | 651 Quét Item | 652 Quét Unit | 510 ô nhập rawcode
//   611 bật/tắt kho đồ phụ cộng chỉ số (v7.3)
//   660 Camera Gần -200 | 661 Camera Xa +200 | 662 Camera Mặc định | 663 bật/tắt Khóa camera (v7.4)
//   664 bật/tắt Mở Map (Remove Fog) cho người bấm (v8.2, chat -nofog / -momap)
//   665 bật/tắt nút nhỏ "Kho X/90" (Kho Unit) cho người bấm (v8.11; v8.12: nút nằm trên minimap, mặc định TẮT)
//   676 bật/tắt Thu hoạch | 677 / 678 giảm / tăng số mỗi lượt (v8.34, chat -harvest)
//   (667..671 Chiến đấu & phím tắt: từ v8.34 nằm ở trang F5, wc3qol_HkOnClick)
//   675 bật/tắt Không giảm vàng (No Upkeep) cho người bấm (v8.33, chat -noupkeep, mặc định BẬT)
//   666 bật/tắt nút nhỏ "Balo X/90" (Balo 90 ô, thay phím F6 trùng Quick Save) cho người bấm (v8.12, trên minimap, mặc định TẮT)

function wc3mm_UtilUnfocus takes integer pid, framehandle f returns nothing
    if f != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetEnable(f, false)
        call BlzFrameSetEnable(f, true)
    endif
endfunction

//===========================================================================
// wc3mm v7.4 - Camera xa / gan (tab Tien ich F7 + lenh chat -cam <so>)
// Khoang cach 800..5000 (mac dinh 1650). Khi khoa, timer 0.50s wc3mm_UtilTick ap lai
// TARGET_DISTANCE + FARZ de con lan chuot / trigger cua map khong ghi de.
// FARZ = max(5000, d * 2.5 + 2000) de khong bi den man hinh khi keo camera ra xa.
// Moi loi goi SetCameraField nam trong if GetLocalPlayer() == Player(pid) (khong desync).
//===========================================================================
function wc3mm_ApplyCam takes integer pid, real dur returns nothing
    local real d = wc3mm_camDist[pid]
    local real fz = 5000.0
    if d * 2.5 + 2000.0 > fz then
        set fz = d * 2.5 + 2000.0
    endif
    if GetLocalPlayer() == Player(pid) then
        call SetCameraField(CAMERA_FIELD_TARGET_DISTANCE, d, dur)
        call SetCameraField(CAMERA_FIELD_FARZ, fz, dur)
    endif
endfunction

// Dat khoang cach (gioi han 800..5000), khoa va ap ngay
function wc3mm_CamSet takes integer pid, real d returns nothing
    if d < 800.0 then
        set d = 800.0
    elseif d > 5000.0 then
        set d = 5000.0
    endif
    set wc3mm_camDist[pid] = d
    set wc3mm_camLock[pid] = true
    call wc3mm_ApplyCam(pid, 0.20)
endfunction

function wc3mm_CamStep takes integer pid, real delta returns nothing
    call wc3mm_CamSet(pid, wc3mm_camDist[pid] + delta)
endfunction

// Mac dinh: 1650, bo khoa, FARZ 5000 (tra camera ve cho map tu dieu khien)
function wc3mm_CamReset takes integer pid returns nothing
    set wc3mm_camDist[pid] = 1650.0
    set wc3mm_camLock[pid] = false
    if GetLocalPlayer() == Player(pid) then
        call SetCameraField(CAMERA_FIELD_TARGET_DISTANCE, 1650.0, 0.20)
        call SetCameraField(CAMERA_FIELD_FARZ, 5000.0, 0.20)
    endif
endfunction

function wc3mm_CamToggleLock takes integer pid returns nothing
    set wc3mm_camLock[pid] = not wc3mm_camLock[pid]
    if wc3mm_camLock[pid] then
        call wc3mm_ApplyCam(pid, 0.20)
    endif
endfunction

// Lenh chat: -cam <so> (800..5000, tu khoa) | -cam 0 (mac dinh) | -cam (xem trang thai)
function wc3mm_CamOnChat takes nothing returns nothing
    local player p = GetTriggerPlayer()
    local integer pid = GetPlayerId(p)
    local string s = GetEventPlayerChatString()
    local integer n = StringLength(s)
    local integer i = 4
    local integer k
    local string arg
    local string ch
    local boolean num = true
    local real v
    if StringCase(SubString(s, 0, 4), false) != "-cam" then
        set p = null
        return
    endif
    if n > 4 and SubString(s, 4, 5) != " " then
        set p = null
        return
    endif
    loop
        exitwhen i >= n
        exitwhen SubString(s, i, i + 1) != " "
        set i = i + 1
    endloop
    set k = n
    loop
        exitwhen k <= i
        exitwhen SubString(s, k - 1, k) != " "
        set k = k - 1
    endloop
    set arg = SubString(s, i, k)
    if arg == "" then
        if wc3mm_camLock[pid] then
            call DisplayTimedTextToPlayer(p, 0, 0, 8.0, "|cffe8c46a[Camera]|r Khoảng cách: |cfff5e6b3" + I2S(R2I(wc3mm_camDist[pid])) + "|r, khóa: |cff00ff00ON|r. Dùng: -cam <800..5000> | -cam 0 (mặc định)")
        else
            call DisplayTimedTextToPlayer(p, 0, 0, 8.0, "|cffe8c46a[Camera]|r Khóa: |cffff4040OFF|r (camera theo map). Dùng: -cam <800..5000> | -cam 0 (mặc định)")
        endif
        set p = null
        return
    endif
    set k = 0
    loop
        exitwhen k >= StringLength(arg)
        set ch = SubString(arg, k, k + 1)
        if S2I(ch) == 0 and ch != "0" and ch != "." then
            set num = false
        endif
        set k = k + 1
    endloop
    if not num then
        call DisplayTimedTextToPlayer(p, 0, 0, 8.0, "|cffe8c46a[Camera]|r Sai cú pháp. Dùng: -cam <800..5000> | -cam 0 (mặc định)")
        set p = null
        return
    endif
    set v = S2R(arg)
    if v == 0.0 then
        call wc3mm_CamReset(pid)
        call DisplayTimedTextToPlayer(p, 0, 0, 6.0, "|cffe8c46a[Camera]|r Về mặc định 1650, khóa: |cffff4040OFF|r")
    else
        call wc3mm_CamSet(pid, v)
        call DisplayTimedTextToPlayer(p, 0, 0, 6.0, "|cffe8c46a[Camera]|r Khoảng cách: |cfff5e6b3" + I2S(R2I(wc3mm_camDist[pid])) + "|r, khóa: |cff00ff00ON|r")
    endif
    // Nhan tren tab Tien ich tu cap nhat boi wc3mm_UtilTick (0.50s) khi tab dang mo
    set p = null
endfunction

//===========================================================================
// wc3mm v8.2 - Mo Map (Remove Fog) ON/OFF cho TUNG nguoi choi (F7 > Tien ich + chat -nofog / -momap)
// Fog modifier VISIBLE phu toan map chi cho Player(pid); tao / huy trong luong dong bo (su kien bam / chat) => khong desync.
function wc3mm_FogSet takes integer pid, boolean on returns nothing
    if wc3mm_fogMod[pid] != null then
        call FogModifierStop(wc3mm_fogMod[pid])
        call DestroyFogModifier(wc3mm_fogMod[pid])
        set wc3mm_fogMod[pid] = null
    endif
    if on then
        // GetPlayableMapRect() = bj_mapInitialPlayableArea (rect co san, khong tao handle moi)
        set wc3mm_fogMod[pid] = CreateFogModifierRect(Player(pid), FOG_OF_WAR_VISIBLE, GetPlayableMapRect(), true, false)
        call FogModifierStart(wc3mm_fogMod[pid])
    endif
    set wc3mm_noFog[pid] = on
endfunction

function wc3mm_FogToggle takes integer pid returns nothing
    call wc3mm_FogSet(pid, not wc3mm_noFog[pid])
    if wc3mm_noFog[pid] then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Mở Map (Remove Fog): |cff00ff00BẬT|r - thấy toàn bộ bản đồ (gõ -nofog / -momap để tắt)")
    else
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Mở Map (Remove Fog): |cffff4040TẮT|r - sương mù theo map")
    endif
endfunction

// wc3mm v8.33 - Khong giam vang (No Upkeep) cho TUNG nguoi choi that (F7 > Tien ich act 675 + chat -noupkeep [on|off]).
// Game tu tinh lai PLAYER_STATE_GOLD_UPKEEP_RATE (30 / 60) moi khi so linh (food used) doi -> su kien player state
// "ti le upkeep > 0" dat lai 0 ngay trong luong do (do tren 1.31.1: Peasant van mang ve du 10 vang o 85/100 linh).
// Hang so gameplay (moc 50 / 80 linh, 30% / 60%) chi doc tu map, JASS khong doi duoc luc chay -> dat lai ti le thay vi doi moc.
// HUD: chi doi chu "Low / High Upkeep" cua nguoi do thanh chu "No Upkeep" cua game (GetLocalizedString, trong khoi GetLocalPlayer);
// khung lay lai bang BlzGetFrameByName moi lan (khong luu framehandle -> an toan sau khi tai save). May tinh (AI) khong bi anh huong.
function wc3mm_UpkHuman takes integer pid returns boolean
    return GetPlayerController(Player(pid)) == MAP_CONTROL_USER and GetPlayerSlotState(Player(pid)) == PLAYER_SLOT_STATE_PLAYING
endfunction

function wc3mm_UpkHud takes integer pid returns nothing
    local framehandle f
    if wc3mm_upkOff[pid] or not wc3mm_UpkHuman(pid) then
        return
    endif
    set f = BlzGetFrameByName("ResourceBarUpkeepText", 0)
    if f != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(f, GetLocalizedString("UPKEEP_NONE"))
    endif
    set f = null
endfunction

function wc3mm_UpkApply takes integer pid returns nothing
    if wc3mm_upkOff[pid] or not wc3mm_UpkHuman(pid) then
        return
    endif
    if GetPlayerState(Player(pid), PLAYER_STATE_GOLD_UPKEEP_RATE) != 0 then
        call SetPlayerState(Player(pid), PLAYER_STATE_GOLD_UPKEEP_RATE, 0)
    endif
    if GetPlayerState(Player(pid), PLAYER_STATE_LUMBER_UPKEEP_RATE) != 0 then
        call SetPlayerState(Player(pid), PLAYER_STATE_LUMBER_UPKEEP_RATE, 0)
    endif
    call wc3mm_UpkHud(pid)
endfunction

// TAT: cho game tu tinh lai ti le that theo so linh hien tai (doi food used +1 roi tra lai -> game cap nhat ca ti le lan chu HUD)
function wc3mm_UpkRecalc takes integer pid returns nothing
    local player p = Player(pid)
    local integer fu = GetPlayerState(p, PLAYER_STATE_RESOURCE_FOOD_USED)
    call SetPlayerState(p, PLAYER_STATE_RESOURCE_FOOD_USED, fu + 1)
    call SetPlayerState(p, PLAYER_STATE_RESOURCE_FOOD_USED, fu)
    set p = null
endfunction

function wc3mm_UpkSet takes integer pid, boolean on returns nothing
    set wc3mm_upkOff[pid] = not on
    if on then
        call wc3mm_UpkApply(pid)
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Không giảm vàng: |cff00ff00BẬT|r - đào vàng luôn nhận 100% dù nhiều lính (gõ -noupkeep để tắt)")
    else
        call wc3mm_UpkRecalc(pid)
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Không giảm vàng: |cffff4040TẮT|r - vàng giảm theo số lính như game gốc (70% / 40%)")
    endif
endfunction

function wc3mm_UpkOnState takes nothing returns nothing
    call wc3mm_UpkApply(GetPlayerId(GetTriggerPlayer()))
endfunction

// Sau khi tai save (wc3sl_Rebuild) va 1 giay sau khi vao tran: dat lai ti le + chu HUD
function wc3mm_UpkReload takes nothing returns nothing
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call wc3mm_UpkApply(i)
        set i = i + 1
    endloop
endfunction

// wc3mm v8.36 - Thu hoach x N (F7 > Tien ich act 676 / 677 / 678 + chat -harvest [1..100 | on | off | 0]), mac dinh x10.
// v8.36: DLL nhan so lan (UnitDropItemSlot(u, null, 7820000 + n)): vang / go moi luot, go moi nhat chat (Har1), Wisp go moi nhip,
// mo Entangled / Haunted cua nguoi choi vang moi nhip (Wisp / Acolyte) = so cua map x n. Thu hoach cu cua v8.35 ben duoi.
// 1.31.1.12164: CAbilityHarvest (Ahar / Ahrl) chep Har2 (vang) / Har3 (go) vao chinh ky nang khi tao (+0x198 / +0x19C) va moi
// luot doc 2 o nay -> BlzSetAbilityIntegerLevelField khong toi duoc tho. wc3_inv18.dll ghi thang 2 o do cho tung tho cua
// nguoi choi that (UnitDropItemSlot(tho, null, 7820000 + n), n = 0 -> tra ve so cua map): tho mang that n / luot, hien +n,
// mo vang / cay mat dung n, bang diem dem dung. May tinh (AI) khong bi dong toi.
// Choi mang: thay doi nay la mo phong tran dau -> moi may trong tran phai co cung wc3_inv18.dll, neu khong se lech (desync).
function wc3mm_HvWorker takes unit u returns boolean
    if GetUnitTypeId(u) == 0 or IsUnitType(u, UNIT_TYPE_DEAD) then
        return false
    endif
    return GetUnitAbilityLevel(u, 'Ahar') > 0 or GetUnitAbilityLevel(u, 'Ahrl') > 0 or GetUnitAbilityLevel(u, 'Awha') > 0 or GetUnitAbilityLevel(u, 'Aegm') > 0 or GetUnitAbilityLevel(u, 'Abgm') > 0
endfunction

// Ap so hien tai cho moi tho cua pid (tho moi / sau Load duoc lan quet 1 s ke tiep hoac su kien vao map bat)
function wc3mm_HvApply takes integer pid returns boolean
    local integer n = wc3mm_hvAmt[pid]
    local integer cnt = 0
    local integer tot = 0
    local unit u
    call GroupEnumUnitsOfPlayer(wc3mm_hvGrp, Player(pid), null)
    loop
        set u = FirstOfGroup(wc3mm_hvGrp)
        exitwhen u == null
        call GroupRemoveUnit(wc3mm_hvGrp, u)
        if wc3mm_HvWorker(u) then
            set tot = tot + 1
            if UnitDropItemSlot(u, null, 7820000 + n) then
                set cnt = cnt + 1
            endif
        endif
    endloop
    set wc3mm_hvSent[pid] = n
    if cnt != wc3mm_hvCnt[pid] or tot != wc3mm_hvTot[pid] then
        set wc3mm_hvCnt[pid] = cnt
        set wc3mm_hvTot[pid] = tot
        return true
    endif
    return false
endfunction

// wc3mm v8.36 - Xay / nghien cuu / tao nhanh (F7 > Tien ich act 679 + chat -fast [on | off]), mac dinh TAT, chi nguoi choi that.
// wc3_inv18.dll thay ham he so toc do 0xFD94C0 (xay, huan luyen, nghien cuu deu hoi no; ecx = unit dang lam) -> x100 cho cac
// cong trinh da dang ky (UnitDropItemSlot(u, null, 7822000)); TAT = xoa het (7822002) roi dang ky lai cho nguoi choi khac con BAT.
// Chi doi toc do -> nang cap / nghien cuu dang chay van xong mot lan nhu thuong (khong ap dung 2 lan). May (AI) giu toc do goc.
// v8.36b: DLL danh dau ca nguoi choi (UnitDropItemSlot(1 unit bat ky cua nguoi choi, null, 7822010 + pid)) -> moi cong trinh cua
// nguoi choi do nhanh ngay tu nhip dau (ke ca vua dat xuong da nghien cuu / huan luyen). fastCnt = so cong trinh (0 = DLL khong nhan).
function wc3mm_FastApply takes integer pid returns nothing
    local integer cnt = 0
    local boolean ok = false
    local unit u
    call GroupEnumUnitsOfPlayer(wc3mm_hvGrp, Player(pid), null)
    loop
        set u = FirstOfGroup(wc3mm_hvGrp)
        exitwhen u == null
        call GroupRemoveUnit(wc3mm_hvGrp, u)
        if not ok and not IsUnitType(u, UNIT_TYPE_DEAD) then
            set ok = UnitDropItemSlot(u, null, 7822010 + pid)
        endif
        if IsUnitType(u, UNIT_TYPE_STRUCTURE) and not IsUnitType(u, UNIT_TYPE_DEAD) then
            set cnt = cnt + 1
        endif
    endloop
    if not ok then
        set cnt = 0
    endif
    set wc3mm_fastCnt[pid] = cnt
endfunction

// BAT / TAT giua chung: DLL bat moi viec dang xay / huan luyen / nghien cuu / nang cap hoi lai he so toc do (nhu khi bat WarpTen)
function wc3mm_FastKickAll takes integer pid returns nothing
    if UnitDropItemSlot(null, null, 7822003) then
    endif
endfunction

function wc3mm_FastSet takes integer pid, boolean on returns nothing
    local integer i = 0
    set wc3mm_fastOn[pid] = on
    if on then
        call wc3mm_FastApply(pid)
        call wc3mm_FastKickAll(pid)
        if wc3mm_fastCnt[pid] == 0 then
            call DisplayTimedTextToPlayer(Player(pid), 0, 0, 8.0, "|cffe8c46a[Mod Menu]|r Xây / nghiên cứu / tạo nhanh: |cffff4040cần wc3_inv18.dll v8.38+ (xem wc3_inv18.log)|r")
        else
            call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Xây / nghiên cứu / tạo nhanh: |cff00ff00BẬT|r (" + I2S(wc3mm_fastCnt[pid]) + " công trình). Gõ -fast để tắt.")
        endif
    else
        call UnitDropItemSlot(null, null, 7822002)
        set wc3mm_fastCnt[pid] = 0
        loop
            exitwhen i >= bj_MAX_PLAYERS
            if wc3mm_fastOn[i] then
                call wc3mm_FastApply(i)
            endif
            set i = i + 1
        endloop
        call wc3mm_FastKickAll(pid)
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Xây / nghiên cứu / tạo nhanh: |cffff4040TẮT|r - tốc độ như map.")
    endif
endfunction

// n = so lan (1..100); 0 = theo map (TAT)
function wc3mm_HvSet takes integer pid, integer n returns nothing
    if n < 0 then
        set n = 0
    elseif n > 100 then
        set n = 100
    endif
    set wc3mm_hvAmt[pid] = n
    if n > 0 then
        set wc3mm_hvLast[pid] = n
    endif
    if wc3mm_HvApply(pid) then
    endif
    if n > 0 and wc3mm_hvTot[pid] > 0 and wc3mm_hvCnt[pid] == 0 then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 8.0, "|cffe8c46a[Mod Menu]|r Thu hoạch: |cffff4040cần wc3_inv18.dll|r (bản DLL v8.36+) để thu hoạch x" + I2S(n) + ".")
    elseif n > 0 then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Thu hoạch: |cff00ff00x" + I2S(n) + "|r (vàng / gỗ mỗi lượt, gỗ mỗi nhát, Wisp / Acolyte / mỏ; " + I2S(wc3mm_hvCnt[pid]) + " thợ / mỏ). Gõ -harvest off để về như map.")
    else
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Thu hoạch: |cffff4040TẮT|r - như map (gõ -harvest 10 để bật lại x10)")
    endif
endfunction

function wc3mm_HvToggle takes integer pid returns nothing
    if wc3mm_hvAmt[pid] > 0 then
        call wc3mm_HvSet(pid, 0)
    else
        call wc3mm_HvSet(pid, wc3mm_hvLast[pid])
    endif
endfunction

// -/+ tren F7: x1 x2 x5 x10 x20 x50 x100
function wc3mm_HvStep takes integer pid, boolean up returns nothing
    local integer n = wc3mm_hvAmt[pid]
    if n <= 0 then
        set n = wc3mm_hvLast[pid]
    endif
    if up then
        if n < 2 then
            set n = 2
        elseif n < 5 then
            set n = 5
        elseif n < 10 then
            set n = 10
        elseif n < 20 then
            set n = 20
        elseif n < 50 then
            set n = 50
        else
            set n = 100
        endif
    else
        if n > 50 then
            set n = 50
        elseif n > 20 then
            set n = 20
        elseif n > 10 then
            set n = 10
        elseif n > 5 then
            set n = 5
        elseif n > 2 then
            set n = 2
        else
            set n = 1
        endif
    endif
    call wc3mm_HvSet(pid, n)
endfunction

// Hiện trạng thái thật (kể cả khi người chơi vừa gõ lệnh chat -rev / -smove / -pull...)
function wc3mm_UtilRender takes integer pid returns nothing
    local string s
    local string ns
    local string ts
    if wc3mm_utilBox == null then
        return
    endif
    if udh_ReviveOn[pid] then
        set s = "Revive: |cff00ff00ON|r " + I2S(udh_ReviveChance[pid]) + "%"
    else
        set s = "Revive: |cffff4040OFF|r " + I2S(udh_ReviveChance[pid]) + "%"
    endif
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilRevBtn, s)
    endif
    if udh_SuperMoveOn[pid] then
        set s = "Super Move: |cff00ff00ON|r"
    else
        set s = "Super Move: |cffff4040OFF|r"
    endif
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilSmBtn, s)
    endif
    // v8.25: toc do Super Move (buoc moi 0.02s x 50 = don vi / giay)
    if udh_SuperMoveStep[pid] > 0. then
        set s = "|cffffcc00" + I2S(R2I(udh_SuperMoveStep[pid] * 50. + 0.5)) + "|r/s"
    else
        set s = "|cffffcc002500|r/s"
    endif
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilSmSpdTxt, s)
    endif
    set s = "Đang kéo: |cffffcc00" + I2S(KEOQUAI_n[pid]) + " / " + I2S(KEOQUAI_MAX_TYPES) + "|r loại"
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilPullTxt, s)
    endif
    // v8.27: so loai dang dat hoi sinh tai Hero
    if wc3mm_utilRsTxt != null then
        set s = "|cffffcc00" + I2S(wc3mm_rs_n[pid]) + " / " + I2S(wc3mm_rs_MAX) + "|r loại"
        if GetLocalPlayer() == Player(pid) then
            call BlzFrameSetText(wc3mm_utilRsTxt, s)
        endif
    endif
    if wc3mm_invExtStats then
        set s = "Kho phụ +chỉ số: |cff00ff00ON|r"
    else
        set s = "Kho phụ +chỉ số: |cffff4040OFF|r"
    endif
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilExtStatBtn, s)
    endif
    // v7.4: Camera
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilCamTxt, "|cffe8c46aCamera|r |cfff5e6b3" + I2S(R2I(wc3mm_camDist[pid])) + "|r")
    endif
    if wc3mm_camLock[pid] then
        set s = "Khóa: |cff00ff00ON|r"
    else
        set s = "Khóa: |cffff4040OFF|r"
    endif
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilCamLockBtn, s)
    endif
    // v8.2: Mo Map (Remove Fog)
    if wc3mm_noFog[pid] then
        set s = "Mở Map: |cff00ff00ON|r"
    else
        set s = "Mở Map: |cffff4040OFF|r"
    endif
    if wc3mm_utilFogBtn != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilFogBtn, s)
    endif
    // v8.36: Thu hoach x N (-harvest) + so tho / mo da ap dung; Xay / nghien cuu / tao nhanh (-fast)
    if wc3mm_hvAmt[pid] <= 0 then
        set s = "Thu hoạch: |cffff4040TẮT|r"
        set ns = "|cffb8a27atheo map|r"
    elseif wc3mm_hvTot[pid] > 0 and wc3mm_hvCnt[pid] == 0 then
        set s = "Thu hoạch: |cffff4040cần DLL v8.36|r"
        set ns = "|cffffcc00x" + I2S(wc3mm_hvAmt[pid]) + "|r"
    else
        set s = "Thu hoạch: |cff00ff00BẬT|r (" + I2S(wc3mm_hvCnt[pid]) + " thợ)"
        set ns = "|cffffcc00x" + I2S(wc3mm_hvAmt[pid]) + "|r"
    endif
    if wc3mm_fastOn[pid] then
        set ts = "Xây/nghiên cứu/tạo nhanh: |cff00ff00BẬT|r"
    else
        set ts = "Xây/nghiên cứu/tạo nhanh: |cffff4040TẮT|r"
    endif
    if wc3mm_utilHvBtn != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilHvBtn, s)
        call BlzFrameSetText(wc3mm_utilHvTxt, ns)
        call BlzFrameSetText(wc3mm_utilFastBtn, ts)
    endif
    // v8.33: Khong giam vang (No Upkeep)
    if not wc3mm_upkOff[pid] then
        set s = "Không giảm vàng: |cff00ff00BẬT|r"
    else
        set s = "Không giảm vàng: |cffff4040TẮT|r"
    endif
    if wc3mm_utilUpkBtn != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilUpkBtn, s)
    endif
    // v8.42: Khong gioi han food
    if not wc3mm_nfOff[pid] then
        set s = "Không giới hạn food: |cff00ff00BẬT|r"
    else
        set s = "Không giới hạn food: |cffff4040TẮT|r"
    endif
    if wc3mm_utilNfBtn != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilNfBtn, s)
    endif
    // v8.50: Chon unit 12 / 24 / 36 / 48
    if wc3mm_selLim[pid] <= 12 then
        set s = "Chọn unit: |cffff404012 (gốc)|r"
    elseif wc3mm_selDllOk then
        set s = "Chọn unit: |cff00ff00" + I2S(wc3mm_selLim[pid]) + "|r"
    else
        set s = "Chọn unit: |cffffcc00" + I2S(wc3mm_selLim[pid]) + " (lỗi)|r"
    endif
    if wc3mm_utilSelBtn != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilSelBtn, s)
    endif
    // v8.45: Kho chung
    if wc3mm_kcOn[pid] then
        set s = "Kho chung: |cff00ff00BẬT|r"
    else
        set s = "Kho chung: |cffff4040TẮT|r"
    endif
    if wc3mm_utilKcBtn != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilKcBtn, s)
    endif
    // v8.11: nut nho "Kho X/90" (Kho Unit) BAT / TAT
    if not wc3mm_uvBtnOff[pid] then
        set s = "Nút Kho Unit: |cff00ff00BẬT|r"
    else
        set s = "Nút Kho Unit: |cffff4040TẮT|r"
    endif
    if wc3mm_utilKhoBtn != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilKhoBtn, s)
    endif
    // v8.12: nut nho "Balo X/90" BAT / TAT (mac dinh TAT)
    if not wc3mm_bpBtnOff[pid] then
        set s = "Nút Balo: |cff00ff00BẬT|r"
    else
        set s = "Nút Balo: |cffff4040TẮT|r"
    endif
    if wc3mm_utilBaloBtn != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilBaloBtn, s)
    endif
    if wc3mm_ctrlOwner[pid] != null then
        set s = "ĐK tạm phe khác: |cff00ff00ON|r"
    else
        set s = "ĐK tạm phe khác: |cffff4040OFF|r"
    endif
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_uCtrlBtn, s)
    endif
endfunction

// v8.34: nhom Chien dau & phim tat (So Cooldown / So mau / Phim tat / QuickCast / INI) nam o trang F5 (wc3qol_HkBuildUI tao frame,
// wc3qol_HkRender goi ham nay); truoc v8.34 nam trong F7 Tien ich (wc3mm_UtilRender).
function wc3mm_CombatRender takes integer pid returns nothing
    local string s
    local string ns
    // v8.13: So Cooldown / So mau Unit / Phim tat / QuickCast + so phim da nap tu wc3_hotkeys.ini
    if not wc3mm_cdNumOff[pid] then
        set s = "Số Cooldown: |cff00ff00BẬT|r"
    else
        set s = "Số Cooldown: |cffff4040TẮT|r"
    endif
    if wc3mm_utilCdBtn != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilCdBtn, s)
    endif
    if not wc3mm_hpNumOff[pid] then
        set s = "Số máu Unit: |cff00ff00BẬT|r"
    else
        set s = "Số máu Unit: |cffff4040TẮT|r"
    endif
    if wc3mm_utilHpBtn != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilHpBtn, s)
    endif
    if not wc3mm_hkOff[pid] then
        set s = "Phím tắt: |cff00ff00BẬT|r"
    else
        set s = "Phím tắt: |cffff4040TẮT|r"
    endif
    if wc3mm_utilHkBtn != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilHkBtn, s)
    endif
    if not wc3mm_qcOff[pid] then
        set s = "QuickCast: |cff00ff00BẬT|r"
    else
        set s = "QuickCast: |cffff4040TẮT|r"
    endif
    if wc3mm_utilQcBtn != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_utilQcBtn, s)
    endif
    if wc3mm_utilHkTxt != null and GetLocalPlayer() == Player(pid) then
        // v8.14: 2 dong trong cung o 0.144 x 0.028 (khong de len nut khac): so phim INI + cac tinh nang native dang chay
        if wc3mm_hkCount >= 0 then
            set s = "INI: |cffffcc00" + I2S(wc3mm_hkCount) + "|r phím"
        elseif wc3mm_hkCount == -1 then
            set s = "INI: |cffff4040thiếu|r"
        else
            set s = "|cffb8a27aChưa có DLL|r"
        endif
        if wc3mm_nativeMask < 0 then
            set s = s + "|nNative: |cffb8a27aChờ DLL|r"
        else
            set ns = ""
            if ModuloInteger(wc3mm_nativeMask, 2) == 1 then
                set ns = "Máu"
            endif
            if ModuloInteger(wc3mm_nativeMask / 2, 2) == 1 then
                if ns != "" then
                    set ns = ns + "/"
                endif
                set ns = ns + "CD"
            endif
            if wc3mm_nativeMask >= 4 then
                if ns != "" then
                    set ns = ns + "/"
                endif
                set ns = ns + "Click"
            endif
            if ns == "" then
                set ns = "|cffb8a27atắt|r"
            else
                set ns = "|cff00ff00" + ns + "|r"
            endif
            set s = s + "|nNative: " + ns
        endif
        call BlzFrameSetText(wc3mm_utilHkTxt, s)
    endif
    set s = null
    set ns = null
endfunction

// Cập nhật định kỳ 0.5s khi trang Tiện ích đang mở
function wc3mm_UtilTick takes nothing returns nothing
    local integer p = 0
    // v7.4: giu khoa camera (ke ca khi menu F7 dang dong)
    loop
        exitwhen p >= bj_MAX_PLAYERS
        if wc3mm_camLock[p] then
            call wc3mm_ApplyCam(p, 0.15)
        endif
        set p = p + 1
    endloop
    set p = 0
    if not wc3mm_uiReady or wc3mm_utilBox == null then
        return
    endif
    loop
        exitwhen p >= bj_MAX_PLAYERS
        if wc3mm_open[p] and wc3mm_tab[p] == 4 then
            call wc3mm_UtilRender(p)
        endif
        set p = p + 1
    endloop
endfunction

// ---- Auto Revive (-rev on / off / <0..100>) ----
function wc3mm_UtilReviveToggle takes player p, integer pid returns nothing
    if udh_ReviveOn[pid] then
        call udh_SetRevive(p, pid, "off")
    else
        call udh_SetRevive(p, pid, "on")
    endif
endfunction

function wc3mm_UtilReviveStep takes player p, integer pid, integer d returns nothing
    local integer c = udh_ReviveChance[pid] + d
    if c < 0 then
        set c = 0
    elseif c > 100 then
        set c = 100
    endif
    call udh_SetRevive(p, pid, I2S(c))
endfunction

//===========================================================================
// wc3mm v8.27 - Hoi sinh tai vi tri Hero F1 (-respawn / -unrespawn / -unrespawn all)
// Chon 1 unit dich + -respawn: ghi loai unit do vao danh sach cua nguoi choi, luu vi tri hero F1 (KEOQUAI_FirstHero) luc do.
// Unit CUNG LOAI ma map tu tao moi (su kien vao vung ca ban do) hoac map tu hoi sinh lai (unit da chet song lai)
// se duoc chuyen toi diem da luu (SetUnitPosition), trong ~0.6 s sau do chi ap dung lai neu map doi unit ra xa > 300 khoi diem luu.
// Khong tu tao unit. Unit dang song luc go lenh khong bi chuyen.
//===========================================================================
function wc3mm_rs_Find takes integer pid, integer tid returns integer
    local integer i = 0
    loop
        exitwhen i >= wc3mm_rs_n[pid]
        if wc3mm_rs_t[pid * wc3mm_rs_MAX + i] == tid then
            return i
        endif
        set i = i + 1
    endloop
    return -1
endfunction

function wc3mm_rs_RemoveAt takes integer pid, integer i returns nothing
    local integer b = pid * wc3mm_rs_MAX
    local integer last = wc3mm_rs_n[pid] - 1
    set wc3mm_rs_n[pid] = last
    set wc3mm_rs_t[b + i] = wc3mm_rs_t[b + last]
    set wc3mm_rs_x[b + i] = wc3mm_rs_x[b + last]
    set wc3mm_rs_y[b + i] = wc3mm_rs_y[b + last]
    set wc3mm_rs_t[b + last] = 0
endfunction

// Loai unit co the theo doi: hop le nhu -pull voi it nhat 1 nguoi choi, khong phai ao anh / unit trieu hoi
function wc3mm_rs_Trackable takes unit u returns boolean
    local integer pid = 0
    local boolean ok = false
    if u == null or GetUnitTypeId(u) == 0 then
        return false
    endif
    if IsUnitIllusion(u) or IsUnitType(u, UNIT_TYPE_SUMMONED) then
        return false
    endif
    if not KEOQUAI_Pullable(u) then
        return false
    endif
    loop
        exitwhen pid >= bj_MAX_PLAYERS or ok
        if wc3mm_rs_n[pid] > 0 and KEOQUAI_IsUser(Player(pid)) and IsUnitEnemy(u, Player(pid)) then
            set ok = true
        endif
        set pid = pid + 1
    endloop
    return ok
endfunction

function wc3mm_rs_AnyListed takes nothing returns boolean
    local integer pid = 0
    loop
        exitwhen pid >= bj_MAX_PLAYERS
        if wc3mm_rs_n[pid] > 0 then
            return true
        endif
        set pid = pid + 1
    endloop
    return false
endfunction

// Dua unit vao danh sach cho chuyen (neu chua co). known = true: unit vua duoc tao / vua song lai -> chuyen ngay o nhip ke.
function wc3mm_rs_Watch takes unit u, boolean known returns nothing
    local integer i = 0
    if wc3mm_rs_wn >= wc3mm_rs_WATCH_MAX then
        return
    endif
    loop
        exitwhen i >= wc3mm_rs_wn
        if wc3mm_rs_wu[i] == u then
            if known then
                set wc3mm_rs_wk[i] = true
            endif
            return
        endif
        set i = i + 1
    endloop
    set wc3mm_rs_wu[wc3mm_rs_wn] = u
    set wc3mm_rs_wk[wc3mm_rs_wn] = known
    set wc3mm_rs_wa[wc3mm_rs_wn] = 0
    set wc3mm_rs_wn = wc3mm_rs_wn + 1
endfunction

function wc3mm_rs_Unwatch takes integer i returns nothing
    set wc3mm_rs_wn = wc3mm_rs_wn - 1
    set wc3mm_rs_wu[i] = wc3mm_rs_wu[wc3mm_rs_wn]
    set wc3mm_rs_wk[i] = wc3mm_rs_wk[wc3mm_rs_wn]
    set wc3mm_rs_wa[i] = wc3mm_rs_wa[wc3mm_rs_wn]
    set wc3mm_rs_wu[wc3mm_rs_wn] = null
endfunction

// v8.27: unit dang o xa (> 300) diem hoi sinh da luu cua no?
function wc3mm_rs_FarFromPoint takes unit u returns boolean
    local integer pid = 0
    local integer idx
    local integer b
    local integer tid = GetUnitTypeId(u)
    local real dx
    local real dy
    loop
        exitwhen pid >= bj_MAX_PLAYERS
        if wc3mm_rs_n[pid] > 0 and KEOQUAI_IsUser(Player(pid)) and IsUnitEnemy(u, Player(pid)) then
            set idx = wc3mm_rs_Find(pid, tid)
            if idx >= 0 then
                set b = pid * wc3mm_rs_MAX + idx
                set dx = GetUnitX(u) - wc3mm_rs_x[b]
                set dy = GetUnitY(u) - wc3mm_rs_y[b]
                return dx * dx + dy * dy > 90000.
            endif
        endif
        set pid = pid + 1
    endloop
    return false
endfunction

// Chuyen unit toi diem da luu cua nguoi choi dau tien co loai nay trong danh sach (unit phai la dich cua nguoi do)
function wc3mm_rs_Relocate takes unit u returns boolean
    local integer pid = 0
    local integer idx
    local integer tid = GetUnitTypeId(u)
    loop
        exitwhen pid >= bj_MAX_PLAYERS
        if wc3mm_rs_n[pid] > 0 and KEOQUAI_IsUser(Player(pid)) and IsUnitEnemy(u, Player(pid)) then
            set idx = wc3mm_rs_Find(pid, tid)
            if idx >= 0 then
                call SetUnitPosition(u, wc3mm_rs_x[pid * wc3mm_rs_MAX + idx], wc3mm_rs_y[pid * wc3mm_rs_MAX + idx])
                return true
            endif
        endif
        set pid = pid + 1
    endloop
    return false
endfunction

function wc3mm_rs_Tick takes nothing returns nothing
    local integer i = 0
    local unit u
    local boolean alive
    loop
        exitwhen i >= wc3mm_rs_wn
        set u = wc3mm_rs_wu[i]
        if u == null or GetUnitTypeId(u) == 0 then
            call wc3mm_rs_Unwatch(i)
        else
            set alive = not IsUnitType(u, UNIT_TYPE_DEAD) and GetWidgetLife(u) >= 0.405
            if not alive then
                // dang chet: cho map hoi sinh lai chinh unit nay
                set wc3mm_rs_wk[i] = true
                set wc3mm_rs_wa[i] = 0
                set i = i + 1
            elseif wc3mm_rs_wk[i] then
                // vua duoc tao / vua song lai
                set wc3mm_rs_wk[i] = false
                if wc3mm_rs_Trackable(u) and wc3mm_rs_Relocate(u) then
                    set wc3mm_rs_wa[i] = wc3mm_rs_REAPPLY
                    set i = i + 1
                else
                    call wc3mm_rs_Unwatch(i)
                endif
            elseif wc3mm_rs_wa[i] > 0 then
                // ap dung lai de viec chuyen cho dinh (map co the doi cho unit ngay sau khi tao)
                set wc3mm_rs_wa[i] = wc3mm_rs_wa[i] - 1
                // v8.27: chi ap dung lai khi map da doi unit ra xa diem luu (> 300); unit tu di chuyen / bi -pull gan do thi khong bi giat lai
                if wc3mm_rs_Trackable(u) and wc3mm_rs_FarFromPoint(u) then
                    call wc3mm_rs_Relocate(u)
                endif
                if wc3mm_rs_wa[i] <= 0 and not IsUnitType(u, UNIT_TYPE_HERO) then
                    call wc3mm_rs_Unwatch(i)
                else
                    set i = i + 1
                endif
            elseif IsUnitType(u, UNIT_TYPE_HERO) then
                // hero dich: giu theo doi de bat luc map hoi sinh lai chinh hero do
                set i = i + 1
            else
                call wc3mm_rs_Unwatch(i)
            endif
        endif
    endloop
    set u = null
endfunction

function wc3mm_rs_OnEnter takes nothing returns nothing
    local unit u = GetTriggerUnit()
    if wc3mm_rs_AnyListed() and wc3mm_rs_Trackable(u) then
        call wc3mm_rs_Watch(u, true)
    endif
    set u = null
endfunction

function wc3mm_rs_OnDeath takes nothing returns nothing
    local unit u = GetTriggerUnit()
    local integer pid = 0
    local boolean hit = false
    if u != null and GetUnitTypeId(u) != 0 and not IsUnitIllusion(u) and not IsUnitType(u, UNIT_TYPE_SUMMONED) then
        loop
            exitwhen pid >= bj_MAX_PLAYERS or hit
            if wc3mm_rs_n[pid] > 0 and wc3mm_rs_Find(pid, GetUnitTypeId(u)) >= 0 then
                set hit = true
            endif
            set pid = pid + 1
        endloop
        if hit then
            call wc3mm_rs_Watch(u, false)
        endif
    endif
    set u = null
endfunction

function wc3mm_rs_TimerStart takes nothing returns nothing
    if wc3mm_rs_timer == null then
        set wc3mm_rs_timer = CreateTimer()
    endif
    call TimerStart(wc3mm_rs_timer, wc3mm_rs_INTERVAL, true, function wc3mm_rs_Tick)
endfunction

// -respawn / nut "Dat hoi sinh"
function wc3mm_rs_DoSet takes player p returns nothing
    local integer pid = GetPlayerId(p)
    local unit u
    local unit h
    local integer tid
    local integer idx
    local integer b
    if not KEOQUAI_IsUser(p) then
        set p = null
        return
    endif
    set u = KEOQUAI_Selected(p)
    if u == null then
        call KEOQUAI_Msg(p, "|cffffcc00Hãy chọn một đơn vị địch rồi gõ -respawn|r")
        set p = null
        return
    endif
    if not KEOQUAI_ValidTarget(u, p) or IsUnitIllusion(u) or IsUnitType(u, UNIT_TYPE_SUMMONED) then
        call KEOQUAI_Msg(p, "|cffff0000Đơn vị đã chọn không hợp lệ: phải là kẻ địch (quái/boss), không phải đồng minh, đơn vị của bạn, ảo ảnh, unit triệu hồi hoặc đơn vị bất tử/dummy|r")
        set u = null
        set p = null
        return
    endif
    set h = KEOQUAI_FirstHero(p)
    if h == null then
        call KEOQUAI_Msg(p, "|cffff0000Không tìm thấy Hero F1 của bạn để lưu vị trí hồi sinh|r")
        set u = null
        set p = null
        return
    endif
    set tid = GetUnitTypeId(u)
    set idx = wc3mm_rs_Find(pid, tid)
    set b = pid * wc3mm_rs_MAX
    if idx >= 0 then
        set wc3mm_rs_x[b + idx] = GetUnitX(h)
        set wc3mm_rs_y[b + idx] = GetUnitY(h)
        call KEOQUAI_Msg(p, "|cff00ff00Đã cập nhật vị trí hồi sinh của |r" + GetUnitName(u) + "|cff00ff00 về chỗ Hero F1 đang đứng|r")
    elseif wc3mm_rs_n[pid] >= wc3mm_rs_MAX then
        call KEOQUAI_Msg(p, "|cffff0000Đã đạt giới hạn " + I2S(wc3mm_rs_MAX) + " loại hồi sinh. Hãy dùng -unrespawn trước|r")
    else
        set wc3mm_rs_t[b + wc3mm_rs_n[pid]] = tid
        set wc3mm_rs_x[b + wc3mm_rs_n[pid]] = GetUnitX(h)
        set wc3mm_rs_y[b + wc3mm_rs_n[pid]] = GetUnitY(h)
        set wc3mm_rs_n[pid] = wc3mm_rs_n[pid] + 1
        call KEOQUAI_Msg(p, "|cff00ff00Đã đặt hồi sinh: |r" + GetUnitName(u) + "|cff00ff00 - khi map hồi sinh, loại này sẽ xuất hiện tại vị trí Hero F1 hiện tại. Gõ -unrespawn để bỏ|r")
    endif
    call wc3mm_rs_TimerStart()
    set u = null
    set h = null
    set p = null
endfunction

function wc3mm_rs_DoClear takes player p returns nothing
    set wc3mm_rs_n[GetPlayerId(p)] = 0
    call KEOQUAI_Msg(p, "|cffffcc00Đã bỏ hồi sinh tại Hero cho tất cả loại|r")
endfunction

// -unrespawn: bo loai dang chon; khong chon loai nao trong danh sach thi bo tat ca (giong -unpull)
function wc3mm_rs_DoUnset takes player p returns nothing
    local integer pid = GetPlayerId(p)
    local unit u
    local integer idx
    if not KEOQUAI_IsUser(p) then
        set p = null
        return
    endif
    set u = KEOQUAI_Selected(p)
    if u != null and GetUnitTypeId(u) != 0 then
        set idx = wc3mm_rs_Find(pid, GetUnitTypeId(u))
        if idx >= 0 then
            call wc3mm_rs_RemoveAt(pid, idx)
            call KEOQUAI_Msg(p, "|cffffcc00Đã bỏ hồi sinh tại Hero: |r" + GetUnitName(u) + "|cffffcc00 - loại này sẽ hồi sinh ở chỗ cũ của map|r")
            set u = null
            set p = null
            return
        endif
    endif
    call wc3mm_rs_DoClear(p)
    set u = null
    set p = null
endfunction

function wc3mm_rs_DoUnsetAll takes player p returns nothing
    if not KEOQUAI_IsUser(p) then
        set p = null
        return
    endif
    call wc3mm_rs_DoClear(p)
    set p = null
endfunction

function wc3mm_rs_OnChat takes nothing returns nothing
    local player p = GetTriggerPlayer()
    local string s = StringCase(GetEventPlayerChatString(), false)
    if s == "-respawn" then
        call wc3mm_rs_DoSet(p)
    elseif s == "-unrespawn" then
        call wc3mm_rs_DoUnset(p)
    elseif s == "-unrespawn all" then
        call wc3mm_rs_DoUnsetAll(p)
    endif
    set s = null
    set p = null
endfunction

function wc3mm_rs_Init takes nothing returns nothing
    local trigger tc = CreateTrigger()
    local trigger te = CreateTrigger()
    local trigger td = CreateTrigger()
    local region re = CreateRegion()
    local rect wr = Rect(wc3mm_worldMinX, wc3mm_worldMinY, wc3mm_worldMaxX, wc3mm_worldMaxY)
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if GetPlayerController(Player(i)) == MAP_CONTROL_USER and GetPlayerSlotState(Player(i)) == PLAYER_SLOT_STATE_PLAYING then
            call TriggerRegisterPlayerChatEvent(tc, Player(i), "-respawn", true)
            call TriggerRegisterPlayerChatEvent(tc, Player(i), "-unrespawn", false)
        endif
        set i = i + 1
    endloop
    call TriggerAddAction(tc, function wc3mm_rs_OnChat)
    // v8.32: region giu cac o da them -> xoa rect tam ngay (truoc day GetWorldBounds khong RemoveRect)
    call RegionAddRect(re, wr)
    call RemoveRect(wr)
    set wr = null
    call TriggerRegisterEnterRegion(te, re, null)
    call TriggerAddAction(te, function wc3mm_rs_OnEnter)
    call TriggerRegisterAnyUnitEventBJ(td, EVENT_PLAYER_UNIT_DEATH)
    call TriggerAddAction(td, function wc3mm_rs_OnDeath)
    call wc3mm_rs_TimerStart()
    set tc = null
    set te = null
    set td = null
    set re = null
endfunction

// ---- Kéo quái: cùng logic KEOQUAI_DoPull, nhưng nhận player p trực tiếp ----
function wc3mm_UtilPull takes player p returns nothing
    local integer pid = GetPlayerId(p)
    local unit u
    local integer tid
    if not KEOQUAI_IsUser(p) then
        set p = null
        return
    endif
    set u = KEOQUAI_Selected(p)
    if u == null then
        call KEOQUAI_Msg(p, KEOQUAI_MSG_NO_SELECTION)
        set p = null
        return
    endif
    if not KEOQUAI_ValidTarget(u, p) then
        call KEOQUAI_Msg(p, KEOQUAI_MSG_INVALID)
        set u = null
        set p = null
        return
    endif
    set tid = GetUnitTypeId(u)
    if KEOQUAI_Find(pid, tid) >= 0 then
        call KEOQUAI_Msg(p, KEOQUAI_MSG_ALREADY + GetUnitName(u))
    elseif KEOQUAI_n[pid] >= KEOQUAI_MAX_TYPES then
        call KEOQUAI_Msg(p, KEOQUAI_MSG_LIMIT_A + I2S(KEOQUAI_MAX_TYPES) + KEOQUAI_MSG_LIMIT_B)
    else
        set KEOQUAI_t[pid * KEOQUAI_MAX_TYPES + KEOQUAI_n[pid]] = tid
        set KEOQUAI_n[pid] = KEOQUAI_n[pid] + 1
        call KEOQUAI_Msg(p, KEOQUAI_MSG_ON + GetUnitName(u))
        if not KEOQUAI_Alive(KEOQUAI_FirstHero(p)) then
            call KEOQUAI_Msg(p, KEOQUAI_MSG_NO_HERO)
        endif
    endif
    set u = null
    set p = null
endfunction

// ---- Bỏ kéo: cùng logic "-unpull" (KEOQUAI_DoUnpull đọc chuỗi chat nên không gọi thẳng từ frame được) ----
function wc3mm_UtilUnpull takes player p returns nothing
    local integer pid = GetPlayerId(p)
    local unit u
    local integer idx
    if not KEOQUAI_IsUser(p) then
        set p = null
        return
    endif
    set u = KEOQUAI_Selected(p)
    if u != null and KEOQUAI_ValidTarget(u, p) then
        set idx = KEOQUAI_Find(pid, GetUnitTypeId(u))
        if idx >= 0 then
            call KEOQUAI_RemoveAt(pid, idx)
            call KEOQUAI_Msg(p, KEOQUAI_MSG_OFF + GetUnitName(u))
            set u = null
            set p = null
            return
        endif
    endif
    set KEOQUAI_n[pid] = 0
    call KEOQUAI_Msg(p, KEOQUAI_MSG_OFF_ALL)
    set u = null
    set p = null
endfunction

function wc3mm_UtilUnpullAll takes player p returns nothing
    local integer pid = GetPlayerId(p)
    if not KEOQUAI_IsUser(p) then
        set p = null
        return
    endif
    set KEOQUAI_n[pid] = 0
    call KEOQUAI_Msg(p, KEOQUAI_MSG_OFF_ALL)
    set p = null
endfunction

// ---- 4 thao tác unit: cùng logic udh_OnKeyRight / Left / Up / Down ----
// Mũi tên phải: kéo các unit đang chọn về chỗ 1 hero của mình
function wc3mm_UtilKeyRight takes player p returns nothing
    local unit hero = udh_RandomHeroOf(p)
    local group g
    local unit u
    local real hx
    local real hy
    if hero == null then
        set p = null
        return
    endif
    set hx = GetUnitX(hero)
    set hy = GetUnitY(hero)
    set g = CreateGroup()
    call GroupEnumUnitsSelected(g, p, null)
    loop
        set u = FirstOfGroup(g)
        exitwhen u == null
        call SetUnitPosition(u, hx, hy)
        call GroupRemoveUnit(g, u)
    endloop
    call DestroyGroup(g)
    set g = null
    set hero = null
    set p = null
endfunction

// Mũi tên trái: dịch chuyển 1 hero của mình tới unit đang chọn
function wc3mm_UtilKeyLeft takes player p returns nothing
    local unit sel = udh_SelectedUnit[GetPlayerId(p)]
    local unit hero
    local real x
    local real y
    // v8.32 (review #9): unit dang chon da bi xoa -> khong dich chuyen Hero ve (0,0)
    if sel == null or GetUnitTypeId(sel) == 0 then
        set sel = null
        set p = null
        return
    endif
    set hero = udh_RandomHeroOf(p)
    if hero != null then
        set x = GetUnitX(sel)
        set y = GetUnitY(sel)
        call SetUnitPosition(hero, x, y)
        call DestroyEffect(AddSpecialEffect("Abilities\\Spells\\Human\\MassTeleport\\MassTeleportTarget.mdl", x, y))
    endif
    set sel = null
    set hero = null
    set p = null
endfunction

// Mũi tên lên: chiếm quyền điều khiển unit đang chọn (chỉ khi đang chọn đúng 1 unit)
function wc3mm_UtilKeyUp takes player p returns nothing
    local group g = CreateGroup()
    local unit u
    call GroupEnumUnitsSelected(g, p, null)
    set u = FirstOfGroup(g)
    if u != null and CountUnitsInGroup(g) == 1 then
        call SetUnitOwner(u, p, true)
        call DisplayTimedTextToPlayer(p, 0, 0, 10, "Da chiem quyen dieu khien unit dang chon.")
    endif
    call DestroyGroup(g)
    set g = null
    set u = null
    set p = null
endfunction

// Mũi tên xuống: hiện toạ độ unit đang chọn
function wc3mm_UtilKeyDown takes player p returns nothing
    local unit sel = udh_SelectedUnit[GetPlayerId(p)]
    if sel != null and GetUnitTypeId(sel) != 0 then
        call DisplayTimedTextToPlayer(p, 0, 0, 10, "Toa do: X=" + R2S(GetUnitX(sel)) + ", Y=" + R2S(GetUnitY(sel)))
    endif
    set sel = null
    set p = null
endfunction

// ---- Tạo đồ / unit (-create <rawcode>) ----
function wc3mm_UtilCreate takes player p, integer pid returns nothing
    local string rc = wc3mm_utilCode[pid]
    if rc == null then
        set rc = ""
    endif
    call wc3mm_UtilUnfocus(pid, wc3mm_utilCreateEdit)
    call udh_CreateObject(p, pid, rc)
endfunction

// ---- v6.2: Cách 1 - điều khiển tạm thời unit của phe khác (không đổi chủ unit) ----
function wc3mm_UtilToggleTempCtrl takes player p returns nothing
    local integer pid = GetPlayerId(p)
    local player owner
    local unit u
    if wc3mm_ctrlOwner[pid] != null then
        // đang ON -> tắt, trả lại trạng thái liên minh gốc
        call SetPlayerAlliance(wc3mm_ctrlOwner[pid], p, ALLIANCE_SHARED_CONTROL, wc3mm_ctrlPrevBasic[pid])
        call SetPlayerAlliance(wc3mm_ctrlOwner[pid], p, ALLIANCE_SHARED_ADVANCED_CONTROL, wc3mm_ctrlPrevAdv[pid])
        set wc3mm_ctrlOwner[pid] = null
        call DisplayTimedTextToPlayer(p, 0, 0, 8.0, "Da tat dieu khien tam thoi (tra ve trang thai goc).")
        set p = null
        return
    endif
    set u = wc3mm_sel[pid]
    if u != null and GetUnitTypeId(u) == 0 then
        set u = null
    endif
    if u == null then
        set u = udh_SelectedUnit[pid]
        if u != null and GetUnitTypeId(u) == 0 then
            set u = null
        endif
    endif
    if u == null then
        call DisplayTimedTextToPlayer(p, 0, 0, 8.0, "Chua chon unit nao de dieu khien tam thoi.")
        set p = null
        return
    endif
    set owner = GetOwningPlayer(u)
    if owner == p then
        call DisplayTimedTextToPlayer(p, 0, 0, 8.0, "Unit dang chon da thuoc phe cua ban.")
        set owner = null
        set u = null
        set p = null
        return
    endif
    set wc3mm_ctrlPrevBasic[pid] = GetPlayerAlliance(owner, p, ALLIANCE_SHARED_CONTROL)
    set wc3mm_ctrlPrevAdv[pid] = GetPlayerAlliance(owner, p, ALLIANCE_SHARED_ADVANCED_CONTROL)
    set wc3mm_ctrlOwner[pid] = owner
    call SetPlayerAlliance(owner, p, ALLIANCE_SHARED_CONTROL, true)
    call SetPlayerAlliance(owner, p, ALLIANCE_SHARED_ADVANCED_CONTROL, true)
    // làm mới bảng lệnh ngay để hiện skill của unit phe khác mà không cần bỏ chọn rồi chọn lại
    if GetLocalPlayer() == p then
        call ClearSelection()
        call SelectUnit(u, true)
    endif
    call DisplayTimedTextToPlayer(p, 0, 0, 8.0, "Da bat dieu khien tam thoi phe: " + GetPlayerName(owner) + " (khong doi phe unit).")
    set owner = null
    set u = null
    set p = null
endfunction

// v7.3: bat/tat viec kho do phu (8 o mo rong 6..13) cong ability / chi so cua item.
// Goi trong su kien click frame (dong bo) nen moi may goi DLL cung luc, cung trang thai.
// DLL: UnitItemInSlot(null, -18022) = OFF, UnitItemInSlot(null, -18023) = ON. Khong co DLL thi khong lam gi.
function wc3mm_UtilToggleExtStats takes player p returns nothing
    set wc3mm_invExtStats = not wc3mm_invExtStats
    if wc3mm_invExtStats then
        call UnitItemInSlot(null, -18023)
        call DisplayTimedTextToPlayer(p, 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Kho đồ phụ cộng chỉ số: |cff00ff00BẬT|r")
    else
        call UnitItemInSlot(null, -18022)
        call DisplayTimedTextToPlayer(p, 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Kho đồ phụ cộng chỉ số: |cffff4040TẮT|r (chỉ chứa đồ)")
    endif
endfunction

// Xử lý click các nút trang Tiện ích. Trả về true nếu act thuộc trang này.
// wc3mm v8.42 - Khong gioi han food (F7 > Tien ich act 680 + chat -nofood [on|off]), mac dinh BAT cho nguoi choi that.
// Food hieu dung = min(food cap, tran rieng cua nguoi choi, tran food TOAN CUC cua engine (mac dinh 100)).
// JASS dat tran rieng (PLAYER_STATE_FOOD_CAP_CEILING) + food cap (PLAYER_STATE_RESOURCE_FOOD_CAP) = 10000 cho nguoi choi that;
// tran toan cuc chi wc3_inv18.dll ghi duoc (UnitDropItemSlot(null, null, 7824000 bat / 7824001 tat / 7824002 ghi lai) -> 1 neu dang 10000).
// May (AI) giu tran rieng 100 nen van bi gioi han 100 du tran toan cuc la 10000.
// Xay / pha farm cong / tru vao food cap hien tai -> cap 10000 khong tut xuong duoi 10000; su kien "food cap < 10000" / "tran rieng < 10000"
// + kiem tra dinh ky 1 s dat lai. Load save: tran toan cuc ve 100 -> DLL ghi lai.
// HUD: ResourceBarSupplyText chi hien so food dang dung, chi tren may local (khong doi trang thai game).
// Choi mang: tran toan cuc anh huong mo phong -> moi may trong tran phai co cung wc3_inv18.dll v8.42.
function wc3mm_NfHuman takes integer pid returns boolean
    return GetPlayerController(Player(pid)) == MAP_CONTROL_USER and GetPlayerSlotState(Player(pid)) == PLAYER_SLOT_STATE_PLAYING
endfunction

function wc3mm_NfAnyOn takes nothing returns boolean
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if wc3mm_NfHuman(i) and not wc3mm_nfOff[i] then
            return true
        endif
        set i = i + 1
    endloop
    return false
endfunction

// Bao DLL trang thai chung: con it nhat 1 nguoi choi that BAT -> tran toan cuc 10000; khong con ai -> tra ve gia tri goc
function wc3mm_NfDll takes boolean refresh returns nothing
    local boolean want = wc3mm_NfAnyOn()
    local boolean ok
    if want then
        // v8.42: goi lai 7824000 neu lan truoc DLL chua nhan (DLL co the nap sau khi JASS khoi dong)
        if refresh or not wc3mm_nfDllOn or not wc3mm_nfDllOk then
            set ok = UnitDropItemSlot(null, null, 7824000)
        else
            set ok = UnitDropItemSlot(null, null, 7824002)
        endif
        set wc3mm_nfDllOn = true
        set wc3mm_nfDllOk = ok
    elseif wc3mm_nfDllOn then
        call UnitDropItemSlot(null, null, 7824001)
        set wc3mm_nfDllOn = false
    endif
endfunction

function wc3mm_NfApply takes integer pid returns nothing
    local player p = Player(pid)
    if wc3mm_nfOff[pid] or not wc3mm_NfHuman(pid) then
        set p = null
        return
    endif
    if not wc3mm_nfSaved[pid] then
        set wc3mm_nfOrigCeil[pid] = GetPlayerState(p, PLAYER_STATE_FOOD_CAP_CEILING)
        set wc3mm_nfOrigCap[pid] = GetPlayerState(p, PLAYER_STATE_RESOURCE_FOOD_CAP)
        set wc3mm_nfSaved[pid] = true
    endif
    if GetPlayerState(p, PLAYER_STATE_FOOD_CAP_CEILING) != 10000 then
        call SetPlayerState(p, PLAYER_STATE_FOOD_CAP_CEILING, 10000)
    endif
    if GetPlayerState(p, PLAYER_STATE_RESOURCE_FOOD_CAP) < 10000 then
        call SetPlayerState(p, PLAYER_STATE_RESOURCE_FOOD_CAP, 10000)
    endif
    set p = null
endfunction

// TAT: tra tran rieng ve gia tri goc; food cap = cap goc + phan farm da cong / tru tu luc bat (neu game khong tinh lai)
function wc3mm_NfRestore takes integer pid returns nothing
    local player p = Player(pid)
    local integer cap
    local integer back
    if not wc3mm_nfSaved[pid] then
        set p = null
        return
    endif
    set cap = GetPlayerState(p, PLAYER_STATE_RESOURCE_FOOD_CAP)
    call SetPlayerState(p, PLAYER_STATE_FOOD_CAP_CEILING, wc3mm_nfOrigCeil[pid])
    if cap >= 10000 then
        set back = wc3mm_nfOrigCap[pid] + cap - 10000
        if back < 0 then
            set back = 0
        endif
        call SetPlayerState(p, PLAYER_STATE_RESOURCE_FOOD_CAP, back)
    endif
    set wc3mm_nfSaved[pid] = false
    set p = null
endfunction

function wc3mm_NfMsg takes integer pid returns nothing
    if wc3mm_nfOff[pid] then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Không giới hạn food: |cffff4040TẮT|r - food theo farm và giới hạn của map (gõ -nofood để bật)")
    elseif not wc3mm_nfDllOk then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 8.0, "|cffe8c46a[Mod Menu]|r Không giới hạn food: |cff00ff00BẬT|r nhưng |cffff4040cần wc3_inv18.dll v8.42|r - chưa bỏ được giới hạn 100 (xem wc3_inv18.log)")
    else
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Không giới hạn food: |cff00ff00BẬT|r - food tối đa 10000, không cần xây farm (gõ -nofood để tắt)")
    endif
endfunction

function wc3mm_NfSet takes integer pid, boolean on returns nothing
    set wc3mm_nfOff[pid] = not on
    if on then
        call wc3mm_NfApply(pid)
    else
        call wc3mm_NfRestore(pid)
    endif
    call wc3mm_NfDll(true)
    call wc3mm_NfMsg(pid)
endfunction

function wc3mm_NfOnState takes nothing returns nothing
    call wc3mm_NfApply(GetPlayerId(GetTriggerPlayer()))
endfunction

function wc3mm_NfOnChat takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string s = StringCase(GetEventPlayerChatString(), false)
    if s == "-nofood" then
        call wc3mm_NfSet(pid, wc3mm_nfOff[pid])
    elseif s == "-nofood on" then
        call wc3mm_NfSet(pid, true)
    elseif s == "-nofood off" then
        call wc3mm_NfSet(pid, false)
    elseif SubString(s, 0, 8) == "-nofood " then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "Dùng: -nofood (bật / tắt) | -nofood on | -nofood off")
    endif
    if wc3mm_uiReady and wc3mm_open[pid] and wc3mm_tab[pid] == 4 then
        call wc3mm_UtilRender(pid)
    endif
    set s = null
endfunction

// HUD local: chi hien so food dang dung khi BAT; TAT -> tra lai "dang dung/toi da" (toi da = min(food cap, tran rieng))
function wc3mm_NfHud takes nothing returns nothing
    local integer pid = GetPlayerId(GetLocalPlayer())
    local framehandle f = wc3mm_nfSupplyF
    local string want
    local integer cap
    local integer ceil
    if f == null or not wc3mm_uiReady or not wc3mm_NfHuman(pid) then
        return
    endif
    if not wc3mm_nfOff[pid] then
        // v8.51: chay o timer nhanh (0.03s); chi ghi lai khi engine da ghi de thanh "x/y" -> HUD luon chi hien so dang dung
        set want = I2S(GetPlayerState(Player(pid), PLAYER_STATE_RESOURCE_FOOD_USED))
        if BlzFrameGetText(f) != want then
            call BlzFrameSetText(f, want)
        endif
        set wc3mm_nfHudDirty = true
    elseif wc3mm_nfHudDirty then
        set cap = GetPlayerState(Player(pid), PLAYER_STATE_RESOURCE_FOOD_CAP)
        set ceil = GetPlayerState(Player(pid), PLAYER_STATE_FOOD_CAP_CEILING)
        if ceil < cap then
            set cap = ceil
        endif
        call BlzFrameSetText(f, I2S(GetPlayerState(Player(pid), PLAYER_STATE_RESOURCE_FOOD_USED)) + "/" + I2S(cap))
        set wc3mm_nfHudDirty = false
    endif
    set f = null
endfunction

function wc3mm_NfTick takes nothing returns nothing
    local integer i = 0
    // v8.51: lay frame (moi may deu chay NfTick -> dong bo handle, khong lech)
    if wc3mm_nfSupplyF == null and wc3mm_uiReady then
        set wc3mm_nfSupplyF = BlzGetFrameByName("ResourceBarSupplyText", 0)
    endif
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call wc3mm_NfApply(i)
        set i = i + 1
    endloop
    call wc3mm_NfDll(false)
    call wc3mm_NfHud()
endfunction

// Sau khi tai save (wc3sl_Rebuild): game dat lai tran toan cuc -> bao DLL ghi lai, dat lai tran rieng / food cap
function wc3mm_NfReload takes nothing returns nothing
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call wc3mm_NfApply(i)
        set i = i + 1
    endloop
    call wc3mm_NfDll(true)
    call wc3mm_NfHud()
endfunction

function wc3mm_NfInit takes nothing returns nothing
    local trigger t = CreateTrigger()
    local trigger c = CreateTrigger()
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set wc3mm_nfOff[i] = false
        set wc3mm_nfSaved[i] = false
        if wc3mm_NfHuman(i) then
            call TriggerRegisterPlayerStateEvent(t, Player(i), PLAYER_STATE_RESOURCE_FOOD_CAP, LESS_THAN, 10000.)
            call TriggerRegisterPlayerStateEvent(t, Player(i), PLAYER_STATE_FOOD_CAP_CEILING, LESS_THAN, 10000.)
            call TriggerRegisterPlayerChatEvent(c, Player(i), "-nofood", false)
        endif
        set i = i + 1
    endloop
    call TriggerAddAction(t, function wc3mm_NfOnState)
    call TriggerAddAction(c, function wc3mm_NfOnChat)
    call wc3mm_NfTick()
    set wc3mm_nfTimer = CreateTimer()
    call TimerStart(wc3mm_nfTimer, 1.00, true, function wc3mm_NfTick)
    // v8.51: HUD food cap nhat lien tuc (chi hien thi cuc bo, BlzFrameSetText khong dong bo) -> het nhay "x/y"
    call TimerStart(CreateTimer(), 0.03, true, function wc3mm_NfHud)
    set t = null
    set c = null
endfunction

// wc3mm v8.43 - Chon toi da 24 unit (F7 > Tien ich act 681 + chat -sel24 [on|off]), mac dinh BAT.
// Gioi han 12 nam trong engine: wc3_inv18.dll doi 19 hang so 12 -> 24 va chay lenh theo dot 12 unit
// (UnitDropItemSlot(null, null, 7825000 bat / 7825001 tat / 7825002 trang thai) -> 1 neu dang 24).
// Load save (F10) / het tran: DLL tra byte goc -> tick 1 s thay 7825002 = false thi gui lai 7825000.
// DLL khong ghi duoc code (VirtualProtect 998 ...) -> DLL tu tat sach, JASS bao 1 lan "khong bat duoc, xem wc3_inv18.log".
// Gioi han la cua ca tran (lenh mang) -> BAT neu con it nhat 1 nguoi choi that BAT; choi mang moi may phai cung DLL v8.43.
function wc3mm_SelEff takes nothing returns integer
    local integer i = 0
    local integer m = 12
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if wc3mm_NfHuman(i) and wc3mm_selLim[i] > m then
            set m = wc3mm_selLim[i]
        endif
        set i = i + 1
    endloop
    return m
endfunction

function wc3mm_SelAnyOn takes nothing returns boolean
    return wc3mm_SelEff() > 12
endfunction

function wc3mm_SelNext takes integer cur returns integer
    if cur < 24 then
        return 24
    elseif cur == 24 then
        return 36
    elseif cur == 36 then
        return 48
    endif
    return 12
endfunction

function wc3mm_SelFailText takes nothing returns string
    return "|cffe8c46a[Mod Menu]|r Chọn nhiều unit: |cffff4040không bật được|r, vẫn chọn tối đa 12 - xem wc3_inv18.log (cần wc3_inv18.dll v8.50; trên Windows cần bật early hook)"
endfunction

function wc3mm_SelWarn takes nothing returns nothing
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if wc3mm_NfHuman(i) and wc3mm_selLim[i] > 12 then
            call DisplayTimedTextToPlayer(Player(i), 0, 0, 10.0, wc3mm_SelFailText())
        endif
        set i = i + 1
    endloop
endfunction

function wc3mm_SelDll takes boolean refresh returns nothing
    local boolean ok
    local integer eff = wc3mm_SelEff()
    if eff > 12 then
        if refresh or not wc3mm_selDllOn or not wc3mm_selDllOk or wc3mm_selDllLim != eff then
            set ok = UnitDropItemSlot(null, null, 7825000 + eff)
        else
            // sau khi load F10 DLL da tra byte goc -> 7825002 tra 0 thi bat lai
            set ok = UnitDropItemSlot(null, null, 7825002)
            if not ok then
                set ok = UnitDropItemSlot(null, null, 7825000 + eff)
            endif
        endif
        set wc3mm_selDllOn = true
        set wc3mm_selDllOk = ok
        if ok then
            set wc3mm_selDllLim = eff
            set wc3mm_selWarned = false
        elseif not wc3mm_selWarned and wc3mm_selTicks >= 3 then
            // cho 3 s dau tran: DLL resident co the nap sau JASS
            set wc3mm_selWarned = true
            call wc3mm_SelWarn()
        endif
    elseif wc3mm_selDllOn then
        call UnitDropItemSlot(null, null, 7825001)
        set wc3mm_selDllOn = false
        set wc3mm_selDllLim = 12
    endif
endfunction

function wc3mm_SelMsg takes integer pid returns nothing
    if wc3mm_selLim[pid] <= 12 then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Chọn unit: |cffff404012|r (như gốc) - bấm nút hoặc gõ -sel 24 / 36 / 48 để tăng")
    elseif not wc3mm_selDllOk then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 10.0, wc3mm_SelFailText())
    else
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Chọn unit tối đa: |cff00ff00" + I2S(wc3mm_selLim[pid]) + "|r - kéo chọn / Ctrl+số, khung chân dung vẫn 12, lệnh chạy theo đợt 12 (gõ -sel 12 để tắt)")
    endif
endfunction

function wc3mm_SelSet takes integer pid, integer lim returns nothing
    if lim != 12 and lim != 24 and lim != 36 and lim != 48 then
        set lim = 24
    endif
    set wc3mm_selLim[pid] = lim
    call wc3mm_SelDll(true)
    set wc3mm_selWarned = true
    call wc3mm_SelMsg(pid)
endfunction

function wc3mm_SelOnChat takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string s = StringCase(GetEventPlayerChatString(), false)
    if s == "-sel 12" or s == "-sel12" or s == "-sel24 off" then
        call wc3mm_SelSet(pid, 12)
    elseif s == "-sel 24" or s == "-sel24 on" then
        call wc3mm_SelSet(pid, 24)
    elseif s == "-sel 36" or s == "-sel36" then
        call wc3mm_SelSet(pid, 36)
    elseif s == "-sel 48" or s == "-sel48" then
        call wc3mm_SelSet(pid, 48)
    elseif s == "-sel24" then
        if wc3mm_selLim[pid] > 12 then
            call wc3mm_SelSet(pid, 12)
        else
            call wc3mm_SelSet(pid, 24)
        endif
    elseif s == "-sel" then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Mod Menu]|r Chọn unit tối đa đang: " + I2S(wc3mm_selLim[pid]) + ". Dùng: -sel 12 | -sel 24 | -sel 36 | -sel 48")
    elseif SubString(s, 0, 5) == "-sel " or SubString(s, 0, 7) == "-sel24 " then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "Dùng: -sel 12 | -sel 24 | -sel 36 | -sel 48 (hoặc nút 'Chọn unit' trong F7)")
    endif
    if wc3mm_uiReady and wc3mm_open[pid] and wc3mm_tab[pid] == 4 then
        call wc3mm_UtilRender(pid)
    endif
    set s = null
endfunction

function wc3mm_SelTick takes nothing returns nothing
    set wc3mm_selTicks = wc3mm_selTicks + 1
    call wc3mm_SelDll(false)
endfunction

// Sau khi tai save (wc3sl_Rebuild): bao DLL bat lai
function wc3mm_SelReload takes nothing returns nothing
    set wc3mm_selDllOn = false
    call wc3mm_SelDll(true)
endfunction

function wc3mm_SelInit takes nothing returns nothing
    local trigger c = CreateTrigger()
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set wc3mm_selLim[i] = 24
        if wc3mm_NfHuman(i) then
            call TriggerRegisterPlayerChatEvent(c, Player(i), "-sel", false)
        endif
        set i = i + 1
    endloop
    call TriggerAddAction(c, function wc3mm_SelOnChat)
    set wc3mm_selTicks = 0
    call wc3mm_SelDll(false)
    set wc3mm_selTimer = CreateTimer()
    call TimerStart(wc3mm_selTimer, 1.00, true, function wc3mm_SelTick)
    set c = null
endfunction

function wc3mm_UtilClick takes integer pid, integer act returns boolean
    local player p = Player(pid)
    if act == 600 then
        call wc3mm_UtilReviveToggle(p, pid)
    elseif act == 601 then
        call wc3mm_UtilReviveStep(p, pid, -10)
    elseif act == 602 then
        call wc3mm_UtilReviveStep(p, pid, 10)
    elseif act == 610 then
        call udh_SetSuperMove(p, pid, udh_SuperMoveOn[pid])
    elseif act == 611 then
        call wc3mm_UtilToggleExtStats(p)
    elseif act == 612 or act == 613 then
        // v8.25: Super Move cham / nhanh hon 500 don vi/giay
        set wc3mm_smReqPid = pid
        if act == 612 then
            set wc3mm_smReqDelta = -500
        else
            set wc3mm_smReqDelta = 500
        endif
        call ExecuteFunc("wc3mm_SmStep")
    elseif act == 620 then
        call wc3mm_UtilPull(p)
    elseif act == 621 then
        call wc3mm_UtilUnpull(p)
    elseif act == 622 then
        call wc3mm_UtilUnpullAll(p)
    elseif act == 672 then
        call wc3mm_rs_DoSet(p)
    elseif act == 673 then
        call wc3mm_rs_DoUnset(p)
    elseif act == 674 then
        call wc3mm_rs_DoUnsetAll(p)
    elseif act == 631 then
        call wc3mm_UtilToggleTempCtrl(p)
    elseif act == 640 then
        call wc3mm_UtilKeyRight(p)
    elseif act == 641 then
        call wc3mm_UtilKeyLeft(p)
    elseif act == 642 then
        call wc3mm_UtilKeyUp(p)
    elseif act == 643 then
        call wc3mm_UtilKeyDown(p)
    elseif act == 650 then
        call wc3mm_UtilCreate(p, pid)
    elseif act == 651 then
        call udh_StartScan(p, "I", "CMCitem\\AllItems.txt")
    elseif act == 652 then
        // v8.32: -sunit mac dinh quet kieu World Editor (tranh het bo nho), xem udh_ScanUnits
        call udh_RunCommand(p, pid, "sunit", "")
    elseif act == 660 then
        call wc3mm_CamStep(pid, -200.0)
    elseif act == 661 then
        call wc3mm_CamStep(pid, 200.0)
    elseif act == 662 then
        call wc3mm_CamReset(pid)
    elseif act == 663 then
        call wc3mm_CamToggleLock(pid)
    elseif act == 664 then
        call wc3mm_FogToggle(pid)
    elseif act == 676 then
        call wc3mm_HvToggle(pid)
    elseif act == 677 or act == 678 then
        call wc3mm_HvStep(pid, act == 678)
    elseif act == 679 then
        // v8.36: Xay / nghien cuu / tao nhanh bat / tat cho nguoi bam
        call wc3mm_FastSet(pid, not wc3mm_fastOn[pid])
    elseif act == 680 then
        // v8.42: Khong gioi han food bat / tat cho nguoi bam
        call wc3mm_NfSet(pid, wc3mm_nfOff[pid])
    elseif act == 681 then
        // v8.50: Chon unit - xoay vong 12 -> 24 -> 36 -> 48 -> 12
        call wc3mm_SelSet(pid, wc3mm_SelNext(wc3mm_selLim[pid]))
    elseif act == 675 then
        // v8.33: Khong giam vang (No Upkeep) bat / tat cho nguoi bam
        call wc3mm_UpkSet(pid, wc3mm_upkOff[pid])
    elseif act == 665 then
        // v8.11: wc3uv nam SAU wc3mm trong blizzard.j -> goi qua ExecuteFunc (luong dong bo cua su kien bam); chi khi co module Kho Unit
        if wc3mm_uvReady then
            set wc3mm_uvReqPid = pid
            call ExecuteFunc("wc3uv_BtnToggleReq")
        endif
    elseif act == 685 then
        // v8.45: Kho chung (wc3kc nam SAU wc3mm) -> ExecuteFunc
        if wc3mm_kcReady then
            set wc3mm_kcReqPid = pid
            call ExecuteFunc("wc3kc_ToggleReq")
        endif
    elseif act == 666 then
        // v8.12: wc3bp nam SAU wc3mm trong blizzard.j -> goi qua ExecuteFunc (luong dong bo cua su kien bam)
        if wc3mm_bpReady then
            set wc3mm_bpReqPid = pid
            call ExecuteFunc("wc3bp_BtnToggleReq")
        endif
    elseif act >= 667 and act <= 671 then
        // v8.13: wc3qol nam SAU wc3mm trong blizzard.j -> goi qua ExecuteFunc (luong dong bo cua su kien bam)
        if wc3mm_qolReady then
            set wc3mm_qolReqPid = pid
            set wc3mm_qolReqAct = act
            call ExecuteFunc("wc3qol_UtilReq")
        endif
    else
        set p = null
        return false
    endif
    if wc3mm_open[pid] and wc3mm_tab[pid] == 4 then
        call wc3mm_UtilRender(pid)
    endif
    set p = null
    return true
endfunction

// v8.2: chat -nofog / -momap (khop chinh xac) -> bat / tat Mo Map cho nguoi go
function wc3mm_FogOnChat takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    call wc3mm_FogToggle(pid)
    if wc3mm_uiReady and wc3mm_open[pid] and wc3mm_tab[pid] == 4 then
        call wc3mm_UtilRender(pid)
    endif
endfunction

// v8.33: chat -noupkeep (bat / tat) | -noupkeep on | -noupkeep off
function wc3mm_UpkOnChat takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string s = StringCase(GetEventPlayerChatString(), false)
    if s == "-noupkeep" then
        call wc3mm_UpkSet(pid, wc3mm_upkOff[pid])
    elseif s == "-noupkeep on" then
        call wc3mm_UpkSet(pid, true)
    elseif s == "-noupkeep off" then
        call wc3mm_UpkSet(pid, false)
    elseif SubString(s, 0, 10) == "-noupkeep " then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "Dùng: -noupkeep (bật / tắt) | -noupkeep on | -noupkeep off")
    endif
    if wc3mm_uiReady and wc3mm_open[pid] and wc3mm_tab[pid] == 4 then
        call wc3mm_UtilRender(pid)
    endif
    set s = null
endfunction

function wc3mm_UpkInit takes nothing returns nothing
    local trigger t = CreateTrigger()
    local trigger c = CreateTrigger()
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set wc3mm_upkOff[i] = false
        if wc3mm_UpkHuman(i) then
            call TriggerRegisterPlayerStateEvent(t, Player(i), PLAYER_STATE_GOLD_UPKEEP_RATE, GREATER_THAN, 0.)
            call TriggerRegisterPlayerStateEvent(t, Player(i), PLAYER_STATE_LUMBER_UPKEEP_RATE, GREATER_THAN, 0.)
            call TriggerRegisterPlayerChatEvent(c, Player(i), "-noupkeep", false)
            call wc3mm_UpkApply(i)
        endif
        set i = i + 1
    endloop
    call TriggerAddAction(t, function wc3mm_UpkOnState)
    call TriggerAddAction(c, function wc3mm_UpkOnChat)
    call TimerStart(CreateTimer(), 1.00, false, function wc3mm_UpkReload)
    set t = null
    set c = null
endfunction

function wc3mm_HvSweep takes nothing returns nothing
    local integer pid = 0
    loop
        exitwhen pid >= bj_MAX_PLAYERS
        if wc3mm_hvOn[pid] and (wc3mm_hvAmt[pid] > 0 or wc3mm_hvSent[pid] > 0) then
            if wc3mm_HvApply(pid) and wc3mm_uiReady and wc3mm_open[pid] and wc3mm_tab[pid] == 4 then
                call wc3mm_UtilRender(pid)
            endif
        endif
        if wc3mm_fastOn[pid] then
            call wc3mm_FastApply(pid)
        endif
        set pid = pid + 1
    endloop
endfunction

function wc3mm_HvOnEnter takes nothing returns nothing
    local unit u = GetTriggerUnit()
    local integer pid = GetPlayerId(GetOwningPlayer(u))
    if pid >= 0 and pid < bj_MAX_PLAYERS and wc3mm_hvOn[pid] and wc3mm_hvAmt[pid] > 0 and wc3mm_HvWorker(u) then
        call UnitDropItemSlot(u, null, 7820000 + wc3mm_hvAmt[pid])
    endif
    set u = null
endfunction

// v8.36: chat -fast (bat / tat) | -fast on | -fast off
function wc3mm_FastOnChat takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string s = StringCase(GetEventPlayerChatString(), false)
    if s == "-fast" then
        call wc3mm_FastSet(pid, not wc3mm_fastOn[pid])
    elseif s == "-fast on" then
        call wc3mm_FastSet(pid, true)
    elseif s == "-fast off" then
        call wc3mm_FastSet(pid, false)
    endif
    if wc3mm_uiReady and wc3mm_open[pid] and wc3mm_tab[pid] == 4 then
        call wc3mm_UtilRender(pid)
    endif
    set s = null
endfunction

// v8.34 / v8.35 / v8.36: chat -harvest (bat / tat) | -harvest <1..1000> | -harvest on | -harvest off | -harvest 0
function wc3mm_HvOnChat takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string s = StringCase(GetEventPlayerChatString(), false)
    local string a
    if s == "-harvest" then
        call wc3mm_HvToggle(pid)
    elseif SubString(s, 0, 9) == "-harvest " then
        set a = SubString(s, 9, StringLength(s))
        if a == "off" or a == "0" then
            call wc3mm_HvSet(pid, 0)
        elseif a == "on" then
            call wc3mm_HvSet(pid, wc3mm_hvLast[pid])
        elseif S2I(a) > 0 then
            call wc3mm_HvSet(pid, S2I(a))
        else
            call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "Dùng: -harvest (bật / tắt) | -harvest <1..100> (số lần) | -harvest on | -harvest off")
        endif
    endif
    if wc3mm_uiReady and wc3mm_open[pid] and wc3mm_tab[pid] == 4 then
        call wc3mm_UtilRender(pid)
    endif
    set s = null
    set a = null
endfunction

function wc3mm_HvInit takes nothing returns nothing
    local trigger c = CreateTrigger()
    local trigger e = CreateTrigger()
    local trigger f = CreateTrigger()
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set wc3mm_hvOn[i] = wc3mm_UpkHuman(i)
        set wc3mm_hvAmt[i] = 0
        set wc3mm_hvLast[i] = 10
        set wc3mm_fastOn[i] = false
        set wc3mm_fastCnt[i] = 0
        set wc3mm_hvSent[i] = 0
        set wc3mm_hvCnt[i] = 0
        set wc3mm_hvTot[i] = 0
        if wc3mm_hvOn[i] then
            set wc3mm_hvAmt[i] = 10
            call TriggerRegisterPlayerChatEvent(c, Player(i), "-harvest", false)
            call TriggerRegisterPlayerChatEvent(f, Player(i), "-fast", false)
        endif
        set i = i + 1
    endloop
    call TriggerAddAction(c, function wc3mm_HvOnChat)
    call TriggerAddAction(f, function wc3mm_FastOnChat)
    call TriggerRegisterEnterRectSimple(e, bj_mapInitialPlayableArea)
    call TriggerAddAction(e, function wc3mm_HvOnEnter)
    set wc3mm_hvTimer = CreateTimer()
    call TimerStart(wc3mm_hvTimer, 1.00, true, function wc3mm_HvSweep)
    call wc3mm_HvSweep()
    set c = null
    set e = null
    set f = null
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
            exitwhen i > 4
            call BlzFrameSetVisible(wc3mm_tabBtn[i], i != tab)
            call BlzFrameSetVisible(wc3mm_tabOn[i], i == tab)
            set i = i + 1
        endloop
        call BlzFrameSetVisible(wc3mm_statBox, tab == 1)
        call BlzFrameSetVisible(wc3mm_listBox, tab == 2 or tab == 3)
        call BlzFrameSetVisible(wc3mm_utilBox, tab == 4)
        call BlzFrameSetText(wc3mm_statusTxt, wc3mm_status[pid])
    endif
    if tab == 1 then
        call wc3mm_RenderStats(pid)
    elseif tab == 4 then
        call wc3mm_UtilRender(pid)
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
    // v8.32: giu tong < wc3mm_STR_SAFE byte (chi so + 2 dong goi y toi da ~120 byte)
    set body = wc3mm_Fit(body, StringLength(st) + 4 + 120 + StringLength(wc3mm_OwnerName(pid)))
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
    if not wc3mm_uiReady then
        return
    endif
    loop
        exitwhen p >= bj_MAX_PLAYERS
        if wc3mm_open[p] then
            call wc3mm_RenderTitle(p)
            if wc3mm_tab[p] == 2 or wc3mm_tab[p] == 3 then
                call wc3mm_RenderList(p)
            elseif wc3mm_tab[p] == 4 then
                call wc3mm_UtilRender(p)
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

// Moi tick (wc3mm_SCAN_PERIOD) chi kiem tra wc3mm_SCAN_BUDGET ma -> <1 ms/khung hinh, khong giat.
// Pha: 0 tham do | 1 quet du 1296 ma | 2 tham do ky tu 4 chu thuong (xx0a..xx9z) | 3 quet not chu thuong
function wc3mm_ScanStep takes nothing returns nothing
    local integer budget = wc3mm_SCAN_BUDGET
    local integer j
    local integer pos
    local integer kind
    local integer r
    local integer raw
    local boolean hit = false
    local boolean nextJob
    loop
        exitwhen budget <= 0
        if wc3mm_blPos < wc3mm_blN then
            set kind = 1
            if wc3mm_blPos < wc3mm_blItemN then
                set kind = 0
            endif
            if wc3mm_TryObj(kind, wc3mm_blId[wc3mm_blPos], true) == 1 then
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
            set nextJob = false
            set pos = wc3mm_scPos
            set raw = -1
            if wc3mm_scPhase == 0 then
                if wc3mm_jFull[j] then
                    set wc3mm_scPhase = 1
                    set wc3mm_scPos = 0
                    set wc3mm_scFound = 0
                elseif pos >= wc3mm_prbN then
                    if wc3mm_scFound > 0 then
                        set wc3mm_scPhase = 1
                        set wc3mm_scPos = 0
                    else
                        set nextJob = true
                    endif
                else
                    set r = wc3mm_prb[pos]
                    set raw = wc3mm_jBase[j] + wc3mm_b36[r / 36] * 256 + wc3mm_b36[r - (r / 36) * 36]
                endif
            elseif wc3mm_scPhase == 1 then
                if pos >= 1296 then
                    if wc3mm_scFound > 0 then
                        set wc3mm_scPhase = 2
                        set wc3mm_scPos = 0
                        set wc3mm_scLow = 0
                    else
                        set nextJob = true
                    endif
                elseif wc3mm_jFull[j] or not wc3mm_isPrb[pos] then
                    set raw = wc3mm_jBase[j] + wc3mm_b36[pos / 36] * 256 + wc3mm_b36[pos - (pos / 36) * 36]
                else
                    set wc3mm_scPos = pos + 1
                endif
            elseif wc3mm_scPhase == 2 then
                if pos >= 260 then
                    if wc3mm_scLow > 0 then
                        set wc3mm_scPhase = 3
                    else
                        set nextJob = true
                    endif
                else
                    set raw = wc3mm_jBase[j] + wc3mm_b36[pos / 26] * 256 + 97 + pos - (pos / 26) * 26
                endif
            else
                if pos >= 936 then
                    set nextJob = true
                else
                    set raw = wc3mm_jBase[j] + wc3mm_b36[pos / 26] * 256 + 97 + pos - (pos / 26) * 26
                endif
            endif
            if nextJob then
                set wc3mm_scJob = j + 1
                set wc3mm_scPos = 0
                set wc3mm_scPhase = 0
                set wc3mm_scFound = 0
                set wc3mm_scLow = 0
            elseif raw >= 0 then
                set r = wc3mm_TryObj(wc3mm_jKind[j], raw, false)
                if r > 0 then
                    if wc3mm_scPhase >= 2 then
                        set wc3mm_scLow = wc3mm_scLow + 1
                    else
                        set wc3mm_scFound = wc3mm_scFound + 1
                    endif
                    if r == 1 then
                        set hit = true
                    endif
                endif
                set wc3mm_scPos = wc3mm_scPos + 1
            endif
        endif
        set budget = budget - 1
    endloop
    if hit then
        set wc3mm_fKey = "#"
    endif
    set wc3mm_scTick = wc3mm_scTick + 1
    if wc3mm_scTick - (wc3mm_scTick / 25) * 25 == 0 then
        call wc3mm_ScanRefresh()
    endif
endfunction

function wc3mm_StartScan takes nothing returns nothing
    if wc3mm_scStarted or wc3mm_scDone then
        return
    endif
    set wc3mm_scStarted = true
    set wc3mm_scTmr = CreateTimer()
    call TimerStart(wc3mm_scTmr, wc3mm_SCAN_PERIOD, true, function wc3mm_ScanStep)
endfunction

function wc3mm_ScanDelayed takes nothing returns nothing
    call DestroyTimer(GetExpiredTimer())
    call wc3mm_StartScan()
endfunction

// <<WC3MM_GENERATED_BEGIN>>
// Rawcode goc WC3: 282 item + 695 unit (da bo building) - quet truoc, hien sau muc custom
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
    set wc3mm_blId[372] = 'earc'
    set wc3mm_blId[373] = 'ebal'
    set wc3mm_blId[374] = 'ebsh'
    set wc3mm_blId[375] = 'echm'
    set wc3mm_blId[376] = 'edcm'
    set wc3mm_blId[377] = 'eden'
    set wc3mm_blId[378] = 'edes'
    set wc3mm_blId[379] = 'edoc'
    set wc3mm_blId[380] = 'edot'
    set wc3mm_blId[381] = 'edry'
    set wc3mm_blId[382] = 'edtm'
    set wc3mm_blId[383] = 'efdr'
    set wc3mm_blId[384] = 'efon'
    set wc3mm_blId[385] = 'ehip'
    set wc3mm_blId[386] = 'ehpr'
    set wc3mm_blId[387] = 'eilw'
    set wc3mm_blId[388] = 'emtg'
    set wc3mm_blId[389] = 'enec'
    set wc3mm_blId[390] = 'ensh'
    set wc3mm_blId[391] = 'esen'
    set wc3mm_blId[392] = 'eshd'
    set wc3mm_blId[393] = 'eshy'
    set wc3mm_blId[394] = 'espv'
    set wc3mm_blId[395] = 'etrs'
    set wc3mm_blId[396] = 'even'
    set wc3mm_blId[397] = 'ewsp'
    set wc3mm_blId[398] = 'haro'
    set wc3mm_blId[399] = 'hatw'
    set wc3mm_blId[400] = 'hbew'
    set wc3mm_blId[401] = 'hbot'
    set wc3mm_blId[402] = 'hbsh'
    set wc3mm_blId[403] = 'hcth'
    set wc3mm_blId[404] = 'hdes'
    set wc3mm_blId[405] = 'hdhw'
    set wc3mm_blId[406] = 'hfoo'
    set wc3mm_blId[407] = 'hgry'
    set wc3mm_blId[408] = 'hgyr'
    set wc3mm_blId[409] = 'hhdl'
    set wc3mm_blId[410] = 'hhes'
    set wc3mm_blId[411] = 'hkni'
    set wc3mm_blId[412] = 'hmil'
    set wc3mm_blId[413] = 'hmpr'
    set wc3mm_blId[414] = 'hmtm'
    set wc3mm_blId[415] = 'hmtt'
    set wc3mm_blId[416] = 'hpea'
    set wc3mm_blId[417] = 'hphx'
    set wc3mm_blId[418] = 'hprt'
    set wc3mm_blId[419] = 'hpxe'
    set wc3mm_blId[420] = 'hrdh'
    set wc3mm_blId[421] = 'hrif'
    set wc3mm_blId[422] = 'hrtt'
    set wc3mm_blId[423] = 'hshy'
    set wc3mm_blId[424] = 'hsor'
    set wc3mm_blId[425] = 'hspt'
    set wc3mm_blId[426] = 'hvlt'
    set wc3mm_blId[427] = 'hwat'
    set wc3mm_blId[428] = 'hwt2'
    set wc3mm_blId[429] = 'hwt3'
    set wc3mm_blId[430] = 'nadk'
    set wc3mm_blId[431] = 'nadr'
    set wc3mm_blId[432] = 'nadw'
    set wc3mm_blId[433] = 'nahy'
    set wc3mm_blId[434] = 'nalb'
    set wc3mm_blId[435] = 'nanb'
    set wc3mm_blId[436] = 'nanc'
    set wc3mm_blId[437] = 'nane'
    set wc3mm_blId[438] = 'nanm'
    set wc3mm_blId[439] = 'nano'
    set wc3mm_blId[440] = 'nanw'
    set wc3mm_blId[441] = 'narg'
    set wc3mm_blId[442] = 'nass'
    set wc3mm_blId[443] = 'nba2'
    set wc3mm_blId[444] = 'nbal'
    set wc3mm_blId[445] = 'nban'
    set wc3mm_blId[446] = 'nbda'
    set wc3mm_blId[447] = 'nbdk'
    set wc3mm_blId[448] = 'nbdm'
    set wc3mm_blId[449] = 'nbdo'
    set wc3mm_blId[450] = 'nbdr'
    set wc3mm_blId[451] = 'nbds'
    set wc3mm_blId[452] = 'nbdw'
    set wc3mm_blId[453] = 'nbee'
    set wc3mm_blId[454] = 'nbel'
    set wc3mm_blId[455] = 'nbld'
    set wc3mm_blId[456] = 'nbnb'
    set wc3mm_blId[457] = 'nbot'
    set wc3mm_blId[458] = 'nbrg'
    set wc3mm_blId[459] = 'nbse'
    set wc3mm_blId[460] = 'nbsp'
    set wc3mm_blId[461] = 'nbsw'
    set wc3mm_blId[462] = 'nbt1'
    set wc3mm_blId[463] = 'nbt2'
    set wc3mm_blId[464] = 'nbwm'
    set wc3mm_blId[465] = 'nbzd'
    set wc3mm_blId[466] = 'nbzk'
    set wc3mm_blId[467] = 'nbzw'
    set wc3mm_blId[468] = 'ncat'
    set wc3mm_blId[469] = 'ncea'
    set wc3mm_blId[470] = 'ncen'
    set wc3mm_blId[471] = 'ncer'
    set wc3mm_blId[472] = 'ncfs'
    set wc3mm_blId[473] = 'ncg1'
    set wc3mm_blId[474] = 'ncg2'
    set wc3mm_blId[475] = 'ncg3'
    set wc3mm_blId[476] = 'ncgb'
    set wc3mm_blId[477] = 'nchg'
    set wc3mm_blId[478] = 'nchp'
    set wc3mm_blId[479] = 'nchr'
    set wc3mm_blId[480] = 'nchw'
    set wc3mm_blId[481] = 'ncim'
    set wc3mm_blId[482] = 'nckb'
    set wc3mm_blId[483] = 'ncks'
    set wc3mm_blId[484] = 'ncnk'
    set wc3mm_blId[485] = 'ncpn'
    set wc3mm_blId[486] = 'ncrb'
    set wc3mm_blId[487] = 'ndch'
    set wc3mm_blId[488] = 'nder'
    set wc3mm_blId[489] = 'ndh0'
    set wc3mm_blId[490] = 'ndh1'
    set wc3mm_blId[491] = 'ndh2'
    set wc3mm_blId[492] = 'ndh3'
    set wc3mm_blId[493] = 'ndh4'
    set wc3mm_blId[494] = 'ndke'
    set wc3mm_blId[495] = 'ndkw'
    set wc3mm_blId[496] = 'ndmu'
    set wc3mm_blId[497] = 'ndog'
    set wc3mm_blId[498] = 'ndqn'
    set wc3mm_blId[499] = 'ndqp'
    set wc3mm_blId[500] = 'ndqs'
    set wc3mm_blId[501] = 'ndqt'
    set wc3mm_blId[502] = 'ndqv'
    set wc3mm_blId[503] = 'ndr1'
    set wc3mm_blId[504] = 'ndr2'
    set wc3mm_blId[505] = 'ndr3'
    set wc3mm_blId[506] = 'ndrd'
    set wc3mm_blId[507] = 'ndrf'
    set wc3mm_blId[508] = 'ndrh'
    set wc3mm_blId[509] = 'ndrj'
    set wc3mm_blId[510] = 'ndrl'
    set wc3mm_blId[511] = 'ndrm'
    set wc3mm_blId[512] = 'ndrn'
    set wc3mm_blId[513] = 'ndro'
    set wc3mm_blId[514] = 'ndrp'
    set wc3mm_blId[515] = 'ndrs'
    set wc3mm_blId[516] = 'ndrt'
    set wc3mm_blId[517] = 'ndrv'
    set wc3mm_blId[518] = 'ndrw'
    set wc3mm_blId[519] = 'ndsa'
    set wc3mm_blId[520] = 'ndt1'
    set wc3mm_blId[521] = 'ndt2'
    set wc3mm_blId[522] = 'ndtb'
    set wc3mm_blId[523] = 'ndth'
    set wc3mm_blId[524] = 'ndtp'
    set wc3mm_blId[525] = 'ndtr'
    set wc3mm_blId[526] = 'ndtt'
    set wc3mm_blId[527] = 'ndtw'
    set wc3mm_blId[528] = 'ndwm'
    set wc3mm_blId[529] = 'nech'
    set wc3mm_blId[530] = 'necr'
    set wc3mm_blId[531] = 'negz'
    set wc3mm_blId[532] = 'nehy'
    set wc3mm_blId[533] = 'nelb'
    set wc3mm_blId[534] = 'nele'
    set wc3mm_blId[535] = 'nemi'
    set wc3mm_blId[536] = 'nenc'
    set wc3mm_blId[537] = 'nenf'
    set wc3mm_blId[538] = 'nenp'
    set wc3mm_blId[539] = 'nepl'
    set wc3mm_blId[540] = 'nerd'
    set wc3mm_blId[541] = 'ners'
    set wc3mm_blId[542] = 'nerw'
    set wc3mm_blId[543] = 'net1'
    set wc3mm_blId[544] = 'net2'
    set wc3mm_blId[545] = 'nfa1'
    set wc3mm_blId[546] = 'nfa2'
    set wc3mm_blId[547] = 'nfac'
    set wc3mm_blId[548] = 'nfbr'
    set wc3mm_blId[549] = 'nfel'
    set wc3mm_blId[550] = 'nfgb'
    set wc3mm_blId[551] = 'nfgl'
    set wc3mm_blId[552] = 'nfgo'
    set wc3mm_blId[553] = 'nfgt'
    set wc3mm_blId[554] = 'nfgu'
    set wc3mm_blId[555] = 'nfnp'
    set wc3mm_blId[556] = 'nfod'
    set wc3mm_blId[557] = 'nfor'
    set wc3mm_blId[558] = 'nfot'
    set wc3mm_blId[559] = 'nfov'
    set wc3mm_blId[560] = 'nfpc'
    set wc3mm_blId[561] = 'nfpe'
    set wc3mm_blId[562] = 'nfpl'
    set wc3mm_blId[563] = 'nfps'
    set wc3mm_blId[564] = 'nfpt'
    set wc3mm_blId[565] = 'nfpu'
    set wc3mm_blId[566] = 'nfra'
    set wc3mm_blId[567] = 'nfrb'
    set wc3mm_blId[568] = 'nfre'
    set wc3mm_blId[569] = 'nfrg'
    set wc3mm_blId[570] = 'nfrl'
    set wc3mm_blId[571] = 'nfro'
    set wc3mm_blId[572] = 'nfrp'
    set wc3mm_blId[573] = 'nfrs'
    set wc3mm_blId[574] = 'nfrt'
    set wc3mm_blId[575] = 'nfsh'
    set wc3mm_blId[576] = 'nfsp'
    set wc3mm_blId[577] = 'nft1'
    set wc3mm_blId[578] = 'nft2'
    set wc3mm_blId[579] = 'nftb'
    set wc3mm_blId[580] = 'nftk'
    set wc3mm_blId[581] = 'nftr'
    set wc3mm_blId[582] = 'nftt'
    set wc3mm_blId[583] = 'nfv0'
    set wc3mm_blId[584] = 'nfv1'
    set wc3mm_blId[585] = 'nfv2'
    set wc3mm_blId[586] = 'nfv3'
    set wc3mm_blId[587] = 'nfv4'
    set wc3mm_blId[588] = 'ngbl'
    set wc3mm_blId[589] = 'ngdk'
    set wc3mm_blId[590] = 'nggr'
    set wc3mm_blId[591] = 'ngh1'
    set wc3mm_blId[592] = 'ngh2'
    set wc3mm_blId[593] = 'ngir'
    set wc3mm_blId[594] = 'nglm'
    set wc3mm_blId[595] = 'ngna'
    set wc3mm_blId[596] = 'ngnb'
    set wc3mm_blId[597] = 'ngno'
    set wc3mm_blId[598] = 'ngns'
    set wc3mm_blId[599] = 'ngnv'
endfunction

function wc3mm_BL2 takes nothing returns nothing
    set wc3mm_blId[600] = 'ngnw'
    set wc3mm_blId[601] = 'ngrd'
    set wc3mm_blId[602] = 'ngrk'
    set wc3mm_blId[603] = 'ngrw'
    set wc3mm_blId[604] = 'ngsp'
    set wc3mm_blId[605] = 'ngst'
    set wc3mm_blId[606] = 'ngz1'
    set wc3mm_blId[607] = 'ngz2'
    set wc3mm_blId[608] = 'ngz3'
    set wc3mm_blId[609] = 'ngz4'
    set wc3mm_blId[610] = 'ngza'
    set wc3mm_blId[611] = 'ngzc'
    set wc3mm_blId[612] = 'ngzd'
    set wc3mm_blId[613] = 'nhar'
    set wc3mm_blId[614] = 'nhdc'
    set wc3mm_blId[615] = 'nhea'
    set wc3mm_blId[616] = 'nhef'
    set wc3mm_blId[617] = 'nhem'
    set wc3mm_blId[618] = 'nhew'
    set wc3mm_blId[619] = 'nhfp'
    set wc3mm_blId[620] = 'nhhr'
    set wc3mm_blId[621] = 'nhmc'
    set wc3mm_blId[622] = 'nhrh'
    set wc3mm_blId[623] = 'nhrq'
    set wc3mm_blId[624] = 'nhrr'
    set wc3mm_blId[625] = 'nhrw'
    set wc3mm_blId[626] = 'nhyc'
    set wc3mm_blId[627] = 'nhyd'
    set wc3mm_blId[628] = 'nhyh'
    set wc3mm_blId[629] = 'nhym'
    set wc3mm_blId[630] = 'nico'
    set wc3mm_blId[631] = 'nina'
    set wc3mm_blId[632] = 'ninc'
    set wc3mm_blId[633] = 'ninf'
    set wc3mm_blId[634] = 'ninm'
    set wc3mm_blId[635] = 'nitb'
    set wc3mm_blId[636] = 'nith'
    set wc3mm_blId[637] = 'nitp'
    set wc3mm_blId[638] = 'nitr'
    set wc3mm_blId[639] = 'nits'
    set wc3mm_blId[640] = 'nitt'
    set wc3mm_blId[641] = 'nitw'
    set wc3mm_blId[642] = 'njg1'
    set wc3mm_blId[643] = 'njga'
    set wc3mm_blId[644] = 'njgb'
    set wc3mm_blId[645] = 'njks'
    set wc3mm_blId[646] = 'nkob'
    set wc3mm_blId[647] = 'nkog'
    set wc3mm_blId[648] = 'nkol'
    set wc3mm_blId[649] = 'nkot'
    set wc3mm_blId[650] = 'nlds'
    set wc3mm_blId[651] = 'nlkl'
    set wc3mm_blId[652] = 'nlpd'
    set wc3mm_blId[653] = 'nlpr'
    set wc3mm_blId[654] = 'nlps'
    set wc3mm_blId[655] = 'nlrv'
    set wc3mm_blId[656] = 'nlsn'
    set wc3mm_blId[657] = 'nltc'
    set wc3mm_blId[658] = 'nltl'
    set wc3mm_blId[659] = 'nlur'
    set wc3mm_blId[660] = 'nlv1'
    set wc3mm_blId[661] = 'nlv2'
    set wc3mm_blId[662] = 'nlv3'
    set wc3mm_blId[663] = 'nmam'
    set wc3mm_blId[664] = 'nmbg'
    set wc3mm_blId[665] = 'nmcf'
    set wc3mm_blId[666] = 'nmdm'
    set wc3mm_blId[667] = 'nmdr'
    set wc3mm_blId[668] = 'nmed'
    set wc3mm_blId[669] = 'nmfs'
    set wc3mm_blId[670] = 'nmg0'
    set wc3mm_blId[671] = 'nmg1'
    set wc3mm_blId[672] = 'nmgd'
    set wc3mm_blId[673] = 'nmgr'
    set wc3mm_blId[674] = 'nmgw'
    set wc3mm_blId[675] = 'nmit'
    set wc3mm_blId[676] = 'nmmu'
    set wc3mm_blId[677] = 'nmpe'
    set wc3mm_blId[678] = 'nmpg'
    set wc3mm_blId[679] = 'nmrc'
    set wc3mm_blId[680] = 'nmrd'
    set wc3mm_blId[681] = 'nmre'
    set wc3mm_blId[682] = 'nmrf'
    set wc3mm_blId[683] = 'nmrk'
    set wc3mm_blId[684] = 'nmrl'
    set wc3mm_blId[685] = 'nmrm'
    set wc3mm_blId[686] = 'nmrr'
    set wc3mm_blId[687] = 'nmrv'
    set wc3mm_blId[688] = 'nmsc'
    set wc3mm_blId[689] = 'nmsh'
    set wc3mm_blId[690] = 'nmsn'
    set wc3mm_blId[691] = 'nmtw'
    set wc3mm_blId[692] = 'nmyr'
    set wc3mm_blId[693] = 'nmys'
    set wc3mm_blId[694] = 'nnad'
    set wc3mm_blId[695] = 'nndk'
    set wc3mm_blId[696] = 'nndr'
    set wc3mm_blId[697] = 'nnfm'
    set wc3mm_blId[698] = 'nnht'
    set wc3mm_blId[699] = 'nnmg'
    set wc3mm_blId[700] = 'nnom'
    set wc3mm_blId[701] = 'nnrg'
    set wc3mm_blId[702] = 'nnrs'
    set wc3mm_blId[703] = 'nnsa'
    set wc3mm_blId[704] = 'nnsg'
    set wc3mm_blId[705] = 'nnsu'
    set wc3mm_blId[706] = 'nnsw'
    set wc3mm_blId[707] = 'nntg'
    set wc3mm_blId[708] = 'nntt'
    set wc3mm_blId[709] = 'nnwa'
    set wc3mm_blId[710] = 'nnwl'
    set wc3mm_blId[711] = 'nnwq'
    set wc3mm_blId[712] = 'nnwr'
    set wc3mm_blId[713] = 'nnws'
    set wc3mm_blId[714] = 'nobs'
    set wc3mm_blId[715] = 'noga'
    set wc3mm_blId[716] = 'nogl'
    set wc3mm_blId[717] = 'nogm'
    set wc3mm_blId[718] = 'nogn'
    set wc3mm_blId[719] = 'nogo'
    set wc3mm_blId[720] = 'nogr'
    set wc3mm_blId[721] = 'nomg'
    set wc3mm_blId[722] = 'now2'
    set wc3mm_blId[723] = 'now3'
    set wc3mm_blId[724] = 'nowb'
    set wc3mm_blId[725] = 'nowe'
    set wc3mm_blId[726] = 'nowk'
    set wc3mm_blId[727] = 'nowl'
    set wc3mm_blId[728] = 'npfl'
    set wc3mm_blId[729] = 'npfm'
    set wc3mm_blId[730] = 'npgr'
    set wc3mm_blId[731] = 'npig'
    set wc3mm_blId[732] = 'nplb'
    set wc3mm_blId[733] = 'nplg'
    set wc3mm_blId[734] = 'npn1'
    set wc3mm_blId[735] = 'npn2'
    set wc3mm_blId[736] = 'npn3'
    set wc3mm_blId[737] = 'npn4'
    set wc3mm_blId[738] = 'npn5'
    set wc3mm_blId[739] = 'npn6'
    set wc3mm_blId[740] = 'npng'
    set wc3mm_blId[741] = 'npnw'
    set wc3mm_blId[742] = 'nqb1'
    set wc3mm_blId[743] = 'nqb2'
    set wc3mm_blId[744] = 'nqb3'
    set wc3mm_blId[745] = 'nqb4'
    set wc3mm_blId[746] = 'nqbh'
    set wc3mm_blId[747] = 'nrac'
    set wc3mm_blId[748] = 'nrat'
    set wc3mm_blId[749] = 'nrdk'
    set wc3mm_blId[750] = 'nrdr'
    set wc3mm_blId[751] = 'nrel'
    set wc3mm_blId[752] = 'nrog'
    set wc3mm_blId[753] = 'nrvd'
    set wc3mm_blId[754] = 'nrvf'
    set wc3mm_blId[755] = 'nrvi'
    set wc3mm_blId[756] = 'nrvl'
    set wc3mm_blId[757] = 'nrvs'
    set wc3mm_blId[758] = 'nrwm'
    set wc3mm_blId[759] = 'nrzb'
    set wc3mm_blId[760] = 'nrzg'
    set wc3mm_blId[761] = 'nrzm'
    set wc3mm_blId[762] = 'nrzs'
    set wc3mm_blId[763] = 'nrzt'
    set wc3mm_blId[764] = 'nsat'
    set wc3mm_blId[765] = 'nsbm'
    set wc3mm_blId[766] = 'nsbs'
    set wc3mm_blId[767] = 'nsc2'
    set wc3mm_blId[768] = 'nsc3'
    set wc3mm_blId[769] = 'nsca'
    set wc3mm_blId[770] = 'nscb'
    set wc3mm_blId[771] = 'nsce'
    set wc3mm_blId[772] = 'nsea'
    set wc3mm_blId[773] = 'nsel'
    set wc3mm_blId[774] = 'nser'
    set wc3mm_blId[775] = 'nsgb'
    set wc3mm_blId[776] = 'nsgg'
    set wc3mm_blId[777] = 'nsgh'
    set wc3mm_blId[778] = 'nsgn'
    set wc3mm_blId[779] = 'nsgt'
    set wc3mm_blId[780] = 'nsha'
    set wc3mm_blId[781] = 'nshe'
    set wc3mm_blId[782] = 'nshf'
    set wc3mm_blId[783] = 'nshp'
    set wc3mm_blId[784] = 'nshw'
    set wc3mm_blId[785] = 'nska'
    set wc3mm_blId[786] = 'nske'
    set wc3mm_blId[787] = 'nskf'
    set wc3mm_blId[788] = 'nskg'
    set wc3mm_blId[789] = 'nskk'
    set wc3mm_blId[790] = 'nskm'
    set wc3mm_blId[791] = 'nsko'
    set wc3mm_blId[792] = 'nslf'
    set wc3mm_blId[793] = 'nslh'
    set wc3mm_blId[794] = 'nsll'
    set wc3mm_blId[795] = 'nslm'
    set wc3mm_blId[796] = 'nsln'
    set wc3mm_blId[797] = 'nslr'
    set wc3mm_blId[798] = 'nslv'
    set wc3mm_blId[799] = 'nsno'
    set wc3mm_blId[800] = 'nsnp'
    set wc3mm_blId[801] = 'nsns'
    set wc3mm_blId[802] = 'nsoc'
    set wc3mm_blId[803] = 'nsog'
    set wc3mm_blId[804] = 'nspb'
    set wc3mm_blId[805] = 'nspc'
    set wc3mm_blId[806] = 'nspd'
    set wc3mm_blId[807] = 'nspg'
    set wc3mm_blId[808] = 'nspp'
    set wc3mm_blId[809] = 'nspr'
    set wc3mm_blId[810] = 'nsqa'
    set wc3mm_blId[811] = 'nsqe'
    set wc3mm_blId[812] = 'nsqo'
    set wc3mm_blId[813] = 'nsqt'
    set wc3mm_blId[814] = 'nsra'
    set wc3mm_blId[815] = 'nsrh'
    set wc3mm_blId[816] = 'nsrn'
    set wc3mm_blId[817] = 'nsrv'
    set wc3mm_blId[818] = 'nsrw'
    set wc3mm_blId[819] = 'nssn'
    set wc3mm_blId[820] = 'nssp'
    set wc3mm_blId[821] = 'nsth'
    set wc3mm_blId[822] = 'nstl'
    set wc3mm_blId[823] = 'nsts'
    set wc3mm_blId[824] = 'nstw'
    set wc3mm_blId[825] = 'nsty'
    set wc3mm_blId[826] = 'nsw1'
    set wc3mm_blId[827] = 'nsw2'
    set wc3mm_blId[828] = 'nsw3'
    set wc3mm_blId[829] = 'ntav'
    set wc3mm_blId[830] = 'nthl'
    set wc3mm_blId[831] = 'nthr'
    set wc3mm_blId[832] = 'ntka'
    set wc3mm_blId[833] = 'ntkc'
    set wc3mm_blId[834] = 'ntkf'
    set wc3mm_blId[835] = 'ntkh'
    set wc3mm_blId[836] = 'ntks'
    set wc3mm_blId[837] = 'ntkt'
    set wc3mm_blId[838] = 'ntkw'
    set wc3mm_blId[839] = 'ntor'
    set wc3mm_blId[840] = 'ntrd'
    set wc3mm_blId[841] = 'ntrg'
    set wc3mm_blId[842] = 'ntrh'
    set wc3mm_blId[843] = 'ntrs'
    set wc3mm_blId[844] = 'ntrt'
    set wc3mm_blId[845] = 'ntrv'
    set wc3mm_blId[846] = 'ntt1'
    set wc3mm_blId[847] = 'ntws'
    set wc3mm_blId[848] = 'ntx2'
    set wc3mm_blId[849] = 'nubk'
    set wc3mm_blId[850] = 'nubr'
    set wc3mm_blId[851] = 'nubw'
    set wc3mm_blId[852] = 'nvde'
    set wc3mm_blId[853] = 'nvdg'
    set wc3mm_blId[854] = 'nvdl'
    set wc3mm_blId[855] = 'nvdw'
    set wc3mm_blId[856] = 'nvil'
    set wc3mm_blId[857] = 'nvk2'
    set wc3mm_blId[858] = 'nvl2'
    set wc3mm_blId[859] = 'nvlk'
    set wc3mm_blId[860] = 'nvlw'
    set wc3mm_blId[861] = 'nvr0'
    set wc3mm_blId[862] = 'nvr1'
    set wc3mm_blId[863] = 'nvr2'
    set wc3mm_blId[864] = 'nvul'
    set wc3mm_blId[865] = 'nw2w'
    set wc3mm_blId[866] = 'nwad'
    set wc3mm_blId[867] = 'nwat'
    set wc3mm_blId[868] = 'nwe1'
    set wc3mm_blId[869] = 'nwe2'
    set wc3mm_blId[870] = 'nwe3'
    set wc3mm_blId[871] = 'nwen'
    set wc3mm_blId[872] = 'nwgs'
    set wc3mm_blId[873] = 'nwiz'
    set wc3mm_blId[874] = 'nwld'
    set wc3mm_blId[875] = 'nwlg'
    set wc3mm_blId[876] = 'nwlt'
    set wc3mm_blId[877] = 'nwna'
    set wc3mm_blId[878] = 'nwnr'
    set wc3mm_blId[879] = 'nwns'
    set wc3mm_blId[880] = 'nwrg'
    set wc3mm_blId[881] = 'nws1'
    set wc3mm_blId[882] = 'nws2'
    set wc3mm_blId[883] = 'nwwd'
    set wc3mm_blId[884] = 'nwwf'
    set wc3mm_blId[885] = 'nwwg'
    set wc3mm_blId[886] = 'nwzd'
    set wc3mm_blId[887] = 'nwzg'
    set wc3mm_blId[888] = 'nwzr'
    set wc3mm_blId[889] = 'nzep'
    set wc3mm_blId[890] = 'nzin'
    set wc3mm_blId[891] = 'nzlc'
    set wc3mm_blId[892] = 'nzom'
    set wc3mm_blId[893] = 'oang'
    set wc3mm_blId[894] = 'obot'
    set wc3mm_blId[895] = 'ocat'
    set wc3mm_blId[896] = 'odes'
    set wc3mm_blId[897] = 'odkt'
    set wc3mm_blId[898] = 'odoc'
    set wc3mm_blId[899] = 'oeye'
endfunction

function wc3mm_BL3 takes nothing returns nothing
    set wc3mm_blId[900] = 'ogrk'
    set wc3mm_blId[901] = 'ogru'
    set wc3mm_blId[902] = 'ohun'
    set wc3mm_blId[903] = 'ohwd'
    set wc3mm_blId[904] = 'ojgn'
    set wc3mm_blId[905] = 'okod'
    set wc3mm_blId[906] = 'omtg'
    set wc3mm_blId[907] = 'onzg'
    set wc3mm_blId[908] = 'oosc'
    set wc3mm_blId[909] = 'opeo'
    set wc3mm_blId[910] = 'orai'
    set wc3mm_blId[911] = 'orbr'
    set wc3mm_blId[912] = 'oshm'
    set wc3mm_blId[913] = 'oshy'
    set wc3mm_blId[914] = 'osld'
    set wc3mm_blId[915] = 'osp1'
    set wc3mm_blId[916] = 'osp2'
    set wc3mm_blId[917] = 'osp3'
    set wc3mm_blId[918] = 'osp4'
    set wc3mm_blId[919] = 'ospm'
    set wc3mm_blId[920] = 'ospw'
    set wc3mm_blId[921] = 'osw1'
    set wc3mm_blId[922] = 'osw2'
    set wc3mm_blId[923] = 'osw3'
    set wc3mm_blId[924] = 'oswy'
    set wc3mm_blId[925] = 'otau'
    set wc3mm_blId[926] = 'otbk'
    set wc3mm_blId[927] = 'otbr'
    set wc3mm_blId[928] = 'otot'
    set wc3mm_blId[929] = 'ovlj'
    set wc3mm_blId[930] = 'ovln'
    set wc3mm_blId[931] = 'owar'
    set wc3mm_blId[932] = 'ownr'
    set wc3mm_blId[933] = 'owyv'
    set wc3mm_blId[934] = 'uabc'
    set wc3mm_blId[935] = 'uabo'
    set wc3mm_blId[936] = 'uaco'
    set wc3mm_blId[937] = 'uarb'
    set wc3mm_blId[938] = 'uban'
    set wc3mm_blId[939] = 'ubdd'
    set wc3mm_blId[940] = 'ubdr'
    set wc3mm_blId[941] = 'ubot'
    set wc3mm_blId[942] = 'ubsp'
    set wc3mm_blId[943] = 'ucrm'
    set wc3mm_blId[944] = 'ucry'
    set wc3mm_blId[945] = 'ucs1'
    set wc3mm_blId[946] = 'ucs2'
    set wc3mm_blId[947] = 'ucs3'
    set wc3mm_blId[948] = 'ucsB'
    set wc3mm_blId[949] = 'ucsC'
    set wc3mm_blId[950] = 'udes'
    set wc3mm_blId[951] = 'ufro'
    set wc3mm_blId[952] = 'ugar'
    set wc3mm_blId[953] = 'ugho'
    set wc3mm_blId[954] = 'ugrm'
    set wc3mm_blId[955] = 'uktg'
    set wc3mm_blId[956] = 'uktn'
    set wc3mm_blId[957] = 'uloc'
    set wc3mm_blId[958] = 'umtw'
    set wc3mm_blId[959] = 'unec'
    set wc3mm_blId[960] = 'uobs'
    set wc3mm_blId[961] = 'uplg'
    set wc3mm_blId[962] = 'ushd'
    set wc3mm_blId[963] = 'ushp'
    set wc3mm_blId[964] = 'uske'
    set wc3mm_blId[965] = 'uskm'
    set wc3mm_blId[966] = 'uswb'
    set wc3mm_blId[967] = 'utom'
    set wc3mm_blId[968] = 'uubs'
    set wc3mm_blId[969] = 'uzg2'
    set wc3mm_blId[970] = 'zcso'
    set wc3mm_blId[971] = 'zhyd'
    set wc3mm_blId[972] = 'zjug'
    set wc3mm_blId[973] = 'zmar'
    set wc3mm_blId[974] = 'zshv'
    set wc3mm_blId[975] = 'zsmc'
    set wc3mm_blId[976] = 'zzrg'
endfunction

function wc3mm_InitCatalog takes nothing returns nothing
    local integer i = 0
    call wc3mm_BL0()
    call wc3mm_BL1()
    call wc3mm_BL2()
    call wc3mm_BL3()
    set wc3mm_blItemN = 282
    set wc3mm_blN = 977
    loop
        exitwhen i >= 36
        if i < 10 then
            set wc3mm_b36[i] = 48 + i
        else
            set wc3mm_b36[i] = 55 + i
        endif
        set i = i + 1
    endloop
    set wc3mm_prb[0] = 0
    set wc3mm_isPrb[0] = true
    set wc3mm_prb[1] = 1
    set wc3mm_isPrb[1] = true
    set wc3mm_prb[2] = 2
    set wc3mm_isPrb[2] = true
    set wc3mm_prb[3] = 3
    set wc3mm_isPrb[3] = true
    set wc3mm_prb[4] = 4
    set wc3mm_isPrb[4] = true
    set wc3mm_prb[5] = 5
    set wc3mm_isPrb[5] = true
    set wc3mm_prb[6] = 6
    set wc3mm_isPrb[6] = true
    set wc3mm_prb[7] = 7
    set wc3mm_isPrb[7] = true
    set wc3mm_prb[8] = 8
    set wc3mm_isPrb[8] = true
    set wc3mm_prb[9] = 9
    set wc3mm_isPrb[9] = true
    set wc3mm_prb[10] = 10
    set wc3mm_isPrb[10] = true
    set wc3mm_prb[11] = 11
    set wc3mm_isPrb[11] = true
    set wc3mm_prb[12] = 12
    set wc3mm_isPrb[12] = true
    set wc3mm_prb[13] = 13
    set wc3mm_isPrb[13] = true
    set wc3mm_prb[14] = 14
    set wc3mm_isPrb[14] = true
    set wc3mm_prb[15] = 15
    set wc3mm_isPrb[15] = true
    set wc3mm_prb[16] = 16
    set wc3mm_isPrb[16] = true
    set wc3mm_prb[17] = 17
    set wc3mm_isPrb[17] = true
    set wc3mm_prb[18] = 18
    set wc3mm_isPrb[18] = true
    set wc3mm_prb[19] = 19
    set wc3mm_isPrb[19] = true
    set wc3mm_prb[20] = 20
    set wc3mm_isPrb[20] = true
    set wc3mm_prb[21] = 21
    set wc3mm_isPrb[21] = true
    set wc3mm_prb[22] = 22
    set wc3mm_isPrb[22] = true
    set wc3mm_prb[23] = 23
    set wc3mm_isPrb[23] = true
    set wc3mm_prb[24] = 24
    set wc3mm_isPrb[24] = true
    set wc3mm_prb[25] = 25
    set wc3mm_isPrb[25] = true
    set wc3mm_prb[26] = 26
    set wc3mm_isPrb[26] = true
    set wc3mm_prb[27] = 27
    set wc3mm_isPrb[27] = true
    set wc3mm_prb[28] = 28
    set wc3mm_isPrb[28] = true
    set wc3mm_prb[29] = 29
    set wc3mm_isPrb[29] = true
    set wc3mm_prb[30] = 30
    set wc3mm_isPrb[30] = true
    set wc3mm_prb[31] = 31
    set wc3mm_isPrb[31] = true
    set wc3mm_prb[32] = 32
    set wc3mm_isPrb[32] = true
    set wc3mm_prb[33] = 33
    set wc3mm_isPrb[33] = true
    set wc3mm_prb[34] = 34
    set wc3mm_isPrb[34] = true
    set wc3mm_prb[35] = 35
    set wc3mm_isPrb[35] = true
    set wc3mm_prb[36] = 36
    set wc3mm_isPrb[36] = true
    set wc3mm_prb[37] = 360
    set wc3mm_isPrb[360] = true
    set wc3mm_prb[38] = 370
    set wc3mm_isPrb[370] = true
    set wc3mm_prbN = 39
    call wc3mm_AddJob(0, 73, 48, true)  // I0
    call wc3mm_AddJob(0, 73, 49, true)  // I1
    call wc3mm_AddJob(0, 73, 50, true)  // I2
    call wc3mm_AddJob(0, 105, 48, true)  // i0
    call wc3mm_AddJob(1, 72, 48, true)  // H0
    call wc3mm_AddJob(1, 104, 48, true)  // h0
    call wc3mm_AddJob(1, 104, 49, true)  // h1
    call wc3mm_AddJob(1, 78, 48, true)  // N0
    call wc3mm_AddJob(1, 110, 48, true)  // n0
    call wc3mm_AddJob(1, 110, 49, true)  // n1
    call wc3mm_AddJob(1, 69, 48, true)  // E0
    call wc3mm_AddJob(1, 101, 48, true)  // e0
    call wc3mm_AddJob(1, 79, 48, true)  // O0
    call wc3mm_AddJob(1, 111, 48, true)  // o0
    call wc3mm_AddJob(1, 85, 48, true)  // U0
    call wc3mm_AddJob(1, 117, 48, true)  // u0
    call wc3mm_AddJob(2, 71, 48, true)  // G0
    call wc3mm_AddJob(2, 71, 69, true)  // GE
    call wc3mm_AddJob(2, 71, 81, true)  // GQ
    call wc3mm_AddJob(2, 71, 82, true)  // GR
    call wc3mm_AddJob(2, 71, 87, true)  // GW
    call wc3mm_AddJob(0, 73, 51, false)  // I3
    call wc3mm_AddJob(0, 73, 52, false)  // I4
    call wc3mm_AddJob(0, 73, 53, false)  // I5
    call wc3mm_AddJob(0, 73, 54, false)  // I6
    call wc3mm_AddJob(0, 73, 55, false)  // I7
    call wc3mm_AddJob(0, 73, 56, false)  // I8
    call wc3mm_AddJob(0, 73, 57, false)  // I9
    call wc3mm_AddJob(0, 73, 65, false)  // IA
    call wc3mm_AddJob(0, 73, 66, false)  // IB
    call wc3mm_AddJob(0, 73, 67, false)  // IC
    call wc3mm_AddJob(0, 73, 68, false)  // ID
    call wc3mm_AddJob(0, 73, 69, false)  // IE
    call wc3mm_AddJob(0, 73, 70, false)  // IF
    call wc3mm_AddJob(0, 73, 71, false)  // IG
    call wc3mm_AddJob(0, 73, 72, false)  // IH
    call wc3mm_AddJob(0, 73, 73, false)  // II
    call wc3mm_AddJob(0, 73, 74, false)  // IJ
    call wc3mm_AddJob(0, 73, 75, false)  // IK
    call wc3mm_AddJob(0, 73, 76, false)  // IL
    call wc3mm_AddJob(0, 73, 77, false)  // IM
    call wc3mm_AddJob(0, 73, 78, false)  // IN
    call wc3mm_AddJob(0, 73, 79, false)  // IO
    call wc3mm_AddJob(0, 73, 80, false)  // IP
    call wc3mm_AddJob(0, 73, 81, false)  // IQ
    call wc3mm_AddJob(0, 73, 82, false)  // IR
    call wc3mm_AddJob(0, 73, 83, false)  // IS
    call wc3mm_AddJob(0, 73, 84, false)  // IT
    call wc3mm_AddJob(0, 73, 85, false)  // IU
    call wc3mm_AddJob(0, 73, 86, false)  // IV
    call wc3mm_AddJob(0, 73, 87, false)  // IW
    call wc3mm_AddJob(0, 73, 88, false)  // IX
    call wc3mm_AddJob(0, 73, 89, false)  // IY
    call wc3mm_AddJob(0, 73, 90, false)  // IZ
    call wc3mm_AddJob(0, 105, 49, false)  // i1
    call wc3mm_AddJob(0, 105, 50, false)  // i2
    call wc3mm_AddJob(0, 105, 51, false)  // i3
    call wc3mm_AddJob(0, 105, 52, false)  // i4
    call wc3mm_AddJob(0, 105, 53, false)  // i5
    call wc3mm_AddJob(0, 105, 54, false)  // i6
    call wc3mm_AddJob(0, 105, 55, false)  // i7
    call wc3mm_AddJob(0, 105, 56, false)  // i8
    call wc3mm_AddJob(0, 105, 57, false)  // i9
    call wc3mm_AddJob(1, 72, 49, false)  // H1
    call wc3mm_AddJob(1, 72, 50, false)  // H2
    call wc3mm_AddJob(1, 72, 51, false)  // H3
    call wc3mm_AddJob(1, 72, 52, false)  // H4
    call wc3mm_AddJob(1, 72, 53, false)  // H5
    call wc3mm_AddJob(1, 72, 54, false)  // H6
    call wc3mm_AddJob(1, 72, 55, false)  // H7
    call wc3mm_AddJob(1, 72, 56, false)  // H8
    call wc3mm_AddJob(1, 72, 57, false)  // H9
    call wc3mm_AddJob(1, 104, 50, false)  // h2
    call wc3mm_AddJob(1, 104, 51, false)  // h3
    call wc3mm_AddJob(1, 104, 52, false)  // h4
    call wc3mm_AddJob(1, 104, 53, false)  // h5
    call wc3mm_AddJob(1, 104, 54, false)  // h6
    call wc3mm_AddJob(1, 104, 55, false)  // h7
    call wc3mm_AddJob(1, 104, 56, false)  // h8
    call wc3mm_AddJob(1, 104, 57, false)  // h9
    call wc3mm_AddJob(1, 78, 49, false)  // N1
    call wc3mm_AddJob(1, 78, 50, false)  // N2
    call wc3mm_AddJob(1, 78, 51, false)  // N3
    call wc3mm_AddJob(1, 78, 52, false)  // N4
    call wc3mm_AddJob(1, 78, 53, false)  // N5
    call wc3mm_AddJob(1, 78, 54, false)  // N6
    call wc3mm_AddJob(1, 78, 55, false)  // N7
    call wc3mm_AddJob(1, 78, 56, false)  // N8
    call wc3mm_AddJob(1, 78, 57, false)  // N9
    call wc3mm_AddJob(1, 110, 50, false)  // n2
    call wc3mm_AddJob(1, 110, 51, false)  // n3
    call wc3mm_AddJob(1, 110, 52, false)  // n4
    call wc3mm_AddJob(1, 110, 53, false)  // n5
    call wc3mm_AddJob(1, 110, 54, false)  // n6
    call wc3mm_AddJob(1, 110, 55, false)  // n7
    call wc3mm_AddJob(1, 110, 56, false)  // n8
    call wc3mm_AddJob(1, 110, 57, false)  // n9
    call wc3mm_AddJob(1, 69, 49, false)  // E1
    call wc3mm_AddJob(1, 69, 50, false)  // E2
    call wc3mm_AddJob(1, 69, 51, false)  // E3
    call wc3mm_AddJob(1, 69, 52, false)  // E4
    call wc3mm_AddJob(1, 69, 53, false)  // E5
    call wc3mm_AddJob(1, 69, 54, false)  // E6
    call wc3mm_AddJob(1, 69, 55, false)  // E7
    call wc3mm_AddJob(1, 69, 56, false)  // E8
    call wc3mm_AddJob(1, 69, 57, false)  // E9
    call wc3mm_AddJob(1, 101, 49, false)  // e1
    call wc3mm_AddJob(1, 101, 50, false)  // e2
    call wc3mm_AddJob(1, 101, 51, false)  // e3
    call wc3mm_AddJob(1, 101, 52, false)  // e4
    call wc3mm_AddJob(1, 101, 53, false)  // e5
    call wc3mm_AddJob(1, 101, 54, false)  // e6
    call wc3mm_AddJob(1, 101, 55, false)  // e7
    call wc3mm_AddJob(1, 101, 56, false)  // e8
    call wc3mm_AddJob(1, 101, 57, false)  // e9
    call wc3mm_AddJob(1, 79, 49, false)  // O1
    call wc3mm_AddJob(1, 79, 50, false)  // O2
    call wc3mm_AddJob(1, 79, 51, false)  // O3
    call wc3mm_AddJob(1, 79, 52, false)  // O4
    call wc3mm_AddJob(1, 79, 53, false)  // O5
    call wc3mm_AddJob(1, 79, 54, false)  // O6
    call wc3mm_AddJob(1, 79, 55, false)  // O7
    call wc3mm_AddJob(1, 79, 56, false)  // O8
    call wc3mm_AddJob(1, 79, 57, false)  // O9
    call wc3mm_AddJob(1, 111, 49, false)  // o1
    call wc3mm_AddJob(1, 111, 50, false)  // o2
    call wc3mm_AddJob(1, 111, 51, false)  // o3
    call wc3mm_AddJob(1, 111, 52, false)  // o4
    call wc3mm_AddJob(1, 111, 53, false)  // o5
    call wc3mm_AddJob(1, 111, 54, false)  // o6
    call wc3mm_AddJob(1, 111, 55, false)  // o7
    call wc3mm_AddJob(1, 111, 56, false)  // o8
    call wc3mm_AddJob(1, 111, 57, false)  // o9
    call wc3mm_AddJob(1, 85, 49, false)  // U1
    call wc3mm_AddJob(1, 85, 50, false)  // U2
    call wc3mm_AddJob(1, 85, 51, false)  // U3
    call wc3mm_AddJob(1, 85, 52, false)  // U4
    call wc3mm_AddJob(1, 85, 53, false)  // U5
    call wc3mm_AddJob(1, 85, 54, false)  // U6
    call wc3mm_AddJob(1, 85, 55, false)  // U7
    call wc3mm_AddJob(1, 85, 56, false)  // U8
    call wc3mm_AddJob(1, 85, 57, false)  // U9
    call wc3mm_AddJob(1, 117, 49, false)  // u1
    call wc3mm_AddJob(1, 117, 50, false)  // u2
    call wc3mm_AddJob(1, 117, 51, false)  // u3
    call wc3mm_AddJob(1, 117, 52, false)  // u4
    call wc3mm_AddJob(1, 117, 53, false)  // u5
    call wc3mm_AddJob(1, 117, 54, false)  // u6
    call wc3mm_AddJob(1, 117, 55, false)  // u7
    call wc3mm_AddJob(1, 117, 56, false)  // u8
    call wc3mm_AddJob(1, 117, 57, false)  // u9
    set wc3mm_blPos = 0
    set wc3mm_scJob = 0
    set wc3mm_scPos = 0
    set wc3mm_scPhase = 0
    set wc3mm_scDone = false
    // v7.2: KHONG tu quet khi vao map - chi quet khi bam nut Quet (act 305) tren tab Item / Unit
endfunction
// <<WC3MM_GENERATED_END>>

// v8.30: chuoi JASS luu trong save (vd. "" cua wc3mm_filt) sau khi tai save khong con hop le voi EDITBOX:
// BlzFrameSetText(editbox, chuoi do) roi hien editbox -> crash ACCESS_VIOLATION sau 2-4 s (F7 tab Item / Unit).
// Tao lai chuoi moi truoc khi dua vao frame: rong -> literal "", con lai -> SubString (chuoi moi).
function wc3mm_FreshStr takes string s returns string
    local integer n = StringLength(s)
    if n <= 0 then
        return ""
    endif
    return SubString(s, 0, n)
endfunction

function wc3mm_SetTab takes integer pid, integer tab returns nothing
    local string f = ""
    set wc3mm_tab[pid] = tab
    set wc3mm_page[pid] = 0
    if tab == 2 or tab == 3 then
        set f = wc3mm_FreshStr(wc3mm_filt[pid * 2 + tab - 2])
        set wc3mm_filt[pid * 2 + tab - 2] = f
        if GetLocalPlayer() == Player(pid) then
            call BlzFrameSetText(wc3mm_filterEdit, f)
        endif
    endif
    call wc3mm_Render(pid)
endfunction

// v8.17: F7 (Mod Menu) hoac F8 (So Tay Ghep Do) cua nguoi choi pid dang mo
function wc3mm_IsModalOpen takes integer pid returns boolean
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return false
    endif
    return wc3mm_open[pid] or wc3mm_cgOpen[pid]
endfunction

// v8.17: wc3bp nam SAU wc3mm trong blizzard.j -> dong bo HUD qua ExecuteFunc (wc3mm_SyncModalHud o cuoi wc3bp_backpack_ui.j)
function wc3mm_SyncModalHudReq takes integer pid returns nothing
    set wc3mm_modalPid = pid
    call ExecuteFunc("wc3mm_SyncModalHud")
endfunction

function wc3mm_Open takes integer pid, integer tab returns nothing
    if not wc3mm_uiReady then
        return
    endif
    if wc3mm_panel == null then
        call wc3mm_Msg(pid, "Giao diện Mod Menu chưa sẵn sàng, thử lại sau 1 giây.")
        return
    endif
    // v7.2: mo F7 KHONG tu quet Item/Unit (tranh lag) - chi quet khi bam nut Quet
    // v7.0: dang mo So Tay Ghep Do (F8) -> an no truoc khi mo F7
    if wc3mm_cgOpen[pid] then
        set wc3mm_cgOpen[pid] = false
        if wc3mm_cgPanel != null and GetLocalPlayer() == Player(pid) then
            call BlzFrameSetVisible(wc3mm_cgPanel, false)
        endif
    endif
    // v8.0: dang mo Balo (F6) -> an no truoc khi mo F7
    if wc3mm_bpOpen[pid] then
        set wc3mm_bpOpen[pid] = false
        if wc3mm_bpPanel != null and GetLocalPlayer() == Player(pid) then
            call BlzFrameSetVisible(wc3mm_bpPanel, false)
        endif
    endif
    set wc3mm_open[pid] = true
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3mm_panel, true)
    endif
    call wc3mm_SetTab(pid, tab)
    // v8.17: F7 mo -> an kho phu 8 o + nut Balo / Kho Unit
    call wc3mm_SyncModalHudReq(pid)
endfunction

function wc3mm_Close takes integer pid returns nothing
    call wc3mm_HideTip(pid)
    set wc3mm_open[pid] = false
    if wc3mm_panel != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3mm_panel, false)
    endif
    // v8.17: F7 dong -> hien lai kho phu 8 o + nut Balo / Kho Unit theo co (neu F8 khong mo)
    call wc3mm_SyncModalHudReq(pid)
endfunction

function wc3mm_Toggle takes integer pid returns nothing
    if wc3mm_open[pid] then
        call wc3mm_Close(pid)
    else
        call wc3mm_Open(pid, wc3mm_tab[pid])
    endif
endfunction

function wc3mm_Refresh takes integer pid returns nothing
    if wc3mm_uiReady and wc3mm_open[pid] then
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
    // v8.27: udh_InitTrig_Selection chi ghi Player(0); ghi cho moi slot de -create cua slot khac dung unit dang chon cua chinh nguoi do
    set udh_SelectedUnit[pid] = GetTriggerUnit()
    if wc3mm_uiReady and wc3mm_open[pid] then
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
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act
    local integer mode = wc3mm_tab[pid] - 2
    local integer r
    local integer op
    local integer i
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set act = LoadInteger(wc3mm_ht, GetHandleId(f), 0)
    if GetLocalPlayer() == GetTriggerPlayer() then
        call BlzFrameSetEnable(f, false)
        call BlzFrameSetEnable(f, true)
    endif
    set f = null
    if act == 1 then
        call wc3mm_Close(pid)
    elseif act >= 2 and act <= 4 then
        call wc3mm_SetTab(pid, act - 1)
    elseif act == 5 then
        call wc3mm_SetTab(pid, 4)
    elseif act >= 600 and act < 700 then
        call wc3mm_UtilClick(pid, act)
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
    elseif act >= 200 and act < 240 and (mode == 0 or mode == 1) then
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
    elseif act == 305 then
        // v7.2: nut Quet tren tab Item / Unit
        call wc3mm_HideTip(pid)
        if wc3mm_scDone then
            call wc3mm_Msg(pid, "Đã quét xong Item & Unit.")
        elseif wc3mm_scStarted then
            call wc3mm_Msg(pid, "Đang quét Item & Unit, vui lòng chờ...")
        else
            call wc3mm_StartScan()
            call wc3mm_Msg(pid, "Bắt đầu quét Item & Unit...")
        endif
        call wc3mm_RenderTitle(pid)
        if mode == 0 or mode == 1 then
            call wc3mm_RenderList(pid)
        endif
    endif
endfunction

function wc3mm_OnHover takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act
    local boolean enter
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set act = LoadInteger(wc3mm_ht, GetHandleId(f), 0)
    set enter = BlzGetTriggerFrameEvent() == FRAMEEVENT_MOUSE_ENTER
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
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act
    local string txt
    local boolean enter
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set act = LoadInteger(wc3mm_ht, GetHandleId(f), 0)
    set txt = BlzGetTriggerFrameText()
    set enter = BlzGetTriggerFrameEvent() == FRAMEEVENT_EDITBOX_ENTER
    if act == 510 and enter then
        call wc3mm_UtilUnfocus(pid, f)
    endif
    set f = null
    if txt == null then
        set txt = ""
    endif
    if act == 510 then
        set wc3mm_utilCode[pid] = txt
        if enter then
            call wc3mm_UtilCreate(Player(pid), pid)
            if wc3mm_open[pid] and wc3mm_tab[pid] == 4 then
                call wc3mm_UtilRender(pid)
            endif
        endif
    elseif act == 500 then
        if wc3mm_tab[pid] == 2 or wc3mm_tab[pid] == 3 then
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
    if not wc3mm_uiReady then
        return
    endif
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

// Tạo các frame của trang Tiện ích (gọi từ wc3mm_BuildUI, ngoài mọi khối GetLocalPlayer)
function wc3mm_UtilBuildUI takes nothing returns nothing
    local framehandle f
    set wc3mm_utilBox = wc3mm_MkBox("wc3mmUtilBox")
    // ---- Hàng tab: 4 tab, rộng 0.108, cách nhau 0.005 (0.026 .. 0.474) ----
    set wc3mm_tabBtn[1] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButton", "Chỉ số", 0.026, -0.052, 0.108, 0.03, 2)
    set wc3mm_tabBtn[2] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButton", "Item", 0.139, -0.052, 0.108, 0.03, 3)
    set wc3mm_tabBtn[3] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButton", "Unit", 0.252, -0.052, 0.108, 0.03, 4)
    set wc3mm_tabBtn[4] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButton", "Tiện ích", 0.365, -0.052, 0.108, 0.03, 5)
    if wc3mm_custom then
        set wc3mm_tabOn[1] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButtonActive", "Chỉ số", 0.026, -0.052, 0.108, 0.03, 2)
        set wc3mm_tabOn[2] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButtonActive", "Item", 0.139, -0.052, 0.108, 0.03, 3)
        set wc3mm_tabOn[3] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButtonActive", "Unit", 0.252, -0.052, 0.108, 0.03, 4)
        set wc3mm_tabOn[4] = wc3mm_MkBtn(wc3mm_panel, "WC3MM_TabButtonActive", "Tiện ích", 0.365, -0.052, 0.108, 0.03, 5)
    else
        set wc3mm_tabOn[1] = wc3mm_MkBtn(wc3mm_panel, "", "> Chỉ số <", 0.026, -0.052, 0.108, 0.03, 2)
        set wc3mm_tabOn[2] = wc3mm_MkBtn(wc3mm_panel, "", "> Item <", 0.139, -0.052, 0.108, 0.03, 3)
        set wc3mm_tabOn[3] = wc3mm_MkBtn(wc3mm_panel, "", "> Unit <", 0.252, -0.052, 0.108, 0.03, 4)
        set wc3mm_tabOn[4] = wc3mm_MkBtn(wc3mm_panel, "", "> Tiện ích <", 0.365, -0.052, 0.108, 0.03, 5)
    endif
    // ---- v8.25: bo cuc moi theo nhom (Claude Opus 5.5 de xuat): 2 luoi cot 0.220 / 0.144, nut cao 0.026, tieu de 0.014 ----
    // ---- v8.25: nen tung nhom (tao TRUOC cac nut de nam duoi, khong doi level frame); khong luu global -> bi bo cung wc3mm_utilBox khi tai save ----
    set f = BlzCreateFrameByType("BACKDROP", "wc3mmUtilCard", wc3mm_utilBox, "", 0)
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3mm_panel, FRAMEPOINT_TOPLEFT, 0.023, -0.086)
    call BlzFrameSetSize(f, 0.226, 0.076)
    call BlzFrameSetTexture(f, "UI\\Widgets\\ToolTips\\Human\\human-tooltip-background.blp", 0, true)
    call BlzFrameSetAlpha(f, 210)
    call BlzFrameSetEnable(f, false)
    set f = BlzCreateFrameByType("BACKDROP", "wc3mmUtilCard", wc3mm_utilBox, "", 0)
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3mm_panel, FRAMEPOINT_TOPLEFT, 0.251, -0.086)
    call BlzFrameSetSize(f, 0.226, 0.076)
    call BlzFrameSetTexture(f, "UI\\Widgets\\ToolTips\\Human\\human-tooltip-background.blp", 0, true)
    call BlzFrameSetAlpha(f, 210)
    call BlzFrameSetEnable(f, false)
    set f = BlzCreateFrameByType("BACKDROP", "wc3mmUtilCard", wc3mm_utilBox, "", 0)
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3mm_panel, FRAMEPOINT_TOPLEFT, 0.023, -0.164)
    call BlzFrameSetSize(f, 0.454, 0.047)
    call BlzFrameSetTexture(f, "UI\\Widgets\\ToolTips\\Human\\human-tooltip-background.blp", 0, true)
    call BlzFrameSetAlpha(f, 210)
    call BlzFrameSetEnable(f, false)
    set f = BlzCreateFrameByType("BACKDROP", "wc3mmUtilCard", wc3mm_utilBox, "", 0)
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3mm_panel, FRAMEPOINT_TOPLEFT, 0.023, -0.213)
    call BlzFrameSetSize(f, 0.454, 0.105)
    call BlzFrameSetTexture(f, "UI\\Widgets\\ToolTips\\Human\\human-tooltip-background.blp", 0, true)
    call BlzFrameSetAlpha(f, 210)
    call BlzFrameSetEnable(f, false)
    set f = BlzCreateFrameByType("BACKDROP", "wc3mmUtilCard", wc3mm_utilBox, "", 0)
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3mm_panel, FRAMEPOINT_TOPLEFT, 0.023, -0.320)
    call BlzFrameSetSize(f, 0.226, 0.076)
    call BlzFrameSetTexture(f, "UI\\Widgets\\ToolTips\\Human\\human-tooltip-background.blp", 0, true)
    call BlzFrameSetAlpha(f, 210)
    call BlzFrameSetEnable(f, false)
    set f = BlzCreateFrameByType("BACKDROP", "wc3mmUtilCard", wc3mm_utilBox, "", 0)
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3mm_panel, FRAMEPOINT_TOPLEFT, 0.251, -0.320)
    call BlzFrameSetSize(f, 0.226, 0.076)
    call BlzFrameSetTexture(f, "UI\\Widgets\\ToolTips\\Human\\human-tooltip-background.blp", 0, true)
    call BlzFrameSetAlpha(f, 210)
    call BlzFrameSetEnable(f, false)
    set f = BlzCreateFrameByType("BACKDROP", "wc3mmUtilCard", wc3mm_utilBox, "", 0)
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3mm_panel, FRAMEPOINT_TOPLEFT, 0.023, -0.398)
    call BlzFrameSetSize(f, 0.454, 0.076)
    call BlzFrameSetTexture(f, "UI\\Widgets\\ToolTips\\Human\\human-tooltip-background.blp", 0, true)
    call BlzFrameSetAlpha(f, 210)
    call BlzFrameSetEnable(f, false)
    // ---- Nhân vật (left) ----
    call wc3mm_MkText(wc3mm_utilBox, "WC3MM_Label", "|cffe8c46aNhân vật|r |cffb8a27a(-rev / -smove)|r", 0.026, -0.088, 0.220, 0.014)
    set wc3mm_utilRevBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Revive: OFF", 0.026, -0.105, 0.112, 0.026, 600)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "-10%", 0.142, -0.105, 0.050, 0.026, 601)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "+10%", 0.196, -0.105, 0.050, 0.026, 602)
    set wc3mm_utilSmBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Super Move: OFF", 0.026, -0.134, 0.112, 0.026, 610)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "-", 0.142, -0.134, 0.022, 0.026, 612)
    set wc3mm_utilSmSpdTxt = wc3mm_MkText(wc3mm_utilBox, "WC3MM_LabelCenter", "2500/s", 0.167, -0.134, 0.054, 0.026)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "+", 0.224, -0.134, 0.022, 0.026, 613)
    // ---- Kho đồ & nút nhanh (right) ----
    call wc3mm_MkText(wc3mm_utilBox, "WC3MM_Label", "|cffe8c46aKho đồ & nút nhanh|r", 0.254, -0.088, 0.220, 0.014)
    set wc3mm_utilExtStatBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Kho phụ +chỉ số: ON", 0.254, -0.105, 0.122, 0.026, 611)
    // v8.45: Kho chung (dung chung moi map) BAT / TAT
    set wc3mm_utilKcBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Kho chung: TẮT", 0.380, -0.105, 0.094, 0.026, 685)
    set wc3mm_utilBaloBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Nút Balo: TẮT", 0.254, -0.134, 0.098, 0.026, 666)
    set wc3mm_utilKhoBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Nút Kho Unit: TẮT", 0.356, -0.134, 0.118, 0.026, 665)
    // ---- Kéo quái ----
    call wc3mm_MkText(wc3mm_utilBox, "WC3MM_Label", "|cffe8c46aKéo quái|r |cffb8a27a(-pull / -unpull)|r", 0.026, -0.166, 0.220, 0.014)
    set wc3mm_utilPullTxt = wc3mm_MkText(wc3mm_utilBox, "WC3MM_Value", "", 0.254, -0.166, 0.220, 0.014)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Kéo loại chọn", 0.026, -0.183, 0.144, 0.026, 620)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Bỏ loại chọn", 0.178, -0.183, 0.144, 0.026, 621)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Tắt kéo hết", 0.330, -0.183, 0.144, 0.026, 622)
    // ---- Thao tác unit ----
    call wc3mm_MkText(wc3mm_utilBox, "WC3MM_Label", "|cffe8c46aThao tác unit|r |cffb8a27a(4 phím mũi tên / -sel24)|r", 0.026, -0.215, 0.448, 0.014)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Kéo unit về Hero [->]", 0.026, -0.232, 0.220, 0.026, 640)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Dịch chuyển tới unit [<-]", 0.254, -0.232, 0.220, 0.026, 641)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Chiếm quyền unit [^]", 0.026, -0.261, 0.220, 0.026, 642)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Xem tọa độ unit [v]", 0.254, -0.261, 0.220, 0.026, 643)
    set wc3mm_uCtrlBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "ĐK tạm phe khác: OFF", 0.026, -0.290, 0.220, 0.026, 631)
    // v8.43: Mo Map thu gon, ben phai la nut Chon 24 unit
    set wc3mm_utilFogBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Mở Map: OFF", 0.254, -0.290, 0.098, 0.026, 664)
    set wc3mm_utilSelBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Chọn unit: 24", 0.356, -0.290, 0.118, 0.026, 681)
    // ---- v8.27: Hoi sinh tai Hero (left) - thay nhom Tao & quet (-create); -create / -sitem / -sunit van dung bang chat ----
    call wc3mm_MkText(wc3mm_utilBox, "WC3MM_Label", "|cffe8c46aHồi sinh tại Hero|r |cffb8a27a(-respawn)|r", 0.026, -0.322, 0.150, 0.014)
    set wc3mm_utilRsTxt = wc3mm_MkText(wc3mm_utilBox, "WC3MM_Value", "", 0.178, -0.322, 0.068, 0.014)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Đặt hồi sinh", 0.026, -0.339, 0.220, 0.026, 672)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Bỏ loại chọn", 0.026, -0.368, 0.108, 0.026, 673)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Bỏ hết", 0.138, -0.368, 0.108, 0.026, 674)
    // ---- Camera (phai); tieu de chinh la o gia tri, UtilRender ghi "Camera <so>" ----
    set wc3mm_utilCamTxt = wc3mm_MkText(wc3mm_utilBox, "WC3MM_Label", "|cffe8c46aCamera|r |cfff5e6b31650|r", 0.254, -0.322, 0.220, 0.014)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Gần -200", 0.254, -0.339, 0.070, 0.026, 660)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Xa +200", 0.328, -0.339, 0.070, 0.026, 661)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Mặc định", 0.402, -0.339, 0.072, 0.026, 662)
    set wc3mm_utilCamLockBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Khóa: OFF", 0.254, -0.368, 0.220, 0.026, 663)
    // ---- v8.34: Vang & go (the cuoi; nhom Chien dau & phim tat da chuyen sang trang F5) ----
    call wc3mm_MkText(wc3mm_utilBox, "WC3MM_Label", "|cffe8c46aVàng & gỗ|r |cffb8a27a(-noupkeep / -harvest / -fast / -nofood)|r", 0.026, -0.400, 0.448, 0.014)
    set wc3mm_utilUpkBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Không giảm vàng: BẬT", 0.026, -0.417, 0.220, 0.026, 675)
    // v8.42: nut Thu hoach thu gon de dat - / xN / + thu hoach cung hang; o trong ben duoi danh cho nut Khong gioi han food
    set wc3mm_utilHvBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Thu hoạch: BẬT", 0.254, -0.417, 0.104, 0.026, 676)
    set wc3mm_utilFastBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Xây/nghiên cứu/tạo nhanh: TẮT", 0.026, -0.446, 0.220, 0.026, 679)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "-", 0.362, -0.417, 0.024, 0.026, 677)
    set wc3mm_utilHvTxt = wc3mm_MkText(wc3mm_utilBox, "WC3MM_LabelCenter", "x10", 0.388, -0.417, 0.054, 0.026)
    call wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "+", 0.444, -0.417, 0.026, 0.026, 678)
    set wc3mm_utilNfBtn = wc3mm_MkBtn(wc3mm_utilBox, "WC3MM_ActionButton", "Không giới hạn food: BẬT", 0.254, -0.446, 0.220, 0.026, 680)
    call BlzFrameSetVisible(wc3mm_utilBox, false)
    set f = null
endfunction

function wc3mm_BuildUI takes nothing returns nothing
    local framehandle g = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local integer r = 0
    local real y
    if wc3mm_uiMenuTimer != null then
        call DestroyTimer(wc3mm_uiMenuTimer)
        set wc3mm_uiMenuTimer = null
    endif
    // Nap TOC cho TAT CA nguoi choi (khong nam trong GetLocalPlayer)
    if not wc3mm_uiRebuilding then
        set wc3mm_custom = BlzLoadTOCFile("UI\\wc3mm.toc")
    endif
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
    // v8.13: cao 0.44 -> 0.52 (them 2 hang Chien dau / Phim tat o tab Tien ich); day = 0.055
    call BlzFrameSetSize(wc3mm_panel, 0.50, 0.52)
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
    call wc3mm_UtilBuildUI()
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
    // v7.2: o Loc hep lai 0.15 -> 0.08, Loai/Chu dich trai 0.07 de chua nut Quet ben phai (khong chong len nhau)
    set wc3mm_filterEdit = wc3mm_MkEdit(wc3mm_listBox, 0.062, -0.09, 0.08, 0.028, 500)
    set wc3mm_typeBtn = wc3mm_MkBtn(wc3mm_listBox, "WC3MM_ActionButton", "Loại: Tất cả", 0.148, -0.09, 0.11, 0.028, 304)
    set wc3mm_ownerBtn = wc3mm_MkBtn(wc3mm_listBox, "WC3MM_ActionButton", "Chủ", 0.263, -0.09, 0.141, 0.028, 302)
    set wc3mm_scanBtn = wc3mm_MkBtn(wc3mm_listBox, "WC3MM_ActionButton", "Quét", 0.410, -0.09, 0.064, 0.028, 305)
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
    set wc3mm_statusTxt = wc3mm_MkText(wc3mm_panel, "WC3MM_Label", "", 0.026, -0.482, 0.448, 0.022)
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
    call TimerStart(CreateTimer(), 0.50, true, function wc3mm_UtilTick)
    set wc3mm_uiMenuTimer = CreateTimer()
    call TimerStart(wc3mm_uiMenuTimer, 0.0, false, function wc3mm_BuildUI)
    set t = null
endfunction

//===========================================================================
// wc3mm Kho do phu: 8 o mo rong (o 6..13, hien thi o 7..14) cho Hero 6 o -> tong 14 o.
// Can DLL wc3_inv18.dll (nap bang wc3_inv18_attach.exe sau khi vao tran).
//  - DLL hook native: UnitInventorySize = 14, UnitItemInSlot/UnitDropItemSlot/... cho o 6..13
//  - Khong co DLL: UnitInventorySize <= 6 -> thanh kho do phu an, khong lam gi.
// UI: 1 hang ngang 8 o ngay tren khung thong tin Hero, luon hien khi chon Hero.
// Thao tac (giong kho chinh):
//  - Chuot trai o phu            : dung item (v6: dua tam len o chinh, bam phim Numpad that, tra lai sau khi dung xong / huy)
//  - Chuot phai o (phu / chinh)  : cam item len (vien sang)
//  - Chuot trai o khac khi dang cam: doi cho 2 o (phu<->phu, phu<->chinh, chinh<->phu)
//  - Chuot phai o phu -> chuot trai ra dat: tha item xuong diem do; chuot trai vao cua hang: ban (v6)
//  - Ctrl + chuot phai o phu     : ban cho cua hang gan nhat trong 1200 (v6)
//  - Chuot phai lai o dang cam / ESC / chuot phai cho trong: bo chon
//===========================================================================
function wc3mm_InvHero takes integer pid returns unit
    local unit u = wc3mm_GetSel(pid)
    if u == null or GetOwningPlayer(u) != Player(pid) or UnitInventorySize(u) != 6 + wc3mm_INV_EXT then
        set u = null
        return null
    endif
    return u
endfunction

function wc3mm_InvFreeExt takes unit u returns integer
    local integer s = 6
    loop
        exitwhen s >= 6 + wc3mm_INV_EXT
        if UnitItemInSlot(u, s) == null then
            return s
        endif
        set s = s + 1
    endloop
    return -1
endfunction

function wc3mm_InvFreePhys takes unit u returns integer
    local integer s = 0
    loop
        exitwhen s >= 6
        if UnitItemInSlot(u, s) == null then
            return s
        endif
        set s = s + 1
    endloop
    return -1
endfunction

function wc3mm_InvItemIcon takes item it returns string
    local string p = BlzGetItemIconPath(it)
    if p == null or p == "" then
        set p = BlzGetAbilityIcon(GetItemTypeId(it))
    endif
    if p == null or p == "" then
        set p = "ReplaceableTextures\\CommandButtons\\BTNSelectHeroOn.blp"
    endif
    return p
endfunction

function wc3mm_InvSlotName takes integer s returns string
    return "Ô " + I2S(s + 1)
endfunction

function wc3mm_InvHideTip takes nothing returns nothing
    if not wc3mm_uiReady then
        return
    endif
    if wc3mm_invTip != null then
        call BlzFrameSetVisible(wc3mm_invTip, false)
    endif
endfunction

// s = 0..13 (o that). Chi goi cho nguoi choi tai cho.
function wc3mm_InvShowTip takes integer pid, integer s returns nothing
    local unit u
    local item it = null
    local string body
    if not wc3mm_uiReady then
        return
    endif
    if GetLocalPlayer() != Player(pid) then
        return
    endif
    set u = wc3mm_InvHero(pid)
    if u != null then
        set it = UnitItemInSlot(u, s)
    endif
    if it == null then
        call BlzFrameSetText(wc3mm_invTipTitle, "|cffb8a27a[" + wc3mm_InvSlotName(s) + " - kho phụ]|r trống")
        if wc3mm_invCarry[pid] >= 0 then
            call BlzFrameSetText(wc3mm_invTipBody, "|cffe8c46aChuột trái:|r đặt item đang cầm vào ô này.")
        else
            call BlzFrameSetText(wc3mm_invTipBody, "Ô trống.")
        endif
    else
        set body = BlzGetItemExtendedTooltip(it)
        if body == null or body == "" then
            set body = BlzGetAbilityExtendedTooltip(GetItemTypeId(it), 0)
        endif
        if body == null then
            set body = ""
        endif
        // v8.32: chua cho "So luong" (~40 byte) + dong goi y chuot (~300 byte): tong < wc3mm_STR_SAFE
        set body = wc3mm_Fit(body, 340)
        if GetItemCharges(it) > 0 then
            set body = "Số lượng: |cffffffff" + I2S(GetItemCharges(it)) + "|r|n" + body
        endif
        if wc3mm_invCarry[pid] >= 0 then
            set body = body + "|n|n|cffe8c46aChuột trái: đổi chỗ với item đang cầm.|r"
        else
            set body = body + "|n|n|cffe8c46aChuột trái:|r dùng item   |cffe8c46aChuột phải:|r cầm item để đổi chỗ / thả xuống đất / bán (chuột trái vào cửa hàng)   |cffe8c46aCtrl + chuột phải:|r bán cho cửa hàng gần nhất"
        endif
        call BlzFrameSetText(wc3mm_invTipTitle, "|cffffd700" + GetItemName(it) + "|r  |cffb8a27a[" + wc3mm_InvSlotName(s) + "]|r")
        call BlzFrameSetText(wc3mm_invTipBody, body)
    endif
    call BlzFrameSetVisible(wc3mm_invTip, true)
    set u = null
    set it = null
endfunction

function wc3mm_InvRender takes nothing returns nothing
    if not wc3mm_uiReady then
        return
    endif
    call ExecuteFunc("wc3mm_InvDraw")
endfunction

function wc3mm_InvRenderLocal takes integer pid returns nothing
    if GetLocalPlayer() == Player(pid) then
        call wc3mm_InvRender()
    endif
endfunction

// ---------------------------------------------------------------- cam / doi cho / tha
function wc3mm_InvClearCarry takes integer pid returns nothing
    set wc3mm_invCarry[pid] = -1
    set wc3mm_invCarryU[pid] = null
    set wc3mm_invCarryI[pid] = null
endfunction

// o (0..13) dang chua item it tren Hero u, -1 neu khong co
function wc3mm_InvSlotOf takes unit u, item it returns integer
    local integer k = 0
    if u == null or it == null then
        return -1
    endif
    loop
        exitwhen k >= 6 + wc3mm_INV_EXT
        if UnitItemInSlot(u, k) == it then
            return k
        endif
        set k = k + 1
    endloop
    return -1
endfunction

function wc3mm_InvItemAlive takes item it returns boolean
    return it != null and GetItemTypeId(it) != 0
endfunction

// v6: tra item it (dang nam tam o kho chinh) ve o phu k va tra item bi day ra (d) ve o chinh ns.
// DLL doi cho 2 chieu: UnitDropItemSlot(u, it, k) khi o k dang giu d -> d tu dong ve lai o cua it.
// Neu it da dung het / bien mat: chi dua d ve o chinh.
function wc3mm_InvReturnToExt takes unit u, item it, integer k, integer ns, item d returns nothing
    local integer at
    local integer dst
    if u == null or GetUnitTypeId(u) == 0 then
        return
    endif
    if wc3mm_InvItemAlive(it) and UnitHasItem(u, it) then
        set at = wc3mm_InvSlotOf(u, it)
        if at >= 0 and at < 6 then
            set dst = k
            if UnitItemInSlot(u, k) != null and UnitItemInSlot(u, k) != d then
                set dst = wc3mm_InvFreeExt(u)
            endif
            if dst >= 6 then
                call UnitDropItemSlot(u, it, dst)
            endif
        endif
    endif
    if wc3mm_InvItemAlive(d) and UnitHasItem(u, d) and wc3mm_InvSlotOf(u, d) >= 6 then
        set dst = ns
        if UnitItemInSlot(u, ns) != null then
            set dst = wc3mm_InvFreePhys(u)
        endif
        if dst >= 0 then
            call UnitDropItemSlot(u, d, dst)
        endif
    endif
endfunction

function wc3mm_InvPendClear takes integer pid returns nothing
    set wc3mm_invPendHero[pid] = null
    set wc3mm_invPendItem[pid] = null
    set wc3mm_invPendDisp[pid] = null
    set wc3mm_invPendPhase[pid] = 0
endfunction

// v6: ket thuc trang thai dung item tu kho phu: tra item ve o phu, tra item bi day ra ve o chinh
function wc3mm_InvPendFinish takes integer pid returns nothing
    local unit u = wc3mm_invPendHero[pid]
    local item it = wc3mm_invPendItem[pid]
    local item d = wc3mm_invPendDisp[pid]
    local integer k = wc3mm_invPendExt[pid]
    local integer ns = wc3mm_invPendNat[pid]
    if u == null then
        set it = null
        set d = null
        return
    endif
    call wc3mm_InvPendClear(pid)
    call wc3mm_InvReturnToExt(u, it, k, ns, d)
    call wc3mm_InvRenderLocal(pid)
    set u = null
    set it = null
    set d = null
endfunction

function wc3mm_InvSellClear takes integer pid returns nothing
    set wc3mm_invSellHero[pid] = null
    set wc3mm_invSellItem[pid] = null
    set wc3mm_invSellShop[pid] = null
    set wc3mm_invSellDisp[pid] = null
    set wc3mm_invSellPawned[pid] = false
endfunction

// v6: sau khi ban xong (hoac bi huy): neu item chua ban thi tra ve o phu, tra item bi day ra ve o chinh
function wc3mm_InvSellRestore takes integer pid returns nothing
    local unit u = wc3mm_invSellHero[pid]
    local item it = wc3mm_invSellItem[pid]
    local item d = wc3mm_invSellDisp[pid]
    local integer k = wc3mm_invSellExt[pid]
    local integer ns = wc3mm_invSellNat[pid]
    if u == null then
        set it = null
        set d = null
        return
    endif
    call wc3mm_InvSellClear(pid)
    call wc3mm_InvReturnToExt(u, it, k, ns, d)
    call wc3mm_InvRenderLocal(pid)
    set u = null
    set it = null
    set d = null
endfunction

function wc3mm_InvRightSlot takes integer pid, integer s returns nothing
    local unit u = wc3mm_InvHero(pid)
    local item it
    if u == null then
        set u = null
        return
    endif
    set it = UnitItemInSlot(u, s)
    if wc3mm_invCarry[pid] >= 0 then
        // dang cam: chuot phai = bo chon
        call wc3mm_InvClearCarry(pid)
    elseif it != null then
        if wc3mm_invPendHero[pid] != null then
            call wc3mm_InvPendFinish(pid)
            set it = UnitItemInSlot(u, s)
        endif
        if it != null then
            set wc3mm_invCarry[pid] = s
            set wc3mm_invCarryU[pid] = u
            set wc3mm_invCarryI[pid] = it
        endif
    endif
    call wc3mm_InvRenderLocal(pid)
    set u = null
    set it = null
endfunction

function wc3mm_InvSwap takes unit u, integer a, integer b returns nothing
    local item ia
    local item ib
    if a == b then
        return
    endif
    set ia = UnitItemInSlot(u, a)
    set ib = UnitItemInSlot(u, b)
    if ia != null then
        call UnitDropItemSlot(u, ia, b)
    elseif ib != null then
        call UnitDropItemSlot(u, ib, a)
    endif
    set ia = null
    set ib = null
endfunction

// Chuot trai o s khi dang cam -> doi cho
function wc3mm_InvPlaceAt takes integer pid, integer s returns nothing
    local unit u = wc3mm_InvHero(pid)
    local integer c = wc3mm_invCarry[pid]
    if u == null or c < 0 then
        set u = null
        return
    endif
    if wc3mm_invCarryU[pid] == u and UnitItemInSlot(u, c) == wc3mm_invCarryI[pid] then
        call wc3mm_InvSwap(u, c, s)
    endif
    call wc3mm_InvClearCarry(pid)
    call wc3mm_InvRenderLocal(pid)
    set u = null
endfunction

// ---------------------------------------------------------------- dung item tu kho phu (v6)
//  - item bi dong (ITEM_BF_ACTIVELY_USED = false): khong lam gi.
//  - item chu dong: dua tam len o chinh ns (o trong dau tien, day thi tam day o 6 sang o phu - van giu chi so),
//    tick sau DLL bam phim Numpad that cua o ns: item dung ngay -> dung luon; item can muc tieu (Blink, dich chuyen...)
//    -> WC3 mo con tro chon muc tieu xanh cua chinh game.
//  - KHONG tra ve ngay: chi tra ve khi EVENT_PLAYER_UNIT_USE_ITEM (+0.15s), het charge, huy chon muc tieu
//    (chuot phai / ESC / ra lenh khac sau 0.3s), het 8s, hoac bam o phu khac.
function wc3mm_InvUseExt takes integer pid, integer s returns nothing
    local unit u = wc3mm_InvHero(pid)
    local item it
    local item d
    local integer ns
    if u == null then
        set u = null
        return
    endif
    if wc3mm_invPendHero[pid] != null then
        call wc3mm_InvPendFinish(pid)
    endif
    set it = UnitItemInSlot(u, s)
    if it == null then
        set u = null
        return
    endif
    if not BlzGetItemBooleanField(it, ITEM_BF_ACTIVELY_USED) then
        // item bi dong (kiem, giap, nhan...) -> chuot trai khong lam gi
        set u = null
        set it = null
        return
    endif
    set ns = wc3mm_InvFreePhys(u)
    if ns < 0 then
        set ns = 5
    endif
    set d = UnitItemInSlot(u, ns)
    if not UnitDropItemSlot(u, it, ns) or UnitItemInSlot(u, ns) != it then
        call wc3mm_InvReturnToExt(u, it, s, ns, d)
        call wc3mm_InvRenderLocal(pid)
        set u = null
        set it = null
        set d = null
        return
    endif
    set wc3mm_invPendHero[pid] = u
    set wc3mm_invPendItem[pid] = it
    set wc3mm_invPendExt[pid] = s
    set wc3mm_invPendNat[pid] = ns
    set wc3mm_invPendDisp[pid] = d
    set wc3mm_invPendPhase[pid] = 1
    set wc3mm_invPendChg[pid] = GetItemCharges(it)
    set wc3mm_invPendUseOrd[pid] = 0
    set wc3mm_invPendT[pid] = 0.0
    set wc3mm_invPendKeyT[pid] = 0.0
    set wc3mm_invPendOrdT[pid] = 0.0
    set wc3mm_invPendRet[pid] = 0.0
    set wc3mm_invPendUseT[pid] = 0.0
    call wc3mm_InvRenderLocal(pid)
    set u = null
    set it = null
    set d = null
endfunction

// item da duoc dung (USE_ITEM / tru charge): cho 0.15s va cho lenh dung item ket thuc roi moi tra ve
function wc3mm_InvPendMarkUsed takes integer pid returns nothing
    if wc3mm_invPendHero[pid] == null or wc3mm_invPendPhase[pid] >= 4 then
        return
    endif
    set wc3mm_invPendPhase[pid] = 4
    set wc3mm_invPendRet[pid] = 0.15
    set wc3mm_invPendUseT[pid] = wc3mm_invPendT[pid]
    set wc3mm_invPendUseOrd[pid] = GetUnitCurrentOrder(wc3mm_invPendHero[pid])
endfunction

// chuot phai / ESC khi dang chon muc tieu -> huy, tra item ve kho phu
function wc3mm_InvPendCancel takes integer pid returns nothing
    if wc3mm_invPendHero[pid] == null then
        return
    endif
    if wc3mm_invPendPhase[pid] == 2 and wc3mm_invPendT[pid] - wc3mm_invPendKeyT[pid] >= 0.30 then
        call wc3mm_InvPendFinish(pid)
    endif
endfunction

// ---------------------------------------------------------------- ban do tu kho phu (v6)
function wc3mm_InvIsShop takes unit s, player p returns boolean
    if s == null or GetUnitTypeId(s) == 0 or GetWidgetLife(s) <= 0.405 then
        return false
    endif
    if IsUnitEnemy(s, p) and GetOwningPlayer(s) != Player(PLAYER_NEUTRAL_PASSIVE) then
        return false
    endif
    return GetUnitAbilityLevel(s, 'Asid') > 0 or GetUnitAbilityLevel(s, 'Asud') > 0 or GetUnitAbilityLevel(s, 'Apit') > 0 or GetUnitAbilityLevel(s, 'Aneu') > 0 or GetUnitAbilityLevel(s, 'Ane2') > 0 or GetUnitAbilityLevel(s, 'Abgm') > 0
endfunction

// cua hang gan (x, y) nhat trong ban kinh r -> wc3mm_invShopTmp (null neu khong co)
function wc3mm_InvFindShop takes real x, real y, real r, player p returns nothing
    local unit s
    local real bd = r * r + 1.0
    local real dx
    local real dy
    set wc3mm_invShopTmp = null
    if wc3mm_invGrp == null then
        set wc3mm_invGrp = CreateGroup()
    endif
    call GroupEnumUnitsInRange(wc3mm_invGrp, x, y, r, null)
    loop
        set s = FirstOfGroup(wc3mm_invGrp)
        exitwhen s == null
        call GroupRemoveUnit(wc3mm_invGrp, s)
        if wc3mm_InvIsShop(s, p) then
            set dx = GetUnitX(s) - x
            set dy = GetUnitY(s) - y
            if dx * dx + dy * dy < bd then
                set bd = dx * dx + dy * dy
                set wc3mm_invShopTmp = s
            endif
        endif
    endloop
    set s = null
endfunction

// Ban item o phu k cho cua hang shop: dua tam len o chinh roi UnitDropItemTarget (game tu ban: tien/go chuan,
// am thanh, EVENT_PLAYER_UNIT_PAWN_ITEM cho trigger cua map). Item bi day ra (neu kho chinh day) duoc tra lai sau.
function wc3mm_InvSellExt takes integer pid, unit u, integer k, unit shop returns nothing
    local item it
    local item d
    local integer ns
    local real dx
    local real dy
    local boolean ok
    if u == null or shop == null then
        return
    endif
    if wc3mm_invPendHero[pid] != null then
        call wc3mm_InvPendFinish(pid)
    endif
    if wc3mm_invSellHero[pid] != null then
        call wc3mm_InvSellRestore(pid)
    endif
    set it = UnitItemInSlot(u, k)
    if it == null then
        return
    endif
    if not BlzGetItemBooleanField(it, ITEM_BF_CAN_BE_SOLD_TO_MERCHANTS) then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 5.0, "|cffe8c46a[Kho đồ phụ]|r " + GetItemName(it) + " không bán được cho cửa hàng.")
        set it = null
        return
    endif
    set dx = GetUnitX(shop) - GetUnitX(u)
    set dy = GetUnitY(shop) - GetUnitY(u)
    if dx * dx + dy * dy > 1200.0 * 1200.0 then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 5.0, "|cffe8c46a[Kho đồ phụ]|r Hero ở quá xa cửa hàng (cần trong khoảng 1200).")
        set it = null
        return
    endif
    set ns = wc3mm_InvFreePhys(u)
    if ns < 0 then
        set ns = 5
    endif
    set d = UnitItemInSlot(u, ns)
    if not UnitDropItemSlot(u, it, ns) or UnitItemInSlot(u, ns) != it then
        call wc3mm_InvReturnToExt(u, it, k, ns, d)
        set it = null
        set d = null
        return
    endif
    set wc3mm_invSellHero[pid] = u
    set wc3mm_invSellItem[pid] = it
    set wc3mm_invSellShop[pid] = shop
    set wc3mm_invSellDisp[pid] = d
    set wc3mm_invSellExt[pid] = k
    set wc3mm_invSellNat[pid] = ns
    set wc3mm_invSellT[pid] = 0.0
    set wc3mm_invSellPawned[pid] = false
    set wc3mm_invSelfOrder = true
    set ok = UnitDropItemTarget(u, it, shop)
    set wc3mm_invSelfOrder = false
    set wc3mm_invSellOrd[pid] = GetUnitCurrentOrder(u)
    if not ok and UnitHasItem(u, it) then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 5.0, "|cffe8c46a[Kho đồ phụ]|r Không ra lệnh bán được cho cửa hàng này.")
        call wc3mm_InvSellRestore(pid)
    endif
    // click vao cua hang lam doi unit dang chon -> chon lai Hero (chi doi lua chon tai may nguoi choi)
    if GetLocalPlayer() == Player(pid) then
        call ClearSelection()
        call SelectUnit(u, true)
    endif
    set it = null
    set d = null
endfunction

// Ctrl + chuot phai o phu: ban cho cua hang gan Hero nhat (trong 1200)
function wc3mm_InvSellNearest takes integer pid, integer k returns nothing
    local unit u = wc3mm_InvHero(pid)
    if u == null then
        set u = null
        return
    endif
    if UnitItemInSlot(u, k) == null then
        set u = null
        return
    endif
    call wc3mm_InvFindShop(GetUnitX(u), GetUnitY(u), 1200.0, Player(pid))
    if wc3mm_invShopTmp == null then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 5.0, "|cffe8c46a[Kho đồ phụ]|r Không có cửa hàng nào trong khoảng 1200 quanh Hero.")
    else
        call wc3mm_InvSellExt(pid, u, k, wc3mm_invShopTmp)
    endif
    set wc3mm_invShopTmp = null
    call wc3mm_InvRenderLocal(pid)
    set u = null
endfunction

// ---------------------------------------------------------------- tha xuong dat tu kho phu (v6)
// Trong 250 quanh Hero: tha dung diem chuot. Xa hon: tha cach Hero 120 ve phia chuot.
function wc3mm_InvDropExt takes integer pid, unit u, integer k returns nothing
    local item it
    local real hx = GetUnitX(u)
    local real hy = GetUnitY(u)
    local real x = hx
    local real y = hy
    local real dx
    local real dy
    local real dd
    if wc3mm_invMOk[pid] then
        set dx = wc3mm_invMX[pid] - hx
        set dy = wc3mm_invMY[pid] - hy
        set dd = SquareRoot(dx * dx + dy * dy)
        if dd <= 250.0 then
            set x = wc3mm_invMX[pid]
            set y = wc3mm_invMY[pid]
        elseif dd > 0.0 then
            set x = hx + dx / dd * 120.0
            set y = hy + dy / dd * 120.0
        endif
    endif
    set it = UnitRemoveItemFromSlot(u, k)
    if it != null then
        call SetItemVisible(it, true)
        call SetItemPosition(it, x, y)
    endif
    set it = null
endfunction

// Dang cam item o phu + chuot trai ra the gioi: co cua hang gan chuot (250) -> ban, khong thi tha xuong dat
function wc3mm_InvDropOrSellExt takes integer pid returns nothing
    local unit u = wc3mm_invCarryU[pid]
    local integer k = wc3mm_invCarry[pid]
    local item it
    if u == null or k < 6 or GetUnitTypeId(u) == 0 or GetOwningPlayer(u) != Player(pid) then
        call wc3mm_InvClearCarry(pid)
        call wc3mm_InvRenderLocal(pid)
        set u = null
        return
    endif
    set it = UnitItemInSlot(u, k)
    call wc3mm_InvClearCarry(pid)
    if it != null then
        set wc3mm_invShopTmp = null
        if wc3mm_invMOk[pid] then
            call wc3mm_InvFindShop(wc3mm_invMX[pid], wc3mm_invMY[pid], 250.0, Player(pid))
        endif
        if wc3mm_invShopTmp != null then
            call wc3mm_InvSellExt(pid, u, k, wc3mm_invShopTmp)
        else
            call wc3mm_InvDropExt(pid, u, k)
        endif
        set wc3mm_invShopTmp = null
    endif
    call wc3mm_InvRenderLocal(pid)
    set u = null
    set it = null
endfunction

// ---------------------------------------------------------------- xu ly su kien chuot tu DLL (v6: qua dong bo)
//   100 + o : chuot PHAI tren o (0..13)      200 + o : chuot TRAI tren o (0..13)
//   300     : chuot PHAI ngoai cac o         400     : chuot TRAI ra the gioi
//   500 + o : Ctrl + chuot PHAI o phu        900     : DLL khong bam duoc phim Numpad -> UnitUseItem du phong
function wc3mm_InvAct takes integer pid, integer ev returns nothing
    local integer s
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    // v8.17: F7 / F8 dang mo -> bo qua click chuot theo toa do cua DLL len o kho (thanh kho phu dang an); 900 = dung item dang cho
    if ev != 900 and (not wc3mm_uiReady or wc3mm_IsModalOpen(pid)) then
        return
    endif
    if ev >= 100 and ev <= 113 then
        call wc3mm_InvRightSlot(pid, ev - 100)
    elseif ev >= 200 and ev <= 205 then
        set s = ev - 200
        if wc3mm_invCarry[pid] >= 6 then
            set wc3mm_invSuppressClickT = wc3mm_invClock + 0.40
            call wc3mm_InvPlaceAt(pid, s)
        elseif wc3mm_invCarry[pid] >= 0 then
            // dang cam o chinh, bam o chinh khac -> WC3 tu doi cho, chi bo chon
            call wc3mm_InvClearCarry(pid)
            call wc3mm_InvRenderLocal(pid)
        endif
    elseif ev >= 206 and ev <= 213 then
        set s = ev - 200
        if wc3mm_invCarry[pid] >= 0 then
            set wc3mm_invSuppressClickT = wc3mm_invClock + 0.40
            call wc3mm_InvPlaceAt(pid, s)
        endif
    elseif ev == 300 then
        if wc3mm_invCarry[pid] >= 0 then
            call wc3mm_InvClearCarry(pid)
            call wc3mm_InvRenderLocal(pid)
        endif
        call wc3mm_InvPendCancel(pid)
    elseif ev == 400 then
        if wc3mm_invCarry[pid] >= 6 then
            call wc3mm_InvDropOrSellExt(pid)
        endif
    elseif ev >= 506 and ev <= 513 then
        call wc3mm_InvClearCarry(pid)
        call wc3mm_InvSellNearest(pid, ev - 500)
    elseif ev == 900 then
        if wc3mm_invPendHero[pid] != null and wc3mm_invPendPhase[pid] == 2 then
            call UnitUseItem(wc3mm_invPendHero[pid], wc3mm_invPendItem[pid])
        endif
    endif
endfunction

// Goi tai may nguoi choi pid (GetLocalPlayer). Kenh dong bo da san sang -> gui cho moi may; chua -> xu ly tai cho.
function wc3mm_InvSend takes integer pid, integer ev returns nothing
    if wc3mm_invSyncOk[pid] then
        call BlzSendSyncData(wc3mm_INV_SYNC, I2S(ev))
    elseif bj_isSinglePlayer then
        // v8.32 (review #21): chua co sync -> chi chay cuc bo khi choi 1 nguoi (nhieu nguoi: bo qua, tranh lech trang thai)
        call wc3mm_InvAct(pid, ev)
    endif
endfunction

function wc3mm_InvOnSync takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string d = BlzGetTriggerSyncData()
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    if d == "ping" then
        set wc3mm_invSyncOk[pid] = true
    elseif d == "ext" then
        // v8.30: DLL vua san sang sau khi tai save (DLL tu dat lai = BAT) -> gui lai trang thai "Kho phu +chi so" (dong bo moi may)
        if wc3mm_invExtStats then
            call UnitItemInSlot(null, -18023)
        else
            call UnitItemInSlot(null, -18022)
        endif
    elseif wc3mm_invSyncOk[pid] then
        call wc3mm_InvAct(pid, S2I(d))
    endif
endfunction

function wc3mm_InvSyncPing takes nothing returns nothing
    call DestroyTimer(GetExpiredTimer())
    call BlzSendSyncData(wc3mm_INV_SYNC, "ping")
endfunction

// 0.05s, dong bo: trang thai dung item / ban do tu kho phu
function wc3mm_InvUseTick takes nothing returns nothing
    local integer pid = 0
    local unit u
    local item it
    local integer ph
    local integer uo
    local integer co
    loop
        exitwhen pid >= bj_MAX_PLAYERS
        set u = wc3mm_invPendHero[pid]
        if u != null then
            set it = wc3mm_invPendItem[pid]
            set ph = wc3mm_invPendPhase[pid]
            set uo = 852008 + wc3mm_invPendNat[pid]
            set wc3mm_invPendT[pid] = wc3mm_invPendT[pid] + 0.05
            if GetUnitTypeId(u) == 0 then
                call wc3mm_InvPendClear(pid)
            elseif not wc3mm_InvItemAlive(it) or not UnitHasItem(u, it) then
                // thuoc 1 lan da dung het / item bien mat -> tra item bi day ra ve o chinh
                call wc3mm_InvPendFinish(pid)
            elseif GetWidgetLife(u) <= 0.405 then
                call wc3mm_InvPendFinish(pid)
            elseif ph == 1 then
                // cho 50..100ms sau khi doi o (thanh kho chinh cua WC3 da cap nhat) -> bam phim Numpad that cua o ns
                if wc3mm_invPendT[pid] >= 0.10 then
                    set wc3mm_invPendPhase[pid] = 2
                    set wc3mm_invPendKeyT[pid] = wc3mm_invPendT[pid]
                    if GetLocalPlayer() == Player(pid) then
                        if not UnitDropItemSlot(null, null, 7780 + wc3mm_invPendNat[pid]) then
                            call wc3mm_InvSend(pid, 900)
                        endif
                    endif
                endif
            elseif GetItemCharges(it) < wc3mm_invPendChg[pid] and ph < 4 then
                call wc3mm_InvPendMarkUsed(pid)
            elseif ph == 2 then
                if wc3mm_invPendT[pid] - wc3mm_invPendKeyT[pid] >= wc3mm_INV_PEND_DEADLINE then
                    call wc3mm_InvPendFinish(pid)
                endif
            elseif ph == 3 then
                // dang di toi / dang niem: chi tra ve neu Hero dung han (bi ngat) hoac qua lau
                set co = GetUnitCurrentOrder(u)
                if (co == 0 and wc3mm_invPendT[pid] - wc3mm_invPendOrdT[pid] >= 0.50) or wc3mm_invPendT[pid] >= 20.0 then
                    call wc3mm_InvPendFinish(pid)
                endif
            elseif ph == 4 then
                set wc3mm_invPendRet[pid] = wc3mm_invPendRet[pid] - 0.05
                if wc3mm_invPendRet[pid] <= 0.0 then
                    set co = GetUnitCurrentOrder(u)
                    if co == 0 or co != wc3mm_invPendUseOrd[pid] or wc3mm_invPendT[pid] - wc3mm_invPendUseT[pid] >= 12.0 then
                        call wc3mm_InvPendFinish(pid)
                    endif
                endif
            endif
        endif
        set u = wc3mm_invSellHero[pid]
        if u != null then
            set it = wc3mm_invSellItem[pid]
            set wc3mm_invSellT[pid] = wc3mm_invSellT[pid] + 0.05
            if GetUnitTypeId(u) == 0 then
                call wc3mm_InvSellClear(pid)
            elseif wc3mm_invSellPawned[pid] or not wc3mm_InvItemAlive(it) or not UnitHasItem(u, it) then
                // da ban xong -> tra item bi day ra ve o chinh
                if wc3mm_invSellT[pid] >= 0.10 then
                    call wc3mm_InvSellRestore(pid)
                endif
            elseif (wc3mm_invSellT[pid] >= 0.30 and GetUnitCurrentOrder(u) != wc3mm_invSellOrd[pid]) or (wc3mm_invSellT[pid] >= 0.50 and wc3mm_invSellOrd[pid] == 0) then
                // lenh ban bi ngat (Hero di cho khac) -> item ve lai o phu
                call wc3mm_InvSellRestore(pid)
            elseif wc3mm_invSellT[pid] >= 15.0 then
                call wc3mm_InvSellRestore(pid)
            endif
        endif
        set pid = pid + 1
    endloop
    set u = null
    set it = null
endfunction

// ---------------------------------------------------------------- su kien chuot
function wc3mm_InvLeftSlot takes integer pid, integer s returns nothing
    if wc3mm_invCarry[pid] >= 0 then
        call wc3mm_InvPlaceAt(pid, s)
    elseif s >= 6 then
        call wc3mm_InvUseExt(pid, s)
    endif
endfunction

function wc3mm_InvOnClick takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set act = LoadInteger(wc3mm_ht, GetHandleId(f), 0)
    if GetLocalPlayer() == GetTriggerPlayer() then
        call BlzFrameSetEnable(f, false)
        call BlzFrameSetEnable(f, true)
    endif
    // vua doi cho bang bo doc chuot cua DLL -> bo qua click frame di kem (tranh doi 2 lan / dung item nham)
    if wc3mm_invClock < wc3mm_invSuppressClickT then
        set f = null
        return
    endif
    set f = null
    // v8.17: F7 / F8 dang mo -> bo qua click len o kho phu
    if wc3mm_IsModalOpen(pid) then
        return
    endif
    if act >= 600 and act < 600 + wc3mm_INV_EXT then
        call wc3mm_InvLeftSlot(pid, 6 + act - 600)
    elseif act >= 700 and act < 706 then
        if wc3mm_invCarry[pid] >= 0 then
            call wc3mm_InvPlaceAt(pid, act - 700)
        endif
    endif
endfunction

// Nut chuot vua duoc nhan (dong bo cho moi may) - dung de phan biet trai/phai trong FRAMEEVENT_MOUSE_UP
function wc3mm_InvOnMouseDown takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local mousebuttontype b = BlzGetTriggerPlayerMouseButton()
    local real x = BlzGetTriggerPlayerMouseX()
    local real y = BlzGetTriggerPlayerMouseY()
    if x != 0.0 or y != 0.0 then
        set wc3mm_invMX[pid] = x
        set wc3mm_invMY[pid] = y
        set wc3mm_invMOk[pid] = true
    endif
    if b == MOUSE_BUTTON_TYPE_RIGHT then
        set wc3mm_invMBtn[pid] = 2
        // v6: chuot phai khi dang chon muc tieu cho item lay tu kho phu = huy
        call wc3mm_InvPendCancel(pid)
    elseif b == MOUSE_BUTTON_TYPE_LEFT then
        set wc3mm_invMBtn[pid] = 1
    else
        set wc3mm_invMBtn[pid] = 0
    endif
    set wc3mm_invMDownT[pid] = wc3mm_invClock
endfunction

function wc3mm_InvOnMouseUp takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local mousebuttontype b = BlzGetTriggerPlayerMouseButton()
    if b == MOUSE_BUTTON_TYPE_RIGHT then
        set wc3mm_invMBtn[pid] = 2
    elseif b == MOUSE_BUTTON_TYPE_LEFT then
        set wc3mm_invMBtn[pid] = 1
    endif
endfunction

function wc3mm_InvOnFrameMouse takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act
    local integer s = -1
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set act = LoadInteger(wc3mm_ht, GetHandleId(f), 0)
    set f = null
    if act >= 600 and act < 600 + wc3mm_INV_EXT then
        set s = 6 + act - 600
    elseif act >= 700 and act < 706 then
        set s = act - 700
    endif
    // v4: chuot phai duoc xu ly boi bo doc chuot trong DLL (wc3mm_InvPollMouse) -> khong xu ly o day nua
endfunction

function wc3mm_InvOnHover takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act
    local integer s = -1
    local boolean enter
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set act = LoadInteger(wc3mm_ht, GetHandleId(f), 0)
    set enter = BlzGetTriggerFrameEvent() == FRAMEEVENT_MOUSE_ENTER
    set f = null
    if act >= 600 and act < 600 + wc3mm_INV_EXT then
        set s = 6 + act - 600
    elseif act >= 700 and act < 706 then
        set s = act - 700
    endif
    if s < 0 then
        return
    endif
    // v8.17: F7 / F8 dang mo -> khong hien tooltip kho phu
    if enter and wc3mm_IsModalOpen(pid) then
        return
    endif
    if enter then
        set wc3mm_invHovAny[pid] = s
        if s >= 6 then
            set wc3mm_invHov[pid] = s
            call wc3mm_InvShowTip(pid, s)
        endif
    else
        if wc3mm_invHovAny[pid] == s then
            set wc3mm_invHovAny[pid] = -1
        endif
        if wc3mm_invHov[pid] == s then
            set wc3mm_invHov[pid] = -1
            if GetLocalPlayer() == Player(pid) then
                call wc3mm_InvHideTip()
            endif
        endif
    endif
endfunction

// v6: toa do chuot tren the gioi (dong bo) - dung cho tha do / ban do tu kho phu
function wc3mm_InvOnMouseMove takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local real x = BlzGetTriggerPlayerMouseX()
    local real y = BlzGetTriggerPlayerMouseY()
    if x != 0.0 or y != 0.0 then
        set wc3mm_invMX[pid] = x
        set wc3mm_invMY[pid] = y
        set wc3mm_invMOk[pid] = true
    endif
endfunction

function wc3mm_InvOnEsc takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    if wc3mm_invCarry[pid] >= 0 then
        call wc3mm_InvClearCarry(pid)
        call wc3mm_InvRenderLocal(pid)
    endif
    // v6: ESC khi dang chon muc tieu cho item lay tu kho phu = huy, tra item ve
    call wc3mm_InvPendCancel(pid)
endfunction

// v6: item lay tu kho phu da duoc dung that (Blink / thuoc / dich chuyen...)
function wc3mm_InvOnUseItem takes nothing returns nothing
    local unit u = GetTriggerUnit()
    local item it = GetManipulatedItem()
    local integer pid = GetPlayerId(GetOwningPlayer(u))
    if pid >= 0 and pid < bj_MAX_PLAYERS and u != null and it != null then
        if wc3mm_invPendHero[pid] == u and wc3mm_invPendItem[pid] == it then
            call wc3mm_InvPendMarkUsed(pid)
        endif
    endif
    set u = null
    set it = null
endfunction

// v6: item ban tu kho phu da duoc cua hang mua
function wc3mm_InvOnPawn takes nothing returns nothing
    local unit u = GetTriggerUnit()
    local item it = GetManipulatedItem()
    local integer pid = GetPlayerId(GetOwningPlayer(u))
    if pid >= 0 and pid < bj_MAX_PLAYERS and u != null and it != null then
        if wc3mm_invSellHero[pid] == u and wc3mm_invSellItem[pid] == it then
            set wc3mm_invSellPawned[pid] = true
        endif
    endif
    set u = null
    set it = null
endfunction

function wc3mm_InvOnChat takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    if GetEventPlayerChatString() == "-invlog" then
        if wc3mm_InvHero(pid) != null then
            call UnitItemInSlot(wc3mm_InvHero(pid), -18021)
            call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Kho đồ phụ]|r Đã ghi chi tiết 14 ô của Hero vào wc3_inv18.log (thư mục x86 hoặc %TEMP%).")
        endif
        return
    endif
    if wc3mm_InvHero(pid) == null then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 10.0, "|cffe8c46a[Kho đồ phụ]|r Hãy chọn Hero của bạn. Cần nạp |cffffffffwc3_inv18.dll|r (chạy install_inv18.bat rồi mở lại game) để Hero có 14 ô.")
    else
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 15.0, "|cffe8c46a[Kho đồ phụ v6]|r 8 ô phía trên thông tin Hero. Chuột trái: dùng item (Blink/item chọn mục tiêu hiện con trỏ của game). Chuột phải ô rồi chuột trái ô khác: đổi chỗ. Chuột phải ô rồi chuột trái ra đất: thả đồ; chuột trái vào cửa hàng: bán. Ctrl + chuột phải ô phụ: bán cho cửa hàng gần nhất. Gõ -invlog: ghi chi tiết item vào wc3_inv18.log.")
    endif
endfunction

// ---- Tu nhat khi 6 o chinh day: lenh nhat do -> DLL dua vao o 7..14 ----
function wc3mm_InvOnOrder takes nothing returns nothing
    local unit u = GetTriggerUnit()
    local item it = GetOrderTargetItem()
    local integer i = 0
    local integer pid = GetPlayerId(GetOwningPlayer(u))
    local integer oid = GetIssuedOrderId()
    if wc3mm_pkSelf or wc3mm_invSelfOrder then
        set u = null
        set it = null
        return
    endif
    // dang cam item ma ra lenh khac (di chuyen, tan cong...) -> bo chon
    if pid >= 0 and pid < bj_MAX_PLAYERS and wc3mm_invCarry[pid] >= 0 and wc3mm_invCarryU[pid] == u then
        call wc3mm_InvClearCarry(pid)
        call wc3mm_InvRenderLocal(pid)
    endif
    // v6: item dang dung tam tu kho phu
    if pid >= 0 and pid < bj_MAX_PLAYERS and wc3mm_invPendHero[pid] == u and u != null then
        if oid == 852008 + wc3mm_invPendNat[pid] then
            // lenh dung item cua o ns (dung ngay, hoac nguoi choi da chon muc tieu) -> cho USE_ITEM
            if wc3mm_invPendPhase[pid] <= 2 then
                set wc3mm_invPendPhase[pid] = 3
                set wc3mm_invPendOrdT[pid] = wc3mm_invPendT[pid]
            endif
        elseif (wc3mm_invPendPhase[pid] == 2 and wc3mm_invPendT[pid] - wc3mm_invPendKeyT[pid] >= 0.30) or wc3mm_invPendPhase[pid] >= 3 then
            // ra lenh khac (huy chon muc tieu / di chuyen / tan cong...) -> tra item ve kho phu
            call wc3mm_InvPendFinish(pid)
        endif
    endif
    // v8.0: hang doi tu nhat (6 o chinh day -> o phu -> Balo) chuyen sang wc3bp_OnOrder / wc3bp_PkTick
    set u = null
    set it = null
endfunction

function wc3mm_InvPickTick takes nothing returns nothing
    local integer i = 0
    local unit u
    local item it
    local real dx
    local real dy
    local boolean done
    set wc3mm_invClock = wc3mm_invClock + 0.10
    // v6: bo chon item o phu neu da doi unit dang chon qua 0.5s
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if wc3mm_invCarry[i] >= 6 and wc3mm_sel[i] != wc3mm_invCarryU[i] and wc3mm_invClock - wc3mm_invSelT[i] >= 0.50 then
            call wc3mm_InvClearCarry(i)
            call wc3mm_InvRenderLocal(i)
        endif
        set i = i + 1
    endloop
    // v8.0: nhat do khi day 6 o chinh do wc3bp_PkTick (0.05s) xu ly
    set u = null
    set it = null
endfunction

// ---------------------------------------------------------------- tao UI
function wc3mm_InvBuildUI takes nothing returns nothing
    local framehandle g = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local integer k = 0
    local real x
    local real y = -0.003
    local integer ctx
    local framehandle nb
    local real nx
    local real ny
    local real nh
    if wc3mm_uiInventoryTimer != null then
        call DestroyTimer(wc3mm_uiInventoryTimer)
        set wc3mm_uiInventoryTimer = null
    endif
    if wc3mm_invUIReady then
        return
    endif
    // Neu wc3mm_BuildUI chua (hoac khong) nap TOC thi tu nap - goi cho TAT CA nguoi choi
    if not wc3mm_custom then
        set wc3mm_custom = BlzLoadTOCFile("UI\\wc3mm.toc")
    endif
    set wc3mm_invClickTrig = CreateTrigger()
    set wc3mm_invHoverTrig = CreateTrigger()
    set wc3mm_invFrameMouseTrig = CreateTrigger()
    call TriggerAddAction(wc3mm_invClickTrig, function wc3mm_InvOnClick)
    call TriggerAddAction(wc3mm_invHoverTrig, function wc3mm_InvOnHover)
    call TriggerAddAction(wc3mm_invFrameMouseTrig, function wc3mm_InvOnFrameMouse)
    // Thanh nen 1 hang 8 o, ngay tren vien da phia tren khung thong tin Hero
    if wc3mm_custom then
        set wc3mm_invPanel = BlzCreateFrame("WC3MM_Panel", g, 0, 0)
    else
        set wc3mm_invPanel = BlzCreateFrameByType("BACKDROP", "wc3mmInvPanel", g, "EscMenuBackdrop", 0)
    endif
    call BlzFrameSetAbsPoint(wc3mm_invPanel, FRAMEPOINT_BOTTOMLEFT, 0.2180, 0.1425)
    call BlzFrameSetSize(wc3mm_invPanel, 0.2900, 0.0400)
    loop
        exitwhen k >= wc3mm_INV_EXT
        set x = 0.0035 + k * 0.0355
        set ctx = 100 + k
        if wc3mm_custom then
            set wc3mm_invBg[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3mm_invPanel, 0, ctx)
        else
            set wc3mm_invBg[k] = BlzCreateFrameByType("BACKDROP", "wc3mmInvBg", wc3mm_invPanel, "EscMenuBackdrop", 0)
        endif
        call BlzFrameSetPoint(wc3mm_invBg[k], FRAMEPOINT_TOPLEFT, wc3mm_invPanel, FRAMEPOINT_TOPLEFT, x, y)
        call BlzFrameSetSize(wc3mm_invBg[k], 0.034, 0.034)
        call BlzFrameSetEnable(wc3mm_invBg[k], false)
        // icon nam duoi nut bam (BACKDROP khong chan chuot)
        if wc3mm_custom then
            set wc3mm_invIcon[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3mm_invPanel, 0, 200 + k)
        else
            set wc3mm_invIcon[k] = BlzCreateFrameByType("BACKDROP", "wc3mmInvIcon", wc3mm_invPanel, "", 0)
        endif
        call BlzFrameSetAllPoints(wc3mm_invIcon[k], wc3mm_invBg[k])
        call BlzFrameSetEnable(wc3mm_invIcon[k], false)
        call BlzFrameSetVisible(wc3mm_invIcon[k], false)
        // nut bam trong suot phu len ca o (luon hien de bam duoc ca o trong)
        if wc3mm_custom then
            set wc3mm_invBtn[k] = BlzCreateFrame("WC3MM_InvHit", wc3mm_invPanel, 0, 100 + k)
        else
            set wc3mm_invBtn[k] = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3mmInvSlot", wc3mm_invPanel, "ScriptDialogButton", 0)
            call BlzFrameSetAlpha(wc3mm_invBtn[k], 0)
        endif
        call BlzFrameSetAllPoints(wc3mm_invBtn[k], wc3mm_invBg[k])
        call BlzFrameSetText(wc3mm_invBtn[k], "")
        call BlzTriggerRegisterFrameEvent(wc3mm_invClickTrig, wc3mm_invBtn[k], FRAMEEVENT_CONTROL_CLICK)
        call BlzTriggerRegisterFrameEvent(wc3mm_invFrameMouseTrig, wc3mm_invBtn[k], FRAMEEVENT_MOUSE_UP)
        call BlzTriggerRegisterFrameEvent(wc3mm_invHoverTrig, wc3mm_invBtn[k], FRAMEEVENT_MOUSE_ENTER)
        call BlzTriggerRegisterFrameEvent(wc3mm_invHoverTrig, wc3mm_invBtn[k], FRAMEEVENT_MOUSE_LEAVE)
        call SaveInteger(wc3mm_ht, GetHandleId(wc3mm_invBtn[k]), 0, 600 + k)
        // vien sang khi dang cam
        if wc3mm_custom then
            set wc3mm_invSel[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3mm_invPanel, 0, 300 + k)
        else
            set wc3mm_invSel[k] = BlzCreateFrameByType("BACKDROP", "wc3mmInvSel", wc3mm_invPanel, "", 0)
        endif
        call BlzFrameSetTexture(wc3mm_invSel[k], "UI\\wc3mm\\slot_hover.tga", 0, true)
        call BlzFrameSetPoint(wc3mm_invSel[k], FRAMEPOINT_TOPLEFT, wc3mm_invBg[k], FRAMEPOINT_TOPLEFT, -0.002, 0.002)
        call BlzFrameSetPoint(wc3mm_invSel[k], FRAMEPOINT_BOTTOMRIGHT, wc3mm_invBg[k], FRAMEPOINT_BOTTOMRIGHT, 0.002, -0.002)
        call BlzFrameSetEnable(wc3mm_invSel[k], false)
        call BlzFrameSetVisible(wc3mm_invSel[k], false)
        // so luong / charge goc duoi phai
        set wc3mm_invChg[k] = BlzCreateFrameByType("TEXT", "wc3mmInvChg", wc3mm_invPanel, "", 0)
        call BlzFrameSetPoint(wc3mm_invChg[k], FRAMEPOINT_BOTTOMRIGHT, wc3mm_invBg[k], FRAMEPOINT_BOTTOMRIGHT, -0.0025, 0.0025)
        call BlzFrameSetSize(wc3mm_invChg[k], 0.026, 0.011)
        call BlzFrameSetTextAlignment(wc3mm_invChg[k], TEXT_JUSTIFY_BOTTOM, TEXT_JUSTIFY_RIGHT)
        call BlzFrameSetEnable(wc3mm_invChg[k], false)
        call BlzFrameSetText(wc3mm_invChg[k], "")
        set k = k + 1
    endloop
    // 6 o kho chinh: theo doi chuot phai + lop phu khi dang cam
    set k = 0
    loop
        exitwhen k >= 6
        set nb = BlzGetOriginFrame(ORIGIN_FRAME_ITEM_BUTTON, k)
        if nb != null then
            call BlzTriggerRegisterFrameEvent(wc3mm_invFrameMouseTrig, nb, FRAMEEVENT_MOUSE_UP)
            call BlzTriggerRegisterFrameEvent(wc3mm_invHoverTrig, nb, FRAMEEVENT_MOUSE_ENTER)
            call BlzTriggerRegisterFrameEvent(wc3mm_invHoverTrig, nb, FRAMEEVENT_MOUSE_LEAVE)
            call SaveInteger(wc3mm_ht, GetHandleId(nb), 0, 700 + k)
            if wc3mm_custom then
                set wc3mm_invNatSel[k] = BlzCreateFrame("WC3MM_SlotBackdrop", g, 0, 400 + k)
            else
                set wc3mm_invNatSel[k] = BlzCreateFrameByType("BACKDROP", "wc3mmInvNatSel", g, "", 0)
            endif
            call BlzFrameSetTexture(wc3mm_invNatSel[k], "UI\\wc3mm\\slot_hover.tga", 0, true)
            // toa do tuyet doi 4:3 da do chinh xac (khong bam theo ORIGIN_FRAME_ITEM_BUTTON)
            if (k - (k / 2) * 2) == 0 then
                set nx = 0.5130
            else
                set nx = 0.5530
            endif
            if k < 2 then
                set ny = 0.0760
                set nh = 0.0380
            elseif k < 4 then
                set ny = 0.0380
                set nh = 0.0370
            else
                set ny = 0.0020
                set nh = 0.0350
            endif
            call BlzFrameSetAbsPoint(wc3mm_invNatSel[k], FRAMEPOINT_BOTTOMLEFT, nx, ny)
            call BlzFrameSetSize(wc3mm_invNatSel[k], 0.0360, nh)
            call BlzFrameSetEnable(wc3mm_invNatSel[k], false)
            call BlzFrameSetVisible(wc3mm_invNatSel[k], false)
            if wc3mm_custom then
                set wc3mm_invNatOv[k] = BlzCreateFrame("WC3MM_InvHit", g, 0, 400 + k)
            else
                set wc3mm_invNatOv[k] = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3mmInvNatOv", g, "ScriptDialogButton", 0)
                call BlzFrameSetAlpha(wc3mm_invNatOv[k], 0)
            endif
            call BlzFrameSetAbsPoint(wc3mm_invNatOv[k], FRAMEPOINT_BOTTOMLEFT, nx, ny)
            call BlzFrameSetSize(wc3mm_invNatOv[k], 0.0360, nh)
            call BlzFrameSetText(wc3mm_invNatOv[k], "")
            call BlzTriggerRegisterFrameEvent(wc3mm_invClickTrig, wc3mm_invNatOv[k], FRAMEEVENT_CONTROL_CLICK)
            call BlzTriggerRegisterFrameEvent(wc3mm_invFrameMouseTrig, wc3mm_invNatOv[k], FRAMEEVENT_MOUSE_UP)
            call BlzTriggerRegisterFrameEvent(wc3mm_invHoverTrig, wc3mm_invNatOv[k], FRAMEEVENT_MOUSE_ENTER)
            call BlzTriggerRegisterFrameEvent(wc3mm_invHoverTrig, wc3mm_invNatOv[k], FRAMEEVENT_MOUSE_LEAVE)
            call SaveInteger(wc3mm_ht, GetHandleId(wc3mm_invNatOv[k]), 0, 700 + k)
            call BlzFrameSetVisible(wc3mm_invNatOv[k], false)
        endif
        set k = k + 1
    endloop
    // Tooltip rieng, nam phia tren thanh 8 o
    if wc3mm_custom then
        set wc3mm_invTip = BlzCreateFrame("WC3MM_TooltipPanel", g, 0, 0)
        set wc3mm_invTipTitle = BlzCreateFrame("WC3MM_TooltipTitle", wc3mm_invTip, 0, 0)
        set wc3mm_invTipBody = BlzCreateFrame("WC3MM_TooltipBody", wc3mm_invTip, 0, 0)
    else
        set wc3mm_invTip = BlzCreateFrameByType("BACKDROP", "wc3mmInvTip", g, "EscMenuBackdrop", 0)
        set wc3mm_invTipTitle = BlzCreateFrameByType("TEXT", "wc3mmInvTipTitle", wc3mm_invTip, "", 0)
        set wc3mm_invTipBody = BlzCreateFrameByType("TEXT", "wc3mmInvTipBody", wc3mm_invTip, "", 0)
        call BlzFrameSetTextAlignment(wc3mm_invTipTitle, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_LEFT)
        call BlzFrameSetTextAlignment(wc3mm_invTipBody, TEXT_JUSTIFY_TOP, TEXT_JUSTIFY_LEFT)
    endif
    call BlzFrameSetAbsPoint(wc3mm_invTipBody, FRAMEPOINT_BOTTOMLEFT, 0.2280, 0.1900)
    call BlzFrameSetSize(wc3mm_invTipBody, 0.266, 0.0)
    call BlzFrameSetPoint(wc3mm_invTipTitle, FRAMEPOINT_BOTTOMLEFT, wc3mm_invTipBody, FRAMEPOINT_TOPLEFT, 0.0, 0.004)
    call BlzFrameSetSize(wc3mm_invTipTitle, 0.266, 0.018)
    call BlzFrameSetPoint(wc3mm_invTip, FRAMEPOINT_BOTTOMLEFT, wc3mm_invTipBody, FRAMEPOINT_BOTTOMLEFT, -0.012, -0.012)
    call BlzFrameSetPoint(wc3mm_invTip, FRAMEPOINT_TOPRIGHT, wc3mm_invTipTitle, FRAMEPOINT_TOPRIGHT, 0.012, 0.010)
    call BlzFrameSetEnable(wc3mm_invTip, false)
    call BlzFrameSetEnable(wc3mm_invTipTitle, false)
    call BlzFrameSetEnable(wc3mm_invTipBody, false)
    call BlzFrameSetVisible(wc3mm_invTip, false)
    call BlzFrameSetVisible(wc3mm_invPanel, false)
    set wc3mm_invUIReady = true
    set g = null
    set nb = null
endfunction

// Tu theo doi unit dang chon (doc lap voi wc3mm_Init / wc3mm_OnSelect)
function wc3mm_InvOnSelect takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    set wc3mm_sel[pid] = GetTriggerUnit()
    set wc3mm_invSelT[pid] = wc3mm_invClock
    // v6: dang cam item o kho chinh -> bo chon ngay; dang cam o phu -> giu 0.5s (click vao cua hang de ban lam doi lua chon)
    if wc3mm_invCarry[pid] >= 0 and wc3mm_invCarry[pid] < 6 and wc3mm_invCarryU[pid] != GetTriggerUnit() then
        call wc3mm_InvClearCarry(pid)
    endif
endfunction

// v4/v6: doc chuot qua DLL (khong can hook moi). Chay TAI MAY tung nguoi choi.
// UnitDropItemSlot(null, null, 7771) bat bo doc; UnitInventorySize(null) tra ve ma su kien (xem wc3mm_InvAct).
// v6: ma su kien duoc gui qua BlzSendSyncData de moi may cung xu ly (an toan khi choi mang).
function wc3mm_InvPollMouse takes nothing returns nothing
    local integer pid = GetPlayerId(GetLocalPlayer())
    local integer ev
    if wc3mm_InvHero(pid) == null and wc3mm_invCarry[pid] < 0 and wc3mm_invPendHero[pid] == null then
        return
    endif
    call UnitDropItemSlot(null, null, 7771)
    set ev = UnitInventorySize(null)
    // chi gui su kien co tac dung (giam luu luong dong bo khi choi mang)
    if ev == 400 and wc3mm_invCarry[pid] < 6 then
        set ev = 0
    elseif ev >= 200 and ev <= 213 and wc3mm_invCarry[pid] < 0 then
        set ev = 0
    elseif ev == 300 and wc3mm_invCarry[pid] < 0 and wc3mm_invPendHero[pid] == null then
        set ev = 0
    endif
    if ev != 0 then
        call wc3mm_InvSend(pid, ev)
    endif
endfunction

// v6: tu sua chi so dinh ky (dong bo): DLL them lai ability bi mat (bien hinh...), go ability thua
function wc3mm_InvHealTick takes nothing returns nothing
    call UnitItemInSlot(null, -18019)
endfunction

// Tim dong bo cac kho native cua hero trong save vua nap.
function wc3mm_InvRecoverTick takes nothing returns nothing
    local group g = CreateGroup()
    local unit u
    local integer pid = 0
    loop
        exitwhen pid >= bj_MAX_PLAYERS
        call GroupEnumUnitsOfPlayer(g, Player(pid), null)
        loop
            set u = FirstOfGroup(g)
            exitwhen u == null
            call GroupRemoveUnit(g, u)
            if IsUnitType(u, UNIT_TYPE_HERO) then
                call UnitItemInSlot(u, -18024)
            endif
        endloop
        set pid = pid + 1
    endloop
    call DestroyGroup(g)
    set g = null
endfunction

function wc3mm_InvInit takes nothing returns nothing
    local trigger s = CreateTrigger()
    local trigger c = CreateTrigger()
    local trigger o = CreateTrigger()
    local trigger md = CreateTrigger()
    local trigger mu = CreateTrigger()
    local trigger mm = CreateTrigger()
    local trigger e = CreateTrigger()
    local trigger ui = CreateTrigger()
    local trigger pw = CreateTrigger()
    local trigger sy = CreateTrigger()
    local integer i = 0
    // bao DLL (neu co) day la tran moi -> xoa bang o ao cu
    call UnitItemInSlot(null, -18018)
    if wc3mm_ht == null then
        set wc3mm_ht = InitHashtable()
    endif
    if wc3mm_invGrp == null then
        set wc3mm_invGrp = CreateGroup()
    endif
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-bag", true)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-invlog", true)
        call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_ORDER, null)
        call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER, null)
        call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_POINT_ORDER, null)
        call TriggerRegisterPlayerUnitEvent(s, Player(i), EVENT_PLAYER_UNIT_SELECTED, null)
        call TriggerRegisterPlayerUnitEvent(ui, Player(i), EVENT_PLAYER_UNIT_USE_ITEM, null)
        call TriggerRegisterPlayerUnitEvent(pw, Player(i), EVENT_PLAYER_UNIT_PAWN_ITEM, null)
        call TriggerRegisterPlayerEvent(md, Player(i), EVENT_PLAYER_MOUSE_DOWN)
        call TriggerRegisterPlayerEvent(mu, Player(i), EVENT_PLAYER_MOUSE_UP)
        call TriggerRegisterPlayerEvent(mm, Player(i), EVENT_PLAYER_MOUSE_MOVE)
        call BlzTriggerRegisterPlayerKeyEvent(e, Player(i), OSKEY_ESCAPE, 0, true)
        call BlzTriggerRegisterPlayerSyncEvent(sy, Player(i), wc3mm_INV_SYNC, false)
        set wc3mm_invHov[i] = -1
        set wc3mm_invHovAny[i] = -1
        set wc3mm_invCarry[i] = -1
        set wc3mm_invMBtn[i] = 0
        set wc3mm_invPendPhase[i] = 0
        set wc3mm_invMOk[i] = false
        set wc3mm_invSyncOk[i] = false
        set i = i + 1
    endloop
    call TriggerAddAction(c, function wc3mm_InvOnChat)
    call TriggerAddAction(o, function wc3mm_InvOnOrder)
    call TriggerAddAction(s, function wc3mm_InvOnSelect)
    call TriggerAddAction(md, function wc3mm_InvOnMouseDown)
    call TriggerAddAction(mu, function wc3mm_InvOnMouseUp)
    call TriggerAddAction(mm, function wc3mm_InvOnMouseMove)
    call TriggerAddAction(e, function wc3mm_InvOnEsc)
    call TriggerAddAction(ui, function wc3mm_InvOnUseItem)
    call TriggerAddAction(pw, function wc3mm_InvOnPawn)
    call TriggerAddAction(sy, function wc3mm_InvOnSync)
    call TimerStart(CreateTimer(), 0.20, true, function wc3mm_InvRender)
    call TimerStart(CreateTimer(), 0.1, true, function wc3mm_InvPickTick)
    call TimerStart(CreateTimer(), 0.05, true, function wc3mm_InvUseTick)
    call TimerStart(CreateTimer(), 0.5, true, function wc3mm_InvHealTick)
    call TimerStart(CreateTimer(), 2.0, true, function wc3mm_InvRecoverTick)
    call TimerStart(CreateTimer(), 0.03, true, function wc3mm_InvPollMouse)
    // kenh dong bo: moi may gui "ping"; khi nhan duoc thi su kien chuot cua nguoi choi do di qua BlzSendSyncData
    call TimerStart(CreateTimer(), 0.50, false, function wc3mm_InvSyncPing)
    // UI tao sau khi wc3mm_BuildUI da nap TOC (wc3mm_custom)
    set wc3mm_uiInventoryTimer = CreateTimer()
    call TimerStart(wc3mm_uiInventoryTimer, 0.05, false, function wc3mm_InvBuildUI)
    set s = null
    set c = null
    set o = null
    set md = null
    set mu = null
    set mm = null
    set e = null
    set ui = null
    set pw = null
    set sy = null
endfunction

function wc3mm_Init takes nothing returns nothing
    local trigger t = CreateTrigger()
    local trigger c = CreateTrigger()
    local trigger cc = CreateTrigger()
    local trigger cf = CreateTrigger()
    local integer i = 0
    local rect wb = GetWorldBounds()
    set wc3mm_ht = InitHashtable()
    // diem do chi so / xac minh item: goc ngoai cung cua ban do (ngoai vung choi)
    set wc3mm_probeX = GetRectMaxX(wb) - 64.0
    set wc3mm_probeY = GetRectMaxY(wb) - 64.0
    // v8.32: luu bien the gioi cho wc3mm_rs_Init (khong goi GetWorldBounds lan 2 -> khong ro ri rect)
    set wc3mm_worldMinX = GetRectMinX(wb)
    set wc3mm_worldMinY = GetRectMinY(wb)
    set wc3mm_worldMaxX = GetRectMaxX(wb)
    set wc3mm_worldMaxY = GetRectMaxY(wb)
    call RemoveRect(wb)
    set wb = null
    // v8.32 (review #20): nhom dung chung cho wc3mm_GetSel / wc3mm_GetSelRO
    if wc3mm_selGrp == null then
        set wc3mm_selGrp = CreateGroup()
    endif
    call wc3mm_InitCatalog()
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call TriggerRegisterPlayerUnitEvent(t, Player(i), EVENT_PLAYER_UNIT_SELECTED, null)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-mod", false)
        call TriggerRegisterPlayerChatEvent(cc, Player(i), "-cam", false)
        call TriggerRegisterPlayerChatEvent(cf, Player(i), "-nofog", true)
        call TriggerRegisterPlayerChatEvent(cf, Player(i), "-momap", true)
        set wc3mm_noFog[i] = false
        set wc3mm_camDist[i] = 1650.0
        set wc3mm_camLock[i] = false
        set wc3mm_step[i] = 10
        set wc3mm_tab[i] = 1
        set wc3mm_hover[i] = -1
        set wc3mm_utype[i] = 0
        set wc3mm_filt[i * 2] = ""
        set wc3mm_filt[i * 2 + 1] = ""
        set wc3mm_status[i] = ""
        set wc3mm_utilCode[i] = ""
        set i = i + 1
    endloop
    call TriggerAddAction(t, function wc3mm_OnSelect)
    call TriggerAddAction(c, function wc3mm_OnChat)
    call TriggerAddAction(cc, function wc3mm_CamOnChat)
    call TriggerAddAction(cf, function wc3mm_FogOnChat)
    set cf = null
    // v8.25: Super Move toc do (-smove <toc do>, nap wc3mm_smove.pld)
    call ExecuteFunc("wc3mm_SmInit")
    // v8.27: hoi sinh tai vi tri Hero F1 (-respawn / -unrespawn)
    call ExecuteFunc("wc3mm_rs_Init")
    // v8.33: Khong giam vang (No Upkeep), mac dinh BAT cho moi nguoi choi that
    call wc3mm_UpkInit()
    // v8.34: Thu hoach 100 / luot (mac dinh BAT cho nguoi choi that)
    call wc3mm_HvInit()
    // v8.42: Khong gioi han food (mac dinh BAT cho nguoi choi that)
    call wc3mm_NfInit()
    // v8.43: Chon toi da 24 unit (mac dinh BAT)
    call wc3mm_SelInit()
    call wc3mm_InitUI()
    set cc = null
    // wc3mm_InvInit KHONG goi o day: InitBlizzard goi rieng bang ExecuteFunc("wc3mm_InvInit")
    // de Tui +12 luon khoi tao trong thread JASS rieng.
    set t = null
    set c = null
endfunction

//===========================================================================
// v8.3 Khoi dong 1 lan (wc3mm_BootOnce). Binh thuong: cuoi InitBlizzard (nhu cu). Map toi uu (vd LOF World RPG v0.74c)
// chep than InitBlizzard vao main() va goi thang cac ham con -> moc them:
//  - DetectGameStarted (ham con CUOI cua InitBlizzard): khoi dong ngay (wc3mm_BootLate);
//  - ConfigureNeutralVictim / InitQueuedTriggers / InitMapRects: chi hen gio 0s du phong (wc3mm_BootArm) de khong chay
//    truoc InitMapRects / InitBlizzardGlobals (bj_mapInitialPlayableArea, bj_isSinglePlayer...).
// Trong InitBlizzard that (wc3mm_inIB = true) cac moc con bo qua -> thu tu khoi dong y het v8.2.
// Cac moc trong ham blizzard.j goc goi bang ExecuteFunc (ham goc nam TRUOC khoi wc3mm_ trong file).
function wc3mm_BootOnce takes nothing returns nothing
    if wc3mm_booted then
        return
    endif
    set wc3mm_booted = true
    call ExecuteFunc("wc3mm_Init")
    call ExecuteFunc("wc3mm_InvInit")
    call ExecuteFunc("wc3bp_Init")
    call ExecuteFunc("wc3cg_Init")
    call ExecuteFunc("wc3sl_Init")
endfunction

function wc3mm_BootTimer takes nothing returns nothing
    call DestroyTimer(GetExpiredTimer())
    call wc3mm_BootOnce()
endfunction

function wc3mm_BootLate takes nothing returns nothing
    if not wc3mm_inIB then
        call wc3mm_BootOnce()
    endif
endfunction

function wc3mm_BootArm takes nothing returns nothing
    if wc3mm_inIB or wc3mm_booted or wc3mm_bootArmed then
        return
    endif
    set wc3mm_bootArmed = true
    call TimerStart(CreateTimer(), 0.00, false, function wc3mm_BootTimer)
endfunction

//===========================================================================
// wc3mm v8.25 - Super Move: chinh toc do (F7 > Tien ich nut - / + va chat -smove <500..10000>).
// udh_SuperMoveStep[pid] = so don vi nhay moi 0.02s -> toc do = step x 50 don vi/giay (mac dinh 50 = 2500/s).
// Gia tri duoc nho trong CustomMapData\wc3mm_smove.pld (file cuc bo); chi nap lai khi chi co 1 nguoi choi
// (tranh lech dong bo nhieu nguoi). Save game giu nguyen gia tri vi udh_SuperMoveStep nam trong save.
//===========================================================================
function wc3mm_SmSpeed takes integer pid returns integer
    if udh_SuperMoveStep[pid] <= 0. then
        return 2500
    endif
    return R2I(udh_SuperMoveStep[pid] * 50. + 0.5)
endfunction

function wc3mm_SmSave takes integer pid returns nothing
    if GetLocalPlayer() == Player(pid) then
        call PreloadGenClear()
        call PreloadGenStart()
        call Preload("\")\ncall SetPlayerName(Player(27), \"wc3smv" + I2S(wc3mm_SmSpeed(pid)) + "\")\n//")
        call PreloadGenEnd("wc3mm_smove.pld")
    endif
endfunction

function wc3mm_SmSet takes integer pid, integer spd, boolean save returns nothing
    if spd < 500 then
        set spd = 500
    elseif spd > 10000 then
        set spd = 10000
    endif
    set udh_SuperMoveStep[pid] = I2R(spd) / 50.
    if udh_SuperMoveMinDist[pid] <= 0. then
        set udh_SuperMoveMinDist[pid] = 600.
    endif
    if save then
        call wc3mm_SmSave(pid)
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 5.0, "|cffe8c46a[Mod Menu]|r Tốc độ Super Move: |cffffcc00" + I2S(spd) + "|r đơn vị/giây (500 - 10000, mặc định 2500)")
    endif
    if wc3mm_uiReady and wc3mm_open[pid] and wc3mm_tab[pid] == 4 then
        call wc3mm_UtilRender(pid)
    endif
endfunction

function wc3mm_SmStep takes nothing returns nothing
    call wc3mm_SmSet(wc3mm_smReqPid, wc3mm_SmSpeed(wc3mm_smReqPid) + wc3mm_smReqDelta, true)
endfunction

// chat "-smove" / "-smove off" / "-smove <so>". Player(0): udh_OnChat van bat / tat nhu cu, o day chi doi toc do.
// v8.25: udh_* chi nhan lenh cua Player(0) -> map de nguoi choi o slot khac (vd Darky LE) thi -smove khong chay;
// voi pid != 0 wc3mm tu bat / tat bang chinh udh_SetSuperMove.
function wc3mm_SmOnChat takes nothing returns nothing
    local string s = GetEventPlayerChatString()
    local player p = GetTriggerPlayer()
    local integer pid = GetPlayerId(p)
    local string arg = ""
    local integer v
    if s != "-smove" and SubString(s, 0, 7) != "-smove " then
        set s = null
        set p = null
        return
    endif
    if StringLength(s) > 7 then
        set arg = SubString(s, 7, StringLength(s))
    endif
    if pid != 0 then
        call udh_SetSuperMove(p, pid, arg == "off")
    endif
    set v = S2I(arg)
    if v > 0 then
        call wc3mm_SmSet(pid, v, true)
    elseif wc3mm_uiReady and wc3mm_open[pid] and wc3mm_tab[pid] == 4 then
        call wc3mm_UtilRender(pid)
    endif
    set s = null
    set arg = null
    set p = null
endfunction

function wc3mm_SmHuman takes integer i returns boolean
    return GetPlayerController(Player(i)) == MAP_CONTROL_USER and GetPlayerSlotState(Player(i)) == PLAYER_SLOT_STATE_PLAYING
endfunction

function wc3mm_SmLoad takes nothing returns nothing
    local integer i = 0
    local integer n = 0
    local integer who = -1
    local string old
    local string s
    call DestroyTimer(GetExpiredTimer())
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if udh_SuperMoveStep[i] <= 0. then
            set udh_SuperMoveStep[i] = 50.
        endif
        if udh_SuperMoveMinDist[i] <= 0. then
            set udh_SuperMoveMinDist[i] = 600.
        endif
        if wc3mm_SmHuman(i) then
            set n = n + 1
            set who = i
        endif
        set i = i + 1
    endloop
    if n != 1 then
        return
    endif
    set old = GetPlayerName(Player(27))
    call Preloader("wc3mm_smove.pld")
    set s = GetPlayerName(Player(27))
    if s != old then
        call SetPlayerName(Player(27), old)
    endif
    if SubString(s, 0, 6) == "wc3smv" then
        set i = S2I(SubString(s, 6, StringLength(s)))
        if i >= 500 and i <= 10000 then
            call wc3mm_SmSet(who, i, false)
        endif
    endif
    set old = null
    set s = null
endfunction

function wc3mm_SmInit takes nothing returns nothing
    local trigger t = CreateTrigger()
    local trigger o = CreateTrigger()
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if wc3mm_SmHuman(i) then
            call TriggerRegisterPlayerChatEvent(t, Player(i), "-smove", false)
            // Player(0) da co udh_InitTrig_SuperMove; cac slot khac dung chung udh_OnPointOrder / udh_SuperMoveTick
            if i != 0 then
                call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_POINT_ORDER, null)
            endif
        endif
        set i = i + 1
    endloop
    call TriggerAddAction(t, function wc3mm_SmOnChat)
    call TriggerAddAction(o, function udh_OnPointOrder)
    // sau udh_InitTrig_SuperMove (dat step 50) moi nap gia tri da luu
    call TimerStart(CreateTimer(), 0.50, false, function wc3mm_SmLoad)
    set t = null
    set o = null
endfunction

function wc3sl_ResetMM takes nothing returns nothing
    local integer i
    // v8.56: framehandle cu (luu trong save) khong dung duoc sau khi tai -> crash ACCESS_VIOLATION o NfHud 0.03s
    set wc3mm_nfSupplyF = null
    if wc3mm_uiMenuTimer != null then
        call DestroyTimer(wc3mm_uiMenuTimer)
        set wc3mm_uiMenuTimer = null
    endif
    if wc3mm_uiInventoryTimer != null then
        call DestroyTimer(wc3mm_uiInventoryTimer)
        set wc3mm_uiInventoryTimer = null
    endif
    if wc3mm_clickTrig != null then
        call DestroyTrigger(wc3mm_clickTrig)
        set wc3mm_clickTrig = null
    endif
    if wc3mm_editTrig != null then
        call DestroyTrigger(wc3mm_editTrig)
        set wc3mm_editTrig = null
    endif
    if wc3mm_hoverTrig != null then
        call DestroyTrigger(wc3mm_hoverTrig)
        set wc3mm_hoverTrig = null
    endif
    if wc3mm_invClickTrig != null then
        call DestroyTrigger(wc3mm_invClickTrig)
        set wc3mm_invClickTrig = null
    endif
    if wc3mm_invFrameMouseTrig != null then
        call DestroyTrigger(wc3mm_invFrameMouseTrig)
        set wc3mm_invFrameMouseTrig = null
    endif
    if wc3mm_invHoverTrig != null then
        call DestroyTrigger(wc3mm_invHoverTrig)
        set wc3mm_invHoverTrig = null
    endif
    set wc3mm_panel = null
    set wc3mm_header = null
    set wc3mm_title = null
    set wc3mm_statBox = null
    set wc3mm_listBox = null
    set wc3mm_filterEdit = null
    set wc3mm_ownerBtn = null
    set wc3mm_stepBtn = null
    set wc3mm_pageTxt = null
    set wc3mm_statusTxt = null
    set wc3mm_tipBox = null
    set wc3mm_tipIcon = null
    set wc3mm_tipTitle = null
    set wc3mm_tipBody = null
    set wc3mm_typeBtn = null
    set wc3mm_scanBtn = null
    set wc3mm_invPanel = null
    set wc3mm_invTip = null
    set wc3mm_invTipTitle = null
    set wc3mm_invTipBody = null
    set wc3mm_utilBox = null
    set wc3mm_utilRevBtn = null
    set wc3mm_utilSmBtn = null
    set wc3mm_utilSmSpdTxt = null
    set wc3mm_utilPullTxt = null
    set wc3mm_utilCreateEdit = null
    set wc3mm_utilRsTxt = null
    set wc3mm_uCtrlBtn = null
    set wc3mm_cgPanel = null
    set wc3mm_utilExtStatBtn = null
    set wc3mm_utilCamTxt = null
    set wc3mm_utilCamLockBtn = null
    set wc3mm_bpPanel = null
    set wc3mm_utilFogBtn = null
    set wc3mm_utilUpkBtn = null
    set wc3mm_utilHvBtn = null
    set wc3mm_utilHvTxt = null
    set wc3mm_utilHvAddTxt = null
    set wc3mm_utilFastBtn = null
    set wc3mm_utilNfBtn = null
    set wc3mm_utilKcBtn = null
    set wc3mm_utilSelBtn = null
    set wc3mm_utilKhoBtn = null
    set wc3mm_utilBaloBtn = null
    set wc3mm_utilCdBtn = null
    set wc3mm_utilHpBtn = null
    set wc3mm_utilHkBtn = null
    set wc3mm_utilQcBtn = null
    set wc3mm_utilHkTxt = null
    set i = 1
    loop
        exitwhen i >= 5
        set wc3mm_tabBtn[i] = null
        set wc3mm_tabOn[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= 10
        set wc3mm_statTxt[i] = null
        set wc3mm_statVal[i] = null
        set wc3mm_statEdit[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= 40
        set wc3mm_slotBg[i] = null
        set wc3mm_slotBtn[i] = null
        set wc3mm_slotIcon[i] = null
        set wc3mm_slotIconP[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= wc3mm_INV_EXT
        set wc3mm_invBtn[i] = null
        set wc3mm_invIcon[i] = null
        set wc3mm_invBg[i] = null
        set wc3mm_invSel[i] = null
        set wc3mm_invChg[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= 6
        set wc3mm_invNatOv[i] = null
        set wc3mm_invNatSel[i] = null
        set i = i + 1
    endloop
    set wc3mm_custom = false
    set wc3mm_invUIReady = false
    set wc3mm_invShown = false
    set wc3mm_invSuppressClickT = 0.0
    set i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set wc3mm_open[i] = false
        set wc3mm_hover[i] = -1
        set wc3mm_keyHeld[i] = false
        set wc3mm_invHov[i] = -1
        set wc3mm_invHovAny[i] = -1
        set wc3mm_invMBtn[i] = 0
        set wc3mm_invMOk[i] = false
        // Carry only selects an item in its existing slot.
        call wc3mm_InvClearCarry(i)
        set wc3mm_bpOpen[i] = false
        set wc3mm_cgOpen[i] = false
        // v8.30: chuoi loc Item / Unit tu save -> chuoi moi (xem wc3mm_FreshStr)
        set wc3mm_filt[i * 2] = wc3mm_FreshStr(wc3mm_filt[i * 2])
        set wc3mm_filt[i * 2 + 1] = wc3mm_FreshStr(wc3mm_filt[i * 2 + 1])
        set wc3mm_status[i] = wc3mm_FreshStr(wc3mm_status[i])
        set wc3mm_utilCode[i] = wc3mm_FreshStr(wc3mm_utilCode[i])
        set i = i + 1
    endloop
endfunction

function wc3mm_InvDraw takes nothing returns nothing
    local integer pid = GetPlayerId(GetLocalPlayer())
    local unit u
    local item it
    local integer k = 0
    local boolean show
    local string ic
    local integer carry
    if not wc3mm_invUIReady then
        return
    endif
    // Called by the guarded render tick or after rebuilding the new frames.
    set u = wc3mm_InvHero(pid)
    set show = u != null
    // v8.17: F7 / F8 dang mo -> an thanh kho phu 8 o (tick 0.20s khong duoc hien lai)
    if show and wc3mm_IsModalOpen(pid) then
        set show = false
    endif
    if show != wc3mm_invShown then
        set wc3mm_invShown = show
        call BlzFrameSetVisible(wc3mm_invPanel, show)
        if not show then
            call wc3mm_InvHideTip()
        endif
    endif
    if not show then
        return
    endif
    set carry = wc3mm_invCarry[pid]
    if wc3mm_invCarryU[pid] != u then
        set carry = -1
    endif
    loop
        exitwhen k >= wc3mm_INV_EXT
        set it = UnitItemInSlot(u, 6 + k)
        if it == null then
            call BlzFrameSetVisible(wc3mm_invIcon[k], false)
            call BlzFrameSetText(wc3mm_invChg[k], "")
        else
            set ic = wc3mm_InvItemIcon(it)
            call BlzFrameSetTexture(wc3mm_invIcon[k], ic, 0, true)
            call BlzFrameSetVisible(wc3mm_invIcon[k], true)
            if GetItemCharges(it) > 0 then
                call BlzFrameSetText(wc3mm_invChg[k], I2S(GetItemCharges(it)))
            else
                call BlzFrameSetText(wc3mm_invChg[k], "")
            endif
        endif
        call BlzFrameSetVisible(wc3mm_invSel[k], carry == 6 + k)
        set k = k + 1
    endloop
    // lop phu tren 6 o kho chinh: chi bat khi dang cam item (de chuot trai = doi cho, khong dung item)
    set k = 0
    loop
        exitwhen k >= 6
        call BlzFrameSetVisible(wc3mm_invNatOv[k], carry >= 6)
        call BlzFrameSetVisible(wc3mm_invNatSel[k], carry == k)
        set k = k + 1
    endloop
    if wc3mm_invHov[pid] >= 6 then
        call wc3mm_InvShowTip(pid, wc3mm_invHov[pid])
    endif
    set u = null
    set it = null
endfunction
