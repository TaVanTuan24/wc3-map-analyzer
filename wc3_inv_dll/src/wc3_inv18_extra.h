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
static void hk_diag(const char *tg, uintptr_t fn, DWORD vp_err, DWORD wpm_err) {
    MEMORY_BASIC_INFORMATION mbi; memset(&mbi, 0, sizeof mbi);
    SIZE_T q = VirtualQuery((void *)fn, &mbi, sizeof mbi);
    L("%s diag: VirtualProtect error %lu, WriteProcessMemory error %lu; page %08X: query=%u State=%lX Protect=%lX AllocationProtect=%lX Type=%lX AllocationBase=%08X", tg,
      vp_err, wpm_err, (unsigned)(uintptr_t)mbi.BaseAddress, (unsigned)q, mbi.State, mbi.Protect, mbi.AllocationProtect, mbi.Type, (unsigned)(uintptr_t)mbi.AllocationBase);
    typedef BOOL (WINAPI *gpmp_t)(HANDLE, int, PVOID, SIZE_T);
    HMODULE k32 = GetModuleHandleW(L"kernel32.dll"), nt = GetModuleHandleW(L"ntdll.dll");
    gpmp_t g = k32 ? (gpmp_t)(void *)GetProcAddress(k32, "GetProcessMitigationPolicy") : NULL;
    static const struct { int id; const char *name; } pol[] = { { 2, "DynamicCode" }, { 3, "StrictHandleCheck" }, { 7, "ControlFlowGuard" }, { 8, "Signature" } };
    for (unsigned i = 0; i < sizeof pol / sizeof pol[0]; i++) {
        DWORD v = 0;
        if (!g) { L("%s diag: GetProcessMitigationPolicy not available", tg); break; }
        if (g(GetCurrentProcess(), pol[i].id, &v, sizeof v)) L("%s diag: mitigation %s flags=%08lX", tg, pol[i].name, v);
        else L("%s diag: mitigation %s query failed (error %lu)", tg, pol[i].name, GetLastError());
    }
    static const struct { int ntdll; const char *name; } fns[] = { { 0, "VirtualProtect" }, { 0, "VirtualProtectEx" }, { 1, "NtProtectVirtualMemory" }, { 1, "NtWriteVirtualMemory" } };
    for (unsigned i = 0; i < sizeof fns / sizeof fns[0]; i++) {
        HMODULE m = fns[i].ntdll ? nt : k32;
        unsigned char *b = m ? (unsigned char *)(void *)GetProcAddress(m, fns[i].name) : NULL;
        unsigned char x[8] = { 0 };
        if (!b || !rd((uintptr_t)b, x, sizeof x)) { L("%s diag: %s not found", tg, fns[i].name); continue; }
        L("%s diag: %s at %08X starts %02X %02X %02X %02X %02X %02X %02X %02X%s", tg, fns[i].name, (unsigned)(uintptr_t)b, x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7],
          (x[0] == 0xE9 || (x[0] == 0xFF && x[1] == 0x25)) ? "  <- jump at entry (hooked or a forwarding stub)" : "");
    }
    {
        unsigned e = 0; unsigned short dc = 0;
        if (g_base && rd(g_base + 0x3C, &e, 4) && rd(g_base + e + 24 + 70, &dc, 2))
            L("%s diag: exe DllCharacteristics=%04X (%s CFG)", tg, dc, (dc & 0x4000) ? "co" : "khong");
    }
}
/* ====== v8.44: bo ghi code dung chung (sel + fast build + cac ban va .text khac) =============
   Mot so may Windows 10/11 tu choi lam trang code (anh MEM_IMAGE) vua GHI vua THUC THI:
   VirtualProtect(PAGE_EXECUTE_READWRITE) tra STATUS_SECTION_PROTECTION (0xC0000045) ->
   ERROR_INVALID_PARAMETER (87), roi WriteProcessMemory loi 998. Thu lan luot nhieu cach, cuoi cung
   tam ha xuong PAGE_READWRITE (bo EXECUTE) de ghi roi tra lai protect goc - ghi tu main thread, rat
   nhanh, khong code nao chay tu trang do trong luc memcpy nen an toan. Log phuong an nao thanh cong. */
enum { CW_XRW, CW_XRW_TNU, CW_XWC, CW_NTP, CW_RW, CW_WPM, CW_NMETH };
static const char *const cw_name[CW_NMETH] = {
    "PAGE_EXECUTE_READWRITE", "PAGE_EXECUTE_READWRITE|TARGETS_NO_UPDATE", "PAGE_EXECUTE_WRITECOPY",
    "NtProtectVirtualMemory truc tiep", "PAGE_READWRITE (bo execute)", "WriteProcessMemory" };
