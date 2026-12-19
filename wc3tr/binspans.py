"""Find translatable string spans inside war3map.w3i and war3campaign.w3f.
Each parser returns a list of (label, start, end) byte spans (end excludes the NUL).
Parsers return None when the layout is not understood (file is then left untouched)."""
import struct

class _R:
    def __init__(s, d): s.d = d; s.p = 0
    def i32(s):
        v = struct.unpack_from('<i', s.d, s.p)[0]; s.p += 4; return v
    def skip(s, n):
        s.p += n
        if s.p > len(s.d): raise ValueError('eof')
    def cstr(s):
        e = s.d.index(b'\0', s.p); a = s.p; s.p = e + 1; return a, e

def w3i_spans(d):
    try:
        r = _R(d); ver = r.i32()
        if ver not in (18, 25, 28, 31): return None
        r.i32(); r.i32()
        if ver >= 28: r.skip(16)
        sp = []
        for lab in ('map_name', 'author', 'description', 'recommended_players'):
            a, e = r.cstr(); sp.append((lab, a, e))
        r.skip(8 * 4 + 4 * 4 + 4 + 4 + 4)      # camera bounds, complements, width, height, flags
        r.skip(1)                               # tileset
        r.i32()                                 # loading screen number
        if ver >= 25: r.cstr()                  # custom loading screen model path
        for lab in ('loading_text', 'loading_title', 'loading_subtitle'):
            a, e = r.cstr(); sp.append((lab, a, e))
        r.i32()                                 # game data set
        r.cstr()                                # prologue path
        for lab in ('prologue_text', 'prologue_title', 'prologue_subtitle'):
            a, e = r.cstr(); sp.append((lab, a, e))
        return sp
    except Exception:
        return None

def w3f_spans(d):
    try:
        r = _R(d); r.i32(); r.i32(); r.i32()
        sp = []
        for lab in ('campaign_name', 'difficulty', 'author', 'description'):
            a, e = r.cstr(); sp.append((lab, a, e))
        r.skip(4 + 4); r.cstr(); r.cstr()      # difficulty flag, bg number, bg path, minimap path
        r.skip(4); r.cstr()                     # ambient sound number, path
        r.skip(4 + 12 + 4 + 4)                  # fog style, z start/end/density, rgba, ui race
        n = r.i32()
        if not 0 <= n < 1000: return None
        for i in range(n):
            r.skip(4)
            a, e = r.cstr(); sp.append(('chapter_title_%d' % i, a, e))
            a, e = r.cstr(); sp.append(('map_title_%d' % i, a, e))
            r.cstr()
        n2 = r.i32()
        if not 0 <= n2 < 1000: return None
        for i in range(n2):
            a, e = r.cstr(); sp.append(('order_title_%d' % i, a, e))
            r.cstr()
        if r.p != len(d): return None
        return sp
    except Exception:
        return None

def w3f_map_paths(d):
    """file names of the campaign's maps as written in the w3f (used when the archive has no listfile)"""
    try:
        r = _R(d); r.i32(); r.i32(); r.i32()
        for _ in range(4): r.cstr()
        r.skip(8); r.cstr(); r.cstr(); r.skip(4); r.cstr(); r.skip(4 + 12 + 4 + 4)
        n = r.i32(); out = []
        for _i in range(n):
            r.skip(4); r.cstr(); r.cstr(); a, e = r.cstr(); out.append(d[a:e].decode('utf-8', 'replace'))
        n2 = r.i32()
        for _i in range(n2):
            r.cstr(); a, e = r.cstr(); out.append(d[a:e].decode('utf-8', 'replace'))
        return out
    except Exception:
        return []

def apply_spans(d, spans, repl):
    """repl: {label: new_text(str)}; returns new bytes"""
    out = []; last = 0
    for lab, a, e in spans:
        if lab in repl:
            out.append(d[last:a]); out.append(repl[lab].encode('utf-8')); last = e
    out.append(d[last:])
    return b''.join(out)

def skeleton(d, spans):
    out = []; last = 0
    for lab, a, e in spans:
        out.append(d[last:a]); last = e
    out.append(d[last:]); return b''.join(out)
