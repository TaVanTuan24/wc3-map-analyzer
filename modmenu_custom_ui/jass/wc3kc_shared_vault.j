//===========================================================================
// wc3kc Kho chung cho moi map - v8.45 (chi choi mot minh)
//  - F7 > Tien ich "Kho chung: BAT/TAT" (hoac -khochung). Khi BAT: nut / phim Kho Unit va Balo mo Kho chung (tab Unit / Item), -kc mo / dong.
//  - Luu bang Preload vao CustomMapData\WC3SharedVault\kc_0.pld / kc_1.pld: ghi xoay vong (the he chan / le), moi file co dong
//    dau "HKC1|<the he>" va dong cuoi "Z|<so dong>|<checksum>"; doc ca 2 file, dung file hop le co the he cao nhat.
//    Moi dong: SetPlayerName(Player(27), "<<=180 ky tu>") + ExecuteFunc("wc3kc_Take") (nhu prototype), Preload <= ~259 ky tu / dong.
//  - Cat = SAO CHEP (do trong map giu nguyen). Lay ra = tao ban sao, o trong kho chung van giu. Nut Xoa o (bam 2 lan).
//  - Lay ra: ten loai (GetObjectName) trung -> nguyen ban; map khong co loai do -> "vo" (unit / item chuan + ten, icon,
//    mo ta, HP / mana, cong, giap, toc danh, chi so cong da do luc cat); trung ma nhung khac ten -> CHAN ("Khac dinh nghia").
//  Khong dung BlzFrameSetLevel. Khong dung DLL.
//===========================================================================

function wc3kc_Msg takes integer pid, string s returns nothing
    set wc3kc_status[pid] = s
    call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Kho chung]|r " + s)
endfunction

// v8.46: ban ghi item trong tui unit (o kho chung s, o tui k) dung chung mang wc3kc_i* tai chi so 100 + s * 6 + k
function wc3kc_UI takes integer s, integer k returns integer
    return 100 + s * 6 + k
endfunction

function wc3kc_Pos takes string keys, string f returns integer
    local integer i = 0
    loop
        exitwhen i >= StringLength(keys)
        if SubString(keys, i, i + 1) == f then
            return i
        endif
        set i = i + 1
    endloop
    return -1
endfunction

// chi 1 nguoi choi that dang choi
function wc3kc_Solo takes nothing returns boolean
    local integer i = 0
    local integer n = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if GetPlayerController(Player(i)) == MAP_CONTROL_USER and GetPlayerSlotState(Player(i)) == PLAYER_SLOT_STATE_PLAYING then
            set n = n + 1
        endif
        set i = i + 1
    endloop
    return n <= 1
endfunction

function wc3kc_S2 takes integer s returns string
    if s < 10 then
        return "0" + I2S(s)
    endif
    return I2S(s)
endfunction

function wc3kc_IsAsc takes string c returns boolean
    return LoadBoolean(wc3kc_ht, 1, StringHash(c))
endfunction

function wc3kc_ChkAdd takes integer cur, integer idx, string s returns integer
    return ModuloInteger(cur + ModuloInteger(StringHash(s), 999983) * (ModuloInteger(idx, 1000) + 1), 1000000007)
endfunction

// tach chuoi "a,b,c" -> wc3kc_v[0..vn-1]
function wc3kc_Csv takes string s returns nothing
    local integer n = StringLength(s)
    local integer i = 0
    local integer st = 0
    set wc3kc_vn = 0
    if s == null or n == 0 then
        return
    endif
    loop
        exitwhen i > n
        if i == n or SubString(s, i, i + 1) == "," then
            set wc3kc_v[wc3kc_vn] = S2I(SubString(s, st, i))
            set wc3kc_vn = wc3kc_vn + 1
            set st = i + 1
        endif
        set i = i + 1
    endloop
endfunction

function wc3kc_V takes integer k returns integer
    if k < wc3kc_vn then
        return wc3kc_v[k]
    endif
    return 0
endfunction

function wc3kc_ClearU takes integer s returns nothing
    local integer k = 0
    local integer i
    set wc3kc_uOn[s] = false
    set wc3kc_uRaw[s] = 0
    set wc3kc_uLvl[s] = 0
    set wc3kc_uObj[s] = ""
    set wc3kc_uName[s] = ""
    set wc3kc_uIcon[s] = ""
    set wc3kc_uNum[s] = ""
    set wc3kc_uItm[s] = ""
    loop
        exitwhen k >= 6
        set wc3kc_uItN[s * 6 + k] = ""
        set i = wc3kc_UI(s, k)
        set wc3kc_iOn[i] = false
        set wc3kc_iRaw[i] = 0
        set wc3kc_iChg[i] = 0
        set wc3kc_iObj[i] = ""
        set wc3kc_iName[i] = ""
        set wc3kc_iIcon[i] = ""
        set wc3kc_iTip[i] = ""
        set wc3kc_iExt[i] = ""
        set wc3kc_iNum[i] = ""
        set k = k + 1
    endloop
endfunction

function wc3kc_ClearI takes integer s returns nothing
    set wc3kc_iOn[s] = false
    set wc3kc_iRaw[s] = 0
    set wc3kc_iChg[s] = 0
    set wc3kc_iObj[s] = ""
    set wc3kc_iName[s] = ""
    set wc3kc_iIcon[s] = ""
    set wc3kc_iTip[s] = ""
    set wc3kc_iExt[s] = ""
    set wc3kc_iNum[s] = ""
endfunction

function wc3kc_ClearAll takes nothing returns nothing
    local integer s = 0
    loop
        exitwhen s >= wc3kc_SLOTS
        call wc3kc_ClearU(s)
        call wc3kc_ClearI(s)
        set s = s + 1
    endloop
endfunction

function wc3kc_CountU takes nothing returns integer
    local integer s = 0
    local integer n = 0
    loop
        exitwhen s >= wc3kc_SLOTS
        if wc3kc_uOn[s] then
            set n = n + 1
        endif
        set s = s + 1
    endloop
    return n
endfunction

function wc3kc_CountI takes nothing returns integer
    local integer s = 0
    local integer n = 0
    loop
        exitwhen s >= wc3kc_SLOTS
        if wc3kc_iOn[s] then
            set n = n + 1
        endif
        set s = s + 1
    endloop
    return n
endfunction

// ~q -> dau nhay, ~~ -> ~ (xem wc3kc_Field)
function wc3kc_Unesc takes string d returns string
    local integer n = StringLength(d)
    local integer i = 0
    local string o = ""
    local string c
    loop
        exitwhen i >= n
        set c = SubString(d, i, i + 1)
        if c == "~" and i + 1 < n then
            set i = i + 1
            set c = SubString(d, i, i + 1)
            if c == "q" then
                set o = o + "\""
            else
                set o = o + c
            endif
        else
            set o = o + c
        endif
        set i = i + 1
    endloop
    return o
endfunction

// ---------------------------------------------------------------- doc file (Preloader -> moi dong goi wc3kc_Take)
function wc3kc_Take takes nothing returns nothing
    local string s = GetPlayerName(Player(27))
    local string t = SubString(s, 0, 1)
    local string f
    local string d
    local integer sl
    local integer k
    if t == "Z" then
        set wc3kc_rdZ = s
        return
    endif
    set wc3kc_rdChk = wc3kc_ChkAdd(wc3kc_rdChk, wc3kc_rdN, s)
    set wc3kc_rdN = wc3kc_rdN + 1
    if t == "H" then
        if SubString(s, 1, 5) == "KC1|" then
            set wc3kc_rdGen = S2I(SubString(s, 5, StringLength(s)))
        endif
        return
    endif
    if t != "U" and t != "I" then
        return
    endif
    set sl = S2I(SubString(s, 1, 3))
    if sl < 0 or sl >= wc3kc_SLOTS then
        return
    endif
    set f = SubString(s, 3, 4)
    set d = SubString(s, 4, StringLength(s))
    if f != "n" and f != "m" then
        set d = wc3kc_Unesc(d)
    endif
    if t == "U" then
        set wc3kc_uOn[sl] = true
        if f == "n" then
            set wc3kc_uNum[sl] = wc3kc_uNum[sl] + d
        elseif f == "m" then
            set wc3kc_uItm[sl] = wc3kc_uItm[sl] + d
        elseif f == "o" then
            set wc3kc_uObj[sl] = wc3kc_uObj[sl] + d
        elseif f == "a" then
            set wc3kc_uName[sl] = wc3kc_uName[sl] + d
        elseif f == "c" then
            set wc3kc_uIcon[sl] = wc3kc_uIcon[sl] + d
        elseif wc3kc_Pos("ghijkl", f) >= 0 then
            set k = wc3kc_UI(sl, wc3kc_Pos("ghijkl", f))
            set wc3kc_iOn[k] = true
            set wc3kc_iNum[k] = wc3kc_iNum[k] + d
        elseif wc3kc_Pos("pqrsuv", f) >= 0 then
            set k = wc3kc_UI(sl, wc3kc_Pos("pqrsuv", f))
            set wc3kc_iName[k] = wc3kc_iName[k] + d
        elseif wc3kc_Pos("wxyzAB", f) >= 0 then
            set k = wc3kc_UI(sl, wc3kc_Pos("wxyzAB", f))
            set wc3kc_iIcon[k] = wc3kc_iIcon[k] + d
        else
            set k = S2I(f)
            if k >= 0 and k < 6 and (f == "0" or k > 0) then
                set wc3kc_uItN[sl * 6 + k] = wc3kc_uItN[sl * 6 + k] + d
            endif
        endif
    else
        set wc3kc_iOn[sl] = true
        if f == "n" then
            set wc3kc_iNum[sl] = wc3kc_iNum[sl] + d
        elseif f == "o" then
            set wc3kc_iObj[sl] = wc3kc_iObj[sl] + d
        elseif f == "a" then
            set wc3kc_iName[sl] = wc3kc_iName[sl] + d
        elseif f == "c" then
            set wc3kc_iIcon[sl] = wc3kc_iIcon[sl] + d
        elseif f == "t" then
            set wc3kc_iTip[sl] = wc3kc_iTip[sl] + d
        elseif f == "x" then
            set wc3kc_iExt[sl] = wc3kc_iExt[sl] + d
        endif
    endif
endfunction

// tach so cua 1 ban ghi (luong rieng: wc3kc_psIdx 0..89 unit, 90..179 item)
function wc3kc_ParseOne takes nothing returns nothing
    local integer s = wc3kc_psIdx
    local integer k
    local integer i
    if s < wc3kc_SLOTS then
        if wc3kc_uOn[s] then
            call wc3kc_Csv(wc3kc_uNum[s])
            set wc3kc_uRaw[s] = wc3kc_V(0)
            set wc3kc_uLvl[s] = wc3kc_V(1)
            if wc3kc_uRaw[s] == 0 then
                call wc3kc_ClearU(s)
            else
                set k = 0
                loop
                    exitwhen k >= 6
                    set i = wc3kc_UI(s, k)
                    if wc3kc_iOn[i] then
                        call wc3kc_Csv(wc3kc_iNum[i])
                        set wc3kc_iRaw[i] = wc3kc_V(0)
                        set wc3kc_iChg[i] = wc3kc_V(1)
                        set wc3kc_iObj[i] = wc3kc_uItN[s * 6 + k]
                        if wc3kc_iRaw[i] == 0 then
                            set wc3kc_iOn[i] = false
                        endif
                    endif
                    set k = k + 1
                endloop
            endif
        endif
    else
        set s = s - wc3kc_SLOTS
        if wc3kc_iOn[s] then
            call wc3kc_Csv(wc3kc_iNum[s])
            set wc3kc_iRaw[s] = wc3kc_V(0)
            set wc3kc_iChg[s] = wc3kc_V(1)
            if wc3kc_iRaw[s] == 0 then
                call wc3kc_ClearI(s)
            endif
        endif
    endif
endfunction

function wc3kc_ReadFile takes string f returns boolean
    local string keep = GetPlayerName(Player(27))
    call wc3kc_ClearAll()
    set wc3kc_rdN = 0
    set wc3kc_rdChk = 0
    set wc3kc_rdGen = -1
    set wc3kc_rdZ = ""
    call Preloader("WC3SharedVault\\" + f)
    call SetPlayerName(Player(27), keep)
    return wc3kc_rdGen >= 0 and wc3kc_rdZ == "Z|" + I2S(wc3kc_rdN) + "|" + I2S(wc3kc_rdChk)
