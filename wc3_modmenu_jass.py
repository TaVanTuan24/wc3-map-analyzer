# -*- coding: utf-8 -*-
"""wc3_modmenu_jass.py - Mau JASS cho Mod Menu (wc3_modmenu.py sinh code tu day).

Bo cuc code sinh ra (moi ten deu co tien to wc3mm_, dat ngay truoc "function main"):
  A  (chung)   danh muc item/unit (chia chunk, nap bang ExecuteFunc), loc/tim kiem (chunk), unit dang chon, chi so
  B1 (phien ban) Msg / Render / Open / Close / Toggle / Refresh
  C  (chung)   spawn item/unit, sua chi so, chat "-mod ..."
  B2 (phien ban) su kien (Frame UI + phim tat cho 1.31.1; Dialog + ESC cho 1.27), InitUI
  D  (chung)   wc3mm_Init (main() goi bang ExecuteFunc("wc3mm_Init") -> luong moi, khong dinh op-limit cua main)

Token thay the: @@NAME@@ (JASS khong dung ky tu @ nen an toan).
1.27: KHONG dung Blz*, framehandle, toan tu % (kiem tra bang pjass + test).
"""

GLOBALS_COMMON = """\
    // ===== wc3mm: WC3 Mod Menu (@@VERSION_LABEL@@) - sinh tu dong boi WC3 RPG Map Analyzer =====
    hashtable wc3mm_ht = null
    integer wc3mm_iN = 0
    integer array wc3mm_iId
    string array wc3mm_iCode
    string array wc3mm_iName
    string array wc3mm_iKey
    integer wc3mm_uN = 0
    integer array wc3mm_uId
    string array wc3mm_uCode
    string array wc3mm_uName
    string array wc3mm_uKey
    integer array wc3mm_fRes
    integer wc3mm_fN = 0
    string wc3mm_fKey = "#"
    integer wc3mm_fMode = 0
    string wc3mm_fNeedle = ""
    integer wc3mm_fPos = 0
    unit array wc3mm_sel
    boolean array wc3mm_open
    integer array wc3mm_tab
    integer array wc3mm_page
    string array wc3mm_filt
    integer array wc3mm_owner
    integer array wc3mm_step
    string array wc3mm_status
"""

GLOBALS_1311 = """\
    framehandle wc3mm_panel = null
    framehandle wc3mm_title = null
    framehandle wc3mm_statBox = null
    framehandle wc3mm_listBox = null
    framehandle wc3mm_filterEdit = null
    framehandle wc3mm_ownerBtn = null
    framehandle wc3mm_stepBtn = null
    framehandle wc3mm_pageTxt = null
    framehandle wc3mm_statusTxt = null
    framehandle array wc3mm_tabBtn
    framehandle array wc3mm_statTxt
    framehandle array wc3mm_statEdit
    framehandle array wc3mm_rowBtn
    trigger wc3mm_clickTrig = null
    trigger wc3mm_editTrig = null
    boolean array wc3mm_keyHeld
    string array wc3mm_inp
    // ===== end wc3mm =====
"""

GLOBALS_127 = """\
    dialog array wc3mm_dlg
    trigger wc3mm_dlgTrig = null
    integer array wc3mm_sign
    // ===== end wc3mm =====
"""

# ---------------------------------------------------------------------------- A (chung)
CATALOG_HEAD = """\
// ===== wc3mm: WC3 Mod Menu (@@VERSION_LABEL@@) - sinh tu dong, khong sua tay =====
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

"""

CORE_A = """\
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
    local integer e = wc3mm_fPos + @@FCHUNK@@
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
        set wc3mm_fPos = wc3mm_fPos + @@FCHUNK@@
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
    local string cs = "@@CHARSET@@"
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
        return "@@T_NO_UNIT@@"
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
    return "@@T_OWNER_PLAYER@@"
endfunction

// chi so: 0 HP toi da, 1 Mana toi da, 2 sat thuong co ban, 3 hoi don (s), 4 giap, 5 toc do chay,
//         6 STR, 7 AGI, 8 INT, 9 Level (Hero), 10 HP hien tai, 11 Mana hien tai
function wc3mm_StatName takes integer idx returns string
    if idx == 0 then
        return "@@T_S0@@"
    elseif idx == 1 then
        return "@@T_S1@@"
    elseif idx == 2 then
        return "@@T_S2@@"
    elseif idx == 3 then
        return "@@T_S3@@"
    elseif idx == 4 then
        return "@@T_S4@@"
    elseif idx == 5 then
        return "@@T_S5@@"
    elseif idx == 6 then
        return "STR"
    elseif idx == 7 then
        return "AGI"
    elseif idx == 8 then
        return "INT"
    elseif idx == 9 then
        return "Level"
    elseif idx == 10 then
        return "@@T_S10@@"
    endif
    return "@@T_S11@@"
endfunction

function wc3mm_IsHeroStat takes integer idx returns boolean
    return idx >= 6 and idx <= 9
endfunction

function wc3mm_StatOk takes unit u, integer idx returns boolean
    if u == null or idx < 0 or idx > 11 then
        return false
    endif
@@STATOK_EXTRA@@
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
@@GETSTAT_EXTRA@@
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
@@SETSTAT_EXTRA@@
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

"""

