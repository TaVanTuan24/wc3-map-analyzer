"""Extract every player-facing string from the text files of one map (or campaign-level file set) and
apply translations back.  Everything here is pure (no I/O, no network)."""
import re, collections
from . import objdata, jassx, binspans
from .textfmt import HAN, has_letters, is_vietnamese, name_like, strip_codes, SMALL

# ---------------------------------------------------------------- object-data field classification
OBJ_EXTS = ['w3u', 'w3t', 'w3a', 'w3h', 'w3q', 'w3b', 'w3d']
NAME_F = {'w3u': {b'unam'}, 'w3t': {b'unam'}, 'w3a': {b'anam'}, 'w3h': {b'fnam'}, 'w3q': {b'gnam'}, 'w3b': {b'bnam'}, 'w3d': {b'dnam'}}
PROPER_F = {('w3u', b'upro')}
KEEP_F = {('w3u', b'unsf'), ('w3a', b'ansf'), ('w3h', b'fnsf'), ('w3q', b'gnsf'), ('w3b', b'bsuf'), ('w3d', b'dsuf'),
          ('w3u', b'uhot'), ('w3t', b'uhot'), ('w3a', b'ahky'), ('w3a', b'arhk'), ('w3a', b'auhk'), ('w3q', b'ghk1'),
          ('w3u', b'ucun'), ('w3u', b'ucut'), ('w3q', b'gcls'), ('w3q', b'gef1'), ('w3q', b'gef2'), ('w3q', b'gef3'), ('w3q', b'gef4')}
TITLE_F = {('w3u', b'utip'), ('w3u', b'utpr'), ('w3u', b'uawt'), ('w3t', b'utip'), ('w3a', b'atp1'), ('w3a', b'aut1'),
           ('w3a', b'aret'), ('w3h', b'ftip'), ('w3q', b'gtp1')}
TEXT_F = {('w3u', b'utub'), ('w3u', b'ides'), ('w3t', b'utub'), ('w3t', b'ides'), ('w3a', b'aub1'), ('w3a', b'auu1'),
          ('w3a', b'arut'), ('w3h', b'fube'), ('w3q', b'gub1')}
FIELD_HINT = {b'utub': 'tooltip_extended', b'ides': 'description', b'aub1': 'tooltip_extended', b'auu1': 'tooltip_extended',
              b'arut': 'tooltip_extended', b'fube': 'tooltip_extended', b'gub1': 'tooltip_extended'}

JASS_LIT_MAX = 1023     # the game's string-literal limit (bytes, quotes included)

def field_class(ext, mid):
    if mid in NAME_F.get(ext, ()): return 'name'
    if (ext, mid) in PROPER_F: return 'proper'
    if (ext, mid) in KEEP_F: return 'keep'
    if (ext, mid) in TITLE_F: return 'title'
    if (ext, mid) in TEXT_F: return 'text'
    return None

# ini files (war3mapSkin.txt, Units\*Strings.txt)
INI_NAME = {'name', 'propernames', 'editorsuffix', 'hotkey', 'unhotkey', 'researchhotkey', 'awakenhotkey'}
INI_TITLE = {'tip', 'untip', 'researchtip', 'bufftip', 'awakentip', 'revivetip'}
INI_TEXT = {'ubertip', 'unubertip', 'researchubertip', 'buffubertip', 'description', 'awakenubertip'}

TRIG = re.compile(r'^TRIGSTR_(\d+)$')
VERBS = {'learn', 'train', 'research', 'purchase', 'build', 'hire', 'upgrade', 'revive', 'summon', 'awaken', 'activate',
         'deactivate', 'buy', 'sell', 'select', 'cast', 'use', 'toggle', 'switch', 'enable', 'disable', 'unlearn', 'sacrifice'}

class Seg:
    __slots__ = ('sid', 'unit', 'file', 'loc', 'text', 'cls', 'hint', 'ctx', 'order', 'refs')
    def __init__(s, **k):
        for a in s.__slots__: setattr(s, a, k.get(a))
    def as_dict(s): return {a: getattr(s, a) for a in s.__slots__}

