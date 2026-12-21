#!/usr/bin/python3
"""Resource alerts on state changes; SMART reads never wake sleeping disks."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import tempfile


def disk_level(used, warning=90, critical=93):
    if used > critical:
        return 'error'
    if used == critical:
        return 'orange'
    if used >= warning:
        return 'warning'
    return 'ok'


def transition(state, key, value, title, message, notify):
    old = state.get(key)
    if old == value:
        return
    if value != 'ok' or (old is not None and old != 'ok'):
        notify('recovery' if value == 'ok' else value, title, message)
    state[key] = value


def smart_changes(previous, current):
    return {key: (previous[key], value) for key, value in current.items()
            if key in previous and value > previous[key]}


WD_USB = '/dev/disk/by-id/usb-WD_Elements_25A3_3444475A3245315A-0:0'


def smart_devices(ssd, hdd, wd_only=False):
    return (WD_USB,) if wd_only else tuple(dict.fromkeys((ssd, hdd)))


def run(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=20)


def save(path, state):
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.resources-')
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(state, stream)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--wd-only', action='store_true', help='Solo durante la prueba SMART nocturna')
    parser.add_argument('--ssd', required=True)
    parser.add_argument('--hdd', required=True)
    parser.add_argument('--warning', type=int, default=90)
    parser.add_argument('--critical', type=int, default=93)
    args = parser.parse_args()
    if not 0 < args.warning < args.critical < 100:
        raise ValueError('Umbrales de espacio no válidos')
    base = Path(__file__).resolve().parents[1]
    directory = base / 'data/watch-state'
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'resources.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = directory / 'resources.json'
        state = json.loads(path.read_text()) if path.exists() else {}

        def notify(level, title, message):
            if args.dry_run:
                print(level, title, message)
                return
            subprocess.run(['bash', '-c', '. "$1/core/events.sh"; event_send "$2" "$3" "$4"',
                            '_', str(base), level, title, message], check=True, timeout=40)

        volumes = [('/', 'SSD Sistema', None), ('/mnt/datos', 'Datos', None),
                   ('/mnt/data-wd', 'Data WD', '87d65071-48b3-439c-8e8d-4216f3c60d5d'),
                   ('/mnt/time-machine-wd', 'Time Machine WD', '707e3c0f-2728-4381-97f2-800bf12c668d')]
        failures = []
        for mount, label, uuid in ([] if args.wd_only else volumes):
            try:
                mounted = run(['findmnt', '-n', '-o', 'UUID', '-M', mount])
                if mounted.returncode or (uuid and mounted.stdout.strip() != uuid):
                    transition(state, mount, 'error', 'Volumen no disponible', label, notify)
                    continue
                result = run(['df', '-P', '--', mount])
                if result.returncode:
                    raise RuntimeError('No se pudo leer el espacio: ' + mount)
                fields = result.stdout.splitlines()[-1].split()
                used = int(fields[4].rstrip('%'))
                transition(state, mount, disk_level(used, args.warning, args.critical),
                           'Espacio de disco', f'{label}: {used}% utilizado.', notify)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
                failures.append(str(error))
        # Global SMART PASSED does not mean historical error counters are zero.
        for device in smart_devices(args.ssd, args.hdd, args.wd_only):
            try:
                options = ['-d', 'sat'] if args.wd_only else ['-n', 'standby']
                result = run(['sudo', '-n', '/usr/sbin/smartctl', '-j', *options, '-i', '-A', device])
                data = json.loads(result.stdout)
                # Bits 0-2 mean unsupported command, access or acquisition failure.
                if result.returncode & 7:
                    if not args.wd_only and data.get('power_mode', {}).get('name') in ('STANDBY', 'SLEEP'):
                        continue
                    raise RuntimeError('No se pudieron leer contadores SMART: ' + device)
                identity = data.get('serial_number')
                table = data.get('ata_smart_attributes', {}).get('table')
                if not identity or table is None:
                    raise RuntimeError('SMART no proporciona identidad/atributos: ' + device)
                counters = {str(row['id']): row['raw']['value'] for row in table
                            if row['id'] in (5, 187, 196, 197, 198, 199)}
                key = 'smart:' + identity
                previous = state.get(key, {})
                changes = smart_changes(previous, counters)
                if changes:
                    detail = ', '.join(f'atributo {k}: {a} → {b}' for k, (a, b) in changes.items())
                    notify('warning', 'Contadores SMART aumentaron', device + ': ' + detail)
                state[key] = counters
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
                failures.append(str(error))
        if not args.dry_run:
            save(path, state)
        if failures:
            raise RuntimeError('; '.join(failures))


if __name__ == '__main__':
    main()
