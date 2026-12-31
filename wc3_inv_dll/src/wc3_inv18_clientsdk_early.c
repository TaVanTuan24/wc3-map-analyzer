/* WC3_Inv18 v8.50 OPT-IN "early hook" via ClientSdk.dll proxy (Warcraft III 1.31.1.12164 x86).

   WHY: the exe .text is encrypted/packed on disk; an obfuscated TLS callback decrypts it at startup,
   then the game SELF-REMAPS its image (RemapPE anti-tamper) into anonymous MEM_MAPPED views whose
   section max-protection is EXECUTE_READ. On strict Windows that max is enforced, so NO VirtualProtect
   can make .text writable (error 87) -> the mod's select-24 / fast-build .text patch fails and falls
   back to 12. (On Wine the same remap happens but VirtualProtect is lenient, so the mod works there.)

   The exe STATICALLY imports ClientSdk.dll (ordinal 1), so this proxy's DllMain runs at process init
   BEFORE the exe TLS callbacks / the remap. We do NOT touch .text here (it is still encrypted at that
   instant). Instead, ONLY when the user opts in (env WC3INV18_EARLY_HOOK=1), we inline-hook
   ntdll!NtCreateSection: when the RemapPE later creates its pagefile-backed EXECUTABLE image-copy
   section, we raise its SectionPageProtection to PAGE_EXECUTE_READWRITE and drop SEC_NO_CHANGE, so the
   resulting views have a writable MAX protection. After the remap, the game's own views stay R-X
   (current), but the EXISTING match-time code_wr path in wc3_inv18.dll can now VirtualProtect them to
   RW and patch select-24 / fast build on real Windows. We never unmap/remap ourselves (that is the
   dangerous v8.47 path and stays OFF).

   DEFAULT (env not set): nothing experimental runs. The proxy is a transparent forwarder to the real
   ClientSdk.dll -> the game behaves exactly like v8.48.

   Install: rename the real ClientSdk.dll -> ClientSdk_orig.dll, drop this file as ClientSdk.dll.
   Log: <game>\wc3_inv18\wc3_inv18_early.log  (lines tagged [early], flushed each line). */
#include <windows.h>
#include <stdio.h>
#include <stdint.h>

static wchar_t g_log[MAX_PATH];
static void L(const char *fmt, ...) {
    FILE *f = _wfopen(g_log, L"a"); if (!f) return;
    SYSTEMTIME st; GetLocalTime(&st);
    fprintf(f, "%02d:%02d:%02d.%03d ", st.wHour, st.wMinute, st.wSecond, st.wMilliseconds);
    va_list ap; va_start(ap, fmt); vfprintf(f, fmt, ap); va_end(ap);
    fputc('\n', f); fflush(f); fclose(f);   /* flush each line: a crash shows exactly where it stopped */
}

/* ---- transparent forwarders: the 5 ClientSdk ordinals -> ClientSdk_orig.dll ---- */
static FARPROC p_ord[5];
static HMODULE g_real;
#define STUB(i) __attribute__((naked)) void proxy_ord##i(void){ __asm__ __volatile__("jmp *%0"::"m"(p_ord[i])); }
STUB(0) STUB(1) STUB(2) STUB(3) STUB(4)
static void real_init(void){
    wchar_t exe[MAX_PATH]; GetModuleFileNameW(NULL, exe, MAX_PATH);
    wchar_t *sl = wcsrchr(exe, L'\\'); if (sl) sl[1] = 0;
    wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%lsClientSdk_orig.dll", exe); p[MAX_PATH - 1] = 0;
    g_real = LoadLibraryW(p);
    if (!g_real) return;
    for (int i = 0; i < 5; i++) p_ord[i] = GetProcAddress(g_real, (LPCSTR)(uintptr_t)(i + 1));
}

/* ---- opt-in: inline hook on ntdll!NtCreateSection ---- */
#define SEC_NO_CHANGE_FLAG 0x00400000u
typedef LONG NTSTATUSx;
typedef NTSTATUSx (NTAPI *pNtCreateSection)(PHANDLE, ACCESS_MASK, PVOID, PLARGE_INTEGER, ULONG, ULONG, HANDLE);
static pNtCreateSection o_NtCreateSection;   /* trampoline to the real stub */
static DWORD g_img_size;
static int g_hits;

