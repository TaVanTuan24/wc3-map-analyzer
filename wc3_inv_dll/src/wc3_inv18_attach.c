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

static int launch_mode(const wchar_t *dll_path) {
    wchar_t exe[MAX_PATH], x86dir[MAX_PATH];
    out("[v8.20 --launch] WC3 INV18: mo game, DLL chi duoc nap khi tran da bat dau (marker JASS)\n");
    if (!locate_wc3_exe(exe, x86dir)) {
        out("[LOI] Khong thay x86\\Warcraft III.exe. Hay dat wc3_inv18\\ trong thu muc goc Warcraft III.\n");
        return 1;
    }
    out("[OK] Game: %ls\n", exe);
    out("[OK] Thu muc lam viec cua game: %ls\n", x86dir);
    marker_init(x86dir);

    /* forward extra args exactly as typed: command line after argv[0] and after "--launch" */
    const wchar_t *rest = GetCommandLineW();
    while (*rest == L' ' || *rest == L'\t') rest++;
    if (*rest == L'"') { rest++; while (*rest && *rest != L'"') rest++; if (*rest) rest++; }
    else while (*rest && *rest != L' ' && *rest != L'\t') rest++;
    while (*rest == L' ' || *rest == L'\t') rest++;
    if (*rest == L'"') rest++;
    if (!_wcsnicmp(rest, L"--launch", 8)) rest += 8; else if (!_wcsnicmp(rest, L"/launch", 7)) rest += 7;
    if (*rest == L'"') rest++;
    while (*rest == L' ' || *rest == L'\t') rest++;

    wchar_t cmd[4096];
    if (*rest) _snwprintf(cmd, 4095, L"\"%ls\" %ls", exe, rest); else _snwprintf(cmd, 4095, L"\"%ls\"", exe);
    cmd[4095] = 0;
    STARTUPINFOW si; PROCESS_INFORMATION pi;
    memset(&si, 0, sizeof si); si.cb = sizeof si; memset(&pi, 0, sizeof pi);
    if (!CreateProcessW(NULL, cmd, NULL, NULL, FALSE, 0, NULL, x86dir, &si, &pi)) {
        out("[LOI] Khong mo duoc Warcraft III.exe (error %lu).\n", (unsigned long)GetLastError());
        return 1;
    }
    CloseHandle(pi.hThread);
    gproc_t g; memset(&g, 0, sizeof g);
    g.pid = pi.dwProcessId; g.ctime = proc_ctime(pi.hProcess);
    g.handled = marker_mtime();   /* a marker from an older game session is never used */
    out("[OK] Da mo Warcraft III.exe (PID %lu). Main Menu / Custom Game: KHONG nap DLL. Cho tran bat dau...\n", (unsigned long)g.pid);
    out("     Chay nen den khi thoat game. Log: wc3_inv18\\wc3_inv18_attach.log, log DLL: x86\\wc3_inv18.log\n");
    g_console = 0; FreeConsole();   /* no window while the game runs */
    while (WaitForSingleObject(pi.hProcess, 1000) == WAIT_TIMEOUT) poll_game(&g, marker_mtime(), dll_path);
    DWORD ec = 0; GetExitCodeProcess(pi.hProcess, &ec);
    out("[..] Warcraft III.exe (PID %lu) da thoat (exit code 0x%08lX). So lan nap DLL: %d. Ket thuc.\n", (unsigned long)g.pid, (unsigned long)ec, g.injected);
    CloseHandle(pi.hProcess);
    return 0;
}

static int watch_mode(const wchar_t *dll_path) {
    gproc_t w[MAX_PIDS]; int nw = 0;
    out("[v8.20 --watch] Theo doi Warcraft III.exe (x86): DLL chi duoc nap khi tran da bat dau (marker JASS). Dong cua so nay de dung.\n");
    wchar_t exe[MAX_PATH], x86dir[MAX_PATH]; x86dir[0] = 0;
    locate_wc3_exe(exe, x86dir);
    marker_init(x86dir);
    for (;;) {
        DWORD pids[MAX_PIDS];
        int n = list_wc3_pids(pids, MAX_PIDS);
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
