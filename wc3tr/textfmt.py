"""Token extraction + validation of translated strings."""
import re

COLOR_OPEN = re.compile(r'\|[cC][0-9a-fA-F]{8}')
COLOR_CLOSE = re.compile(r'\|[rR]')
NL_PIPE = re.compile(r'\|[nN]')
FMT = re.compile(r'%[-+#0]*\d*(?:\.\d+)?[dsifcxXu%]')
TAG = re.compile(r'<[A-Za-z0-9_]{3,4}(?:,[^<>\s]*)?>')       # <AHhb,DataA1> <Hpal,Name> ...
HOTKEY = re.compile(r'\[\s*\|[cC][0-9a-fA-F]{8}\s*[A-Za-z0-9]\s*\|[rR]\s*\]')   # [|cffffcc00W|r]
CJK = re.compile(r'[\u3400-\u9fff\uf900-\ufaff\u3040-\u30ff\uac00-\ud7af]')
VI_CHARS = re.compile(r'[ăâđêôơưĂÂĐÊÔƠƯáàảãạắằẳẵặấầẩẫậéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ'
                      r'ÁÀẢÃẠẮẰẲẴẶẤẦẨẪẬÉÈẺẼẸẾỀỂỄỆÍÌỈĨỊÓÒỎÕỌỐỒỔỖỘỚỜỞỠỢÚÙỦŨỤỨỪỬỮỰÝỲỶỸỴ]')
WORD = re.compile(r"[A-Za-z][A-Za-z'’\-]*")
HAN = re.compile(r'[\u3400-\u9fff\uf900-\ufaff]')     # Chinese characters (source maps from KK / Chinese editors)
FW_PUNCT = {'，': ', ', '。': '. ', '：': ': ', '；': '; ', '！': '! ', '？': '? ', '、': ', ', '（': ' (', '）': ') ', '【': '[', '】': ']', '《': '“', '》': '”', '‘': "'", '’': "'", '…': '...', '～': '~', '—': '-', '「': '“', '」': '”', '『': '“', '』': '”', '％': '%', '＋': '+', '－': '-', '／': '/', '＝': '='}
NUM = re.compile(r'(?<![\w|])\d+(?:[.,]\d+)?')
BACKSL = re.compile(r'\\.')
SMALL = {'of', 'the', 'and', 'to', 'de', 'in', 'on', 'a', 'an', 'for', 'with', 'at', 'by', 'from', 'or', 'la', 'le', 'van', 'von', 'du', 'del'}

def strip_codes(s):
    s = COLOR_OPEN.sub('', s); s = COLOR_CLOSE.sub('', s); s = NL_PIPE.sub(' ', s)
    s = TAG.sub('', s); s = FMT.sub('', s)
    return s

def tokens(s):
    """signature of everything that must survive translation unchanged"""
    nocode = COLOR_OPEN.sub('', s)
    return {
        'color_open': sorted(m.upper() for m in COLOR_OPEN.findall(s)),
        'color_close': len(COLOR_CLOSE.findall(s)),
        'pipe_n': len(NL_PIPE.findall(s)),
        'newline': s.count('\n'),
        'cr': s.count('\r'),
        'tab': s.count('\t'),
        'fmt': FMT.findall(s),
        'tags': sorted(TAG.findall(s)),
        'hotkeys': sorted(HOTKEY.findall(s.replace('【', '[').replace('】', ']'))),   # v4.20: 【|cXXXXXXXX6|r】 == [..] (normalize_punct maps 【】→[])
        'numbers': sorted(NUM.findall(TAG.sub('', nocode))),
    }

NUM_ANY = re.compile(r'(?<![0-9|.,])\d+(?:[.,]\d+)?')
def _cjknums(s):
    return NUM_ANY.findall(TAG.sub('', COLOR_OPEN.sub('', s)))

def has_cjk(s):
    return bool(HAN.search(s))

def has_letters(s):
    t = strip_codes(s)
    return bool(WORD.search(t) or HAN.search(t))

def normalize_punct(src, dst):
    """Chinese source only: turn full-width punctuation the model copied into ASCII (the game font may lack it)"""
    if not HAN.search(src): return dst
    for a, b in FW_PUNCT.items():
        if a in dst: dst = dst.replace(a, b)
    dst = re.sub(r'(?<=\S) {2,}(?=\S)', ' ', dst)
    # Vietnamese needs spaces where Chinese glues words to colour runs: word|r word / word|cXXXXXXXXword
    dst = re.sub(r'(?<=[^\W_]|[%)\]])(\|[rR])(?=[^\W\d_])', r'\1 ', dst)
    dst = re.sub(r'(?<=[^\W\d_])(\|[cC][0-9a-fA-F]{8})(?=[^\W_])', r' \1', dst)
    dst = re.sub(r' +(\|[nN])', r'\1', dst); dst = re.sub(r' +([,.:;!?)\]])', r'\1', dst)
    return dst

