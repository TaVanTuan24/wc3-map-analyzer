"""v4.24: OpenAI Codex CLI provider ("codex_cli"): command building, JSONL parsing, usage, error classification,
timeout watchdog / retries, test_connection, settings wiring and the Translator batch path. No network: a fake "codex" script
or a patched subprocess.run stands in for the real binary. grok_cli behaviour is covered by the other tests."""
import unittest, sys, os, json, tempfile, stat, time
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wc3tr import llm
import wc3_translate as T
import wc3_ai_settings as A

CFG = T.provider_cfg(dict(T.load_settings(), provider="codex_cli"), None, mock=True)
MSGS = [{"role": "system", "content": "SYS-PROMPT"}, {"role": "user", "content": "USER-PAYLOAD 火焰"}]
EV_OK = ('{"type":"thread.started","thread_id":"t"}\n{"type":"turn.started"}\n'
         '{"type":"item.completed","item":{"id":"i0","type":"agent_message","text":"{\\"1\\":\\"Kiếm\\"}"}}\n'
         '{"type":"turn.completed","usage":{"input_tokens":1200,"cached_input_tokens":900,"cache_write_input_tokens":0,"output_tokens":30,"reasoning_output_tokens":5}}\n')


def fake_codex(body):
    d = tempfile.mkdtemp(prefix="fakecodex-")
    p = os.path.join(d, "codex")
    with open(p, "w") as f:
        f.write("#!/bin/sh\n" + body + "\n")
    os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
    return d, p


OUT_ARG = 'OUT=""; PREV=""; for a in "$@"; do [ "$PREV" = "-o" ] && OUT="$a"; PREV="$a"; done\n'


def run_result(rc=0, out="", err=""):
    import types
    return types.SimpleNamespace(returncode=rc, stdout=out, stderr=err)


class CommandBuilding(unittest.TestCase):
    def test_flags(self):
        cmd = llm.codex_cmd("/bin/codex", dict(model="gpt-6.2-sol", reasoning_effort="low"), "/tmp/w", "/tmp/w/last.txt")
        self.assertEqual(cmd[:2], ["/bin/codex", "exec"])
        for f in ("--skip-git-repo-check", "--ephemeral", "--json", "--ignore-rules"):
            self.assertIn(f, cmd)
        self.assertEqual(cmd[cmd.index("-s") + 1], "read-only")
        self.assertEqual(cmd[cmd.index("-m") + 1], "gpt-6.2-sol")
        self.assertEqual(cmd[cmd.index("-C") + 1], "/tmp/w")
        self.assertEqual(cmd[cmd.index("-o") + 1], "/tmp/w/last.txt")
        self.assertIn("model_reasoning_effort=low", cmd)
        self.assertIn("approval_policy=never", cmd)
        self.assertEqual(cmd[-1], "-")                                    # prompt from stdin
        self.assertIn("shell_tool", cmd)                                    # tool features disabled (smaller prompt)
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", cmd)

    def test_optional_flags(self):
        cmd = llm.codex_cmd("codex", dict(model="", reasoning_effort="", codex_disable=[]), "/w", "/o")
        self.assertNotIn("-m", cmd); self.assertNotIn("--disable", cmd)
        self.assertFalse(any(str(x).startswith("model_reasoning_effort") for x in cmd))
        cmd = llm.codex_cmd("codex", dict(model="m", codex_ignore_user_config=True), "/w", "/o")
        self.assertIn("--ignore-user-config", cmd)

    def test_exe_lookup_uses_codex_bin(self):
        with mock.patch.object(llm.shutil, "which", lambda b: "/x/" + b):
            self.assertEqual(llm.codex_exe({"codex_bin": "mycodex"}), "/x/mycodex")
            self.assertEqual(llm.codex_exe({}), "/x/codex")


class EventParsing(unittest.TestCase):
    def test_ok(self):
        e = llm.parse_codex_events(EV_OK)
        self.assertEqual(e["msg"], '{"1":"Kiếm"}'); self.assertFalse(e["failed"])
        self.assertEqual(e["usage"]["input_tokens"], 1200); self.assertEqual(e["usage"]["cached_input_tokens"], 900)

    def test_failed_and_garbage(self):
        e = llm.parse_codex_events('warn line\n{"type":"error","message":"boom"}\n{"type":"turn.failed","error":{"message":"bad model"}}\nnot json {\n')
        self.assertTrue(e["failed"]); self.assertEqual(e["error"], "bad model"); self.assertEqual(e["msg"], "")
        self.assertEqual(llm.parse_codex_events("")["usage"], {})

    def test_json_reply_parses(self):
        self.assertEqual(llm.parse_json_obj(llm.parse_codex_events(EV_OK)["msg"]), {"1": "Kiếm"})


