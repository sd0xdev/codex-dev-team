# SPDX-License-Identifier: MPL-2.0
"""Offline probe tests with fake claude, tmux and ps programs. No real session is queried."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('claude_probe.py')
A = '00000000-0000-4000-8000-00000000000a'
B = '00000000-0000-4000-8000-00000000000b'
OTHER = '00000000-0000-4000-8000-0000000000ff'
FAKE = '''#!{python}
import json, os, sys
root = os.path.dirname(os.path.abspath(__file__))
name = os.path.basename(__file__)
with open(os.path.join(root, 'calls'), 'a') as f:
    f.write(json.dumps([name, 'TMUX' in os.environ] + sys.argv[1:]) + '\\n')
reply = json.load(open(os.path.join(root, 'replies.json'))).get(name + ' ' + ('help' if '--help' in sys.argv else sys.argv[3] if name == 'tmux' else 'run'))
if reply is None:
    sys.exit(1)
sys.stdout.write(reply)
'''


class ProbeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        for name in ('claude', 'tmux', 'ps'):
            (self.bin / name).write_text(FAKE.replace('{python}', sys.executable))
            (self.bin / name).chmod(0o755)
        self.replies = {'claude help': '  --all   include completed\n  --json  print JSON\n',
                        'ps run': '10 1\n20 10\n30 1\n', 'tmux display-message': '10\n'}

    def run_probe(self, *args, rows=None):
        if rows is not None:
            self.replies['claude run'] = json.dumps(rows)
        (self.bin / 'replies.json').write_text(json.dumps(self.replies))
        env = {'PATH': str(self.bin), 'TMUX': 'inherited'}
        p = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], env=env, capture_output=True, text=True)
        self.out = p.stdout
        self.code = p.returncode
        return [json.loads(line) for line in p.stdout.splitlines()]

    def calls(self):
        path = self.bin / 'calls'
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def run_dir(self, **changes):
        meta = {'mode': 'interactive_rc', 'started': True, 'session_id': A, 'tmux_socket': '/s', 'pane_id': '%1'}
        meta.update(changes)
        path = Path(tempfile.mkdtemp(dir=self.root))
        (path / 'meta.json').write_text(json.dumps(meta))
        return path

    def test_documented_states(self):
        cases = [
            ({'status': 'busy'}, 'busy'), ({'status': 'idle'}, 'idle'),
            ({'status': 'waiting', 'waitingFor': 'permission prompt'}, 'awaiting_approval'),
            ({'status': 'waiting', 'waitingFor': 'sandbox request'}, 'awaiting_approval'),
            ({'status': 'waiting', 'waitingFor': 'input needed'}, 'needs_attention'),
            ({'status': 'waiting'}, 'needs_attention'),
            ({'state': 'blocked'}, 'needs_attention'), ({'state': 'blocked', 'status': 'idle'}, 'needs_attention'),
            ({'state': 'working', 'status': 'idle'}, 'busy'), ({'state': 'working'}, 'busy'),
            ({'state': 'done', 'status': 'idle'}, 'done'), ({'state': 'done'}, 'done'),
            ({'state': 'done', 'status': 'busy'}, 'busy'),
            ({'state': 'failed'}, 'failed'), ({'state': 'stopped'}, 'stopped'),
        ]
        for fields, expected in cases:
            with self.subTest(fields=fields):
                result, = self.run_probe('--session', A, rows=[{'sessionId': A, **fields}])
                self.assertEqual(result['reading'], expected)
                self.assertEqual(self.code, 0)

    def test_unrecognized_values_stay_unknown(self):
        for fields in ({}, {'status': 'new-status'}, {'state': 'new-state', 'status': 'idle'}, {'status': ['idle']}):
            with self.subTest(fields=fields):
                result, = self.run_probe('--session', A, rows=[{'sessionId': A, **fields}])
                self.assertEqual((result['reading'], self.code), ('unknown', 1))

    def test_missing_session_differs_from_failed_query(self):
        result, = self.run_probe('--session', A, rows=[])
        self.assertEqual((result, self.code), ({'session_id': A, 'reading': 'not_found'}, 0))
        for output, reason in ((None, 'query_failed'), ('', 'unrecognized_output'),
                               ('{}', 'unrecognized_output'), ('[1]', 'unrecognized_output')):
            with self.subTest(output=output):
                self.replies['claude run'] = output
                result, = self.run_probe('--session', A)
                self.assertEqual((result['reading'], result['reason'], self.code), ('unknown', reason, 1))

    def test_unsupported_cli_is_never_asked_to_list(self):
        self.replies['claude help'] = 'Usage: claude [prompt]\n  --json-schema  schema\n  --all-tools\n'
        result, = self.run_probe('--session', A, rows=[])
        self.assertEqual((result['reading'], result['reason']), ('unknown', 'cli_unsupported'))
        self.assertEqual([c[2:] for c in self.calls()], [['agents', '--help']])

    def test_batch_uses_one_listing_and_reveals_nothing_else(self):
        secret = {'name': 'private-name', 'cwd': '/private/path', 'waitingFor': 'private text'}
        rows = [{'sessionId': A, 'kind': 'interactive', 'status': 'waiting', **secret},
                {'sessionId': OTHER, 'kind': 'private-kind', 'status': 'busy', **secret}]
        results = self.run_probe('--session', A, '--session', B, rows=rows)
        self.assertEqual(results, [
            {'session_id': A, 'reading': 'needs_attention', 'kind': 'interactive', 'waiting_for': 'unspecified'},
            {'session_id': B, 'reading': 'not_found'}])
        self.assertNotIn('private', self.out)
        self.assertNotIn(OTHER, self.out)
        self.assertEqual([c[2:] for c in self.calls()], [['agents', '--help'], ['agents', '--json', '--all']])

    def test_duplicate_rows_are_unknown(self):
        result, = self.run_probe('--session', A, rows=[{'sessionId': A, 'status': 'idle'}] * 2)
        self.assertEqual((result['reading'], result['reason']), ('unknown', 'multiple_rows'))

    def test_prompt_of_the_recorded_pane(self):
        rule = '─' * 20
        cases = [
            (f'{rule}\n❯\xa0\n{rule}\n', 'idle', 'empty'), ('❯\n', 'idle', 'empty'),
            (f'❯ old message\nreply\n{rule}\n❯\xa0\n{rule}\n', 'idle', 'empty'),
            (f'{rule}\n❯ private draft\n{rule}\n', 'possible_draft', 'text'),
            (f'{rule}\n❯\xa0\n  second line\n{rule}\n', 'possible_draft', 'text'),
            (f'{rule}\n❯\xa0\n\n  \n  fourth line\n{rule}\n', 'possible_draft', 'text'),
            (f'{rule}\n❯\xa0\n\n{rule}\n  status line\n', 'idle', 'empty'),
            ('  startup screen\n', 'idle', 'not_visible'),
        ]
        run = self.run_dir()
        for pane, reading, prompt in cases:
            with self.subTest(pane=pane):
                self.replies['tmux capture-pane'] = pane
                result, = self.run_probe(run, rows=[{'sessionId': A, 'status': 'idle', 'pid': 20}])
                self.assertEqual((result['reading'], result['prompt']), (reading, prompt))
                self.assertNotIn('private', self.out)
        for name, inherited, *args in self.calls():
            if name == 'tmux':
                self.assertFalse(inherited)
                self.assertEqual(args[:2], ['-S', '/s'])
                self.assertIn(args[2], ('display-message', 'capture-pane'))

    def test_pane_of_another_process_is_not_captured(self):
        self.replies['tmux capture-pane'] = '❯ someone else\n'
        for pid in (30, 99, None):
            with self.subTest(pid=pid):
                result, = self.run_probe('--session', A, '--tmux-socket', '/s', '--tmux-target', '%1',
                                         rows=[{'sessionId': A, 'status': 'idle', 'pid': pid}])
                self.assertEqual((result['reading'], result['prompt']), ('idle', 'pane_unverified'))
        self.assertNotIn('capture-pane', [arg for c in self.calls() for arg in c])

    def test_busy_session_pane_is_left_alone(self):
        self.run_probe(self.run_dir(), rows=[{'sessionId': A, 'status': 'busy', 'pid': 20}])
        self.assertEqual({c[0] for c in self.calls()}, {'claude'})

    def test_invalid_arguments_query_nothing(self):
        empty = self.root / 'empty'
        empty.mkdir()
        cases = [[], ['--session', 'latest'], ['--session', A, '--tmux-socket', '/s'],
                 ['--session', A, '--tmux-socket', 's', '--tmux-target', '%1'],
                 ['--session', A, '--session', B, '--tmux-socket', '/s', '--tmux-target', '%1'],
                 [empty], [self.run_dir(mode='print', session_id=None)], [self.run_dir(started=False)],
                 [self.run_dir(session_id='latest')]]
        for args in cases:
            with self.subTest(args=args):
                self.assertEqual(self.run_probe(*args, rows=[]), [])
                self.assertEqual(self.code, 2)
        self.assertEqual(self.calls(), [])


if __name__ == '__main__':
    unittest.main()
