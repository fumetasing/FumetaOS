import datetime
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class HistoryHardeningTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.log = self.folder / 'history.log'
        self.script = self.folder / 'history'
        self.script.write_text((ROOT / 'bin/fumetaos-history').read_text().replace(
            'DATA_DIR="/opt/fumetaos/data"', f'DATA_DIR="{self.folder}"'))

    def clean(self):
        return subprocess.run(['bash', str(self.script), 'clean'], capture_output=True, text=True)

    def test_retention_boundary_unknown_lines_and_permissions(self):
        today = datetime.date.today()
        cutoff = today - datetime.timedelta(days=90)
        lines = [str(cutoff - datetime.timedelta(days=1)) + ' 00:00:00 CPU=1\n',
                 str(cutoff) + ' 00:00:00 CPU=2\n', str(today) + ' 00:00:00 CPU=3\n',
                 'unknown record retained\n']
        self.log.write_text(''.join(lines))
        self.log.chmod(0o640)
        result = self.clean()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.log.read_text(), ''.join(lines[1:]))
        self.assertEqual(self.log.stat().st_mode & 0o777, 0o640)
        self.assertFalse(list(self.folder.glob('.history-clean.*')))

    def test_all_expired_records_produce_valid_empty_file(self):
        self.log.write_text('2000-01-01 00:00:00 CPU=1\n')
        self.assertEqual(self.clean().returncode, 0)
        self.assertEqual(self.log.read_text(), '')

    def test_symlink_is_rejected_without_touching_target(self):
        target = self.folder / 'target'
        target.write_text('2000-01-01 private\n')
        self.log.symlink_to(target)
        self.assertNotEqual(self.clean().returncode, 0)
        self.assertEqual(target.read_text(), '2000-01-01 private\n')

    def test_history_dispatch_forwards_subcommand(self):
        project = self.folder / 'project'
        (project / 'bin').mkdir(parents=True)
        (project / 'core').mkdir()
        (project / 'core/common.sh').write_text('BIN_DIR="$(dirname "$SCRIPT_PATH")"\n')
        (project / 'bin/fumetaos').write_bytes((ROOT / 'bin/fumetaos').read_bytes())
        helper = project / 'bin/fumetaos-history'
        helper.write_text('#!/bin/bash\nprintf "%s\\n" "$@"\n')
        helper.chmod(0o755)
        p = subprocess.run(['bash', str(project / 'bin/fumetaos'), 'history', 'week'],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.strip(), 'week')

    def test_clean_waits_for_record_lock(self):
        import fcntl
        self.log.write_text('2000-01-01 old\n')
        with open(self.folder / '.history.lock', 'w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            p = subprocess.Popen(['bash', str(self.script), 'clean'],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                with self.assertRaises(subprocess.TimeoutExpired):
                    p.wait(timeout=0.15)
                self.assertEqual(self.log.read_text(), '2000-01-01 old\n')
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)
                out, err = p.communicate(timeout=5)
            self.assertEqual(p.returncode, 0, err)


class VerificationStampTest(unittest.TestCase):
    def test_missing_stamp_is_due_on_non_monday(self):
        with tempfile.TemporaryDirectory() as d:
            p = subprocess.run(['bash', '-c',
                'source "$1/bin/fumetaos-nightly"; START_DAY=3; VERIFY_STAMP="$2/missing"; verify_due',
                '_', str(ROOT), d], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