class ChatViaPatchedRun(unittest.TestCase):
    def client(self, **kw):
        logs = []
        return llm.Client(dict(CFG, max_retries=kw.pop("max_retries", 2), **kw), llm.Usage(0, 0), logs.append), logs

    def test_success_usage_free_and_prompt_on_stdin(self):
        seen = {}
        def fake_run(cmd, **k):
            seen["cmd"] = cmd; seen["input"] = k.get("input"); seen["env"] = k.get("env"); seen["cwd"] = k.get("cwd")
            with open(cmd[cmd.index("-o") + 1], "w", encoding="utf-8") as f: f.write('{"1":"Kiếm"}')
            return run_result(0, EV_OK)
        c, _ = self.client()
        c.usage.set_prices(2.0, 6.0)                       # even with a (grok) price set, codex tokens must not add USD
        with mock.patch.object(llm, "codex_exe", lambda cfg=None: "/bin/codex"), mock.patch("subprocess.run", fake_run), \
             mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-secret", "XAI_API_KEY": "x"}):
            out = c.chat(MSGS)
        self.assertEqual(llm.parse_json_obj(out), {"1": "Kiếm"})
        self.assertIn("SYS-PROMPT", seen["input"]); self.assertIn("USER-PAYLOAD 火焰", seen["input"])
        self.assertNotIn("sk-secret", " ".join(seen["cmd"]))
        self.assertNotIn("OPENAI_API_KEY", seen["env"]); self.assertNotIn("XAI_API_KEY", seen["env"])
        self.assertEqual(seen["cwd"], seen["cmd"][seen["cmd"].index("-C") + 1])
        d = c.usage.d
        self.assertEqual((d["requests"], d["prompt_tokens"], d["completion_tokens"], d["cached_tokens"], d["reasoning_tokens"]), (1, 1200, 30, 900, 5))
        self.assertEqual(c.usage.cost(), 0.0)
        self.assertFalse(os.path.exists(seen["cwd"]))       # temp dir removed

    def test_falls_back_to_event_message_without_output_file(self):
        c, _ = self.client()
        with mock.patch.object(llm, "codex_exe", lambda cfg=None: "/bin/codex"), mock.patch("subprocess.run", lambda cmd, **k: run_result(0, EV_OK)):
            self.assertEqual(llm.parse_json_obj(c.chat(MSGS)), {"1": "Kiếm"})

    def _err(self, text, **kw):
        c, logs = self.client(**kw)
        ev = '{"type":"turn.failed","error":{"message":%s}}\n' % json.dumps(text)
        with mock.patch.object(llm, "codex_exe", lambda cfg=None: "/bin/codex"), mock.patch("subprocess.run", lambda cmd, **k: run_result(1, ev)), \
             mock.patch.object(llm.time, "sleep", lambda s: None):
            with self.assertRaises(llm.ApiError) as cm:
                c.chat(MSGS)
        return cm.exception, c

    def test_auth_fatal(self):
        e, _ = self._err("Not logged in. Please log in again with codex login")
        self.assertTrue(e.fatal); self.assertEqual(e.kind, "auth")

    def test_plan_quota_fatal(self):
        e, _ = self._err("You've hit your usage limit. Upgrade to Pro or try again at 5:00 PM.")
        self.assertTrue(e.fatal); self.assertEqual(e.kind, "quota")

    def test_unknown_model_fatal(self):
        e, _ = self._err("The 'no-such' model is not supported when using Codex with a ChatGPT account.")
        self.assertTrue(e.fatal); self.assertEqual(e.kind, "bad")

    def test_rate_limit_retried_then_succeeds(self):
        c, logs = self.client(max_retries=3)
        n = [0]; slept = []
        def fake_run(cmd, **k):
            n[0] += 1
            if n[0] < 3: return run_result(1, '{"type":"turn.failed","error":{"message":"429 Too Many Requests, try again in 2 seconds"}}\n')
            return run_result(0, EV_OK)
        with mock.patch.object(llm, "codex_exe", lambda cfg=None: "/bin/codex"), mock.patch("subprocess.run", fake_run), \
             mock.patch.object(llm.time, "sleep", slept.append):
            out = c.chat(MSGS)
        self.assertEqual(n[0], 3); self.assertEqual(llm.parse_json_obj(out), {"1": "Kiếm"})
        self.assertTrue(all(s >= 3 for s in slept))           # honoured "try again in 2 seconds" (+1)
        self.assertEqual(c.usage.d["errors"], 2)

    def test_rate_limit_exhausted_is_kind_rate_not_fatal(self):
        e, c = self._err("rate limit reached, slow down", max_retries=1)
        self.assertFalse(e.fatal); self.assertEqual(e.kind, "rate")

    def test_empty_reply_retries(self):
        c, _ = self.client(max_retries=1)
        with mock.patch.object(llm, "codex_exe", lambda cfg=None: "/bin/codex"), mock.patch("subprocess.run", lambda cmd, **k: run_result(0, "")), \
             mock.patch.object(llm.time, "sleep", lambda s: None):
            with self.assertRaises(llm.ApiError) as cm:
                c.chat(MSGS)
        self.assertEqual(cm.exception.kind, "server")

    def test_missing_binary_is_fatal_auth(self):
        c, _ = self.client()
        with mock.patch.object(llm, "codex_exe", lambda cfg=None: None):
            with self.assertRaises(llm.ApiError) as cm:
                c.chat(MSGS)
        self.assertTrue(cm.exception.fatal)