GETSTAT_1311 = """\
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
    endif"""

SETSTAT_1311 = """\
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
    endif"""

STATOK_127 = """\
    if idx <= 4 then
        return false
    endif"""

# ---------------------------------------------------------------------------- C (chung)
CORE_C = """\
function wc3mm_SpawnItem takes integer pid, integer idx returns nothing
    if wc3mm_GetSel(pid) == null then
        call wc3mm_Msg(pid, "@@T_NEED_UNIT@@")
        return
    endif
    if idx < 0 or idx >= wc3mm_iN then
        return
    endif
    call CreateItem(wc3mm_iId[idx], GetUnitX(wc3mm_sel[pid]), GetUnitY(wc3mm_sel[pid]))
    call wc3mm_Msg(pid, "@@T_ITEM_DONE@@ " + wc3mm_iName[idx] + " [" + wc3mm_iCode[idx] + "]")
endfunction

function wc3mm_SpawnUnit takes integer pid, integer idx returns nothing
    if wc3mm_GetSel(pid) == null then
        call wc3mm_Msg(pid, "@@T_NEED_UNIT@@")
        return
    endif
    if idx < 0 or idx >= wc3mm_uN then
        return
    endif
    call CreateUnit(wc3mm_OwnerP(pid), wc3mm_uId[idx], GetUnitX(wc3mm_sel[pid]), GetUnitY(wc3mm_sel[pid]), bj_UNIT_FACING)
    call wc3mm_Msg(pid, "@@T_UNIT_DONE@@ " + wc3mm_uName[idx] + " [" + wc3mm_uCode[idx] + "] - " + wc3mm_OwnerName(pid))
endfunction

function wc3mm_ApplyStat takes integer pid, integer idx, real v returns nothing
    if wc3mm_GetSel(pid) == null then
        call wc3mm_Msg(pid, "@@T_NEED_UNIT@@")
        return
    endif
    if not wc3mm_StatOk(wc3mm_sel[pid], idx) then
        if wc3mm_IsHeroStat(idx) then
            call wc3mm_Msg(pid, wc3mm_StatName(idx) + ": @@T_NOT_HERO@@")
        else
            call wc3mm_Msg(pid, wc3mm_StatName(idx) + ": @@T_NEED_1311@@")
        endif
        return
    endif
    call wc3mm_SetStat(wc3mm_sel[pid], idx, v)
    call wc3mm_Msg(pid, wc3mm_StatName(idx) + " = " + wc3mm_StatFmt(idx, wc3mm_GetStat(wc3mm_sel[pid], idx)))
    call wc3mm_Refresh(pid)
endfunction

function wc3mm_StepStat takes integer pid, integer idx, integer dir returns nothing
    if wc3mm_GetSel(pid) == null then
        call wc3mm_Msg(pid, "@@T_NEED_UNIT@@")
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
        return @@HP_IDX@@
    elseif c == "mp" or c == "mana" then
        return @@MP_IDX@@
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
        call wc3mm_Msg(pid, "@@T_OWNER@@: " + wc3mm_OwnerName(pid))
        call wc3mm_Refresh(pid)
        return
    endif
    set idx = wc3mm_StatIdx(cmd)
    if idx >= 0 then
        if StringLength(arg) == 0 then
            call wc3mm_Msg(pid, "@@T_NEED_VALUE@@")
            return
        endif
        call wc3mm_ApplyStat(pid, idx, S2R(arg))
        return
    endif
    call wc3mm_Msg(pid, "@@T_HELP@@")
endfunction

function wc3mm_OnSelect takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    set wc3mm_sel[pid] = GetTriggerUnit()
    if wc3mm_open[pid] then
        call wc3mm_Refresh(pid)
    endif
endfunction

"""

