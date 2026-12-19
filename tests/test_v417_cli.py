import unittest, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wc3tr import llm
import wc3_translate as T

CFG = T.provider_cfg(dict(T.load_settings(), provider="grok_cli"), None, mock=True)


class GrokCliCommand(unittest.TestCase):
    def _run(self, reply):
        seen = []
        def fake(cmd, **kw):
            seen.append(cmd)
            class R: pass
            r = R(); r.returncode = 0; r.stderr = ""; r.stdout = json.dumps(reply)
            return r
        real, old, slp = llm.subprocess.run, llm.grok_exe, llm.time.sleep
        llm.subprocess.run = fake; llm.grok_exe = lambda cfg=None: "/bin/true"; llm.time.sleep = lambda x: None
        try:
            c = llm.Client(dict(CFG, max_retries=1), llm.Usage(), lambda m: None)
            try: out = c.chat([{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}])
            except llm.ApiError as e: out = e
        finally:
            llm.subprocess.run, llm.grok_exe, llm.time.sleep = real, old, slp
        return seen, out

    def test_builtin_tools_removed_not_empty_allowlist(self):
        seen, out = self._run(dict(result='{"1":"x"}', is_error=False, usage={}, total_cost_usd=0.01))
        cmd = seen[0]
        self.assertNotIn("--tools", cmd)                       # empty allow-list did not filter anything
        i = cmd.index("--disallowed-tools")
        names = set(cmd[i + 1].split(","))
        for t in ("run_terminal_command", "grep", "read_file", "write", "todo_write", "reference_to_video", "ask_user_question"):
            self.assertIn(t, names)
        self.assertEqual(out, '{"1":"x"}')

    def test_tool_attempt_failure_is_retried_with_reminder(self):
        seen, out = self._run(dict(result="", is_error=True, subtype="error_max_turns", usage={}, total_cost_usd=0.01))
        self.assertIsInstance(out, llm.ApiError)
        self.assertEqual(len(seen), 2)

    def test_overhead_constant_updated(self):
        self.assertLess(T.GROK_CLI_OVERHEAD, 12000)


if __name__ == "__main__":
    unittest.main()