# ---------------------------------------------------------------- WTS
WTS_RE = re.compile(r'(STRING (\d+)[^\n\uE000]*[\n\uE000](?://[^\n\uE000]*[\n\uE000])*\{[\n\uE000])(.*?)([\n\uE000]\})', re.S)

class WtsFile:
    def __init__(s, data):
        s.bom = data.startswith(b'\xef\xbb\xbf')
        # invalid UTF-8 (truncated CJK in comments, etc.): park as surrogates so dump() is byte-exact
        t = data.decode('utf-8-sig', 'surrogateescape')
        s.crlf = '\r\n' in t
        # mixed endings (a few lone \n inside a CRLF file): park lone \n on a private-use char so dump() is byte-exact
        s.lone = s.crlf and '\uE000' not in t and bool(re.search(r'(?<!\r)\n', t))
        if s.lone: t = re.sub(r'(?<!\r)\n', '\uE000', t)
        s.t = t.replace('\r\n', '\n')
        s.items = [(int(m.group(2)), m.group(3).replace('\uE000', '\n')) for m in WTS_RE.finditer(s.t)]
        s.orig = data
    def dump(s, repl=None):
        repl = repl or {}
        def f(m):
            i = int(m.group(2)); return m.group(1) + repl.get(i, m.group(3)) + m.group(4)
        t = WTS_RE.sub(f, s.t)
        if s.crlf: t = t.replace('\n', '\r\n')
        if getattr(s, 'lone', False): t = t.replace('\uE000', '\n')
        return (b'\xef\xbb\xbf' if s.bom else b'') + t.encode('utf-8', 'surrogateescape')
    def roundtrip_ok(s): return s.dump() == s.orig

# ---------------------------------------------------------------- INI
def ini_entries(text):
    """yield (line_index, section, key, value, prefix, suffix) ; lines split on \n keeping \r"""
    sec = None; out = []
    for i, ln in enumerate(text.split('\n')):
        body = ln.rstrip('\r')
        m = re.match(r'^\s*\[([^\]]+)\]\s*$', body)
        if m: sec = m.group(1); continue
        if body.lstrip().startswith(('//', ';')) or '=' not in body: continue
        k, v = body.split('=', 1)
        out.append((i, sec, k.strip(), v, k + '='))
    return out

# unquoted comma lists whose items are shown one per level (caster upgrade ranks)
INI_COMMA = {'casterupgradename', 'casterupgradetip'}
# never shown / ids, orders, paths
INI_NONVIS = {'requires', 'requires1', 'requires2', 'requiresamount', 'order', 'orderon', 'orderoff', 'unorder', 'art',
              'editorsuffix', 'editorname', 'dependencyor', 'buttonpos', 'unbuttonpos', 'researchbuttonpos'}
INI_LABEL_FILES = ('war3mapskin.txt', 'war3mapmisc.txt', 'units\\commandstrings.txt')

def ini_parts(v, key=None):
    if v.startswith('"') and v.endswith('"') and len(v) >= 2:
        parts = re.findall(r'"([^"]*)"', v)
        if ','.join('"%s"' % p for p in parts) == v: return parts, True
    if key and key.lower().strip() in INI_COMMA and ',' in v: return v.split(','), 'comma'
    return [v], False

def ini_join(parts, quoted):
    if quoted == 'comma': return ','.join(parts)
    return ','.join('"%s"' % p for p in parts) if quoted else parts[0]