# ---------------------------------------------------------------------------- D (chung)
CORE_D = """\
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
        set wc3mm_tab[i] = @@START_TAB@@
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
// ===== end wc3mm =====

"""

# ---------------------------------------------------------------------------- 1.31.1 Frame UI
B1_1311 = """\
function wc3mm_Msg takes integer pid, string s returns nothing
    set wc3mm_status[pid] = s
    if wc3mm_statusTxt != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_statusTxt, s)
    endif
    if not wc3mm_open[pid] then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "[Mod Menu] " + s)
    endif
endfunction

function wc3mm_RenderStats takes integer pid returns nothing
    local unit u = wc3mm_GetSel(pid)
    local integer r = 0
    local string s
    loop
        exitwhen r > 9
        if u == null then
            set s = wc3mm_StatName(r) + ": -"
        elseif wc3mm_StatOk(u, r) then
            set s = wc3mm_StatName(r) + ": " + wc3mm_StatFmt(r, wc3mm_GetStat(u, r))
        else
            set s = wc3mm_StatName(r) + ": @@T_HERO_ONLY@@"
        endif
        if GetLocalPlayer() == Player(pid) then
            call BlzFrameSetText(wc3mm_statTxt[r], s)
        endif
        set r = r + 1
    endloop
    set s = "@@T_STEP@@: " + I2S(wc3mm_step[pid])
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_stepBtn, s)
    endif
    set u = null
endfunction

function wc3mm_RenderList takes integer pid returns nothing
    local integer mode = wc3mm_tab[pid] - 2
    local integer cnt
    local integer pages
    local integer k = 0
    local integer idx
    local string s
    local boolean vis
    if mode < 0 then
        return
    endif
    set cnt = wc3mm_ListCount(pid, mode)
    set pages = (cnt + 9) / 10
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
        exitwhen k >= 10
        set vis = wc3mm_page[pid] * 10 + k < cnt
        set s = ""
        if vis then
            set idx = wc3mm_ListIdx(pid, mode, wc3mm_page[pid] * 10 + k)
            if mode == 0 then
                set s = "[" + wc3mm_iCode[idx] + "] " + wc3mm_iName[idx]
            else
                set s = "[" + wc3mm_uCode[idx] + "] " + wc3mm_uName[idx]
            endif
        endif
        if GetLocalPlayer() == Player(pid) then
            call BlzFrameSetText(wc3mm_rowBtn[k], s)
            call BlzFrameSetVisible(wc3mm_rowBtn[k], vis)
        endif
        set k = k + 1
    endloop
    set s = "@@T_PAGE@@ " + I2S(wc3mm_page[pid] + 1) + "/" + I2S(pages) + "  (" + I2S(cnt) + " @@T_RESULTS@@)"
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_pageTxt, s)
    endif
    set s = "@@T_OWNER@@: " + wc3mm_OwnerName(pid)
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_ownerBtn, s)
        call BlzFrameSetVisible(wc3mm_ownerBtn, mode == 1)
    endif
endfunction

function wc3mm_Render takes integer pid returns nothing
    local integer tab = wc3mm_tab[pid]
    local string t
    local string a = "@@T_TAB_STATS@@"
    local string b = "Item"
    local string c = "Unit"
    if wc3mm_panel == null then
        return
    endif
    set t = "Mod Menu - " + wc3mm_UnitLabel(wc3mm_GetSel(pid)) + "   (@@HOTKEY@@ / -mod)"
    if tab == 1 then
        set a = "> " + a + " <"
    elseif tab == 2 then
        set b = "> " + b + " <"
    else
        set c = "> " + c + " <"
    endif
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3mm_title, t)
        call BlzFrameSetText(wc3mm_tabBtn[1], a)
        call BlzFrameSetText(wc3mm_tabBtn[2], b)
        call BlzFrameSetText(wc3mm_tabBtn[3], c)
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
        call wc3mm_Msg(pid, "@@T_UI_NOT_READY@@")
        return
    endif
    set wc3mm_open[pid] = true
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3mm_panel, true)
    endif
    call wc3mm_SetTab(pid, tab)
endfunction

function wc3mm_Close takes integer pid returns nothing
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

"""