static const char *const cw_abbr[CW_NMETH] = { "XRW", "XRW+TNU", "XWC", "NtP", "RW", "WPM" };
static int cw_method = -1, cw_logged = -1;
static long cw_skip = -1;   /* WC3INV18_CW_SKIP=n (test tren Wine): gia lap n phuong an dau that bai */
static int cw_remap_test = -1, cw_no_remap = -1;   /* WC3INV18_REMAP_TEST=1 / WC3INV18_NO_REMAP=1 */
static int cw_remap_opt = -1;   /* v8.48: WC3INV18_REMAP=1 = opt-in thu nghiem remap .text (mac dinh TAT vi crash luc vao tran) */
static char cw_detail[256];     /* "XRW=87 XRW+TNU=87 XWC=87 NtP=87 RW=87 WPM=998" cho dong diag */
typedef LONG (NTAPI *cw_ntpvm_t)(HANDLE, PVOID *, PSIZE_T, ULONG, PULONG);
static int cw_env1(const wchar_t *name) { wchar_t v[4]; DWORD k = GetEnvironmentVariableW(name, v, 4); return k == 1 && v[0] == L'1'; }
static int cw_vp(uintptr_t a, size_t n, DWORD prot, DWORD *old) {
    if (prot == 0xFFFFFFFFu) {
        static cw_ntpvm_t ntp; HMODULE nt = GetModuleHandleW(L"ntdll.dll");
        if (!ntp) ntp = nt ? (cw_ntpvm_t)(void *)GetProcAddress(nt, "NtProtectVirtualMemory") : NULL;
        if (!ntp) { SetLastError(ERROR_PROC_NOT_FOUND); return 0; }
        PVOID base = (PVOID)a; SIZE_T sz = n; ULONG o = 0;
        LONG st = ntp(GetCurrentProcess(), &base, &sz, PAGE_EXECUTE_READWRITE, &o);
        if (st < 0) { typedef ULONG (WINAPI *r_t)(LONG); static r_t r; if (!r) r = (r_t)(void *)GetProcAddress(nt, "RtlNtStatusToDosError"); SetLastError(r ? r(st) : ERROR_INVALID_PARAMETER); return 0; }
        *old = (DWORD)o; return 1;
    }
    return VirtualProtect((void *)a, n, prot, old);
}
static int cw_raw(uintptr_t a, const void *src, size_t n, int m, DWORD *vperr) {
    DWORD old = 0, prot, tmp;
    switch (m) {
        case CW_XRW: prot = PAGE_EXECUTE_READWRITE; break;
        case CW_XRW_TNU: prot = PAGE_EXECUTE_READWRITE | 0x40000000u; break;   /* PAGE_TARGETS_NO_UPDATE (CFG) */
        case CW_XWC: prot = PAGE_EXECUTE_WRITECOPY; break;
        case CW_NTP: prot = 0xFFFFFFFFu; break;
        case CW_RW: prot = PAGE_READWRITE; break;
        default: return 0;
    }
    if (!cw_vp(a, n, prot, &old)) { *vperr = GetLastError(); return 0; }
    memcpy((void *)a, src, n);
    cw_vp(a, n, old, &tmp);   /* tra lai protect goc */
    FlushInstructionCache(GetCurrentProcess(), (void *)a, n);
    if (memcmp((const void *)a, src, n)) { *vperr = 0; return 0; }
    return 1;
}

/* ====== v8.47: remap mot view MEM_MAPPED (exe duoc loader/packer map thu cong section-by-section)
   sang section pagefile PAGE_EXECUTE_READWRITE cua rieng minh, tai DUNG base, de .text ghi duoc.
   Chi dung khi trang la MEM_MAPPED va moi cach ghi khac deu that bai (section goc tao voi max protect
   EXECUTE_READ -> khong VirtualProtect nao nang duoc). Rui ro: neu map lai tai base that bai -> process
   chet. Da tien kiem (map thu o scratch truoc), chi unmap base ngay truoc khi map lai, log chi tiet. */
