//===========================================================================
// wc3cg So Tay Ghep Do (Crafting Guide) - cua so RIENG, doc lap voi Mod Menu F7 (Warcraft III 1.31.1)
//  - Bat/tat: phim F8 hoac chat -ghep / -craft  (-ghep <tu khoa>: tim ngay; -ghep nap: nap lai file)
//  - v8.1: nut Ghim trong F8 -> khung ghim toi da 3 cong thuc ben trai man hinh (x/y song); -unpin / -boghim: bo het
//  - v8.3: ability 'cho' du phong khi map toi uu SLK xoa 'Agyv'
//  - v8.4: ability cho phai co Tip that (Agyv,Asid,Aneu,Ane2,Sloa,Amrf,Aetl,Aihn,Ahar,Arep,AHhb,AHbz,AHtb,AHtc,AOcr,AEev) + o tu dong qua dong dau .pld (wc3cg_CarHdr) + chan doan
//  - v8.5: keo thanh tieu de khung ghim = di chuyen, keo nut '::' (goc phai-duoi) = co gian rong 0.160..0.360 + cao the 0.062..0.122
//          (can wc3_inv18.dll v8.5: doc chuot Win32 qua UnitDropItemSlot(null, null, 7790..7792) -> UnitInventorySize(null));
//          nut 'R' / -ghim reset / -pin reset: ve mac dinh. Khong co DLL: bam thanh tieu de chi hien ghi chu 1 dong.
//  - v8.7: khung ghim keo tu do toi sat 2 mep man hinh rong (cha = Leaderboard rieng vo hinh); bo nut 'Tim' tren the ghim
//  - v8.2: nut 'Tim' canh nguyen lieu (F8): lia camera toi Shop / quai-Boss roi do (uids trong .pld) + ping minimap
//  - Du lieu: CustomMapData\wc3mm_craft.pld (xuat tu tool: tab Ghep do -> "Xuat vao game (F8)")
//    Preloader -> moi dong BlzSetAbilityTooltip('Agyv' / ability du phong, "<ban ghi>", 0) + ExecuteFunc("wc3cg_Take")
//  - Du lieu doc tu file cuc bo => moi thu chi ve tren may cua nguoi choi (GetLocalPlayer);
//    "Tao item" di qua BlzSendSyncData de moi may cung tao item (khong lech).
//  - KHONG doi frame level (crash 1.31.1). Moi frame tao 1 lan luc vao tran, sau do chi doi text/texture/an hien.
//===========================================================================

function wc3cg_Raw takes string id returns integer
    local string cs = " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~"
    local integer r = 0
    local integer i = 0
    local integer k
    local string c
    if StringLength(id) != 4 or SubString(id, 0, 1) == "~" then
        return 0
    endif
    loop
        exitwhen i >= 4
        set c = SubString(id, i, i + 1)
        set k = 0
        loop
            exitwhen k >= 95
            exitwhen SubString(cs, k, k + 1) == c
            set k = k + 1
        endloop
        if k >= 95 then
            return 0
        endif
        set r = r * 256 + 32 + k
        set i = i + 1
    endloop
    return r
endfunction

// hashtable: cha 1/2 = item (rawcode / id tong hop), 3/4 = cong thuc dau tien cua ket qua, 5/6 = so cach ghep
function wc3cg_Find takes integer kind, string id returns integer
    local integer raw = wc3cg_Raw(id)
    if raw != 0 then
        return LoadInteger(wc3cg_ht, kind * 2 - 1, raw) - 1
    endif
    return LoadInteger(wc3cg_ht, kind * 2, StringHash(id)) - 1
endfunction

function wc3cg_Put takes integer kind, string id, integer v returns nothing
    local integer raw = wc3cg_Raw(id)
    if raw != 0 then
        call SaveInteger(wc3cg_ht, kind * 2 - 1, raw, v + 1)
    else
        call SaveInteger(wc3cg_ht, kind * 2, StringHash(id), v + 1)
    endif
endfunction

function wc3cg_Split takes string s, string sep, integer maxN returns nothing
    local integer n = StringLength(s)
    local integer i = 0
    local integer a = 0
    set wc3cg_fldN = 0
    loop
        exitwhen i > n
        if i == n or SubString(s, i, i + 1) == sep then
            set wc3cg_fld[wc3cg_fldN] = SubString(s, a, i)
            set wc3cg_fldN = wc3cg_fldN + 1
            set a = i + 1
            exitwhen wc3cg_fldN >= maxN
        endif
        set i = i + 1
    endloop
endfunction

// Goi tu file .pld (ExecuteFunc, moi dong 1 thread rieng): doc tooltip level 0 cua ability 'cho' = 1 ban ghi
// v8.3: quet moi ability 'cho' con ton tai trong map (wc3cg_carOk), lay cai dau tien co du lieu roi xoa trang.
// v8.32: bo dau tieng Viet cho o tim F8 (go "giap" van ra "Giáp"). Bang: con 41 = chuoi UTF-8 goc, con 42 = chu ASCII.
function wc3cg_FA takes string c, string a returns nothing
    call SaveStr(wc3cg_ht, 41, StringHash(c), c)
    call SaveStr(wc3cg_ht, 42, StringHash(c), a)
endfunction

function wc3cg_FoldInit takes nothing returns nothing
    call wc3cg_FA("À", "a")
    call wc3cg_FA("Á", "a")
    call wc3cg_FA("Â", "a")
    call wc3cg_FA("Ã", "a")
    call wc3cg_FA("È", "e")
    call wc3cg_FA("É", "e")
    call wc3cg_FA("Ê", "e")
    call wc3cg_FA("Ì", "i")
    call wc3cg_FA("Í", "i")
    call wc3cg_FA("Î", "i")
    call wc3cg_FA("Ò", "o")
    call wc3cg_FA("Ó", "o")
    call wc3cg_FA("Ô", "o")
    call wc3cg_FA("Õ", "o")
    call wc3cg_FA("Ù", "u")
    call wc3cg_FA("Ú", "u")
    call wc3cg_FA("Û", "u")
    call wc3cg_FA("Ý", "y")
    call wc3cg_FA("à", "a")
    call wc3cg_FA("á", "a")
    call wc3cg_FA("â", "a")
    call wc3cg_FA("ã", "a")
    call wc3cg_FA("è", "e")
    call wc3cg_FA("é", "e")
    call wc3cg_FA("ê", "e")
    call wc3cg_FA("ì", "i")
    call wc3cg_FA("í", "i")
    call wc3cg_FA("î", "i")
    call wc3cg_FA("ò", "o")
    call wc3cg_FA("ó", "o")
    call wc3cg_FA("ô", "o")
    call wc3cg_FA("õ", "o")
    call wc3cg_FA("ù", "u")
    call wc3cg_FA("ú", "u")
    call wc3cg_FA("û", "u")
    call wc3cg_FA("ý", "y")
    call wc3cg_FA("Ă", "a")
    call wc3cg_FA("ă", "a")
    call wc3cg_FA("Ĕ", "e")
    call wc3cg_FA("ĕ", "e")
    call wc3cg_FA("Ĩ", "i")
    call wc3cg_FA("ĩ", "i")
    call wc3cg_FA("Ĭ", "i")
    call wc3cg_FA("ĭ", "i")
    call wc3cg_FA("Ŏ", "o")
    call wc3cg_FA("ŏ", "o")
    call wc3cg_FA("Ũ", "u")
    call wc3cg_FA("ũ", "u")
    call wc3cg_FA("Ŭ", "u")
    call wc3cg_FA("ŭ", "u")
    call wc3cg_FA("Ŷ", "y")
    call wc3cg_FA("ŷ", "y")
    call wc3cg_FA("Ơ", "o")
    call wc3cg_FA("ơ", "o")
    call wc3cg_FA("Ư", "u")
    call wc3cg_FA("ư", "u")
    call wc3cg_FA("Ạ", "a")
    call wc3cg_FA("ạ", "a")
    call wc3cg_FA("Ả", "a")
    call wc3cg_FA("ả", "a")
    call wc3cg_FA("Ấ", "a")
    call wc3cg_FA("ấ", "a")
    call wc3cg_FA("Ầ", "a")
    call wc3cg_FA("ầ", "a")
    call wc3cg_FA("Ẩ", "a")
    call wc3cg_FA("ẩ", "a")
    call wc3cg_FA("Ẫ", "a")
    call wc3cg_FA("ẫ", "a")
    call wc3cg_FA("Ậ", "a")
    call wc3cg_FA("ậ", "a")
    call wc3cg_FA("Ắ", "a")
    call wc3cg_FA("ắ", "a")
    call wc3cg_FA("Ằ", "a")
    call wc3cg_FA("ằ", "a")
    call wc3cg_FA("Ẳ", "a")
    call wc3cg_FA("ẳ", "a")
    call wc3cg_FA("Ẵ", "a")
    call wc3cg_FA("ẵ", "a")
    call wc3cg_FA("Ặ", "a")
    call wc3cg_FA("ặ", "a")
    call wc3cg_FA("Ẹ", "e")
    call wc3cg_FA("ẹ", "e")
    call wc3cg_FA("Ẻ", "e")
    call wc3cg_FA("ẻ", "e")
    call wc3cg_FA("Ẽ", "e")
    call wc3cg_FA("ẽ", "e")
    call wc3cg_FA("Ế", "e")
    call wc3cg_FA("ế", "e")
    call wc3cg_FA("Ề", "e")
    call wc3cg_FA("ề", "e")
    call wc3cg_FA("Ể", "e")
    call wc3cg_FA("ể", "e")
    call wc3cg_FA("Ễ", "e")
    call wc3cg_FA("ễ", "e")
    call wc3cg_FA("Ệ", "e")
    call wc3cg_FA("ệ", "e")
    call wc3cg_FA("Ỉ", "i")
    call wc3cg_FA("ỉ", "i")
    call wc3cg_FA("Ị", "i")
    call wc3cg_FA("ị", "i")
    call wc3cg_FA("Ọ", "o")
    call wc3cg_FA("ọ", "o")
    call wc3cg_FA("Ỏ", "o")
    call wc3cg_FA("ỏ", "o")
    call wc3cg_FA("Ố", "o")
    call wc3cg_FA("ố", "o")
    call wc3cg_FA("Ồ", "o")
    call wc3cg_FA("ồ", "o")
    call wc3cg_FA("Ổ", "o")
    call wc3cg_FA("ổ", "o")
    call wc3cg_FA("Ỗ", "o")
    call wc3cg_FA("ỗ", "o")
    call wc3cg_FA("Ộ", "o")
    call wc3cg_FA("ộ", "o")
    call wc3cg_FA("Ớ", "o")
    call wc3cg_FA("ớ", "o")
    call wc3cg_FA("Ờ", "o")
    call wc3cg_FA("ờ", "o")
    call wc3cg_FA("Ở", "o")
    call wc3cg_FA("ở", "o")
    call wc3cg_FA("Ỡ", "o")
    call wc3cg_FA("ỡ", "o")
    call wc3cg_FA("Ợ", "o")
    call wc3cg_FA("ợ", "o")
    call wc3cg_FA("Ụ", "u")
    call wc3cg_FA("ụ", "u")
    call wc3cg_FA("Ủ", "u")
    call wc3cg_FA("ủ", "u")
    call wc3cg_FA("Ứ", "u")
    call wc3cg_FA("ứ", "u")
    call wc3cg_FA("Ừ", "u")
    call wc3cg_FA("ừ", "u")
    call wc3cg_FA("Ử", "u")
    call wc3cg_FA("ử", "u")
    call wc3cg_FA("Ữ", "u")
    call wc3cg_FA("ữ", "u")
    call wc3cg_FA("Ự", "u")
    call wc3cg_FA("ự", "u")
    call wc3cg_FA("Ỳ", "y")
    call wc3cg_FA("ỳ", "y")
    call wc3cg_FA("Ỵ", "y")
    call wc3cg_FA("ỵ", "y")
    call wc3cg_FA("Ỷ", "y")
    call wc3cg_FA("ỷ", "y")
    call wc3cg_FA("Ỹ", "y")
    call wc3cg_FA("ỹ", "y")
    call wc3cg_FA("đ", "d")
    call wc3cg_FA("Đ", "d")
endfunction

function wc3cg_FoldAt takes string c returns string
    local integer h = StringHash(c)
    if LoadStr(wc3cg_ht, 41, h) == c then
        return LoadStr(wc3cg_ht, 42, h)
    endif
    return null
endfunction

// SubString cua 1.31 tinh theo byte: thu chuoi 3 byte, 2 byte roi 1 ky tu (an toan ca khi engine tinh theo ky tu)
function wc3cg_Fold takes string s returns string
    local integer n = StringLength(s)
    local integer i = 0
    local string r = ""
    local string a
    loop
        exitwhen i >= n
        set a = wc3cg_FoldAt(SubString(s, i, i + 3))
        if a != null then
            set r = r + a
            set i = i + 3
        else
            set a = wc3cg_FoldAt(SubString(s, i, i + 2))
            if a != null then
                set r = r + a
                set i = i + 2
            else
                set a = wc3cg_FoldAt(SubString(s, i, i + 1))
                if a != null then
                    set r = r + a
                else
                    set r = r + SubString(s, i, i + 1)
                endif
                set i = i + 1
            endif
        endif
    endloop
    set a = null
    return StringCase(r, false)
endfunction

