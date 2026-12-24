    // ===== wc3cg So Tay Ghep Do (F8 / -ghep, doc CustomMapData\wc3mm_craft.pld bang Preloader) =====
    hashtable wc3cg_ht = null
    boolean wc3cg_loading = false
    boolean wc3cg_loaded = false
    integer wc3cg_loadN = 0
    string wc3cg_map = ""
    integer wc3cg_declared = 0
    integer wc3cg_lastR = -1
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
    // ===== end wc3cg =====