class TimeoutPath(unittest.TestCase):
    def test_timeouts_use_cli_limits_and_give_up_after_retries(self):
        seen = []
        def fake_run(cmd, run_limit, wall_limit, env=None, cwd=None, poll=None, stdin_path=None):
            seen.append((run_limit, wall_limit, stdin_path)); raise llm.CliTimeout("run time", 0, 0)
        logs = []
        c = llm.Client(dict(CFG, max_retries=3, timeout=1800, cli_batch_timeout=None, cli_wall_timeout=None), llm.Usage(), logs.append)
        with mock.patch.object(llm, "codex_exe", lambda cfg=None: "/bin/true"), mock.patch.object(llm, "_run_cli", fake_run):
            with self.assertRaises(llm.ApiError) as cm:
                c.chat(MSGS)
        self.assertEqual(cm.exception.kind, "timeout"); self.assertFalse(cm.exception.fatal)
        self.assertEqual(len(seen), llm.CLI_TIMEOUT_RETRIES + 1)
        self.assertEqual(seen[0][:2], (llm.CLI_BATCH_TIMEOUT, llm.CLI_WALL_TIMEOUT))
        self.assertTrue(seen[0][2].endswith("prompt.txt"))
        self.assertEqual(sum("TIMEOUT" in m for m in logs), 3)

    def test_provider_defaults_cap_timeouts(self):
        seen = []
        def fake_run(cmd, run_limit, wall_limit, **k):
            seen.append((run_limit, wall_limit)); raise llm.CliTimeout("x", 0, 0)
        c = llm.Client(dict(CFG, max_retries=0), llm.Usage(), lambda m: None)
        with mock.patch.object(llm, "codex_exe", lambda cfg=None: "/bin/true"), mock.patch.object(llm, "_run_cli", fake_run):
            with self.assertRaises(llm.ApiError): c.chat(MSGS)
        self.assertEqual(seen[0], (300, 420))


