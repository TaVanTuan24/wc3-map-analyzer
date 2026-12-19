# -*- coding: utf-8 -*-
"""WC3 RPG Map Analyzer v4.5 - Dich AI (backend, khong phu thuoc Qt).

Dung cac module thuan cua WC3-Viet-Translator (vendored trong goi wc3tr/) de tach chuoi, dong goi lo,
goi AI, kiem tra ma mau/placeholder... Toan bo doc/ghi MPQ di qua wc3_mpq / wc3_mpq_writer cua tool nay
(nen map co bao ve GRT nhu KVCT van mo/ghi duoc).

Luong: MapTexts(path) -> build_entries(opts) -> estimate() -> Runner.run() (mock hoac AI that) ->
review (Project.state) -> build_replacements() -> save_vi() (rebuild + kiem tra + doc lai)."""
import collections
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

import wc3_mpq as mq
import wc3_mpq_writer as mw
import wc3_edit
from wc3tr import extract, jassx, glossary, llm
from wc3tr.textfmt import HAN, fix_break_spaces, restore_empty_spans, normalize_colors, strip_codes, validate_keep, is_vietnamese, has_letters

APP_DIR_NAME = "WC3RPGAnalyzer"

# ------------------------------------------------------------------------------------------------ nhom noi dung
GROUPS = [
    ("tip", "Tooltip / mô tả", "unit · item · ability · upgrade"),
    ("name", "Tên", "unit · item · ability · hero"),
    ("script", "Text trong script", "thông báo · quest · hội thoại"),
    ("map", "Mô tả map / loading", "war3map.w3i · màn hình chờ"),
]
GROUP_LABEL = {g: l for g, l, _ in GROUPS}

TEXT_RE = re.compile(r'^(war3map|war3campaign)\.(wts|j|lua|w3[uatqhbdi]|w3f|w3r|w3c|w3s)$|^scripts\\war3map\.(j|lua)$|'
                     r'^war3mapskin\.txt$|^war3mapmisc\.txt$|^units\\[^\\]*strings\.txt$', re.I)
CANDIDATES = ['war3map.wts', 'war3map.j', 'scripts\\war3map.j', 'war3map.lua', 'scripts\\war3map.lua', 'war3map.w3i',
              'war3map.w3u', 'war3map.w3t', 'war3map.w3a', 'war3map.w3h', 'war3map.w3q', 'war3map.w3b', 'war3map.w3d',
              'war3map.w3r', 'war3map.w3c', 'war3map.w3s', 'war3mapSkin.txt', 'war3mapMisc.txt',
              'Units\\CommandStrings.txt', 'Units\\CampaignUnitStrings.txt', 'Units\\CampaignAbilityStrings.txt',
              'Units\\ItemStrings.txt', 'Units\\HumanUnitStrings.txt', 'Units\\OrcUnitStrings.txt',
              'Units\\UndeadUnitStrings.txt', 'Units\\NightElfUnitStrings.txt', 'Units\\NeutralUnitStrings.txt',
              'Units\\CommonAbilityStrings.txt', 'Units\\NeutralAbilityStrings.txt', 'Units\\HumanAbilityStrings.txt',
              'Units\\OrcAbilityStrings.txt', 'Units\\UndeadAbilityStrings.txt', 'Units\\NightElfAbilityStrings.txt',
              'Units\\ItemAbilityStrings.txt', 'Units\\CampaignUpgradeStrings.txt', 'Units\\NeutralUpgradeStrings.txt',
              'Units\\HumanUpgradeStrings.txt', 'Units\\OrcUpgradeStrings.txt', 'Units\\UndeadUpgradeStrings.txt',
              'Units\\NightElfUpgradeStrings.txt']
# SLK (Units\UnitData.slk, AbilityData.slk...) chi chua so lieu / ID -> khong dich. Chu hien thi cua map dung SLK
# (KVCT, Sacrifice) nam trong Units\*Strings.txt -> da duoc tach o tren.
SLK_RE = re.compile(r'\.slk$', re.I)

JASS_VERSIONS = ("1.27", "1.31.1")
JASS_LIT_MAX = extract.JASS_LIT_MAX

PROVIDERS = collections.OrderedDict([
    ("grok_cli", dict(label="Grok CLI", sub="đăng nhập sẵn · không cần key", model="grok-4.7", needs_key=False,
                      reasoning_effort="low", batch_size=400, batch_chars=30000, batch_out_bytes=60000, batch_size_long=120,
                      batch_out_bytes_long=32000, split_prompt_chars=12000, concurrency=4, timeout=1800,
                      max_retries=3, price_in=2.0, price_out=6.0, grok_bin="grok")),
    # v4.24: OpenAI Codex CLI (ChatGPT login, subscription -> price 0). One map is translated by ONE provider (cache stays single-provider).
    ("codex_cli", dict(label="Codex CLI", sub="đăng nhập ChatGPT sẵn · không cần key", model="gpt-6.3-astra", needs_key=False,
                       reasoning_effort="low", batch_size=100, batch_chars=8000, batch_out_bytes=16000, batch_size_long=40,
                       batch_out_bytes_long=12000, split_prompt_chars=12000, concurrency=4, timeout=300, cli_batch_timeout=300,
                       cli_wall_timeout=420, max_retries=3, price_in=0.0, price_out=0.0, codex_bin="codex")),
    ("xai", dict(label="xAI API", sub="api.x.ai · cần API key", base_url="https://api.x.ai/v1", model="grok-4.7",
                 needs_key=True, env="XAI_API_KEY", reasoning_effort="low", max_tokens=16000, batch_size=40,
                 batch_chars=6000, concurrency=4, timeout=300, max_retries=3, price_in=2.0, price_out=6.0)),
    ("deepseek", dict(label="DeepSeek", sub="OpenAI-compatible · cần key", base_url="https://api.inference.wandb.ai/v1",
                      model="deepseek-ai/DeepSeek-V4.1-Flash-1017", needs_key=True, env="DEEPSEEK_API_KEY",
                      max_tokens=8192, batch_size=20, batch_chars=5000, concurrency=4, timeout=180, max_retries=3,
                      price_in=0.5, price_out=2.0)),
    ("custom", dict(label="Tùy chỉnh", sub="URL OpenAI-compatible", base_url="", model="", needs_key=True,
                    env="WC3TR_API_KEY", max_tokens=8192, batch_size=20, batch_chars=5000, concurrency=2, timeout=180,
                    max_retries=3, price_in=0.0, price_out=0.0)),
])


# ------------------------------------------------------------------------------------------------ thu muc profile
def profile_dir():
    """Thu muc rieng cua nguoi dung (KHONG phai thu muc output map): %APPDATA%\\WC3RPGAnalyzer hoac ~/.config/..."""
    env = os.environ.get("WC3TR_HOME")
    if env:
        d = env
    elif os.name == "nt":
        d = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), APP_DIR_NAME)
    else:
        d = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "wc3rpganalyzer")
    os.makedirs(d, exist_ok=True)
    return d


def _safe(s):
    return re.sub(r"[^\w.\-]+", "_", s, flags=re.U)[:60] or "map"


# ------------------------------------------------------------------------------------------------ luu key
class _Blob:
    pass


