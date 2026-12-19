"""JASS analysis: which string literals are shown to players, which are chat commands / compared keys."""
import re

LIT = re.compile(r'"((?:[^"\\\r\n]|\\.)*)"')
TRIG = re.compile(r'TRIGSTR_(\d+)$')
COMMENT = re.compile(r'//[^\r\n]*')

# calls whose string arguments are shown to players (function -> {arg index: role} ; None = any arg)
DISPLAY = {
    'DisplayTextToForce': {1: 'message'}, 'DisplayTimedTextToForce': {2: 'message'},
    'DisplayTimedTextFromPlayer': {4: 'message'}, 'DisplayTextToPlayer': {3: 'message'},
    'DisplayTimedTextToPlayer': {4: 'message'}, 'DisplayTextToPlayerBJ': None,
    'TransmissionFromUnitWithNameBJ': {2: 'speaker', 4: 'dialogue'},
    'TransmissionFromUnitTypeWithNameBJ': {2: 'speaker', 4: 'dialogue'},
    'TransmissionFromUnitToForceBJ': {4: 'dialogue'},
    'DoTransmissionBasicsXYBJ': None,
    'CreateQuestBJ': {1: 'quest_title', 2: 'quest_description'},
    'QuestSetTitleBJ': {1: 'quest_title'}, 'QuestSetDescriptionBJ': {1: 'quest_description'},
    'QuestItemSetDescriptionBJ': {0: 'quest_description'}, 'QuestCreateItemBJ': {1: 'quest_description'},
    'QuestMessageBJ': {2: 'message'}, 'QuestMessageBJ2': None,
    'CreateQuestItemBJ': {1: 'quest_description'},
    'DialogSetMessageBJ': {1: 'dialog'}, 'DialogAddButtonBJ': {1: 'dialog'}, 'DialogAddQuitButtonBJ': {3: 'dialog'},
    'DialogSetMessage': {1: 'dialog'}, 'DialogAddButton': {1: 'dialog'},
    'CreateTimerDialogBJ': {1: 'ui'}, 'TimerDialogSetTitle': {1: 'ui'},
    'MultiboardSetTitleText': {1: 'ui'}, 'MultiboardSetItemValue': {1: 'ui'}, 'MultiboardSetItemValueBJ': {3: 'ui'},
    'MultiboardSetTitleTextBJ': {1: 'ui'},
    'LeaderboardSetLabelBJ': {1: 'ui'}, 'LeaderboardSetLabel': {1: 'ui'}, 'LeaderboardSetItemLabel': {2: 'ui'},
    'LeaderboardSetPlayerItemLabelBJ': {2: 'ui'}, 'LeaderboardAddItemBJ': {1: 'ui'}, 'LeaderboardSetPlayerItemValueBJ': None,
    'CreateTextTagLocBJ': {0: 'message'}, 'CreateTextTagUnitBJ': {0: 'message'}, 'SetTextTagText': {1: 'message'},
    'SetTextTagTextBJ': {1: 'message'},
    'CinematicModeBJ': None, 'ClearTextMessagesBJ': None, 'DisplayCineFilterBJ': None,
    'BlzSetAbilityTooltip': {1: 'tooltip'}, 'BlzSetAbilityExtendedTooltip': {1: 'tooltip'},
    'BlzSetAbilityActivatedTooltip': {1: 'tooltip'}, 'BlzSetAbilityActivatedExtendedTooltip': {1: 'tooltip'},
    'BlzSetUnitName': {1: 'name'}, 'BlzSetItemName': {1: 'name'}, 'BlzSetItemDescription': {1: 'description'},
    'BlzSetItemExtendedTooltip': {1: 'description'}, 'BlzSetItemTooltip': {1: 'name'},
    'SetCampaignMenuRaceBJ': None, 'SetMapName': None, 'SetMapDescription': None,
    'SetPlayerName': {1: 'name'}, 'SetUnitName': {1: 'name'}, 'SetHeroProperName': {1: 'name'},
    'SetItemName': None, 'BlzFrameSetText': {1: 'ui'}, 'BlzFrameSetTooltip': None,
    'ForceUICancelBJ': None,
    'CustomDefeatBJ': {1: 'message'}, 'QuestSetDescription': {1: 'quest_description'}, 'QuestSetTitle': {1: 'quest_title'},
    'QuestItemSetDescription': {1: 'quest_description'}, 'CreateMultiboardBJ': {2: 'ui'}, 'DzFrameSetText': {1: 'ui'},
}
# calls whose string args are identifiers / paths / keys => never translate (when not display)
NOTEXT = {
    'StringHash', 'SubString', 'StringLength', 'StringCase', 'S2I', 'S2R', 'SaveStr', 'LoadStr', 'SaveStringBJ',
    'GetObjectName', 'Preload', 'PreloadGenEnd', 'PreloadGenClear', 'PreloadGenStart', 'PreloadRefresh', 'Preloader',
    'AddSpecialEffect', 'AddSpecialEffectLoc', 'AddSpecialEffectTarget', 'AddSpecialEffectTargetUnitBJ',
    'AddSpellEffectById', 'AddSpecialEffectLocBJ', 'CreateSound', 'CreateSoundFromLabel', 'SetSoundPath', 'PlayMusic',
    'PlayThematicMusic', 'SetMusicVolume', 'SetUnitAnimation', 'QueueUnitAnimation', 'SetUnitAnimationByIndex',
    'SetUnitAnimationWithRarity', 'AddUnitAnimationProperties', 'SetDestructableAnimation', 'SetSkyModel',
    'SetTerrainFogEx', 'SetUnitBlendTime', 'BlzSetAbilityIcon', 'BlzSetUnitSkin', 'BlzSetAbilityStringField',
    'BlzGetAbilityStringField', 'SetCameraBoundsToRect', 'GetLocalizedString', 'GetLocalizedHotkey',
    'TriggerRegisterPlayerChatEvent', 'TriggerRegisterPlayerChatEventBJ', 'SetPlayerTechResearched', 'StringIdentity',
    'LoadFogStateBJ', 'InitGameCache', 'StoreInteger', 'GetStoredInteger', 'StoreReal', 'GetStoredReal', 'StoreString',
    'GetStoredString', 'StoreBoolean', 'GetStoredBoolean', 'SyncStoredInteger', 'HaveStoredInteger', 'FlushStoredMission',
    'SetMapFlag', 'SetPlayerColor', 'GroupEnumUnitsOfType', 'SetItemDropID', 'BlzFrameSetTexture', 'BlzFrameSetModel',
    'BlzGetFrameByName', 'BlzCreateFrame', 'BlzCreateSimpleFrame', 'BlzLoadTOCFile', 'SetUnitColor', 'TimerStart',
    'SetCinematicScene', 'SelectHeroSkill', 'UnitAddAbility', 'BlzSetAbilityTooltip_', 'SetAmbientDaySound',
    'SetAmbientNightSound', 'SetPlayerAbilityAvailable', 'ExecuteFunc', 'TriggerRegisterVariableEvent',
    'DestroyEffect', 'FogMaskEnable', 'EnumItemsInRect', 'SaveInteger', 'LoadInteger', 'SaveGameCache',
    'StoreUnit', 'RestoreUnit', 'Cheat', 'DisableTrigger', 'SetStackedSound', 'SetCameraField', 'AbilityId',
    'UnitId', 'ConvertRace', 'SetTerrainType', 'AddWeatherEffect', 'RemoveWeatherEffect', 'EnableWeatherEffect',
    'SetUnitPathing', 'SetWaterBaseColor', 'DefineStartLocation', 'SetStartLocPrio', 'CreateFogModifierRect',
    'SetPlayerStartLocation', 'SetPlayerRacePreference', 'SetPlayerController', 'SetPlayerSlotAvailable',
    'SetPlayerOnScoreScreen', 'StopMusic', 'PlayModelCinematic', 'PlayCinematic', 'SetCustomCampaignButtonVisible',
    'SetSoundParamsFromLabel', 'SetSoundDistances', 'SetSoundChannel', 'StartSound', 'RegisterStackedSound',
    'DoNothing', 'StartCampaignAI', 'StartMeleeAI', 'CommandAI', 'SetCampaignMenuRace', 'I2S', 'R2S', 'R2SW', 'I2R', 'GetPlayerName', 'ConvertUnits',
    'SubStringBJ', 'LoadStringBJ', 'StringLength', 'SaveStr', 'HaveSavedString',
}
CMP_FUNCS = {'TriggerRegisterPlayerChatEvent', 'TriggerRegisterPlayerChatEventBJ'}

