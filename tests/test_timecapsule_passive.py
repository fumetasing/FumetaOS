import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / 'bin/fumetaos-timecapsule-watch').read_text().split('\ncase "${1:-}" in\n')[0]


class TimeCapsulePassiveTests(unittest.TestCase):
    def run_scenario(self, mode):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            source = path / 'watch.sh'
            source.write_text(SCRIPT)
            shell = r'''
source "$1"
mode="$2"
findmnt() {
  if [[ "$*" == *"/TimeCapsule"* && "$*" == *" -N "* && "$mode" == stale ]]; then
    echo '//192.168.1.2/Data cifs 0:99'
  else
    echo '//192.168.1.2/Data cifs 0:62'
  fi
}
timeout() {
  [[ "$*" == *'/dev/tcp/192.168.1.2/445'* ]] || return 99
  [[ "$mode" != offline ]]
}
ss() { echo '0 0 192.168.1.3:12345 192.168.1.2:445'; }
docker() { echo 123; }
validar_lectura() { echo 'REAL_READ'; [[ "$mode" != offline ]]; }
validar_jellyfin() { echo 'JELLYFIN_READ'; [[ "$mode" != stale ]]; }
recuperar_smb() { echo 'RECOVER_SMB'; return 1; }
reiniciar_jellyfin() { echo 'RESTART_JELLYFIN'; return 1; }
recuperar
'''
            return subprocess.run(['bash', '-c', shell, '_', str(source), mode], capture_output=True, text=True)
    def test_healthy_does_not_read_files(self):
        result = self.run_scenario('healthy')
        self.assertEqual(result.returncode, 0)
        self.assertNotIn('REAL_READ', result.stdout)
        self.assertNotIn('RESTART', result.stdout)
    def test_disconnected_confirms_real_read_before_recovery(self):
        result = self.run_scenario('offline')
        self.assertEqual(result.returncode, 20)
        self.assertIn('REAL_READ', result.stdout)
        self.assertIn('RECOVER_SMB', result.stdout)
    def test_stale_jellyfin_mount_only_recovers_jellyfin(self):
        result = self.run_scenario('stale')
        self.assertEqual(result.returncode, 20)
        self.assertIn('JELLYFIN_READ', result.stdout)
        self.assertIn('RESTART_JELLYFIN', result.stdout)
        self.assertNotIn('RECOVER_SMB', result.stdout)
