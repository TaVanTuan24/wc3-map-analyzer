// wc3_inv18 - Phase 2: 14-slot extended inventory for Warcraft III 1.31.1 x86 (12164 / 12173)
// Proxy ClientSdk.dll (5 ordinals forwarded to ClientSdk_orig.dll by the .def file).
// Technique: DATA-ONLY hooks. The JASS native table lives on the heap as records
//   { char* name; void* func; uint32 argc; char* sig; ... }
// We swap record->func to our __cdecl hooks (all JASS natives are __cdecl, verified: plain 'ret').
// Zero writes to .text. No hardcoded build RVAs: everything is found at runtime.
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <stdarg.h>
#ifdef USE_VERSION_PROXY
extern void version_proxy_init(void);
extern DWORD proxy_GetFileVersionInfoSizeW(LPCWSTR, LPDWORD);
extern BOOL proxy_GetFileVersionInfoW(LPCWSTR, DWORD, DWORD, LPVOID);
extern BOOL proxy_VerQueryValueW(LPCVOID, LPCWSTR, LPVOID*, PUINT);
#define MY_GetFileVersionInfoSizeW proxy_GetFileVersionInfoSizeW
#define MY_GetFileVersionInfoW     proxy_GetFileVersionInfoW
#define MY_VerQueryValueW          proxy_VerQueryValueW
#else
#define MY_GetFileVersionInfoSizeW GetFileVersionInfoSizeW
#define MY_GetFileVersionInfoW     GetFileVersionInfoW
#define MY_VerQueryValueW          VerQueryValueW
#endif

typedef uint32_t u32;
#define CD __attribute__((cdecl))

/* ------------------------------------------------------------------ log */
static FILE *g_log; static int g_lines, g_suppressed; static CRITICAL_SECTION g_lcs;
#define LOG_MAX 600
static void L(const char *fmt, ...) {
    if (!g_log) return;
    EnterCriticalSection(&g_lcs);
    if (g_lines >= LOG_MAX) { g_suppressed++; LeaveCriticalSection(&g_lcs); return; }
    va_list ap; va_start(ap, fmt); vfprintf(g_log, fmt, ap); va_end(ap);
    fputc('\n', g_log); fflush(g_log); g_lines++;
    LeaveCriticalSection(&g_lcs);
}
static int g_trace = 250; /* first N hook events are traced, then silent */
#define T(...) do { if (g_trace > 0) { g_trace--; L(__VA_ARGS__); } } while (0)

/* ------------------------------------------------------------------ module info */
static HANDLE g_proc; static uintptr_t g_base, g_text_lo, g_text_hi; static size_t g_imgsz;
static int rd(uintptr_t a, void *b, size_t n) { SIZE_T got = 0; return ReadProcessMemory(g_proc, (LPCVOID)a, b, n, &got) && got == n; }

/* ------------------------------------------------------------------ natives */
typedef u32 (CD *fn0)(void);
typedef u32 (CD *fn1)(u32);
typedef u32 (CD *fn2)(u32, u32);
typedef u32 (CD *fn3)(u32, u32, u32);

enum {
  N_UnitInventorySize, N_UnitItemInSlot, N_UnitHasItem, N_UnitAddItem, N_UnitAddItemById, N_UnitAddItemToSlotById,
  N_UnitRemoveItem, N_UnitRemoveItemFromSlot, N_UnitDropItemSlot, N_RemoveItem, N_RemoveUnit, N_IsItemOwned,
  N_HOOKS_END,
  N_GetUnitX = N_HOOKS_END, N_GetUnitY, N_SetItemPosition, N_SetItemVisible, N_CreateItem, N_GetItemTypeId, N_GetUnitTypeId,
  N_UnitAddAbility, N_UnitRemoveAbility, N_GetUnitAbilityLevel, N_BlzUnitHideAbility, N_BlzGetItemAbilityByIndex,
  N_IsItemPowerup, N_GetWorldBounds, N_GetRectMinX, N_GetRectMinY, N_GetWidgetLife,
  N_REQUIRED,
  /* v5: optional natives for duplicate-item stat stacking (missing -> stacking disabled, everything else works) */
  N_BlzGetItemAbility = N_REQUIRED, N_BlzGetAbilityIntegerLevelField,
  N_BlzGetUnitBaseDamage, N_BlzSetUnitBaseDamage, N_BlzGetUnitArmor, N_BlzSetUnitArmor,
  N_BlzGetUnitMaxHP, N_BlzSetUnitMaxHP, N_BlzGetUnitMaxMana, N_BlzSetUnitMaxMana,
  N_GetHeroStr, N_SetHeroStr, N_GetHeroAgi, N_SetHeroAgi, N_GetHeroInt, N_SetHeroInt, N_IsUnitType,
  N_COUNT
};
static const char *NAT_NAME[N_COUNT] = {
  "UnitInventorySize","UnitItemInSlot","UnitHasItem","UnitAddItem","UnitAddItemById","UnitAddItemToSlotById",
  "UnitRemoveItem","UnitRemoveItemFromSlot","UnitDropItemSlot","RemoveItem","RemoveUnit","IsItemOwned",
  "GetUnitX","GetUnitY","SetItemPosition","SetItemVisible","CreateItem","GetItemTypeId","GetUnitTypeId",
  "UnitAddAbility","UnitRemoveAbility","GetUnitAbilityLevel","BlzUnitHideAbility","BlzGetItemAbilityByIndex",
  "IsItemPowerup","GetWorldBounds","GetRectMinX","GetRectMinY","GetWidgetLife",
  "BlzGetItemAbility","BlzGetAbilityIntegerLevelField",
  "BlzGetUnitBaseDamage","BlzSetUnitBaseDamage","BlzGetUnitArmor","BlzSetUnitArmor",
  "BlzGetUnitMaxHP","BlzSetUnitMaxHP","BlzGetUnitMaxMana","BlzSetUnitMaxMana",
  "GetHeroStr","SetHeroStr","GetHeroAgi","SetHeroAgi","GetHeroInt","SetHeroInt","IsUnitType" };