def mask_line(ln):
    """replace literal contents by x so that parentheses/commas inside strings don't matter"""
    return LIT.sub(lambda m: '"' + 'x' * len(m.group(1)) + '"', ln)

def _split_lines(j):
    # JASS files may use \r\n, \n or lone \r
    return re.split(r'(\r\n|\n|\r)', j)

def call_context(masked, pos):
    """(function name, arg index) of the call enclosing masked[pos], or (None, None)"""
    depth = 0; idx = 0; i = pos - 1
    while i >= 0:
        ch = masked[i]
        if ch == ')': depth += 1
        elif ch == '(':
            if depth == 0:
                m = re.search(r'([A-Za-z_]\w*)\s*$', masked[:i])
                return (m.group(1) if m else None), idx
            depth -= 1
        elif ch == ',' and depth == 0: idx += 1
        i -= 1
    return None, None

def unescape(s):
    """JASS literal content -> logical text; None if it has an escape we cannot round-trip"""
    if '\\' not in s: return s
    out = []; i = 0
    while i < len(s):
        c = s[i]
        if c == '\\':
            if i + 1 >= len(s): return None
            n = s[i + 1]
            if n == '\\': out.append('\\')
            elif n == '"': out.append('"')
            elif n == 'n': out.append('\n')
            elif n == 'r': out.append('\r')
            elif n == 't': out.append('\t')
            else: return None
            i += 2
        else: out.append(c); i += 1
    return ''.join(out)

