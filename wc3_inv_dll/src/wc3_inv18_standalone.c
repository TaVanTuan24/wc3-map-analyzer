// wc3_inv18 v8.52 (base v6) - 14-slot extended inventory for Warcraft III 1.31.1 x86 (12164 / 12173)
// Proxy ClientSdk.dll (5 ordinals forwarded to ClientSdk_orig.dll by the .def file).
// Technique: DATA-ONLY hooks. The JASS native table lives on the heap as records
//   { char* name; void* func; uint32 argc; char* sig; ... }
// We swap record->func to our __cdecl hooks (all JASS natives are __cdecl, verified: plain 'ret').
// Zero writes to .text. No hardcoded build RVAs: everything is found at runtime.
// v8.14: native HP numbers / command-card cooldown / native click via unique AOB + RTTI, main-thread only (JASS 7801).
// v8.15: CSimpleFontString ctor show=1 (region enters the draw list -> HP numbers drawn); cooldown glue-frame parent (live test: still not drawn).
// v8.16: cooldown text child of a plain CSimpleFrame overlay (parent = CCommandButton, created after the cooldown glue frame).
#include <windows.h>
#include <tlhelp32.h>
// v8.18: auto-attach safe at Main Menu - initial scan retries until the native table exists; monitor re-hooks every new match table automatically (no F9).
// v8.19: passive at Main Menu / Custom Game (no heap scan, no hooks); activation gated by the decoded static CGameUI pointer.
// v8.20: the DLL lives ONLY inside a running match. wc3_inv18_attach.exe injects it after our JASS writes the match marker
//        (CustomMapData\wc3inv18_match.pld, 2 s after the match started). At match end every hooked record is restored,
//        the window subclass and the vectored handler are removed, the hotkey thread exits and the DLL unloads itself.
//        Native-table scan: single bounded pass, no 8-copies string cap, chunk overlap, LARGE_ADDRESS_AWARE address range.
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
#define LOG_MAX 4000
static void L(const char *fmt, ...) {
    if (!g_log) return;
    EnterCriticalSection(&g_lcs);
    if (g_lines >= LOG_MAX) { g_suppressed++; LeaveCriticalSection(&g_lcs); return; }
    { SYSTEMTIME lt; GetLocalTime(&lt); fprintf(g_log, "[%02d:%02d:%02d.%03d] ", lt.wHour, lt.wMinute, lt.wSecond, lt.wMilliseconds); }
    va_list ap; va_start(ap, fmt); vfprintf(g_log, fmt, ap); va_end(ap);
    fputc('\n', g_log); fflush(g_log); g_lines++;
    LeaveCriticalSection(&g_lcs);
}
static int g_trace = 250; /* first N hook events are traced, then silent */
#define T(...) do { if (g_trace > 0) { g_trace--; L(__VA_ARGS__); } } while (0)

/* ------------------------------------------------------------------ module info */
static HANDLE g_proc; static uintptr_t g_base, g_text_lo, g_text_hi; static size_t g_imgsz;
static uintptr_t g_addr_hi = 0x7FFF0000;   /* v8.20: = lpMaximumApplicationAddress (0xFFFEFFFF for the LAA exe on 64-bit Windows) */
static int rd(uintptr_t a, void *b, size_t n) { SIZE_T got = 0; return ReadProcessMemory(g_proc, (LPCVOID)a, b, n, &got) && got == n; }

/* ------------------------------------------------------------------ natives */
typedef u32 (CD *fn0)(void);
typedef u32 (CD *fn1)(u32);
typedef u32 (CD *fn2)(u32, u32);
typedef u32 (CD *fn3)(u32, u32, u32);

enum {
  N_UnitInventorySize, N_UnitItemInSlot, N_UnitHasItem, N_UnitAddItem, N_UnitAddItemById, N_UnitAddItemToSlotById,
  N_UnitRemoveItem, N_UnitRemoveItemFromSlot, N_UnitDropItemSlot, N_RemoveItem, N_RemoveUnit, N_IsItemOwned,
  N_UnitRemoveAbility,   /* v8.22: hooked to keep map drop-trigger ability removals while the item sits in an extra slot */
  N_HOOKS_END,
  N_GetUnitX = N_HOOKS_END, N_GetUnitY, N_SetItemPosition, N_SetItemVisible, N_CreateItem, N_GetItemTypeId, N_GetUnitTypeId,
  N_UnitAddAbility, N_GetUnitAbilityLevel, N_BlzUnitHideAbility, N_BlzGetItemAbilityByIndex,
  N_IsItemPowerup, N_GetWorldBounds, N_GetRectMinX, N_GetRectMinY, N_GetWidgetLife,
  N_REQUIRED,
  /* v5: optional natives for duplicate-item stat stacking (missing -> stacking disabled, everything else works) */
  N_BlzGetItemAbility = N_REQUIRED, N_BlzGetAbilityIntegerLevelField,
  N_BlzGetUnitBaseDamage, N_BlzSetUnitBaseDamage, N_BlzGetUnitArmor, N_BlzSetUnitArmor,
  N_BlzGetUnitMaxHP, N_BlzSetUnitMaxHP, N_BlzGetUnitMaxMana, N_BlzSetUnitMaxMana,
  N_GetHeroStr, N_SetHeroStr, N_GetHeroAgi, N_SetHeroAgi, N_GetHeroInt, N_SetHeroInt, N_IsUnitType,
  N_STATS_END,
  /* v6: optional natives, each feature degrades independently when missing */
  N_UnitMakeAbilityPermanent = N_STATS_END, N_BlzGetAbilityRealLevelField, N_BlzGetUnitRealField, N_BlzSetUnitRealField,
  N_BlzGetUnitAttackCooldown, N_BlzSetUnitAttackCooldown,
  N_SetUnitAbilityLevel,   /* v8.22 */
  N_BlzGetUnitAbility,     /* v8.22: item stats of a stashed (ground) item come from the hero's instance of the same rawcode */
  N_BlzSetAbilityIntegerLevelField, N_ConvertAbilityIntegerLevelField,
  N_COUNT
};
static const char *NAT_NAME[N_COUNT] = {
  "UnitInventorySize","UnitItemInSlot","UnitHasItem","UnitAddItem","UnitAddItemById","UnitAddItemToSlotById",
  "UnitRemoveItem","UnitRemoveItemFromSlot","UnitDropItemSlot","RemoveItem","RemoveUnit","IsItemOwned",
  "UnitRemoveAbility",
  "GetUnitX","GetUnitY","SetItemPosition","SetItemVisible","CreateItem","GetItemTypeId","GetUnitTypeId",
  "UnitAddAbility","GetUnitAbilityLevel","BlzUnitHideAbility","BlzGetItemAbilityByIndex",
  "IsItemPowerup","GetWorldBounds","GetRectMinX","GetRectMinY","GetWidgetLife",
  "BlzGetItemAbility","BlzGetAbilityIntegerLevelField",
  "BlzGetUnitBaseDamage","BlzSetUnitBaseDamage","BlzGetUnitArmor","BlzSetUnitArmor",
  "BlzGetUnitMaxHP","BlzSetUnitMaxHP","BlzGetUnitMaxMana","BlzSetUnitMaxMana",
  "GetHeroStr","SetHeroStr","GetHeroAgi","SetHeroAgi","GetHeroInt","SetHeroInt","IsUnitType",
  "UnitMakeAbilityPermanent","BlzGetAbilityRealLevelField","BlzGetUnitRealField","BlzSetUnitRealField",
  "BlzGetUnitAttackCooldown","BlzSetUnitAttackCooldown",
  "SetUnitAbilityLevel", "BlzGetUnitAbility",
  "BlzSetAbilityIntegerLevelField", "ConvertAbilityIntegerLevelField" };
static const char *NAT_SIG[N_COUNT] = {
  "(Hunit;)I","(Hunit;I)Hitem;","(Hunit;Hitem;)B","(Hunit;Hitem;)B","(Hunit;I)Hitem;","(Hunit;II)B",
  "(Hunit;Hitem;)V","(Hunit;I)Hitem;","(Hunit;Hitem;I)B","(Hitem;)V","(Hunit;)V","(Hitem;)B",
  "(Hunit;I)B",
  "(Hunit;)R","(Hunit;)R","(Hitem;RR)V","(Hitem;B)V","(IRR)Hitem;","(Hitem;)I","(Hunit;)I",
  "(Hunit;I)B","(Hunit;I)I","(Hunit;IB)V","(Hitem;I)Hability;",
  "(Hitem;)B","()Hrect;","(Hrect;)R","(Hrect;)R","(Hwidget;)R",
  "(Hitem;I)Hability;","(Hability;Habilityintegerlevelfield;I)I",
  "(Hunit;I)I","(Hunit;II)V","(Hunit;)R","(Hunit;R)V",
  "(Hunit;)I","(Hunit;I)V","(Hunit;)I","(Hunit;I)V",
  "(Hunit;B)I","(Hunit;IB)V","(Hunit;B)I","(Hunit;IB)V","(Hunit;B)I","(Hunit;IB)V","(Hunit;Hunittype;)B",
  "(Hunit;BI)B","(Hability;Habilityreallevelfield;I)R","(Hunit;Hunitrealfield;)R","(Hunit;Hunitrealfield;R)B",
  "(Hunit;I)R","(Hunit;RI)V",
  "(Hunit;II)I", "(Hunit;I)Hability;",
  "(Hability;Habilityintegerlevelfield;II)B", "(I)Habilityintegerlevelfield;" };
static uintptr_t g_rec[N_COUNT]; static u32 g_orig[N_COUNT];
#define O1(n,a)     (((fn1)g_orig[n])(a))
#define O2(n,a,b)   (((fn2)g_orig[n])(a,b))
#define O3(n,a,b,c) (((fn3)g_orig[n])(a,b,c))
/* v8.22: x86 boolean natives return in AL; the upper EAX bytes are garbage -> mask before branching */
static inline u32 lo8(u32 v) { return v & 0xFFu; }
#define B1(n,a)     lo8(O1(n,a))
#define B2(n,a,b)   lo8(O2(n,a,b))
#define B3(n,a,b,c) lo8(O3(n,a,b,c))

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
typedef struct {
    u32 unit, utype, item[EXT], itype[EXT];
    uintptr_t cu, main_inv, extra[2];
    u32 extra_id[2];
    unsigned native_slots;   /* cached handles backed by engine slots, not stash refs */
    int mode;               /* 0 = undecided, 1 = native, -1 = virtual */
} ventry;
static volatile LONG g_extra_virtual;
static int extra_put(ventry *e, int s, u32 it);
static int extra_take(ventry *e, int s);
static void extra_refresh(ventry *e);
static void extra_init(ventry *e);
static void extra_migrate(ventry *e);
static int extra_busy;
static ventry g_v[MAXU];
#define MAXA 2048
/* v5: no sticky "native" flag any more.
   refs  = number of virtual-slot items of 'unit' that carry 'abil'
   added = WE called UnitAddAbility(unit, abil) (so we must remove it when refs reach 0 and no native item carries it)
   ap*   = stat delta WE applied directly for duplicate copies (always reverted exactly) */
/* v6 stat kinds (duplicate copies / failed adds get these applied directly, always reverted exactly) */
enum { ST_DMG, ST_ARM, ST_HP, ST_MP, ST_STR, ST_AGI, ST_INT, ST_HPR, ST_AS, ST_MS, ST_MPR, ST_N };
/* fail   = UnitAddAbility refused the ability (requirements / not addable) -> stats of ALL copies applied directly
   orphan = no virtual copy left but our hidden copy must stay because a native item carries the same rawcode
            (removing it could strip the item's own instance) -> one copy's stats are compensated negatively */
typedef struct { u32 unit, abil; int refs; int added; int fail; int orphan; int ap[ST_N]; float mpr_abs; } aref;
static u32 g_slot_ab[MAXU][EXT][8]; static unsigned char g_slot_nab[MAXU][EXT];
static int g_stats_ok;
static void revert_all_stats(void);
static aref g_a[MAXA];
/* v8.22: per-unit aggregate of directly applied attack-speed bonus (x1000) */
static struct { u32 unit; int tot; } g_as_u[MAXA];
static int g_nkind, g_nkvt;   /* v8.22 ability kind cache sizes (see vt_mask) */
#define CAPMAX 12   /* v8.22: map drop-trigger capture, see move_to_virtual */
typedef struct { u32 ab[CAPMAX]; unsigned char lvl[CAPMAX]; unsigned char n, used, active, pad; int dst[4]; } capent;
static capent g_cap[MAXU][EXT];
static capent *g_cap_cur; static u32 g_cap_u; static int g_cap_native;
static float g_hx, g_hy; static int g_hide_ok;
static int g_session;
/* v7.3: kho phu cong chi so ON/OFF (F7 > Tien ich). 1 = o 6..13 cong ability/chi so nhu cu (mac dinh),
   0 = o 6..13 chi chua do. refs / g_slot_ab van duoc cap nhat khi OFF de bat lai la ap dung dung. */
static int g_ext_stats_on = 1;
static int g_ilog;
static volatile LONG g_pending_reset;
static volatile LONG g_first_tick_logged = 1; static DWORD g_act_tick;   /* v8.28 timing log */
static int g_resident;   /* v8.28: loaded at game start by the optional x86\version.dll proxy (env WC3INV18_RESIDENT=1) */
static volatile LONG g_match_active;       /* v8.19: 1 while a match is hooked; hk_thread stays idle while 0 */
static volatile LONG g_nat_forget_req; /* v8.14 */

/* v8.32 (review #1): revert = 0 when a new native table means a new game (SYNC): g_a[] belongs to the previous match and
   handle ids repeat, so reverting would subtract old duplicate-item deltas from a unit of the new match.
   revert = 1 for the blizzard.j signal -18018 (same game). */
static void reset_state_ex(const char *why, int revert) {
    int n = 0; for (int i = 0; i < MAXU; i++) if (g_v[i].unit) n++;
    if (revert) revert_all_stats();
    memset(g_v, 0, sizeof g_v); memset(g_a, 0, sizeof g_a); memset(g_slot_nab, 0, sizeof g_slot_nab); memset(g_cap, 0, sizeof g_cap); memset(g_as_u, 0, sizeof g_as_u); g_nkind = 0; g_nkvt = 0; g_cap_cur = NULL; g_cap_u = 0; g_hide_ok = 0; g_session++; g_ilog = 0;
    g_cap_native = 0;
    g_ext_stats_on = 1; /* v7.3: moi tran bat dau voi kho phu cong chi so = ON */
    g_nat_forget_req = 1; /* v8.14: native HP / cooldown texts belong to the previous match */
    L("[reset] session %d (%s), cleared %d unit entries%s", g_session, why, n, revert ? "" : " (no stat revert)");
}
static void reset_state(const char *why) { reset_state_ex(why, 1); }
static ventry *vfind(u32 u) {
    if (!u) return NULL;
    for (int i = 0; i < MAXU; i++) if (g_v[i].unit == u) {
        u32 t = O1(N_GetUnitTypeId, u);
        if (t != g_v[i].utype) { L("[stale] unit %08X type %08X->%08X, entry dropped", u, g_v[i].utype, t); memset(&g_v[i], 0, sizeof g_v[i]); memset(g_cap[i], 0, sizeof g_cap[i]); return NULL; }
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
    if (O1(N_GetItemTypeId, e->item[s]) != e->itype[s]) {
        if (e->native_slots & (1u << s)) return 0; /* refresh owns native-slot cleanup */
        T("[stale] item %08X in slot %d", e->item[s], s + 6); e->item[s] = 0; e->itype[s] = 0; return 0; }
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
    for (int i = 0; i < MAXA; i++) if (!g_a[i].unit) { memset(&g_a[i], 0, sizeof g_a[i]); g_a[i].unit = u; g_a[i].abil = a; return &g_a[i]; }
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
        if (ok) out[n++] = code;   /* v8.22: keep duplicates (an item listing AIx5 three times gives three bonuses) */
    }
    return n;
}

/* ------------------------------------------------------------------ v6: ability sync + duplicate stacking */
#define FC(a,b,c,d) (((u32)(a) << 24) | ((u32)(b) << 16) | ((u32)(c) << 8) | (u32)(d))
static const u32 ST_FIELD[ST_N] = { FC('I','a','t','t'), FC('I','d','e','f'), FC('I','l','i','f'), FC('I','m','a','n'),
                                    FC('I','s','t','r'), FC('I','a','g','i'), FC('I','i','n','t'), FC('I','h','p','r'),
                                    FC('I','s','x','1'), FC('I','m','v','b'), FC('I','m','r','p') };
static const char *ST_NAME[ST_N] = { "dmg", "arm", "hp", "mp", "str", "agi", "int", "hpregen", "atkspd", "movespd", "manaregen%" };
/* real-valued fields are stored x1000 */
static int st_real(int k) { return k == ST_AS || k == ST_MPR; }
static int g_perm_ok, g_rfield_ok, g_ufield_ok, g_as_ok;
#define UF_HPR FC('u','h','p','r')
#define UF_MPR FC('u','m','p','r')   /* v8.22 UNIT_RF_MANA_REGENERATION */
/* Which kinds can be applied directly for extra copies.
   ST_MS : WC3 itself never stacks item move-speed bonuses -> nothing to add.
   ST_MPR: % of the unit's base regen, no exact setter -> logged only. */
static int st_applies(int k) {
    if (!g_stats_ok) return 0;
    if (k == ST_MS) return 0;
    if (k == ST_HPR || k == ST_MPR) return g_ufield_ok;   /* v8.22: AIrm duplicates -> umpr */
    if (k == ST_AS) return g_as_ok;
    return 1;
}
/* v8.22: BlzGetAbilityIntegerLevelField / RealLevelField do NOT check the ability type: 'Idef', 'Ilif', 'Isx1'... all read the
   same data column, so an AIx2 (+2 attributes) also "reads" +2 armor / hp / mana. The stat kinds an item ability really gives are
   taken from its engine class (RTTI name of the CAbility vtable), learned from carried items (CItem::GetAbilityByIndex, rawcode at
   CAbility+0x34). Unknown rawcode -> no direct stats (never guess). */
#define C4(a) (char)(((a) >> 24) & 0xFF), (char)(((a) >> 16) & 0xFF), (char)(((a) >> 8) & 0xFF), (char)((a) & 0xFF)
#define KMAX 768
static struct { u32 code; unsigned short mask; } g_kind[KMAX];
static struct { u32 vt; unsigned short mask; } g_kvt[64];
static unsigned short vt_mask(u32 vt) {
    for (int i = 0; i < g_nkvt; i++) if (g_kvt[i].vt == vt) return g_kvt[i].mask;
    unsigned short m = 0x8000; u32 col = 0, td = 0; char nm[64]; memset(nm, 0, sizeof nm);
    if (vt && rd(vt - 4, &col, 4) && col && rd(col + 12, &td, 4) && td && rd(td + 8, nm, sizeof nm - 1)) {
        static const struct { const char *n; unsigned short m; } K[] = {
            { ".?AVCAbilityAttackBonus@@", 1 << ST_DMG }, { ".?AVCAbilityAttributeBonus@@", (1 << ST_STR) | (1 << ST_AGI) | (1 << ST_INT) },
            { ".?AVCAbilityDefenseBonus@@", 1 << ST_ARM }, { ".?AVCAbilityMaxLifeBonus@@", 1 << ST_HP }, { ".?AVCAbilityMaxManaBonus@@", 1 << ST_MP },
            { ".?AVCAbilityRegenLife@@", 1 << ST_HPR }, { ".?AVCAbilityAttackSpeedBonus@@", 1 << ST_AS }, { ".?AVCAbilityMoveSpeedBonus@@", 1 << ST_MS },
            { ".?AVCAbilityItemRegenMana@@", 1 << ST_MPR } };
        for (unsigned j = 0; j < sizeof K / sizeof K[0]; j++) if (!strcmp(nm, K[j].n)) m = 0x8000 | K[j].m;
        if (g_nkvt < 64) { g_kvt[g_nkvt].vt = vt; g_kvt[g_nkvt].mask = m; g_nkvt++; }
        T("[kind] vtable %08X %s -> mask %04X", vt, nm, m);
    }
    return m;
}
static int kind_of(u32 code) { for (int i = 0; i < g_nkind; i++) if (g_kind[i].code == code) return g_kind[i].mask; return 0; }
static void learn_kinds(u32 it) {
    if (!it || !g_h2item || !g_item_abil || !g_cnt_off) return;
    void *obj = g_h2item(it); if (!obj) return;
    u32 cnt = 0; if (!rd((uintptr_t)obj + g_cnt_off, &cnt, 4)) return;
    if (cnt > 8) cnt = 8;
    for (u32 i = 0; i <= cnt; i++) {   /* v8.32 (review #17): same bound as item_abils */
        uintptr_t p = (uintptr_t)g_item_abil(obj, i); if (!p) continue;
        u32 vt = 0, code = 0; if (!rd(p, &vt, 4) || !rd(p + 0x34, &code, 4) || !code) continue;
        int ok = 1; for (int k = 0; k < 4; k++) { unsigned char ch = (code >> (8 * k)) & 0xFF; if (ch < 0x20 || ch > 0x7E) ok = 0; }
        if (!ok || kind_of(code) || g_nkind >= KMAX) continue;
        unsigned short m = vt_mask(vt); if (!m) continue;
        g_kind[g_nkind].code = code; g_kind[g_nkind].mask = m; g_nkind++;
        T("[kind] '%c%c%c%c' -> mask %04X", C4(code), m);
    }
}
static void item_abil_stats(u32 u, u32 it, u32 ab, int *st) {
    memset(st, 0, ST_N * sizeof(int));
    if (!g_stats_ok) return;
    u32 h = it ? O2(N_BlzGetItemAbility, it, ab) : 0;
    /* v8.22: BlzGetItemAbility returns null for an item that is not carried (our stashed items lie hidden on the ground)
       -> read the same rawcode's object-data fields from the unit's instance (hidden copy we added / native item / map) */
    if (!h && u && g_orig[N_BlzGetUnitAbility]) h = O2(N_BlzGetUnitAbility, u, ab);
    if (!h) return;
    for (int k = 0; k < ST_N; k++) {
        if (st_real(k)) {
            if (!g_rfield_ok) continue;
            float f = f_of(O3(N_BlzGetAbilityRealLevelField, h, ST_FIELD[k], 0));
            if (f != f || f > 1000.0f || f < -1000.0f) continue; /* NaN / garbage */
            st[k] = (int)(f * 1000.0f + (f >= 0 ? 0.5f : -0.5f));
        } else {
            st[k] = (int)O3(N_BlzGetAbilityIntegerLevelField, h, ST_FIELD[k], 0);
        }
    }
    { int m = kind_of(ab); for (int k = 0; k < ST_N; k++) if (!(m & (1 << k))) st[k] = 0; }   /* v8.22: only the stat kinds of the ability's class */
}
static int unit_alive(u32 u) { return u && O1(N_GetUnitTypeId, u) != 0; }
static u32 native_item_with(u32 u, u32 ab) {
    ventry *e = vfind(u);
    for (int s = 0; s < 6 + EXT; s++) {
        /* v8.23: items in engine-backed extra slots also carry their own CAbility copy */
        u32 it = s < 6 ? O2(N_UnitItemInSlot, u, s) : ((e && ((e->native_slots >> (s - 6)) & 1)) ? e->item[s - 6] : 0);
        if (!it) continue;
        u32 ab2[8]; int n = item_abils(it, ab2, 8);
        for (int i = 0; i < n; i++) if (!kind_of(ab2[i])) { learn_kinds(it); break; }
        for (int i = 0; i < n; i++) if (ab2[i] == ab) return it;
    }
    return 0;
}
static int native_carries(u32 u, u32 ab) { return native_item_with(u, ab) != 0; }
static int *as_tot(u32 u, int mk) {
    for (int i = 0; i < MAXA; i++) if (g_as_u[i].unit == u) return &g_as_u[i].tot;
    if (mk) for (int i = 0; i < MAXA; i++) if (!g_as_u[i].unit) { g_as_u[i].unit = u; g_as_u[i].tot = 0; return &g_as_u[i].tot; }
    return NULL;
}
static void as_free(u32 u) { for (int i = 0; i < MAXA; i++) if (g_as_u[i].unit == u) g_as_u[i].unit = 0; }
static void real_arg_call3(int n, u32 u, float v) { O2(n, u, (u32)(uintptr_t)&v); }
/* move the directly-applied value of stat k from oldv to newv */
static void apply_stat(u32 u, int k, int oldv, int newv, int is_hero) {
    float f; int d = newv - oldv;
    if (!d || !g_stats_ok) return;
    switch (k) {
    case ST_DMG: O3(N_BlzSetUnitBaseDamage, u, (u32)((int)O2(N_BlzGetUnitBaseDamage, u, 0) + d), 0); break;
    case ST_ARM: {   /* v8.22: Set(x) then Get() = x + green -> change the TOTAL by exactly d, never fold item (green) armor into base */
        float x = f_of(O1(N_BlzGetUnitArmor, u)); real_arg_call3(N_BlzSetUnitArmor, u, x);
        float g = f_of(O1(N_BlzGetUnitArmor, u)) - x;
        if (g != g || g > 100000.0f || g < -100000.0f) g = 0.0f;
        f = x - g + (float)d; real_arg_call3(N_BlzSetUnitArmor, u, f); break; }
    case ST_HP:  O2(N_BlzSetUnitMaxHP, u, (u32)((int)O1(N_BlzGetUnitMaxHP, u) + d)); break;
    case ST_MP:  O2(N_BlzSetUnitMaxMana, u, (u32)((int)O1(N_BlzGetUnitMaxMana, u) + d)); break;
    case ST_STR: if (is_hero) O3(N_SetHeroStr, u, (u32)((int)O2(N_GetHeroStr, u, 0) + d), 0); break;
    case ST_AGI: if (is_hero) O3(N_SetHeroAgi, u, (u32)((int)O2(N_GetHeroAgi, u, 0) + d), 0); break;
    case ST_INT: if (is_hero) O3(N_SetHeroInt, u, (u32)((int)O2(N_GetHeroInt, u, 0) + d), 0); break;
    case ST_HPR:
        if (g_ufield_ok) { f = f_of(O2(N_BlzGetUnitRealField, u, UF_HPR)) + (float)d; O3(N_BlzSetUnitRealField, u, UF_HPR, (u32)(uintptr_t)&f); }
        break;
    case ST_AS:
        /* attack cooldown: cd_new = cd * (1 + old) / (1 + new)  (exactly reversible) */
        if (g_as_ok) {   /* v8.22: WC3 adds IAS bonuses -> one aggregate factor per unit (1+sum), not a product per rawcode */
            int *tot = as_tot(u, 1); if (!tot) break;
            int ot = *tot, nt = ot + d;
            float a = 1.0f + (float)ot / 1000.0f, b = 1.0f + (float)nt / 1000.0f;
            f = f_of(O2(N_BlzGetUnitAttackCooldown, u, 0));
            if (f > 0.0f && a > 0.05f && b > 0.05f) { f = f * a / b; O3(N_BlzSetUnitAttackCooldown, u, (u32)(uintptr_t)&f, 0); }
            *tot = nt; if (!nt) as_free(u);
        }
        break;
    default: break;
    }
}
static int vindex(ventry *e) { return (int)(e - g_v); }
static void set_applied(aref *r, const int *want, int hero) {
    for (int k = 0; k < ST_N; k++) {
        int w = st_applies(k) ? want[k] : 0;
        if (k == ST_MPR) {   /* v8.22: AIrm 'Imrp' = fraction of normal regen -> absolute umpr amount, reverted exactly */
            if (w != r->ap[k] || (w == 0 && r->mpr_abs != 0.0f)) {
                float cur = f_of(O2(N_BlzGetUnitRealField, r->unit, UF_MPR)), ours = 0.0f;
                for (int q = 0; q < MAXA; q++) if (g_a[q].unit == r->unit) ours += g_a[q].mpr_abs;
                float base = cur - ours;
                float na = (float)w / 1000.0f * (base > 0.0f ? base : 0.0f), nv = base + na;
                O3(N_BlzSetUnitRealField, r->unit, UF_MPR, (u32)(uintptr_t)&nv);
                T("  abil %c%c%c%c direct-stat manaregen %+.3f/s (frac %+d/1000, base %.3f)", (r->abil >> 24) & 0xFF, (r->abil >> 16) & 0xFF,
                  (r->abil >> 8) & 0xFF, r->abil & 0xFF, na, w, base);
                r->mpr_abs = na; r->ap[k] = w;
            }
            continue;
        }
        if (w != r->ap[k]) {
            apply_stat(r->unit, k, r->ap[k], w, hero);
            T("  abil %c%c%c%c direct-stat %s %+d -> %+d (u=%08X refs=%d added=%d fail=%d orphan=%d)", (r->abil >> 24) & 0xFF, (r->abil >> 16) & 0xFF,
              (r->abil >> 8) & 0xFF, r->abil & 0xFF, ST_NAME[k], r->ap[k], w, r->unit, r->refs, r->added, r->fail, r->orphan);
            r->ap[k] = w;
        }
    }
}
static void revert_applied(aref *r) {
    int zero[ST_N]; memset(zero, 0, sizeof zero);
    if (!unit_alive(r->unit)) { memset(r->ap, 0, sizeof r->ap); r->mpr_abs = 0.0f; as_free(r->unit); return; }
    int hero = g_stats_ok ? (B2(N_IsUnitType, r->unit, 0) != 0) : 0; /* UNIT_TYPE_HERO = ConvertUnitType(0) */
    set_applied(r, zero, hero);
}
static void revert_all_stats(void) { for (int i = 0; i < MAXA; i++) if (g_a[i].unit) revert_applied(&g_a[i]); }