function wc3cg_Take takes nothing returns nothing
    local string s = null
    local string t
    local integer k
    local integer i
    local integer c = 0
    if not wc3cg_loading then
        return
    endif
    set wc3cg_takeN = wc3cg_takeN + 1
    loop
        exitwhen c > wc3cg_CAR_N or s != null
        if wc3cg_carOk[c] then
            set s = BlzGetAbilityTooltip(wc3cg_car[c], 0)
            if s == null or StringLength(s) < 3 then
                set s = null
            else
                call BlzSetAbilityTooltip(wc3cg_car[c], "", 0)
                set wc3cg_carHit = c
            endif
        endif
        set c = c + 1
    endloop
    if s == null then
        return
    endif
    set wc3cg_loadN = wc3cg_loadN + 1
    set t = SubString(s, 0, 2)
    if t == "R|" and wc3cg_rN < wc3cg_MAXN then
        call wc3cg_Split(s, "|", 7)
        set k = wc3cg_rN
        set wc3cg_rId[k] = wc3cg_fld[1]
        set wc3cg_rName[k] = wc3cg_fld[2]
        set wc3cg_rTier[k] = wc3cg_fld[3]
        set wc3cg_rIng[k] = wc3cg_fld[4]
        set wc3cg_rCond[k] = wc3cg_fld[5]
        set wc3cg_rUsed[k] = wc3cg_fld[6]
        if wc3cg_fldN < 7 then
            set wc3cg_rUsed[k] = ""
        endif
        set wc3cg_rBase[k] = ""
        set wc3cg_rRaw[k] = wc3cg_Raw(wc3cg_fld[1])
        set wc3cg_rKey[k] = wc3cg_Fold(wc3cg_fld[2] + " " + wc3cg_fld[1])
        if wc3cg_Find(2, wc3cg_fld[1]) < 0 then
            call wc3cg_Put(2, wc3cg_fld[1], k)
        endif
        set i = wc3cg_Find(3, wc3cg_fld[1])
        if i < 0 then
            set i = 0
        endif
        set i = i + 1
        call wc3cg_Put(3, wc3cg_fld[1], i)
        set wc3cg_rAlt[k] = i
        set wc3cg_lastR = k
        set wc3cg_rN = k + 1
    elseif t == "I|" and wc3cg_iN < wc3cg_MAXN then
        // v8.2: truong 5 tuy chon <uids> = "S:n001,D:n00A" (file .pld cu 4 truong -> "")
        call wc3cg_Split(s, "|", 5)
        set k = wc3cg_iN
        set wc3cg_iId[k] = wc3cg_fld[1]
        set wc3cg_iName[k] = wc3cg_fld[2]
        set wc3cg_iSrc[k] = wc3cg_fld[3]
        if wc3cg_fldN < 4 then
            set wc3cg_iSrc[k] = ""
        endif
        set wc3cg_iUids[k] = ""
        if wc3cg_fldN >= 5 then
            set wc3cg_iUids[k] = wc3cg_fld[4]
        endif
        set wc3cg_iRaw[k] = wc3cg_Raw(wc3cg_fld[1])
        call wc3cg_Put(1, wc3cg_fld[1], k)
        set wc3cg_iN = k + 1
    elseif t == "B|" then
        call wc3cg_Split(s, "|", 3)
        if wc3cg_lastR >= 0 and wc3cg_rId[wc3cg_lastR] == wc3cg_fld[1] and wc3cg_fldN >= 3 then
            set wc3cg_rBase[wc3cg_lastR] = wc3cg_fld[2]
        endif
    elseif t == "H|" then
        call wc3cg_Split(s, "|", 3)
        set wc3cg_map = wc3cg_fld[1]
        set wc3cg_declared = S2I(wc3cg_fld[2])
    endif
    set s = null
    set t = null
endfunction

// v8.3: danh sach ability 'cho' (cung thu tu voi CARRIERS trong wc3_craft_pld.py) + thu ghi/doc de biet cai nao ton tai.
// Ability khong co trong map (vd 'Agyv' bi tool toi uu SLK xoa) -> BlzSet/GetAbilityTooltip khong co tac dung -> carOk = false.
function wc3cg_CarProbe takes nothing returns nothing
    local integer c = 0
    local string v
    set wc3cg_car[0] = 'Agyv'
    set wc3cg_car[1] = 'Asid'
    set wc3cg_car[2] = 'Aneu'
    set wc3cg_car[3] = 'Ane2'
    set wc3cg_car[4] = 'Sloa'
    set wc3cg_car[5] = 'Amrf'
    set wc3cg_car[6] = 'Aetl'
    set wc3cg_car[7] = 'Aihn'
    set wc3cg_car[8] = 'Ahar'
    set wc3cg_car[9] = 'Arep'
    set wc3cg_car[10] = 'AHhb'
    set wc3cg_car[11] = 'AHbz'
    set wc3cg_car[12] = 'AHtb'
    set wc3cg_car[13] = 'AHtc'
    set wc3cg_car[14] = 'AOcr'
    set wc3cg_car[15] = 'AEev'
    set wc3cg_carName[0] = "Agyv"
    set wc3cg_carName[1] = "Asid"
    set wc3cg_carName[2] = "Aneu"
    set wc3cg_carName[3] = "Ane2"
    set wc3cg_carName[4] = "Sloa"
    set wc3cg_carName[5] = "Amrf"
    set wc3cg_carName[6] = "Aetl"
    set wc3cg_carName[7] = "Aihn"
    set wc3cg_carName[8] = "Ahar"
    set wc3cg_carName[9] = "Arep"
    set wc3cg_carName[10] = "AHhb"
    set wc3cg_carName[11] = "AHbz"
    set wc3cg_carName[12] = "AHtb"
    set wc3cg_carName[13] = "AHtc"
    set wc3cg_carName[14] = "AOcr"
    set wc3cg_carName[15] = "AEev"
    set wc3cg_car[wc3cg_CAR_N] = 0
    set wc3cg_carName[wc3cg_CAR_N] = ""
    set wc3cg_carOk[wc3cg_CAR_N] = false
    set wc3cg_carOld[wc3cg_CAR_N] = null
    loop
        exitwhen c >= wc3cg_CAR_N
        set wc3cg_carOld[c] = BlzGetAbilityTooltip(wc3cg_car[c], 0)
        call BlzSetAbilityTooltip(wc3cg_car[c], "wc3cg?probe", 0)
        set v = BlzGetAbilityTooltip(wc3cg_car[c], 0)
        set wc3cg_carOk[c] = v == "wc3cg?probe"
        if wc3cg_carOk[c] then
            call BlzSetAbilityTooltip(wc3cg_car[c], "", 0)
        endif
        set c = c + 1
    endloop
    set v = null
endfunction

// v8.4: dong dau .pld (chi khi map khong con ability cho chuan nao co Tip): SetPlayerName(Player(27), "wc3cg#XXXX") roi goi ham nay.
// Tra lai ten Player(27) ngay, thu ghi/doc tooltip cua XXXX va dung lam o cho [wc3cg_CAR_N].
function wc3cg_CarHdr takes nothing returns nothing
    local string s
    local string id
    local integer raw
    local integer c = 0
    local integer n = wc3cg_CAR_N
    if not wc3cg_loading then
        return
    endif
    set s = GetPlayerName(Player(27))
    if SubString(s, 0, 6) != "wc3cg#" then
        set s = null
        return
    endif
    set id = SubString(s, 6, 10)
    call SetPlayerName(Player(27), wc3cg_pnOld)
    set raw = wc3cg_Raw(id)
    loop
        exitwhen c >= n or raw == 0
        if wc3cg_car[c] == raw then
            set raw = 0
        endif
        set c = c + 1
    endloop
    set wc3cg_carName[n] = id
    set wc3cg_car[n] = raw
    set wc3cg_carOk[n] = false
    if raw != 0 then
        set wc3cg_carOld[n] = BlzGetAbilityTooltip(raw, 0)
        call BlzSetAbilityTooltip(raw, "wc3cg?probe", 0)
        set wc3cg_carOk[n] = BlzGetAbilityTooltip(raw, 0) == "wc3cg?probe"
        if wc3cg_carOk[n] then
            call BlzSetAbilityTooltip(raw, "", 0)
        endif
    endif
    set s = null
    set id = null
endfunction

// v8.4: ket qua thu ghi/doc tung ability cho (hien khi nap that bai)
function wc3cg_CarDiag takes nothing returns string
    local integer c = 0
    local string okS = ""
    local string bad = ""
    loop
        exitwhen c > wc3cg_CAR_N
        if c < wc3cg_CAR_N or StringLength(wc3cg_carName[c]) > 0 then
            if wc3cg_carOk[c] then
                set okS = okS + " " + wc3cg_carName[c]
            else
                set bad = bad + " " + wc3cg_carName[c]
            endif
        endif
        set c = c + 1
    endloop
    if okS == "" then
        set okS = " (không có)"
    endif
    if bad == "" then
        set bad = " (không có)"
    endif
    return "thử ghi/đọc tooltip - OK:" + okS + " | hỏng:" + bad
endfunction

// Nap (hoac nap lai) CustomMapData\wc3mm_craft.pld. Luu tooltip goc cua cac ability 'cho' TRUOC va tra lai NGAY SAU Preloader.
function wc3cg_LoadFromPreloader takes nothing returns nothing
    local integer c = 0
    local integer p = 1
    loop
        exitwhen p > 6
        call FlushChildHashtable(wc3cg_ht, p)
        set p = p + 1
    endloop
    set wc3cg_iN = 0
    set wc3cg_rN = 0
    set wc3cg_loadN = 0
    set wc3cg_lastR = -1
    set wc3cg_map = ""
    set wc3cg_declared = 0
    set wc3cg_fKey = "#"
    set wc3cg_carHit = -1
    set wc3cg_takeN = 0
    call wc3cg_CarProbe()
    set wc3cg_pnOld = GetPlayerName(Player(27))
    set wc3cg_loading = true
    call Preloader(wc3cg_FILE)
    set wc3cg_loading = false
    if GetPlayerName(Player(27)) != wc3cg_pnOld then
        call SetPlayerName(Player(27), wc3cg_pnOld)
    endif
    loop
        exitwhen c > wc3cg_CAR_N
        if wc3cg_carOk[c] then
            call BlzSetAbilityTooltip(wc3cg_car[c], wc3cg_carOld[c], 0)
        endif
        set wc3cg_carOld[c] = null
        set c = c + 1
    endloop
    set wc3cg_loaded = wc3cg_rN > 0
endfunction

function wc3cg_AutoLoad takes nothing returns nothing
    call DestroyTimer(GetExpiredTimer())
    if not wc3cg_loaded then
        call wc3cg_LoadFromPreloader()
    endif
endfunction

// ---------------------------------------------------------------------------
function wc3cg_Icon takes integer raw returns string
    local string s
    if raw == 0 then
        return wc3cg_ICON
    endif
    set s = BlzGetAbilityIcon(raw)
    if s == null or StringLength(s) == 0 then
        return wc3cg_ICON
    endif
    return s
endfunction

function wc3cg_IName takes string id returns string
    local integer i = wc3cg_Find(1, id)
    if i >= 0 then
        return wc3cg_iName[i]
    endif
    set i = wc3cg_Find(2, id)
    if i >= 0 then
        return wc3cg_rName[i]
    endif
    return id
endfunction

function wc3cg_TierName takes string t returns string
    if t == "F" then
        return "|cffffd700Thành phẩm|r"
    elseif t == "M" then
        return "|cff6fb0eaTrung gian|r"
    endif
    return "|cffb8a27aKhác|r"
endfunction

// cat chuoi UTF-8 tai dau cach cuoi cung <= n byte (khong bao gio cat giua 1 ky tu nhieu byte)
function wc3cg_Short takes string s, integer n returns string
    local integer i = n
    if StringLength(s) <= n then
        return s
    endif
    loop
        exitwhen i <= 2
        if SubString(s, i, i + 1) == " " then
            return SubString(s, 0, i) + ".."
        endif
        set i = i - 1
    endloop
    // v8.32: khong co dau cach (ten CJK / dinh lien) -> cat cung, khong tra nguyen chuoi dai
    if n < 3 then
        set n = 3
    endif
    return SubString(s, 0, n) + ".."
endfunction

function wc3cg_Msg takes integer pid, string s returns nothing
    set wc3cg_status[pid] = s
    if wc3mm_uiReady and wc3cg_statusTxt != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3cg_statusTxt, s)
    endif
    if not wc3mm_cgOpen[pid] then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Ghép đồ]|r " + s)
    endif
endfunction

// so item loai raw ma unit dang chon cam (o 0..13: DLL wc3_inv18 mo rong UnitItemInSlot cho o phu 6..13) + Balo F6 (v8.0)
function wc3cg_Count takes unit u, integer raw returns integer
    local integer n
    local integer s = 0
    local integer c = 0
    local integer ch
    local item it
    if u == null or raw == 0 then
        return -1
    endif
    set n = UnitInventorySize(u)
    if n > 14 then
        set n = 14
    endif
    loop
        exitwhen s >= n
        set it = UnitItemInSlot(u, s)
        if it != null and GetItemTypeId(it) == raw then
            set ch = GetItemCharges(it)
            if ch > 1 then
                set c = c + ch
            else
                set c = c + 1
            endif
        endif
        set s = s + 1
    endloop
    // v8.0: cong ca item cung loai dang nam trong Balo F6 cua chu unit
    set s = GetPlayerId(GetOwningPlayer(u))
    if s >= 0 and s < bj_MAX_PLAYERS then
        set c = c + wc3bp_CountType(s, raw)
    endif
    set it = null
    return c
endfunction

// ---------------------------------------------------------------------------
// v8.1: Ghim cong thuc (toi da wc3cg_PIN_MAX = 3 / nguoi choi). Luu id + chi so cong thuc (du lieu .pld cuc bo).
// unit de dem: unit dang chon cua chinh minh, khong co thi Hero dung Balo gan nhat (chi DOC, khong doi trang thai)
function wc3cg_PinUnit takes integer pid returns unit
    if wc3mm_sel[pid] != null and GetUnitTypeId(wc3mm_sel[pid]) != 0 and GetOwningPlayer(wc3mm_sel[pid]) == Player(pid) then
        return wc3mm_sel[pid]
    endif
    if wc3bp_lastHero[pid] != null and GetUnitTypeId(wc3bp_lastHero[pid]) != 0 then
        return wc3bp_lastHero[pid]
    endif
    return null
endfunction

// chi so cong thuc cua o ghim k (tu sua lai sau khi Nap lai .pld); -1 neu khong con
function wc3cg_PinFix takes integer pid, integer k returns integer
    local integer i = pid * wc3cg_PIN_MAX + k
    local integer r = wc3cg_pinR[i]
    if r >= 0 and r < wc3cg_rN and wc3cg_rId[r] == wc3cg_pinId[i] then
        return r
    endif
    set r = wc3cg_Find(2, wc3cg_pinId[i])
    set wc3cg_pinR[i] = r
    return r
endfunction

function wc3cg_PinFind takes integer pid, integer r returns integer
    local integer k = 0
    if r < 0 or r >= wc3cg_rN then
        return -1
    endif
    loop
        exitwhen k >= wc3cg_pinN[pid]
        if wc3cg_PinFix(pid, k) == r then
            return k
        endif
        set k = k + 1
    endloop
    return -1
endfunction