def escape(s):
    return s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')

def looks_prose(t):
    plain = re.sub(r'\|[cC][0-9a-fA-F]{8}|\|[rR]|\|n', ' ', t)
    if '\\' in t or re.search(r'^\S*/\S*$|\.(ai|pld|mdl|mdx|blp|tga|wav|mp3|dds|fdf|txt|toc|ttf|j|w3x|slk)\b', t, re.I): return False
    words = re.findall(r"[A-Za-z][A-Za-z'’\-]{2,}", plain)
    if not words: return False
    if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', t.strip()) and (re.search(r'[0-9_]', t) or re.search(r'[a-z][A-Z]', t)): return False
    p = plain.strip()
    if len(re.findall(r"[A-Za-z][A-Za-z'’\-]*", p)) >= 3: return True
    if '|c' in t and len(words) >= 1 and (' ' in p): return True
    if re.match(r'[A-Z]', p) and re.search(r'[.!?:]$', p) and ' ' in p: return True
    return False

HAN = re.compile(r'[\u3400-\u9fff\uf900-\ufaff]')
CJK_PUNCT = re.compile(r'[，。：；！？、（）【】《》“”…～]')

def looks_prose_cjk(t):
    """Chinese literal outside a known display call: prose if it has Chinese punctuation, a colour code or >= 8 Han
    characters; short bare Chinese strings are usually keys / player names / guild names and stay as they are."""
    if not HAN.search(t): return False
    if '\\' in t or re.search(r'\.(ai|pld|mdl|mdx|blp|tga|wav|mp3|dds|fdf|txt|toc|ttf|j|w3x|slk)\b', t, re.I): return False
    return bool(CJK_PUNCT.search(t) or '|c' in t or '|C' in t or len(HAN.findall(t)) >= 8)

class Lit:
    __slots__ = ('index', 'start', 'end', 'raw', 'text', 'func', 'arg', 'role', 'kind', 'line', 'ref')
    def __repr__(self): return 'Lit(%d,%r,%s/%s,%s)' % (self.index, self.raw[:30], self.func, self.arg, self.kind)

