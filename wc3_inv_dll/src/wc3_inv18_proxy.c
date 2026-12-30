/* WC3_Inv18 v8.43 optional autoload proxy: x86\version.dll (Warcraft III 1.31.1 x86).
   All 17 version.dll exports jump to the real System32\version.dll.
   Default (resident): a background thread LoadLibrary()s <game>\wc3_inv18\wc3_inv18.dll right at game start with
   WC3INV18_RESIDENT=1. The mod then stays DORMANT in menus (it only reads the match marker file time every 100 ms:
   no AOB resolve, no memory scan, no vectored handler, no hooks, no window subclass, no hotkey thread), activates as
   soon as our JASS writes CustomMapData\wc3inv18_match.pld at match start / after a save load, and at match end
   restores everything and goes dormant again without unloading.
   File <game>\wc3_inv18\proxy_marker_mode.txt -> v8.25-style loader instead: the proxy itself waits for a new match
   marker (polled every 100 ms) and loads the mod only then; the mod unloads itself at match end.
   File <game>\wc3_inv18\proxy_off.txt -> plain proxy, nothing is loaded.
   Double load: wc3_inv18_attach.exe skips a game that already has wc3_inv18.dll; the proxy never loads it twice.
   Log: <game>\wc3_inv18\wc3_inv18_proxy.log */
#include <windows.h>
#include <stdio.h>
#include <wchar.h>

static wchar_t g_root[MAX_PATH], g_moddll[MAX_PATH], g_log[MAX_PATH], g_wdir[MAX_PATH];
static wchar_t g_mk[3][MAX_PATH]; static int g_nmk;

static void L(const char *fmt, ...) {
    FILE *f = _wfopen(g_log, L"a"); if (!f) return;
    SYSTEMTIME st; GetLocalTime(&st);
    fprintf(f, "%02d:%02d:%02d.%03d ", st.wHour, st.wMinute, st.wSecond, st.wMilliseconds);
    va_list ap; va_start(ap, fmt); vfprintf(f, fmt, ap); va_end(ap); fputc('\n', f); fclose(f);
}
static int exists(const wchar_t *dir, const wchar_t *name) {
    wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls\\%ls", dir, name); p[MAX_PATH - 1] = 0;
    return GetFileAttributesW(p) != INVALID_FILE_ATTRIBUTES;
}

static HMODULE g_real;
#define VER_EXPORTS(X) X(GetFileVersionInfoA) X(GetFileVersionInfoByHandle) X(GetFileVersionInfoExA) X(GetFileVersionInfoExW) \
 X(GetFileVersionInfoSizeA) X(GetFileVersionInfoSizeExA) X(GetFileVersionInfoSizeExW) X(GetFileVersionInfoSizeW) X(GetFileVersionInfoW) \
 X(VerFindFileA) X(VerFindFileW) X(VerInstallFileA) X(VerInstallFileW) X(VerLanguageNameA) X(VerLanguageNameW) X(VerQueryValueA) X(VerQueryValueW)
#define DECL_PTR(n) FARPROC p_##n = NULL;
VER_EXPORTS(DECL_PTR)
#define DEF_STUB(n) __attribute__((naked)) void proxy_exp_##n(void) { __asm__ __volatile__("jmp *%0" : : "m"(p_##n)); }
VER_EXPORTS(DEF_STUB)
static void real_init(void) {
    wchar_t sys[MAX_PATH]; UINT n = GetSystemDirectoryW(sys, MAX_PATH - 16);
    if (!n || n >= MAX_PATH - 16) return;
    wcscat(sys, L"\\version.dll");
    g_real = LoadLibraryW(sys);
    if (!g_real) return;
#define LOAD_PTR(n) p_##n = GetProcAddress(g_real, #n);
    VER_EXPORTS(LOAD_PTR)
}

