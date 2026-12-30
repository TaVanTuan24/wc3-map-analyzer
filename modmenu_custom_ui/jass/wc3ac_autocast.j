//===========================================================================
// wc3ac Auto-Cast moi skill - v8.9 (v8.10: chuot phai doc qua wc3_inv18.dll 7793; v8.11: sua tu cast + vien vang; v8.12: hoc skill / o chac chan)
//  v8.12 (sua loi "skill da dung tay roi nhung chuot phai van bao chua dung"):
//   1) ABILITY_BF_ITEM_ABILITY: skill unit / hero dua tren item ability (AIil, AIcl, AIsr...) rat pho bien trong map RPG -> truoc day bi bo qua,
//      KHONG BAO GIO hoc duoc. Nay chi loai dung do bang LENH (852008..852013 = IsBasicOrder) + GetUnitAbilityLevel(u, abilId) > 0.
//   2) Lenh skill: trong SPELL_CHANNEL / CAST / EFFECT GetUnitCurrentOrder(u) CHINH LA lenh cua skill -> uu tien; lenh vua ra (LASTORD, toi da 25s)
//      chi la du phong. Hoc ngay tu SPELL_CHANNEL; khong xoa LASTORD sau khi hoc. Kieu cast suy tu su kien khi khong co lenh vua ra
//      (GetSpellTargetUnit -> 3, diem khac vi tri unit -> 2, con lai -> 1).
//   3) O ky nang: object data Buttonpos = (0,0) / trung o -> WC3 tu doi skill sang o trong khac; BlzGetAbilityPosX/Y khong phai o that.
//      Nay: (a) CHUOT TRAI bam o ky nang (DLL 7794) roi dung skill -> gan CHINH XAC o do cho (loai unit, skill);
//      (b) doc ABILITY_IF_BUTTON_POSITION_NORMAL_X/Y cua chinh ability tren unit, du phong BlzGetAbilityPosX/Y;
//      (c) o khong khop ai + chi con dung 1 skill da hoc chua ro o (Buttonpos (0,0) / trung o) -> chinh la skill do (gan luon).
//   4) Chon nhieu unit: dung nhom dang chon (su kien SELECTED / DESELECTED) de tim unit co skill o o vua bam; bat / tat cho moi unit cung loai dang chon.
//   5) Auto-cast goc: chi danh dau theo tung loai unit (lenh "...on"/"...off" cua chinh loai unit do), khong lan sang skill cung ten lenh cua unit khac.
//  v8.11 (sua loi test v8.10: bao BAT nhung khong tu cast, khong co vien vang):
//   1) lenh "smart" (851971) = chuot phai vao dich / unit tu nham dich -> truoc day bi coi la "dang chay" nen KHONG BAO GIO cast.
//      Nay: smart cho phep cast tru khi lenh gan nhat la di chuyen (smart xuong dat / vao dong minh, move, patrol); co U_MOVING xoa khi unit dung yen.
//   2) co "dang niem chu" (U_CHAN) bat o SPELL_CHANNEL (su kien nay ban cho MOI skill, ke ca skill tuc thi) va chi xoa khi lenh = 0/attack/hold
//      -> ket vinh vien khi unit dang danh bang smart. Nay: luu lenh luc niem (U_CHANORD) + thoi diem; chi coi la dang niem khi lenh hien tai van la lenh do (< 20s).
//   3) duyet nhom bang FirstOfGroup dung som khi gap unit da bi xoa (ghost) -> cac unit sau khong bao gio duoc xu ly. Nay: ForGroup + mang,
//      moi unit xu ly trong 1 luong rieng (ExecuteFunc) -> 1 unit loi / qua tai lenh khong chan unit khac.
//   4) mana: BlzGetUnitAbilityManaCost co the lech cap (0/1-based) -> kiem tra hop le, khong chan cast vi gia tri rac.
//   5) tam cast < 150 truoc day bi doi thanh 600 (chon muc tieu xa) -> nay chi doi khi <= 0; tam ngan toi thieu 200.
//   6) lenh du phong: unit-target that bai -> thu point (va nguoc lai) -> immediate.
//   7) vien vang: BACKDROP con cua GAME_UI dat tuyet doi theo luoi 4x3 o ky nang (cung toa do DLL 7793) thay vi SetAllPoints vao SIMPLEBUTTON.
//   8) "...on"/"...off" chi coi la bat/tat auto-cast goc khi la lenh khong muc tieu (tranh nham skill nhu possession / darkconversion).
//   Chat "-acinfo": in trang thai Auto-Cast cua unit dang chon (de kiem tra trong tran).
//  - Tu hoc lenh skill: bat lenh nguoi choi vua ra (issued order / point / target) cho tung unit,
//    khi skill duoc cast (SPELL_CAST / SPELL_EFFECT) thi luu theo abilId: orderId, kieu cast
//    (1 = kich hoat ngay, 2 = chon diem, 3 = chon unit), phe muc tieu (0 = dich, 1 = dong minh), o tren khung ky nang.
//  - Chuot phai len o ky nang (ORIGIN_FRAME_COMMAND_BUTTON 0..11, theo doi re chuot bang FRAMEEVENT_MOUSE_ENTER/LEAVE)
//    = bat / tat Auto-Cast skill do cho unit dang chon. Vien vang (UI\wc3mm\slot_hover.tga) bao skill dang bat.
//    Du phong khong rui ro: lenh chat "-ac" bat / tat skill o dang re chuot.
//  - Skill co auto-cast goc cua WC3 (lenh "...on" / "...off") duoc danh dau va khong bi can thiep.
//  - Moi 0.25s: moi unit phe minh co >= 1 skill bat auto-cast, neu dang dung yen / dang danh / giu vi tri,
//    khong an, khong pause, khong dang niem chu -> dung toi da 1 skill da hoi + du mana.
//    Skill can muc tieu: chon ngau nhien deu (reservoir sampling) 1 muc tieu hop le trong tam.
//  Trang thai doi trong su kien dong bo; ve UI chi trong GetLocalPlayer() == Player(pid). Khong dung BlzFrameSetLevel.
//===========================================================================

function wc3ac_Msg takes integer pid, string s returns nothing
    call DisplayTimedTextToPlayer(Player(pid), 0, 0, 4.0, "|cffe8c46a[Auto-Cast]|r " + s)
endfunction

function wc3ac_Alive takes unit u returns boolean
    return u != null and GetUnitTypeId(u) != 0 and GetWidgetLife(u) > 0.405
endfunction

function wc3ac_Name takes integer abilId returns string
    local string s = GetObjectName(abilId)
    if s == null or s == "" then
        set s = AbilityId2String(abilId)
    endif
    return s
endfunction

function wc3ac_B takes boolean b returns string
    if b then
        return "có"
    endif
    return "không"
endfunction

// lenh co ban khong phai skill
function wc3ac_IsBasicOrder takes integer ord returns boolean
    if ord == 0 then
        return true
    endif
    // smart, stop, holdposition, attack, attackground, move, patrol, cancel, attackonce
    if ord == 851971 or ord == 851972 or ord == 851993 or ord == 851983 or ord == 851984 or ord == 851986 or ord == 851990 or ord == 851976 or ord == 851985 then
        return true
    endif
    // dung do trong 6 o (852008..852013), di chuyen / tha do (852002..852007)
    if ord >= 852002 and ord <= 852013 then
        return true
    endif
    // lenh menu xay dung / ky nang phu
    if ord == 851994 or ord == 851995 then
        return true
    endif
    return false
endfunction

function wc3ac_EndsOn takes string s returns boolean
    local integer n = StringLength(s)
    return n > 2 and SubString(s, n - 2, n) == "on"
endfunction

function wc3ac_EndsOff takes string s returns boolean
    local integer n = StringLength(s)
    return n > 3 and SubString(s, n - 3, n) == "off"
endfunction

function wc3ac_Nop takes nothing returns nothing
endfunction

// v8.12: dong ho chinh xac (giay tu luc khoi tao) cho viec ghep chuot trai <-> lenh <-> skill
function wc3ac_Now takes nothing returns real
    if wc3ac_nowTmr == null then
        return wc3ac_clock
    endif
    return TimerGetElapsed(wc3ac_nowTmr)
