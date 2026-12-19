"""Kiem chung bang StormLib (cong cu thu 3): mo map, doc moi file (ca file khong ten qua ten gia File%08u.xxx)
va so voi wc3_mpq. Can libstorm.so (build tu https://github.com/ladislav-zezula/StormLib).
  python tools/verify_stormlib.py /duong/dan/libstorm.so map.w3x"""
import ctypes as C
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wc3_mpq as mq  # noqa: E402
import wc3_extract as ex  # noqa: E402


class FIND(C.Structure):
    _fields_ = [("cFileName", C.c_char * 1024), ("szPlainName", C.c_char_p), ("dwHashIndex", C.c_uint32),
                ("dwBlockIndex", C.c_uint32), ("dwFileSize", C.c_uint32), ("dwFileFlags", C.c_uint32),
                ("dwCompSize", C.c_uint32), ("dwFileTimeLo", C.c_uint32), ("dwFileTimeHi", C.c_uint32),
                ("lcLocale", C.c_uint32)]


def main(lib, path):
    L = C.CDLL(lib)
    L.SFileOpenArchive.argtypes = [C.c_char_p, C.c_uint32, C.c_uint32, C.POINTER(C.c_void_p)]
    L.SFileOpenFileEx.argtypes = [C.c_void_p, C.c_char_p, C.c_uint32, C.POINTER(C.c_void_p)]
    L.SFileGetFileSize.argtypes = [C.c_void_p, C.POINTER(C.c_uint32)]
    L.SFileGetFileSize.restype = C.c_uint32
    L.SFileReadFile.argtypes = [C.c_void_p, C.c_void_p, C.c_uint32, C.POINTER(C.c_uint32), C.c_void_p]
    L.SFileCloseFile.argtypes = [C.c_void_p]
    L.SFileCloseArchive.argtypes = [C.c_void_p]
    L.SFileFindFirstFile.argtypes = [C.c_void_p, C.c_char_p, C.POINTER(FIND), C.c_char_p]
    L.SFileFindFirstFile.restype = C.c_void_p
    L.SFileFindNextFile.argtypes = [C.c_void_p, C.POINTER(FIND)]
    L.SFileFindClose.argtypes = [C.c_void_p]
    h = C.c_void_p()
    if not L.SFileOpenArchive(path.encode(), 0, 0x100, C.byref(h)):   # STREAM_FLAG_READ_ONLY
        print("StormLib: KHONG mo duoc archive (errno %d)" % C.get_errno())
        return False

    def read(name):
        hf = C.c_void_p()
        if not L.SFileOpenFileEx(h, name.encode("latin-1"), 0, C.byref(hf)):
            return None
        hi = C.c_uint32()
        n = L.SFileGetFileSize(hf, C.byref(hi))
        buf = C.create_string_buffer(max(n, 1))
        got = C.c_uint32()
        ok = L.SFileReadFile(hf, buf, n, C.byref(got), None)
        L.SFileCloseFile(hf)
        return buf.raw[:got.value] if ok or got.value == n else None

    ours = mq.MPQArchive(path)
    names = {}
    for nm in ex.KNOWN_FILES:
        for (_, _, _, bi) in ours.find_blocks(nm):
            names[bi] = nm
    ok = bad = miss = 0
    bad_list = []
    for bi, nm in names.items():
        d = read(nm)
        if d is None:
            miss += 1
        elif d == ours.read_block(bi, nm):
            ok += 1
        else:
            bad += 1
            bad_list.append(nm)
    # file khong ten: StormLib dat ten gia File%08u.xxx theo chi so block
    fd = FIND()
    hfind = L.SFileFindFirstFile(h, b"*", C.byref(fd), None)
    found = anon_ok = anon_bad = 0
    while hfind:
        found += 1
        nm = fd.cFileName.decode("latin-1")
        m = re.match(r"File(\d{8})\.", nm)
        if m:
            bi = int(m.group(1))
            d = read(nm)
            try:
                o = ours.read_block(bi, None)
            except mq.MPQError:
                o = None
            if d is not None and d == o:
                anon_ok += 1
            else:
                anon_bad += 1
        if not L.SFileFindNextFile(hfind, C.byref(fd)):
            break
    if hfind:
        L.SFileFindClose(hfind)
    L.SFileCloseArchive(h)
    print("StormLib: mo OK; %d file co ten: %d khop, %d khong mo, %d khac %s; liet ke %d muc, "
          "file khong ten: %d khop, %d khac/loi" % (len(names), ok, miss, bad, bad_list[:5], found, anon_ok, anon_bad))
    return bad == 0 and anon_bad == 0


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1], sys.argv[2]) else 1)