B2_1311 = """\
function wc3mm_ApplyInput takes integer pid, integer r returns nothing
    local string s = wc3mm_inp[pid * 10 + r]
    if s == null or StringLength(s) == 0 then
        call wc3mm_Msg(pid, "@@T_TYPE_VALUE@@")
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
    elseif act >= 200 and act < 210 and mode >= 0 then
        set i = wc3mm_page[pid] * 10 + act - 200
        if i < wc3mm_ListCount(pid, mode) then
            if mode == 0 then
                call wc3mm_SpawnItem(pid, wc3mm_ListIdx(pid, mode, i))
            else
                call wc3mm_SpawnUnit(pid, wc3mm_ListIdx(pid, mode, i))
            endif
        endif
    elseif act == 300 then
        set wc3mm_page[pid] = wc3mm_page[pid] - 1
        call wc3mm_RenderList(pid)
    elseif act == 301 then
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

function wc3mm_MkBtn takes framehandle parent, string txt, real x, real y, real w, real h, integer act returns framehandle
    local framehandle f = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3mmBtn", parent, "ScriptDialogButton", act)
    call wc3mm_Place(f, x, y, w, h)
    call BlzFrameSetText(f, txt)
    call BlzTriggerRegisterFrameEvent(wc3mm_clickTrig, f, FRAMEEVENT_CONTROL_CLICK)
    call SaveInteger(wc3mm_ht, GetHandleId(f), 0, act)
    return f
endfunction

function wc3mm_MkText takes framehandle parent, string txt, real x, real y, real w, real h returns framehandle
    local framehandle f = BlzCreateFrameByType("TEXT", "wc3mmText", parent, "", 0)
    call wc3mm_Place(f, x, y, w, h)
    call BlzFrameSetEnable(f, false)
    call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_LEFT)
    call BlzFrameSetText(f, txt)
    return f
endfunction

function wc3mm_MkEdit takes framehandle parent, real x, real y, real w, real h, integer act returns framehandle
    local framehandle f = BlzCreateFrameByType("EDITBOX", "wc3mmEdit", parent, "EscMenuEditBoxTemplate", act)
    call wc3mm_Place(f, x, y, w, h)
    call BlzTriggerRegisterFrameEvent(wc3mm_editTrig, f, FRAMEEVENT_EDITBOX_TEXT_CHANGED)
    call BlzTriggerRegisterFrameEvent(wc3mm_editTrig, f, FRAMEEVENT_EDITBOX_ENTER)
    call SaveInteger(wc3mm_ht, GetHandleId(f), 0, act)
    return f
endfunction

function wc3mm_MkBox takes string name returns framehandle
    local framehandle f = BlzCreateFrameByType("FRAME", name, wc3mm_panel, "", 0)
    call wc3mm_Place(f, 0.0, -0.084, 0.50, 0.308)
    call BlzFrameSetLevel(f, 1)
    return f
endfunction

function wc3mm_BuildUI takes nothing returns nothing
    local framehandle g = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local framehandle closeBtn
    local integer r = 0
    local real y
    call DestroyTimer(GetExpiredTimer())
    set wc3mm_clickTrig = CreateTrigger()
    set wc3mm_editTrig = CreateTrigger()
    call TriggerAddAction(wc3mm_clickTrig, function wc3mm_OnClick)
    call TriggerAddAction(wc3mm_editTrig, function wc3mm_OnEdit)
    set wc3mm_panel = BlzCreateFrameByType("BACKDROP", "wc3mmPanel", g, "EscMenuBackdrop", 0)
    call BlzFrameSetAbsPoint(wc3mm_panel, FRAMEPOINT_TOPLEFT, 0.15, 0.575)
    call BlzFrameSetSize(wc3mm_panel, 0.50, 0.44)
    set wc3mm_statBox = wc3mm_MkBox("wc3mmStatBox")
    set wc3mm_listBox = wc3mm_MkBox("wc3mmListBox")
    set wc3mm_title = wc3mm_MkText(wc3mm_panel, "Mod Menu", 0.025, -0.02, 0.41, 0.022)
    set closeBtn = wc3mm_MkBtn(wc3mm_panel, "X", 0.445, -0.016, 0.035, 0.03, 1)
    call BlzFrameSetLevel(closeBtn, 2)
    set wc3mm_tabBtn[1] = wc3mm_MkBtn(wc3mm_panel, "@@T_TAB_STATS@@", 0.025, -0.048, 0.125, 0.032, 2)
    set wc3mm_tabBtn[2] = wc3mm_MkBtn(wc3mm_panel, "Item", 0.155, -0.048, 0.125, 0.032, 3)
    set wc3mm_tabBtn[3] = wc3mm_MkBtn(wc3mm_panel, "Unit", 0.285, -0.048, 0.125, 0.032, 4)
    call BlzFrameSetLevel(wc3mm_tabBtn[1], 2)
    call BlzFrameSetLevel(wc3mm_tabBtn[2], 2)
    call BlzFrameSetLevel(wc3mm_tabBtn[3], 2)
    set closeBtn = null
    loop
        exitwhen r > 9
        set y = -0.088 - r * 0.0265
        set wc3mm_statTxt[r] = wc3mm_MkText(wc3mm_statBox, "", 0.025, y - 0.003, 0.2, 0.02)
        call wc3mm_MkBtn(wc3mm_statBox, "-", 0.228, y, 0.032, 0.026, 100 + r * 10)
        call wc3mm_MkBtn(wc3mm_statBox, "+", 0.262, y, 0.032, 0.026, 101 + r * 10)
        set wc3mm_statEdit[r] = wc3mm_MkEdit(wc3mm_statBox, 0.298, y, 0.09, 0.026, 400 + r)
        call wc3mm_MkBtn(wc3mm_statBox, "@@T_SET@@", 0.392, y, 0.088, 0.026, 102 + r * 10)
        set r = r + 1
    endloop
    set wc3mm_stepBtn = wc3mm_MkBtn(wc3mm_statBox, "@@T_STEP@@: 10", 0.025, -0.358, 0.13, 0.03, 303)
    call wc3mm_MkText(wc3mm_statBox, "@@T_STATS_HINT@@", 0.16, -0.362, 0.32, 0.022)
    call wc3mm_MkText(wc3mm_listBox, "@@T_FILTER@@", 0.025, -0.092, 0.12, 0.022)
    set wc3mm_filterEdit = wc3mm_MkEdit(wc3mm_listBox, 0.145, -0.088, 0.175, 0.03, 500)
    set wc3mm_ownerBtn = wc3mm_MkBtn(wc3mm_listBox, "@@T_OWNER@@", 0.325, -0.088, 0.155, 0.03, 302)
    set r = 0
    loop
        exitwhen r > 9
        set wc3mm_rowBtn[r] = wc3mm_MkBtn(wc3mm_listBox, "", 0.025, -0.122 - r * 0.0235, 0.455, 0.0235, 200 + r)
        set r = r + 1
    endloop
    call wc3mm_MkBtn(wc3mm_listBox, "<< @@T_PREV@@", 0.025, -0.358, 0.1, 0.03, 300)
    set wc3mm_pageTxt = wc3mm_MkText(wc3mm_listBox, "", 0.135, -0.362, 0.235, 0.022)
    call wc3mm_MkBtn(wc3mm_listBox, "@@T_NEXT@@ >>", 0.38, -0.358, 0.1, 0.03, 301)
    set wc3mm_statusTxt = wc3mm_MkText(wc3mm_panel, "", 0.025, -0.395, 0.455, 0.024)
    call BlzFrameSetVisible(wc3mm_listBox, false)
    call BlzFrameSetVisible(wc3mm_panel, false)
    set g = null
endfunction

function wc3mm_InitUI takes nothing returns nothing
    local trigger t = CreateTrigger()
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call BlzTriggerRegisterPlayerKeyEvent(t, Player(i), @@OSKEY@@, 0, true)
        call BlzTriggerRegisterPlayerKeyEvent(t, Player(i), @@OSKEY@@, 0, false)
        set i = i + 1
    endloop
    call TriggerAddAction(t, function wc3mm_OnKey)
    call TimerStart(CreateTimer(), 0.0, false, function wc3mm_BuildUI)
    set t = null
endfunction

"""