endfunction

// v8.12: lenh goc "...on"/"...off" ghi theo LOAI UNIT ra lenh (khong lan sang unit khac co skill cung ten lenh)
function wc3ac_AddNativeOrd takes integer tid, string base returns nothing
    if base == null or base == "" then
        return
    endif
    call SaveBoolean(wc3ac_nht, tid, StringHash(base), true)
endfunction

function wc3ac_IsNativeOrd takes integer tid, string s returns boolean
    if s == null or s == "" then
        return false
    endif
    return LoadBoolean(wc3ac_nht, tid, StringHash(s))
endfunction

// neu mot lenh da hoc trung voi lenh auto-cast goc -> danh dau ability do la native
// neu mot lenh da hoc trung voi lenh auto-cast goc cua chinh unit u -> danh dau ability do (unit u dang co) la native
function wc3ac_MarkNativeByOrd takes unit u, string base returns nothing
    local integer i = 0
    local integer a
    loop
        exitwhen i >= wc3ac_LearnedN
        set a = wc3ac_LearnedAbils[i]
        if GetUnitAbilityLevel(u, a) > 0 and OrderId2String(LoadInteger(wc3ac_ht, a, wc3ac_KEY_ORDER)) == base then
            call SaveBoolean(wc3ac_ht, a, wc3ac_KEY_NATIVE, true)
        endif
        set i = i + 1
    endloop
endfunction

// v8.12: gan o hien thi (0..11) cho (loai unit, skill); bo gan cu cua skill va cua o
function wc3ac_Bind takes integer tid, integer abilId, integer slot returns nothing
    local integer old
    local integer oa
    if tid == 0 or abilId == 0 or slot < 0 or slot > 11 then
        return
    endif
    set old = LoadInteger(wc3ac_tht, tid, abilId) - 1
    if old >= 0 and old != slot and LoadInteger(wc3ac_tht, tid, old) == abilId then
        call RemoveSavedInteger(wc3ac_tht, tid, old)
    endif
    set oa = LoadInteger(wc3ac_tht, tid, slot)
    if oa != 0 and oa != abilId then
        call RemoveSavedInteger(wc3ac_tht, tid, oa)
    endif
    call SaveInteger(wc3ac_tht, tid, slot, abilId)
    call SaveInteger(wc3ac_tht, tid, abilId, slot + 1)
endfunction

// v8.12: o theo object data cua CHINH ability tren unit (ABILITY_IF_BUTTON_POSITION_NORMAL_X/Y), du phong BlzGetAbilityPosX/Y; -1 neu khong hop le
function wc3ac_ObjSlot takes unit u, integer a returns integer
    local ability ab = BlzGetUnitAbility(u, a)
    local integer px = -1
    local integer py = -1
    local integer qx = BlzGetAbilityPosX(a)
    local integer qy = BlzGetAbilityPosY(a)
    if ab != null then
        set px = BlzGetAbilityIntegerField(ab, ABILITY_IF_BUTTON_POSITION_NORMAL_X)
        set py = BlzGetAbilityIntegerField(ab, ABILITY_IF_BUTTON_POSITION_NORMAL_Y)
    endif
    set ab = null
    if px < 0 or px > 3 or py < 0 or py > 2 or (px == 0 and py == 0 and (qx != 0 or qy != 0)) then
        set px = qx
        set py = qy
    endif
    if px < 0 or px > 3 or py < 0 or py > 2 then
        return -1
    endif
    return py * 4 + px
endfunction

// o 0..4 (Move / Stop / Hold / Attack / Patrol) cua unit di chuyen / danh duoc -> WC3 khong dat skill vao day
function wc3ac_BasicTaken takes unit u, integer s returns boolean
    return s >= 0 and s <= 4 and (GetUnitAbilityLevel(u, 'Amov') > 0 or GetUnitAbilityLevel(u, 'Aatk') > 0)
endfunction

// v8.12: o hien thi cua skill a tren unit u: o gan bang chuot trai, roi object data; -1 neu chua ro
function wc3ac_SlotOf takes unit u, integer a returns integer
    local integer s = LoadInteger(wc3ac_tht, GetUnitTypeId(u), a) - 1
    if s >= 0 then
        return s
    endif
    set s = wc3ac_ObjSlot(u, a)
    if wc3ac_BasicTaken(u, s) then
        return -1
    endif
    return s
endfunction

function wc3ac_OnIssued takes nothing returns nothing
    local unit u = GetTriggerUnit()
    local integer ord = GetIssuedOrderId()
    local integer hid
    local integer ev = GetHandleId(GetTriggerEventId())
    local boolean isPt = ev == GetHandleId(EVENT_PLAYER_UNIT_ISSUED_POINT_ORDER)
    local boolean isTg = ev == GetHandleId(EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER)
    local unit tg
    local string s
    local string base
    local integer pid
    local integer tid
    if u == null or not udh_IsActiveHumanPlayer(GetOwningPlayer(u)) then
        set u = null
        return
    endif
    set hid = GetHandleId(u)
    set pid = GetPlayerId(GetOwningPlayer(u))
    set tid = GetUnitTypeId(u)
    // v8.11: theo doi "dang di chuyen" de cho phep cast khi lenh hien tai la smart (danh dich) nhung khong khi smart = chay
    if ord == 851986 or ord == 851990 then
        call SaveBoolean(wc3ac_uht, hid, wc3ac_U_MOVING, true)
    elseif ord == 851971 then
        if isTg then
            set tg = GetOrderTargetUnit()
            call SaveBoolean(wc3ac_uht, hid, wc3ac_U_MOVING, not (tg != null and IsUnitEnemy(tg, GetOwningPlayer(u))))
            set tg = null
        else
            call SaveBoolean(wc3ac_uht, hid, wc3ac_U_MOVING, true)
        endif
    else
        call SaveBoolean(wc3ac_uht, hid, wc3ac_U_MOVING, false)
    endif
    set s = OrderId2String(ord)
    // v8.11: bat / tat auto-cast goc cua WC3 luon la lenh KHONG muc tieu ("slowon", "healoff"...)
    if (not isPt) and (not isTg) and s != null and (wc3ac_EndsOn(s) or wc3ac_EndsOff(s)) then
        if wc3ac_EndsOff(s) then
            set base = SubString(s, 0, StringLength(s) - 3)
        else
            set base = SubString(s, 0, StringLength(s) - 2)
        endif
        call wc3ac_AddNativeOrd(tid, base)
        call wc3ac_MarkNativeByOrd(u, base)
        set u = null
        return
    endif
    // v8.12: lenh do chinh Auto-Cast ra (vong quet 0.25s) -> khong lam lenh / o hoc tay
    if wc3ac_issuing then
        call SaveInteger(wc3ac_uht, hid, wc3ac_U_ACORD, ord)
        call SaveReal(wc3ac_uht, hid, wc3ac_U_ACTIME, wc3ac_Now())
        set u = null
        return
    endif
    call RemoveSavedInteger(wc3ac_uht, hid, wc3ac_U_ACORD)
    if wc3ac_IsBasicOrder(ord) then
        // lenh co ban / dung do: xoa lenh skill cu de khong hoc nham; cu bam chuot trai truoc do (nut Move / Stop / Attack...) thuoc lenh nay
        call RemoveSavedInteger(wc3ac_uht, hid, wc3ac_U_LASTORD)
        if IsUnitInGroup(u, wc3ac_SelGrp[pid]) then
            set wc3ac_BasicT[pid] = wc3ac_Now()
            set wc3ac_LcSlot[pid] = -1
        endif
        set u = null
        return
    endif
    // v8.12: lenh skill cua unit dang chon: gan o vua bam chuot trai (DLL 7794); neu dong bo chuot trai den SAU lenh (skill tuc thi) -> wc3ac_OnLeftClick gan sau
    if IsUnitInGroup(u, wc3ac_SelGrp[pid]) then
        if wc3ac_LcSlot[pid] >= 0 and wc3ac_Now() - wc3ac_LcTime[pid] <= wc3ac_LCLICK_TTL then
            call SaveInteger(wc3ac_uht, hid, wc3ac_U_LASTSLOT, wc3ac_LcSlot[pid])
            call SaveInteger(wc3ac_uht, hid, wc3ac_U_LASTSLOTORD, ord)
            call SaveReal(wc3ac_uht, hid, wc3ac_U_LASTSLOTT, wc3ac_Now())
            set wc3ac_LcSlot[pid] = -1
            set wc3ac_LoUnit[pid] = null
        else
            set wc3ac_LoUnit[pid] = u
            set wc3ac_LoOrd[pid] = ord
            set wc3ac_LoTime[pid] = wc3ac_Now()
        endif
    endif
    call SaveInteger(wc3ac_uht, hid, wc3ac_U_LASTORD, ord)
    if isPt then
        call SaveInteger(wc3ac_uht, hid, wc3ac_U_LASTTYPE, 2)
    elseif isTg then
        call SaveInteger(wc3ac_uht, hid, wc3ac_U_LASTTYPE, 3)
    else
        call SaveInteger(wc3ac_uht, hid, wc3ac_U_LASTTYPE, 1)
    endif
    call SaveReal(wc3ac_uht, hid, wc3ac_U_LASTTIME, wc3ac_clock)
    set u = null
