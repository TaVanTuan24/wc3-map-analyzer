    // ===== wc3mm Mod Menu (Custom UI Warcraft Classic RPG, WC3 1.31.1) =====
    hashtable wc3mm_ht = null
    // wc3mm_booted (v8.3): khoi dong mod 1 lan (map toi uu chep than InitBlizzard vao main(), khong goi InitBlizzard)
    boolean wc3mm_booted = false
    boolean wc3mm_inIB = false
    boolean wc3mm_bootArmed = false
    boolean wc3mm_custom = false
    boolean wc3mm_uiReady = false
    boolean wc3mm_uiRebuilding = false
    integer wc3mm_loadCount = 0
    integer wc3mm_saveGen = 0
    boolean wc3mm_uiBootComplete = false
    boolean wc3mm_cgReady = false
    boolean wc3mm_acReady = false
    timer wc3mm_uiRebuildTimer = null
    timer wc3mm_uiMenuTimer = null
    timer wc3mm_uiInventoryTimer = null
    timer wc3mm_uiBackpackTimer = null
    timer wc3mm_uiCraftTimer = null
    timer wc3mm_uiVaultTimer = null
    timer wc3mm_uiAutocastTimer = null
    timer wc3mm_uiCooldownTimer = null
    timer wc3mm_uiMarkerTimer = null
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
    // v8.32: JASS string >= 1024 byte (tao ra bat ky luc nao trong tran, ke ca chuoi tam) -> file save F10 hong ("unavailable or corrupted") va crash 0x00F31D82 khi load (1.31.1). Chuoi ghep tu tooltip / ten cua map phai < wc3mm_STR_SAFE.
    constant integer wc3mm_STR_SAFE = 1000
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
    // ---- wc3mm_ v7.2: nut Quet Item/Unit theo yeu cau (khong tu quet khi vao map / mo F7) ----
    framehandle wc3mm_scanBtn = null
    real wc3mm_probeX = 0.0
    real wc3mm_probeY = 0.0
    // v8.32: bien the gioi (GetWorldBounds 1 lan trong wc3mm_Init)
    real wc3mm_worldMinX = 0.0
    real wc3mm_worldMinY = 0.0
    real wc3mm_worldMaxX = 0.0
    real wc3mm_worldMaxY = 0.0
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
    // ---- wc3mm_inv: Kho do phu 8 o (tong 14 o), can DLL wc3_inv18.dll ----
    constant integer wc3mm_INV_EXT = 8
    framehandle wc3mm_invPanel = null
    framehandle array wc3mm_invBtn
    framehandle array wc3mm_invIcon
    framehandle array wc3mm_invBg
    framehandle array wc3mm_invSel
    framehandle array wc3mm_invChg
    framehandle array wc3mm_invNatOv
    framehandle array wc3mm_invNatSel
    framehandle wc3mm_invTip = null
    framehandle wc3mm_invTipTitle = null
    framehandle wc3mm_invTipBody = null
    trigger wc3mm_invClickTrig = null
    trigger wc3mm_invHoverTrig = null
    trigger wc3mm_invFrameMouseTrig = null
    integer array wc3mm_invHov
    integer array wc3mm_invHovAny
    integer array wc3mm_invCarry
    unit array wc3mm_invCarryU
    item array wc3mm_invCarryI
    integer array wc3mm_invMBtn
    real array wc3mm_invMDownT
    real wc3mm_invClock = 0.0
    real wc3mm_invSuppressClickT = 0.0
    boolean wc3mm_invUIReady = false
    boolean wc3mm_invShown = false
    boolean wc3mm_invSelfOrder = false
    // ---- wc3mm_inv v6: dung item chu dong tu kho phu (pending-active) ----
    unit array wc3mm_invPendHero
    item array wc3mm_invPendItem
    integer array wc3mm_invPendExt
    integer array wc3mm_invPendNat
    item array wc3mm_invPendDisp
    integer array wc3mm_invPendPhase   // 0 = khong, 1 = cho gui phim Numpad, 2 = cho nguoi choi (con tro/ dung ngay), 3 = dang thuc hien lenh dung item, 4 = da dung (cho tra ve)
    integer array wc3mm_invPendChg
    integer array wc3mm_invPendUseOrd
    real array wc3mm_invPendT
    real array wc3mm_invPendKeyT
    real array wc3mm_invPendOrdT
    real array wc3mm_invPendRet
    real array wc3mm_invPendUseT
    constant real wc3mm_INV_PEND_DEADLINE = 8.0
    // ---- wc3mm_inv v6: ban do tu kho phu cho cua hang ----
    unit array wc3mm_invSellHero
    item array wc3mm_invSellItem
    unit array wc3mm_invSellShop
    item array wc3mm_invSellDisp
    integer array wc3mm_invSellExt
    integer array wc3mm_invSellNat
    integer array wc3mm_invSellOrd
    real array wc3mm_invSellT
    boolean array wc3mm_invSellPawned
    unit wc3mm_invShopTmp = null
    group wc3mm_invGrp = null
    // ---- wc3mm_inv v6: toa do chuot the gioi (dong bo) + kenh BlzSendSyncData ----
    real array wc3mm_invMX
    real array wc3mm_invMY
    boolean array wc3mm_invMOk
    boolean array wc3mm_invSyncOk
    real array wc3mm_invSelT
    constant string wc3mm_INV_SYNC = "wc3inv"
    integer wc3mm_pkN = 0
    unit array wc3mm_pkU
    item array wc3mm_pkI
    boolean array wc3mm_pkMoved
    real array wc3mm_pkT
    boolean wc3mm_pkSelf = false
    // ---- wc3mm_ v6.1: trang "Tiện ích" trong Menu F7 (gọi các chức năng udh_* / KEOQUAI_* gốc) ----
    framehandle wc3mm_utilBox = null
    framehandle wc3mm_utilRevBtn = null
    framehandle wc3mm_utilSmBtn = null
    framehandle wc3mm_utilPullTxt = null
    framehandle wc3mm_utilCreateEdit = null
    string array wc3mm_utilCode
    // ---- wc3mm_ v6.2: điều khiển tạm thời unit của phe khác (ALLIANCE_SHARED_CONTROL / ADVANCED_CONTROL) ----
    player array wc3mm_ctrlOwner
    boolean array wc3mm_ctrlPrevBasic
    boolean array wc3mm_ctrlPrevAdv
    framehandle wc3mm_uCtrlBtn = null
    // ---- wc3mm_ v7.0: trang thai cua so So Tay Ghep Do (F8, wc3cg_*) de F7 / F8 khong mo cung luc ----
    boolean array wc3mm_cgOpen
    framehandle wc3mm_cgPanel = null
    // ---- wc3mm_ v7.3: kho do phu (o 6..13) cong chi so ON/OFF (F7 > Tien ich). Bao DLL bang UnitItemInSlot(null, -18022/-18023) ----
    boolean wc3mm_invExtStats = true
    framehandle wc3mm_utilExtStatBtn = null
    // ---- wc3mm_ v7.4: Camera xa / gan (F7 > Tien ich). Chi goi SetCameraField trong GetLocalPlayer() == Player(pid) ----
    real array wc3mm_camDist
    boolean array wc3mm_camLock
    framehandle wc3mm_utilCamTxt = null
    framehandle wc3mm_utilCamLockBtn = null
    // ---- wc3mm_ v8.0: trang thai cua so Balo (F6, wc3bp_*) de F6 / F7 / F8 khong mo cung luc ----
    boolean array wc3mm_bpOpen
    framehandle wc3mm_bpPanel = null
    // ---- wc3mm_ v8.2: Mo Map (Remove Fog) ON/OFF tung nguoi choi (F7 > Tien ich, -nofog / -momap) ----
    boolean array wc3mm_noFog
    fogmodifier array wc3mm_fogMod
    framehandle wc3mm_utilFogBtn = null
    framehandle wc3mm_utilKhoBtn = null
    boolean array wc3mm_uvBtnOff
    integer wc3mm_uvReqPid = -1
    boolean wc3mm_uvReady = false
    // ---- wc3mm_ v8.12: nut nho "Balo X/90" (thay phim F6 - trung Quick Save) tren minimap, bat/tat o F7 > Tien ich (act 666), mac dinh TAT.
    //      wc3mm_bpBtnOff[pid] = true -> an (wc3bp_Init dat true cho moi nguoi choi); wc3mm_uvBtnOff (Kho Unit) cung mac dinh true tu v8.12.
    framehandle wc3mm_utilBaloBtn = null
    boolean array wc3mm_bpBtnOff
    integer wc3mm_bpReqPid = -1
    boolean wc3mm_bpReady = false
    // ---- wc3mm_ v8.13: F7 > Tien ich - So Cooldown (667), So mau Unit (668), Phim tat (669), QuickCast (670), Nap lai INI (671) -> wc3qol_UtilReq
    //      wc3mm_*Off[pid] = true -> TAT (mac dinh false = BAT, wc3qol_Init). wc3mm_hkCount (cuc bo): >= 0 so phim da nap, -1 thieu INI, -2 chua co DLL
    framehandle wc3mm_utilCdBtn = null
    framehandle wc3mm_utilHpBtn = null
    framehandle wc3mm_utilHkBtn = null
    framehandle wc3mm_utilQcBtn = null
    framehandle wc3mm_utilHkTxt = null
    boolean array wc3mm_cdNumOff
    boolean array wc3mm_hpNumOff
    boolean array wc3mm_hkOff
    boolean array wc3mm_qcOff
    integer wc3mm_qolReqPid = -1
    integer wc3mm_qolReqAct = 0
    boolean wc3mm_qolReady = false
    integer wc3mm_hkCount = -2
    // ---- wc3mm_ v8.14: wc3mm_nativeMask = mask native tu DLL (bit0 mau, bit1 cooldown, bit2 click); -1 = chua co DLL v8.14 (wc3qol_ ghi, F7 doc)
    integer wc3mm_nativeMask = -1
    // ---- wc3mm_ v8.17: pid truyen cho wc3mm_SyncModalHud (ExecuteFunc tu wc3mm_SyncModalHudReq) khi mo / dong F7
    integer wc3mm_modalPid = -1
    // ---- wc3mm_ v8.25: Super Move toc do (udh_SuperMoveStep x50 = don vi/giay), o hien so trong F7 > Tien ich
    framehandle wc3mm_utilSmSpdTxt = null
    integer wc3mm_smReqPid = 0
    integer wc3mm_smReqDelta = 0
    // ---- wc3mm_ v8.27 (v8.28: toi da 64 loai/nguoi choi, theo doi toi da 800 unit): hoi sinh tai vi tri Hero F1 (-respawn / -unrespawn / -unrespawn all), danh sach rieng tung nguoi choi ----
    constant integer wc3mm_rs_MAX = 64
    constant integer wc3mm_rs_WATCH_MAX = 800
    constant integer wc3mm_rs_REAPPLY = 3
    constant real wc3mm_rs_INTERVAL = 0.20
    integer array wc3mm_rs_n
    integer array wc3mm_rs_t
    real array wc3mm_rs_x
    real array wc3mm_rs_y
    unit array wc3mm_rs_wu
    boolean array wc3mm_rs_wk
    integer array wc3mm_rs_wa
    integer wc3mm_rs_wn = 0
    timer wc3mm_rs_timer = null
    framehandle wc3mm_utilRsTxt = null
    group wc3mm_selGrp = null    // v8.32 (review #20): nhom chon dung chung + bien tam cua wc3mm_GetSelRO
    unit wc3mm_selTmp = null
    // ---- wc3mm_ v8.33: Khong giam vang (No Upkeep) tung nguoi choi; false = BAT (mac dinh) ----
    boolean array wc3mm_upkOff
    framehandle wc3mm_utilUpkBtn = null
    // ---- wc3mm_ v8.34: Thu hoach (-harvest): so vang / go moi luot (0 = theo map), cong bu qua GOLD_GATHERED / LUMBER_GATHERED ----
    boolean array wc3mm_hvOn
    integer array wc3mm_hvAmt
    integer array wc3mm_hvLast
    integer array wc3mm_hvSent
    integer array wc3mm_hvCnt
    integer array wc3mm_hvTot
    group wc3mm_hvGrp = CreateGroup()
    boolean array wc3mm_fastOn
    integer array wc3mm_fastCnt
    framehandle wc3mm_utilFastBtn = null
    timer wc3mm_hvTimer = null
    framehandle wc3mm_utilHvBtn = null
    framehandle wc3mm_utilHvTxt = null
    framehandle wc3mm_utilHvAddTxt = null
    // ---- wc3mm_ v8.42: Khong gioi han food (tran rieng + food cap 10000, DLL nang tran toan cuc); nfOff false = BAT ----
    boolean array wc3mm_nfOff
    boolean array wc3mm_nfSaved
    integer array wc3mm_nfOrigCap
    integer array wc3mm_nfOrigCeil
    boolean wc3mm_nfDllOn = false
    boolean wc3mm_nfDllOk = false
    boolean wc3mm_nfHudDirty = false
    timer wc3mm_nfTimer = null
    framehandle wc3mm_nfSupplyF = null
    // ---- wc3mm_ v8.43: Chon toi da 24 unit (wc3_inv18.dll doi gioi han engine 12 -> 24); selOff false = BAT ----
    boolean array wc3mm_selOff
    integer array wc3mm_selLim
    integer wc3mm_selDllLim = 12
    boolean wc3mm_selDllOn = false
    boolean wc3mm_selDllOk = false
    boolean wc3mm_selWarned = false
    integer wc3mm_selTicks = 0
    timer wc3mm_selTimer = null
    framehandle wc3mm_utilSelBtn = null
    framehandle wc3mm_utilNfBtn = null
    boolean array wc3mm_kcOn
    boolean wc3mm_kcReady = false
    integer wc3mm_kcReqPid = 0
    integer wc3mm_kcReqTab = 0
    framehandle wc3mm_utilKcBtn = null
    // ===== end wc3mm =====