function wc3cg_PinRemove takes integer pid, integer k returns nothing
    local integer b = pid * wc3cg_PIN_MAX
    if k < 0 or k >= wc3cg_pinN[pid] then
        return
    endif
    loop
        exitwhen k >= wc3cg_pinN[pid] - 1
        set wc3cg_pinR[b + k] = wc3cg_pinR[b + k + 1]
        set wc3cg_pinId[b + k] = wc3cg_pinId[b + k + 1]
        set k = k + 1
    endloop
    set wc3cg_pinN[pid] = wc3cg_pinN[pid] - 1
endfunction

// v8.5: dat lai vi tri / kich thuoc moi frame cua khung ghim theo rong w = wc3cg_pinW va buoc the p = wc3cg_pinP (CUC BO).
// Mac dinh w 0.181, p 0.073. v8.7: bo nut 'Tim' -> the / ten / nguyen lieu rong toi sat nut X. check_layout_v85.py doc truc tiep ham nay (w 0.160..0.360, p 0.062..0.122, 0..3 the).
function wc3cg_PinPut takes framehandle f, real x, real y, real w, real h returns nothing
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3cg_pinPanel, FRAMEPOINT_TOPLEFT, x, y)
    call BlzFrameSetSize(f, w, h)
endfunction

function wc3cg_PinLayout takes integer n returns nothing
    local real w = wc3cg_pinW
    local real p = wc3cg_pinP
    local integer k = 0
    local real y
    call wc3cg_PinPut(wc3cg_pinHit, 0.004, -0.004, w - 0.048, 0.020)
    call wc3cg_PinPut(wc3cg_pinHead, 0.005, -0.005, w - 0.049, 0.018)
    call wc3cg_PinPut(wc3cg_pinRst, w - 0.041, -0.005, 0.017, 0.018)
    call wc3cg_PinPut(wc3cg_pinTog, w - 0.022, -0.005, 0.017, 0.018)
    // layout-loop k 0 3
    loop
        exitwhen k >= wc3cg_PIN_MAX
        set y = -0.026 - k * p
        call wc3cg_PinPut(wc3cg_pcBtn[k], 0.005, y, w - 0.030, p - 0.003)
        call wc3cg_PinPut(wc3cg_pcIcon[k], 0.008, y - 0.0025, 0.015, 0.015)
        call wc3cg_PinPut(wc3cg_pcTitle[k], 0.026, y - 0.001, w - 0.053, 0.017)
        call wc3cg_PinPut(wc3cg_pcBody[k], 0.008, y - 0.019, w - 0.035, p - 0.024)
        call wc3cg_PinPut(wc3cg_pcX[k], w - 0.022, y, 0.017, 0.018)
        set k = k + 1
    endloop
    // layout-end
    // nut co gian '::' o goc phai-duoi the cuoi (cot ben phai, duoi nut X), an khi thu gon / 0 the
    set y = -0.026 - (n - 1) * p
    call wc3cg_PinPut(wc3cg_pinGrip, w - 0.022, y - p + 0.020, 0.017, 0.017)
endfunction

// v8.5: dat goc tren-trai khung (x, y), giu tron khung trong vung hien thi (x wc3cg_pinXL..XR, y 0.002..0.598) voi n the dang hien.
// v8.7: wc3cg_pinXL / XR = 2 mep that cua cua so (16:9 -0.131..0.931) khi khung dung cha Leaderboard (wc3cg_pinWide).
function wc3cg_PinMoveTo takes real x, real y, integer n returns nothing
    local real h = 0.028 + n * wc3cg_pinP
    if x > wc3cg_pinXR - wc3cg_pinW then
        set x = wc3cg_pinXR - wc3cg_pinW
    endif
    if x < wc3cg_pinXL then
        set x = wc3cg_pinXL
    endif
    if y > 0.598 then
        set y = 0.598
    endif
    if y < h + 0.002 then
        set y = h + 0.002
    endif
    set wc3cg_pinX = x
    set wc3cg_pinY = y
    call BlzFrameSetAbsPoint(wc3cg_pinPanel, FRAMEPOINT_TOPLEFT, x, y)
endfunction

// v8.5: doc chuot tu wc3_inv18.dll v8.5 (CUC BO). false = khong co DLL / cua so game khong o tren cung.
// Ma: 0x40000000 | L << 28 | xq << 14 | yq ; x = xq / 5000 - 1, y = yq / 20000 (toa do UI, 4:3 = x 0..0.8).
function wc3cg_PinCursor takes nothing returns boolean
    local integer v
    local integer q
    call UnitDropItemSlot(null, null, 7790)
    set v = UnitInventorySize(null)
    if v < 1073741824 then
        set wc3cg_curL = 0
        return false
    endif
    set v = v - 1073741824
    set wc3cg_curL = v / 268435456
    set v = v - wc3cg_curL * 268435456
    set q = v / 16384
    set wc3cg_curX = I2R(q) / 5000.0 - 1.0
    set wc3cg_curY = I2R(v - q * 16384) / 20000.0
    return true
endfunction

// v8.5/v8.7: vung x hien thi = 0.4 -/+ 0.3 * rong / cao cua so (DLL 7791), le 0.002 moi mep.
// wc3cg_pinWide (cha Leaderboard rieng): dung 2 mep that cua cua so (16:9: -0.131..0.931, 21:9 64/27: -0.309..1.109).
// Khong co cha rong (du phong GAME_UI) / khong co DLL: cat trong 4:3 (0.002..0.798) vi frame con cua GAME_UI khong ra ngoai 4:3.
function wc3cg_PinView takes nothing returns nothing
    local integer v
    local real half
    set wc3cg_pinXL = 0.002
    set wc3cg_pinXR = 0.798
    call UnitDropItemSlot(null, null, 7791)
    set v = UnitInventorySize(null)
    if v > 1073741824 then
        set half = 0.3 * I2R(v - 1073741824) / 10000.0
        if half >= 0.15 then
            if wc3cg_pinWide or 0.4 - half > 0.0 then
                set wc3cg_pinXL = 0.4 - half + 0.002
            endif
            if wc3cg_pinWide or 0.4 + half < 0.8 then
                set wc3cg_pinXR = 0.4 + half - 0.002
            endif
        endif
    endif
endfunction

// v8.7: cha toan man hinh cho khung ghim tren WC3 1.31.1 (cach TasFullScreenFrame cua Tasyen cho 1.31.1):
// "ConsoleUIBackdrop" chua co o 1.31.1, frame con cua GAME_UI bi cat trong 4:3; frame "Leaderboard" (tao bang API Leaderboard cu)
// nam o lop tren SimpleFrame va KHONG bi cat 4:3 -> khung ghim + nut (GLUETEXTBUTTON) con cua no hien / bam duoc toi sat 2 mep cua so.
// Tao 1 Leaderboard RIENG (khong nguoi choi, khong chu), thu ve 0 x 0, an nen + tieu de -> vo hinh. Khong bao gio gan vao
// Multiboard / Leaderboard cua map (map an / xoa bang cua no -> khung ghim khong bi an / huy theo).
// Hien 1 Leaderboard moi lam game an bang dang hien => ghi nho Multiboard / Leaderboard cua map dang hien va hien lai ngay.
// Goi 1 lan trong wc3cg_BuildUI (timer 0.10s, moi may cung luc -> CreateLeaderboard dong bo). Loi -> tra ve GAME_UI (4:3 nhu v8.6).
function wc3cg_PinRootMake takes framehandle g returns framehandle
    local framehandle mb = BlzGetFrameByName("Multiboard", 0)
    local framehandle ol = BlzGetFrameByName("Leaderboard", 0)
    local boolean mbVis = false
    local boolean olVis = false
    local framehandle f
    if GetHandleId(mb) != 0 then
        set mbVis = BlzFrameIsVisible(mb)
    endif
    if GetHandleId(ol) != 0 then
        set olVis = BlzFrameIsVisible(ol)
    endif
    set wc3cg_pinLb = CreateLeaderboard()
    call LeaderboardSetLabel(wc3cg_pinLb, "")
    call LeaderboardDisplay(wc3cg_pinLb, true)
    set f = BlzGetFrameByName("Leaderboard", 0)
    if GetHandleId(f) == 0 or GetHandleId(f) == GetHandleId(ol) then
        call LeaderboardDisplay(wc3cg_pinLb, false)
        set wc3cg_pinWide = false
        set wc3cg_pinLbF = g
    else
        call BlzFrameSetSize(f, 0.0, 0.0)
        call BlzFrameSetVisible(BlzGetFrameByName("LeaderboardBackdrop", 0), false)
        call BlzFrameSetVisible(BlzGetFrameByName("LeaderboardTitle", 0), false)
        set wc3cg_pinWide = true
        set wc3cg_pinLbF = f
    endif
    if mbVis then
        call BlzFrameSetVisible(mb, true)
    endif
    if olVis then
        call BlzFrameSetVisible(ol, true)
    endif
    set mb = null
    set ol = null
    set f = null
    return wc3cg_pinLbF
endfunction

// v8.7: map hien Multiboard / Leaderboard cua no -> game an Leaderboard rieng (cha khung ghim) -> hien lai bang frame API (chi may nay,
// chi khi khung ghim dang hien, khong trong cinematic). Khong dong toi bang cua map. Goi tu wc3cg_PinDraw (trong khoi GetLocalPlayer).
function wc3cg_PinRootHeal takes nothing returns nothing
    if wc3cg_pinWide and not bj_cineModeAlreadyIn then
        if not BlzFrameIsVisible(wc3cg_pinLbF) then
            call BlzFrameSetVisible(wc3cg_pinLbF, true)
        endif
    endif
endfunction

// Ve HUD ghim. CHI duoc goi trong khoi 'if GetLocalPlayer() == Player(pid) then' (wc3cg_PinRender / wc3cg_PinTick).
// An khi 0 cong thuc ghim hoac khi F6 / F7 / F8 dang mo (3 cua so do deu de len vung x 0.005..0.157).
function wc3cg_PinDraw takes integer pid returns nothing
    local integer n = wc3cg_pinN[pid]
    local integer k = 0
    local integer r
    local integer i
    local integer m
    local integer q
    local integer raw
    local integer have
    local integer done
    local integer shown
    local string s
    local string id
    local string body
    local unit u
    local integer cw
    local integer lines
    if not wc3mm_uiReady then
        return
    endif
    if wc3cg_pinPanel == null then
        return
    endif
    if n <= 0 or wc3mm_cgOpen[pid] or wc3mm_open[pid] or wc3mm_bpOpen[pid] then
        if wc3cg_pinShown then
            set wc3cg_pinShown = false
            call BlzFrameSetVisible(wc3cg_pinPanel, false)
        endif
        return
    endif
    if not wc3cg_pinShown then
        set wc3cg_pinShown = true
        call BlzFrameSetVisible(wc3cg_pinPanel, true)
    endif
    call wc3cg_PinRootHeal()
    // v8.5: so ky tu ten theo be rong (+1 ky tu / 0.006), so dong nguyen lieu theo chieu cao the (mac dinh 4 dong = v8.4)
    set cw = R2I((wc3cg_pinW - wc3cg_PIN_W) / 0.006 + 0.5)
    set lines = R2I((wc3cg_pinP - 0.024) / 0.0122 + 0.01)
    if lines < 2 then
        set lines = 2
    endif
    if wc3cg_pinDrag == 0 then
        if wc3cg_pinW < 0.175 then
            call BlzFrameSetText(wc3cg_pinHead, "|cffe8c46aGhim|r |cffb8a27a(" + I2S(n) + "/" + I2S(wc3cg_PIN_MAX) + ")|r")
        else
            call BlzFrameSetText(wc3cg_pinHead, "|cffe8c46aGhim công thức|r |cffb8a27a(" + I2S(n) + "/" + I2S(wc3cg_PIN_MAX) + ")|r")
        endif
    endif
    if wc3cg_pinMin[pid] then
        call BlzFrameSetText(wc3cg_pinTog, "+")
        set n = 0
    else
        call BlzFrameSetText(wc3cg_pinTog, "-")
    endif
    set wc3cg_pinVis = n
    call BlzFrameSetSize(wc3cg_pinPanel, wc3cg_pinW, 0.028 + n * wc3cg_pinP)
    call wc3cg_PinLayout(n)
    call BlzFrameSetVisible(wc3cg_pinGrip, n > 0)
    call wc3cg_PinMoveTo(wc3cg_pinX, wc3cg_pinY, n)
    set u = wc3cg_PinUnit(pid)
    loop
        exitwhen k >= wc3cg_PIN_MAX
        if k < n then
            set r = wc3cg_PinFix(pid, k)
            if r < 0 then
                call BlzFrameSetTexture(wc3cg_pcIcon[k], wc3cg_ICON, 0, true)
                call BlzFrameSetText(wc3cg_pcTitle[k], "|cffb8a27a[" + wc3cg_pinId[pid * wc3cg_PIN_MAX + k] + "]|r")
                call BlzFrameSetText(wc3cg_pcBody[k], "|cffb8a27aKhông có trong dữ liệu đã nạp (bấm X để bỏ ghim).|r")
            else
                call wc3cg_Split(wc3cg_rIng[r], ",", 40)
                set m = wc3cg_fldN
                set i = 0
                set done = 0
                set shown = 0
                set body = ""
                loop
                    exitwhen i >= m
                    set s = wc3cg_fld[i]
                    if StringLength(s) > 0 then
                        set q = 0
                        loop
                            exitwhen q >= StringLength(s) or SubString(s, q, q + 1) == ":"
                            set q = q + 1
                        endloop
                        set id = SubString(s, 0, q)
                        set q = S2I(SubString(s, q + 1, StringLength(s)))
                        if q < 1 then
                            set q = 1
                        endif
                        set raw = wc3cg_Raw(id)
                        set have = -1
                        if raw != 0 then
                            if u != null then
                                set have = wc3cg_Count(u, raw)
                            else
                                set have = wc3bp_CountType(pid, raw)
                            endif
                        endif
                        if have >= q then
                            set done = done + 1
                        endif
                        if shown < lines - 1 or (shown == lines - 1 and m <= lines) then
                            if shown > 0 then
                                set body = body + "|n"
                            endif
                            if have >= q then
                                set body = body + "|cff55ff55" + wc3cg_Short(wc3cg_IName(id), 19 + cw) + " " + I2S(have) + "/" + I2S(q) + "|r"
                            elseif have >= 0 then
                                set body = body + "|cffffffff" + wc3cg_Short(wc3cg_IName(id), 19 + cw) + "|r |cffffcc00" + I2S(have) + "/" + I2S(q) + "|r"
                            else
                                set body = body + "|cffffffff" + wc3cg_Short(wc3cg_IName(id), 19 + cw) + "|r |cffb8a27a?/" + I2S(q) + "|r"
                            endif
                            set shown = shown + 1
                        endif
                    endif
                    set i = i + 1
                endloop
                if m > lines then
                    set body = body + "|n|cffb8a27a+" + I2S(m - (lines - 1)) + " NL khác (đủ " + I2S(done) + "/" + I2S(m) + ")|r"
                endif
                call BlzFrameSetTexture(wc3cg_pcIcon[k], wc3cg_Icon(wc3cg_rRaw[r]), 0, true)
                if m > 0 and done >= m then
                    call BlzFrameSetText(wc3cg_pcTitle[k], "|cff55ff55[ĐỦ] " + wc3cg_Short(wc3cg_rName[r], 18 + cw) + "|r")
                else
                    call BlzFrameSetText(wc3cg_pcTitle[k], "|cffffcc00" + wc3cg_Short(wc3cg_rName[r], 24 + cw) + "|r")
                endif
                call BlzFrameSetText(wc3cg_pcBody[k], body)
            endif
            call BlzFrameSetVisible(wc3cg_pcBtn[k], true)
            call BlzFrameSetVisible(wc3cg_pcIcon[k], true)
            call BlzFrameSetVisible(wc3cg_pcTitle[k], true)
            call BlzFrameSetVisible(wc3cg_pcBody[k], true)
            call BlzFrameSetVisible(wc3cg_pcX[k], true)
        else
            call BlzFrameSetVisible(wc3cg_pcBtn[k], false)
            call BlzFrameSetVisible(wc3cg_pcIcon[k], false)
            call BlzFrameSetVisible(wc3cg_pcTitle[k], false)
            call BlzFrameSetVisible(wc3cg_pcBody[k], false)
            call BlzFrameSetVisible(wc3cg_pcX[k], false)
        endif
        set k = k + 1
    endloop
    set u = null
    set s = null
    set id = null
    set body = null