endfunction

function wc3ac_RegisterLearned takes integer abilId returns nothing
    if LoadBoolean(wc3ac_ht, abilId, wc3ac_KEY_LEARNED) then
        return
    endif
    if wc3ac_LearnedN >= 8000 then
        return
    endif
    call SaveBoolean(wc3ac_ht, abilId, wc3ac_KEY_LEARNED, true)
    set wc3ac_LearnedAbils[wc3ac_LearnedN] = abilId
    set wc3ac_LearnedN = wc3ac_LearnedN + 1
endfunction

// v8.12: hoc skill tu SPELL_CHANNEL / SPELL_CAST / SPELL_EFFECT.
//  - KHONG loai theo ABILITY_BF_ITEM_ABILITY (skill unit / hero dua tren item ability AIil / AIcl / AIsr... cung la item ability).
//    Dung do chi nhan biet bang lenh 852008..852013 (IsBasicOrder) + skill phai nam tren unit (GetUnitAbilityLevel > 0).
//  - Lenh: GetUnitCurrentOrder(u) (dang niem = lenh cua skill) uu tien, du phong lenh vua ra (<= 25s).
function wc3ac_OnSpell takes nothing returns nothing
    local unit u = GetTriggerUnit()
    local integer abilId = GetSpellAbilityId()
    local player p
    local integer pid
    local integer hid
    local integer tid
    local integer cur
    local integer last
    local integer ord = 0
    local integer ct = 0
    local integer side = 0
    local integer slot = -1
    local boolean auto = false
    local unit t
    local real dx
    local real dy
    local string s
    if u == null or abilId == 0 then
        set u = null
        return
    endif
    set p = GetOwningPlayer(u)
    if not udh_IsActiveHumanPlayer(p) or GetUnitAbilityLevel(u, abilId) <= 0 then
        set u = null
        set p = null
        return
    endif
    set pid = GetPlayerId(p)
    set hid = GetHandleId(u)
    set tid = GetUnitTypeId(u)
    set cur = GetUnitCurrentOrder(u)
    set last = LoadInteger(wc3ac_uht, hid, wc3ac_U_LASTORD)
    if last != 0 and wc3ac_clock - LoadReal(wc3ac_uht, hid, wc3ac_U_LASTTIME) > wc3ac_ORD_TTL then
        set last = 0
    endif
    if cur != 0 and not wc3ac_IsBasicOrder(cur) then
        set ord = cur
    elseif last != 0 and not wc3ac_IsBasicOrder(last) then
        set ord = last
    endif
    if ord == 0 then
        // dung do (852008..852013) / lenh co ban / skill do trigger cua map tu tha -> khong hoc
        set u = null
        set p = null
        return
    endif
    if ord == last then
        set ct = LoadInteger(wc3ac_uht, hid, wc3ac_U_LASTTYPE)
    endif
    set t = GetSpellTargetUnit()
    if ct < 1 or ct > 3 then
        if t != null then
            set ct = 3
        else
            set dx = GetSpellTargetX() - GetUnitX(u)
            set dy = GetSpellTargetY() - GetUnitY(u)
            if (GetSpellTargetX() != 0.0 or GetSpellTargetY() != 0.0) and dx * dx + dy * dy > 1.0 then
                set ct = 2
            else
                set ct = 1
            endif
        endif
    elseif ct == 1 and t != null then
        set ct = 3
    endif
    if t != null and (t == u or IsUnitAlly(t, p)) then
        set side = 1
    endif
    call SaveInteger(wc3ac_ht, abilId, wc3ac_KEY_ORDER, ord)
    call SaveInteger(wc3ac_ht, abilId, wc3ac_KEY_TYPE, ct)
    call SaveInteger(wc3ac_ht, abilId, wc3ac_KEY_SIDE, side)
    set s = OrderId2String(ord)
    // auto-cast goc: chi khi chinh loai unit nay da bat/tat lenh "<s>on"/"<s>off" (khong doan theo duoi lenh, khong lan sang loai unit khac)
    if s != null and wc3ac_IsNativeOrd(tid, s) then
        call SaveBoolean(wc3ac_ht, abilId, wc3ac_KEY_NATIVE, true)
    endif
    call wc3ac_RegisterLearned(abilId)
    // o ky nang that: chuot trai (DLL 7794) da gan vao lenh nay / vua bam truoc khi skill bat dau
    set auto = LoadInteger(wc3ac_uht, hid, wc3ac_U_ACORD) == ord and wc3ac_Now() - LoadReal(wc3ac_uht, hid, wc3ac_U_ACTIME) <= wc3ac_ORD_TTL
    if not auto then
        if LoadInteger(wc3ac_uht, hid, wc3ac_U_LASTSLOTORD) == ord and wc3ac_Now() - LoadReal(wc3ac_uht, hid, wc3ac_U_LASTSLOTT) <= wc3ac_ORD_TTL then
            set slot = LoadInteger(wc3ac_uht, hid, wc3ac_U_LASTSLOT)
        elseif wc3ac_LcSlot[pid] >= 0 and wc3ac_Now() - wc3ac_LcTime[pid] <= wc3ac_LCLICK_TTL and IsUnitInGroup(u, wc3ac_SelGrp[pid]) then
            set slot = wc3ac_LcSlot[pid]
            set wc3ac_LcSlot[pid] = -1
        endif
        if slot >= 0 then
            call wc3ac_Bind(tid, abilId, slot)
            call RemoveSavedInteger(wc3ac_uht, hid, wc3ac_U_LASTSLOTORD)
        elseif IsUnitInGroup(u, wc3ac_SelGrp[pid]) then
            // chuot trai co the toi sau (skill tuc thi) -> wc3ac_OnLeftClick gan trong 1s
            set wc3ac_LsUnit[pid] = u
            set wc3ac_LsAbil[pid] = abilId
            set wc3ac_LsTime[pid] = wc3ac_Now()
        endif
    endif
    set t = null
    set u = null
    set p = null
endfunction

