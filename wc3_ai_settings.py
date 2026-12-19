# -*- coding: utf-8 -*-
"""WC3 RPG Map Analyzer v4.7 - Cai dat AI (backend, khong phu thuoc Qt).

* Nhieu tai khoan (ke ca nhieu tai khoan cung loai: 2 xAI, 2 DeepSeek...), moi tai khoan 1 key rieng ma hoa
  Windows DPAPI (thu muc %APPDATA%\\WC3RPGAnalyzer\\ai_keys) - chi hien 4 ky tu cuoi, KHONG BAO GIO ghi vao map / log /
  file cai dat.
* Gia theo tung model (USD / 1 trieu token vao / ra).
* Moi viec (Dich map, Quet ghep do): model chinh + model du phong + tran chi phi mac dinh rieng.
* File cai dat: %APPDATA%\\WC3RPGAnalyzer\\ai_settings.json - dung chung cho moi map. Ban moi bat dau TRANG
  (khong nhap cai dat / key cua ban 4.5)."""
import collections
import copy
import json
import os
import re
import threading
import time

import wc3_translate as T
from wc3tr import llm

SETTINGS_FILE = "ai_settings.json"
KEY_DIR = "ai_keys"
FORMAT = 1
GROK_ID = "grok_cli"
CODEX_ID = "codex_cli"
CLI_TYPES = ("grok_cli", "codex_cli")


def is_cli(kind):
    """v4.24: nha cung cap chay bang lenh (khong key, khong base URL)."""
    return kind in CLI_TYPES

TYPES = collections.OrderedDict([
    ("grok_cli", dict(label="Grok CLI", sub="lệnh grok · tài khoản Grok đã đăng nhập", needs_key=False, fixed_url=True)),
    ("codex_cli", dict(label="Codex CLI", sub="lệnh codex · tài khoản ChatGPT đã đăng nhập (gói thuê bao, không tính USD)", needs_key=False, fixed_url=True)),
    ("xai", dict(label="xAI API", sub="api.x.ai/v1 · trả theo token", needs_key=True, fixed_url=False)),
    ("deepseek", dict(label="DeepSeek (W&B)", sub="OpenAI-compatible · trả theo token", needs_key=True, fixed_url=False)),
    ("custom", dict(label="Tuỳ chỉnh (OpenAI-compatible)", sub="tự nhập base URL + model", needs_key=True, fixed_url=False)),
])

TASKS = collections.OrderedDict([
    ("translate", dict(label="Dịch map", sym="✦", sub="trang Dịch AI · tooltip, tên, chữ trong script, mô tả map", cap=2.0)),
    ("craft", dict(label="Quét ghép đồ", sym="⚒", sub="tab Ghép đồ · AI đọc trigger / tooltip và đối chiếu backend", cap=1.0)),
])

REASONING = ("", "low", "medium", "high")


def mask(key):
    """'••••a1b2' - chi 4 ky tu cuoi (key ngan < 8 ky tu: khong hien ky tu nao)."""
    key = (key or "").strip()
    if not key:
        return ""
    return "••••" + (key[-4:] if len(key) >= 8 else "")


def _new_id(kind, existing):
    base = "acc_%s_" % kind
    n = 1
    while "%s%d" % (base, n) in existing:
        n += 1
    return "%s%d" % (base, n)


CODEX_MODELS = ("gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra", "gpt-6-luna")      # co trong "codex debug models" (codex-cli 0.177.4)


def default_models(kind):
    P = T.PROVIDERS.get(kind, {})
    m = P.get("model") or ""
    if kind == "codex_cli":
        return [dict(name=n, price_in=0.0, price_out=0.0, show=True) for n in CODEX_MODELS]
    return [dict(name=m, price_in=float(P.get("price_in") or 0), price_out=float(P.get("price_out") or 0), show=True)] if m else []


def new_account(kind, name=None, existing=()):
    P = T.PROVIDERS[kind]
    return dict(id=GROK_ID if kind == "grok_cli" else CODEX_ID if kind == "codex_cli" else _new_id(kind, set(existing)), type=kind,
                name=name or TYPES[kind]["label"], base_url=P.get("base_url", "") if not is_cli(kind) else "",
                models=default_models(kind))


def default_settings():
    g = new_account("grok_cli")
    m = g["models"][0]["name"]
    tasks = {}
    for t, d in TASKS.items():
        tasks[t] = dict(primary=dict(account=GROK_ID, model=m), fallback=dict(account="", model=""), cap=d["cap"],
                        concurrency=int(T.PROVIDERS["grok_cli"]["concurrency"]),
                        reasoning="low")
    return dict(version=FORMAT, accounts=[g], tasks=tasks, ask_over_cap=True, retries_before_fallback=2,
                retry_after_max=30.0)