static int add_hidden(u32 u, aref *r, const char *why) {
    u32 ok = B2(N_UnitAddAbility, u, r->abil);
    if (!ok || !O2(N_GetUnitAbilityLevel, u, r->abil)) {
        r->fail = 1; r->added = 0;
        L("[abil] %c%c%c%c ADD FAILED on u=%08X (%s) -> its standard stats are applied directly", C4(r->abil), u, why);
        return 0;
    }
    O3(N_BlzUnitHideAbility, u, r->abil, 1);
    if (g_perm_ok) O3(N_UnitMakeAbilityPermanent, u, 1, r->abil);   /* survives morph / transform */
    r->added = 1; r->fail = 0;
    T("  abil %c%c%c%c ADD u=%08X refs=%d (%s)", C4(r->abil), u, r->refs, why);
    return 1;
}
static void remove_ours(u32 u, aref *r) {
    if (g_perm_ok) O3(N_UnitMakeAbilityPermanent, u, 0, r->abil);
    O2(N_UnitRemoveAbility, u, r->abil);
    T("  abil %c%c%c%c REMOVE u=%08X", C4(r->abil), u);
}

/* Bring the abilities of unit u in line with its virtual slots.
   - refs > 0 and ability missing on the unit -> add it (hidden, permanent). Lost later (morph) -> re-added.
   - duplicate copies the engine does not produce (ability already present from another copy) and copies whose
     add FAILED -> standard item stat fields applied directly (dmg/armor/hp/mp/str/agi/int/hp-regen/attack-speed). */
static void sync_unit_abils(u32 u) {
    if (!u) return;
    ventry *e = vfind(u);
    int alive = unit_alive(u);
    int hero = (g_stats_ok && alive) ? (B2(N_IsUnitType, u, 0) != 0) : 0;
    for (int i = 0; i < MAXA; i++) {
        aref *r = &g_a[i];
        if (r->unit != u) continue;
        int want[ST_N]; memset(want, 0, sizeof want);
        /* v7.3 OFF: o ao van con do (refs > 0) nhung khong duoc cong gi.
           - go phan chi so truc tiep (ban sao trung / add that bai) ve 0
           - ability an do ta them: go, TRU KHI mot item o that 0..5 cung mang rawcode do (go se lam mat
             ability cua item that) -> giu lai; ability con lai la cua item that nen KHONG bu am.
           - ban ghi KHONG bi xoa: refs / added / fail giu nguyen de khi bat lai tinh lai dung. */
        if (!g_ext_stats_on && r->refs > 0 && e) {
            if (alive) {
                u32 nit = r->added ? native_item_with(u, r->abil) : 0;
                if (r->added && nit && O2(N_GetUnitAbilityLevel, u, r->abil)) {
                    /* giong nhanh orphan (refs <= 0): giu ability, bu am dung 1 ban sao cua item o that */
                    int st[ST_N]; item_abil_stats(u, nit, r->abil, st);
                    for (int k = 0; k < ST_N; k++) want[k] = -st[k];
                    if (!r->orphan) { r->orphan = 1; L("[extstats] %c%c%c%c u=%08X: OFF, a native item carries it too -> keep hidden copy, compensate one copy", C4(r->abil), u); }
                } else if (r->added && O2(N_GetUnitAbilityLevel, u, r->abil)) {
                    {
                        remove_ours(u, r);
                        r->added = 0; r->orphan = 0;
                    }
                }
                set_applied(r, want, hero);
            } else {
                memset(r->ap, 0, sizeof r->ap);
            }
            continue;
        }
        if (r->refs <= 0 || !e) {
            u32 nit = (r->added && alive) ? native_item_with(u, r->abil) : 0;
            if (nit && O2(N_GetUnitAbilityLevel, u, r->abil)) {
                if (!r->orphan) { r->orphan = 1; L("[abil] %c%c%c%c orphan on u=%08X: a native item carries it too -> keep hidden copy, compensate one copy", C4(r->abil), u); }
                if (r->refs < 0) r->refs = 0;
                int st[ST_N]; item_abil_stats(u, nit, r->abil, st);
                for (int k = 0; k < ST_N; k++) want[k] = -st[k];
                set_applied(r, want, hero);
                continue;
            }
            revert_applied(r);
            if (r->added && alive && O2(N_GetUnitAbilityLevel, u, r->abil)) remove_ours(u, r);
            memset(r, 0, sizeof *r);
            continue;
        }
        if (r->orphan) { r->orphan = 0; }
        if (alive && !r->fail) {
            int lvl = (int)O2(N_GetUnitAbilityLevel, u, r->abil);
            if (!r->added && lvl == 0) add_hidden(u, r, "new");
            else if (r->added && lvl == 0) { L("[heal] %c%c%c%c lost on u=%08X (morph/trigger) -> re-added", C4(r->abil), u); r->added = 0; add_hidden(u, r, "heal"); }
        }
        if (g_stats_ok && e) {
            int copies = 0, total[ST_N], first[ST_N]; memset(total, 0, sizeof total); memset(first, 0, sizeof first);
            int vi = vindex(e);
            for (int s = 0; s < EXT; s++) {
                if (!vslot_valid(e, s)) continue;
                for (int q = 0; q < g_slot_nab[vi][s]; q++) if (g_slot_ab[vi][s][q] == r->abil) {
                    int st[ST_N]; item_abil_stats(u, e->item[s], r->abil, st);
                    for (int k = 0; k < ST_N; k++) { total[k] += st[k]; if (!copies) first[k] = st[k]; }
                    copies++;
                }
            }
            int covered;
            if (r->added) covered = 1;                             /* our add gives exactly one copy's bonus */
            else if (r->fail) covered = 0;                         /* could not add: every copy applied directly */
            else if (native_carries(u, r->abil)) covered = 0;     /* engine bonus comes from the native copy */
            else covered = copies;                                 /* present from elsewhere (hero skill / map trigger): don't guess */
            for (int k = 0; k < ST_N; k++) want[k] = copies > covered ? total[k] - covered * first[k] : 0;
        }
        set_applied(r, want, hero);
    }
}
static void apply_item(u32 u, u32 it, int add) {
    u32 ab[8]; int n = item_abils(it, ab, 8);
    for (int i = 0; i < n; i++) {
        aref *r = afind(u, ab[i], add); if (!r) continue;
        if (add) r->refs++; else r->refs--;
        T("  abil %c%c%c%c %s u=%08X refs=%d added=%d lvl=%d", C4(ab[i]), add ? "+" : "-", u, r->refs, r->added, (int)O2(N_GetUnitAbilityLevel, u, ab[i]));
    }
}
static void drop_unit_abils(u32 u) { for (int i = 0; i < MAXA; i++) if (g_a[i].unit == u) { revert_applied(&g_a[i]); memset(&g_a[i], 0, sizeof g_a[i]); } }

/* v6: periodic self-heal, driven by a SYNCED JASS timer (UnitItemInSlot(null, -18019)) so every client does the same */
static void heal_all(void) {
    for (int i = 0; i < MAXU; i++) if (g_v[i].unit) sync_unit_abils(g_v[i].unit);
    for (int i = 0; i < MAXA; i++) if (g_a[i].unit && !vfind(g_a[i].unit)) sync_unit_abils(g_a[i].unit);
}

/* v6: per-item diagnostics -> wc3_inv18.log */
static int g_ilog;
static void log_item(const char *what, u32 u, u32 it, int slot) {
    if (!it || g_ilog >= 1500) return;
    g_ilog++;
    char buf[1400]; int p = 0;
    u32 ab[8]; int n = item_abils(it, ab, 8);
    u32 tid = O1(N_GetItemTypeId, it);
    p += snprintf(buf + p, sizeof buf - p, "[item] %s slot %d (o %d) item='%c%c%c%c' h=%08X u=%08X abil_count=%d%s", what, slot, slot + 1, C4(tid), it, u, n,
                  g_cnt_off ? "" : " (CItem offsets unresolved -> no stat transfer!)");
    for (int q = 0; q < n && p < (int)sizeof buf - 160; q++) {
        aref *r = afind(u, ab[q], 0);
        int st[ST_N]; item_abil_stats(u, it, ab[q], st);
        p += snprintf(buf + p, sizeof buf - p, " [abil%d='%c%c%c%c' add=%d fail=%d orphan=%d refs=%d herolvl=%d", q, C4(ab[q]),
                      r ? r->added : 0, r ? r->fail : 0, r ? r->orphan : 0, r ? r->refs : 0, (int)O2(N_GetUnitAbilityLevel, u, ab[q]));
        for (int k = 0; k < ST_N; k++) if (st[k]) {
            if (st_real(k)) p += snprintf(buf + p, sizeof buf - p, " %s%+.3f", ST_NAME[k], st[k] / 1000.0);
            else p += snprintf(buf + p, sizeof buf - p, " %s%+d", ST_NAME[k], st[k]);
        }
        if (r) for (int k = 0; k < ST_N; k++) if (r->ap[k]) {
            if (st_real(k)) p += snprintf(buf + p, sizeof buf - p, " direct:%s%+.3f", ST_NAME[k], r->ap[k] / 1000.0);
            else p += snprintf(buf + p, sizeof buf - p, " direct:%s%+d", ST_NAME[k], r->ap[k]);
        }
        p += snprintf(buf + p, sizeof buf - p, "]");
    }
    L("%s", buf);
}


/* ------------------------------------------------------------------ v8.22: map item triggers vs. extra slots
   Moving a carried item into an extra slot uses the engine's UnitRemoveItem, which fires EVENT_PLAYER_UNIT_DROP_ITEM
   synchronously: many RPG maps (e.g. Darky LE: Champion Swords, I0GO, I07F...) then UnitRemoveAbility the item's
   trigger-granted abilities and/or ModifyHeroStat away trigger-granted attributes. While that drop runs, removals of
   abilities on that hero are SUPPRESSED and recorded (h_UnitRemoveAbility) and the hero's base STR/AGI/INT/base damage
   change is measured and undone, so the item keeps its trigger effects in the extra slot. When the item leaves the extra
   slot (back to a main slot -> the map's pickup trigger re-applies them / to the ground / destroyed) or F7 "kho phu cong
   chi so" is OFF, the recorded drop effects are replayed exactly; F7 ON restores them. Cleared at match end. */
static int g_cap_moves, g_cap_abils, g_cap_refused;
static int cap_hero(u32 u) { return g_stats_ok && unit_alive(u) && B2(N_IsUnitType, u, 0) != 0; }
static void cap_read(u32 u, int *o) {
    o[0] = (int)O2(N_GetHeroStr, u, 0); o[1] = (int)O2(N_GetHeroAgi, u, 0); o[2] = (int)O2(N_GetHeroInt, u, 0);
    o[3] = 0;   /* v8.22: base damage follows the primary attribute (item AIx bonuses) -> not captured */
}
static void cap_add(u32 u, const int *d, int sign) {
    if (d[0]) O3(N_SetHeroStr, u, (u32)((int)O2(N_GetHeroStr, u, 0) + sign * d[0]), 1);
    if (d[1]) O3(N_SetHeroAgi, u, (u32)((int)O2(N_GetHeroAgi, u, 0) + sign * d[1]), 1);
    if (d[2]) O3(N_SetHeroInt, u, (u32)((int)O2(N_GetHeroInt, u, 0) + sign * d[2]), 1);
    if (d[3]) O3(N_BlzSetUnitBaseDamage, u, (u32)((int)O2(N_BlzGetUnitBaseDamage, u, 0) + sign * d[3]), 0);
}
/* on = 1: trigger effects present (as while carried); on = 0: replay the map's drop (remove abilities, apply stat change) */
static void cap_set_active(u32 u, capent *c, int on) {
    if (!c->used || c->active == on || !unit_alive(u)) { if (c->used) c->active = (unsigned char)on; return; }
    for (int i = 0; i < c->n; i++) {
        int lv = (int)O2(N_GetUnitAbilityLevel, u, c->ab[i]);
        if (!on && lv > 0) O2(N_UnitRemoveAbility, u, c->ab[i]);
        else if (on && lv == 0) {
            B2(N_UnitAddAbility, u, c->ab[i]);
            if (c->lvl[i] > 1 && g_orig[N_SetUnitAbilityLevel]) O3(N_SetUnitAbilityLevel, u, c->ab[i], c->lvl[i]);
        }
    }
    if (cap_hero(u)) cap_add(u, c->dst, on ? -1 : 1);
    c->active = (unsigned char)on;
    T("[cap] u=%08X %s %d trigger abilit%s, stat d=%d/%d/%d/%d", u, on ? "restore" : "replay-drop", c->n, c->n == 1 ? "y" : "ies", c->dst[0], c->dst[1], c->dst[2], c->dst[3]);
}
static void cap_release(u32 u, int vi, int s) {
    capent *c = &g_cap[vi][s];
    if (c->used && c->active) cap_set_active(u, c, 0);
    memset(c, 0, sizeof *c);
}
static void cap_toggle_all(int on) {
    for (int i = 0; i < MAXU; i++) if (g_v[i].unit) for (int s = 0; s < EXT; s++) if (g_cap[i][s].used) cap_set_active(g_v[i].unit, &g_cap[i][s], on);
}
static u32 CD h_UnitRemoveAbility(u32 u, u32 a);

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
    log_item("IN ", u, it, s + 6);
}
static u32 unstash(u32 u, ventry *e, int s, int place) {
    u32 it = e->item[s];
    int native = (e->native_slots >> s) & 1;
    capent *c = &g_cap[vindex(e)][s];
    int before[4], after[4];
    int measure = native && c->active && cap_hero(u);
    if (measure) cap_read(u, before);
    if (native && !extra_take(e, s)) return 0;
    if (measure && cap_hero(u)) {
        cap_read(u, after);
        for (int k = 0; k < 4; k++) {
            int change = after[k] - before[k], replay = c->dst[k];
            if ((replay < 0 && change < 0) || (replay > 0 && change > 0))
                c->dst[k] -= abs(change) < abs(replay) ? change : replay;
        }
    }
    e->item[s] = 0; e->itype[s] = 0;
    if (!it) { memset(&g_cap[vindex(e)][s], 0, sizeof g_cap[0][0]); return 0; }
    cap_release(u, vindex(e), s);   /* v8.22: replay the map's drop effects first (pickup trigger re-applies them if it goes back to a main slot) */
    if (!native) apply_item(u, it, 0);
    g_slot_nab[vindex(e)][s] = 0;
    sync_unit_abils(u);
    if (place && (!native || (O1(N_GetItemTypeId, it) && !B1(N_IsItemOwned, it)))) {
        item_pos(it, UX(u), UY(u)); O2(N_SetItemVisible, it, 1);
    }
    T("[unstash] u=%08X item=%08X from slot %d place=%d", u, it, s + 6, place);
    log_item("OUT", u, it, s + 6);
    return native && (!O1(N_GetItemTypeId, it) || B1(N_IsItemOwned, it)) ? 0 : it;
}
static int extra_store(u32 u, ventry *e, int s, u32 it) {
    if (e->mode == 1 && g_ext_stats_on && extra_put(e, s, it)) return 1;
    if (!O1(N_GetItemTypeId, it) || B1(N_IsItemOwned, it) || vowner(it, NULL)) return 0;
    if (e->mode == 1 && g_ext_stats_on)
        L("[inventory] u=%08X slot %d item=%08X stored virtually after native put failed", u, s + 6, it);
    stash(u, e, s, it);
    return 1;
}
static int powerup(u32 it) { return B1(N_IsItemPowerup, it) != 0; }
/* v8.22: carried item -> extra slot t, keeping the map's trigger effects (see g_cap). 0 = the map refused the drop
   (its drop trigger gave the item back, e.g. UnitAddItemSwapped) -> nothing moved. */
static void cap_missing(u32 u, capent *c, const int *before, const int *dropped, int hero) {
    int after[4] = {0};
    if (hero) cap_read(u, after);
    for (int k = 0; k < 4; k++) {
        int removed = dropped[k] - before[k], missing = after[k] - before[k];
        if ((removed < 0 && missing < 0) || (removed > 0 && missing > 0))
            c->dst[k] = abs(missing) < abs(removed) ? missing : removed;
    }
    int n = 0;
    for (int i = 0; i < c->n; i++) {
        if (O2(N_GetUnitAbilityLevel, u, c->ab[i])) continue;
        c->ab[n] = c->ab[i]; c->lvl[n++] = c->lvl[i];
    }
    c->n = n;
    c->used = n || c->dst[0] || c->dst[1] || c->dst[2] || c->dst[3];
    if (g_ext_stats_on) cap_set_active(u, c, 1);
}
static int move_to_virtual(u32 u, ventry *e, int t, u32 it) {
    learn_kinds(it);   /* still carried: its CAbility instances exist */
    capent tmp; memset(&tmp, 0, sizeof tmp);
    int hero = cap_hero(u), b[4] = {0, 0, 0, 0}, a[4] = {0, 0, 0, 0};
    if (hero) cap_read(u, b);
    capent *previous = g_cap_cur;
    u32 previous_unit = g_cap_u;
    int previous_mode = g_cap_native;
    int native = e->mode == 1;
    g_cap_cur = &tmp; g_cap_u = u; g_cap_native = native;
    O2(N_UnitRemoveItem, u, it);
    g_cap_cur = previous; g_cap_u = previous_unit; g_cap_native = previous_mode;
    if (B2(N_UnitHasItem, u, it)) {
        g_cap_refused++;
        L("[cap] item '%c%c%c%c' h=%08X: map drop trigger kept it on the hero -> not moved to the extra slot", C4(O1(N_GetItemTypeId, it)), it);
        return 0;
    }
    if (native) {
        if (hero) cap_read(u, a);
        if (!extra_store(u, e, t, it)) return 0;
        cap_missing(u, &tmp, b, a, hero);
        g_cap[vindex(e)][t] = tmp;
        return 1;
    }
    if (hero && unit_alive(u)) { cap_read(u, a); for (int k = 0; k < 4; k++) tmp.dst[k] = a[k] - b[k]; }
    stash(u, e, t, it);
    capent *c = &g_cap[vindex(e)][t]; *c = tmp;
    c->used = (unsigned char)(tmp.n || tmp.dst[0] || tmp.dst[1] || tmp.dst[2] || tmp.dst[3]);
    c->active = 0;
    if (c->used) {
        /* abilities were never removed (suppressed) -> mark them present, then undo the measured stat change */
        c->active = 1;
        if (hero) cap_add(u, c->dst, -1);
        g_cap_moves++;
        L("[cap] item '%c%c%c%c' -> slot %d: kept %d trigger abilit%s, undid drop stat change %d/%d/%d/%d", C4(e->itype[t]), t + 6, c->n, c->n == 1 ? "y" : "ies",
          c->dst[0], c->dst[1], c->dst[2], c->dst[3]);
        if (!g_ext_stats_on) cap_set_active(u, c, 0);
    }
    return 1;
}


/* ------------------------------------------------------------------ v4: mouse poller (no new hooks)
   JASS arms with UnitDropItemSlot(null, null, 7771); the next UnitInventorySize(null) returns the
   click edge + slot under the cursor (local UI hit-test), else 0:
     100+s right-click slot s (0..13)   200+s left-click slot s   300 right-click elsewhere
     400   left-click on the battlefield (v6: drop / sell the carried extended item)
     500+s Ctrl + right-click extended slot s (v6: sell to nearest shop) */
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
    if (r_edge) {
        /* v6: Ctrl + right-click on an extended slot = sell to the nearest shop */
        if (slot >= 6 && (GetAsyncKeyState(VK_CONTROL) & 0x8000)) return (u32)(500 + slot);
        return (u32)(slot >= 0 ? 100 + slot : 300);
    }
    if (slot >= 0) return (u32)(200 + slot);
    /* v6: left-click on the battlefield (above the console + extended bar, below the top bar) */
    if (wy > 0.19 && wy < 0.565) return 400;
    return 0;
}

/* ------------------------------------------------------------------ v8.5: cursor bridge for the F8 pinned recipe HUD
   Same proven channel as the v4 mouse poller (no new hooks, no game memory, no disk I/O), local player only:
     UnitDropItemSlot(null, null, 7790) ; UnitInventorySize(null) ->
         0 = (DLL absent) / game window not in foreground / client size unknown
         else 0x40000000 | L << 28 | xq << 14 | yq
              L  = left mouse button held (GetAsyncKeyState(VK_LBUTTON))
              xq = round((ui_x + 1.0) * 5000), yq = round(ui_y * 20000), both clamped 0..16383
              ui_y = 0.6 * (1 - py / H), ui_x = 0.4 + ((px - W / 2) / H) * 0.6   (WC3 1.31 UI space, 4:3 = x 0..0.8)
     UnitDropItemSlot(null, null, 7791) ; UnitInventorySize(null) -> 0x40000000 | round(W / H * 10000)
         (visible UI x range = 0.4 -/+ 0.3 * W / H)
     UnitDropItemSlot(null, null, 7792) ; UnitInventorySize(null) -> 8500  (bridge version ping, no window checks)
   Does NOT touch g_prev_lbtn / g_prev_rbtn, so the v4 click poller (7771) keeps its own edges. */
#define BR_CURSOR 2
#define BR_ASPECT 3
#define BR_PING   4
#define BR_RCARD  5
#define BR_LCARD  6
#define BR_FLAG   0x40000000u
static int game_client(POINT *pt, int *W, int *H) {
    HWND hwnd = GetForegroundWindow(); DWORD pid = 0; RECT rc;
    if (!hwnd) return 0;
    GetWindowThreadProcessId(hwnd, &pid);
    if (pid != GetCurrentProcessId()) return 0;
    if (!GetClientRect(hwnd, &rc)) return 0;
    *W = rc.right - rc.left; *H = rc.bottom - rc.top;
    if (*W <= 0 || *H <= 0) return 0;
    if (pt && (!GetCursorPos(pt) || !ScreenToClient(hwnd, pt))) return 0;
    return 1;
}
static u32 clamp_q(double v) { long q = (long)(v + 0.5); if (v < 0) q = 0; if (q < 0) q = 0; if (q > 16383) q = 16383; return (u32)q; }
/* ------------------------------------------------------------------ v8.10: right-click on the 4x3 command card (Auto-Cast toggle)
   WC3 1.31.1 command buttons are SIMPLEBUTTONs that swallow EVENT_PLAYER_MOUSE_DOWN, so JASS never sees the right-click.
   Same proven channel (no new hooks, no game memory, no disk I/O), polled by JASS every 0.03 s, local player only:
     UnitDropItemSlot(null, null, 7793) ; UnitInventorySize(null) ->
         0          = DLL absent (unhooked native)
         1          = DLL present, no right-click edge on a command button (or game window not in foreground)
         100 + slot = right mouse button was pressed since the previous 7793 poll, cursor over command button slot (0..11)
                      slot = row * 4 + col, row 0 = top row, col 0 = left column (same numbering as ORIGIN_FRAME_COMMAND_BUTTON
                      and BlzGetAbilityPosY * 4 + BlzGetAbilityPosX; CmdMove Buttonpos 0,0 = top-left)
   The click itself is NOT swallowed (we only read GetAsyncKeyState), so WC3 keeps its normal right-click behaviour.
   Own edge state g_prev_rcard: does not touch g_prev_rbtn / g_prev_lbtn of the 7771 poller.
   Command card geometry measured on the user's 1920x1080 (16:9) screenshot of WC3 1.31.1: the classic console stays centered
   in the 4:3 box. Buttons outer borders: x px 1350..1657, y px 840..1068 -> UI (4:3-centered coordinates, which equal
   ui_x = 0.4 + ((px - W/2)/H)*0.6 on every aspect) x 0.6169..0.7875, y 0.0067..0.1333. Hit area includes half of the gaps. */
static int g_prev_rcard = 0;
#define CC_X0    0.6169
#define CC_X1    0.7875
#define CC_YB    0.0067
#define CC_YT    0.1333
static int command_slot_at(double ux, double uy) {
    int col, row;
    if (ux < CC_X0 || ux > CC_X1 || uy < CC_YB || uy > CC_YT) return -1;
    col = (int)((ux - CC_X0) / ((CC_X1 - CC_X0) / 4.0));
    row = (int)((CC_YT - uy) / ((CC_YT - CC_YB) / 3.0));
    if (col < 0) col = 0;
    if (col > 3) col = 3;
    if (row < 0) row = 0;
    if (row > 2) row = 2;
    return row * 4 + col;
}
static u32 rcard_poll(void) {
    POINT pt; int W = 0, H = 0; int rnow, edge, slot;
    double ux, uy;
    if (!game_client(&pt, &W, &H)) { g_prev_rcard = 0; return 1; }
    rnow = (GetAsyncKeyState(VK_RBUTTON) & 0x8000) ? 1 : 0;
    edge = rnow && !g_prev_rcard;
    g_prev_rcard = rnow;
    if (!edge) return 1;
    ux = 0.4 + (((double)pt.x - (double)W * 0.5) / (double)H) * 0.6;
    uy = 0.6 * (1.0 - (double)pt.y / (double)H);
    slot = command_slot_at(ux, uy);
    if (slot < 0) return 1;
    return (u32)(100 + slot);
}
/* ------------------------------------------------------------------ v8.12: LEFT-click on the 4x3 command card (Auto-Cast slot learning)
   Custom RPG skills often have Buttonpos (0,0) / clashing positions, so WC3 shifts them to another free slot and
   BlzGetAbilityPosX/Y is not the visual slot. JASS polls every 0.03 s (local player only):
     UnitDropItemSlot(null, null, 7794) ; UnitInventorySize(null) ->
         0          = DLL absent (old DLL: 7794 not armed -> unhooked answer)
         1          = DLL present, no new left-click on a command button
         100 + slot = left mouse button was pressed since the previous 7794 poll, cursor over command button slot (0..11)
   JASS syncs it (BlzSendSyncData "L<slot>") and binds that exact slot to the skill the player casts right after.
   Same grid as 7793, own edge state g_prev_lcard (does not touch g_prev_lbtn of the 7771 poller), click is NOT swallowed. */
static int g_prev_lcard = 0;
static u32 lcard_poll(void) {
    POINT pt; int W = 0, H = 0; int lnow, edge, slot;
    double ux, uy;
    if (!game_client(&pt, &W, &H)) { g_prev_lcard = 0; return 1; }
    lnow = (GetAsyncKeyState(VK_LBUTTON) & 0x8000) ? 1 : 0;
    edge = lnow && !g_prev_lcard;
    g_prev_lcard = lnow;
    if (!edge) return 1;
    ux = 0.4 + (((double)pt.x - (double)W * 0.5) / (double)H) * 0.6;
    uy = 0.6 * (1.0 - (double)pt.y / (double)H);
    slot = command_slot_at(ux, uy);
    if (slot < 0) return 1;
    return (u32)(100 + slot);
}

/* g_hkcs etc. are declared in the v8.13 section below */

/* ================================================================== v8.14: NATIVE engine features (Project_ts style)
   ZERO .text writes, ZERO inline / JMP hooks. Everything below runs ONLY on the main game thread, from inside our existing
   data-only JASS bridge (UnitDropItemSlot(null, null, 7801), called by a local JASS timer every 0.03 s).
   Engine functions / struct offsets are resolved ONCE at activation by unique byte patterns (AOB, each must match exactly
   1 time in the decrypted .text) + MSVC RTTI (vtables of CSimpleFontString / CStatBar / CPreselectUI / CCommandButton).
   A sub-feature whose patterns do not resolve uniquely is disabled alone (JASS fallback takes over).
   All engine calls run under a vectored-exception guard: an access violation inside a guarded call aborts the tick,
   restores the SEH chain and permanently disables only the feature that faulted (logged with code + EIP RVA).
   Verified on 1.31.1.12164 (TimeDateStamp 5CF8737A) AND 1.31.1.12173: every pattern below matches exactly once in both.
     1) HP numbers : walk the engine's active CPreselectUI list (every visible unit health bar, no 35-unit limit),
                     CPreselectUI+0x0C = HP CStatBar, +0x08 = CUnit (back-checked: CUnit+0x158 == CPreselectUI),
                     current life = CWidget vfunc 0x12C; one CSimpleFontString per bar, child of the bar itself
                     (follows the bar natively, hidden with it). CURRENT HP ONLY (2050 / 45.2K / 1.2M).
     2) Cooldown   : GameUI+0x410 (12164) CCommandBar -> +0x14C grid [row*16+4][col] -> CCommandButton
                     +0x190 CCommandButtonData -> +0x2D74 CAbility -> vfunc 0x2E0(&f, [data+8]) = remaining cooldown
                     (exactly what the button draws: works before the skill was ever cast). Text child of the button.
     3) Click      : CSimpleButton::Click (vtable slot 0x70, what BlzFrameClick calls) on the command / inventory button.
   JASS codes: 7801 tick + status (UnitInventorySize(null) -> 1000 + mask, bit0 HP, bit1 CD, bit2 click),
               78020 / 78021 native HP off / on, 78030 / 78031 native cooldown off / on, 78040 forget (new match). */
