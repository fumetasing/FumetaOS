import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('watch_resources', Path(__file__).resolve().parents[1] / 'core/watch-resources.py')
watch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watch)


class ResourceWatchTests(unittest.TestCase):
    def test_wd_is_only_queried_during_nightly_smart(self):
        self.assertEqual(watch.smart_devices('/dev/sdb', '/dev/sda'), ('/dev/sdb', '/dev/sda'))
        self.assertEqual(watch.smart_devices('/dev/sdb', '/dev/sda', True), (watch.WD_USB,))

    def test_requested_thresholds(self):
        self.assertEqual([watch.disk_level(x) for x in (89, 90, 92, 93, 94, 100)],
                         ['ok', 'warning', 'warning', 'orange', 'error', 'error'])

    def test_no_repeated_alert_and_recovery(self):
        state, messages = {}, []
        notify = lambda *args: messages.append(args)
        for level in ('ok', 'warning', 'warning', 'orange', 'error', 'error', 'ok', 'ok'):
            watch.transition(state, 'disk', level, 'disk', 'usage', notify)
        self.assertEqual([x[0] for x in messages], ['warning', 'orange', 'error', 'recovery'])

    def test_failed_delivery_is_retried(self):
        state = {'disk': 'ok'}
        def fail(*args):
            raise RuntimeError('delivery failed')
        with self.assertRaises(RuntimeError):
            watch.transition(state, 'disk', 'error', '', '', fail)
        self.assertEqual(state['disk'], 'ok')

    def test_historical_errors_are_baseline_and_only_increases_alert(self):
        self.assertEqual(watch.smart_changes({}, {'187': 4}), {})
        self.assertEqual(watch.smart_changes({'187': 4}, {'187': 4}), {})
        self.assertEqual(watch.smart_changes({'187': 4}, {'187': 5}), {'187': (4, 5)})
        self.assertEqual(watch.smart_changes({'187': 4}, {'187': 0}), {})


if __name__ == '__main__':
    unittest.main()