typedef LONG (NTAPI *cw_ntcs_t)(PHANDLE, ACCESS_MASK, void *, PLARGE_INTEGER, ULONG, ULONG, HANDLE);
typedef LONG (NTAPI *cw_ntmv_t)(HANDLE, HANDLE, PVOID *, ULONG_PTR, SIZE_T, PLARGE_INTEGER, PSIZE_T, DWORD, ULONG, ULONG);
typedef LONG (NTAPI *cw_ntuv_t)(HANDLE, PVOID);
static int cw_nremap; static uintptr_t cw_remap_base[8]; static int cw_remap_warned;
static int cw_remap_done_for(uintptr_t base) { for (int i = 0; i < cw_nremap && i < 8; i++) if (cw_remap_base[i] == base) return 1; return 0; }
static int cw_remap(const char *tg, uintptr_t addr) {
    MEMORY_BASIC_INFORMATION mbi;
    if (!VirtualQuery((void *)addr, &mbi, sizeof mbi)) { L("%s remap: VirtualQuery loi %lu", tg, GetLastError()); return 0; }
    uintptr_t base = (uintptr_t)mbi.AllocationBase;
    if (!base || cw_remap_done_for(base)) { L("%s remap: base %08X khong hop le / da remap", tg, (unsigned)base); return 0; }
    /* kich thuoc + protect tung vung cua toan view */
    struct { uintptr_t off; SIZE_T sz; DWORD prot; DWORD state; } reg[96]; int nreg = 0;
    SIZE_T total = 0; uintptr_t p = base; MEMORY_BASIC_INFORMATION m2;
    for (;;) {
        if (!VirtualQuery((void *)p, &m2, sizeof m2) || (uintptr_t)m2.AllocationBase != base) break;
        if (nreg < 96) { reg[nreg].off = p - base; reg[nreg].sz = m2.RegionSize; reg[nreg].prot = m2.Protect; reg[nreg].state = m2.State; nreg++; }
        total += m2.RegionSize; p += m2.RegionSize;
        if (total > 0x4000000u) { L("%s remap: view qua lon (%u) -> huy", tg, (unsigned)total); return 0; }
    }
    if (total < 0x1000u || (uintptr_t)(addr - base) >= total) { L("%s remap: size view bat thuong (%u) -> huy", tg, (unsigned)total); return 0; }
    /* AN TOAN: chi remap view thuan code (chi doc / thuc thi). Neu view co vung ghi duoc thi rat co the
       chua du lieu song (.data) -> khong remap de tranh hong trang thai game (vd Wine map ca exe 1 view). */
    for (int i = 0; i < nreg; i++) {
        if (reg[i].state == MEM_COMMIT && (reg[i].prot & (PAGE_READWRITE | PAGE_WRITECOPY | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY))) {
            L("%s remap: view %08X co vung ghi duoc (off %X prot %lX, co the chua du lieu song) -> KHONG remap (an toan)", tg, (unsigned)base, (unsigned)reg[i].off, reg[i].prot);
            return 0;
        }
    }
    HMODULE nt = GetModuleHandleW(L"ntdll.dll");
    cw_ntcs_t NtCreateSection = (cw_ntcs_t)(void *)GetProcAddress(nt, "NtCreateSection");
    cw_ntmv_t NtMapViewOfSection = (cw_ntmv_t)(void *)GetProcAddress(nt, "NtMapViewOfSection");
    cw_ntuv_t NtUnmapViewOfSection = (cw_ntuv_t)(void *)GetProcAddress(nt, "NtUnmapViewOfSection");
    if (!NtCreateSection || !NtMapViewOfSection || !NtUnmapViewOfSection) { L("%s remap: thieu ntdll API -> huy", tg); return 0; }
    L("%s remap: view %08X size %u, %d vung (addr %08X, Type=%lX) - bat dau", tg, (unsigned)base, (unsigned)total, nreg, (unsigned)addr, mbi.Type);
    void *buf = VirtualAlloc(NULL, total, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!buf) { L("%s remap: VirtualAlloc %u loi %lu -> huy", tg, (unsigned)total, GetLastError()); return 0; }
    memcpy(buf, (void *)base, total);
    HANDLE sec = NULL; LARGE_INTEGER sz; sz.QuadPart = (LONGLONG)total;
    LONG st = NtCreateSection(&sec, SECTION_ALL_ACCESS, NULL, &sz, PAGE_EXECUTE_READWRITE, SEC_COMMIT, NULL);
    if (st < 0 || !sec) { L("%s remap: NtCreateSection st=%08lX -> huy", tg, (unsigned long)st); VirtualFree(buf, 0, MEM_RELEASE); return 0; }
    PVOID scratch = NULL; SIZE_T vs = 0;
    st = NtMapViewOfSection(sec, GetCurrentProcess(), &scratch, 0, 0, NULL, &vs, 2 /*ViewUnmap*/, 0, PAGE_EXECUTE_READWRITE);
    if (st < 0 || !scratch) { L("%s remap: map thu (scratch) st=%08lX -> huy (chua dong cham base)", tg, (unsigned long)st); CloseHandle(sec); VirtualFree(buf, 0, MEM_RELEASE); return 0; }
    memcpy(scratch, buf, total); NtUnmapViewOfSection(GetCurrentProcess(), scratch);   /* noi dung giu trong backing */
    /* suspend moi thread khac */
    HANDLE susp[256]; int ns = 0, nsusp = 0, nfail = 0, inregion = 0;
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
    DWORD mypid = GetCurrentProcessId(), mytid = GetCurrentThreadId();
    if (snap != INVALID_HANDLE_VALUE) {
        THREADENTRY32 te; te.dwSize = sizeof te;
        if (Thread32First(snap, &te)) do {
            if (te.th32OwnerProcessID != mypid || te.th32ThreadID == mytid) continue;
            HANDLE th = OpenThread(THREAD_SUSPEND_RESUME | THREAD_GET_CONTEXT, FALSE, te.th32ThreadID);
            if (!th) { nfail++; continue; }
            if (SuspendThread(th) == (DWORD)-1) { nfail++; CloseHandle(th); continue; }
            CONTEXT ctx; ctx.ContextFlags = CONTEXT_CONTROL;
            if (GetThreadContext(th, &ctx) && ctx.Eip >= base && ctx.Eip < base + total) inregion++;
            if (ns < 256) susp[ns++] = th; else CloseHandle(th);
            nsusp++;
        } while (Thread32Next(snap, &te));
        CloseHandle(snap);
    }
    L("%s remap: suspend %d thread (%d loi, %d dang o trong view - base khong doi nen on)", tg, nsusp, nfail, inregion);
    int ok = 0;
    L("%s remap: buoc cuoi - unmap base %08X roi map lai section RWX (DIEM RUI RO NHAT; neu log dung o day thi game chet tai buoc nay)", tg, (unsigned)base);
    st = NtUnmapViewOfSection(GetCurrentProcess(), (PVOID)base);
    if (st < 0) {
        L("%s remap: unmap base %08X st=%08lX -> huy (view cu CON NGUYEN, an toan)", tg, (unsigned)base, (unsigned long)st);
    } else {
        PVOID want = (PVOID)base; SIZE_T vs2 = 0;
        st = NtMapViewOfSection(sec, GetCurrentProcess(), &want, 0, 0, NULL, &vs2, 2, 0, PAGE_EXECUTE_READWRITE);
        if (st < 0 || want != (PVOID)base) {
            L("%s remap: map lai tai base st=%08lX got=%08X - PROCESS SAP CHET (bao user gui log nay)", tg, (unsigned long)st, (unsigned)(uintptr_t)want);
        } else {
            memcpy((void *)base, buf, total);
            FlushInstructionCache(GetCurrentProcess(), (void *)base, total);
            for (int i = 0; i < nreg; i++) { if (reg[i].state == MEM_COMMIT && reg[i].prot && reg[i].prot != PAGE_EXECUTE_READWRITE) { DWORD o2; VirtualProtect((void *)(base + reg[i].off), reg[i].sz, reg[i].prot, &o2); } }
            ok = 1;
        }
    }
    for (int i = 0; i < ns; i++) { ResumeThread(susp[i]); CloseHandle(susp[i]); }
    VirtualFree(buf, 0, MEM_RELEASE); CloseHandle(sec);
    if (ok) { if (cw_nremap < 8) cw_remap_base[cw_nremap] = base; cw_nremap++; L("%s remap: THANH CONG view %08X -> section RWX rieng (tu gio VirtualProtect ghi duoc)", tg, (unsigned)base); }
    return ok;
}

