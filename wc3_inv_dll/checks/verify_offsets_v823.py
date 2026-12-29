#!/usr/bin/env python3
"""Verify the DLL's AOBs and native inventory xrefs in both decrypted dumps."""
from pathlib import Path
import struct

import verify_offsets_v819 as base


DUMPS = (
    ("12164", Path("/workspace/wc3_inv_dll/dump86live_12164.bin"), 0x44C),
    ("12173", Path("/workspace/wc3_inv_dll/dump86.bin"), 0x444),
)


def main():
    defs = base.parse_aobdefs(base.SRC)
    ok = True
    for build, path, expected_offset in DUMPS:
        img = path.read_bytes()
        stamp, sections = base.sections(img)
        _, lo, size = next(s for s in sections if s[0] == ".text")
        hi = min(len(img), lo + size)
        print(f"== {build} {path} TimeDateStamp={stamp:08X}")
        rvas = {}
        for name, pattern in defs:
            hits = base.scan(img, lo, hi, base.pat_regex(pattern))
            if len(hits) == 1:
                rvas[name] = hits[0]
                print(f"  [OK] {name:18} match_count=1 RVA={hits[0]:07X}")
            else:
                print(f"  [FAIL] {name:18} match_count={len(hits)}")
                ok = False
        if len(rvas) != len(defs):
            continue
        has = rvas["UnitHasInv"]
        offset = base.u32(img, has + 21)
        print(f"  CUnit inventory offset +0x{offset:X}")
        ok &= offset == expected_offset

        def target(site, opcode):
            assert img[site] == opcode, f"Unexpected opcode at {site:07X}"
            dst = site + 5 + struct.unpack_from("<i", img, site + 1)[0]
            assert lo <= dst < hi, f"Target outside .text at {site:07X}"
            return dst

        slot, drop, add = (rvas[k] for k in ("JassItemSlot", "JassDropItem", "JassAddAbility"))
        unit = target(slot + 7, 0xE8)
        item = target(drop + 19, 0xE8)
        handle = target(slot + 58, 0xE9)
        lookup = target(add + 38, 0xE8)
        ok &= target(add + 8, 0xE8) == unit
        ok &= target(drop + 7, 0xE8) == target(slot + 23, 0xE8) == has
        for name, dst in (("handle -> unit", unit), ("handle -> item", item),
                          ("ObjToHandle", handle), ("unit ability lookup", lookup)):
            print(f"  {name:20} RVA={dst:07X}")
        good, msg = base.cgameui_check(img, sections, defs)
        print(f"  [{'OK' if good else 'FAIL'}] {msg}")
        ok &= good
        for name in base.RTTI_NEW:
            td, col, vt = base.rtti_check(img, sections, name)
            good = td == col == len(vt) == 1
            print(f"  [{'OK' if good else 'FAIL'}] RTTI {name}")
            ok &= good
    print("verify_offsets_v823:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
