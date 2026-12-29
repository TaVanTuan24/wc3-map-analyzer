/* wc3_inv18_attach.exe (x86) - Attach wc3_inv18.dll into Warcraft III.exe (1.31.1 x86)
   Default (no args): manual attach into a running game that is already INSIDE a match (unchanged behaviour).
   v8.20 (match-scoped):
     --launch [extra args...] : start x86\Warcraft III.exe with working directory x86\ (extra args forwarded), then stay in
                                the background (no window) until the game exits. wc3_inv18.dll is NOT injected at start:
                                it is injected only when our JASS writes CustomMapData\wc3inv18_match.pld (2 s after a match
                                really started) and the marker is newer than the game process. The DLL unloads itself at
                                match end; the next match marker injects it again.
     --watch                  : same marker rule for every Warcraft III.exe (x86) the user starts directly.
   Log: wc3_inv18\wc3_inv18_attach.log (next to this exe). DLL log: x86\wc3_inv18.log.
   No DLL is placed into x86\ (x86\ stays stock -> Custom Game map list works). */
#include <windows.h>
#include <tlhelp32.h>
#include <stdio.h>
#include <wchar.h>
#include <string.h>
#include <stdarg.h>
#include <shlobj.h>
#include <stdlib.h>

#define MAX_PIDS 64

static FILE *g_alog; static int g_console = 1;
static void alog_open(void) {
    wchar_t p[MAX_PATH]; GetModuleFileNameW(NULL, p, MAX_PATH);
    wchar_t *sl = wcsrchr(p, L'\\'); if (sl) sl[1] = 0; else p[0] = 0;
    wcscat(p, L"wc3_inv18_attach.log");
    WIN32_FILE_ATTRIBUTE_DATA fa; DWORD sz = 0;
    if (GetFileAttributesExW(p, GetFileExInfoStandard, &fa)) sz = fa.nFileSizeLow;
    g_alog = _wfopen(p, sz > (1u << 20) ? L"w" : L"a");
}
/* console (when there is one) + wc3_inv18_attach.log with a local timestamp */
static void out(const char *fmt, ...) {
    va_list ap;
    if (g_console) { va_start(ap, fmt); vprintf(fmt, ap); va_end(ap); fflush(stdout); }
    if (g_alog) {
        SYSTEMTIME t; GetLocalTime(&t);
        fprintf(g_alog, "[%04d-%02d-%02d %02d:%02d:%02d.%03d] ", t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond, t.wMilliseconds);
        va_start(ap, fmt); vfprintf(g_alog, fmt, ap); va_end(ap);
        fflush(g_alog);
    }
}

static DWORD find_wc3_pid(void) {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snap == INVALID_HANDLE_VALUE) return 0;
    PROCESSENTRY32W pe; pe.dwSize = sizeof pe;
    DWORD pid = 0;
    if (Process32FirstW(snap, &pe)) {
        do {
            if (_wcsicmp(pe.szExeFile, L"Warcraft III.exe") == 0) {
                pid = pe.th32ProcessID;
                break;
            }
        } while (Process32NextW(snap, &pe));
    }
    CloseHandle(snap);
    return pid;
}

/* all Warcraft III.exe PIDs */
static int list_wc3_pids(DWORD *out, int max) {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snap == INVALID_HANDLE_VALUE) return 0;
    PROCESSENTRY32W pe; pe.dwSize = sizeof pe;
    int n = 0;
    if (Process32FirstW(snap, &pe)) {
        do {
            if (_wcsicmp(pe.szExeFile, L"Warcraft III.exe") == 0 && n < max) out[n++] = pe.th32ProcessID;
        } while (Process32NextW(snap, &pe));
    }
    CloseHandle(snap);
    return n;
}

/* 1 = module list read OK (found set), 0 = could not read (process still starting / exiting) */
static int module_loaded(DWORD pid, const wchar_t *dll_name, int *found) {
    *found = 0;
    for (int tries = 0; tries < 5; tries++) {
        HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid);
        if (snap != INVALID_HANDLE_VALUE) {
            MODULEENTRY32W me; me.dwSize = sizeof me;
            int any = 0;
            if (Module32FirstW(snap, &me)) {
                do {
                    any = 1;
                    if (_wcsicmp(me.szModule, dll_name) == 0) { *found = 1; break; }
                } while (Module32NextW(snap, &me));
            }
            CloseHandle(snap);
            if (any) return 1;
        }
        Sleep(200);
    }
    return 0;
}

static int is_already_loaded(DWORD pid, const wchar_t *dll_name) {
    int found = 0;
    module_loaded(pid, dll_name, &found);
    return found;
}

/* x86 check: on a 64-bit OS a 32-bit process is WOW64; on a 32-bit OS every process is 32-bit. */
static int is_x86_process(HANDLE proc) {
    typedef BOOL (WINAPI *iswow_t)(HANDLE, PBOOL);
    typedef void (WINAPI *nsi_t)(LPSYSTEM_INFO);
    HMODULE k = GetModuleHandleW(L"kernel32.dll");
    nsi_t nsi = (nsi_t)(void *)GetProcAddress(k, "GetNativeSystemInfo");
    iswow_t iswow = (iswow_t)(void *)GetProcAddress(k, "IsWow64Process");
    SYSTEM_INFO si; memset(&si, 0, sizeof si);
    if (nsi) nsi(&si); else GetSystemInfo(&si);
    if (si.wProcessorArchitecture == PROCESSOR_ARCHITECTURE_INTEL) return 1;
    if (!iswow) return 1;
    BOOL wow = FALSE;
    if (!iswow(proc, &wow)) return 1;
    return wow ? 1 : 0;
}

static void dll_path_of_self(wchar_t *dll_path) {
    GetModuleFileNameW(NULL, dll_path, MAX_PATH);
    wchar_t *sl = wcsrchr(dll_path, L'\\');
    if (sl) sl[1] = 0;
    wcscat(dll_path, L"wc3_inv18.dll");
}

/* Inject wc3_inv18.dll into pid. Returns 1 on success, 0 on failure. quiet = fewer messages. */
static int inject_dll(DWORD pid, const wchar_t *dll_path, int quiet) {
    HANDLE proc = OpenProcess(PROCESS_CREATE_THREAD | PROCESS_QUERY_INFORMATION |
                              PROCESS_VM_OPERATION | PROCESS_VM_WRITE | PROCESS_VM_READ,
                              FALSE, pid);
    if (!proc) {
        out("[LOI] Khong mo duoc tien trinh game PID %lu (error %lu). Thu chay bang quyen Administrator.\n",
               (unsigned long)pid, (unsigned long)GetLastError());
        return 0;
    }
    if (!is_x86_process(proc)) {
        if (!quiet) out("[BO QUA] PID %lu khong phai Warcraft III ban 32-bit (x86).\n", (unsigned long)pid);
        CloseHandle(proc);
        return 0;
    }
    SIZE_T bytes = (wcslen(dll_path) + 1) * sizeof(wchar_t);
    LPVOID mem = VirtualAllocEx(proc, NULL, bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!mem) {
        out("[LOI] VirtualAllocEx that bai (error %lu).\n", (unsigned long)GetLastError());
        CloseHandle(proc);
        return 0;
    }
    if (!WriteProcessMemory(proc, mem, dll_path, bytes, NULL)) {
        out("[LOI] WriteProcessMemory that bai (error %lu).\n", (unsigned long)GetLastError());
        VirtualFreeEx(proc, mem, 0, MEM_RELEASE);
        CloseHandle(proc);
        return 0;
    }
    LPTHREAD_START_ROUTINE load_lib = (LPTHREAD_START_ROUTINE)(void *)GetProcAddress(
        GetModuleHandleW(L"kernel32.dll"), "LoadLibraryW");
    HANDLE th = CreateRemoteThread(proc, NULL, 0, load_lib, mem, 0, NULL);
    if (!th) {
        out("[LOI] CreateRemoteThread that bai (error %lu). Thu chay bang quyen Administrator.\n",
               (unsigned long)GetLastError());
        VirtualFreeEx(proc, mem, 0, MEM_RELEASE);
        CloseHandle(proc);
        return 0;
    }
    WaitForSingleObject(th, 10000);
    DWORD exit_code = 0;
    GetExitCodeThread(th, &exit_code);
    CloseHandle(th);
    VirtualFreeEx(proc, mem, 0, MEM_RELEASE);
    CloseHandle(proc);
    if (!exit_code) {
        out("[LOI] LoadLibraryW tra ve 0 (khong nap duoc wc3_inv18.dll) trong PID %lu.\n", (unsigned long)pid);
        return 0;
    }
    out("[OK] Da nap wc3_inv18.dll vao PID %lu (module base 0x%08lX)\n", (unsigned long)pid, (unsigned long)exit_code);
    return 1;
}