static int code_wr(const char *tg, uintptr_t a, const void *src, size_t n, DWORD *vperr, DWORD *wpmerr) {
    if (cw_skip < 0) { wchar_t v[8]; DWORD k = GetEnvironmentVariableW(L"WC3INV18_CW_SKIP", v, 8); cw_skip = (k == 1 && v[0] >= L'0' && v[0] <= L'5') ? (v[0] - L'0') : 0; }
    if (cw_remap_test < 0) cw_remap_test = cw_env1(L"WC3INV18_REMAP_TEST");
    if (cw_no_remap < 0) cw_no_remap = cw_env1(L"WC3INV18_NO_REMAP");
    *vperr = 0; *wpmerr = 0; int off = 0; cw_detail[0] = 0;
    for (int m = 0; m < CW_NMETH - 1; m++) {
        if (m < cw_skip || cw_remap_test) { off += wsprintfA(cw_detail + off, "%s%s=skip", off ? " " : "", cw_abbr[m]); continue; }
        DWORD e = 0;
        if (cw_raw(a, src, n, m, &e)) { cw_method = m; return 1; }
        off += wsprintfA(cw_detail + off, "%s%s=%lu", off ? " " : "", cw_abbr[m], e);
        if (!*vperr) *vperr = e;
    }
    if (!cw_remap_test) {
        SIZE_T w = 0;
        if (WriteProcessMemory(GetCurrentProcess(), (void *)a, src, n, &w) && w == n) { FlushInstructionCache(GetCurrentProcess(), (void *)a, n); if (!memcmp((const void *)a, src, n)) { cw_method = CW_WPM; return 1; } *wpmerr = (DWORD)-1; }
        else *wpmerr = GetLastError();
        off += wsprintfA(cw_detail + off, "%s%s=%lu", off ? " " : "", cw_abbr[CW_WPM], *wpmerr);
    } else { off += wsprintfA(cw_detail + off, "%s%s=skip", off ? " " : "", cw_abbr[CW_WPM]); }
    /* chua ghi duoc: neu MEM_MAPPED (hoac REMAP_TEST tren MEM_IMAGE de mo phong) thi remap view roi ghi lai.
       v8.48: remap BI TAT MAC DINH - v8.47 remap lam game thoat luc vao tran (sau remap .text khong con la
       vung IMAGE nen bo xu ly ngoai le / DEP (RtlIsValidHandler) tu choi handler trong bo nho khong-phai-image).
       Chi thu remap khi nguoi dung bat ro WC3INV18_REMAP=1 (thu nghiem, rui ro cao). */
    if (cw_remap_opt < 0) cw_remap_opt = cw_env1(L"WC3INV18_REMAP");
    MEMORY_BASIC_INFORMATION mbi;
    if (VirtualQuery((void *)a, &mbi, sizeof mbi) && mbi.State == MEM_COMMIT
            && (mbi.Type == MEM_MAPPED || (cw_remap_test && mbi.Type == MEM_IMAGE))
            && !cw_remap_done_for((uintptr_t)mbi.AllocationBase)) {
        if (cw_no_remap || !(cw_remap_opt || cw_remap_test)) {
            if (!cw_remap_warned) {
                cw_remap_warned = 1;
                L("%s remap: view %08X MEM_MAPPED (quyen toi da chi doc), moi cach ghi .text that bai. REMAP BI TAT MAC DINH (v8.47 remap gay game thoat luc vao tran: .text sau remap khong con la IMAGE nen DEP/RtlIsValidHandler tu choi handler -> crash). Thu nghiem rui ro cao: dat WC3INV18_REMAP=1.", tg, (unsigned)(uintptr_t)mbi.AllocationBase);
            }
            return 0;
        }
        L("%s remap: WC3INV18_REMAP=1 opt-in -> thu remap (RUI RO CAO: co the crash luc vao tran)", tg);
        if (cw_remap(tg, a)) {
            DWORD old = 0, tmp = 0;
            if (cw_vp(a, n, PAGE_EXECUTE_READWRITE, &old)) {
                memcpy((void *)a, src, n); cw_vp(a, n, old, &tmp);
                FlushInstructionCache(GetCurrentProcess(), (void *)a, n);
                if (!memcmp((const void *)a, src, n)) { cw_method = CW_XRW; return 1; }
            }
            L("%s remap: da remap nhung ghi lai van that bai (loi %lu)", tg, GetLastError());
        }
    }
    return 0;
}
static void cw_log_once(const char *tg) {
    if (cw_method >= 0 && cw_method != cw_logged) { cw_logged = cw_method; L("%s ghi code thanh cong bang phuong an: %s%s%s", tg, cw_name[cw_method], cw_nremap ? " (sau remap)" : "", (cw_skip > 0 || cw_remap_test > 0) ? " (co mo phong)" : ""); }
}
static void fb_diag(uintptr_t fn, DWORD vp_err, DWORD wpm_err) { hk_diag("[fast]", fn, vp_err, wpm_err); }
static int fb_hook(void) {
    unsigned char cur[16], want[16], jmp[5];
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
        DWORD cvp = 0, cwpm = 0;
        if (code_wr("[fast]", fn, jmp, 5, &cvp, &cwpm)) patched = 1;
        else { vp_err = cvp; wpm_err = cwpm; }
    }
    if (patched) {
        FlushInstructionCache(GetCurrentProcess(), (void *)fn, 5);
        fb_hooked = 1;
        L("[fast] hooked (patch): rate factor %08X (RVA %07X, base %08X), x%.0f; owner %08X, refresh %08X", (unsigned)fn, FB_RVA(FB_FN),
          (unsigned)g_base, (double)FB_MULT, (unsigned)FB_VA(FB_OWNER_FN), (unsigned)FB_VA(FB_REFRESH_FN));
        cw_log_once("[fast]");
        return 1;
    }
    if (!force_hw) {
        L("[fast] could not patch %08X (RVA %07X) -> trying a hardware breakpoint", (unsigned)fn, FB_RVA(FB_FN));
        fb_diag(fn, vp_err, wpm_err);
        L("[fast] diag: code_wr tung phuong an: %s", cw_detail);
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
        DWORD cvp = 0, cwpm = 0; int ok = code_wr("[fast]", fb_fn_va, fb_saved, 5, &cvp, &cwpm);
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

/* v8.43: Chon toi da 24 unit (thay vi 12). Engine 1.31.1 luu selection bang danh sach lien ket, gioi han 12 la cac hang so
   rai rac (them unit cuc bo / dong bo, CSelectionManager, gui / nhan lenh mang 0x16 0x17 0x18, nhom Ctrl+so) -> doi 0x0C thanh 0x18.
   6 ham xu ly lenh order (0x10..0x15) chep cac unit dang chon vao MANG 12 PHAN TU TREN STACK (callback them khong kiem tra) ->
   >12 unit se ghi de cookie / SEH / dia chi tra ve (crash 0x01344EDE). Giai phap: bao ham xu ly + callback (jmp 5/6 byte):
   lenh duoc chay lai theo tung dot <= 12 unit (dot k chi cho callback nhan unit thu tu [12k, 12k+12) trong lan duyet).
   Lenh "chi 1 unit" (co 0x0004 o cmd+0x18) chi chay dot dau. Tat ca may cung DLL -> ket qua giong nhau (khong lech).
   JASS: UnitDropItemSlot(null, null, 7825000) = bat, 7825001 = tat (chi tra hang so ve 12; giu bao ham den het tran), 7825002 = trang thai.
   Het tran: tra lai toan bo byte goc. Kiem tra byte goc truoc khi ghi; ghi loi -> khoi phuc va tat. */
#define SEL_ON 7825000u
#define SEL_OFF 7825001u
#define SEL_STATE 7825002u
#define SEL_MAX 48
static int sel_limit = 12;   /* gioi han chon dang ap: 12 (tat) / 24 / 36 / 48 */
static int sel_valid(int n) { return n == 12 || n == 24 || n == 36 || n == 48; }
#define SEL_CHUNK 12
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
static const u32 sel_hva[6] = { 0x105B0E0u, 0x105B4A0u, 0x105BC40u, 0x105C870u, 0x105CF10u, 0x105D940u };   /* order handlers, cdecl (cmd) */
/* ForEach callbacks used inside the 6 handlers, cdecl (unit, ctx): 6 append callbacks + 2 pre-passes (0x105EF30, 0x105A470).
   All are windowed, so every pass of one batch sees exactly the same <= 12 units (as if only they were selected). */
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
static unsigned char sel_hsave[6][8], sel_csave[SEL_NCB][8];
static unsigned char *sel_tramp;
static int sel_hooked, sel_immon, sel_on, sel_fail;
static void *sel_u[128];
static int sel_nu, sel_lo, sel_hi, sel_act, sel_first;
static long sel_chunks;
/* ghi code: VirtualProtect, loi thi WriteProcessMemory; luu loi + dia chi cho dong diag.
   WC3INV18_SEL_FAILAT=n (chi de test): gia lap loi 998 o lan ghi thu n (dem ca lan ghi thu) -> kiem tra tat sach / khoi phuc. */
static long sel_wrn, sel_failat;
static DWORD sel_vperr, sel_wpmerr;
static uintptr_t sel_erra;
static int sel_wr(uintptr_t a, const void *src, size_t n, DWORD *err) {
    sel_wrn++;
    if (sel_failat > 0 && sel_wrn == sel_failat) {
        sel_vperr = ERROR_INVALID_PARAMETER; sel_wpmerr = ERROR_NOACCESS; sel_erra = a; *err = (sel_vperr << 16) | (sel_wpmerr & 0xFFFF);
        L("[sel] test: gia lap loi 87/998 o lan ghi %ld (%08X)", sel_wrn, (unsigned)a);
        return 0;
    }
    DWORD vperr = 0, wpmerr = 0;
    if (!code_wr("[sel]", a, src, n, &vperr, &wpmerr)) { sel_vperr = vperr; sel_wpmerr = wpmerr; sel_erra = a; *err = (vperr << 16) | (wpmerr & 0xFFFF); return 0; }
    return 1;
}
static int sel_pass(void *u) {
    int k;
    for (k = 0; k < sel_nu; k++) if (sel_u[k] == u) break;
    if (k == sel_nu) { if (!sel_first || sel_nu >= 128) return 0; sel_u[sel_nu++] = u; }
    return k >= sel_lo && k < sel_hi;
}
#define SEL_CB(i) static unsigned char CD sel_cb##i(void *u, void *c) { if (sel_act && !sel_pass(u)) return 1; return sel_corig[i](u, c); }
SEL_CB(0) SEL_CB(1) SEL_CB(2) SEL_CB(3) SEL_CB(4) SEL_CB(5) SEL_CB(6) SEL_CB(7)
static unsigned char sel_run(int i, u32 a, u32 b, u32 c, u32 d) {
    unsigned char r;
    int tot, lo;
    if (sel_act || !a) return sel_horig[i](a, b, c, d);   /* long nhau: chay thang */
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
/* check every site first (nothing is written unless all bytes match) */
static int sel_check(void) {
    unsigned char cur[8];
    for (int j = 0; j < SEL_NIMM; j++) {
        uintptr_t a = FB_VA(sel_imm[j].va);
        if (!rd(a, cur, sel_imm[j].n)) { L("[sel] diag: khong doc duoc %08X (RVA %07X)", (unsigned)a, FB_RVA(sel_imm[j].va)); return -1 - j; }
        if (memcmp(cur, sel_imm[j].b, sel_imm[j].k) || memcmp(cur + sel_imm[j].k + 1, sel_imm[j].b + sel_imm[j].k + 1, sel_imm[j].n - sel_imm[j].k - 1) ||
            (cur[sel_imm[j].k] != 0x0C && cur[sel_imm[j].k] != 24 && cur[sel_imm[j].k] != 36 && cur[sel_imm[j].k] != 48)) {
            L("[sel] byte khac o %08X (RVA %07X): %02X %02X %02X %02X -> khong patch", (unsigned)a, FB_RVA(sel_imm[j].va), cur[0], cur[1], cur[2], cur[3]);
            return -1 - j;
        }
    }
    for (int i = 0; i < 6; i++) {
        uintptr_t h = FB_VA(sel_hva[i]);
        if (!rd(h, cur, 5) || memcmp(cur, sel_hpro, 5)) { L("[sel] dau ham lenh %08X khac (%02X %02X %02X %02X %02X) -> khong patch", (unsigned)h, cur[0], cur[1], cur[2], cur[3], cur[4]); return -100 - i; }
    }
    for (int i = 0; i < SEL_NCB; i++) {
        uintptr_t c = FB_VA(sel_cb[i].va);
        if (!rd(c, cur, sel_cb[i].n) || memcmp(cur, sel_cb[i].b, sel_cb[i].n)) { L("[sel] dau callback %08X khac (%02X %02X %02X %02X) -> khong patch", (unsigned)c, cur[0], cur[1], cur[2], cur[3]); return -200 - i; }
    }
    return 1;
}
/* so cho (tren 33) dang mang dung byte goc cua game: dung de xac nhan "tat sach" sau loi */
static int sel_orig_ok(void) {
    int ok = 0;
    for (int j = 0; j < SEL_NIMM; j++) { const unsigned char *a = (const unsigned char *)FB_VA(sel_imm[j].va); ok += !memcmp(a, sel_imm[j].b, sel_imm[j].n); }
    for (int i = 0; i < 6; i++) ok += !memcmp((const void *)FB_VA(sel_hva[i]), sel_hpro, 5);
    for (int i = 0; i < SEL_NCB; i++) ok += !memcmp((const void *)FB_VA(sel_cb[i].va), sel_cb[i].b, sel_cb[i].n);
    return ok;
}
#define SEL_NSITE (SEL_NIMM + 6 + SEL_NCB)
static void sel_fail_diag(const char *stage) {
    L("[sel] diag: ghi code that bai (%s) o %08X (RVA %07X): VirtualProtect loi %lu, WriteProcessMemory loi %lu",
      stage, (unsigned)sel_erra, sel_erra ? (unsigned)(sel_erra - g_base) : 0u, sel_vperr, sel_wpmerr);
    if (sel_erra) hk_diag("[sel]", sel_erra, sel_vperr, sel_wpmerr);
    L("[sel] diag: code_wr tung phuong an: %s", cw_detail);
    L("[sel] diag: da tat chon 24 - %d/%d cho dang la byte goc cua game%s", sel_orig_ok(), SEL_NSITE, sel_orig_ok() == SEL_NSITE ? " (sach, khong va do)" : " (CANH BAO: con cho chua tra lai)");
}
/* thu ghi lai dung byte dang co o moi cho -> biet truoc co ghi duoc khong ma chua doi gi */
static int sel_probe(void) {
    unsigned char cur[8];
    DWORD err = 0;
    for (int j = 0; j < SEL_NIMM; j++) { uintptr_t a = FB_VA(sel_imm[j].va); memcpy(cur, (void *)a, sel_imm[j].n); if (!sel_wr(a, cur, sel_imm[j].n, &err)) return 0; }
    for (int i = 0; i < 6; i++) { uintptr_t a = FB_VA(sel_hva[i]); memcpy(cur, (void *)a, 5); if (!sel_wr(a, cur, 5, &err)) return 0; }
    for (int i = 0; i < SEL_NCB; i++) { uintptr_t a = FB_VA(sel_cb[i].va); memcpy(cur, (void *)a, sel_cb[i].n); if (!sel_wr(a, cur, sel_cb[i].n, &err)) return 0; }
    return 1;
}
static int sel_detour(uintptr_t at, int len, void *to, unsigned char *tr, unsigned char *save, DWORD *err) {
    unsigned char j[8];
    int32_t rel;
    memcpy(save, (void *)at, len);
    memcpy(tr, (void *)at, len);
    tr[len] = 0xE9; rel = (int32_t)((at + len) - ((uintptr_t)tr + len + 5)); memcpy(tr + len + 1, &rel, 4);
    j[0] = 0xE9; rel = (int32_t)((uintptr_t)to - (at + 5)); memcpy(j + 1, &rel, 4);
    for (int k = 5; k < len; k++) j[k] = 0x90;
    return sel_wr(at, j, len, err);
}
/* doi 19 hang so; loi giua chung khi BAT -> tra lai cac cho da doi (khong de nua 12 nua 24) */
static int sel_imm_set(int n) {
    DWORD err = 0;
    if (n < 12) n = 12;                                 /* v8.52: an toan - khong bao gio ghi gia tri < 12 (vd 0) vao code game */
    unsigned char v = (unsigned char)n, back = 0x0C;   /* n==12 -> 0x0C = tra lai byte goc */
    int ok = 1;
    for (int j = 0; j < SEL_NIMM; j++) {
        uintptr_t a = FB_VA(sel_imm[j].va) + sel_imm[j].k;
        if (*(volatile unsigned char *)a == v) continue;
        if (!sel_wr(a, &v, 1, &err)) {
            L("[sel] ghi %08X THAT BAI (loi %lu / %lu)", (unsigned)a, err >> 16, err & 0xFFFF);
            ok = 0;
            if (n > 12) {
                for (int i = 0; i < j; i++) { uintptr_t b = FB_VA(sel_imm[i].va) + sel_imm[i].k; if (*(volatile unsigned char *)b != back && !sel_wr(b, &back, 1, &err)) L("[sel] CANH BAO: khong tra lai duoc %08X", (unsigned)b); }
                sel_immon = 0; sel_limit = 12;
                return 0;
            }
        }
    }
    sel_immon = (n > 12); sel_limit = n;
    return ok;
}
static void sel_unhook(const char *why) {
    DWORD err = 0;
    if (sel_immon) sel_imm_set(12);   /* v8.52: tra 19 hang so ve byte goc 0x0C (truoc day sel_imm_set(0) ghi nham 0x00 -> vao lai map bao loi) */
    if (sel_hooked) {
        for (int i = 0; i < 6; i++) { if (sel_horig[i] && !sel_wr(FB_VA(sel_hva[i]), sel_hsave[i], 5, &err)) L("[sel] CANH BAO: khong tra lai duoc ham lenh %08X", (unsigned)FB_VA(sel_hva[i])); sel_horig[i] = 0; }
        for (int i = 0; i < SEL_NCB; i++) { if (sel_corig[i] && !sel_wr(FB_VA(sel_cb[i].va), sel_csave[i], sel_cb[i].n, &err)) L("[sel] CANH BAO: khong tra lai duoc callback %08X", (unsigned)FB_VA(sel_cb[i].va)); sel_corig[i] = 0; }
        L("[sel] go bo (%s): tra byte goc, %ld dot chia lenh", why, sel_chunks);
    }
    sel_hooked = 0;   /* trampolines stay allocated (a game thread may still be returning through one) */
}
static int sel_hook(void) {
    DWORD err = 0;
    wchar_t ev[12];
    if (sel_hooked) return 1;
    if (sel_fail) return 0;
    if (!g_base) return 0;
    sel_failat = 0;
    if (GetEnvironmentVariableW(L"WC3INV18_SEL_FAILAT", ev, 12) - 1u < 11u) { for (int i = 0; ev[i] >= L'0' && ev[i] <= L'9'; i++) sel_failat = sel_failat * 10 + (ev[i] - L'0'); }
    sel_wrn = 0;
    if (sel_check() != 1) { L("[sel] diag: ban game khac 1.31.1.12164 hoac code da bi sua -> khong bat chon 24 (khong ghi gi)"); sel_fail = 1; return 0; }
    if (!sel_tramp) sel_tramp = VirtualAlloc(NULL, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    if (!sel_tramp) { L("[sel] diag: VirtualAlloc trampoline loi %lu -> khong bat chon 24 (khong ghi gi)", GetLastError()); sel_fail = 1; return 0; }
    if (!sel_probe()) { sel_fail_diag("thu ghi truoc, chua doi byte nao"); sel_fail = 1; return 0; }
    sel_hooked = 1;
    for (int i = 0; i < SEL_NCB; i++) {   /* callbacks first: the wrappers must be ready before the handlers go through them */
        unsigned char *tc = sel_tramp + 256 + i * 32;
        sel_corig[i] = (sel_c_fn)tc;
        if (!sel_detour(FB_VA(sel_cb[i].va), sel_cb[i].n, sel_cw[i], tc, sel_csave[i], &err)) { sel_corig[i] = 0; goto bad; }
    }
    for (int i = 0; i < 6; i++) {
        unsigned char *th = sel_tramp + i * 32;
        sel_horig[i] = (sel_h_fn)th;
        if (!sel_detour(FB_VA(sel_hva[i]), 5, sel_hw[i], th, sel_hsave[i], &err)) { sel_horig[i] = 0; goto bad; }
    }
    L("[sel] bao 6 ham lenh + %d callback (base %08X, trampoline %08X)", SEL_NCB, (unsigned)g_base, (unsigned)(uintptr_t)sel_tramp);
    cw_log_once("[sel]");
    return 1;
bad:
    sel_unhook("loi ghi");
    sel_fail_diag("bao ham lenh");
    sel_fail = 1;
    return 0;
}
/* dat gioi han chon = n (12 tat / 24 / 36 / 48). Tra n neu OK, 0 neu khong ghi duoc code. */
static int sel_set(int n) {
    if (n <= 12) {
        if (sel_immon) { sel_imm_set(12); L("[sel] tat: tra gioi han chon ve 12 (van giu bao ham lenh den het tran)"); }
        sel_on = 0; sel_limit = 12;
        return 12;
    }
    sel_on = 1;
    if (!sel_hook()) return 0;
    if (sel_limit != n) {
        if (!sel_imm_set(n)) { sel_unhook("loi ghi gioi han"); sel_fail_diag("doi gioi han chon"); sel_fail = 1; return 0; }
        L("[sel] bat: chon toi da %d unit (%d cho, %d dot moi lenh)", n, SEL_NIMM, (n + SEL_CHUNK - 1) / SEL_CHUNK);
    }
    return sel_immon ? sel_limit : 0;
}
static u32 sel_cmd(u32 s) {
    int n;
    if (s == SEL_STATE) return sel_immon ? (u32)sel_limit : 0;   /* trang thai: gioi han dang ap, 0 = tat/can bat lai (vd sau F10) */
    if (s == SEL_OFF) return (u32)sel_set(12);
    if (s == SEL_ON) n = 24;                                     /* 7825000 = 24 (tuong thich v8.43..v8.49) */
    else n = (int)(s - SEL_ON);                                 /* 7825012/024/036/048 -> 12/24/36/48 */
    if (!sel_valid(n)) return 0;
    return (u32)sel_set(n);
}
static void sel_end(void) { sel_unhook("het tran"); sel_on = 0; sel_fail = 0; sel_limit = 12; }
