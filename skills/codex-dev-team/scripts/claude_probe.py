#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""One read-only look at recorded Claude Code sessions. No model call, no writes, no keys.

  claude_probe.py RUN_DIR [RUN_DIR ...]              interactive runs made by claude_run.py
  claude_probe.py --session UUID [--session UUID]    other recorded sessions
  claude_probe.py --session UUID --tmux-socket S --tmux-target %1    also look for a draft

Prints one JSON line per requested session and nothing about any other session: no names,
paths, prompts or pane text. A reading prompts the PM's next check; it is never acceptance.
Run it on the session's host, as the same OS user and with the same Claude configuration.
Exit status: 0 every session was read, 1 at least one is unknown, 2 invalid arguments.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import uuid

# Tuples, because a value from an unknown CLI version may not be hashable.
STATUSES = ('busy', 'waiting', 'idle', None)
STATES = ('working', 'blocked', 'done', 'failed', 'stopped', None)
APPROVALS = ('permission prompt', 'sandbox request', 'worker request')
WAITS = APPROVALS + ('input needed', 'dialog open')


def call(cmd, timeout):
    """Return stdout, or None when the command fails in any way."""
    env = {k: v for k, v in os.environ.items() if k not in ('TMUX', 'TMUX_TMPDIR')}
    try:
        p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.decode(errors='replace') if p.returncode == 0 else None


def list_sessions(claude_bin, timeout):
    """Return (rows, None), or (None, reason). A failed query must never look like an empty list."""
    if not claude_bin:
        return None, 'claude_not_found'
    help_text = call([claude_bin, 'agents', '--help'], timeout)
    if help_text is None:
        return None, 'query_failed'
    if not all(re.search(rf'(?<!\S){flag}(?![\w-])', help_text) for flag in ('--json', '--all')):
        return None, 'cli_unsupported'
    out = call([claude_bin, 'agents', '--json', '--all'], timeout)
    if out is None:
        return None, 'query_failed'
    try:
        rows = json.loads(out)
    except ValueError:
        rows = None
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        return None, 'unrecognized_output'
    return rows, None


def read_row(row):
    """Map one row to a reading. Values this version does not know stay unknown."""
    status, state, waiting = row.get('status'), row.get('state'), row.get('waitingFor')
    if (status is None and state is None) or status not in STATUSES or state not in STATES:
        return 'unknown'
    if status == 'waiting' or state == 'blocked':
        return 'awaiting_approval' if waiting in APPROVALS else 'needs_attention'
    if status == 'busy' or state == 'working':
        return 'busy'
    return state or 'idle'  # done, failed or stopped; an interactive session has no state


def owns(pid, ancestor, timeout):
    """True only if pid is ancestor or one of its descendants."""
    parents = {}
    for line in (call(['ps', '-axo', 'pid=,ppid='], timeout) or '').splitlines():
        fields = line.split()
        if len(fields) == 2 and all(f.isdigit() for f in fields):
            parents[int(fields[0])] = int(fields[1])
    seen = set()
    while pid in parents and pid not in seen:
        if pid == ancestor:
            return True
        seen.add(pid)
        pid = parents[pid]
    return False


def read_prompt(pane):
    """Return empty, text or not_visible. Text may be a draft, a suggestion or an open menu."""
    lines = pane.splitlines()
    at = [i for i, line in enumerate(lines) if line.startswith('❯')]
    if not at:
        return 'not_visible'
    # A draft can start with blank lines, so read on to the lower border of the input box.
    box = [lines[at[-1]][1:]]
    for line in lines[at[-1] + 1:]:
        if line.startswith('─'):
            break
        box.append(line)
    return 'text' if any(line.strip() for line in box) else 'empty'


def check_prompt(row, pane, timeout):
    socket, target = pane
    tmux = ['tmux', '-S', socket]
    pane_pid = (call([*tmux, 'display-message', '-p', '-t', target, '#{pane_pid}'], timeout) or '').strip()
    pid = row.get('pid')
    if not pane_pid.isdigit() or not isinstance(pid, int) or not owns(pid, int(pane_pid), timeout):
        return 'pane_unverified'
    text = call([*tmux, 'capture-pane', '-p', '-t', target], timeout)
    return 'pane_unverified' if text is None else read_prompt(text)


def probe(targets, claude_bin, timeout=20):
    """Read every target from one session listing."""
    rows, failure = list_sessions(claude_bin, timeout)
    results = []
    for session, pane in targets:
        result = {'session_id': session, 'reading': 'unknown'}
        results.append(result)
        if rows is None:
            result['reason'] = failure
            continue
        found = [r for r in rows if r.get('sessionId') == session]
        if not found:
            result['reading'] = 'not_found'
            continue
        if len(found) > 1:
            result['reason'] = 'multiple_rows'
            continue
        row = found[0]
        result['reading'] = read_row(row)
        if result['reading'] == 'unknown':
            result['reason'] = 'unrecognized_state'
            continue
        if row.get('kind') in ('interactive', 'background'):
            result['kind'] = row['kind']
        if result['reading'] in ('awaiting_approval', 'needs_attention'):
            waiting = row.get('waitingFor')
            result['waiting_for'] = waiting if waiting in WAITS else 'unspecified'
        if result['reading'] in ('idle', 'done'):
            result['prompt'] = check_prompt(row, pane, timeout) if pane else 'unchecked'
            if result['prompt'] == 'text':
                result['reading'] = 'possible_draft'
    return results


def run_target(run_dir):
    """Session and pane recorded by claude_run.py for an interactive run."""
    meta = json.loads((Path(run_dir) / 'meta.json').read_text())
    if meta.get('mode') != 'interactive_rc' or not meta.get('started'):
        raise ValueError('not a started interactive run')
    socket, target = meta.get('tmux_socket'), meta.get('pane_id')
    return str(uuid.UUID(meta['session_id'])), (socket, target) if socket and target else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('run_dir', nargs='*', help='run directory made by claude_run.py')
    parser.add_argument('--session', action='append', default=[], type=uuid.UUID, help='full recorded session UUID')
    parser.add_argument('--tmux-socket', help='absolute recorded socket; needs --tmux-target and exactly one --session')
    parser.add_argument('--tmux-target', help='recorded pane ID, such as %%1')
    parser.add_argument('--claude-bin', default=shutil.which('claude'))
    args = parser.parse_args()
    pane = None
    if args.tmux_socket or args.tmux_target:
        if len(args.session) != 1 or args.run_dir:
            parser.error('a tmux pane needs exactly one --session and no run directory')
        if not os.path.isabs(args.tmux_socket or '') or not re.fullmatch(r'%\d+', args.tmux_target or ''):
            parser.error('give the absolute recorded socket and pane ID')
        pane = (args.tmux_socket, args.tmux_target)
    targets = [(str(s), pane) for s in args.session]
    for run_dir in args.run_dir:
        try:
            targets.append(run_target(run_dir))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            parser.error('each run directory must hold a started interactive run; use claude_run.py status for others')
    if not targets:
        parser.error('name at least one run directory or --session')
    results = probe(targets, args.claude_bin)
    for result in results:
        print(json.dumps(result))
    return int(any(r['reading'] == 'unknown' for r in results))


if __name__ == '__main__':
    raise SystemExit(main())
