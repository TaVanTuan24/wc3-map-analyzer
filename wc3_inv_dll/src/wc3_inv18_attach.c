/* wc3_inv18_attach.exe (x86) - Attach wc3_inv18.dll into Warcraft III.exe (1.31.1 x86)
   Default (no args): manual attach into a running game (unchanged behaviour).
   v8.19:
     --launch [extra args...] : start x86\Warcraft III.exe (extra args forwarded), wait until it is initialised,
                                inject wc3_inv18.dll once, exit 0. The DLL hooks the menu table and re-hooks
                                every new match table automatically (no F9).
     --watch                  : keep watching for any Warcraft III.exe (x86) that has not loaded wc3_inv18.dll,
                                wait ~2 s after detection, inject once per PID, keep watching across restarts.
   No DLL is placed into x86\ (x86\ stays stock -> Custom Game map list works). */
#include <windows.h>
#include <tlhelp32.h>
#include <stdio.h>
#include <wchar.h>
#include <string.h>

#define MAX_PIDS 64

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
        printf("[LOI] Khong mo duoc tien trinh game PID %lu (error %lu). Thu chay bang quyen Administrator.\n",
               (unsigned long)pid, (unsigned long)GetLastError());
        return 0;
    }
    if (!is_x86_process(proc)) {
        if (!quiet) printf("[BO QUA] PID %lu khong phai Warcraft III ban 32-bit (x86).\n", (unsigned long)pid);
        CloseHandle(proc);
        return 0;
    }
    SIZE_T bytes = (wcslen(dll_path) + 1) * sizeof(wchar_t);
    LPVOID mem = VirtualAllocEx(proc, NULL, bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!mem) {
        printf("[LOI] VirtualAllocEx that bai (error %lu).\n", (unsigned long)GetLastError());
        CloseHandle(proc);
        return 0;
    }
    if (!WriteProcessMemory(proc, mem, dll_path, bytes, NULL)) {
        printf("[LOI] WriteProcessMemory that bai (error %lu).\n", (unsigned long)GetLastError());
        VirtualFreeEx(proc, mem, 0, MEM_RELEASE);
        CloseHandle(proc);
        return 0;
    }
    LPTHREAD_START_ROUTINE load_lib = (LPTHREAD_START_ROUTINE)(void *)GetProcAddress(
        GetModuleHandleW(L"kernel32.dll"), "LoadLibraryW");
    HANDLE th = CreateRemoteThread(proc, NULL, 0, load_lib, mem, 0, NULL);
    if (!th) {
        printf("[LOI] CreateRemoteThread that bai (error %lu). Thu chay bang quyen Administrator.\n",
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
        printf("[LOI] LoadLibraryW tra ve 0 (khong nap duoc wc3_inv18.dll) trong PID %lu.\n", (unsigned long)pid);
        return 0;
    }
    printf("[OK] Da nap wc3_inv18.dll vao PID %lu (module base 0x%08lX)\n", (unsigned long)pid, (unsigned long)exit_code);
    return 1;
}

