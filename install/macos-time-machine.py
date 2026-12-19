#!/usr/bin/env python3
"""Install the bounded Time Machine SSH API and watchdog on the Mac."""
import argparse
import base64
import ipaddress
import os
from pathlib import Path
import plistlib
import pwd
import re
import stat
import subprocess
import sys
import tempfile

LABEL = 'com.fumetaos.timemachine-guard'
LIBEXEC = Path('/usr/local/libexec')
PLIST = Path('/Library/LaunchDaemons') / (LABEL + '.plist')
RULE = Path('/private/etc/sudoers.d/fumetaos-time-machine')
SOURCE = Path(__file__).resolve().parents[1] / 'config/macos'


def trusted_directory(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        raise ValueError('Directorio protegido inválido: ' + str(path))


def atomic(path, data, mode):
    trusted_directory(path.parent)
    fd, temporary = tempfile.mkstemp(prefix='.fumetaos-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            os.fchmod(stream.fileno(), mode)
            stream.write(data)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


KEY_WRITER = r'''
import json,os,pathlib,sys,tempfile
home,key,options=json.loads(sys.argv[1])
folder=pathlib.Path(home)/'.ssh'
if folder.is_symlink():raise ValueError('.ssh enlazado')
folder.mkdir(mode=0o700,exist_ok=True)
path=folder/'authorized_keys'
if path.is_symlink():raise ValueError('authorized_keys enlazado')
lines=path.read_text().splitlines() if path.exists() else []
# Match the key blob, preserving every unrelated key and comment.
lines=[line for line in lines if key.split()[1] not in line.split()]
lines.append(options+' '+key)
fd,tmp=tempfile.mkstemp(prefix='.fumetaos-key-',dir=folder)
with os.fdopen(fd,'w') as stream:
 os.fchmod(stream.fileno(),0o600);stream.write('\n'.join(lines)+'\n')
os.replace(tmp,path)
'''


def install(user, address, keyfile, server_name='server', share='Time Machine WD'):
    import json
    account = pwd.getpwnam(user)
    if account.pw_uid == 0:
        raise ValueError('La cuenta del Mac no puede ser root')
    address = str(ipaddress.IPv4Address(address))
    fields = keyfile.read_text().split()
    if len(fields) not in (2, 3) or fields[0] != 'ssh-ed25519':
        raise ValueError('Se requiere una sola clave pública Ed25519 sin opciones')
    base64.b64decode(fields[1], validate=True)
    key = ' '.join(fields[:2])
    for path in (Path('/usr/local'), LIBEXEC, PLIST.parent, RULE.parent):
        if not path.exists():
            trusted_directory(path.parent)
            path.mkdir(mode=0o755)
        trusted_directory(path)
    rule = (f'{user} ALL=(root) NOPASSWD: ' + ', '.join(
        '/usr/local/libexec/fumetaos-time-machine-guard ' + action
        for action in ('pause', 'renew', 'resume', '--check')) + ', /usr/local/libexec/fumetaos-time-machine-maintenance prepare\n').encode()
    plistlib.loads((SOURCE/PLIST.name).read_bytes())
    # Validate sudo syntax before changing the installed rule.
    fd, candidate = tempfile.mkstemp(prefix='.fumetaos-', dir=RULE.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            os.fchmod(stream.fileno(), 0o440)
            stream.write(rule)
        subprocess.run(['/usr/sbin/visudo', '-c', '-f', candidate], check=True)
    finally:
        os.unlink(candidate)
    if not re.fullmatch(r'[a-zA-Z0-9-]+', server_name) or not share or '/' in share or '\n' in share:
        raise ValueError('Nombre de servidor o recurso inválido')
    maintenance = json.dumps({'server_hosts': [address, server_name, server_name+'.local',
                                              server_name+'._smb._tcp.local'], 'share': share}).encode()
    destinations = {
        LIBEXEC/'fumetaos-time-machine-maintenance': ((SOURCE/'fumetaos-time-machine-maintenance').read_bytes(), 0o755),
        LIBEXEC/'fumetaos-time-machine-maintenance.json': (maintenance, 0o644),
        LIBEXEC/'fumetaos-time-machine-guard': ((SOURCE/'fumetaos-time-machine-guard').read_bytes(), 0o755),
        LIBEXEC/'fumetaos-time-machine-ssh': ((SOURCE/'fumetaos-time-machine-ssh').read_bytes(), 0o755),
        PLIST: ((SOURCE/PLIST.name).read_bytes(), 0o644),
        RULE: (rule, 0o440),
    }
    old = {}
    for p in destinations:
        if p.is_symlink():
            raise ValueError('Destino enlazado: ' + str(p))
        old[p] = (p.read_bytes(), stat.S_IMODE(p.stat().st_mode)) if p.exists() else None
    loaded = subprocess.run(['/bin/launchctl', 'print', 'system/'+LABEL], capture_output=True).returncode == 0
    try:
        for p, (data, mode) in destinations.items():
            atomic(p, data, mode)
        subprocess.run(['/usr/sbin/visudo', '-c'], check=True)
        # Reload only the watchdog; this does not pause or start a backup.
        if loaded:
            subprocess.run(['/bin/launchctl', 'bootout', 'system/'+LABEL], check=True)
        subprocess.run(['/bin/launchctl', 'bootstrap', 'system', str(PLIST)], check=True)
        options = f'from="{address}",restrict,command="/usr/local/libexec/fumetaos-time-machine-ssh"'
        def demote():
            os.initgroups(user, account.pw_gid)
            os.setgid(account.pw_gid)
            os.setuid(account.pw_uid)
        subprocess.run([sys.executable, '-I', '-c', KEY_WRITER,
                        json.dumps([account.pw_dir, key, options])], preexec_fn=demote, check=True)
    except BaseException:
        subprocess.run(['/bin/launchctl', 'bootout', 'system/'+LABEL], capture_output=True)
        for p, value in old.items():
            if value is None:
                p.unlink(missing_ok=True)
            else:
                atomic(p, *value)
        if loaded:
            subprocess.run(['/bin/launchctl', 'bootstrap', 'system', str(PLIST)], check=True)
        raise
    print('Mac preparado: clave limitada, sudo restringido y recuperación local cargada.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mac-user', required=True)
    parser.add_argument('--server-address', required=True)
    parser.add_argument('--server-name', default='server')
    parser.add_argument('--share', default='Time Machine WD')
    parser.add_argument('--public-key', type=Path, required=True)
    args = parser.parse_args()
    try:
        if sys.platform != 'darwin' or os.geteuid() != 0:
            raise ValueError('Ejecutar con administrador en macOS')
        if not re.fullmatch(r'[a-z_][a-z0-9_-]*', args.mac_user):
            raise ValueError('Usuario inválido')
        install(args.mac_user, args.server_address, args.public_key, args.server_name, args.share)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        sys.exit(20)