endfunction

function wc3cg_PinRender takes integer pid returns nothing
    if GetLocalPlayer() == Player(pid) then
        set wc3cg_pinTk = 0
        call wc3cg_PinDraw(pid)
    endif
endfunction

// v8.5: nut 'R' / -ghim reset / -pin reset: ve vi tri + kich thuoc mac dinh (x 0.005, y 0.460, rong 0.181, the 0.073). Chi may nguoi go.
function wc3cg_PinReset takes integer pid returns nothing
    if GetLocalPlayer() == Player(pid) then
        set wc3cg_pinDrag = 0
        set wc3cg_pinX = wc3cg_PIN_X
        set wc3cg_pinY = wc3cg_PIN_Y
        set wc3cg_pinW = wc3cg_PIN_W
        set wc3cg_pinP = wc3cg_PIN_P
        set wc3cg_pinXL = 0.002
        set wc3cg_pinXR = 0.798
        if wc3cg_pinDll != 0 then
            call wc3cg_PinView()
        endif
        set wc3cg_pinTk = 0
        call wc3cg_PinDraw(pid)
        call DisplayTimedTextToPlayer(GetLocalPlayer(), 0, 0, 5.0, "|cffe8c46a[Ghép đồ]|r Khung ghim đã về vị trí và kích thước mặc định.")
    endif
endfunction

// v8.5: 0.025s, CHI tren may nguoi choi tai cho (frame cuc bo). Khi khung ghim hien:
//  - chua thay DLL: hoi phien ban 7792 moi 2s (DLL co the duoc attach giua tran) -> khong lam gi them;
//  - nhan chuot trai tren thanh tieu de (tru nut R / -) = keo di chuyen; nhan tren nut '::' = co gian rong + cao the;
//  - nha chuot (bat ky dau) / mat focus cua so / khung bi an = ket thuc keo ngay.
function wc3cg_PinMouse takes nothing returns nothing
    local integer pid = GetPlayerId(GetLocalPlayer())
    local boolean down
    local real rx
    local real ry
    local real gy
    local real w
    local real p
    local integer n
    if not wc3mm_uiReady then
        return
    endif
    if wc3cg_pinPanel == null or pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    if not wc3cg_pinShown then
        set wc3cg_pinDrag = 0
        set wc3cg_pinPrevL = false
        return
    endif
    if wc3cg_pinDll == 0 then
        set wc3cg_pinPing = wc3cg_pinPing - 1
        if wc3cg_pinPing > 0 then
            return
        endif
        set wc3cg_pinPing = 80
        call UnitDropItemSlot(null, null, 7792)
        if UnitInventorySize(null) != 8500 then
            return
        endif
        set wc3cg_pinDll = 1
    endif
    if not wc3cg_PinCursor() then
        if wc3cg_pinDrag != 0 and GetLocalPlayer() == Player(pid) then
            set wc3cg_pinDrag = 0
            call wc3cg_PinDraw(pid)
        endif
        set wc3cg_pinPrevL = false
        return
    endif
    set down = wc3cg_curL == 1
    set n = wc3cg_pinVis
    if wc3cg_pinDrag == 0 then
        if down and not wc3cg_pinPrevL then
            set rx = wc3cg_curX - wc3cg_pinX
            set ry = wc3cg_curY - wc3cg_pinY
            set gy = -0.026 - n * wc3cg_pinP + 0.020
            if rx >= 0.004 and rx <= wc3cg_pinW - 0.044 and ry <= -0.004 and ry >= -0.024 then
                call wc3cg_PinView()
                set wc3cg_pinDrag = 1
                set wc3cg_pinAX = wc3cg_curX - wc3cg_pinX
                set wc3cg_pinAY = wc3cg_curY - wc3cg_pinY
                call BlzFrameSetText(wc3cg_pinHead, "|cffb8a27aĐang kéo (R / -ghim reset)|r")
            elseif n > 0 and rx >= wc3cg_pinW - 0.023 and rx <= wc3cg_pinW - 0.004 and ry <= gy + 0.001 and ry >= gy - 0.018 then
                call wc3cg_PinView()
                set wc3cg_pinDrag = 2
                set wc3cg_pinAX = wc3cg_curX
                set wc3cg_pinAY = wc3cg_curY
                set wc3cg_pinW0 = wc3cg_pinW
                set wc3cg_pinP0 = wc3cg_pinP
                set wc3cg_pinRt = 0
                call BlzFrameSetText(wc3cg_pinHead, "|cffb8a27aCo giãn (R / -ghim reset)|r")
            endif
        endif
    elseif not down then
        set wc3cg_pinDrag = 0
        if GetLocalPlayer() == Player(pid) then
            set wc3cg_pinTk = 0
            call wc3cg_PinDraw(pid)
        endif
    elseif wc3cg_pinDrag == 1 then
        call wc3cg_PinMoveTo(wc3cg_curX - wc3cg_pinAX, wc3cg_curY - wc3cg_pinAY, n)
    else
        set w = wc3cg_pinW0 + wc3cg_curX - wc3cg_pinAX
        if w < wc3cg_PIN_WMIN then
            set w = wc3cg_PIN_WMIN
        elseif w > wc3cg_PIN_WMAX then
            set w = wc3cg_PIN_WMAX
        endif
        if wc3cg_pinXR - wc3cg_pinXL < w then
            set w = wc3cg_pinXR - wc3cg_pinXL
            if w < wc3cg_PIN_WMIN then
                set w = wc3cg_PIN_WMIN
            endif
        endif
        if n > 1 then
            set p = wc3cg_pinP0 + (wc3cg_pinAY - wc3cg_curY) / I2R(n)
        else
            set p = wc3cg_pinP0 + (wc3cg_pinAY - wc3cg_curY)
        endif
        if p < wc3cg_PIN_PMIN then
            set p = wc3cg_PIN_PMIN
        elseif p > wc3cg_PIN_PMAX then
            set p = wc3cg_PIN_PMAX
        endif
        if w - wc3cg_pinW > 0.0004 or wc3cg_pinW - w > 0.0004 or p - wc3cg_pinP > 0.0004 or wc3cg_pinP - p > 0.0004 then
            set wc3cg_pinW = w
            set wc3cg_pinP = p
            call BlzFrameSetSize(wc3cg_pinPanel, w, 0.028 + n * p)
            call wc3cg_PinLayout(n)
            call wc3cg_PinMoveTo(wc3cg_pinX, wc3cg_pinY, n)
            set wc3cg_pinRt = wc3cg_pinRt + 1
            if wc3cg_pinRt >= 8 and GetLocalPlayer() == Player(pid) then
                set wc3cg_pinRt = 0
                call wc3cg_PinDraw(pid)
            endif
        endif
    endif
    set wc3cg_pinPrevL = down
endfunction

// ---------------------------------------------------------------------------
// v8.2: Tim Shop / quai-Boss roi do (uids "S:xxxx,D:yyyy" cua item) -> lia camera + ping minimap.
// Du lieu .pld chi co tren may nguoi choi => wc3cg_LocScan / wc3cg_FindAndPan CHI duoc goi trong khoi
// 'if GetLocalPlayer() == Player(pid) then'. Khong tao handle (group + rect tao san luc Init), moi tham chieu unit tam deu tra ve null.
function wc3cg_LocMsg takes integer pid, string s returns nothing
    call DisplayTimedTextToPlayer(Player(pid), 0, 0, 7.0, "|cffe8c46a[Tìm]|r " + s)
endfunction

// -> so unit song khop (<= wc3cg_LOC_MAX), da xep tang dan theo khoang cach toi Hero (wc3cg_locU / locD / locK: 0 Shop, 1 quai-Boss)
function wc3cg_LocScan takes integer pid, integer it returns integer
    local string s = wc3cg_iUids[it]
    local string tok
    local integer n = StringLength(s)
    local integer i = 0
    local integer a = 0
    local integer tn = 0
    local integer cnt = 0
    local integer j
    local integer k
    local integer typ
    local integer raw
    local real hx
    local real hy
    local real d
    local unit u = wc3cg_PinUnit(pid)
    if u != null then
        set hx = GetUnitX(u)
        set hy = GetUnitY(u)
    else
        set hx = GetCameraTargetPositionX()
        set hy = GetCameraTargetPositionY()
    endif
    loop
        exitwhen i > n
        if i == n or SubString(s, i, i + 1) == "," then
            set tok = SubString(s, a, i)
            if StringLength(tok) == 6 and SubString(tok, 1, 2) == ":" and tn < 12 then
                set raw = wc3cg_Raw(SubString(tok, 2, 6))
                if raw != 0 then
                    set wc3cg_locT[tn] = raw
                    if SubString(tok, 0, 1) == "S" then
                        set wc3cg_locTK[tn] = 0
                    else
                        set wc3cg_locTK[tn] = 1
                    endif
                    set tn = tn + 1
                endif
            endif
            set a = i + 1
        endif
        set i = i + 1
    endloop
    if tn == 0 or wc3cg_locG == null or wc3cg_locWorld == null then
        set u = null
        set s = null
        set tok = null
        return 0
    endif
    call GroupClear(wc3cg_locG)
    call GroupEnumUnitsInRect(wc3cg_locG, wc3cg_locWorld, null)
    loop
        set u = FirstOfGroup(wc3cg_locG)
        exitwhen u == null
        call GroupRemoveUnit(wc3cg_locG, u)
        if GetWidgetLife(u) > 0.405 and not IsUnitType(u, UNIT_TYPE_DEAD) and not IsUnitHidden(u) then
            set typ = GetUnitTypeId(u)
            set j = 0
            loop
                exitwhen j >= tn
                if wc3cg_locT[j] == typ then
                    set d = (GetUnitX(u) - hx) * (GetUnitX(u) - hx) + (GetUnitY(u) - hy) * (GetUnitY(u) - hy)
                    if cnt < wc3cg_LOC_MAX or d < wc3cg_locD[wc3cg_LOC_MAX - 1] then
                        if cnt < wc3cg_LOC_MAX then
                            set k = cnt
                            set cnt = cnt + 1
                        else
                            set k = wc3cg_LOC_MAX - 1
                        endif
                        loop
                            exitwhen k <= 0 or wc3cg_locD[k - 1] <= d
                            set wc3cg_locU[k] = wc3cg_locU[k - 1]
                            set wc3cg_locD[k] = wc3cg_locD[k - 1]
                            set wc3cg_locK[k] = wc3cg_locK[k - 1]
                            set k = k - 1
                        endloop
                        set wc3cg_locU[k] = u
                        set wc3cg_locD[k] = d
                        set wc3cg_locK[k] = wc3cg_locTK[j]
                    endif
                    set j = tn
                endif
                set j = j + 1
            endloop
        endif
    endloop
    call GroupClear(wc3cg_locG)
    set u = null
    set s = null
    set tok = null
    return cnt
endfunction

// Lia camera toi muc tieu song gan Hero nhat; bam lai cung mon -> muc tieu ke tiep (xoay vong). CHI goi trong khoi GetLocalPlayer().
function wc3cg_FindAndPan takes integer pid, integer it returns nothing
    local integer cnt
    local integer idx
    local integer k = 0
    local real x
    local real y
    local string nm
    local unit u
    if it < 0 or it >= wc3cg_iN or StringLength(wc3cg_iUids[it]) == 0 then
        call wc3cg_LocMsg(pid, "Chưa có dữ liệu vị trí Shop/Boss cho món này.")
        return
    endif
    set nm = wc3cg_Short(wc3cg_iName[it], 32)
    set cnt = wc3cg_LocScan(pid, it)
    if cnt <= 0 then
        call wc3cg_LocMsg(pid, "|cffffcc00" + nm + "|r: Chưa thấy mục tiêu sống trên map (có thể Boss chưa xuất hiện hoặc đang hồi sinh).")
        set nm = null
        return
    endif
    if wc3cg_locLast[pid] != it then
        set wc3cg_locLast[pid] = it
        set wc3cg_locCycle[pid] = 0
    endif
    set idx = ModuloInteger(wc3cg_locCycle[pid], cnt)
    set wc3cg_locCycle[pid] = idx + 1
    set u = wc3cg_locU[idx]
    set x = GetUnitX(u)
    set y = GetUnitY(u)
    call PanCameraToTimed(x, y, 0.25)
    if wc3cg_locK[idx] == 0 then
        call PingMinimapEx(x, y, 4.0, 40, 235, 90, false)
        set nm = "|cffffcc00" + nm + "|r -> |cff55ff55Shop|r |cffffffff" + GetUnitName(u) + "|r"
    else
        call PingMinimapEx(x, y, 4.0, 255, 65, 65, false)
        set nm = "|cffffcc00" + nm + "|r -> |cffff5555Boss/Quái|r |cffffffff" + GetUnitName(u) + "|r"
    endif
    if cnt > 1 then
        set nm = nm + " |cffb8a27a(" + I2S(idx + 1) + "/" + I2S(cnt) + " - bấm Tìm lần nữa để tới mục tiêu kế)|r"
    endif
    call wc3cg_LocMsg(pid, nm)
    loop
        exitwhen k >= wc3cg_LOC_MAX
        set wc3cg_locU[k] = null
        set k = k + 1
    endloop
    set u = null
    set nm = null
