//===========================================================================
// wc3uv Kho Unit 90 o - v8.8
//  - Nut nho "Kho X/90" ngay tren goc phai khung ky nang (command card) -> bam de mo / dong Kho Unit
//  - 3 trang x 30 o (6 cot x 5 hang), avatar = BlzGetAbilityIcon(loai unit), cap o goc o
//  - Re chuot vao o co unit: bang chi so ben phai (Ten, Cap, HP, Mana, Cong, Toc danh, Tam danh, Giap, Toc chay, do dang mang)
//  - Cat unit that (an + pause + bat tu) -> giu nguyen cap / mau / mana / do / trang thai; bam o = goi ra gan Hero
//  - Nut "Cat dang chon", "Cat tat ca", cong tac "Tu cat (-rev): TAT/BAT" (tu cat unit vua duoc -rev hoi sinh)
//  Moi trang thai doi trong su kien dong bo; ve UI chi trong GetLocalPlayer() == Player(pid). Khong dung BlzFrameSetLevel.
//===========================================================================

function wc3uv_Idx takes integer pid, integer s returns integer
    return pid * wc3uv_SLOTS + s
endfunction

function wc3uv_Msg takes integer pid, string s returns nothing
    set wc3uv_status[pid] = s
    call DisplayTimedTextToPlayer(Player(pid), 0, 0, 5.0, "|cffe8c46a[Kho Unit]|r " + s)
endfunction

// unit con ton tai va con song
function wc3uv_Alive takes unit u returns boolean
    return u != null and GetUnitTypeId(u) != 0 and GetWidgetLife(u) > 0.405
endfunction

function wc3uv_IsStored takes unit u returns boolean
    return u != null and wc3uv_ht != null and LoadBoolean(wc3uv_ht, GetHandleId(u), wc3uv_KEY_STORED)
endfunction

// don o s neu unit trong do da chet / bi map xoa / doi chu. Tra unit con hop le hoac null.
function wc3uv_Get takes integer pid, integer s returns unit
    local integer i = wc3uv_Idx(pid, s)
    local unit u = wc3uv_u[i]
    if u == null then
        return null
    endif
    if not wc3uv_Alive(u) then
        call RemoveSavedBoolean(wc3uv_ht, GetHandleId(u), wc3uv_KEY_STORED)
        set wc3uv_u[i] = null
        set u = null
        return null
    endif
    if GetOwningPlayer(u) != Player(pid) then
        // unit bi doi chu khi dang trong kho: tra lai ban do cho chu moi, khong giu trong kho
        call RemoveSavedBoolean(wc3uv_ht, GetHandleId(u), wc3uv_KEY_STORED)
        set wc3uv_u[i] = null
        call ShowUnit(u, true)
        call PauseUnit(u, false)
        call SetUnitInvulnerable(u, false)
        set u = null
        return null
    endif
    return u
endfunction

function wc3uv_Count takes integer pid returns integer
    local integer s = 0
    local integer n = 0
    loop
        exitwhen s >= wc3uv_SLOTS
        if wc3uv_Get(pid, s) != null then
            set n = n + 1
        endif
        set s = s + 1
    endloop
    return n
endfunction

function wc3uv_FreeSlot takes integer pid returns integer
    local integer s = 0
    loop
        exitwhen s >= wc3uv_SLOTS
        if wc3uv_Get(pid, s) == null then
            return s
        endif
        set s = s + 1
    endloop
    return -1
endfunction

// ---------------------------------------------------------------- dieu kien cat
function wc3uv_IsEligible takes player p, unit u returns boolean
    if u == null or GetUnitTypeId(u) == 0 then
        return false
    endif
    if GetOwningPlayer(u) != p then
        return false
    endif
    if GetWidgetLife(u) <= 0.405 or IsUnitType(u, UNIT_TYPE_DEAD) then
        return false
    endif
    if IsUnitType(u, UNIT_TYPE_STRUCTURE) or IsUnitType(u, UNIT_TYPE_HERO) then
        return false
    endif
    if GetUnitAbilityLevel(u, 'Aloc') > 0 then
        return false
    endif
    if GetUnitTypeId(u) == 'ngme' then
        return false
    endif
    if wc3uv_IsStored(u) then
        return false
    endif
    return true
endfunction

// ---------------------------------------------------------------- cat / goi ra
// Cat unit vao o trong dau tien. false neu khong hop le / kho day.
function wc3uv_StoreUnit takes player p, unit u returns boolean
    local integer pid = GetPlayerId(p)
    local integer s
    if wc3uv_ht == null then
        return false
    endif
    if not wc3uv_IsEligible(p, u) then
        return false
    endif
    set s = wc3uv_FreeSlot(pid)
    if s < 0 then
        return false
    endif
    call IssueImmediateOrder(u, "stop")
    call ShowUnit(u, false)
    call PauseUnit(u, true)
    call SetUnitInvulnerable(u, true)
    set wc3uv_u[wc3uv_Idx(pid, s)] = u
    call SaveBoolean(wc3uv_ht, GetHandleId(u), wc3uv_KEY_STORED, true)
    return true
endfunction

function wc3uv_ReleaseSlot takes player p, integer slot returns boolean
    local integer pid = GetPlayerId(p)
    local integer i = wc3uv_Idx(pid, slot)
    local unit u
    local unit h
    local real hx
    local real hy
    if slot < 0 or slot >= wc3uv_SLOTS then
        return false
    endif
    set u = wc3uv_Get(pid, slot)
    if u == null then
        return false
    endif
    set h = udh_SelectedHeroOf(p)
    if h == null then
        set h = udh_RandomHeroOf(p)
    endif
    if h != null then
        set hx = GetUnitX(h)
        set hy = GetUnitY(h)
    else
        set hx = GetStartLocationX(GetPlayerStartLocation(p))
        set hy = GetStartLocationY(GetPlayerStartLocation(p))
    endif
    call RemoveSavedBoolean(wc3uv_ht, GetHandleId(u), wc3uv_KEY_STORED)
    set wc3uv_u[i] = null
    call ShowUnit(u, true)
    call PauseUnit(u, false)
    call SetUnitInvulnerable(u, false)
    call SetUnitPosition(u, hx + 64.0, hy - 64.0)
    call DestroyEffect(AddSpecialEffect("Abilities\\Spells\\Human\\MassTeleport\\MassTeleportTarget.mdl", GetUnitX(u), GetUnitY(u)))
    set u = null
    set h = null
    return true
endfunction

// v8.41: ly do khong cat duoc (0 = hop le): 1 Hero | 2 cong trinh | 3 khong phai unit cua minh | 4 da chet | 5 unit dac biet (locust / dummy) | 6 da trong kho
function wc3uv_SkipWhy takes player p, unit u returns integer
    if u == null or GetUnitTypeId(u) == 0 then
        return 4
    elseif GetOwningPlayer(u) != p then
        return 3
    elseif GetWidgetLife(u) <= 0.405 or IsUnitType(u, UNIT_TYPE_DEAD) then
        return 4
    elseif IsUnitType(u, UNIT_TYPE_HERO) then
        return 1
    elseif IsUnitType(u, UNIT_TYPE_STRUCTURE) then
        return 2
    elseif GetUnitAbilityLevel(u, 'Aloc') > 0 or GetUnitTypeId(u) == 'ngme' then
        return 5
    elseif wc3uv_IsStored(u) then
        return 6
    endif
    return 0
