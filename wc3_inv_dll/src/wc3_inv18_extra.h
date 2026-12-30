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

/* v8.35 harvest capacity. 1.31.1.12164: CAbilityHarvest (Ahar / Ahrl) copies Har2 (gold) and Har3 (lumber) of its level
   into the instance at creation (+0x198 gold, +0x19C lumber) and every trip reads those members, so
   BlzSetAbilityIntegerLevelField (per-instance level data at +0x58) never reaches a worker. Writing the members gives the
   real per-trip amount: the worker carries it, the mine / tree lose it and the gathered score counts it.
   JASS: UnitDropItemSlot(worker, null, HV_CODE + n) -> n per trip (1..1000), n = 0 -> the map value again. */
#define HV_CODE 7820000u
#define HV_MAX 1000u
#define HV_GOLD 0x198
#define HV_LUMBER 0x19C
static int hv_is_harvest(uintptr_t ab) {
    static const char want[] = ".?AVCAbilityHarvest@@";
    char name[sizeof want];
    u32 vt = rdu(ab), col = vt ? rdu(vt - 4) : 0, td = col ? rdu(col + 12) : 0;
    return td && rd(td + 8, name, sizeof name) && !memcmp(name, want, sizeof want);
}
static uintptr_t hv_rec(uintptr_t data, u32 level) {
    if (!data) return 0;
    u32 count = rdu(data + 0x67C); uintptr_t base = data + 0x4C;
    if (count == UINT32_MAX) { count = rdu(data + 0x4C); base = rdu(data + 0x50); }
    return base && level < count && level < 256 ? base + level * 0x18C : 0;
}
static u32 hv_apply(u32 u, u32 amount) {
    static const u32 ids[] = { FC('A','h','a','r'), FC('A','h','r','l') };
    void *cu = inv_ready && amount <= HV_MAX ? inv_unit(u) : NULL;
    u32 ok = 0;
    if (!cu) return 0;
    for (unsigned k = 0; k < sizeof ids / sizeof ids[0]; k++) {
        uintptr_t ab = (uintptr_t)inv_ability(cu, ids[k], 0, 1, 1, 1, 0);
        if (!ab || rdu(ab + 0x34) != ids[k] || !hv_is_harvest(ab)) continue;
        u32 cg = rdu(ab + HV_GOLD), cl = rdu(ab + HV_LUMBER);
        /* the map's own value: shared level data, variant int (tag 2) Har2 at +0x40, Har3 at +0x60 */
        uintptr_t r = hv_rec(rdu(ab + 0x54), rdu(ab + 0x50));
        if (!r || rdu(r + 0x5C) != 2 || rdu(r + 0x7C) != 2) continue;
        u32 mg = rdu(r + 0x40), ml = rdu(r + 0x60), g = amount ? amount : mg, l = amount ? amount : ml;
        /* layout guard: an untouched instance mirrors the map data, a patched one holds gold == lumber <= HV_MAX */
        if (mg > 100000 || ml > 100000 || !((cg == mg && cl == ml) || (cg == cl && cg <= HV_MAX))) continue;
        if (cg == g && cl == l) { ok = 1; continue; }
        if (inv_heap_write(ab + HV_GOLD, g, 4) && inv_heap_write(ab + HV_LUMBER, l, 4)) {
            ok = 1;
            L("[harvest] unit %08X %c%c%c%c gold %u -> %u, lumber %u -> %u", u,
              (int)(ids[k] >> 24), (int)(ids[k] >> 16 & 255), (int)(ids[k] >> 8 & 255), (int)(ids[k] & 255), cg, g, cl, l);
        }
    }
    return ok;
}
