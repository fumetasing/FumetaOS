#!/usr/bin/python3
"""Check/harden executable runtime paths, preserving writable runtime data."""
import os
from pathlib import Path
import stat
import tempfile
import sys
DIRS = ('bin', 'core', 'modules', 'apps', 'config', 'services', 'sudoers', 'install')


def replace_metadata(path, data, uid=0, gid=0, mode=0o644):
    """Publish a regular file without following a legacy destination symlink."""
    fd, temporary = tempfile.mkstemp(prefix='.fumetaos-metadata-', dir=path.parent)
    try:
        info = os.fstat(fd)
        if (info.st_uid, info.st_gid) != (uid, gid):
            os.fchown(fd, uid, gid)
        os.fchmod(fd, mode)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def entries(base):
    yield base
    for name in DIRS:
        root = base / name
        if not root.exists() or root.is_symlink():
            raise ValueError('Ruta ausente o enlazada: ' + str(root))
        yield root
        for folder, dirs, files in os.walk(root, followlinks=False):
            for item in dirs + files:
                yield Path(folder) / item
    yield base / 'VERSION'


def secure(base, harden=False, owner=0):
    for p in entries(base):
        s = p.lstat()
        if stat.S_ISLNK(s.st_mode) or not (stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode)):
            raise ValueError('Tipo de archivo inseguro: ' + str(p))
        if harden:
            # Keep group-read for the existing private configuration.
            gid = s.st_gid if 'config' in p.relative_to(base).parts else 0
            os.chown(p, 0, gid)
            mode = stat.S_IMODE(s.st_mode) & ~0o022
            os.chmod(p, mode)
            s = p.stat()
        if s.st_uid != owner or s.st_mode & 0o022:
            raise ValueError('Ruta editable fuera de root: ' + str(p))


if __name__ == '__main__':
    try:
        if len(sys.argv) != 3 or sys.argv[1] not in ('--check', '--harden'):
            raise ValueError('Uso: --check|--harden directorio')
        if sys.argv[1] == '--harden' and os.geteuid() != 0:
            raise ValueError('Necesita administrador')
        secure(Path(sys.argv[2]), sys.argv[1] == '--harden')
        print('Instalación activa protegida; código independiente del proyecto.')
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(20)