endfunction

// doc kho chung: ca 2 file, chon file hop le co the he cao nhat
function wc3kc_Load takes nothing returns nothing
    local boolean ok0
    local boolean ok1
    local integer g0
    local integer g1
    local boolean seen1
    local boolean seen0
    local integer s
    set ok0 = wc3kc_ReadFile("kc_0.pld")
    set g0 = wc3kc_rdGen
    set seen0 = wc3kc_rdN > 0 or wc3kc_rdZ != ""
    set ok1 = wc3kc_ReadFile("kc_1.pld")
    set g1 = wc3kc_rdGen
    set seen1 = wc3kc_rdN > 0 or wc3kc_rdZ != ""
    set wc3kc_note = ""
    if ok0 and (not ok1 or g0 > g1) then
        call wc3kc_ReadFile("kc_0.pld")
        set wc3kc_gen = g0
        if (not ok1) and (seen1 or g0 >= 2) then
            set wc3kc_note = "|cffffcc00Bản lưu kc_1 bị hỏng / thiếu - đang dùng bản dự phòng kc_0 (#" + I2S(g0) + ").|r"
        endif
    elseif ok1 then
        if not ok0 then
            call wc3kc_ClearAll()
            call wc3kc_ReadFile("kc_1.pld")
        endif
        set wc3kc_gen = g1
        if (not ok0) and (seen0 or g1 >= 2) then
            set wc3kc_note = "|cffffcc00Bản lưu kc_0 bị hỏng / thiếu - đang dùng bản dự phòng kc_1 (#" + I2S(g1) + ").|r"
        endif
    else
        call wc3kc_ClearAll()
        set wc3kc_gen = 0
        if seen0 or seen1 then
            set wc3kc_note = "|cffff4040Cả 2 bản lưu kho chung đều hỏng - kho chung đang trống (file cũ giữ nguyên tới lần cất tiếp theo).|r"
        endif
    endif
    set s = 0
    loop
        exitwhen s >= wc3kc_SLOTS * 2
        set wc3kc_psIdx = s
        call ExecuteFunc("wc3kc_ParseOne")
        set s = s + 1
    endloop
    set wc3kc_loaded = true
endfunction

// ---------------------------------------------------------------- ghi file
function wc3kc_Line takes string raw, string esc returns nothing
    set wc3kc_wrChk = wc3kc_ChkAdd(wc3kc_wrChk, wc3kc_wrN, raw)
    set wc3kc_wrN = wc3kc_wrN + 1
    call Preload("\")\ncall SetPlayerName(Player(27), \"" + esc + "\")\ncall ExecuteFunc(\"wc3kc_Take\")\n//")
endfunction

// 1 truong -> nhieu dong <= ~178 ky tu (da escape), chi cat truoc ky tu ASCII (khong cat giua ky tu UTF-8)
function wc3kc_Field takes string pre, string val returns nothing
    local integer n
    local integer i = 0
    local string c
    local string e = ""
    local integer el = 0
    if val == null or val == "" then
        return
    endif
    set n = StringLength(val)
    loop
        exitwhen i >= n
        set c = SubString(val, i, i + 1)
        if el >= 150 and (el >= 172 or wc3kc_IsAsc(c)) then
            call wc3kc_Line(pre + e, pre + e)
            set e = ""
            set el = 0
        endif
        // Preload tu nhan doi "\" nhung KHONG escape dau nhay -> dau nhay ghi thanh ~q, "~" thanh ~~ (wc3kc_Unesc khi doc)
        if c == "\"" then
            set e = e + "~q"
            set el = el + 2
        elseif c == "~" then
            set e = e + "~~"
            set el = el + 2
        elseif c == "\\" then
            set e = e + c
            set el = el + 2
        elseif c == "\n" then
            set e = e + "|n"
            set el = el + 2
        elseif c != "\r" then
            set e = e + c
            set el = el + 1
        endif
        set i = i + 1
    endloop
    if el > 0 then
        call wc3kc_Line(pre + e, pre + e)
    endif
endfunction

function wc3kc_WriteRec takes nothing returns nothing
    local integer s = wc3kc_wrIdx
    local string p
    local integer k = 0
    if wc3kc_wrUnit then
        set p = "U" + wc3kc_S2(s)
        call wc3kc_Field(p + "n", wc3kc_uNum[s])
        call wc3kc_Field(p + "m", wc3kc_uItm[s])
        call wc3kc_Field(p + "o", wc3kc_uObj[s])
        call wc3kc_Field(p + "a", wc3kc_uName[s])
        call wc3kc_Field(p + "c", wc3kc_uIcon[s])
        loop
            exitwhen k >= 6
            call wc3kc_Field(p + I2S(k), wc3kc_uItN[s * 6 + k])
            if wc3kc_iOn[wc3kc_UI(s, k)] then
                call wc3kc_Field(p + SubString("ghijkl", k, k + 1), wc3kc_iNum[wc3kc_UI(s, k)])
                call wc3kc_Field(p + SubString("pqrsuv", k, k + 1), wc3kc_iName[wc3kc_UI(s, k)])
                call wc3kc_Field(p + SubString("wxyzAB", k, k + 1), wc3kc_iIcon[wc3kc_UI(s, k)])
            endif
            set k = k + 1
        endloop
    else
        set p = "I" + wc3kc_S2(s)
        call wc3kc_Field(p + "n", wc3kc_iNum[s])
        call wc3kc_Field(p + "o", wc3kc_iObj[s])
        call wc3kc_Field(p + "a", wc3kc_iName[s])
        call wc3kc_Field(p + "c", wc3kc_iIcon[s])
        call wc3kc_Field(p + "t", wc3kc_iTip[s])
        call wc3kc_Field(p + "x", wc3kc_iExt[s])
    endif
endfunction

function wc3kc_Save takes nothing returns nothing
    local integer s = 0
    if not wc3kc_Solo() then
        return
    endif
    set wc3kc_gen = wc3kc_gen + 1
    set wc3kc_wrN = 0
    set wc3kc_wrChk = 0
    call PreloadGenClear()
    call PreloadGenStart()
    call wc3kc_Line("HKC1|" + I2S(wc3kc_gen), "HKC1|" + I2S(wc3kc_gen))
    loop
        exitwhen s >= wc3kc_SLOTS
        if wc3kc_uOn[s] then
            set wc3kc_wrIdx = s
            set wc3kc_wrUnit = true
            call ExecuteFunc("wc3kc_WriteRec")
        endif
        set s = s + 1
    endloop
    set s = 0
    loop
        exitwhen s >= wc3kc_SLOTS
        if wc3kc_iOn[s] then
            set wc3kc_wrIdx = s
            set wc3kc_wrUnit = false
            call ExecuteFunc("wc3kc_WriteRec")
        endif
        set s = s + 1
    endloop
    call Preload("\")\ncall SetPlayerName(Player(27), \"Z|" + I2S(wc3kc_wrN) + "|" + I2S(wc3kc_wrChk) + "\")\ncall ExecuteFunc(\"wc3kc_Take\")\n//")
    call PreloadGenEnd("WC3SharedVault\\kc_" + I2S(ModuloInteger(wc3kc_gen, 2)) + ".pld")
    set wc3kc_note = ""
endfunction

// ---------------------------------------------------------------- trang thai 1 o: 0 nguyen ban | 1 vo (map khong co loai) | 2 khac dinh nghia (chan)
function wc3kc_State takes integer raw, string obj returns integer
    local string cur = GetObjectName(raw)
    if cur == null or cur == "" then
        return 1
    endif
    if cur == obj then
        return 0
    endif
    return 2
endfunction

function wc3kc_StateU takes integer s returns integer
    return wc3kc_State(wc3kc_uRaw[s], wc3kc_uObj[s])
endfunction

function wc3kc_StateI takes integer s returns integer
    return wc3kc_State(wc3kc_iRaw[s], wc3kc_iObj[s])
endfunction

function wc3kc_FreeU takes nothing returns integer
    local integer s = 0
    loop
        exitwhen s >= wc3kc_SLOTS
        if not wc3kc_uOn[s] then
            return s
        endif
        set s = s + 1
    endloop
    return -1
endfunction

function wc3kc_FreeI takes nothing returns integer
    local integer s = 0
    loop
        exitwhen s >= wc3kc_SLOTS
        if not wc3kc_iOn[s] then
            return s
        endif
        set s = s + 1
    endloop
    return -1
endfunction

// ---------------------------------------------------------------- do chi so cong cua 1 loai item (ban sao moi tren Hero gia an, chu Neutral Passive)
function wc3kc_DummyBegin takes nothing returns boolean
    local integer a
    local integer h
    local real r
    if wc3kc_dummy != null and GetUnitTypeId(wc3kc_dummy) != 0 then
        return true
    endif
    set wc3kc_dummy = CreateUnit(Player(PLAYER_NEUTRAL_PASSIVE), 'Hpal', wc3bp_hideX, wc3bp_hideY, 0.0)
    if wc3kc_dummy == null then
        return false
    endif
    call ShowUnit(wc3kc_dummy, false)
    call SetUnitInvulnerable(wc3kc_dummy, true)
    call PauseUnit(wc3kc_dummy, true)
    if UnitInventorySize(wc3kc_dummy) == 0 then
        call UnitAddAbility(wc3kc_dummy, 'AInv')
    endif
    // HP / STR, mana / INT, giap / AGI cua map nay (de tach phan item khoi phan do thuoc tinh)
    set h = BlzGetUnitMaxHP(wc3kc_dummy)
    call SetHeroStr(wc3kc_dummy, GetHeroStr(wc3kc_dummy, false) + 10, true)
    set wc3kc_hpStr = I2R(BlzGetUnitMaxHP(wc3kc_dummy) - h) / 10.0
    call SetHeroStr(wc3kc_dummy, GetHeroStr(wc3kc_dummy, false) - 10, true)
    set h = BlzGetUnitMaxMana(wc3kc_dummy)
    call SetHeroInt(wc3kc_dummy, GetHeroInt(wc3kc_dummy, false) + 10, true)
    set wc3kc_mpInt = I2R(BlzGetUnitMaxMana(wc3kc_dummy) - h) / 10.0
    call SetHeroInt(wc3kc_dummy, GetHeroInt(wc3kc_dummy, false) - 10, true)
    set r = BlzGetUnitArmor(wc3kc_dummy)
    call SetHeroAgi(wc3kc_dummy, GetHeroAgi(wc3kc_dummy, false) + 10, true)
    set wc3kc_armAgi = (BlzGetUnitArmor(wc3kc_dummy) - r) / 10.0
    call SetHeroAgi(wc3kc_dummy, GetHeroAgi(wc3kc_dummy, false) - 10, true)
    return true
endfunction

function wc3kc_DummyEnd takes nothing returns nothing
    if wc3kc_dummy != null then
        call RemoveUnit(wc3kc_dummy)
        set wc3kc_dummy = null
    endif
endfunction

function wc3kc_R10 takes real v returns integer
    if v >= 0 then
        return R2I(v * 10.0 + 0.5)
    endif
    return R2I(v * 10.0 - 0.5)
endfunction

// wc3kc_m: 0 STR 1 AGI 2 INT 3 HP 4 mana 5 giap x10 6 toc chay
function wc3kc_Measure takes integer raw returns nothing
    local unit d = wc3kc_dummy
    local item c
    local integer k = 0
    local integer s0
    local integer a0
    local integer i0
    local integer h0
    local integer m0
    local real r0
    local real v0
    local integer d0
    set wc3kc_mDmg = 0
    loop
        exitwhen k > 6
        set wc3kc_m[k] = 0
        set k = k + 1
    endloop
    if d == null or GetUnitTypeId(d) == 0 then
        set d = null
        return
    endif
    set s0 = GetHeroStr(d, true)
    set a0 = GetHeroAgi(d, true)
    set i0 = GetHeroInt(d, true)
    set h0 = BlzGetUnitMaxHP(d)
    set m0 = BlzGetUnitMaxMana(d)
    set r0 = BlzGetUnitArmor(d)
    set v0 = GetUnitMoveSpeed(d)
    set d0 = BlzGetUnitBaseDamage(d, 0)
    set c = CreateItem(raw, GetUnitX(d), GetUnitY(d))
    if c != null then
        call UnitAddItem(d, c)
        if UnitHasItem(d, c) then
            set wc3kc_m[0] = GetHeroStr(d, true) - s0
            set wc3kc_m[1] = GetHeroAgi(d, true) - a0
            set wc3kc_m[2] = GetHeroInt(d, true) - i0
            set wc3kc_m[3] = BlzGetUnitMaxHP(d) - h0 - R2I(I2R(wc3kc_m[0]) * wc3kc_hpStr + 0.5)
            set wc3kc_m[4] = BlzGetUnitMaxMana(d) - m0 - R2I(I2R(wc3kc_m[2]) * wc3kc_mpInt + 0.5)
            set wc3kc_m[5] = wc3kc_R10(BlzGetUnitArmor(d) - r0 - I2R(wc3kc_m[1]) * wc3kc_armAgi)
            set wc3kc_m[6] = R2I(GetUnitMoveSpeed(d) - v0 + 0.5)
            set wc3kc_mDmg = BlzGetUnitBaseDamage(d, 0) - d0
        endif
        call RemoveItem(c)
    endif
    set c = null
    set d = null
