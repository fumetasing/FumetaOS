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
        self.assertEqual(c.actions[-2:], [('firewall', False), ('upnp', False)])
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

    def test_normal_pass_does_not_wait_or_retry(self):
        c = FakeController([{'status': 4, 'leftUntilDone': 100}])
        stopped = mock.Mock()
        self.assertFalse(c.step_with_retry(stopped))
        stopped.wait.assert_not_called()
        self.assertEqual(c.actions, [('firewall', True), ('upnp', True)])

    def test_rpc_timeout_during_completion_closes_and_recovers(self):
        c = FakeController(enabled=True)
        c.firewall = True
        c.last = True
        rpc = c.rpc
        attempts = 0

        def delayed_rpc(method, arguments=None):
            nonlocal attempts
            if method == 'torrent-get':
                attempts += 1
                if attempts == 1:
                    raise ports.RpcTimeout('temporary move')
            return rpc(method, arguments)

        c.rpc = delayed_rpc
        stopped = mock.Mock()
        stopped.wait.return_value = False
        self.assertTrue(c.step_with_retry(stopped))
        self.assertEqual(attempts, 2)
        self.assertEqual(c.actions, [('firewall', False), ('upnp', False)])
        stopped.wait.assert_called_once_with(ports.RPC_RETRY_DELAY)
        self.assertFalse(c.enabled)

    def test_timeout_during_active_download_reopens_only_after_fresh_state(self):
        c = FakeController([{'status': 4, 'leftUntilDone': 100}], enabled=True)
        c.firewall = True
        rpc = c.rpc
        attempts = 0

        def delayed_rpc(method, arguments=None):
            nonlocal attempts
            if method == 'torrent-get':
                attempts += 1
                if attempts == 1:
                    raise ports.RpcTimeout('temporary RPC failure')
                self.assertFalse(c.firewall)
            return rpc(method, arguments)

        c.rpc = delayed_rpc
        stopped = mock.Mock()
        stopped.wait.return_value = False
        self.assertTrue(c.step_with_retry(stopped))
        self.assertEqual(c.actions, [('firewall', False), ('upnp', False),
                                     ('firewall', True), ('upnp', True)])

    def test_rpc_timeout_on_mapping_close_retries_with_firewall_closed(self):
        c = FakeController(enabled=True)
        c.firewall = True
        rpc = c.rpc
        attempts = 0
        mapping_attempts = 0

        def delayed_rpc(method, arguments=None):
            nonlocal attempts, mapping_attempts
            if method == 'torrent-get':
                attempts += 1
                if attempts == 1:
                    raise ports.RpcTimeout('temporary move')
                self.assertFalse(c.firewall)
            if method == 'session-set':
                mapping_attempts += 1
                if mapping_attempts == 1:
                    raise ports.RpcTimeout('still moving')
            return rpc(method, arguments)

        c.rpc = delayed_rpc
        stopped = mock.Mock()
        stopped.wait.return_value = False
        self.assertTrue(c.step_with_retry(stopped))
        self.assertEqual(c.actions, [('firewall', False), ('upnp', False)])
        self.assertFalse(c.enabled)

    def test_persistent_timeout_is_not_reported_as_success(self):
        c = FakeController(enabled=True)
        c.firewall = True
        c.rpc = mock.Mock(side_effect=ports.RpcTimeout('still unavailable'))
        stopped = mock.Mock()
        stopped.wait.return_value = False
        with self.assertRaises(ports.RpcTimeout):
            c.step_with_retry(stopped)
        self.assertEqual(c.actions, [('firewall', False)])
        self.assertEqual(c.rpc.call_count, 3)  # initial query, close, one retry

    def test_firewall_failure_during_timeout_is_not_hidden(self):
        c = FakeController(enabled=True)
        c.rpc = mock.Mock(side_effect=[ports.RpcTimeout('timeout'), {}])
        c.set_firewall = mock.Mock(side_effect=RuntimeError('UFW failed'))
        stopped = mock.Mock()
        with self.assertRaises(ports.CloseError):
            c.step_with_retry(stopped)
        stopped.wait.assert_not_called()
        self.assertEqual(c.rpc.call_count, 2)

    def test_non_timeout_rpc_errors_are_not_retried(self):
        c = FakeController()
        c.rpc = mock.Mock(side_effect=RuntimeError('RPC authentication failed'))
        stopped = mock.Mock()
        with self.assertRaisesRegex(RuntimeError, 'authentication'):
            c.step_with_retry(stopped)
        stopped.wait.assert_not_called()

    def test_shutdown_during_retry_does_not_reopen(self):
        c = FakeController(enabled=True)
        c.firewall = True
        c.rpc = mock.Mock(side_effect=[ports.RpcTimeout('timeout'), {}])
        stopped = mock.Mock()
        stopped.wait.return_value = True
        self.assertIsNone(c.step_with_retry(stopped))
        self.assertEqual(c.actions, [('firewall', False)])
        self.assertEqual(c.rpc.call_count, 2)

    def test_completion_closes_firewall_before_waiting_for_second_rpc(self):
        c = FakeController(enabled=True)
        c.firewall = True
        rpc = c.rpc

        def delayed_rpc(method, arguments=None):
            if method == 'session-get':
                self.assertFalse(c.firewall)
                raise ports.RpcTimeout('move blocks session query')
            return rpc(method, arguments)

        c.rpc = delayed_rpc
        with self.assertRaises(ports.RpcTimeout):
            c.step()
        self.assertEqual(c.actions, [('firewall', False)])

    def test_both_direct_and_wrapped_rpc_timeouts_are_classified(self):
        for error in (TimeoutError(), ports.urllib.error.URLError(TimeoutError())):
            with self.subTest(error=type(error).__name__):
                c = ports.Controller()
                c.auth = 'Basic dummy'
                c.opener.open = mock.Mock(side_effect=error)
                with self.assertRaises(ports.RpcTimeout):
                    c.rpc('torrent-get')

    def test_recovered_timeout_does_not_publish_a_failed_heartbeat(self):
        controller = mock.Mock()
        controller.step_with_retry.return_value = True
        stopped = mock.Mock()
        stopped.is_set.side_effect = [False, True]
        with mock.patch.object(ports, 'Controller', return_value=controller), \
             mock.patch.object(ports.threading, 'Event', return_value=stopped), \
             mock.patch.object(ports.signal, 'signal'), \
             mock.patch.object(ports, 'write_status') as status, \
             mock.patch.object(ports.sys, 'argv', ['transmission-ports.py']):
            ports.main()
        status.assert_called_once_with(True)

    def test_persistent_timeout_publishes_a_failed_heartbeat(self):
        controller = mock.Mock()
        controller.step_with_retry.side_effect = ports.RpcTimeout('persistent')
        stopped = mock.Mock()
        stopped.is_set.side_effect = [False, True]
        with mock.patch.object(ports, 'Controller', return_value=controller), \
             mock.patch.object(ports.threading, 'Event', return_value=stopped), \
             mock.patch.object(ports.signal, 'signal'), \
             mock.patch.object(ports, 'recovery_running', return_value=False), \
             mock.patch.object(ports, 'write_status') as status, \
             mock.patch.object(ports.sys, 'argv', ['transmission-ports.py']):
            ports.main()
        status.assert_called_once_with(False, False)
        self.assertEqual(controller.close.call_count, 2)
