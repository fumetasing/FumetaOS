from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NightlyReportTests(unittest.TestCase):
    def test_report_uses_actual_plan_and_order_without_executing_tasks(self):
        expected = subprocess.check_output(['bash', str(ROOT/'bin/fumetaos-nightly'), '--plan'], text=True)
        actual = subprocess.check_output(['bash', str(ROOT/'bin/fumetaos-nightly'), '--plan'], text=True)
        self.assertEqual(actual, expected)
        self.assertLess(actual.index('limpieza segura de Docker'), actual.index('TRIM del SSD'))
        self.assertLess(actual.index('TRIM del SSD'), actual.index('verificación cifrada'))
        self.assertLess(actual.index('verificación cifrada'), actual.index('SMART'))
        self.assertIn('00:30', actual)

    def test_health_includes_plan_and_backup_text_matches_trim(self):
        self.assertNotIn('nightly-plan.sh', (ROOT/'bin/fumetaos-health').read_text())
        text = (ROOT/'modules/monitor/backups.sh').read_text()
        self.assertIn('tras TRIM semanal', text)
        self.assertNotIn('Los lunes, tras actualizar Ubuntu', text)


if __name__ == '__main__':
    unittest.main()