endfunction

function wc3uv_WhyStr takes integer n, string what returns string
    if n > 0 then
        return ", " + I2S(n) + " " + what
    endif
    return ""
endfunction

// mode 0 = unit dang chon, 1 = tat ca unit cua player
function wc3uv_StoreMany takes integer pid, integer mode returns nothing
    local player p = Player(pid)
    local group g = CreateGroup()
    local unit u
    local integer n = 0
    local integer bad = 0
    local boolean full = false
    local integer nf = 0
    local integer w
    local string why
    local integer array nw
    if mode == 0 then
        call GroupEnumUnitsSelected(g, p, null)
    else
        call GroupEnumUnitsOfPlayer(g, p, null)
    endif
    loop
        set u = FirstOfGroup(g)
        exitwhen u == null
        call GroupRemoveUnit(g, u)
        if wc3uv_IsEligible(p, u) then
            if wc3uv_FreeSlot(pid) < 0 then
                set full = true
                set nf = nf + 1
            elseif wc3uv_StoreUnit(p, u) then
                set n = n + 1
            endif
        else
            set bad = bad + 1
            set w = wc3uv_SkipWhy(p, u)
            set nw[w] = nw[w] + 1
        endif
    endloop
    call DestroyGroup(g)
    set g = null
    // v8.41: cat unit dang chon (nut / phim tat F5): bao so da cat + so bo qua kem ly do
    if mode == 0 and (n > 0 or bad > 0 or nf > 0) then
        set why = wc3uv_WhyStr(nw[1], "Hero") + wc3uv_WhyStr(nw[2], "công trình") + wc3uv_WhyStr(nw[3], "không phải của bạn") + wc3uv_WhyStr(nw[4], "đã chết") + wc3uv_WhyStr(nw[5], "unit đặc biệt") + wc3uv_WhyStr(nw[6], "đã trong kho") + wc3uv_WhyStr(nf, "|cffff7777kho đầy|r")
        if bad + nf > 0 then
            set why = " Bỏ qua " + I2S(bad + nf) + ": " + SubString(why, 2, StringLength(why)) + "."
        endif
        call wc3uv_Msg(pid, "Đã cất " + I2S(n) + " unit vào kho (" + I2S(wc3uv_Count(pid)) + "/90)." + why)
        set why = null
    elseif mode == 0 then
        call wc3uv_Msg(pid, "Chưa chọn unit nào để cất.")
    elseif n > 0 and full then
        call wc3uv_Msg(pid, "Đã cất " + I2S(n) + " unit vào kho. |cffff7777Kho đã đầy|r (" + I2S(wc3uv_Count(pid)) + "/90).")
    elseif n > 0 then
        call wc3uv_Msg(pid, "Đã cất " + I2S(n) + " unit vào kho (" + I2S(wc3uv_Count(pid)) + "/90).")
    elseif full then
        call wc3uv_Msg(pid, "|cffff7777Kho đã đầy|r (90/90).")
    elseif mode == 0 then
        call wc3uv_Msg(pid, "Không có unit hợp lệ đang chọn (chỉ unit phe mình, trừ Hero và công trình).")
    else
        call wc3uv_Msg(pid, "Không có unit hợp lệ để cất.")
    endif
    set p = null
    set u = null
endfunction

// ---------------------------------------------------------------- chuoi chi so
function wc3uv_Fix2 takes real v returns string
    local integer n = R2I(v * 100.0 + 0.5)
    local integer f
    if n < 0 then
        set n = 0
    endif
    set f = n - (n / 100) * 100
    if f < 10 then
        return I2S(n / 100) + ".0" + I2S(f)
    endif
    return I2S(n / 100) + "." + I2S(f)
endfunction

function wc3uv_Fix1 takes real v returns string
    local integer n = R2I(v * 10.0 + 0.5)
    local boolean neg = false
    if n < 0 then
        set neg = true
        set n = -n
    endif
    if neg then
        return "-" + I2S(n / 10) + "." + I2S(n - (n / 10) * 10)
    endif
    return I2S(n / 10) + "." + I2S(n - (n / 10) * 10)
endfunction

function wc3uv_Icon takes unit u returns string
    local string s = BlzGetAbilityIcon(GetUnitTypeId(u))
    if s == null or s == "" then
        set s = "ReplaceableTextures\\CommandButtons\\BTNSelectHeroOn.blp"
    endif
    return s
endfunction

function wc3uv_Stats takes unit u returns string
    local integer w = 0
    local integer base
    local integer dice
    local integer sides
    local integer mn
    local integer mx
    local integer k = 0
    local item it
    local string items = ""
    local string s
    set base = BlzGetUnitBaseDamage(u, 0)
    set dice = BlzGetUnitDiceNumber(u, 0)
    set sides = BlzGetUnitDiceSides(u, 0)
    if base + dice * sides <= 0 and base + dice <= 0 then
        set w = 1
        set base = BlzGetUnitBaseDamage(u, 1)
        set dice = BlzGetUnitDiceNumber(u, 1)
        set sides = BlzGetUnitDiceSides(u, 1)
    endif
    set mn = base + dice
    set mx = base + dice * sides
    if mx < mn then
        set mx = mn
    endif
    set s = "|cffffcc00Cấp:|r " + I2S(GetUnitLevel(u))
    set s = s + "|n|cffffcc00HP:|r " + I2S(R2I(GetWidgetLife(u))) + " / " + I2S(BlzGetUnitMaxHP(u))
    if BlzGetUnitMaxMana(u) > 0 then
        set s = s + "|n|cffffcc00Mana:|r " + I2S(R2I(GetUnitState(u, UNIT_STATE_MANA))) + " / " + I2S(BlzGetUnitMaxMana(u))
    endif
    if mn == mx then
        set s = s + "|n|cffffcc00Công:|r " + I2S(mn)
    else
        set s = s + "|n|cffffcc00Công:|r " + I2S(mn) + " - " + I2S(mx)
    endif
    set s = s + "|n|cffffcc00Tốc đánh:|r " + wc3uv_Fix2(BlzGetUnitAttackCooldown(u, w)) + "s"
    set s = s + "|n|cffffcc00Tầm đánh:|r " + I2S(R2I(BlzGetUnitWeaponRealField(u, UNIT_WEAPON_RF_ATTACK_RANGE, w)))
    set s = s + "|n|cffffcc00Giáp:|r " + wc3uv_Fix1(BlzGetUnitArmor(u))
    set s = s + "|n|cffffcc00Tốc chạy:|r " + I2S(R2I(GetUnitMoveSpeed(u)))
    loop
        exitwhen k >= 6
        set it = UnitItemInSlot(u, k)
        // v8.32: chi ghep khi con cho (ten item cua map co the dai; chuoi >= 1024 byte lam hong file save)
        if it != null and StringLength(items) + StringLength(GetItemName(it)) < 600 then
            if items != "" then
                set items = items + ", "
            endif
            set items = items + GetItemName(it)
        endif
        set k = k + 1
    endloop
    if items != "" then
        // v8.32: ten item cua map co the dai: tong < wc3mm_STR_SAFE
        set items = wc3mm_Fit(items, StringLength(s) + 40)
        set s = s + "|n|cffffcc00Đồ đang mang:|r " + items
    endif
    set it = null
    return s
