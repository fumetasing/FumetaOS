#!/usr/bin/python3
"""Prepare private mutable watch state for its unprivileged service account."""
import os
from pathlib import Path
import pwd
import stat
import sys


def prepare(base, uid, gid):
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    root = os.open(base, flags)
    try:
        try:
            os.mkdir('data', mode=0o755, dir_fd=root)
        except FileExistsError:
            pass
        data = os.open('data', flags, dir_fd=root)
        try:
            os.fchown(data, uid, gid)
            try:
                os.mkdir('watch-state', mode=0o700, dir_fd=data)
            except FileExistsError:
                pass
            state = os.open('watch-state', flags, dir_fd=data)
            try:
                for name in os.listdir(state):
                    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=state)
                    try:
                        info = os.fstat(fd)
                        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                            raise ValueError('Archivo de estado inseguro: ' + name)
                        os.fchown(fd, uid, gid)
                        os.fchmod(fd, 0o600)
                    finally:
                        os.close(fd)
                os.fchown(state, uid, gid)
                os.fchmod(state, 0o700)
            finally:
                os.close(state)
            fd = os.open('events.log', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=data)
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise ValueError('Registro de eventos inseguro')
                os.fchown(fd, uid, gid)
                os.fchmod(fd, 0o600)
            finally:
                os.close(fd)
        finally:
            os.close(data)
    finally:
        os.close(root)


if __name__ == '__main__':
    user = pwd.getpwnam('server')
    prepare(Path(sys.argv[1]), user.pw_uid, user.pw_gid)
