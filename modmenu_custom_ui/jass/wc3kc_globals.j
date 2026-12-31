    // ===== wc3kc Kho chung cho moi map (v8.45): CustomMapData\WC3SharedVault\kc_0.pld / kc_1.pld (xoay vong + checksum) =====
    constant integer wc3kc_SLOTS = 90
    constant integer wc3kc_PER_PAGE = 30
    constant integer wc3kc_PAGES = 3
    hashtable wc3kc_ht = null
    boolean wc3kc_loaded = false
    integer wc3kc_gen = 0
    string wc3kc_note = ""
    boolean array wc3kc_uOn
    integer array wc3kc_uRaw
    integer array wc3kc_uLvl
    string array wc3kc_uObj
    string array wc3kc_uName
    string array wc3kc_uIcon
    string array wc3kc_uNum
    string array wc3kc_uItm
    string array wc3kc_uItN
    boolean array wc3kc_iOn
    integer array wc3kc_iRaw
    integer array wc3kc_iChg
    string array wc3kc_iObj
    string array wc3kc_iName
    string array wc3kc_iIcon
    string array wc3kc_iTip
    string array wc3kc_iExt
    string array wc3kc_iNum
    integer array wc3kc_v
    integer wc3kc_vn = 0
    integer array wc3kc_m
    real wc3kc_hpStr = 25.0
    real wc3kc_mpInt = 15.0
    real wc3kc_armAgi = 0.3
    unit wc3kc_dummy = null
    integer wc3kc_ibase = 0
    integer wc3kc_mDmg = 0
    unit wc3kc_cuU = null
    integer wc3kc_cuR = -1
    integer wc3kc_rdN = 0
    integer wc3kc_rdChk = 0
    integer wc3kc_rdGen = -1
    string wc3kc_rdZ = ""
    integer wc3kc_wrN = 0
    integer wc3kc_wrChk = 0
    integer wc3kc_wrIdx = 0
    boolean wc3kc_wrUnit = true
    integer wc3kc_psIdx = 0
    integer array wc3kc_tab
    integer array wc3kc_page
    integer array wc3kc_sel
    integer array wc3kc_hov
    integer array wc3kc_delArm
    boolean array wc3kc_open
    string array wc3kc_status
    framehandle wc3kc_panel = null
    framehandle wc3kc_title = null
    framehandle wc3kc_dIcon = null
    framehandle wc3kc_dName = null
    framehandle wc3kc_dBody = null
    framehandle wc3kc_statusTxt = null
    framehandle wc3kc_infoTxt = null
    framehandle wc3kc_cpSelBtn = null
    framehandle wc3kc_cpAllBtn = null
    framehandle array wc3kc_tabBtn
    framehandle array wc3kc_pageBtn
    framehandle array wc3kc_sBg
    framehandle array wc3kc_sIcon
    framehandle array wc3kc_sBtn
    framehandle array wc3kc_sSel
    framehandle array wc3kc_sLvl
    trigger wc3kc_clickTrig = null
    trigger wc3kc_hoverTrig = null
    // ===== end wc3kc =====