static const char *NAT_SIG[N_COUNT] = {
  "(Hunit;)I","(Hunit;I)Hitem;","(Hunit;Hitem;)B","(Hunit;Hitem;)B","(Hunit;I)Hitem;","(Hunit;II)B",
  "(Hunit;Hitem;)V","(Hunit;I)Hitem;","(Hunit;Hitem;I)B","(Hitem;)V","(Hunit;)V","(Hitem;)B",
  "(Hunit;)R","(Hunit;)R","(Hitem;RR)V","(Hitem;B)V","(IRR)Hitem;","(Hitem;)I","(Hunit;)I",
  "(Hunit;I)B","(Hunit;I)B","(Hunit;I)I","(Hunit;IB)V","(Hitem;I)Hability;",
  "(Hitem;)B","()Hrect;","(Hrect;)R","(Hrect;)R","(Hwidget;)R",
  "(Hitem;I)Hability;","(Hability;Habilityintegerlevelfield;I)I",
  "(Hunit;I)I","(Hunit;II)V","(Hunit;)R","(Hunit;R)V",
  "(Hunit;)I","(Hunit;I)V","(Hunit;)I","(Hunit;I)V",
  "(Hunit;B)I","(Hunit;IB)V","(Hunit;B)I","(Hunit;IB)V","(Hunit;B)I","(Hunit;IB)V","(Hunit;Hunittype;)B" };
static uintptr_t g_rec[N_COUNT]; static u32 g_orig[N_COUNT];
#define O1(n,a)     (((fn1)g_orig[n])(a))
#define O2(n,a,b)   (((fn2)g_orig[n])(a,b))
#define O3(n,a,b,c) (((fn3)g_orig[n])(a,b,c))

static float f_of(u32 v) { float f; memcpy(&f, &v, 4); return f; }
static float UX(u32 u) { return f_of(O1(N_GetUnitX, u)); }
static float UY(u32 u) { return f_of(O1(N_GetUnitY, u)); }
static void item_pos(u32 it, float x, float y) { O3(N_SetItemPosition, it, (u32)(uintptr_t)&x, (u32)(uintptr_t)&y); }
static u32 create_item(u32 id, float x, float y) { return O3(N_CreateItem, id, (u32)(uintptr_t)&x, (u32)(uintptr_t)&y); }

/* item -> ability codes (internal: handle->CItem, CItem::GetAbilityByIndex, CAbility+id) */
typedef void* (CD *h2obj_t)(u32);
typedef void* (__attribute__((thiscall)) *abil_by_idx_t)(void*, u32);
static h2obj_t g_h2item; static abil_by_idx_t g_item_abil;

/* ------------------------------------------------------------------ virtual inventory state */
#define EXT 8   /* 8 o mo rong (o 6..13) -> tong 14 o */
#define MAXU 256
typedef struct { u32 unit, utype; u32 item[EXT], itype[EXT]; } ventry;
static ventry g_v[MAXU];
#define MAXA 2048
/* v5: no sticky "native" flag any more.
   refs  = number of virtual-slot items of 'unit' that carry 'abil'
   added = WE called UnitAddAbility(unit, abil) (so we must remove it when refs reach 0 and no native item carries it)
   ap*   = stat delta WE applied directly for duplicate copies (always reverted exactly) */
typedef struct { u32 unit, abil; int refs; int added; int ap_dmg, ap_arm, ap_hp, ap_mp, ap_str, ap_agi, ap_int; } aref;
static u32 g_slot_ab[MAXU][EXT][8]; static unsigned char g_slot_nab[MAXU][EXT];
static int g_stats_ok;
static void revert_all_stats(void);
static aref g_a[MAXA];
static float g_hx, g_hy; static int g_hide_ok;
static int g_session;
static volatile LONG g_pending_reset;

static void reset_state(const char *why) {
    int n = 0; for (int i = 0; i < MAXU; i++) if (g_v[i].unit) n++;
    revert_all_stats();
    memset(g_v, 0, sizeof g_v); memset(g_a, 0, sizeof g_a); memset(g_slot_nab, 0, sizeof g_slot_nab); g_hide_ok = 0; g_session++;
    L("[reset] session %d (%s), cleared %d unit entries", g_session, why, n);
}
static ventry *vfind(u32 u) {
    if (!u) return NULL;
    for (int i = 0; i < MAXU; i++) if (g_v[i].unit == u) {
        u32 t = O1(N_GetUnitTypeId, u);
        if (t != g_v[i].utype) { L("[stale] unit %08X type %08X->%08X, entry dropped", u, g_v[i].utype, t); memset(&g_v[i], 0, sizeof g_v[i]); return NULL; }
        return &g_v[i];
    }
    return NULL;
}
static ventry *vget(u32 u) {
    ventry *e = vfind(u); if (e) return e;
    for (int i = 0; i < MAXU; i++) if (!g_v[i].unit) { g_v[i].unit = u; g_v[i].utype = O1(N_GetUnitTypeId, u); return &g_v[i]; }
    L("[error] unit table full (%d)", MAXU); return NULL;
}
static int vslot_valid(ventry *e, int s) {
    if (!e || !e->item[s]) return 0;
    if (O1(N_GetItemTypeId, e->item[s]) != e->itype[s]) { T("[stale] item %08X in slot %d", e->item[s], s + 6); e->item[s] = 0; e->itype[s] = 0; return 0; }
    return 1;
}
static ventry *vowner(u32 it, int *slot) {
    if (!it) return NULL;
    for (int i = 0; i < MAXU; i++) if (g_v[i].unit) for (int s = 0; s < EXT; s++) if (g_v[i].item[s] == it) { if (slot) *slot = s; return &g_v[i]; }
    return NULL;
}
static int ext_unit(u32 u) { return u && O1(N_UnitInventorySize, u) == 6; }
static int phys_full(u32 u) { for (int s = 0; s < 6; s++) if (!O2(N_UnitItemInSlot, u, s)) return 0; return 1; }
static int phys_slot_of(u32 u, u32 it) { for (int s = 0; s < 6; s++) if (O2(N_UnitItemInSlot, u, s) == it) return s; return -1; }
static int vfree(ventry *e) { if (!e) return -1; for (int s = 0; s < EXT; s++) if (!vslot_valid(e, s)) return s; return -1; }

/* ----- ability transfer with refcount ----- */
static aref *afind(u32 u, u32 a, int create) {
    for (int i = 0; i < MAXA; i++) if (g_a[i].unit == u && g_a[i].abil == a) return &g_a[i];
    if (!create) return NULL;
    for (int i = 0; i < MAXA; i++) if (!g_a[i].unit) { g_a[i].unit = u; g_a[i].abil = a; g_a[i].refs = 0; g_a[i].added = 0; return &g_a[i]; }
    L("[error] ability ref table full"); return NULL;
}
static u32 g_cnt_off, g_arr_off;  /* CItem: ability count / ability slot array (stride 0x14, raw id at +0x10) */
static int item_abils(u32 it, u32 *out, int max) {
    int n = 0; if (!g_h2item || !g_cnt_off) return 0;
    uintptr_t obj = (uintptr_t)g_h2item(it); if (!obj) { T("  item_abils: handle %08X -> no CItem", it); return 0; }
    u32 cnt = 0; if (!rd(obj + g_cnt_off, &cnt, 4)) return 0;
    if (cnt > 8) cnt = 8;
    for (u32 i = 0; i <= cnt && n < max; i++) {
        u32 code = 0; if (!rd(obj + g_arr_off + i * 0x14 + 0x10, &code, 4) || !code) continue;
        int ok = 1; for (int k = 0; k < 4; k++) { unsigned char ch = (code >> (8 * k)) & 0xFF; if (ch < 0x20 || ch > 0x7E) ok = 0; }
        if (ok) { int dup = 0; for (int q = 0; q < n; q++) if (out[q] == code) dup = 1; if (!dup) out[n++] = code; }
    }
    return n;
}

