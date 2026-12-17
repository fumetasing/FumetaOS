import importlib.util
import pathlib
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location(
    'transmission_ports', pathlib.Path(__file__).resolve().parents[1] / 'core/transmission-ports.py')
ports = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ports)


class FakeController(ports.Controller):
    def __init__(self, torrents=None, enabled=False):
        self.torrents = torrents or []
        self.enabled = enabled
        self.firewall = None
        self.last = None
        self.actions = []

    def rpc(self, method, arguments=None):
        if method == 'torrent-get':
            return {'torrents': self.torrents}
        if method == 'session-get':
            return {'port-forwarding-enabled': self.enabled}
        self.enabled = arguments['port-forwarding-enabled']
        self.actions.append(('upnp', self.enabled))
        return {}

    def set_firewall(self, enabled, force=False):
        if force or self.firewall != enabled:
            self.actions.append(('firewall', enabled))
        self.firewall = enabled


class PortLifecycleTests(unittest.TestCase):
    def setUp(self):
        patched = mock.patch.object(ports, 'peer_rule', return_value=['allow', 'in', 'on', 'br0', 'to', '192.168.1.3', 'port', '51413'])
        patched.start()
        self.addCleanup(patched.stop)

    def test_recovery_startup_is_a_planned_interruption(self):
        with mock.patch.object(ports.subprocess, 'check_output', return_value='activating\n'):
            self.assertTrue(ports.recovery_running())

    def test_finished_recovery_does_not_hide_a_real_error(self):
        with mock.patch.object(ports.subprocess, 'check_output', return_value='inactive\n'):
            self.assertFalse(ports.recovery_running())

    def test_unavailable_systemctl_does_not_hide_a_real_error(self):
        with mock.patch.object(ports.subprocess, 'check_output', side_effect=FileNotFoundError):
            self.assertFalse(ports.recovery_running())

    def test_complete_or_paused_does_not_open(self):
        for status, left in [(0, 100), (5, 0), (6, 0), (4, 0)]:
            self.assertFalse(ports.needs_ports([{'status': status, 'leftUntilDone': left}]))

    def test_queued_or_fetching_metadata_opens(self):
        self.assertTrue(ports.needs_ports([{'status': 3, 'leftUntilDone': 100}]))
        self.assertTrue(ports.needs_ports([
            {'status': 4, 'leftUntilDone': 0, 'metadataPercentComplete': 0.5}]))

    def test_download_finish_and_next_download(self):
        c = FakeController([{'status': 4, 'leftUntilDone': 100}])
        c.step()
        self.assertEqual(c.actions, [('firewall', True), ('upnp', True)])
        c.torrents = [{'status': 6, 'leftUntilDone': 0}]
        c.step()
        self.assertEqual(c.actions[-2:], [('upnp', False), ('firewall', False)])
        c.torrents = [{'status': 4, 'leftUntilDone': 10}]
        c.step()
        self.assertEqual(c.actions[-2:], [('firewall', True), ('upnp', True)])

    def test_completed_torrent_removal_keeps_closed(self):
        c = FakeController([], enabled=True)
        c.step()
        self.assertFalse(c.enabled)
        self.assertFalse(c.firewall)
        c.actions.clear()
        c.step()
        self.assertEqual(c.actions, [])

    def test_shutdown_closes_firewall_even_if_rpc_fails(self):
        c = FakeController()
        def fail(*args, **kwargs):
            raise RuntimeError('RPC unavailable')
        c.rpc = fail
        with self.assertRaises(RuntimeError):
            c.close()
        self.assertFalse(c.firewall)
        self.assertEqual(c.actions, [('firewall', False)])

    def test_firewall_failure_does_not_prevent_upnp_close(self):
        c = FakeController(enabled=True)
        c.set_firewall = mock.Mock(side_effect=RuntimeError('UFW failed'))
        with self.assertRaises(RuntimeError):
            c.close()
        self.assertFalse(c.enabled)
        self.assertIn(('upnp', False), c.actions)

    def test_both_protocols_are_attempted_when_first_close_fails(self):
        c = ports.Controller()
        existing = '\n'.join(
            'ufw allow port 51413 proto ' + proto + ' comment FumetaOS Transmission host'
            for proto in ('tcp', 'udp'))
        with mock.patch.object(ports.subprocess, 'check_output', return_value=existing), \
             mock.patch.object(ports.subprocess, 'run', side_effect=[
                 mock.Mock(returncode=1), mock.Mock(returncode=0)]) as command:
            with self.assertRaises(RuntimeError):
                c.set_firewall(False, force=True)
        self.assertEqual(command.call_count, 2)

    def test_timeout_on_first_protocol_does_not_prevent_second_close(self):
        c = ports.Controller()
        existing = '\n'.join(
            'ufw allow port 51413 proto ' + proto + ' comment FumetaOS Transmission host'
            for proto in ('tcp', 'udp'))
        with mock.patch.object(ports.subprocess, 'check_output', return_value=existing), \
             mock.patch.object(ports.subprocess, 'run', side_effect=[
                 ports.subprocess.TimeoutExpired('ufw', 20), mock.Mock(returncode=0)]) as command:
            with self.assertRaises(RuntimeError):
                c.set_firewall(False, force=True)
        self.assertEqual(command.call_count, 2)