endfunction

// so dung truoc tu khoa trong mo ta, vd "+25 Damage", "|cff..+15|r sát thương" (khong co -> 0)
function wc3kc_StartsAny takes string s, integer i, string keys returns boolean
    local integer n = StringLength(keys)
    local integer a = 0
    local integer b = 0
    local string k
    loop
        exitwhen b > n
        if b == n or SubString(keys, b, b + 1) == ";" then
            set k = SubString(keys, a, b)
            if k != "" and SubString(s, i, i + StringLength(k)) == k then
                return true
            endif
            set a = b + 1
        endif
        set b = b + 1
    endloop
    return false
endfunction

function wc3kc_TipNum takes string s, string keys, boolean pct returns integer
    local integer n = StringLength(s)
    local integer i = 0
    local integer j
    local integer v
    local string c
    if s == null then
        return 0
    endif
    loop
        exitwhen i >= n
        if SubString(s, i, i + 1) == "+" then
            set j = i + 1
            loop
                exitwhen j >= n
                set c = SubString(s, j, j + 1)
                exitwhen c != "0" and c != "1" and c != "2" and c != "3" and c != "4" and c != "5" and c != "6" and c != "7" and c != "8" and c != "9"
                set j = j + 1
            endloop
            if j > i + 1 then
                set v = S2I(SubString(s, i + 1, j))
                if pct then
                    if SubString(s, j, j + 1) == "%" then
                        set j = j + 1
                    else
                        set j = n
                    endif
                endif
                loop
                    exitwhen j >= n
                    if SubString(s, j, j + 2) == "|r" then
                        set j = j + 2
                    elseif SubString(s, j, j + 1) == " " then
                        set j = j + 1
                    else
                        exitwhen true
                    endif
                endloop
                if j < n and wc3kc_StartsAny(s, j, keys) then
                    return v
                endif
            endif
        endif
        set i = i + 1
    endloop
    return 0
endfunction

// kieu mo ta goc Blizzard: "... attack damage of the Hero by 12 ...", "... attack rate ... by 15% ..." (tu khoa roi "by N" trong 40 ky tu)
function wc3kc_TipBy takes string s, string key, boolean pct returns integer
    local integer n = StringLength(s)
    local integer kl = StringLength(key)
    local integer i = 0
    local integer j
    local integer e
    local string c
    if s == null then
        return 0
    endif
    loop
        exitwhen i + kl > n
        if SubString(s, i, i + kl) == key then
            set j = i + kl
            loop
                exitwhen j + 3 > n or j > i + kl + 40
                if SubString(s, j, j + 3) == "by " then
                    set j = j + 3
                    loop
                        exitwhen SubString(s, j, j + 2) != "|c" or j + 10 > n
                        set j = j + 10
                    endloop
                    set e = j
                    loop
                        exitwhen e >= n
                        set c = SubString(s, e, e + 1)
                        exitwhen c != "0" and c != "1" and c != "2" and c != "3" and c != "4" and c != "5" and c != "6" and c != "7" and c != "8" and c != "9"
                        set e = e + 1
                    endloop
                    if e > j and ((not pct) or SubString(s, e, e + 1) == "%" or SubString(s, e, e + 3) == "|r%") then
                        return S2I(SubString(s, j, e))
                    endif
                    return 0
                endif
                set j = j + 1
            endloop
        endif
        set i = i + 1
    endloop
    return 0
endfunction

// ---------------------------------------------------------------- tao ban ghi tu unit / item trong map
// v8.45: unit / item "vo" ghi ma + ten loai GOC (hashtable wc3kc_ht: 1 ma goc, 2 ten loai goc, 3 icon goc, 4 mo ta dai goc, 10.. chi so)
function wc3kc_PutUnit takes unit u returns integer
    local integer s = wc3kc_FreeU()
    local integer hid = GetHandleId(u)
    local integer raw = GetUnitTypeId(u)
    local string obj = GetObjectName(raw)
    local string icon
    local integer w = 0
    local integer k = 0
    local integer fl = 0
    local item it
    local integer ir
    local string io
    local string itm = ""
    if s < 0 then
        return -1
    endif
    set icon = BlzGetAbilityIcon(raw)
    if LoadInteger(wc3kc_ht, hid, 1) != 0 then
        set raw = LoadInteger(wc3kc_ht, hid, 1)
        set obj = LoadStr(wc3kc_ht, hid, 2)
        set icon = LoadStr(wc3kc_ht, hid, 3)
    endif
    if icon == null or icon == "" then
        set icon = "ReplaceableTextures\\CommandButtons\\BTNSelectHeroOn.blp"
    endif
    if BlzGetUnitBaseDamage(u, 0) + BlzGetUnitDiceNumber(u, 0) * BlzGetUnitDiceSides(u, 0) <= 0 then
        set w = 1
    endif
    if IsUnitType(u, UNIT_TYPE_FLYING) then
        set fl = fl + 1
    endif
    if IsUnitType(u, UNIT_TYPE_RANGED_ATTACKER) then
        set fl = fl + 2
    endif
    call wc3kc_ClearU(s)
    set wc3kc_uOn[s] = true
    set wc3kc_uRaw[s] = raw
    set wc3kc_uLvl[s] = GetUnitLevel(u)
    set wc3kc_uObj[s] = obj
    set wc3kc_uName[s] = GetUnitName(u)
    set wc3kc_uIcon[s] = icon
    set wc3kc_uNum[s] = I2S(raw) + "," + I2S(GetUnitLevel(u)) + "," + I2S(BlzGetUnitMaxHP(u)) + "," + I2S(BlzGetUnitMaxMana(u)) + "," + I2S(R2I(GetWidgetLife(u) * 1000.0 / RMaxBJ(1.0, I2R(BlzGetUnitMaxHP(u))))) + "," + I2S(R2I(GetUnitState(u, UNIT_STATE_MANA) * 1000.0 / RMaxBJ(1.0, I2R(BlzGetUnitMaxMana(u))))) + "," + I2S(BlzGetUnitBaseDamage(u, w)) + "," + I2S(BlzGetUnitDiceNumber(u, w)) + "," + I2S(BlzGetUnitDiceSides(u, w)) + "," + I2S(R2I(BlzGetUnitAttackCooldown(u, w) * 1000.0 + 0.5)) + "," + I2S(wc3kc_R10(BlzGetUnitArmor(u))) + "," + I2S(R2I(GetUnitMoveSpeed(u) + 0.5)) + "," + I2S(UnitInventorySize(u)) + "," + I2S(fl)
    loop
        exitwhen k >= 6
        set it = UnitItemInSlot(u, k)
        set ir = 0
        set io = ""
        if it != null then
            set ir = GetItemTypeId(it)
            set io = GetObjectName(ir)
            if LoadInteger(wc3kc_ht, GetHandleId(it), 1) != 0 then
                set ir = LoadInteger(wc3kc_ht, GetHandleId(it), 1)
                set io = LoadStr(wc3kc_ht, GetHandleId(it), 2)
            endif
            set itm = itm + I2S(ir) + "," + I2S(GetItemCharges(it))
        else
            set itm = itm + "0,0"
        endif
        if k < 5 then
            set itm = itm + ","
        endif
        set wc3kc_uItN[s * 6 + k] = io
        set k = k + 1
    endloop
    set wc3kc_uItm[s] = itm
    set it = null
    return s
endfunction

function wc3kc_PutItemAt takes item it, integer s returns integer
    local integer hid = GetHandleId(it)
    local integer raw = GetItemTypeId(it)
    local string obj = GetObjectName(raw)
    local string ext = BlzGetItemExtendedTooltip(it)
    local string tip = BlzGetItemTooltip(it)
    local integer dmg
    local integer asp
    if s < 0 then
        return -1
    endif
    if ext == null or ext == "" then
        set ext = BlzGetItemDescription(it)
    endif
    if LoadInteger(wc3kc_ht, hid, 1) != 0 then
        // ban sao cua 1 item "vo": giu ma / ten loai / mo ta / chi so goc
        set raw = LoadInteger(wc3kc_ht, hid, 1)
        set obj = LoadStr(wc3kc_ht, hid, 2)
        set ext = LoadStr(wc3kc_ht, hid, 4)
        set wc3kc_m[0] = LoadInteger(wc3kc_ht, hid, 10)
        set wc3kc_m[1] = LoadInteger(wc3kc_ht, hid, 11)
        set wc3kc_m[2] = LoadInteger(wc3kc_ht, hid, 12)
        set wc3kc_m[3] = LoadInteger(wc3kc_ht, hid, 13)
        set wc3kc_m[4] = LoadInteger(wc3kc_ht, hid, 14)
        set wc3kc_m[5] = LoadInteger(wc3kc_ht, hid, 15)
        set wc3kc_m[6] = LoadInteger(wc3kc_ht, hid, 16)
        set dmg = LoadInteger(wc3kc_ht, hid, 17)
        set asp = LoadInteger(wc3kc_ht, hid, 18)
    else
        call wc3kc_Measure(raw)
        set dmg = wc3kc_TipNum(tip + " " + ext, "Damage;damage;DAMAGE;Attack;attack;Dmg;dmg;Sát thương;sát thương;Sát Thương;Công;công;Tấn công;tấn công", false)
        set asp = wc3kc_TipNum(tip + " " + ext, "Attack Speed;attack speed;Attack speed;IAS;Tốc đánh;tốc đánh;Tốc độ đánh;tốc độ đánh", true)
        if dmg == 0 then
            set dmg = wc3kc_TipBy(ext, "damage", false)
        endif
        if dmg == 0 then
            set dmg = wc3kc_TipBy(ext, "Damage", false)
        endif
        if dmg == 0 and wc3kc_mDmg > 0 then
            set dmg = wc3kc_mDmg
        endif
        if asp == 0 then
            set asp = wc3kc_TipBy(ext, "attack rate", true)
        endif
        if asp == 0 then
            set asp = wc3kc_TipBy(ext, "attack speed", true)
        endif
    endif
    if ext != null and StringLength(ext) > 520 then
        set ext = SubString(ext, 0, 520)
    endif
    call wc3kc_ClearI(s)
    set wc3kc_iOn[s] = true
    set wc3kc_iRaw[s] = raw
    set wc3kc_iChg[s] = GetItemCharges(it)
    set wc3kc_iObj[s] = obj
    set wc3kc_iName[s] = GetItemName(it)
    set wc3kc_iIcon[s] = BlzGetItemIconPath(it)
    set wc3kc_iTip[s] = tip
    set wc3kc_iExt[s] = ext
    set wc3kc_iNum[s] = I2S(raw) + "," + I2S(GetItemCharges(it)) + "," + I2S(GetItemLevel(it)) + "," + I2S(GetHandleId(GetItemType(it))) + "," + I2S(wc3kc_m[0]) + "," + I2S(wc3kc_m[1]) + "," + I2S(wc3kc_m[2]) + "," + I2S(wc3kc_m[3]) + "," + I2S(wc3kc_m[4]) + "," + I2S(wc3kc_m[5]) + "," + I2S(wc3kc_m[6]) + "," + I2S(dmg) + "," + I2S(asp)
    return s
endfunction

function wc3kc_PutItem takes item it returns integer
    local integer s = wc3kc_FreeI()
    if s < 0 then
        return -1
    endif
    return wc3kc_PutItemAt(it, s)
endfunction