static PVOID g_veh; static LONG CALLBACK nat_veh(EXCEPTION_POINTERS *ep);
typedef void *(CD *ngameui_t)(int, int);
typedef void *(__attribute__((stdcall)) *nalloc_t)(u32, const char *, int, int);
typedef void *(__attribute__((thiscall)) *nfsctor_t)(void *, void *, int, int);
typedef unsigned char (__attribute__((thiscall)) *nsetfont_t)(void *, const char *, float, int);
typedef const char *(CD *nmasterfont_t)(const char *, int);
typedef void (__attribute__((thiscall)) *nsetcolor_t)(void *, const u32 *);
typedef void (__attribute__((thiscall)) *nsetpoint_t)(void *, int, void *, int, float, float, int);
typedef void (__attribute__((thiscall)) *nsettext_t)(void *, const char *);
typedef void (__attribute__((thiscall)) *nsetshadow_t)(void *, const u32 *, const float *);
typedef void (__attribute__((thiscall)) *nclick_t)(void *, int);
typedef unsigned char (__attribute__((thiscall)) *nalive_t)(void *);
typedef float *(__attribute__((thiscall)) *nvfcd_t)(void *, float *, u32);
typedef float *(__attribute__((thiscall)) *nvflife_t)(void *, float *);
typedef void *(__attribute__((thiscall)) *ninvbtn_t)(void *, int);

/* AOBDEF lines are parsed by checks/verify_offsets_v814.py (keep one per line, pattern in upper-case hex, ?? = wildcard) */
enum { A_GAMEUI, A_CMDGRID, A_INVBTN, A_CDCHAIN, A_LIFE, A_UNITPS, A_PSREL, A_FSALLOC, A_SETFONT, A_MFONT, A_SETCOLOR,
       A_SETPOINT, A_SETTEXT, A_SHADOW, A_CLICK, A_RLIST, A_RPARENT, A_FRCTOR, A_PAWNG, A_INV_PUT, A_INV_GET, A_INV_SIZE, A_INV_REMOVE,
       A_INV_DATA, A_UNIT_HAS_INV, A_JASS_SLOT, A_JASS_DROP, A_JASS_ADD_ABILITY, A_N };
typedef struct { const char *name; const char *pat; } aobdef;
#define AOBDEF(n, p) { n, p }
static const aobdef AOB[A_N] = {
  AOBDEF("GameUI_Get",     "55 8B EC 8B 15 ?? ?? ?? ?? 83 EC 08 A1 ?? ?? ?? ?? 8D 8A ?? ?? ?? ?? 33 C8 75 28 38 4D 08 74 23 51 51 68 ?? ?? ?? ?? 68 ?? ?? 00 00 E8"),
  AOBDEF("CmdGrid",        "8B 80 ?? ?? ?? ?? 8B CA C1 E9 02 03 C9 83 E2 03 8B 80 ?? ?? ?? ?? 8B 44 C8 04 8B 0C 90"),
  AOBDEF("InvButton",      "8B 80 ?? ?? ?? ?? FF 75 0C 8B 88 ?? ?? ?? ?? E8 ?? ?? ?? ?? 8B C8"),
  AOBDEF("CdChain",        "8B 8F ?? ?? ?? ?? E8 ?? ?? ?? ?? 50 8D 4D F0 E8 ?? ?? ?? ?? 8B 4D F0 C7 45 FC 00 00 00 00 85 C9 0F 84 ?? ?? ?? ?? E8 ?? ?? ?? ?? 84 C0 75 12 8B 8F ?? ?? ?? ?? 6A 00 E8 ?? ?? ?? ?? E9 ?? ?? ?? ?? 8B 87 ?? ?? ?? ?? 8B 4D F0 FF 70 08 8B 11 8D 45 EC 50 FF 92 ?? ?? ?? ??"),
  AOBDEF("WidgetLife",     "FF 75 08 E8 ?? ?? ?? ?? 8B C8 83 C4 04 85 C9 75 09 A1 ?? ?? ?? ?? 8B E5 5D C3 8B 01 8D 55 FC 52 FF 90 ?? ?? ?? ?? 8B 00 8B E5 5D C3"),
  AOBDEF("UnitPreselect",  "80 7D 08 00 56 8B F1 8B 86 ?? ?? ?? ?? 74 26 85 C0 75 0F E8 ?? ?? ?? ?? 89 86"),
  AOBDEF("PreselRelease",  "55 8B EC 53 56 8B 75 08 57 8B 7E 08 85 FF 74 12 8B CF E8 ?? ?? ?? ?? 84 C0 74 07 8B CF E8 ?? ?? ?? ?? 8B 4E 0C 85 C9 74 15 80 B9 9D 00 00 00 00 74 0C 8B 01 C6 81 9C 00 00 00 00 FF 50 68 8B 4E 10"),
  AOBDEF("FsAllocSite",    "6A 00 6A 00 68 ?? ?? ?? ?? 68 D0 00 00 00 E8 ?? ?? ?? ?? 6A 00 6A 02 57 8B C8 E8"),
  AOBDEF("FsSetFont",      "55 8B EC F3 0F 10 45 0C 53 56 8B F1 B3 01 8B 86 AC 00 00 00 F3 0F 11 86 9C 00 00 00"),
  AOBDEF("MasterFontFn",   "55 8B EC 8B 0D ?? ?? ?? ?? 56 33 F6 57 8B 7D 08 85 C9 74 25 57 68 ?? ?? ?? ?? E8"),
  AOBDEF("FsSetColor",     "55 8B EC 8B 55 08 0F B6 42 03 88 41 74 0F B6 42 02 88 41 77"),
  AOBDEF("RegionSetPoint", "55 8B EC 56 57 8B 7D 0C 8B F1 85 FF 74 77 3B FE 74 73 8B 45 08 53 8B 5C 86 08"),
  AOBDEF("FsSetText",      "55 8B EC 56 8B F1 8B 86 A8 00 00 00 85 C0 74 03 C6 00 00 53 8B 5D 08 C7 86 B0 00 00 00 00 00 00 00"),
  AOBDEF("FsSetShadow",    "55 8B EC 81 89 CC 00 00 00 00 01 00 00 8B 45 08 8B 55 0C 8B 00 89 81 B8 00 00 00"),
  AOBDEF("ButtonClick",    "55 8B EC 6A FF 68 ?? ?? ?? ?? 64 A1 00 00 00 00 50 83 EC 14 A1 ?? ?? ?? ?? 33 C5 50 8D 45 F4 64 A3 00 00 00 00 8B 91 ?? ?? ?? ?? 85 D2 74 32 C7 45 E4 00 00 00 00 C7 45 E0"),
  AOBDEF("RegionList",     "8B 8F D4 00 00 00 56 F6 C1 01 75 08 85 C9 74 04 33 F6 EB 05 BE 01 00 00 00"),
  AOBDEF("RegionParent",   "56 8B F1 57 8B 7D 08 8B 8E 80 00 00 00 3B CF 74 71"),
  AOBDEF("FrameCtor",      "55 8B EC 6A FF 68 ?? ?? ?? ?? 64 A1 00 00 00 00 50 51 53 56 57 A1 ?? ?? ?? ?? 33 C5 50 8D 45 F4 64 A3 00 00 00 00 8B F1 89 75 F0 E8 ?? ?? ?? ?? C7 06 ?? ?? ?? ?? 8D 86 D0 00 00 00 C7 86 A0 00 00 00 00 00 00 00 C7 86 A4 00 00 00 00 00 00 00"),
  AOBDEF("PawnGold",       "55 8B EC 83 EC 10 56 57 8B F9 8B 47 34 89 45 FC 8D 45 FC 50 8B C8 E8 ?? ?? ?? ?? 50 B9 ?? ?? ?? ?? E8 ?? ?? ?? ?? 85 C0 74 05 8B 70 20"),
  AOBDEF("InvPut", "55 8B EC 83 EC 20 53 56 57 8B 7D 08 8B D9 89 5D E4 85 FF 0F 84 ?? 02 00 00 8B 75 0C 3B 73 70 0F 83 ?? 02 00 00 FF 73 50"),
  AOBDEF("InvGet", "55 8B EC 51 56 8B F1 8D 45 FC FF 76 50 50 E8 ?? ?? ?? ?? 50 E8 ?? ?? ?? ?? 8B 4E 70 83 C4 04 3B C1 0F 42 C8 8B 45 08 3B C1 72 09 33 C0 5E 8B E5 5D C2 04 00 8D 04 40"),
  AOBDEF("InvSize", "55 8B EC 51 56 8B F1 8D 45 FC FF 76 50 50 E8 ?? ?? ?? ?? 50 E8 ?? ?? ?? ?? 8B 4E 70 83 C4 04 3B C1 0F 42 C8 8B C1 5E 8B E5 5D C3"),
  AOBDEF("InvRemove", "55 8B EC 83 EC 14 53 8B D9 56 57 8B 43 30 89 45 F0 85 C0 75 08 E8 ?? ?? ?? ?? 89 45 F0 8B C8 E8 ?? ?? ?? ?? 8B 0D ?? ?? ?? ?? 8D 93 C4 00 00 00 88 45 FE 8B 45 08 89"),
  AOBDEF("AbilityData", "55 8B EC 53 8B 5D 08 8D 4D 08 56 57 89 5D 08 E8 ?? ?? ?? ?? 8B 0D ?? ?? ?? ?? 8B F0 83 F9 FF 74 49 23 CE 8D 14 49 8B 0D ?? ?? ?? ?? 8D 3C 91 8B 57 08 F6 C2 01 75 08"),
  AOBDEF("UnitHasInv", "8B 91 68 01 00 00 8B C2 C1 E8 1E A8 01 75 04 85 D2 78 1D 8B 89 ?? ?? ?? ?? 85 C9 74 13 8B 01 6A 00 8B 80 68 02 00 00 FF D0 84 C0 74 03 B0 01 C3 32 C0 C3"),
  AOBDEF("JassItemSlot", "55 8B EC 56 FF 75 08 E8 ?? ?? ?? ?? 8B F0 83 C4 04 85 F6 74 2A 8B CE E8 ?? ?? ?? ?? 84 C0 74 1F FF 75 0C 8B CE E8 ?? ?? ?? ?? 85 C0 74 11 5E C7 45 0C 01 00 00 00 89 45 08 5D E9 ?? ?? ?? ?? 33 C0 5E 5D C3"),
  AOBDEF("JassDropItem", "04 85 F6 74 42 8B CE E8 ?? ?? ?? ?? 84 C0 74 37 FF 75 0C E8 ?? ?? ?? ?? 83 C4 04 85 C0 74 28 50 8B CE E8 ?? ?? ?? ?? 84 C0 74 1C FF 75 0C FF 75 14 FF 75 10 68 21 00 0D 00"),
  AOBDEF("JassAddAbility", "55 8B EC 56 57 FF 75 08 E8 ?? ?? ?? ?? 8B F8 83 C4 04 85 FF 74 51 8B 75 0C 8B CF 6A 00 6A 01 6A 01 6A 01 6A 00 56 E8 ?? ?? ?? ?? 85 C0 75 38 53 57 E8"),
};
#define AOB_MAXLEN 128
static unsigned char g_pb[A_N][AOB_MAXLEN], g_pmk[A_N][AOB_MAXLEN]; static int g_pl[A_N];
static uintptr_t g_aob[A_N]; static int g_aobn[A_N];
enum { R_FS, R_STATBAR, R_PRESEL, R_CMDBTN, R_GLUE, R_SPRITE, R_FRAME, R_N };
static const char *RTTI_NAME[R_N] = { ".?AVCSimpleFontString@@", ".?AVCStatBar@@", ".?AVCPreselectUI@@", ".?AVCCommandButton@@", ".?AVCSimpleGlueFrame@@", ".?AVCSpriteFrame@@", ".?AVCSimpleFrame@@" };
static uintptr_t g_vt[R_N]; static int g_vtn[R_N];

/* resolved engine entry points / offsets */
static ngameui_t n_gameui; static nalloc_t n_alloc; static nfsctor_t n_fsctor; static nsetfont_t n_setfont; static nmasterfont_t n_mfont;
static nsetcolor_t n_setcolor; static nsetpoint_t n_setpoint; static nsettext_t n_settext; static nsetshadow_t n_shadow; static nclick_t n_click;
static nalive_t n_alive; static ninvbtn_t n_invbtn;
typedef void *(__attribute__((thiscall)) *nfrctor_t)(void *, void *);
/* v8.22: CItem::GetPawnGold (12164 0x00FB8580 / 12173 0x00F779F0): int __thiscall(CItem*), no stack args; item type goldcost
   x PawnItemRate (Misc, map override) x charges/uses - the exact amount the shop pays (transaction 0x0080444C calls it) */
typedef int (__attribute__((thiscall)) *npawng_t)(void *);
static npawng_t n_pawngold;
static nfrctor_t n_frctor; static int g_cd_overlay_ok;   /* v8.16: plain CSimpleFrame overlay for the cooldown text */
static u32 o_cmdbar, o_grid, o_invui, o_invbar, o_btndata, o_abil, o_vfcd, o_vflife, o_unitps, o_rlist = 0xD4, o_rparent = 0x80;
static uintptr_t g_ps_cnt, g_ps_arr, g_mfont_str;
static int g_nat_res;                                       /* 0 = not tried, 1 = resolved (some features may be off) */
static int g_nat_hp_ok, g_nat_cd_ok, g_nat_click_ok;        /* resolution result per feature */
static volatile LONG g_nat_hp_jass = 1, g_nat_cd_jass = 1;  /* F7 toggles (JASS 78020/1, 78030/1) */
static int g_nat_hp_dead, g_nat_cd_dead, g_nat_click_dead;  /* disabled after a guarded fault */
/* [Native] INI settings (wc3_hotkeys.ini) */
static int g_ni_hp = 1, g_ni_cd = 1, g_ni_hp_above = 0, g_click_native = 1;
static float g_ni_hp_h = 0.0095f, g_ni_hp_y = 0.0f, g_ni_cd_h = 0.0155f;
static u32 g_ni_hp_col = 0xFFFFFFFFu, g_ni_cd_col = 0xFFFFFF66u;
static volatile LONG g_nat_restyle = 0, g_nat_forget = 0;
static char g_fontpath[260];
static u32 g_nat_ticks, g_nat_hp_created, g_nat_cd_created, g_nat_clicks;
static uintptr_t g_nat_ui;

static int aob_compile(int k) {
    const char *s = AOB[k].pat; int n = 0;
    while (*s) {
        while (*s == ' ') s++;
        if (!*s) break;
        if (n >= AOB_MAXLEN) return 0;
        if (s[0] == '?' && s[1] == '?') { g_pb[k][n] = 0; g_pmk[k][n] = 0; }
        else { char h[3] = { s[0], s[1], 0 }; g_pb[k][n] = (unsigned char)strtoul(h, NULL, 16); g_pmk[k][n] = 0xFF; }
        n++; s += 2;
    }
    g_pl[k] = n;
    return n > 0 && g_pmk[k][0] == 0xFF;
}
/* one pass over the decrypted .text, 1 MB chunks (ReadProcessMemory = safe on any unreadable page) */
static void aob_scan_all(void) {
    static unsigned char buf[0x100000 + AOB_MAXLEN];
    int bucket[256][A_N], nb[256]; memset(nb, 0, sizeof nb);
    for (int k = 0; k < A_N; k++) { g_aob[k] = 0; g_aobn[k] = 0; if (aob_compile(k)) { int b0 = g_pb[k][0]; bucket[b0][nb[b0]++] = k; } }
    for (uintptr_t p = g_text_lo; p < g_text_hi; p += 0x100000) {
        size_t n = g_text_hi - p; if (n > 0x100000 + AOB_MAXLEN) n = 0x100000 + AOB_MAXLEN;
        if (!rd(p, buf, n)) { /* page-wise fallback: skip unreadable chunk */ L("[native] .text chunk %08X unreadable - skipped", (unsigned)p); continue; }
        size_t lim = n > 0x100000 ? 0x100000 : n;
        for (size_t i = 0; i < lim; i++) {
            int b0 = buf[i], c = nb[b0];
            for (int j = 0; j < c; j++) {
                int k = bucket[b0][j], L_ = g_pl[k], m;
                if (i + (size_t)L_ > n) continue;
                for (m = 1; m < L_; m++) if ((buf[i + m] & g_pmk[k][m]) != g_pb[k][m]) break;
                if (m == L_) { if (!g_aobn[k]) g_aob[k] = p + i; g_aobn[k]++; }
            }
        }
    }
}
static u32 rdu(uintptr_t a) { u32 v = 0; rd(a, &v, 4); return v; }
static uintptr_t rel32(uintptr_t at) { int32_t d = 0; rd(at, &d, 4); return at + 4 + d; }
static int in_text(uintptr_t a) { return a >= g_text_lo && a < g_text_hi; }
static int in_img(uintptr_t a) { return a >= g_base && a < g_base + g_imgsz; }
/* MSVC RTTI: ".?AVName@@" type descriptor -> complete object locator (sig 0, offset 0) -> vtable (meta slot + 4) */
static void rtti_scan(void) {
    static unsigned char buf[0x100000 + 64];
    uintptr_t td[R_N], col[R_N]; int ntd[R_N], ncol[R_N]; memset(ntd, 0, sizeof ntd); memset(ncol, 0, sizeof ncol); memset(td, 0, sizeof td); memset(col, 0, sizeof col);
    uintptr_t lo = g_base, hi = g_base + g_imgsz;
    for (int pass = 0; pass < 3; pass++) {
        for (uintptr_t p = lo; p < hi; p += 0x100000) {
            if (p >= g_text_lo && p + 0x100000 <= g_text_hi) continue;          /* code holds no RTTI data */
            size_t n = hi - p; if (n > 0x100000 + 64) n = 0x100000 + 64;
            if (!rd(p, buf, n)) continue;
            size_t lim = n > 0x100000 ? 0x100000 : n;
            for (size_t i = 0; i < lim; i++) {
                if (pass == 0) {
                    if (buf[i] != '.' || buf[i + 1] != '?') continue;
                    for (int r = 0; r < R_N; r++) { size_t l = strlen(RTTI_NAME[r]) + 1; if (i + l <= n && !memcmp(buf + i, RTTI_NAME[r], l)) { if (!ntd[r]) td[r] = p + i - 8; ntd[r]++; } }
                } else if (!(i & 3) && i + 4 <= n) {
                    u32 v; memcpy(&v, buf + i, 4);
                    for (int r = 0; r < R_N; r++) {
                        if (pass == 1 && ntd[r] == 1 && v == td[r] && i >= 12) {
                            u32 s0, s1; memcpy(&s0, buf + i - 12, 4); memcpy(&s1, buf + i - 8, 4);
                            if (s0 == 0 && s1 == 0) { if (!ncol[r]) col[r] = p + i - 12; ncol[r]++; }
                        } else if (pass == 2 && ncol[r] == 1 && v == col[r] && i + 8 <= n) {
                            u32 f0; memcpy(&f0, buf + i + 4, 4);
                            if (in_text(f0)) { if (!g_vtn[r]) g_vt[r] = p + i + 4; g_vtn[r]++; }
                        }
                    }
                }
            }
        }
    }
    for (int r = 0; r < R_N; r++) {
        L("[native] RTTI %-26s TD=%d COL=%d vtable=%d -> %08X (RVA %07X)", RTTI_NAME[r], ntd[r], ncol[r], g_vtn[r], (unsigned)g_vt[r], g_vt[r] ? (unsigned)(g_vt[r] - g_base) : 0u);
        if (g_vtn[r] != 1) g_vt[r] = 0;
    }
}
static uintptr_t find_cstr_img(const char *s) {
    static unsigned char buf[0x100000 + 64]; size_t l = strlen(s) + 1; uintptr_t hit = 0; int cnt = 0;
    for (uintptr_t p = g_base; p < g_base + g_imgsz; p += 0x100000) {
        if (p >= g_text_lo && p + 0x100000 <= g_text_hi) continue;
        size_t n = g_base + g_imgsz - p; if (n > 0x100000 + 64) n = 0x100000 + 64;
        if (!rd(p, buf, n)) continue;
        size_t lim = n > 0x100000 ? 0x100000 : n;
        for (size_t i = 1; i < lim && i + l <= n; i++) if (buf[i] == (unsigned char)s[0] && buf[i - 1] == 0 && !memcmp(buf + i, s, l)) { if (!cnt) hit = p + i; cnt++; }
    }
    L("[native] string \"%s\": %d match(es) -> %08X", s, cnt, (unsigned)hit);
    return cnt == 1 ? hit : 0;
}
#define AOK(k) (g_aobn[k] == 1)
static void nat_resolve(void) {
    DWORD t0 = GetTickCount();
    if (g_nat_res) return;
    g_nat_res = 1;
    aob_scan_all();
    for (int k = 0; k < A_N; k++)
        L("[native] AOB %-15s count=%d %s %08X (RVA %07X)", AOB[k].name, g_aobn[k], g_aobn[k] == 1 ? "OK  " : "FAIL", (unsigned)g_aob[k], g_aob[k] ? (unsigned)(g_aob[k] - g_base) : 0u);
    rtti_scan();
    g_mfont_str = find_cstr_img("MasterFont");
    /* ---- shared: GameUI, alive check, fontstring API */
    int core = AOK(A_GAMEUI) && AOK(A_FSALLOC) && AOK(A_SETFONT) && AOK(A_SETCOLOR) && AOK(A_SETPOINT) && AOK(A_SETTEXT) && AOK(A_RLIST) && AOK(A_RPARENT) && g_vt[R_FS];
    if (AOK(A_GAMEUI)) n_gameui = (ngameui_t)g_aob[A_GAMEUI];
    if (AOK(A_FSALLOC)) {
        uintptr_t m = g_aob[A_FSALLOC], al = rel32(m + 15), ct = rel32(m + 27);
        if (in_text(al) && in_text(ct)) { n_alloc = (nalloc_t)al; n_fsctor = (nfsctor_t)ct; } else core = 0;
        L("[native] SMemAlloc %08X (RVA %07X)  CSimpleFontString::ctor %08X (RVA %07X)", (unsigned)al, (unsigned)(al - g_base), (unsigned)ct, (unsigned)(ct - g_base));
    }
    if (AOK(A_SETFONT)) n_setfont = (nsetfont_t)g_aob[A_SETFONT];
    if (AOK(A_SETCOLOR)) n_setcolor = (nsetcolor_t)g_aob[A_SETCOLOR];
    if (AOK(A_SETPOINT)) n_setpoint = (nsetpoint_t)g_aob[A_SETPOINT];
    if (AOK(A_SETTEXT)) n_settext = (nsettext_t)g_aob[A_SETTEXT];
    if (AOK(A_SHADOW)) n_shadow = (nsetshadow_t)g_aob[A_SHADOW];       /* optional (readability only) */
    if (AOK(A_MFONT) && g_mfont_str) n_mfont = (nmasterfont_t)g_aob[A_MFONT];
    if (AOK(A_RLIST)) o_rlist = rdu(g_aob[A_RLIST] + 2);
    if (AOK(A_RPARENT)) o_rparent = rdu(g_aob[A_RPARENT] + 9);
    if (o_rlist != 0xD4 || o_rparent != 0x80) { L("[native] region layout unexpected (list +0x%X parent +0x%X)", o_rlist, o_rparent); core = 0; }
    if (AOK(A_CDCHAIN)) {
        uintptr_t m = g_aob[A_CDCHAIN], al = rel32(m + 39); n_alive = in_text(al) ? (nalive_t)al : NULL;
        L("[native] AgentAlive %08X (RVA %07X)", (unsigned)al, (unsigned)(al - g_base));
    }
    /* ---- 1) HP numbers */
    if (AOK(A_LIFE)) o_vflife = rdu(g_aob[A_LIFE] + 34);
    if (AOK(A_UNITPS)) o_unitps = rdu(g_aob[A_UNITPS] + 9);
    if (AOK(A_PSREL)) {
        unsigned char b[0x140]; uintptr_t f = g_aob[A_PSREL];
        if (rd(f, b, sizeof b)) for (int i = 0; i + 9 < (int)sizeof b; i++) {
            if (!g_ps_cnt && b[i] == 0x8B && b[i + 1] == 0x1D && b[i + 6] == 0x8B && b[i + 7] == 0xD3) memcpy(&g_ps_cnt, b + i + 2, 4);
            if (!g_ps_arr && b[i] == 0x8B && b[i + 1] == 0x3D && b[i + 6] == 0x8B && b[i + 7] == 0x04 && b[i + 8] == 0x8F) memcpy(&g_ps_arr, b + i + 2, 4);
        }
        if (!in_img(g_ps_cnt) || !in_img(g_ps_arr) || g_ps_arr != g_ps_cnt + 4) { L("[native] CPreselectUI list not decoded (cnt %08X arr %08X)", (unsigned)g_ps_cnt, (unsigned)g_ps_arr); g_ps_cnt = g_ps_arr = 0; }
    }
    L("[native] HP: life vfunc +0x%X, CUnit->CPreselectUI +0x%X, active CPreselectUI list count %08X (RVA %07X) array %08X (RVA %07X)",
      o_vflife, o_unitps, (unsigned)g_ps_cnt, g_ps_cnt ? (unsigned)(g_ps_cnt - g_base) : 0u, (unsigned)g_ps_arr, g_ps_arr ? (unsigned)(g_ps_arr - g_base) : 0u);
    g_nat_hp_ok = core && AOK(A_LIFE) && AOK(A_UNITPS) && g_ps_cnt && g_vt[R_STATBAR] && g_vt[R_PRESEL] && o_vflife && o_vflife < 0x400 && o_unitps && o_unitps < 0x1000;
    /* ---- 2) command card cooldown */
    if (AOK(A_CMDGRID)) { o_cmdbar = rdu(g_aob[A_CMDGRID] + 2); o_grid = rdu(g_aob[A_CMDGRID] + 18); }
    if (AOK(A_CDCHAIN)) {
        uintptr_t m = g_aob[A_CDCHAIN], g = rel32(m + 7); unsigned char b[7] = {0};
        o_btndata = rdu(m + 2); o_vfcd = rdu(m + 85);
        if (rd(g, b, 7) && b[0] == 0x8B && b[1] == 0x81 && b[6] == 0xC3) memcpy(&o_abil, b + 2, 4);
        if (rdu(m + 67) != o_btndata) o_btndata = 0;
    }
    L("[native] CD: GameUI+0x%X CCommandBar, +0x%X grid, button+0x%X data, data+0x%X CAbility, cooldown vfunc +0x%X", o_cmdbar, o_grid, o_btndata, o_abil, o_vfcd);
    /* v8.16: CSimpleFrame::ctor(parent) __thiscall, ret 4; engine callers allocate 0x120 bytes (push 0x120; call SMemAlloc) */
    if (AOK(A_FRCTOR)) n_frctor = (nfrctor_t)g_aob[A_FRCTOR];
    if (AOK(A_PAWNG)) n_pawngold = (npawng_t)g_aob[A_PAWNG];   /* v8.22 item sell price (JASS 7810) */
    g_cd_overlay_ok = n_frctor && g_vt[R_FRAME] && g_vtn[R_FRAME] == 1;
    /* v8.16 live test 1.31.1.12164: the CSimpleFrame overlay was created (shown 1, level 4) and the text set,
       but the cooldown number was NOT drawn on screen -> the overlay is disabled and the text is attached directly
       to the CCommandButton in bright white-yellow (0xFFFFFF66). */
    g_cd_overlay_ok = 0;
    L("[native] CD overlay: CSimpleFrame::ctor %08X (RVA %07X), CSimpleFrame vtable %08X -> overlay %s",
      (unsigned)(uintptr_t)n_frctor, n_frctor ? (unsigned)((uintptr_t)n_frctor - g_base) : 0u, (unsigned)g_vt[R_FRAME],
      g_cd_overlay_ok ? "ON" : "OFF (text stays on the button)");
    g_nat_cd_ok = core && AOK(A_CMDGRID) && AOK(A_CDCHAIN) && n_alive && g_vt[R_CMDBTN] && o_cmdbar && o_cmdbar < 0x1000 && o_grid && o_grid < 0x1000 &&
                  o_btndata && o_btndata < 0x1000 && o_abil && o_abil < 0x10000 && o_vfcd && o_vfcd < 0x800;
    /* ---- 3) native click */
    if (AOK(A_INVBTN)) { uintptr_t m = g_aob[A_INVBTN], f = rel32(m + 16); o_invui = rdu(m + 2); o_invbar = rdu(m + 11); if (in_text(f)) n_invbtn = (ninvbtn_t)f;
        L("[native] CLICK: GameUI+0x%X -> +0x%X CInventoryBar, GetInventoryButton %08X (RVA %07X)", o_invui, o_invbar, (unsigned)f, (unsigned)(f - g_base)); }
    if (AOK(A_CLICK)) n_click = (nclick_t)g_aob[A_CLICK];
    { u32 slot = g_vt[R_CMDBTN] ? rdu(g_vt[R_CMDBTN] + 0x70) : 0;
      L("[native] CLICK: CCommandButton vtable[0x70] = %08X, AOB ButtonClick = %08X -> %s", (unsigned)slot, (unsigned)(uintptr_t)n_click, (slot && slot == (u32)(uintptr_t)n_click) ? "MATCH" : "MISMATCH");
      g_nat_click_ok = AOK(A_GAMEUI) && AOK(A_CMDGRID) && n_click && slot == (u32)(uintptr_t)n_click && o_cmdbar && o_grid; }
    /* v8.20: the vectored handler is armed by activate_match() and removed at match end (never armed outside a match) */
    L("[native] resolve done in %lu ms: HP=%s  COOLDOWN=%s  CLICK=%s%s", GetTickCount() - t0, g_nat_hp_ok ? "ON" : "OFF(JASS fallback)", g_nat_cd_ok ? "ON" : "OFF(JASS fallback)",
      g_nat_click_ok ? "ON" : "OFF(mouse fallback)", n_invbtn ? "" : " [inventory click via numpad]");
}