// v8.12: chuot trai vua bam o ky nang slot (0..11) cua nguoi choi pid (DLL 7794, nhan qua dong bo)
function wc3ac_OnLeftClick takes integer pid, integer slot returns nothing
    local unit u
    local integer hid
    if pid < 0 or pid >= bj_MAX_PLAYERS or slot < 0 or slot > 11 then
        return
    endif
    set wc3ac_LcSlot[pid] = slot
    set wc3ac_LcTime[pid] = wc3ac_Now()
    // vua co lenh co ban (Stop / Hold...) tu cu bam nay -> khong phai skill
    if wc3ac_Now() - wc3ac_BasicT[pid] <= 0.6 then
        set wc3ac_LcSlot[pid] = -1
        return
    endif
    // lenh skill da den TRUOC dong bo chuot trai (skill tuc thi) -> gan vao lenh do, va vao skill vua hoc neu co
    set u = wc3ac_LoUnit[pid]
    if u != null and wc3ac_Now() - wc3ac_LoTime[pid] <= 1.0 then
        set hid = GetHandleId(u)
        call SaveInteger(wc3ac_uht, hid, wc3ac_U_LASTSLOT, slot)
        call SaveInteger(wc3ac_uht, hid, wc3ac_U_LASTSLOTORD, wc3ac_LoOrd[pid])
        call SaveReal(wc3ac_uht, hid, wc3ac_U_LASTSLOTT, wc3ac_Now())
        if wc3ac_LsUnit[pid] == u and wc3ac_Now() - wc3ac_LsTime[pid] <= 1.0 and LoadInteger(wc3ac_ht, wc3ac_LsAbil[pid], wc3ac_KEY_ORDER) == wc3ac_LoOrd[pid] then
            call wc3ac_Bind(GetUnitTypeId(u), wc3ac_LsAbil[pid], slot)
            call RemoveSavedInteger(wc3ac_uht, hid, wc3ac_U_LASTSLOTORD)
            set wc3ac_LsUnit[pid] = null
        endif
        set wc3ac_LcSlot[pid] = -1
        set wc3ac_LoUnit[pid] = null
    endif
    set u = null
endfunction

function wc3ac_OnChannel takes nothing returns nothing
    local unit u = GetTriggerUnit()
    local integer hid
    if u != null then
        // v8.11: SPELL_CHANNEL ban cho MOI skill -> luu lenh luc niem + thoi diem; ProcessUnit chi coi la dang niem khi lenh hien tai van la lenh nay
        set hid = GetHandleId(u)
        call SaveBoolean(wc3ac_uht, hid, wc3ac_U_CHAN, true)
        call SaveInteger(wc3ac_uht, hid, wc3ac_U_CHANORD, GetUnitCurrentOrder(u))
        call SaveReal(wc3ac_uht, hid, wc3ac_U_CHANTIME, wc3ac_clock)
    endif
    set u = null
endfunction

function wc3ac_OnEndCast takes nothing returns nothing
    local unit u = GetTriggerUnit()
    if u != null then
        call SaveBoolean(wc3ac_uht, GetHandleId(u), wc3ac_U_CHAN, false)
        call RemoveSavedInteger(wc3ac_uht, GetHandleId(u), wc3ac_U_CHANORD)
    endif
    set u = null
endfunction

function wc3ac_OnDeath takes nothing returns nothing
    local unit u = GetTriggerUnit()
    if u != null then
        call FlushChildHashtable(wc3ac_uht, GetHandleId(u))
        call GroupRemoveUnit(wc3ac_ActiveGroup, u)
        if wc3ac_SelGrp[GetPlayerId(GetOwningPlayer(u))] != null then
            call GroupRemoveUnit(wc3ac_SelGrp[GetPlayerId(GetOwningPlayer(u))], u)
        endif
    endif
    set u = null
endfunction

// ability da hoc ma unit u dang co o o slot (0..11); 0 neu khong co
// ability da hoc ma unit u dang co o o slot (0..11); 0 neu khong co.
// v8.12: (1) o gan bang chuot trai cho loai unit; (2) object data (ABILITY_IF_BUTTON_POSITION_NORMAL_X/Y, BlzGetAbilityPosX/Y) cua skill chua gan;
//        (3) guess: o khong phai o co ban, khong la o object data cua ability nao tren unit, va chi con DUNG 1 skill da hoc chua ro o
//            (Buttonpos (0,0) / trung o / khong hop le -> WC3 tu doi cho) -> chinh la skill do (wc3ac_guessed = true, nguoi goi gan o).
function wc3ac_AbilAtSlot takes unit u, integer slot, boolean guess returns integer
    local integer tid = GetUnitTypeId(u)
    local integer i = 0
    local integer a
    local integer s
    local integer cand = 0
    local integer nc = 0
    local integer j
    local integer k
    local ability ab
    set wc3ac_guessed = false
    if slot < 0 or slot > 11 or tid == 0 then
        return 0
    endif
    set a = LoadInteger(wc3ac_tht, tid, slot)
    if a != 0 and GetUnitAbilityLevel(u, a) > 0 and LoadBoolean(wc3ac_ht, a, wc3ac_KEY_LEARNED) then
        return a
    endif
    loop
        exitwhen i >= wc3ac_LearnedN
        set a = wc3ac_LearnedAbils[i]
        if GetUnitAbilityLevel(u, a) > 0 and LoadInteger(wc3ac_tht, tid, a) == 0 then
            set s = wc3ac_ObjSlot(u, a)
            if s == slot and not wc3ac_BasicTaken(u, s) then
                return a
            endif
            if s < 0 or wc3ac_BasicTaken(u, s) then
                set nc = nc + 1
                set cand = a
            else
                // trung o voi skill da hoc khac cua unit -> 1 trong 2 bi WC3 doi cho
                set j = 0
                loop
                    exitwhen j >= wc3ac_LearnedN
                    set k = wc3ac_LearnedAbils[j]
                    if k != a and GetUnitAbilityLevel(u, k) > 0 and wc3ac_SlotOf(u, k) == s then
                        set nc = nc + 1
                        set cand = a
                        set j = wc3ac_LearnedN
                    endif
                    set j = j + 1
                endloop
            endif
        endif
        set i = i + 1
    endloop
    if not guess or nc != 1 or wc3ac_BasicTaken(u, slot) then
        return 0
    endif
    // o nay dang la o object data cua 1 ability khac tren unit (ke ca skill chua hoc) -> khong doan
    set i = 0
    loop
        exitwhen i >= 64
        set ab = BlzGetUnitAbilityByIndex(u, i)
        exitwhen ab == null
        set j = BlzGetAbilityIntegerField(ab, ABILITY_IF_BUTTON_POSITION_NORMAL_X)
        set k = BlzGetAbilityIntegerField(ab, ABILITY_IF_BUTTON_POSITION_NORMAL_Y)
        if j >= 0 and j <= 3 and k >= 0 and k <= 2 and k * 4 + j == slot and ab != BlzGetUnitAbility(u, cand) then
            set ab = null
            return 0
        endif
        set i = i + 1
    endloop
    set ab = null
    set wc3ac_guessed = true
    return cand
endfunction

// v8.13: o slot (0..11) cua unit u -> abilId skill da hoc (cung cach giai o nhu vien vang, khong doan); 0 = khong co.
//   Dung cho so cooldown + mask skill khong muc tieu cua QuickCast (wc3qol_); goi trong luong dong bo.
function wc3ac_FindAbilForSlot takes unit u, integer slot returns integer
    if u == null or slot < 0 or slot > 11 then
        return 0
    endif
    return wc3ac_AbilAtSlot(u, slot, false)
endfunction

// v8.12: unit hien tren khung ky nang cua nguoi choi pid: unit chon gan nhat, khong thi unit dau tien con song trong nhom dang chon
function wc3ac_FocusUnit takes integer pid returns unit
    local unit u = wc3ac_SelUnit[pid]
    local integer i = 0
    local integer n
    if wc3ac_Alive(u) and GetOwningPlayer(u) == Player(pid) then
        return u
    endif
    set u = null
    if wc3ac_SelGrp[pid] == null then
        return null
    endif
    set n = BlzGroupGetSize(wc3ac_SelGrp[pid])
    loop
        exitwhen i >= n
        set u = BlzGroupUnitAt(wc3ac_SelGrp[pid], i)
        if wc3ac_Alive(u) and GetOwningPlayer(u) == Player(pid) then
            return u
        endif
        set i = i + 1
    endloop
    return null
endfunction

function wc3ac_IsOn takes unit u, integer abilId returns boolean
    return LoadBoolean(wc3ac_uht, GetHandleId(u), wc3ac_U_ONBASE + abilId)
endfunction

function wc3ac_CountOn takes unit u returns integer
    local integer i = 0
    local integer n = 0
    local integer a
    loop
        exitwhen i >= wc3ac_LearnedN
        set a = wc3ac_LearnedAbils[i]
        if LoadBoolean(wc3ac_uht, GetHandleId(u), wc3ac_U_ONBASE + a) and GetUnitAbilityLevel(u, a) > 0 and not LoadBoolean(wc3ac_ht, a, wc3ac_KEY_NATIVE) then
            set n = n + 1
        endif
        set i = i + 1
    endloop
    return n