endfunction

// ---------------------------------------------------------------------------
function wc3cg_FilterChunk takes nothing returns nothing
    local integer e = wc3cg_fPos + 150
    local integer i = wc3cg_fPos
    local string t
    if e > wc3cg_rN then
        set e = wc3cg_rN
    endif
    loop
        exitwhen i >= e
        set t = wc3cg_rTier[i]
        if wc3cg_fMode == 0 or (wc3cg_fMode == 1 and t == "F") or (wc3cg_fMode == 2 and t == "M") then
            if wc3cg_fNeedle == "" or wc3mm_Contains(wc3cg_rKey[i], wc3cg_fNeedle) then
                set wc3cg_fRes[wc3cg_fN] = i
                set wc3cg_fN = wc3cg_fN + 1
            endif
        endif
        set i = i + 1
    endloop
    set wc3cg_fPos = e
    set t = null
endfunction

function wc3cg_Refilter takes integer pid returns nothing
    local string nd = wc3cg_needle[pid]
    local string key
    if nd == null then
        set nd = ""
    endif
    set nd = wc3cg_Fold(nd)
    set key = I2S(wc3cg_mode[pid]) + "|" + I2S(wc3cg_rN) + "|" + nd
    if key == wc3cg_fKey then
        return
    endif
    set wc3cg_fKey = key
    set wc3cg_fMode = wc3cg_mode[pid]
    set wc3cg_fNeedle = nd
    set wc3cg_fN = 0
    set wc3cg_fPos = 0
    loop
        exitwhen wc3cg_fPos >= wc3cg_rN
        call ExecuteFunc("wc3cg_FilterChunk")
    endloop
endfunction

// ---------------------------------------------------------------------------
function wc3cg_RenderList takes integer pid returns nothing
    local integer pages
    local integer k = 0
    local integer i
    // loc chay tren moi may (ExecuteFunc ngoai khoi GetLocalPlayer), chi ve tren may cua nguoi choi
    call wc3cg_Refilter(pid)
    if wc3cg_panel == null or GetLocalPlayer() != Player(pid) then
        return
    endif
    set pages = (wc3cg_fN + 24) / 25
    if pages < 1 then
        set pages = 1
    endif
    if wc3cg_page[pid] >= pages then
        set wc3cg_page[pid] = pages - 1
    endif
    if wc3cg_page[pid] < 0 then
        set wc3cg_page[pid] = 0
    endif
    loop
        exitwhen k >= 3
        call BlzFrameSetVisible(wc3cg_fBtn[k], wc3cg_mode[pid] != k)
        call BlzFrameSetVisible(wc3cg_fOn[k], wc3cg_mode[pid] == k)
        set k = k + 1
    endloop
    set k = 0
    loop
        exitwhen k >= 25
        set i = wc3cg_page[pid] * 25 + k
        if i < wc3cg_fN then
            set i = wc3cg_fRes[i]
            if wc3cg_gIcon[k] != null then
                call BlzFrameSetTexture(wc3cg_gIcon[k], wc3cg_Icon(wc3cg_rRaw[i]), 0, true)
            endif
            if wc3cg_gIconP[k] != null then
                call BlzFrameSetTexture(wc3cg_gIconP[k], wc3cg_Icon(wc3cg_rRaw[i]), 0, true)
            endif
            if wc3cg_rTier[i] == "F" then
                call BlzFrameSetText(wc3cg_gBtn[k], "|cffffd700*|r")
            else
                call BlzFrameSetText(wc3cg_gBtn[k], "")
            endif
            call BlzFrameSetVisible(wc3cg_gBtn[k], true)
        else
            call BlzFrameSetVisible(wc3cg_gBtn[k], false)
        endif
        set k = k + 1
    endloop
    call BlzFrameSetText(wc3cg_pageTxt, "Trang " + I2S(wc3cg_page[pid] + 1) + " / " + I2S(pages) + "  |cffb8a27a(" + I2S(wc3cg_fN) + " món)|r")
    if wc3cg_loaded then
        call BlzFrameSetText(wc3cg_sub, "|cffffd700" + wc3cg_map + "|r |cffb8a27a(" + I2S(wc3cg_rN) + " công thức)|r")
    else
        call BlzFrameSetText(wc3cg_sub, "|cffff7777Chưa có dữ liệu - xuất từ tool vào Documents\\Warcraft III\\CustomMapData\\wc3mm_craft.pld|r")
    endif
endfunction

function wc3cg_RenderDetail takes integer pid returns nothing
    local integer r = wc3cg_cur[pid]
    local integer k = 0
    local integer n = 0
    local integer q
    local integer raw
    local integer have
    local integer it
    local string s
    local string id
    local string role
    local string info = ""
    local unit u = wc3mm_sel[pid]
    if not wc3mm_uiReady then
        return
    endif
    if wc3cg_panel == null or GetLocalPlayer() != Player(pid) then
        set u = null
        return
    endif
    if u != null and GetUnitTypeId(u) == 0 then
        set u = null
    endif
    call BlzFrameSetEnable(wc3cg_backBtn, wc3cg_histN[pid] > 0)
    if r < 0 or r >= wc3cg_rN then
        call BlzFrameSetTexture(wc3cg_selIcon, wc3cg_ICON, 0, true)
        if wc3cg_loaded then
            call BlzFrameSetText(wc3cg_selName, "Chọn một món ở lưới bên trái")
        else
            call BlzFrameSetText(wc3cg_selName, "Chưa nạp được công thức")
        endif
        call BlzFrameSetText(wc3cg_selInfo, "")
        call BlzFrameSetVisible(wc3cg_makeBtn, false)
        call BlzFrameSetVisible(wc3cg_pinBtn, false)
        loop
            exitwhen k >= 6
            call BlzFrameSetVisible(wc3cg_ingBtn[k], false)
            call BlzFrameSetVisible(wc3cg_ingIcon[k], false)
            call BlzFrameSetVisible(wc3cg_ingTxt[k], false)
            call BlzFrameSetVisible(wc3cg_ingFind[k], false)
            set k = k + 1
        endloop
        set k = 0
        loop
            exitwhen k >= 3
            call BlzFrameSetVisible(wc3cg_useBtn[k], false)
            set k = k + 1
        endloop
        if wc3cg_loaded then
            call BlzFrameSetText(wc3cg_infoTxt, "Bấm icon để xem nguyên liệu. Bấm nguyên liệu có |cff6fb0ea»|r để xem công thức con, |cffffffff< Quay lại|r để trở về. Nút |cffffffffTìm|r: lia camera tới Shop / Boss rơi nguyên liệu.")
        else
            call BlzFrameSetText(wc3cg_infoTxt, "Mở tool -> tab Ghép đồ -> |cffffffffXuất vào game (F8)|r, lưu vào |cffffffffDocuments\\Warcraft III\\CustomMapData\\wc3mm_craft.pld|r rồi bấm |cffffffffNạp lại|r (hoặc gõ -ghep nap).")
        endif
        set u = null
        return
    endif
    set raw = wc3cg_rRaw[r]
    call BlzFrameSetTexture(wc3cg_selIcon, wc3cg_Icon(raw), 0, true)
    call BlzFrameSetText(wc3cg_selName, wc3cg_Short(wc3cg_rName[r], 48))
    set s = "[" + wc3cg_rId[r] + "] " + wc3cg_TierName(wc3cg_rTier[r])
    set q = wc3cg_Find(3, wc3cg_rId[r])
    if q > 1 then
        set s = s + "  |cffb8a27a(cách " + I2S(wc3cg_rAlt[r]) + "/" + I2S(q) + ")|r"
    endif
    if raw != 0 and u != null then
        set have = wc3cg_Count(u, raw)
        if have > 0 then
            set s = s + "  |cff00ff00(đang có " + I2S(have) + ")|r"
        endif
    endif
    call BlzFrameSetText(wc3cg_selInfo, s)
    call BlzFrameSetVisible(wc3cg_makeBtn, raw != 0)
    // v8.1: nut Ghim (x/3) / Bo ghim
    if wc3cg_PinFind(pid, r) >= 0 then
        call BlzFrameSetText(wc3cg_pinBtn, "|cffff9f6aBỏ ghim|r")
    elseif wc3cg_pinN[pid] >= wc3cg_PIN_MAX then
        call BlzFrameSetText(wc3cg_pinBtn, "|cff9a9a9aGhim (" + I2S(wc3cg_pinN[pid]) + "/" + I2S(wc3cg_PIN_MAX) + ")|r")
    else
        call BlzFrameSetText(wc3cg_pinBtn, "Ghim (" + I2S(wc3cg_pinN[pid]) + "/" + I2S(wc3cg_PIN_MAX) + ")")
    endif
    call BlzFrameSetVisible(wc3cg_pinBtn, true)
    // ---- Nguyen lieu truc tiep ----
    call wc3cg_Split(wc3cg_rIng[r], ",", 40)
    set n = wc3cg_fldN
    set k = 0
    loop
        exitwhen k >= 6
        if k < n and StringLength(wc3cg_fld[k]) > 0 then
            set s = wc3cg_fld[k]
            set it = 0
            // id:sl:vai
            loop
                exitwhen it >= StringLength(s) or SubString(s, it, it + 1) == ":"
                set it = it + 1
            endloop
            set id = SubString(s, 0, it)
            set s = SubString(s, it + 1, StringLength(s))
            set q = S2I(s)
            set role = SubString(s, StringLength(s) - 1, StringLength(s))
            set wc3cg_rowId[pid * 8 + k] = id
            set raw = wc3cg_Raw(id)
            // v8.2: nut 'Tim' chi hien khi nguyen lieu co uids (Shop / quai-Boss roi do)
            set it = wc3cg_Find(1, id)
            call BlzFrameSetVisible(wc3cg_ingFind[k], it >= 0 and StringLength(wc3cg_iUids[it]) > 0)
            set s = wc3cg_Short(wc3cg_IName(id), 26) + " |cffffffffx" + I2S(q) + "|r"
            if role == "C" then
                set s = s + " |cff8fbf6a[Xúc tác]|r"
            elseif role == "S" then
                set s = s + " |cffe0675a[Cuộn]|r"
            endif
            if raw != 0 and u != null then
                set have = wc3cg_Count(u, raw)
                if have >= q then
                    set s = s + " |cff00ff00(Có " + I2S(have) + "/" + I2S(q) + ")|r"
                else
                    set s = s + " |cffff5555(Có " + I2S(have) + "/" + I2S(q) + ")|r"
                endif
            endif
            if wc3cg_Find(2, id) >= 0 then
                set s = s + " |cff6fb0ea»|r"
            endif
            call BlzFrameSetTexture(wc3cg_ingIcon[k], wc3cg_Icon(raw), 0, true)
            call BlzFrameSetText(wc3cg_ingTxt[k], s)
            call BlzFrameSetVisible(wc3cg_ingBtn[k], true)
            call BlzFrameSetVisible(wc3cg_ingIcon[k], true)
            call BlzFrameSetVisible(wc3cg_ingTxt[k], true)
        else
            set wc3cg_rowId[pid * 8 + k] = ""
            call BlzFrameSetVisible(wc3cg_ingBtn[k], false)
            call BlzFrameSetVisible(wc3cg_ingIcon[k], false)
            call BlzFrameSetVisible(wc3cg_ingTxt[k], false)
            call BlzFrameSetVisible(wc3cg_ingFind[k], false)
        endif
        set k = k + 1
    endloop
    // ---- Nguon & dieu kien ----
    set id = wc3cg_infoId[pid]
    if id != null and StringLength(id) > 0 then
        set it = wc3cg_Find(1, id)
        set info = "|cffe8c46aNguyên liệu:|r " + wc3cg_Short(wc3cg_IName(id), 80) + " [" + wc3cg_Short(id, 24) + "]"
        if it >= 0 and StringLength(wc3cg_iSrc[it]) > 0 then
            set info = info + "|n|cffe8c46aNguồn:|r " + wc3cg_Short(wc3cg_iSrc[it], 170)
        else
            set info = info + "|n|cffb8a27a(chưa rõ nguồn - nguyên liệu gốc)|r"
        endif
    else
        if n > 6 then
            set info = "|cffb8a27a(+" + I2S(n - 6) + " nguyên liệu khác không hiện hết)|r|n"
        endif
        if StringLength(wc3cg_rCond[r]) > 0 then
            set info = info + "|cffe8c46aĐiều kiện:|r " + wc3cg_Short(wc3cg_rCond[r], 96) + "|n"
        endif
        if StringLength(wc3cg_rBase[r]) > 0 then
            call wc3cg_Split(wc3cg_rBase[r], ",", 6)
            set s = ""
            set k = 0
            loop
                exitwhen k >= wc3cg_fldN or k >= 4
                set id = wc3cg_fld[k]
                set it = 0
                loop
                    exitwhen it >= StringLength(id) or SubString(id, it, it + 1) == ":"
                    set it = it + 1
                endloop
                if k > 0 then
                    set s = s + ", "
                endif
                set s = s + wc3cg_Short(wc3cg_IName(SubString(id, 0, it)), 20) + " x" + SubString(id, it + 1, StringLength(id))
                set k = k + 1
            endloop
            if wc3cg_fldN > 4 then
                set s = s + " .."
            endif
            set info = info + "|cffe8c46aTổng NL gốc:|r " + s + "|n"
        endif
        set it = wc3cg_Find(1, wc3cg_rId[r])
        if it >= 0 and StringLength(wc3cg_iSrc[it]) > 0 then
            set info = info + "|cffe8c46aNguồn:|r " + wc3cg_Short(wc3cg_iSrc[it], 90)
        endif
    endif
    call BlzFrameSetText(wc3cg_infoTxt, info)
    // ---- Dung de che ----
    call wc3cg_Split(wc3cg_rUsed[r], ",", 3)
    set k = 0
    loop
        exitwhen k >= 3
        if k < wc3cg_fldN and StringLength(wc3cg_fld[k]) > 0 then
            set wc3cg_useId[pid * 4 + k] = wc3cg_fld[k]
            call BlzFrameSetText(wc3cg_useBtn[k], wc3cg_Short(wc3cg_IName(wc3cg_fld[k]), 16))
            call BlzFrameSetVisible(wc3cg_useBtn[k], true)
        else
            set wc3cg_useId[pid * 4 + k] = ""
            call BlzFrameSetVisible(wc3cg_useBtn[k], false)
        endif
        set k = k + 1
    endloop
    set u = null
    set s = null
    set id = null
    set role = null
    set info = null
