"""Kiem chung ghi map: so sanh tung block giua map goc va map moi (bang wc3_mpq va mpyq), liet ke file khac nhau.
  python tools/verify_edit.py goc.w3x moi.w3x"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_mpq as mq  # noqa: E402
import wc3_extract as ex  # noqa: E402


def main(a_path, b_path):
    a, b = mq.MPQArchive(a_path), mq.MPQArchive(b_path)
    names = {}
    for n in ex.KNOWN_FILES + a.listfile():
        for (_, _, _, bi) in a.find_blocks(n):
            names[bi] = n
    diff, same, err = [], 0, []
    for i in range(max(len(a.blocks), len(b.blocks))):
        try:
            da = a.read_block(i, names.get(i)) if i < len(a.blocks) else None
        except mq.MPQError as e:
            da = "ERR %s" % e
        try:
            db = b.read_block(i, names.get(i)) if i < len(b.blocks) else None
        except mq.MPQError as e:
            db = "ERR %s" % e
            err.append((i, names.get(i), str(e)))
        if da == db:
            same += 1
        else:
            diff.append((i, names.get(i, "?"), len(da or b""), len(db or b"")))
    print("wc3_mpq: %d block giong, %d khac: %s" % (same, len(diff), diff[:20]))
    if err:
        print("  loi doc ban moi:", err[:10])
    try:
        import mpyq
        import io
        raw = open(b_path, "rb").read()
        m = mpyq.MPQArchive(io.BytesIO(raw[512:] if raw[:4] == b"HM3W" else raw), listfile=False)   # mpyq can MPQ o offset 0
        ok = bad = nf = 0
        for i, n in names.items():
            try:
                d = m.read_file(n)
            except Exception as e:  # noqa: BLE001
                bad += 1
                print("  mpyq loi:", n, e)
                continue
            if d is None:
                nf += 1          # mpyq khong tim thay ten (ban goc cung vay)
            elif d == b.read_block(i, n):
                ok += 1
            else:
                bad += 1
        print("mpyq: %d file co ten: %d khop, %d mpyq khong tim thay, %d khac/loi" % (len(names), ok, nf, bad))
    except ImportError:
        print("mpyq: chua cai")
    return diff


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
