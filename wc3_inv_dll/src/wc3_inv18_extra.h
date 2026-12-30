/* Native inventories. Included after the scanner and game-thread fault guard. */
#define INV_THIS __attribute__((thiscall))
typedef int (INV_THIS *inv_size_fn)(void *);
typedef void *(INV_THIS *inv_slot_fn)(void *, u32);
typedef unsigned char (INV_THIS *inv_put_fn)(void *, void *, u32, u32);
typedef unsigned char (INV_THIS *inv_remove_fn)(void *, void *);
typedef void *(INV_THIS *unit_ability_fn)(void *, u32, u32, u32, u32, u32, u32);
typedef u32 (CD *fn4)(u32, u32, u32, u32);
typedef u32 (CD *obj_handle_fn)(void *, u32);
typedef void *(CD *ability_data_fn)(u32, u32);

static h2obj_t inv_unit, inv_item;
static inv_size_fn inv_size;
static inv_slot_fn inv_slot;
static inv_put_fn inv_put;
static inv_remove_fn inv_remove;
static unit_ability_fn inv_ability;
static obj_handle_fn inv_handle;
static ability_data_fn inv_data;
static u32 inv_offset;
static int inv_ready, extra_discover;
static const u32 extra_ids[] = { FC('A','i','h','n'), FC('A','i','o','n'), FC('A','i','e','n'), FC('A','i','u','n') };

static void inv_resolve(void) {
    inv_ready = 0;
    for (int k = A_INV_PUT; k < A_N; k++) if (!AOK(k)) return;
    uintptr_t slot = g_aob[A_JASS_SLOT], drop = g_aob[A_JASS_DROP], add = g_aob[A_JASS_ADD_ABILITY];
    uintptr_t unit = rel32(slot + 8), item = rel32(drop + 20);
    uintptr_t handle = rel32(slot + 59), ability = rel32(add + 39);
    if (!in_text(unit) || !in_text(item) || !in_text(handle) || !in_text(ability) ||
        rel32(add + 9) != unit || rel32(slot + 24) != g_aob[A_UNIT_HAS_INV] ||
        rel32(drop + 8) != g_aob[A_UNIT_HAS_INV] ||
        slot != g_orig[N_UnitItemInSlot] || add != g_orig[N_UnitAddAbility]) return;
    inv_offset = rdu(g_aob[A_UNIT_HAS_INV] + 21);
    if (inv_offset < 0x100 || inv_offset > 0x1000 || (inv_offset & 3)) return;
    inv_unit = (h2obj_t)unit;
    inv_item = (h2obj_t)item;
    inv_size = (inv_size_fn)g_aob[A_INV_SIZE];
    inv_slot = (inv_slot_fn)g_aob[A_INV_GET];
    inv_put = (inv_put_fn)g_aob[A_INV_PUT];
    inv_remove = (inv_remove_fn)g_aob[A_INV_REMOVE];
    inv_ability = (unit_ability_fn)ability;
    inv_handle = (obj_handle_fn)handle;
    inv_data = (ability_data_fn)g_aob[A_INV_DATA];
    inv_ready = g_orig[N_BlzGetUnitAbility] && g_orig[N_BlzSetAbilityIntegerLevelField] &&
                g_orig[N_ConvertAbilityIntegerLevelField];
    L("[inventory] native entry points resolved, CUnit inventory +0x%X, setters %s",
      inv_offset, inv_ready ? "available" : "missing");
}

/* Only writable, private allocations may be changed, including the per-instance level data. */
static int inv_heap_write(uintptr_t address, u32 value, SIZE_T count) {
    MEMORY_BASIC_INFORMATION mbi;
    SIZE_T written = 0;
    if (!address || !VirtualQuery((void *)address, &mbi, sizeof mbi) ||
        mbi.State != MEM_COMMIT || mbi.Type != MEM_PRIVATE || mbi.Protect != PAGE_READWRITE ||
        address + count > (uintptr_t)mbi.BaseAddress + mbi.RegionSize) return 0;
    return WriteProcessMemory(g_proc, (void *)address, &value, count, &written) && written == count;
}

static uintptr_t inv2_record(uintptr_t data, u32 level) {
    unsigned char enabled;
    if (!data || !rd(data + 0x2C, &enabled, 1) || !enabled) return 0;
    u32 count = rdu(data + 0x67C);
    uintptr_t base = data + 0x4C;
    if (count == UINT32_MAX) {
        count = rdu(data + 0x4C);
        base = rdu(data + 0x50);
    }
    return base && level < count && level < 256 ? base + level * 0x18C + 0x40 : 0;
}

static int inv_configure(ventry *e, int j) {
    uintptr_t inv = e->extra[j];
    u32 ab = O2(N_BlzGetUnitAbility, e->unit, e->extra_id[j]);
    u32 field = O1(N_ConvertAbilityIntegerLevelField, FC('i','n','v','1'));
    if (!ab || !field) return 0;
    ((fn4)g_orig[N_BlzSetAbilityIntegerLevelField])(ab, field, 0, 6);
    uintptr_t shared = rdu(inv + 0x54), copy = rdu(inv + 0x58);
    u32 level = rdu(inv + 0x50);
    uintptr_t value = inv2_record(copy, level), shared_value = inv2_record(shared, level);
    if (!copy || copy == shared || !value || value == shared_value) return 0;
    u32 tag = rdu(value + 0x1C);
    return tag >= 1 && tag <= 3 && inv_heap_write(value, 0, tag == 1 ? 1 : 4) &&
           inv_size((void *)inv) == 6;
}

/* Callbacks run synchronously on the game thread. During a pickup/drop callback
   the hooks use the provisional slot metadata, and never start a second guard. */
static ventry *inv_args;
static u32 inv_arg_item, inv_result;
static int inv_arg_slot;
static unsigned inv_created;
static uintptr_t inv_ptr(const ventry *e, int s) { return e->extra[s >= 6]; }
static unsigned inv_slot_number(int s) { return (unsigned)(s % 6); }