endfunction

function wc3cg_Render takes integer pid returns nothing
    call wc3cg_RenderList(pid)
    call wc3cg_RenderDetail(pid)
    if wc3cg_statusTxt != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetText(wc3cg_statusTxt, wc3cg_status[pid])
    endif
endfunction

// ---------------------------------------------------------------------------
function wc3cg_Close takes integer pid returns nothing
    set wc3mm_cgOpen[pid] = false
    if wc3cg_panel != null and GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3cg_panel, false)
    endif
    // v8.1: dong F8 -> hien lai khung ghim (neu co)
    call wc3cg_PinRender(pid)
    // v8.17: F8 dong -> hien lai kho phu 8 o + nut Balo / Kho Unit theo co (neu F7 khong mo)
    call wc3mm_SyncModalHudFor(pid)
endfunction

function wc3cg_Open takes integer pid returns nothing
    if not wc3mm_uiReady then
        return
    endif
    if wc3cg_panel == null then
        call DisplayTimedTextToPlayer(Player(pid), 0, 0, 6.0, "|cffe8c46a[Ghép đồ]|r Giao diện chưa sẵn sàng, thử lại sau 1 giây.")
        return
    endif
    // F7 dang mo -> dong F7 (2 cua so khong mo cung luc)
    if wc3mm_open[pid] then
        call wc3mm_Close(pid)
    endif
    // v8.0: F6 Balo dang mo -> dong
    if wc3mm_bpOpen[pid] then
        call wc3bp_Close(pid)
    endif
    if not wc3cg_loaded then
        call wc3cg_LoadFromPreloader()
    endif
    call wc3mm_GetSel(pid)
    set wc3mm_cgOpen[pid] = true
    if GetLocalPlayer() == Player(pid) then
        call BlzFrameSetVisible(wc3cg_panel, true)
    endif
    // v8.1: F8 de len vung khung ghim -> an khung ghim khi F8 mo
    call wc3cg_PinRender(pid)
    call wc3cg_Render(pid)
    // v8.17: F8 mo -> an kho phu 8 o + nut Balo / Kho Unit (+ dong bang Balo / Kho Unit neu dang mo)
    call wc3mm_SyncModalHudFor(pid)
endfunction

function wc3cg_Toggle takes integer pid returns nothing
    if wc3mm_cgOpen[pid] then
        call wc3cg_Close(pid)
    else
        call wc3cg_Open(pid)
    endif
endfunction

function wc3cg_Reload takes integer pid returns nothing
    call wc3cg_LoadFromPreloader()
    set wc3cg_cur[pid] = -1
    set wc3cg_histN[pid] = 0
    set wc3cg_infoId[pid] = ""
    set wc3cg_page[pid] = 0
    if wc3cg_loaded then
        if wc3cg_carHit > 0 then
            call wc3cg_Msg(pid, "Đã nạp " + I2S(wc3cg_rN) + " công thức, " + I2S(wc3cg_iN) + " item (" + wc3cg_map + ", ability chở '" + wc3cg_carName[wc3cg_carHit] + "').")
        else
            call wc3cg_Msg(pid, "Đã nạp " + I2S(wc3cg_rN) + " công thức, " + I2S(wc3cg_iN) + " item (" + wc3cg_map + ").")
        endif
    elseif wc3cg_takeN == 0 then
        call wc3cg_Msg(pid, "|cffff7777Không đọc được Documents\\Warcraft III\\CustomMapData\\wc3mm_craft.pld|r (chưa xuất từ tool / sai thư mục).")
    elseif wc3cg_loadN == 0 then
        call wc3cg_Msg(pid, "|cffff7777File wc3mm_craft.pld có " + I2S(wc3cg_takeN) + " dòng nhưng ability chở trong file không ghi/đọc được tooltip ở map này|r (" + wc3cg_CarDiag() + "). Hãy xuất lại .pld cho đúng map này bằng WC3_Craft_F8_Export v8.4 trở lên.")
    else
        call wc3cg_Msg(pid, "|cffff7777wc3mm_craft.pld đọc được " + I2S(wc3cg_loadN) + "/" + I2S(wc3cg_takeN) + " dòng nhưng không có công thức|r (map khác / file hỏng?). " + wc3cg_CarDiag())
    endif
    if wc3mm_cgOpen[pid] then
        call wc3cg_Render(pid)
    endif
endfunction

function wc3cg_Select takes integer pid, integer r, boolean push returns nothing
    local integer h
    local integer k
    if r < 0 or r >= wc3cg_rN then
        return
    endif
    if push and wc3cg_cur[pid] >= 0 and wc3cg_cur[pid] != r then
        set h = wc3cg_histN[pid]
        if h >= wc3cg_HIST then
            set k = 0
            loop
                exitwhen k >= wc3cg_HIST - 1
                set wc3cg_hist[pid * wc3cg_HIST + k] = wc3cg_hist[pid * wc3cg_HIST + k + 1]
                set k = k + 1
            endloop
            set h = wc3cg_HIST - 1
        endif
        set wc3cg_hist[pid * wc3cg_HIST + h] = wc3cg_cur[pid]
        set wc3cg_histN[pid] = h + 1
    endif
    set wc3cg_cur[pid] = r
    set wc3cg_infoId[pid] = ""
    call wc3cg_RenderDetail(pid)
endfunction

function wc3cg_Back takes integer pid returns nothing
    local integer h = wc3cg_histN[pid]
    if h <= 0 then
        return
    endif
    set h = h - 1
    set wc3cg_histN[pid] = h
    set wc3cg_cur[pid] = wc3cg_hist[pid * wc3cg_HIST + h]
    set wc3cg_infoId[pid] = ""
    call wc3cg_RenderDetail(pid)
endfunction

function wc3cg_Jump takes integer pid, string id returns nothing
    local integer r
    if id == null or StringLength(id) == 0 then
        return
    endif
    set r = wc3cg_Find(2, id)
    if r >= 0 then
        call wc3cg_Select(pid, r, true)
    else
        // nguyen lieu goc (khong co cong thuc): hien nguon o khung thong tin
        set wc3cg_infoId[pid] = id
        call wc3cg_RenderDetail(pid)
    endif
endfunction

// ---- v8.1: ghim / bo ghim / mo F8 toi cong thuc da ghim ----
function wc3cg_PinToggle takes integer pid returns nothing
    local integer r = wc3cg_cur[pid]
    local integer k
    if r < 0 or r >= wc3cg_rN then
        return
    endif
    set k = wc3cg_PinFind(pid, r)
    if k >= 0 then
        call wc3cg_PinRemove(pid, k)
        call wc3cg_Msg(pid, "Đã bỏ ghim |cffffcc00" + wc3cg_Short(wc3cg_rName[r], 40) + "|r (" + I2S(wc3cg_pinN[pid]) + "/" + I2S(wc3cg_PIN_MAX) + ").")
    elseif wc3cg_pinN[pid] >= wc3cg_PIN_MAX then
        call wc3cg_Msg(pid, "|cffff7777Đã ghim tối đa 3 công thức! Hãy bỏ ghim bớt.|r")
    else
        set k = pid * wc3cg_PIN_MAX + wc3cg_pinN[pid]
        set wc3cg_pinR[k] = r
        set wc3cg_pinId[k] = wc3cg_rId[r]
        set wc3cg_pinN[pid] = wc3cg_pinN[pid] + 1
        call wc3cg_Msg(pid, "Đã ghim |cffffcc00" + wc3cg_Short(wc3cg_rName[r], 40) + "|r (" + I2S(wc3cg_pinN[pid]) + "/" + I2S(wc3cg_PIN_MAX) + ") - khung ghim hiện bên trái khi đóng F8.")
    endif
    call wc3cg_RenderDetail(pid)
    call wc3cg_PinRender(pid)
endfunction

function wc3cg_PinClear takes integer pid returns nothing
    set wc3cg_pinN[pid] = 0
    call wc3cg_Msg(pid, "Đã bỏ ghim tất cả công thức.")
    if wc3mm_cgOpen[pid] then
        call wc3cg_RenderDetail(pid)
    endif
    call wc3cg_PinRender(pid)
endfunction

function wc3cg_PinOpen takes integer pid, integer k returns nothing
    local integer r
    if k < 0 or k >= wc3cg_pinN[pid] then
        return
    endif
    set r = wc3cg_PinFix(pid, k)
    if r < 0 then
        call wc3cg_Msg(pid, "Công thức đã ghim không còn trong dữ liệu đã nạp.")
        return
    endif
    if not wc3mm_cgOpen[pid] then
        call wc3cg_Open(pid)
    endif
    call wc3cg_Select(pid, r, true)
endfunction

// ---- Tao item: may bam gui rawcode qua BlzSendSyncData -> moi may cung CreateItem (du lieu .pld chi co o may nay) ----
function wc3cg_MakeItem takes integer pid, integer raw returns nothing
    local boolean hasSel
    if raw == 0 then
        return
    endif
    set hasSel = wc3mm_SpawnPos(pid)
    call CreateItem(raw, wc3mm_sx, wc3mm_sy)
    call wc3cg_Msg(pid, "Đã tạo item |cffffcc00" + GetObjectName(raw) + "|r [" + wc3mm_Id2S(raw) + "]" + wc3mm_PosNote(hasSel))
endfunction

function wc3cg_OnSync takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string d = BlzGetTriggerSyncData()
    if pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    if d == "ping" then
        set wc3cg_syncOk[pid] = true
    elseif wc3cg_syncOk[pid] then
        call wc3cg_MakeItem(pid, S2I(d))
    endif
    set d = null
endfunction

function wc3cg_SyncPing takes nothing returns nothing
    call DestroyTimer(GetExpiredTimer())
    call BlzSendSyncData(wc3cg_SYNC, "ping")
endfunction

function wc3cg_RequestMake takes integer pid returns nothing
    local integer r = wc3cg_cur[pid]
    if GetLocalPlayer() != Player(pid) then
        return
    endif
    if r < 0 or r >= wc3cg_rN or wc3cg_rRaw[r] == 0 then
        return
    endif
    if wc3cg_syncOk[pid] then
        call BlzSendSyncData(wc3cg_SYNC, I2S(wc3cg_rRaw[r]))
    elseif bj_isSinglePlayer then
        call wc3cg_MakeItem(pid, wc3cg_rRaw[r])
    endif
endfunction

// ---------------------------------------------------------------------------
// Ma hanh dong: 1 dong | 10..12 loc | 13 xoa tim | 14 < | 15 > | 16 quay lai | 17 tao item | 18 nap lai
//               100..124 luoi icon | 200..205 nguyen lieu | 300..302 dung de che
//               v8.1: 19 Ghim/Bo ghim | 400..402 mo the ghim | 410..412 X bo ghim | 420 thu gon/mo rong
//               v8.2: 210..215 Tim (nguyen lieu F8) | (v8.7: bo 430..432 Tim tren the ghim)
function wc3cg_OnClick takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act
    local integer i
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set act = LoadInteger(wc3mm_ht, GetHandleId(f), 1)
    if GetLocalPlayer() == GetTriggerPlayer() then
        call BlzFrameSetEnable(f, false)
        call BlzFrameSetEnable(f, true)
    endif
    set f = null
    // cap nhat unit dang chon (dong bo, ngoai khoi GetLocalPlayer) de dem [Co x/y]
    call wc3mm_GetSel(pid)
    if act == 1 then
        call wc3cg_Close(pid)
    elseif act >= 10 and act <= 12 then
        set wc3cg_mode[pid] = act - 10
        set wc3cg_page[pid] = 0
        call wc3cg_RenderList(pid)
    elseif act == 13 then
        set wc3cg_needle[pid] = ""
        set wc3cg_page[pid] = 0
        if GetLocalPlayer() == Player(pid) then
            call BlzFrameSetText(wc3cg_search, "")
        endif
        call wc3cg_RenderList(pid)
    elseif act == 14 then
        set wc3cg_page[pid] = wc3cg_page[pid] - 1
        call wc3cg_RenderList(pid)
    elseif act == 15 then
        set wc3cg_page[pid] = wc3cg_page[pid] + 1
        call wc3cg_RenderList(pid)
    elseif act == 16 then
        call wc3cg_Back(pid)
    elseif act == 17 then
        call wc3cg_RequestMake(pid)
    elseif act == 18 then
        call wc3cg_Reload(pid)
    elseif act >= 100 and act < 125 then
        set i = wc3cg_page[pid] * 25 + act - 100
        if i < wc3cg_fN then
            call wc3cg_Select(pid, wc3cg_fRes[i], true)
        endif
    elseif act >= 200 and act < 206 then
        call wc3cg_Jump(pid, wc3cg_rowId[pid * 8 + act - 200])
    elseif act >= 300 and act < 303 then
        call wc3cg_Jump(pid, wc3cg_useId[pid * 4 + act - 300])
    elseif act == 19 then
        call wc3cg_PinToggle(pid)
    elseif act >= 400 and act < 400 + wc3cg_PIN_MAX then
        call wc3cg_PinOpen(pid, act - 400)
    elseif act >= 410 and act < 410 + wc3cg_PIN_MAX then
        call wc3cg_PinRemove(pid, act - 410)
        call wc3cg_PinRender(pid)
    elseif act == 420 then
        set wc3cg_pinMin[pid] = not wc3cg_pinMin[pid]
        call wc3cg_PinRender(pid)
    elseif act == 421 then
        call wc3cg_PinReset(pid)
    elseif act == 440 or act == 441 then
        // v8.5: thanh tieu de / nut '::' - keo that do wc3cg_PinMouse (DLL) lo; khong co DLL -> ghi chu 1 dong, khong ket che do keo
        if GetLocalPlayer() == Player(pid) and wc3cg_pinDll == 0 then
            call DisplayTimedTextToPlayer(GetLocalPlayer(), 0, 0, 8.0, "|cffe8c46a[Ghép đồ]|r Kéo-thả / co giãn khung ghim cần |cffffcc00wc3_inv18.dll v8.5|r đang chạy. Khung vẫn dùng bình thường; |cffffcc00-ghim reset|r: về mặc định.")
        endif
    elseif act >= 210 and act < 216 then
        // v8.2: dong F8 (dong bo - su kien bam da dong bo) roi lia camera / ping tren may nguoi bam (du lieu .pld cuc bo)
        call wc3cg_Close(pid)
        if GetLocalPlayer() == Player(pid) then
            call wc3cg_FindAndPan(pid, wc3cg_Find(1, wc3cg_rowId[pid * 8 + act - 210]))
        endif
    endif