/* ---------------- manual attach (default, unchanged) ---------------- */
static int manual_attach(const wchar_t *dll_path) {
    out("============================================================\n");
    out("  WC3 INV18 ATTACH - Kich hoat tui do 18 o (1.31.1 x86)\n");
    out("============================================================\n\n");

    DWORD pid = find_wc3_pid();
    if (!pid) {
        out("[LOI] Khong thay Warcraft III.exe dang chay.\n");
        out("      Hay mo game, vao han ben trong tran Custom Game, roi chay lai file nay.\n");
        out("      (v8.20: Play_WC3_Inv18.bat / AutoAttach_WC3_Inv18.bat tu nap DLL 2 giay sau khi tran bat dau.)\n");
        system("pause");
        return 1;
    }
    out("[OK] Tim thay Warcraft III.exe (PID %lu)\n", (unsigned long)pid);

    if (is_already_loaded(pid, L"wc3_inv18.dll")) {
        out("[OK] wc3_inv18.dll da duoc nap san trong game roi!\n");
        out("     v8.20: DLL tu go ra khi het tran; tran sau can chay lai file nay (hoac dung Play_WC3_Inv18.bat).\n");
        Sleep(2500);
        return 0;
    }

    HANDLE proc = OpenProcess(PROCESS_CREATE_THREAD | PROCESS_QUERY_INFORMATION |
                              PROCESS_VM_OPERATION | PROCESS_VM_WRITE | PROCESS_VM_READ,
                              FALSE, pid);
    if (!proc) {
        out("[LOI] Khong mo duoc tien trinh game (error %lu). Thu chay bang quyen Administrator.\n",
               (unsigned long)GetLastError());
        system("pause");
        return 1;
    }

    SIZE_T bytes = (wcslen(dll_path) + 1) * sizeof(wchar_t);
    LPVOID mem = VirtualAllocEx(proc, NULL, bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!mem) {
        out("[LOI] VirtualAllocEx that bai (error %lu).\n", (unsigned long)GetLastError());
        CloseHandle(proc);
        system("pause");
        return 1;
    }

    if (!WriteProcessMemory(proc, mem, dll_path, bytes, NULL)) {
        out("[LOI] WriteProcessMemory that bai (error %lu).\n", (unsigned long)GetLastError());
        VirtualFreeEx(proc, mem, 0, MEM_RELEASE);
        CloseHandle(proc);
        system("pause");
        return 1;
    }

    LPTHREAD_START_ROUTINE load_lib = (LPTHREAD_START_ROUTINE)(void *)GetProcAddress(
        GetModuleHandleW(L"kernel32.dll"), "LoadLibraryW");
    HANDLE th = CreateRemoteThread(proc, NULL, 0, load_lib, mem, 0, NULL);
    if (!th) {
        out("[LOI] CreateRemoteThread that bai (error %lu). Thu chay bang quyen Administrator.\n",
               (unsigned long)GetLastError());
        VirtualFreeEx(proc, mem, 0, MEM_RELEASE);
        CloseHandle(proc);
        system("pause");
        return 1;
    }

    WaitForSingleObject(th, 5000);
    DWORD exit_code = 0;
    GetExitCodeThread(th, &exit_code);
    CloseHandle(th);
    VirtualFreeEx(proc, mem, 0, MEM_RELEASE);
    CloseHandle(proc);

    if (!exit_code) {
        out("[LOI] LoadLibraryW tra ve 0 (khong nap duoc wc3_inv18.dll).\n");
        system("pause");
        return 1;
    }

    out("[OK] Da nap wc3_inv18.dll thanh cong! (module base 0x%08lX)\n", (unsigned long)exit_code);
    out("     Tui do 18 o dang tu dong kich hoat (nghe tieng bip la xong).\n");
    out("     Trong game: bam F6 / go -bag / bam nut 'Tui +12' de mo 12 o mo rong.\n");
    out("     (v8.20: DLL chi hoat dong trong tran: neu chua vao tran DLL tu go ra sau ~8 giay; het tran DLL tu go ra.\n");
    out("      Log DLL: x86\\wc3_inv18.log, log nap: wc3_inv18\\wc3_inv18_attach.log)\n");
    Sleep(2500);
    return 0;
}

