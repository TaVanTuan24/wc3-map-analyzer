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
    // ===== end wc3ac =====
