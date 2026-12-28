    // ===== wc3ac Auto-Cast moi skill (v8.9: chuot phai len o ky nang) =====
    constant integer wc3ac_KEY_ORDER = 0
    constant integer wc3ac_KEY_TYPE = 1
    constant integer wc3ac_KEY_SIDE = 2
    constant integer wc3ac_KEY_SLOT = 3
    constant integer wc3ac_KEY_NATIVE = 4
    constant integer wc3ac_KEY_LEARNED = 5
    constant integer wc3ac_U_LASTORD = 0
    constant integer wc3ac_U_LASTTYPE = 1
    constant integer wc3ac_U_LASTTIME = 2
    constant integer wc3ac_U_CHAN = 3
    // v8.11: co "dang chay" (lenh gan nhat move / patrol / smart xuong dat hoac vao dong minh), lenh luc niem chu + thoi diem
    constant integer wc3ac_U_MOVING = 4
    constant integer wc3ac_U_CHANORD = 5
    constant integer wc3ac_U_CHANTIME = 6
    constant integer wc3ac_U_ONBASE = 100000
    hashtable wc3ac_ht = null
    hashtable wc3ac_uht = null
    group wc3ac_ActiveGroup = null
    integer wc3ac_LearnedN = 0
    integer array wc3ac_LearnedAbils
    integer wc3ac_NativeN = 0
    string array wc3ac_NativeOrd
    real wc3ac_clock = 0.0
    integer array wc3ac_HoverSlot
    unit array wc3ac_SelUnit
    framehandle array wc3ac_glow
    trigger wc3ac_hoverTrig = null
    // wc3ac v8.10: chuot phai len o ky nang doc qua wc3_inv18.dll (7793): UnitDropItemSlot(null, null, 7793) -> UnitInventorySize(null)
    //   0 = khong co DLL, 1 = khong co chuot phai moi tren khung ky nang, 100 + slot = chuot phai vua bam len o slot (0..11).
    //   Su kien cuc bo -> gui qua BlzSendSyncData("wc3acrc") de moi may cung bat / tat (khong lech khi choi mang).
    constant string wc3ac_SYNC = "wc3acrc"
    boolean array wc3ac_syncOk
    boolean wc3ac_dllOn = false
    // wc3ac v8.11: vien vang = BACKDROP con GAME_UI dat tuyet doi theo luoi 4x3 o ky nang (do tu anh 1920x1080, cung luoi DLL 7793)
    constant real wc3ac_GRID_X0 = 0.6167
    constant real wc3ac_GRID_DX = 0.04352
    constant real wc3ac_GRID_BW = 0.0398
    constant real wc3ac_GRID_YT = 0.1333
    constant real wc3ac_GRID_DY = 0.0436
    constant real wc3ac_GRID_BH = 0.0389
    constant real wc3ac_GLOW_PAD = 0.0015
    boolean wc3ac_glowBuilt = false
    // wc3ac v8.11: vong quet = ForGroup + mang, moi unit 1 luong rieng (ExecuteFunc)
    integer wc3ac_TickN = 0
    unit array wc3ac_TickU
    unit wc3ac_curU = null
    boolean wc3ac_curKeep = false
    // ===== end wc3ac =====