endfunction

// ve vien vang cho 12 o ky nang cua nguoi choi pid (chi may cua pid)
// v8.11: an het khi khong co unit hop le; bo qua o chua tao vien (khong goi native frame voi null)
function wc3ac_UpdateGlow takes integer pid returns nothing
    local unit u = wc3ac_FocusUnit(pid)
    local integer i = 0
    local integer a
    local boolean on
    local boolean ok = wc3ac_Alive(u) and GetOwningPlayer(u) == Player(pid) and not IsUnitHidden(u)
    if not wc3mm_uiReady then
        return
    endif
    if not wc3ac_glowBuilt then
        set u = null
        return
    endif
    loop
        exitwhen i >= 12
        set on = false
        if ok then
            set a = wc3ac_AbilAtSlot(u, i, false)
            if a != 0 and not LoadBoolean(wc3ac_ht, a, wc3ac_KEY_NATIVE) then
                set on = wc3ac_IsOn(u, a)
            endif
        endif
        if wc3ac_glow[i] != null and GetLocalPlayer() == Player(pid) then
            call BlzFrameSetVisible(wc3ac_glow[i], on)
        endif
        set i = i + 1
    endloop
    set u = null
endfunction

// v8.10: bat / tat Auto-Cast skill o o slot (0..11) cua unit dang chon cua nguoi choi p (goi trong luong dong bo).
// v8.10: bat / tat Auto-Cast skill o o slot (0..11) cua unit dang chon cua nguoi choi p (goi trong luong dong bo).
// v8.12: tim trong ca nhom dang chon; o doan duoc (WC3 doi cho) -> gan luon; bat / tat cho moi unit cung loai dang chon co skill do.
function wc3ac_ToggleSlotForPlayer takes player p, integer slot returns nothing
    local integer pid = GetPlayerId(p)
    local unit u = wc3ac_FocusUnit(pid)
    local unit v
    local integer a = 0
    local integer i = 0
    local integer n = 0
    local integer cnt = 0
    local boolean on
    if slot < 0 or slot > 11 or pid < 0 or pid >= bj_MAX_PLAYERS then
        set u = null
        set p = null
        return
    endif
    if u != null then
        set a = wc3ac_AbilAtSlot(u, slot, true)
    endif
    if a == 0 and wc3ac_SelGrp[pid] != null then
        set n = BlzGroupGetSize(wc3ac_SelGrp[pid])
        loop
            exitwhen i >= n
            set v = BlzGroupUnitAt(wc3ac_SelGrp[pid], i)
            if wc3ac_Alive(v) and GetOwningPlayer(v) == p then
                set a = wc3ac_AbilAtSlot(v, slot, true)
                if a != 0 then
                    set u = v
                    set i = n
                endif
            endif
            set i = i + 1
        endloop
    endif
    set v = null
    if u == null then
        set p = null
        return
    endif
    if a == 0 then
        // o lenh co ban (Move / Stop / Hold / Attack / Patrol) khong nhac
        if not wc3ac_BasicTaken(u, slot) then
            call wc3ac_Msg(pid, "Chưa nhận ra skill ở ô này: hãy |cffffd700bấm CHUỘT TRÁI vào ô skill|r và dùng nó 1 lần (để học đúng lệnh + đúng ô), rồi chuột phải lại để bật Auto-Cast.")
        endif
        set u = null
        set p = null
        return
    endif
    if wc3ac_guessed then
        call wc3ac_Bind(GetUnitTypeId(u), a, slot)
    endif
    if LoadBoolean(wc3ac_ht, a, wc3ac_KEY_NATIVE) then
        call wc3ac_Msg(pid, wc3ac_Name(a) + " đã có Auto-Cast gốc của Warcraft, dùng chuột phải như bình thường.")
        set u = null
        set p = null
        return
    endif
    set on = not LoadBoolean(wc3ac_uht, GetHandleId(u), wc3ac_U_ONBASE + a)
    call SaveBoolean(wc3ac_uht, GetHandleId(u), wc3ac_U_ONBASE + a, on)
    set cnt = 1
    // cung loai dang chon (vd. dam linh hoi sinh -rev) -> cung trang thai
    if wc3ac_SelGrp[pid] != null then
        set n = BlzGroupGetSize(wc3ac_SelGrp[pid])
        set i = 0
        loop
            exitwhen i >= n
            set v = BlzGroupUnitAt(wc3ac_SelGrp[pid], i)
            if v != u and wc3ac_Alive(v) and GetOwningPlayer(v) == p and GetUnitTypeId(v) == GetUnitTypeId(u) and GetUnitAbilityLevel(v, a) > 0 then
                call SaveBoolean(wc3ac_uht, GetHandleId(v), wc3ac_U_ONBASE + a, on)
                if wc3ac_CountOn(v) > 0 then
                    call GroupAddUnit(wc3ac_ActiveGroup, v)
                else
                    call GroupRemoveUnit(wc3ac_ActiveGroup, v)
                endif
                set cnt = cnt + 1
            endif
            set i = i + 1
        endloop
        set v = null
    endif
    if on then
        call wc3ac_Msg(pid, "Auto-Cast BẬT: " + wc3ac_Name(a) + " (ô " + I2S(slot + 1) + ", " + I2S(cnt) + " unit)")
    else
        call wc3ac_Msg(pid, "Auto-Cast TẮT: " + wc3ac_Name(a) + " (" + I2S(cnt) + " unit)")
    endif
    if wc3ac_CountOn(u) > 0 then
        call GroupAddUnit(wc3ac_ActiveGroup, u)
    else
        call GroupRemoveUnit(wc3ac_ActiveGroup, u)
    endif
    call wc3ac_UpdateGlow(pid)
    set u = null
    set p = null
endfunction

function wc3ac_ToggleSlot takes integer pid returns nothing
    call wc3ac_ToggleSlotForPlayer(Player(pid), wc3ac_HoverSlot[pid])
endfunction

// v8.10: 0.03s, doc chuot phai tren khung ky nang tu wc3_inv18.dll (cuc bo tung may).
// v8.10: 0.03s, doc chuot phai tren khung ky nang tu wc3_inv18.dll (cuc bo tung may).
// v8.12: + chuot trai (7794) -> gui "L<o>" qua dong bo de hoc dung o hien thi cua skill (chi khi dong bo da san sang -> khong lech may).
function wc3ac_DllPoll takes nothing returns nothing
    local integer pid = GetPlayerId(GetLocalPlayer())
    local integer v
    local integer slot
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    call UnitDropItemSlot(null, null, 7793)
    set v = UnitInventorySize(null)
    if v <= 0 then
        return
    endif
    set wc3ac_dllOn = true
    if wc3mm_uiReady and v >= 100 and v <= 111 then
        set slot = v - 100
        if wc3ac_syncOk[pid] then
            call BlzSendSyncData(wc3ac_SYNC, I2S(slot))
        elseif bj_isSinglePlayer then
            // v8.32 (review #22): chua co sync -> chi chay cuc bo khi choi 1 nguoi
            call wc3ac_ToggleSlotForPlayer(Player(pid), slot)
        endif
    endif
    call UnitDropItemSlot(null, null, 7794)
    set v = UnitInventorySize(null)
    if v > 0 then
        set wc3ac_dllL = true
    endif
    if wc3mm_uiReady and v >= 100 and v <= 111 and wc3ac_syncOk[pid] then
        call BlzSendSyncData(wc3ac_SYNC, "L" + I2S(v - 100))
    endif
endfunction

function wc3ac_OnSync takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string d = BlzGetTriggerSyncData()
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        set d = null
        return
    endif
    if d == "ping" then
        set wc3ac_syncOk[pid] = true
    elseif wc3mm_uiReady and wc3ac_syncOk[pid] and SubString(d, 0, 1) == "L" then
        // v8.12: chuot trai tren o ky nang (DLL 7794)
        call wc3ac_OnLeftClick(pid, S2I(SubString(d, 1, StringLength(d))))
    elseif wc3mm_uiReady and wc3ac_syncOk[pid] then
        call wc3ac_ToggleSlotForPlayer(Player(pid), S2I(d))
    endif
    set d = null
