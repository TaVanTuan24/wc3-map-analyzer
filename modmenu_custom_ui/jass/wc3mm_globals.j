    // ===== wc3mm Mod Menu (Custom UI Warcraft Classic RPG, WC3 1.31.1) =====
    hashtable wc3mm_ht = null
    boolean wc3mm_custom = false
    integer wc3mm_iN = 0
    integer array wc3mm_iId
    string array wc3mm_iCode
    string array wc3mm_iName
    string array wc3mm_iKey
    integer wc3mm_uN = 0
    integer array wc3mm_uId
    string array wc3mm_uCode
    string array wc3mm_uName
    string array wc3mm_uKey
    integer array wc3mm_fRes
    integer wc3mm_fN = 0
    string wc3mm_fKey = "#"
    integer wc3mm_fMode = 0
    string wc3mm_fNeedle = ""
    integer wc3mm_fPos = 0
    unit array wc3mm_sel
    boolean array wc3mm_open
    integer array wc3mm_tab
    integer array wc3mm_page
    string array wc3mm_filt
    integer array wc3mm_owner
    integer array wc3mm_step
    string array wc3mm_status
    string array wc3mm_inp
    boolean array wc3mm_keyHeld
    integer array wc3mm_hover
    real wc3mm_sx = 0.0
    real wc3mm_sy = 0.0
    framehandle wc3mm_panel = null
    framehandle wc3mm_header = null
    framehandle wc3mm_title = null
    framehandle wc3mm_statBox = null
    framehandle wc3mm_listBox = null
    framehandle wc3mm_filterEdit = null
    framehandle wc3mm_ownerBtn = null
    framehandle wc3mm_stepBtn = null
    framehandle wc3mm_pageTxt = null
    framehandle wc3mm_statusTxt = null
    framehandle array wc3mm_tabBtn
    framehandle array wc3mm_tabOn
    framehandle array wc3mm_statTxt
    framehandle array wc3mm_statVal
    framehandle array wc3mm_statEdit
    framehandle array wc3mm_slotBg
    framehandle array wc3mm_slotBtn
    framehandle array wc3mm_slotIcon
    framehandle array wc3mm_slotIconP
    framehandle wc3mm_tipBox = null
    framehandle wc3mm_tipIcon = null
    framehandle wc3mm_tipTitle = null
    framehandle wc3mm_tipBody = null
    trigger wc3mm_clickTrig = null
    trigger wc3mm_editTrig = null
    trigger wc3mm_hoverTrig = null
    // wc3mm_ catalog: muc custom o chi so 0..MAX_CUSTOM-1, muc goc WC3 o BI_BASE.. (JASS_MAX_ARRAY_SIZE = 32768 tren 1.31)
    constant integer wc3mm_MAX_CUSTOM = 20000
    constant integer wc3mm_BI_BASE = 20000
    constant integer wc3mm_MAX_BUILTIN = 12000
    constant integer wc3mm_SCAN_BUDGET = 72
    constant real wc3mm_SCAN_PERIOD = 0.02
    constant real wc3mm_SCAN_DELAY = 3.0
    integer wc3mm_iBN = 0
    integer wc3mm_uBN = 0
    boolean array wc3mm_uHero
    integer wc3mm_uHeroN = 0
    integer array wc3mm_utype
    integer wc3mm_fType = 0
    framehandle wc3mm_typeBtn = null
    real wc3mm_probeX = 0.0
    real wc3mm_probeY = 0.0
    integer array wc3mm_blId
    integer wc3mm_blN = 0
    integer wc3mm_blItemN = 0
    integer wc3mm_blPos = 0
    integer wc3mm_jN = 0
    integer array wc3mm_jKind
    integer array wc3mm_jBase
    boolean array wc3mm_jFull
    integer array wc3mm_b36
    integer array wc3mm_prb
    boolean array wc3mm_isPrb
    integer wc3mm_prbN = 0
    integer wc3mm_scPhase = 0
    integer wc3mm_scFound = 0
    integer wc3mm_scLow = 0
    boolean wc3mm_scStarted = false
    integer wc3mm_scJob = 0
    integer wc3mm_scPos = 0
    integer wc3mm_scTick = 0
    boolean wc3mm_scDone = false
    timer wc3mm_scTmr = null
    // ===== end wc3mm =====
