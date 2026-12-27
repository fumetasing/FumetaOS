import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


mac = load('mac_maintenance', 'config/macos/fumetaos-time-machine-maintenance')
docker = load('docker_manual', 'bin/fumetaos-docker-manual')


class StabilityTests(unittest.TestCase):
    def test_smb_retries_a_transient_busy_mount(self):
        unmount = ['/usr/sbin/diskutil', 'unmount', '/target']
        busy = b'//u@server/Time%20Machine%20WD on /target (smbfs, nobrowse)'
        responses = [b'', subprocess.CalledProcessError(1, unmount), busy, b'', b'']
        with patch.object(mac, 'run', side_effect=responses) as run, patch.object(mac.time, 'sleep'):
            mac.unmount_destination('/target', {'server'}, 'Time Machine WD')
        self.assertEqual(sum(call.args[0] == unmount for call in run.call_args_list), 2)
        self.assertFalse(any('force' in call.args[0] for call in run.call_args_list))

    def test_smb_accepts_share_released_by_macos(self):
        unmount = ['/usr/sbin/diskutil', 'unmount', '/target']
        responses = [b'', subprocess.CalledProcessError(1, unmount), b'']
        with patch.object(mac, 'run', side_effect=responses) as run:
            mac.unmount_destination('/target', {'server'}, 'Time Machine WD')
        self.assertEqual(run.call_count, 3)

    def test_jellyfin_requires_four_successes_after_a_failure(self):
        item = {'Image': 'new', 'Id': 'container', 'State': {'StartedAt': 'start'}, 'RestartCount': 0}
        checks = [None, RuntimeError('not ready'), None, None, None, None]
        with patch.object(docker, 'inspect', return_value=item), \
             patch.object(docker, 'same_container_configuration'), \
             patch.object(docker, 'verify', side_effect=checks) as verify, \
             patch.object(docker.time, 'sleep'):
            self.assertEqual(docker.wait_for_update('jellyfin', 'jellyfin', {}, 'new'), item)
        self.assertEqual(verify.call_count, 6)

    def test_jellyfin_resets_when_container_restarts(self):
        first = {'Image': 'new', 'Id': 'container', 'State': {'StartedAt': 'first'}, 'RestartCount': 0}
        restarted = dict(first, State={'StartedAt': 'second'}, RestartCount=1)
        with patch.object(docker, 'inspect', side_effect=[first] * 2 + [restarted] * 4), \
             patch.object(docker, 'same_container_configuration'), \
             patch.object(docker, 'verify') as verify, patch.object(docker.time, 'sleep'):
            self.assertEqual(docker.wait_for_update('jellyfin', 'jellyfin', {}, 'new'), restarted)
        self.assertEqual(verify.call_count, 6)