/* ---------------- fault guard (vectored handler, main thread only) */
static void *g_jb[5]; static volatile DWORD g_guard_tid; static volatile DWORD g_fault_code; static volatile uintptr_t g_fault_ip; static void *g_guard_seh;
static void *seh_get(void) { void *p; __asm__ volatile("movl %%fs:0, %0" : "=r"(p)); return p; }
static void seh_set(void *p) { __asm__ volatile("movl %0, %%fs:0" : : "r"(p) : "memory"); }
static void __attribute__((noreturn, noinline)) guard_recover(void) { seh_set(g_guard_seh); __builtin_longjmp(g_jb, 1); }
static LONG CALLBACK nat_veh(EXCEPTION_POINTERS *ep) {
    if (g_guard_tid && g_guard_tid == GetCurrentThreadId() && ep->ExceptionRecord->ExceptionCode == EXCEPTION_ACCESS_VIOLATION) {
        g_fault_code = ep->ExceptionRecord->ExceptionCode; g_fault_ip = (uintptr_t)ep->ExceptionRecord->ExceptionAddress;
        g_guard_tid = 0;
        ep->ContextRecord->Eip = (DWORD)(uintptr_t)guard_recover;
        return EXCEPTION_CONTINUE_EXECUTION;
    }
    return EXCEPTION_CONTINUE_SEARCH;
}
/* run fn() guarded; returns 1 = completed, 0 = faulted (fault logged) */
static int __attribute__((noinline)) guarded(void (*fn)(void), const char *what) {
    if (!g_veh) return 0;
    g_guard_seh = seh_get();
    if (__builtin_setjmp(g_jb)) {
        g_guard_tid = 0;
        L("[native] FAULT %08lX in %s at %08X (RVA %07X) -> feature disabled", (unsigned long)g_fault_code, what, (unsigned)g_fault_ip,
          in_img(g_fault_ip) ? (unsigned)(g_fault_ip - g_base) : 0u);
        return 0;
    }
    g_guard_tid = GetCurrentThreadId();
    fn();
    g_guard_tid = 0;
    return 1;
}
static int pok(uintptr_t p) { return p >= 0x10000 && p < g_addr_hi && !(p & 3); }
#define RD(a) (*(volatile u32 *)(uintptr_t)(a))
#define RB(a) (*(volatile unsigned char *)(uintptr_t)(a))

#include "wc3_inv18_extra.h"

/* fontstring helpers (inside guard) */
static int region_has(uintptr_t frame, uintptr_t fs) {
    uintptr_t n = RD(frame + o_rlist);
    for (int k = 0; k < 1024 && n && !(n & 1); k++) { if (!pok(n)) return 0; if (RD(n + 8) == fs) return 1; n = RD(n + 4); }
    return 0;
}
static int fs_ok(uintptr_t fs, uintptr_t parent) {
    return pok(fs) && RD(fs) == g_vt[R_FS] && RD(fs + o_rparent) == parent && region_has(parent, fs);
}
static void fs_style(uintptr_t fs, uintptr_t parent, float h, u32 col, int pt, int relpt, float x, float y) {
    n_setfont((void *)fs, g_fontpath, h, 0);
    n_setcolor((void *)fs, &col);
    if (n_shadow) { u32 sc = 0xEE000000u; float off[2] = { 0.0008f, -0.0008f }; n_shadow((void *)fs, &sc, off); }
    n_setpoint((void *)fs, pt, (void *)parent, relpt, x, y, 1);
}
/* v8.15 ROOT CAUSE FIX: CSimpleFontString::ctor(parent, layer, show). With show = 0 (v8.14) the region is only linked into
   the parent's region list (+0xD0) but NOT into the parent's per-layer DRAW list ([frame + layer*12 + 0xDC], done by
   CSimpleFrame 0x11FF440 = what CSimpleRegion::Show 0x11FCE70 calls, flag region+0x88 bit0). The game only creates
   fontstrings that way while building a frame that is shown later; our parents (health bar / command button) are
   already visible, so v8.14 texts existed (SetText OK, 0 faults) but were never drawn. show = 1 registers the region
   in the draw list immediately (ctor -> 0x11FCD30 -> 0x11FF440, region+0x88 |= 1), exactly like Show(). */
static unsigned g_fs_diag;
static uintptr_t fs_new(uintptr_t parent, float h, u32 col, int pt, int relpt, float x, float y, int layer) {
    void *mem = n_alloc(0xD0, "wc3_inv18_v816", 0, 0);
    if (!mem) return 0;
    uintptr_t fs = (uintptr_t)n_fsctor(mem, (void *)parent, layer, 1);
    if (!fs) return 0;
    fs_style(fs, parent, h, col, pt, relpt, x, y);
    n_settext((void *)fs, "");
    if (g_fs_diag < 6) {
        g_fs_diag++;
        L("[native] fs#%u %08X parent %08X vt %08X layer %u drawflag %u font %08X h %.4f scale %.3f color %02X%02X%02X%02X",
          g_fs_diag, (unsigned)fs, (unsigned)parent, (unsigned)RD(fs), (unsigned)RD(fs + 0x84), (unsigned)(RD(fs + 0x88) & 1), (unsigned)RD(fs + 0x98),
          (double)*(volatile float *)(fs + 0x9C), (double)*(volatile float *)(fs + 0x60), RB(fs + 0x74), RB(fs + 0x77), RB(fs + 0x76), RB(fs + 0x75));
    }
    return fs;
}
static void fmt_hp(int v, char *o) {
    if (v < 10000) snprintf(o, 16, "%d", v);
    else if (v < 100000) snprintf(o, 16, "%.1fK", v / 1000.0);
    else if (v < 1000000) snprintf(o, 16, "%dK", v / 1000);
    else if (v < 100000000) snprintf(o, 16, "%.1fM", v / 1000000.0);
    else snprintf(o, 16, "%dM", v / 1000000);
}
static void fmt_cd(float r, char *o) {
    if (r >= 59.95f) { int s = (int)(r + 0.5f); snprintf(o, 16, "%d:%02d", s / 60, s % 60); }
    else if (r >= 9.95f) snprintf(o, 16, "%d", (int)(r + 0.5f));
    else snprintf(o, 16, "%.1f", r);
}

/* ---------------- 1) HP numbers on every visible native health bar */
#define NHP 1536
typedef struct { uintptr_t bar, fs; int last; uintptr_t unit; u32 col, seen; } hpent;
/* v8.39 HP number colour by owner (display only, per client): units of the local player keep HpColor (white), every other
   player's units use that player's colour. JASS (local 0.03 s tick, one player slot per tick) sends
   UnitDropItemSlot(any unit of player i, null, HPC_CODE + i*64 + local*32 + GetPlayerColor index); the DLL turns the unit into
   its CPlayer* with the engine owner getter (rebased FB_OWNER_FN, thiscall unit) and keeps slot -> CPlayer* / colour.
   Each HP text re-reads its unit's owner every 16 ticks (staggered), so charmed / sold units change colour within ~0.5 s.
   INI [Native] HpPlayerColor=0 turns it off. Only the text colour changes, never the health bar. */
#define HPC_CODE 7823000u
#define HPC_SLOTS 28
static uintptr_t g_hpc_pl[HPC_SLOTS]; static u32 g_hpc_col[HPC_SLOTS]; static int g_hpc_local = -1, g_ni_hp_pcol = 1; static unsigned g_hpc_diag;
static const u32 HPC_RGB[24] = { 0xFF0303, 0x0042FF, 0x1CE6B9, 0x540081, 0xFFFC00, 0xFE8A0E, 0x20C000, 0xE55BB0, 0x959697, 0x7EBFF1, 0x106246, 0x4E2A04,
                                 0x9B0000, 0x0000C3, 0x00EAFF, 0xBE00FE, 0xEBCD87, 0xF8A48B, 0xBFFF80, 0xDCB9EB, 0x282828, 0xEBF0FF, 0x00781E, 0xA46F33 };
/* index 24..27 (neutral hostile / victim / extra / passive in 1.31) have no entry of their own: coal, as the editor shows them */
static u32 hpc_rgb(u32 idx) {
    u32 c = HPC_RGB[idx < 24 ? idx : 20], r = c >> 16 & 255, g = c >> 8 & 255, b = c & 255, m = r > g ? (r > b ? r : b) : (g > b ? g : b);
    if (m < 0x80) {   /* very dark colours (coal, brown, dark green, purple) are lifted to stay readable, hue kept */
        if (!m) { r = g = b = 0x80; }
        else { r = r * 0x80 / m; g = g * 0x80 / m; b = b * 0x80 / m; }
    }
    return 0xFF000000u | r << 16 | g << 8 | b;
}
static u32 hpc_cmd(u32 u, u32 v) {
    typedef void *(__attribute__((thiscall)) *own_fn)(void *);
    u32 slot = v / 64, loc = v >> 5 & 1, ci = v & 31;
    void *cu = inv_ready ? inv_unit(u) : NULL;
    if (!cu || slot >= HPC_SLOTS || !g_base) return 0;
    uintptr_t p = (uintptr_t)((own_fn)FB_VA(FB_OWNER_FN))(cu);
    if (!p) return 0;
    u32 col = hpc_rgb(ci);
    if (g_hpc_pl[slot] != p || g_hpc_col[slot] != col || (loc && g_hpc_local != (int)slot)) {
        if (g_hpc_diag < 40) { g_hpc_diag++; L("[native] hpcol slot %u CPlayer %08X colour index %u -> %06X%s", slot, (unsigned)p, ci, (unsigned)(col & 0xFFFFFF), loc ? " (local player: HpColor)" : ""); }
    }
    for (int i = 0; i < HPC_SLOTS; i++) if (i != (int)slot && g_hpc_pl[i] == p) g_hpc_pl[i] = 0;
    g_hpc_pl[slot] = p; g_hpc_col[slot] = col;
    if (loc) g_hpc_local = (int)slot;
    return 1;
}
static void hpc_forget(void) { memset(g_hpc_pl, 0, sizeof g_hpc_pl); g_hpc_local = -1; }
/* v8.51: return 0 = "undetermined, keep the last colour" for every non-definite case, so an other-player's HP number
   never flips to white on a transient owner-read / slot-not-yet-synced. Definite colours only: feature off or local player = white. */
static u32 hpc_color(uintptr_t unit) {
    typedef void *(__attribute__((thiscall)) *own_fn)(void *);
    if (!g_ni_hp_pcol) return g_ni_hp_col;              /* feature off: every number white */
    if (g_hpc_local < 0) return 0;                      /* local slot not known yet: keep last (text starts white) */
    uintptr_t p = (uintptr_t)((own_fn)FB_VA(FB_OWNER_FN))((void *)unit);
    if (!p) return 0;                                   /* owner not readable this frame: keep last */
    for (int i = 0; i < HPC_SLOTS; i++) if (g_hpc_pl[i] == p) return i == g_hpc_local ? g_ni_hp_col : g_hpc_col[i];
    return 0;                                           /* owner known but its colour slot not synced yet: keep last */
}
static hpent g_hp[NHP]; static int g_nhp; static int g_hp_blank; static unsigned g_hp_diag, g_cd_diag;
static unsigned g_hp_sweep;
static hpent *hp_find(uintptr_t bar) { for (int i = 0; i < g_nhp; i++) if (g_hp[i].bar == bar) return &g_hp[i]; return NULL; }
/* v8.32 (review #7): compact the table about once a second (or when it is nearly full) */
static void hp_compact(void) {
    int j = 0;
    for (int i = 0; i < g_nhp; i++) {
        if (!g_hp[i].fs || !fs_ok(g_hp[i].fs, g_hp[i].bar)) continue;
        if (j != i) g_hp[j] = g_hp[i];
        j++;
    }
    if (j < g_nhp) memset(&g_hp[j], 0, (size_t)(g_nhp - j) * sizeof g_hp[0]);
    g_nhp = j;
}
static void hp_style(hpent *e) {
    u32 col = e->col ? e->col : g_ni_hp_col;
    if (g_ni_hp_above) fs_style(e->fs, e->bar, g_ni_hp_h, col, 7, 1, 0.0f, 0.0004f + g_ni_hp_y);   /* BOTTOM of text -> TOP of bar */
    else fs_style(e->fs, e->bar, g_ni_hp_h, col, 4, 4, 0.0f, g_ni_hp_y);                         /* CENTER -> CENTER */
}
static void hp_tick(void) {
    int restyle = g_nat_restyle & 1, made = 0;
    u32 cnt = RD(g_ps_cnt); uintptr_t arr = RD(g_ps_arr);
    if ((++g_hp_sweep & 31) == 0 || g_nhp >= NHP - 64) hp_compact();
    if (restyle) for (int i = 0; i < g_nhp; i++) if (g_hp[i].fs && fs_ok(g_hp[i].fs, g_hp[i].bar)) hp_style(&g_hp[i]);
    if (!cnt || cnt > 8192 || !pok(arr)) return;
    for (u32 i = 0; i < cnt; i++) {
        uintptr_t ps = RD(arr + 4 * i), bar, unit; hpent *e; int v; float tmp, *pl; char s[16];
        if (!pok(ps) || RD(ps) != g_vt[R_PRESEL]) continue;
        bar = RD(ps + 0xC); unit = RD(ps + 8);
        if (!pok(bar) || RD(bar) != g_vt[R_STATBAR]) continue;
        if (!RB(bar + 0x9D)) {   /* v8.54: the engine flags EVERY bar hidden for 1-2 ticks while it rebuilds the preselect list on mouse
                                    hover-enter, yet keeps drawing them: keep the text untouched (not blanked by the sweep below) */
            hpent *h = hp_find(bar); if (h) h->seen = g_hp_sweep;
            continue;
        }
        int bound = pok(unit) && RD(unit + o_unitps) == ps;             /* v8.51: is this preselect's unit<->bar binding consistent? */
        e = hp_find(bar);
        if (e && !fs_ok(e->fs, bar)) { e->fs = 0; }
        if (!e || !e->fs) {
            if (made >= 48) continue;                                    /* spread creation spikes over ticks */
            if (!e) { if (g_nhp >= NHP) continue; e = &g_hp[g_nhp++]; e->bar = bar; }
            e->fs = fs_new(bar, g_ni_hp_h, g_ni_hp_col, 4, 4, 0.0f, g_ni_hp_y, 3); e->last = -2; e->col = 0; e->unit = 0; e->seen = 0; made++; g_nat_hp_created++;
            if (!e->fs) continue;
            if (g_ni_hp_above) hp_style(e);
        }
        /* v8.51: the engine pools these status-bar objects and rebinds them to a different unit while the mouse
           preselects / hovers; a freshly rebound bar still renders at its previous screen slot for a frame or two.
           Draw a number only when the bar is bound to a unit AND the binding is the SAME as last tick, so a recycled
           bar never shows another unit's HP value or colour - it simply blanks until the binding settles. */
        if (!bound || e->unit != unit) {
            e->unit = bound ? unit : 0;
            e->col = 0;
            if (!bound) { if (e->last != -3) { n_settext((void *)e->fs, ""); e->last = -3; } continue; }
            /* v8.54: bound to a NEW unit (the engine rotates bars between units on hover). Measured on Wine: the bar's rect
               and our text's rect move in the same tick, so draw the new unit's value + colour right now instead of
               blanking (v8.51 blank = the visible flash). e->col = 0 forces the colour to be re-applied below. */
            e->last = -4;
        }
        e->seen = g_hp_sweep;                                            /* v8.51: binding confirmed this tick (generation marker) */
        {
            u32 c = hpc_color(unit);                                        /* binding stable: value and colour both come from THIS unit */
            if (c && c != e->col) { e->col = c; n_setcolor((void *)e->fs, &c); }
        }
        if (!e->col) { if (e->last != -3) { n_settext((void *)e->fs, ""); e->last = -3; } continue; }  /* v8.51: owner colour not resolved yet -> blank, never draw with a stale colour */
        pl = ((nvflife_t)RD(RD(unit) + o_vflife))((void *)unit, &tmp);
        v = (pl && *pl > 0.405f) ? (int)(*pl + 0.5f) : -1;
        if (v == 0) v = 1;
        if (v == e->last) continue;
        e->last = v;
        if (v < 0) s[0] = 0; else fmt_hp(v, s);
        n_settext((void *)e->fs, s);
        if (g_hp_diag < 8) { g_hp_diag++; L("[native] hp#%u bar %08X fs %08X life %.1f text '%s' drawflag %u font %08X", g_hp_diag, (unsigned)bar, (unsigned)e->fs, pl ? (double)*pl : -1.0, s, (unsigned)(RD(e->fs + 0x88) & 1), (unsigned)RD(e->fs + 0x98)); }
    }
    /* v8.51: blank any entry whose binding we did NOT confirm this tick (bar left the preselect list, hidden, or an
       inconsistent/failed check) so a recycled or stale bar can never keep showing another unit's number/colour. */
    for (int k = 0; k < g_nhp; k++) { hpent *e = &g_hp[k]; if (e->fs && e->last != -3 && e->seen != g_hp_sweep && fs_ok(e->fs, e->bar)) { n_settext((void *)e->fs, ""); e->last = -3; } }
}
static void hp_blank(void) {
    for (int i = 0; i < g_nhp; i++) if (g_hp[i].fs && g_hp[i].last != -3 && fs_ok(g_hp[i].fs, g_hp[i].bar)) { n_settext((void *)g_hp[i].fs, ""); g_hp[i].last = -3; }
}

/* ---------------- 2) cooldown numbers on the 12 command buttons */
typedef struct { uintptr_t btn, fs, par, ov, glue_at_ov; char last[16]; } cdent;
/* v8.15: the dark radial cooldown sweep is a CSpriteFrame (CCommandButton+0x19C) drawn through its own CSimpleGlueFrame
   (CCommandButton+0x1A0, child of the button = one frame level ABOVE the button, created lazily on the first cooldown).
   A text region of the button itself is therefore always drawn UNDER the sweep (v8.14: number dimmed ~60 %).
   v8.15 parented the text to that glue frame: live test showed it is NOT drawn, because CSimpleGlueFrame overrides its
   draw and only draws the sprite, never its child regions.
   v8.16: a plain CSimpleFrame (size 0x120, CSimpleFrame::ctor(parent) like the engine's own child frame at
   CCommandButton+0x194) is created with parent = CCommandButton AFTER the glue frame exists, so it is registered after
   the glue in the frame lists; it is anchored SetAllPoints-style (TOPLEFT + BOTTOMRIGHT) to the button. The cooldown text
   is a child of this overlay (HIGHLIGHT layer 4, show 1), anchored CENTER to the button CENTER.
   If the overlay cannot be created, the text falls back to the button itself (bright, readable but under the sweep). */
#define O_CDSPRITE 0x19C
#define O_CDGLUE   0x1A0
#define O_FRPARENT 0x78
#define CD_OVERLAY_SIZE 0x120
static uintptr_t cd_glue(uintptr_t btn) {
    uintptr_t sp, gl;
    if (!g_vt[R_GLUE] || !g_vt[R_SPRITE]) return 0;
    sp = RD(btn + O_CDSPRITE); gl = RD(btn + O_CDGLUE);
    if (!pok(sp) || !pok(gl) || RD(sp) != g_vt[R_SPRITE] || RD(gl) != g_vt[R_GLUE] || RD(gl + 0x120) != sp) return 0;
    return gl;
}
static cdent g_cd[12]; static int g_cd_blank; static unsigned g_cd_glue_log;
static uintptr_t cmd_button(uintptr_t ui, int s) {
    uintptr_t bar = RD(ui + o_cmdbar), grid, row, btn;
    if (!pok(bar)) return 0;
    grid = RD(bar + o_grid); if (!pok(grid)) return 0;
    row = RD(grid + (s >> 2) * 16 + 4); if (!pok(row)) return 0;
    btn = RD(row + (s & 3) * 4);
    return (pok(btn) && RD(btn) == g_vt[R_CMDBTN]) ? btn : 0;
}
static int ov_ok(uintptr_t ov, uintptr_t btn) {
    return pok(ov) && RD(ov) == g_vt[R_FRAME] && RD(ov + O_FRPARENT) == btn;
}
/* create the overlay frame for btn (inside guard). returns 0 on failure */
static uintptr_t ov_new(uintptr_t btn) {
    void *mem; uintptr_t ov;
    if (!g_cd_overlay_ok) return 0;
    mem = n_alloc(CD_OVERLAY_SIZE, "wc3_inv18_v816", 0, 0);
    if (!mem) return 0;
    ov = (uintptr_t)n_frctor(mem, (void *)btn);
    if (!ov_ok(ov, btn)) { L("[native] cd overlay: ctor returned %08X (vt %08X) -> fallback to button", (unsigned)ov, ov ? (unsigned)RD(ov) : 0u); return 0; }
    n_setpoint((void *)ov, 0, (void *)btn, 0, 0.0f, 0.0f, 1);     /* TOPLEFT -> TOPLEFT */
    n_setpoint((void *)ov, 8, (void *)btn, 8, 0.0f, 0.0f, 1);     /* BOTTOMRIGHT -> BOTTOMRIGHT */
    return ov;
}
static void cd_tick(void) {
    int restyle = g_nat_restyle & 2;
    for (int s = 0; s < 12; s++) {
        cdent *e = &g_cd[s]; uintptr_t btn = cmd_button(g_nat_ui, s), data, abil; float rem = 0.0f, tmp, *pr; char t[16];
        uintptr_t gl, par;
        if (!btn) continue;
        if (e->btn != btn) { e->ov = 0; e->glue_at_ov = 0; }          /* button object changed (forget already clears) */
        gl = cd_glue(btn);
        if (e->ov && !ov_ok(e->ov, btn)) e->ov = 0;
        /* overlay must be created after the glue frame (so it is registered later = drawn later) */
        if (gl && g_cd_overlay_ok && (!e->ov || e->glue_at_ov != gl)) {
            uintptr_t ov = ov_new(btn);
            if (ov) {
                if (e->fs && e->par && e->par != ov && fs_ok(e->fs, e->par)) n_settext((void *)e->fs, "");
                e->ov = ov; e->glue_at_ov = gl; e->fs = 0;
                if (g_cd_glue_log < 12) { g_cd_glue_log++; L("[native] cd slot %d: overlay CSimpleFrame %08X on button %08X after glue %08X, shown %u level %u", s, (unsigned)ov, (unsigned)btn, (unsigned)gl, (unsigned)RB(ov + 0x9D), (unsigned)RD(ov + 0x90)); }
            } else g_cd_overlay_ok = 0;
        }
        par = e->ov ? e->ov : btn;
        if (e->btn != btn || e->par != par || !e->fs || !fs_ok(e->fs, e->par)) {
            if (e->fs && e->btn == btn && e->par && e->par != par && fs_ok(e->fs, e->par)) n_settext((void *)e->fs, "");
            e->btn = btn; e->par = par; e->fs = fs_new(par, g_ni_cd_h, g_ni_cd_col, 4, 4, 0.0f, 0.0f, e->ov ? 4 : 3); e->last[0] = 1; e->last[1] = 0; g_nat_cd_created++;
            if (!e->fs) continue;
            if (e->ov) n_setpoint((void *)e->fs, 4, (void *)btn, 4, 0.0f, 0.0f, 1);   /* CENTER of text -> CENTER of button */
        } else if (restyle) { fs_style(e->fs, par, g_ni_cd_h, g_ni_cd_col, 4, 4, 0.0f, 0.0f); if (e->ov) n_setpoint((void *)e->fs, 4, (void *)btn, 4, 0.0f, 0.0f, 1); }
        if (!RB(btn + 0x9D)) continue;
        data = RD(btn + o_btndata);
        abil = pok(data) ? RD(data + o_abil) : 0;
        if (pok(abil) && n_alive((void *)abil)) {
            pr = ((nvfcd_t)RD(RD(abil) + o_vfcd))((void *)abil, &tmp, RD(data + 8));
            if (pr) rem = *pr;
        }
        if (rem > 0.05f && rem < 100000.0f) fmt_cd(rem, t); else t[0] = 0;
        if (strcmp(t, e->last)) { strcpy(e->last, t); n_settext((void *)e->fs, t);
            if (t[0] && g_cd_diag < 6) { g_cd_diag++; L("[native] cd#%u slot %d btn %08X fs %08X par %08X rem %.2f text '%s' drawflag %u font %08X", g_cd_diag, s, (unsigned)btn, (unsigned)e->fs, (unsigned)e->par, (double)rem, t, (unsigned)(RD(e->fs + 0x88) & 1), (unsigned)RD(e->fs + 0x98)); } }
    }
}
static void cd_blank(void) {
    for (int s = 0; s < 12; s++) if (g_cd[s].fs && g_cd[s].par && g_cd[s].last[0] && fs_ok(g_cd[s].fs, g_cd[s].par)) { n_settext((void *)g_cd[s].fs, ""); g_cd[s].last[0] = 0; }
}