/* ---------------- helpers for --launch / --watch ---------------- */
static int file_exists_w(const wchar_t *p) {
    DWORD a = GetFileAttributesW(p);
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

static void dir_of(const wchar_t *path, wchar_t *dir) {
    wcscpy(dir, path);
    wchar_t *sl = wcsrchr(dir, L'\\');
    if (sl) *sl = 0; else dir[0] = 0;
}

static void full_path(const wchar_t *in, wchar_t *out) {
    if (!GetFullPathNameW(in, MAX_PATH, out, NULL)) wcscpy(out, in);
}

/* locate <root>\x86\Warcraft III.exe: parent of wc3_inv18\ (attach exe dir), then current dir */
static int locate_wc3_exe(wchar_t *exe, wchar_t *x86dir) {
    wchar_t self[MAX_PATH], selfdir[MAX_PATH], cand[MAX_PATH], cwd[MAX_PATH];
    GetModuleFileNameW(NULL, self, MAX_PATH);
    dir_of(self, selfdir);
    GetCurrentDirectoryW(MAX_PATH, cwd);
    const wchar_t *bases[2] = { selfdir, cwd };
    for (int i = 0; i < 2; i++) {
        _snwprintf(cand, MAX_PATH, L"%ls\\..\\x86\\Warcraft III.exe", bases[i]); cand[MAX_PATH - 1] = 0;
        full_path(cand, exe);
        if (file_exists_w(exe)) { dir_of(exe, x86dir); return 1; }
        _snwprintf(cand, MAX_PATH, L"%ls\\x86\\Warcraft III.exe", bases[i]); cand[MAX_PATH - 1] = 0;
        full_path(cand, exe);
        if (file_exists_w(exe)) { dir_of(exe, x86dir); return 1; }
        /* started from inside x86\ */
        _snwprintf(cand, MAX_PATH, L"%ls\\Warcraft III.exe", bases[i]); cand[MAX_PATH - 1] = 0;
        full_path(cand, exe);
        if (file_exists_w(exe)) {
            wchar_t d[MAX_PATH]; dir_of(exe, d);
            const wchar_t *leaf = wcsrchr(d, L'\\');
            if (leaf && _wcsicmp(leaf + 1, L"x86") == 0) { wcscpy(x86dir, d); return 1; }
        }
    }
    return 0;
}




/* ---------------- v8.20: match marker ---------------- */
#define MARKER L"wc3inv18_match.pld"
static wchar_t g_mk[3][MAX_PATH]; static int g_nmk;
static void marker_init(const wchar_t *x86dir) {
    static const GUID FID_Docs = { 0xFDD39AD0, 0x238F, 0x46AF, { 0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7 } };
    PWSTR docs = NULL; g_nmk = 0;
    if (SHGetKnownFolderPath(&FID_Docs, 0, NULL, &docs) == S_OK && docs) {
        _snwprintf(g_mk[g_nmk], MAX_PATH - 1, L"%ls\\Warcraft III\\CustomMapData\\" MARKER, docs); g_mk[g_nmk][MAX_PATH - 1] = 0; g_nmk++;
        CoTaskMemFree(docs);
    }
    if (x86dir && x86dir[0]) {
        _snwprintf(g_mk[g_nmk], MAX_PATH - 1, L"%ls\\CustomMapData\\" MARKER, x86dir); g_mk[g_nmk][MAX_PATH - 1] = 0; g_nmk++;
        wchar_t root[MAX_PATH]; wcscpy(root, x86dir); wchar_t *sl = wcsrchr(root, L'\\');
        if (sl) { *sl = 0; _snwprintf(g_mk[g_nmk], MAX_PATH - 1, L"%ls\\CustomMapData\\" MARKER, root); g_mk[g_nmk][MAX_PATH - 1] = 0; g_nmk++; }
    }
    for (int i = 0; i < g_nmk; i++) out("[..] Marker tran: %ls\n", g_mk[i]);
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
static ULONGLONG proc_ctime(HANDLE h) {
    FILETIME c, e, k, u;
    if (!GetProcessTimes(h, &c, &e, &k, &u)) return 0;
    return ((ULONGLONG)c.dwHighDateTime << 32) | c.dwLowDateTime;
}
typedef struct { DWORD pid; ULONGLONG ctime; ULONGLONG handled; int injected; } gproc_t;
/* one poll for one game process: inject when a marker newer than the process and than the last handled marker exists */
static void poll_game(gproc_t *g, ULONGLONG m, const wchar_t *dll_path) {
    if (!m || m <= g->ctime || m <= g->handled) return;
    g->handled = m;
    int found = 0;
    if (module_loaded(g->pid, L"wc3_inv18.dll", &found) && found) {
        out("[..] PID %lu: marker tran moi nhung wc3_inv18.dll van con nap (DLL tu xu ly tran nay).\n", (unsigned long)g->pid);
        return;
    }
    out("[..] PID %lu: tran dang chay (marker moi) -> nap wc3_inv18.dll\n", (unsigned long)g->pid);
    if (inject_dll(g->pid, dll_path, 0)) { g->injected++; out("[OK] PID %lu: lan nap thu %d trong phien game nay.\n", (unsigned long)g->pid, g->injected); }
}

/* ======================= v8.21: shell launch (game is NOT a child of this exe) =======================
   v8.20 --launch created Warcraft III.exe with CreateProcessW, so the game was a child of wc3_inv18_attach.exe
   (and this exe then called FreeConsole). On the user's PC that crashed with 0xC0000005 ~10 s after start,
   while --watch (game started by Explorer / the user's shortcut) worked. v8.21 asks the running Explorer shell
   to start the game (IShellWindows -> desktop -> IShellDispatch2::ShellExecute, then explorer.exe "<file>"),
   reusing the arguments of the user's own shortcut to this install when one is found, and then watches the
   game exactly like --watch (marker rule). */
#include <shlguid.h>
#include <exdisp.h>
#include <shldisp.h>
#include <servprov.h>

static wchar_t g_exe[MAX_PATH], g_x86[MAX_PATH], g_root[MAX_PATH];

static void norm_path(const wchar_t *in, wchar_t *out) {
    wchar_t tmp[MAX_PATH * 2], full[MAX_PATH * 2];
    ExpandEnvironmentStringsW(in, tmp, MAX_PATH * 2);
    if (!GetFullPathNameW(tmp, MAX_PATH * 2, full, NULL)) wcscpy(full, tmp);
    for (wchar_t *p = full; *p; p++) if (*p == L'/') *p = L'\\';
    size_t n = wcslen(full);
    while (n > 3 && full[n - 1] == L'\\') full[--n] = 0;
    wcsncpy(out, full, MAX_PATH - 1); out[MAX_PATH - 1] = 0;
}
static int same_path(const wchar_t *a, const wchar_t *b) {
    wchar_t na[MAX_PATH], nb[MAX_PATH];
    if (!a || !b || !a[0] || !b[0]) return 0;
    norm_path(a, na); norm_path(b, nb);
    return _wcsicmp(na, nb) == 0;
}
static int dir_exists_w(const wchar_t *p) {
    DWORD a = GetFileAttributesW(p);
    return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY);
}

/* full image path of a process ("" if it cannot be read) */
static int process_image(DWORD pid, wchar_t *img) {
    img[0] = 0;
    HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    if (!h) return 0;
    DWORD n = MAX_PATH;
    int ok = QueryFullProcessImageNameW(h, 0, img, &n) ? 1 : 0;
    CloseHandle(h);
    if (!ok) img[0] = 0;
    return ok;
}
static DWORD parent_pid_of(DWORD pid) {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snap == INVALID_HANDLE_VALUE) return 0;
    PROCESSENTRY32W pe; pe.dwSize = sizeof pe; DWORD pp = 0;
    if (Process32FirstW(snap, &pe)) do { if (pe.th32ProcessID == pid) { pp = pe.th32ParentProcessID; break; } } while (Process32NextW(snap, &pe));
    CloseHandle(snap);
    return pp;
}
/* Warcraft III.exe processes whose image is THIS install's x86\Warcraft III.exe */
static int list_install_pids(DWORD *outp, int max) {
    DWORD all[MAX_PIDS * 2];
    int n = list_wc3_pids(all, MAX_PIDS * 2), k = 0;
    for (int i = 0; i < n && k < max; i++) {
        wchar_t img[MAX_PATH];
        if (process_image(all[i], img) && same_path(img, g_exe)) outp[k++] = all[i];
    }
    return k;
}
static int pid_in(const DWORD *a, int n, DWORD p) { for (int i = 0; i < n; i++) if (a[i] == p) return 1; return 0; }

/* ---------------- .lnk reader (MS-SHLLINK), no COM needed ---------------- */
typedef struct {
    wchar_t path[MAX_PATH];
    wchar_t target[MAX_PATH];
    wchar_t args[2048];
    wchar_t wdir[MAX_PATH];
    DWORD flags;
    int show;
} lnk_t;

static unsigned rd16(const unsigned char *b) { return b[0] | (b[1] << 8); }
static DWORD rd32(const unsigned char *b) { return (DWORD)b[0] | ((DWORD)b[1] << 8) | ((DWORD)b[2] << 16) | ((DWORD)b[3] << 24); }

static void ansi_to_w(const unsigned char *s, size_t n, wchar_t *out, int cap) {
    int k = MultiByteToWideChar(CP_ACP, 0, (const char *)s, (int)n, out, cap - 1);
    if (k < 0) k = 0;
    out[k] = 0;
}
/* read a NUL-terminated string at absolute offset o (bounds checked) */
static void zstr_a(const unsigned char *b, size_t len, size_t o, wchar_t *out, int cap) {
    out[0] = 0; if (o >= len) return;
    size_t e = o; while (e < len && b[e]) e++;
    ansi_to_w(b + o, e - o, out, cap);
}
static void zstr_w(const unsigned char *b, size_t len, size_t o, wchar_t *out, int cap) {
    out[0] = 0; int k = 0;
    while (o + 1 < len && k < cap - 1) { unsigned c = rd16(b + o); if (!c) break; out[k++] = (wchar_t)c; o += 2; }
    out[k] = 0;
}

