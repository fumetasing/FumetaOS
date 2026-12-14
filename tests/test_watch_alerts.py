import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('watch_alerts', Path(__file__).resolve().parents[1] / 'core/watch-alerts.py')
alerts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(alerts)


class AlertsTests(unittest.TestCase):
    def test_persistent_failure_once_and_rearm(self):
        state, messages = {}, []
        for _ in range(5):
            alerts.process(state, {'apps': (20, 'fallo')}, messages.append)
        self.assertEqual(len(messages), 1)
        alerts.process(state, {'apps': (0, '')}, messages.append)
        self.assertEqual(len(messages), 1)
        for _ in range(2):
            alerts.process(state, {'apps': (20, 'otro fallo')}, messages.append)
        self.assertEqual(len(messages), 2)

    def test_transient_and_healthy_are_silent(self):
        state, messages = {}, []
        alerts.process(state, {'apps': (20, 'transitorio')}, messages.append)
        alerts.process(state, {'apps': (0, '')}, messages.append)
        self.assertFalse(messages)

    def test_failed_delivery_retried(self):
        state = {}
        alerts.process(state, {'reboot': (10, 'reinicio')}, lambda _: None)
        def fail(_):
            raise RuntimeError('envío fallido')
        with self.assertRaises(RuntimeError):
            alerts.process(state, {'reboot': (10, 'reinicio')}, fail)
        messages = []
        alerts.process(state, {'reboot': (10, 'reinicio')}, messages.append)
        self.assertEqual(len(messages), 1)

    def test_maintenance_skips_checks_without_clearing_failures(self):
        class Result:
            returncode = 0
            stdout = 'activating\n'
        with patch.object(alerts, 'execute', return_value=Result()) as run:
            self.assertEqual(alerts.collect(Path('/opt/fumetaos')), {})
            self.assertEqual(run.call_count, 1)
        state = {'apps': {'code': 20, 'count': 2, 'sent': True}}
        alerts.process(state, {}, lambda _: self.fail('unexpected message'))
        self.assertTrue(state['apps']['sent'])

    def test_heartbeat_only_healthy_once_per_day(self):
        state, messages = {}, []
        for _ in range(2):
            self.assertTrue(alerts.heartbeat(state, {'apps': (0, '')}, messages.append, '2026-12-14'))
        self.assertEqual(messages, ['🟢 Todo Ok!'])
        self.assertTrue(alerts.heartbeat(state, {'apps': (0, '')}, messages.append, '2026-12-15'))
        self.assertEqual(messages, ['🟢 Todo Ok!', '🟢 Todo Ok!'])

    def test_heartbeat_warns_on_failure_or_maintenance(self):
        for results in ({}, {'apps': (20, 'fallo')}, {'reboot': (10, 'reinicio')}):
            messages = []
            self.assertFalse(alerts.heartbeat({}, results, messages.append, '2026-12-14'))
            self.assertEqual(len(messages), 1)
            self.assertIn('No puedo confirmar', messages[0])

    def test_heartbeat_delivery_failure_does_not_acknowledge(self):
        state = {}
        def fail(_):
            raise RuntimeError('Telegram')
        with self.assertRaises(RuntimeError):
            alerts.heartbeat(state, {'apps': (0, '')}, fail, '2026-12-14')
        self.assertNotIn('_heartbeat_day', state)

    def test_duplicate_chain_alerts_are_coalesced(self):
        results={'backups':(20,'Copia local fallida'),'nightly':(20,'Falló: Copia local'),
                 'fumetaos-nightly.service':(20,'fallo'),'fumetaos-backup.service':(20,'fallo')}
        grouped=alerts.coalesce(results)
        self.assertEqual([k for k,v in grouped.items() if v[0]],['backups'])

    def test_unrelated_chain_error_is_not_hidden(self):
        grouped=alerts.coalesce({'backups':(20,'fallo'),'nightly':(20,'Falló: Actualización de Ubuntu')})
        self.assertEqual(grouped['nightly'][0],20)

    def test_no_smart_module(self):
        self.assertNotIn('smart', alerts.MODULES)


if __name__ == '__main__':
    unittest.main()
