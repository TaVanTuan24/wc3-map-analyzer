    // ===== wc3uv Kho Unit 90 o (v8.8: nut nho tren goc phai khung ky nang) =====
    constant integer wc3uv_SLOTS = 90
    constant integer wc3uv_PER_PAGE = 30
    constant integer wc3uv_PAGES = 3
    constant integer wc3uv_KEY_STORED = 1
    hashtable wc3uv_ht = null
    unit array wc3uv_u
    boolean array wc3uv_open
    integer array wc3uv_page
    integer array wc3uv_hov
    boolean array wc3uv_autoRev
    string array wc3uv_status
    integer array wc3uv_btnCnt
    unit wc3uv_revU = null
    player wc3uv_revP = null
    trigger wc3uv_revTrig = null
    framehandle wc3uv_panel = null
    framehandle wc3uv_title = null
    framehandle wc3uv_toggle = null
    framehandle wc3uv_tip = null
    framehandle wc3uv_tipTxt = null
    framehandle wc3uv_autoBtn = null
    framehandle wc3uv_dIcon = null
    framehandle wc3uv_dName = null
    framehandle wc3uv_dBody = null
    framehandle wc3uv_statusTxt = null
    framehandle array wc3uv_pageBtn
    framehandle array wc3uv_sBg
    framehandle array wc3uv_sIcon
    framehandle array wc3uv_sBtn
    framehandle array wc3uv_sSel
    framehandle array wc3uv_sLvl
    trigger wc3uv_clickTrig = null
    trigger wc3uv_hoverTrig = null
    // wc3uv v8.11: trang thai nut "Kho X/90" luu o wc3mm_uvBtnOff[pid] (false = BAT, mac dinh) de F7 (wc3mm, nam truoc) doc / ghi duoc
    //   ca khi goi wc3mm khong co module wc3uv; wc3mm_uvReady = true khi wc3uv_Init da chay (moi goi ExecuteFunc("wc3uv_BtnToggleReq")).
    // wc3uv v8.40: mang Kho Unit qua chapter campaign (wc3uv_CcStore / wc3uv_CcRestore, goi tu wc3bp_CcStore / wc3bp_CcRestore)
    boolean array wc3uv_ccDone
    // ===== end wc3uv =====