int parse_lnk_file(const wchar_t *path, lnk_t *L);   /* exposed for the unit test build */
int parse_lnk_file(const wchar_t *path, lnk_t *L) {
    memset(L, 0, sizeof *L);
    wcsncpy(L->path, path, MAX_PATH - 1);
    HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, OPEN_EXISTING, 0, NULL);
    if (f == INVALID_HANDLE_VALUE) return 0;
    DWORD len = GetFileSize(f, NULL), got = 0;
    if (len < 0x4C || len > (4u << 20)) { CloseHandle(f); return 0; }
    unsigned char *b = (unsigned char *)malloc(len);
    if (!b) { CloseHandle(f); return 0; }
    int okr = ReadFile(f, b, len, &got, NULL) && got == len;
    CloseHandle(f);
    static const unsigned char clsid[16] = { 0x01,0x14,0x02,0x00,0x00,0x00,0x00,0x00,0xC0,0x00,0x00,0x00,0x00,0x00,0x00,0x46 };
    if (!okr || rd32(b) != 0x4C || memcmp(b + 4, clsid, 16) != 0) { free(b); return 0; }
    DWORD fl = rd32(b + 0x14);
    L->flags = fl; L->show = (int)rd32(b + 0x3C);
    size_t o = 0x4C;
    if (fl & 0x1) { if (o + 2 > len) goto bad; o += 2 + rd16(b + o); }
    wchar_t local[MAX_PATH] = L"", rel[MAX_PATH] = L"", env[MAX_PATH] = L"";
    if (fl & 0x2) {
        if (o + 0x1C > len) goto bad;
        DWORD lsz = rd32(b + o), hsz = rd32(b + o + 4), lif = rd32(b + o + 8);
        if (lsz < 0x1C || o + lsz > len) goto bad;
        if (lif & 0x1) {
            DWORD lbp = rd32(b + o + 16);
            if (lbp) zstr_a(b, o + lsz, o + lbp, local, MAX_PATH);
            if (hsz >= 0x24 && o + 0x24 <= len) {
                DWORD lbpw = rd32(b + o + 28);
                wchar_t lw[MAX_PATH];
                if (lbpw) { zstr_w(b, o + lsz, o + lbpw, lw, MAX_PATH); if (lw[0]) wcscpy(local, lw); }
            }
        }
        o += lsz;
    }
    int uni = (fl & 0x80) != 0;
    static const DWORD bits[5] = { 0x4, 0x8, 0x10, 0x20, 0x40 };
    for (int i = 0; i < 5; i++) {
        if (!(fl & bits[i])) continue;
        if (o + 2 > len) goto bad;
        unsigned n = rd16(b + o); o += 2;
        size_t bytes = uni ? n * 2 : n;
        if (o + bytes > len) goto bad;
        wchar_t tmp[2048];
        if (uni) { unsigned k = n < 2047 ? n : 2047; for (unsigned j = 0; j < k; j++) tmp[j] = (wchar_t)rd16(b + o + j * 2); tmp[k] = 0; }
        else ansi_to_w(b + o, n < 2047 ? n : 2047, tmp, 2048);
        if (bits[i] == 0x8) wcsncpy(rel, tmp, MAX_PATH - 1);
        else if (bits[i] == 0x10) wcsncpy(L->wdir, tmp, MAX_PATH - 1);
        else if (bits[i] == 0x20) wcsncpy(L->args, tmp, 2047);
        o += bytes;
    }
    /* extra data blocks: EnvironmentVariableDataBlock (0xA0000001) */
    while (o + 8 <= len) {
        DWORD bs = rd32(b + o), sig = rd32(b + o + 4);
        if (bs < 8 || o + bs > len) break;
        if (sig == 0xA0000001 && bs >= 8 + 260 + 520) {
            wchar_t ew[MAX_PATH];
            zstr_w(b, o + bs, o + 8 + 260, ew, MAX_PATH);
            if (!ew[0]) zstr_a(b, o + bs, o + 8, ew, MAX_PATH);
            wcscpy(env, ew);
        }
        o += bs;
    }
    /* target: local base path, else relative path resolved against the .lnk folder, else environment path */
    if (local[0]) wcscpy(L->target, local);
    if ((!L->target[0] || GetFileAttributesW(L->target) == INVALID_FILE_ATTRIBUTES) && rel[0]) {
        wchar_t d[MAX_PATH], c[MAX_PATH * 2];
        dir_of(path, d);
        _snwprintf(c, MAX_PATH * 2 - 1, L"%ls\\%ls", d, rel); c[MAX_PATH * 2 - 1] = 0;
        wchar_t nf[MAX_PATH]; norm_path(c, nf);
        if (!L->target[0] || GetFileAttributesW(nf) != INVALID_FILE_ATTRIBUTES) wcscpy(L->target, nf);
    }
    if (env[0] && (!L->target[0] || wcschr(L->target, L'%'))) {
        wchar_t ex[MAX_PATH]; ExpandEnvironmentStringsW(env, ex, MAX_PATH); wcscpy(L->target, ex);
    }
    if (wcschr(L->target, L'%')) { wchar_t ex[MAX_PATH]; ExpandEnvironmentStringsW(L->target, ex, MAX_PATH); wcscpy(L->target, ex); }
    if (wcschr(L->wdir, L'%')) { wchar_t ex[MAX_PATH]; ExpandEnvironmentStringsW(L->wdir, ex, MAX_PATH); wcscpy(L->wdir, ex); }
    free(b);
    return L->target[0] != 0;
bad:
    free(b);
    return 0;
}

static void log_lnk_flags(const lnk_t *L) {
    out("     Shortcut flags 0x%08lX:%ls%ls%ls%ls\n", (unsigned long)L->flags,
        (L->flags & 0x00002000) ? L" RunAsUser(0x2000)" : L"",
        (L->flags & 0x00080000) ? L" EnableTargetMetadata(0x80000, khong phai RunAsUser)" : L"",
        (L->flags & 0x00000400) ? L" RunInSeparateProcess(0x400)" : L"",
        (L->flags & 0x00020000) ? L" RunWithShimLayer(0x20000)" : L"");
}

#define MAX_LNK 64
static lnk_t g_found[MAX_LNK]; static int g_nfound;

static void scan_lnk_dir(const wchar_t *dir, int depth) {
    if (!dir || !dir[0] || depth > 5 || !dir_exists_w(dir)) return;
    wchar_t pat[MAX_PATH];
    _snwprintf(pat, MAX_PATH - 1, L"%ls\\*", dir); pat[MAX_PATH - 1] = 0;
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW(pat, &fd);
    if (h == INVALID_HANDLE_VALUE) return;
    do {
        if (!wcscmp(fd.cFileName, L".") || !wcscmp(fd.cFileName, L"..")) continue;
        wchar_t p[MAX_PATH];
        _snwprintf(p, MAX_PATH - 1, L"%ls\\%ls", dir, fd.cFileName); p[MAX_PATH - 1] = 0;
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) {
            if (fd.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT) continue;
            scan_lnk_dir(p, depth + 1);
            continue;
        }
        size_t n = wcslen(fd.cFileName);
        if (n < 5 || _wcsicmp(fd.cFileName + n - 4, L".lnk") != 0) continue;
        if (!_wcsicmp(fd.cFileName, L"wc3_inv18_launch.lnk")) continue;   /* our own generated shortcut */
        lnk_t L;
        if (!parse_lnk_file(p, &L)) continue;
        if (!same_path(L.target, g_exe)) continue;
        int dup = 0;
        for (int i = 0; i < g_nfound; i++) if (same_path(g_found[i].path, p)) dup = 1;
        if (!dup && g_nfound < MAX_LNK) g_found[g_nfound++] = L;
    } while (FindNextFileW(h, &fd));
    FindClose(h);
}

static void folder_path(int csidl, wchar_t *out) {
    out[0] = 0;
    SHGetFolderPathW(NULL, csidl, NULL, SHGFP_TYPE_CURRENT, out);
}

/* find shortcuts to this install's x86\Warcraft III.exe: Desktop (user + public + OneDrive), Start Menu, game root.
   Returns index of the chosen shortcut (prefer one that has arguments, newest first), or -1. */
static int find_user_shortcut(void) {
    wchar_t d[MAX_PATH];
    g_nfound = 0;
    folder_path(CSIDL_DESKTOPDIRECTORY, d); scan_lnk_dir(d, 0);
    folder_path(CSIDL_COMMON_DESKTOPDIRECTORY, d); scan_lnk_dir(d, 0);
    DWORD n = GetEnvironmentVariableW(L"OneDrive", d, MAX_PATH);
    if (n && n + 9 <= MAX_PATH) { wcscat(d, L"\\Desktop"); scan_lnk_dir(d, 0); }   /* room for "\\\\Desktop" + NUL */
    folder_path(CSIDL_PROGRAMS, d); scan_lnk_dir(d, 0);
    folder_path(CSIDL_COMMON_PROGRAMS, d); scan_lnk_dir(d, 0);
    scan_lnk_dir(g_root, 1);
    int best = -1;
    for (int i = 0; i < g_nfound; i++) {
        out("[..] Shortcut tro toi game nay: %ls | args: %ls | workdir: %ls\n", g_found[i].path,
            g_found[i].args[0] ? g_found[i].args : L"(khong co)", g_found[i].wdir[0] ? g_found[i].wdir : L"(mac dinh)");
        if (best < 0) { best = i; continue; }
        int a = g_found[i].args[0] != 0, b = g_found[best].args[0] != 0;
        if (a != b) { if (a) best = i; continue; }
        WIN32_FILE_ATTRIBUTE_DATA fa, fb;
        if (GetFileAttributesExW(g_found[i].path, GetFileExInfoStandard, &fa) && GetFileAttributesExW(g_found[best].path, GetFileExInfoStandard, &fb)
            && CompareFileTime(&fa.ftLastWriteTime, &fb.ftLastWriteTime) > 0) best = i;
    }
    if (!g_nfound) out("[..] Khong thay shortcut .lnk nao tro toi %ls (Desktop / Start Menu / thu muc goc game).\n", g_exe);
    return best;
}