def profile_dir():
    return T.profile_dir()


# ================================================================================================ key (DPAPI)
class AccountKeys:
    """Key theo tung TAI KHOAN (id). Windows: DPAPI. Noi khac: file thuong chmod 600 (co canh bao trong UI).
    Khong co bien moi truong du phong, khong doc key cua ban 4.5 (bat dau trang)."""

    def __init__(self, root=None):
        self.ks = T.KeyStore(root or profile_dir())
        self.ks.dir = os.path.join(root or profile_dir(), KEY_DIR)
        self.dir = self.ks.dir

    @property
    def backend(self):
        return self.ks.backend

    def set(self, acc_id, key):
        self.ks.set(acc_id, (key or "").strip())

    def delete(self, acc_id):
        self.ks.delete(acc_id)

    def get(self, acc_id):
        k, _ = self.ks._load(acc_id)
        return k or ""

    def has(self, acc_id):
        return bool(self.get(acc_id))

    def masked(self, acc_id):
        return mask(self.get(acc_id))

    def status(self, acc):
        """-> (code, text) KHONG bao gio tra ve key day du. code: nokey | saved | none | bad"""
        if acc.get("type") == "grok_cli":
            ok, info = T.grok_status()
            return ("nokey", "đã thấy lệnh grok") if ok else ("bad", "chưa thấy lệnh grok trên PATH")
        if acc.get("type") == "codex_cli":
            ok, info = T.codex_status()
            return ("nokey", "đã thấy lệnh codex") if ok else ("bad", "chưa thấy lệnh codex trên PATH")
        k, how = self.ks._load(acc["id"])
        if k:
            return "saved", "key %s" % mask(k)
        if how == "dpapi-unavailable":
            return "bad", "key DPAPI không giải mã được"
        return "none", "chưa có key"