def analyse(j, mode='prose'):
    """Returns (lits, commands).
    lits: list[Lit] for ALL literals, kind in {'select','command','trigstr','skip'}
    commands: set of strings (logical text) that are compared / chat commands
    Pass 1 builds the compared-value set, pass 2 classifies (value-wide exclusion)."""
    lits = []; cmpvals = set(); trigcmp = set()
    pos = 0; lineno = 0
    for part in _split_lines(j):
        if part in ('\r\n', '\n', '\r'):
            pos += len(part); lineno += 1; continue
        ln = part; masked = mask_line(ln)
        code_end = masked.find('//')
        for m in LIT.finditer(ln):
            L = Lit(); L.index = len(lits); L.start = pos + m.start(); L.end = pos + m.end(); L.raw = m.group(1)
            L.line = lineno; L.ref = None; L.role = None
            pre = masked[:m.start()]; post = masked[m.end():]
            func, arg = call_context(masked, m.start())
            L.func, L.arg = func, arg
            iscmp = bool(re.search(r'(==|!=)\s*$', pre) or re.match(r'\s*(==|!=)', post) or re.search(r'\bStringCase\s*\(', pre) and False)
            tm = TRIG.match(m.group(1))
            L.text = unescape(m.group(1))
            if code_end != -1 and m.start() > code_end:      # inside a // comment: keep the index, never select
                L.kind = 'skip'; L.func = L.arg = None; L.role = 'comment'; lits.append(L); continue
            if tm: L.ref = int(tm.group(1)); L.kind = 'trigstr'
            else: L.kind = 'skip'
            L.role = None
            if iscmp or func in CMP_FUNCS:
                L.kind = 'command' if not tm else 'trigstr'
                L.role = 'command'
                if tm: trigcmp.add(L.ref)
                elif L.text is not None: cmpvals.add(L.text)
            lits.append(L)
        pos += len(ln)
    # pass 2 -- classify remaining literals
    disp = DISPLAY
    if mode != 'whitelist':
        try: disp = dict(DISPLAY); disp.update(display_wrappers(j))
        except Exception: disp = DISPLAY
    for L in lits:
        if L.kind in ('command', 'trigstr') or L.text is None: continue
        t = L.text
        if t in cmpvals: L.kind = 'command'; L.role = 'command'; continue
        plain = re.sub(r'\|[cC][0-9a-fA-F]{8}|\|[rR]|\|n', '', t)
        cjk = bool(HAN.search(plain))
        if not re.search(r'[A-Za-z]', plain) and not cjk: continue
        if t.startswith('-') and ' ' not in t and len(t) < 20: L.kind = 'command'; L.role = 'command'; cmpvals.add(t); continue
        spec = disp.get(L.func, False)
        if spec is not False and (spec is None or L.arg in spec):
            L.kind = 'select'; L.role = spec.get(L.arg, 'message') if spec else 'message'; continue
        if cjk and L.func == 'SaveStringBJ' and L.arg == 0 and looks_prose_cjk(t):
            L.kind = 'select'; L.role = 'message'; continue          # hashtable-stored display messages (Chinese maps)
        if L.func in NOTEXT or (L.func or '').startswith('DzAPI_') or (L.func or '').startswith('Dz') and L.func != 'DzFrameSetText': continue
        if mode == 'whitelist': continue
        if mode == 'all' or looks_prose(t) or (cjk and looks_prose_cjk(t)):
            L.kind = 'select'; L.role = 'message'
    if mode != 'whitelist': select_stored(j, lits, cmpvals)
    return lits, cmpvals, trigcmp

# ---- 2026-12-08f: Chinese display text kept in hashtables / string variables (SaveStr, set x = "...", return "...")
# value argument index of string-storing calls
STORE_VAL = {'SaveStr': 3, 'SaveStringBJ': 0, 'StoreString': 3, 'StoreStringBJ': 0, 'YDWESaveStringByString': 2,
             'YDWESaveStringByInteger': 2, 'YDWESetLocalVariableString': 1, 'YDWESetLocalVariableStringArray': 2}
ASSIGN_RE = re.compile(r'^\s*(?:set\s+\w+\s*(?:\[[^=]*\])?\s*=|local\s+string\s+\w+\s*=|return\b|(?:constant\s+)?string\s+\w+\s*=)')
KEYLINE_RE = re.compile(r'==|!=|StringHash|DzAPI_|ExecuteFunc|SyncData|StoreString|GetStoredString|GetUI|FrameFind|FindByName|CreateFrame|LoadTOC|Preload|ExExecuteScript|EXExecuteScript|require')
PATHLIKE = re.compile(r'\\|/|\.(ai|pld|mdl|mdx|blp|tga|wav|mp3|dds|fdf|txt|toc|ttf|j|w3x|slk|lua)\b', re.I)