# ---------------------------------------------------------------------------- 1.27 Dialog
B1_127 = """\
function wc3mm_Msg takes integer pid, string s returns nothing
    set wc3mm_status[pid] = s
    call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "[Mod Menu] " + s)
endfunction

function wc3mm_DBtn takes integer pid, string txt, integer act returns nothing
    local button b = DialogAddButton(wc3mm_dlg[pid], txt, 0)
    call SaveInteger(wc3mm_ht, GetHandleId(b), 0, act)
    set b = null
endfunction

function wc3mm_DBegin takes integer pid, string m returns nothing
    call DialogDisplay(Player(pid), wc3mm_dlg[pid], false)
    call DialogClear(wc3mm_dlg[pid])
    call DialogSetMessage(wc3mm_dlg[pid], m)
endfunction

function wc3mm_DEnd takes integer pid returns nothing
    set wc3mm_open[pid] = true
    call DialogDisplay(Player(pid), wc3mm_dlg[pid], true)
endfunction

function wc3mm_ShowMain takes integer pid returns nothing
    call wc3mm_DBegin(pid, "Mod Menu - " + wc3mm_UnitLabel(wc3mm_GetSel(pid)))
    call wc3mm_DBtn(pid, "@@T_TAB_STATS@@", 2)
    call wc3mm_DBtn(pid, "Item (" + I2S(wc3mm_iN) + ")", 3)
    call wc3mm_DBtn(pid, "Unit (" + I2S(wc3mm_uN) + ")", 4)
    call wc3mm_DBtn(pid, "@@T_CLOSE@@", 1)
    call wc3mm_DEnd(pid)
endfunction

function wc3mm_StatBtn takes integer pid, integer idx, string sg returns nothing
    local string st = I2S(wc3mm_step[pid])
    if wc3mm_StatOk(wc3mm_sel[pid], idx) then
        call wc3mm_DBtn(pid, wc3mm_StatName(idx) + " " + sg + st + "  (" + wc3mm_StatFmt(idx, wc3mm_GetStat(wc3mm_sel[pid], idx)) + ")", 20 + idx)
    else
        call wc3mm_DBtn(pid, wc3mm_StatName(idx) + " @@T_HERO_ONLY@@", 20 + idx)
    endif
endfunction

function wc3mm_ShowStats takes integer pid returns nothing
    local unit u = wc3mm_GetSel(pid)
    local string m = "Mod Menu - " + wc3mm_UnitLabel(u)
    local string sg = "+"
    if wc3mm_sign[pid] < 0 then
        set sg = "-"
    endif
    if u != null then
        set m = m + "  HP " + I2S(R2I(GetUnitState(u, UNIT_STATE_LIFE))) + "/" + I2S(R2I(GetUnitState(u, UNIT_STATE_MAX_LIFE)))
        set m = m + "  MP " + I2S(R2I(GetUnitState(u, UNIT_STATE_MANA))) + "/" + I2S(R2I(GetUnitState(u, UNIT_STATE_MAX_MANA)))
    endif
    call wc3mm_DBegin(pid, m)
    if u != null then
        call wc3mm_StatBtn(pid, 6, sg)
        call wc3mm_StatBtn(pid, 7, sg)
        call wc3mm_StatBtn(pid, 8, sg)
        call wc3mm_StatBtn(pid, 9, sg)
        call wc3mm_StatBtn(pid, 5, sg)
        call wc3mm_DBtn(pid, "@@T_RESTORE@@", 40)
    endif
    if wc3mm_sign[pid] < 0 then
        call wc3mm_DBtn(pid, "@@T_MODE_MINUS@@", 41)
    else
        call wc3mm_DBtn(pid, "@@T_MODE_PLUS@@", 41)
    endif
    call wc3mm_DBtn(pid, "@@T_STEP@@: " + I2S(wc3mm_step[pid]), 42)
    call wc3mm_DBtn(pid, "@@T_BACK@@", 43)
    call wc3mm_DEnd(pid)
    set u = null
endfunction

function wc3mm_ShowList takes integer pid, integer mode returns nothing
    local integer cnt = wc3mm_ListCount(pid, mode)
    local integer pages = (cnt + 6) / 7
    local integer k = 0
    local integer idx
    local string m
    local string f = wc3mm_filt[pid * 2 + mode]
    if pages < 1 then
        set pages = 1
    endif
    if wc3mm_page[pid] >= pages then
        set wc3mm_page[pid] = pages - 1
    endif
    if wc3mm_page[pid] < 0 then
        set wc3mm_page[pid] = 0
    endif
    if mode == 0 then
        set m = "Item"
    else
        set m = "Unit"
    endif
    set m = m + " - @@T_PAGE@@ " + I2S(wc3mm_page[pid] + 1) + "/" + I2S(pages) + " (" + I2S(cnt) + " @@T_RESULTS@@)"
    if StringLength(f) > 0 then
        set m = m + " - @@T_FILTERED@@: " + f
    endif
    call wc3mm_DBegin(pid, m)
    loop
        exitwhen k >= 7
        exitwhen wc3mm_page[pid] * 7 + k >= cnt
        set idx = wc3mm_ListIdx(pid, mode, wc3mm_page[pid] * 7 + k)
        if mode == 0 then
            call wc3mm_DBtn(pid, "[" + wc3mm_iCode[idx] + "] " + wc3mm_iName[idx], 100 + k)
        else
            call wc3mm_DBtn(pid, "[" + wc3mm_uCode[idx] + "] " + wc3mm_uName[idx], 100 + k)
        endif
        set k = k + 1
    endloop
    if wc3mm_page[pid] > 0 then
        call wc3mm_DBtn(pid, "<< @@T_PREV@@", 30)
    endif
    if wc3mm_page[pid] < pages - 1 then
        call wc3mm_DBtn(pid, "@@T_NEXT@@ >>", 31)
    endif
    if mode == 1 then
        call wc3mm_DBtn(pid, "@@T_OWNER@@: " + wc3mm_OwnerName(pid), 32)
    endif
    if StringLength(f) > 0 then
        call wc3mm_DBtn(pid, "@@T_CLEAR_FILTER@@", 34)
    endif
    call wc3mm_DBtn(pid, "@@T_BACK@@", 33)
    call wc3mm_DEnd(pid)
endfunction

function wc3mm_Render takes integer pid returns nothing
    if wc3mm_tab[pid] == 1 then
        call wc3mm_ShowStats(pid)
    elseif wc3mm_tab[pid] == 2 then
        call wc3mm_ShowList(pid, 0)
    elseif wc3mm_tab[pid] == 3 then
        call wc3mm_ShowList(pid, 1)
    else
        call wc3mm_ShowMain(pid)
    endif
endfunction

function wc3mm_Open takes integer pid, integer tab returns nothing
    set wc3mm_tab[pid] = tab
    set wc3mm_page[pid] = 0
    call wc3mm_Render(pid)
endfunction

function wc3mm_Close takes integer pid returns nothing
    set wc3mm_open[pid] = false
    call DialogDisplay(Player(pid), wc3mm_dlg[pid], false)
endfunction

function wc3mm_Toggle takes integer pid returns nothing
    if wc3mm_open[pid] then
        call wc3mm_Close(pid)
    else
        call wc3mm_Open(pid, 0)
    endif
endfunction

function wc3mm_Refresh takes integer pid returns nothing
    if wc3mm_open[pid] then
        call wc3mm_Render(pid)
    endif
endfunction

"""