// v8.46: ban ghi day du (ten, icon, chi so) cho do trong tui unit -> lay ra o map khac: nguyen ban / vo / chan nhu item thuong
function wc3kc_PutUnitItems takes unit u, integer s returns nothing
    local integer k = 0
    local item it
    loop
        exitwhen k >= 6
        set it = UnitItemInSlot(u, k)
        if it != null then
            call wc3kc_PutItemAt(it, wc3kc_UI(s, k))
            // ten loai goc da ghi o PutUnit (uItN), giu khop voi iObj
            set wc3kc_iObj[wc3kc_UI(s, k)] = wc3kc_uItN[s * 6 + k]
        endif
        set k = k + 1
    endloop
    set it = null
endfunction

// 1 unit / 1 luong (do dac do trong tui ton op): wc3kc_cuU -> wc3kc_cuR (o kho chung hoac -1)
function wc3kc_PutUnitX takes nothing returns nothing
    set wc3kc_cuR = wc3kc_PutUnit(wc3kc_cuU)
    if wc3kc_cuR >= 0 then
        call wc3kc_PutUnitItems(wc3kc_cuU, wc3kc_cuR)
    endif
endfunction

// ---------------------------------------------------------------- chi so cua item "vo": cong vao unit cam do (nhat), tru lai khi bo
function wc3kc_ShellApply takes unit u, item it, boolean on returns nothing
    local integer hid = GetHandleId(it)
    local integer sg = 1
    local integer v
    local real f
    if u == null or LoadInteger(wc3kc_ht, hid, 1) == 0 then
        return
    endif
    if on then
        if LoadBoolean(wc3kc_ht, hid, 30) then
            return
        endif
        call SaveBoolean(wc3kc_ht, hid, 30, true)
        call SaveUnitHandle(wc3kc_ht, hid, 31, u)
        call SaveBoolean(wc3kc_ht, hid, 32, IsUnitType(u, UNIT_TYPE_HERO))
    else
        if not LoadBoolean(wc3kc_ht, hid, 30) then
            return
        endif
        call SaveBoolean(wc3kc_ht, hid, 30, false)
        set u = LoadUnitHandle(wc3kc_ht, hid, 31)
        if u == null or GetUnitTypeId(u) == 0 then
            return
        endif
        set sg = -1
    endif
    if LoadBoolean(wc3kc_ht, hid, 32) then
        set v = LoadInteger(wc3kc_ht, hid, 10)
        if v != 0 then
            call SetHeroStr(u, GetHeroStr(u, false) + sg * v, true)
        endif
        set v = LoadInteger(wc3kc_ht, hid, 11)
        if v != 0 then
            call SetHeroAgi(u, GetHeroAgi(u, false) + sg * v, true)
        endif
        set v = LoadInteger(wc3kc_ht, hid, 12)
        if v != 0 then
            call SetHeroInt(u, GetHeroInt(u, false) + sg * v, true)
        endif
    endif
    set v = LoadInteger(wc3kc_ht, hid, 13)
    if v != 0 then
        call BlzSetUnitMaxHP(u, IMaxBJ(1, BlzGetUnitMaxHP(u) + sg * v))
        if sg > 0 then
            call SetWidgetLife(u, GetWidgetLife(u) + v)
        endif
    endif
    set v = LoadInteger(wc3kc_ht, hid, 14)
    if v != 0 then
        call BlzSetUnitMaxMana(u, IMaxBJ(0, BlzGetUnitMaxMana(u) + sg * v))
    endif
    set v = LoadInteger(wc3kc_ht, hid, 15)
    if v != 0 then
        call BlzSetUnitArmor(u, BlzGetUnitArmor(u) + I2R(sg * v) / 10.0)
    endif
    set v = LoadInteger(wc3kc_ht, hid, 16)
    if v != 0 then
        call SetUnitMoveSpeed(u, GetUnitMoveSpeed(u) + sg * v)
    endif
    set v = LoadInteger(wc3kc_ht, hid, 17)
    if v != 0 then
        call BlzSetUnitBaseDamage(u, BlzGetUnitBaseDamage(u, 0) + sg * v, 0)
    endif
    set v = LoadInteger(wc3kc_ht, hid, 18)
    if v > 0 then
        set f = 1.0 + I2R(v) / 100.0
        if sg > 0 then
            call BlzSetUnitAttackCooldown(u, BlzGetUnitAttackCooldown(u, 0) / f, 0)
        else
            call BlzSetUnitAttackCooldown(u, BlzGetUnitAttackCooldown(u, 0) * f, 0)
        endif
    endif
endfunction

function wc3kc_OnPickup takes nothing returns nothing
    call wc3kc_ShellApply(GetTriggerUnit(), GetManipulatedItem(), true)
endfunction

function wc3kc_OnDrop takes nothing returns nothing
    call wc3kc_ShellApply(GetTriggerUnit(), GetManipulatedItem(), false)
endfunction

// ---------------------------------------------------------------- lay ra
function wc3kc_HeroXY takes integer pid returns unit
    local unit h = udh_SelectedHeroOf(Player(pid))
    if h == null then
        set h = udh_RandomHeroOf(Player(pid))
    endif
    return h
endfunction

function wc3kc_Has takes integer raw returns boolean
    local string n = GetObjectName(raw)
    return n != null and n != ""
endfunction

function wc3kc_ShellBase takes integer fl returns integer
    if ModuloInteger(fl, 2) == 1 and wc3kc_Has('hgry') then
        return 'hgry'
    elseif fl >= 2 and wc3kc_Has('hrif') then
        return 'hrif'
    elseif wc3kc_Has('hfoo') then
        return 'hfoo'
    elseif wc3kc_Has('hkni') then
        return 'hkni'
    elseif wc3kc_Has('ogru') then
        return 'ogru'
    elseif wc3kc_Has('hpea') then
        return 'hpea'
    endif
    return 0
endfunction

// thu 1 loai item: co trong map, khong phai powerup, khong co ability khi cam (dummy) -> luu wc3kc_ibase
function wc3kc_TryBase takes integer raw returns boolean
    local item it
    local boolean ok = false
    if not wc3kc_Has(raw) then
        return false
    endif
    set it = CreateItem(raw, wc3bp_hideX, wc3bp_hideY)
    if it == null then
        return false
    endif
    if not IsItemPowerup(it) and UnitAddItem(wc3kc_dummy, it) then
        set ok = BlzGetItemAbilityByIndex(it, 0) == null
    endif
    call RemoveItem(it)
    set it = null
    if ok then
        set wc3kc_ibase = raw
    endif
    return ok
endfunction

// loai item lam "vo": uu tien item chuan khong ability (Cheese...); map bo het item chuan -> do custom I000..I03Z khong ability
function wc3kc_FindBase takes nothing returns nothing
    local string a = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    local integer i = 0
    local integer k
    local integer c1
    local integer c2
    set wc3kc_ibase = -1
    if wc3kc_TryBase('ches') or wc3kc_TryBase('phlt') or wc3kc_TryBase('glsk') or wc3kc_TryBase('engs') or wc3kc_TryBase('ledg') or wc3kc_TryBase('k3m1') or wc3kc_TryBase('dkfw') or wc3kc_TryBase('sehr') or wc3kc_TryBase('jpnt') or wc3kc_TryBase('gopr') then
        return
    endif
    loop
        exitwhen i >= 4
        set k = 0
        loop
            exitwhen k >= 36
            set c1 = 48 + i
            if k < 10 then
                set c2 = 48 + k
            else
                set c2 = 55 + k
            endif
            if wc3kc_TryBase('I000' + (c1 - 48) * 256 + (c2 - 48)) then
                return
            endif
            set k = k + 1
        endloop
        set i = i + 1
    endloop
endfunction

function wc3kc_ShellItemBase takes nothing returns integer
    if wc3kc_ibase == 0 then
        if wc3kc_DummyBegin() then
            call ExecuteFunc("wc3kc_FindBase")
            call wc3kc_DummyEnd()
        endif
    endif
    if wc3kc_ibase > 0 then
        return wc3kc_ibase
    endif
    return 0
endfunction

function wc3kc_StatLine takes integer s returns string
    local string r = ""
    call wc3kc_Csv(wc3kc_iNum[s])
    if wc3kc_V(11) != 0 then
        set r = r + " +" + I2S(wc3kc_V(11)) + " công"
    endif
    if wc3kc_V(9) != 0 then
        set r = r + " +" + R2SW(I2R(wc3kc_V(9)) / 10.0, 1, 1) + " giáp"
    endif
    if wc3kc_V(4) != 0 then
        set r = r + " +" + I2S(wc3kc_V(4)) + " STR"
    endif
    if wc3kc_V(5) != 0 then
        set r = r + " +" + I2S(wc3kc_V(5)) + " AGI"
    endif
    if wc3kc_V(6) != 0 then
        set r = r + " +" + I2S(wc3kc_V(6)) + " INT"
    endif
    if wc3kc_V(7) != 0 then
        set r = r + " +" + I2S(wc3kc_V(7)) + " HP"
    endif
    if wc3kc_V(8) != 0 then
        set r = r + " +" + I2S(wc3kc_V(8)) + " mana"
    endif
    if wc3kc_V(10) != 0 then
        set r = r + " +" + I2S(wc3kc_V(10)) + " tốc chạy"
    endif
    if wc3kc_V(12) != 0 then
        set r = r + " +" + I2S(wc3kc_V(12)) + "% tốc đánh"
    endif
    return r
endfunction

function wc3kc_MakeItem takes integer s, real x, real y returns item
    local integer st = wc3kc_StateI(s)
    local item it = null
    local integer hid
    local integer k
    local string sl
    if st == 2 then
        return null
    endif
    if st == 0 then
        set it = CreateItem(wc3kc_iRaw[s], x, y)
        if it != null then
            if wc3kc_iChg[s] > 0 then
                call SetItemCharges(it, wc3kc_iChg[s])
            endif
            if wc3kc_iName[s] != "" and wc3kc_iName[s] != GetItemName(it) then
                call BlzSetItemName(it, wc3kc_iName[s])
            endif
            return it
        endif
    endif
    // vo: item chuan khong co ability + ten / icon / mo ta + chi so (cong khi Hero nhat)
    set k = wc3kc_ShellItemBase()
    if k == 0 then
        return null
    endif
    set it = CreateItem(k, x, y)
    if it == null then
        return null
    endif
    set hid = GetHandleId(it)
    set sl = wc3kc_StatLine(s)
    call BlzSetItemName(it, wc3kc_iName[s])
    if wc3kc_iIcon[s] != "" then
        call BlzSetItemIconPath(it, wc3kc_iIcon[s])
    endif
    call BlzSetItemTooltip(it, wc3kc_iTip[s])
    call BlzSetItemExtendedTooltip(it, wc3kc_iExt[s] + "|n|n|cff80c0ff[Kho chung - bản vỏ]|r" + sl)
    call BlzSetItemDescription(it, "[Kho chung - bản vỏ]" + sl)
    if wc3kc_iChg[s] > 0 then
        call SetItemCharges(it, wc3kc_iChg[s])
    endif
    call SaveInteger(wc3kc_ht, hid, 1, wc3kc_iRaw[s])
    call SaveStr(wc3kc_ht, hid, 2, wc3kc_iObj[s])
    call SaveStr(wc3kc_ht, hid, 3, wc3kc_iIcon[s])
    call SaveStr(wc3kc_ht, hid, 4, wc3kc_iExt[s])
    call wc3kc_Csv(wc3kc_iNum[s])
    set k = 0
    loop
        exitwhen k > 6
        call SaveInteger(wc3kc_ht, hid, 10 + k, wc3kc_V(4 + k))
        set k = k + 1
    endloop
    call SaveInteger(wc3kc_ht, hid, 17, wc3kc_V(11))
    call SaveInteger(wc3kc_ht, hid, 18, wc3kc_V(12))
    return it
endfunction

