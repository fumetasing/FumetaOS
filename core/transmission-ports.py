#!/usr/bin/python3
"""Open peer forwarding only while Transmission has active/queued downloads."""
import base64
import runpy
import json
import os
import pathlib
import signal
import subprocess
import sys
import threading
import tempfile
import time
import urllib.error
import urllib.request

NETWORK_HELPER = pathlib.Path(__file__).resolve().parents[1] / 'bin/fumetaos-network'

def peer_rule():
    c = runpy.run_path(str(NETWORK_HELPER))['load_config']()
    return ['allow', 'in', 'on', c['interface'], 'to', c['server_ipv4'], 'port', str(c['peer_port'])]

COMMENT = ['comment', 'FumetaOS Transmission host']
STATUS = pathlib.Path('/run/fumetaos-transmission-ports/status.json')
RPC_TIMEOUT = 8
RPC_RETRY_DELAY = 1
POLL_INTERVAL = 15


class RpcTimeout(RuntimeError):
    """The local daemon did not respond before the RPC deadline."""


class CloseError(RuntimeError):
    def __init__(self, firewall_error, rpc_error):
        super().__init__('No se ha confirmado el cierre completo')
        self.firewall_error = firewall_error
        self.rpc_error = rpc_error


def write_status(ok, planned=False):
    fd, name = tempfile.mkstemp(prefix='.status-', dir=STATUS.parent)
    try:
        os.fchmod(fd, 0o644)
        with os.fdopen(fd, 'w') as stream:
            json.dump({'ok': ok, 'planned': planned, 'checked_at': time.time()}, stream)
        os.replace(name, STATUS)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def recovery_running():
    try:
        state = subprocess.check_output(
            ['systemctl', 'show', 'fumetaos-recovery-backup.service',
             '-p', 'ActiveState', '--value'],
            text=True, stderr=subprocess.DEVNULL, timeout=5).strip()
        return state in ('active', 'activating', 'deactivating')
    except (OSError, subprocess.SubprocessError):
        return False


def needs_ports(torrents):
    return any(t['status'] in (3, 4) and
               (t['leftUntilDone'] > 0 or t.get('metadataPercentComplete', 1) < 1)
               for t in torrents)


