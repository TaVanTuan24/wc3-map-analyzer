function wc3sl_BootReady takes nothing returns nothing
    call DestroyTimer(GetExpiredTimer())
    // A boot timer stored in a save made during the first second must not unlock stale frames after load.
    if wc3mm_loadCount == 0 and not wc3mm_uiRebuilding then
        set wc3mm_uiBootComplete = true
        set wc3mm_uiReady = true
    endif
endfunction

// Second stage: the 0 s timer is written into the save. If the save is loaded, wc3sl_OnLoaded has
// increased wc3mm_loadCount by then, so a resume that crosses a load does nothing.
function wc3sl_SaveResume2 takes nothing returns nothing
    call DestroyTimer(GetExpiredTimer())
    if wc3mm_saveGen == wc3mm_loadCount and not wc3mm_uiRebuilding and wc3mm_uiBootComplete then
        set wc3mm_uiReady = true
    endif
endfunction

function wc3sl_SaveResume takes nothing returns nothing
    call DestroyTimer(GetExpiredTimer())
    call TimerStart(CreateTimer(), 0.25, false, function wc3sl_SaveResume2)
endfunction

function wc3sl_OnSave takes nothing returns nothing
    set wc3mm_uiReady = false
    // v8.56: khong de framehandle vao file save (handle cu sau khi tai = con tro treo -> crash); NfTick lay lai sau 1s
    set wc3mm_nfSupplyF = null
    set wc3mm_saveGen = wc3mm_loadCount
    call TimerStart(CreateTimer(), 0.00, false, function wc3sl_SaveResume)
endfunction

function wc3sl_MatchMarker takes nothing returns nothing
    call ExecuteFunc("wc3qol_MatchMarker")
endfunction

function wc3sl_Rebuild takes nothing returns nothing
    call DestroyTimer(wc3mm_uiRebuildTimer)
    set wc3mm_uiRebuildTimer = null
    set wc3mm_custom = BlzLoadTOCFile("UI\\wc3mm.toc")

    // Each builder gets its own JASS operation budget.
    call ExecuteFunc("wc3mm_BuildUI")
    call ExecuteFunc("wc3mm_InvBuildUI")
    if wc3mm_bpReady then
        call ExecuteFunc("wc3bp_BuildUI")
    endif
    if wc3mm_cgReady then
        call ExecuteFunc("wc3cg_BuildUI")
    endif
    if wc3mm_uvReady then
        call ExecuteFunc("wc3uv_BuildUI")
    endif
    if wc3mm_acReady then
        call ExecuteFunc("wc3ac_BuildUI")
    endif
    if wc3mm_qolReady then
        call ExecuteFunc("wc3qol_BuildCd")
        // v8.29: trang phim tat F5
        call ExecuteFunc("wc3qol_HkBuildUI")
    endif
    if wc3mm_kcReady then
        call ExecuteFunc("wc3kc_BuildUI")
    endif
    if wc3hi_ready then
        call ExecuteFunc("wc3hi_Rebuild")
    endif

    call ExecuteFunc("wc3mm_InvDraw")
    // v8.33: HUD moi sau khi tai -> ghi lai chu "No Upkeep" (ti le upkeep da luu trong save)
    call ExecuteFunc("wc3mm_UpkReload")
    call ExecuteFunc("wc3mm_NfReload")
    call ExecuteFunc("wc3mm_SelReload")
    if wc3mm_bpReady then
        // v8.30: an lai item cua Balo
        call ExecuteFunc("wc3sl_RehideBP")
    endif
    set wc3mm_uiBootComplete = true
    set wc3mm_uiRebuilding = false
    set wc3mm_uiReady = true
    if wc3mm_cgReady then
        call ExecuteFunc("wc3cg_PinTick")
    endif
    if wc3mm_uvReady then
        call ExecuteFunc("wc3uv_RefreshAll")
    endif
    if wc3mm_qolReady then
        call ExecuteFunc("wc3qol_CdDraw")
    endif
endfunction

function wc3sl_OnLoaded takes nothing returns nothing
    set wc3mm_uiRebuilding = true
    set wc3mm_uiReady = false
    set wc3mm_loadCount = wc3mm_loadCount + 1
    call ExecuteFunc("wc3sl_ResetMM")
    if wc3mm_bpReady then
        call ExecuteFunc("wc3sl_ResetBP")
    endif
    if wc3mm_cgReady then
        call ExecuteFunc("wc3sl_ResetCG")
    endif
    if wc3mm_uvReady then
        call ExecuteFunc("wc3sl_ResetUV")
    endif
    if wc3mm_acReady then
        call ExecuteFunc("wc3sl_ResetAC")
    endif
    if wc3mm_qolReady then
        call ExecuteFunc("wc3sl_ResetQOL")
    endif
    // v8.45: Kho chung
    if wc3mm_kcReady then
        call ExecuteFunc("wc3sl_ResetKC")
    endif
    // v8.56: bang tim do an F11 (truoc day khong reset -> cham frame cu sau khi tai save)
    if wc3hi_ready then
        call ExecuteFunc("wc3sl_ResetHI")
    endif

    if wc3mm_uiRebuildTimer != null then
        call DestroyTimer(wc3mm_uiRebuildTimer)
    endif
    set wc3mm_uiRebuildTimer = CreateTimer()
    call TimerStart(wc3mm_uiRebuildTimer, 0.10, false, function wc3sl_Rebuild)

    if wc3mm_qolReady then
        if wc3mm_uiMarkerTimer != null then
            call DestroyTimer(wc3mm_uiMarkerTimer)
        endif
        set wc3mm_uiMarkerTimer = CreateTimer()
        call TimerStart(wc3mm_uiMarkerTimer, 0.30, false, function wc3sl_MatchMarker)
    endif
endfunction

function wc3sl_Init takes nothing returns nothing
    local trigger loaded = CreateTrigger()
    local trigger saved = CreateTrigger()
    call TriggerRegisterGameEvent(loaded, EVENT_GAME_LOADED)
    call TriggerAddAction(loaded, function wc3sl_OnLoaded)
    call TriggerRegisterGameEvent(saved, EVENT_GAME_SAVE)
    call TriggerAddAction(saved, function wc3sl_OnSave)
    call TimerStart(CreateTimer(), 1.00, false, function wc3sl_BootReady)
    set loaded = null
    set saved = null
endfunction