/* ------------------------------------------------------------------ v5: ability sync + duplicate stacking */
#define FC(a,b,c,d) (((u32)(a) << 24) | ((u32)(b) << 16) | ((u32)(c) << 8) | (u32)(d))
enum { ST_DMG, ST_ARM, ST_HP, ST_MP, ST_STR, ST_AGI, ST_INT, ST_N };
static const u32 ST_FIELD[ST_N] = { FC('I','a','t','t'), FC('I','d','e','f'), FC('I','l','i','f'), FC('I','m','a','n'),
                                    FC('I','s','t','r'), FC('I','a','g','i'), FC('I','i','n','t') };
static void item_abil_stats(u32 it, u32 ab, int *st) {
    memset(st, 0, ST_N * sizeof(int));
    if (!g_stats_ok) return;
    u32 h = O2(N_BlzGetItemAbility, it, ab); if (!h) return;
    for (int k = 0; k < ST_N; k++) st[k] = (int)O3(N_BlzGetAbilityIntegerLevelField, h, ST_FIELD[k], 0);
}
static int unit_alive(u32 u) { return u && O1(N_GetUnitTypeId, u) != 0; }
static int native_carries(u32 u, u32 ab) {
    for (int s = 0; s < 6; s++) {
        u32 it = O2(N_UnitItemInSlot, u, s); if (!it) continue;
        u32 ab2[8]; int n = item_abils(it, ab2, 8);
        for (int i = 0; i < n; i++) if (ab2[i] == ab) return 1;
    }
    return 0;
}
static void real_arg_call3(int n, u32 u, float v) { O2(n, u, (u32)(uintptr_t)&v); }
static void apply_stat(u32 u, int k, int d, int is_hero) {
    float f;
    if (!d || !g_stats_ok) return;
    switch (k) {
    case ST_DMG: O3(N_BlzSetUnitBaseDamage, u, (u32)((int)O2(N_BlzGetUnitBaseDamage, u, 0) + d), 0); break;
    case ST_ARM: f = f_of(O1(N_BlzGetUnitArmor, u)) + (float)d; real_arg_call3(N_BlzSetUnitArmor, u, f); break;
    case ST_HP:  O2(N_BlzSetUnitMaxHP, u, (u32)((int)O1(N_BlzGetUnitMaxHP, u) + d)); break;
    case ST_MP:  O2(N_BlzSetUnitMaxMana, u, (u32)((int)O1(N_BlzGetUnitMaxMana, u) + d)); break;
    case ST_STR: if (is_hero) O3(N_SetHeroStr, u, (u32)((int)O2(N_GetHeroStr, u, 0) + d), 0); break;
    case ST_AGI: if (is_hero) O3(N_SetHeroAgi, u, (u32)((int)O2(N_GetHeroAgi, u, 0) + d), 0); break;
    case ST_INT: if (is_hero) O3(N_SetHeroInt, u, (u32)((int)O2(N_GetHeroInt, u, 0) + d), 0); break;
    }
}
static int *ap_of(aref *r, int k) {
    switch (k) { case ST_DMG: return &r->ap_dmg; case ST_ARM: return &r->ap_arm; case ST_HP: return &r->ap_hp;
                 case ST_MP: return &r->ap_mp; case ST_STR: return &r->ap_str; case ST_AGI: return &r->ap_agi; }
    return &r->ap_int;
}
static void revert_applied(aref *r) {
    if (!unit_alive(r->unit)) { for (int k = 0; k < ST_N; k++) *ap_of(r, k) = 0; return; }
    int hero = g_stats_ok ? (O2(N_IsUnitType, r->unit, 0) != 0) : 0; /* UNIT_TYPE_HERO = ConvertUnitType(0) */
    for (int k = 0; k < ST_N; k++) { int *ap = ap_of(r, k); if (*ap) { apply_stat(r->unit, k, -*ap, hero); *ap = 0; } }
}
static void revert_all_stats(void) { for (int i = 0; i < MAXA; i++) if (g_a[i].unit) revert_applied(&g_a[i]); }
static int vindex(ventry *e) { return (int)(e - g_v); }

/* Bring the abilities of unit u in line with its virtual slots.
   - refs > 0 and ability not present on the unit -> we add it (hidden).
   - duplicate copies whose bonus is NOT produced by the engine (ability already present from another
     copy: native item or our own add) -> add the standard item stat fields directly, tracked in ap*. */