static void inv_init_call(void) {
    ventry *e = inv_args;
    e->cu = (uintptr_t)inv_unit(e->unit);
    if (!e->cu) return;
    e->main_inv = rdu(e->cu + inv_offset);
    if (!e->main_inv) return;
    uintptr_t vt = rdu(e->main_inv);
    if (!in_img(vt)) return;

    /* Save games recache the oldest inventory first. Recover occupied candidates
       and configured empty siblings in raw-ID order, excluding the main ability. */
    uintptr_t existing[4] = {0};
    int recover = 0, count = 0;
    for (unsigned i = 0; i < sizeof extra_ids / sizeof extra_ids[0]; i++) {
        uintptr_t x = (uintptr_t)inv_ability((void *)e->cu, extra_ids[i], 0, 1, 1, 1, 0);
        if (!x || x == e->main_inv || rdu(x) != vt) continue;
        existing[i] = x;
        if (rdu(x + 0x58) && rdu(x + 0x58) != rdu(x + 0x54)) recover = 1;
        /* The saved array can contain items above the default inv1 limit. */
        for (unsigned s = 0; s < 6; s++) {
            uintptr_t ref = x + 0x74 + 12 * s;
            if (rdu(ref) != UINT32_MAX || rdu(ref + 4) != UINT32_MAX) recover = 1;
        }
    }
    if (extra_discover && !recover) return;
    if (recover) {
        for (unsigned i = 0; i < sizeof extra_ids / sizeof extra_ids[0] && count < 2; i++) {
            if (!existing[i]) continue;
            e->extra_id[count] = extra_ids[i];
            e->extra[count++] = existing[i];
        }
    }
    for (unsigned i = 0; i < sizeof extra_ids / sizeof extra_ids[0] && count < 2; i++) {
        u32 id = extra_ids[i];
        uintptr_t data = (uintptr_t)inv_data(id, 0);
        if (existing[i] || !data || rdu(data + 0x30) != FC('A','I','n','v') ||
            O2(N_GetUnitAbilityLevel, e->unit, id)) continue;
        int added = B2(N_UnitAddAbility, e->unit, id);
        uintptr_t x = rdu(e->cu + inv_offset);
        if (!inv_heap_write(e->cu + inv_offset, (u32)e->main_inv, 4)) return;
        if (!added) break;
        inv_created |= 1u << count;
        e->extra_id[count] = id;
        if (!x || x == e->main_inv || rdu(x) != vt) return;
        e->extra[count++] = x;
    }
    if (!count || (!recover && count != 2)) return;
    if (count == 1) L("[inventory] u=%08X only one recoverable inventory, X1 uses stash", e->unit);
    for (int j = 0; j < count; j++) if (!inv_configure(e, j)) {
        if (!recover) return;
        L("[inventory] u=%08X X%d recovered with unverified inv1/inv2", e->unit, j);
    }
    inv_result = 1;
}

static void inv_rollback_call(void) {
    for (int j = 0; j < 2; j++) if (inv_created & (1u << j))
        O2(N_UnitRemoveAbility, inv_args->unit, inv_args->extra_id[j]);
}

static void extra_prepare(ventry *e, int discover) {
    if (!e || e->mode || extra_busy || g_guard_tid) return;
    int hero = g_orig[N_IsUnitType] && B2(N_IsUnitType, e->unit, 0);
    if (g_extra_virtual || !inv_ready || !g_veh || !hero) {
        if (!discover) {
            e->mode = -1;
            L("[inventory] u=%08X virtual (%s)", e->unit, g_extra_virtual ? "ini" : (!hero ? "unit is not a hero" : "native unavailable"));
        }
        return;
    }
    extra_busy = 1;
    extra_discover = discover;
    inv_args = e;
    inv_created = inv_result = 0;
    if (guarded(inv_init_call, "initialize extra inventory") && inv_result) {
        e->mode = 1;
        L("[inventory] u=%08X native X0='%c%c%c%c' X1='%c%c%c%c'", e->unit,
          C4(e->extra_id[0]), C4(e->extra_id[1]));
    } else {
        if (inv_created) guarded(inv_rollback_call, "rollback extra inventory");
        if (e->cu && e->main_inv && rdu(e->cu + inv_offset) != e->main_inv)
            inv_heap_write(e->cu + inv_offset, (u32)e->main_inv, 4);
        memset(e->extra, 0, sizeof e->extra);
        memset(e->extra_id, 0, sizeof e->extra_id);
        if (!discover) {
            e->mode = -1;
            L("[inventory] u=%08X virtual (unable to attach both inventories)", e->unit);
        }
    }
    extra_busy = 0;
    if (e->mode == 1) extra_refresh(e);
}

static void extra_init(ventry *e) {
    if (!e) return;
    extra_prepare(e, 0);
    extra_refresh(e);
    if (!g_ext_stats_on) extra_migrate(e);
}

static void inv_refresh_call(void) {
    ventry *e = inv_args;
    uintptr_t cu = (uintptr_t)inv_unit(e->unit);
    if (!cu) return;
    uintptr_t primary = rdu(cu + inv_offset);
    if (cu != e->cu) {
        if (!primary) return;
        e->cu = cu;
        e->main_inv = primary;
    }
    int valid[2] = {0};
    for (int j = 0; j < 2; j++) if (e->extra_id[j]) {
        uintptr_t x = (uintptr_t)inv_ability((void *)cu, e->extra_id[j], 0, 1, 1, 1, 0);
        if (!x) continue;
        uintptr_t copy = rdu(x + 0x58);
        uintptr_t keep = inv2_record(copy, rdu(x + 0x50));
        u32 tag = keep ? rdu(keep + 0x1C) : 0;
        if (x != e->extra[j] || !copy || copy == rdu(x + 0x54) ||
            tag < 1 || tag > 3 || (tag == 1 ? RB(keep) : rdu(keep)) || inv_size((void *)x) != 6) {
            e->extra[j] = x;
            if (!inv_configure(e, j)) L("[inventory] u=%08X failed to reconfigure X%d", e->unit, j);
        }
        valid[j] = 1;
    }
    if (!primary && e->main_inv && rdu(e->main_inv + 0x30) == cu &&
        !(rdu(e->main_inv + 0x20) & 8) && in_img(rdu(e->main_inv))) {
        /* Removing an extra AInv can clear the unit's cached main pointer. */
        inv_heap_write(cu + inv_offset, (u32)e->main_inv, 4);
    } else if (primary && (primary == e->extra[0] || primary == e->extra[1])) {
        uintptr_t main = e->main_inv;
        if (!main || rdu(main) != rdu(primary) || rdu(main + 0x30) != rdu(primary + 0x30)) return;
        u32 id = rdu(main + 0x34);
        if (id != FC('A','I','n','v') &&
            (uintptr_t)inv_ability((void *)cu, id, 0, 1, 1, 1, 0) != main) return;
        if (!inv_heap_write(cu + inv_offset, (u32)main, 4)) return;
    } else if (primary) e->main_inv = primary;
    for (int s = 0; s < EXT; s++) {
        unsigned mask = 1u << s;
        if (e->item[s] && !(e->native_slots & mask)) continue;
        void *obj = valid[s >= 6] ? inv_slot((void *)inv_ptr(e, s), inv_slot_number(s)) : NULL;
        u32 it = obj ? inv_handle(obj, 1) : 0;
        if (it == e->item[s]) continue;
        if (e->item[s]) {
            L("[inventory] u=%08X slot %d changed outside hooks (was %08X)", e->unit, s + 6, e->item[s]);
            cap_release(e->unit, vindex(e), s);
        }
        e->item[s] = it;
        e->itype[s] = it ? O1(N_GetItemTypeId, it) : 0;
        e->native_slots = it ? e->native_slots | mask : e->native_slots & ~mask;
    }
    inv_result = 1;
}

