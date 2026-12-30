    // ===== wc3qol v8.14 (v8.13 + native Project_ts: so mau hien tai tren thanh mau goc, cooldown doc CAbility, click native): so cooldown tren 12 o ky nang + so mau tren dau unit (TextTag, toi da 35) + cau noi phim tat / QuickCast (wc3_inv18.dll) =====
    //   Moi frame / TextTag chi doi theo du lieu cua GetLocalPlayer() (khong lech khi choi mang). O ky nang -> skill = wc3ac_FindAbilForSlot (tinh dong bo 0.10s).
    constant real wc3qol_CD_TICK = 0.10
    constant real wc3qol_CD_FONT = 0.017
    constant real wc3qol_HP_PICK = 0.20
    constant real wc3qol_HP_POS = 0.05
    constant integer wc3qol_HP_MAX = 35
    constant real wc3qol_HP_RADIUS = 1400.0
    constant real wc3qol_HP_SIZE = 0.019
    constant real wc3qol_HP_CHARW = 4.0
    constant integer wc3qol_CAND_MAX = 120
    framehandle array wc3qol_CdTxt
    boolean wc3qol_cdBuilt = false
    integer array wc3qol_SlotAbil
    unit array wc3qol_SlotUnit
    texttag array wc3qol_Tag
    unit array wc3qol_TagU
    integer array wc3qol_TagKind
    integer array wc3qol_TagHp
    integer array wc3qol_TagMax
    string array wc3qol_TagS
    integer wc3qol_TagN = 0
    integer wc3qol_TagUsed = 0
    real wc3qol_hpZ = 100.0
    group wc3qol_G = null
    group wc3qol_Used = null
    unit array wc3qol_CandU
    real array wc3qol_CandD
    integer array wc3qol_CandK
    integer wc3qol_CandN = 0
    unit array wc3qol_BossU
    integer wc3qol_BossN = 0
    // cau noi DLL (chi may cuc bo): 7798 trang thai, 77950/1 phim tat, 77960/1 QuickCast, 7797 nap lai INI, 77980/1 cua so modal, 7799 dong chat, 780000 + mask skill khong muc tieu
    boolean wc3qol_dll = false
    integer wc3qol_probeT = 0
    integer wc3qol_modalSent = -1
    integer wc3qol_maskSent = -1
    // v8.14 native (DLL 7801 -> 1000 + mask: bit0 so mau native, bit1 cooldown native, bit2 click native); wc3mm_nativeMask = ban sao cho F7 (-1 = chua co DLL v8.14)
    integer wc3qol_nativeMask = 0
    boolean wc3qol_natCleared = false
    boolean wc3qol_natHpOn = false
    boolean wc3qol_natCdOn = false
    // v8.39: mau so mau native theo chu (cuc bo): moi nhip 0.03 s gui DLL 1 o nguoi choi (unit bat ky + mau GetPlayerColor + co phai minh)
    integer wc3qol_hcIdx = 0
    group wc3qol_hcG = CreateGroup()
    // v8.26: giu (an) so mau / so cooldown JASS du phong trong luc cho DLL luc vao tran va sau khi tai save (toi da 20 x 0.25 s = 5 s)
    constant integer wc3qol_FB_HOLD_TICKS = 20
    boolean wc3qol_fbHold = false
    integer wc3qol_fbTicks = 0
    timer wc3qol_fbTimer = null
    // v8.29 wc3qol_hk*: trinh sua phim tat F5 / -phim - 8 chuc nang, phim luu cuc bo CustomMapData\wc3mm_hotkeys.pld,
    //   wc3_inv18.dll bat phim (khong chay khi dang chat / F7 / F8 / F5 mo / dang cho phim), chuc nang chay qua BlzSendSyncData (moi may)
    //   ma phim = vk + 256 x mods (1 ALT, 2 CTRL, 4 SHIFT), 0 = chua gan; chi so lp * 8 + chuc nang (chi may cua nguoi choi dung)
    constant integer wc3qol_HK_N = 8
    constant string wc3qol_HKSYNC = "wc3qolhk"
    constant string wc3qol_HK_FILE = "wc3mm_hotkeys.pld"
    integer array wc3qol_hkKey
    boolean array wc3qol_hkOpen
    integer array wc3qol_hkCap
    boolean array wc3qol_hkF5Held
    timer wc3qol_hkClock = null
    real array wc3qol_hkTogT
    boolean wc3qol_hkSent = false
    integer wc3qol_hkTmodalSent = -1
    string array wc3qol_hkName
    string wc3qol_hkStatus = ""
    framehandle wc3qol_hkPanel = null
    framehandle array wc3qol_hkKeyBtn
    framehandle wc3qol_hkStatusTxt = null
    framehandle wc3qol_hkDllTxt = null
    trigger wc3qol_hkClickTrig = null
    timer wc3qol_hkBuildTimer = null
    // v8.41: 9 dong phim tat F5 (them "Cat unit vao Kho"); chi so lp * 9 + dong. Dong 8 -> chuc nang DLL 9 (8 = F5 mo / dong trang).
    constant integer wc3qol_HK_ROWS = 9
    // ===== end wc3qol =====
