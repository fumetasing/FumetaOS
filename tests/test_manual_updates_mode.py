import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ManualModeTests(unittest.TestCase):
    def monitor(self, failure, automatic=False):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            status = folder/'status'
            now = int(time.time())
            status.write_text(f'version=1\nstart={now-120}\nend={now-60}\nresult=failed\nstep=Finalizada\nfailed={failure}\n')
            policy = folder/'docker-policy'
            if automatic:
                policy.write_text('{}')
            script = folder/'nightly.sh'
            script.write_text((ROOT/'modules/monitor/nightly.sh').read_text().replace(
                '/etc/fumetaos/docker-auto-update.json', str(policy)).replace(
                '/var/lib/fumetaos/docker-update-status.json', str(folder/'no-retry')))
            return subprocess.run(['bash', str(script)], env=dict(os.environ,
                FUMETAOS_NIGHTLY_STATUS_FILE=str(status)), text=True, capture_output=True)

    def test_retired_step_keeps_historical_failure_explicit(self):
        result=self.monitor('Actualización de aplicaciones Docker')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('falló',result.stdout)
        self.assertIn('retirada',result.stdout)
        self.assertNotIn('completada',result.stdout)

    def test_retirement_does_not_hide_backup_failure(self):
        result=self.monitor('Copia local; Actualización de aplicaciones Docker')
        self.assertEqual(result.returncode,20,result.stderr)

    def test_active_automatic_updates_keep_failure(self):
        result=self.monitor('Actualización de aplicaciones Docker',automatic=True)
        self.assertEqual(result.returncode,20,result.stderr)