endfunction

function wc3ac_SyncPing takes nothing returns nothing
    call DestroyTimer(GetExpiredTimer())
    call BlzSendSyncData(wc3ac_SYNC, "ping")
endfunction

function wc3ac_OnHover takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer i = 0
    local boolean enter
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set enter = BlzGetTriggerFrameEvent() == FRAMEEVENT_MOUSE_ENTER
    loop
        exitwhen i >= 12
        if f == BlzGetOriginFrame(ORIGIN_FRAME_COMMAND_BUTTON, i) then
            if enter then
                set wc3ac_HoverSlot[pid] = i
            elseif wc3ac_HoverSlot[pid] == i then
                set wc3ac_HoverSlot[pid] = -1
            endif
            set i = 12
        endif
        set i = i + 1
    endloop
    set f = null
endfunction

function wc3ac_OnMouseDown takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    if not wc3mm_uiReady then
        return
    endif
    // v8.10: duong du phong. Tren 1.31.1 su kien nay khong toi o ky nang (SIMPLEBUTTON nuot chuot phai); khong dua vao bien cuc bo de tranh lech.
    if BlzGetTriggerPlayerMouseButton() == MOUSE_BUTTON_TYPE_RIGHT and wc3ac_HoverSlot[pid] >= 0 then
        call wc3ac_ToggleSlot(pid)
    endif
endfunction

function wc3ac_OnChat takes nothing returns nothing
    if not wc3mm_uiReady then
        return
    endif
    call wc3ac_ToggleSlot(GetPlayerId(GetTriggerPlayer()))
endfunction

function wc3ac_OnSelect takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local unit u = GetTriggerUnit()
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        set u = null
        return
    endif
    if GetTriggerEventId() == EVENT_PLAYER_UNIT_DESELECTED then
        if wc3ac_SelGrp[pid] != null then
            call GroupRemoveUnit(wc3ac_SelGrp[pid], u)
        endif
        if wc3ac_SelUnit[pid] == u then
            set wc3ac_SelUnit[pid] = null
        endif
    else
        if wc3ac_SelGrp[pid] != null then
            call GroupAddUnit(wc3ac_SelGrp[pid], u)
        endif
        set wc3ac_SelUnit[pid] = u
    endif
    call wc3ac_UpdateGlow(pid)
    set u = null
endfunction

// muc tieu hop le chung
function wc3ac_ValidTarget takes unit t, player owner returns boolean
    if not wc3ac_Alive(t) then
        return false
    endif
    if GetUnitAbilityLevel(t, 'Aloc') > 0 or GetUnitAbilityLevel(t, 'Avul') > 0 then
        return false
    endif
    if IsUnitHidden(t) or not IsUnitVisible(t, owner) then
        return false
    endif
    return true
endfunction

// chon ngau nhien deu 1 muc tieu trong tam rng quanh u. side 0 = dich, 1 = dong minh (ke ca chinh u)
function wc3ac_PickTarget takes unit u, real rng, integer side returns unit
    local player owner = GetOwningPlayer(u)
    local group g = CreateGroup()
    local unit t
    local unit pick = null
    local unit pickStruct = null
    local integer n = 0
    local integer ns = 0
    call GroupEnumUnitsInRange(g, GetUnitX(u), GetUnitY(u), rng, null)
    loop
        set t = FirstOfGroup(g)
        exitwhen t == null
        call GroupRemoveUnit(g, t)
        if wc3ac_ValidTarget(t, owner) then
            if side == 1 then
                if IsUnitAlly(t, owner) and not IsUnitType(t, UNIT_TYPE_STRUCTURE) then
                    set n = n + 1
                    if GetRandomInt(1, n) == 1 then
                        set pick = t
                    endif
                endif
            elseif IsUnitEnemy(t, owner) then
                if IsUnitType(t, UNIT_TYPE_STRUCTURE) then
                    set ns = ns + 1
                    if GetRandomInt(1, ns) == 1 then
                        set pickStruct = t
                    endif
                else
                    set n = n + 1
                    if GetRandomInt(1, n) == 1 then
                        set pick = t
                    endif
                endif
            endif
        endif
    endloop
    call DestroyGroup(g)
    set g = null
    set t = null
    set owner = null
    if pick == null and side == 0 then
        set pick = pickStruct
    endif
    set pickStruct = null
    return pick
endfunction

// v8.11: kiem tra mana an toan (gia tri am / rac / lech cap 0-based / 1-based khong chan cast)
function wc3ac_ManaOk takes unit u, integer abilId, integer lvl returns boolean
    local integer c = BlzGetUnitAbilityManaCost(u, abilId, lvl - 1)
    local real mp = GetUnitState(u, UNIT_STATE_MANA)
    local real mx = GetUnitState(u, UNIT_STATE_MAX_MANA)
    if c < 0 or c > 100000 or I2R(c) > mx + 0.5 then
        set c = BlzGetAbilityManaCost(abilId, lvl - 1)
    endif
    if c <= 0 or c > 100000 or I2R(c) > mx + 0.5 then
        // khong doc duoc gia tri hop le -> de WC3 tu tu choi lenh neu thieu mana
        return true
    endif
    return mp + 0.01 >= I2R(c)
endfunction

// v8.11: ra lenh co du phong: target -> point -> immediate (ct 3), point -> target -> immediate (ct 2)
function wc3ac_IssueAt takes unit u, integer ord, integer ct, unit t returns boolean
    if ct == 3 then
        if IssueTargetOrderById(u, ord, t) then
            return true
        endif
        if IssuePointOrderById(u, ord, GetUnitX(t), GetUnitY(t)) then
            return true
        endif
    else
        if IssuePointOrderById(u, ord, GetUnitX(t), GetUnitY(t)) then
            return true
        endif
        if IssueTargetOrderById(u, ord, t) then
            return true
        endif
    endif
    return IssueImmediateOrderById(u, ord)
endfunction

function wc3ac_TryCast takes unit u, integer abilId returns boolean
    local integer lvl = GetUnitAbilityLevel(u, abilId)
    local integer ct
    local integer ord
    local ability ab
    local real rng
    local real cd
    local unit t
    local boolean done = false
    if lvl <= 0 or LoadBoolean(wc3ac_ht, abilId, wc3ac_KEY_NATIVE) then
        return false
    endif
    set cd = BlzGetUnitAbilityCooldownRemaining(u, abilId)
    if cd > 0.05 then
        return false
    endif
    if not wc3ac_ManaOk(u, abilId, lvl) then
        return false
    endif
    set ct = LoadInteger(wc3ac_ht, abilId, wc3ac_KEY_TYPE)
    set ord = LoadInteger(wc3ac_ht, abilId, wc3ac_KEY_ORDER)
    if ord == 0 then
        return false
    endif
    if ct < 1 or ct > 3 then
        set ct = 1
    endif
    if ct == 1 then
        return IssueImmediateOrderById(u, ord)
    endif
    set ab = BlzGetUnitAbility(u, abilId)
    set rng = 0.0
    if ab != null then
        set rng = BlzGetAbilityRealLevelField(ab, ABILITY_RLF_CAST_RANGE, lvl - 1)
    endif
    set ab = null
    if rng <= 0.0 or rng > 5000.0 then
        set rng = 600.0
    elseif rng < 200.0 then
        set rng = 200.0
    endif
    set t = wc3ac_PickTarget(u, rng, LoadInteger(wc3ac_ht, abilId, wc3ac_KEY_SIDE))
    if t != null then
        set done = wc3ac_IssueAt(u, ord, ct, t)
    endif
    set t = null
    return done
endfunction

// v8.11: lenh hien tai cho phep tu cast? dung yen (0) / danh (attack) / giu vi tri / stop / smart vao dich (khong phai smart = chay)
function wc3ac_OrderAllows takes integer hid, integer ord returns boolean
    if ord == 0 or ord == 851983 or ord == 851993 or ord == 851972 then
        return true
    endif
    if ord == 851971 then
        return not LoadBoolean(wc3ac_uht, hid, wc3ac_U_MOVING)
    endif
    return false