@unittest.skipIf(os.name == "nt", "posix fake CLI")
class FakeBinary(unittest.TestCase):
    def test_real_watchdog_kills_hung_codex(self):
        d, p = fake_codex('echo x >> "$(dirname "$0")/calls"; sleep 60')
        c = llm.Client(dict(CFG, max_retries=3, timeout=1800, cli_batch_timeout=1, codex_bin=p), llm.Usage(), lambda m: None)
        t0 = time.monotonic()
        with self.assertRaises(llm.ApiError) as cm:
            c.chat(MSGS)
        self.assertEqual(cm.exception.kind, "timeout")
        self.assertEqual(len(open(os.path.join(d, "calls")).read().split()), 3)
        self.assertLess(time.monotonic() - t0, 25)

    def test_real_run_stdin_output_file_and_usage(self):
        d, p = fake_codex(OUT_ARG + 'echo "$@" > "$(dirname "$0")/args"; cat > "$(dirname "$0")/stdin"; printf \'{"1":"Kiếm"}\' > "$OUT"\n'
                          "cat <<'EOF'\n" + EV_OK + "EOF")
        c = llm.Client(dict(CFG, max_retries=0, codex_bin=p, model="gpt-6-luna", reasoning_effort="low"), llm.Usage(), lambda m: None)
        out = c.chat(MSGS)
        self.assertEqual(llm.parse_json_obj(out), {"1": "Kiếm"})
        args = open(os.path.join(d, "args")).read()
        self.assertIn("-m gpt-6-luna", args); self.assertIn("model_reasoning_effort=low", args); self.assertIn("read-only", args)
        stdin = open(os.path.join(d, "stdin"), encoding="utf-8").read()
        self.assertIn("SYS-PROMPT", stdin); self.assertIn("USER-PAYLOAD 火焰", stdin)
        self.assertEqual(c.usage.d["prompt_tokens"], 1200)

    def test_test_connection(self):
        d, p = fake_codex('case "$1" in --version) echo "codex-cli 9.9.9";; login) echo "Logged in using ChatGPT";; esac')
        ok, msg = llm.test_connection(dict(provider="codex_cli", codex_bin=p))
        self.assertTrue(ok); self.assertIn("9.9.9", msg); self.assertIn("ChatGPT", msg)
        d, p = fake_codex('case "$1" in --version) echo "codex-cli 9.9.9";; login) echo "Not logged in" >&2; exit 1;; esac')
        ok, msg = llm.test_connection(dict(provider="codex_cli", codex_bin=p))
        self.assertFalse(ok); self.assertIn("Not logged in", msg)
        with mock.patch.object(llm, "codex_exe", lambda cfg=None: None):
            self.assertFalse(llm.test_connection(dict(provider="codex_cli"))[0])


class TranslatorPath(unittest.TestCase):
    def test_batch_runs_through_codex_client_and_costs_nothing(self):
        cache = llm.Cache(os.path.join(tempfile.mkdtemp(), "c.sqlite"))
        calls = []
        def fake_chat(self, messages):
            payload = json.loads(messages[-1]["content"].split("\n", 1)[1])
            calls.append(len(payload["items"]))
            self.usage.add(requests=1, prompt_tokens=1000, completion_tokens=50, free=True)
            return json.dumps({it["id"]: "ạ " + it["text"] for it in payload["items"]}, ensure_ascii=False)
        cfg = dict(CFG, batch_size=3, batch_chars=100000, concurrency=2, cost_cap=0.5, max_retries=1)
        t = llm.Translator(cfg, cache, T.glossary.Glossary(os.path.join(tempfile.mkdtemp(), "g.csv")), lambda m: None)
        jobs = [dict(key="k%d" % i, text="Sword %d" % i, cls="text", unit="u", hint="tooltip") for i in range(7)]
        with mock.patch.object(llm.Client, "chat_codex_cli", fake_chat):
            res = t.run(jobs)
        self.assertEqual(len(res), 7); self.assertEqual(sorted(calls), [1, 3, 3]); self.assertFalse(t.failures)
        self.assertEqual(t.usage.cost(), 0.0)
        self.assertEqual(t._prov(), "codex_cli")

    def test_truncated_reply_is_split_like_grok(self):
        cache = llm.Cache(os.path.join(tempfile.mkdtemp(), "c.sqlite"))
        seen = []
        t = llm.Translator(dict(CFG, max_retries=3, concurrency=1), cache, None, lambda m: None, mock=True)
        t._prov = lambda: "codex_cli"
        def req(grp, title, errors, ctx):
            seen.append(len(grp))
            ids = {str(i + 1): j for i, j in enumerate(grp)}
            return ids, (None if len(grp) > 2 else {k: "ạ " + j["text"] for k, j in ids.items()})
        t._request = req
        jobs = [dict(key="k%d" % i, text="Item %d" % i, cls="text", unit="u", hint="tip") for i in range(8)]
        res = {}
        t._run_batch(jobs, "m", res)
        self.assertEqual(len(res), 8); self.assertEqual(seen[0], 8); self.assertIn(4, seen)       # halved, not 8 single calls
        self.assertLess(len(seen), 8)