function wc3kc_TakeItem takes integer pid, integer s returns nothing
    local unit h = wc3kc_HeroXY(pid)
    local real x
    local real y
    local item it
    local string wh
    local integer st
    if s < 0 or s >= wc3kc_SLOTS or not wc3kc_iOn[s] then
        call wc3kc_Msg(pid, "Chọn 1 ô có đồ trước.")
        set h = null
        return
    endif
    set st = wc3kc_StateI(s)
    if st == 2 then
        call wc3kc_Msg(pid, "|cffff4040Không lấy được:|r map này có mã " + wc3mm_Id2S(wc3kc_iRaw[s]) + " nhưng là \"" + GetObjectName(wc3kc_iRaw[s]) + "\" (khác định nghĩa).")
        set h = null
        return
    endif
    if h != null then
        set x = GetUnitX(h)
        set y = GetUnitY(h)
    else
        set x = GetStartLocationX(GetPlayerStartLocation(Player(pid)))
        set y = GetStartLocationY(GetPlayerStartLocation(Player(pid)))
    endif
    set it = wc3kc_MakeItem(s, x, y)
    if it == null then
        call wc3kc_Msg(pid, "|cffff4040Không tạo được item:|r map này không có loại item nào dùng làm bản vỏ (item không kỹ năng).")
        set h = null
        return
    endif
    if wc3mm_bpReady and wc3bp_StoreFrom(pid, null, it) then
        set wh = "vào Balo"
    elseif h != null and UnitAddItem(h, it) then
        set wh = "vào túi Hero"
    else
        set wh = "ra đất cạnh Hero"
    endif
    if st == 1 or LoadInteger(wc3kc_ht, GetHandleId(it), 1) != 0 then
        call wc3kc_Msg(pid, "Đã lấy |cff80c0ffbản vỏ|r \"" + wc3kc_iName[s] + "\" " + wh + " (ô kho chung vẫn giữ).")
    else
        call wc3kc_Msg(pid, "Đã lấy bản sao \"" + wc3kc_iName[s] + "\" " + wh + " (ô kho chung vẫn giữ).")
    endif
    set it = null
    set h = null
endfunction

// v8.46: map / trigger co the cho unit 'AInv' cap 1 nhung 0 o (UnitInventorySize = 0, them lai bao false) -> go roi them lai
function wc3kc_EnsureInv takes unit u returns nothing
    if UnitInventorySize(u) > 0 then
        return
    endif
    if GetUnitAbilityLevel(u, 'AInv') > 0 then
        call UnitRemoveAbility(u, 'AInv')
    endif
    call UnitAddAbility(u, 'AInv')
endfunction

function wc3kc_TakeUnit takes integer pid, integer s returns nothing
    local unit h = wc3kc_HeroXY(pid)
    local unit u = null
    local real x
    local real y
    local integer st
    local integer k = 0
    local integer skip = 0
    local integer ir
    local integer ic
    local integer shell = 0
    local item it
    local integer array ra
    local integer array rc
    local integer ix
    local integer nb = 0
    local integer nv = 0
    local string bl = ""
    if s < 0 or s >= wc3kc_SLOTS or not wc3kc_uOn[s] then
        call wc3kc_Msg(pid, "Chọn 1 ô có unit trước.")
        set h = null
        return
    endif
    set st = wc3kc_StateU(s)
    if st == 2 then
        call wc3kc_Msg(pid, "|cffff4040Không lấy được:|r map này có mã " + wc3mm_Id2S(wc3kc_uRaw[s]) + " nhưng là \"" + GetObjectName(wc3kc_uRaw[s]) + "\" (khác định nghĩa).")
        set h = null
        return
    endif
    if h != null then
        set x = GetUnitX(h) + 64.0
        set y = GetUnitY(h) - 64.0
    else
        set x = GetStartLocationX(GetPlayerStartLocation(Player(pid)))
        set y = GetStartLocationY(GetPlayerStartLocation(Player(pid)))
    endif
    call wc3kc_Csv(wc3kc_uNum[s])
    if st == 0 then
        set u = CreateUnit(Player(pid), wc3kc_uRaw[s], x, y, 270.0)
    endif
    if u == null then
        set shell = 1
        set u = CreateUnit(Player(pid), wc3kc_ShellBase(wc3kc_V(13)), x, y, 270.0)
        if u == null then
            call wc3kc_Msg(pid, "|cffff4040Không tạo được unit.|r")
            set h = null
            return
        endif
        if GetUnitAbilityLevel(u, 'Adef') > 0 then
            call UnitRemoveAbility(u, 'Adef')
        endif
        call BlzSetUnitMaxHP(u, IMaxBJ(1, wc3kc_V(2)))
        call BlzSetUnitMaxMana(u, IMaxBJ(0, wc3kc_V(3)))
        call BlzSetUnitBaseDamage(u, wc3kc_V(6), 0)
        call BlzSetUnitDiceNumber(u, IMaxBJ(1, wc3kc_V(7)), 0)
        call BlzSetUnitDiceSides(u, IMaxBJ(1, wc3kc_V(8)), 0)
        if wc3kc_V(9) > 0 then
            call BlzSetUnitAttackCooldown(u, I2R(wc3kc_V(9)) / 1000.0, 0)
        endif
        call BlzSetUnitArmor(u, I2R(wc3kc_V(10)) / 10.0)
        if wc3kc_V(11) > 0 then
            call SetUnitMoveSpeed(u, I2R(wc3kc_V(11)))
        endif
        if wc3kc_V(12) > 0 then
            call wc3kc_EnsureInv(u)
        endif
        call SaveInteger(wc3kc_ht, GetHandleId(u), 1, wc3kc_uRaw[s])
        call SaveStr(wc3kc_ht, GetHandleId(u), 2, wc3kc_uObj[s])
        call SaveStr(wc3kc_ht, GetHandleId(u), 3, wc3kc_uIcon[s])
    endif
    if wc3kc_uName[s] != "" and wc3kc_uName[s] != GetUnitName(u) then
        call BlzSetUnitName(u, wc3kc_uName[s])
    endif
    call SetWidgetLife(u, RMaxBJ(1.0, I2R(BlzGetUnitMaxHP(u)) * I2R(wc3kc_V(4)) / 1000.0))
    call SetUnitState(u, UNIT_STATE_MANA, I2R(BlzGetUnitMaxMana(u)) * I2R(wc3kc_V(5)) / 1000.0)
    // do trong tui: nguyen ban / vo (ban ghi v8.46) / chan (khac dinh nghia); ban ghi v8.45 chi co ma -> chi nguyen ban
    call wc3kc_Csv(wc3kc_uItm[s])
    loop
        exitwhen k >= 6
        set ra[k] = wc3kc_V(k * 2)
        set rc[k] = wc3kc_V(k * 2 + 1)
        set k = k + 1
    endloop
    set k = 0
    loop
        exitwhen k >= 6
        set ir = ra[k]
        set ic = rc[k]
        set ix = wc3kc_UI(s, k)
        if ir != 0 then
            call wc3kc_EnsureInv(u)
            if wc3kc_iOn[ix] then
                if wc3kc_StateI(ix) == 2 then
                    set nb = nb + 1
                    set bl = bl + " \"" + wc3kc_iName[ix] + "\""
                else
                    set it = wc3kc_MakeItem(ix, GetUnitX(u), GetUnitY(u))
                    if it == null then
                        set skip = skip + 1
                    else
                        if LoadInteger(wc3kc_ht, GetHandleId(it), 1) != 0 then
                            set nv = nv + 1
                        endif
                        if UnitAddItem(u, it) then
                            call UnitDropItemSlot(u, it, k)
                        endif
                    endif
                endif
            elseif wc3kc_State(ir, wc3kc_uItN[s * 6 + k]) == 0 and UnitAddItemToSlotById(u, ir, k) then
                set it = UnitItemInSlot(u, k)
                if it != null and ic > 0 then
                    call SetItemCharges(it, ic)
                endif
            elseif wc3kc_State(ir, wc3kc_uItN[s * 6 + k]) == 2 then
                set nb = nb + 1
                set bl = bl + " \"" + wc3kc_uItN[s * 6 + k] + "\""
            else
                set skip = skip + 1
            endif
        endif
        set k = k + 1
    endloop
    call DestroyEffect(AddSpecialEffect("Abilities\\Spells\\Human\\MassTeleport\\MassTeleportTarget.mdl", GetUnitX(u), GetUnitY(u)))
    if shell == 1 then
        call wc3kc_Msg(pid, "Đã lấy |cff80c0ffbản vỏ|r \"" + wc3kc_uName[s] + "\" ra gần Hero (ô kho chung vẫn giữ).")
    else
        call wc3kc_Msg(pid, "Đã lấy bản sao \"" + wc3kc_uName[s] + "\" ra gần Hero (ô kho chung vẫn giữ).")
    endif
    if nv > 0 then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Kho chung]|r Túi đồ: " + I2S(nv) + " món ra |cff80c0ffbản vỏ|r (map này không có loại đó).")
    endif
    if nb > 0 then
        set wc3kc_status[pid] = wc3kc_status[pid] + " |cffff4040Chặn " + I2S(nb) + " món khác định nghĩa:" + bl + "|r"
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 8.0, "|cffe8c46a[Kho chung]|r |cffff4040Không lấy " + I2S(nb) + " món trong túi (cùng mã nhưng khác định nghĩa):|r" + bl)
    endif
    if skip > 0 then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Kho chung]|r Bỏ qua " + I2S(skip) + " món trong túi unit (map này không có loại đó và không có loại nền để làm vỏ).")
    endif
    set it = null
    set u = null
    set h = null
endfunction

// ---------------------------------------------------------------- cat (sao chep) vao kho chung
function wc3kc_UnitOk takes integer pid, unit u returns integer
    if u == null or GetUnitTypeId(u) == 0 then
        return 4
    endif
    if IsUnitType(u, UNIT_TYPE_HERO) then
        return 1
    endif
    if IsUnitType(u, UNIT_TYPE_STRUCTURE) then
        return 2
    endif
    if GetOwningPlayer(u) != Player(pid) then
        return 3
    endif
    if GetWidgetLife(u) <= 0.405 or IsUnitType(u, UNIT_TYPE_DEAD) then
        return 4
    endif
    if GetUnitAbilityLevel(u, 'Aloc') > 0 or GetUnitTypeId(u) == 'ngme' then
        return 5
    endif
    return 0
endfunction

function wc3kc_SkipStr takes integer n1, integer n2, integer n3, integer full returns string
    local string s = ""
    if n1 > 0 then
        set s = s + " " + I2S(n1) + " Hero"
    endif
    if n2 > 0 then
        set s = s + " " + I2S(n2) + " công trình"
    endif
    if n3 > 0 then
        set s = s + " " + I2S(n3) + " không hợp lệ (phe khác / đã chết / unit đặc biệt)"
    endif
    if full > 0 then
        set s = s + " " + I2S(full) + " do kho chung đầy"
    endif
    if s != "" then
        return " |cffb8a27aBỏ qua:" + s + "|r"
    endif
    return ""
endfunction

// mode: 0 = unit dang chon, 1 = moi unit trong Kho Unit cua map
function wc3kc_CopyUnits takes integer pid, integer mode returns nothing
    local group g = CreateGroup()
    local unit u
    local integer s = 0
    local integer n = 0
    local integer n1 = 0
    local integer n2 = 0
    local integer n3 = 0
    local integer full = 0
    local integer r
    if mode == 0 then
        call GroupEnumUnitsSelected(g, Player(pid), null)
    else
        loop
            exitwhen s >= wc3uv_SLOTS
            set u = wc3uv_Get(pid, s)
            if u != null then
                call GroupAddUnit(g, u)
            endif
            set s = s + 1
        endloop
    endif
    call wc3kc_DummyBegin()
    loop
        set u = FirstOfGroup(g)
        exitwhen u == null
        call GroupRemoveUnit(g, u)
        set r = wc3kc_UnitOk(pid, u)
        if r == 1 then
            set n1 = n1 + 1
        elseif r == 2 then
            set n2 = n2 + 1
        elseif r != 0 then
            set n3 = n3 + 1
        else
            set wc3kc_cuU = u
            set wc3kc_cuR = -1
            call ExecuteFunc("wc3kc_PutUnitX")
            if wc3kc_cuR >= 0 then
                set n = n + 1
            else
                set full = full + 1
            endif
        endif
    endloop
    set wc3kc_cuU = null
    call wc3kc_DummyEnd()
    call DestroyGroup(g)
    set g = null
    if n > 0 then
        call wc3kc_Save()
    endif
    if mode == 0 and n + n1 + n2 + n3 + full == 0 then
        call wc3kc_Msg(pid, "Chưa chọn unit nào.")
    elseif mode == 1 and n + n1 + n2 + n3 + full == 0 then
        call wc3kc_Msg(pid, "Kho Unit của map đang trống.")
    else
        call wc3kc_Msg(pid, "Đã chép " + I2S(n) + " unit vào kho chung (" + I2S(wc3kc_CountU()) + "/90)." + wc3kc_SkipStr(n1, n2, n3, full))
    endif
