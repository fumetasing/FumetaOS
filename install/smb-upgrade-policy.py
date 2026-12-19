#!/usr/bin/python3
"""Install the scoped APT policy without replacing an administrator's foreign policy."""
import os
from pathlib import Path
import stat
import sys
import tempfile

TAG = b'FUMETAOS_MANAGED_UPGRADE'


def install(source, target=Path('/usr/sbin/policy-rc.d')):
    if target.exists() or target.is_symlink():
        info = target.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or TAG not in target.read_bytes():
            raise ValueError('Existe otra policy-rc.d: no se sustituye automáticamente')
    fd, temp = tempfile.mkstemp(prefix='.fumetaos-policy-', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            os.fchmod(stream.fileno(), 0o755)
            stream.write(source.read_bytes())
        os.replace(temp, target)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


if __name__ == '__main__':
    try:
        if os.geteuid() != 0 or len(sys.argv) != 2:
            raise ValueError('Se requiere root y ruta del paquete')
        install(Path(sys.argv[1])/'config/apt/policy-rc.d')
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        sys.exit(20)