class Controller:
    def __init__(self):
        self.token = ''
        self.auth = None
        self.firewall = None
        self.last = None
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def rpc(self, method, arguments=None):
        if self.auth is None:
            env = json.loads(subprocess.check_output(
                ['docker', 'inspect', '--format', '{{json .Config.Env}}', 'transmission'],
                text=True, timeout=10))
            env = dict(e.split('=', 1) for e in env)
            self.auth = 'Basic ' + base64.b64encode(
                (env.get('USER', '') + ':' + env.get('PASS', '')).encode()).decode()
        for _ in range(2):
            req = urllib.request.Request(
                'http://127.0.0.1:9091/transmission/rpc',
                data=json.dumps({'method': method, 'arguments': arguments or {}}).encode(),
                headers={'Authorization': self.auth, 'X-Transmission-Session-Id': self.token,
                         'Content-Type': 'application/json'})
            try:
                with self.opener.open(req, timeout=RPC_TIMEOUT) as res:
                    value = json.load(res)
                if value.get('result') != 'success':
                    raise RuntimeError('Transmission rechazó la consulta')
                return value['arguments']
            except urllib.error.HTTPError as error:
                if error.code == 409:
                    self.token = error.headers['X-Transmission-Session-Id']
                    continue
                if error.code == 401:
                    self.auth = None
                raise RuntimeError('No se pudo autenticar la consulta a Transmission') from None
            except TimeoutError:
                raise RpcTimeout('Transmission no respondió dentro del plazo RPC') from None
            except urllib.error.URLError as error:
                if isinstance(error.reason, TimeoutError):
                    raise RpcTimeout('Transmission no respondió dentro del plazo RPC') from None
                raise
        raise RuntimeError('No se pudo obtener la sesión de Transmission')

    def set_firewall(self, enabled, force=False):
        if self.firewall == enabled and not force:
            return
        existing = subprocess.check_output(['ufw', 'show', 'added'], text=True, timeout=10)
        errors = []
        for proto in ('tcp', 'udp'):
            if not enabled and not any('51413' in line and 'proto ' + proto in line
                                       and 'FumetaOS Transmission host' in line
                                       for line in existing.splitlines()):
                continue
            rule = peer_rule() + ['proto', proto] + COMMENT
            args = ['ufw'] + (rule if enabled else ['--force', 'delete'] + rule)
            try:
                result = subprocess.run(args, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, timeout=20)
                if result.returncode:
                    raise RuntimeError('No se pudo cambiar el puerto en UFW')
            except (OSError, subprocess.SubprocessError, RuntimeError) as error:
                errors.append(error)
                if enabled:
                    break
        if errors:
            raise RuntimeError('No se completaron todas las reglas de UFW') from errors[0]
        self.firewall = enabled

    def apply(self, enabled):
        # Never wait for another RPC to close UFW once downloads are known to
        # be finished. The local firewall must be closed even if UPnP stalls.
        self.set_firewall(enabled)
        session = self.rpc('session-get')
        if bool(session['port-forwarding-enabled']) != enabled:
            self.rpc('session-set', {'port-forwarding-enabled': enabled})
        if self.last != enabled:
            print('Puertos abiertos: descarga pendiente.' if enabled else
                  'Puertos cerrados: ninguna descarga activa o pendiente.', flush=True)
            self.last = enabled

    def close(self):
        # Firewall first: protect the host even if the RPC is unavailable.
        firewall_error = rpc_error = None
        try:
            self.set_firewall(False, force=True)
        except Exception as error:
            firewall_error = error
        # Always try UPnP as well, even when a firewall command fails.
        try:
            self.rpc('session-set', {'port-forwarding-enabled': False})
        except Exception as error:
            rpc_error = error
        if firewall_error or rpc_error:
            raise CloseError(firewall_error, rpc_error) from (firewall_error or rpc_error)

    def step(self):
        result = self.rpc('torrent-get', {'fields': [
            'status', 'leftUntilDone', 'metadataPercentComplete']})
        self.apply(needs_ports(result['torrents']))

    def step_with_retry(self, stopped):
        """Retry one transient RPC timeout without ever leaving UFW open.

        Transmission can briefly stop answering RPC while moving completed
        files between filesystems. Fail closed as before, then immediately
        obtain a fresh torrent state. A persistent timeout, authentication
        failure or unconfirmed firewall closure remains an actual error.
        Returns True for a recovered timeout, False for a normal pass, or
        None if shutdown was requested during the retry delay.
        """
        try:
            self.step()
            return False
        except RpcTimeout:
            try:
                self.close()
            except CloseError as error:
                # Only a transient UPnP RPC timeout may be retried after UFW
                # has been confirmed closed. Never mask a firewall failure.
                if error.firewall_error is not None or not isinstance(error.rpc_error, RpcTimeout):
                    raise
            if stopped.wait(RPC_RETRY_DELAY):
                return None
            self.step()
            return True


def main():
    controller = Controller()
    if '--close' in sys.argv:
        controller.close()
        return
    stopped = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stopped.set())
    last_error = None
    try:
        while not stopped.is_set():
            try:
                recovered = controller.step_with_retry(stopped)
                if recovered is None:
                    break
                write_status(True)
                if recovered:
                    print('Respuesta RPC recuperada tras reintento; estado de puertos confirmado.', flush=True)
                last_error = None
            except Exception as error:
                try:
                    controller.close()
                except Exception:
                    pass
                planned = recovery_running()
                write_status(False, planned)
                message = 'recovery' if planned else type(error).__name__
                if message != last_error:
                    if planned:
                        print('Copia de recuperación en curso; se intenta mantener los puertos cerrados.',
                              flush=True)
                    else:
                        print('Error consultando Transmission; se intenta cerrar el puerto. ' + message,
                              flush=True)
                last_error = message
            stopped.wait(POLL_INTERVAL)
    finally:
        controller.close()


if __name__ == '__main__':
    main()