static void extra_refresh(ventry *e) {
    if (!e || e->mode != 1 || extra_busy || g_guard_tid) return;
    extra_busy = 1;
    inv_args = e; inv_result = 0;
    guarded(inv_refresh_call, "refresh extra inventory");
    extra_busy = 0;
}

static void inv_put_call(void) {
    ventry *e = inv_args;
    int s = inv_arg_slot;
    void *inv = (void *)inv_ptr(e, s), *obj = inv_item(inv_arg_item);
    if (!inv || !obj || (uintptr_t)inv !=
        (uintptr_t)inv_ability((void *)e->cu, e->extra_id[s >= 6], 0, 1, 1, 1, 0) ||
        inv_slot(inv, inv_slot_number(s))) return;
    inv_put(inv, obj, inv_slot_number(s), 0);
    if (e->unit && O1(N_GetItemTypeId, inv_arg_item))
        inv_result = inv_slot(inv, inv_slot_number(s)) == obj;
}

static int extra_put(ventry *e, int s, u32 it) {
    if (!it || extra_busy || g_guard_tid || !inv_ptr(e, s) || e->item[s] ||
        B1(N_IsItemOwned, it) || powerup(it)) return 0;
    u32 type = O1(N_GetItemTypeId, it);
    if (!type) return 0;
    e->item[s] = it; e->itype[s] = type; e->native_slots |= 1u << s;
    extra_busy = 1;
    inv_args = e; inv_arg_slot = s; inv_arg_item = it; inv_result = 0;
    int ok = guarded(inv_put_call, "put extra item") && inv_result;
    extra_busy = 0;
    if (!ok) {
        e->item[s] = e->itype[s] = 0;
        e->native_slots &= ~(1u << s);
        extra_refresh(e);
        return e->item[s] == it;
    }
    O2(N_SetItemVisible, it, 0);
    return 1;
}

static void inv_take_call(void) {
    ventry *e = inv_args;
    int s = inv_arg_slot;
    void *inv = (void *)inv_ptr(e, s);
    if (!inv || (uintptr_t)inv !=
        (uintptr_t)inv_ability((void *)e->cu, e->extra_id[s >= 6], 0, 1, 1, 1, 0)) return;
    void *obj = inv_slot(inv, inv_slot_number(s));
    if (!obj || obj != inv_item(inv_arg_item)) return;
    inv_remove(inv, obj);
    inv_result = inv_slot(inv, inv_slot_number(s)) != obj;
}

static int extra_take(ventry *e, int s) {
    if (extra_busy || g_guard_tid) return 0;
    u32 it = e->item[s];
    e->item[s] = 0;
    extra_busy = 1;
    inv_args = e; inv_arg_slot = s; inv_arg_item = it; inv_result = 0;
    int ok = guarded(inv_take_call, "remove extra item") && inv_result;
    extra_busy = 0;
    if (ok) e->native_slots &= ~(1u << s);
    else e->item[s] = it;
    return ok;
}

static int extra_restore(ventry *e, int s, u32 it, capent c) {
    int hero = c.used && cap_hero(e->unit);
    int before[4] = {0}, dropped[4];
    if (hero) cap_read(e->unit, before);
    if (!extra_store(e->unit, e, s, it)) return 0;
    c.active = 0;
    if (e->native_slots & (1u << s)) {
        for (int k = 0; k < 4; k++) {
            dropped[k] = before[k];
            before[k] -= c.dst[k];
            c.dst[k] = 0;
        }
        cap_missing(e->unit, &c, before, dropped, hero);
    } else if (g_ext_stats_on) cap_set_active(e->unit, &c, 1);
    g_cap[vindex(e)][s] = c;
    return 1;
}

static int extra_swap(ventry *e, int from, int to) {
    if (from == to) return 1;
    capent a = g_cap[vindex(e)][from], b = g_cap[vindex(e)][to];
    u32 first = unstash(e->unit, e, from, 1), second = 0;
    if (!first) return 0;
    if (!vslot_valid(e, to) || (second = unstash(e->unit, e, to, 1))) {
        if (extra_restore(e, to, first, a)) {
            if (!second || extra_restore(e, from, second, b)) return 1;
            first = unstash(e->unit, e, to, 1);
        }
    }
    if (first && !e->item[from]) extra_restore(e, from, first, a);
    if (second && !e->item[to]) extra_restore(e, to, second, b);
    return 0;
}

static void extra_migrate(ventry *e) {
    if (e->mode != 1 || extra_busy || g_guard_tid) return;
    /* v8.23: take every slot out first, then restore. Interleaving let a hidden virtual copy of a duplicate
       ability coexist with a native item's copy, and UnitRemoveAbility then removed the item's copy (stats
       leaked after the item was later removed). */
    u32 its[EXT]; capent cs[EXT]; int n = 0, ss[EXT];
    for (int s = 0; s < EXT; s++) {
        if (!vslot_valid(e, s) || (int)((e->native_slots >> s) & 1) == g_ext_stats_on) continue;
        cs[n] = g_cap[vindex(e)][s];
        its[n] = unstash(e->unit, e, s, 1);
        if (its[n]) ss[n++] = s;
    }
    for (int i = 0; i < n; i++) extra_restore(e, ss[i], its[i], cs[i]);
}