# ---------------------------------------------------------------- the per-unit extractor
class UnitText:
    """files: {mpq_name: bytes} (only the text-bearing ones)."""
    def __init__(s, name, files, jass_mode='prose', prefix='war3map'):
        s.name = name; s.files = files; s.jass_mode = jass_mode; s.prefix = prefix
        s.segs = []; s.warnings = []; s.commands = set(); s.unknown_fields = collections.Counter(); s.comma_sids = set(); s.chat = set()
        s.wts = None; s.wts_name = None
        low = {k.lower(): k for k in files}
        s.low = low
        s._parse()

    def get(s, nm): return s.files.get(s.low.get(nm.lower()))
    def fname(s, nm): return s.low.get(nm.lower())

    def _parse(s):
        S = s
        wn = s.fname(s.prefix + '.wts')
        wts_map = {}
        if wn:
            s.wts = WtsFile(s.files[wn]); s.wts_name = wn
            wts_map = dict(s.wts.items)
            if not s.wts.roundtrip_ok(): s.warnings.append('%s: wts does not round-trip byte-exact; skipped' % wn); s.wts = None; wts_map = {}
        s.wts_map = wts_map
        usage = collections.defaultdict(list)    # wts id -> [(source, cls, hint, extra)]
        orderhint = {}
        # ---- script
        s.jname = s.fname('scripts\\' + s.prefix + '.j') or s.fname(s.prefix + '.j')
        s.jtext = None; s.lits = []; s.name_cmp = set()
        if s.jname:
            raw = s.files[s.jname]
            try: s.jtext = raw.decode('utf-8')
            except UnicodeDecodeError:
                # Chinese-editor scripts are UTF-8 but may hold a few broken byte runs (e.g. a truncated literal);
                # keep those bytes verbatim (surrogateescape) and never translate a literal that contains them
                s.jtext = raw.decode('utf-8', 'surrogateescape')
                nbad = len(re.findall(r'[\udc80-\udcff]+', s.jtext))
                s.warnings.append('%s: %d invalid UTF-8 byte run(s) kept byte-exact; literals containing them are not translated' % (s.jname, nbad))
            if s.jtext is not None:
                s.lits, cmpvals, trigcmp = jassx.analyse(s.jtext, s.jass_mode)
                s.commands |= cmpvals
                # Chinese chat commands (typed by players): quoted in help texts, they must stay verbatim
                for L in s.lits:
                    if L.kind != 'command' or not L.text or len(HAN.findall(L.text)) < 2: continue
                    a = s.jtext.rfind('\n', 0, L.start) + 1; b = s.jtext.find('\n', L.start)
                    if L.func in jassx.CMP_FUNCS or 'ChatString' in s.jtext[a:b if b >= 0 else None]: s.chat.add(L.text)
                s.name_cmp = jassx.name_cmpvals(s.jtext, s.lits)
                use = jassx.trigstr_usage(s.lits)
                for i, lst in use.items():
                    for func, arg, role, li in lst:
                        usage[i].append(('j', role, role, li))
                        orderhint[i] = min(orderhint.get(i, 1e18), li)
                for i in trigcmp: usage[i].append(('j', 'command', 'command', 0))
                s.speakers = jassx.transmission_speakers(s.jtext, s.lits)
        else: s.speakers = {}
        if s.fname(s.prefix + '.lua'): s.warnings.append('war3map.lua present: Lua scripts are not analysed (strings in Lua are left as is)')
        # ---- object data
        s.obj = {}
        for ext in OBJ_EXTS:
            fn = s.fname(s.prefix + '.' + ext)
            if not fn: continue
            try:
                ver, tabs, trailer = objdata.parse(s.files[fn], ext)
                if objdata.build(ver, tabs, ext, trailer) != s.files[fn]: raise ValueError('no roundtrip')
            except Exception as e:
                s.warnings.append('%s: object data not parsed (%s); skipped' % (fn, e)); continue
            s.obj[ext] = (fn, ver, tabs, trailer)
            for ti, t in enumerate(tabs):
                for oi, (o, nw, mods) in enumerate(t):
                    for mi, (mid, lvl, dp, ty, val, end) in enumerate(mods):
                        if ty != 3 or not val: continue
                        try: v = val.decode('utf-8')
                        except UnicodeDecodeError: continue
                        c = field_class(ext, mid)
                        if c is None:
                            if TRIG.match(v): s.unknown_fields[(ext, mid.decode('latin1'))] += 1
                            continue
                        m = TRIG.match(v)
                        if m: usage[int(m.group(1))].append(('obj', c, FIELD_HINT.get(mid, 'tooltip_title' if c == 'title' else 'text'), '%s:%s' % (ext, mid.decode())))
                        else:
                            s._add(fn, (ext, ti, oi, mi), v, c, FIELD_HINT.get(mid, 'tooltip_title' if c == 'title' else 'text'),
                                   '%s field %s' % (ext, mid.decode()), 1e9 + oi)
        # ---- ini
        s.ini = {}
        for nm in list(s.files):
            l = nm.lower().replace('/', '\\')
            if l in ('war3mapskin.txt', 'war3mapmisc.txt') or (l.startswith('units\\') and l.endswith('strings.txt')):
                bom = s.files[nm].startswith(b'\xef\xbb\xbf')
                # invalid UTF-8 runs (truncated CJK): keep byte-exact via surrogates, never translate those values
                text = s.files[nm].decode('utf-8-sig', 'surrogateescape')
                if re.search(r'[\udc80-\udcff]', text): s.warnings.append('%s: invalid UTF-8 byte runs kept byte-exact' % nm)
                s.ini[nm] = (text, bom)
                for (li, sec, key, val, pre) in ini_entries(text):
                    kl = key.lower().strip()
                    c = 'name' if kl in INI_NAME else 'title' if kl in INI_TITLE else 'text' if kl in INI_TEXT else None
                    hint = 'tooltip_title' if c == 'title' else 'tooltip_extended'
                    if c is None and kl in INI_COMMA: c = 'text'
                    if c is None and l in INI_LABEL_FILES and kl not in INI_NONVIS and HAN.search(val) and not re.search(r'\\|\.(mdx|mdl|blp|tga|wav|mp3|dds|fdf|toc|ttf)\b', val, re.I):
                        c = 'text'; hint = 'ui'
                    if c is None: continue
                    parts, q = ini_parts(val.rstrip('\r'), kl)
                    for pi, p in enumerate(parts):
                        if re.search(r'[\udc80-\udcff]', p): continue
                        m = TRIG.match(p)
                        if m: usage[int(m.group(1))].append(('ini', c, hint, nm))
                        elif p:
                            s._add(nm, ('ini', li, pi), p, c, hint, '%s [%s] %s' % (nm, sec, key), 1e9 + li)
                            if kl in INI_COMMA and q is not True: s.comma_sids.add(s.segs[-1].sid)
        # ---- w3i / w3f
        s.spans = {}
        for nm, fn in (('w3i', s.fname(s.prefix + '.w3i')), ('w3f', s.fname('war3campaign.w3f'))):
            if not fn: continue
            d = s.files[fn]
            sp = binspans.w3i_spans(d) if nm == 'w3i' else binspans.w3f_spans(d)
            if sp is None: s.warnings.append('%s: layout not understood; left untouched' % fn); continue
            s.spans[fn] = sp
            for lab, a, e in sp:
                try: v = d[a:e].decode('utf-8')
                except UnicodeDecodeError: s.warnings.append('%s: %s not UTF-8' % (fn, lab)); continue
                if not v: continue
                m = TRIG.match(v)
                if lab in ('author', 'difficulty'): role = 'keep'
                elif 'title' in lab or lab in ('map_name', 'campaign_name'): role = 'title_item'
                else: role = 'text'
                if m: usage[int(m.group(1))].append(('w3', role, 'map_info', lab))
                else: s._add(fn, ('span', lab), v, 'keep' if role == 'keep' else ('text' if role == 'text' else 'maptitle'), 'map_title' if role == 'title_item' else 'map_info', '%s %s' % (fn, lab), 5e8)
        # internal references (regions, cameras, sounds): not player-facing
        for ext in ('w3r', 'w3c', 's', 'w3s'):
            fn = s.fname(s.prefix + '.' + ext)
            if fn:
                for m in re.finditer(rb'TRIGSTR_(\d+)', s.files[fn]): usage[int(m.group(1))].append(('internal', 'internal', 'internal', fn))
        s.usage = usage
        # ---- wts segments
        if s.wts:
            for i, text in s.wts.items:
                cls, hint, ctx = s._classify_wts(i, text)
                order = orderhint.get(i, 1e9 + i)
                s._add(s.wts_name, ('wts', i), text, cls, hint, ctx, order)
        # ---- script literal segments
        for L in s.lits:
            if L.kind == 'select' and L.text is not None and jassx.escape(L.text) == L.raw and not re.search(r'[\udc80-\udcff]', L.raw):
                spk = s.speakers.get(L.index)
                ctx = '%s arg %s' % (L.func, L.arg)
                if spk is not None:
                    st = spk.text if spk.ref is None else wts_map.get(spk.ref, '')
                    ctx += ' | speaker: %s' % st
                s._add(s.jname, ('j', L.index), L.text, 'text', L.role or 'message', ctx, L.index)
        s.segs.sort(key=lambda x: (x.order, x.sid))

    def _add(s, file, loc, text, cls, hint, ctx, order):
        sid = '%s|%s|%s' % (s.name, file, ':'.join(str(x) for x in loc))
        s.segs.append(Seg(sid=sid, unit=s.name, file=file, loc=loc, text=text, cls=cls, hint=hint, ctx=ctx, order=order))

    def _classify_wts(s, i, text):
        U = s.usage.get(i, [])
        if text in s.commands or (re.fullmatch(r'-\S{1,20}', text.strip()) and not s.usage.get(i)):
            s.commands.add(text); return 'command', 'command', 'looks like / is compared as a chat command or key'
        srcs = {u[0] + ':' + u[1] for u in U}
        roles = {u[1] for u in U}
        hints = [u[2] for u in U]
        ctxs = ['%s %s %s' % (u[0], u[1], u[3]) for u in U][:3]
        if 'command' in roles:
            s.commands.add(text); return 'command', 'command', 'compared by script (chat command / key)'
        if 'obj:text' in srcs or 'ini:text' in srcs:
            return 'text', next(h for h, u in zip(hints, U) if u[1] == 'text'), '; '.join(ctxs)
        if 'obj:title' in srcs or 'ini:title' in srcs:
            return 'title', 'tooltip_title', '; '.join(ctxs)
        if {'obj:name', 'obj:proper', 'obj:keep', 'ini:name'} & srcs:
            return ('name' if 'obj:name' in srcs or 'ini:name' in srcs else 'keep'), 'name', '; '.join(ctxs)
        jtext_roles = {r for r in roles if r not in ('internal', 'name', 'other', 'speaker', 'keep', 'title_item', 'text')} | ({'text'} if any(u[0] == 'w3' and u[1] == 'text' for u in U) else set())
        if 'speaker' in roles and not jtext_roles: return 'speaker', 'speaker', '; '.join(ctxs)
        if any(u[0] == 'w3' for u in U) and not jtext_roles:
            if 'title_item' in roles: return 'maptitle', 'map_title', '; '.join(ctxs)
            if 'keep' in roles: return 'keep', 'map_info', ''
        if jtext_roles or 'text' in roles or 'other' in roles:
            h = next((r for r in ('dialogue', 'quest_title', 'quest_description', 'message', 'dialog', 'ui', 'tooltip', 'description', 'name') if r in roles), 'text')
            if h == 'name' : return 'name', 'name', ''
            if 'title_item' in roles: return 'maptitle', 'map_title', '; '.join(ctxs)
            spk = None
            for u in U:
                if u[0] == 'j' and u[3] in s.speakers:
                    sp = s.speakers[u[3]]; spk = sp.text if sp.ref is None else s.wts_map.get(sp.ref, '')
                    break
            c = '; '.join(ctxs) + ((' | speaker: %s' % spk) if spk else '')
            return 'text', h, c
        if roles == {'internal'}: return 'keep', 'internal', 'only referenced by region/camera/sound data'
        if 'title_item' in roles: return 'maptitle', 'map_title', '; '.join(ctxs)
        if 'name' in roles: return 'name', 'name', ''
        return 'text', 'text', 'not referenced by any known location'

    # ---------------------------------------------------------------- apply
    def apply(s, tr):
        """tr: {sid: new_text}. returns {mpq_name: new_bytes} for files that changed."""
        out = {}
        by_file = collections.defaultdict(dict)
        for g in s.segs:
            if g.sid in tr and tr[g.sid] != g.text: by_file[g.file][g.loc] = tr[g.sid]
        # wts
        if s.wts and s.wts_name in by_file:
            repl = {loc[1]: v for loc, v in by_file[s.wts_name].items() if loc[0] == 'wts'}
            out[s.wts_name] = s.wts.dump(repl)
        # script
        if s.jname in by_file and s.jtext is not None:
            repl = {loc[1]: v for loc, v in by_file[s.jname].items() if loc[0] == 'j'}
            parts = []; last = 0
            for L in s.lits:
                if L.index in repl:
                    lit = '"' + jassx.escape(repl[L.index]) + '"'
                    if len(lit.encode('utf-8')) > JASS_LIT_MAX and len(lit.encode('utf-8')) > len(L.raw.encode('utf-8', 'surrogateescape')) + 2:
                        s.warnings.append('script literal %d: translation is %d bytes (> %d), original kept' % (L.index, len(lit.encode('utf-8')), JASS_LIT_MAX)); continue
                    parts.append(s.jtext[last:L.start]); parts.append(lit); last = L.end
            parts.append(s.jtext[last:]); out[s.jname] = ''.join(parts).encode('utf-8', 'surrogateescape')
        # object data
        for ext, (fn, ver, tabs, trailer) in s.obj.items():
            if fn not in by_file: continue
            import copy
            tabs2 = copy.deepcopy(tabs)
            for loc, v in by_file[fn].items():
                ti, oi, mi = loc[1:]
                tabs2[ti][oi][2][mi][4] = v.encode('utf-8')
            out[fn] = objdata.build(ver, tabs2, ext, trailer)
        # ini
        for nm, (text, bom) in s.ini.items():
            if nm not in by_file: continue
            lines = text.split('\n'); ent = {e[0]: e for e in ini_entries(text)}
            changes = collections.defaultdict(dict)
            for loc, v in by_file[nm].items(): changes[loc[1]][loc[2]] = v
            for li, pc in changes.items():
                _, sec, key, val, pre = ent[li]; cr = '\r' if lines[li].endswith('\r') else ''
                parts, q = ini_parts(val.rstrip('\r'), key)
                for pi, v in pc.items(): parts[pi] = v
                lines[li] = pre + ini_join(parts, q) + cr
            out[nm] = (b'\xef\xbb\xbf' if bom else b'') + '\n'.join(lines).encode('utf-8', 'surrogateescape')
        # w3i/w3f
        for fn, sp in s.spans.items():
            if fn in by_file:
                out[fn] = binspans.apply_spans(s.files[fn], sp, {loc[1]: v for loc, v in by_file[fn].items() if loc[0] == 'span'})
        # w3i / w3f strings that are TRIGSTR refs are handled by wts
        return out