static void sync_unit_abils(u32 u) {
    if (!u) return;
    ventry *e = vfind(u);
    for (int i = 0; i < MAXA; i++) {
        aref *r = &g_a[i];
        if (r->unit != u) continue;
        if (r->refs <= 0 || !e) {
            revert_applied(r);
            if (r->added && unit_alive(u) && !native_carries(u, r->abil)) O2(N_UnitRemoveAbility, u, r->abil);
            memset(r, 0, sizeof *r);
            continue;
        }
        if (!r->added && O2(N_GetUnitAbilityLevel, u, r->abil) == 0) {
            O2(N_UnitAddAbility, u, r->abil); O3(N_BlzUnitHideAbility, u, r->abil, 1); r->added = 1;
            T("  abil %c%c%c%c ADD u=%08X refs=%d", (r->abil >> 24) & 0xFF, (r->abil >> 16) & 0xFF, (r->abil >> 8) & 0xFF, r->abil & 0xFF, u, r->refs);
        }
        int want[ST_N]; memset(want, 0, sizeof want);
        if (g_stats_ok) {
            int copies = 0, first[ST_N]; memset(first, 0, sizeof first);
            int vi = vindex(e);
            for (int s = 0; s < EXT; s++) {
                if (!vslot_valid(e, s)) continue;
                for (int q = 0; q < g_slot_nab[vi][s]; q++) if (g_slot_ab[vi][s][q] == r->abil) {
                    int st[ST_N]; item_abil_stats(e->item[s], r->abil, st);
                    for (int k = 0; k < ST_N; k++) { want[k] += st[k]; if (!copies) first[k] = st[k]; }
                    copies++;
                }
            }
            int covered;
            if (r->added) covered = 1;                             /* our add gives exactly one copy's bonus */
            else if (native_carries(u, r->abil)) covered = 0;     /* engine bonus comes from the native copy */
            else covered = copies;                                 /* present from elsewhere: don't guess, add nothing */
            if (copies > covered) { /* want = sum of the (copies - covered) extra copies = total - covered*first */ }
            for (int k = 0; k < ST_N; k++) want[k] = copies > covered ? want[k] - covered * first[k] : 0;
        }
        int hero = g_stats_ok ? (O2(N_IsUnitType, u, 0) != 0) : 0;
        for (int k = 0; k < ST_N; k++) {
            int *ap = ap_of(r, k);
            if (want[k] != *ap) {
                apply_stat(u, k, want[k] - *ap, hero);
                T("  abil %c%c%c%c dup-stat k=%d %+d -> %+d (u=%08X refs=%d added=%d)", (r->abil >> 24) & 0xFF, (r->abil >> 16) & 0xFF,
                  (r->abil >> 8) & 0xFF, r->abil & 0xFF, k, *ap, want[k], u, r->refs, r->added);
                *ap = want[k];
            }
        }
    }
}
static void apply_item(u32 u, u32 it, int add) {
    u32 ab[8]; int n = item_abils(it, ab, 8);
    for (int i = 0; i < n; i++) {
        aref *r = afind(u, ab[i], add); if (!r) continue;
        if (add) r->refs++; else r->refs--;
        T("  abil %c%c%c%c %s u=%08X refs=%d added=%d lvl=%d", (ab[i] >> 24) & 0xFF, (ab[i] >> 16) & 0xFF, (ab[i] >> 8) & 0xFF, ab[i] & 0xFF,
          add ? "+" : "-", u, r->refs, r->added, (int)O2(N_GetUnitAbilityLevel, u, ab[i]));
    }
}
static void drop_unit_abils(u32 u) { for (int i = 0; i < MAXA; i++) if (g_a[i].unit == u) { revert_applied(&g_a[i]); memset(&g_a[i], 0, sizeof g_a[i]); } }

static void hide_spot(void) {
    if (g_hide_ok) return;
    u32 r = ((fn0)g_orig[N_GetWorldBounds])();
    if (r) { g_hx = f_of(O1(N_GetRectMinX, r)) + 64.0f; g_hy = f_of(O1(N_GetRectMinY, r)) + 64.0f; g_hide_ok = 1; }
}
static void stash(u32 u, ventry *e, int s, u32 it) {
    e->item[s] = it; e->itype[s] = O1(N_GetItemTypeId, it);
    hide_spot();
    item_pos(it, g_hide_ok ? g_hx : UX(u), g_hide_ok ? g_hy : UY(u));
    O2(N_SetItemVisible, it, 0);
    apply_item(u, it, 1);
    { int vi = vindex(e); u32 ab[8]; int n = item_abils(it, ab, 8);
      for (int q = 0; q < n; q++) g_slot_ab[vi][s][q] = ab[q];
      g_slot_nab[vi][s] = (unsigned char)n; }
    sync_unit_abils(u);
    T("[stash] u=%08X item=%08X type=%08X -> slot %d", u, it, e->itype[s], s + 6);
}
static u32 unstash(u32 u, ventry *e, int s, int place) {
    u32 it = e->item[s]; e->item[s] = 0; e->itype[s] = 0;
    if (!it) return 0;
    apply_item(u, it, 0);
    g_slot_nab[vindex(e)][s] = 0;
    sync_unit_abils(u);
    if (place) { item_pos(it, UX(u), UY(u)); O2(N_SetItemVisible, it, 1); }
    T("[unstash] u=%08X item=%08X from slot %d place=%d", u, it, s + 6, place);
    return it;
}
static int powerup(u32 it) { return O1(N_IsItemPowerup, it) != 0; }


/* ------------------------------------------------------------------ v4: mouse poller (no new hooks)
   JASS arms with UnitDropItemSlot(null, null, 7771); the next UnitInventorySize(null) returns the
   click edge + slot under the cursor (local UI hit-test), else 0. */
static volatile LONG g_mouse_poll_armed = 0;
static int g_prev_rbtn = 0;
static int g_prev_lbtn = 0;

static int mouse_slot_at(double wx, double wy) {
    const double pad = 0.001;
    int k, s;
    for (k = 0; k < 8; k++) {
        double x0 = 0.2215 + k * 0.0355, x1 = x0 + 0.0340;
        if (wx >= x0 - pad && wx <= x1 + pad && wy >= 0.1455 - pad && wy <= 0.1795 + pad) return 6 + k;
    }
    for (s = 0; s < 6; s++) {
        int col = s & 1, row = s >> 1;
        double x0 = col ? 0.5530 : 0.5130, x1 = col ? 0.5890 : 0.5490;
        double y0 = row == 0 ? 0.0760 : (row == 1 ? 0.0380 : 0.0020);
        double y1 = row == 0 ? 0.1140 : (row == 1 ? 0.0750 : 0.0370);
        if (wx >= x0 - pad && wx <= x1 + pad && wy >= y0 - pad && wy <= y1 + pad) return s;
    }
    return -1;
}

static u32 mouse_poll(void) {
    HWND hwnd; DWORD pid = 0;
    int rnow, lnow, r_edge, l_edge, slot;
    POINT pt; RECT rc; int W, H;
    double ui_h, ui_w, x_off, wx, wy;
    g_mouse_poll_armed = 0;
    hwnd = GetForegroundWindow();
    if (!hwnd) { g_prev_rbtn = g_prev_lbtn = 0; return 0; }
    GetWindowThreadProcessId(hwnd, &pid);
    if (pid != GetCurrentProcessId()) { g_prev_rbtn = g_prev_lbtn = 0; return 0; }
    rnow = (GetAsyncKeyState(VK_RBUTTON) & 0x8000) ? 1 : 0;
    lnow = (GetAsyncKeyState(VK_LBUTTON) & 0x8000) ? 1 : 0;
    r_edge = rnow && !g_prev_rbtn;
    l_edge = lnow && !g_prev_lbtn;
    g_prev_rbtn = rnow;
    g_prev_lbtn = lnow;
    if (!r_edge && !l_edge) return 0;
    if (!GetCursorPos(&pt) || !ScreenToClient(hwnd, &pt) || !GetClientRect(hwnd, &rc)) return 0;
    W = rc.right - rc.left; H = rc.bottom - rc.top;
    if (W <= 0 || H <= 0) return 0;
    ui_h = (double)H;
    ui_w = ui_h * 4.0 / 3.0;
    x_off = ((double)W - ui_w) * 0.5;
    wx = ((double)pt.x - x_off) / ui_w * 0.8;
    wy = (1.0 - (double)pt.y / ui_h) * 0.6;
    slot = mouse_slot_at(wx, wy);
    if (r_edge) return (u32)(slot >= 0 ? 100 + slot : 300);
    return (u32)(slot >= 0 ? 200 + slot : 0);
}