/* write a shortcut (used when arguments must be passed through Explorer, which cannot take parameters itself) */
static int write_lnk(const wchar_t *lnk, const wchar_t *target, const wchar_t *args, const wchar_t *wdir, int show) {
    IShellLinkW *sl = NULL; IPersistFile *pf = NULL; int ok = 0;
    HRESULT hr = CoCreateInstance(&CLSID_ShellLink, NULL, CLSCTX_INPROC_SERVER, &IID_IShellLinkW, (void **)&sl);
    if (FAILED(hr) || !sl) { out("[..] CoCreateInstance(ShellLink) hr=0x%08lX\n", (unsigned long)hr); return 0; }
    sl->lpVtbl->SetPath(sl, target);
    sl->lpVtbl->SetArguments(sl, args ? args : L"");
    if (wdir && wdir[0]) sl->lpVtbl->SetWorkingDirectory(sl, wdir);
    sl->lpVtbl->SetShowCmd(sl, show ? show : SW_SHOWNORMAL);
    if (SUCCEEDED(sl->lpVtbl->QueryInterface(sl, &IID_IPersistFile, (void **)&pf)) && pf) {
        hr = pf->lpVtbl->Save(pf, lnk, TRUE);
        ok = SUCCEEDED(hr) && file_exists_w(lnk);
        if (!ok) out("[..] IPersistFile::Save hr=0x%08lX\n", (unsigned long)hr);
        pf->lpVtbl->Release(pf);
    }
    sl->lpVtbl->Release(sl);
    return ok;
}

/* ---- method 1: ask the desktop shell (Explorer) to ShellExecute ---- */
static VARIANT v_bstr(const wchar_t *s) { VARIANT v; memset(&v, 0, sizeof v); v.vt = VT_BSTR; v.bstrVal = SysAllocString(s ? s : L""); return v; }
static void v_free(VARIANT *v) { if (v->vt == VT_BSTR && v->bstrVal) SysFreeString(v->bstrVal); }
static int shell_dispatch_execute(const wchar_t *file, const wchar_t *args, const wchar_t *dir) {
    IShellWindows *psw = NULL; IDispatch *pd = NULL, *pdv = NULL, *pda = NULL;
    IServiceProvider *psp = NULL; IShellBrowser *psb = NULL; IShellView *psv = NULL;
    IShellFolderViewDual *pfvd = NULL; IShellDispatch2 *psd = NULL;
    int ok = 0; HRESULT hr;
    hr = CoCreateInstance(&CLSID_ShellWindows, NULL, CLSCTX_LOCAL_SERVER, &IID_IShellWindows, (void **)&psw);
    if (FAILED(hr) || !psw) { out("[..] IShellWindows khong dung duoc (hr=0x%08lX)\n", (unsigned long)hr); goto done; }
    {
        VARIANT ve; memset(&ve, 0, sizeof ve); LONG hwnd = 0;
        hr = psw->lpVtbl->FindWindowSW(psw, &ve, &ve, SWC_DESKTOP, &hwnd, SWFO_NEEDDISPATCH, &pd);
        if (FAILED(hr) || !pd) { out("[..] FindWindowSW(SWC_DESKTOP) hr=0x%08lX (Explorer desktop chua chay?)\n", (unsigned long)hr); goto done; }
    }
    hr = pd->lpVtbl->QueryInterface(pd, &IID_IServiceProvider, (void **)&psp);
    if (FAILED(hr) || !psp) { out("[..] desktop IServiceProvider hr=0x%08lX\n", (unsigned long)hr); goto done; }
    hr = psp->lpVtbl->QueryService(psp, &SID_STopLevelBrowser, &IID_IShellBrowser, (void **)&psb);
    if (FAILED(hr) || !psb) { out("[..] SID_STopLevelBrowser hr=0x%08lX\n", (unsigned long)hr); goto done; }
    hr = psb->lpVtbl->QueryActiveShellView(psb, &psv);
    if (FAILED(hr) || !psv) { out("[..] QueryActiveShellView hr=0x%08lX\n", (unsigned long)hr); goto done; }
    hr = psv->lpVtbl->GetItemObject(psv, SVGIO_BACKGROUND, &IID_IDispatch, (void **)&pdv);
    if (FAILED(hr) || !pdv) { out("[..] GetItemObject hr=0x%08lX\n", (unsigned long)hr); goto done; }
    hr = pdv->lpVtbl->QueryInterface(pdv, &IID_IShellFolderViewDual, (void **)&pfvd);
    if (FAILED(hr) || !pfvd) { out("[..] IShellFolderViewDual hr=0x%08lX\n", (unsigned long)hr); goto done; }
    hr = pfvd->lpVtbl->get_Application(pfvd, &pda);
    if (FAILED(hr) || !pda) { out("[..] FolderView Application hr=0x%08lX\n", (unsigned long)hr); goto done; }
    hr = pda->lpVtbl->QueryInterface(pda, &IID_IShellDispatch2, (void **)&psd);
    if (FAILED(hr) || !psd) { out("[..] IShellDispatch2 hr=0x%08lX\n", (unsigned long)hr); goto done; }
    {
        BSTR bf = SysAllocString(file);
        VARIANT va = v_bstr(args), vd = v_bstr(dir), vo = v_bstr(L"open"), vs; memset(&vs, 0, sizeof vs); vs.vt = VT_I4; vs.lVal = SW_SHOWNORMAL;
        hr = psd->lpVtbl->ShellExecute(psd, bf, va, vd, vo, vs);
        SysFreeString(bf); v_free(&va); v_free(&vd); v_free(&vo);
        out("[..] IShellDispatch2::ShellExecute(\"%ls\", args=\"%ls\", dir=\"%ls\") hr=0x%08lX\n", file, args ? args : L"", dir ? dir : L"", (unsigned long)hr);
        ok = (hr == S_OK);   /* v8.21: S_FALSE (0x1) and any other non-S_OK result = not started */
        if (!ok && SUCCEEDED(hr)) out("[..] ShellExecute tra ve 0x%08lX (khong phai S_OK) -> coi nhu KHONG mo duoc.\n", (unsigned long)hr);
    }
done:
    if (psd) psd->lpVtbl->Release(psd);
    if (pda) pda->lpVtbl->Release(pda);
    if (pfvd) pfvd->lpVtbl->Release(pfvd);
    if (pdv) pdv->lpVtbl->Release(pdv);
    if (psv) psv->lpVtbl->Release(psv);
    if (psb) psb->lpVtbl->Release(psb);
    if (psp) psp->lpVtbl->Release(psp);
    if (pd) pd->lpVtbl->Release(pd);
    if (psw) psw->lpVtbl->Release(psw);
    return ok;
}