static void extra_probe(u32 u) {
    if (!u || !inv_ready || g_extra_virtual || extra_busy || !ext_unit(u)) return;
    if (vfind(u)) return;
    /* Most heroes have none of the four raw IDs. Keep the fixed table free for
       heroes that actually use an extra slot. */
    for (unsigned i = 0; i < sizeof extra_ids / sizeof extra_ids[0]; i++) {
        if (!O2(N_GetUnitAbilityLevel, u, extra_ids[i])) continue;
        ventry *e = vget(u);
        extra_prepare(e, 1);
        if (e && !e->mode) memset(e, 0, sizeof *e);
        else if (e && !g_ext_stats_on) extra_migrate(e);
        return;
    }
}

static void extra_tick(void) {
    if (extra_busy || g_guard_tid) return;
    for (int i = 0; i < MAXU; i++) if (g_v[i].unit) {
        ventry *e = vfind(g_v[i].unit);
        if (!e) continue;
        if (!e->mode && ext_unit(e->unit)) extra_prepare(e, 1);
        if (e->mode == 1) {
            extra_refresh(e);
            if (!g_ext_stats_on) extra_migrate(e);
        }
    }
}

static void extra_toggle(void) {
    extra_tick();
    if (!g_ext_stats_on || extra_busy || g_guard_tid) return;
    for (int i = 0; i < MAXU; i++) if (g_v[i].mode == 1) extra_migrate(&g_v[i]);
}

static void extra_dump(u32 u, ventry *e) {
    L("[inventory] u=%08X mode=%s stats=%s native slots=%02X",
      u, e && e->mode == 1 ? "native" : (g_extra_virtual || !inv_ready || (e && e->mode < 0) ? "virtual" : "idle"),
      g_ext_stats_on ? "on" : "off", e ? e->native_slots : 0);
    if (g_orig[N_BlzGetUnitAttackCooldown])
        for (int attack = 0; attack < 2; attack++)
            L("[inventory] attack %d cooldown %.4f", attack, f_of(O2(N_BlzGetUnitAttackCooldown, u, attack)));
}

/* v8.35 / v8.36 harvest rates. 1.31.1.12164 harvest abilities copy their object data (level 1) into the instance at Init and
   every trip / chop / tick reads those members, so BlzSetAbilityIntegerLevelField (per-instance level data at +0x58) never
   reaches a worker. Members (class checked by RTTI, value = map value x multiplier):
     Ahar CAbilityHarvest       +0x198 gold per trip (DataC), +0x19C lumber per trip (DataB), +0x1DC lumber per chop (DataA)
     Ahrl CAbilityHarvestLumber +0x19C lumber per trip (DataB), +0x1DC lumber per chop (DataA)
     Awha CAbilityWispHarvest   +0x1A8 lumber per tick (DataA)
     Aegm CAbilityEntangledGoldMine / Abgm CAbilityBlightedGoldMine (on the player's mine) +0x94 gold per tick (DataA)
   The worker really carries it, the mine / tree loses it, the gathered score counts it, F10 saves keep it.
   JASS: UnitDropItemSlot(unit, null, HV_CODE + n) -> multiplier n (1..100), n = 0 -> the map values again. */
#define HV_CODE 7820000u
#define HV_MAX 100u
typedef struct { u32 id; const char *rtti; unsigned short off[3]; unsigned char data[3]; } hv_kind;
static const hv_kind hv_kinds[] = {
    { FC('A','h','a','r'), ".?AVCAbilityHarvest@@",             { 0x198, 0x19C, 0x1DC }, { 0x60, 0x40, 0x20 } },
    { FC('A','h','r','l'), ".?AVCAbilityHarvestLumber@@",       { 0x19C, 0x1DC, 0 },     { 0x40, 0x20, 0 } },
    { FC('A','w','h','a'), ".?AVCAbilityWispHarvest@@",         { 0x1A8, 0, 0 },         { 0x20, 0, 0 } },
    { FC('A','e','g','m'), ".?AVCAbilityEntangledGoldMine@@",   { 0x94, 0, 0 },          { 0x20, 0, 0 } },
    { FC('A','b','g','m'), ".?AVCAbilityBlightedGoldMine@@",    { 0x94, 0, 0 },          { 0x20, 0, 0 } },
};
static int hv_is_class(uintptr_t ab, const char *want) {
    char name[48];
    size_t n = strlen(want) + 1;
    u32 vt = rdu(ab), col = vt ? rdu(vt - 4) : 0, td = col ? rdu(col + 12) : 0;
    return n <= sizeof name && td && rd(td + 8, name, n) && !memcmp(name, want, n);
}
static uintptr_t hv_rec(uintptr_t data, u32 level) {
    if (!data) return 0;
    u32 count = rdu(data + 0x67C); uintptr_t base = data + 0x4C;
    if (count == UINT32_MAX) { count = rdu(data + 0x4C); base = rdu(data + 0x50); }
    return base && level < count && level < 256 ? base + level * 0x18C : 0;
}
/* returns how many harvest / mine abilities of the unit now run at the multiplier */
static u32 hv_apply(u32 u, u32 mult) {
    void *cu = inv_ready && mult <= HV_MAX ? inv_unit(u) : NULL;
    u32 ok = 0;
    if (!cu) return 0;
    for (unsigned k = 0; k < sizeof hv_kinds / sizeof hv_kinds[0]; k++) {
        const hv_kind *h = &hv_kinds[k];
        uintptr_t ab = (uintptr_t)inv_ability(cu, h->id, 0, 1, 1, 1, 0);
        if (!ab || rdu(ab + 0x34) != h->id || !hv_is_class(ab, h->rtti)) continue;
        uintptr_t r = hv_rec(rdu(ab + 0x54), rdu(ab + 0x50));
        if (!r) continue;
        u32 want[3] = { 0, 0, 0 }, cur[3] = { 0, 0, 0 }, n = 0, bad = 0, chg = 0;
        for (n = 0; n < 3 && h->off[n]; n++) {
            u32 m = rdu(r + h->data[n]), tag = rdu(r + h->data[n] + 0x1C);   /* variant: tag 2 = int; Awha DataA is kept as a real */
            if (tag != 2) {
                float fv; memcpy(&fv, &m, 4);
                if (!(fv >= 0.0f && fv <= 100000.0f) || fv != (float)(u32)fv) { bad = 1; L("[harvest] %c%c%c%c data tag %u value 0x%X skipped", (int)(h->id >> 24), (int)(h->id >> 16 & 255), (int)(h->id >> 8 & 255), (int)(h->id & 255), tag, m); break; }
                m = (u32)fv;
            }
            if (m > 100000) { bad = 1; break; }
            want[n] = mult ? m * mult : m;
            if (want[n] > 100000) want[n] = 100000;
            cur[n] = rdu(ab + h->off[n]);
            if (cur[n] > 1000000) { bad = 1; break; }
            chg |= cur[n] != want[n];
        }
        if (bad) continue;
        if (!chg) { ok++; continue; }
        int w = 1;
        for (u32 i = 0; i < n; i++) if (cur[i] != want[i]) w &= inv_heap_write(ab + h->off[i], want[i], 4);
        if (w) {
            ok++;
            L("[harvest] unit %08X %c%c%c%c x%u: %u/%u/%u -> %u/%u/%u", u, (int)(h->id >> 24), (int)(h->id >> 16 & 255),
              (int)(h->id >> 8 & 255), (int)(h->id & 255), mult, cur[0], cur[1], cur[2], want[0], want[1], want[2]);
        }
    }
    return ok;
}