endfunction

// ---------------------------------------------------------------- ve UI (chi frame cua nguoi choi tai cho)
function wc3uv_DrawToggle takes integer pid returns nothing
    local integer n
    if wc3uv_toggle == null or GetLocalPlayer() != Player(pid) then
        return
    endif
    set n = wc3uv_Count(pid)
    call BlzFrameSetText(wc3uv_toggle, "|cffffd700Kho|r " + I2S(n) + "/90")
    if wc3uv_tipTxt != null then
        call BlzFrameSetText(wc3uv_tipTxt, "Kho Unit (" + I2S(n) + "/90) - Bấm để mở/đóng")
    endif
    set wc3uv_btnCnt[pid] = n
endfunction

function wc3uv_Render takes integer pid returns nothing
    local integer k = 0
    local integer pg
    local integer s
    local integer hv
    local unit u
    if wc3mm_uiReady and GetLocalPlayer() == Player(pid) then
        call wc3uv_DrawToggle(pid)
        if wc3uv_panel != null and wc3uv_open[pid] then
            set pg = wc3uv_page[pid]
            call BlzFrameSetText(wc3uv_title, "KHO UNIT |cffffffff(" + I2S(wc3uv_Count(pid)) + "/90)|r")
            loop
                exitwhen k >= wc3uv_PAGES
                if k == pg then
                    call BlzFrameSetText(wc3uv_pageBtn[k], "|cffffd700Trang " + I2S(k + 1) + "|r")
                else
                    call BlzFrameSetText(wc3uv_pageBtn[k], "Trang " + I2S(k + 1))
                endif
                set k = k + 1
            endloop
            set hv = wc3uv_hov[pid]
            set k = 0
            loop
                exitwhen k >= wc3uv_PER_PAGE
                set s = pg * wc3uv_PER_PAGE + k
                set u = wc3uv_Get(pid, s)
                if u == null then
                    call BlzFrameSetVisible(wc3uv_sIcon[k], false)
                    call BlzFrameSetText(wc3uv_sLvl[k], "")
                else
                    call BlzFrameSetTexture(wc3uv_sIcon[k], wc3uv_Icon(u), 0, true)
                    call BlzFrameSetVisible(wc3uv_sIcon[k], true)
                    call BlzFrameSetText(wc3uv_sLvl[k], "|cffffd700" + I2S(GetUnitLevel(u)) + "|r")
                endif
                call BlzFrameSetVisible(wc3uv_sSel[k], hv == k and u != null)
                set k = k + 1
            endloop
            // bang chi so: o dang re chuot
            set u = null
            if hv >= 0 and hv < wc3uv_PER_PAGE then
                set u = wc3uv_Get(pid, pg * wc3uv_PER_PAGE + hv)
            endif
            if u == null then
                call BlzFrameSetVisible(wc3uv_dIcon, false)
                call BlzFrameSetText(wc3uv_dName, "|cffb8a27aRê chuột vào 1 ô có unit|r")
                call BlzFrameSetText(wc3uv_dBody, "để xem đầy đủ chỉ số.|n|n|cffe8c46aCất đang chọn:|r cất các unit phe mình đang chọn.|n|cffe8c46aCất tất cả:|r cất mọi unit phe mình trên bản đồ (trừ Hero, công trình).|n|cffe8c46aTự cất (-rev):|r unit vừa hồi sinh bởi -rev tự vào kho.")
            else
                call BlzFrameSetTexture(wc3uv_dIcon, wc3uv_Icon(u), 0, true)
                call BlzFrameSetVisible(wc3uv_dIcon, true)
                call BlzFrameSetText(wc3uv_dName, "|cffffd700" + GetUnitName(u) + "|r")
                call BlzFrameSetText(wc3uv_dBody, wc3uv_Stats(u) + "|n|n|cff80ff80Bấm vào ô để gọi unit ra gần Hero|r")
            endif
            if wc3uv_autoRev[pid] then
                call BlzFrameSetText(wc3uv_autoBtn, "|cff80ff80Tự cất (-rev): BẬT|r")
            else
                call BlzFrameSetText(wc3uv_autoBtn, "Tự cất (-rev): TẮT")
            endif
            call BlzFrameSetText(wc3uv_statusTxt, wc3uv_status[pid])
        endif
    endif
    set u = null
endfunction

// Goi tu udh_OnUnitDeath (qua TriggerExecute wc3uv_revTrig) ngay sau khi -rev tao unit hoi sinh
function wc3uv_OnRevived takes nothing returns nothing
    local unit u = wc3uv_revU
    local player p = wc3uv_revP
    local integer pid
    set wc3uv_revU = null
    set wc3uv_revP = null
    if u == null or p == null or wc3uv_ht == null then
        set u = null
        set p = null
        return
    endif
    set pid = GetPlayerId(p)
    if wc3uv_autoRev[pid] and wc3uv_IsEligible(p, u) then
        if wc3uv_StoreUnit(p, u) then
            call wc3uv_Msg(pid, "Unit hồi sinh đã được tự cất vào kho (" + I2S(wc3uv_Count(pid)) + "/90).")
        else
            call wc3uv_Msg(pid, "|cffff7777Kho Unit đầy, unit hồi sinh xuất hiện ngoài bản đồ|r")
        endif
        call wc3uv_Render(pid)
    endif
    set u = null
    set p = null
endfunction

function wc3uv_Refresh takes integer pid returns nothing
    call wc3uv_Render(pid)
endfunction

function wc3uv_RefreshAll takes nothing returns nothing
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if GetLocalPlayer() == Player(i) then
            if wc3uv_btnCnt[i] != wc3uv_Count(i) or wc3uv_open[i] then
                call wc3uv_Render(i)
            endif
        else
            // dong bo: van don cac o co unit da chet / bi xoa
            call wc3uv_Count(i)
        endif
        set i = i + 1
    endloop
endfunction

// ---------------------------------------------------------------- mo / dong
function wc3uv_Close takes integer pid returns nothing
    set wc3uv_open[pid] = false
    set wc3uv_hov[pid] = -1
    if wc3mm_uiReady and wc3uv_panel != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3uv_panel, false)
    endif
endfunction

function wc3uv_Open takes integer pid returns nothing
    if wc3uv_panel == null then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Kho Unit]|r Giao diện chưa sẵn sàng, thử lại sau 1 giây.")
        return
    endif
    // khong chong len F6 / F7 / F8
    if wc3mm_bpOpen[pid] then
        call wc3bp_Close(pid)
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
    set wc3uv_open[pid] = true
    set wc3uv_hov[pid] = -1
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3uv_panel, true)
    endif
    call wc3uv_Render(pid)
    // v8.17: mo Kho Unit da dong F7 / F8 (neu dang mo) -> hien lai kho phu 8 o + nut Balo / Kho Unit
    call wc3mm_SyncModalHudFor(pid)