B2_127 = """\
function wc3mm_OnDialog takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act = LoadInteger(wc3mm_ht, GetHandleId(GetClickedButton()), 0)
    local integer mode = wc3mm_tab[pid] - 2
    local integer i
    set wc3mm_open[pid] = false
    if act == 1 then
        call wc3mm_Close(pid)
        return
    elseif act >= 2 and act <= 4 then
        call wc3mm_Open(pid, act - 1)
        return
    elseif act == 33 or act == 43 then
        call wc3mm_Open(pid, 0)
        return
    elseif act >= 25 and act <= 29 then
        call wc3mm_StepStat(pid, act - 20, wc3mm_sign[pid])
    elseif act == 40 then
        if wc3mm_GetSel(pid) == null then
            call wc3mm_Msg(pid, "@@T_NEED_UNIT@@")
        else
            call SetUnitState(wc3mm_sel[pid], UNIT_STATE_LIFE, GetUnitState(wc3mm_sel[pid], UNIT_STATE_MAX_LIFE))
            call SetUnitState(wc3mm_sel[pid], UNIT_STATE_MANA, GetUnitState(wc3mm_sel[pid], UNIT_STATE_MAX_MANA))
            call wc3mm_Msg(pid, "@@T_RESTORED@@")
        endif
    elseif act == 41 then
        set wc3mm_sign[pid] = -wc3mm_sign[pid]
    elseif act == 42 then
        set wc3mm_step[pid] = wc3mm_NextStep(wc3mm_step[pid])
    elseif act >= 100 and act < 107 and mode >= 0 then
        set i = wc3mm_page[pid] * 7 + act - 100
        if i < wc3mm_ListCount(pid, mode) then
            if mode == 0 then
                call wc3mm_SpawnItem(pid, wc3mm_ListIdx(pid, mode, i))
            else
                call wc3mm_SpawnUnit(pid, wc3mm_ListIdx(pid, mode, i))
            endif
        endif
    elseif act == 30 then
        set wc3mm_page[pid] = wc3mm_page[pid] - 1
    elseif act == 31 then
        set wc3mm_page[pid] = wc3mm_page[pid] + 1
    elseif act == 32 then
        set wc3mm_owner[pid] = wc3mm_owner[pid] + 1
        if wc3mm_owner[pid] > 2 then
            set wc3mm_owner[pid] = 0
        endif
    elseif act == 34 and mode >= 0 then
        set wc3mm_filt[pid * 2 + mode] = ""
        set wc3mm_page[pid] = 0
    endif
    call wc3mm_Render(pid)
endfunction

function wc3mm_OnEsc takes nothing returns nothing
    call wc3mm_Toggle(GetPlayerId(GetTriggerPlayer()))
endfunction

function wc3mm_InitUI takes nothing returns nothing
    local trigger e = CreateTrigger()
    local integer i = 0
    set wc3mm_dlgTrig = CreateTrigger()
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set wc3mm_dlg[i] = DialogCreate()
        call TriggerRegisterDialogEvent(wc3mm_dlgTrig, wc3mm_dlg[i])
        call TriggerRegisterPlayerEvent(e, Player(i), EVENT_PLAYER_END_CINEMATIC)
        set wc3mm_sign[i] = 1
        set i = i + 1
    endloop
    call TriggerAddAction(wc3mm_dlgTrig, function wc3mm_OnDialog)
    call TriggerAddAction(e, function wc3mm_OnEsc)
    set e = null
endfunction

"""