endfunction

function wc3ac_ProcessUnit takes unit u returns boolean
    local integer hid = GetHandleId(u)
    local integer ord
    local integer i = 0
    local integer a
    if not wc3ac_Alive(u) or not udh_IsActiveHumanPlayer(GetOwningPlayer(u)) then
        return false
    endif
    if wc3ac_CountOn(u) <= 0 then
        return false
    endif
    if IsUnitHidden(u) or IsUnitPaused(u) then
        return true
    endif
    set ord = GetUnitCurrentOrder(u)
    if ord == 0 then
        // dung yen = chac chan khong chay, khong niem
        call SaveBoolean(wc3ac_uht, hid, wc3ac_U_MOVING, false)
    endif
    if LoadBoolean(wc3ac_uht, hid, wc3ac_U_CHAN) then
        if ord != 0 and ord == LoadInteger(wc3ac_uht, hid, wc3ac_U_CHANORD) and wc3ac_clock - LoadReal(wc3ac_uht, hid, wc3ac_U_CHANTIME) < 20.0 then
            return true
        endif
        call SaveBoolean(wc3ac_uht, hid, wc3ac_U_CHAN, false)
    endif
    if not wc3ac_OrderAllows(hid, ord) then
        return true
    endif
    loop
        exitwhen i >= wc3ac_LearnedN
        set a = wc3ac_LearnedAbils[i]
        if LoadBoolean(wc3ac_uht, hid, wc3ac_U_ONBASE + a) then
            set wc3ac_issuing = true
            if wc3ac_TryCast(u, a) then
                set i = wc3ac_LearnedN
            endif
            set wc3ac_issuing = false
        endif
        set i = i + 1
    endloop
    return true
endfunction

// v8.11: moi unit xu ly trong 1 luong rieng (ExecuteFunc) -> khong bi gioi han lenh / loi cua unit khac lam dung ca vong
function wc3ac_ProcessCur takes nothing returns nothing
    set wc3ac_curKeep = wc3ac_ProcessUnit(wc3ac_curU)
endfunction

function wc3ac_TickCollect takes nothing returns nothing
    local unit u = GetEnumUnit()
    if u != null and wc3ac_TickN < 1000 then
        set wc3ac_TickU[wc3ac_TickN] = u
        set wc3ac_TickN = wc3ac_TickN + 1
    endif
    set u = null
endfunction

function wc3ac_Tick takes nothing returns nothing
    local integer i = 0
    local integer n
    local unit u
    set wc3ac_clock = wc3ac_clock + 0.25
    // v8.12: luong xu ly truoc bi dung giua chung -> khong de co 'dang ra lenh tu dong' bi ket
    set wc3ac_issuing = false
    // v8.11: ForGroup + mang (vong cu dung som khi gap unit da bi xoa khoi game)
    set wc3ac_TickN = 0
    call ForGroup(wc3ac_ActiveGroup, function wc3ac_TickCollect)
    set n = wc3ac_TickN
    loop
        exitwhen i >= n
        set u = wc3ac_TickU[i]
        set wc3ac_TickU[i] = null
        set wc3ac_curU = u
        // mac dinh giu unit trong nhom: neu luong xu ly bi dung giua chung, unit van duoc quet o lan sau
        set wc3ac_curKeep = true
        call ExecuteFunc("wc3ac_ProcessCur")
        if not wc3ac_curKeep then
            call GroupRemoveUnit(wc3ac_ActiveGroup, u)
        endif
        set i = i + 1
    endloop
    set wc3ac_curU = null
    set i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if udh_IsActiveHumanPlayer(Player(i)) then
            call wc3ac_UpdateGlow(i)
        endif
        set i = i + 1
    endloop
    set u = null
endfunction

// v8.11: chat "-acinfo" - in trang thai Auto-Cast cua unit dang chon (kiem tra trong tran)
function wc3ac_OnInfo takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local unit u = wc3ac_FocusUnit(pid)
    local integer hid
    local integer i = 0
    local integer a
    local integer lvl
    local integer ord
    local string st
    if not wc3ac_Alive(u) then
        call wc3ac_Msg(pid, "Chưa chọn unit (hãy chọn 1 unit phe mình rồi gõ -acinfo).")
        set u = null
        return
    endif
    set hid = GetHandleId(u)
    set ord = GetUnitCurrentOrder(u)
    set st = "ON"
    if not IsUnitInGroup(u, wc3ac_ActiveGroup) then
        set st = "OFF"
    endif
    call DisplayTimedTextToPlayer(Player(pid), 0, 0, 20.0, "|cffe8c46a[Auto-Cast]|r " + GetUnitName(u) + " | nhóm quét: " + st + " | lệnh hiện tại: " + I2S(ord) + " " + OrderId2String(ord) + " | chạy: " + wc3ac_B(LoadBoolean(wc3ac_uht, hid, wc3ac_U_MOVING)) + " | niệm: " + wc3ac_B(LoadBoolean(wc3ac_uht, hid, wc3ac_U_CHAN)) + " | cho phép cast: " + wc3ac_B(wc3ac_OrderAllows(hid, ord)) + " | DLL: " + wc3ac_B(wc3ac_dllOn) + " | chuột trái DLL: " + wc3ac_B(wc3ac_dllL))
    loop
        exitwhen i >= wc3ac_LearnedN
        set a = wc3ac_LearnedAbils[i]
        set lvl = GetUnitAbilityLevel(u, a)
        if lvl > 0 then
            call DisplayTimedTextToPlayer(Player(pid), 0, 0, 20.0, "  " + wc3ac_Name(a) + " [" + AbilityId2String(a) + "] bật: " + wc3ac_B(wc3ac_IsOn(u, a)) + " | ô " + I2S(wc3ac_SlotOf(u, a) + 1) + " (gán chuột trái: " + wc3ac_B(LoadInteger(wc3ac_tht, GetUnitTypeId(u), a) > 0) + ", object data: " + I2S(wc3ac_ObjSlot(u, a) + 1) + ")" + " | lệnh " + I2S(LoadInteger(wc3ac_ht, a, wc3ac_KEY_ORDER)) + " " + OrderId2String(LoadInteger(wc3ac_ht, a, wc3ac_KEY_ORDER)) + " | kiểu " + I2S(LoadInteger(wc3ac_ht, a, wc3ac_KEY_TYPE)) + " | phe " + I2S(LoadInteger(wc3ac_ht, a, wc3ac_KEY_SIDE)) + " | hồi " + R2SW(BlzGetUnitAbilityCooldownRemaining(u, a), 1, 1) + "s | mana " + I2S(BlzGetUnitAbilityManaCost(u, a, lvl - 1)) + " | gốc: " + wc3ac_B(LoadBoolean(wc3ac_ht, a, wc3ac_KEY_NATIVE)))
        endif
        set i = i + 1
    endloop
    set u = null
endfunction