/* ---------------- 3) native click queue (filled by the hotkey thread, executed here on the main thread) */
#define NQ 16
static volatile LONG g_nq[NQ]; static volatile DWORD g_nq_ms[NQ]; static volatile LONG g_nq_h, g_nq_t;
static void hk_push(int i);
static int g_click_slot;
static int nat_push(int i) { LONG t = g_nq_t, nt = (t + 1) % NQ; if (nt == g_nq_h) return 0; g_nq[t] = i; g_nq_ms[t] = GetTickCount(); MemoryBarrier(); g_nq_t = nt; return 1; }
static void click_one(void) {
    int i = g_click_slot & 0xFF; uintptr_t btn = 0;
    g_click_slot |= 0x200;                                           /* not executed */
    if (i < 12) btn = cmd_button(g_nat_ui, i);
    else if (n_invbtn && i < 18) { uintptr_t iu = RD(g_nat_ui + o_invui), ib; if (pok(iu)) { ib = RD(iu + o_invbar); if (pok(ib)) btn = (uintptr_t)n_invbtn((void *)ib, i - 12); } }
    if (!pok(btn) || !RB(btn + 0x9D) || RD(RD(btn) + 0x70) != (u32)(uintptr_t)n_click) return;
    n_click((void *)btn, 1);
    g_click_slot &= ~0x200;
}
static void nat_ui_get(void) { g_nat_ui = (uintptr_t)n_gameui(0, 0); }
static void nat_forget(const char *why) {
    memset(g_hp, 0, sizeof g_hp); g_nhp = 0; memset(g_cd, 0, sizeof g_cd);
    if (why) L("[native] tracking cleared (%s)", why);
}
static int nat_feature_hp(void) { return g_nat_hp_ok && !g_nat_hp_dead && g_ni_hp && g_nat_hp_jass; }
static int nat_feature_cd(void) { return g_nat_cd_ok && !g_nat_cd_dead && g_ni_cd && g_nat_cd_jass; }
static int nat_feature_click(void) { return g_nat_click_ok && !g_nat_click_dead && g_click_native; }
static u32 nat_status(void) { return 1000u + (nat_feature_hp() ? 1u : 0u) + (nat_feature_cd() ? 2u : 0u) + (nat_feature_click() ? 4u : 0u); }
/* main thread: JASS 7801 */
static void nat_tick(void) {
    uintptr_t old = g_nat_ui;
    if (!g_nat_res || !g_veh || !n_gameui) return;
    g_nat_ticks++;
    if (g_nat_forget || g_nat_forget_req) { g_nat_forget = 0; g_nat_forget_req = 0; nat_forget("new match"); }
    if (!guarded(nat_ui_get, "GetGameUI")) { g_nat_hp_dead = g_nat_cd_dead = g_nat_click_dead = 1; return; }
    if (g_nat_ui != old) { nat_forget(old ? "GameUI changed" : NULL); L("[native] GameUI %08X", (unsigned)g_nat_ui); }
    if (!g_nat_ui) return;
    while (g_nq_h != g_nq_t) {
        int i = (int)g_nq[g_nq_h]; DWORD age = GetTickCount() - g_nq_ms[g_nq_h]; MemoryBarrier(); g_nq_h = (g_nq_h + 1) % NQ;
        if (age > 600) { T("[native] click slot %d dropped (queued %lu ms ago)", i & 0xFF, (unsigned long)age); continue; }
        if (!nat_feature_click()) { hk_push(i | 0x400); continue; }     /* feature died meanwhile -> mouse fallback */
        g_click_slot = i;
        if (!guarded(click_one, "native click")) { g_nat_click_dead = 1; hk_push(i | 0x400); continue; }
        g_nat_clicks++;
        if (g_click_slot & 0x200) { T("[native] click slot %d: button not available", i & 0xFF); continue; }
        T("[native] click slot %d OK", i & 0xFF);
        if (i & 0x100) hk_push((i & 0xFF) | 0x800);                    /* QuickCast second click at the cursor (hotkey thread) */
    }
    if (nat_feature_hp()) { g_hp_blank = 0; if (!guarded(hp_tick, "HP numbers")) { g_nat_hp_dead = 1; nat_forget("HP fault"); } }
    else if (!g_hp_blank && g_nat_hp_ok && !g_nat_hp_dead) { g_hp_blank = 1; if (!guarded(hp_blank, "HP blank")) g_nat_hp_dead = 1; }
    if (nat_feature_cd()) { g_cd_blank = 0; if (!guarded(cd_tick, "cooldown numbers")) { g_nat_cd_dead = 1; memset(g_cd, 0, sizeof g_cd); } }
    else if (!g_cd_blank && g_nat_cd_ok && !g_nat_cd_dead) { g_cd_blank = 1; if (!guarded(cd_blank, "cooldown blank")) g_nat_cd_dead = 1; }
    g_nat_restyle = 0;
    if (g_nat_ticks == 1 || (g_nat_ticks % 2000) == 0)
        L("[native] tick %u: HP bars tracked %d (created %u), CD texts created %u, native clicks %u, status %u", g_nat_ticks, g_nhp, g_nat_hp_created, g_nat_cd_created, g_nat_clicks, nat_status() - 1000u);
}
static void nat_font_path(void) {
    const char *p = NULL;
    if (n_mfont && g_mfont_str) p = n_mfont((const char *)g_mfont_str, 0);
    if (p && pok((uintptr_t)p) && p[0]) { strncpy(g_fontpath, p, sizeof g_fontpath - 1); }
    else strcpy(g_fontpath, "Fonts\\FRIZQT__.TTF");
}
/* first tick on the main thread: font path (engine string table) */
static void nat_first(void) { nat_font_path(); }
static int g_nat_first_done;
static int g_nat_busy;
static void nat_tick_entry(void) {
    if (!g_nat_res || !g_veh || g_nat_busy || g_guard_tid) return;          /* never re-entered (a click may run JASS triggers synchronously) */
    g_nat_busy = 1;
    if (!g_nat_first_done) {
        g_nat_first_done = 1;
        if (!guarded(nat_first, "MasterFont")) strcpy(g_fontpath, "Fonts\\FRIZQT__.TTF");
        L("[native] font \"%s\"", g_fontpath);
    }
    nat_tick();
    g_nat_busy = 0;
}

/* ------------------------------------------------------------------ v8.13: wc3_hotkeys.ini - custom hotkeys + QuickCast
   File wc3_hotkeys.ini next to wc3_inv18.dll (GetModuleFileNameW(own module)), loaded at start and on JASS code 7797.
   Keys are read from the WC3 window procedure (subclassed once, only after JASS is alive in a match), so a bound key is
   swallowed (WM_KEYDOWN / WM_SYSKEYDOWN + its WM_CHAR + WM_KEYUP) and WC3 never sees its native hotkey.
   Nothing fires when: hotkeys OFF (INI Enabled=0 or F7 toggle), chat input open (Enter toggles, Esc closes, JASS chat
   event 7799 closes, 30 s idle closes), a modal window (F7 / F8 / Balo / Kho Unit) is open (JASS 77981 / 77980),
   or JASS has not polled the DLL for 1.5 s (menus, paused game, loading screen).
   Skill slot s (0..11, 4x3 command card, row 0 = top): left click on the button centre computed from the same
   measured grid as 7793 / 7794 (CC_X0..CC_X1, CC_YB..CC_YT, 4:3-centred UI), cursor restored right after.
   Inventory ItemK (0..5): native numpad 7 / 8 / 4 / 5 / 1 / 2 posted to the window (marked, never re-captured).
   QuickCast (INI [General] QuickCast=1 + F7 toggle + [QuickCast] SlotN / ItemK = 1): a second left click at the live
   cursor position, QuickCastDelayMs later, skipped for slots JASS reports as no-target skills (780000 + mask).
   JASS codes (UnitDropItemSlot(null, null, code) then UnitInventorySize(null) -> 1000 + bindings, 999 = INI missing):
     77950 / 77951 hotkeys OFF / ON   77960 / 77961 QuickCast OFF / ON   7797 reload INI   7798 status
     77980 / 77981 modal closed / open   7799 chat closed   780000 + mask (bit s = slot s is a no-target skill) */
#define HK_NSLOT 18
#define HK_MARK  ((LPARAM)1 << 25)
#define BR_HKSTAT 7
#define BR_NATSTAT 8   /* v8.14: 1000 + native mask (bit0 HP, bit1 cooldown, bit2 click) */
#define BR_PRICE 9     /* v8.22: BR_FLAG | sell price (gold) of the item given to 7810, 0 = unknown */
/* v8.22: item sell price. JASS: UnitDropItemSlot(null, it, 7810) -> UnitInventorySize(null). Main thread, read-only
   (engine CItem::GetPawnGold under the vectored fault guard), never while a guarded native tick runs. */
static u32 g_price_it; static int g_price_val = -1, g_price_dead, g_price_n; static u32 g_price_log[32][2];
static void price_one(void) {
    g_price_val = -1;
    void *o = g_h2item(g_price_it);
    if (o) { int v = n_pawngold(o); g_price_val = v < 0 ? 0 : v; }
}
static void price_query(u32 it) {
    g_price_val = -1; g_price_it = it;
    if (!it || !n_pawngold || !g_h2item || g_price_dead || !g_veh || g_guard_tid) return;
    if (!guarded(price_one, "item sell price")) { g_price_dead = 1; g_price_val = -1; return; }
    for (int i = 0; i < 32; i++) if (g_price_log[i][0] == it && g_price_log[i][1] == (u32)g_price_val) return;
    g_price_log[g_price_n & 31][0] = it; g_price_log[g_price_n & 31][1] = (u32)g_price_val; g_price_n++;
    L("[price] item '%c%c%c%c' h=%08X -> sell %d gold", C4(O1(N_GetItemTypeId, it)), it, g_price_val);
}
typedef struct { WORD vk; BYTE mods; BYTE qc; } hkbind;   /* mods: 1 = ALT, 2 = CTRL, 4 = SHIFT */
static HMODULE g_self;
static hkbind g_hk[HK_NSLOT];
static int g_hk_ini_on = 1, g_hk_ini_qc = 1, g_hk_nbind = 0, g_hk_file_ok = 0;
static int g_hk_click_ms = 30, g_hk_qc_ms = 35, g_hk_move = 1, g_hk_sendinput = 1;
static volatile LONG g_hk_jass_on = 1, g_qc_jass_on = 1, g_hk_modal = 0, g_hk_chat = 0, g_hk_imm = 0;
static volatile DWORD g_hk_last_jass = 0, g_hk_chat_t = 0;
static HWND g_hk_hwnd; static WNDPROC g_hk_oldproc;
/* v8.29: F5 in-game hotkey editor (JASS wc3qol). 8 action keys set by JASS (8000000 + a*4096 + mods*256 + vk, vk 0 = none);
   a pressed action key is queued and read by JASS (8100003 -> BR_FLAG | a), which runs it through BlzSendSyncData.
   F5 (no ALT / CTRL) always queues a = 8 = open / close the editor itself (also while it is open; not while capturing a key).
   Key capture: 8100000 start, 8100001 cancel, 8100002 read (BR_FLAG | mods<<8 | vk, 0 = still waiting); the captured key is swallowed.
   8200000 + mods*256 + vk -> 1000 + (index+1) of a wc3_hotkeys.ini binding using that key (1000 = free).
   77982 / 77983: a window with an edit box (F7 / F8 / F5 editor) closed / open -> actions blocked, Enter does not toggle chat. */
#define ACT_N 10   /* v8.41: 0..7 + 9 (Kho Unit store selected); slot 8 stays empty (8 = F5 editor toggle) */
#define BR_CAPTURE 10
#define BR_ACTQ 11
#define BR_CONFLICT 12
static hkbind g_act[ACT_N];
static volatile LONG g_cap_on, g_cap_res, g_hk_tmodal, g_conf_res;
static volatile LONG g_actq[16]; static volatile LONG g_actq_h, g_actq_t;
static CRITICAL_SECTION g_hkcs;
static unsigned char g_hk_eaten[256]; static int g_hk_eat_char;
#define HKQ 16
static volatile LONG g_hkq[HKQ]; static volatile LONG g_hkq_h, g_hkq_t; static HANDLE g_hk_ev;

static int hk_parse(const char *v, WORD *vk, BYTE *mods) {
    char b[48]; int n = 0;
    for (; *v && n < 47; v++) if (*v != ' ' && *v != '\t') b[n++] = (char)((*v >= 'a' && *v <= 'z') ? *v - 32 : *v);
    b[n] = 0; *vk = 0; *mods = 0;
    char *p = b;
    for (;;) {
        if (!strncmp(p, "ALT+", 4)) { *mods |= 1; p += 4; }
        else if (!strncmp(p, "CTRL+", 5)) { *mods |= 2; p += 5; }
        else if (!strncmp(p, "SHIFT+", 6)) { *mods |= 4; p += 6; }
        else break;
    }
    if (!*p) return 0;
    if (!p[1]) {
        if ((*p >= 'A' && *p <= 'Z') || (*p >= '0' && *p <= '9')) { *vk = (WORD)*p; return 1; }
        if (*p == '~' || *p == '\x60') { *vk = VK_OEM_3; return 1; }
        return 0;
    }
    if (!strcmp(p, "SPACE")) *vk = VK_SPACE;
    else if (!strcmp(p, "TAB")) *vk = VK_TAB;
    else if (!strcmp(p, "CAPS") || !strcmp(p, "CAPSLOCK")) *vk = VK_CAPITAL;
    else if (!strcmp(p, "TILDE")) *vk = VK_OEM_3;
    else if (!strcmp(p, "XBUTTON1") || !strcmp(p, "MB4")) *vk = VK_XBUTTON1;
    else if (!strcmp(p, "XBUTTON2") || !strcmp(p, "MB5")) *vk = VK_XBUTTON2;
    else if (p[0] == 'F' && p[1] >= '1' && p[1] <= '9' && (!p[2] || (p[1] == '1' && p[2] >= '0' && p[2] <= '2' && !p[3]))) *vk = (WORD)(VK_F1 + atoi(p + 1) - 1);
    else if (!strncmp(p, "NUM", 3) && p[3] >= '0' && p[3] <= '9' && !p[4]) *vk = (WORD)(VK_NUMPAD0 + (p[3] - '0'));
    return *vk != 0;
}
static void hk_trim(char **s) {
    char *a = *s, *e;
    while (*a == ' ' || *a == '\t') a++;
    e = a + strlen(a);
    while (e > a && (e[-1] == ' ' || e[-1] == '\t' || e[-1] == '\r' || e[-1] == '\n')) *--e = 0;
    *s = a;
}
static int hk_load(const char *why) {
    wchar_t path[MAX_PATH]; char *buf, *line, *next; FILE *f; long n;
    hkbind nb[HK_NSLOT]; int on = 1, qc = 1, cms = 30, qms = 35, mv = 1, si = 1, cn = 1, cnt = 0, sec = 0, i;
    int virtual_mode = 0;
    int ihp = 1, icd = 1, iab = 0; float ihh = 0.0095f, ihy = 0.0f, ich = 0.0155f; u32 ihc = 0xFFFFFFFFu, icc = 0xFFFFFF66u; int ipc = 1;
    memset(nb, 0, sizeof nb);
    for (i = 8; i < 12; i++) nb[i].qc = 1;          /* [QuickCast] defaults: Slot8..Slot11 = 1, others 0 */
    if (!GetModuleFileNameW(g_self, path, MAX_PATH)) return -1;
    { wchar_t *sl = wcsrchr(path, L'\\'); if (sl) sl[1] = 0; else path[0] = 0; }
    wcscat(path, L"wc3_hotkeys.ini");
    f = _wfopen(path, L"rb");
    if (!f) {
        EnterCriticalSection(&g_hkcs);
        memset(g_hk, 0, sizeof g_hk); g_hk_nbind = 0; g_hk_file_ok = 0;
        LeaveCriticalSection(&g_hkcs);
        L("[hotkeys] %s: wc3_hotkeys.ini not found next to wc3_inv18.dll -> 0 bindings", why);
        return 0;
    }
    fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
    if (n < 0) n = 0;
    if (n > 65536) n = 65536;
    buf = (char *)malloc((size_t)n + 1);
    if (!buf) { fclose(f); return -1; }
    n = (long)fread(buf, 1, (size_t)n, f); fclose(f); buf[n] = 0;
    line = buf;
    if ((unsigned char)line[0] == 0xEF && (unsigned char)line[1] == 0xBB && (unsigned char)line[2] == 0xBF) line += 3;
    for (; line && *line; line = next) {
        char *eq, *key, *val, *c;
        next = strchr(line, '\n'); if (next) *next++ = 0;
        hk_trim(&line);
        if (!*line || *line == ';' || *line == '#') continue;
        if (*line == '[') {
            if (!_strnicmp(line, "[General]", 9)) sec = 1;
            else if (!_strnicmp(line, "[Skills]", 8)) sec = 2;
            else if (!_strnicmp(line, "[Inventory]", 11)) sec = 3;
            else if (!_strnicmp(line, "[QuickCast]", 11)) sec = 4;
            else if (!_strnicmp(line, "[Native]", 8)) sec = 5;
            else sec = 0;
            continue;
        }
        eq = strchr(line, '='); if (!eq) continue;
        *eq = 0; key = line; val = eq + 1;
        if ((c = strchr(val, ';')) != NULL) *c = 0;
        if ((c = strchr(val, '#')) != NULL) *c = 0;
        hk_trim(&key); hk_trim(&val);
        if (sec == 1) {
            int v = atoi(val);
            if (!_stricmp(key, "Enabled")) on = v != 0;
            else if (!_stricmp(key, "QuickCast")) qc = v != 0;
            else if (!_stricmp(key, "ClickDelayMs")) cms = v < 5 ? 5 : (v > 200 ? 200 : v);
            else if (!_stricmp(key, "QuickCastDelayMs")) qms = v < 5 ? 5 : (v > 300 ? 300 : v);
            else if (!_stricmp(key, "MoveCursor")) mv = v != 0;
            else if (!_stricmp(key, "ClickMode")) {
                /* v8.14: native (default) = CSimpleButton::Click on the main thread; mouse (or legacy 1) = SendInput; post (or legacy 0) = PostMessage */
                if (!_stricmp(val, "native") || !_stricmp(val, "2")) { cn = 1; si = 1; }
                else if (!_stricmp(val, "mouse") || !_stricmp(val, "1") || !_stricmp(val, "sendinput")) { cn = 0; si = 1; }
                else if (!_stricmp(val, "post") || !_stricmp(val, "0")) { cn = 0; si = 0; }
                else L("[hotkeys] unknown ClickMode '%s' -> native", val);
            }
        } else if (sec == 5) {
            float fv = (float)atof(val);
            if (!_stricmp(key, "HpText")) ihp = atoi(val) != 0;
            else if (!_stricmp(key, "CooldownText")) icd = atoi(val) != 0;
            else if (!_stricmp(key, "HpFontSize")) ihh = fv < 0.004f ? 0.004f : (fv > 0.03f ? 0.03f : fv);
            else if (!_stricmp(key, "HpOffsetY")) ihy = fv < -0.05f ? -0.05f : (fv > 0.05f ? 0.05f : fv);
            else if (!_stricmp(key, "HpPosition")) iab = !_stricmp(val, "above");
            else if (!_stricmp(key, "HpColor")) ihc = (u32)strtoul(val, NULL, 16);
            else if (!_stricmp(key, "HpPlayerColor")) ipc = atoi(val) != 0;
            else if (!_stricmp(key, "CdFontSize")) ich = fv < 0.006f ? 0.006f : (fv > 0.04f ? 0.04f : fv);
            else if (!_stricmp(key, "CdColor")) icc = (u32)strtoul(val, NULL, 16);
        } else if (sec == 3 && !_stricmp(key, "ExtraMode")) {
            virtual_mode = !_stricmp(val, "virtual");
        } else if (sec == 2 || sec == 3 || sec == 4) {
            int idx = -1;
            if (!_strnicmp(key, "Slot", 4) && key[4] >= '0' && key[4] <= '9') { idx = atoi(key + 4); if (idx > 11) idx = -1; }
            else if (!_strnicmp(key, "Item", 4) && key[4] >= '0' && key[4] <= '5' && !key[5]) idx = 12 + (key[4] - '0');
            if (idx < 0 || (sec == 2 && idx >= 12) || (sec == 3 && idx < 12)) { L("[hotkeys] ignored key '%s' in section %d", key, sec); continue; }
            if (sec == 4) { nb[idx].qc = (BYTE)(atoi(val) != 0); continue; }
            if (!*val) { nb[idx].vk = 0; continue; }
            if (!hk_parse(val, &nb[idx].vk, &nb[idx].mods)) { L("[hotkeys] cannot parse '%s=%s'", key, val); nb[idx].vk = 0; }
        }
    }
    free(buf);
    if (!g_match_active) InterlockedExchange(&g_extra_virtual, virtual_mode);
    for (i = 0; i < HK_NSLOT; i++) {
        int j;
        if (!nb[i].vk) continue;
        for (j = 0; j < i; j++) if (nb[j].vk == nb[i].vk && nb[j].mods == nb[i].mods) break;
        if (j < i) { L("[hotkeys] duplicate key for #%d (already used by #%d) -> ignored", i, j); nb[i].vk = 0; continue; }
        cnt++;
    }
    EnterCriticalSection(&g_hkcs);
    memcpy(g_hk, nb, sizeof g_hk);
    g_hk_ini_on = on; g_hk_ini_qc = qc; g_hk_click_ms = cms; g_hk_qc_ms = qms; g_hk_move = mv; g_hk_sendinput = si;
    g_hk_nbind = cnt; g_hk_file_ok = 1;
    g_click_native = cn; g_ni_hp = ihp; g_ni_cd = icd; g_ni_hp_above = iab; g_ni_hp_h = ihh; g_ni_hp_y = ihy; g_ni_cd_h = ich;
    if ((ihc >> 24) == 0) ihc |= 0xFF000000u;
    if ((icc >> 24) == 0) icc |= 0xFF000000u;
    g_ni_hp_col = ihc; g_ni_cd_col = icc; g_ni_hp_pcol = ipc; g_nat_restyle = 3;
    for (int i = 0; i < g_nhp; i++) g_hp[i].col = 0;   /* re-pick every text colour on the next tick */
    LeaveCriticalSection(&g_hkcs);
    L("[hotkeys] %s: %d bindings, Enabled=%d QuickCast=%d ClickDelayMs=%d QuickCastDelayMs=%d MoveCursor=%d ClickMode=%s", why, cnt, on, qc, cms, qms, mv, cn ? "native" : (si ? "mouse" : "post"));
    L("[native] INI: HpText=%d CooldownText=%d HpFontSize=%.4f HpOffsetY=%.4f HpPosition=%s HpColor=%08X HpPlayerColor=%d CdFontSize=%.4f CdColor=%08X", ihp, icd, ihh, ihy, iab ? "above" : "center", (unsigned)ihc, ipc, ich, (unsigned)icc);
    return cnt;
}
static int hk_ini_conflict(WORD vk, BYTE mods) {
    for (int i = 0; i < HK_NSLOT; i++) if (g_hk[i].vk && g_hk[i].vk == vk && (g_hk[i].mods & 7) == (mods & 7)) return i;
    return -1;
}
static int hk_jass_code(u32 s) {
    if (s >= 8000000u && s < 8000000u + ACT_N * 4096u) {             /* v8.29 action key */
        int a = (int)((s - 8000000u) / 4096u), r = (int)((s - 8000000u) % 4096u);
        EnterCriticalSection(&g_hkcs);
        g_act[a].vk = (WORD)(r & 0xFF); g_act[a].mods = (BYTE)((r >> 8) & 7); g_act[a].qc = 0;
        LeaveCriticalSection(&g_hkcs);
        T("[actions] #%d -> vk %02X mods %d", a, r & 0xFF, (r >> 8) & 7);
        g_hk_last_jass = GetTickCount();
        return 1;
    }
    if (s == 8100000u) { g_cap_res = 0; MemoryBarrier(); g_cap_on = 1; return 1; }
    if (s == 8100001u) { g_cap_on = 0; g_cap_res = 0; return 1; }
    if (s == 8100002u) { g_mouse_poll_armed = BR_CAPTURE; return 1; }
    if (s == 8100003u) { g_hk_last_jass = GetTickCount(); g_mouse_poll_armed = BR_ACTQ; return 1; }
    if (s >= 8200000u && s < 8204096u) {
        int r = (int)(s - 8200000u);
        EnterCriticalSection(&g_hkcs);
        g_conf_res = 1000 + hk_ini_conflict((WORD)(r & 0xFF), (BYTE)((r >> 8) & 7)) + 1;
        LeaveCriticalSection(&g_hkcs);
        g_mouse_poll_armed = BR_CONFLICT;
        return 1;
    }
    switch (s) {
    case 77982: g_hk_tmodal = 0; break;
    case 77983: g_hk_tmodal = 1; break;
    case 77950: g_hk_jass_on = 0; break;
    case 77951: g_hk_jass_on = 1; break;
    case 77960: g_qc_jass_on = 0; break;
    case 77961: g_qc_jass_on = 1; break;
    case 7797:  hk_load("JASS reload 7797"); break;
    case 7798:  g_hk_chat = 0; break;                  /* status / match start: chat closed */
    case 77980: g_hk_modal = 0; break;
    case 77981: g_hk_modal = 1; break;
    case 7799:  g_hk_chat = 0; break;
    case 7801:  if (!g_first_tick_logged) { g_first_tick_logged = 1; L("[timing] first JASS native tick 7801: %lu ms after hooks were installed", GetTickCount() - g_act_tick); }
                nat_tick_entry(); g_hk_last_jass = GetTickCount(); g_mouse_poll_armed = BR_NATSTAT; return 1;   /* v8.14 main-thread tick + status */
    case 78020: g_nat_hp_jass = 0; break;
    case 78021: g_nat_hp_jass = 1; break;
    case 78030: g_nat_cd_jass = 0; break;
    case 78031: g_nat_cd_jass = 1; break;
    case 78040: g_nat_forget_req = 1; hpc_forget(); break;
    default:
        if (s >= 780000 && s <= 784095) { g_hk_imm = (LONG)(s - 780000); break; }
        return 0;
    }
    g_hk_last_jass = GetTickCount();
    g_mouse_poll_armed = BR_HKSTAT;
    return 1;
}
static int hk_active(void) {
    DWORD now = GetTickCount();
    if (g_hk_chat && now - g_hk_chat_t > 30000) g_hk_chat = 0;
    if (!g_hk_ini_on || !g_hk_jass_on || g_hk_modal || g_hk_chat) return 0;
    if (!g_hk_last_jass || now - g_hk_last_jass > 1500) return 0;
    return 1;
}
static BYTE hk_mods_now(void) {
    BYTE m = 0;
    if (GetKeyState(VK_MENU) & 0x8000) m |= 1;
    if (GetKeyState(VK_CONTROL) & 0x8000) m |= 2;
    if (GetKeyState(VK_SHIFT) & 0x8000) m |= 4;
    return m;
}
/* ALT / CTRL must match exactly; SHIFT is required by SHIFT+ bindings, otherwise ignored (shift-queue keeps working) */
static int hk_find(WORD vk, BYTE mods) {
    int i, loose = -1;
    for (i = 0; i < HK_NSLOT; i++) {
        if (g_hk[i].vk != vk || (g_hk[i].mods & 3) != (mods & 3)) continue;
        if (g_hk[i].mods & 4) { if (mods & 4) return i; continue; }
        if (!(mods & 4)) return i;
        if (loose < 0) loose = i;
    }
    return loose;
}
static void hk_push(int i) {
    LONG t = g_hkq_t, nt = (t + 1) % HKQ;
    if (nt == g_hkq_h) return;
    g_hkq[t] = i; MemoryBarrier(); g_hkq_t = nt;
    if (g_hk_ev) SetEvent(g_hk_ev);
}
static int act_active(void) {
    DWORD now = GetTickCount();
    if (g_hk_chat && now - g_hk_chat_t > 30000) g_hk_chat = 0;
    if (!g_hk_jass_on || g_hk_tmodal || g_hk_chat || g_cap_on) return 0;
    if (!g_hk_last_jass || now - g_hk_last_jass > 1500) return 0;
    return 1;
}
static int act_find(WORD vk, BYTE mods) {
    int i, loose = -1;
    for (i = 0; i < ACT_N; i++) {
        if (!g_act[i].vk || g_act[i].vk != vk || (g_act[i].mods & 3) != (mods & 3)) continue;
        if (g_act[i].mods & 4) { if (mods & 4) return i; continue; }
        if (!(mods & 4)) return i;
        if (loose < 0) loose = i;
    }
    return loose;
}
static void act_push(int a) {
    LONG t = g_actq_t, nt = (t + 1) % 16;
    if (nt == g_actq_h) return;
    g_actq[t] = a; MemoryBarrier(); g_actq_t = nt;
    T("[actions] key -> action #%d queued", a);
}
static int is_mod_vk(WORD vk) {
    return vk == VK_SHIFT || vk == VK_CONTROL || vk == VK_MENU || vk == VK_LSHIFT || vk == VK_RSHIFT || vk == VK_LCONTROL ||
           vk == VK_RCONTROL || vk == VK_LMENU || vk == VK_RMENU || vk == VK_LWIN || vk == VK_RWIN;
}
static LRESULT CALLBACK hk_wndproc(HWND h, UINT msg, WPARAM wp, LPARAM lp) {
    if (!g_match_active) return CallWindowProcW(g_hk_oldproc, h, msg, wp, lp);   /* v8.20: inert outside a match */
    if (msg == WM_KEYDOWN || msg == WM_SYSKEYDOWN) {
        WORD vk = (WORD)(wp & 0xFF);
        if (!(lp & HK_MARK)) {
            int rep = (lp & ((LPARAM)1 << 30)) != 0, i;
            if (g_cap_on && !is_mod_vk(vk)) {                       /* v8.29: F5 editor waits for a key -> capture + swallow */
                if (!rep) { g_cap_res = (LONG)(vk | ((LONG)hk_mods_now() << 8)); MemoryBarrier(); g_cap_on = 0; L("[actions] captured vk %02X mods %d", vk, hk_mods_now()); }
                g_hk_eaten[vk] = 1;
                g_hk_eat_char = MapVirtualKeyW(vk, MAPVK_VK_TO_CHAR) != 0;
                return 0;
            }
            if (vk == VK_F5 && !(hk_mods_now() & 3) && g_hk_last_jass && GetTickCount() - g_hk_last_jass <= 1500) {
                /* v8.29: OSKEY_F5 never reaches JASS on 1.31.1 -> the DLL catches F5 and queues action 8 (open / close the F5 editor) */
                if (!rep) act_push(8);
                g_hk_eaten[vk] = 1; g_hk_eat_char = 0;
                return 0;
            }
            if (g_hk_chat) g_hk_chat_t = GetTickCount();
            if (vk == VK_RETURN && !rep) { if (!g_hk_tmodal && g_hk_last_jass && GetTickCount() - g_hk_last_jass <= 1500) { g_hk_chat = !g_hk_chat; g_hk_chat_t = GetTickCount(); } }
            else if (vk == VK_ESCAPE) g_hk_chat = 0;
            else if (hk_active()) {
                EnterCriticalSection(&g_hkcs);
                i = hk_find(vk, hk_mods_now());
                LeaveCriticalSection(&g_hkcs);
                if (i >= 0) {
                    if (!rep) hk_push(i);
                    g_hk_eaten[vk] = 1;
                    g_hk_eat_char = MapVirtualKeyW(vk, MAPVK_VK_TO_CHAR) != 0;
                    return 0;
                }
            }
            if (vk != VK_RETURN && vk != VK_ESCAPE && act_active()) {   /* v8.29: F5 action keys */
                EnterCriticalSection(&g_hkcs);
                i = act_find(vk, hk_mods_now());
                LeaveCriticalSection(&g_hkcs);
                if (i >= 0) {
                    if (!rep) act_push(i);
                    g_hk_eaten[vk] = 1;
                    g_hk_eat_char = MapVirtualKeyW(vk, MAPVK_VK_TO_CHAR) != 0;
                    return 0;
                }
            }
            g_hk_eat_char = 0;
        }
    } else if (msg == WM_KEYUP || msg == WM_SYSKEYUP) {
        WORD vk = (WORD)(wp & 0xFF);
        if (!(lp & HK_MARK) && g_hk_eaten[vk]) { g_hk_eaten[vk] = 0; return 0; }
    } else if (msg == WM_CHAR || msg == WM_SYSCHAR) {
        if (g_hk_eat_char) { g_hk_eat_char = 0; return 0; }
    } else if (msg == WM_XBUTTONDOWN || msg == WM_XBUTTONUP) {
        WORD vk = HIWORD(wp) == XBUTTON1 ? VK_XBUTTON1 : VK_XBUTTON2;
        if (msg == WM_XBUTTONUP) { if (g_hk_eaten[vk]) { g_hk_eaten[vk] = 0; return TRUE; } }
        else if (g_cap_on) { g_cap_res = (LONG)(vk | ((LONG)hk_mods_now() << 8)); MemoryBarrier(); g_cap_on = 0; g_hk_eaten[vk] = 1; return TRUE; }
        else {
            int i = -1;
            if (hk_active()) {
                EnterCriticalSection(&g_hkcs);
                i = hk_find(vk, hk_mods_now());
                LeaveCriticalSection(&g_hkcs);
                if (i >= 0) { hk_push(i); g_hk_eaten[vk] = 1; return TRUE; }
            }
            if (act_active()) {
                EnterCriticalSection(&g_hkcs);
                i = act_find(vk, hk_mods_now());
                LeaveCriticalSection(&g_hkcs);
                if (i >= 0) { act_push(i); g_hk_eaten[vk] = 1; return TRUE; }
            }
        }
    }
    return CallWindowProcW(g_hk_oldproc, h, msg, wp, lp);
}
static void hk_lclick(HWND h, int x, int y) {
    if (g_hk_sendinput) {
        INPUT in[2]; memset(in, 0, sizeof in);
        in[0].type = in[1].type = INPUT_MOUSE;
        in[0].mi.dwFlags = MOUSEEVENTF_LEFTDOWN; in[1].mi.dwFlags = MOUSEEVENTF_LEFTUP;
        SendInput(2, in, sizeof(INPUT));
    } else {
        PostMessageW(h, WM_MOUSEMOVE, 0, MAKELPARAM(x, y));
        PostMessageW(h, WM_LBUTTONDOWN, MK_LBUTTON, MAKELPARAM(x, y));
        PostMessageW(h, WM_LBUTTONUP, 0, MAKELPARAM(x, y));
    }
}
static void hk_fire(int code) {
    HWND h = g_hk_hwnd; RECT rc; POINT cur, cl; int W, H, qc, move, cms, qms;
    int i = code & 0xFF, qc_only = (code & 0x800) != 0, force_mouse = (code & 0x400) != 0;
    if (!h || GetForegroundWindow() != h || !GetClientRect(h, &rc)) return;
    W = rc.right - rc.left; H = rc.bottom - rc.top;
    if (W <= 0 || H <= 0 || !GetCursorPos(&cur)) return;
    cl = cur; ScreenToClient(h, &cl);
    EnterCriticalSection(&g_hkcs);
    qc = g_hk_ini_qc && g_qc_jass_on && i >= 0 && i < HK_NSLOT && g_hk[i].qc;
    move = g_hk_move || g_hk_sendinput; cms = g_hk_click_ms; qms = g_hk_qc_ms;
    LeaveCriticalSection(&g_hkcs);
    if (qc_only) goto quickcast;
    if (i < 12 && qc && ((g_hk_imm >> i) & 1)) qc = 0;          /* no-target skill: the button click already casts it */
    if (!force_mouse && nat_feature_click() && (i < 12 || n_invbtn)) {
        /* v8.14: CSimpleButton::Click(1) on the main thread at the next JASS tick (<= 30 ms), no cursor warp */
        if (!nat_push(i | (qc ? 0x100 : 0))) T("[hotkeys] native queue full, slot %d dropped", i);
        return;
    }
    if (i < 12) {
        double ux = CC_X0 + ((i % 4) + 0.5) * ((CC_X1 - CC_X0) / 4.0);
        double uy = CC_YT - ((i / 4) + 0.5) * ((CC_YT - CC_YB) / 3.0);
        int sx = (int)((double)W * 0.5 + (ux - 0.4) * (double)H / 0.6 + 0.5);
        int sy = (int)((double)H * (1.0 - uy / 0.6) + 0.5);
        if (move) { POINT sp; sp.x = sx; sp.y = sy; ClientToScreen(h, &sp); SetCursorPos(sp.x, sp.y); }
        hk_lclick(h, sx, sy);
        if (move) { Sleep((DWORD)cms); SetCursorPos(cur.x, cur.y); PostMessageW(h, WM_MOUSEMOVE, 0, MAKELPARAM(cl.x, cl.y)); }
        T("[hotkeys] slot %d -> click %d,%d (client %dx%d) qc=%d", i, sx, sy, W, H, qc);
    } else {
        static const WORD vk[6] = { VK_NUMPAD7, VK_NUMPAD8, VK_NUMPAD4, VK_NUMPAD5, VK_NUMPAD1, VK_NUMPAD2 };
        int p = i - 12;
        UINT sc = MapVirtualKeyW(vk[p], MAPVK_VK_TO_VSC);
        LPARAM dn = 1 | ((LPARAM)sc << 16) | HK_MARK, up = dn | ((LPARAM)1 << 30) | ((LPARAM)1 << 31);
        PostMessageW(h, WM_KEYDOWN, vk[p], dn);
        PostMessageW(h, WM_KEYUP, vk[p], up);
        T("[hotkeys] item %d -> numpad vk %02X qc=%d", p, vk[p], qc);
    }
quickcast:
    if (qc) {
        Sleep((DWORD)qms);
        if (GetForegroundWindow() != h || !GetCursorPos(&cur)) return;
        cl = cur; ScreenToClient(h, &cl);
        if (cl.x < 0 || cl.y < 0 || cl.x >= W || cl.y >= H) return;
        hk_lclick(h, cl.x, cl.y);
    }
}
static void hk_try_subclass(void) {
    HWND h; DWORD pid = 0; RECT rc;
    if (g_hk_hwnd && !IsWindow(g_hk_hwnd)) { g_hk_hwnd = NULL; g_hk_oldproc = NULL; }
    if (g_hk_hwnd || !g_hk_last_jass || GetTickCount() - g_hk_last_jass > 1500) return;
    h = GetForegroundWindow();
    if (!h) return;
    GetWindowThreadProcessId(h, &pid);
    if (pid != GetCurrentProcessId() || GetWindow(h, GW_OWNER) || !GetClientRect(h, &rc) || rc.right < 320 || rc.bottom < 240) return;
    g_hk_oldproc = (WNDPROC)SetWindowLongPtrW(h, GWLP_WNDPROC, (LONG_PTR)hk_wndproc);
    if (g_hk_oldproc) { g_hk_hwnd = h; L("[hotkeys] window %p subclassed (client %ldx%ld)", (void *)h, rc.right, rc.bottom); }
}
static volatile LONG g_quit;   /* v8.20: 1 = hotkey thread must exit (match ended / unloading) */
static DWORD WINAPI hk_thread(LPVOID unused) {
    (void)unused;
    for (;;) {
        WaitForSingleObject(g_hk_ev, 200);
        if (g_quit) return 0;
        if (!g_match_active) {           /* v8.19: Main Menu / Custom Game -> hotkey thread stays idle */
            while (g_hkq_h != g_hkq_t) { MemoryBarrier(); g_hkq_h = (g_hkq_h + 1) % HKQ; }
            continue;
        }
        hk_try_subclass();
        while (g_hkq_h != g_hkq_t) {
            int i = (int)g_hkq[g_hkq_h];
            MemoryBarrier();
            g_hkq_h = (g_hkq_h + 1) % HKQ;
            hk_fire(i);
        }
    }
    return 0;
}

