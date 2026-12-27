    // ===== wc3cg So Tay Ghep Do (F8 / -ghep, doc CustomMapData\wc3mm_craft.pld bang Preloader) =====
    hashtable wc3cg_ht = null
    boolean wc3cg_loading = false
    boolean wc3cg_loaded = false
    integer wc3cg_loadN = 0
    string wc3cg_map = ""
    integer wc3cg_declared = 0
    integer wc3cg_lastR = -1
    // wc3cg_car (v8.3): ability 'cho' ban ghi .pld (tooltip level 0). 'Agyv' truoc; map toi uu SLK (xoa ability khong dung,
    // wc3cg_car: vd The Sacrifice RPG) -> tool xuat .pld bang ability du phong dau tien con trong Units/AbilityData.slk cua map.
    // wc3cg_car v8.4: chi ability CO Tip that (Aloc/Avul/Aatk/Amov/AInv khong co Tip -> BlzSetAbilityTooltip vo tac dung);
    // o [wc3cg_CAR_N] = ability rieng cua map do dong dau .pld bao (SetPlayerName(Player(27), "wc3cg#XXXX") + wc3cg_CarHdr)
    constant integer wc3cg_CAR_N = 16
    integer array wc3cg_car
    string array wc3cg_carName
    integer wc3cg_takeN = 0
    string wc3cg_pnOld = null
    boolean array wc3cg_carOk
    string array wc3cg_carOld
    integer wc3cg_carHit = -1
    constant integer wc3cg_MAXN = 8000
    constant integer wc3cg_HIST = 16
    constant string wc3cg_SYNC = "wc3cg"
    constant string wc3cg_FILE = "wc3mm_craft.pld"
    constant string wc3cg_ICON = "ReplaceableTextures\\CommandButtons\\BTNTome.blp"
    string array wc3cg_fld
    integer wc3cg_fldN = 0
    integer wc3cg_iN = 0
    string array wc3cg_iId
    string array wc3cg_iName
    string array wc3cg_iSrc
    integer array wc3cg_iRaw
    integer wc3cg_rN = 0
    string array wc3cg_rId
    string array wc3cg_rName
    string array wc3cg_rTier
    string array wc3cg_rIng
    string array wc3cg_rCond
    string array wc3cg_rUsed
    string array wc3cg_rBase
    string array wc3cg_rKey
    integer array wc3cg_rRaw
    integer array wc3cg_rAlt
    integer wc3cg_fN = 0
    integer array wc3cg_fRes
    string wc3cg_fKey = "#"
    integer wc3cg_fPos = 0
    integer wc3cg_fMode = 0
    string wc3cg_fNeedle = ""
    integer array wc3cg_mode
    integer array wc3cg_page
    string array wc3cg_needle
    integer array wc3cg_cur
    integer array wc3cg_histN
    integer array wc3cg_hist
    string array wc3cg_infoId
    boolean array wc3cg_keyHeld
    boolean array wc3cg_syncOk
    string array wc3cg_rowId
    string array wc3cg_useId
    string array wc3cg_status
    framehandle wc3cg_panel = null
    framehandle wc3cg_title = null
    framehandle wc3cg_sub = null
    framehandle wc3cg_search = null
    framehandle wc3cg_pageTxt = null
    framehandle wc3cg_hoverTxt = null
    framehandle wc3cg_statusTxt = null
    framehandle wc3cg_selIcon = null
    framehandle wc3cg_selName = null
    framehandle wc3cg_selInfo = null
    framehandle wc3cg_backBtn = null
    framehandle wc3cg_makeBtn = null
    framehandle wc3cg_infoTxt = null
    framehandle array wc3cg_fBtn
    framehandle array wc3cg_fOn
    framehandle array wc3cg_gBtn
    framehandle array wc3cg_gIcon
    framehandle array wc3cg_gIconP
    framehandle array wc3cg_ingBtn
    framehandle array wc3cg_ingIcon
    framehandle array wc3cg_ingTxt
    framehandle array wc3cg_useBtn
    trigger wc3cg_clickTrig = null
    trigger wc3cg_editTrig = null
    trigger wc3cg_hoverTrig = null
    // wc3cg_pin* (v8.1): ghim cong thuc (HUD ben trai man hinh, duoi icon Hero) - du lieu cuc bo moi may, chi de hien thi
    constant integer wc3cg_PIN_MAX = 3
    constant real wc3cg_PIN_X = 0.005
    constant real wc3cg_PIN_Y = 0.460
    constant real wc3cg_PIN_W = 0.181
    framehandle wc3cg_par = null
    integer array wc3cg_pinN
    integer array wc3cg_pinR
    string array wc3cg_pinId
    boolean array wc3cg_pinMin
    boolean wc3cg_pinShown = false
    integer wc3cg_pinTk = 0
    framehandle wc3cg_pinBtn = null
    framehandle wc3cg_pinPanel = null
    framehandle wc3cg_pinHead = null
    framehandle wc3cg_pinTog = null
    // wc3cg_pin* (v8.5): keo-tha / co gian khung ghim bang chuot qua wc3_inv18.dll v8.5
    // wc3cg_pin* v8.5: UnitDropItemSlot(null, null, 7790..7792) -> UnitInventorySize(null), chi doc Win32, khong ghi file.
    // wc3cg_pin* v8.5: vi tri / kich thuoc / trang thai keo la gia tri CUC BO tung may, chi dung cho frame (khong anh huong dong bo).
    constant real wc3cg_PIN_P = 0.073
    constant real wc3cg_PIN_WMIN = 0.160
    constant real wc3cg_PIN_WMAX = 0.360
    constant real wc3cg_PIN_PMIN = 0.062
    constant real wc3cg_PIN_PMAX = 0.122
    real wc3cg_pinX = 0.005
    real wc3cg_pinY = 0.460
    real wc3cg_pinW = 0.181
    real wc3cg_pinP = 0.073
    real wc3cg_pinXL = 0.002
    real wc3cg_pinXR = 0.798
    real wc3cg_pinAX = 0.0
    real wc3cg_pinAY = 0.0
    real wc3cg_pinW0 = 0.181
    real wc3cg_pinP0 = 0.073
    real wc3cg_curX = 0.0
    real wc3cg_curY = 0.0
    integer wc3cg_curL = 0
    integer wc3cg_pinVis = 0
    integer wc3cg_pinDrag = 0
    integer wc3cg_pinDll = 0
    integer wc3cg_pinPing = 0
    integer wc3cg_pinRt = 0
    boolean wc3cg_pinPrevL = false
    framehandle wc3cg_pinHit = null
    framehandle wc3cg_pinRst = null
    framehandle wc3cg_pinGrip = null
    framehandle array wc3cg_pcBtn
    framehandle array wc3cg_pcIcon
    framehandle array wc3cg_pcTitle
    framehandle array wc3cg_pcBody
    framehandle array wc3cg_pcX
    // wc3cg_loc* (v8.2): nut 'Tim' (F8; v8.7 da bo tren the ghim) -> tim Shop / quai-Boss roi nguyen lieu, lia camera + ping minimap.
    // wc3cg_iUids (truong 5 cua I|) doc tu .pld cuc bo => quet / lia camera CHI chay trong khoi GetLocalPlayer() (group / rect tao san luc Init).
    string array wc3cg_iUids
    integer array wc3cg_locCycle
    integer array wc3cg_locLast
    group wc3cg_locG = null
    rect wc3cg_locWorld = null
    constant integer wc3cg_LOC_MAX = 16
    unit array wc3cg_locU
    real array wc3cg_locD
    integer array wc3cg_locK
    integer array wc3cg_locT
    integer array wc3cg_locTK
    framehandle array wc3cg_ingFind
    // wc3cg_pin* (v8.7): khung ghim ra ngoai 4:3. WC3 1.31.1 chua co "ConsoleUIBackdrop" (1.32+); frame con cua GAME_UI bi cat trong 4:3.
    // wc3cg_pin* v8.7: cach TasFullScreenFrame (Tasyen) cho 1.31.1: cha = frame "Leaderboard" (lop tren SimpleFrame, khong bi cat 4:3).
    // wc3cg_pin* v8.7: dung 1 Leaderboard RIENG cua tool (khong gan vao Multiboard / Leaderboard cua map -> map an / xoa bang cua no khong anh huong khung ghim).
    leaderboard wc3cg_pinLb = null
    framehandle wc3cg_pinLbF = null
    boolean wc3cg_pinWide = false
    // ===== end wc3cg =====