#include <tlhelp32.h>
/* v8.36 fast build / research / train for chosen units (structures of the players who turned it on).
   0xFD94C0 is the progress-rate factor every construction (CAbilityBuildInProgress vt+0x3A0 0x7AF1A0), training
   (CAbilityTrain 0x939960) and research (CAbilityResearch 0xABAEB0) rate update asks for, with ecx = the unit doing the work;
   the game returns 1.0, or 16.0 under the global WarpTen cheat (CCheatData +4 bit 0x04). The DLL replaces it with the same
   logic plus x FB_MULT for registered units, so AI / other players keep their speed. Only on 12164 (bytes checked).
   JASS: UnitDropItemSlot(u, null, FB_ADD) registers u, FB_DEL removes it, UnitDropItemSlot(null, null, FB_CLEAR) clears all.
   v8.36b per player: UnitDropItemSlot(u, null, FB_PON + pid) marks the owner of u (CPlayer* via the engine's own owner getter
   0xFC15D0, thiscall unit) and FB_POFF + pid unmarks it; the hook then speeds up every unit of a marked player, so a building
   that starts research / training / an upgrade the moment it is created is fast from its first rate query (no registration race). */
#define FB_ADD 7822000u
#define FB_DEL 7822001u
#define FB_CLEAR 7822002u
#define FB_MULT 100.0f
/* v8.37: every address below is a VA for the default image base 0x400000; the real exe may be ASLR-relocated
   (Windows: e.g. base 0x00570000), so each use goes through FB_VA() = VA + (g_base - 0x400000). */
#define FB_IMAGE_BASE 0x400000u
#define FB_VA(a) ((uintptr_t)(a) - FB_IMAGE_BASE + g_base)
#define FB_RVA(a) ((unsigned)((uintptr_t)(a) - FB_IMAGE_BASE))
#define FB_FN 0xFD94C0u
#define FB_ONE 0x1F7C804u       /* float 1.0f */
#define FB_WARP 0x1F7C808u      /* float 16.0f (WarpTen factor) */
#define FB_ROOT_FN 0x6BF7D0u    /* cdecl root(0xD) -> [+0x14] -> [+0x58] CCheatData */
#define FB_REFRESH_FN 0xFBEFE0u
#define FB_MAXU 1024
#define FB_REFRESH 7822003u   /* re-ask every progress ability for its rate: 0xFBEFE0 = what the WarpTen toggle 0xF4FC00 calls
                                 (for each ability of the progress class: vt+0x3A0 0xFBEAF0), so work already running speeds up / slows down */
#define FB_PON 7822010u
#define FB_POFF 7822030u
#define FB_OWNER_FN 0xFC15D0u
static u32 fb_pl[16], fb_uvt;
static int fb_pn;
static const unsigned char fb_orig[16] = { 0x55, 0x8B, 0xEC, 0xA1, 0x04, 0xC8, 0xF7, 0x01, 0x56, 0x8B, 0x75, 0x08, 0x6A, 0x0D, 0x89, 0x06 };
static struct { u32 cu, id; } fb_set[FB_MAXU];
static int fb_n, fb_hooked;
static int fb_hit(u32 obj) {
    for (int i = 0; i < fb_n; i++) if (fb_set[i].cu == obj) return rdu(obj + 0xC) == fb_set[i].id;
    return 0;
}
static int fb_plhit(u32 obj) {
    typedef void *(__attribute__((thiscall)) *own_fn)(void *);
    if (!fb_pn || !fb_uvt || *(volatile u32 *)obj != fb_uvt) return 0;   /* only real CUnit objects reach the owner getter */
    u32 p = (u32)(uintptr_t)((own_fn)FB_VA(FB_OWNER_FN))((void *)(uintptr_t)obj);
    if (!p) return 0;
    for (int i = 0; i < 16; i++) if (fb_pl[i] == p) return 1;
    return 0;
}
static float fb_calc(void *obj) {
    typedef void *(CD *root_fn)(u32);
    float f = *(volatile float *)FB_VA(FB_ONE);
    uintptr_t root = (uintptr_t)((root_fn)FB_VA(FB_ROOT_FN))(0xD), ctx = root ? *(u32 *)(root + 0x14) : 0, cheat = ctx ? *(u32 *)(ctx + 0x58) : 0;
    if (cheat && (*(unsigned char *)(cheat + 4) & 4)) f *= *(volatile float *)FB_VA(FB_WARP);
    if (obj && ((fb_n && fb_hit((u32)(uintptr_t)obj)) || fb_plhit((u32)(uintptr_t)obj))) f *= FB_MULT;
    return f;
}
static float *__attribute__((thiscall)) fb_factor(void *obj, float *out) {
    *out = fb_calc(obj);
    return out;
}

/* v8.38: fallback without any code write. Some Windows setups refuse to make the game's code writable (VirtualProtect fails,
   WriteProcessMemory -> 998). Then the DLL puts a hardware execute breakpoint (DR0 = rate factor, DR7 L0, len 0) on the game's
   threads and a vectored handler answers the call itself: the original is thiscall-like (ecx = unit, [esp+4] = float *out,
   'ret 4', returns out in eax), so the handler writes *out, sets eax = out, eip = [esp], esp += 8. Other exceptions are not touched.
   Test only: environment WC3INV18_FB_HWBP=1 skips the code patch. */