/* ================= v8.53 hidden-item drop scanner (DLL side) ================= */
#include "wc3_dropscan.h"
static volatile LONG g_ds_status;     /* 0 idle, 1 parsing, 2 ready, 3 unreadable, 4 ready-empty */
static ds_record *g_ds_recs;
static volatile LONG g_ds_count;
static volatile LONG g_ds_cursor;
static HANDLE g_ds_th;
static volatile LONG g_ds_started;
static char g_ds_method = 'X';
typedef DWORD (WINAPI *gfpnbh_t)(HANDLE, LPWSTR, DWORD, DWORD);
static void scpy_ds(char *d, const char *s, size_t n){ size_t i=0; if(!n) return; for(; s[i] && i<n-1; i++) d[i]=s[i]; d[i]=0; }
static void ds_wcpy(wchar_t *d, const wchar_t *s, int n){ int i=0; if(n<=0) return; for(; s[i] && i<n-1; i++) d[i]=s[i]; d[i]=0; }
static int ds_win_read(void *ctx, unsigned long long off, void *dst, unsigned n){
    HANDLE h = (HANDLE)ctx; unsigned char *p = (unsigned char*)dst;
    while (n){
        OVERLAPPED ov; DWORD want = n > 0x400000 ? 0x400000 : n, got = 0;
        memset(&ov, 0, sizeof ov); ov.Offset = (DWORD)off; ov.OffsetHigh = (DWORD)(off >> 32);
        if (!ReadFile(h, p, want, &got, &ov) || got == 0) return 1;
        p += got; off += got; n -= got;
    }
    return 0;
}
static int ds_path_ext(const wchar_t *p){   /* 1 = .w3x/.w3m map, 2 = .w3n campaign, 0 = other */
    const wchar_t *dot = wcsrchr(p, L'.');
    if (!dot) return 0;
    if (_wcsicmp(dot, L".w3x")==0 || _wcsicmp(dot, L".w3m")==0) return 1;
    if (_wcsicmp(dot, L".w3n")==0) return 2;
    return 0;
}
#define DS_MAXCAND 24
static wchar_t g_ds_cand[DS_MAXCAND][MAX_PATH]; static char g_ds_cand_m[DS_MAXCAND]; static int g_ds_ncand;
static void ds_cand_add(const wchar_t *p, char method){
    int k; const wchar_t *q = p;
    if (!p || !p[0] || !ds_path_ext(p) || g_ds_ncand >= DS_MAXCAND) return;
    if (wcsncmp(q, L"\\\\?\\", 4) == 0) q += 4;
    if (wcslen(q) >= MAX_PATH) return;
    for (k = 0; k < g_ds_ncand; k++) if (_wcsicmp(g_ds_cand[k], q) == 0) return;
    ds_wcpy(g_ds_cand[g_ds_ncand], q, MAX_PATH); g_ds_cand_m[g_ds_ncand] = method; g_ds_ncand++;
}
static void ds_find_handles(void){
    static gfpnbh_t gf; static int tried; DWORD_PTR hv;
    if (!tried){ tried=1; { HMODULE k=GetModuleHandleW(L"kernel32.dll"); gf = k ? (gfpnbh_t)(void*)GetProcAddress(k, "GetFinalPathNameByHandleW") : NULL; } }
    if (!gf) return;
    for (hv = 4; hv < 0x10000; hv += 4){
        HANDLE h = (HANDLE)hv; wchar_t p[1024]; DWORD n;
        if (GetFileType(h) != FILE_TYPE_DISK) continue;
        n = gf(h, p, 1023, 0);
        if (n == 0 || n >= 1023) continue;
        ds_cand_add(p, ds_path_ext(p) == 2 ? 'N' : 'A');
    }
}
static void ds_find_cmdline(void){
    wchar_t out[MAX_PATH]; const wchar_t *cl = GetCommandLineW(); const wchar_t *q;
    if (!cl) return;
    q = wcsstr(cl, L"-loadfile"); if (!q) return;
    q += 9; while (*q==L' '||*q==L'\t') q++;
    if (*q==L'"'){ const wchar_t *e; q++; e=wcschr(q, L'"'); if(!e) return; { int len=(int)(e-q), i; if(len<=0||len>=MAX_PATH) return; for(i=0;i<len;i++) out[i]=q[i]; out[len]=0; } }
    else { int i=0; while (q[i] && q[i]!=L' ' && i<MAX_PATH-1){ out[i]=q[i]; i++; } out[i]=0; if(i==0) return; }
    if (out[0] && out[1] != L':' && out[0] != L'\\'){   /* relative to the game root (x86\..) */
        wchar_t full[MAX_PATH], *sl; GetModuleFileNameW(NULL, full, MAX_PATH);
        sl = wcsrchr(full, L'\\'); if (sl) *sl = 0; sl = wcsrchr(full, L'\\'); if (sl) *sl = 0;
        if (wcslen(full) + wcslen(out) + 2 < MAX_PATH){ wcscat(full, L"\\"); wcscat(full, out); ds_cand_add(full, 'B'); }
        GetModuleFileNameW(NULL, full, MAX_PATH); sl = wcsrchr(full, L'\\'); if (sl) *sl = 0;
        if (wcslen(full) + wcslen(out) + 2 < MAX_PATH){ wcscat(full, L"\\"); wcscat(full, out); ds_cand_add(full, 'B'); }
    } else ds_cand_add(out, 'B');
}
static void ds_scan_dir(const wchar_t *dir){
    wchar_t pat[MAX_PATH]; WIN32_FIND_DATAW fd; HANDLE fh;
    if (wcslen(dir) + 8 >= MAX_PATH) return;
    _snwprintf(pat, MAX_PATH - 1, L"%ls\\*.w3n", dir); pat[MAX_PATH - 1] = 0;
    fh = FindFirstFileW(pat, &fd); if (fh == INVALID_HANDLE_VALUE) return;
    do { wchar_t full[MAX_PATH]; if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
         if (wcslen(dir) + wcslen(fd.cFileName) + 2 >= MAX_PATH) continue;
         _snwprintf(full, MAX_PATH - 1, L"%ls\\%ls", dir, fd.cFileName); full[MAX_PATH - 1] = 0; ds_cand_add(full, 'C');
    } while (FindNextFileW(fh, &fd));
    FindClose(fh);
}
static void ds_find_campaign_dirs(void){
    typedef HRESULT (WINAPI *sgkfp2_t)(const GUID *, DWORD, HANDLE, PWSTR *);
    static const GUID docs_id = {0xFDD39AD0, 0x238F, 0x46AF, {0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7}};
    wchar_t d[MAX_PATH], *sl; HMODULE sh = LoadLibraryW(L"shell32.dll");
    if (sh){ sgkfp2_t f = (sgkfp2_t)(void*)GetProcAddress(sh, "SHGetKnownFolderPath"); PWSTR p = NULL;
        if (f && f(&docs_id, 0, NULL, &p) == S_OK && p){ if (wcslen(p) + 32 < MAX_PATH){ _snwprintf(d, MAX_PATH - 1, L"%ls\\Warcraft III\\Campaigns", p); d[MAX_PATH-1]=0; ds_scan_dir(d); }
            { HMODULE ole = LoadLibraryW(L"ole32.dll"); typedef void (WINAPI *ctf_t)(LPVOID); ctf_t ctf = ole ? (ctf_t)(void*)GetProcAddress(ole, "CoTaskMemFree") : NULL; if (ctf) ctf(p); } } }
    GetModuleFileNameW(NULL, d, MAX_PATH); sl = wcsrchr(d, L'\\'); if (sl) *sl = 0;
    if (wcslen(d) + 12 < MAX_PATH){ wchar_t x[MAX_PATH]; _snwprintf(x, MAX_PATH - 1, L"%ls\\Campaigns", d); x[MAX_PATH-1]=0; ds_scan_dir(x); }
    sl = wcsrchr(d, L'\\'); if (sl){ *sl = 0; if (wcslen(d) + 12 < MAX_PATH){ wchar_t x[MAX_PATH]; _snwprintf(x, MAX_PATH - 1, L"%ls\\Campaigns", d); x[MAX_PATH-1]=0; ds_scan_dir(x); } }
}
/* v8.56 map fingerprint sent by JASS before 7826000 (initial playable area + start location 0) */
static ds_fp g_ds_want; static volatile LONG g_ds_fp_ok; static int g_ds_slot = -1, g_ds_nb; static long g_ds_acc;
static double g_ds_slots[6]; static int g_ds_slotset[6];
static volatile LONG g_ds_gen;
static char g_ds_chosen[260];
static int ds_try_candidate(int k, const ds_fp *want, char **j, size_t *n){
    HANDLE h = CreateFileW(g_ds_cand[k], GENERIC_READ, FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    LARGE_INTEGER sz; ds_reader r; int rc, kind = ds_path_ext(g_ds_cand[k]);
    *j = NULL; *n = 0;
    if (h == INVALID_HANDLE_VALUE){ L("[dropscan] cand %d (%c) cannot open (err %lu)", k, g_ds_cand_m[k], GetLastError()); return 1; }
    if (!GetFileSizeEx(h, &sz) || sz.QuadPart <= 0){ CloseHandle(h); return 1; }
    r.read = ds_win_read; r.ctx = (void*)h; r.base = 0; r.size = (unsigned long long)sz.QuadPart;
    if (kind == 2){
        int nm = 0, nmt = 0;
        if (!want->have_bounds){ CloseHandle(h); L("[dropscan] cand %d (%c) campaign but no map fingerprint from JASS -> skip", k, g_ds_cand_m[k]); return 1; }
        rc = ds_campaign_pick_j(&r, want, j, n, g_ds_chosen, sizeof g_ds_chosen, &nm, &nmt);
        L("[dropscan] cand %d (%c) campaign %ls: %d maps, %d match -> rc=%d chapter '%s'", k, g_ds_cand_m[k], wcsrchr(g_ds_cand[k], L'\\') ? wcsrchr(g_ds_cand[k], L'\\') + 1 : g_ds_cand[k], nm, nmt, rc, g_ds_chosen);
    } else {
        ds_fp fp; rc = ds_archive_read_j(&r, j, n, &fp);
        if (rc == 0 && want->have_bounds && !ds_fp_match(&fp, want)){
            L("[dropscan] cand %d (%c) map %ls: fingerprint mismatch (map %.0f,%.0f..%.0f,%.0f) -> not the map being played", k, g_ds_cand_m[k], wcsrchr(g_ds_cand[k], L'\\') ? wcsrchr(g_ds_cand[k], L'\\') + 1 : g_ds_cand[k], fp.minx, fp.miny, fp.maxx, fp.maxy);
            free(*j); *j = NULL; *n = 0; rc = 70;
        } else if (rc) L("[dropscan] cand %d (%c) war3map.j extract rc=%d", k, g_ds_cand_m[k], rc);
        else { char nm[260]; WideCharToMultiByte(CP_UTF8, 0, wcsrchr(g_ds_cand[k], L'\\') ? wcsrchr(g_ds_cand[k], L'\\') + 1 : g_ds_cand[k], -1, nm, sizeof nm, NULL, NULL); scpy_ds(g_ds_chosen, nm, sizeof g_ds_chosen); }
    }
    CloseHandle(h);
    return rc;
}
static DWORD WINAPI ds_worker(LPVOID param){
    LONG gen = (LONG)(LONG_PTR)param; char *j = NULL; size_t n = 0; ds_record *recs = NULL;
    int cnt = 0, nf = 0, ns = 0, rc = 1, k, used = -1; ds_fp want; DWORD t0 = GetTickCount();
    want = g_ds_want; if (!g_ds_fp_ok) memset(&want, 0, sizeof want);
    g_ds_ncand = 0; g_ds_chosen[0] = 0;
    ds_find_handles();
    ds_find_cmdline();
    if (want.have_bounds) ds_find_campaign_dirs();   /* save loaded from the menu: campaign file may not be open */
    if (want.have_bounds) L("[dropscan] fingerprint %.0f,%.0f..%.0f,%.0f start0 %s%.0f,%.0f; %d candidate file(s)", want.minx, want.miny, want.maxx, want.maxy, want.have_start ? "" : "(none) ", want.sx, want.sy, g_ds_ncand);
    else L("[dropscan] no fingerprint from JASS; %d candidate file(s)", g_ds_ncand);
    /* open .w3x/.w3m handles first, then open .w3n, then -loadfile, then campaign folders */
    { static const char order[4] = {'A','N','B','C'}; int o;
      for (o = 0; o < 4 && used < 0; o++) for (k = 0; k < g_ds_ncand && used < 0; k++){
          if (g_ds_cand_m[k] != order[o]) continue;
          if (ds_try_candidate(k, &want, &j, &n) == 0) used = k;
      } }
    if (used < 0){
        if (gen == g_ds_gen){ g_ds_method = 'X'; g_ds_status = 3; }
        L("[dropscan] map not found among %d candidate(s) -> unreadable (%lu ms)", g_ds_ncand, GetTickCount() - t0); return 0;
    }
    rc = ds_parse_j(j, n, &recs, &cnt, &nf, &ns); free(j);
    if (rc){ if (recs) ds_free(recs); if (gen == g_ds_gen) g_ds_status = 3; L("[dropscan] parse rc=%d -> unreadable", rc); return 0; }
    if (gen != g_ds_gen){ ds_free(recs); L("[dropscan] result dropped (match changed while scanning)"); return 0; }
    g_ds_method = g_ds_cand_m[used];
    g_ds_recs = recs; MemoryBarrier(); g_ds_count = cnt; MemoryBarrier();
    g_ds_status = (cnt > 0) ? 2 : 4;
    L("[dropscan] method=%c ok: map '%s' fns=%d sources=%d exact=%d (%lu ms)", g_ds_method, g_ds_chosen, nf, ns, cnt, GetTickCount() - t0);
    return 0;
}
static void ds_start(void){
    if (InterlockedCompareExchange(&g_ds_started, 1, 0) != 0) return;
    if (g_ds_th){ CloseHandle(g_ds_th); g_ds_th = NULL; }
    g_ds_cursor = 0; g_ds_status = 1; MemoryBarrier();
    g_ds_th = CreateThread(NULL, 0, ds_worker, (LPVOID)(LONG_PTR)g_ds_gen, 0, NULL);
    if (!g_ds_th){ g_ds_status = 3; }
}
static void crash_rearm(void);   /* v8.56b */
static void crash_unarm(void);   /* v8.56b: go VEH truoc khi DLL unload */
static void ds_match_begin(void){ InterlockedIncrement(&g_ds_gen); g_ds_started=0; g_ds_status=0; g_ds_cursor=0; g_ds_count=0; g_ds_method='X'; g_ds_fp_ok=0; g_ds_slot=-1; }
static void ds_end(void){
    InterlockedIncrement(&g_ds_gen);
    if (g_ds_th){ if (WaitForSingleObject(g_ds_th, 3000) != WAIT_OBJECT_0) L("[dropscan] worker still busy at match end (result will be discarded)"); CloseHandle(g_ds_th); g_ds_th = NULL; }
    if (g_ds_recs){ ds_record *r = g_ds_recs; g_ds_count = 0; g_ds_recs = NULL; MemoryBarrier(); ds_free(r); }
    g_ds_count=0; g_ds_cursor=0; g_ds_status=0; g_ds_started=0; g_ds_fp_ok=0;
}
/* JASS -> DLL fingerprint: 7826100 reset, 7826101..106 select slot, 7826200+b push byte (3 bytes, value + 2^23), 7826110 commit */
static u32 ds_fp_code(u32 code){
    /* v8.56: lan doc truoc loi (status 3) -> cho phep 7826000 chay lai voi dau van tay moi */
    if (code == 7826100 && g_ds_status == 3 && (!g_ds_th || WaitForSingleObject(g_ds_th, 0) == WAIT_OBJECT_0)) g_ds_started = 0;
    if (code == 7826100){ int i; for (i = 0; i < 6; i++){ g_ds_slotset[i] = 0; g_ds_slots[i] = 0; } g_ds_slot = -1; g_ds_fp_ok = 0; return 1u; }
    if (code >= 7826101 && code <= 7826106){ g_ds_slot = (int)(code - 7826101); g_ds_acc = 0; g_ds_nb = 0; return 1u; }
    if (code >= 7826200 && code <= 7826455){
        if (g_ds_slot < 0) return 0u;
        g_ds_acc = g_ds_acc * 256 + (long)(code - 7826200); g_ds_nb++;
        if (g_ds_nb == 3){ g_ds_slots[g_ds_slot] = (double)(g_ds_acc - 8388608L); g_ds_slotset[g_ds_slot] = 1; g_ds_slot = -1; }
        return 1u;
    }
    if (code == 7826110){
        ds_fp f; memset(&f, 0, sizeof f);
        if (g_ds_slotset[0] && g_ds_slotset[1] && g_ds_slotset[2] && g_ds_slotset[3]){ f.have_bounds = 1; f.minx = g_ds_slots[0]; f.miny = g_ds_slots[1]; f.maxx = g_ds_slots[2]; f.maxy = g_ds_slots[3]; }
        if (g_ds_slotset[4] && g_ds_slotset[5]){ f.have_start = 1; f.sx = g_ds_slots[4]; f.sy = g_ds_slots[5]; }
        if (g_ds_started && g_ds_status == 1) return 0u;   /* worker already running with the old value */
        g_ds_want = f; MemoryBarrier(); g_ds_fp_ok = f.have_bounds; return (u32)f.have_bounds;
    }
    return 0u;
}
static u32 ds_fourcc(const char *r){ return ((u32)(unsigned char)r[0]<<24)|((u32)(unsigned char)r[1]<<16)|((u32)(unsigned char)r[2]<<8)|(u32)(unsigned char)r[3]; }
static u32 ds_bridge(u32 code){
    LONG c = g_ds_cursor, n = g_ds_count, st = g_ds_status;
    if (code >= 7826100) return ds_fp_code(code);
    switch (code){
        case 7826000: ds_start(); return (u32)g_ds_status;
        case 7826001: return (u32)st;
        case 7826002: return (st==2||st==4) ? (u32)n : 0u;
        case 7826003: g_ds_cursor = 0; return 0u;
        case 7826019: if (c+1 <= n) g_ds_cursor = c+1; return (u32)g_ds_cursor;
        case 7826020: return (u32)(unsigned char)g_ds_method;
        default: break;
    }
    if ((st != 2 && st != 4) || !g_ds_recs || c < 0 || c >= n) return 0u;
    {
        ds_record *e = &g_ds_recs[c];
        switch (code){
            case 7826010: return ds_fourcc(e->src_raw);
            case 7826011: return (u32)(int)(e->x < 0 ? e->x - 0.5f : e->x + 0.5f);
            case 7826012: return (u32)(int)(e->y < 0 ? e->y - 0.5f : e->y + 0.5f);
            case 7826013: return ds_fourcc(e->item_raw);
            case 7826014: return (u32)e->chance_permille;
            case 7826015: return (e->src_type=='d') ? 1u : 2u;
            default: break;
        }
    }
    return 0u;
}
/* ================= end v8.53 hidden-item drop scanner ================= */

static u32 bridge_query(LONG mode) {
    POINT pt; int W = 0, H = 0;
    if (mode >= 7826000 && mode <= 7826499) return ds_bridge((u32)mode);   /* v8.56: + fingerprint codes */
    if (mode == BR_PING) return 8500;
    if (mode == BR_RCARD) return rcard_poll();
    if (mode == BR_LCARD) return lcard_poll();
    if (mode == BR_HKSTAT) return g_hk_file_ok ? (u32)(1000 + g_hk_nbind) : 999u;   /* v8.13 hotkeys status */
    if (mode == BR_NATSTAT) return nat_status();
    if (mode == BR_CAPTURE) { LONG r = g_cap_res; if (!r) return 0; g_cap_res = 0; return BR_FLAG | (u32)(r & 0xFFFF); }   /* v8.29 */
    if (mode == BR_ACTQ) {
        if (g_actq_h == g_actq_t) return 0;
        LONG a = g_actq[g_actq_h]; MemoryBarrier(); g_actq_h = (g_actq_h + 1) % 16;
        return BR_FLAG | (u32)a;
    }
    if (mode == BR_CONFLICT) return (u32)g_conf_res;                                      /* v8.14 native status */
    if (mode == BR_PRICE) return g_price_val >= 0 ? (BR_FLAG | (u32)(g_price_val > 0x3FFFFFFF ? 0x3FFFFFFF : g_price_val)) : 0u;   /* v8.22 */
    if (mode == BR_ASPECT) {
        if (!game_client(NULL, &W, &H)) return 0;
        double a = (double)W / (double)H * 10000.0;
        if (a < 1.0) a = 1.0;
        if (a > 1000000.0) a = 1000000.0;
        return BR_FLAG | (u32)(a + 0.5);
    }
    if (mode != BR_CURSOR || !game_client(&pt, &W, &H)) return 0;
    double ui_y = 0.6 * (1.0 - (double)pt.y / (double)H);
    double ui_x = 0.4 + (((double)pt.x - (double)W * 0.5) / (double)H) * 0.6;
    u32 l = (GetAsyncKeyState(VK_LBUTTON) & 0x8000) ? 1u : 0u;
    return BR_FLAG | (l << 28) | (clamp_q((ui_x + 1.0) * 5000.0) << 14) | clamp_q(ui_y * 20000.0);
}

/* v5: JASS asks (UnitDropItemSlot(null, null, 7780 + p), local player only) to press the native inventory
   hotkey of native slot p, so WC3 itself opens the targeting cursor for point/unit-target items. */
static int send_numpad(int p) {
    static const WORD vk[6] = { VK_NUMPAD7, VK_NUMPAD8, VK_NUMPAD4, VK_NUMPAD5, VK_NUMPAD1, VK_NUMPAD2 };
    if (p < 0 || p > 5) return 0;
    HWND hwnd = GetForegroundWindow(); DWORD pid = 0;
    if (!hwnd) return 0;
    GetWindowThreadProcessId(hwnd, &pid);
    if (pid != GetCurrentProcessId()) { L("[numpad] game window not in foreground -> skipped slot %d", p); return 0; }
    UINT sc = MapVirtualKeyW(vk[p], MAPVK_VK_TO_VSC);
    LPARAM dn = 1 | ((LPARAM)sc << 16), up = dn | ((LPARAM)1 << 30) | ((LPARAM)1 << 31);
    BOOL a = PostMessageW(hwnd, WM_KEYDOWN, vk[p], dn);
    BOOL b = PostMessageW(hwnd, WM_KEYUP, vk[p], up);
    L("[numpad] slot %d -> vk %02X (%s)", p, vk[p], (a && b) ? "posted" : "PostMessage failed");
    return (a && b) ? 1 : 0;
}

/* ------------------------------------------------------------------ hooks (all __cdecl) */
#define SYNC() do { if (g_pending_reset) { g_pending_reset = 0; reset_state_ex("new native table = new game", 0); } } while (0)
static u32 CD h_UnitInventorySize(u32 u) { SYNC();
    if (!u) {
        LONG m = g_mouse_poll_armed;
        if (!m) return 0;
        if (m == 1) return mouse_poll();
        g_mouse_poll_armed = 0;           /* v8.5: one-shot cursor bridge answer */
        return bridge_query(m);
    }
    u32 r = O1(N_UnitInventorySize, u);
    if (r == 6) return 6 + EXT;  /* v6: no state change here (called from local UI code) - self-heal runs from a synced timer */
    return r; }
static u32 CD h_UnitItemInSlot(u32 u, u32 s) { SYNC();
    if ((int)s == -18018) { reset_state("blizzard.j signal"); return 0; }
    if ((int)s == -18019) { extra_tick(); heal_all(); return 0; }
    if ((int)s == -18024) { extra_probe(u); return 0; } /* synced save recovery */
    if ((int)s == -18022 || (int)s == -18023) {                             /* v7.3: F7 Tien ich - kho phu cong chi so OFF / ON (dong bo) */
        int on = ((int)s == -18023);
        if (on != g_ext_stats_on) {
            g_ext_stats_on = on;
            L("[extstats] extended-slot stats %s", on ? "ON" : "OFF");
            extra_toggle();
            heal_all();   /* OFF: go ability/chi so cua o 6..13 ; ON: ap dung lai cho do dang nam o 6..13 */
            cap_toggle_all(on);   /* v8.22: hieu ung trigger cua map (ability / chi so goc) theo cung cong tac */
        }
        return 0;
    }
    if ((int)s == -18021) {                                                /* v6: -invlog chat dump */
        if (u) { L("[dump] u=%08X type=%08X", u, O1(N_GetUnitTypeId, u)); ventry *de = vfind(u);
            extra_dump(u, de);
            for (int k = 0; k < 6; k++) { u32 it = O2(N_UnitItemInSlot, u, k); if (it) log_item("NAT", u, it, k); }
            for (int k = 0; k < EXT; k++) if (vslot_valid(de, k)) log_item("EXT", u, de->item[k], k + 6); }
        return 0;
    }
    if (s < 6 || s >= 6 + EXT) return O2(N_UnitItemInSlot, u, s);
    ventry *e = vfind(u); return vslot_valid(e, s - 6) ? e->item[s - 6] : 0;
}
static u32 CD h_UnitHasItem(u32 u, u32 it) { SYNC();
    if (B2(N_UnitHasItem, u, it)) return 1;
    int s; ventry *e = vowner(it, &s); return (e && e->unit == u && vslot_valid(e, s)) ? 1 : 0;
}
static u32 CD h_UnitAddItem(u32 u, u32 it) { SYNC();
    int s; ventry *o = vowner(it, &s);
    if (o) {
        if (o->unit == u) return 1;
        if (!unstash(o->unit, o, s, 1)) return 0;  /* moving between units */
    }
    u32 r = B2(N_UnitAddItem, u, it);
    if (r || !it || !ext_unit(u) || !phys_full(u) || powerup(it)) { sync_unit_abils(u); return r; }
    ventry *e = vget(u); extra_init(e); int f = vfree(e);
    if (f < 0) return r;
    return extra_store(u, e, f, it);
}
static u32 CD h_UnitAddItemById(u32 u, u32 id) { SYNC();
    /* the original creates the item at the unit's feet and returns null when the 6 slots are full */
    if (!ext_unit(u) || !phys_full(u)) return O2(N_UnitAddItemById, u, id);
    ventry *e = vget(u); extra_init(e); int f = vfree(e);
    if (f < 0) return O2(N_UnitAddItemById, u, id);
    u32 it = create_item(id, UX(u), UY(u)); if (!it) return 0;
    if (powerup(it)) { B2(N_UnitAddItem, u, it); return it; }
    return extra_store(u, e, f, it) ? it : 0;
}
static u32 CD h_UnitAddItemToSlotById(u32 u, u32 id, u32 s) { SYNC();
    if (s < 6 || s >= 6 + EXT || !ext_unit(u)) return B3(N_UnitAddItemToSlotById, u, id, s);
    ventry *e = vget(u); extra_init(e);
    if (!e || vslot_valid(e, s - 6)) return 0;
    u32 it = create_item(id, UX(u), UY(u)); if (!it) return 0;
    if (!extra_store(u, e, s - 6, it)) { O1(N_RemoveItem, it); return 0; }   /* v8.31: no stray item on the ground */
    return 1;
}
static u32 CD h_UnitRemoveItem(u32 u, u32 it) { SYNC();
    extra_probe(u);
    int s; ventry *e = vowner(it, &s);
    if (e && e->unit == u) { unstash(u, e, s, 1); return 0; }
    O2(N_UnitRemoveItem, u, it);
    sync_unit_abils(u);
    return 0;
}
static u32 CD h_UnitRemoveItemFromSlot(u32 u, u32 s) { SYNC();
    if (s < 6 || s >= 6 + EXT) { u32 r = O2(N_UnitRemoveItemFromSlot, u, s); sync_unit_abils(u); return r; }
    extra_probe(u);
    ventry *e = vfind(u); if (!vslot_valid(e, s - 6)) return 0;
    return unstash(u, e, s - 6, 1);
}
static u32 CD h_UnitDropItemSlot(u32 u, u32 it, u32 s) { SYNC();
    if (u && !it && s >= HV_CODE && s <= HV_CODE + HV_MAX) return hv_apply(u, s - HV_CODE);
    if (u && !it && s >= HPC_CODE && s < HPC_CODE + HPC_SLOTS * 64) return hpc_cmd(u, s - HPC_CODE);   /* v8.39 HP text colour by owner */   /* v8.35 / v8.36 harvest rates (multiplier) */
    if (!u && !it && s >= NF_ON && s <= NF_KEEP) return nf_cmd(s);   /* v8.42 no food limit: global food ceiling */
    if (!u && !it && s >= SEL_ON && s <= SEL_ON + SEL_MAX) return sel_cmd(s);   /* v8.43 select 12/24/36/48 (v8.50) */
    if (!it && ((u && (s == FB_ADD || s == FB_DEL || (s >= FB_PON && s < FB_POFF + 16))) || (!u && (s == FB_CLEAR || s == FB_REFRESH)))) return fb_cmd(u, s);   /* v8.36 fast build / research / train */
    if (u && !it && s == 7811) {
        extra_probe(u);
        ventry *e = vfind(u);
        return e && e->mode == 1;
    }
    if (!u && it && s == 7810) { price_query(it); g_mouse_poll_armed = BR_PRICE; return 0; }   /* v8.22 item sell price bridge */
    if (!u && !it && s >= 7826000 && s <= 7826499) { g_mouse_poll_armed = (LONG)s; return 0; }   /* v8.53 hidden-item drop scanner bridge; v8.56: + fingerprint 7826100..7826499 (truoc chi toi 7826099 -> JASS gui dau van tay bi bo qua) */
    if (!u && !it && s == 7771) { g_mouse_poll_armed = 1; return 0; }
    if (!u && !it && s >= 7771 && s <= 7799) g_hk_last_jass = GetTickCount();   /* v8.13: JASS alive (in a match) -> hotkeys may fire */
    if (!u && !it && s >= 7790 && s <= 7794) { g_mouse_poll_armed = BR_CURSOR + (LONG)(s - 7790); return 0; }   /* v8.5 cursor bridge; v8.10 7793 = right-click, v8.12 7794 = left-click on command card */
    if (u && it && s < 6 + EXT) extra_probe(u);
    int vs = -1; ventry *o = vowner(it, &vs);
    int to_virtual = (s >= 6 && s < 6 + EXT);
    if (!u && !it && s >= 7780 && s <= 7785) return (u32)send_numpad((int)s - 7780);
    if (!u && !it && hk_jass_code(s)) return 0;   /* v8.13: 7795..7799 / 77950.. / 780000+mask hotkey codes */
    if (!o && !to_virtual) { u32 r = B3(N_UnitDropItemSlot, u, it, s); if (u) sync_unit_abils(u); return r; }
    if (o && o->unit != u) return 0;
    if (!ext_unit(u)) return B3(N_UnitDropItemSlot, u, it, s);
    if (!it || s >= 6 + EXT || extra_busy) return 0;
    ventry *e = vget(u); if (!e) return 0;
    extra_init(e);
    if (e->mode == 1 && to_virtual && o && (g_ext_stats_on || e->native_slots))
        return extra_swap(e, vs, (int)s - 6);
    if (!o) { /* physical -> virtual slot */
        int p = phys_slot_of(u, it); if (p < 0) return 0;
        int t = s - 6;
        capent other_cap = g_cap[vindex(e)][t];
        u32 other = 0;
        if (vslot_valid(e, t) && !(other = unstash(u, e, t, 1))) return 0;
        if (!move_to_virtual(u, e, t, it)) {   /* v8.22: map refused the drop */
            if (other) extra_restore(e, t, other, other_cap);
            sync_unit_abils(u);
            return 0;
        }
        if (other) { if (B2(N_UnitAddItem, u, other)) B3(N_UnitDropItemSlot, u, other, p); }
        sync_unit_abils(u);
        return 1;
    }
    if (to_virtual) { /* virtual -> virtual (swap) */
        int t = s - 6; if (t == vs) return 1;
        u32 a = e->item[vs], at = e->itype[vs];
        e->item[vs] = e->item[t]; e->itype[vs] = e->itype[t]; e->item[t] = a; e->itype[t] = at;
        { int vi = vindex(e); u32 tmp[8]; unsigned char tn;
          memcpy(tmp, g_slot_ab[vi][vs], sizeof tmp); memcpy(g_slot_ab[vi][vs], g_slot_ab[vi][t], sizeof tmp); memcpy(g_slot_ab[vi][t], tmp, sizeof tmp);
          tn = g_slot_nab[vi][vs]; g_slot_nab[vi][vs] = g_slot_nab[vi][t]; g_slot_nab[vi][t] = tn;
          capent ct = g_cap[vi][vs]; g_cap[vi][vs] = g_cap[vi][t]; g_cap[vi][t] = ct; }   /* v8.22 */
        return 1;
    }
    /* virtual -> physical slot s */
    u32 cur = O2(N_UnitItemInSlot, u, s);
    capent old_cap = g_cap[vindex(e)][vs];
    if (!unstash(u, e, vs, 1)) return 0;
    if (cur && !move_to_virtual(u, e, vs, cur)) { extra_restore(e, vs, it, old_cap); sync_unit_abils(u); return 0; }   /* v8.22 */
    if (!B2(N_UnitAddItem, u, it)) {
        L("[warn] DropItemSlot: UnitAddItem failed item=%08X", it);
        if (cur) {
            if (unstash(u, e, vs, 1)) B2(N_UnitAddItem, u, cur);
        }
        if (!e->item[vs]) extra_restore(e, vs, it, old_cap);
        return 0;
    }
    B3(N_UnitDropItemSlot, u, it, s);
    sync_unit_abils(u);
    return 1;
}
static u32 CD h_RemoveItem(u32 it) { SYNC();
    int s; ventry *e = vowner(it, &s);
    if (e && (e->native_slots & (1u << s))) {
        if (extra_busy) return O1(N_RemoveItem, it);
        if (!unstash(e->unit, e, s, 1)) return 0;
        return O1(N_RemoveItem, it);
    }
    if (e) { u32 u = e->unit; cap_release(u, vindex(e), s); apply_item(u, it, 0); g_slot_nab[vindex(e)][s] = 0; e->item[s] = 0; e->itype[s] = 0; sync_unit_abils(u); T("[RemoveItem] item=%08X cleared from u=%08X slot %d", it, u, s + 6); }
    return O1(N_RemoveItem, it);
}
static u32 CD h_RemoveUnit(u32 u) { SYNC();
    extra_probe(u);
    ventry *e = NULL;
    for (int i = 0; i < MAXU; i++) if (g_v[i].unit == u) e = &g_v[i];
    if (e) {
        extra_refresh(e);
        for (int s = 0; s < EXT; s++) if (e->native_slots & (1u << s)) {
            u32 it = e->item[s];
            if (!unstash(u, e, s, 1))
                L("[RemoveUnit] u=%08X item=%08X slot %d left to engine teardown", u, it, s + 6);
            else L("[RemoveUnit] u=%08X item=%08X slot %d dropped", u, it, s + 6);
        }
        float x = UX(u), y = UY(u);
        for (int s = 0; s < EXT; s++) if (!(e->native_slots & (1u << s)) && e->item[s] && O1(N_GetItemTypeId, e->item[s]) == e->itype[s]) {
            item_pos(e->item[s], x, y); O2(N_SetItemVisible, e->item[s], 1);
        }
        T("[RemoveUnit] u=%08X: virtual items dropped", u);
        memset(g_cap[vindex(e)], 0, sizeof g_cap[0]);   /* v8.22 */
        memset(e, 0, sizeof *e); drop_unit_abils(u); /* unit is gone: applied stats vanish with it */
    }
    return O1(N_RemoveUnit, u);
}
static u32 CD h_IsItemOwned(u32 it) { SYNC(); if (B1(N_IsItemOwned, it)) return 1; int s; ventry *e = vowner(it, &s); return e && vslot_valid(e, s); }

/* v8.22: while move_to_virtual() runs the engine drop of an item, the map's drop triggers' ability removals on that hero
   are kept (recorded in g_cap_cur) - the item still provides its trigger effects from the extra slot. Our own hidden
   item abilities (aref added) are never captured. Everything else passes straight through. */
static u32 CD h_UnitRemoveAbility(u32 u, u32 a) { SYNC();
    capent *c = g_cap_cur;
    if (c && u && u == g_cap_u && a) {
        aref *r = afind(u, a, 0);
        int lv = (int)O2(N_GetUnitAbilityLevel, u, a);
        if (lv > 0 && !(r && r->added)) {
            int dup = 0; for (int i = 0; i < c->n; i++) if (c->ab[i] == a) dup = 1;
            if (dup || c->n < CAPMAX) {
                if (!dup) { c->ab[c->n] = a; c->lvl[c->n] = (unsigned char)(lv > 255 ? 255 : lv); c->n++; g_cap_abils++; }
                if (g_cap_native) return O2(N_UnitRemoveAbility, u, a);
                T("[cap] keep '%c%c%c%c' lvl %d on u=%08X (map drop trigger)", C4(a), lv, u); return 1;
            }
        }
    }
    return O2(N_UnitRemoveAbility, u, a);
}
static void *HOOKS[N_HOOKS_END] = {
  (void*)h_UnitInventorySize, (void*)h_UnitItemInSlot, (void*)h_UnitHasItem, (void*)h_UnitAddItem, (void*)h_UnitAddItemById,
  (void*)h_UnitAddItemToSlotById, (void*)h_UnitRemoveItem, (void*)h_UnitRemoveItemFromSlot, (void*)h_UnitDropItemSlot,
  (void*)h_RemoveItem, (void*)h_RemoveUnit, (void*)h_IsItemOwned, (void*)h_UnitRemoveAbility };

/* ------------------------------------------------------------------ native table scan */
static int read_cstr(uintptr_t a, char *out, size_t n) {
    size_t first = 0x1000 - (a & 0xFFF);           /* bytes up to the page end */
    if (first >= n) { if (!rd(a, out, n)) return 0; out[n - 1] = 0; return 1; }
    if (!rd(a, out, first)) return 0;
    if (memchr(out, 0, first)) return 1;
    if (!rd(a + first, out + first, n - first)) { out[first < n ? first : n - 1] = 0; return 0; }
    out[n - 1] = 0; return 1;
}
/* v8.20: single bounded pass. Every 16-byte record { name*, fn, argc, sig* } with fn inside .text, argc <= 32, whose name
   is one of ours and whose signature matches, is collected - in EVERY table found (no 8-copies string cap, chunks overlap by
   12 bytes so records straddling a 64 KB boundary are kept, whole LAA address range, only plain PAGE_READWRITE private memory,
   15 s time limit). The 12 hooks are written into every live record of the hooked natives and restored at match end. */
#define MAXHREC 64
static uintptr_t g_hrec[MAXHREC]; static int g_hrec_k[MAXHREC]; static int g_nhrec;
static int nat_index(const char *nm) {
    for (int k = 0; k < N_COUNT; k++) if (nm[0] == NAT_NAME[k][0] && !strcmp(nm, NAT_NAME[k])) return k;
    return -1;
}
static int scan_natives(void) {
    static unsigned char buf[0x10000 + 16];
    MEMORY_BASIC_INFORMATION mbi; uintptr_t a = 0x10000;
    DWORD t0 = GetTickCount(); unsigned long regions = 0, cands = 0, hits = 0; unsigned long long bytes = 0; int timeout = 0;
    int nrec[N_COUNT]; memset(nrec, 0, sizeof nrec);
    for (int k = 0; k < N_COUNT; k++) { g_rec[k] = 0; g_orig[k] = 0; }
    g_nhrec = 0;
    while (a < g_addr_hi && VirtualQuery((LPCVOID)a, &mbi, sizeof mbi)) {
        uintptr_t rb = (uintptr_t)mbi.BaseAddress, re = rb + mbi.RegionSize;
        if (re <= a) break;
        if (mbi.State == MEM_COMMIT && mbi.Type == MEM_PRIVATE && (mbi.Protect & 0xFF) == PAGE_READWRITE && !(mbi.Protect & (PAGE_GUARD | PAGE_NOCACHE))) {
            regions++;
            for (uintptr_t p = rb; p < re; p += 0x10000) {
                size_t n = (re - p) < 0x10000 + 12 ? (size_t)(re - p) : (size_t)0x10000 + 12;
                size_t lim = n < 0x10000 ? n : 0x10000;        /* record starts owned by this chunk */
                if (!rd(p, buf, n)) continue;
                bytes += lim;
                for (size_t i = 0; i < lim && i + 16 <= n; i += 4) {
                    u32 fn = *(u32*)(buf + i + 4);
                    int mine_k = -1;
                    if (fn < g_text_lo || fn >= g_text_hi) {
                        for (int k = 0; k < N_HOOKS_END; k++) if (fn == (u32)(uintptr_t)HOOKS[k]) { mine_k = k; break; }
                        if (mine_k < 0) continue;
                    }
                    u32 argc = *(u32*)(buf + i + 8), np = *(u32*)(buf + i), sp = *(u32*)(buf + i + 12);
                    if (argc > 32 || np < 0x10000 || np >= g_addr_hi || sp < 0x10000 || sp >= g_addr_hi) continue;
                    cands++;
                    char nm[48], sig[64];
                    if (!read_cstr(np, nm, sizeof nm) || nm[0] < 'B' || nm[0] > 'U') continue;
                    int k = nat_index(nm);
                    if (k < 0 || (mine_k >= 0 && mine_k != k)) continue;
                    if (!read_cstr(sp, sig, sizeof sig) || strcmp(sig, NAT_SIG[k])) continue;
                    hits++; nrec[k]++;
                    if (!g_rec[k]) g_rec[k] = p + i;
                    if (mine_k < 0 && !g_orig[k]) g_orig[k] = fn;
                    if (k < N_HOOKS_END && g_nhrec < MAXHREC) { g_hrec[g_nhrec] = p + i; g_hrec_k[g_nhrec] = k; g_nhrec++; }
                }
            }
            if (GetTickCount() - t0 > 15000) { timeout = 1; break; }
        }
        a = re;
    }
    int c = 0; for (int k = 0; k < N_REQUIRED; k++) if (g_orig[k]) c++;
    L("[scan] %lu RW regions, %llu MB, %lu candidates, %lu records of our natives, %d hook records, %lu ms%s (address limit %08X)",
      regions, bytes >> 20, cands, hits, g_nhrec, GetTickCount() - t0, timeout ? " [TIME LIMIT]" : "", (unsigned)g_addr_hi);
    for (int k = 0; k < N_REQUIRED; k++) if (!g_orig[k]) L("[scan] required native %s NOT found (%d record(s), none with a .text function)", NAT_NAME[k], nrec[k]);
    for (int k = 0; k < N_HOOKS_END; k++) if (nrec[k] > 1) T("[scan] %s: %d records (one per native table)", NAT_NAME[k], nrec[k]);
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
    char nm[48], sig[64];
    if (!read_cstr(raw[0], nm, sizeof nm) || strcmp(nm, NAT_NAME[k])) return 0;
    if (!read_cstr(raw[3], sig, sizeof sig) || strcmp(sig, NAT_SIG[k])) return 0;
    return 1;
}
static int safe_write_u32(uintptr_t addr, u32 val) {
    if (!page_rw_ok(addr)) return 0;
    SIZE_T wr = 0;
    return WriteProcessMemory(g_proc, (LPVOID)addr, &val, 4, &wr) && wr == 4;
}

static int g_rebuilds;
/* v8.20: hook every live record of the 13 natives (v8.22: + UnitRemoveAbility) (all tables); returns the number of the 13 natives with >= 1 hooked record */
static int install_hooks(void) {
    int have[N_HOOKS_END]; memset(have, 0, sizeof have);
    int wrote = 0, already = 0, bad = 0;
    for (int r = 0; r < g_nhrec; r++) {
        int k = g_hrec_k[r]; uintptr_t rec = g_hrec[r];
        if (!g_orig[k] || !verify_record(k, rec, 1)) { bad++; continue; }
        u32 cur = 0; rd(rec + 4, &cur, 4);
        u32 want = (u32)(uintptr_t)HOOKS[k];
        if (cur == want) { already++; have[k] = 1; }
        else if (cur == g_orig[k] && safe_write_u32(rec + 4, want)) { wrote++; have[k] = 1; }
        else bad++;
    }
    int n = 0;
    for (int k = 0; k < N_HOOKS_END; k++) {
        if (have[k]) n++;
        if (g_rebuilds <= 1) L("  hook %-24s %08X -> %08X  %s", NAT_NAME[k], (unsigned)g_orig[k], (unsigned)(uintptr_t)HOOKS[k], have[k] ? "OK" : "FAIL (no live record)");
    }
    L("hooks installed: %d/%d natives (%d record writes, %d already, %d skipped). Hero 6-slot inventories report %d slots.", n, N_HOOKS_END, wrote, already, bad, 6 + EXT);
    return n;
}
/* v8.20: put the original function back into every record we hooked (only where the record still holds our hook and
   still carries the same name / signature, so freed or reused memory is never touched blindly) */
static void restore_hooks(void) {
    int restored = 0, gone = 0;
    for (int r = 0; r < g_nhrec; r++) {
        int k = g_hrec_k[r]; uintptr_t rec = g_hrec[r];
        u32 cur = 0;
        if (g_orig[k] && rd(rec + 4, &cur, 4) && cur == (u32)(uintptr_t)HOOKS[k] && verify_record(k, rec, 1) && safe_write_u32(rec + 4, g_orig[k])) restored++;
        else gone++;
    }
    L("[unhook] %d record(s) restored to the original natives, %d already gone / not ours", restored, gone);
    g_nhrec = 0;
}

/* ------------------------------------------------------------------ v8.19: CGameUI-gated activation
   v8.18 crash (user, 1.31.1.12164): opening Custom Game from the Main Menu crashed the game.
   Cause: the DLL hooked the Main Menu native table and then, every 500 ms from a background thread,
   walked the whole process heap (VirtualQuery + read every RW private page) looking for new tables,
   exactly while WC3 was loading / parsing the Custom Game map list.
   v8.19: the DLL is completely passive at the Main Menu / Custom Game browser.
   GetGameUI (AOB "GameUI_Get") keeps the CGameUI pointer obfuscated in two static .data globals:
       mov edx, [enc] ; mov eax, [key] ; lea ecx, [edx + K] ; xor ecx, eax   -> CGameUI = (enc + K) ^ key
   All three constants are read from the GetGameUI instruction bytes (no hardcoded address).
   CGameUI == 0 at the Main Menu / Single Player / Custom Game browser, != 0 only while a match exists.
   The monitor reads those 2 static dwords every 250 ms (ReadProcessMemory, no VirtualQuery) and only
   scans the heap / writes the 12 native records once, after a match has started and CGameUI is stable. */
static uintptr_t g_gui_enc, g_gui_key; static u32 g_gui_add; static int g_gui_ok;
static volatile uintptr_t g_hooked_ui;      /* CGameUI of the match whose native table is hooked (0 = idle) */
static int g_optional_logged;

static int in_data_img(uintptr_t a) { return in_img(a) && !in_text(a); }
static void gameui_locate(void) {
    g_gui_ok = 0;
    if (!AOK(A_GAMEUI)) { L("[monitor] GetGameUI AOB not unique -> cannot detect matches, DLL stays idle"); return; }
    uintptr_t f = g_aob[A_GAMEUI]; unsigned char b[23];
    if (!rd(f, b, sizeof b) || b[3] != 0x8B || b[4] != 0x15 || b[12] != 0xA1 || b[17] != 0x8D || b[18] != 0x8A) {
        L("[monitor] GetGameUI bytes unexpected -> cannot detect matches, DLL stays idle"); return;
    }
    u32 enc, key, add; memcpy(&enc, b + 5, 4); memcpy(&key, b + 13, 4); memcpy(&add, b + 19, 4);
    if (!in_data_img(enc) || !in_data_img(key)) { L("[monitor] GetGameUI globals %08X / %08X not in the exe image -> DLL stays idle", enc, key); return; }
    g_gui_enc = enc; g_gui_key = key; g_gui_add = add; g_gui_ok = 1;
    L("[monitor] CGameUI globals from GetGameUI %08X: encoded %08X (RVA %07X), key %08X (RVA %07X), add %08X -> CGameUI = (encoded + add) ^ key",
      (unsigned)f, enc, (unsigned)(enc - g_base), key, (unsigned)(key - g_base), add);
}
/* decoded CGameUI pointer; 0 = no match (or unreadable) */
static uintptr_t gameui_read(void) {
    u32 enc = 0, key = 0;
    if (!g_gui_ok || !rd(g_gui_enc, &enc, 4) || !rd(g_gui_key, &key, 4)) return 0;
    return (uintptr_t)((enc + g_gui_add) ^ key);
}

static void log_optional_once(void) {
    if (g_optional_logged) return;
    g_optional_logged = 1;
    g_stats_ok = 1;
    for (int k = N_REQUIRED; k < N_STATS_END; k++) if (!g_rec[k] || !g_orig[k]) { g_stats_ok = 0; L("  optional native %-28s not found", NAT_NAME[k]); }
    for (int k = N_STATS_END; k < N_COUNT; k++) if (!g_rec[k] || !g_orig[k]) L("  optional native %-28s not found", NAT_NAME[k]);
#define HAVE(k) (g_rec[k] && g_orig[k])
    g_perm_ok = HAVE(N_UnitMakeAbilityPermanent);
    g_rfield_ok = HAVE(N_BlzGetAbilityRealLevelField);
    g_ufield_ok = HAVE(N_BlzGetUnitRealField) && HAVE(N_BlzSetUnitRealField);
    g_as_ok = g_rfield_ok && HAVE(N_BlzGetUnitAttackCooldown) && HAVE(N_BlzSetUnitAttackCooldown);
    L("v6 features: permanent-abils=%d real-fields=%d hp-regen-stack=%d attack-speed-stack=%d", g_perm_ok, g_rfield_ok, g_ufield_ok, g_as_ok);
    L("duplicate-item stat stacking: %s", g_stats_ok ? "enabled" : "DISABLED (optional natives missing)");
    resolve_internals();
}

/* ------------------------------------------------------------------ v8.20: match-scoped life cycle
   User log (1.31.1.12164, base 00570000) with v8.19 auto-attach from the Main Menu: the game crashed while opening Custom Game
   although the DLL was "idle" - resident code (vectored handler, threads) must not exist there at all. v8.20:
     * wc3_inv18_attach.exe injects only after our JASS wrote CustomMapData\wc3inv18_match.pld (2 s into a running match);
     * at load the DLL requires a decoded CGameUI that stays stable for 1 s, otherwise it unloads at once;
     * one activation per match: bounded scan, at most 3 attempts 1.5 s apart, then give up (F9 = manual retry);
     * match end (CGameUI 0 / changed for 1 s): records restored, window subclass removed, VEH removed, hotkey thread
       stopped, log closed, FreeLibraryAndExitThread. If the window procedure cannot be restored safely (another subclass
       on top of ours) the DLL stays loaded but fully disarmed and re-activates only on a NEW match marker. */
static HANDLE g_hk_th;
static int veh_arm(void) {
    if (g_veh) return 1;
    if (!(g_nat_hp_ok || g_nat_cd_ok || g_nat_click_ok || (inv_ready && !g_extra_virtual))) return 0;
    MemoryBarrier(); g_veh = AddVectoredExceptionHandler(1, nat_veh);
    if (!g_veh) { g_nat_hp_ok = g_nat_cd_ok = g_nat_click_ok = 0; L("[native] AddVectoredExceptionHandler failed -> native features OFF"); return 0; }
    return 1;
}
static void veh_disarm(void) { if (g_veh) { PVOID v = g_veh; g_veh = NULL; MemoryBarrier(); RemoveVectoredExceptionHandler(v); L("[native] vectored handler removed"); } }

static int activate_match(uintptr_t ui, const char *why) {
    int found = scan_natives();
    if (found != N_REQUIRED) { L("[match] CGameUI=%08X native table not ready (%d/%d required natives)", (unsigned)ui, found, N_REQUIRED); return 0; }
    log_optional_once();
    inv_resolve();
    hk_load("start");
    L("[inventory] requested=%s backend=%s", g_extra_virtual ? "virtual" : "native",
      !g_extra_virtual && inv_ready ? "native when attach succeeds" : "virtual");
    if (gameui_read() != ui) { L("[match] CGameUI changed during scan -> not hooking"); return 0; }
    g_rebuilds++;
    L("[match] CGameUI=%08X -> hooking native table (%s)", (unsigned)ui, why);
    veh_arm();
    g_pending_reset = 1;  /* reset on the game thread before any new hook uses cached handles */
    int n = install_hooks();
    L("[match] CGameUI=%08X -> hooks installed: %d/%d", (unsigned)ui, n, N_HOOKS_END);
    if (n != N_HOOKS_END) { restore_hooks(); veh_disarm(); return 0; }
    if (!g_hk_th) { g_quit = 0; g_hk_th = CreateThread(NULL, 0, hk_thread, NULL, 0, NULL); }
    /* v8.29: new match -> F5 action keys come again from JASS */
    memset(g_act, 0, sizeof g_act); g_cap_on = 0; g_cap_res = 0; g_hk_tmodal = 0; g_actq_h = g_actq_t;
    g_hooked_ui = ui;
    MemoryBarrier();
    g_match_active = 1;
    ds_match_begin();   /* v8.53 */
    crash_rearm();      /* v8.56b */
    g_act_tick = GetTickCount(); MemoryBarrier(); g_first_tick_logged = 0;
    return 1;
}
/* one match: up to 3 attempts, 1.5 s apart */
static int activate_with_retries(uintptr_t ui, const char *why) {
    for (int t = 1; t <= 3; t++) {
        L("[match] activation attempt %d/3 (%s)", t, why);
        if (activate_match(ui, why)) return 1;
        if (t < 3) { Sleep(1500); if (gameui_read() != ui) return 0; }
    }
    L("[match] CGameUI=%08X -> giving up for this match after 3 attempts (F9 in the match = manual retry)", (unsigned)ui);
    return 0;
}
/* CGameUI non-zero and unchanged for ms milliseconds; 0 if that never happened within limit_ms */
static uintptr_t wait_stable_ui(DWORD ms, DWORD limit_ms) {
    DWORD t0 = GetTickCount(), since = 0; uintptr_t last = 0;
    while (GetTickCount() - t0 < limit_ms) {
        uintptr_t ui = gameui_read();
        if (ui && ui == last) { if (GetTickCount() - since >= ms) return ui; }
        else { last = ui; since = GetTickCount(); }
        Sleep(100);
    }
    return 0;
}
/* window subclass: 1 = removed (or there is none / window gone), 0 = cannot be removed safely */
static int unsubclass(void) {
    HWND h = g_hk_hwnd;
    if (!h || !g_hk_oldproc) return 1;
    if (!IsWindow(h)) { g_hk_hwnd = NULL; return 1; }
    if ((WNDPROC)GetWindowLongPtrW(h, GWLP_WNDPROC) != hk_wndproc) { L("[unhook] window procedure was subclassed again by someone else -> cannot restore safely"); return 0; }
    SetWindowLongPtrW(h, GWLP_WNDPROC, (LONG_PTR)g_hk_oldproc);
    g_hk_hwnd = NULL;
    L("[unhook] window %p: original window procedure restored", (void *)h);
    return 1;
}
/* full deactivation; returns 1 when the DLL may unload */
static int deactivate(const char *why) {
    L("[match] end (%s): deactivating", why);
    g_match_active = 0; g_hooked_ui = 0; MemoryBarrier();
    Sleep(300);
    restore_hooks();
    int ok = unsubclass();
    g_quit = 1; if (g_hk_ev) SetEvent(g_hk_ev);
    if (g_hk_th) { if (WaitForSingleObject(g_hk_th, 3000) == WAIT_OBJECT_0) { CloseHandle(g_hk_th); g_hk_th = NULL; } else { L("[unhook] hotkey thread did not stop"); ok = 0; } }
    fb_unhook();
    nf_end();
    sel_end();
    ds_end();   /* v8.53 */
    veh_disarm();
    return ok;
}

/* ---- match marker written by our JASS (wc3qol_MatchMarker): <Documents>\Warcraft III\CustomMapData\wc3inv18_match.pld */
typedef HRESULT (WINAPI *sgkfp_t)(const GUID *, DWORD, HANDLE, PWSTR *);
static unsigned long long file_mtime(const wchar_t *p) {
    WIN32_FILE_ATTRIBUTE_DATA fa;
    if (!GetFileAttributesExW(p, GetFileExInfoStandard, &fa)) return 0;
    return ((unsigned long long)fa.ftLastWriteTime.dwHighDateTime << 32) | fa.ftLastWriteTime.dwLowDateTime;
}
static unsigned long long marker_mtime(void) {
    static wchar_t docs[MAX_PATH]; static int init;
    if (!init) {
        init = 1;
        static const GUID FID_Docs = { 0xFDD39AD0, 0x238F, 0x46AF, { 0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7 } };
        HMODULE sh = LoadLibraryW(L"shell32.dll"); HMODULE ole = LoadLibraryW(L"ole32.dll");   /* v8.28: resident from game start -> may not be loaded yet */
        sgkfp_t f = sh ? (sgkfp_t)(void *)GetProcAddress(sh, "SHGetKnownFolderPath") : NULL;
        typedef void (WINAPI *ctf_t)(LPVOID);
        ctf_t fr = ole ? (ctf_t)(void *)GetProcAddress(ole, "CoTaskMemFree") : NULL;
        PWSTR p = NULL;
        if (f && f(&FID_Docs, 0, NULL, &p) == S_OK && p) { wcsncpy(docs, p, MAX_PATH - 1); if (fr) fr(p); }
    }
    unsigned long long best = 0, t; wchar_t path[MAX_PATH * 2];
    if (docs[0]) { _snwprintf(path, MAX_PATH * 2 - 1, L"%ls\\Warcraft III\\CustomMapData\\wc3inv18_match.pld", docs); path[MAX_PATH * 2 - 1] = 0; t = file_mtime(path); if (t > best) best = t; }
    wchar_t exe[MAX_PATH]; GetModuleFileNameW(NULL, exe, MAX_PATH);
    wchar_t *sl = wcsrchr(exe, L'\\');
    if (sl) { *sl = 0; _snwprintf(path, MAX_PATH * 2 - 1, L"%ls\\CustomMapData\\wc3inv18_match.pld", exe); path[MAX_PATH * 2 - 1] = 0; t = file_mtime(path); if (t > best) best = t;
              sl = wcsrchr(exe, L'\\'); if (sl) { *sl = 0; _snwprintf(path, MAX_PATH * 2 - 1, L"%ls\\CustomMapData\\wc3inv18_match.pld", exe); path[MAX_PATH * 2 - 1] = 0; t = file_mtime(path); if (t > best) best = t; } }
    return best;
}

static void unload_self(const char *why) {
    crash_unarm();
    L("[unload] %s -> FreeLibraryAndExitThread (nothing of wc3_inv18 stays in the game until the next match marker)", why);
    EnterCriticalSection(&g_lcs); if (g_log) { fclose(g_log); g_log = NULL; } LeaveCriticalSection(&g_lcs);
    FreeLibraryAndExitThread(g_self, 0);
}

/* v8.28: static AOB / RTTI resolve (read-only inside the exe image) - once per process, deferred to the first match */
static int g_resolved;
static void resolve_once(void) {
    if (g_resolved) return;
    g_resolved = 1;
    DWORD t = GetTickCount();
    nat_resolve();
    gameui_locate();
    L("[resolve] static AOB/RTTI resolve %lu ms", GetTickCount() - t);
}
/* one match: activate (3 attempts), in-match loop (F9 = manual retry), end = CGameUI 0 / changed for 1 s, deactivate.
   returns 1 when everything was removed (hooks, subclass, VEH, hotkey thread) */
static int fg_is_self(void) {
    HWND h = GetForegroundWindow(); DWORD pid = 0;
    if (!h) return 0;
    GetWindowThreadProcessId(h, &pid);
    return pid == GetCurrentProcessId();
}
static int match_session(uintptr_t ui, const char *why) {
    int active = activate_with_retries(ui, why);
    if (active) MessageBeep(MB_OK);
    int off = 0;
    for (;;) {
        Sleep(250);
        if ((GetAsyncKeyState(VK_F9) & 0x8000) && fg_is_self()) {   /* v8.32 (review #19): only when WC3 is in front */
            while (GetAsyncKeyState(VK_F9) & 0x8000) Sleep(50);
            if (!g_match_active && gameui_read() == ui) { L("[monitor] F9 -> manual activation in match CGameUI=%08X", (unsigned)ui); if (activate_match(ui, "F9")) MessageBeep(MB_OK); }
        }
        if (gameui_read() != ui) { if (++off >= 4) break; } else off = 0;
    }
    return deactivate(gameui_read() ? "CGameUI changed" : "CGameUI=0");
}
static unsigned long long self_ctime(void) {
    FILETIME c, e, k, u;
    if (!GetProcessTimes(GetCurrentProcess(), &c, &e, &k, &u)) return 0;
    return ((unsigned long long)c.dwHighDateTime << 32) | c.dwLowDateTime;
}
/* v8.28 resident mode (loaded at game start by x86\version.dll): in menus only the match marker file time is read
   (GetFileAttributesEx every 100 ms) - no AOB resolve, no memory scan, no VEH, no hooks, no window subclass, no hotkey
   thread. A new marker (newer than the game process and than the last handled one) activates the match at once;
   at match end everything is restored and the DLL goes back to dormant instead of unloading. */
static void resident_loop(void) {
    unsigned long long ctime = self_ctime(), handled = marker_mtime();
    if (handled < ctime) handled = ctime;
    L("[resident] loaded at game start by the version.dll proxy -> dormant (marker file check every 100 ms only)");
    for (int n = 1;; n++) {
        unsigned long long m;
        for (;;) { Sleep(100); m = marker_mtime(); if (m > handled) break; }
        handled = m;
        DWORD t0 = GetTickCount();
        resolve_once();
        if (!g_gui_ok) { L("[resident] match marker #%d but CGameUI cannot be located -> staying dormant", n); continue; }
        uintptr_t ui = wait_stable_ui(300, 8000);
        if (!ui) { L("[resident] match marker #%d but no stable CGameUI within 8 s -> dormant", n); continue; }
        L("[resident] match marker #%d -> CGameUI=%08X stable (%lu ms after the marker was seen) -> activating", n, (unsigned)ui, GetTickCount() - t0);
        int ok = match_session(ui, "resident: match marker");
        L(ok ? "[resident] match ended -> everything removed, dormant again (DLL stays loaded)"
             : "[resident] match ended -> disarmed (window procedure could not be restored), dormant until the next marker");
    }
}

static DWORD WINAPI init_thread(LPVOID unused) {
    (void)unused;
    g_proc = GetCurrentProcess();
    { SYSTEM_INFO si; GetSystemInfo(&si); uintptr_t hi = (uintptr_t)si.lpMaximumApplicationAddress; if (hi > 0x10000) g_addr_hi = hi; }
    wchar_t exe[MAX_PATH], logp[MAX_PATH];
    GetModuleFileNameW(NULL, exe, MAX_PATH);
    wcscpy(logp, exe); wchar_t *sl = wcsrchr(logp, L'\\'); if (sl) sl[1] = 0; wcscat(logp, L"wc3_inv18.log");
    /* v8.20: append (one DLL load per match); start a fresh file when it grows past 1 MB */
    { unsigned long long sz = 0; WIN32_FILE_ATTRIBUTE_DATA fa; if (GetFileAttributesExW(logp, GetFileExInfoStandard, &fa)) sz = fa.nFileSizeLow;
      g_log = _wfopen(logp, sz > (1u << 20) ? L"w" : L"a"); }
    if (!g_log) { wchar_t t[MAX_PATH]; GetTempPathW(MAX_PATH, t); wcscat(t, L"wc3_inv18.log"); g_log = _wfopen(t, L"a"); }
    SYSTEMTIME st; GetLocalTime(&st);
    L("============================================================");
    L("wc3_inv18 v8.56 (v8.56: sua crash khi tai save (JASS: framehandle HUD food cu trong save -> NfHud 0.03s cham con tro treo; DLL khong lien quan), cau JASS->DLL nhan dau van tay 7826100..7826499, [crash] VEH dat lai dau chuoi moi tran; dropscan doc chapter trong campaign .w3n theo dau van tay map (camera bounds ban dau + start location 0 do JASS gui qua 7826100..7826455), ca khi load save tu menu (tim .w3n trong thu muc Campaigns), bo qua map khac dang mo (sai dau van tay), doc file MPQ ma hoa / scripts\\war3map.j, khong nap ca file; log [crash] (VEH chi ghi) + dong [exit] khi thoat binh thuong; v8.55: DLL = v8.54, bang tim do an F11 giao dien kieu Balo: luoi o item + cot chi tiet, re chuot = chi so item (JASS); v8.54: sua nhay so mau khi re chuot vao unit: engine danh dau an moi thanh mau 1-2 nhip khi dung lai danh sach preselect nhung van ve -> giu nguyen chu (truoc xoa trang = chop); thanh mau doi unit -> ve ngay so + mau cua unit moi thay vi de trong 1 nhip; v8.53: bang tim do an (Hidden Item Finder): DLL doc war3map.j tu file .w3x cua tran (MPQ, giai nen zlib) luc vao tran, parse bang roi do cua vat pha huy / don vi (toa do + ma item + %) bo drop ngau nhien (ChooseRandomItemEx), chay tren luong rieng, tra JASS qua cau 7826000+ (UnitDropItemSlot + UnitInventorySize); lay duong dan map bang (A) liet ke handle file .w3x dang mo cua tien trinh + (B) -loadfile; map ma hoa/khong doc duoc -> danh sach rong + bao loi, khong crash; [dropscan] method=; JASS panel F11 / -timdo: icon/ten/%/nguon/khoang cach, sap theo khoang cach, loc nguon da chet, bam dong -> lia camera + ping (cuc bo, an toan desync); v8.52: sua loi doi gioi han chon unit bao loi khi thoat mission roi vao lai dung map (het tran tra 19 hang so gioi han chon ve 0x00 thay vi byte goc 0x0C -> lan vao sau sel_check thay khac -> tu tat + bao loi); nay tra dung 0x0C va chan tuyet doi ghi gia tri < 12 vao code game; v8.51: sua nhay so mau tren dau unit (bam nham so/mau unit khac khi re/chon chuot do engine tai dung thanh mau; chi ve khi thanh mau gan on dinh dung unit, con lai tam de trong) + sua nhay HUD food (cap nhat lien tuc chi hien so dang dung); v8.50: doi so unit chon toi da trong tran giua 12 / 24 / 36 / 48 (nut F7 Tien ich xoay vong 12->24->36->48->12 + chat -sel 12|24|36|48, giu -sel24 tuong thich; JASS 7825000=24 / 7825001=tat / 7825002=trang thai / 7825012|024|036|048 = dat gioi han; DLL ghi 19 hang so engine theo gioi han va chay moi lenh theo dot 12 unit, so dot = ceil(gioi han/12); gioi han hieu luc = max cua cac nguoi choi that); mac dinh 24; khung chan dung van 12; v8.49: tuy chon thu nghiem 'early hook' (WC3INV18_EARLY_HOOK=1, mac dinh TAT = giong v8.48): proxy ClientSdk.dll nap truoc khi game tu remap .text, hook ntdll!NtCreateSection de bo co SEC_NO_CHANGE va noi rong max-protect cua section anh-sao-ma (size = SizeOfImage) len PAGE_EXECUTE_READWRITE, nho do code_wr cua select-24 / xay nhanh ghi duoc .text tren Windows that; KHONG bat lai remap nguy hiem cua v8.47; v8.48: remap .text disabled by default (v8.47 remapped .text crashed at match start: after remap .text is no longer IMAGE memory so DEP / RtlIsValidHandler reject SEH handlers); select-24 cleanly falls back to 12 with an in-game message when .text cannot be written; remap only with WC3INV18_REMAP=1 as a logged step-by-step experiment; v8.47: when the exe .text is a MEM_MAPPED view with max protect EXECUTE_READ (manual loader/packer) so no VirtualProtect can make it writable (error 87 / STATUS_SECTION_PROTECTION), remap that view to a private pagefile PAGE_EXECUTE_READWRITE section at the same base (suspend threads, copy, NtCreateSection/NtUnmapViewOfSection/NtMapViewOfSection, restore per-region protects) so select-24 / fast build / any .text patch can be written; per-method code_wr diagnostics; v8.46: DLL = v8.44, Kho chung JASS; v8.44: robust .text code writer - on Windows that refuse PAGE_EXECUTE_READWRITE (STATUS_SECTION_PROTECTION 0xC0000045 -> error 87) try TARGETS_NO_UPDATE / WRITECOPY / NtProtectVirtualMemory / PAGE_READWRITE before giving up and log which worked, shared by select-24 and fast build; v8.43: select up to 24 units - 19 engine selection constants 12 -> 24 + 6 order handlers run in batches of 12 via detours, JASS 7825000..7825002, write probe first, clean rollback + [sel] diag when code cannot be written, restored at match end; v8.42: no food limit - global food ceiling 0x1EAF2B0 -> 10000 on JASS request 7824000..7824002, restored when off / match end; v8.41: F5 action 9 = store selected units in Kho Unit (ACT_N 10); v8.40: Kho Unit carried across campaign chapters (JASS only); v8.39: native HP number colour by owner (local player HpColor, others their player colour, JASS 7823000+); v8.38: fast build falls back to a hardware breakpoint + vectored handler when the code page cannot be made writable, with diagnostics; v8.37: fast build addresses rebased for ASLR (VA - 0x400000 + exe base); v8.36: harvest multiplier for Ahar/Ahrl/Awha/Aegm/Abgm members + per-unit fast build/research/train via rate factor 0xFD94C0; v8.35: real harvest capacity per worker (CAbilityHarvest +0x198 / +0x19C, JASS code 7820000+n); v8.34: no DLL change (JASS harvest x10, F5 combat group); v8.33: no DLL change (JASS No Upkeep); v8.32: review fixes (no stat revert on a new match, HP-number table compaction); v8.31: Balo + extra slots carried across campaign chapters in JASS; v8.30: save/load F7 crash fix in JASS; F5 action hotkeys 8000000.. / key capture 8100000.. for the in-game hotkey editor; resident mode via optional version.dll proxy: dormant in menus, activates on the match marker, deactivates at match end without unloading; native extra inventories + virtual fallback; match-scoped: injected after the match marker, unloads at match end; native HP / cooldown / click: AOB + RTTI, main thread via JASS 7801) - base v8.5 (14-slot inventory: 6 native + 8 extended, data-only native hooks, zero .text writes; v8.5 pinned-HUD cursor bridge 7790..7792; v8.10 command-card right-click bridge 7793; v8.12 left-click bridge 7794; v8.13 wc3_hotkeys.ini hotkeys + QuickCast 7795..7799) %04d-%02d-%02d %02d:%02d:%02d local", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond);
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
    L("exe build %s  base %08X  SizeOfImage %08X  TimeDateStamp %08X  LAA=%d  user address limit %08X", build, (unsigned)g_base, (unsigned)g_imgsz,
      (unsigned)nt.FileHeader.TimeDateStamp, (nt.FileHeader.Characteristics & IMAGE_FILE_LARGE_ADDRESS_AWARE) ? 1 : 0, (unsigned)g_addr_hi);
    if (nt.FileHeader.Machine != 0x14C || strncmp(build, "1.31.", 5)) L("[warn] not a 1.31.x x86 exe - hooks will only install if every native signature matches");
    uintptr_t sec = g_base + dos.e_lfanew + sizeof(DWORD) + sizeof(IMAGE_FILE_HEADER) + nt.FileHeader.SizeOfOptionalHeader;
    for (int i = 0; i < nt.FileHeader.NumberOfSections; i++) {
        IMAGE_SECTION_HEADER sh; rd(sec + i * sizeof sh, &sh, sizeof sh);
        if (!memcmp(sh.Name, ".text", 5)) { g_text_lo = g_base + sh.VirtualAddress; g_text_hi = g_text_lo + sh.Misc.VirtualSize; }
    }
    if (g_resident) { resident_loop(); return 0; }
    /* resolve static AOBs / RTTI: read-only inside the exe image (no heap access, no writes) */
    resolve_once();
    /* the DLL is only meant to live inside a running match */
    DWORD tw = GetTickCount();
    uintptr_t ui = wait_stable_ui(300, 8000);
    if (!ui) { L("[attach] not inside a running match (CGameUI 0 / unstable for 8 s) -> nothing armed"); unload_self("not in a match"); }
    L("[attach] match running (CGameUI=%08X stable 300 ms, waited %lu ms) -> resolving and activating once for this match", (unsigned)ui, GetTickCount() - tw);
    unsigned long long last_marker = marker_mtime();
    for (;;) {
        int ok = match_session(ui, g_rebuilds ? "new match marker (resident)" : "match marker / manual attach");
        if (ok) unload_self("match ended");
        /* resident fallback (window procedure could not be restored): disarmed; wait for a NEW match marker */
        L("[monitor] staying loaded but disarmed (no hooks, no VEH, no hotkey thread); waiting for a new match marker");
        for (;;) {
            Sleep(250);
            unsigned long long m = marker_mtime();
            if (m > last_marker && gameui_read()) { last_marker = m; ui = wait_stable_ui(300, 8000); if (ui) break; }
        }
        L("[monitor] new match marker -> CGameUI=%08X", (unsigned)ui);
    }
    return 0;
}


/* v8.56: crash breadcrumbs. Silent exits (no Errors\*.txt) left nothing in this log. A last-chance-style vectored
   handler (added LAST, only logs, never handles) records the first fatal-looking exceptions with module + RVA,
   and DLL_PROCESS_DETACH writes a 'process exit' line, so a log without that line = the process was killed / crashed. */
static volatile LONG g_crash_busy, g_crash_n;
static uintptr_t g_crash_exe; static PVOID g_crash_h;
static LONG CALLBACK crash_veh(PEXCEPTION_POINTERS ep);
/* v8.56b: dat lai crash_veh len DAU chuoi VEH (game / crash reporter dang ky sau DLL se chay truoc neu khong) */
static void crash_rearm(void){
    PVOID h = AddVectoredExceptionHandler(1, crash_veh);
    if (h){ PVOID old = g_crash_h; g_crash_h = h; if (old) RemoveVectoredExceptionHandler(old); }
    g_crash_n = 0;   /* toi da 16 dong / tran (first-chance luc khoi dong khong an het han muc) */
}
static void crash_unarm(void){ PVOID h = g_crash_h; g_crash_h = NULL; if (h) RemoveVectoredExceptionHandler(h); }
static LONG CALLBACK crash_veh(PEXCEPTION_POINTERS ep){
    DWORD c = ep && ep->ExceptionRecord ? ep->ExceptionRecord->ExceptionCode : 0;
    /* v8.56b: bo C000001D / C0000096 (CPU probe luc khoi dong cua ClientSdk / exe, khong phai crash) */
    if (c != 0xC0000005 && c != 0xC0000094 && c != 0xC0000409 && c != 0xC0000374 && c != 0xC0000008)
        return EXCEPTION_CONTINUE_SEARCH;
    if (g_crash_n >= 16 || InterlockedCompareExchange(&g_crash_busy, 1, 0) != 0) return EXCEPTION_CONTINUE_SEARCH;
    g_crash_n++;
    {
        /* v8.56b: VirtualQuery thay cho GetModuleHandleEx/GetModuleFileName (khong lay loader lock trong VEH) */
        uintptr_t ip = (uintptr_t)ep->ExceptionRecord->ExceptionAddress; uintptr_t m = 0; MEMORY_BASIC_INFORMATION mbi; const char *mod = "?";
        if (VirtualQuery((LPCVOID)ip, &mbi, sizeof mbi) == sizeof mbi){
            m = (uintptr_t)mbi.AllocationBase;
            mod = (m == g_crash_exe) ? "exe" : (m == (uintptr_t)g_self ? "wc3_inv18" : (mbi.Type == MEM_IMAGE ? "dll" : "mem"));
        }
        L("[crash] exception %08lX at %08X (%s+%X) info %08lX/%08lX thread %lu match %d (first-chance; game may still handle it)",
          (unsigned long)c, (unsigned)ip, mod, (unsigned)(m ? ip - (uintptr_t)m : 0),
          (unsigned long)(ep->ExceptionRecord->NumberParameters > 0 ? ep->ExceptionRecord->ExceptionInformation[0] : 0),
          (unsigned long)(ep->ExceptionRecord->NumberParameters > 1 ? ep->ExceptionRecord->ExceptionInformation[1] : 0),
          (unsigned long)GetCurrentThreadId(), (int)g_match_active);
    }
    g_crash_busy = 0;
    return EXCEPTION_CONTINUE_SEARCH;
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID r) {
    (void)r;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(h);
#ifdef USE_VERSION_PROXY
        version_proxy_init();
#endif
        InitializeCriticalSection(&g_lcs);
        g_self = h;
        { wchar_t ev[8]; DWORD n = GetEnvironmentVariableW(L"WC3INV18_RESIDENT", ev, 8); g_resident = (n == 1 && ev[0] == L'1'); }
        InitializeCriticalSection(&g_hkcs);
        g_hk_ev = CreateEventW(NULL, FALSE, FALSE, NULL);
        g_crash_exe = (uintptr_t)GetModuleHandleW(NULL);
        crash_rearm();   /* v8.56: log only (v8.56b: dau chuoi, dat lai moi lan vao tran) */
        HANDLE th = CreateThread(NULL, 0, init_thread, NULL, 0, NULL);
        if (th) CloseHandle(th);
        /* v8.20: the hotkey thread (wc3_hotkeys.ini + QuickCast) is started by activate_match() and stopped at match end */
    } else if (reason == DLL_PROCESS_DETACH) {
        /* v8.56: normal exit marker (never block: the lock may belong to a thread that was already killed) */
        if (g_log && TryEnterCriticalSection(&g_lcs)) {
            SYSTEMTIME lt; GetLocalTime(&lt);
            fprintf(g_log, "[%02d:%02d:%02d.%03d] [exit] process exit (normal unload, match %d)\n", lt.wHour, lt.wMinute, lt.wSecond, lt.wMilliseconds, (int)g_match_active);
            fflush(g_log); LeaveCriticalSection(&g_lcs);
        }
    }
    return TRUE;
}