static NTSTATUSx NTAPI h_NtCreateSection(PHANDLE sh, ACCESS_MASK da, PVOID oa, PLARGE_INTEGER ms,
                                         ULONG prot, ULONG attr, HANDLE fh) {
    ULONG nprot = prot, nattr = attr;
    /* RemapPE makes pagefile-backed (FileHandle==NULL) EXECUTABLE sections to hold the copied image. */
    int is_exec = (prot == PAGE_EXECUTE || prot == PAGE_EXECUTE_READ ||
                   prot == PAGE_EXECUTE_WRITECOPY || prot == PAGE_EXECUTE_READWRITE);
    if (fh == NULL && is_exec) {
        ULONGLONG sz = ms ? (ULONGLONG)ms->QuadPart : 0;
        nprot = PAGE_EXECUTE_READWRITE;           /* raise the section MAX so later VirtualProtect(RW) works */
        nattr = attr & ~SEC_NO_CHANGE_FLAG;        /* allow protection changes on the views */
        g_hits++;
        if (g_hits <= 12)
            L("[early] NtCreateSection pagefile+exec size=%llX (img=%08X) prot %lX->%lX attr %lX->%lX (hit #%d)",
              sz, (unsigned)g_img_size, (unsigned long)prot, (unsigned long)nprot,
              (unsigned long)attr, (unsigned long)nattr, g_hits);
    }
    return o_NtCreateSection(sh, da, oa, ms, nprot, nattr, fh);
}

static void install_hook(void) {
    uintptr_t base = (uintptr_t)GetModuleHandleW(NULL);
    IMAGE_DOS_HEADER *dos = (IMAGE_DOS_HEADER *)base;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(base + dos->e_lfanew);
    g_img_size = nt->OptionalHeader.SizeOfImage;
    MEMORY_BASIC_INFORMATION mi; const char *ty = "?";
    if (VirtualQuery((void *)(base + 0x1000), &mi, sizeof mi))
        ty = mi.Type == MEM_IMAGE ? "IMAGE" : mi.Type == MEM_MAPPED ? "MAPPED" : mi.Type == MEM_PRIVATE ? "PRIVATE" : "?";
    L("[early] WC3INV18_EARLY_HOOK=1: exe base %08X SizeOfImage %08X TimeDateStamp %08X .text=%s (truoc remap -> dang IMAGE la dung)",
      (unsigned)base, (unsigned)g_img_size, (unsigned)nt->FileHeader.TimeDateStamp, ty);

    HMODULE ntdll = GetModuleHandleW(L"ntdll.dll");
    BYTE *f = ntdll ? (BYTE *)GetProcAddress(ntdll, "NtCreateSection") : NULL;
    if (!f) { L("[early] huy: khong tim thay ntdll!NtCreateSection"); return; }
    L("[early] NtCreateSection @ %p prologue: %02X %02X %02X %02X %02X", f, f[0], f[1], f[2], f[3], f[4]);
    /* WoW64 x86 syscall stub begins with 'mov eax, imm32' (B8 xx xx xx xx) = exactly one 5-byte
       instruction, safe to relocate. Any other prologue -> abort (do not risk the user's startup). */
    if (f[0] != 0xB8) { L("[early] huy: prologue khong phai 'mov eax,imm32' (B8) -> khong hook (giu nguyen game)"); return; }

    BYTE *tr = (BYTE *)VirtualAlloc(NULL, 32, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    if (!tr) { L("[early] huy: VirtualAlloc trampoline loi %lu", GetLastError()); return; }
    memcpy(tr, f, 5);
    tr[5] = 0xE9; *(int32_t *)(tr + 6) = (int32_t)((f + 5) - (tr + 10));
    o_NtCreateSection = (pNtCreateSection)tr;

    DWORD old = 0;
    if (!VirtualProtect(f, 5, PAGE_EXECUTE_READWRITE, &old)) { L("[early] huy: VirtualProtect ntdll loi %lu", GetLastError()); o_NtCreateSection = NULL; return; }
    f[0] = 0xE9; *(int32_t *)(f + 1) = (int32_t)((uintptr_t)h_NtCreateSection - ((uintptr_t)f + 5));
    DWORD tmp; VirtualProtect(f, 5, old, &tmp);
    FlushInstructionCache(GetCurrentProcess(), f, 5);
    L("[early] hook NtCreateSection CAI DAT OK (trampoline %p) -> cho remap cua game, se noi rong max-protect section code", tr);
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID r) {
    (void)h; (void)r;
    if (reason == DLL_PROCESS_ATTACH) {
        wchar_t exe[MAX_PATH]; GetModuleFileNameW(NULL, exe, MAX_PATH);
        wchar_t *sl = wcsrchr(exe, L'\\'); if (sl) *sl = 0; sl = wcsrchr(exe, L'\\'); if (sl) *sl = 0;
        _snwprintf(g_log, MAX_PATH - 1, L"%ls\\wc3_inv18\\wc3_inv18_early.log", exe); g_log[MAX_PATH - 1] = 0;
        real_init();
        wchar_t ev[8]; DWORD n = GetEnvironmentVariableW(L"WC3INV18_EARLY_HOOK", ev, 8);
        int on = (n == 1 && ev[0] == L'1');
        L("[early] ClientSdk proxy v8.50 nap: ClientSdk_orig.dll=%s, WC3INV18_EARLY_HOOK=%s",
          g_real ? "ok" : "MISSING!", on ? "1 (BAT thu nghiem)" : "0/khong dat (mac dinh: chi chuyen tiep, nhu v8.48)");
        if (on) install_hook();
    }
    return TRUE;
}
