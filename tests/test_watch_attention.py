import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('watch_attention', Path(__file__).resolve().parents[1] / 'core/watch-attention.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class WatchAttentionTests(unittest.TestCase):
    def test_persistent_fault_not_repeated_and_resets(self):
        state = {}
        self.assertFalse(m.observe(state, 'security', 20, 'problem'))
        self.assertTrue(m.observe(state, 'security', 20, 'problem'))
        state['security']['sent'] = True
        self.assertFalse(m.observe(state, 'security', 20, 'problem'))
        self.assertFalse(m.observe(state, 'security', 0, 'ok'))
        self.assertFalse(m.observe(state, 'security', 20, 'problem'))
        self.assertTrue(m.observe(state, 'security', 20, 'problem'))

    def test_failed_delivery_can_retry(self):
        state = {}
        self.assertTrue(m.observe(state, 'updates', 10, 'update', immediate=True))
        self.assertTrue(m.observe(state, 'updates', 10, 'update', immediate=True))

    def test_running_nightly_not_an_incident(self):
        self.assertEqual(m.assess('nightly', 10, '🟡 Cadena nocturna en curso desde hoy'), 0)
        self.assertEqual(m.assess('nightly', 20, '🔴 error'), 20)
        self.assertEqual(m.assess('units', 0, 'failed.service'), 20)