class SettingsWiring(unittest.TestCase):
    def test_provider_entry_and_defaults_unchanged(self):
        P = T.PROVIDERS["codex_cli"]
        self.assertEqual((P["label"], P["needs_key"], P["codex_bin"], P["price_in"], P["price_out"]), ("Codex CLI", False, "codex", 0.0, 0.0))
        self.assertEqual(T.load_settings()["provider"], "grok_cli")
        self.assertEqual(list(T.PROVIDERS)[0], "grok_cli")
        cfg = T.provider_cfg(dict(T.load_settings(), provider="codex_cli"), mock_keys(), mock=False)
        self.assertNotIn("api_key", cfg); self.assertEqual(cfg["model"], "gpt-6.3-astra"); self.assertEqual(cfg["reasoning_effort"], "low")
        g = T.provider_cfg(dict(T.load_settings(), provider="grok_cli"), None)
        self.assertEqual((g["batch_size"], g["price_in"]), (400, 2.0))        # grok cfg untouched

    def test_ai_settings_codex_account(self):
        st = A.AiSettings(A.default_settings())
        self.assertEqual([a["id"] for a in st.accounts], [A.GROK_ID])        # not added by default
        self.assertEqual(st.task("translate")["primary"]["account"], A.GROK_ID)
        a = st.add_account("codex_cli")
        self.assertEqual((a["id"], a["type"], a["base_url"]), (A.CODEX_ID, "codex_cli", ""))
        self.assertIn("gpt-6.2-sol", [m["name"] for m in a["models"]])
        with self.assertRaises(ValueError): st.add_account("codex_cli")
        st.set_slot("translate", "primary", a["id"], "gpt-6.1-terra")
        pr, fb = st.chain("translate", None)
        self.assertEqual((pr["provider"], pr["model"], pr["codex_bin"], pr["price_in"]), ("codex_cli", "gpt-6.1-terra", "codex", 0.0))
        self.assertNotIn("api_key", pr)
        self.assertTrue(A.is_cli("codex_cli") and A.is_cli("grok_cli") and not A.is_cli("xai"))
        with mock.patch.object(T, "codex_status", lambda b="codex": (False, "x")):
            self.assertTrue(any(lv == "err" and "codex" in x for lv, x in st.problems("translate", None)))
        with mock.patch.object(T, "codex_status", lambda b="codex": (True, "/x")):
            self.assertEqual(st.problems("translate", None), [])
        st.remove_account(A.CODEX_ID)
        self.assertEqual(st.task("translate")["primary"]["account"], A.GROK_ID)   # falls back to grok
        st2 = A.AiSettings(st.d); self.assertIsNone(st2.account(A.CODEX_ID))

    def test_codex_models_listing(self):
        d, p = fake_codex('echo \'{"models":[{"slug":"a","visibility":"list"},{"slug":"b","visibility":"hide"},{"slug":"c"}]}\'')
        with mock.patch.object(llm, "codex_exe", lambda cfg=None: p):
            self.assertEqual(A.codex_cli_models(), ["a", "c"])
            ok, names = A.fetch_models(dict(type="codex_cli"), "")
        self.assertTrue(ok); self.assertEqual(names, ["a", "c"])

    def test_estimate_is_free(self):
        e = T.estimate([T.Entry(key="k", text="字" * 50, group="tip", cls="text", hint="", sids=[])], T.provider_cfg(dict(T.load_settings(), provider="codex_cli"), None))
        self.assertEqual(e["cost_hi"], 0.0)


def mock_keys():
    class K:
        def get(self, pid): raise AssertionError("codex_cli must not read an API key")
    return K()


class TrRunGuard(unittest.TestCase):
    """tr_run.py (pipeline runner, /workspace/kk_work) - only when it exists on this machine."""
    P = "/workspace/kk_work/tr_run.py"

    @unittest.skipUnless(os.path.isfile("/workspace/kk_work/tr_run.py"), "pipeline runner not on this machine")
    def test_source_contract(self):
        with open(self.P, encoding="utf-8") as f: s = f.read()
        for needle in ("TR_PROVIDER", "TR_CODEX_MODEL", "prov_%s.json", "provider mismatch", "codex_cli"):
            self.assertIn(needle, s)
        self.assertIn("provider=cfgs.get('provider')", s)

    @unittest.skipUnless(os.path.isfile("/workspace/kk_work/q7_codex.sh"), "queue runner not on this machine")
    def test_codex_queue_script_contract(self):
        with open("/workspace/kk_work/q7_codex.sh", encoding="utf-8") as f: s = f.read()
        for needle in ("stopq4_codex", "flock", "q7-start", "TR_PROVIDER=codex_cli", "TR_CODEX_MODEL:?", "claims.lock", "proc.log"):
            self.assertIn(needle, s)
        code = chr(10).join(l for l in s.splitlines() if not l.lstrip().startswith("#")).replace("stopq4_codex", "")
        self.assertNotIn("stopq4", code)                                  # does not react to q7.sh's stop file


if __name__ == "__main__":
    unittest.main()
