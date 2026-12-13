import contextlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
M = runpy.run_path(str(ROOT / 'bin/fumetaos-nightly-time-machine'))
G = M['main'].__globals__
CONFIG = dict(mac_address='00:11:22:33:44:55', broadcast='192.168.1.255',
              mac_host='192.168.1.5', mac_user='macuser', local_user='server',
              identity='/home/server/.ssh/mac', interval_seconds=5, wait_seconds=3600)


class CoordinationTests(unittest.TestCase):
    def test_deadline_and_cadence(self):
        clock = [0]
        attempts = []
        def sleep(seconds):
            clock[0] += seconds
        def run(*args, **kwargs):
            attempts.append(clock[0])
            return Mock(returncode=255)
        with patch.object(G['time'], 'monotonic', lambda: clock[0]), \
             patch.object(G['time'], 'sleep', sleep), \
             patch.object(G['subprocess'], 'run', run), \
             patch.dict(G, wake=Mock()), contextlib.redirect_stdout(io.StringIO()), \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertFalse(M['wait_for_mac'](CONFIG))
        self.assertEqual(attempts, list(range(0, 3600, 5)))
        self.assertEqual(clock[0], 3600)

    def test_ready_stops_waiting(self):
        with patch.dict(G, wake=Mock()), patch.object(G['subprocess'], 'run', return_value=Mock(returncode=0)) as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(M['wait_for_mac'](CONFIG))
        self.assertEqual(run.call_count, 1)

    def test_magic_packet(self):
        with patch.object(G['socket'], 'socket') as sock:
            M['wake'](CONFIG)
        packet, destination = sock.return_value.__enter__.return_value.sendto.call_args.args
        self.assertEqual(packet, b'\xff'*6 + bytes.fromhex('001122334455')*16)
        self.assertEqual(destination, ('192.168.1.255', 9))

    def test_configuration_rejects_writable_or_symlink(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'config'
            path.write_text(json.dumps(CONFIG))
            path.chmod(0o666)
            with self.assertRaises(ValueError):
                M['load_config'](path)
            link = Path(folder)/'link'
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                M['load_config'](link)

    def test_invalid_mac_and_user(self):
        for key, value in [('mac_address', 'bad'), ('mac_user', '-option')]:
            path = Mock()
            path.lstat.return_value = Mock(st_mode=0o100600, st_uid=0)
            path.read_text.return_value = json.dumps(dict(CONFIG, **{key: value}))
            with self.assertRaises(ValueError):
                M['load_config'](path)

    def test_no_pause_if_unreachable_and_resume_does_not_wake(self):
        with patch.dict(G, CONFIG=Mock(), load_config=Mock(return_value=CONFIG), wait_for_mac=Mock(return_value=False)), patch.object(G['subprocess'], 'run', return_value=Mock(returncode=0)) as run:
            self.assertEqual(M['main'](['pause']), 1)
            run.assert_not_called()
            self.assertEqual(M['main'](['resume']), 0)
            self.assertEqual(run.call_count, 1)

    def test_installers_include_optional_configuration(self):
        for name in ('install.sh', 'update.sh'):
            content = (ROOT/'install'/name).read_text()
            self.assertIn('nightly-time-machine.json', content)
            self.assertIn('fumetaos-nightly-time-machine --check', content)
        dropin = (ROOT/'config/systemd/fumetaos-nightly.service.d/90-time-machine.conf').read_text()
        self.assertIn('ExecStartPre=', dropin)
        self.assertIn('ExecStopPost=', dropin)

class MacRecoveryTests(unittest.TestCase):
    def test_restore_previous_automatic_state(self):
        import os
        import subprocess
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            state = base/'state'
            calls = base/'calls'
            config = base/'config'
            config.write_text('MAC_USER=test\nSERVER_KEY=/unused\nSERVER_USER=server\nSERVER_HOST=192.168.1.3\n')
            mock = base/'mock'
            mock.write_text('#!/bin/bash\ncase "$1" in\nstat) echo 0:600 ;;\ndefaults) echo "${MOCK_ENABLED:-1}" ;;\ntmutil) echo "$2" >> "' + str(calls) + '"; if [ "$2" = status ]; then echo "Running = 0;"; fi ;;\nsudo) echo "${MOCK_SERVER:-inactive}" ;;\nesac\n')
            mock.chmod(0o755)
            source = (ROOT/'config/macos/fumetaos-time-machine-guard').read_text()
            source = source.replace('/etc/fumetaos-time-machine.conf', str(config)).replace('/var/db/fumetaos-time-machine-pause', str(state))
            for command in ('tmutil', 'defaults', 'sudo'):
                source = source.replace('/usr/bin/' + command, str(mock) + ' ' + command)
            source = source.replace("stat -f '%u:%Lp'", str(mock)+' stat').replace('logger -t fumetaos-timemachine', ':')
            script = base/'guard'
            script.write_text(source)
            def run(action, **env):
                subprocess.run(['/bin/bash', str(script), action], env=dict(os.environ, **env), check=True)
            run('pause'); run('resume')
            self.assertIn('enable', calls.read_text().splitlines())
            calls.write_text('')
            run('pause', MOCK_ENABLED='0'); run('resume')
            self.assertNotIn('enable', calls.read_text().splitlines())
            state.write_text('1 1\n')
            run('watchdog', MOCK_SERVER='active')
            self.assertTrue(state.exists())
            run('watchdog')
            self.assertFalse(state.exists())


if __name__ == '__main__':
    unittest.main()
