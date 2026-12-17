import importlib.util
import os
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('migration',ROOT/'core/migrate-runtime.py')
M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)


@unittest.skipUnless(sys.platform=='linux','renameat2 requires Linux')
class MigrationTests(unittest.TestCase):
    def fixture(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        root=Path(tmp.name);base=root/'runtime';project=root/'project'
        base.mkdir(mode=0o755);project.mkdir()
        for name in M.DIRECTORIES:
            (project/name).mkdir()
            (project/name/'file').write_bytes(b'private' if name=='config' else b'old code')
            (project/name/'file').chmod(0o640 if name=='config' else 0o755)
            (base/name).symlink_to(project/name)
        (project/'VERSION').write_text('2.4.74\n');(base/'VERSION').symlink_to(project/'VERSION')
        return base,project

    def test_detaches_legacy_layout_preserving_private_bytes_and_project(self):
        base,project=self.fixture()
        M.migrate(base,owner=os.getuid())
        for name in M.DIRECTORIES:
            self.assertFalse((base/name).is_symlink())
            self.assertEqual((base/name/'file').read_bytes(),(project/name/'file').read_bytes())
            (base/name/'file').write_bytes(b'new')
            self.assertNotEqual((project/name/'file').read_bytes(),b'new')
        self.assertFalse((base/'VERSION').is_symlink())
        self.assertEqual((project/'VERSION').read_text(),'2.4.74\n')
        self.assertEqual(list(base.glob('.runtime-migration-*')),[])

    def test_mid_exchange_failure_restores_all_links(self):
        base,project=self.fixture();original=M.exchange;calls=[0]
        def exchange(left,right):
            calls[0]+=1
            if calls[0]==3:raise OSError('injected')
            original(left,right)
        with patch.object(M,'exchange',side_effect=exchange):
            with self.assertRaises(OSError):M.migrate(base,owner=os.getuid())
        self.assertTrue(all((base/name).is_symlink() for name in M.DIRECTORIES))
        self.assertEqual(list(base.glob('.runtime-migration-*')),[])

    def test_internal_links_abort_before_first_exchange(self):
        base,project=self.fixture()
        (project/'core/link').symlink_to(project/'VERSION')
        with self.assertRaises(ValueError):M.migrate(base,owner=os.getuid())
        self.assertTrue(all((base/name).is_symlink() for name in M.DIRECTORIES))

    def test_updater_staging_and_exchange_accept_converted_legacy_paths(self):
        base,project=self.fixture()
        package=base/'install/package';package.mkdir(parents=True)
        for name in ('bin','core','modules'):
            (package/name).mkdir();(package/name/'file').write_bytes(b'updated')
        M.migrate(base,owner=os.getuid())
        command='''
source "$1"
BASE="$2"
PACKAGE="$BASE/install/package"
TEMPORAL=$(mktemp -d "$BASE/.update.XXXXXXXX")
cp -- "$3" "$TEMPORAL/package-path-exchange.py"
preparar_directorios
sustituir_directorios
rm -rf -- "$TEMPORAL"
'''
        result=subprocess.run(['bash','-c',command,'_',str(ROOT/'install/update.sh'),str(base),str(ROOT/'core/package-path-exchange.py')],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        for name in ('bin','core','modules'):
            self.assertEqual((base/name/'file').read_bytes(),b'updated')
            self.assertEqual((project/name/'file').read_bytes(),b'old code')