def select_stored(j, lits, cmpvals):
    lines = re.split(r'\r\n|\n|\r', j)
    def is_value(L):
        if L.role == 'comment' or L.text is None: return False
        if L.func in STORE_VAL: return L.arg == STORE_VAL[L.func]
        if L.func is None:
            ln = lines[L.line] if L.line < len(lines) else ''
            return bool(ASSIGN_RE.match(mask_line(ln)))
        return False
    # texts used anywhere as a key / identifier (any Chinese literal outside value, display or comment positions)
    keyset = set(cmpvals)
    for L in lits:
        if L.text is None or not HAN.search(L.text) or L.role == 'comment': continue
        if L.kind == 'select' or L.kind == 'command' or L.kind == 'trigstr': 
            if L.kind == 'command': keyset.add(L.text)
            continue
        if not is_value(L): keyset.add(L.text)
    # variables / hashtable slots / YDWE locals that flow into comparisons or key functions
    keyvars = set(); loadslots = set(); ydlocals = set(); fnof = []; cur = None
    for ln in lines:
        m = re.match(r'\s*(?:constant\s+)?function\s+(\w+)', ln)
        if m: cur = m.group(1)
        fnof.append(cur)
    for ln in lines:
        # frame lookups by literal name (DzFrameFindByName("x" + I2S(i), 0)) are not key usage of the other values on the line
        ln = re.sub(r'\w*FindByName\s*\((?:[^()]|\([^()]*\))*\)', 'F', ln)
        ml = mask_line(ln)
        cut = ml.find('//'); ml = ml if cut < 0 else ml[:cut]
        # comparisons with null / booleans / numbers are not string-key usage
        ml = re.sub(r'(==|!=)\s*(null|true|false|-?[\d.]+\b)', ' ', ml)
        ml = re.sub(r'\b(null|true|false|-?[\d.]+)\s*(==|!=)', ' ', ml)
        if not KEYLINE_RE.search(ml): continue
        keyvars.update(re.findall(r'\b(udg_\w+|[A-Za-z_]\w*)\b', ml))
        for m in re.finditer(r'LoadStr\(\s*([^,()]+),\s*([^,()]+),\s*([^,()]+)\)', ln): loadslots.add((m.group(1).strip(), m.group(3).strip()))
        for m in re.finditer(r'YDWEGetLocalVariableString(?:Array)?\(\s*"([^"]*)"', ln): ydlocals.add(m.group(1))
    for L in lits:
        if L.kind != 'skip' or L.text is None or L.role == 'comment' or not is_value(L): continue
        t = L.text
        if not HAN.search(re.sub(r'\|[cC][0-9a-fA-F]{8}|\|[rR]|\|n', '', t)): continue
        if t in keyset or PATHLIKE.search(t) or re.search(r'[\udc80-\udcff]', L.raw): continue
        ln = lines[L.line] if L.line < len(lines) else ''
        if L.func is None:
            m = re.match(r'\s*set\s+(\w+)', ln)
            if m and m.group(1) in keyvars: continue
            if re.match(r'\s*local\s+string\s+(\w+)', ln) and re.match(r'\s*local\s+string\s+(\w+)', ln).group(1) in keyvars: continue
            if re.match(r'\s*return\b', ln) and (L.line >= len(fnof) or fnof[L.line] is None or fnof[L.line] in keyvars): continue
        elif L.func == 'SaveStr':
            m = re.search(r'SaveStr\(\s*([^,()]+),\s*([^,()]+),\s*([^,()]+),', ln)
            if m and (m.group(1).strip(), m.group(3).strip()) in loadslots: continue
        elif L.func.startswith('YDWESetLocalVariableString'):
            m = re.search(r'YDWESetLocalVariableString(?:Array)?\(\s*"([^"]*)"', ln)
            if m and m.group(1) in ydlocals: continue
        L.kind = 'select'; L.role = 'message'

def trigstr_usage(lits):
    """wts id -> list of (func, arg, role) from the script"""
    use = {}
    for L in lits:
        if L.ref is not None:
            spec = DISPLAY.get(L.func, False)
            role = L.role
            if role is None:
                role = (spec.get(L.arg, 'message') if spec else 'message') if spec is not False and (spec is None or L.arg in spec) else 'other'
            use.setdefault(L.ref, []).append((L.func, L.arg, role, L.index))
    return use

