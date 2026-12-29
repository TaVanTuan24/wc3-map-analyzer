// =====================================================================================================
// wc3qol v8.14 - Tien ich chien dau (v8.13 + hook native kieu Project_ts qua wc3_inv18.dll, JASS 7801 / 78020..78040):
//   1) So cooldown tren 12 o ky nang (TEXT con GAME_UI, cung luoi 4x3 voi vien vang wc3ac_, khong chan chuot), cap nhat 0.10s
//   2) So mau HIEN TAI (khong hien mau toi da) tren dau toi da 35 unit gan camera - CHI khi so mau native (thanh mau goc) khong chay (35 TextTag tao 1 lan, dung lai mai - de lai 65 cho so damage cua map)
//   4) v8.14: moi 0.03s goi DLL 7801 (native tick tren luong game + trang thai); native dang chay -> an chu JASS tuong ung (khong ve 2 lan)
//   3) Cau noi wc3_inv18.dll cho phim tat + QuickCast (wc3_hotkeys.ini): bat / tat, nap lai INI, bao cua so modal / chat / skill khong muc tieu
// F7 > Tien ich: 667 So Cooldown, 668 So mau Unit, 669 Phim tat, 670 QuickCast, 671 Nap lai INI (goi qua ExecuteFunc("wc3qol_UtilReq"))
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
    endif
    if wc3mm_open[lp] or wc3mm_bpOpen[lp] or wc3mm_cgOpen[lp] or wc3uv_open[lp] then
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
                call wc3qol_Msg(pid, "|cffffcc00Chưa nạp wc3_inv18.dll|r - chạy wc3_inv18\\wc3_inv18_attach.exe sau khi vào trận.")
            endif
        endif
    elseif act == 670 then
        set wc3mm_qcOff[pid] = not wc3mm_qcOff[pid]
        call wc3qol_Msg(pid, "QuickCast: " + wc3qol_OnOff(not wc3mm_qcOff[pid]))
        if GetLocalPlayer() == Player(pid) then
            if wc3qol_dll then
                call wc3qol_DllCall(77960 + wc3qol_Bit(not wc3mm_qcOff[pid]))
            else
                call wc3qol_Msg(pid, "|cffffcc00Chưa nạp wc3_inv18.dll|r - chạy wc3_inv18\\wc3_inv18_attach.exe sau khi vào trận.")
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
                call wc3qol_Msg(pid, "|cffffcc00Chưa nạp wc3_inv18.dll|r - chạy wc3_inv18\\wc3_inv18_attach.exe sau khi vào trận.")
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
endfunction
