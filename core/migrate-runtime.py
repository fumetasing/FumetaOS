#!/usr/bin/python3
"""Detach legacy top-level runtime links without modifying their project targets."""
import ctypes
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

DIRECTORIES = ('bin', 'core', 'modules', 'apps', 'config', 'services', 'sudoers')


def exchange(left, right):
    libc = ctypes.CDLL(None, use_errno=True)
    rename = libc.renameat2
    rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(left), -100, os.fsencode(right), 2):
        raise OSError(ctypes.get_errno(), 'No se pudo intercambiar ' + str(right))


def migrate(base, owner=0):
    base = Path(base)
    info = base.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != owner or info.st_mode & 0o022:
        raise ValueError('Directorio base inseguro')
    staging = Path(tempfile.mkdtemp(prefix='.runtime-migration-', dir=base))
    applied = []
    complete = False
    try:
        names = [name for name in DIRECTORIES if (base/name).is_symlink()]
        if (base/'VERSION').is_symlink():
            names.append('VERSION')
        # Prepare every replacement before changing the first active path.
        for name in names:
            src, dst = base/name, staging/name
            if name == 'VERSION':
                dst.write_bytes(src.read_bytes())
                dst.chmod(0o644)
            else:
                shutil.copytree(src.resolve(strict=True), dst, symlinks=True)
                for p in [dst, *dst.rglob('*')]:
                    s = p.lstat()
                    if not (stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode)):
                        raise ValueError('Enlace interno o tipo inseguro: ' + str(p))
                    os.chown(p, owner, s.st_gid if name == 'config' or owner != 0 else 0)
                    os.chmod(p, stat.S_IMODE(s.st_mode) & ~0o022)
        for name in names:
            exchange(staging/name, base/name)
            applied.append(name)
        complete = True
    except BaseException:
        try:
            for name in reversed(applied):
                exchange(staging/name, base/name)
        except BaseException:
            print('Reversión incompleta; diagnóstico conservado en ' + str(staging), file=sys.stderr)
            raise
        shutil.rmtree(staging)
        raise
    finally:
        if complete:
            # Old entries are links; rmtree unlinks them, never their targets.
            shutil.rmtree(staging)


if __name__ == '__main__':
    try:
        if os.geteuid() != 0 or len(sys.argv) != 2:
            raise ValueError('Uso con administrador: migrate-runtime.py directorio')
        migrate(sys.argv[1])
        print('Enlaces antiguos convertidos en archivos independientes; proyecto conservado.')
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        sys.exit(20)
