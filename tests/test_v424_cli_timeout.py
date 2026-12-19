"""v4.24: grok CLI watchdog - a hung CLI call is killed (whole process group), retried at most 2 times,
then only that batch is marked failed and the run continues."""
import unittest, sys, os, time, tempfile, stat
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wc3tr import llm
import wc3_translate as T

CFG = T.provider_cfg(dict(T.load_settings(), provider="grok_cli"), None, mock=True)


def fake_cli(body):
    d = tempfile.mkdtemp(prefix='fakegrok-')
    p = os.path.join(d, 'grok')
    with open(p, 'w') as f: f.write('#!/bin/sh\n' + body + '\n')
    os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
    return d, p


def alive(pid):
    try: os.kill(pid, 0)
    except OSError: return False
    try:      # zombie = dead
        with open('/proc/%d/stat' % pid) as f: return f.read().split(')')[-1].split()[0] != 'Z'
    except OSError: return False


@unittest.skipIf(os.name == 'nt', 'posix fake CLI')
class CliWatchdog(unittest.TestCase):
    def setUp(self):
        self._poll = llm.CLI_POLL; llm.CLI_POLL = 0.1

    def tearDown(self):
        llm.CLI_POLL = self._poll

    def test_run_limit_kills_process_group(self):
        d, p = fake_cli('sleep 60 & echo $! > "%s/child"; sleep 60' % '$(dirname "$0")')
        t0 = time.monotonic()
        with self.assertRaises(llm.CliTimeout) as cm:
            llm._run_cli([p], 1, 100)
        self.assertLess(time.monotonic() - t0, 10)
        self.assertIn('run time', cm.exception.why)
        child = int(open(os.path.join(d, 'child')).read())
        time.sleep(0.3)
        self.assertFalse(alive(child), 'grandchild of the CLI must be killed too')

    def test_wall_clock_jump_triggers_timeout(self):
        d, p = fake_cli('sleep 60')
        real = time.time; base = real()
        calls = [0]
        def fake_time():
            calls[0] += 1
            return base + (0 if calls[0] == 1 else 5000)       # suspend/resume: wall clock jumps, monotonic does not
        with mock.patch.object(llm.time, 'time', fake_time):
            with self.assertRaises(llm.CliTimeout) as cm:
                llm._run_cli([p], 100, 900)
        self.assertIn('wall time', cm.exception.why)

    def test_fast_cli_output_returned(self):
        d, p = fake_cli('echo \'{"result":"ok"}\'; echo warn >&2')
        r = llm._run_cli([p], 5, 5)
        self.assertEqual(r.returncode, 0); self.assertIn('"ok"', r.stdout); self.assertIn('warn', r.stderr)

    def test_slow_cli_retried_twice_then_timeout_error(self):
        d, p = fake_cli('echo x >> "$(dirname "$0")/calls"; sleep 60')
        logs = []
        c = llm.Client(dict(CFG, max_retries=3, timeout=1800, cli_batch_timeout=1), llm.Usage(), logs.append)
        with mock.patch.object(llm, 'grok_exe', lambda cfg=None: p):
            t0 = time.monotonic()
            with self.assertRaises(llm.ApiError) as cm:
                c.chat([{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}])
        self.assertEqual(cm.exception.kind, 'timeout')
        self.assertFalse(cm.exception.fatal)
        self.assertEqual(len(open(os.path.join(d, 'calls')).read().split()), 3)     # 1 try + 2 retries
        self.assertLess(time.monotonic() - t0, 20)
        self.assertEqual(sum('TIMEOUT' in m for m in logs), 3)

    def test_timeout_capped_below_settings_timeout(self):
        seen = []
        def fake_run(cmd, run_limit, wall_limit, env=None, cwd=None, poll=None):
            seen.append((run_limit, wall_limit)); raise llm.CliTimeout('run time', 0, 0)
        c = llm.Client(dict(CFG, max_retries=3, timeout=1800), llm.Usage(), lambda m: None)
        with mock.patch.object(llm, 'grok_exe', lambda cfg=None: '/bin/true'), mock.patch.object(llm, '_run_cli', fake_run):
            with self.assertRaises(llm.ApiError):
                c.chat([{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}])
        self.assertEqual(seen[0], (llm.CLI_BATCH_TIMEOUT, llm.CLI_WALL_TIMEOUT))
        self.assertEqual(len(seen), llm.CLI_TIMEOUT_RETRIES + 1)


class TimeoutBatchMarkedFailed(unittest.TestCase):
    def test_only_timed_out_batch_fails_run_continues(self):
        cache = llm.Cache(os.path.join(tempfile.mkdtemp(), 'c.sqlite'))
        t = llm.Translator(dict(CFG, max_retries=3, batch_size=1, concurrency=2), cache, None, lambda m: None, mock=True)
        sent = []
        def req(grp, title, errors, ctx):
            sent.append([j['text'] for j in grp])
            if any(j['text'] == 'HANG' for j in grp):
                raise llm.ApiError('giving up after 3 timeouts', kind='timeout')
            ids = {str(i + 1): j for i, j in enumerate(grp)}
            return ids, {k: 'ạ ' + j['text'] for k, j in ids.items()}
        t._request = req
        t._prov = lambda: 'grok_cli'
        jobs = [dict(key='k%d' % i, text=tx, cls='text', unit='u', hint='tip') for i, tx in enumerate(['Sword', 'HANG', 'Shield'])]
        t._batches = lambda todo: [[j] for j in todo]
        res = t._run_core(jobs)
        self.assertEqual(set(res), {'k0', 'k2'})
        self.assertEqual(set(t.failures), {'k1'})
        self.assertIn('timeout', t.failures['k1']['error'])
        self.assertEqual(sum(1 for b in sent if 'HANG' in b), 1)       # not re-split / re-sent by the batch loop
        self.assertIsNone(t.fatal)


if __name__ == "__main__":
    unittest.main()