endfunction

function wc3uv_Toggle takes integer pid returns nothing
    // v8.45: Kho chung BAT -> mo / dong tab Unit cua Kho chung (wc3kc nam sau -> ExecuteFunc)
    if wc3mm_kcOn[pid] and wc3mm_kcReady then
        if wc3uv_open[pid] then
            call wc3uv_Close(pid)
        endif
        set wc3mm_kcReqPid = pid
        set wc3mm_kcReqTab = 0
        call ExecuteFunc("wc3kc_ToggleUI")
        return
    endif
    if wc3uv_open[pid] then
        call wc3uv_Close(pid)
    else
        call wc3uv_Open(pid)
    endif
endfunction

// ---------------------------------------------------------------- su kien (dong bo)
// Ma: 1 dong | 2 nut nho mo/dong | 10..12 trang | 20 cat dang chon | 21 cat tat ca | 22 tu cat (-rev) | 100..129 o
function wc3uv_OnClick takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer a
    local integer s
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set a = LoadInteger(wc3mm_ht, GetHandleId(f), 30)
    if GetLocalPlayer() == GetTriggerPlayer() then
        call BlzFrameSetEnable(f, false)
        call BlzFrameSetEnable(f, true)
    endif
    if a == 2 then
        call wc3uv_Toggle(pid)
    elseif not wc3uv_open[pid] then
        // bo qua
    elseif a == 1 then
        call wc3uv_Close(pid)
    elseif a >= 10 and a < 10 + wc3uv_PAGES then
        set wc3uv_page[pid] = a - 10
        set wc3uv_hov[pid] = -1
    elseif a == 20 then
        call wc3uv_StoreMany(pid, 0)
    elseif a == 21 then
        call wc3uv_StoreMany(pid, 1)
    elseif a == 22 then
        set wc3uv_autoRev[pid] = not wc3uv_autoRev[pid]
        if wc3uv_autoRev[pid] then
            call wc3uv_Msg(pid, "|cff80ff80Tự cất (-rev): BẬT|r - unit hồi sinh bởi -rev sẽ tự vào kho.")
        else
            call wc3uv_Msg(pid, "Tự cất (-rev): TẮT.")
        endif
    elseif a >= 100 and a < 100 + wc3uv_PER_PAGE then
        set s = wc3uv_page[pid] * wc3uv_PER_PAGE + a - 100
        if wc3uv_u[wc3uv_Idx(pid, s)] != null then
            if wc3uv_ReleaseSlot(Player(pid), s) then
                call wc3uv_Msg(pid, "Đã gọi unit ra gần Hero (" + I2S(wc3uv_Count(pid)) + "/90).")
            else
                call wc3uv_Msg(pid, "Unit trong ô này đã mất.")
            endif
            set wc3uv_hov[pid] = -1
        endif
    endif
    call wc3uv_Render(pid)
    set f = null
endfunction

function wc3uv_OnHover takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer a
    local boolean enter
    local integer n
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set a = LoadInteger(wc3mm_ht, GetHandleId(f), 30)
    set enter = BlzGetTriggerFrameEvent() == FRAMEEVENT_MOUSE_ENTER
    set f = null
    if a == 2 then
        if wc3uv_tip != null and GetLocalPlayer() == Player(pid) then
            set n = wc3uv_Count(pid)
            call BlzFrameSetText(wc3uv_tipTxt, "Kho Unit (" + I2S(n) + "/90) - Bấm để mở/đóng")
            call BlzFrameSetVisible(wc3uv_tip, enter and not wc3mm_uvBtnOff[pid] and not wc3mm_IsModalOpen(pid))
        endif
        return
    endif
    if a >= 100 and a < 100 + wc3uv_PER_PAGE then
        if enter then
            set wc3uv_hov[pid] = a - 100
        elseif wc3uv_hov[pid] == a - 100 then
            set wc3uv_hov[pid] = -1
        endif
        call wc3uv_Render(pid)
    endif
endfunction

function wc3uv_OnEsc takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    if not wc3mm_uiReady then
        return
    endif
    if wc3uv_open[pid] then
        call wc3uv_Close(pid)
    endif
endfunction

// v8.11: hien / an nut nho "Kho X/90" theo lua chon F7 cua nguoi choi tai cho (goi o moi may; chi doi frame cuc bo)
function wc3uv_ApplyBtnLocal takes nothing returns nothing
    local integer lp = GetPlayerId(GetLocalPlayer())
    if wc3uv_toggle == null or lp < 0 or lp >= bj_MAX_PLAYERS then
        return
    endif
    // v8.17: F7 / F8 dang mo -> nut van an (bat/tat trong F7 > Tien ich chi doi co; dong F7 moi hien theo co)
    call BlzFrameSetVisible(wc3uv_toggle, (not wc3mm_uvBtnOff[lp]) and (not wc3mm_IsModalOpen(lp)))
    if (wc3mm_uvBtnOff[lp] or wc3mm_IsModalOpen(lp)) and wc3uv_tip != null then
        call BlzFrameSetVisible(wc3uv_tip, false)
    endif
endfunction

// v8.11: bat / tat nut "Kho X/90" cho nguoi choi p (goi trong luong dong bo)
function wc3uv_SetBtnVisible takes player p, boolean on returns nothing
    local integer pid = GetPlayerId(p)
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    set wc3mm_uvBtnOff[pid] = not on
    if GetLocalPlayer() == p then
        call wc3uv_ApplyBtnLocal()
    endif
    if on then
        call wc3uv_Msg(pid, "Nút Kho Unit: |cff00ff00BẬT|r - nút \"Kho X/90\" hiện phía trên minimap (bên trái).")
    else
        call wc3uv_Msg(pid, "Nút Kho Unit: |cffff4040TẮT|r - bật lại trong Menu F7 > Tiện ích.")
    endif
endfunction

// v8.11: dich ExecuteFunc tu F7 (wc3mm_UtilClick act 665)
function wc3uv_BtnToggleReq takes nothing returns nothing
    local integer pid = wc3mm_uvReqPid
    set wc3mm_uvReqPid = -1
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    call wc3uv_SetBtnVisible(Player(pid), wc3mm_uvBtnOff[pid])
endfunction

// 0.25s: don unit chet / bi xoa trong kho, cap nhat nut nho; neu F6 / F7 / F8 vua mo thi dong Kho Unit (khong chong cua so)
function wc3uv_Tick takes nothing returns nothing
    local integer i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if wc3uv_open[i] and (wc3mm_bpOpen[i] or wc3mm_open[i] or wc3mm_cgOpen[i]) then
            call wc3uv_Close(i)
        endif
        set i = i + 1
    endloop
    call wc3uv_RefreshAll()
endfunction

// ---------------------------------------------------------------- tao UI (1 lan, khong doi frame level - crash 1.31.1)
function wc3uv_Place takes framehandle f, real x, real y, real w, real h returns nothing
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3uv_panel, FRAMEPOINT_TOPLEFT, x, y)
    call BlzFrameSetSize(f, w, h)
