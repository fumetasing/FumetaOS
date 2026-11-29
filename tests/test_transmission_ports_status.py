import importlib.util
import json
import pathlib
import stat
import types
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location(
    'ports_status', pathlib.Path(__file__).resolve().parents[1] / 'core/transmission-ports-status.py')
status = importlib.util.module_from_spec(spec)
spec.loader.exec_module(status)


class ControllerStatusTests(unittest.TestCase):
    def path(self, value, uid=0, mode=0o644, symlink=False):
        path = mock.Mock()
        path.is_symlink.return_value = symlink
        path.stat.return_value = types.SimpleNamespace(st_uid=uid, st_mode=stat.S_IFREG | mode)
        path.read_text.return_value = json.dumps(value)
        return path

    def test_recent_success(self):
        self.assertTrue(status.check_status(self.path({'ok': True, 'checked_at': 990}), now=1000))

    def test_stale_future_and_invalid_timestamps_are_rejected(self):
        for stamp in [900, 1010, 'now', float('nan'), True]:
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                status.check_status(self.path({'ok': True, 'checked_at': stamp}), now=1000)

    def test_untrusted_owner_writable_file_and_symlink_are_rejected(self):
        for kwargs in [{'uid': 1000}, {'mode': 0o666}, {'symlink': True}]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                status.check_status(self.path({'ok': True, 'checked_at': 990}, **kwargs), now=1000)

    def test_alive_process_with_failed_iteration_is_not_healthy(self):
        with self.assertRaises(ValueError):
            status.check_status(self.path({'ok': False, 'checked_at': 990}), now=1000)

    def test_planned_interruption_is_explained_without_claiming_success(self):
        with self.assertRaisesRegex(ValueError, 'Copia de recuperación'):
            status.check_status(self.path({'ok': False, 'planned': True, 'checked_at': 990}), now=1000)
