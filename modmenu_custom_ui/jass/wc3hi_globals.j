    // ===== wc3hi: Bang Tim Do An (Hidden Item Finder, F11 / -timdo) - v8.54 UI =====
    // DLL doc war3map.j tu file .w3x (MPQ) luc vao tran, parse bang roi do, tra qua cau 7826000+.
    constant integer wc3hi_MAXN = 8000
    constant integer wc3hi_ROWS = 10
    constant integer wc3hi_NB = 1024
    constant integer wc3hi_LOADCHUNK = 160
    // Bo cuc (don vi frame 0.8 x 0.6). Panel neo diem TOP, chieu cao co gian theo so dong dang hien.
    constant real wc3hi_W = 0.46
    constant real wc3hi_PAD = 0.022
    constant real wc3hi_INSET = 0.013
    constant real wc3hi_LISTTOP = 0.074
    constant real wc3hi_RH = 0.028
    constant real wc3hi_FOOT = 0.086
    constant integer wc3hi_MINROWS = 3
    constant real wc3hi_TOPY = 0.560
    integer wc3hi_n = 0
    integer wc3hi_status = 0
    integer wc3hi_loadIdx = 0
    integer wc3hi_retry = 0
    boolean wc3hi_loading = false
    boolean wc3hi_loaded = false
    integer array wc3hi_srcKind
    integer array wc3hi_srcRaw
    integer array wc3hi_itemRaw
    real array wc3hi_x
    real array wc3hi_y
    integer array wc3hi_chance
    integer array wc3hi_order
    integer array wc3hi_bucket
    real array wc3hi_dist
    integer array wc3hi_cnt
    integer array wc3hi_pos
    boolean array wc3hi_open
    integer array wc3hi_page
    boolean array wc3hi_filterDead
    boolean array wc3hi_sortFar
    boolean wc3hi_DEBUG = false
    integer array wc3hi_rowRec
    integer wc3hi_hovRow = -1
    rect wc3hi_rc = null
    group wc3hi_grp = null
    boolean wc3hi_alive = false
    integer wc3hi_qType = 0
    timer wc3hi_loadTmr = null
    timer wc3hi_rndTmr = null
    boolean wc3hi_uiBuilt = false
    framehandle wc3hi_tmpF = null
    framehandle wc3hi_par = null
    framehandle wc3hi_panel = null
    framehandle wc3hi_bg = null
    framehandle wc3hi_bg2 = null
    framehandle wc3hi_title = null
    framehandle wc3hi_hint = null
    framehandle wc3hi_hdrName = null
    framehandle wc3hi_hdrSrc = null
    framehandle wc3hi_hdrDist = null
    framehandle wc3hi_hdrLine = null
    framehandle wc3hi_msg = null
    framehandle wc3hi_info = null
    framehandle wc3hi_prevBtn = null
    framehandle wc3hi_nextBtn = null
    framehandle wc3hi_filterBtn = null
    framehandle wc3hi_sortBtn = null
    framehandle wc3hi_closeBtn = null
    framehandle array wc3hi_rowBtn
    framehandle array wc3hi_rowTxt
    framehandle array wc3hi_rowSrc
    framehandle array wc3hi_rowDist
    framehandle array wc3hi_rowIcon
    framehandle array wc3hi_rowBg
    framehandle array wc3hi_rowHi
    trigger wc3hi_clickTrig = null
    trigger wc3hi_hoverTrig = null
    constant string wc3hi_DEFICON = "ReplaceableTextures\\CommandButtons\\BTNEmptySlot.blp"
    // Nen duc: 2 lop texture toi co san trong game chong len nhau
    constant string wc3hi_BGTEX1 = "UI\\Widgets\\ToolTips\\Human\\human-tooltip-background.blp"
    constant string wc3hi_BGTEX2 = "UI\\Widgets\\EscMenu\\Human\\blank-background.blp"
    // Mau dac (TeamColor) + alpha: vach ke, soc dong, hover
    constant string wc3hi_LINETEX = "ReplaceableTextures\\TeamColor\\TeamColor04.blp"
    constant string wc3hi_STRIPETEX = "ReplaceableTextures\\TeamColor\\TeamColor08.blp"
    constant string wc3hi_HOVTEX = "ReplaceableTextures\\TeamColor\\TeamColor04.blp"
    // v8.55: giao dien kieu Balo (luoi o item 6 x 5 + cot chi tiet ben phai, re chuot = chi so item)
    constant integer wc3hi_SLOTS = 30
    constant integer wc3hi_COLS = 6
    framehandle array wc3hi_sBg
    framehandle array wc3hi_sIcon
    framehandle array wc3hi_sBtn
    framehandle array wc3hi_sSel
    framehandle array wc3hi_sDist
    integer array wc3hi_slotRec
    boolean array wc3hi_slotDead
    integer wc3hi_hovSlot = -1
    integer array wc3hi_selRec
    framehandle wc3hi_selIcon = null
    framehandle wc3hi_selName = null
    framehandle wc3hi_selInfo = null
    framehandle wc3hi_body = null
    // v8.56: module da khoi tao (wc3hi_Init) -> save/load reset + dung lai UI giong cac bang khac
    boolean wc3hi_ready = false