/* ---- method 2: explorer.exe "<file>" (the running Explorer opens it, like a double-click) ---- */
static int explorer_exe_open(const wchar_t *file) {
    wchar_t win[MAX_PATH], cmd[MAX_PATH * 2 + 32];
    GetWindowsDirectoryW(win, MAX_PATH);
    _snwprintf(cmd, MAX_PATH * 2 + 31, L"\"%ls\\explorer.exe\" \"%ls\"", win, file); cmd[MAX_PATH * 2 + 31] = 0;
    STARTUPINFOW si; PROCESS_INFORMATION pi; memset(&si, 0, sizeof si); si.cb = sizeof si; memset(&pi, 0, sizeof pi);
    if (!CreateProcessW(NULL, cmd, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
        out("[..] Khong chay duoc explorer.exe (error %lu)\n", (unsigned long)GetLastError());
        return 0;
    }
    CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
    out("[..] Da gui explorer.exe \"%ls\"\n", file);
    return 1;
}

/* wait up to ms for a NEW process of this install's exe (not in 'before'); returns pid or 0 */
static DWORD wait_new_game(const DWORD *before, int nb, int ms) {
    for (int t = 0;; t += 250) {
        DWORD now[MAX_PIDS]; int n = list_install_pids(now, MAX_PIDS);
        for (int i = 0; i < n; i++) if (!pid_in(before, nb, now[i])) return now[i];
        if (t + 250 > ms) break;
        Sleep(250);
    }
    return 0;
}

static void log_parent(DWORD pid) {
    DWORD pp = parent_pid_of(pid);
    wchar_t img[MAX_PATH]; process_image(pp, img);
    const wchar_t *leaf = wcsrchr(img, L'\\'); leaf = leaf ? leaf + 1 : img;
    out("[..] PID %lu: tien trinh cha = PID %lu (%ls)%ls\n", (unsigned long)pid, (unsigned long)pp, img[0] ? img : L"khong doc duoc",
        _wcsicmp(leaf, L"explorer.exe") == 0 ? L" -> Explorer, giong mo bang double-click" : L"");
    if (_wcsicmp(leaf, L"wc3_inv18_attach.exe") == 0) out("[CANH BAO] Game la tien trinh con cua wc3_inv18_attach.exe.\n");
}

/* v8.21: how long to wait for the game process after one start request before trying the next method */
#define LAUNCH_WAIT_MS 45000

/* single watcher per install for the background launch watcher and --watch.
   v8.21 review fixes: the watcher mutex is OWNED (WaitForSingleObject), so a waiter can block until the current
   watcher exits (or dies: WAIT_ABANDONED). A separate start lock serializes the "is the game running? -> ask
   Explorer to start it" section, so two Play invocations can never both start the game. --watch keeps a
   watch-mode mutex open while it runs (also while it waits), so --launch knows a watcher covering every
   future game exists. */
static HANDLE g_mutex;       /* owned watcher mutex, NULL if not owned */
static HANDLE g_busy;        /* watcher mutex handle kept open while another watcher owns it */
static HANDLE g_startlock;
static HANDLE g_watchflag;

static void install_obj_name(const wchar_t *prefix, wchar_t *nm) {
    wchar_t np[MAX_PATH]; unsigned h = 2166136261u;
    norm_path(g_exe, np);
    for (const wchar_t *p = np; *p; p++) { wchar_t c = *p; if (c >= L'A' && c <= L'Z') c = (wchar_t)(c + 32); h ^= (unsigned)c; h *= 16777619u; }
    _snwprintf(nm, 95, L"%ls_%08X", prefix, h); nm[95] = 0;
}
static void release_instance_mutex(void) {
    if (g_mutex) { ReleaseMutex(g_mutex); CloseHandle(g_mutex); g_mutex = NULL; }
    if (g_busy) { CloseHandle(g_busy); g_busy = NULL; }
}
static void release_start_lock(void) {
    if (g_startlock) { ReleaseMutex(g_startlock); CloseHandle(g_startlock); g_startlock = NULL; }
}
static int launch_fail(void) {
    release_start_lock();
    release_instance_mutex();
    return 1;
}
/* 1 = we own the watcher mutex now, 0 = another watcher owns it (handle kept in g_busy for wait_instance_mutex) */
static int take_instance_mutex(const wchar_t *kind) {
    wchar_t nm[96]; install_obj_name(L"Local\\WC3Inv18_AutoAttach", nm);
    HANDLE m = CreateMutexW(NULL, FALSE, nm);
    if (!m) { out("[CANH BAO] %ls: khong tao duoc mutex (%lu), van theo doi.\n", kind, (unsigned long)GetLastError()); return 1; }
    DWORD w = WaitForSingleObject(m, 0);
    if (w == WAIT_OBJECT_0 || w == WAIT_ABANDONED) { g_mutex = m; return 1; }
    out("[..] %ls: da co mot trinh theo doi wc3_inv18 dang chay cho ban game nay (%ls).\n", kind, nm);
    g_busy = m;
    return 0;
}
/* block until the watcher mutex is ours (after take_instance_mutex returned 0) */
static void wait_instance_mutex(const wchar_t *kind) {
    if (!g_busy) return;
    out("[..] %ls: cho trinh theo doi kia ket thuc de tu theo doi game...\n", kind);
    WaitForSingleObject(g_busy, INFINITE);   /* WAIT_ABANDONED also gives ownership */
    g_mutex = g_busy; g_busy = NULL;
}
static void acquire_start_lock(void) {
    wchar_t nm[96]; install_obj_name(L"Local\\WC3Inv18_LaunchStart", nm);
    g_startlock = CreateMutexW(NULL, FALSE, nm);
    if (g_startlock) {
        DWORD w = WaitForSingleObject(g_startlock, 300000);
        if (w != WAIT_OBJECT_0 && w != WAIT_ABANDONED) { CloseHandle(g_startlock); g_startlock = NULL; }
    }
}
static void mark_watch_mode(void) {
    wchar_t nm[96]; install_obj_name(L"Local\\WC3Inv18_WatchMode", nm);
    g_watchflag = CreateMutexW(NULL, FALSE, nm);   /* existence flag only, never waited on */
}
static int watch_mode_active(void) {
    wchar_t nm[96]; install_obj_name(L"Local\\WC3Inv18_WatchMode", nm);
    HANDLE h = OpenMutexW(SYNCHRONIZE, FALSE, nm);
    if (!h) return 0;
    CloseHandle(h);
    return 1;
}

/* command line tail after "--launch" */
static const wchar_t *launch_tail(void) {
    const wchar_t *rest = GetCommandLineW();
    while (*rest == L' ' || *rest == L'\t') rest++;
    if (*rest == L'"') { rest++; while (*rest && *rest != L'"') rest++; if (*rest) rest++; }
    else while (*rest && *rest != L' ' && *rest != L'\t') rest++;
    while (*rest == L' ' || *rest == L'\t') rest++;
    if (*rest == L'"') rest++;
    if (!_wcsnicmp(rest, L"--launch", 8)) rest += 8; else if (!_wcsnicmp(rest, L"/launch", 7)) rest += 7;
    if (*rest == L'"') rest++;
    while (*rest == L' ' || *rest == L'\t') rest++;
    return rest;
}

static int launch_mode(const wchar_t *dll_path) {
    out("[v8.21 --launch] WC3 INV18: mo game qua Explorer (game KHONG la tien trinh con cua launcher), DLL chi duoc nap khi tran da bat dau (marker JASS)\n");
    if (!locate_wc3_exe(g_exe, g_x86)) {
        out("[LOI] Khong thay x86\\Warcraft III.exe. Hay dat wc3_inv18\\ trong thu muc goc Warcraft III.\n");
        return 1;
    }
    dir_of(g_x86, g_root);
    out("[OK] Game: %ls\n", g_exe);
    out("[OK] Thu muc goc game: %ls\n", g_root);
    /* v8.21: if --watch (or another --launch) already watches this install, still open the game through Explorer
       (when it is not running) and then exit: the existing watcher does the marker-based injection. */
    int own_watch = take_instance_mutex(L"--launch");
    if (!own_watch) out("[..] --launch: trinh theo doi dang chay se lo viec nap DLL; --launch chi mo game (neu chua chay) roi thoat.\n");
    CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    marker_init(g_x86);

    /* explicit arguments: a dropped .lnk, --shortcut <lnk>, or game arguments that override the shortcut.
       Game arguments keep their original quoting (e.g. "C:\My Maps\Match.w3x" -windowmode window). */
    const wchar_t *rest = launch_tail();
    wchar_t explicit_lnk[MAX_PATH] = L"", override_args[2048] = L"";
    if (*rest) {
        wchar_t r[4096]; wcsncpy(r, rest, 4095); r[4095] = 0;
        size_t n = wcslen(r); while (n && (r[n - 1] == L' ' || r[n - 1] == L'\t')) r[--n] = 0;
        wchar_t *s = r; int shortcut_kw = 0, quoted = 0, tail_after = 0;
        if ((!_wcsnicmp(s, L"--shortcut", 10) && (s[10] == 0 || s[10] == L' ' || s[10] == L'\t')) ||
            (!_wcsnicmp(s, L"/shortcut", 9) && (s[9] == 0 || s[9] == L' ' || s[9] == L'\t'))) {
            shortcut_kw = 1;
            s = wcschr(s, L' '); { wchar_t *t = wcschr(r, L'\t'); if (!s || (t && t < s)) s = t; }
            if (s) while (*s == L' ' || *s == L'\t') s++; else s = r + n;
        }
        wchar_t cand[4096]; wcscpy(cand, s);
        if (cand[0] == L'"') {   /* strip one surrounding quote pair only if nothing follows the closing quote */
            wchar_t *q = wcschr(cand + 1, L'"');
            if (q && !q[1]) { *q = 0; memmove(cand, cand + 1, (wcslen(cand + 1) + 1) * sizeof(wchar_t)); quoted = 1; }
            else if (q) tail_after = 1;
        }
        size_t sn = wcslen(cand);
        int is_lnk = sn > 4 && !_wcsicmp(cand + sn - 4, L".lnk") && !tail_after && (quoted || !wcschr(cand, L' '));
        if (shortcut_kw || is_lnk) {
            wchar_t fp[MAX_PATH]; norm_path(cand, fp);
            if (sn && file_exists_w(fp)) wcscpy(explicit_lnk, fp); else out("[CANH BAO] Khong thay shortcut duoc chi dinh: %ls\n", cand);
        } else if (n) {
            if (wcslen(rest) >= 2048) {
                out("[LOI] Tham so sau --launch qua dai (%u ky tu, toi da 2047).\n", (unsigned)wcslen(rest));
                return launch_fail();
            }
            wcscpy(override_args, rest);
        }
        out("[..] Tham so dong lenh sau --launch: %ls\n", rest);
    }

    /* choose what to open */
    lnk_t use; memset(&use, 0, sizeof use); int have_lnk = 0;
    int explicit_ok = 0;
    if (explicit_lnk[0]) {
        lnk_t X;
        if (!parse_lnk_file(explicit_lnk, &X)) {
            out("[BO QUA] Shortcut duoc chi dinh khong doc duoc: %ls -> bo qua, tu tim shortcut cua ban game nay.\n", explicit_lnk);
        } else if (!same_path(X.target, g_exe)) {
            out("[BO QUA] Shortcut duoc chi dinh %ls tro toi %ls, KHONG phai %ls -> tu choi, khong mo shortcut nay.\n", explicit_lnk, X.target, g_exe);
        } else {
            use = X; have_lnk = 1; explicit_ok = 1;
            out("[OK] Dung shortcut duoc chi dinh: %ls -> %ls\n", use.path, use.target);
        }
    }
    if (!explicit_ok) {
        int k = find_user_shortcut();
        if (k >= 0) { use = g_found[k]; have_lnk = 1; out("[OK] Dung shortcut cua nguoi dung: %ls\n", use.path); }
    }
    if (have_lnk) { out("     args shortcut: %ls | workdir shortcut: %ls\n", use.args[0] ? use.args : L"(khong co)", use.wdir[0] ? use.wdir : L"(mac dinh)"); log_lnk_flags(&use); }

    wchar_t open_file[MAX_PATH] = L"", eff_args[2048] = L"", eff_dir[MAX_PATH] = L"", gen[MAX_PATH] = L"";
    const wchar_t *how = L"";
    if (override_args[0]) {
        wcscpy(eff_args, override_args);
        wcscpy(eff_dir, (have_lnk && use.wdir[0]) ? use.wdir : g_x86);
        how = L"tham so chi dinh tren dong lenh (ghi de shortcut)";
    } else if (have_lnk) {
        wcscpy(eff_args, use.args);
        wcscpy(eff_dir, use.wdir[0] ? use.wdir : g_x86);
        wcscpy(open_file, use.path);
        how = L"shortcut .lnk cua nguoi dung";
    } else {
        wcscpy(eff_dir, g_x86);
        wcscpy(open_file, g_exe);
        how = L"x86\\Warcraft III.exe (khong co shortcut)";
    }
    if (!open_file[0] || (override_args[0])) {
        /* arguments that are not stored in a user shortcut: put them in a generated shortcut next to this exe */
        wchar_t self[MAX_PATH]; GetModuleFileNameW(NULL, self, MAX_PATH); dir_of(self, gen);
        wcscat(gen, L"\\wc3_inv18_launch.lnk");
        const wchar_t *target = (have_lnk && file_exists_w(use.target)) ? use.target : g_exe;
        if (write_lnk(gen, target, eff_args, eff_dir, have_lnk ? use.show : SW_SHOWNORMAL)) {
            wcscpy(open_file, gen);
            out("[OK] Da tao shortcut %ls -> %ls %ls (workdir %ls)\n", gen, target, eff_args, eff_dir);
        } else {
            gen[0] = 0; open_file[0] = 0;
            out("[CANH BAO] Khong tao duoc shortcut tam.\n");
        }
    }
    if (override_args[0] && !open_file[0]) {
        out("[LOI] Khong tao duoc shortcut chua tham so chi dinh -> khong mo game (tranh mo game thieu tham so).\n");
        return launch_fail();
    }
    out("[OK] Cach mo: %ls\n", how);
    out("[OK] File se mo qua Explorer: %ls\n", open_file[0] ? open_file : L"(khong co)");
    out("[OK] Tham so game: %ls\n", eff_args[0] ? eff_args : L"(khong co)");
    out("[OK] Thu muc lam viec: %ls\n", eff_dir);

    acquire_start_lock();   /* serialize check + start across concurrent Play invocations */
    DWORD before[MAX_PIDS]; int nb = list_install_pids(before, MAX_PIDS);
    DWORD game = 0; const wchar_t *method = L"";
    if (nb > 0) {
        game = before[0]; method = L"game da chay san (khong mo them)";
        out("[..] %ls da chay (PID %lu) -> khong mo them, chi theo doi.\n", g_exe, (unsigned long)game);
        release_start_lock();
    } else {
        g_console = 0; FreeConsole();   /* background: no window; the game is not our child so this cannot affect it */
        const wchar_t *f = open_file[0] ? open_file : g_exe;
        int f_is_lnk = open_file[0] && wcslen(open_file) > 4 && !_wcsicmp(open_file + wcslen(open_file) - 4, L".lnk");
        const wchar_t *target = (have_lnk && same_path(use.target, g_exe) && file_exists_w(use.target)) ? use.target : g_exe;
        /* method list: 1) Explorer shell opens the chosen file (.lnk keeps the shortcut's own arguments)
                        2) if that file is a .lnk: Explorer shell starts the exe with the same arguments + working directory
                        3) explorer.exe "<file>" */
        for (int step = 1; step <= 3 && !game; step++) {
            if (step == 2 && !f_is_lnk) continue;
            /* recheck right before each attempt: never start a second copy */
            game = wait_new_game(before, nb, 0);
            if (game) { method = L"game da xuat hien truoc buoc mo tiep theo (khong mo them)"; break; }
            int asked = 0;
            if (step == 1) {
                const wchar_t *a = f_is_lnk ? L"" : eff_args;
                asked = shell_dispatch_execute(f, a, eff_dir);
            } else if (step == 2) {
                out("[..] Thu mo truc tiep qua Explorer shell: %ls %ls (workdir %ls)\n", target, eff_args, eff_dir);
                asked = shell_dispatch_execute(target, eff_args, eff_dir);
            } else {
                asked = explorer_exe_open(f);
            }
            if (!asked) out("[..] Buoc %d khong duoc xac nhan (khong phai S_OK / loi) -> van cho xem game co tu mo khong truoc khi thu cach khac.\n", step);
            /* bounded wait for a slow start, whatever the call returned */
            game = wait_new_game(before, nb, LAUNCH_WAIT_MS);
            if (game) {
                method = step == 1 ? L"Explorer shell (IShellDispatch2::ShellExecute)"
                       : step == 2 ? L"Explorer shell (IShellDispatch2::ShellExecute tren exe + tham so/thu muc cua shortcut)"
                       : L"explorer.exe \"<file>\"";
            } else {
                out("[..] Buoc %d: chua thay game sau %d s.\n", step, LAUNCH_WAIT_MS / 1000);
            }
        }
        if (!game) {
            game = wait_new_game(before, nb, 0);
            if (game) method = L"game xuat hien muon";
        }
        release_start_lock();
        if (!game) {
            out("[LOI] Khong mo duoc game qua Explorer. KHONG tu mo game bang CreateProcess (game se la tien trinh con cua launcher).\n");
            out("      Hay mo game bang shortcut / Warcraft III.exe nhu binh thuong va chay AutoAttach_WC3_Inv18.bat.\n");
            return launch_fail();
        }
    }
    if (!own_watch) {
        /* Another watcher owns the mutex. If it is --watch (covers every game, even later ones) -> exit.
           If it is another --launch (watches ONE pid and exits with it, maybe already exiting) -> wait until it
           releases the mutex, then watch the running game ourselves if nobody else does. */
        if (watch_mode_active()) {
            out("[OK] Cach khoi dong game: %ls\n", method);
            out("[OK] Warcraft III.exe (PID %lu). AutoAttach (--watch) dang chay se nap DLL khi tran bat dau. --launch thoat.\n", (unsigned long)game);
            Sleep(300);
            log_parent(game);
            release_instance_mutex();
            return 0;
        }
        wait_instance_mutex(L"--launch");
        DWORD cur[MAX_PIDS]; int nc = list_install_pids(cur, MAX_PIDS);
        if (nc <= 0) {
            out("[..] --launch: game da thoat truoc khi den luot theo doi. Thoat.\n");
            release_instance_mutex();
            return 0;
        }
        if (!pid_in(cur, nc, game)) game = cur[0];
        out("[..] --launch: nhan theo doi Warcraft III.exe (PID %lu).\n", (unsigned long)game);
    }
    g_console = 0; FreeConsole();   /* background: closing the .bat console must not kill this watcher */
    out("[OK] Cach khoi dong game: %ls\n", method);
    out("[OK] Warcraft III.exe (PID %lu). Main Menu / Custom Game: KHONG nap DLL. Cho tran bat dau...\n", (unsigned long)game);
    Sleep(300);
    log_parent(game);

watch_game: ;
    gproc_t g; memset(&g, 0, sizeof g);
    HANDLE hp = OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, FALSE, game);
    g.pid = game;
    if (hp) g.ctime = proc_ctime(hp);
    g.handled = marker_mtime();
    for (;;) {
        if (hp) { if (WaitForSingleObject(hp, 1000) != WAIT_TIMEOUT) break; }
        else { Sleep(1000); DWORD cur[MAX_PIDS]; int nc = list_install_pids(cur, MAX_PIDS); if (!pid_in(cur, nc, game)) break; }
        if (hp) { DWORD ec; if (GetExitCodeProcess(hp, &ec) && ec != STILL_ACTIVE) break; }
        poll_game(&g, marker_mtime(), dll_path);
    }
    DWORD ec = 0; if (hp) { GetExitCodeProcess(hp, &ec); CloseHandle(hp); }
    out("[..] Warcraft III.exe (PID %lu) da thoat (exit code 0x%08lX). So lan nap DLL: %d.\n", (unsigned long)game, (unsigned long)ec, g.injected);
    {
        DWORD cur[MAX_PIDS]; int nc = list_install_pids(cur, MAX_PIDS);
        if (nc > 0 && !watch_mode_active()) {
            out("[..] --launch: thay Warcraft III.exe khac cua ban game nay (PID %lu) -> tiep tuc theo doi.\n", (unsigned long)cur[0]);
            game = cur[0];
            goto watch_game;
        }
    }
    out("[..] Ket thuc theo doi nen.\n");
    release_instance_mutex();
    return 0;
}