/* v5: JASS asks (UnitDropItemSlot(null, null, 7780 + p), local player only) to press the native inventory
   hotkey of native slot p, so WC3 itself opens the targeting cursor for point/unit-target items. */
static void send_numpad(int p) {
    static const WORD vk[6] = { VK_NUMPAD7, VK_NUMPAD8, VK_NUMPAD4, VK_NUMPAD5, VK_NUMPAD1, VK_NUMPAD2 };
    if (p < 0 || p > 5) return;
    HWND hwnd = GetForegroundWindow(); DWORD pid = 0;
    if (!hwnd) return;
    GetWindowThreadProcessId(hwnd, &pid);
    if (pid != GetCurrentProcessId()) { L("[numpad] game window not in foreground -> skipped slot %d", p); return; }
    UINT sc = MapVirtualKeyW(vk[p], MAPVK_VK_TO_VSC);
    LPARAM dn = 1 | ((LPARAM)sc << 16), up = dn | ((LPARAM)1 << 30) | ((LPARAM)1 << 31);
    PostMessageW(hwnd, WM_KEYDOWN, vk[p], dn);
    PostMessageW(hwnd, WM_KEYUP, vk[p], up);
    L("[numpad] slot %d -> vk %02X", p, vk[p]);
}

/* ------------------------------------------------------------------ hooks (all __cdecl) */
#define SYNC() do { if (g_pending_reset) { g_pending_reset = 0; reset_state("new native table = new game"); } } while (0)
static u32 CD h_UnitInventorySize(u32 u) { SYNC();
    if (!u) {
        if (!g_mouse_poll_armed) return 0;
        return mouse_poll();
    }
    u32 r = O1(N_UnitInventorySize, u);
    if (r == 6) { sync_unit_abils(u); return 6 + EXT; }  /* v5: periodic self-heal (deferred ability removal) */
    return r; }
static u32 CD h_UnitItemInSlot(u32 u, u32 s) { SYNC();
    if ((int)s == -18018) { reset_state("blizzard.j signal"); return 0; }
    if (s < 6 || s >= 6 + EXT) return O2(N_UnitItemInSlot, u, s);
    ventry *e = vfind(u); return vslot_valid(e, s - 6) ? e->item[s - 6] : 0;
}
static u32 CD h_UnitHasItem(u32 u, u32 it) { SYNC();
    if (O2(N_UnitHasItem, u, it)) return 1;
    int s; ventry *e = vowner(it, &s); return (e && e->unit == u && vslot_valid(e, s)) ? 1 : 0;
}
static u32 CD h_UnitAddItem(u32 u, u32 it) { SYNC();
    int s; ventry *o = vowner(it, &s);
    if (o) {
        if (o->unit == u) return 1;
        unstash(o->unit, o, s, 1);  /* moving between units (e.g. hero swap scripts) */
    }
    u32 r = O2(N_UnitAddItem, u, it);
    if (r || !it || !ext_unit(u) || !phys_full(u) || powerup(it)) { sync_unit_abils(u); return r; }
    ventry *e = vget(u); int f = vfree(e);
    if (f < 0) return r;
    stash(u, e, f, it); return 1;
}
static u32 CD h_UnitAddItemById(u32 u, u32 id) { SYNC();
    /* the original creates the item at the unit's feet and returns null when the 6 slots are full */
    if (!ext_unit(u) || !phys_full(u)) return O2(N_UnitAddItemById, u, id);
    ventry *e = vget(u); int f = vfree(e);
    if (f < 0) return O2(N_UnitAddItemById, u, id);
    u32 it = create_item(id, UX(u), UY(u)); if (!it) return 0;
    if (powerup(it)) { O2(N_UnitAddItem, u, it); return it; }
    stash(u, e, f, it); return it;
}
static u32 CD h_UnitAddItemToSlotById(u32 u, u32 id, u32 s) { SYNC();
    if (s < 6 || s >= 6 + EXT || !ext_unit(u)) return O3(N_UnitAddItemToSlotById, u, id, s);
    ventry *e = vget(u); if (!e || vslot_valid(e, s - 6)) return 0;
    u32 it = create_item(id, UX(u), UY(u)); if (!it) return 0;
    stash(u, e, s - 6, it); return 1;
}
static u32 CD h_UnitRemoveItem(u32 u, u32 it) { SYNC();
    int s; ventry *e = vowner(it, &s);
    if (e && e->unit == u) { unstash(u, e, s, 1); return 0; }
    O2(N_UnitRemoveItem, u, it);
    sync_unit_abils(u);
    return 0;
}
static u32 CD h_UnitRemoveItemFromSlot(u32 u, u32 s) { SYNC();
    if (s < 6 || s >= 6 + EXT) { u32 r = O2(N_UnitRemoveItemFromSlot, u, s); sync_unit_abils(u); return r; }
    ventry *e = vfind(u); if (!vslot_valid(e, s - 6)) return 0;
    return unstash(u, e, s - 6, 1);
}
static u32 CD h_UnitDropItemSlot(u32 u, u32 it, u32 s) { SYNC();
    if (!u && !it && s == 7771) { g_mouse_poll_armed = 1; return 0; }
    int vs; ventry *o = vowner(it, &vs);
    int to_virtual = (s >= 6 && s < 6 + EXT);
    if (!u && !it && s >= 7780 && s <= 7785) { send_numpad((int)s - 7780); return 0; }
    if (!o && !to_virtual) { u32 r = O3(N_UnitDropItemSlot, u, it, s); if (u) sync_unit_abils(u); return r; }
    if (o && o->unit != u) return 0;
    if (!ext_unit(u)) return O3(N_UnitDropItemSlot, u, it, s);
    ventry *e = vget(u); if (!e) return 0;
    if (!o) { /* physical -> virtual slot */
        int p = phys_slot_of(u, it); if (p < 0) return 0;
        int t = s - 6; u32 other = vslot_valid(e, t) ? unstash(u, e, t, 1) : 0;
        O2(N_UnitRemoveItem, u, it);
        stash(u, e, t, it);
        if (other) { if (O2(N_UnitAddItem, u, other)) O3(N_UnitDropItemSlot, u, other, p); }
        sync_unit_abils(u);
        return 1;
    }
    if (to_virtual) { /* virtual -> virtual (swap) */
        int t = s - 6; if (t == vs) return 1;
        u32 a = e->item[vs], at = e->itype[vs];
        e->item[vs] = e->item[t]; e->itype[vs] = e->itype[t]; e->item[t] = a; e->itype[t] = at;
        { int vi = vindex(e); u32 tmp[8]; unsigned char tn;
          memcpy(tmp, g_slot_ab[vi][vs], sizeof tmp); memcpy(g_slot_ab[vi][vs], g_slot_ab[vi][t], sizeof tmp); memcpy(g_slot_ab[vi][t], tmp, sizeof tmp);
          tn = g_slot_nab[vi][vs]; g_slot_nab[vi][vs] = g_slot_nab[vi][t]; g_slot_nab[vi][t] = tn; }
        return 1;
    }
    /* virtual -> physical slot s */
    u32 cur = O2(N_UnitItemInSlot, u, s);
    unstash(u, e, vs, 1);
    if (cur) { O2(N_UnitRemoveItem, u, cur); stash(u, e, vs, cur); }
    if (!O2(N_UnitAddItem, u, it)) { L("[warn] DropItemSlot: UnitAddItem failed item=%08X", it); return 0; }
    O3(N_UnitDropItemSlot, u, it, s);
    sync_unit_abils(u);
    return 1;
}
static u32 CD h_RemoveItem(u32 it) { SYNC();
    int s; ventry *e = vowner(it, &s);
    if (e) { u32 u = e->unit; apply_item(u, it, 0); g_slot_nab[vindex(e)][s] = 0; e->item[s] = 0; e->itype[s] = 0; sync_unit_abils(u); T("[RemoveItem] item=%08X cleared from u=%08X slot %d", it, u, s + 6); }
    return O1(N_RemoveItem, it);
}
static u32 CD h_RemoveUnit(u32 u) { SYNC();
    ventry *e = NULL;
    for (int i = 0; i < MAXU; i++) if (g_v[i].unit == u) e = &g_v[i];
    if (e) {
        float x = UX(u), y = UY(u);
        for (int s = 0; s < EXT; s++) if (e->item[s] && O1(N_GetItemTypeId, e->item[s]) == e->itype[s]) {
            item_pos(e->item[s], x, y); O2(N_SetItemVisible, e->item[s], 1);
        }
        T("[RemoveUnit] u=%08X: virtual items dropped", u);
        memset(e, 0, sizeof *e); drop_unit_abils(u); /* unit is gone: applied stats vanish with it */
    }
    return O1(N_RemoveUnit, u);
}
static u32 CD h_IsItemOwned(u32 it) { SYNC(); if (O1(N_IsItemOwned, it)) return 1; int s; ventry *e = vowner(it, &s); return e && vslot_valid(e, s); }

