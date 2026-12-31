/* WC3_Inv18 v8.49 EARLY select-24 via ClientSdk.dll proxy (Warcraft III 1.31.1.12164 x86).
   The exe statically imports ClientSdk.dll (ordinal 1), so this proxy's DllMain runs at process
   init BEFORE the exe TLS callbacks / WinMain -> before the game self-remaps its image into
   anonymous MEM_MAPPED R-X views. At that moment .text is still a normal writable MEM_IMAGE, so we
   apply the 19 select-limit constants (12->24) + 6 order-handler + 8 callback detours here; the
   subsequent self-remap copies our patched bytes into the R-X views. Detours jump to handlers in
   THIS dll (absolute, same base after remap -> valid). Always-on for the session (no revert: once
   remapped the .text is R-X). Forwards all 5 ClientSdk ordinals to ClientSdk_orig.dll.
   Install: rename real ClientSdk.dll -> ClientSdk_orig.dll, drop this as ClientSdk.dll.
   Log: <game>\wc3_inv18\wc3_inv18_early.log  (lines tagged [early]) */
#include <windows.h>
#include <stdio.h>
#include <stdint.h>
typedef unsigned u32;
#define CD __cdecl
static uintptr_t g_base;
#define FB_IMAGE_BASE 0x400000u
#define FB_VA(a) ((uintptr_t)(a) - FB_IMAGE_BASE + g_base)
#define FB_RVA(a) ((unsigned)((uintptr_t)(a) - FB_IMAGE_BASE))
#define SEL_N 24
#define SEL_CHUNK 12
static wchar_t g_log[MAX_PATH];
static void L(const char *fmt, ...) {
    FILE *f = _wfopen(g_log, L"a"); if (!f) return;
    SYSTEMTIME st; GetLocalTime(&st);
    fprintf(f, "%02d:%02d:%02d.%03d ", st.wHour, st.wMinute, st.wSecond, st.wMilliseconds);
    va_list ap; va_start(ap, fmt); vfprintf(f, fmt, ap); va_end(ap); fputc('\n', f); fclose(f);
}
/* ---- sel tables (verbatim from wc3_inv18_extra.h) ---- */
static const struct { u32 va; unsigned char n, k; unsigned char b[7]; } sel_imm[] = {
    { 0x0D2890Cu, 4, 3, { 0x83, 0x7B, 0x10, 0x0C } },
    { 0x0D28CB4u, 7, 6, { 0x83, 0xBB, 0xF8, 0x01, 0x00, 0x00, 0x0C } },
    { 0x0D2D910u, 3, 2, { 0x83, 0xFE, 0x0C } },
    { 0x0D2D970u, 3, 2, { 0x83, 0xFE, 0x0C } },
    { 0x0F462BCu, 5, 1, { 0xBA, 0x0C, 0x00, 0x00, 0x00 } },
    { 0x0F469B5u, 5, 1, { 0xBF, 0x0C, 0x00, 0x00, 0x00 } },
    { 0x0F476C9u, 5, 1, { 0xBA, 0x0C, 0x00, 0x00, 0x00 } },
    { 0x0F44F24u, 2, 1, { 0x6A, 0x0C } },
    { 0x0D29B92u, 2, 1, { 0x6A, 0x0C } },
    { 0x105E4C0u, 5, 1, { 0xBA, 0x0C, 0x00, 0x00, 0x00 } },
    { 0x105E661u, 3, 2, { 0x83, 0xFB, 0x0C } },
    { 0x105EC1Cu, 3, 2, { 0x83, 0xF8, 0x0C } },
    { 0x105ED7Fu, 5, 1, { 0xB9, 0x0C, 0x00, 0x00, 0x00 } },
    { 0x105EDB2u, 3, 2, { 0x83, 0xF8, 0x0C } },
    { 0x105EDB5u, 5, 1, { 0xB8, 0x0C, 0x00, 0x00, 0x00 } },
    { 0x105EDBDu, 3, 2, { 0x83, 0xFF, 0x0C } },
    { 0x105EF7Bu, 5, 1, { 0xBB, 0x0C, 0x00, 0x00, 0x00 } },
    { 0x105F25Bu, 5, 1, { 0xBB, 0x0C, 0x00, 0x00, 0x00 } },
    { 0x105AD9Au, 3, 2, { 0x83, 0xF8, 0x0C } },
};
#define SEL_NIMM ((int)(sizeof sel_imm / sizeof sel_imm[0]))
static const u32 sel_hva[6] = { 0x105B0E0u, 0x105B4A0u, 0x105BC40u, 0x105C870u, 0x105CF10u, 0x105D940u };
#define SEL_NCB 8
static const struct { u32 va; unsigned char n; unsigned char b[7]; } sel_cb[SEL_NCB] = {
    { 0x105B3C0u, 5, { 0x55, 0x8B, 0xEC, 0x51, 0x53 } },
    { 0x105C3A0u, 6, { 0x55, 0x8B, 0xEC, 0x83, 0xEC, 0x20 } },
    { 0x105C600u, 6, { 0x55, 0x8B, 0xEC, 0x83, 0xEC, 0x18 } },
    { 0x105D590u, 6, { 0x55, 0x8B, 0xEC, 0x83, 0xEC, 0x0C } },
    { 0x105D750u, 6, { 0x55, 0x8B, 0xEC, 0x83, 0xEC, 0x0C } },
    { 0x105DFB0u, 6, { 0x55, 0x8B, 0xEC, 0x83, 0xEC, 0x0C } },
    { 0x105EF30u, 6, { 0x55, 0x8B, 0xEC, 0x8B, 0x45, 0x08 } },
    { 0x105A470u, 7, { 0x55, 0x8B, 0xEC, 0x56, 0x8B, 0x75, 0x0C } },
};
static const unsigned char sel_hpro[5] = { 0x55, 0x8B, 0xEC, 0x6A, 0xFF };
typedef unsigned char (CD *sel_h_fn)(u32, u32, u32, u32);
typedef unsigned char (CD *sel_c_fn)(void *, void *);
static sel_h_fn sel_horig[6];
static sel_c_fn sel_corig[SEL_NCB];
static unsigned char *sel_tramp;
static void *sel_u[128];
static int sel_nu, sel_lo, sel_hi, sel_act, sel_first;
static long sel_chunks;
static int sel_pass(void *u) {
    int k;
    for (k = 0; k < sel_nu; k++) if (sel_u[k] == u) break;
    if (k == sel_nu) { if (!sel_first || sel_nu >= 128) return 0; sel_u[sel_nu++] = u; }
    return k >= sel_lo && k < sel_hi;
}
#define SEL_CB(i) static unsigned char CD sel_cb##i(void *u, void *c) { if (sel_act && !sel_pass(u)) return 1; return sel_corig[i](u, c); }
SEL_CB(0) SEL_CB(1) SEL_CB(2) SEL_CB(3) SEL_CB(4) SEL_CB(5) SEL_CB(6) SEL_CB(7)
static unsigned char sel_run(int i, u32 a, u32 b, u32 c, u32 d) {
    unsigned char r; int tot, lo;
    if (sel_act || !a) return sel_horig[i](a, b, c, d);
    sel_act = 1; sel_first = 1; sel_nu = 0; sel_lo = 0; sel_hi = SEL_CHUNK;
    r = sel_horig[i](a, b, c, d);
    tot = sel_nu; sel_first = 0;
    if (tot > SEL_CHUNK && !(*(volatile unsigned short *)(uintptr_t)(a + 0x18) & 4)) {
        for (lo = SEL_CHUNK; lo < tot; lo += SEL_CHUNK) {
            sel_lo = lo; sel_hi = lo + SEL_CHUNK; sel_chunks++;
            r = (unsigned char)(sel_horig[i](a, b, c, d) | r);
        }
    }
    sel_act = 0;
    return r;
}
#define SEL_H(i) static unsigned char CD sel_h##i(u32 a, u32 b, u32 c, u32 d) { return sel_run(i, a, b, c, d); }
SEL_H(0) SEL_H(1) SEL_H(2) SEL_H(3) SEL_H(4) SEL_H(5)
static void *const sel_hw[6] = { (void *)sel_h0, (void *)sel_h1, (void *)sel_h2, (void *)sel_h3, (void *)sel_h4, (void *)sel_h5 };
static void *const sel_cw[SEL_NCB] = { (void *)sel_cb0, (void *)sel_cb1, (void *)sel_cb2, (void *)sel_cb3, (void *)sel_cb4, (void *)sel_cb5, (void *)sel_cb6, (void *)sel_cb7 };
/* ---- early writer (standard VirtualProtect: .text is writable IMAGE at this point) ---- */
static int ew(uintptr_t a, const void *src, size_t n) {
    DWORD old = 0;
    if (!VirtualProtect((void *)a, n, PAGE_EXECUTE_READWRITE, &old)) return 0;
    memcpy((void *)a, src, n);
    DWORD tmp; VirtualProtect((void *)a, n, old, &tmp);
    FlushInstructionCache(GetCurrentProcess(), (void *)a, n);
    return 1;
}
static int sel_check(void) {   /* confirm this is 1.31.1.12164 by matching every original site */
    for (int j = 0; j < SEL_NIMM; j++) { const unsigned char *a = (const unsigned char *)FB_VA(sel_imm[j].va); if (memcmp(a, sel_imm[j].b, sel_imm[j].n)) { L("[early] byte khac tai imm %08X (RVA %07X) -> KHONG patch (ban game khac?)", (unsigned)(uintptr_t)a, FB_RVA(sel_imm[j].va)); return 0; } }
    for (int i = 0; i < 6; i++) if (memcmp((const void *)FB_VA(sel_hva[i]), sel_hpro, 5)) { L("[early] byte khac tai handler %08X -> KHONG patch", (unsigned)FB_VA(sel_hva[i])); return 0; }
    for (int i = 0; i < SEL_NCB; i++) if (memcmp((const void *)FB_VA(sel_cb[i].va), sel_cb[i].b, sel_cb[i].n)) { L("[early] byte khac tai callback %08X -> KHONG patch", (unsigned)FB_VA(sel_cb[i].va)); return 0; }
    return 1;
}
static int sel_detour(uintptr_t at, int len, void *to, unsigned char *tr) {
    unsigned char j[8]; int32_t rel;
    memcpy(tr, (void *)at, len);
    tr[len] = 0xE9; rel = (int32_t)((at + len) - ((uintptr_t)tr + len + 5)); memcpy(tr + len + 1, &rel, 4);
    j[0] = 0xE9; rel = (int32_t)((uintptr_t)to - (at + 5)); memcpy(j + 1, &rel, 4);
    for (int k = 5; k < len; k++) j[k] = 0x90;
    return ew(at, j, len);
}
static const char *img_type(void) {
    MEMORY_BASIC_INFORMATION m;
    if (!VirtualQuery((void *)FB_VA(sel_hva[0]), &m, sizeof m)) return "qfail";
    return m.Type == MEM_IMAGE ? "IMAGE" : m.Type == MEM_MAPPED ? "MAPPED" : m.Type == MEM_PRIVATE ? "PRIVATE" : "?";
}
static void early_patch(void) {
    g_base = (uintptr_t)GetModuleHandleW(NULL);
    IMAGE_DOS_HEADER *dos = (IMAGE_DOS_HEADER *)g_base;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(g_base + dos->e_lfanew);
    L("[early] DllMain: exe base %08X  SizeOfImage %08X  TimeDateStamp %08X  .text type=%s truoc khi patch",
      (unsigned)g_base, (unsigned)nt->OptionalHeader.SizeOfImage, (unsigned)nt->FileHeader.TimeDateStamp, img_type());
    if (nt->FileHeader.TimeDateStamp != 0x5CF8737Au) L("[early] CANH BAO: TimeDateStamp khac 5CF8737A (van kiem tra byte)");
    if (!sel_check()) { L("[early] huy: byte goc khong khop -> khong ghi gi, giu nguyen game"); return; }
    sel_tramp = VirtualAlloc(NULL, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    if (!sel_tramp) { L("[early] huy: VirtualAlloc trampoline loi %lu", GetLastError()); return; }
    for (int i = 0; i < SEL_NCB; i++) {
        unsigned char *tc = sel_tramp + 256 + i * 32;
        sel_corig[i] = (sel_c_fn)tc;
        if (!sel_detour(FB_VA(sel_cb[i].va), sel_cb[i].n, sel_cw[i], tc)) { L("[early] huy: detour callback %d loi %lu", i, GetLastError()); return; }
    }
    for (int i = 0; i < 6; i++) {
        unsigned char *th = sel_tramp + i * 32;
        sel_horig[i] = (sel_h_fn)th;
        if (!sel_detour(FB_VA(sel_hva[i]), 5, sel_hw[i], th)) { L("[early] huy: detour handler %d loi %lu", i, GetLastError()); return; }
    }
    unsigned char v = SEL_N; int n = 0;
    for (int j = 0; j < SEL_NIMM; j++) { if (ew(FB_VA(sel_imm[j].va) + sel_imm[j].k, &v, 1)) n++; else L("[early] CANH BAO: ghi hang so %d loi %lu", j, GetLastError()); }
    L("[early] patch XONG: %d/%d hang so 12->24, 6 handler + %d callback detour, trampoline %08X -> chon toi da 24 unit (luon bat ca tran)",
      n, SEL_NIMM, SEL_NCB, (unsigned)(uintptr_t)sel_tramp);
    SetEnvironmentVariableW(L"WC3INV18_EARLYSEL", L"1");   /* main wc3_inv18.dll skips its own sel_hook */
}
/* ---- forward the 5 ClientSdk ordinals to ClientSdk_orig.dll ---- */
static FARPROC p_ord[5];
static HMODULE g_real;
#define STUB(i) __attribute__((naked)) void proxy_ord##i(void){ __asm__ __volatile__("jmp *%0"::"m"(p_ord[i])); }
STUB(0) STUB(1) STUB(2) STUB(3) STUB(4)
static void real_init(void){
    wchar_t exe[MAX_PATH]; GetModuleFileNameW(NULL, exe, MAX_PATH);
    wchar_t *sl = wcsrchr(exe, L'\\'); if (sl) sl[1]=0;
    wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH-1, L"%lsClientSdk_orig.dll", exe); p[MAX_PATH-1]=0;
    g_real = LoadLibraryW(p);
    if (!g_real) return;
    for (int i=0;i<5;i++) p_ord[i] = GetProcAddress(g_real, (LPCSTR)(uintptr_t)(i+1));
}
BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID r) {
    (void)h; (void)r;
    if (reason == DLL_PROCESS_ATTACH) {
        wchar_t exe[MAX_PATH]; GetModuleFileNameW(NULL, exe, MAX_PATH);
        wchar_t *sl = wcsrchr(exe, L'\\'); if (sl) *sl = 0; sl = wcsrchr(exe, L'\\'); if (sl) *sl = 0;
        _snwprintf(g_log, MAX_PATH - 1, L"%ls\\wc3_inv18\\wc3_inv18_early.log", exe); g_log[MAX_PATH - 1] = 0;
        real_init();
        L("[early] ClientSdk proxy nap: ClientSdk_orig.dll=%s", g_real ? "ok" : "MISSING!");
        early_patch();
    }
    return TRUE;
}