endfunction

function wc3uv_MkText takes string tpl, string txt, real x, real y, real w, real h returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, wc3uv_panel, 0, 0)
    else
        set f = BlzCreateFrameByType("TEXT", "wc3uvText", wc3uv_panel, "", 0)
        if tpl == "WC3MM_LabelCenter" then
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_CENTER)
        elseif tpl == "WC3MM_TooltipBody" then
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_TOP, TEXT_JUSTIFY_LEFT)
        else
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_LEFT)
        endif
    endif
    call wc3uv_Place(f, x, y, w, h)
    call BlzFrameSetEnable(f, false)
    call BlzFrameSetText(f, txt)
    return f
endfunction

function wc3uv_MkBtn takes string tpl, string txt, real x, real y, real w, real h, integer act returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, wc3uv_panel, 0, 0)
    else
        set f = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3uvBtn", wc3uv_panel, "ScriptDialogButton", 0)
    endif
    call wc3uv_Place(f, x, y, w, h)
    call BlzFrameSetText(f, txt)
    call BlzTriggerRegisterFrameEvent(wc3uv_clickTrig, f, FRAMEEVENT_CONTROL_CLICK)
    call SaveInteger(wc3mm_ht, GetHandleId(f), 30, act)
    return f
endfunction

// 1 o: nen + avatar + nut trong suot (bam / re chuot) + vien re chuot + cap
function wc3uv_MkSlot takes integer k, real x, real y, real sz, integer act returns nothing
    local integer ctx = 9000 + k
    if wc3mm_custom then
        set wc3uv_sBg[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3uv_panel, 0, ctx)
        set wc3uv_sIcon[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3uv_panel, 0, ctx + 1000)
        set wc3uv_sBtn[k] = BlzCreateFrame("WC3MM_InvHit", wc3uv_panel, 0, ctx)
        set wc3uv_sSel[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3uv_panel, 0, ctx + 2000)
    else
        set wc3uv_sBg[k] = BlzCreateFrameByType("BACKDROP", "wc3uvBg", wc3uv_panel, "EscMenuBackdrop", 0)
        set wc3uv_sIcon[k] = BlzCreateFrameByType("BACKDROP", "wc3uvIcon", wc3uv_panel, "", 0)
        set wc3uv_sBtn[k] = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3uvSlot", wc3uv_panel, "ScriptDialogButton", 0)
        call BlzFrameSetAlpha(wc3uv_sBtn[k], 0)
        set wc3uv_sSel[k] = BlzCreateFrameByType("BACKDROP", "wc3uvSel", wc3uv_panel, "", 0)
    endif
    call wc3uv_Place(wc3uv_sBg[k], x, y, sz, sz)
    call BlzFrameSetEnable(wc3uv_sBg[k], false)
    call BlzFrameSetPoint(wc3uv_sIcon[k], FRAMEPOINT_TOPLEFT, wc3uv_sBg[k], FRAMEPOINT_TOPLEFT, 0.002, -0.002)
    call BlzFrameSetPoint(wc3uv_sIcon[k], FRAMEPOINT_BOTTOMRIGHT, wc3uv_sBg[k], FRAMEPOINT_BOTTOMRIGHT, -0.002, 0.002)
    call BlzFrameSetEnable(wc3uv_sIcon[k], false)
    call BlzFrameSetVisible(wc3uv_sIcon[k], false)
    call BlzFrameSetAllPoints(wc3uv_sBtn[k], wc3uv_sBg[k])
    call BlzFrameSetText(wc3uv_sBtn[k], "")
    call BlzTriggerRegisterFrameEvent(wc3uv_clickTrig, wc3uv_sBtn[k], FRAMEEVENT_CONTROL_CLICK)
    call BlzTriggerRegisterFrameEvent(wc3uv_hoverTrig, wc3uv_sBtn[k], FRAMEEVENT_MOUSE_ENTER)
    call BlzTriggerRegisterFrameEvent(wc3uv_hoverTrig, wc3uv_sBtn[k], FRAMEEVENT_MOUSE_LEAVE)
    call SaveInteger(wc3mm_ht, GetHandleId(wc3uv_sBtn[k]), 30, act)
    call BlzFrameSetTexture(wc3uv_sSel[k], "UI\\wc3mm\\slot_hover.tga", 0, true)
    call BlzFrameSetPoint(wc3uv_sSel[k], FRAMEPOINT_TOPLEFT, wc3uv_sBg[k], FRAMEPOINT_TOPLEFT, -0.002, 0.002)
    call BlzFrameSetPoint(wc3uv_sSel[k], FRAMEPOINT_BOTTOMRIGHT, wc3uv_sBg[k], FRAMEPOINT_BOTTOMRIGHT, 0.002, -0.002)
    call BlzFrameSetEnable(wc3uv_sSel[k], false)
    call BlzFrameSetVisible(wc3uv_sSel[k], false)
    set wc3uv_sLvl[k] = BlzCreateFrameByType("TEXT", "wc3uvLvl", wc3uv_panel, "", 0)
    call BlzFrameSetPoint(wc3uv_sLvl[k], FRAMEPOINT_BOTTOMRIGHT, wc3uv_sBg[k], FRAMEPOINT_BOTTOMRIGHT, -0.003, 0.003)
    call BlzFrameSetSize(wc3uv_sLvl[k], sz - 0.008, 0.011)
    call BlzFrameSetTextAlignment(wc3uv_sLvl[k], TEXT_JUSTIFY_BOTTOM, TEXT_JUSTIFY_RIGHT)
    call BlzFrameSetEnable(wc3uv_sLvl[k], false)
    call BlzFrameSetText(wc3uv_sLvl[k], "")
endfunction