#define FB_HW_MAXT 512
static PVOID fb_veh;
static uintptr_t fb_fn_va;
static unsigned char fb_saved[5];
static volatile LONG fb_hw_hits;
static DWORD fb_hw_tids[FB_HW_MAXT];
static int fb_hw_nt;
static LONG CALLBACK fb_veh_fn(EXCEPTION_POINTERS *ep) {
    CONTEXT *c = ep->ContextRecord;
    if (ep->ExceptionRecord->ExceptionCode != EXCEPTION_SINGLE_STEP || !fb_fn_va || c->Eip != (DWORD)fb_fn_va) return EXCEPTION_CONTINUE_SEARCH;
    DWORD *sp = (DWORD *)(uintptr_t)c->Esp;
    float *out = (float *)(uintptr_t)sp[1];
    *out = fb_calc((void *)(uintptr_t)c->Ecx);
    c->Eax = (DWORD)(uintptr_t)out;
    c->Eip = sp[0];
    c->Esp += 8;
    c->Dr6 = 0;
    InterlockedIncrement(&fb_hw_hits);
    return EXCEPTION_CONTINUE_EXECUTION;
}
typedef struct { int on, only_new, set, fail, skipped; DWORD err, err_tid; } fb_hw_job;
static int fb_hw_known(DWORD tid) { for (int i = 0; i < fb_hw_nt; i++) if (fb_hw_tids[i] == tid) return 1; return 0; }
/* runs on a helper thread: it never touches its own context, so the JASS thread that asked can be suspended too */
static DWORD WINAPI fb_hw_worker(LPVOID p) {
    fb_hw_job *j = (fb_hw_job *)p;
    DWORD me = GetCurrentThreadId(), pid = GetCurrentProcessId();
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
    if (snap == INVALID_HANDLE_VALUE) { j->fail++; j->err = GetLastError(); return 0; }
    THREADENTRY32 te; te.dwSize = sizeof te;
    for (BOOL ok = Thread32First(snap, &te); ok; ok = Thread32Next(snap, &te)) {
        if (te.th32OwnerProcessID != pid || te.th32ThreadID == me) continue;
        if (j->on && j->only_new && fb_hw_known(te.th32ThreadID)) { j->skipped++; continue; }
        HANDLE t = OpenThread(THREAD_GET_CONTEXT | THREAD_SET_CONTEXT | THREAD_SUSPEND_RESUME | THREAD_QUERY_INFORMATION, FALSE, te.th32ThreadID);
        if (!t) { j->fail++; j->err = GetLastError(); j->err_tid = te.th32ThreadID; continue; }
        int good = 0;
        if (SuspendThread(t) != (DWORD)-1) {
            CONTEXT c; memset(&c, 0, sizeof c); c.ContextFlags = CONTEXT_DEBUG_REGISTERS;
            if (GetThreadContext(t, &c)) {
                if (j->on) { c.Dr0 = (DWORD)fb_fn_va; c.Dr7 = (c.Dr7 & ~0x000F0003u) | 1u; }   /* L0, RW0 = 00 (execute), LEN0 = 00 */
                else if (c.Dr0 == (DWORD)fb_fn_va) { c.Dr0 = 0; c.Dr7 &= ~0x000F0003u; }
                c.ContextFlags = CONTEXT_DEBUG_REGISTERS;
                good = SetThreadContext(t, &c) ? 1 : 0;
            }
            if (!good) { j->err = GetLastError(); j->err_tid = te.th32ThreadID; }
            ResumeThread(t);
        } else { j->err = GetLastError(); j->err_tid = te.th32ThreadID; }
        CloseHandle(t);
        /* a thread that refused (e.g. a system thread) is remembered too, so the 5 s check does not retry / log it again */
        if (j->on && !fb_hw_known(te.th32ThreadID) && fb_hw_nt < FB_HW_MAXT) fb_hw_tids[fb_hw_nt++] = te.th32ThreadID;
        if (good) j->set++; else j->fail++;
    }
    CloseHandle(snap);
    return 0;
}
static int fb_hw_apply(int on, int only_new, fb_hw_job *j) {
    memset(j, 0, sizeof *j); j->on = on; j->only_new = only_new;
    HANDLE h = CreateThread(NULL, 0, fb_hw_worker, j, 0, NULL);
    if (!h) { j->fail = 1; j->err = GetLastError(); return 0; }
    WaitForSingleObject(h, 5000);
    CloseHandle(h);
    return j->set;
}
static DWORD fb_hw_last;
/* new game threads (rare): checked at most every 5 s from the 1 s JASS sweep */
static void fb_hw_refresh(void) {
    if (fb_hooked != 2 || GetTickCount() - fb_hw_last < 5000) return;
    fb_hw_last = GetTickCount();
    fb_hw_job j;
    fb_hw_apply(1, 1, &j);
    if (j.set || j.fail) L("[fast] hwbp: %d new thread(s) armed, %d failed (error %lu), %ld calls answered so far", j.set, j.fail, j.err, (long)fb_hw_hits);
}
static int fb_env_hwbp(void) { wchar_t v[4]; DWORD n = GetEnvironmentVariableW(L"WC3INV18_FB_HWBP", v, 4); return n == 1 && v[0] == L'1'; }
static void fb_diag(uintptr_t fn, DWORD vp_err, DWORD wpm_err) {
    MEMORY_BASIC_INFORMATION mbi; memset(&mbi, 0, sizeof mbi);
    SIZE_T q = VirtualQuery((void *)fn, &mbi, sizeof mbi);
    L("[fast] diag: VirtualProtect error %lu, WriteProcessMemory error %lu; page %08X: query=%u State=%lX Protect=%lX AllocationProtect=%lX Type=%lX AllocationBase=%08X",
      vp_err, wpm_err, (unsigned)(uintptr_t)mbi.BaseAddress, (unsigned)q, mbi.State, mbi.Protect, mbi.AllocationProtect, mbi.Type, (unsigned)(uintptr_t)mbi.AllocationBase);
    typedef BOOL (WINAPI *gpmp_t)(HANDLE, int, PVOID, SIZE_T);
    HMODULE k32 = GetModuleHandleW(L"kernel32.dll"), nt = GetModuleHandleW(L"ntdll.dll");
    gpmp_t g = k32 ? (gpmp_t)(void *)GetProcAddress(k32, "GetProcessMitigationPolicy") : NULL;
    static const struct { int id; const char *name; } pol[] = { { 2, "DynamicCode" }, { 3, "StrictHandleCheck" }, { 8, "Signature" } };
    for (unsigned i = 0; i < sizeof pol / sizeof pol[0]; i++) {
        DWORD v = 0;
        if (!g) { L("[fast] diag: GetProcessMitigationPolicy not available"); break; }
        if (g(GetCurrentProcess(), pol[i].id, &v, sizeof v)) L("[fast] diag: mitigation %s flags=%08lX", pol[i].name, v);
        else L("[fast] diag: mitigation %s query failed (error %lu)", pol[i].name, GetLastError());
    }
    static const struct { int ntdll; const char *name; } fns[] = { { 0, "VirtualProtect" }, { 0, "VirtualProtectEx" }, { 1, "NtProtectVirtualMemory" }, { 1, "NtWriteVirtualMemory" } };
    for (unsigned i = 0; i < sizeof fns / sizeof fns[0]; i++) {
        HMODULE m = fns[i].ntdll ? nt : k32;
        unsigned char *b = m ? (unsigned char *)(void *)GetProcAddress(m, fns[i].name) : NULL;
        unsigned char x[8] = { 0 };
        if (!b || !rd((uintptr_t)b, x, sizeof x)) { L("[fast] diag: %s not found", fns[i].name); continue; }
        L("[fast] diag: %s at %08X starts %02X %02X %02X %02X %02X %02X %02X %02X%s", fns[i].name, (unsigned)(uintptr_t)b, x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7],
          (x[0] == 0xE9 || (x[0] == 0xFF && x[1] == 0x25)) ? "  <- jump at entry (hooked or a forwarding stub)" : "");
    }
}
static int fb_hook(void) {
    unsigned char cur[16], want[16], jmp[5];
    DWORD old;
    if (fb_hooked) return fb_hooked > 0;
    fb_hooked = -1;
    uintptr_t fn = FB_VA(FB_FN);
    u32 one = (u32)FB_VA(FB_ONE);
    memcpy(want, fb_orig, sizeof want);
    memcpy(want + 4, &one, 4);   /* mov eax,[1.0f] carries an absolute address that the loader relocates */
    if (!rd(fn, cur, sizeof cur) || memcmp(cur, want, sizeof cur)) {
        L("[fast] rate factor bytes differ at %08X (RVA %07X, base %08X), fast build unavailable", (unsigned)fn, FB_RVA(FB_FN), (unsigned)g_base);
        return 0;
    }
    fb_fn_va = fn;
    memcpy(fb_saved, cur, 5);
    int32_t rel = (int32_t)((uintptr_t)fb_factor - (fn + 5));
    jmp[0] = 0xE9; memcpy(jmp + 1, &rel, 4);
    DWORD vp_err = 0, wpm_err = 0;
    int patched = 0, force_hw = fb_env_hwbp();
    if (force_hw) L("[fast] WC3INV18_FB_HWBP=1 (test) -> code patch skipped");
    else {
        SIZE_T written = 0;
        if (VirtualProtect((void *)fn, 5, PAGE_EXECUTE_READWRITE, &old)) {
            memcpy((void *)fn, jmp, 5);
            VirtualProtect((void *)fn, 5, old, &old);
            patched = 1;
        } else {
            vp_err = GetLastError();
            if (WriteProcessMemory(GetCurrentProcess(), (void *)fn, jmp, 5, &written) && written == 5) patched = 1;
            else wpm_err = GetLastError();
        }
    }
    if (patched) {
        FlushInstructionCache(GetCurrentProcess(), (void *)fn, 5);
        fb_hooked = 1;
        L("[fast] hooked (patch): rate factor %08X (RVA %07X, base %08X), x%.0f; owner %08X, refresh %08X", (unsigned)fn, FB_RVA(FB_FN),
          (unsigned)g_base, (double)FB_MULT, (unsigned)FB_VA(FB_OWNER_FN), (unsigned)FB_VA(FB_REFRESH_FN));
        return 1;
    }
    if (!force_hw) {
        L("[fast] could not patch %08X (RVA %07X) -> trying a hardware breakpoint", (unsigned)fn, FB_RVA(FB_FN));
        fb_diag(fn, vp_err, wpm_err);
    }
    fb_veh = AddVectoredExceptionHandler(1, fb_veh_fn);
    if (!fb_veh) { L("[fast] AddVectoredExceptionHandler failed (error %lu), fast build unavailable", GetLastError()); return 0; }
    fb_hw_job j;
    fb_hw_apply(1, 0, &j);
    if (!j.set) {
        L("[fast] hwbp: SetThreadContext on 0 threads (%d failed, last error %lu on thread %lu), fast build unavailable", j.fail, j.err, j.err_tid);
        RemoveVectoredExceptionHandler(fb_veh); fb_veh = NULL;
        return 0;
    }
    fb_hooked = 2; fb_hw_last = GetTickCount();
    L("[fast] hooked (hwbp): DR0=%08X (RVA %07X, base %08X) on %d thread(s), %d failed (last error %lu), x%.0f", (unsigned)fn, FB_RVA(FB_FN),
      (unsigned)g_base, j.set, j.fail, j.err, (double)FB_MULT);
    return 1;
}
/* match end: undo whatever fb_hook did (the DLL may unload or go dormant afterwards) */
static void fb_unhook(void) {
    if (fb_hooked == 1) {
        DWORD old; SIZE_T w = 0; int ok = 0;
        if (VirtualProtect((void *)fb_fn_va, 5, PAGE_EXECUTE_READWRITE, &old)) { memcpy((void *)fb_fn_va, fb_saved, 5); VirtualProtect((void *)fb_fn_va, 5, old, &old); ok = 1; }
        else ok = WriteProcessMemory(GetCurrentProcess(), (void *)fb_fn_va, fb_saved, 5, &w) && w == 5;
        FlushInstructionCache(GetCurrentProcess(), (void *)fb_fn_va, 5);
        L("[fast] patch removed (%s)", ok ? "ok" : "FAILED");
    } else if (fb_hooked == 2) {
        fb_hw_job j;
        fb_hw_apply(0, 0, &j);
        if (fb_veh) { RemoveVectoredExceptionHandler(fb_veh); fb_veh = NULL; }
        L("[fast] hwbp removed from %d thread(s) (%d failed), %ld calls answered", j.set, j.fail, (long)fb_hw_hits);
    }
    fb_hooked = 0; fb_hw_nt = 0; fb_n = 0; fb_pn = 0; memset(fb_pl, 0, sizeof fb_pl);
}
static u32 fb_cmd(u32 u, u32 s) {
    if (s == FB_REFRESH) { if (fb_hooked > 0) ((void (CD *)(void))FB_VA(FB_REFRESH_FN))(); return fb_hooked > 0; }
    if (s == FB_CLEAR) { if (fb_n || fb_pn) L("[fast] cleared %d units, %d players", fb_n, fb_pn); fb_n = 0; fb_pn = 0; memset(fb_pl, 0, sizeof fb_pl); return 1; }
    void *cu = inv_ready ? inv_unit(u) : NULL;
    u32 c = (u32)(uintptr_t)cu;
    if (!c) return 0;
    if (s >= FB_PON && s < FB_PON + 16) {
        typedef void *(__attribute__((thiscall)) *own_fn)(void *);
        if (!fb_hook()) return 0;
        fb_hw_refresh();
        u32 p = (u32)(uintptr_t)((own_fn)FB_VA(FB_OWNER_FN))(cu);
        if (!p) return 0;
        if (fb_pl[s - FB_PON] != p || fb_uvt != rdu(c)) L("[fast] player %u on (CPlayer 0x%X, unit vt 0x%X)", s - FB_PON, p, rdu(c));
        fb_uvt = rdu(c); fb_pl[s - FB_PON] = p;
        fb_pn = 0; for (int i = 0; i < 16; i++) if (fb_pl[i]) fb_pn++;
        return 1;
    }
    if (s >= FB_POFF && s < FB_POFF + 16) {
        if (fb_pl[s - FB_POFF]) L("[fast] player %u off", s - FB_POFF);
        fb_pl[s - FB_POFF] = 0;
        fb_pn = 0; for (int i = 0; i < 16; i++) if (fb_pl[i]) fb_pn++;
        return 1;
    }
    for (int i = 0; i < fb_n; i++) if (fb_set[i].cu == c || rdu(fb_set[i].cu + 0xC) != fb_set[i].id) {
        fb_set[i] = fb_set[--fb_n]; i--;   /* drop this unit and stale entries (dead / reused memory) */
    }
    if (s == FB_DEL) return 1;
    if (!fb_hook() || fb_n >= FB_MAXU) return 0;
    fb_set[fb_n].cu = c; fb_set[fb_n].id = rdu(c + 0xC); fb_n++;
    return 1;
}