static void marker_init(void) {
    static const GUID FID_Docs = { 0xFDD39AD0, 0x238F, 0x46AF, { 0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7 } };
    PWSTR docs = NULL; g_nmk = 0;
    typedef HRESULT (WINAPI *kf_t)(const GUID *, DWORD, HANDLE, PWSTR *);
    HMODULE sh = LoadLibraryW(L"shell32.dll");
    kf_t kf = sh ? (kf_t)(void *)GetProcAddress(sh, "SHGetKnownFolderPath") : NULL;
    if (kf && kf(&FID_Docs, 0, NULL, &docs) == S_OK && docs) {
        _snwprintf(g_mk[g_nmk], MAX_PATH - 1, L"%ls\\Warcraft III\\CustomMapData\\wc3inv18_match.pld", docs); g_nmk++;
    }
    _snwprintf(g_mk[g_nmk], MAX_PATH - 1, L"%ls\\x86\\CustomMapData\\wc3inv18_match.pld", g_root); g_nmk++;
    _snwprintf(g_mk[g_nmk], MAX_PATH - 1, L"%ls\\CustomMapData\\wc3inv18_match.pld", g_root); g_nmk++;
}
static ULONGLONG marker_mtime(void) {
    ULONGLONG best = 0;
    for (int i = 0; i < g_nmk; i++) {
        WIN32_FILE_ATTRIBUTE_DATA fa;
        if (!GetFileAttributesExW(g_mk[i], GetFileExInfoStandard, &fa)) continue;
        ULONGLONG t = ((ULONGLONG)fa.ftLastWriteTime.dwHighDateTime << 32) | fa.ftLastWriteTime.dwLowDateTime;
        if (t > best) best = t;
    }
    return best;
}

static DWORD WINAPI loader_thread(LPVOID u) {
    int marker_mode = (int)(INT_PTR)u;
    L("==== WC3_Inv18 v8.43 proxy (version.dll) pid %lu, real version.dll %s, mode %s, mod: %ls", GetCurrentProcessId(),
      g_real ? "ok" : "MISSING", marker_mode ? "marker (proxy_marker_mode.txt)" : "resident", g_moddll);
    if (GetFileAttributesW(g_moddll) == INVALID_FILE_ATTRIBUTES) { L("wc3_inv18.dll not found -> nothing to load"); return 0; }
    if (!marker_mode) {
        if (GetModuleHandleW(L"wc3_inv18.dll")) { L("wc3_inv18.dll already loaded -> not loading again"); return 0; }
        SetEnvironmentVariableW(L"WC3INV18_RESIDENT", L"1");
        HMODULE h = LoadLibraryW(g_moddll);
        DWORD err = h ? 0 : GetLastError();
        SetEnvironmentVariableW(L"WC3INV18_RESIDENT", NULL);
        L("resident: LoadLibrary(wc3_inv18.dll) = %p (err %lu) -> dormant in menus, activates on the match marker", (void *)h, err);
        return 0;
    }
    marker_init();
    for (int i = 0; i < g_nmk; i++) L("marker: %ls", g_mk[i]);
    FILETIME c, e, k, us; ULONGLONG ctime = 0;
    if (GetProcessTimes(GetCurrentProcess(), &c, &e, &k, &us)) ctime = ((ULONGLONG)c.dwHighDateTime << 32) | c.dwLowDateTime;
    ULONGLONG handled = marker_mtime();
    int loads = 0;
    L("idle in menus (only GetFileAttributesEx every 100 ms)");
    for (;;) {
        Sleep(100);
        ULONGLONG m = marker_mtime();
        if (!m || m <= ctime || m <= handled) continue;
        handled = m;
        if (GetModuleHandleW(L"wc3_inv18.dll")) { L("new match marker, wc3_inv18.dll still loaded -> it handles this match"); continue; }
        HMODULE h = LoadLibraryW(g_moddll);
        loads++;
        L("new match marker -> LoadLibrary(wc3_inv18.dll) = %p (load #%d, err %lu)", (void *)h, loads, h ? 0UL : GetLastError());
    }
    return 0;
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID r) {
    (void)r;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(h);
        real_init();
        wchar_t exe[MAX_PATH]; GetModuleFileNameW(NULL, exe, MAX_PATH);
        wchar_t *sl = wcsrchr(exe, L'\\'); if (sl) *sl = 0;          /* ...\x86 */
        sl = wcsrchr(exe, L'\\'); if (sl) *sl = 0;                    /* game root */
        wcscpy(g_root, exe);
        _snwprintf(g_wdir, MAX_PATH - 1, L"%ls\\wc3_inv18", g_root);
        _snwprintf(g_moddll, MAX_PATH - 1, L"%ls\\wc3_inv18.dll", g_wdir);
        _snwprintf(g_log, MAX_PATH - 1, L"%ls\\wc3_inv18_proxy.log", g_wdir);
        if (exists(g_wdir, L"proxy_off.txt")) return TRUE;   /* kill switch: plain proxy */
        HANDLE th = CreateThread(NULL, 0, loader_thread, (LPVOID)(INT_PTR)exists(g_wdir, L"proxy_marker_mode.txt"), 0, NULL);
        if (th) CloseHandle(th);
    }
    return TRUE;
}