endfunction

// mode: 0 = do trong tui unit dang chon (cua minh), 1 = moi do trong Balo cua map
function wc3kc_CopyItems takes integer pid, integer mode returns nothing
    local group g
    local unit u = null
    local unit c
    local item it
    local integer s = 0
    local integer n = 0
    local integer full = 0
    local integer pw = 0
    if mode == 0 then
        set g = CreateGroup()
        call GroupEnumUnitsSelected(g, Player(pid), null)
        loop
            set c = FirstOfGroup(g)
            exitwhen c == null
            call GroupRemoveUnit(g, c)
            if u == null and GetOwningPlayer(c) == Player(pid) and UnitInventorySize(c) > 0 then
                set u = c
            endif
        endloop
        call DestroyGroup(g)
        set g = null
        if u == null then
            call wc3kc_Msg(pid, "Chọn 1 unit của bạn có túi đồ trước.")
            return
        endif
    endif
    call wc3kc_DummyBegin()
    if mode == 0 then
        loop
            exitwhen s >= 6
            set it = UnitItemInSlot(u, s)
            if it != null then
                if IsItemPowerup(it) then
                    set pw = pw + 1
                elseif wc3kc_PutItem(it) >= 0 then
                    set n = n + 1
                else
                    set full = full + 1
                endif
            endif
            set s = s + 1
        endloop
    else
        loop
            exitwhen s >= wc3bp_SLOTS
            set it = wc3bp_Get(pid, s)
            if it != null then
                if wc3kc_PutItem(it) >= 0 then
                    set n = n + 1
                else
                    set full = full + 1
                endif
            endif
            set s = s + 1
        endloop
    endif
    call wc3kc_DummyEnd()
    if n > 0 then
        call wc3kc_Save()
    endif
    if n + full + pw == 0 then
        if mode == 0 then
            call wc3kc_Msg(pid, "Unit đang chọn không mang đồ.")
        else
            call wc3kc_Msg(pid, "Balo của map đang trống.")
        endif
    elseif full > 0 then
        call wc3kc_Msg(pid, "Đã chép " + I2S(n) + " món vào kho chung (" + I2S(wc3kc_CountI()) + "/90). |cffb8a27aBỏ qua " + I2S(full) + " món do kho chung đầy.|r")
    else
        call wc3kc_Msg(pid, "Đã chép " + I2S(n) + " món vào kho chung (" + I2S(wc3kc_CountI()) + "/90).")
    endif
    set it = null
    set u = null
    set c = null
endfunction

function wc3kc_Delete takes integer pid returns nothing
    local integer s = wc3kc_sel[pid]
    local string nm
    if s < 0 or s >= wc3kc_SLOTS or (wc3kc_tab[pid] == 0 and not wc3kc_uOn[s]) or (wc3kc_tab[pid] == 1 and not wc3kc_iOn[s]) then
        call wc3kc_Msg(pid, "Chọn 1 ô có đồ trước.")
        return
    endif
    if wc3kc_tab[pid] == 0 then
        set nm = wc3kc_uName[s]
    else
        set nm = wc3kc_iName[s]
    endif
    if wc3kc_delArm[pid] != wc3kc_tab[pid] * 100 + s then
        set wc3kc_delArm[pid] = wc3kc_tab[pid] * 100 + s
        call wc3kc_Msg(pid, "|cffffcc00Bấm \"Xóa ô\" lần nữa để xóa \"" + nm + "\" khỏi kho chung (mọi map).|r")
        return
    endif
    set wc3kc_delArm[pid] = -1
    if wc3kc_tab[pid] == 0 then
        call wc3kc_ClearU(s)
    else
        call wc3kc_ClearI(s)
    endif
    call wc3kc_Save()
    call wc3kc_Msg(pid, "Đã xóa \"" + nm + "\" khỏi kho chung.")
endfunction

// ---------------------------------------------------------------- UI (chi frame cua nguoi choi tai cho)
function wc3kc_UnitInfo takes integer s returns string
    local string r
    local integer mn
    local integer mx
    local integer k = 0
    local string its = ""
    call wc3kc_Csv(wc3kc_uNum[s])
    set mn = wc3kc_V(6) + wc3kc_V(7)
    set mx = wc3kc_V(6) + wc3kc_V(7) * wc3kc_V(8)
    set r = "|cffffcc00Loại:|r " + wc3kc_uObj[s] + " [" + wc3mm_Id2S(wc3kc_uRaw[s]) + "]  |cffffcc00Cấp:|r " + I2S(wc3kc_V(1))
    set r = r + "|n|cffffcc00HP:|r " + I2S(wc3kc_V(2)) + "  |cffffcc00Mana:|r " + I2S(wc3kc_V(3))
    if mn == mx then
        set r = r + "|n|cffffcc00Công:|r " + I2S(mn)
    else
        set r = r + "|n|cffffcc00Công:|r " + I2S(mn) + " - " + I2S(mx)
    endif
    set r = r + "  |cffffcc00Tốc đánh:|r " + R2SW(I2R(wc3kc_V(9)) / 1000.0, 1, 2) + "s"
    set r = r + "|n|cffffcc00Giáp:|r " + R2SW(I2R(wc3kc_V(10)) / 10.0, 1, 1) + "  |cffffcc00Tốc chạy:|r " + I2S(wc3kc_V(11))
    loop
        exitwhen k >= 6
        if wc3kc_uItN[s * 6 + k] != "" and StringLength(its) < 200 then
            if its != "" then
                set its = its + ", "
            endif
            if wc3kc_iOn[wc3kc_UI(s, k)] and wc3kc_iName[wc3kc_UI(s, k)] != "" then
                set its = its + wc3kc_iName[wc3kc_UI(s, k)]
            else
                set its = its + wc3kc_uItN[s * 6 + k]
            endif
            if wc3kc_iOn[wc3kc_UI(s, k)] and wc3kc_StateI(wc3kc_UI(s, k)) == 2 then
                set its = its + " |cffff4040(X)|r"
            endif
        endif
        set k = k + 1
    endloop
    if its != "" then
        set r = r + "|n|cffffcc00Đồ mang:|r " + its
    endif
    return r
endfunction

function wc3kc_ItemInfo takes integer s returns string
    local string r = "|cffffcc00Loại:|r " + wc3kc_iObj[s] + " [" + wc3mm_Id2S(wc3kc_iRaw[s]) + "]"
    local string st = wc3kc_StatLine(s)
    local string ext = wc3kc_iExt[s]
    if wc3kc_iChg[s] > 0 then
        set r = r + "  |cffffcc00Số lần:|r " + I2S(wc3kc_iChg[s])
    endif
    if st != "" then
        set r = r + "|n|cffffcc00Chỉ số đo được:|r" + st
    endif
    if ext != null and ext != "" then
        set r = r + "|n" + wc3mm_Fit(ext, StringLength(r) + 120)
    endif
    return r
endfunction

// trang thai hien thi: them 3 = map nay khong co loai nen de lam vo (chi doc cache, khong tao handle; wc3kc_Open da tim san)
function wc3kc_St takes integer tab, integer s returns integer
    local integer st
    if tab == 0 then
        set st = wc3kc_StateU(s)
        call wc3kc_Csv(wc3kc_uNum[s])
        if st == 1 and wc3kc_ShellBase(wc3kc_V(13)) == 0 then
            return 3
        endif
        return st
    endif
    set st = wc3kc_StateI(s)
    if st == 1 and wc3kc_ibase < 0 then
        return 3
    endif
    return st
endfunction

function wc3kc_StateText takes integer st, integer raw returns string
    if st == 0 then
        return "|cff80ff80Có trong map này - lấy ra nguyên bản.|r"
    elseif st == 1 then
        return "|cff80c0ffMap này không có loại này - lấy ra dạng vỏ gần đúng (tên, icon, chỉ số).|r"
    elseif st == 3 then
        return "|cffff4040Map này không có loại này và cũng không có loại nền nào để làm bản vỏ - không lấy được ở map này.|r"
    endif
    return "|cffff4040Khác định nghĩa: mã " + wc3mm_Id2S(raw) + " ở map này là \"" + GetObjectName(raw) + "\" - không lấy được.|r"
endfunction

function wc3kc_Render takes integer pid returns nothing
    local integer k = 0
    local integer pg
    local integer s
    local integer d
    local integer st
    local boolean on
    local string icon
    local string corner
    if not wc3mm_uiReady or wc3kc_panel == null or GetLocalPlayer() != Player(pid) or not wc3kc_open[pid] then
        return
    endif
    set pg = wc3kc_page[pid]
    if wc3kc_tab[pid] == 0 then
        call BlzFrameSetText(wc3kc_title, "KHO CHUNG · UNIT |cffffffff(" + I2S(wc3kc_CountU()) + "/90)|r")
        call BlzFrameSetText(wc3kc_tabBtn[0], "|cffffd700Unit|r")
        call BlzFrameSetText(wc3kc_tabBtn[1], "Item")
        call BlzFrameSetText(wc3kc_cpSelBtn, "Chép unit đang chọn")
        call BlzFrameSetText(wc3kc_cpAllBtn, "Chép từ Kho Unit")
    else
        call BlzFrameSetText(wc3kc_title, "KHO CHUNG · ITEM |cffffffff(" + I2S(wc3kc_CountI()) + "/90)|r")
        call BlzFrameSetText(wc3kc_tabBtn[0], "Unit")
        call BlzFrameSetText(wc3kc_tabBtn[1], "|cffffd700Item|r")
        call BlzFrameSetText(wc3kc_cpSelBtn, "Chép đồ unit đang chọn")
        call BlzFrameSetText(wc3kc_cpAllBtn, "Chép từ Balo")
    endif
    loop
        exitwhen k >= wc3kc_PAGES
        if k == pg then
            call BlzFrameSetText(wc3kc_pageBtn[k], "|cffffd700Trang " + I2S(k + 1) + "|r")
        else
            call BlzFrameSetText(wc3kc_pageBtn[k], "Trang " + I2S(k + 1))
        endif
        set k = k + 1
    endloop
    set k = 0
    loop
        exitwhen k >= wc3kc_PER_PAGE
        set s = pg * wc3kc_PER_PAGE + k
        if wc3kc_tab[pid] == 0 then
            set on = wc3kc_uOn[s]
        else
            set on = wc3kc_iOn[s]
        endif
        if not on then
            call BlzFrameSetVisible(wc3kc_sIcon[k], false)
            call BlzFrameSetText(wc3kc_sLvl[k], "")
        else
            if wc3kc_tab[pid] == 0 then
                set icon = wc3kc_uIcon[s]
                set st = wc3kc_St(0, s)
                set corner = "|cffffd700" + I2S(wc3kc_uLvl[s]) + "|r"
            else
                set icon = wc3kc_iIcon[s]
                set st = wc3kc_St(1, s)
                set corner = ""
                if wc3kc_iChg[s] > 0 then
                    set corner = "|cffffffff" + I2S(wc3kc_iChg[s]) + "|r"
                endif
            endif
            if icon == null or icon == "" then
                set icon = "ReplaceableTextures\\CommandButtons\\BTNSelectHeroOn.blp"
            endif
            call BlzFrameSetTexture(wc3kc_sIcon[k], icon, 0, true)
            call BlzFrameSetVisible(wc3kc_sIcon[k], true)
            if st >= 2 then
                call BlzFrameSetAlpha(wc3kc_sIcon[k], 70)
                set corner = "|cffff4040X|r"
            elseif st == 1 then
                call BlzFrameSetAlpha(wc3kc_sIcon[k], 255)
                set corner = "|cff80c0ffvỏ|r"
            else
                call BlzFrameSetAlpha(wc3kc_sIcon[k], 255)
            endif
            call BlzFrameSetText(wc3kc_sLvl[k], corner)
        endif
        call BlzFrameSetVisible(wc3kc_sSel[k], on and (wc3kc_hov[pid] == k or wc3kc_sel[pid] == s))
        set k = k + 1
    endloop
    // chi tiet: o dang re chuot, khong thi o dang chon
    set d = -1
    if wc3kc_hov[pid] >= 0 then
        set d = pg * wc3kc_PER_PAGE + wc3kc_hov[pid]
    elseif wc3kc_sel[pid] >= 0 then
        set d = wc3kc_sel[pid]
    endif
    if d >= 0 and wc3kc_tab[pid] == 0 and wc3kc_uOn[d] then
        call BlzFrameSetTexture(wc3kc_dIcon, wc3kc_uIcon[d], 0, true)
        call BlzFrameSetVisible(wc3kc_dIcon, true)
        call BlzFrameSetText(wc3kc_dName, "|cffffd700" + wc3kc_uName[d] + "|r")
        call BlzFrameSetText(wc3kc_dBody, wc3kc_UnitInfo(d) + "|n|n" + wc3kc_StateText(wc3kc_St(0, d), wc3kc_uRaw[d]))
    elseif d >= 0 and wc3kc_tab[pid] == 1 and wc3kc_iOn[d] then
        call BlzFrameSetTexture(wc3kc_dIcon, wc3kc_iIcon[d], 0, true)
        call BlzFrameSetVisible(wc3kc_dIcon, true)
        call BlzFrameSetText(wc3kc_dName, "|cffffd700" + wc3kc_iName[d] + "|r")
        call BlzFrameSetText(wc3kc_dBody, wc3kc_StateText(wc3kc_St(1, d), wc3kc_iRaw[d]) + "|n" + wc3kc_ItemInfo(d))
    else
        call BlzFrameSetVisible(wc3kc_dIcon, false)
        call BlzFrameSetText(wc3kc_dName, "|cffb8a27aKho chung dùng cho mọi map|r")
        call BlzFrameSetText(wc3kc_dBody, "Bấm 1 ô để chọn, rê chuột để xem chi tiết.|n|n|cffe8c46aChép:|r sao chép unit / đồ của map này vào kho chung (đồ trong map giữ nguyên).|n|cffe8c46aLấy ra:|r tạo bản sao ở map hiện tại, ô trong kho chung vẫn giữ.|n|cffe8c46aXóa ô:|r bấm 2 lần để xóa hẳn.|n|n|cff80c0ffvỏ|r = map này không có loại đó, lấy ra bản gần đúng. |cffff4040X|r = khác định nghĩa, không lấy được.")
    endif
    call BlzFrameSetText(wc3kc_statusTxt, wc3kc_status[pid])
    if wc3kc_note != "" then
        call BlzFrameSetText(wc3kc_infoTxt, wc3kc_note)
    else
        call BlzFrameSetText(wc3kc_infoTxt, "|cffb8a27aFile: CustomMapData\\WC3SharedVault\\kc_0.pld / kc_1.pld · bản #" + I2S(wc3kc_gen) + "|r")
    endif