/* v8.42: Khong gioi han food. Engine chan train khi food dung + gia > tran food TOAN CUC (0x1EAF2B0, mac dinh 100,
   nap tu FoodCeiling trong Units\MiscGame.txt); food hieu dung = min(food cap, tran rieng cua nguoi choi, tran toan cuc).
   JASS dat tran rieng + food cap = 10000 cho nguoi choi that (AI giu tran rieng 100 -> van bi gioi han 100) va bao DLL
   nang tran toan cuc: UnitDropItemSlot(null, null, 7824000) = bat, 7824001 = tat, 7824002 = ghi lai (sau load / dinh ky).
   Tra ve 1 neu tran toan cuc dang = 10000. Load save dat lai tran toan cuc ve 100 -> JASS goi 7824002.
   Chi ghi khi exe la 1.31.1.12164 va lenh doc tran (0x688C70: A1 <dia chi>) tro dung vao o nay, gia tri hop le (-1 chua nap, 1..999, 10000). */
#define NF_ON 7824000u
#define NF_OFF 7824001u
#define NF_KEEP 7824002u
#define NF_VAR 0x1EAF2B0u
#define NF_GETTER 0x688C70u
#define NF_VALUE 10000
static int nf_on, nf_saved, nf_orig, nf_bad_logged;
static int nf_check(void) {
    uintptr_t g = FB_VA(NF_GETTER), v = FB_VA(NF_VAR);
    unsigned char op = 0; u32 imm = 0;
    if (!g_base) return 0;
    if (!rd(g, &op, 1) || !rd(g + 1, &imm, 4) || op != 0xA1 || imm != (u32)v) {
        if (!nf_bad_logged) { nf_bad_logged = 1; L("[food] getter 0x%08X (RVA %07X) khong tro toi tran food 0x%08X (op %02X imm %08X, base %08X) -> khong ghi", (unsigned)g, FB_RVA(NF_GETTER), (unsigned)v, op, imm, (unsigned)g_base); }
        return 0;
    }
    return 1;
}
static int nf_write(int val) {
    uintptr_t v = FB_VA(NF_VAR);
    DWORD old; SIZE_T w = 0; int ok;
    if (VirtualProtect((void *)v, 4, PAGE_READWRITE, &old)) { *(volatile int *)v = val; VirtualProtect((void *)v, 4, old, &old); }
    else WriteProcessMemory(GetCurrentProcess(), (void *)v, &val, 4, &w);
    ok = (int)*(volatile int *)v == val;
    return ok;
}
static u32 nf_cmd(u32 s) {
    int cur;
    if (!nf_check()) return 0;
    cur = *(volatile int *)FB_VA(NF_VAR);
    if (s == NF_OFF) {
        if (nf_on) {
            nf_on = 0;
            if (nf_saved && cur == NF_VALUE) L("[food] off: tran toan cuc %d -> %d (%s)", cur, nf_orig, nf_write(nf_orig) ? "ok" : "FAILED");
            else L("[food] off: tran toan cuc dang %d, khong doi", cur);
        }
        return 1;
    }
    if (s == NF_ON && !nf_on) { nf_on = 1; L("[food] on: tran toan cuc dang %d", cur); }
    if (!nf_on) return 0;
    if (cur == NF_VALUE) return 1;
    if (cur == -1) return 0;   /* chua nap hang so: lan goi sau */
    if (cur < 1 || cur > 999) {
        if (!nf_bad_logged) { nf_bad_logged = 1; L("[food] gia tri tran toan cuc bat thuong %d -> khong ghi", cur); }
        return 0;
    }
    if (!nf_saved || s == NF_ON) { nf_orig = cur; nf_saved = 1; }
    else nf_orig = cur;   /* game nap lai (sau load) -> gia tri goc moi */
    if (!nf_write(NF_VALUE)) { L("[food] ghi tran toan cuc %d -> %d THAT BAI", cur, NF_VALUE); return 0; }
    L("[food] tran toan cuc %d -> %d (0x%08X, RVA %07X, base %08X, goc %d)", cur, NF_VALUE, (unsigned)FB_VA(NF_VAR), FB_RVA(NF_VAR), (unsigned)g_base, nf_orig);
    return 1;
}
static void nf_end(void) {
    if (nf_on && nf_saved && nf_check() && *(volatile int *)FB_VA(NF_VAR) == NF_VALUE) {
        L("[food] match end: tra tran toan cuc ve %d (%s)", nf_orig, nf_write(nf_orig) ? "ok" : "FAILED");
    }
    nf_on = 0; nf_saved = 0; nf_bad_logged = 0;
}