def is_vietnamese(s):
    return bool(VI_CHARS.search(s))

def name_like(s):
    """True if text looks like a bare proper name / title (every word capitalised)."""
    t = strip_codes(s).strip()
    t = re.sub(r'\[[^\]]*\]', ' ', t)   # [W] hotkeys / [Level 1]
    t = re.sub(r'\([^)]*\)', ' ', t).strip(' -:,.!')
    if not t: return True
    ws = t.split()
    if len(ws) > 7: return False
    for w in ws:
        if w.lower() in SMALL: continue
        if re.fullmatch(r"[0-9+\-%.,/]+", w): continue
        if not re.match(r"[A-Z0-9(\"'“‘]", w): return False
    return True

def validate(src, dst, cls='text', allow_same=False):
    """Return list of error strings ([] when dst is an acceptable translation of src)."""
    errs = []
    if dst is None or not isinstance(dst, str): return ['not a string']
    try: dst.encode('utf-8')
    except UnicodeEncodeError: errs.append('invalid utf-8')
    if '\ufffd' in dst: errs.append('replacement char')
    if CJK.search(dst):
        if not CJK.search(src): errs.append('contains CJK characters')
        elif not (cls == 'name' and set(CJK.findall(dst)) <= set(CJK.findall(src))):
            # Chinese source: the translation must not keep Chinese (names: only a protected, script-compared part may stay)
            errs.append('contains CJK characters (Chinese left untranslated)')
    if re.search(r'[\u0e00-\u0e7f\u0400-\u04ff]', dst) and not re.search(r'[\u0e00-\u0e7f\u0400-\u04ff]', src): errs.append('contains Thai/Cyrillic characters')
    if '```' in dst: errs.append('code fence')
    ts, td = tokens(src), tokens(dst)
    for k in ts:
        if k == 'numbers' and HAN.search(src):
            # Chinese source: digits glued to Han (等级3) count too; Chinese numerals (三, 十...) may become digits,
            # so every source number must survive and extra ones are fine
            from collections import Counter
            if not (Counter(_cjknums(src)) - Counter(_cjknums(dst))): continue
            errs.append('numbers mismatch: %s -> %s' % (sorted(_cjknums(src)), sorted(_cjknums(dst)))); continue
        if k == 'hotkeys' and ts[k] != td[k]:
            # v4.20b: real hotkeys use ASCII [..] in the source and must survive; 【|cXXXXXXXXn|r】 (full-width,
            # usually a coloured number) may come out as [..] (counted) or as (..)/plain text (not counted)
            from collections import Counter
            sa, d, fw = Counter(HOTKEY.findall(src)), Counter(td[k]), Counter(ts[k])
            if not (sa - d) and not (d - fw):
                continue
        if ts[k] != td[k]:
            errs.append('%s mismatch: %s -> %s' % (k, ts[k], td[k]))
    if src[:len(src) - len(src.lstrip())] != dst[:len(dst) - len(dst.lstrip())]: errs.append('leading whitespace differs')
    if src[len(src.rstrip()):] != dst[len(dst.rstrip()):]: errs.append('trailing whitespace differs')
    nhan = max((len(HAN.findall(x)) for x in re.split(r'[,，、]', strip_codes(src))), default=0)   # per list item: lists of names may stay English
    if nhan and cls not in ('name', 'title') and not allow_same and nhan >= 6 and not is_vietnamese(dst):
        errs.append('no Vietnamese diacritics (untranslated?)')
    if cls != 'name':
        # leftover English: >=4 plain words in source but no Vietnamese diacritic in output
        words = WORD.findall(strip_codes(src))
        if not allow_same and len(words) >= 4 and not name_like(src) and not is_vietnamese(dst):
            errs.append('no Vietnamese diacritics (untranslated?)')
        if not allow_same and len(words) >= 3 and dst.strip() == src.strip() and not name_like(src):
            errs.append('unchanged from source')
    return errs

_BRK_SP = re.compile(r'(\|[nN]|\n) +')

def fix_break_spaces(src, dst):
    """v4.12: AI hay chen dau cach ngay sau xuong dong (|n |cff..., |n Chu) du ban goc khong co -> dong moi bi thut vao 1 o.
    Bo dau cach do neu ban goc khong bao gio co dau cach sau xuong dong."""
    if not isinstance(dst, str) or not isinstance(src, str): return dst
    if _BRK_SP.search(src): return dst
    return _BRK_SP.sub(lambda m: m.group(1), dst)

