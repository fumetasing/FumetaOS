import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class ReportPipeline(unittest.TestCase):
    def test_health_failure_is_not_reported_as_telegram_failure(self):
        self.check_pipeline(20, 0, 20, 'salud', 'telegram')

    def test_telegram_failure_remains_a_failure(self):
        self.check_pipeline(0, 1, 1, 'telegram', 'salud')

    def check_pipeline(self, health, telegram, expected, diagnostic, absent):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, body in {
                'fumetaos-health': f'echo informe; exit {health}',
                'fumetaos-report-format': 'cat',
                'telegram-notify': f'cat >/dev/null; exit {telegram}',
            }.items():
                file = root / name
                file.write_text('#!/bin/bash\n' + body + '\n')
                file.chmod(0o755)
            source = (Path(__file__).resolve().parents[1] / 'bin/fumetaos-report').read_text()
            script = root / 'report'
            script.write_text(source.replace('/opt/fumetaos/bin/', str(root) + '/'))
            shell = '/opt/homebrew/bin/bash' if Path('/opt/homebrew/bin/bash').exists() else '/bin/bash'
            result = subprocess.run([shell, str(script)], text=True, capture_output=True)
            self.assertEqual(result.returncode, expected)
            self.assertIn(f'informe: {diagnostic} terminó', result.stderr)
            self.assertNotIn(f'informe: {absent} terminó', result.stderr)


if __name__ == '__main__':
    unittest.main()