static int watch_mode(const wchar_t *dll_path) {
    gproc_t w[MAX_PIDS]; int nw = 0;
    out("[v8.20 --watch] Theo doi Warcraft III.exe (x86): DLL chi duoc nap khi tran da bat dau (marker JASS). Dong cua so nay de dung.\n");
    wchar_t exe[MAX_PATH], x86dir[MAX_PATH]; x86dir[0] = 0;
    locate_wc3_exe(exe, x86dir);
    marker_init(x86dir);
    wcscpy(g_exe, exe); wcscpy(g_x86, x86dir);
    /* v8.21: per-install mutex shared with --launch (a second watcher for the same install exits); the watching
       itself stays exactly as v8.20: every Warcraft III.exe (x86) process. */
    if (g_exe[0]) {
        mark_watch_mode();
        if (!take_instance_mutex(L"--watch")) wait_instance_mutex(L"--watch");   /* keep watching later games */
    }
    for (;;) {
        DWORD pids[MAX_PIDS];
        int n = list_wc3_pids(pids, MAX_PIDS);   /* v8.20 behaviour */
        for (int i = 0; i < nw; ) {
            int alive = 0;
            for (int j = 0; j < n; j++) if (pids[j] == w[i].pid) { alive = 1; break; }
            if (alive) {
                HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, w[i].pid);
                if (h) { ULONGLONG ct = proc_ctime(h); if (ct && ct != w[i].ctime) alive = 0; CloseHandle(h); }
            }
            if (!alive) { out("[..] PID %lu da thoat.\n", (unsigned long)w[i].pid); w[i] = w[nw - 1]; nw--; } else i++;
        }
        ULONGLONG m = marker_mtime();
        for (int j = 0; j < n; j++) {
            int idx = -1;
            for (int i = 0; i < nw; i++) if (w[i].pid == pids[j]) { idx = i; break; }
            if (idx < 0) {
                if (nw >= MAX_PIDS) continue;
                HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pids[j]);
                if (!h) continue;
                int x86 = is_x86_process(h);
                idx = nw++; memset(&w[idx], 0, sizeof w[idx]);
                w[idx].pid = pids[j]; w[idx].ctime = proc_ctime(h); w[idx].handled = m;
                CloseHandle(h);
                if (!x86) { w[idx].handled = ~0ULL; out("[BO QUA] PID %lu khong phai ban x86.\n", (unsigned long)pids[j]); continue; }
                out("[..] Thay Warcraft III.exe (PID %lu). Khong nap o Main Menu / Custom Game, cho tran bat dau...\n", (unsigned long)pids[j]);
                continue;
            }
            poll_game(&w[idx], m, dll_path);
        }
        Sleep(1000);
    }
    return 0;
}