# ================================================================================================ cai dat
class AiSettings:
    def __init__(self, data=None, path=None):
        self.path = path or os.path.join(profile_dir(), SETTINGS_FILE)
        self.d = self._norm(copy.deepcopy(data) if data else default_settings())

    # ---------- file
    @classmethod
    def load(cls, path=None):
        path = path or os.path.join(profile_dir(), SETTINGS_FILE)
        d = None
        try:
            if os.path.isfile(path):
                d = json.load(open(path, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            d = None
        return cls(d, path)

    def save(self, path=None):
        path = path or self.path
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        d = _strip_keys(self.d)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(path + ".tmp", path)
        self.path = path
        return path

    def copy(self):
        return AiSettings(self.d, self.path)

    @staticmethod
    def _norm(d):
        base = default_settings()
        if not isinstance(d, dict):
            d = base
        d.setdefault("version", FORMAT)
        accs = [a for a in (d.get("accounts") or []) if isinstance(a, dict) and a.get("type") in TYPES and a.get("id")]
        if not any(a["id"] == GROK_ID for a in accs):          # Grok CLI luon co, khong xoa duoc
            accs.insert(0, base["accounts"][0])
        seen = set()
        out = []
        for a in accs:
            if a["id"] in seen:
                continue
            seen.add(a["id"])
            a.setdefault("name", TYPES[a["type"]]["label"])
            a.setdefault("base_url", T.PROVIDERS[a["type"]].get("base_url", ""))
            ms = []
            for m in a.get("models") or []:
                if isinstance(m, dict) and (m.get("name") or "").strip():
                    ms.append(dict(name=m["name"].strip(), price_in=float(m.get("price_in") or 0),
                                   price_out=float(m.get("price_out") or 0), show=bool(m.get("show", True))))
            a["models"] = ms
            for k in list(a):
                if "key" in k.lower():
                    a.pop(k)
            out.append(a)
        d["accounts"] = out
        tasks = d.get("tasks") if isinstance(d.get("tasks"), dict) else {}
        for t, td in base["tasks"].items():
            x = tasks.get(t) if isinstance(tasks.get(t), dict) else {}
            for k, v in td.items():
                x.setdefault(k, copy.deepcopy(v))
            for slot in ("primary", "fallback"):
                if not isinstance(x.get(slot), dict):
                    x[slot] = dict(account="", model="")
                x[slot].setdefault("account", "")
                x[slot].setdefault("model", "")
            tasks[t] = x
        d["tasks"] = tasks
        d.setdefault("ask_over_cap", True)
        d.setdefault("retries_before_fallback", 2)
        d.setdefault("retry_after_max", 30.0)
        return d

    # ---------- tai khoan
    @property
    def accounts(self):
        return self.d["accounts"]

    def account(self, acc_id):
        return next((a for a in self.accounts if a["id"] == acc_id), None)

    def add_account(self, kind, name=None):
        a = new_account(kind, name, [x["id"] for x in self.accounts])
        if kind == "grok_cli":
            raise ValueError("Grok CLI đã có sẵn")
        if kind == "codex_cli" and self.account(CODEX_ID):
            raise ValueError("Codex CLI đã được thêm")
        same = [x for x in self.accounts if x["type"] == kind]
        if same and not name:
            a["name"] = "%s %d" % (TYPES[kind]["label"], len(same) + 1)
        self.accounts.append(a)
        return a

    def remove_account(self, acc_id, keys=None):
        if acc_id == GROK_ID:
            raise ValueError("Không xoá được Grok CLI (có sẵn)")
        self.d["accounts"] = [a for a in self.accounts if a["id"] != acc_id]
        for t in self.d["tasks"].values():
            for slot in ("primary", "fallback"):
                if t[slot].get("account") == acc_id:
                    t[slot] = dict(account=GROK_ID if slot == "primary" else "", model=self._first_model(GROK_ID) if slot == "primary" else "")
        if keys is not None:
            keys.delete(acc_id)

    def _first_model(self, acc_id):
        a = self.account(acc_id)
        ms = [m for m in (a or {}).get("models", []) if m.get("show", True)] or (a or {}).get("models", [])
        return ms[0]["name"] if ms else ""

    def models(self, acc_id, shown_only=False):
        a = self.account(acc_id) or {}
        return [m for m in a.get("models", []) if m.get("show", True) or not shown_only]

    def model(self, acc_id, name):
        return next((m for m in self.models(acc_id) if m["name"] == name), None)

    def set_model(self, acc_id, name, price_in=None, price_out=None, show=None):
        a = self.account(acc_id)
        name = (name or "").strip()
        if a is None or not name:
            return None
        m = self.model(acc_id, name)
        if m is None:
            m = dict(name=name, price_in=0.0, price_out=0.0, show=True)
            d = next((x for x in default_models(a["type"]) if x["name"] == name), None)
            if d:
                m.update(price_in=d["price_in"], price_out=d["price_out"])
            a["models"].append(m)
        if price_in is not None:
            m["price_in"] = float(price_in)
        if price_out is not None:
            m["price_out"] = float(price_out)
        if show is not None:
            m["show"] = bool(show)
        return m

    def remove_model(self, acc_id, name):
        a = self.account(acc_id)
        if a:
            a["models"] = [m for m in a["models"] if m["name"] != name]

    def merge_models(self, acc_id, names):
        """them model lay tu may chu (GET /models) - gia 0 (nguoi dung tu nhap), an khoi o chon (show=False)."""
        n = 0
        for nm in names:
            if self.model(acc_id, nm) is None:
                m = self.set_model(acc_id, nm)
                m["show"] = False if m["price_in"] == 0 and m["price_out"] == 0 else True
                n += 1
        return n

    def uses(self, acc_id, model=None):
        """-> list (task, slot) dang dung tai khoan (va model)"""
        out = []
        for t, td in self.d["tasks"].items():
            for slot in ("primary", "fallback"):
                s = td[slot]
                if s.get("account") == acc_id and (model is None or s.get("model") == model):
                    out.append((t, slot))
        return out

    # ---------- viec
    def task(self, t):
        return self.d["tasks"][t]

    def set_slot(self, t, slot, acc_id, model):
        self.d["tasks"][t][slot] = dict(account=acc_id or "", model=(model or "") if acc_id else "")

    def cap(self, t):
        return float(self.task(t).get("cap") or 0)

    def set_cap(self, t, v):
        self.task(t)["cap"] = float(v or 0)

    # ---------- cfg cho llm
    def slot_cfg(self, t, slot="primary", keys=None, mock=False, with_fallback=False):
        """cfg dict giong wc3_translate.provider_cfg (+ label/account). None neu o trong."""
        s = self.task(t)[slot]
        a = self.account(s.get("account"))
        if a is None or not s.get("model"):
            return None
        kind = a["type"]
        P = T.PROVIDERS[kind]
        m = self.model(a["id"], s["model"]) or {}
        td = self.task(t)
        cfg = dict(provider=kind, account=a["id"], label=a["name"], model=s["model"],
                   base_url=(a.get("base_url") or P.get("base_url", "")) if not is_cli(kind) else "",
                   temperature=0.3, max_tokens=P.get("max_tokens", 8192), batch_size=P["batch_size"],
                   batch_chars=P["batch_chars"], concurrency=P["concurrency"], max_retries=P["max_retries"],
                   batch_out_bytes=P.get("batch_out_bytes", 0), batch_size_long=P.get("batch_size_long", 0),
                   batch_out_bytes_long=P.get("batch_out_bytes_long", 0), split_prompt_chars=P.get("split_prompt_chars", 0),
                   timeout=P["timeout"], json_mode=True, reasoning_effort=P.get("reasoning_effort", ""),
                   grok_bin=P.get("grok_bin", "grok"), codex_bin=P.get("codex_bin", "codex"), extra_instructions="", extra_body={},
                   price_in=float(m.get("price_in") or 0), price_out=float(m.get("price_out") or 0),
                   cost_cap=float(td.get("cap") or 0), retry_after_max=float(self.d.get("retry_after_max") or 30))
        if t == "translate" and td.get("concurrency"):
            cfg["concurrency"] = max(1, min(int(td["concurrency"]), 16))
        if kind == "codex_cli":
            for k in ("cli_batch_timeout", "cli_wall_timeout", "cli_timeout_retries", "codex_disable"):
                if k in P:
                    cfg[k] = P[k]
        if t == "craft" and kind in ("xai", "grok_cli", "codex_cli"):
            cfg["reasoning_effort"] = td.get("reasoning") or ""
        if with_fallback:          # model chinh co du phong -> it lan thu hon truoc khi chuyen
            cfg["max_retries"] = max(0, min(cfg["max_retries"], int(self.d.get("retries_before_fallback") or 2)))
        if keys is not None and not is_cli(kind) and not mock:
            cfg["api_key"] = keys.get(a["id"])
        return cfg

    def chain(self, t, keys=None, mock=False):
        """-> (primary_cfg, fallback_cfg|None). Lo (batch) lay nho hon cua 2 model de du phong nhan duoc nguyen lo."""
        fb = self.slot_cfg(t, "fallback", keys, mock)
        pr = self.slot_cfg(t, "primary", keys, mock, with_fallback=fb is not None)
        if pr is None:
            pr, fb = fb, None
        if pr is not None and fb is not None:
            if (fb["account"], fb["model"]) == (pr["account"], pr["model"]):
                fb = None
            else:
                for k in ("batch_size", "batch_chars", "batch_out_bytes", "batch_size_long", "batch_out_bytes_long"):
                    if not (pr.get(k) and fb.get(k)):
                        pr[k] = fb[k] = pr.get(k) or fb.get(k) or 0; continue
                    v = min(pr[k], fb[k])
                    pr[k] = fb[k] = v
                fb["cost_cap"] = pr["cost_cap"]
        return pr, fb

    def problems(self, t, keys, mock=False):
        """-> list (level, text): level 'err' (khong chay duoc) | 'warn'"""
        out = []
        if mock:
            return out
        for slot in ("primary", "fallback"):
            s = self.task(t)[slot]
            if not s.get("account"):
                if slot == "primary":
                    out.append(("err", "Chưa chọn model chính"))
                continue
            a = self.account(s["account"])
            nm = "model chính" if slot == "primary" else "model dự phòng"
            if a is None:
                out.append(("err", "%s: tài khoản không còn" % nm))
                continue
            if not s.get("model"):
                out.append(("err", "%s: chưa chọn model" % nm))
            if a["type"] == "grok_cli":
                if not T.grok_status()[0]:
                    out.append(("err" if slot == "primary" else "warn", "%s: chưa thấy lệnh grok trên PATH" % nm))
            elif a["type"] == "codex_cli":
                if not T.codex_status()[0]:
                    out.append(("err" if slot == "primary" else "warn", "%s: chưa thấy lệnh codex trên PATH" % nm))
            else:
                if keys is not None and not keys.has(a["id"]):
                    out.append(("err" if slot == "primary" else "warn", "%s: %s chưa có API key" % (nm, a["name"])))
                if not (a.get("base_url") or "").strip():
                    out.append(("err" if slot == "primary" else "warn", "%s: %s chưa có Base URL" % (nm, a["name"])))
            m = self.model(a["id"], s.get("model")) or {}
            if not (m.get("price_in") or m.get("price_out")) and not is_cli(a["type"]):
                out.append(("warn", "%s: giá = 0 → trần chi phí không tính được" % nm))
        return out

    def describe(self, t, keys=None):
        """-> dict cho dong model gon tren trang: primary/fallback {label, model, key_mask, price}"""
        res = {}
        for slot in ("primary", "fallback"):
            s = self.task(t)[slot]
            a = self.account(s.get("account"))
            if a is None or not s.get("model"):
                res[slot] = None
                continue
            m = self.model(a["id"], s["model"]) or {}
            st = keys.status(a) if keys is not None else ("", "")
            res[slot] = dict(label=a["name"], type=a["type"], model=s["model"], key=st[1], key_code=st[0],
                             price_in=float(m.get("price_in") or 0), price_out=float(m.get("price_out") or 0))
        return res


def _strip_keys(d):
    """ban sao khong co truong nao ten chua 'key' (phong ngua ghi key vao file cai dat)."""
    if isinstance(d, dict):
        return {k: _strip_keys(v) for k, v in d.items() if "key" not in str(k).lower()}
    if isinstance(d, list):
        return [_strip_keys(x) for x in d]
    return d


# ================================================================================================ mang (khong ton tien)
def grok_cli_models(timeout=20):
    """v4.8: `grok models` (khong ton tien) -> [ten model]; loi -> []"""
    import subprocess
    exe = llm.grok_exe()
    if not exe:
        return []
    try:
        r = subprocess.run([exe, "models"], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL,
                           encoding="utf-8", errors="replace", **llm._no_window())
    except Exception:  # noqa: BLE001
        return []
    out = []
    for l in (r.stdout or "").splitlines():
        m = re.match(r"^\s*[-*]\s+([\w.\-]+)", l)
        if m and m.group(1) not in out:
            out.append(m.group(1))
    return out


def codex_cli_models(timeout=30):
    """v4.24: "codex debug models" (khong ton tien, khong goi model) -> [slug hien thi trong danh sach]; loi -> []"""
    import subprocess
    exe = llm.codex_exe()
    if not exe:
        return []
    try:
        r = subprocess.run([exe, "debug", "models"], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL,
                           encoding="utf-8", errors="replace", **llm._no_window())
        d = json.loads(r.stdout or "{}")
        ms = d.get("models", d) if isinstance(d, dict) else d
        return [m["slug"] for m in ms if isinstance(m, dict) and m.get("slug") and m.get("visibility", "list") == "list"]
    except Exception:  # noqa: BLE001
        return []


def fetch_models(acc, key, timeout=20):
    """GET {base_url}/models -> (ok, [ten model] | thong bao loi). Khong ton tien. Grok CLI: model mac dinh."""
    if acc.get("type") == "codex_cli":
        return True, codex_cli_models(timeout) or [m["name"] for m in default_models("codex_cli")]
    if acc.get("type") == "grok_cli":
        return True, grok_cli_models(timeout) or [m["name"] for m in default_models("grok_cli")]
    if not key:
        return False, "chưa có API key"
    url = (acc.get("base_url") or "").rstrip("/") + "/models"
    try:
        code, txt, _ = llm.http_json(url, None, {"Authorization": "Bearer " + key}, timeout)
    except Exception as e:  # noqa: BLE001
        return False, "lỗi mạng: %s" % str(e).replace(key, "***")[:150]
    if code != 200:
        return False, "HTTP %d: %s" % (code, txt.replace(key, "***")[:150])
    try:
        j = json.loads(txt)
        data = j.get("data") if isinstance(j, dict) else j
        names = sorted({(x.get("id") if isinstance(x, dict) else str(x)) for x in (data or []) if x})
        return True, [n for n in names if n]
    except Exception:  # noqa: BLE001
        return False, "máy chủ trả về không đúng định dạng"


def test_account(acc, key, model=None, timeout=20):
    """kiem tra ket noi KHONG ton tien (GET /models hoac grok --version)."""
    cfg = dict(provider=acc["type"], base_url=acc.get("base_url", ""), api_key=key or "", grok_bin="grok", codex_bin="codex",
               model=model or "")
    return llm.test_connection(cfg, timeout)


def fmt_usd(x):
    return ("%.2f" % x if x >= 0.1 or x == 0 else "%.3f" % x).replace(".", ",")


def line_text(desc, task):
    """chuoi thuong (khong HTML) cho dong model gon / log."""
    p = desc.get("primary")
    if not p:
        return "%s: chưa chọn model" % TASKS[task]["label"]
    s = "%s · %s" % (p["label"], p["model"])
    f = desc.get("fallback")
    if f:
        s += "  (dự phòng: %s · %s)" % (f["label"], f["model"])
    return s