static void *HOOKS[N_HOOKS_END] = {
  (void*)h_UnitInventorySize, (void*)h_UnitItemInSlot, (void*)h_UnitHasItem, (void*)h_UnitAddItem, (void*)h_UnitAddItemById,
  (void*)h_UnitAddItemToSlotById, (void*)h_UnitRemoveItem, (void*)h_UnitRemoveItemFromSlot, (void*)h_UnitDropItemSlot,
  (void*)h_RemoveItem, (void*)h_RemoveUnit, (void*)h_IsItemOwned };

/* ------------------------------------------------------------------ native table scan */
static int read_cstr(uintptr_t a, char *out, size_t n) {
    if (!rd(a, out, n)) { if (!rd(a, out, 16)) return 0; out[15] = 0; }
    out[n - 1] = 0; return 1;
}
static int scan_natives(void) {
    static unsigned char buf[0x10000];
    MEMORY_BASIC_INFORMATION mbi; uintptr_t a;
    uintptr_t strs[N_COUNT][8]; int ns[N_COUNT]; memset(ns, 0, sizeof ns);
    size_t nl[N_COUNT]; for (int k = 0; k < N_COUNT; k++) nl[k] = strlen(NAT_NAME[k]) + 1;
    for (int pass = 0; pass < 2; pass++) {
        a = 0x10000;
        while (a < 0x7FFE0000 && VirtualQuery((LPCVOID)a, &mbi, sizeof mbi)) {
            uintptr_t rb = (uintptr_t)mbi.BaseAddress, re = rb + mbi.RegionSize;
            if (mbi.State == MEM_COMMIT && mbi.Type == MEM_PRIVATE && (mbi.Protect & PAGE_READWRITE) && !(mbi.Protect & PAGE_GUARD)) {
                for (uintptr_t p = rb; p < re; p += sizeof buf) {
                    size_t n = (re - p) < sizeof buf ? (re - p) : sizeof buf;
                    if (!rd(p, buf, n)) continue;
                    if (pass == 0) {
                        for (size_t i = 1; i + 40 < n; i++) {
                            if (buf[i - 1] != 0 || buf[i] < 'B' || buf[i] > 'U') continue;
                            for (int k = 0; k < N_COUNT; k++)
                                if (ns[k] < 8 && buf[i] == (unsigned char)NAT_NAME[k][0] && !memcmp(buf + i, NAT_NAME[k], nl[k])) strs[k][ns[k]++] = p + i;
                        }
                    } else {
                        for (size_t i = 0; i + 16 <= n; i += 4) {
                            u32 v = *(u32*)(buf + i);
                            for (int k = 0; k < N_COUNT; k++) {
                                if (g_rec[k]) continue;
                                for (int s = 0; s < ns[k]; s++) if (v == strs[k][s]) {
                                    u32 fn = *(u32*)(buf + i + 4), argc = *(u32*)(buf + i + 8), sp = *(u32*)(buf + i + 12);
                                    char sig[48];
                                    int mine = (k < N_HOOKS_END && fn == (u32)(uintptr_t)HOOKS[k]);
                                    if ((mine || (fn >= g_text_lo && fn < g_text_hi)) && argc <= 32 && read_cstr(sp, sig, sizeof sig) && !strcmp(sig, NAT_SIG[k])) {
                                        g_rec[k] = p + i; if (!mine) g_orig[k] = fn;
                                    }
                                }
                            }
                        }
                    }
                }
            }
            a = re;
        }
    }
    int c = 0; for (int k = 0; k < N_REQUIRED; k++) if (g_rec[k]) c++;
    return c;
}