def transmission_speakers(j, lits):
    """wts-id / literal-index of message -> speaker (id or text) for Transmission* calls on the same line"""
    byline = {}
    for L in lits: byline.setdefault(L.line, []).append(L)
    out = {}
    for ln, ls in byline.items():
        sp = [L for L in ls if L.func and L.func.startswith('Transmission') and L.role in (None, 'speaker')]
        msgs = [L for L in ls if L.func and L.func.startswith('Transmission')]
        spk = [L for L in msgs if (DISPLAY.get(L.func) or {}).get(L.arg) == 'speaker']
        dlg = [L for L in msgs if (DISPLAY.get(L.func) or {}).get(L.arg) == 'dialogue']
        if spk and dlg:
            for d in dlg: out[d.index] = spk[0]
    return out

NAME_GETTERS = re.compile(r'\b(GetItemName|GetUnitName|GetHeroProperName|GetObjectName|GetAbilityName|EXGetItemDataString|EXGetUnitString|EXGetAbilityDataString|BlzGetItemStringField|BlzGetUnitStringField)\s*\(')

def name_cmpvals(j, lits):
    """compared literals that are matched against object (unit/item/hero) NAMES, directly or through a variable"""
    # v4.10: line-based (CR-only / CRLF / LF scripts). The old whole-file regex with a [^\n]* lookahead was quadratic on
    # CR-only scripts (e.g. campaign chapters saved by old editors: 3.5 MB on "one line" -> ~115 s).
    vars_ = set()
    setre = re.compile(r'(?:set|local\s+string)\s+(\w+)(?:\[[^\]\r\n]*\])?\s*=\s*(?=[^\r\n]*' + NAME_GETTERS.pattern + ')')
    for ln in re.split(r'\r\n|\r|\n', j):
        if NAME_GETTERS.search(ln):
            for m in setre.finditer(ln):
                vars_.add(m.group(1))
    vre = re.compile(r'\b(' + '|'.join(map(re.escape, sorted(vars_))) + r')\b') if vars_ else None
    out = set()
    for L in lits:
        if L.kind != 'command' or L.text is None: continue
        st = L.start
        a = max(j.rfind('\n', 0, st), j.rfind('\r', 0, st)) + 1
        bs = [x for x in (j.find('\n', st), j.find('\r', st)) if x >= 0]
        ln = j[a:min(bs) if bs else len(j)]
        if NAME_GETTERS.search(ln) or (vre and vre.search(ln)): out.add(L.text)
    return out


# ---- 2026-12-08f: user functions that only display a string parameter (SimError(p, msg) ...)
_DISP_LINE = re.compile(r'\b(DisplayTextToForce|DisplayTimedTextToForce|DisplayTextToPlayer|DisplayTimedTextToPlayer|DisplayTimedTextFromPlayer|DzFrameSetText|QuestMessageBJ|BJDebugMsg_none)\s*\(')
def display_wrappers(j):
    out = {}
    for m in re.finditer(r'^\s*function\s+(\w+)\s+takes\s+(.*?)\s+returns\s+\w+[^\n]*\n(.*?)^\s*endfunction', j, re.M | re.S):
        name, params, body = m.group(1), m.group(2), m.group(3)
        if params.strip() == 'nothing': continue
        ps = [x.strip().split() for x in params.split(',')]
        for idx, pp in enumerate(ps):
            if len(pp) != 2 or pp[0] != 'string': continue
            P = pp[1]; ok = False; bad = False
            for ln in body.split('\n'):
                code = mask_line(ln); c = code.find('//'); code = code if c < 0 else code[:c]
                if not re.search(r'\b%s\b' % re.escape(P), code): continue
                if _DISP_LINE.search(code) and not re.search(r'==|!=', code): ok = True; continue
                if re.match(r'\s*set\s+%s\s*=' % re.escape(P), code) and not re.search(r'==|!=|Hash|ExecuteFunc|DzAPI', code): continue
                bad = True; break
            if ok and not bad: out.setdefault(name, {})[idx] = 'message'
    return out