// Nut nho "Kho X/90" - v8.12: chuyen sang TREN MINIMAP ben trai, canh phai nut "Balo X/90" (khe 0.004):
// x 0.084..0.150, y 0.1628..0.1848, 0.066 x 0.022 (trong vung 4:3 0..0.8). Tooltip rieng ngay phia tren, can trai theo nut.
function wc3uv_MkToggle takes framehandle g returns nothing
    if wc3mm_custom then
        set wc3uv_toggle = BlzCreateFrame("WC3MM_ActionButton", g, 0, 0)
    else
        set wc3uv_toggle = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3uvToggle", g, "ScriptDialogButton", 0)
    endif
    call BlzFrameSetAbsPoint(wc3uv_toggle, FRAMEPOINT_BOTTOMLEFT, 0.084, 0.1628)
    call BlzFrameSetSize(wc3uv_toggle, 0.066, 0.022)
    call BlzFrameSetText(wc3uv_toggle, "|cffffd700Kho|r 0/90")
    call BlzTriggerRegisterFrameEvent(wc3uv_clickTrig, wc3uv_toggle, FRAMEEVENT_CONTROL_CLICK)
    call BlzTriggerRegisterFrameEvent(wc3uv_hoverTrig, wc3uv_toggle, FRAMEEVENT_MOUSE_ENTER)
    call BlzTriggerRegisterFrameEvent(wc3uv_hoverTrig, wc3uv_toggle, FRAMEEVENT_MOUSE_LEAVE)
    call SaveInteger(wc3mm_ht, GetHandleId(wc3uv_toggle), 30, 2)
    if wc3mm_custom then
        set wc3uv_tip = BlzCreateFrame("WC3MM_TooltipPanel", g, 0, 0)
        set wc3uv_tipTxt = BlzCreateFrame("WC3MM_LabelCenter", wc3uv_tip, 0, 0)
    else
        set wc3uv_tip = BlzCreateFrameByType("BACKDROP", "wc3uvTip", g, "EscMenuBackdrop", 0)
        set wc3uv_tipTxt = BlzCreateFrameByType("TEXT", "wc3uvTipTxt", wc3uv_tip, "", 0)
        call BlzFrameSetTextAlignment(wc3uv_tipTxt, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_CENTER)
    endif
    call BlzFrameSetPoint(wc3uv_tip, FRAMEPOINT_BOTTOMLEFT, wc3uv_toggle, FRAMEPOINT_TOPLEFT, 0.0, 0.0015)
    call BlzFrameSetSize(wc3uv_tip, 0.230, 0.022)
    call BlzFrameSetPoint(wc3uv_tipTxt, FRAMEPOINT_TOPLEFT, wc3uv_tip, FRAMEPOINT_TOPLEFT, 0.006, -0.003)
    call BlzFrameSetPoint(wc3uv_tipTxt, FRAMEPOINT_BOTTOMRIGHT, wc3uv_tip, FRAMEPOINT_BOTTOMRIGHT, -0.006, 0.003)
    call BlzFrameSetEnable(wc3uv_tip, false)
    call BlzFrameSetEnable(wc3uv_tipTxt, false)
    call BlzFrameSetText(wc3uv_tipTxt, "Kho Unit (0/90) - Bấm để mở/đóng")
    call BlzFrameSetVisible(wc3uv_tip, false)
endfunction

// Cua so 0.62 x 0.40 (x = 0.09..0.71, y = 0.185..0.585): cung vung voi Balo F6 / F7 / F8, nam tren thanh 8 o phu.
function wc3uv_BuildUI takes nothing returns nothing
    local framehandle g = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local framehandle h
    local integer k = 0
    if wc3mm_uiVaultTimer != null then
        call DestroyTimer(wc3mm_uiVaultTimer)
        set wc3mm_uiVaultTimer = null
    endif
    if wc3uv_panel != null then
        set g = null
        return
    endif
    if not wc3mm_custom then
        set wc3mm_custom = BlzLoadTOCFile("UI\\wc3mm.toc")
    endif
    if wc3mm_ht == null then
        set wc3mm_ht = InitHashtable()
    endif
    set wc3uv_clickTrig = CreateTrigger()
    set wc3uv_hoverTrig = CreateTrigger()
    call TriggerAddAction(wc3uv_clickTrig, function wc3uv_OnClick)
    call TriggerAddAction(wc3uv_hoverTrig, function wc3uv_OnHover)
    call wc3uv_MkToggle(g)
    if wc3mm_custom then
        set wc3uv_panel = BlzCreateFrame("WC3MM_Panel", g, 0, 0)
    else
        set wc3uv_panel = BlzCreateFrameByType("BACKDROP", "wc3uvPanel", g, "EscMenuBackdrop", 0)
    endif
    call BlzFrameSetAbsPoint(wc3uv_panel, FRAMEPOINT_TOPLEFT, 0.09, 0.585)
    call BlzFrameSetSize(wc3uv_panel, 0.62, 0.40)
    // ---- tieu de: KHO UNIT (x/90) | Trang 1 2 3 | X
    if wc3mm_custom then
        set h = BlzCreateFrame("WC3MM_Header", wc3uv_panel, 0, 0)
        call wc3uv_Place(h, 0.014, -0.014, 0.592, 0.032)
        call BlzFrameSetEnable(h, false)
    endif
    set wc3uv_title = wc3uv_MkText("WC3MM_Title", "KHO UNIT (0/90)", 0.026, -0.019, 0.200, 0.022)
    set wc3uv_pageBtn[0] = wc3uv_MkBtn("WC3MM_ActionButton", "Trang 1", 0.300, -0.017, 0.080, 0.026, 10)
    set wc3uv_pageBtn[1] = wc3uv_MkBtn("WC3MM_ActionButton", "Trang 2", 0.386, -0.017, 0.080, 0.026, 11)
    set wc3uv_pageBtn[2] = wc3uv_MkBtn("WC3MM_ActionButton", "Trang 3", 0.472, -0.017, 0.080, 0.026, 12)
    call wc3uv_MkBtn("WC3MM_CloseButton", "X", 0.566, -0.016, 0.030, 0.028, 1)
    // ---- luoi 6 cot x 5 hang (30 o / trang)
    loop
        exitwhen k >= wc3uv_PER_PAGE
        call wc3uv_MkSlot(k, 0.026 + (k - (k / 6) * 6) * 0.044, -0.054 - (k / 6) * 0.044, 0.040, 100 + k)
        set k = k + 1
    endloop
    // ---- cot phai: chi so unit dang re chuot
    if wc3mm_custom then
        set h = BlzCreateFrame("WC3MM_TooltipPanel", wc3uv_panel, 0, 0)
        call wc3uv_Place(h, 0.296, -0.050, 0.304, 0.226)
        call BlzFrameSetEnable(h, false)
    endif
    set wc3uv_dIcon = BlzCreateFrameByType("BACKDROP", "wc3uvDIcon", wc3uv_panel, "", 0)
    call wc3uv_Place(wc3uv_dIcon, 0.306, -0.058, 0.036, 0.036)
    call BlzFrameSetEnable(wc3uv_dIcon, false)
    call BlzFrameSetVisible(wc3uv_dIcon, false)
    set wc3uv_dName = wc3uv_MkText("WC3MM_Label", "", 0.348, -0.060, 0.244, 0.020)
    set wc3uv_dBody = wc3uv_MkText("WC3MM_TooltipBody", "", 0.306, -0.100, 0.286, 0.170)
    // ---- chan cua so: Cat dang chon | Cat tat ca | Tu cat (-rev)
    call wc3uv_MkBtn("WC3MM_ActionButton", "Cất đang chọn", 0.026, -0.284, 0.120, 0.028, 20)
    call wc3uv_MkBtn("WC3MM_ActionButton", "Cất tất cả", 0.152, -0.284, 0.100, 0.028, 21)
    set wc3uv_autoBtn = wc3uv_MkBtn("WC3MM_ActionButton", "Tự cất (-rev): TẮT", 0.258, -0.284, 0.150, 0.028, 22)
    set wc3uv_statusTxt = wc3uv_MkText("WC3MM_Label", "", 0.026, -0.318, 0.570, 0.018)
    call BlzFrameSetVisible(wc3uv_panel, false)
    set k = 0
    loop
        exitwhen k >= bj_MAX_PLAYERS
        // v8.32 (review #23): don o (wc3uv_Get) tren moi may truoc khi ve cuc bo, giong wc3uv_RefreshAll
        if GetPlayerController(Player(k)) == MAP_CONTROL_USER then
            call wc3uv_Count(k)
        endif
        if GetLocalPlayer() == Player(k) then
            call wc3uv_Render(k)
        endif
        set k = k + 1
    endloop
    // v8.11: nut Kho theo lua chon F7 (neu nguoi choi da tat truoc khi UI tao xong)
    call wc3uv_ApplyBtnLocal()
    set g = null
    set h = null
