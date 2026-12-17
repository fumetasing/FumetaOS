import base64
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('macinstall',ROOT/'install/macos-time-machine.py')
M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)


class MacInstallerTests(unittest.TestCase):
    def test_key_writer_restricts_only_matching_key_and_preserves_others(self):
        with tempfile.TemporaryDirectory() as folder:
            home=Path(folder);ssh=home/'.ssh';ssh.mkdir()
            key='ssh-ed25519 '+base64.b64encode(b'fixture-public-key').decode()
            (ssh/'authorized_keys').write_text('# comment\nssh-ed25519 b3RoZXI= other\n'+key+' old\n')
            options='from="192.168.1.3",restrict,command="/usr/local/libexec/fumetaos-time-machine-ssh"'
            args=[sys.executable,'-I','-c',M.KEY_WRITER,json.dumps([folder,key,options])]
            subprocess.run(args,check=True);subprocess.run(args,check=True)
            result=(ssh/'authorized_keys').read_text()
            self.assertIn('# comment\n',result)
            self.assertIn('ssh-ed25519 b3RoZXI= other\n',result)
            self.assertEqual(result.count(options),1)
            self.assertNotIn(' old',result)
            self.assertEqual((ssh/'authorized_keys').stat().st_mode&0o777,0o600)

    def test_key_writer_rejects_symlink_without_modifying_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            home=Path(folder);(home/'.ssh').mkdir();target=home/'target';target.write_text('unchanged')
            (home/'.ssh/authorized_keys').symlink_to(target)
            result=subprocess.run([sys.executable,'-I','-c',M.KEY_WRITER,json.dumps([folder,'ssh-ed25519 ZmFrZQ==','restrict'])],capture_output=True)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(target.read_text(),'unchanged')

    def test_install_builds_rule_loads_watchdog_and_limits_key(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);lib=base/'lib';lib.mkdir();pl=base/(M.LABEL+'.plist');rule=base/'sudoers'
            key=base/'key';key.write_text('ssh-ed25519 '+base64.b64encode(b'public-fixture').decode())
            account=Mock(pw_uid=501,pw_gid=20,pw_dir='/Users/test')
            calls=[]
            def run(args,**kw):calls.append(args);return Mock(returncode=1 if args[1:2]==['print'] else 0)
            with patch.object(M,'LIBEXEC',lib),patch.object(M,'PLIST',pl),patch.object(M,'RULE',rule),patch.object(M,'trusted_directory'),patch.object(M.pwd,'getpwnam',return_value=account),patch.object(M.subprocess,'run',side_effect=run):
                M.install('test','192.168.1.3',key)
            self.assertIn('NOPASSWD',rule.read_text())
            self.assertNotIn(' ALL\n',rule.read_text())
            self.assertTrue(any(c[1:3]==['bootstrap','system'] for c in calls))
            self.assertIn('restrict',calls[-1][-1])

    def test_failure_restores_previous_protected_files(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);lib=base/'lib';lib.mkdir();pl=base/(M.LABEL+'.plist');rule=base/'sudoers'
            key=base/'key';key.write_text('ssh-ed25519 '+base64.b64encode(b'public-fixture').decode())
            guard=lib/'fumetaos-time-machine-guard';guard.write_text('old guard')
            account=Mock(pw_uid=501,pw_gid=20,pw_dir='/Users/test')
            def run(args,**kw):
                if 'bootstrap' in args:raise subprocess.CalledProcessError(1,args)
                return Mock(returncode=1 if args[1:2]==['print'] else 0)
            with patch.object(M,'LIBEXEC',lib),patch.object(M,'PLIST',pl),patch.object(M,'RULE',rule),patch.object(M,'trusted_directory'),patch.object(M.pwd,'getpwnam',return_value=account),patch.object(M.subprocess,'run',side_effect=run):
                with self.assertRaises(subprocess.CalledProcessError):M.install('test','192.168.1.3',key)
            self.assertEqual(guard.read_text(),'old guard')
            self.assertFalse(pl.exists());self.assertFalse(rule.exists())