endfunction

function wc3cg_OnHover takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local integer act
    local integer i
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set act = LoadInteger(wc3mm_ht, GetHandleId(f), 1)
    set f = null
    if act < 100 or act >= 125 or GetLocalPlayer() != Player(pid) then
        return
    endif
    if BlzGetTriggerFrameEvent() == FRAMEEVENT_MOUSE_ENTER then
        set i = wc3cg_page[pid] * 25 + act - 100
        if i < wc3cg_fN then
            set i = wc3cg_fRes[i]
            call BlzFrameSetText(wc3cg_hoverTxt, wc3cg_Short(wc3cg_rName[i], 40) + " |cffb8a27a[" + wc3cg_rId[i] + "]|r")
        endif
    else
        call BlzFrameSetText(wc3cg_hoverTxt, "")
    endif
endfunction

function wc3cg_OnEdit takes nothing returns nothing
    local framehandle f
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string txt
    if not wc3mm_uiReady then
        return
    endif
    set f = BlzGetTriggerFrame()
    set txt = BlzGetTriggerFrameText()
    if BlzGetTriggerFrameEvent() == FRAMEEVENT_EDITBOX_ENTER then
        call wc3mm_UtilUnfocus(pid, f)
    endif
    set f = null
    if txt == null then
        set txt = ""
    endif
    if txt != wc3cg_needle[pid] then
        set wc3cg_needle[pid] = txt
        set wc3cg_page[pid] = 0
        if wc3mm_cgOpen[pid] then
            call wc3cg_RenderList(pid)
        endif
    endif
    set txt = null
endfunction

function wc3cg_OnKey takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    if not wc3mm_uiReady then
        return
    endif
    if BlzGetTriggerPlayerIsKeyDown() then
        if not wc3cg_keyHeld[pid] then
            set wc3cg_keyHeld[pid] = true
            call wc3cg_Toggle(pid)
        endif
    else
        set wc3cg_keyHeld[pid] = false
    endif
endfunction

function wc3cg_OnChat takes nothing returns nothing
    local integer pid = GetPlayerId(GetTriggerPlayer())
    local string s = GetEventPlayerChatString()
    local string low = StringCase(s, false)
    local integer n = StringLength(s)
    local integer c = 0
    local string arg = ""
    if low == "-ghim reset" or low == "-pin reset" then
        call wc3cg_PinReset(pid)
        set s = null
        set low = null
        return
    endif
    if low == "-unpin" or low == "-boghim" then
        call wc3cg_PinClear(pid)
        set s = null
        set low = null
        return
    endif
    if SubString(low, 0, 5) == "-ghep" then
        set c = 5
    elseif SubString(low, 0, 6) == "-craft" then
        set c = 6
    else
        return
    endif
    if n > c and SubString(s, c, c + 1) != " " then
        return
    endif
    if n > c + 1 then
        set arg = SubString(s, c + 1, n)
    endif
    if arg == "" then
        call wc3cg_Toggle(pid)
    elseif StringCase(arg, false) == "nap" or StringCase(arg, false) == "reload" then
        call wc3cg_Reload(pid)
    else
        set wc3cg_needle[pid] = arg
        set wc3cg_page[pid] = 0
        if wc3mm_uiReady and GetLocalPlayer() == Player(pid) and wc3cg_search != null then
            call BlzFrameSetText(wc3cg_search, arg)
        endif
        if wc3mm_uiReady and wc3mm_cgOpen[pid] then
            call wc3cg_Render(pid)
        else
            call wc3cg_Open(pid)
        endif
    endif
    set s = null
    set low = null
    set arg = null
endfunction

// 0.5s: lam moi [Co x/y] theo do Hero dang cam khi F8 dang mo (chi tren may cua nguoi choi)
function wc3cg_Tick takes nothing returns nothing
    local integer pid = GetPlayerId(GetLocalPlayer())
    if not wc3mm_uiReady then
        return
    endif
    if pid >= 0 and pid < bj_MAX_PLAYERS and wc3mm_cgOpen[pid] and wc3cg_cur[pid] >= 0 then
        call wc3cg_RenderDetail(pid)
    endif
endfunction

// v8.1: 0.10s - chi lam viec khi nguoi choi tai cho co >= 1 cong thuc ghim (hoac khung dang hien):
// an / hien ngay khi F6 / F7 / F8 mo / dong, lam moi (x/y) moi 0.50s. Chi doi frame tren may cua nguoi choi.
function wc3cg_PinTick takes nothing returns nothing
    local integer pid = GetPlayerId(GetLocalPlayer())
    local boolean want
    if not wc3mm_uiReady then
        return
    endif
    if wc3cg_pinPanel == null or pid < 0 or pid >= bj_MAX_PLAYERS then
        return
    endif
    if wc3cg_pinN[pid] <= 0 and not wc3cg_pinShown then
        return
    endif
    set want = wc3cg_pinN[pid] > 0 and not wc3mm_cgOpen[pid] and not wc3mm_open[pid] and not wc3mm_bpOpen[pid]
    set wc3cg_pinTk = wc3cg_pinTk + 1
    if want != wc3cg_pinShown or (want and wc3cg_pinTk >= 5) then
        if GetLocalPlayer() == Player(pid) then
            set wc3cg_pinTk = 0
            call wc3cg_PinDraw(pid)
        endif
    endif
endfunction

// ---------------------------------------------------------------------------
function wc3cg_Place takes framehandle f, real x, real y, real w, real h returns nothing
    call BlzFrameSetPoint(f, FRAMEPOINT_TOPLEFT, wc3cg_par, FRAMEPOINT_TOPLEFT, x, y)
    call BlzFrameSetSize(f, w, h)
endfunction

function wc3cg_MkText takes string tpl, string txt, real x, real y, real w, real h returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, wc3cg_par, 0, 0)
    else
        set f = BlzCreateFrameByType("TEXT", "wc3cgText", wc3cg_par, "", 0)
        if tpl == "WC3MM_LabelCenter" then
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_CENTER)
        elseif tpl == "WC3MM_TooltipBody" then
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_TOP, TEXT_JUSTIFY_LEFT)
        else
            call BlzFrameSetTextAlignment(f, TEXT_JUSTIFY_MIDDLE, TEXT_JUSTIFY_LEFT)
        endif
    endif
    call wc3cg_Place(f, x, y, w, h)
    call BlzFrameSetEnable(f, false)
    call BlzFrameSetText(f, txt)
    return f
endfunction

function wc3cg_MkBtn takes string tpl, string txt, real x, real y, real w, real h, integer act returns framehandle
    local framehandle f
    if wc3mm_custom then
        set f = BlzCreateFrame(tpl, wc3cg_par, 0, 0)
    else
        set f = BlzCreateFrameByType("GLUETEXTBUTTON", "wc3cgBtn", wc3cg_par, "ScriptDialogButton", 0)
    endif
    call wc3cg_Place(f, x, y, w, h)
    call BlzFrameSetText(f, txt)
    call BlzTriggerRegisterFrameEvent(wc3cg_clickTrig, f, FRAMEEVENT_CONTROL_CLICK)
    call SaveInteger(wc3mm_ht, GetHandleId(f), 1, act)
    return f
endfunction

// v8.5: vung bam vo hinh (BUTTON khong texture) - thanh tieu de khung ghim: an click xuong ban do, nhan su kien de bao khi thieu DLL
function wc3cg_MkHit takes real x, real y, real w, real h, integer act returns framehandle
    local framehandle f = BlzCreateFrameByType("BUTTON", "wc3cgPinHit", wc3cg_par, "", 0)
    call wc3cg_Place(f, x, y, w, h)
    call BlzTriggerRegisterFrameEvent(wc3cg_clickTrig, f, FRAMEEVENT_CONTROL_CLICK)
    call SaveInteger(wc3mm_ht, GetHandleId(f), 1, act)
    return f
endfunction

function wc3cg_MkIcon takes real x, real y, real s returns framehandle
    local framehandle f = BlzCreateFrameByType("BACKDROP", "wc3cgIcon", wc3cg_par, "", 0)
    call wc3cg_Place(f, x, y, s, s)
    call BlzFrameSetEnable(f, false)
    call BlzFrameSetTexture(f, wc3cg_ICON, 0, true)
    return f
endfunction

function wc3cg_MkSlot takes integer k, real x, real y returns nothing
    local framehandle b
    local framehandle bg
    local integer ctx = 3000 + k
    if wc3mm_custom then
        set bg = BlzCreateFrame("WC3MM_SlotBackdrop", wc3cg_panel, 0, ctx)
        call wc3cg_Place(bg, x, y, 0.042, 0.042)
        call BlzFrameSetEnable(bg, false)
        set b = BlzCreateFrame("WC3MM_IconSlot", wc3cg_panel, 0, ctx)
        set wc3cg_gIcon[k] = BlzGetFrameByName("WC3MM_IconSlotIcon", ctx)
        set wc3cg_gIconP[k] = BlzGetFrameByName("WC3MM_IconSlotIconPushed", ctx)
        call wc3cg_Place(b, x + 0.003, y - 0.003, 0.036, 0.036)
    else
        set b = BlzCreateFrame("ScoreScreenBottomButtonTemplate", wc3cg_panel, 0, ctx)
        set wc3cg_gIcon[k] = BlzGetFrameByName("ScoreScreenButtonBackdrop", ctx)
        set wc3cg_gIconP[k] = null
        call wc3cg_Place(b, x + 0.002, y - 0.002, 0.038, 0.038)
    endif
    set wc3cg_gBtn[k] = b
    call BlzTriggerRegisterFrameEvent(wc3cg_clickTrig, b, FRAMEEVENT_CONTROL_CLICK)
    call BlzTriggerRegisterFrameEvent(wc3cg_hoverTrig, b, FRAMEEVENT_MOUSE_ENTER)
    call BlzTriggerRegisterFrameEvent(wc3cg_hoverTrig, b, FRAMEEVENT_MOUSE_LEAVE)
    call SaveInteger(wc3mm_ht, GetHandleId(b), 1, 100 + k)
    set b = null
    set bg = null
endfunction