endfunction

function wc3uv_Init takes nothing returns nothing
    local trigger e = CreateTrigger()
    local integer i = 0
    if wc3uv_ht == null then
        set wc3uv_ht = InitHashtable()
    endif
    if wc3mm_ht == null then
        set wc3mm_ht = InitHashtable()
    endif
    set wc3uv_revTrig = CreateTrigger()
    call TriggerAddAction(wc3uv_revTrig, function wc3uv_OnRevived)
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call BlzTriggerRegisterPlayerKeyEvent(e, Player(i), OSKEY_ESCAPE, 0, true)
        set wc3uv_open[i] = false
        set wc3uv_page[i] = 0
        set wc3uv_hov[i] = -1
        set wc3uv_autoRev[i] = false
        set wc3uv_btnCnt[i] = -1
        // v8.12: nut "Kho X/90" mac dinh TAT (bat trong F7 > Tien ich)
        set wc3mm_uvBtnOff[i] = true
        set wc3uv_status[i] = "Nút \"Kho X/90\" trên minimap (bật trong F7 > Tiện ích) để mở/đóng · Bấm ô = gọi unit ra gần Hero"
        set i = i + 1
    endloop
    call TriggerAddAction(e, function wc3uv_OnEsc)
    // v8.11: bao cho F7 (wc3mm) biet co module Kho Unit -> nut "Nut Kho Unit: BAT / TAT" goi duoc wc3uv_BtnToggleReq
    set wc3mm_uvReady = true
    call TimerStart(CreateTimer(), 0.25, true, function wc3uv_Tick)
    // UI sau wc3bp_BuildUI (0.15s)
    set wc3mm_uiVaultTimer = CreateTimer()
    call TimerStart(wc3mm_uiVaultTimer, 0.20, false, function wc3uv_BuildUI)
    // v8.45: Kho chung cho moi map
    call ExecuteFunc("wc3kc_Init")
    set e = null
endfunction

// ---------------------------------------------------------------------------
// v8.40: mang Kho Unit qua chapter campaign. wc3bp_CcStore / wc3bp_CcRestore (StoreUnitBJ / RestoreUnitLocFacingAngleBJ) goi
// ExecuteFunc("wc3uv_CcStore" / "wc3uv_CcRestore") voi wc3bp_ccCache / ccMk / ccKey / ccUnit (= hero cua nguoi choi).
// Cache: mission "wc3mm#u#" + mk: key + "#n" (so unit), key + "#j#t|s|h|m|v|nm" (j = 0..n-1: loai unit, o kho, HP / mana phan nghin,
//   so o tui do, ten), key + "#j#k#t|c" (k = 0..5: item trong tui unit, t = 0: o trong). Doc KHONG xoa du lieu.
// Khoi phuc: chi khi ban ghi KHONG luu trong chinh tran nay (key#g != wc3bp_ccGen, giong Balo) va 1 lan / nguoi choi / tran.
// Unit tao lai: an + pause + bat tu ngay (nhu khi cat), dat vao o trong cu neu con trong, khong thi o trong dau tien.
function wc3uv_CcStore takes nothing returns nothing
    local gamecache gc = wc3bp_ccCache
    local unit h = wc3bp_ccUnit
    local string ms = "wc3mm#u#" + wc3bp_ccMk
    local string key = wc3bp_ccKey
    local integer pid
    local integer s = 0
    local integer n = 0
    local integer k
    local integer z
    local real mx
    local unit v
    local item it
    local string b
    if gc == null or h == null or GetUnitTypeId(h) == 0 or not IsUnitType(h, UNIT_TYPE_HERO) or wc3uv_ht == null then
        set gc = null
        set h = null
        return
    endif
    set pid = GetPlayerId(GetOwningPlayer(h))
    if not wc3bp_CcUser(pid) then
        set gc = null
        set h = null
        return
    endif
    loop
        exitwhen s >= wc3uv_SLOTS
        set v = wc3uv_Get(pid, s)
        if v != null then
            set b = key + "#" + I2S(n)
            call StoreInteger(gc, ms, b + "#t", GetUnitTypeId(v))
            call StoreInteger(gc, ms, b + "#s", s)
            set mx = GetUnitState(v, UNIT_STATE_MAX_LIFE)
            set z = 1000
            if mx > 0 then
                set z = R2I(GetUnitState(v, UNIT_STATE_LIFE) * 1000.0 / mx + 0.5)
            endif
            call StoreInteger(gc, ms, b + "#h", z)
            set mx = GetUnitState(v, UNIT_STATE_MAX_MANA)
            set z = 1000
            if mx > 0 then
                set z = R2I(GetUnitState(v, UNIT_STATE_MANA) * 1000.0 / mx + 0.5)
            endif
            call StoreInteger(gc, ms, b + "#m", z)
            set z = UnitInventorySize(v)
            call StoreInteger(gc, ms, b + "#v", z)
            call StoreString(gc, ms, b + "#nm", GetUnitName(v))
            set k = 0
            loop
                exitwhen k >= 6
                set it = null
                if k < z then
                    set it = UnitItemInSlot(v, k)
                endif
                if it != null then
                    call StoreInteger(gc, ms, b + "#" + I2S(k) + "#t", GetItemTypeId(it))
                    call StoreInteger(gc, ms, b + "#" + I2S(k) + "#c", GetItemCharges(it))
                else
                    call StoreInteger(gc, ms, b + "#" + I2S(k) + "#t", 0)
                endif
                set k = k + 1
            endloop
            set n = n + 1
        endif
        set s = s + 1
    endloop
    call StoreInteger(gc, ms, key + "#n", n)
    set gc = null
    set h = null
    set v = null
    set it = null
endfunction

