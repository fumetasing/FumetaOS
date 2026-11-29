#!/usr/bin/python3
"""Read the controller heartbeat without credentials or firewall changes."""
import json
import math
import pathlib
import stat
import sys
import time

STATUS = pathlib.Path('/run/fumetaos-transmission-ports/status.json')


def check_status(path=STATUS, now=None):
    now = time.time() if now is None else now
    if path.is_symlink():
        raise ValueError('Estado enlazado inesperado')
    metadata = path.stat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != 0 or metadata.st_mode & 0o022:
        raise ValueError('Permisos del estado no fiables')
    value = json.loads(path.read_text())
    stamp = value.get('checked_at')
    if type(stamp) not in (int, float) or not math.isfinite(stamp):
        raise ValueError('Fecha del estado no válida')
    if stamp > now + 5 or now - stamp > 90:
        raise ValueError('El controlador no ha confirmado su estado recientemente')
    if value.get('ok') is not True:
        if value.get('planned') is True:
            raise ValueError('Copia de recuperación en curso; comprobar de nuevo al terminar')
        raise ValueError('El controlador no ha completado su última comprobación')
    return True


if __name__ == '__main__':
    try:
        check_status()
    except (OSError, ValueError, TypeError) as error:
        print(str(error))
        sys.exit(20)
    print('Controlador de puertos activo y con comprobación reciente correcta.')