/* find E8 rel32 call after a byte pattern inside [f, f+lim) */
static uintptr_t call_after(uintptr_t f, const unsigned char *pat, int pl, int lim) {
    unsigned char b[256]; if (lim > 250) lim = 250; if (!rd(f, b, lim + 5)) return 0;
    for (int i = 0; i + pl + 5 <= lim; i++) if (!memcmp(b + i, pat, pl) && b[i + pl] == 0xE8) {
        int32_t d; memcpy(&d, b + i + pl + 1, 4); return f + i + pl + 5 + d;
    }
    return 0;
}
static void resolve_internals(void) {
    uintptr_t f = g_orig[N_BlzGetItemAbilityByIndex];
    static const unsigned char p1[] = {0x55,0x8B,0xEC,0xFF,0x75,0x08};
    static const unsigned char p2[] = {0xFF,0x75,0x0C,0x8B,0xC8};
    uintptr_t h2i = call_after(f, p1, sizeof p1, 32), gab = call_after(f, p2, sizeof p2, 48);
    if (h2i >= g_text_lo && h2i < g_text_hi && gab >= g_text_lo && gab < g_text_hi) {
        /* CItem::GetAbilityByIndex: 55 8B EC 8B 45 08 3B 81 <cnt32> 76 06 33 C0 5D C2 04 00 8D 04 80 8D 0C 81 8B 81 <arr+4> 23 81 <arr32> */
        unsigned char b[48];
        if (rd(gab, b, sizeof b) && b[0] == 0x55 && b[6] == 0x3B && b[7] == 0x81 && b[12] == 0x76 && b[20] == 0x8D && b[21] == 0x04 && b[22] == 0x80 &&
            b[26] == 0x8B && b[27] == 0x81 && b[32] == 0x23 && b[33] == 0x81) {
            memcpy(&g_cnt_off, b + 8, 4); memcpy(&g_arr_off, b + 34, 4);
            if (g_cnt_off > 0x2000 || g_arr_off > 0x2000) g_cnt_off = g_arr_off = 0;
        }
        if (g_cnt_off) { g_h2item = (h2obj_t)h2i; g_item_abil = (abil_by_idx_t)gab; }
    }
    L("internals: handle->CItem=%08X (RVA %07X) CItem::GetAbilityByIndex=%08X (RVA %07X) CItem abil count +0x%X, abil array +0x%X (id at +0x10, stride 0x14)%s",
      (unsigned)h2i, (unsigned)(h2i - g_base), (unsigned)gab, (unsigned)(gab - g_base), g_cnt_off, g_arr_off, g_h2item ? "" : "  [WARN: stat transfer disabled]");
}

static int page_rw_ok(uintptr_t addr) {
    MEMORY_BASIC_INFORMATION mbi;
    if (!VirtualQuery((LPCVOID)addr, &mbi, sizeof mbi)) return 0;
    return mbi.State == MEM_COMMIT && mbi.Type == MEM_PRIVATE &&
           (mbi.Protect & PAGE_READWRITE) && !(mbi.Protect & PAGE_GUARD);
}
static int verify_record(int k, uintptr_t rec, int allow_hooked) {
    if (!rec || !page_rw_ok(rec)) return 0;
    u32 raw[4]; if (!rd(rec, raw, sizeof raw)) return 0;
    u32 fn = raw[1], argc = raw[2];
    u32 want = (u32)(uintptr_t)HOOKS[k];
    if (fn != g_orig[k] && !(allow_hooked && fn == want)) return 0;
    if (argc > 32) return 0;
    char nm[36], sig[48];
    if (!read_cstr(raw[0], nm, sizeof nm) || strcmp(nm, NAT_NAME[k])) return 0;
    if (!read_cstr(raw[3], sig, sizeof sig) || strcmp(sig, NAT_SIG[k])) return 0;
    return 1;
}
static int safe_write_u32(uintptr_t addr, u32 val) {
    if (!page_rw_ok(addr)) return 0;
    SIZE_T wr = 0;
    return WriteProcessMemory(g_proc, (LPVOID)addr, &val, 4, &wr) && wr == 4;
}

/* Fast single-pass rebuild scan using already-known g_orig[0..N_HOOKS_END-1].
   Requires all 12 hook records to live in one contiguous native table (within 64 KB). */
static int scan_rebuild_hooks(uintptr_t out[N_HOOKS_END]) {
    static unsigned char buf[0x10000];
    typedef struct { uintptr_t rec[N_HOOKS_END]; int cnt; uintptr_t anchor; } cand_t;
    cand_t cands[8]; int nc = 0; memset(cands, 0, sizeof cands);
    MEMORY_BASIC_INFORMATION mbi; uintptr_t a = 0x10000;
    while (a < 0x7FFE0000 && VirtualQuery((LPCVOID)a, &mbi, sizeof mbi)) {
        uintptr_t rb = (uintptr_t)mbi.BaseAddress, re = rb + mbi.RegionSize;
        if (mbi.State == MEM_COMMIT && mbi.Type == MEM_PRIVATE && (mbi.Protect & PAGE_READWRITE) && !(mbi.Protect & PAGE_GUARD)) {
            for (uintptr_t p = rb; p < re; p += sizeof buf) {
                size_t n = (re - p) < sizeof buf ? (re - p) : sizeof buf;
                if (!rd(p, buf, n)) continue;
                for (size_t i = 0; i + 16 <= n; i += 4) {
                    u32 fn = *(u32*)(buf + i + 4);
                    if (fn < g_text_lo || fn >= g_text_hi) continue;
                    int hit = -1;
                    for (int k = 0; k < N_HOOKS_END; k++) if (fn == g_orig[k]) { hit = k; break; }
                    if (hit < 0) continue;
                    u32 argc = *(u32*)(buf + i + 8);
                    if (argc > 32) continue;
                    char nm[36], sig[48];
                    if (!read_cstr(*(u32*)(buf + i), nm, sizeof nm) || strcmp(nm, NAT_NAME[hit])) continue;
                    if (!read_cstr(*(u32*)(buf + i + 12), sig, sizeof sig) || strcmp(sig, NAT_SIG[hit])) continue;
                    uintptr_t raddr = p + i;
                    int ci = -1;
                    for (int c = 0; c < nc; c++) {
                        uintptr_t diff = raddr > cands[c].anchor ? (raddr - cands[c].anchor) : (cands[c].anchor - raddr);
                        if (diff < 0x10000) { ci = c; break; }
                    }
                    if (ci < 0 && nc < 8) { ci = nc++; cands[ci].anchor = raddr; }
                    if (ci >= 0 && !cands[ci].rec[hit]) { cands[ci].rec[hit] = raddr; cands[ci].cnt++; }
                }
            }
        }
        a = re;
    }
    /* Pick the last (highest-address / newest) complete contiguous table */
    int best = -1;
    for (int c = 0; c < nc; c++) if (cands[c].cnt == N_HOOKS_END) best = c;
    if (best < 0) return 0;
    memcpy(out, cands[best].rec, sizeof(uintptr_t) * N_HOOKS_END);
    return N_HOOKS_END;
}