function wc3uv_CcRestore takes nothing returns nothing
    local gamecache gc = wc3bp_ccCache
    local unit h = wc3bp_ccUnit
    local string ms = "wc3mm#u#" + wc3bp_ccMk
    local string mx = "wc3mm#x#" + wc3bp_ccMk
    local string key = wc3bp_ccKey
    local player p
    local integer pid
    local integer n
    local integer j = 0
    local integer s
    local integer k
    local integer t
    local integer got = 0
    local integer lost = 0
    local integer moved = 0
    local string bad = ""
    local string b
    local string nm
    local unit v
    local item it
    if gc == null or h == null or GetUnitTypeId(h) == 0 or not IsUnitType(h, UNIT_TYPE_HERO) or not HaveStoredInteger(gc, ms, key + "#n") then
        set gc = null
        set h = null
        return
    endif
    set p = GetOwningPlayer(h)
    set pid = GetPlayerId(p)
    // cung the he = ban ghi luu trong chinh tran nay -> Kho Unit hien tai la ban moi nhat
    if not wc3bp_CcUser(pid) or wc3uv_ccDone[pid] or (wc3bp_ccGen != 0 and HaveStoredInteger(gc, mx, key + "#g") and GetStoredInteger(gc, mx, key + "#g") == wc3bp_ccGen) then
        set gc = null
        set h = null
        set p = null
        return
    endif
    set wc3uv_ccDone[pid] = true
    if wc3uv_ht == null then
        set wc3uv_ht = InitHashtable()
    endif
    set n = GetStoredInteger(gc, ms, key + "#n")
    loop
        exitwhen j >= n or j >= wc3uv_SLOTS
        set b = key + "#" + I2S(j)
        set t = GetStoredInteger(gc, ms, b + "#t")
        set nm = GetStoredString(gc, ms, b + "#nm")
        set v = null
        if t != 0 then
            set v = CreateUnit(p, t, GetUnitX(h), GetUnitY(h), 270.0)
        endif
        if v == null or GetUnitTypeId(v) == 0 then
            set lost = lost + 1
            if lost <= 4 then
                set bad = bad + " " + nm
            endif
        else
            call ShowUnit(v, false)
            set s = GetStoredInteger(gc, ms, b + "#s")
            if s < 0 or s >= wc3uv_SLOTS or wc3uv_Get(pid, s) != null then
                set s = wc3uv_FreeSlot(pid)
            endif
            if s < 0 then
                call RemoveUnit(v)
                set lost = lost + 1
                if lost <= 4 then
                    set bad = bad + " " + nm
                endif
            else
                if nm != "" and nm != GetUnitName(v) then
                    call BlzSetUnitName(v, nm)
                endif
                if GetStoredInteger(gc, ms, b + "#v") > 0 and UnitInventorySize(v) == 0 then
                    call UnitAddAbility(v, 'AInv')
                endif
                set k = 0
                loop
                    exitwhen k >= 6
                    set t = GetStoredInteger(gc, ms, b + "#" + I2S(k) + "#t")
                    set it = null
                    if t != 0 and k < UnitInventorySize(v) and UnitAddItemToSlotById(v, t, k) then
                        set it = UnitItemInSlot(v, k)
                    elseif t != 0 then
                        // unit o chapter nay khong co tui do (vd chua nghien cuu Backpack): dua mon vao Balo (o trong tu cuoi), khong lam mat do
                        set it = CreateItem(t, GetUnitX(h), GetUnitY(h))
                        if it != null and GetItemTypeId(it) != 0 then
                            call wc3bp_CcToBP(pid, it, -1, false)
                            set moved = moved + 1
                        endif
                    endif
                    if it != null and GetItemTypeId(it) != 0 and GetItemCharges(it) != GetStoredInteger(gc, ms, b + "#" + I2S(k) + "#c") then
                        call SetItemCharges(it, GetStoredInteger(gc, ms, b + "#" + I2S(k) + "#c"))
                    endif
                    set k = k + 1
                endloop
                call SetUnitState(v, UNIT_STATE_LIFE, RMaxBJ(1.0, GetUnitState(v, UNIT_STATE_MAX_LIFE) * GetStoredInteger(gc, ms, b + "#h") / 1000.0))
                if GetUnitState(v, UNIT_STATE_MAX_MANA) > 0 then
                    call SetUnitState(v, UNIT_STATE_MANA, GetUnitState(v, UNIT_STATE_MAX_MANA) * GetStoredInteger(gc, ms, b + "#m") / 1000.0)
                endif
                call IssueImmediateOrder(v, "stop")
                call PauseUnit(v, true)
                call SetUnitInvulnerable(v, true)
                set wc3uv_u[wc3uv_Idx(pid, s)] = v
                call SaveBoolean(wc3uv_ht, GetHandleId(v), wc3uv_KEY_STORED, true)
                set got = got + 1
            endif
        endif
        set j = j + 1
    endloop
    if got > 0 or lost > 0 then
        if lost > 0 then
            call wc3uv_Msg(pid, "Đã mang " + I2S(got) + " unit qua chapter. |cffff7777" + I2S(lost) + " unit không tạo lại được (map không có loại unit này hoặc kho đầy):" + bad + "|r")
        else
            call wc3uv_Msg(pid, "Đã mang " + I2S(got) + " unit qua chapter (" + I2S(wc3uv_Count(pid)) + "/90).")
        endif
    endif
    if moved > 0 then
        call DisplayTimedTextToPlayer(p, 0, 0, 8.0, "|cffe8c46a[Kho Unit]|r " + I2S(moved) + " món đồ của unit trong kho được chuyển vào Balo (unit ở chapter này không có túi đồ).")
    endif
    set gc = null
    set h = null
    set p = null
    set v = null
    set it = null
endfunction

// ---------------------------------------------------------------------------
// v8.17: dich ExecuteFunc tu wc3mm_SyncModalHudFor (cuoi wc3bp). F7 / F8 dang mo -> dong bang Kho Unit 90 o neu dang mo,
// an nut nho "Kho X/90" (+ tooltip); ca F7 va F8 dong -> nut hien lai theo co wc3mm_uvBtnOff (F7 > Tien ich).
function wc3uv_SyncModalHud takes nothing returns nothing
    local integer pid = wc3mm_modalPid
    local integer lp = GetPlayerId(GetLocalPlayer())
    local boolean modal
    set wc3mm_modalPid = -1
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    set modal = wc3mm_IsModalOpen(pid)
    if modal and wc3uv_open[pid] then
        call wc3uv_Close(pid)
    endif
    if lp == pid and wc3uv_toggle != null then
        call wc3uv_ApplyBtnLocal()
    endif
endfunction

function wc3sl_ResetUV takes nothing returns nothing
    local integer i
    if wc3mm_uiVaultTimer != null then
        call DestroyTimer(wc3mm_uiVaultTimer)
        set wc3mm_uiVaultTimer = null
    endif
    if wc3uv_clickTrig != null then
        call DestroyTrigger(wc3uv_clickTrig)
        set wc3uv_clickTrig = null
    endif
    if wc3uv_hoverTrig != null then
        call DestroyTrigger(wc3uv_hoverTrig)
        set wc3uv_hoverTrig = null
    endif
    set wc3uv_panel = null
    set wc3uv_title = null
    set wc3uv_toggle = null
    set wc3uv_tip = null
    set wc3uv_tipTxt = null
    set wc3uv_autoBtn = null
    set wc3uv_dIcon = null
    set wc3uv_dName = null
    set wc3uv_dBody = null
    set wc3uv_statusTxt = null
    set i = 0
    loop
        exitwhen i >= 3
        set wc3uv_pageBtn[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= wc3uv_PER_PAGE
        set wc3uv_sBg[i] = null
        set wc3uv_sIcon[i] = null
        set wc3uv_sBtn[i] = null
        set wc3uv_sSel[i] = null
        set wc3uv_sLvl[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set wc3uv_open[i] = false
        set wc3uv_hov[i] = -1
        set wc3uv_btnCnt[i] = -1
        set i = i + 1
    endloop
endfunction