int main(int argc, char **argv) {
    SetConsoleOutputCP(65001);
    alog_open();

    wchar_t dll_path[MAX_PATH];
    dll_path_of_self(dll_path);

    int mode = 0;   /* 0 manual, 1 launch, 2 watch */
    for (int i = 1; i < argc; i++) {
        if (!_stricmp(argv[i], "--launch") || !_stricmp(argv[i], "/launch")) { mode = 1; break; }
        if (!_stricmp(argv[i], "--watch") || !_stricmp(argv[i], "/watch")) { mode = 2; break; }
    }

    for (int i = 1; i + 1 < argc; i++) if (!_stricmp(argv[i], "--parse-lnk")) {   /* v8.21 diagnostic: print what a shortcut points to */
        wchar_t wp[MAX_PATH]; MultiByteToWideChar(CP_ACP, 0, argv[i + 1], -1, wp, MAX_PATH);
        int wargc = 0; LPWSTR *wargv = CommandLineToArgvW(GetCommandLineW(), &wargc);
        if (wargv && i + 1 < wargc) wcsncpy(wp, wargv[i + 1], MAX_PATH - 1);
        lnk_t L; int okp = parse_lnk_file(wp, &L);
        out("[parse-lnk] %ls ok=%d target=%ls | args=%ls | workdir=%ls | flags=0x%08lX | show=%d\n", wp, okp, L.target, L.args, L.wdir, (unsigned long)L.flags, L.show);
        return okp ? 0 : 2;
    }
    if (GetFileAttributesW(dll_path) == INVALID_FILE_ATTRIBUTES) {
        out("[LOI] Khong thay file: %ls\n", dll_path);
        out("      Hay de wc3_inv18.dll cung thu muc voi wc3_inv18_attach.exe.\n");
        if (mode == 0) system("pause");
        return 1;
    }
    if (mode == 1) return launch_mode(dll_path);
    if (mode == 2) return watch_mode(dll_path);
    return manual_attach(dll_path);
}