def _dpapi():
    """-> (protect, unprotect) dung Windows DPAPI qua ctypes, hoac None."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32

        def _in(b):
            buf = ctypes.create_string_buffer(b, len(b))
            return BLOB(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf

        def _out(blob):
            data = ctypes.string_at(blob.pbData, blob.cbData)
            kernel32.LocalFree(blob.pbData)
            return data

        def protect(b):
            bi, _keep = _in(b)
            bo = BLOB()
            if not crypt32.CryptProtectData(ctypes.byref(bi), "WC3RPGAnalyzer", None, None, None, 1, ctypes.byref(bo)):
                raise OSError("CryptProtectData failed")
            return _out(bo)

        def unprotect(b):
            bi, _keep = _in(b)
            bo = BLOB()
            if not crypt32.CryptUnprotectData(ctypes.byref(bi), None, None, None, None, 1, ctypes.byref(bo)):
                raise OSError("CryptUnprotectData failed")
            return _out(bo)
        # tu kiem tra
        if unprotect(protect(b"x")) != b"x":
            return None
        return protect, unprotect
    except Exception:  # noqa: BLE001
        return None


class KeyStore:
    """Key API luu theo tung nha cung cap trong thu muc profile/keys (khong bao gio trong thu muc output map).
    Windows: ma hoa DPAPI (chi tai khoan Windows nay giai ma duoc). Noi khac: file thuong chmod 600 (co canh bao)."""

    def __init__(self, root=None):
        self.dir = os.path.join(root or profile_dir(), "keys")
        self._dp = _dpapi()

    @property
    def backend(self):
        return "dpapi" if self._dp else "plain"

    def _path(self, provider):
        return os.path.join(self.dir, "%s.key" % _safe(provider))

    def set(self, provider, key):
        key = (key or "").strip()
        if not key:
            return self.delete(provider)
        os.makedirs(self.dir, exist_ok=True)
        if self._dp:
            data = b"DPAPI1\n" + self._dp[0](key.encode("utf-8"))
        else:
            data = b"PLAIN1\n" + key.encode("utf-8")
        p = self._path(provider)
        tmp = p + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, p)

    def delete(self, provider):
        try:
            os.remove(self._path(provider))
        except OSError:
            pass

    def _load(self, provider):
        p = self._path(provider)
        if not os.path.isfile(p):
            return None, None
        try:
            raw = open(p, "rb").read()
            if raw.startswith(b"DPAPI1\n"):
                if not self._dp:
                    return None, "dpapi-unavailable"
                return self._dp[1](raw[7:]).decode("utf-8"), "dpapi"
            if raw.startswith(b"PLAIN1\n"):
                return raw[7:].decode("utf-8"), "plain"
        except Exception:  # noqa: BLE001
            return None, "corrupt"
        return None, "corrupt"

    def get(self, provider):
        k, _ = self._load(provider)
        if k:
            return k
        env = PROVIDERS.get(provider, {}).get("env")
        return (os.environ.get(env) or "").strip() if env else ""

    def status(self, provider):
        """-> (code, text) - KHONG bao gio tra ve key."""
        if not PROVIDERS.get(provider, {}).get("needs_key", True):
            return "nokey", "không cần key"
        k, how = self._load(provider)
        if k:
            return "saved", ("đã lưu (mã hoá Windows DPAPI)" if how == "dpapi" else "đã lưu (file thường – chưa mã hoá)")
        if how == "dpapi-unavailable":
            return "bad", "key đã lưu bằng DPAPI nhưng không giải mã được"
        env = PROVIDERS.get(provider, {}).get("env")
        if env and os.environ.get(env):
            return "env", "dùng biến môi trường %s" % env
        return "none", "chưa có key"


def grok_status(bin_name="grok"):
    exe = llm.grok_exe({"grok_bin": bin_name})
    return (True, exe) if exe else (False, "không thấy lệnh `grok` trên PATH")


def codex_status(bin_name="codex"):
    """v4.24: (ok, text) - co lenh codex tren PATH (khong goi mang)."""
    exe = llm.codex_exe({"codex_bin": bin_name})
    return (True, exe) if exe else (False, "không thấy lệnh `codex` trên PATH")


# ------------------------------------------------------------------------------------------------ cai dat
def load_settings():
    p = os.path.join(profile_dir(), "translate_settings.json")
    d = {}
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        d = {}
    d.setdefault("provider", "grok_cli")
    d.setdefault("models", {k: v["model"] for k, v in PROVIDERS.items()})
    d.setdefault("base_urls", {"custom": ""})
    d.setdefault("prices", {k: [v["price_in"], v["price_out"]] for k, v in PROVIDERS.items()})
    d.setdefault("groups", {g: True for g, _, _ in GROUPS})
    d.setdefault("cjk_names", "thuanviet")
    d.setdefault("jass", list(JASS_VERSIONS))
    d.setdefault("cap", 2.0)
    d.setdefault("sample", 20)
    d.setdefault("mock", False)
    d.pop("api_key", None)
    return d


def save_settings(d):
    d = {k: v for k, v in d.items() if "key" not in k.lower()}       # khong bao gio ghi key vao settings
    p = os.path.join(profile_dir(), "translate_settings.json")
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def provider_cfg(settings, keystore=None, mock=None):
    """cfg cho llm.Translator (co api_key - chi dung trong bo nho)."""
    pid = settings.get("provider", "grok_cli")
    P = dict(PROVIDERS[pid])
    cfg = dict(provider=pid, model=(settings.get("models") or {}).get(pid) or P.get("model", ""),
               base_url=(settings.get("base_urls") or {}).get(pid) or P.get("base_url", ""),
               temperature=0.3, max_tokens=P.get("max_tokens", 8192), batch_size=P["batch_size"],
               batch_chars=P["batch_chars"], batch_out_bytes=P.get("batch_out_bytes", 0),
               batch_size_long=P.get("batch_size_long", 0), batch_out_bytes_long=P.get("batch_out_bytes_long", 0),
               split_prompt_chars=P.get("split_prompt_chars", 0), concurrency=P["concurrency"], max_retries=P["max_retries"],
               timeout=P["timeout"], json_mode=True, reasoning_effort=P.get("reasoning_effort", ""),
               grok_bin=P.get("grok_bin", "grok"), cjk_names=settings.get("cjk_names", "thuanviet"),
               extra_instructions="", extra_body={})
    if pid == "codex_cli":
        cfg["codex_bin"] = P.get("codex_bin", "codex")
        for k in ("cli_batch_timeout", "cli_wall_timeout", "cli_timeout_retries", "codex_disable"):
            if k in P:
                cfg[k] = P[k]
    pr = (settings.get("prices") or {}).get(pid) or [P["price_in"], P["price_out"]]
    cfg["price_in"], cfg["price_out"] = float(pr[0] or 0), float(pr[1] or 0)
    cfg["cost_cap"] = float(settings.get("cap") or 0)
    if pid not in ("grok_cli", "codex_cli") and keystore is not None and not (settings.get("mock") if mock is None else mock):
        cfg["api_key"] = keystore.get(pid)
    return cfg


# ------------------------------------------------------------------------------------------------ doc map
def _norm(n):
    return n.replace("/", "\\")


KKWE_MAGIC = b"KKWE PLUG-IN ENCRYPT JASS"
KKWE_NOTE = ("script KKWE mã hoá (KKWE PLUG-IN ENCRYPT JASS): war3map.j chỉ là stub, chuỗi do trigger tạo "
             "(tên/biển cửa hàng, giao diện, thông báo) KHÔNG đọc/dịch được")


def kkwe_encrypted_script(arc, files):
    """v4.24: map KKWE 'ma hoa JASS': war3map.j la stub, script that nam trong 1 block MPQ ma hoa khong ten,
    giai ma MPQ xong bat dau bang KKWE_MAGIC (lop ma hoa rieng cua KKWE). -> True neu tim thay."""
    j = files.get("war3map.j") or files.get("scripts\\war3map.j") or b""
    if len(j) > 4096 or b"KKWE" not in j:
        return False
    try:
        taken = arc.named_blocks(list(files.keys()) + ["war3map.j", "scripts\\war3map.j"])
    except Exception:  # noqa: BLE001
        taken = set()
    for bi, (_o, _c, fsize, flags) in enumerate(arc.blocks):
        if bi in taken or fsize < 4096 or not flags & mq.FLAG_ENCRYPTED or not flags & mq.FLAG_EXISTS:
            continue
        try:
            head = arc.read_unnamed_encrypted(bi)[:64]
        except Exception:  # noqa: BLE001
            continue
        if head.startswith(KKWE_MAGIC):
            return True
    return False


class MapTexts:
    """Doc cac file chua chu tu map bang wc3_mpq (ho tro GRT) va tach chuoi bang wc3tr.extract."""

    def __init__(self, path, log=None):
        self.path = os.path.abspath(path)
        self.log = log or (lambda s: None)
        arc = mq.MPQArchive(self.path)
        try:
            self.notes = list(arc.notes)
            self.protected = any(("truong rac" in n) or ("offset am" in n) or ("header gia" in n) for n in self.notes)
            names = {}
            listed = list(arc.listfile())
            for n in listed:
                if TEXT_RE.match(_norm(n)):
                    names[_norm(n).lower()] = n
            for c in CANDIDATES:
                if _norm(c).lower() not in names and arc.has_file(c):
                    names[_norm(c).lower()] = c
            self.files = {}
            for low, n in names.items():
                try:
                    self.files[_norm(n)] = arc.read_file(n)
                except Exception as e:  # noqa: BLE001
                    self.log("[!] không đọc được %s: %s" % (n, e))
            self.slk = [n for n in listed if SLK_RE.search(n)]
            for c in ("Units\\UnitData.slk", "Units\\AbilityData.slk", "Units\\ItemData.slk", "Units\\UpgradeData.slk",
                      "Units\\UnitBalance.slk", "Units\\UnitUI.slk", "Units\\UnitWeapons.slk", "Units\\UnitAbilities.slk"):
                if c not in self.slk and arc.has_file(c):
                    self.slk.append(c)
            self.block_count = len(arc.blocks)
            self.kkwe_encrypted = kkwe_encrypted_script(arc, self.files)
            if self.kkwe_encrypted:
                self.notes.append(KKWE_NOTE)
        finally:
            arc.close()
        self.stem = os.path.splitext(os.path.basename(self.path))[0]
        self.ut = extract.UnitText(os.path.basename(self.path), dict(self.files), "prose", prefix="war3map")
        self.segs = self.ut.segs
        self.obj_ids = set()
        for ext, v in getattr(self.ut, "obj", {}).items():
            try:
                for tab in v[2]:
                    for (oa, na, _ma) in tab:
                        for x in (oa, na):
                            if isinstance(x, (bytes, bytearray)):
                                x = x.decode("latin-1", "replace")
                            if x and len(x) == 4:
                                self.obj_ids.add(x)
            except Exception:  # noqa: BLE001
                pass
        self.lang = self._detect_lang()

    def _detect_lang(self):
        n = h = 0
        for g in self.segs:
            if g.cls in ("keep", "command") or not has_letters(g.text):
                continue
            n += 1
            if HAN.search(g.text):
                h += 1
        self.lang_share = (h / n) if n else 0.0
        return "zh" if n and h / n >= 0.2 else "en"

    @property
    def script_name(self):
        return getattr(self.ut, "jname", None)


# ------------------------------------------------------------------------------------------------ phan loai
def seg_group(g):
    if g.cls in ("name", "proper"):
        return "name"
    k = g.loc[0]
    if k == "span" or g.cls == "maptitle" or g.hint in ("map_info", "map_title"):
        return "map"
    if k == "j":
        return "script"
    if k == "wts":
        c = (g.ctx or "").split(" ", 1)[0]
        if c in ("obj", "ini"):
            return "tip"
        if c == "w3":
            return "map"
        return "script"
    return "tip"


_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
_PATH = re.compile(r"^[\w .\-\\/]+\.(?:mdx|mdl|blp|tga|dds|mp3|wav|flac|ogg|txt|j|lua|w3x|w3m|slk)$", re.I)
_IDLIST = re.compile(r"^[A-Za-z0-9]{4}(?:\s*[,;]\s*[A-Za-z0-9]{4})+$")
_CMD = re.compile(r"^-[^\s]{1,24}(?:\s+[^\s]{1,12})?$")
_KEY1 = re.compile(r"^[a-z][A-Za-z0-9_]*\s*:?\s*$")              # 'expuplv', 'cBac: '
_KEY2 = re.compile(r"^[A-Za-z0-9_.]*[_0-9.][A-Za-z0-9_.]*\s*:?\s*$")     # 'cstat3', 'HERO_LV', 'a.b.c'


_LUACALL = re.compile(r"^(?:require|dofile|loadstring)\s*\(|^[A-Za-z_]\w*(?:[.:][A-Za-z_]\w*)+\s*\(")


def code_like(text, group, obj_ids=()):
    """-> ly do (str) neu chuoi trong giong ma/khoa/ID (KHONG BAO GIO dich), None neu la chu binh thuong."""
    t = strip_codes(text or "").strip()
    if not t:
        return None
    if extract.is_data_code(text):
        return "dữ liệu dạng key:value"
    if t in obj_ids or (len(t) == 4 and re.fullmatch(r"[A-Za-z][A-Za-z0-9]{3}", t) and re.search(r"\d", t)):
        return "mã object (rawcode)"
    if _IDLIST.match(t) and re.search(r"\d", t):
        return "danh sách mã object"
    if _URL.search(t) and len(t.split()) <= 2:
        return "đường dẫn web"
    if _PATH.match(t) or ("\\" in t and " " not in t):
        return "đường dẫn file"
    if _CMD.match(t):
        return "lệnh chat"
    if group == "script" and _LUACALL.match(t) and not re.search(r"[\u3400-\u9fff]", t):
        return "lệnh Lua (require/gọi hàm)"   # v4.21e: require('mod').input(3) etc. are code strings, not text
    if group == "script":
        if len(re.findall(r"[^\W\d_]", t)) <= 3:
            return "mảnh ghép ngắn / ký hiệu"
        if _KEY1.match(t):
            return "khoá / mã nội bộ"
        if _KEY2.match(t) and re.search(r"[A-Za-z]", t) and not re.fullmatch(r"[A-Z][a-z]+\d*", t):
            return "khoá / mã nội bộ"
    return None


class Entry:
    __slots__ = ("key", "group", "cls", "hint", "text", "ctx", "order", "sids", "keep", "status", "why", "where")

    def __init__(self, **k):
        for a in self.__slots__:
            setattr(self, a, k.get(a))

    def job(self):
        d = dict(key=self.key, cls=self.cls, hint=self.hint, text=self.text, ctx=self.ctx, unit="map",
                 order=self.order, sids=list(self.sids))
        if self.keep:
            d["keep"] = list(self.keep)
        return d


def _where(g):
    f = (g.file or "").replace("/", "\\").rsplit("\\", 1)[-1]
    c = (g.ctx or "").strip()
    if g.loc[0] == "obj" or (len(g.loc) == 4 and g.loc[0] in ("w3u", "w3t", "w3a", "w3h", "w3q", "w3b", "w3d")):
        return "%s %s" % (f, c[:40])
    if g.loc[0] == "j":
        return "war3map.j #%s" % g.loc[1]
    if g.loc[0] == "wts":
        return "wts #%s %s" % (g.loc[1], c.split(";")[0][:40])
    return ("%s %s" % (f, c[:40])).strip()


OBJ_KIND = {"w3t": "item", "w3u": "unit", "w3a": "ability", "w3q": "upgrade", "w3h": "buff", "w3b": "destructable",
            "w3d": "doodad"}


def _name_kind(g):
    f = (g.file or "").lower()
    ext = f.rsplit(".", 1)[-1]
    if ext in OBJ_KIND:
        return OBJ_KIND[ext]
    if "item" in f:
        return "item"
    if "abilit" in f:
        return "ability"
    if "upgrade" in f:
        return "upgrade"
    m = re.match(r"obj name (w3[a-z])", g.ctx or "")
    if m:
        return OBJ_KIND.get(m.group(1), "unit")
    return "unit"


_SURR = re.compile('[\ud800-\udfff]')


def build_entries(mt, groups=None):
    """-> (entries OrderedDict key->Entry, stats). groups: set nhom duoc bat (None = tat ca).
    status: 'todo' (gui AI) | 'locked' (ma/khoa/lenh: KHONG dich) | bo qua (khong tinh)."""
    groups = set(groups or [g for g, _, _ in GROUPS])
    ents = collections.OrderedDict()
    stats = dict(skip=collections.Counter(), locked=collections.Counter(), segs=len(mt.segs))
    # chuoi script dem so sanh voi ten object (GetUnitName(u) == "...") -> ten do KHONG duoc doi
    cmp_names = [c for c in getattr(mt.ut, "name_cmp", ()) if c and len(re.findall(r"[^\W\d_]", strip_codes(c))) >= 3]
    chat = getattr(mt.ut, "chat", ())
    for g in mt.segs:
        grp = seg_group(g)
        text = g.text
        lock = None
        cls = None
        hint = g.hint
        if grp == "name":
            if not has_letters(text) or is_vietnamese(text):
                stats["skip"]["tên đã là tiếng Việt / không có chữ"] += 1
                continue
            kind = _name_kind(g)
            if kind in ("buff", "doodad", "destructable") and g.loc[0] != "ini":
                stats["skip"]["tên chỉ hiện trong editor"] += 1
                continue
            if any(c in text for c in cmp_names):
                lock = "tên được script so sánh"
            cls = "cjkname" if HAN.search(text) else "name"
            hint = kind + "_name"
        else:
            ok, why = extract.needs_translation(g)
            if not ok:
                if why in ("command",):
                    lock = "lệnh chat / chuỗi so sánh trong trigger"
                elif why == "bare name":
                    grp, cls, hint = "name", "name", _name_kind(g) + "_name"
                else:
                    stats["skip"][why] += 1
                    continue
            if cls is None:
                cls = "title" if g.cls == "title" else (g.cls if g.cls in ("maptitle", "speaker") else "text")
        if lock is None and _SURR.search(text):
            lock = "UTF-8 hỏng (byte cắt cụt) – giữ nguyên"   # v4.21d: lone surrogate cannot be sent to the model / hashed
        if lock is None:
            lock = code_like(text, grp, mt.obj_ids)
        ntext = normalize_colors(text) if cls not in ("name", "cjkname") else text
        key = hashlib.sha1(repr((cls, hint, ntext)).encode("utf-8")).hexdigest()[:16]
        e = ents.get(key)
        if e is None:
            e = ents[key] = Entry(key=key, group=grp, cls=cls, hint=hint, text=ntext, ctx=g.ctx, order=g.order,
                                  sids=[], keep=None, status="locked" if lock else "todo", why=lock, where=_where(g))
            kp = sorted(c for c in chat if c in ntext)
            if kp:
                e.keep = kp
        e.sids.append(g.sid)
        if lock and e.status != "locked":
            e.status, e.why = "locked", lock
    # lenh chat / chuoi so sanh trong script (khong phai segment): hien de nguoi dung thay - khong bao gio dich
    for c in sorted(getattr(mt.ut, "commands", ()) or ()):
        if not c or not c.strip():
            continue
        key = hashlib.sha1(repr(("command", c)).encode("utf-8")).hexdigest()[:16]
        if key not in ents:
            ents[key] = Entry(key=key, group="script", cls="command", hint="command", text=c, ctx="", order=(9, 0),
                              sids=[], keep=None, status="locked", why="lệnh chat / chuỗi so sánh trong trigger",
                              where="war3map.j")
    for e in ents.values():
        if e.status == "locked":
            stats["locked"][e.why] += 1
    stats["groups_on"] = sorted(groups)
    return ents, stats


def group_counts(ents):
    """-> {group: dict(n, chars, locked)} cho chuoi can dich (khong tinh khoa)."""
    out = {g: dict(n=0, chars=0, locked=0) for g, _, _ in GROUPS}
    for e in ents.values():
        d = out[e.group]
        if e.status == "locked":
            d["locked"] += 1
        else:
            d["n"] += 1
            d["chars"] += len(e.text)
    return out


GROK_CLI_OVERHEAD = 9500           # v4.17: 17k -> ~9.3k after removing the CLI tool definitions (measured)          # v4.12: token dau vao co dinh moi lenh goi grok CLI (do tren may that)


def estimate(entries, cfg, cached=0):
    """Uoc tinh token/chi phi. -> dict(n, chars, tok_in, tok_out, batches, cost_lo, cost_hi)."""
    n = len(entries)
    chars = sum(len(e.text) for e in entries)
    bs = max(1, int(cfg.get("batch_size") or 20))
    bc = max(1, int(cfg.get("batch_chars") or 5000))
    batches = max(-(-n // bs), -(-chars // bc)) if n else 0
    if n and cfg.get("batch_out_bytes"):          # v4.16: same adaptive plan the run will use
        from wc3tr.llm import plan_batches
        jobs = [dict(text=e.text, cls="text", unit=0) for e in entries]
        batches = max(batches, len(plan_batches(jobs, cfg)))
    tin = chars / 3.2 + n * 25 + batches * 1100
    tout = chars / 2.2
    pin, pout = float(cfg.get("price_in") or 0), float(cfg.get("price_out") or 0)
    if cfg.get("provider") == "grok_cli" and n:
        # v4.12: hieu chinh theo 5 lan chay that (Grok CLI grok-4.7, 1.27 DZ): moi lenh goi ~17k token dau vao co dinh
        # (prompt he thong cua CLI) + ~5-12.5k token suy nghi; so lenh goi thuc te = 1.3-3.5 x so lo (pha ten + chia nho khi
        # loi JSON); dau ra tieng Viet ~0.8-1.6 token/ky tu goc. Thuc te/uoc tinh (USD): Mao 0.50 (0.37-1.60),
        # KN8 7.82 (4.52-13.76), Dao 5.35 (2.30-9.13), TMZX 7.41 (3.28-10.06), MeiLing 8.35 (5.16-16.73).
        def _c(calls, k_out, reason, cache):
            ti = calls * GROK_CLI_OVERHEAD + chars / 2 + n * 25
            return ti, chars * k_out + calls * reason, (ti * pin * (1 - cache) + (chars * k_out + calls * reason) * pout) / 1e6
        _ti, _to, lo = _c(batches * 1.3 + 1, 0.8, 5000, 0.4)
        tin, tout, mid = _c(batches * 2 + 1, 1.15, 9000, 0.3)
        _ti, _to, hi = _c(batches * 3.5 + 2, 1.6, 12500, 0.0)
        return dict(n=n, chars=chars, tok_in=int(tin), tok_out=int(tout), batches=batches, cost_lo=lo, cost_hi=hi,
                    cost_mid=mid, cached=cached)
    base = (tin * pin + tout * pout) / 1e6
    lo = 0.8 * base
    hi = (tin * 1.25 * pin + tout * (1.8 if cfg.get("reasoning_effort") or cfg.get("provider") == "grok_cli" else 1.3) * pout) / 1e6
    return dict(n=n, chars=chars, tok_in=int(tin), tok_out=int(tout), batches=batches, cost_lo=lo, cost_hi=hi,
                cached=cached)


# ------------------------------------------------------------------------------------------------ canh bao
def row_warnings(e, vi):
    """-> list ma canh bao: 'code' (sai ma mau/placeholder/khoang trang - CHAN luu), 'len' (qua dai),
    'un' (chua dich / giong goc). Kem chi tiet."""
    if e.status == "locked":
        return [("lock", e.why or "mã/khoá")]
    if vi is None or vi == "":
        return [("un", "chưa có bản dịch")]
    out = []
    errs = (llm.validate_name(e.text, vi) if e.cls == "cjkname"
            else validate_keep(e.text, vi, e.cls if e.cls != "name" else "name", e.keep or ()))
    for x in errs:
        if "untranslated" in x or "unchanged" in x:
            out.append(("un", x))
        else:
            out.append(("code", x))
    if e.group == "script" or any("|j:" in s for s in e.sids):
        b = len(('"' + jassx.escape(vi) + '"').encode("utf-8"))
        if b > JASS_LIT_MAX:
            out.append(("code", "chuỗi script %d byte > giới hạn %d của game" % (b, JASS_LIT_MAX)))
    ls, lv = len(strip_codes(e.text)), len(strip_codes(vi))
    if ls >= 8 and lv > max(ls * 1.6, ls + 25):
        out.append(("len", "dài hơn gốc %d%%" % int((lv / max(1, ls) - 1) * 100)))
    if vi.strip() == e.text.strip() and has_letters(e.text) and not ("un" in [w for w, _ in out]):
        out.append(("un", "giống bản gốc"))
    return out


# ------------------------------------------------------------------------------------------------ project / review
class Project:
    """Trang thai dich theo tung map (tiep tuc duoc): profile/translate/<map>-<hash>/
    review.json (ban dich + duyet), cache.db (SQLite cua wc3tr), glossary.csv, run.log."""

    def __init__(self, map_path, root=None):
        ap = os.path.abspath(map_path)
        try:
            sz = os.path.getsize(ap)
        except OSError:
            sz = 0
        h = hashlib.sha1(("%s|%d" % (os.path.normcase(ap), sz)).encode("utf-8")).hexdigest()[:8]
        self.dir = os.path.join(root or profile_dir(), "translate", "%s-%s" % (_safe(os.path.splitext(os.path.basename(ap))[0]), h))
        os.makedirs(self.dir, exist_ok=True)
        self.map_path = ap
        self.state_path = os.path.join(self.dir, "review.json")
        self.state = dict(version=1, map=ap, rows={}, spent=0.0, runs=[])
        if os.path.isfile(self.state_path):
            try:
                st = json.load(open(self.state_path, encoding="utf-8"))
                if isinstance(st, dict) and isinstance(st.get("rows"), dict):
                    self.state.update(st)
            except Exception:  # noqa: BLE001
                pass
        self.gl = glossary.Glossary(os.path.join(self.dir, "glossary.csv"))
        self._cache = None
        self.lock = threading.Lock()

    @property
    def cache(self):
        if self._cache is None:
            self._cache = llm.Cache(os.path.join(self.dir, "cache.db"))
        return self._cache

    def close(self):
        if self._cache is not None:
            try:
                self._cache.db.close()
            except Exception:  # noqa: BLE001
                pass
            self._cache = None

    def rows(self):
        return self.state["rows"]

    def row(self, key):
        return self.state["rows"].get(key)

    def set_tr(self, key, src, vi, by="ai"):
        with self.lock:
            r = self.state["rows"].get(key)
            if r and r.get("by") == "user" and by == "ai" and r.get("src") == src:
                return False                   # khong ghi de chu nguoi dung da sua
            self.state["rows"][key] = dict(src=src, vi=vi, st=(r or {}).get("st", "p") if by == "user" else "p", by=by)
            return True

    def set_status(self, key, st):
        with self.lock:
            r = self.state["rows"].get(key)
            if r is None:
                r = self.state["rows"][key] = dict(src="", vi=None, st=st, by="")
            r["st"] = st

    def save(self):
        with self.lock:
            data = json.dumps(self.state, ensure_ascii=False)
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(tmp, self.state_path)

    def log_path(self):
        return os.path.join(self.dir, "run.log")


# ------------------------------------------------------------------------------------------------ chay dich
class Runner:
    """Chay dich (mock hoac AI that) cho list Entry. Thread-safe hooks: pause()/resume()/stop().
    Ten (nhom 'name') chay truoc, ket qua dua vao glossary de mo ta dung ten giong nhau."""

    def __init__(self, project, cfg, mock=False, log=None, on_result=None, on_progress=None, map_title="", fallback_cfg=None):
        self.p = project
        self.cfg = dict(cfg)
        self.fallback_cfg = dict(fallback_cfg) if fallback_cfg else None
        self.mock = mock
        self.log = log or (lambda s: None)
        self.on_result = on_result
        self.on_progress = on_progress
        self.map_title = map_title
        sim = (not mock) or self.cfg.get("mock_cost")      # v4.7: che do thu khong tinh tien
        self.usage = llm.Usage(self.cfg.get("price_in", 0) if sim else 0, self.cfg.get("price_out", 0) if sim else 0)
        # 1 client dung chung cho moi pha (ten / mo ta): da chuyen sang du phong thi giu nguyen cho ca lan chay
        self.client = None if mock else llm.FailoverClient(self.cfg, self.fallback_cfg, self.usage, lambda m: self.log(m))
        self.tl = None
        self.stop_reason = None
        self._stop = threading.Event()
        self._pause = threading.Event()
        self.failures = {}
        self.stopped_keys = set()
        self.results = {}

    def pause(self):
        self._pause.set()
        if self.tl:
            self.tl.pause_ev.set()

    def resume(self):
        self._pause.clear()
        if self.tl:
            self.tl.pause_ev.clear()

    def stop(self, reason="user"):
        self._stop.set()
        self.stop_reason = self.stop_reason or reason
        if self.tl:
            self.tl.stop(reason)

    @property
    def paused(self):
        return self._pause.is_set()

    def _translator(self, cap_left):
        cfg = dict(self.cfg)
        cfg["cost_cap"] = cap_left
        if self.client is not None:
            self.client.primary["cost_cap"] = cap_left
        tl = llm.Translator(cfg, self.p.cache, self.p.gl, self.log, self.usage, mock=self.mock,
                            fallback_cfg=self.fallback_cfg, client=self.client)
        tl.on_result = self._got
        tl.on_progress = self._prog
        if self._pause.is_set():
            tl.pause_ev.set()
        return tl

    def _got(self, items):
        for key, src, vi in items:
            self.results[key] = vi
            self.p.set_tr(key, src, vi, "ai")
        if self.on_result:
            self.on_result(items)

    def _prog(self, d):
        d = dict(d)
        d["phase"] = self._phase
        d["done_all"] = self._done_before + d.get("done", 0)
        d["total_all"] = self._total_all
        if self.on_progress:
            self.on_progress(d)

    def run(self, entries, force=False):
        """entries: list Entry (status todo). -> summary dict. Khong nem loi khi dung/vuot tran."""
        t0 = time.time()
        todo = [e for e in entries if e.status != "locked"]
        names = [e for e in todo if e.cls in ("name", "cjkname")]
        rest = [e for e in todo if e.cls not in ("name", "cjkname")]
        self._total_all = len(todo)
        self._done_before = 0
        cap = float(self.cfg.get("cost_cap") or 0)
        if not any(e.cls in ("name", "cjkname") for e in todo):
            # khong dich ten -> ten giu tieng Anh trong mo ta (glossary 'keep')
            pass
        cached = 0
        fatal = None
        for phase, lst in (("name", names), ("text", rest)):
            if not lst or self._stop.is_set():
                if lst:
                    self.stopped_keys.update(e.key for e in lst)
                continue
            self._phase = phase
            spent = self.usage.cost()
            if cap > 0 and spent >= cap:
                self.stop("cap")
                self.stopped_keys.update(e.key for e in lst)
                continue
            tl = self.tl = self._translator(cap)     # dung chung self.usage -> tran tinh tren tong
            if force:
                tl.force = {e.key for e in lst}
            jobs = [e.job() for e in lst]
            try:
                res = tl.run(jobs, map_title=self.map_title)
            except llm.ApiError as ex:
                fatal = str(ex)
                self.log("LỖI API: %s" % ex)
                self.stop("error")
                res = {}
            cached += getattr(tl, "cached", 0)
            for k, v in res.items():
                if k not in self.results:            # tu cache
                    self.results[k] = v
                    e = next((x for x in lst if x.key == k), None)
                    if e is not None:
                        self.p.set_tr(k, e.text, v, "ai")
            self.failures.update(tl.failures)
            self.stopped_keys.update(tl.stopped)
            if tl.stop_reason:
                self.stop_reason = self.stop_reason or tl.stop_reason
                self._stop.set()
            self._done_before += len(lst)
            if phase == "name" and res:
                # ten da dich -> glossary de mo ta dung dung ten do
                for e in lst:
                    v = res.get(e.key)
                    c = glossary.clean_name(e.text)
                    if v and c and len(c) >= 3 and c.lower() not in self.p.gl.rows:
                        self.p.gl.rows[c.lower()] = {"english": c, "vietnamese": glossary.clean_name(v) or v,
                                                     "note": "auto-name: " + e.hint}
                self.p.gl.save()
        # v4.15: chuoi script dich > 1023 byte -> xin AI ban ngan hon, khong duoc thi giu chuoi goc (khong con sua tay)
        self.fit = None
        try:
            self.fit = fit_jass_limit(todo, self.p, client=self.client, log=self.log, mock=self.mock)
        except Exception as ex:  # noqa: BLE001
            self.log("[1023] lỗi: %s" % ex)
        for k, f in self.failures.items():
            r = self.p.row(k)
            if r is None or not r.get("vi"):
                self.p.state["rows"][k] = dict(src=f.get("text", ""), vi=None, st="p", by="", err=f.get("error"))
        spent = self.usage.cost()
        self.p.state["spent"] = float(self.p.state.get("spent") or 0) + (0.0 if self.mock else spent)
        self.p.state.setdefault("runs", []).append(dict(
            ts=time.strftime("%Y-%m-%d %H:%M:%S"), provider=self.cfg.get("provider"), model=self.cfg.get("model"),
            fallback_used=bool(self.client and self.client.switched),
            fallback_model=(self.fallback_cfg or {}).get("model") if self.client and self.client.switched else None,
            mock=self.mock, n=len(todo), translated=len(self.results), failed=len(self.failures),
            stopped=len(self.stopped_keys), cost=round(spent, 6), stop_reason=self.stop_reason, seconds=round(time.time() - t0, 1),
            tokens_in=self.usage.d["prompt_tokens"], tokens_out=self.usage.d["completion_tokens"]))
        self.p.save()
        return dict(translated=len(self.results), failed=len(self.failures), stopped=len(self.stopped_keys),
                    cost=spent, usage=dict(self.usage.d), stop_reason=self.stop_reason, fatal=fatal, cached=cached,
                    seconds=time.time() - t0, switched=bool(self.client and self.client.switched),
                    switch_reason=self.client.switch_reason if self.client else None,
                    active_model=self.client.label() if self.client else None,
                    jass_limit={k: v for k, v in (self.fit or {}).items() if k != "keys"})


# ------------------------------------------------------------------------------------------------ v4.15: gioi han 1023 byte
def _jass_bytes(vi):
    return len(('"' + jassx.escape(vi) + '"').encode("utf-8"))


def _is_script_entry(e):
    return e.group == "script" or any("|j:" in s for s in (e.sids or ()))


def overlong_entries(ents, project):
    """-> [(Entry, vi, so_byte)] cac chuoi script da dich (chua bo) vuot JASS_LIT_MAX byte (game cat / map loi)."""
    out = []
    for e in (ents.values() if isinstance(ents, dict) else ents):
        if e.status == "locked" or not _is_script_entry(e):
            continue
        r = project.row(e.key) or {}
        vi = r.get("vi")
        if not vi or r.get("st") == "r" or r.get("src") not in (None, "", e.text):
            continue
        b = _jass_bytes(vi)
        if b > JASS_LIT_MAX:
            out.append((e, vi, b))
    return out


SHORTEN_SYS = ("You shorten Vietnamese translations of Warcraft III map strings so they fit a hard byte limit. "
               "Keep the meaning (abbreviate, drop filler words), keep EVERY color code (|cffXXXXXX, |r), line break (|n or "
               "real newlines), placeholder (%s, %d, $1...) and number exactly as in the given translation. "
               "Reply only with JSON: {\"<id>\": \"<shortened Vietnamese>\", ...}.")


def fit_jass_limit(ents, project, cfg=None, fallback_cfg=None, client=None, log=None, rounds=2, mock=False):
    """v4.15: truoc khi luu: chuoi script dich > 1023 byte -> hoi lai AI ban ngan hon (1 request / vong, toi da `rounds`
    vong, gioi han chat dan); van vuot / sai ma -> danh dau 'r' (bo) => giu chuoi GOC khi luu. -> dict thong ke."""
    L = log or (lambda m: None)
    items = overlong_entries(ents, project)
    st = dict(over=len(items), shortened=0, reverted=0, requests=0, cost=0.0, keys=[e.key for e, _, _ in items])
    if not items:
        return st
    usage = None
    if client is None and not mock and cfg:
        usage = llm.Usage(cfg.get("price_in", 0), cfg.get("price_out", 0))
        client = llm.FailoverClient(cfg, fallback_cfg, usage, L)
    L("[1023] %d chuỗi script dịch vượt %d byte → xin AI bản ngắn hơn" % (len(items), JASS_LIT_MAX))
    todo = list(items)
    factor = 0.92
    for _rnd in range(max(1, rounds)):
        if not todo or client is None:
            break
        req = {}
        for k, (e, vi, b) in enumerate(todo):
            lim = int((JASS_LIT_MAX - 2) * factor) - (len(jassx.escape(vi).encode("utf-8")) - len(vi.encode("utf-8")))
            req["s%d" % k] = dict(max_bytes=lim, approx_chars=int(lim / 1.45), source=e.text, translation=vi)
        msg = [dict(role="system", content=SHORTEN_SYS),
               dict(role="user", content="Shorten each translation to at most max_bytes UTF-8 bytes (about approx_chars "
                    "characters):\n" + json.dumps(req, ensure_ascii=False))]
        try:
            txt = client.chat(msg)
            st["requests"] += 1
        except Exception as ex:  # noqa: BLE001
            L("[1023] AI lỗi: %s" % ex)
            break
        got = llm.parse_json_obj(txt or "") or {}
        left = []
        for k, (e, vi, b) in enumerate(todo):
            new = got.get("s%d" % k)
            if isinstance(new, str) and new.strip() and _jass_bytes(new) <= JASS_LIT_MAX and \
                    not any(w == "code" for w, _ in row_warnings(e, new)):
                project.set_tr(e.key, e.text, new, "ai")
                st["shortened"] += 1
            else:
                left.append((e, vi, b))
        todo = left
        factor *= 0.85
    for e, _vi, _b in todo:
        project.set_status(e.key, "r")          # bo ban dich -> giu chuoi goc (an toan, khong vuot 1023)
        st["reverted"] += 1
    if usage is not None:
        st["cost"] = usage.cost()
    project.save()
    L("[1023] rút gọn %d, giữ nguyên gốc %d (%d request)" % (st["shortened"], st["reverted"], st["requests"]))
    return st


def seed_glossary(project, mt, names_translated):
    """glossary: neu KHONG dich ten -> ten giu nguyen (seed 'keep'); neu dich ten -> chi seed ten rieng/nguoi noi."""
    segs = mt.segs if not names_translated else [g for g in mt.segs if g.cls in ("proper", "speaker")]
    n = project.gl.merge_seeds(glossary.seed_terms(segs))
    project.gl.save()
    return n


def sample_entries(entries, n):
    todo = [e for e in entries if e.status != "locked"]
    if n <= 0 or not todo:
        return []
    step = max(1, len(todo) // n)
    return todo[::step][:n]


# ------------------------------------------------------------------------------------------------ ap dung + luu
def review_view(ents, project):
    """-> list dict cho bang duyet (moi Entry 1 dong)."""
    out = []
    for e in ents.values():
        r = project.row(e.key) or {}
        vi = r.get("vi")
        if r.get("src") not in (None, "", e.text):
            vi = None                                   # chuoi goc da doi -> can dich lai
        st = r.get("st", "p")
        out.append(dict(e=e, vi=vi, st=st, by=r.get("by", ""), err=r.get("err"), warn=row_warnings(e, vi)))
    return out


def build_translation(mt, ents, project, include_pending=True, log=None):
    """-> (tr {sid: text}, stats). Chi ap dung dong: co ban dich, khong bi bo (r), khong loi 'code', khong khoa."""
    L = log or (lambda s: None)
    tr = {}
    st = collections.Counter()
    for v in review_view(ents, project):
        e = v["e"]
        if e.status == "locked":
            st["locked"] += 1
            continue
        if not v["vi"]:
            st["untranslated"] += 1
            continue
        if v["st"] == "r":
            st["rejected"] += 1
            continue
        if v["st"] == "p" and not include_pending:
            st["pending_skipped"] += 1
            continue
        if any(w == "code" for w, _ in v["warn"]):
            st["blocked"] += 1
            continue
        for sid in e.sids:
            tr[sid] = v["vi"]
        st["applied"] += 1
    # ini: dau " ASCII lam hong cu phap "a","b"
    src = {g.sid: g.text for g in mt.segs}
    for sid in list(tr):                            # v4.12: bo dau cach AI chen sau |n
        if sid in src:
            tr[sid] = fix_break_spaces(src[sid], tr[sid])
            tr[sid] = restore_empty_spans(src[sid], tr[sid])   # v4.19: keep hidden '|cXXXXXXXX|r' id prefixes
    for sid in list(tr):
        if "|ini:" in sid and '"' in tr[sid] and '"' not in src.get(sid, '"'):
            q = iter(["“", "”"] * 1000)
            tr[sid] = re.sub('"', lambda m: next(q), tr[sid])
    for sid in getattr(mt.ut, "comma_sids", ()) or ():
        if sid in tr and "," in tr[sid]:
            tr[sid] = re.sub(r"\s*,\s*", " - ", tr[sid])
    toolong = [sid for sid in tr if sid.split("|")[2].startswith("j:")
               and len(('"' + jassx.escape(tr[sid]) + '"').encode("utf-8")) > JASS_LIT_MAX]
    for sid in toolong:
        del tr[sid]
    if toolong:
        L("%d chuỗi script giữ bản gốc (bản dịch > %d byte)" % (len(toolong), JASS_LIT_MAX))
    st["segments"] = len(tr)
    return tr, st


def vi_path(map_path, out_dir=None):
    root, ext = os.path.splitext(os.path.abspath(map_path))
    d = out_dir or os.path.dirname(root)
    return os.path.join(d, os.path.basename(root) + "_VI" + (ext or ".w3x"))


# ---- 2 che do xuat tach bach (v4.25)
EXPORT_APPROVED = "approved"     # "Chi xuat dong da duyet": chi dong da duyet (st == 'a'); dong chua duyet giu chu goc
EXPORT_DRAFT = "draft"           # "Xuat ban nhap": dong da duyet + dong da dich nhung chua duyet
EXPORT_MODES = (EXPORT_APPROVED, EXPORT_DRAFT)
EXPORT_LABELS = {EXPORT_APPROVED: "Chỉ xuất dòng đã duyệt", EXPORT_DRAFT: "Xuất bản nháp"}


def draft_path(map_path, out_dir=None):
    """File ban nhap, tach khoi ban da duyet: <map>_VI_nhap.w3x"""
    root, ext = os.path.splitext(os.path.abspath(map_path))
    d = out_dir or os.path.dirname(root)
    return os.path.join(d, os.path.basename(root) + "_VI_nhap" + (ext or ".w3x"))


def draft_path_for(out_path):
    """Duong dan nhap suy tu duong dan xuat nguoi dung chon: <ten>_nhap.<duoi> (khong bao gio trung file da duyet)."""
    root, ext = os.path.splitext(out_path)
    if root.endswith("_nhap"):
        return out_path
    return root + "_nhap" + ext


def export_vi(mt, ents, project, mode, out_path=None, versions=JASS_VERSIONS, log=None, progress=None):
    """Xuat map da dich theo che do. KHONG BAO GIO ghi de / sua map goc.
    mode=EXPORT_APPROVED: chi dong da duyet -> <map>_VI.w3x (mac dinh)
    mode=EXPORT_DRAFT   : da duyet + chua duyet (da dich) -> <map>_VI_nhap.w3x (mac dinh)
    -> dict nhu save_vi, them 'mode'."""
    if mode not in EXPORT_MODES:
        raise ValueError("che do xuat khong hop le: %r" % mode)
    if not out_path:
        out_path = vi_path(mt.path) if mode == EXPORT_APPROVED else draft_path(mt.path)
    r = save_vi(mt, ents, project, out_path, versions, log=log, progress=progress,
                include_pending=(mode == EXPORT_DRAFT))
    r["mode"] = mode
    return r


# ---- JASS
_DECL = re.compile(r"^\s*(?:constant\s+)?(?:native|function)\s+(\w+)", re.M)
_CALL = re.compile(r"\b(?:call\s+(\w+)|(\w+)\s*\()")
_KW = {"if", "elseif", "and", "or", "not", "return", "set", "local", "loop", "exitwhen", "function", "takes", "returns",
       "nothing", "integer", "real", "boolean", "string", "handle", "code", "then", "else", "endif"}
_DATA = os.path.join(os.path.dirname(os.path.abspath(extract.__file__)), "data")
_DECL_CACHE = {}


def _decls(version):
    if version not in _DECL_CACHE:
        suf = version.replace(".", "")
        s = set()
        for fn in ("common_%s.j" % suf, "blizzard_%s.j" % suf):
            p = os.path.join(_DATA, fn)
            if os.path.isfile(p):
                s.update(_DECL.findall(open(p, encoding="latin-1").read()))
        _DECL_CACHE[version] = s
    return _DECL_CACHE[version]


def _unknown_calls(text, version):
    code = jassx.LIT.sub('""', text)
    code = re.sub(r"//[^\n]*", "", code)
    own = set(_DECL.findall(code))
    known = _decls(version) | own
    bad = set()
    for a, b in _CALL.findall(code):
        n = a or b
        if n and len(n) > 1 and n not in known and n not in _KW and not n[0].isdigit():
            bad.add(n)
    return bad


def pjass_bin():
    env = os.environ.get("PJASS_BIN")
    if env and os.path.isfile(env):
        return env
    names = ("pjass.exe",) if os.name == "nt" else ("pjass",)
    for n in names:
        c = os.path.join(_DATA, n)
        if os.path.isfile(c) and (os.name == "nt" or os.access(c, os.X_OK)):
            return c
    return shutil.which("pjass")


def _pjass(jbytes, version):
    exe = pjass_bin()
    if not exe:
        return None
    suf = version.replace(".", "")
    cj, bj = os.path.join(_DATA, "common_%s.j" % suf), os.path.join(_DATA, "blizzard_%s.j" % suf)
    if not (os.path.isfile(cj) and os.path.isfile(bj)):
        return None
    fd, p = tempfile.mkstemp(suffix=".j")
    os.write(fd, jbytes)
    os.close(fd)
    try:
        kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
        r = subprocess.run([exe, cj, bj, p], capture_output=True, timeout=600, **kw)
    except Exception:  # noqa: BLE001
        return None
    finally:
        os.unlink(p)
    out = (r.stdout + r.stderr).decode("utf-8", "replace").strip().splitlines()
    errs = [l for l in out if re.search(r"error", l, re.I)]
    return dict(ok=r.returncode == 0, errors=len(errs), last=out[-1] if out else "")


def jass_checks(orig, new, versions=JASS_VERSIONS):
    """Kiem tra script da dich (bytes) so voi goc. -> list (ok, nhan, chi tiet). Dung kiem tra rieng cua tool
    (+ pjass neu co)."""
    res = []
    a = orig.decode("utf-8", "surrogateescape")
    b = new.decode("utf-8", "surrogateescape")
    strip = lambda s: jassx.LIT.sub('""', s)  # noqa: E731
    same_code = strip(a) == strip(b)
    res.append((same_code, "Mã JASS ngoài chuỗi không đổi", "giống hệt bản gốc" if same_code else "CODE NGOÀI CHUỖI BỊ ĐỔI"))
    la = jassx.LIT.findall(a)
    lb = jassx.LIT.findall(b)
    res.append((len(la) == len(lb), "Số chuỗi trong script", "%d → %d" % (len(la), len(lb))))
    big = [m for m in jassx.LIT.finditer(b) if len(m.group(0).encode("utf-8", "surrogateescape")) > JASS_LIT_MAX]
    big_a = [m for m in jassx.LIT.finditer(a) if len(m.group(0).encode("utf-8", "surrogateescape")) > JASS_LIT_MAX]
    res.append((len(big) <= len(big_a), "Độ dài chuỗi ≤ %d byte" % JASS_LIT_MAX,
                "không chuỗi nào vượt" if not big else "%d chuỗi vượt (gốc %d)" % (len(big), len(big_a))))
    try:
        new.decode("utf-8")
        okutf = True
    except UnicodeDecodeError:
        okutf = orig != orig  # noqa: PLR0124
        try:
            orig.decode("utf-8")
        except UnicodeDecodeError:
            okutf = True       # goc da khong phai UTF-8 thuan -> khong tinh
    res.append((okutf, "Mã hoá UTF-8 hợp lệ", "OK" if okutf else "có byte không hợp lệ"))
    wa = wc3_edit.jass_check(a)
    wb = wc3_edit.jass_check(b)
    res.append((len(wb) <= len(wa), "Cặp khối function/if/loop", "%d cảnh báo (gốc %d)" % (len(wb), len(wa))))
    pj = pjass_bin()
    for v in versions:
        ua = _unknown_calls(a, v)
        ub = _unknown_calls(b, v)
        ok = ub <= ua
        det = "không thêm lỗi" + (" · map gốc đã gọi %d hàm không có trong %s (vd %s)" % (len(ua), v, sorted(ua)[0]) if ua else "")
        lab = "JASS %s" % ("1.27 DZ" if v == "1.27" else v)
        if pj:
            ra, rb = _pjass(orig, v), _pjass(new, v)
            if ra and rb:
                okp = rb["ok"] or (rb["errors"] <= ra["errors"])
                ok = ok and okp
                det += " · pjass: %s (gốc %s)" % ("OK" if rb["ok"] else "%d lỗi" % rb["errors"],
                                                   "OK" if ra["ok"] else "%d lỗi" % ra["errors"])
        else:
            det += " · không có pjass trên máy này: dùng kiểm tra riêng của tool"
        res.append((ok, lab, det))
    return res


def verify_saved(mt, out_path, replace, tr, log=None):
    """Doc lai map da ghi: file da thay doc lai dung byte, file khac van con, chuoi dung nhu y dinh."""
    L = log or (lambda s: None)
    probs = []
    arc = mq.MPQArchive(out_path)
    try:
        for n, data in replace.items():
            try:
                got = arc.read_file(n)
            except Exception as e:  # noqa: BLE001
                probs.append("không đọc lại được %s: %s" % (n, e))
                continue
            if got != data:
                probs.append("%s đọc lại khác dữ liệu đã ghi" % n)
        missing = [n for n in mt.files if not arc.has_file(n)]
        missing += [n for n in mt.slk if not arc.has_file(n)]
        if missing:
            probs.append("thiếu file sau khi ghi: %s" % ", ".join(missing[:5]))
        files2 = {}
        for n in mt.files:
            try:
                files2[n] = arc.read_file(n)
            except Exception:  # noqa: BLE001
                pass
        for n in mt.files:
            if n not in replace and files2.get(n) != mt.files[n]:
                probs.append("file không dịch bị thay đổi: %s" % n)
        nblocks = len(arc.blocks)
    finally:
        arc.close()
    ut2 = extract.UnitText(os.path.basename(mt.path), files2, "prose", prefix="war3map")
    new = {g.sid: g for g in ut2.segs}
    nbad = 0
    for g in mt.segs:
        if g.loc[0] == "j":
            continue
        ng = new.get(g.sid)
        want = tr.get(g.sid, g.text)
        if ng is None:
            if g.loc[0] == "ini" and g.sid in tr:
                continue        # nhan UI ini chi duoc tach khi con chu Han
            nbad += 1
            continue
        if ng.text != want:
            nbad += 1
    if nbad:
        probs.append("%d chuỗi đọc lại khác bản dịch dự kiến" % nbad)
    for w in ut2.warnings:
        if w not in mt.ut.warnings:
            probs.append("cảnh báo mới: %s" % w)
    return probs, dict(blocks=nblocks, files=len(files2), segs=len(ut2.segs))


def precheck(mt, ents, project, versions=JASS_VERSIONS, include_pending=True):
    """Kiem tra truoc khi luu (khong ghi gi). -> (checks list (state, label, detail), tr, replace, stats)
    state: 'ok' | 'warn' | 'err'."""
    tr, st = build_translation(mt, ents, project, include_pending=include_pending)
    checks = []
    view = review_view(ents, project)
    # che do "chi xuat dong da duyet": dong chua duyet khong duoc ghi -> loi ma cua no cung khong chan viec luu
    nerr = sum(1 for v in view if v["st"] != "r" and v["vi"] and any(w == "code" for w, _ in v["warn"])
               and (include_pending or v["st"] != "p"))
    checks.append(("ok" if not nerr else "err", "Mã màu · placeholder · khoảng trắng",
                   "tất cả bản dịch giữ đúng mã" if not nerr else "%d dòng sai mã (sửa hoặc bỏ trong bước Duyệt)" % nerr))
    nlock = sum(1 for e in ents.values() if e.status == "locked")
    checks.append(("ok", "Chuỗi mã/khoá/lệnh chat không dịch", "%d chuỗi giữ nguyên" % nlock))
    replace = mt.ut.apply(tr) if tr else {}
    jn = mt.script_name
    if jn and jn in replace:
        for ok, lab, det in jass_checks(mt.files[jn], replace[jn], versions):
            checks.append(("ok" if ok else "err", lab, det))
    else:
        for v in versions:
            checks.append(("ok", "JASS %s" % ("1.27 DZ" if v == "1.27" else v), "script không đổi"))
    if not pjass_bin():
        checks.append(("warn", "pjass", "không có pjass%s – đã dùng kiểm tra JASS riêng của tool" %
                       (" cho Windows" if os.name == "nt" else "")))
    checks.append(("ok", "File sẽ ghi lại", ", ".join(sorted(replace)) if replace else "(không có thay đổi)"))
    return checks, tr, replace, st


def save_vi(mt, ents, project, out_path, versions=JASS_VERSIONS, log=None, progress=None, include_pending=True):
    """Ghi <map>_VI.w3x (KHONG BAO GIO ghi de map goc). Ghi ra file tam, kiem tra + doc lai, roi moi doi ten.
    -> dict(ok, out, checks, stats, problems)."""
    L = log or (lambda s: None)
    P = progress or (lambda s: None)
    if os.path.normcase(os.path.abspath(out_path)) == os.path.normcase(mt.path):
        raise mw.MPQWriteError("Không được ghi đè lên map gốc")
    P("Kiểm tra bản dịch…")
    checks, tr, replace, st = precheck(mt, ents, project, versions, include_pending=include_pending)
    if any(s == "err" for s, _, _ in checks):
        return dict(ok=False, out=None, checks=checks, stats=st, problems=[l + ": " + d for s, l, d in checks if s == "err"])
    if not replace:
        return dict(ok=False, out=None, checks=checks, stats=st, problems=["không có bản dịch nào để ghi"])
    tmp = out_path + ".partial"
    P("Ghi map (%d file thay đổi)…" % len(replace))
    known = list(mt.files) + list(mt.slk)
    rep = mw.rebuild_map(mt.path, tmp, replace, known_names=known, log=L)
    P("Đọc lại & so sánh…")
    probs, vs = verify_saved(mt, tmp, replace, tr, L)
    checks.append(("ok" if not any("thiếu file" in p or "không dịch bị" in p for p in probs) else "err", "Danh sách file",
                   "%d block · %d file văn bản · %d SLK giữ nguyên" % (vs["blocks"], vs["files"], len(mt.slk))))
    checks.append(("ok" if not probs else "err", "Đọc lại map đã lưu",
                   "%d chuỗi khớp" % st.get("segments", 0) if not probs else "; ".join(probs[:3])))
    if probs:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return dict(ok=False, out=None, checks=checks, stats=st, problems=probs, rebuild=rep)
    os.replace(tmp, out_path)
    L("[+] Đã lưu %s (%.1f MB)" % (out_path, os.path.getsize(out_path) / 1e6))
    return dict(ok=True, out=out_path, checks=checks, stats=st, problems=[], rebuild=rep, size=os.path.getsize(out_path))


def export_report_csv(ents, project, path):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["nhom", "loai", "vi_tri", "trang_thai", "goc", "ban_dich", "canh_bao"])
        for v in review_view(ents, project):
            e = v["e"]
            w.writerow([e.group, e.cls, e.where, "khoá" if e.status == "locked" else v["st"], e.text, v["vi"] or "",
                        "; ".join(d for _, d in v["warn"])])


def glossary_hits(ents, terms):
    """so chuoi (da dich) co chua 1 trong cac thuat ngu -> list key."""
    pats = [re.compile(r"(?<![a-z0-9])" + re.escape(t.lower()) + r"(?![a-z0-9])") for t in terms if t and t.strip()]
    out = []
    for e in ents.values():
        if e.status == "locked":
            continue
        low = e.text.lower()
        if any(p.search(low) for p in pats):
            out.append(e.key)
    return out
