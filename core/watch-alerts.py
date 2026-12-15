#!/usr/bin/python3
"""Read-only operational checks; notify only persistent actionable conditions.

No SMART queries, package installation, restarts or backup execution.
"""
import argparse
from datetime import datetime
from zoneinfo import ZoneInfo
import fcntl
import json
from pathlib import Path
import subprocess
import os
import re
import tempfile

MODULES = ('apps', 'security', 'timers', 'backups', 'nightly',
           'reboot', 'temperature', 'virtual-machines', 'docker-auto-update',
           'services', 'disks', 'memory')


def advance(previous, code):
    """Two consecutive observations before sending; acknowledge only delivery."""
    if code == 0:
        return {'code': 0, 'count': 0, 'sent': False}, False
    old = previous if previous.get('code') == code else {}
    result = {'code': code, 'count': min(old.get('count', 0) + 1, 2),
              'sent': old.get('sent', False)}
    return result, result['count'] >= 2 and not result['sent']


def execute(args, timeout=60):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def collect(base):
    activity = execute(['systemctl', 'show', 'fumetaos-nightly.service',
                        '-p', 'ActiveState', '--value'], 10)
    if activity.returncode:
        return {'vigilancia': (20, 'No se pudo consultar la cadena nocturna.')}
    # Pauses, updates and reconnects are expected during the nightly chain.
    if activity.stdout.strip() in ('active', 'activating', 'deactivating'):
        return {}
    results = {}
    for name in MODULES:
        try:
            r = execute(['bash', str(base / 'modules/monitor' / (name + '.sh'))], 90)
            text = r.stdout.strip()
            results[name] = (r.returncode, text or 'La comprobación no pudo completarse. Revisar el journal.')
        except (OSError, subprocess.SubprocessError):
            results[name] = (20, 'La comprobación no pudo completarse. Revisar el journal.')
    try:
        smart = execute(['python3', '-B', str(base / 'core/smart-nightly-status.py')], 40)
        results['SMART'] = (smart.returncode, smart.stdout.strip() or 'No se pudo confirmar SMART')
    except (OSError, subprocess.SubprocessError):
        results['SMART'] = (20, 'No se pudo confirmar SMART')
    # Catch pre-start failures (including Time Machine coordination) and SMART
    # failures without touching disks or reading credentials/log contents.
    for unit in ('fumetaos-docker-firewall-ensure.service', 'fumetaos-nightly.service', 'fumetaos-smart-test.service',
                 'fumetaos-smart-short-test.service', 'fumetaos-watch.service',
                 'fumetaos-backup.service', 'fumetaos-timecapsule-mac-backup.service',
                 'fumetaos-recovery-backup.service', 'fumetaos-mac-backup.service',
                 'fumetaos-recovery-verify.service', 'fumetaos-docker-update.service',
                 'fumetaos-system-upgrade.service', 'fumetaos-heartbeat.service'):
        r = execute(['systemctl', 'show', unit, '-p', 'ActiveState', '--value'], 10)
        results[unit] = (20, unit + ': unidad fallida o no consultable.') if r.returncode or r.stdout.strip() == 'failed' else (0, '')
    return coalesce(results)


def coalesce(results):
    # The chain and its failed units are consequences, not separate incidents.
    if results.get('backups', (0, ''))[0] and re.search(r'^\s*Falló:\s*Copia local\s*$', results.get('nightly', (0, ''))[1], re.M):
        results['nightly'] = (0, 'Incidencia incluida en el aviso de copia local')
    for unit, section in (('fumetaos-backup.service', 'backups'),
                          ('fumetaos-nightly.service', 'nightly'),
                          ('fumetaos-smart-test.service', 'SMART'),
                          ('fumetaos-smart-short-test.service', 'SMART'),
                          ('fumetaos-docker-update.service', 'docker-auto-update')):
        if results.get(section, (0, ''))[0] or (unit == 'fumetaos-nightly.service' and results.get('backups', (0, ''))[0]):
            results[unit] = (0, 'Incidencia incluida en ' + section)
    return results


def process(state, results, send):
    for name, (code, detail) in results.items():
        current, due = advance(state.get(name, {}), code)
        if due:
            # Module output is operational status, not configuration/inspect.
            send('⚠️ FumetaOS: requiere atención — ' + name + '\n\n' + detail[:2800])
            current['sent'] = True
        state[name] = current


def heartbeat(state, results, send, day):
    if not results or any(code != 0 for code, _ in results.values()):
        problems = {name: detail for name, (code, detail) in results.items() if code != 0}
        key = day + ':' + ','.join(sorted(problems))
        if state.get('_heartbeat_problem') != key:
            message = '\n\n'.join(name + ': ' + detail for name, detail in problems.items())
            send('⚠️ No puedo confirmar «Todo OK»\n\n' + (message[:2800] or 'La cadena nocturna sigue activa; comprobaciones pendientes.'))
            state['_heartbeat_problem'] = key
        return False
    if state.get('_heartbeat_day') != day:
        send('🟢 Todo Ok!')
        state['_heartbeat_day'] = day
    return True


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check', action='store_true', help='Read checks only; no state or Telegram')
    group.add_argument('--heartbeat', action='store_true', help='Send Todo OK only after healthy checks')
    args = parser.parse_args()
    base = Path(__file__).resolve().parents[1]
    results = collect(base)
    if args.check:
        print(json.dumps({name: code for name, (code, _) in results.items()}, ensure_ascii=False))
        return
    directory = base / 'data/watch-state'
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'alerts.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = directory / 'alerts.json'
        state = json.loads(path.read_text()) if path.exists() else {}

        def send(message):
            r = subprocess.run([str(base / 'bin/telegram-notify')], input=message,
                               text=True, capture_output=True, timeout=40)
            if r.returncode:
                raise RuntimeError('No se pudo entregar el aviso; se reintentará en la siguiente vigilancia')
        try:
            process(state, results, send)
            healthy = heartbeat(state, results, send, datetime.now(ZoneInfo('Europe/Madrid')).date().isoformat()) if args.heartbeat else True
        finally:
            fd, temporary = tempfile.mkstemp(dir=directory, prefix='.alerts-')
            try:
                with os.fdopen(fd, 'w') as stream:
                    json.dump(state, stream)
                os.replace(temporary, path)
            finally:
                if os.path.exists(temporary):
                    os.unlink(temporary)
    # A delivered warning is a successful heartbeat execution, not a second fault.
    # Delivery/execution exceptions still fail the service and remain visible.


if __name__ == '__main__':
    main()
