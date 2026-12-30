    // ===== wc3bp Balo 90 o (nut "Balo X/90" / -balo / -bp; v8.12 bo phim F6) + tran do khi nhat do / mua do (v8.0) =====
    constant integer wc3bp_SLOTS = 90
    constant integer wc3bp_PER_PAGE = 30
    constant integer wc3bp_PAGES = 3
    constant real wc3bp_PICK_NEAR = 250.0
    constant real wc3bp_PICK_RANGE = 160.0
    constant real wc3bp_SHOP_RANGE = 1200.0
    constant real wc3bp_SHOP_LEAVE = 1400.0
    item array wc3bp_items
    boolean array wc3bp_invul
    real wc3bp_hideX = 0.0
    real wc3bp_hideY = 0.0
    integer array wc3bp_page
    integer array wc3bp_sel
    integer array wc3bp_hov
    boolean array wc3bp_keyHeld
    string array wc3bp_status
    unit array wc3bp_lastHero
    integer wc3bp_sweepT = 0
    framehandle wc3bp_panel = null
    framehandle wc3bp_title = null
    framehandle wc3bp_selIcon = null
    framehandle wc3bp_selName = null
    framehandle wc3bp_selInfo = null
    framehandle wc3bp_body = null
    framehandle wc3bp_heroTxt = null
    framehandle wc3bp_hint = null
    framehandle wc3bp_statusTxt = null
    framehandle array wc3bp_pageBtn
    framehandle array wc3bp_actBtn
    framehandle array wc3bp_sBg
    framehandle array wc3bp_sIcon
    framehandle array wc3bp_sBtn
    framehandle array wc3bp_sSel
    framehandle array wc3bp_sChg
    trigger wc3bp_clickTrig = null
    trigger wc3bp_hoverTrig = null
    group wc3bp_grp = null
    timer wc3bp_kickTmr = null
    timer wc3bp_buyTmr = null
    unit array wc3bp_stopU
    integer wc3bp_stopN = 0
    unit array wc3bp_shop
    unit array wc3bp_shopHero
    boolean array wc3bp_shopArm
    item array wc3bp_park
    unit array wc3bp_parkHero
    integer array wc3bp_parkSlot
    boolean array wc3bp_parkInv
    real array wc3bp_parkL
    real array wc3bp_parkM
    real array wc3bp_parkX
    real array wc3bp_parkY
    item array wc3bp_buyItem
    unit array wc3bp_buyHero
    // v8.6 wc3bp_sell*: Ban do truc tiep trong Balo (nut Ban do TAT/BAT, shop tam an canh Hero -> gia ban chuan cua map)
    boolean array wc3bp_sellOn
    framehandle wc3bp_sellBtn = null
    integer wc3bp_slType = 0
    unit wc3bp_slTmp = null
    unit array wc3bp_slHero
    item array wc3bp_slItem
    unit array wc3bp_slShop
    integer array wc3bp_slSrc
    integer array wc3bp_slIdx
    string array wc3bp_slName
    integer array wc3bp_slG0
    integer array wc3bp_slL0
    real array wc3bp_slT
    integer array wc3bp_slOrd
    // v8.22 wc3bp_: gia ban (vang) - cache theo handle item (0 = gia, 1 = so charge, 2 = loai) + gia ban that da nhan theo (loai, charge)
    hashtable wc3bp_ph = null
    integer array wc3bp_slItype
    integer array wc3bp_slChg
    item array wc3bp_spItem
    unit array wc3bp_spHero
    integer array wc3bp_spSlot
    boolean array wc3bp_spInv
    real array wc3bp_spL
    real array wc3bp_spM
    // v8.12: nut nho "Balo X/90" (giong nut "Kho X/90") tren minimap; an / hien theo wc3mm_bpBtnOff[pid] (F7 > Tien ich, mac dinh TAT)
    framehandle wc3bp_toggle = null
    framehandle wc3bp_tip = null
    framehandle wc3bp_tipTxt = null
    integer array wc3bp_btnCnt
    // v8.29 wc3bp_: Sap xep A-Z (do ban duoc truoc, cung loai canh nhau) / Huy do (BAT: danh dau nhieu o Balo + Xac nhan huy) / Nhat do nhanh (800 quanh Hero, -nhat)
    boolean array wc3bp_delOn
    item array wc3bp_delIt
    framehandle array wc3bp_sDel
    framehandle array wc3bp_sDelX
    framehandle wc3bp_delBtn = null
    framehandle wc3bp_delOkBtn = null
    framehandle wc3bp_pickBtn = null
    constant integer wc3bp_SRT_W = 8
    hashtable wc3bp_srtH = null
    boolean wc3bp_srtByteMode = true
    integer wc3bp_srtColl = 0
    integer wc3bp_srtN = 0
    integer wc3bp_srtFrom = 0
    integer wc3bp_srtTo = 0
    item array wc3bp_srtI
    boolean array wc3bp_srtV
    boolean array wc3bp_srtM
    integer array wc3bp_srtG
    integer array wc3bp_srtT
    integer array wc3bp_srtK
    integer array wc3bp_srtO
    constant real wc3bp_QP_RANGE = 800.0
    constant integer wc3bp_QP_MAX = 60
    item array wc3bp_qpI
    integer wc3bp_qpN = 0
    real wc3bp_qpX = 0.0
    real wc3bp_qpY = 0.0
    boolean wc3bp_qpQuiet = false
    integer wc3bp_qpReqPid = -1
    // v8.31: mang Balo + 8 o kho phu qua chapter campaign (StoreUnitBJ / RestoreUnitLocFacing*BJ goi wc3bp_CcStore / wc3bp_CcRestore)
    gamecache wc3bp_ccCache = null
    string wc3bp_ccMk = ""
    string wc3bp_ccKey = ""
    unit wc3bp_ccUnit = null
    boolean array wc3bp_ccBpDone
    constant integer wc3bp_CC_QMAX = 1200
    constant integer wc3bp_CC_WAIT = 60
    integer wc3bp_ccQn = 0
    integer array wc3bp_ccQt
    integer array wc3bp_ccQc
    integer array wc3bp_ccQd
    integer array wc3bp_ccQf
    string array wc3bp_ccQnm
    integer array wc3bp_ccQs
    integer array wc3bp_ccQp
    unit array wc3bp_ccQu
    unit array wc3bp_ccQsrc
    item array wc3bp_ccQold
    real array wc3bp_ccQoldX
    real array wc3bp_ccQoldY
    timer wc3bp_ccTmr = null
    integer wc3bp_ccTicks = 0
    integer wc3bp_ccGen = 0
    integer array wc3bp_ccQw
    boolean array wc3bp_ccQsame
    integer array wc3bp_ccNB
    integer array wc3bp_ccNE
    integer array wc3bp_ccNS
    integer array wc3bp_ccNO
    string array wc3bp_ccSk
    hashtable wc3bp_ccBH = null    // v8.32 (review #2 / #3)
    boolean wc3bp_ccBOn = false
    integer wc3bp_srtDone = -1
    // ===== end wc3bp =====