def fix_whitespace(src, dst):
    """auto-repair: restore leading/trailing whitespace of src on dst.
    v4.5 (WC3 RPG Analyzer): xu ly ca xuong dong '\n' / '\r' (ban goc chi xu ly ' \t' -> chuoi bat dau bang
    '\n' bi loi 'leading whitespace differs')."""
    if dst is None or not isinstance(dst, str): return dst
    if not src.strip(): return src
    core = dst.strip()
    lead = src[:len(src) - len(src.lstrip())]
    trail = src[len(src.rstrip()):]
    return fix_break_spaces(src, lead + core + trail)

_SPLIT = re.compile(r'(\|[cC]([0-9a-fA-F]{8}))([^|]*)\|[rR]\|[cC]\2([^|]*)\|[rR]')
_EMPTY = re.compile(r'\|[cC][0-9a-fA-F]{8}\|[rR]')

def normalize_colors(s):
    """merge colour runs that were split mid-word (|cXX..text|r|cXX..tail|r -> |cXX..texttail|r); visually identical"""
    prev = None
    while prev != s:
        prev = s
        s = _SPLIT.sub(lambda m: m.group(1) + m.group(3) + m.group(4) + '|r', s)
        s = _drop_empty_spans(s)
    return s


_COLOR_TOK = re.compile(r'\|[cC][0-9a-fA-F]{8}|\|[rR]')

def _drop_empty_spans(s):
    """v4.21e: drop an empty span |cXXXXXXXX|r only where the colour state is already the default (start of the
    text or right after a |r). Inside an open colour run the |r is a RESET: dropping the pair would make the text
    that follows keep the outer colour (colour bleeding), so it stays."""
    if '|' not in s: return s
    out, pos, open_ = [], 0, False
    for m in _COLOR_TOK.finditer(s):
        t = m.group(0)
        if t[1] in 'cC':
            nxt = _EMPTY.match(s, m.start())
            if nxt and nxt.start() == m.start() and not open_:
                out.append(s[pos:m.start()]); pos = nxt.end()
                continue
            open_ = True
        else:
            open_ = False
    out.append(s[pos:])
    return ''.join(out)


_EMPTY_RUN_HEAD = re.compile(r'^((?:\|[cC][0-9a-fA-F]{8}\|[rR])+)(\s*)')
_EMPTY_RUN_TAIL = re.compile(r'((?:\|[cC][0-9a-fA-F]{8}\|[rR])+)$')

def restore_empty_spans(src, dst):
    """v4.19: empty colour spans like '|c15600000|r' in front of a name (per comma-separated level) are invisible
    hidden ids / sort keys some maps rely on. normalize_colors() drops them from entry text, so the VI text lost them.
    Put back the leading (and trailing) empty-span run of every src level onto the matching dst level
    and drop a space the AI added right after it."""
    if not isinstance(src, str) or not isinstance(dst, str) or not _EMPTY.search(src): return dst
    sp, dp = src.split(','), dst.split(',')
    if len(sp) != len(dp): sp, dp = [src], [dst]
    out = []
    for a, b in zip(sp, dp):
        m = _EMPTY_RUN_HEAD.match(a)
        if m:
            run, gap = m.group(1), m.group(2)
            mb = _EMPTY_RUN_HEAD.match(b)
            if mb and mb.group(1).lower() == run.lower():
                b = run + gap + b[mb.end():]
            elif not b.lstrip().lower().startswith(run.lower()):
                b = run + gap + b.lstrip()
        t = _EMPTY_RUN_TAIL.search(a)
        if t and not b.lower().endswith(t.group(1).lower()):
            b = b + t.group(1)
        out.append(b)
    return ','.join(out)


def validate_keep(src, dst, cls='text', keep=(), allow_same=False):
    """validate() for texts that quote Chinese chat commands: those must stay byte-exact and are ignored by the CJK checks"""
    ks = sorted({k for k in keep if k and k in src}, key=len, reverse=True)
    if not ks: return validate(src, dst, cls, allow_same)
    errs = []
    for k in ks:
        if dst is not None and dst.count(k) < src.count(k): errs.append('chat command %s must stay exactly as written' % k)
    s2, d2 = src, dst or ''
    for k in ks: s2 = s2.replace(k, '\u00a7'); d2 = d2.replace(k, '\u00a7')
    return errs + validate(s2, d2, cls, allow_same)