endfunction

function wc3kc_Close takes integer pid returns nothing
    set wc3kc_open[pid] = false
    set wc3kc_hov[pid] = -1
    set wc3kc_delArm[pid] = -1
    if wc3kc_panel != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3kc_panel, false)
    endif
endfunction

function wc3kc_Open takes integer pid, integer tab returns nothing
    if wc3kc_panel == null then
        call wc3kc_Msg(pid, "Giao diện chưa sẵn sàng, thử lại sau 1 giây.")
        return
    endif
    if wc3mm_bpOpen[pid] then
        call wc3bp_Close(pid)
    endif
    if wc3uv_open[pid] then
        call wc3uv_Close(pid)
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
    // doc lai file moi lan mo (map / ban choi khac co the da doi kho chung)
    call wc3kc_Load()
    call wc3kc_ShellItemBase()
    if wc3kc_tab[pid] != tab then
        set wc3kc_sel[pid] = -1
        set wc3kc_page[pid] = 0
    endif
    set wc3kc_tab[pid] = tab
    set wc3kc_open[pid] = true
    set wc3kc_hov[pid] = -1
    set wc3kc_delArm[pid] = -1
    if wc3kc_note != "" then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 8.0, "|cffe8c46a[Kho chung]|r " + wc3kc_note)
    endif
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3kc_panel, true)
    endif
    call wc3kc_Render(pid)
endfunction

function wc3kc_ToggleUI takes nothing returns nothing
    local integer pid = wc3mm_kcReqPid
    local integer tab = wc3mm_kcReqTab
    if wc3kc_open[pid] and wc3kc_tab[pid] == tab then
        call wc3kc_Close(pid)
    else
        call wc3kc_Open(pid, tab)
    endif
endfunction

function wc3kc_Set takes integer pid, boolean on returns nothing
    if on and not wc3kc_Solo() then
        set wc3mm_kcOn[pid] = false
        call wc3kc_Msg(pid, "|cffff7777Kho chung chỉ dùng khi chơi một mình - đang có nhiều người chơi nên đã tắt.|r")
    elseif on then
        set wc3mm_kcOn[pid] = true
        call wc3kc_Load()
        call wc3kc_Msg(pid, "|cff00ff00BẬT|r - nút / phím Kho Unit và Balo (-balo) giờ mở Kho chung (" + I2S(wc3kc_CountU()) + " unit, " + I2S(wc3kc_CountI()) + " item). Gõ -kc để mở / đóng.")
        if wc3kc_note != "" then
            call DisplayTimedTextToPlayer(Player(pid), 0, 0, 8.0, "|cffe8c46a[Kho chung]|r " + wc3kc_note)
        endif
    else
        set wc3mm_kcOn[pid] = false
        call wc3kc_Close(pid)
        call wc3kc_Msg(pid, "|cffff4040TẮT|r - Kho Unit và Balo trở lại kho của map này.")
    endif
    if wc3mm_open[pid] and wc3mm_tab[pid] == 4 then
        call wc3mm_UtilRender(pid)
    endif
endfunction

function wc3kc_ToggleReq takes nothing returns nothing
    call wc3kc_Set(wc3mm_kcReqPid, not wc3mm_kcOn[wc3mm_kcReqPid])
endfunction

// Ma: 1 dong | 3 tab Unit | 4 tab Item | 10..12 trang | 20 chep dang chon | 21 chep tu Kho Unit / Balo | 22 lay ra | 23 xoa o | 24 doc lai | 100..129 o
function wc3kc_OnClick takes nothing returns nothing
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
    set f = null
    if not wc3kc_open[pid] then
        return
    endif
    if a != 23 then
        set wc3kc_delArm[pid] = -1
    endif
    if a == 1 then
        call wc3kc_Close(pid)
        return
    elseif a == 3 or a == 4 then
        if wc3kc_tab[pid] != a - 3 then
            set wc3kc_tab[pid] = a - 3
            set wc3kc_sel[pid] = -1
            set wc3kc_page[pid] = 0
        endif
    elseif a >= 10 and a < 10 + wc3kc_PAGES then
        set wc3kc_page[pid] = a - 10
        set wc3kc_hov[pid] = -1
    elseif not wc3kc_Solo() then
        call wc3kc_Msg(pid, "|cffff7777Kho chung chỉ dùng khi chơi một mình.|r")
    elseif a == 20 or a == 21 then
        if wc3kc_tab[pid] == 0 then
            call wc3kc_CopyUnits(pid, a - 20)
        else
            call wc3kc_CopyItems(pid, a - 20)
        endif
    elseif a == 22 then
        if wc3kc_tab[pid] == 0 then
            call wc3kc_TakeUnit(pid, wc3kc_sel[pid])
        else
            call wc3kc_TakeItem(pid, wc3kc_sel[pid])
        endif
    elseif a == 23 then
        call wc3kc_Delete(pid)
    elseif a == 24 then
        call wc3kc_Load()
        call wc3kc_Msg(pid, "Đã đọc lại file kho chung (bản #" + I2S(wc3kc_gen) + ").")
    elseif a >= 100 and a < 100 + wc3kc_PER_PAGE then
        set s = wc3kc_page[pid] * wc3kc_PER_PAGE + a - 100
        if (wc3kc_tab[pid] == 0 and wc3kc_uOn[s]) or (wc3kc_tab[pid] == 1 and wc3kc_iOn[s]) then
            set wc3kc_sel[pid] = s
        else
            set wc3kc_sel[pid] = -1
        endif
    endif
    call wc3kc_Render(pid)
endfunction

function wc3kc_OnHover takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer a
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set a = LoadInteger(wc3mm_ht, GetHandleId(f), 30)
    if a >= 100 and a < 100 + wc3kc_PER_PAGE then
        if BlzGetTriggerFrameEvent() == FRAMEEVENT_MOUSE_ENTER then
            set wc3kc_hov[pid] = a - 100
        elseif wc3kc_hov[pid] == a - 100 then
            set wc3kc_hov[pid] = -1
        endif
        call wc3kc_Render(pid)
    endif
    set f = null
endfunction

function wc3kc_OnEsc takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    if wc3kc_open[pid] then
        call wc3kc_Close(pid)
    endif
endfunction

function wc3kc_OnChat takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string s = StringCase(GetEventPlayerChatString(), false)
    if s == "-khochung" then
        call wc3kc_Set(pid, not wc3mm_kcOn[pid])
    elseif s == "-khochung on" then
        call wc3kc_Set(pid, true)
    elseif s == "-khochung off" then
        call wc3kc_Set(pid, false)
    elseif s == "-kc" or s == "-kc unit" or s == "-kc item" then
        if not wc3mm_kcOn[pid] then
            call wc3kc_Msg(pid, "Kho chung đang TẮT - bật trong F7 > Tiện ích hoặc gõ -khochung.")
        elseif wc3kc_open[pid] and s == "-kc" then
            call wc3kc_Close(pid)
        elseif s == "-kc item" then
            call wc3kc_Open(pid, 1)
        elseif s == "-kc unit" then
            call wc3kc_Open(pid, 0)
        else
            call wc3kc_Open(pid, wc3kc_tab[pid])
        endif
    endif
endfunction

// dong Kho chung khi F7 / F8 / Balo / Kho Unit cua map mo
function wc3kc_Tick takes nothing returns nothing
    local integer i = 0
    // v8.56: khong cham frame Kho chung truoc khi UI dung lai sau khi tai save
    if not wc3mm_uiReady then
        return
    endif
    loop
        exitwhen i >= bj_MAX_PLAYERS
        if wc3kc_open[i] and (wc3mm_open[i] or wc3mm_bpOpen[i] or wc3uv_open[i] or wc3mm_cgOpen[i] or not wc3mm_kcOn[i]) then
            call wc3kc_Close(i)
        endif
        set i = i + 1
    endloop
endfunction

function wc3kc_Place takes framehandle f, real x, real y, real w, real h returns nothing
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3kc_panel, FRAMEPOINT_TOPLEFT, x, y)
    call BlzFrameSetSize(f, w, h)
endfunction

function wc3kc_MkText takes string tpl, string txt, real x, real y, real w, real h returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, wc3kc_panel, 0, 0)
    else
        set f = BlzCreateFrameByType("TEXT", "wc3kcText", wc3kc_panel, "", 0)
        if tpl == "WC3MM_TooltipBody" then
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_TOP, TEXT_JUSTIFY_LEFT)
        else
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_LEFT)
        endif
    endif
    call wc3kc_Place(f, x, y, w, h)
    call BlzFrameSetEnable(f, false)
    call BlzFrameSetText(f, txt)
    return f
endfunction

function wc3kc_MkBtn takes string tpl, string txt, real x, real y, real w, real h, integer act returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, wc3kc_panel, 0, 0)
    else
        set f = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3kcBtn", wc3kc_panel, "ScriptDialogButton", 0)
    endif
    call wc3kc_Place(f, x, y, w, h)
    call BlzFrameSetText(f, txt)
    call BlzTriggerRegisterFrameEvent(wc3kc_clickTrig, f, FRAMEEVENT_CONTROL_CLICK)
    call SaveInteger(wc3mm_ht, GetHandleId(f), 30, act)
    return f
endfunction