# Chuoi hien thi trong game (tieng Viet co dau; tuy chon ascii_ui -> bo dau khi font game thieu glyph)
TEXTS = {
    "T_NO_UNIT": "(chưa chọn unit)",
    "T_OWNER_PLAYER": "Người chơi",
    "T_OWNER": "Chủ",
    "T_S0": "HP tối đa",
    "T_S1": "Mana tối đa",
    "T_S2": "Sát thương cơ bản",
    "T_S3": "Tốc độ đánh (hồi đòn, s)",
    "T_S4": "Giáp",
    "T_S5": "Tốc độ chạy",
    "T_S10": "HP hiện tại",
    "T_S11": "Mana hiện tại",
    "T_NEED_UNIT": "Chưa chọn unit - hãy chọn 1 unit trước.",
    "T_ITEM_DONE": "Đã tạo item",
    "T_UNIT_DONE": "Đã tạo unit",
    "T_NOT_HERO": "unit đang chọn không phải Hero.",
    "T_NEED_1311": "cần Warcraft III 1.31.1 (Blz natives), không có trên 1.27.",
    "T_NEED_VALUE": "Thiếu giá trị, ví dụ: -mod str 100",
    "T_HELP": "Lệnh: -mod | -mod stats | -mod item <từ khóa> | -mod unit <từ khóa> | -mod owner | -mod str/agi/int/lvl/ms/hp/mp <số>",
    "T_HERO_ONLY": "(chỉ Hero)",
    "T_STEP": "Bước",
    "T_PAGE": "Trang",
    "T_RESULTS": "kết quả",
    "T_TAB_STATS": "Chỉ số",
    "T_UI_NOT_READY": "Giao diện Mod Menu chưa sẵn sàng, thử lại sau 1 giây.",
    "T_TYPE_VALUE": "Nhập số vào ô trước rồi bấm Đặt (hoặc Enter).",
    "T_SET": "Đặt",
    "T_STATS_HINT": "-/+ theo Bước; nhập số rồi Đặt/Enter",
    "T_FILTER": "Lọc (tên/rawcode):",
    "T_PREV": "Trước",
    "T_NEXT": "Sau",
    "T_CLOSE": "Đóng",
    "T_RESTORE": "Hồi đầy HP & Mana",
    "T_RESTORED": "Đã hồi đầy HP & Mana.",
    "T_MODE_PLUS": "Chế độ: CỘNG (bấm để đổi sang TRỪ)",
    "T_MODE_MINUS": "Chế độ: TRỪ (bấm để đổi sang CỘNG)",
    "T_BACK": "Quay lại",
    "T_FILTERED": "lọc",
    "T_CLEAR_FILTER": "Bỏ lọc",
}