static int g_rebuilds;
static void install_hooks(void) {
    int ok = 0, already = 0;
    for (int k = 0; k < N_HOOKS_END; k++) {
        if (!g_rec[k]) { L("  hook %-24s FAILED (record not found)", NAT_NAME[k]); continue; }
        if (!verify_record(k, g_rec[k], 1)) { L("  hook %-24s SKIPPED (record changed/unmapped)", NAT_NAME[k]); continue; }
        u32 cur = 0; rd(g_rec[k] + 4, &cur, 4);
        u32 want = (u32)(uintptr_t)HOOKS[k];
        if (cur == want) { already++; }
        else if (cur == g_orig[k] && safe_write_u32(g_rec[k] + 4, want)) { ok++; }
        else { L("  hook %-24s FAILED (record holds %08X)", NAT_NAME[k], (unsigned)cur); }
        if (g_rebuilds == 0) L("  hook %-24s %08X -> %08X  %s", NAT_NAME[k], (unsigned)g_orig[k], (unsigned)want, (cur == g_orig[k] || cur == want) ? "OK" : "FAIL");
    }
    L("hooks installed: %d/%d (already %d), errors: %d. Hero 6-slot inventories report %d slots.", ok + already, N_HOOKS_END, already, N_HOOKS_END - ok - already, 6 + EXT);
    if (g_rebuilds > 0 && (ok + already) == N_HOOKS_END) g_pending_reset = 1;  /* applied on the game thread at the next hook call */
}

static DWORD WINAPI init_thread(LPVOID unused) {
    (void)unused;
    g_proc = GetCurrentProcess();
    wchar_t exe[MAX_PATH], logp[MAX_PATH];
    GetModuleFileNameW(NULL, exe, MAX_PATH);
    wcscpy(logp, exe); wchar_t *sl = wcsrchr(logp, L'\\'); if (sl) sl[1] = 0; wcscat(logp, L"wc3_inv18.log");
    g_log = _wfopen(logp, L"w");
    if (!g_log) { wchar_t t[MAX_PATH]; GetTempPathW(MAX_PATH, t); wcscat(t, L"wc3_inv18.log"); g_log = _wfopen(t, L"w"); }
    SYSTEMTIME st; GetLocalTime(&st);
    L("wc3_inv18 (14-slot inventory: 6 native + 8 extended, data-only native hooks) %04d-%02d-%02d %02d:%02d:%02d local", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
    g_base = (uintptr_t)GetModuleHandleW(NULL);
    IMAGE_DOS_HEADER dos; IMAGE_NT_HEADERS32 nt;
    rd(g_base, &dos, sizeof dos); rd(g_base + dos.e_lfanew, &nt, sizeof nt);
    g_imgsz = nt.OptionalHeader.SizeOfImage;
    char build[64] = "?";
    { DWORD h = 0, sz = MY_GetFileVersionInfoSizeW(exe, &h);
      if (sz) { void *vb = malloc(sz); VS_FIXEDFILEINFO *fi; UINT fl;
        if (MY_GetFileVersionInfoW(exe, 0, sz, vb) && MY_VerQueryValueW(vb, L"\\", (void**)&fi, &fl))
          snprintf(build, sizeof build, "%u.%u.%u.%u", HIWORD(fi->dwFileVersionMS), LOWORD(fi->dwFileVersionMS), HIWORD(fi->dwFileVersionLS), LOWORD(fi->dwFileVersionLS));
        free(vb); } }
    L("exe build %s  base %08X  SizeOfImage %08X  TimeDateStamp %08X", build, (unsigned)g_base, (unsigned)g_imgsz, (unsigned)nt.FileHeader.TimeDateStamp);
    if (nt.FileHeader.Machine != 0x14C || strncmp(build, "1.31.", 5)) L("[warn] not a 1.31.x x86 exe - hooks will only install if every native signature matches");
    uintptr_t sec = g_base + dos.e_lfanew + sizeof(DWORD) + sizeof(IMAGE_FILE_HEADER) + nt.FileHeader.SizeOfOptionalHeader;
    for (int i = 0; i < nt.FileHeader.NumberOfSections; i++) {
        IMAGE_SECTION_HEADER sh; rd(sec + i * sizeof sh, &sh, sizeof sh);
        if (!memcmp(sh.Name, ".text", 5)) { g_text_lo = g_base + sh.VirtualAddress; g_text_hi = g_text_lo + sh.Misc.VirtualSize; }
    }
    L("[attach] injected into live match -> scanning & activating immediately (press F9 in future matches to re-activate)...");
    int first_run = 1;
    for (;;) {
        if (!first_run) {
            while (!(GetAsyncKeyState(VK_F9) & 0x8000)) Sleep(100);
            while (GetAsyncKeyState(VK_F9) & 0x8000) Sleep(50);
        }
        first_run = 0;

        DWORD t0 = GetTickCount();
        int found = 0;
        if (!g_orig[0]) {
            for (int k = 0; k < N_COUNT; k++) g_rec[k] = 0;
            found = scan_natives();
            L("[F9] initial scan: %d/%d records found (%lu ms)", found, N_COUNT, GetTickCount() - t0);
            g_stats_ok = 1;
            for (int k = N_REQUIRED; k < N_COUNT; k++) if (!g_rec[k] || !g_orig[k]) { g_stats_ok = 0; L("  optional native %-28s not found", NAT_NAME[k]); }
            L("duplicate-item stat stacking: %s", g_stats_ok ? "enabled" : "DISABLED (optional natives missing)");
            if (found != N_REQUIRED) {
                L("[F9] not all natives found -> NO hooks installed");
                continue;
            }
            resolve_internals();
            install_hooks();
            reset_state("F9 activate");
            MessageBeep(MB_OK);
        } else {
            uintptr_t cand[N_HOOKS_END]; memset(cand, 0, sizeof cand);
            found = scan_rebuild_hooks(cand);
            L("[F9] rebuild scan: %d/%d hooks found (%lu ms)", found, N_HOOKS_END, GetTickCount() - t0);
            if (found != N_HOOKS_END) {
                /* Fallback full scan if needed */
                for (int k = 0; k < N_COUNT; k++) g_rec[k] = 0;
                if (scan_natives() == N_REQUIRED) {
                    g_rebuilds++;
                    install_hooks();
                    reset_state("F9 full reactivate");
                    MessageBeep(MB_OK);
                }
                continue;
            }
            memcpy(g_rec, cand, sizeof cand);
            g_rebuilds++;
            install_hooks();
            reset_state("F9 reactivate");
            MessageBeep(MB_OK);
        }
    }
    return 0;
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID r) {
    (void)r;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(h);
#ifdef USE_VERSION_PROXY
        version_proxy_init();
#endif
        InitializeCriticalSection(&g_lcs);
        HANDLE th = CreateThread(NULL, 0, init_thread, NULL, 0, NULL);
        if (th) CloseHandle(th);
    }
    return TRUE;
}