function wc3kc_MkSlot takes integer k, real x, real y, real sz returns nothing
    local integer ctx = 9500 + k
    if wc3mm_custom then
        set wc3kc_sBg[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3kc_panel, 0, ctx)
        set wc3kc_sIcon[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3kc_panel, 0, ctx + 1000)
        set wc3kc_sBtn[k] = BlzCreateFrame("WC3MM_InvHit", wc3kc_panel, 0, ctx)
        set wc3kc_sSel[k] = BlzCreateFrame("WC3MM_SlotBackdrop", wc3kc_panel, 0, ctx + 2000)
    else
        set wc3kc_sBg[k] = BlzCreateFrameByType("BACKDROP", "wc3kcBg", wc3kc_panel, "EscMenuBackdrop", 0)
        set wc3kc_sIcon[k] = BlzCreateFrameByType("BACKDROP", "wc3kcIcon", wc3kc_panel, "", 0)
        set wc3kc_sBtn[k] = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3kcSlot", wc3kc_panel, "ScriptDialogButton", 0)
        call BlzFrameSetAlpha(wc3kc_sBtn[k], 0)
        set wc3kc_sSel[k] = BlzCreateFrameByType("BACKDROP", "wc3kcSel", wc3kc_panel, "", 0)
    endif
    call wc3kc_Place(wc3kc_sBg[k], x, y, sz, sz)
    call BlzFrameSetEnable(wc3kc_sBg[k], false)
    call BlzFrameSetPoint(wc3kc_sIcon[k], FRAMEPOINT_TOPLEFT, wc3kc_sBg[k], FRAMEPOINT_TOPLEFT, 0.002, -0.002)
    call BlzFrameSetPoint(wc3kc_sIcon[k], FRAMEPOINT_BOTTOMRIGHT, wc3kc_sBg[k], FRAMEPOINT_BOTTOMRIGHT, -0.002, 0.002)
    call BlzFrameSetEnable(wc3kc_sIcon[k], false)
    call BlzFrameSetVisible(wc3kc_sIcon[k], false)
    call BlzFrameSetAllPoints(wc3kc_sBtn[k], wc3kc_sBg[k])
    call BlzFrameSetText(wc3kc_sBtn[k], "")
    call BlzTriggerRegisterFrameEvent(wc3kc_clickTrig, wc3kc_sBtn[k], FRAMEEVENT_CONTROL_CLICK)
    call BlzTriggerRegisterFrameEvent(wc3kc_hoverTrig, wc3kc_sBtn[k], FRAMEEVENT_MOUSE_ENTER)
    call BlzTriggerRegisterFrameEvent(wc3kc_hoverTrig, wc3kc_sBtn[k], FRAMEEVENT_MOUSE_LEAVE)
    call SaveInteger(wc3mm_ht, GetHandleId(wc3kc_sBtn[k]), 30, 100 + k)
    call BlzFrameSetTexture(wc3kc_sSel[k], "UI\\wc3mm\\slot_hover.tga", 0, true)
    call BlzFrameSetPoint(wc3kc_sSel[k], FRAMEPOINT_TOPLEFT, wc3kc_sBg[k], FRAMEPOINT_TOPLEFT, -0.002, 0.002)
    call BlzFrameSetPoint(wc3kc_sSel[k], FRAMEPOINT_BOTTOMRIGHT, wc3kc_sBg[k], FRAMEPOINT_BOTTOMRIGHT, 0.002, -0.002)
    call BlzFrameSetEnable(wc3kc_sSel[k], false)
    call BlzFrameSetVisible(wc3kc_sSel[k], false)
    set wc3kc_sLvl[k] = BlzCreateFrameByType("TEXT", "wc3kcLvl", wc3kc_panel, "", 0)
    call BlzFrameSetPoint(wc3kc_sLvl[k], FRAMEPOINT_BOTTOMRIGHT, wc3kc_sBg[k], FRAMEPOINT_BOTTOMRIGHT, -0.003, 0.003)
    call BlzFrameSetSize(wc3kc_sLvl[k], sz - 0.006, 0.011)
    call BlzFrameSetTextAlignment(wc3kc_sLvl[k], TEXT_JUSTIFY_BOTTOM, TEXT_JUSTIFY_RIGHT)
    call BlzFrameSetEnable(wc3kc_sLvl[k], false)
    call BlzFrameSetText(wc3kc_sLvl[k], "")
endfunction

// Cua so 0.62 x 0.40 (x = 0.09..0.71, y = 0.185..0.585), cung cho voi Kho Unit / Balo.
function wc3kc_BuildUI takes nothing returns nothing
    local framehandle g = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local framehandle h
    local integer k = 0
    if wc3kc_panel != null then
        set g = null
        return
    endif
    if not wc3mm_custom then
        set wc3mm_custom = BlzLoadTOCFile("UI\\wc3mm.toc")
    endif
    set wc3kc_clickTrig = CreateTrigger()
    set wc3kc_hoverTrig = CreateTrigger()
    call TriggerAddAction(wc3kc_clickTrig, function wc3kc_OnClick)
    call TriggerAddAction(wc3kc_hoverTrig, function wc3kc_OnHover)
    if wc3mm_custom then
        set wc3kc_panel = BlzCreateFrame("WC3MM_Panel", g, 0, 0)
    else
        set wc3kc_panel = BlzCreateFrameByType("BACKDROP", "wc3kcPanel", g, "EscMenuBackdrop", 0)
    endif
    call BlzFrameSetAbsPoint(wc3kc_panel, FRAMEPOINT_TOPLEFT, 0.09, 0.585)
    call BlzFrameSetSize(wc3kc_panel, 0.62, 0.40)
    if wc3mm_custom then
        set h = BlzCreateFrame("WC3MM_Header", wc3kc_panel, 0, 0)
        call wc3kc_Place(h, 0.014, -0.014, 0.592, 0.032)
        call BlzFrameSetEnable(h, false)
    endif
    set wc3kc_title = wc3kc_MkText("WC3MM_Title", "KHO CHUNG", 0.026, -0.019, 0.182, 0.022)
    set wc3kc_tabBtn[0] = wc3kc_MkBtn("WC3MM_ActionButton", "Unit", 0.212, -0.017, 0.056, 0.026, 3)
    set wc3kc_tabBtn[1] = wc3kc_MkBtn("WC3MM_ActionButton", "Item", 0.272, -0.017, 0.056, 0.026, 4)
    set wc3kc_pageBtn[0] = wc3kc_MkBtn("WC3MM_ActionButton", "Trang 1", 0.338, -0.017, 0.072, 0.026, 10)
    set wc3kc_pageBtn[1] = wc3kc_MkBtn("WC3MM_ActionButton", "Trang 2", 0.414, -0.017, 0.072, 0.026, 11)
    set wc3kc_pageBtn[2] = wc3kc_MkBtn("WC3MM_ActionButton", "Trang 3", 0.490, -0.017, 0.072, 0.026, 12)
    call wc3kc_MkBtn("WC3MM_CloseButton", "X", 0.566, -0.016, 0.030, 0.028, 1)
    loop
        exitwhen k >= wc3kc_PER_PAGE
        call wc3kc_MkSlot(k, 0.026 + (k - (k / 6) * 6) * 0.044, -0.054 - (k / 6) * 0.044, 0.040)
        set k = k + 1
    endloop
    if wc3mm_custom then
        set h = BlzCreateFrame("WC3MM_TooltipPanel", wc3kc_panel, 0, 0)
        call wc3kc_Place(h, 0.296, -0.050, 0.304, 0.226)
        call BlzFrameSetEnable(h, false)
    endif
    set wc3kc_dIcon = BlzCreateFrameByType("BACKDROP", "wc3kcDIcon", wc3kc_panel, "", 0)
    call wc3kc_Place(wc3kc_dIcon, 0.306, -0.058, 0.036, 0.036)
    call BlzFrameSetEnable(wc3kc_dIcon, false)
    call BlzFrameSetVisible(wc3kc_dIcon, false)
    set wc3kc_dName = wc3kc_MkText("WC3MM_Label", "", 0.348, -0.060, 0.244, 0.020)
    set wc3kc_dBody = wc3kc_MkText("WC3MM_TooltipBody", "", 0.306, -0.100, 0.286, 0.170)
    set wc3kc_cpSelBtn = wc3kc_MkBtn("WC3MM_ActionButton", "Chép unit đang chọn", 0.026, -0.284, 0.150, 0.028, 20)
    set wc3kc_cpAllBtn = wc3kc_MkBtn("WC3MM_ActionButton", "Chép từ Kho Unit", 0.180, -0.284, 0.130, 0.028, 21)
    call wc3kc_MkBtn("WC3MM_ActionButton", "Lấy ra", 0.314, -0.284, 0.090, 0.028, 22)
    call wc3kc_MkBtn("WC3MM_ActionButton", "Xóa ô", 0.408, -0.284, 0.084, 0.028, 23)
    call wc3kc_MkBtn("WC3MM_ActionButton", "Đọc lại", 0.496, -0.284, 0.100, 0.028, 24)
    set wc3kc_statusTxt = wc3kc_MkText("WC3MM_Label", "", 0.026, -0.318, 0.570, 0.018)
    set wc3kc_infoTxt = wc3kc_MkText("WC3MM_Label", "", 0.026, -0.342, 0.570, 0.018)
    call BlzFrameSetVisible(wc3kc_panel, false)
    set g = null
    set h = null
endfunction

function wc3kc_Init takes nothing returns nothing
    local trigger e = CreateTrigger()
    local trigger c = CreateTrigger()
    local trigger pk = CreateTrigger()
    local trigger dr = CreateTrigger()
    local integer i = 0
    local string a = " !#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[]^_abcdefghijklmnopqrstuvwxyz{|}~"
    if wc3kc_ht == null then
        set wc3kc_ht = InitHashtable()
    endif
    loop
        exitwhen i >= StringLength(a)
        call SaveBoolean(wc3kc_ht, 1, StringHash(SubString(a, i, i + 1)), true)
        set i = i + 1
    endloop
    call wc3kc_ClearAll()
    set i = 0
    loop
        exitwhen i >= bj_MAX_PLAYER_SLOTS
        call TriggerRegisterPlayerUnitEvent(pk, Player(i), EVENT_PLAYER_UNIT_PICKUP_ITEM, null)
        call TriggerRegisterPlayerUnitEvent(dr, Player(i), EVENT_PLAYER_UNIT_DROP_ITEM, null)
        if i < bj_MAX_PLAYERS then
            call BlzTriggerRegisterPlayerKeyEvent(e, Player(i), OSKEY_ESCAPE, 0, true)
            call TriggerRegisterPlayerChatEvent(c, Player(i), "-khochung", false)
            call TriggerRegisterPlayerChatEvent(c, Player(i), "-kc", false)
            set wc3mm_kcOn[i] = false
            set wc3kc_open[i] = false
            set wc3kc_tab[i] = 0
            set wc3kc_page[i] = 0
            set wc3kc_sel[i] = -1
            set wc3kc_hov[i] = -1
            set wc3kc_delArm[i] = -1
            set wc3kc_status[i] = "Kho chung: chép unit / đồ của map này để dùng ở map khác."
        endif
        set i = i + 1
    endloop
    call TriggerAddAction(e, function wc3kc_OnEsc)
    call TriggerAddAction(c, function wc3kc_OnChat)
    call TriggerAddAction(pk, function wc3kc_OnPickup)
    call TriggerAddAction(dr, function wc3kc_OnDrop)
    set wc3mm_kcReady = true
    call TimerStart(CreateTimer(), 0.25, true, function wc3kc_Tick)
    call TimerStart(CreateTimer(), 0.30, false, function wc3kc_BuildUI)
    set e = null
    set c = null
    set pk = null
    set dr = null
endfunction

// F10 tai save: frame cu mat -> tao lai trong wc3sl_Rebuild; doc lai file khi mo
function wc3sl_ResetKC takes nothing returns nothing
    local integer i = 0
    if wc3kc_clickTrig != null then
        call DestroyTrigger(wc3kc_clickTrig)
        set wc3kc_clickTrig = null
    endif
    if wc3kc_hoverTrig != null then
        call DestroyTrigger(wc3kc_hoverTrig)
        set wc3kc_hoverTrig = null
    endif
    set wc3kc_panel = null
    set wc3kc_title = null
    set wc3kc_dIcon = null
    set wc3kc_dName = null
    set wc3kc_dBody = null
    set wc3kc_statusTxt = null
    set wc3kc_infoTxt = null
    set wc3kc_cpSelBtn = null
    set wc3kc_cpAllBtn = null
    set wc3kc_tabBtn[0] = null
    set wc3kc_tabBtn[1] = null
    loop
        exitwhen i >= 3
        set wc3kc_pageBtn[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= wc3kc_PER_PAGE
        set wc3kc_sBg[i] = null
        set wc3kc_sIcon[i] = null
        set wc3kc_sBtn[i] = null
        set wc3kc_sSel[i] = null
        set wc3kc_sLvl[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set wc3kc_open[i] = false
        set wc3kc_hov[i] = -1
        set i = i + 1
    endloop
    set wc3kc_loaded = false
endfunction