// v8.11: vien vang = 12 BACKDROP con cua GAME_UI (cung cha voi nut "Kho X/90" / thanh 8 o phu), dat TUYET DOI theo luoi 4x3 o ky nang
// do tu anh 1920x1080 (cung luoi DLL 7793): o (cot c, hang r; r 0 = tren) = x 0.6167 + c * 0.04352 .. + 0.0398, y dinh 0.1333 - r * 0.0436, cao 0.0389.
// Vien rong hon o 0.0015 moi canh. Khong SetAllPoints vao ORIGIN_FRAME_COMMAND_BUTTON (SIMPLEBUTTON: BACKDROP khong neo / khong hien).
function wc3ac_BuildUI takes nothing returns nothing
    local integer i = 0
    local integer c
    local integer r
    local framehandle g = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local framehandle btn
    local framehandle gl
    if wc3mm_uiAutocastTimer != null then
        call DestroyTimer(wc3mm_uiAutocastTimer)
        set wc3mm_uiAutocastTimer = null
    endif
    if wc3ac_glowBuilt then
        set g = null
        return
    endif
    if wc3ac_hoverTrig == null then
        set wc3ac_hoverTrig = CreateTrigger()
        call TriggerAddAction(wc3ac_hoverTrig, function wc3ac_OnHover)
    endif
    loop
        exitwhen i >= 12
        set c = ModuloInteger(i, 4)
        set r = i / 4
        set gl = BlzCreateFrameByType("BACKDROP", "wc3acGlow" + I2S(i), g, "", 0)
        call BlzFrameSetAbsPoint(gl, FRAMEPOINT_BOTTOMLEFT, wc3ac_GRID_X0 + I2R(c) * wc3ac_GRID_DX - wc3ac_GLOW_PAD, wc3ac_GRID_YT - I2R(r) * wc3ac_GRID_DY - wc3ac_GRID_BH - wc3ac_GLOW_PAD)
        call BlzFrameSetSize(gl, wc3ac_GRID_BW + 2.0 * wc3ac_GLOW_PAD, wc3ac_GRID_BH + 2.0 * wc3ac_GLOW_PAD)
        call BlzFrameSetTexture(gl, "UI\\wc3mm\\slot_hover.tga", 0, true)
        call BlzFrameSetEnable(gl, false)
        call BlzFrameSetVisible(gl, false)
        set wc3ac_glow[i] = gl
        // re chuot (du phong cho lenh -ac; tren 1.31.1 SIMPLEBUTTON co the khong bao su kien)
        set btn = BlzGetOriginFrame(ORIGIN_FRAME_COMMAND_BUTTON, i)
        if btn != null then
            call BlzTriggerRegisterFrameEvent(wc3ac_hoverTrig, btn, FRAMEEVENT_MOUSE_ENTER)
            call BlzTriggerRegisterFrameEvent(wc3ac_hoverTrig, btn, FRAMEEVENT_MOUSE_LEAVE)
        endif
        set i = i + 1
    endloop
    set wc3ac_glowBuilt = true
    set i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if udh_IsActiveHumanPlayer(Player(i)) then
            call wc3ac_UpdateGlow(i)
        endif
        set i = i + 1
    endloop
    set g = null
    set btn = null
    set gl = null
endfunction

function wc3ac_Init takes nothing returns nothing
    local trigger o = CreateTrigger()
    local trigger sp = CreateTrigger()
    local trigger ch = CreateTrigger()
    local trigger ec = CreateTrigger()
    local trigger d = CreateTrigger()
    local trigger s = CreateTrigger()
    local trigger md = CreateTrigger()
    local trigger c = CreateTrigger()
    local trigger sy = CreateTrigger()
    local trigger inf = CreateTrigger()
    local integer i = 0
    if wc3ac_ht == null then
        set wc3ac_ht = InitHashtable()
    endif
    if wc3ac_uht == null then
        set wc3ac_uht = InitHashtable()
    endif
    if wc3ac_ActiveGroup == null then
        set wc3ac_ActiveGroup = CreateGroup()
    endif
    if wc3ac_tht == null then
        set wc3ac_tht = InitHashtable()
    endif
    if wc3ac_nht == null then
        set wc3ac_nht = InitHashtable()
    endif
    if wc3ac_nowTmr == null then
        set wc3ac_nowTmr = CreateTimer()
        call TimerStart(wc3ac_nowTmr, 1000000.0, false, function wc3ac_Nop)
    endif
    set wc3ac_hoverTrig = CreateTrigger()
    call TriggerAddAction(wc3ac_hoverTrig, function wc3ac_OnHover)
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_ORDER, null)
        call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_POINT_ORDER, null)
        call TriggerRegisterPlayerUnitEvent(o, Player(i), EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER, null)
        call TriggerRegisterPlayerUnitEvent(sp, Player(i), EVENT_PLAYER_UNIT_SPELL_CAST, null)
        call TriggerRegisterPlayerUnitEvent(sp, Player(i), EVENT_PLAYER_UNIT_SPELL_EFFECT, null)
        // v8.12: hoc ngay khi bat dau niem (SPELL_CHANNEL) - lenh hien tai luc nay chac chan la lenh skill
        call TriggerRegisterPlayerUnitEvent(sp, Player(i), EVENT_PLAYER_UNIT_SPELL_CHANNEL, null)
        call TriggerRegisterPlayerUnitEvent(ch, Player(i), EVENT_PLAYER_UNIT_SPELL_CHANNEL, null)
        call TriggerRegisterPlayerUnitEvent(ec, Player(i), EVENT_PLAYER_UNIT_SPELL_ENDCAST, null)
        call TriggerRegisterPlayerUnitEvent(ec, Player(i), EVENT_PLAYER_UNIT_SPELL_FINISH, null)
        call TriggerRegisterPlayerUnitEvent(d, Player(i), EVENT_PLAYER_UNIT_DEATH, null)
        call TriggerRegisterPlayerUnitEvent(s, Player(i), EVENT_PLAYER_UNIT_SELECTED, null)
        call TriggerRegisterPlayerUnitEvent(s, Player(i), EVENT_PLAYER_UNIT_DESELECTED, null)
        call TriggerRegisterPlayerEvent(md, Player(i), EVENT_PLAYER_MOUSE_DOWN)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-ac", true)
        call TriggerRegisterPlayerChatEvent(inf, Player(i), "-acinfo", true)
        call BlzTriggerRegisterPlayerSyncEvent(sy, Player(i), wc3ac_SYNC, false)
        set wc3ac_syncOk[i] = false
        set wc3ac_HoverSlot[i] = -1
        set wc3ac_SelUnit[i] = null
        set wc3ac_SelGrp[i] = CreateGroup()
        set wc3ac_LcSlot[i] = -1
        set wc3ac_LcTime[i] = -100.0
        set wc3ac_BasicT[i] = -100.0
        set wc3ac_LoTime[i] = -100.0
        set wc3ac_LsTime[i] = -100.0
        set i = i + 1
    endloop
    call TriggerAddAction(o, function wc3ac_OnIssued)
    call TriggerAddAction(sp, function wc3ac_OnSpell)
    call TriggerAddAction(ch, function wc3ac_OnChannel)
    call TriggerAddAction(ec, function wc3ac_OnEndCast)
    call TriggerAddAction(d, function wc3ac_OnDeath)
    call TriggerAddAction(s, function wc3ac_OnSelect)
    call TriggerAddAction(md, function wc3ac_OnMouseDown)
    call TriggerAddAction(c, function wc3ac_OnChat)
    call TriggerAddAction(sy, function wc3ac_OnSync)
    call TriggerAddAction(inf, function wc3ac_OnInfo)
    set wc3mm_acReady = true
    call TimerStart(CreateTimer(), 0.25, true, function wc3ac_Tick)
    // v8.10: chuot phai tren khung ky nang qua DLL 7793 (0.03s, giong bo doc chuot 7771 cua kho phu); v8.12: + chuot trai 7794 (hoc o that)
    call TimerStart(CreateTimer(), 0.03, true, function wc3ac_DllPoll)
    call TimerStart(CreateTimer(), 0.50, false, function wc3ac_SyncPing)
    // UI sau khi cac module khac da nap TOC
    set wc3mm_uiAutocastTimer = CreateTimer()
    call TimerStart(wc3mm_uiAutocastTimer, 0.30, false, function wc3ac_BuildUI)
    set o = null
    set sp = null
    set ch = null
    set ec = null
    set d = null
    set s = null
    set md = null
    set c = null
    set sy = null
    set inf = null
endfunction

function wc3sl_ResetAC takes nothing returns nothing
    local integer i
    if wc3mm_uiAutocastTimer != null then
        call DestroyTimer(wc3mm_uiAutocastTimer)
        set wc3mm_uiAutocastTimer = null
    endif
    if wc3ac_hoverTrig != null then
        call DestroyTrigger(wc3ac_hoverTrig)
        set wc3ac_hoverTrig = null
    endif
    set i = 0
    loop
        exitwhen i >= 12
        set wc3ac_glow[i] = null
        set i = i + 1
    endloop
    set wc3ac_glowBuilt = false
    set i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set wc3ac_HoverSlot[i] = -1
        set wc3ac_LcTime[i] = -100.0
        set i = i + 1
    endloop
endfunction