/* ---------------- manual attach (default, unchanged) ---------------- */
static int manual_attach(const wchar_t *dll_path) {
    printf("============================================================\n");
    printf("  WC3 INV18 ATTACH - Kich hoat tui do 18 o (1.31.1 x86)\n");
    printf("============================================================\n\n");

    DWORD pid = find_wc3_pid();
    if (!pid) {
        printf("[LOI] Khong thay Warcraft III.exe dang chay.\n");
        printf("      Hay mo game, vao han ben trong tran Custom Game, roi chay lai file nay.\n");
        printf("      (v8.19: dung Play_WC3_Inv18.bat hoac AutoAttach_WC3_Inv18.bat de tu dong nap tu Main Menu.)\n");
        system("pause");
        return 1;
    }
    printf("[OK] Tim thay Warcraft III.exe (PID %lu)\n", (unsigned long)pid);

    if (is_already_loaded(pid, L"wc3_inv18.dll")) {
        printf("[OK] wc3_inv18.dll da duoc nap san trong game roi!\n");
        printf("     v8.19 tu dong kich hoat lai khi vao tran moi (khong can bam F9).\n");
        Sleep(2500);
        return 0;
    }

    HANDLE proc = OpenProcess(PROCESS_CREATE_THREAD | PROCESS_QUERY_INFORMATION |
                              PROCESS_VM_OPERATION | PROCESS_VM_WRITE | PROCESS_VM_READ,
                              FALSE, pid);
    if (!proc) {
        printf("[LOI] Khong mo duoc tien trinh game (error %lu). Thu chay bang quyen Administrator.\n",
               (unsigned long)GetLastError());
        system("pause");
        return 1;
    }

    SIZE_T bytes = (wcslen(dll_path) + 1) * sizeof(wchar_t);
    LPVOID mem = VirtualAllocEx(proc, NULL, bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!mem) {
        printf("[LOI] VirtualAllocEx that bai (error %lu).\n", (unsigned long)GetLastError());
        CloseHandle(proc);
        system("pause");
        return 1;
    }

    if (!WriteProcessMemory(proc, mem, dll_path, bytes, NULL)) {
        printf("[LOI] WriteProcessMemory that bai (error %lu).\n", (unsigned long)GetLastError());
        VirtualFreeEx(proc, mem, 0, MEM_RELEASE);
        CloseHandle(proc);
        system("pause");
        return 1;
    }

    LPTHREAD_START_ROUTINE load_lib = (LPTHREAD_START_ROUTINE)(void *)GetProcAddress(
        GetModuleHandleW(L"kernel32.dll"), "LoadLibraryW");
    HANDLE th = CreateRemoteThread(proc, NULL, 0, load_lib, mem, 0, NULL);
    if (!th) {
        printf("[LOI] CreateRemoteThread that bai (error %lu). Thu chay bang quyen Administrator.\n",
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
        printf("[LOI] LoadLibraryW tra ve 0 (khong nap duoc wc3_inv18.dll).\n");
        system("pause");
        return 1;
    }

    printf("[OK] Da nap wc3_inv18.dll thanh cong! (module base 0x%08lX)\n", (unsigned long)exit_code);
    printf("     Tui do 18 o dang tu dong kich hoat (nghe tieng bip la xong).\n");
    printf("     Trong game: bam F6 / go -bag / bam nut 'Tui +12' de mo 12 o mo rong.\n");
    printf("     (v8.19: sang tran moi khong can bam F9, DLL tu kich hoat lai.)\n");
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

typedef struct { DWORD pid; int found; } winfind_t;
static BOOL CALLBACK enum_win_cb(HWND h, LPARAM lp) {
    winfind_t *wf = (winfind_t *)lp;
    DWORD p = 0;
    GetWindowThreadProcessId(h, &p);
    if (p == wf->pid && IsWindowVisible(h) && GetWindow(h, GW_OWNER) == NULL) {
        wchar_t cls[64]; GetClassNameW(h, cls, 64);
        if (_wcsicmp(cls, L"ConsoleWindowClass") != 0) { wf->found = 1; return FALSE; }
    }
    return TRUE;
}
static int has_main_window(DWORD pid) {
    winfind_t wf; wf.pid = pid; wf.found = 0;
    EnumWindows(enum_win_cb, (LPARAM)&wf);
    return wf.found;
}

/* v8.19: wait until the visible Warcraft III main window exists (module list readable), then let the
   game settle ~1.5 s before CreateRemoteThread(LoadLibraryA), so injection never races early
   CRT / Direct3D / Battle.net DLL initialisation. Max ~90 s; never injects without the main window. */
static int wait_initialized(HANDLE proc, DWORD pid, DWORD min_ms) {
    DWORD t0 = GetTickCount();
    (void)min_ms;
    for (;;) {
        if (WaitForSingleObject(proc, 0) == WAIT_OBJECT_0) return 0;
        DWORD el = GetTickCount() - t0;
        int found = 0;
        int mods = module_loaded(pid, L"Game.dll", &found);   /* 1.31.1 x86 has no Game.dll: only checks the module list is readable */
        (void)found;
        if (mods && has_main_window(pid)) {
            for (int i = 0; i < 15; i++) {
                if (WaitForSingleObject(proc, 100) == WAIT_OBJECT_0) return 0;
            }
            if (has_main_window(pid)) return 1;
            continue;
        }
        if (el >= 90000) return 0;
        Sleep(250);
    }
}

static const char *skip_arg0(const char *cl) {
    while (*cl == ' ' || *cl == '\t') cl++;
    if (*cl == '"') { cl++; while (*cl && *cl != '"') cl++; if (*cl) cl++; }
    else while (*cl && *cl != ' ' && *cl != '\t') cl++;
    while (*cl == ' ' || *cl == '\t') cl++;
    return cl;
}

static int launch_mode(const wchar_t *dll_path) {
    wchar_t exe[MAX_PATH], x86dir[MAX_PATH];
    printf("[v8.19 --launch] WC3 INV18 tu dong mo game va nap wc3_inv18.dll\n");
    if (!locate_wc3_exe(exe, x86dir)) {
        printf("[LOI] Khong thay x86\\Warcraft III.exe. Hay dat wc3_inv18\\ trong thu muc goc Warcraft III.\n");
        return 1;
    }
    wprintf(L"[OK] Game: %ls\n", exe);

    /* forward extra args exactly as typed: command line after argv[0] and after "--launch" */
    const char *rest = skip_arg0(GetCommandLineA());
    if (*rest == '"') rest++;
    if (!_strnicmp(rest, "--launch", 8) || !_strnicmp(rest, "/launch", 7)) rest += (rest[1] == '-') ? 8 : 7;
    if (*rest == '"') rest++;
    while (*rest == ' ' || *rest == '\t') rest++;

    char cmd[4096];
    if (*rest) snprintf(cmd, sizeof cmd, "\"%ls\" %s", exe, rest);
    else snprintf(cmd, sizeof cmd, "\"%ls\"", exe);

    STARTUPINFOA si; PROCESS_INFORMATION pi;
    memset(&si, 0, sizeof si); si.cb = sizeof si; memset(&pi, 0, sizeof pi);
    if (!CreateProcessA(NULL, cmd, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
        printf("[LOI] Khong mo duoc Warcraft III.exe (error %lu).\n", (unsigned long)GetLastError());
        return 1;
    }
    printf("[OK] Da mo Warcraft III.exe (PID %lu). Dang cho game khoi tao...\n", (unsigned long)pi.dwProcessId);
    CloseHandle(pi.hThread);

    if (!wait_initialized(pi.hProcess, pi.dwProcessId, 2500)) {
        printf("[LOI] Warcraft III.exe da thoat hoac chua khoi tao xong.\n");
        CloseHandle(pi.hProcess);
        return 1;
    }
    int rc = 0;
    if (is_already_loaded(pi.dwProcessId, L"wc3_inv18.dll")) {
        printf("[OK] wc3_inv18.dll da duoc nap san trong game.\n");
    } else if (!inject_dll(pi.dwProcessId, dll_path, 0)) {
        rc = 1;
    } else {
        printf("[OK] Tu dong nap xong. Vao Custom Game va bat dau tran binh thuong - DLL tu kich hoat lai (khong can F9).\n");
    }
    CloseHandle(pi.hProcess);
    return rc;
}

typedef struct { DWORD pid; ULONGLONG ctime; DWORD seen_at; int done; int tries; } watch_t;

static ULONGLONG proc_ctime(HANDLE h) {
    FILETIME c, e, k, u;
    if (!GetProcessTimes(h, &c, &e, &k, &u)) return 0;
    return ((ULONGLONG)c.dwHighDateTime << 32) | c.dwLowDateTime;
}

static int watch_mode(const wchar_t *dll_path) {
    watch_t w[MAX_PIDS]; int nw = 0;
    printf("[v8.19 --watch] Dang theo doi Warcraft III.exe (x86) de tu dong nap wc3_inv18.dll. Dong cua so nay de dung.\n");
    fflush(stdout);
    for (;;) {
        DWORD pids[MAX_PIDS];
        int n = list_wc3_pids(pids, MAX_PIDS);
        /* drop entries whose PID is gone (or reused) */
        for (int i = 0; i < nw; ) {
            int alive = 0;
            for (int j = 0; j < n; j++) if (pids[j] == w[i].pid) { alive = 1; break; }
            if (alive) {
                HANDLE h = OpenProcess(PROCESS_QUERY_INFORMATION, FALSE, w[i].pid);
                if (!h) h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, w[i].pid);
                if (h) { ULONGLONG ct = proc_ctime(h); if (w[i].ctime && ct && ct != w[i].ctime) alive = 0; CloseHandle(h); }
            }
            if (!alive) { w[i] = w[nw - 1]; nw--; } else i++;
        }
        for (int j = 0; j < n; j++) {
            int idx = -1;
            for (int i = 0; i < nw; i++) if (w[i].pid == pids[j]) { idx = i; break; }
            if (idx < 0) {
                if (nw >= MAX_PIDS) continue;
                idx = nw++;
                w[idx].pid = pids[j]; w[idx].seen_at = GetTickCount(); w[idx].done = 0; w[idx].tries = 0; w[idx].ctime = 0;
                HANDLE h = OpenProcess(PROCESS_QUERY_INFORMATION, FALSE, pids[j]);
                if (!h) h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pids[j]);
                if (h) { w[idx].ctime = proc_ctime(h); CloseHandle(h); }
                printf("[..] Thay Warcraft III.exe (PID %lu), cho game khoi tao...\n", (unsigned long)pids[j]);
                fflush(stdout);
                continue;   /* wait ~2 s after detection */
            }
            if (w[idx].done) continue;
            if (GetTickCount() - w[idx].seen_at < 2000) continue;
            int found = 0;
            if (!module_loaded(pids[j], L"Game.dll", &found)) continue;   /* still starting */
            found = 0;
            if (module_loaded(pids[j], L"wc3_inv18.dll", &found) && found) {
                printf("[OK] PID %lu da co wc3_inv18.dll.\n", (unsigned long)pids[j]);
                fflush(stdout);
                w[idx].done = 1;
                continue;
            }
            if (!has_main_window(pids[j]) && GetTickCount() - w[idx].seen_at < 15000) continue;
            if (inject_dll(pids[j], dll_path, w[idx].tries > 0)) {
                w[idx].done = 1;
            } else {
                w[idx].tries++;
                if (w[idx].tries >= 5) { printf("[LOI] Bo qua PID %lu sau 5 lan thu.\n", (unsigned long)pids[j]); w[idx].done = 1; }
                w[idx].seen_at = GetTickCount();   /* retry in ~2 s */
            }
            fflush(stdout);
        }
        Sleep(1500);
    }
    return 0;
}

int main(int argc, char **argv) {
    SetConsoleOutputCP(65001);

    wchar_t dll_path[MAX_PATH];
    dll_path_of_self(dll_path);

    int mode = 0;   /* 0 manual, 1 launch, 2 watch */
    for (int i = 1; i < argc; i++) {
        if (!_stricmp(argv[i], "--launch") || !_stricmp(argv[i], "/launch")) { mode = 1; break; }
        if (!_stricmp(argv[i], "--watch") || !_stricmp(argv[i], "/watch")) { mode = 2; break; }
    }

    if (GetFileAttributesW(dll_path) == INVALID_FILE_ATTRIBUTES) {
        wprintf(L"[LOI] Khong thay file: %ls\n", dll_path);
        printf("      Hay de wc3_inv18.dll cung thu muc voi wc3_inv18_attach.exe.\n");
        if (mode == 0) system("pause");
        return 1;
    }
    if (mode == 1) return launch_mode(dll_path);
    if (mode == 2) return watch_mode(dll_path);
    return manual_attach(dll_path);
}