// Cua so 0.62 x 0.44 (x = 0.09..0.71, y = 0.14..0.58). Tao 1 lan, ~100 frame, khong tao them khi bam / lat trang.
function wc3cg_BuildUI takes nothing returns nothing
    local framehandle g = BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0)
    local framehandle h
    local integer k = 0
    local real y
    if wc3mm_uiCraftTimer != null then
        call DestroyTimer(wc3mm_uiCraftTimer)
        set wc3mm_uiCraftTimer = null
    endif
    if wc3cg_panel != null then
        set g = null
        return
    endif
    if not wc3mm_custom then
        set wc3mm_custom = BlzLoadTOCFile("UI\\wc3mm.toc")
    endif
    if wc3mm_ht == null then
        set wc3mm_ht = InitHashtable()
    endif
    set wc3cg_clickTrig = CreateTrigger()
    set wc3cg_editTrig = CreateTrigger()
    set wc3cg_hoverTrig = CreateTrigger()
    call TriggerAddAction(wc3cg_clickTrig, function wc3cg_OnClick)
    call TriggerAddAction(wc3cg_editTrig, function wc3cg_OnEdit)
    call TriggerAddAction(wc3cg_hoverTrig, function wc3cg_OnHover)
    if wc3mm_custom then
        set wc3cg_panel = BlzCreateFrame("WC3MM_Panel", g, 0, 0)
    else
        set wc3cg_panel = BlzCreateFrameByType("BACKDROP", "wc3cgPanel", g, "EscMenuBackdrop", 0)
    endif
    call BlzFrameSetAbsPoint(wc3cg_panel, FRAMEPOINT_TOPLEFT, 0.09, 0.58)
    call BlzFrameSetSize(wc3cg_panel, 0.62, 0.44)
    set wc3mm_cgPanel = wc3cg_panel
    set wc3cg_par = wc3cg_panel
    // ---- Thanh tieu de ----
    if wc3mm_custom then
        set h = BlzCreateFrame("WC3MM_Header", wc3cg_panel, 0, 0)
        call wc3cg_Place(h, 0.014, -0.014, 0.592, 0.032)
        call BlzFrameSetEnable(h, false)
    endif
    set wc3cg_title = wc3cg_MkText("WC3MM_Title", "Sổ Tay Ghép Đồ |cffb8a27a(F8)|r", 0.026, -0.019, 0.17, 0.022)
    set wc3cg_sub = wc3cg_MkText("WC3MM_Label", "", 0.196, -0.019, 0.364, 0.022)
    call wc3cg_MkBtn("WC3MM_CloseButton", "X", 0.566, -0.016, 0.03, 0.028, 1)
    // ---- Cot trai: tim kiem + loc + luoi 5x5 + trang ----
    call wc3cg_MkText("WC3MM_Label", "Tìm:", 0.026, -0.056, 0.032, 0.026)
    if wc3mm_custom then
        set wc3cg_search = BlzCreateFrame("WC3MM_EditBox", wc3cg_panel, 0, 0)
    else
        set wc3cg_search = BlzCreateFrameByType("EDITBOX", "wc3cgEdit", wc3cg_panel, "EscMenuEditBoxTemplate", 0)
    endif
    call wc3cg_Place(wc3cg_search, 0.058, -0.054, 0.212, 0.028)
    call BlzTriggerRegisterFrameEvent(wc3cg_editTrig, wc3cg_search, FRAMEEVENT_EDITBOX_TEXT_CHANGED)
    call BlzTriggerRegisterFrameEvent(wc3cg_editTrig, wc3cg_search, FRAMEEVENT_EDITBOX_ENTER)
    call wc3cg_MkBtn("WC3MM_ActionButton", "X", 0.274, -0.054, 0.032, 0.028, 13)
    set wc3cg_fBtn[0] = wc3cg_MkBtn("WC3MM_ActionButton", "Tất cả", 0.026, -0.088, 0.090, 0.026, 10)
    set wc3cg_fBtn[1] = wc3cg_MkBtn("WC3MM_ActionButton", "Thành phẩm", 0.121, -0.088, 0.090, 0.026, 11)
    set wc3cg_fBtn[2] = wc3cg_MkBtn("WC3MM_ActionButton", "Trung gian", 0.216, -0.088, 0.090, 0.026, 12)
    if wc3mm_custom then
        set wc3cg_fOn[0] = wc3cg_MkBtn("WC3MM_TabButtonActive", "Tất cả", 0.026, -0.088, 0.090, 0.026, 10)
        set wc3cg_fOn[1] = wc3cg_MkBtn("WC3MM_TabButtonActive", "Thành phẩm", 0.121, -0.088, 0.090, 0.026, 11)
        set wc3cg_fOn[2] = wc3cg_MkBtn("WC3MM_TabButtonActive", "Trung gian", 0.216, -0.088, 0.090, 0.026, 12)
    else
        set wc3cg_fOn[0] = wc3cg_MkBtn("", "> Tất cả <", 0.026, -0.088, 0.090, 0.026, 10)
        set wc3cg_fOn[1] = wc3cg_MkBtn("", "> Thành phẩm <", 0.121, -0.088, 0.090, 0.026, 11)
        set wc3cg_fOn[2] = wc3cg_MkBtn("", "> Trung gian <", 0.216, -0.088, 0.090, 0.026, 12)
    endif
    // layout-loop k 0 25
    loop
        exitwhen k >= 25
        call wc3cg_MkSlot(k, 0.045 + ModuloInteger(k, 5) * 0.050, -0.122 - (k / 5) * 0.048)
        set k = k + 1
    endloop
    // layout-end
    set wc3cg_hoverTxt = wc3cg_MkText("WC3MM_LabelCenter", "", 0.026, -0.360, 0.28, 0.020)
    call wc3cg_MkBtn("WC3MM_ActionButton", "<", 0.026, -0.384, 0.05, 0.026, 14)
    set wc3cg_pageTxt = wc3cg_MkText("WC3MM_LabelCenter", "", 0.080, -0.385, 0.172, 0.024)
    call wc3cg_MkBtn("WC3MM_ActionButton", ">", 0.256, -0.384, 0.05, 0.026, 15)
    set wc3cg_statusTxt = wc3cg_MkText("WC3MM_Label", "", 0.026, -0.412, 0.28, 0.018)
    // ---- Cot phai: chi tiet cong thuc ----
    set wc3cg_selIcon = wc3cg_MkIcon(0.318, -0.054, 0.036)
    set wc3cg_selName = wc3cg_MkText("WC3MM_TooltipTitle", "", 0.360, -0.052, 0.234, 0.020)
    set wc3cg_selInfo = wc3cg_MkText("WC3MM_Label", "", 0.360, -0.072, 0.234, 0.018)
    set wc3cg_backBtn = wc3cg_MkBtn("WC3MM_ActionButton", "< Quay lại", 0.316, -0.096, 0.070, 0.024, 16)
    set wc3cg_makeBtn = wc3cg_MkBtn("WC3MM_ActionButton", "Tạo item", 0.390, -0.096, 0.066, 0.024, 17)
    set wc3cg_pinBtn = wc3cg_MkBtn("WC3MM_ActionButton", "Ghim (0/3)", 0.460, -0.096, 0.070, 0.024, 19)
    call BlzFrameSetVisible(wc3cg_pinBtn, false)
    call wc3cg_MkBtn("WC3MM_ActionButton", "Nạp lại", 0.534, -0.096, 0.060, 0.024, 18)
    call wc3cg_MkText("WC3MM_Label", "|cffe8c46aNguyên liệu trực tiếp|r |cffb8a27a(bấm » để xem công thức con)|r", 0.316, -0.124, 0.278, 0.018)
    set k = 0
    // layout-loop k 0 6
    loop
        exitwhen k >= 6
        set y = -0.142 - k * 0.026
        set wc3cg_ingBtn[k] = wc3cg_MkBtn("WC3MM_ActionButton", "", 0.316, y, 0.236, 0.024, 200 + k)
        set wc3cg_ingIcon[k] = wc3cg_MkIcon(0.320, y - 0.0025, 0.019)
        set wc3cg_ingTxt[k] = wc3cg_MkText("WC3MM_Label", "", 0.343, y, 0.207, 0.024)
        set wc3cg_ingFind[k] = wc3cg_MkBtn("WC3MM_ActionButton", "Tìm", 0.556, y, 0.038, 0.024, 210 + k)
        call BlzFrameSetVisible(wc3cg_ingFind[k], false)
        set k = k + 1
    endloop
    // layout-end
    set wc3cg_infoTxt = wc3cg_MkText("WC3MM_TooltipBody", "", 0.318, -0.300, 0.274, 0.070)
    call wc3cg_MkText("WC3MM_Label", "|cffe8c46aDùng để chế:|r", 0.316, -0.374, 0.278, 0.016)
    set k = 0
    // layout-loop k 0 3
    loop
        exitwhen k >= 3
        set wc3cg_useBtn[k] = wc3cg_MkBtn("WC3MM_ActionButton", "", 0.316 + k * 0.094, -0.392, 0.090, 0.024, 300 + k)
        call BlzFrameSetVisible(wc3cg_useBtn[k], false)
        set k = k + 1
    endloop
    // layout-end
    call BlzFrameSetVisible(wc3cg_panel, false)
    // ---- v8.1 HUD ghim cong thuc: ben trai man hinh, duoi icon Hero, tren minimap ----
    // layout-hud x 0.005..0.186 (v8.7: bo cot 'Tim', chi con 'X'), y 0.460 xuong toi da 0.213 (3 the); an khi F6 / F7 / F8 mo
    // v8.7: cha = Leaderboard rieng vo hinh (ra ngoai 4:3, keo toi sat 2 mep man hinh rong); loi -> GAME_UI (4:3)
    if wc3cg_pinLb != null then
        call DestroyLeaderboard(wc3cg_pinLb)
        set wc3cg_pinLb = null
    endif
    set wc3cg_pinLbF = wc3cg_PinRootMake(g)
    if wc3mm_custom then
        set wc3cg_pinPanel = BlzCreateFrame("WC3MM_TooltipPanel", wc3cg_pinLbF, 0, 0)
    else
        set wc3cg_pinPanel = BlzCreateFrameByType("BACKDROP", "wc3cgPinPanel", wc3cg_pinLbF, "", 0)
        call BlzFrameSetTexture(wc3cg_pinPanel, "UI\\Widgets\\ToolTips\\Human\\human-tooltip-background.blp", 0, true)
        call BlzFrameSetAlpha(wc3cg_pinPanel, 210)
    endif
    call BlzFrameSetAbsPoint(wc3cg_pinPanel, FRAMEPOINT_TOPLEFT, wc3cg_PIN_X, wc3cg_PIN_Y)
    call BlzFrameSetSize(wc3cg_pinPanel, wc3cg_PIN_W, 0.247)
    set wc3cg_par = wc3cg_pinPanel
    // v8.5: thanh tieu de = vung keo (#440, vo hinh); 'R' ve mac dinh (#421); '-' thu gon (#420); '::' co gian (#441, sau vong the)
    set wc3cg_pinHit = wc3cg_MkHit(0.004, -0.004, 0.133, 0.020, 440)
    set wc3cg_pinHead = wc3cg_MkText("WC3MM_Label", "", 0.005, -0.005, 0.132, 0.018)
    set wc3cg_pinRst = wc3cg_MkBtn("WC3MM_ActionButton", "R", 0.140, -0.005, 0.017, 0.018, 421)
    set wc3cg_pinTog = wc3cg_MkBtn("WC3MM_ActionButton", "-", 0.159, -0.005, 0.017, 0.018, 420)
    set k = 0
    // layout-loop k 0 3
    loop
        exitwhen k >= wc3cg_PIN_MAX
        set y = -0.026 - k * 0.073
        set wc3cg_pcBtn[k] = wc3cg_MkBtn("WC3MM_ActionButton", "", 0.005, y, 0.151, 0.070, 400 + k)
        set wc3cg_pcIcon[k] = wc3cg_MkIcon(0.008, y - 0.0025, 0.015)
        set wc3cg_pcTitle[k] = wc3cg_MkText("WC3MM_TooltipTitle", "", 0.026, y - 0.001, 0.128, 0.017)
        set wc3cg_pcBody[k] = wc3cg_MkText("WC3MM_TooltipBody", "", 0.008, y - 0.019, 0.146, 0.049)
        set wc3cg_pcX[k] = wc3cg_MkBtn("WC3MM_ActionButton", "X", 0.159, y, 0.017, 0.018, 410 + k)
        set k = k + 1
    endloop
    // layout-end
    set wc3cg_pinGrip = wc3cg_MkBtn("WC3MM_ActionButton", "::", 0.159, -0.225, 0.017, 0.017, 441)
    call BlzFrameSetVisible(wc3cg_pinPanel, false)
    set wc3cg_par = wc3cg_panel
    set g = null
    set h = null
endfunction

function wc3cg_Init takes nothing returns nothing
    local trigger k = CreateTrigger()
    local trigger c = CreateTrigger()
    local trigger sy = CreateTrigger()
    local integer i = 0
    set wc3mm_cgReady = true
    set wc3cg_ht = InitHashtable()
    call ExecuteFunc("wc3cg_FoldInit")
    // v8.2: group + rect cho nut Tim tao san o day (khong tao handle trong khoi GetLocalPlayer)
    set wc3cg_locG = CreateGroup()
    set wc3cg_locWorld = GetWorldBounds()
    loop
        exitwhen i >= bj_MAX_PLAYERS
        call BlzTriggerRegisterPlayerKeyEvent(k, Player(i), OSKEY_F8, 0, true)
        call BlzTriggerRegisterPlayerKeyEvent(k, Player(i), OSKEY_F8, 0, false)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-ghep", false)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-craft", false)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-unpin", true)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-boghim", true)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-ghim reset", true)
        call TriggerRegisterPlayerChatEvent(c, Player(i), "-pin reset", true)
        call BlzTriggerRegisterPlayerSyncEvent(sy, Player(i), wc3cg_SYNC, false)
        set wc3cg_cur[i] = -1
        set wc3cg_mode[i] = 0
        set wc3cg_needle[i] = ""
        set wc3cg_infoId[i] = ""
        set wc3cg_locLast[i] = -1
        set wc3cg_status[i] = "F8 / -ghep: bật/tắt · -ghep <từ khóa>: tìm"
        set i = i + 1
    endloop
    call TriggerAddAction(k, function wc3cg_OnKey)
    call TriggerAddAction(c, function wc3cg_OnChat)
    call TriggerAddAction(sy, function wc3cg_OnSync)
    // UI sau wc3mm_BuildUI (0.0s, nap TOC) va wc3mm_InvBuildUI (0.05s)
    call TimerStart(CreateTimer(), 0.50, true, function wc3cg_Tick)
    call TimerStart(CreateTimer(), 0.10, true, function wc3cg_PinTick)
    call TimerStart(CreateTimer(), 0.025, true, function wc3cg_PinMouse)
    set wc3mm_uiCraftTimer = CreateTimer()
    call TimerStart(wc3mm_uiCraftTimer, 0.10, false, function wc3cg_BuildUI)
    call TimerStart(CreateTimer(), 0.60, false, function wc3cg_SyncPing)
    // tu nap cong thuc sau ~1s de lan dau bam F8 da co san du lieu
    call TimerStart(CreateTimer(), 1.00, false, function wc3cg_AutoLoad)
    call ExecuteFunc("wc3hi_Init")   // v8.53 hidden-item finder
    set k = null
    set c = null
    set sy = null
endfunction

function wc3sl_ResetCG takes nothing returns nothing
    local integer i
    if wc3mm_uiCraftTimer != null then
        call DestroyTimer(wc3mm_uiCraftTimer)
        set wc3mm_uiCraftTimer = null
    endif
    if wc3cg_clickTrig != null then
        call DestroyTrigger(wc3cg_clickTrig)
        set wc3cg_clickTrig = null
    endif
    if wc3cg_editTrig != null then
        call DestroyTrigger(wc3cg_editTrig)
        set wc3cg_editTrig = null
    endif
    if wc3cg_hoverTrig != null then
        call DestroyTrigger(wc3cg_hoverTrig)
        set wc3cg_hoverTrig = null
    endif
    set wc3cg_panel = null
    set wc3cg_title = null
    set wc3cg_sub = null
    set wc3cg_search = null
    set wc3cg_pageTxt = null
    set wc3cg_hoverTxt = null
    set wc3cg_statusTxt = null
    set wc3cg_selIcon = null
    set wc3cg_selName = null
    set wc3cg_selInfo = null
    set wc3cg_backBtn = null
    set wc3cg_makeBtn = null
    set wc3cg_infoTxt = null
    set wc3cg_par = null
    set wc3cg_pinBtn = null
    set wc3cg_pinPanel = null
    set wc3cg_pinHead = null
    set wc3cg_pinTog = null
    set wc3cg_pinHit = null
    set wc3cg_pinRst = null
    set wc3cg_pinGrip = null
    set wc3cg_pinLbF = null
    set i = 0
    loop
        exitwhen i >= 3
        set wc3cg_fBtn[i] = null
        set wc3cg_fOn[i] = null
        set wc3cg_useBtn[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= 25
        set wc3cg_gBtn[i] = null
        set wc3cg_gIcon[i] = null
        set wc3cg_gIconP[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= 6
        set wc3cg_ingBtn[i] = null
        set wc3cg_ingIcon[i] = null
        set wc3cg_ingTxt[i] = null
        set wc3cg_ingFind[i] = null
        set i = i + 1
    endloop
    set i = 0
    loop
        exitwhen i >= wc3cg_PIN_MAX
        set wc3cg_pcBtn[i] = null
        set wc3cg_pcIcon[i] = null
        set wc3cg_pcTitle[i] = null
        set wc3cg_pcBody[i] = null
        set wc3cg_pcX[i] = null
        set i = i + 1
    endloop
    set wc3cg_pinShown = false
    set wc3cg_pinWide = false
    set wc3cg_pinDrag = 0
    set wc3cg_pinPrevL = false
    set wc3cg_pinTk = 0
    set wc3cg_pinVis = 0
    set wc3cg_pinRt = 0
    set i = 0
    loop
        exitwhen i >= bj_MAX_PLAYERS
        set wc3cg_keyHeld[i] = false
        set i = i + 1
    endloop
endfunction
