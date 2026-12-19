import csv, os, re
from .textfmt import strip_codes, HAN

def clean_name(s):
    s = re.sub(r'\[\s*\|[cC][0-9a-fA-F]{8}\s*[A-Za-z0-9]\s*\|[rR]\s*\]', '', s)
    s = strip_codes(s)
    s = re.sub(r'\([^)]*\)|\[[^\]]*\]|【[^】]*】|（[^）]*）', '', s)
    s = re.sub(r'\s+', ' ', s).strip(' -:,.!|')
    return s

def seed_terms(segs):
    """names that must stay in English -> {term: note}"""
    out = {}
    for g in segs:
        if g.cls not in ('name', 'keep', 'proper', 'speaker') and not (g.cls == 'title' and False): continue
        if g.hint in ('internal', 'map_info') and g.cls == 'keep': continue
        pieces = [g.text]
        if g.cls == 'proper' or (',' in g.text and g.cls in ('proper',)): pieces = g.text.split(',')
        for p in pieces:
            c = clean_name(p)
            if len(c) < (2 if HAN.search(c) else 3) or len(c) > 60 or re.fullmatch(r'[\d\W_]+', c): continue
            if g.cls == 'keep' and not re.search(r'[A-Za-z]{3}', c): continue
            if g.cls == 'speaker' and len(c.split()) > 4: continue
            out.setdefault(c, 'auto: %s' % ('proper name' if g.cls == 'proper' else 'speaker' if g.cls == 'speaker' else 'name'))
    return out

class Glossary:
    FIELDS = ['english', 'vietnamese', 'note']
    def __init__(s, path):
        s.path = path; s.rows = {}      # lower(english) -> dict
        if os.path.exists(path):
            with open(path, newline='', encoding='utf-8-sig') as f:
                for r in csv.DictReader(f):
                    e = (r.get('english') or '').strip()
                    if e and not e.startswith('#'): s.rows[e.lower()] = {'english': e, 'vietnamese': (r.get('vietnamese') or '').strip() or e, 'note': (r.get('note') or '').strip()}
    def merge_seeds(s, seeds):
        n = 0
        for k in [k for k, r in s.rows.items() if r['note'].startswith('auto:') and r['vietnamese'] == r['english'] and r['english'] not in seeds]:
            del s.rows[k]      # stale auto-seed that the user never edited
        for term, note in seeds.items():
            if term.lower() not in s.rows: s.rows[term.lower()] = {'english': term, 'vietnamese': term, 'note': note}; n += 1
        return n
    def save(s):
        os.makedirs(os.path.dirname(os.path.abspath(s.path)), exist_ok=True)
        with open(s.path, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=s.FIELDS); w.writeheader()
            for k in sorted(s.rows): w.writerow(s.rows[k])
    def relevant(s, texts, limit=120):
        blob = '\n'.join(texts).lower()
        hits = []
        for k, r in s.rows.items():
            if HAN.search(r['vietnamese']): continue      # Chinese name without an English rendering yet: nothing to tell the model
            if k in blob and re.search(r'(?<![a-z0-9])' + re.escape(k) + r'(?![a-z0-9])', blob): hits.append(r)
        hits.sort(key=lambda r: (r['vietnamese'].lower() == r['english'].lower(), -len(r['english'])))
        return hits[:limit]
