/* wc3_inv18_attach.exe (x86) - Attach wc3_inv18.dll into a running Warcraft III.exe (1.31.1 x86)
   Run AFTER entering a Custom Game / Campaign match so x86\ stays 100% stock for Custom Game map list. */
#include <windows.h>
#include <tlhelp32.h>
#include <stdio.h>
#include <wchar.h>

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

static int is_already_loaded(DWORD pid, const wchar_t *dll_name) {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid);
    if (snap == INVALID_HANDLE_VALUE) return 0;
    MODULEENTRY32W me; me.dwSize = sizeof me;
    int found = 0;
    if (Module32FirstW(snap, &me)) {
        do {
            if (_wcsicmp(me.szModule, dll_name) == 0) { found = 1; break; }
        } while (Module32NextW(snap, &me));
    }
    CloseHandle(snap);
    return found;
}

int main(void) {
    SetConsoleOutputCP(65001);
    printf("============================================================\n");
    printf("  WC3 INV18 ATTACH - Kich hoat tui do 18 o (1.31.1 x86)\n");
    printf("============================================================\n\n");

    wchar_t dll_path[MAX_PATH];
    GetModuleFileNameW(NULL, dll_path, MAX_PATH);
    wchar_t *sl = wcsrchr(dll_path, L'\\');
    if (sl) sl[1] = 0;
    wcscat(dll_path, L"wc3_inv18.dll");

    if (GetFileAttributesW(dll_path) == INVALID_FILE_ATTRIBUTES) {
        wprintf(L"[LOI] Khong thay file: %ls\n", dll_path);
        printf("      Hay de wc3_inv18.dll cung thu muc voi wc3_inv18_attach.exe.\n");
        system("pause");
        return 1;
    }

    DWORD pid = find_wc3_pid();
    if (!pid) {
        printf("[LOI] Khong thay Warcraft III.exe dang chay.\n");
        printf("      Hay mo game, vao han ben trong tran Custom Game, roi chay lai file nay.\n");
        system("pause");
        return 1;
    }
    printf("[OK] Tim thay Warcraft III.exe (PID %lu)\n", (unsigned long)pid);

    if (is_already_loaded(pid, L"wc3_inv18.dll")) {
        printf("[OK] wc3_inv18.dll da duoc nap san trong game roi!\n");
        printf("     Neu ban vua sang tran moi, hay bam phim F9 trong game de kich hoat lai.\n");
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

    LPTHREAD_START_ROUTINE load_lib = (LPTHREAD_START_ROUTINE)GetProcAddress(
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
    printf("     (Neu choi sang tran moi ma chua thoat game, chi can bam F9 trong tran moi.)\n");
    Sleep(2500);
    return 0;
}