# key:value data/code records (drop tables, gacha ids). Never send these to the LLM.
_KV_PART = re.compile(r'^[A-Za-z][A-Za-z0-9_]*\s*:')
_GACHA_ID = re.compile(r'^gacha\.[A-Za-z0-9_.\[\]-]+$', re.I)

def is_data_code(text):
    """True for machine key:value payloads such as 'type:ITEM,id:I03J,rate:30000' or 'gacha.event.winterbox'."""
    if not text:
        return False
    t = text.strip()
    if _GACHA_ID.fullmatch(t):
        return True
    parts = [p.strip() for p in t.split(',') if p.strip() != '']
    if len(parts) >= 2 and all(_KV_PART.match(p) for p in parts):
        if len(re.findall(r'[\u4e00-\u9fff]', t)) >= 4:
            return False
        return True
    return False

# ---------------------------------------------------------------- classification into translation jobs
def needs_translation(g):
    """local filter: should this segment be sent to the LLM?  Returns (bool, reason)"""
    t = g.text
    if is_data_code(t): return False, 'data/code key:value'
    if g.cls in ('name', 'keep', 'command', 'proper'): return False, g.cls
    if not has_letters(t): return False, 'no letters'
    if is_vietnamese(t): return False, 'already Vietnamese'
    if g.cls == 'title':
        words = re.findall(r"[A-Za-z]+", strip_codes(t))
        if not HAN.search(t) and name_like(t) and not any(w.lower() in VERBS or w.lower() == 'level' for w in words): return False, 'bare name'
    if g.cls == 'speaker' and name_like(t): return False, 'speaker name'
    if g.cls == 'maptitle' and False: return False, ''
    return True, ''
