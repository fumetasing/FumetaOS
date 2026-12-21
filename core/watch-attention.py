#!/usr/bin/python3
"""Check actionable conditions without a full report or waking disks for SMART."""
import argparse
import concurrent.futures
import fcntl
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

BASE = Path(__file__).resolve().parents[1]
LOCAL = ('security', 'timers', 'apps', 'temperature', 'memory', 'nightly', 'reboot', 'virtual-machines')
UPDATES = ('updates', 'jellyfin-update', 'transmission-update', 'filezilla-update', 'adguard-update', 'casaos-update')


def check(command):
    try:
        p = subprocess.run(command, capture_output=True, text=True, timeout=55)
        return p.returncode, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.SubprocessError) as error:
        return 20, str(error)


def assess(name, code, output):
    if name == 'nightly' and code == 10 and output.startswith('🟡 Cadena nocturna en curso desde '):
        return 0
    if name == 'units' and output:
        return 20
    return code


def observe(previous, name, code, output, immediate=False):
    """Two observations for transient local faults; one notification per severity."""
    if not code:
        previous.pop(name, None)
        return False
    item = previous.get(name, {})
    count = item.get('count', 0) + 1 if item.get('code') == code else 1
    sent = item.get('sent', False) if item.get('code') == code else False
    previous[name] = {'code': code, 'count': count, 'sent': sent}
    return not sent and (immediate or count >= 2)


def save(path, state):
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.attention-')
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(state, stream)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--resources-status', type=int, default=0)
    args = parser.parse_args()
    directory = BASE / 'data/watch-state'
    with (directory / 'attention.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = directory / 'attention.json'
        state = json.loads(path.read_text()) if path.exists() else {}
        previous = state.setdefault('checks', {})
        now = time.time()
        updates_due = now - state.get('updates_at', 0) >= 3600
        names = LOCAL + (UPDATES if updates_due else ())
        commands = {name: ['bash', str(BASE / 'modules/monitor' / (name + '.sh'))] for name in names}
        commands['units'] = ['systemctl', '--failed', '--no-legend', '--plain', '--no-pager']
        pending = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            results = {name: pool.submit(check, command) for name, command in commands.items()}
            results = {name: future.result() for name, future in results.items()}
        results['resources'] = (args.resources_status, 'No se pudieron completar las comprobaciones de recursos; revisar el registro de fumetaos-watch.service.')
        for name, (code, output) in results.items():
            code = assess(name, code, output)
            if observe(previous, name, code, output, immediate=name in UPDATES):
                pending.append((name, output or f'Comprobación fallida: código {code}'))
        # Deliver separately by category to prevent truncation and persist each success.
        for name, output in pending:
            message = '⚠️ FumetaOS: requiere atención — ' + name + '\n\n' + output[:2500] + '\n'
            with tempfile.TemporaryFile(mode='w+', encoding='utf-8') as stream:
                stream.write(message)
                stream.seek(0)
                p = subprocess.run([str(BASE / 'bin/telegram-notify')], stdin=stream, timeout=45)
            if p.returncode:
                save(path, state)
                return 20
            previous[name]['sent'] = True
            save(path, state)
        if updates_due:
            state['updates_at'] = now
        save(path, state)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
