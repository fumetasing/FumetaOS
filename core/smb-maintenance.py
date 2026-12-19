#!/usr/bin/python3
"""Finish deferred SMB restarts after the configured Mac closes its TM destination."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
import sys

PENDING = Path('/var/lib/fumetaos/smb-restart-pending')
COORDINATOR = Path('/usr/local/libexec/fumetaos/fumetaos-nightly-time-machine')
SERVICES = ('smbd.service', 'nmbd.service', 'winbind.service', 'samba-ad-dc.service')


def active_services():
    return [s for s in SERVICES if subprocess.run(['/usr/bin/systemctl', 'is-active', '--quiet', s]).returncode == 0]


def stale_libraries(services):
    for service in services:
        pid = subprocess.check_output(['/usr/bin/systemctl', 'show', '-p', 'MainPID', '--value', service], text=True).strip()
        if not pid.isdecimal() or int(pid) == 0:
            raise ValueError('No se pudo comprobar el proceso SMB')
        maps = Path('/proc') / pid / 'maps'
        if any(' (deleted)' in line and ('/usr/lib/' in line or '/usr/sbin/' in line) for line in maps.read_text().splitlines()):
            return True
    return False


def finish(coordinator):
    with coordinator.lease_session():
        return finish_locked(coordinator)


def finish_locked(coordinator):
    services = active_services()
    if stale_libraries(services) and not PENDING.exists():
        PENDING.write_text('Reinicio SMB pendiente: bibliotecas actualizadas.\n')
        PENDING.chmod(0o644)
    if not PENDING.exists():
        return 0
    # Do not start Samba units that were disabled/inactive.
    if not services:
        PENDING.unlink()
        return 0
    if not coordinator.CONFIG.exists():
        print('Reinicio SMB aplazado: falta coordinación con Time Machine.', file=sys.stderr)
        return 20
    config = coordinator.load_config()
    if not coordinator.wait_for_mac(config):
        print('Actualizaciones instaladas; reinicio SMB pendiente: Mac inaccesible.', file=sys.stderr)
        return 20
    result = 20
    resumed = False
    shared_pause = coordinator.chain_active()
    try:
        if coordinator.remote(config, 'prepare-smb-restart') != 0:
            print('Actualizaciones instaladas; reinicio SMB aplazado: destino ocupado.', file=sys.stderr)
        elif coordinator.remote(config, 'renew') != 0:
            print('No se confirmó la renovación de la pausa; no se reinicia SMB.', file=sys.stderr)
        else:
            subprocess.run(['/usr/bin/systemctl', 'restart', *services], check=True, timeout=60)
            if set(active_services()) != set(services):
                raise ValueError('No se confirmó la recuperación de SMB')
            PENDING.unlink()
            print('SMB actualizado tras cerrar Time Machine; conexión disponible de nuevo.')
            result = 0
    finally:
        resumed = coordinator.remote(config, 'renew' if shared_pause else 'resume') == 0
        if not resumed:
            print('No se confirmó la reanudación; el vigilante del Mac recuperará la pausa.', file=sys.stderr)
    return result if resumed else 20



if __name__ == '__main__':
    try:
        if os.geteuid() != 0 or sys.argv[1:]:
            raise ValueError('Se requiere root y ningún argumento')
        loader = importlib.machinery.SourceFileLoader('tm_coordinator', str(COORDINATOR))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        sys.exit(finish(module))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print('Mantenimiento SMB pendiente: '+str(error), file=sys.stderr)
        sys.exit(20)
