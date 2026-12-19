import contextlib
import importlib.util
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
NET = runpy.run_path(str(ROOT/'bin/fumetaos-network'))
TM = runpy.run_path(str(ROOT/'bin/fumetaos-nightly-time-machine'))
G = TM['guarded'].__globals__


class NetworkTests(unittest.TestCase):
    def path(self, **changes):
        c=dict(interface='br0', tailscale_interface='tailscale0', lan_ipv4='192.168.1.0/24',server_ipv4='192.168.1.3',peer_port=51413)
        c.update(changes)
        p=Mock();p.lstat.return_value=Mock(st_mode=0o100600,st_uid=0);p.read_text.return_value=json.dumps(c)
        return p

    def test_exit_node_does_not_change_configured_interface(self):
        self.assertEqual(NET['load_config'](self.path())['interface'],'br0')
        self.assertNotIn('route get', (ROOT/'bin/fumetaos-docker-firewall').read_text())

    def test_bad_owner_permissions_interface_or_address_are_rejected(self):
        for p in [self.path(interface='br0; id'),self.path(server_ipv4='10.1.2.3'),self.path(interface='tailscale0')]:
            with self.assertRaises(ValueError): NET['load_config'](p)
        p=self.path();p.lstat.return_value.st_uid=1000
        with self.assertRaises(ValueError):NET['load_config'](p)

    def test_ipv6_prefixes_are_scoped_to_lan(self):
        data=[{'addr_info':[{'family':'inet6','scope':'global','local':'2001:db8:abcd::1','prefixlen':64}]}]
        with patch.object(NET['subprocess'],'check_output',return_value=json.dumps(data)) as cmd:
            self.assertEqual(NET['lan6']({'interface':'br0'}),['2001:db8:abcd::/64','fe80::/10'])
            self.assertEqual(cmd.call_args.args[0][-1],'br0')


class CoordinationFailureTests(unittest.TestCase):
    def setUp(self):
        scoped=patch.dict(G,lease_session=contextlib.nullcontext)
        scoped.start();self.addCleanup(scoped.stop)

    unit='fumetaos-mac-backup.service'

    def test_unavailable_mac_never_starts_unsafe_copy(self):
        with patch.dict(G,wait_for_mac=Mock(return_value=False),remote=Mock(return_value=0)), patch.object(G['subprocess'],'Popen') as start:
            self.assertEqual(TM['guarded']({},self.unit),20);start.assert_not_called()

    def test_independent_copy_runs_when_mac_absent_if_explicitly_enabled(self):
        with patch.dict(G,wait_for_mac=Mock(return_value=False),remote=Mock()) as unused, patch.object(G['subprocess'],'run',return_value=Mock(returncode=0)) as run:
            self.assertEqual(TM['guarded']({'pause_required':False},self.unit),0)
            self.assertEqual(run.call_args.args[0],['/usr/bin/ionice','-c','3','/usr/bin/nice','-n','19',G['UNITS'][self.unit]])
            G['remote'].assert_not_called()

    def test_reachable_mac_with_failed_pause_still_fails(self):
        with patch.dict(G,wait_for_mac=Mock(return_value=True),remote=Mock(return_value=1)), patch.object(G['subprocess'],'Popen') as start:
            self.assertEqual(TM['guarded']({'pause_required':False},self.unit),20)
            start.assert_not_called()

    def test_lost_renewal_stops_copy_and_resumes(self):
        process=Mock();process.wait.side_effect=[subprocess.TimeoutExpired('start',30),0]
        remote=Mock(side_effect=[0,0,1,0])
        with patch.dict(G,wait_for_mac=Mock(return_value=True),remote=remote), patch.object(G['subprocess'],'Popen',return_value=process), patch.dict(G,stop_copy=Mock()) as globals_patch:
            self.assertEqual(TM['guarded']({},self.unit),20)
            G['stop_copy'].assert_called_once_with(process)
            self.assertEqual(remote.call_args.args[1],'resume')

    def test_resume_failure_prevents_success(self):
        remote=Mock(side_effect=[0,0,1]);process=Mock();process.wait.return_value=0
        with patch.dict(G,wait_for_mac=Mock(return_value=True),remote=remote),patch.object(G['subprocess'],'Popen',return_value=process):
            self.assertEqual(TM['guarded']({},self.unit),20)

    def test_arbitrary_unit_is_rejected(self):
        self.assertEqual(TM['guarded']({},'ssh.service'),64)

    def test_ssh_forced_command_rejects_shell_and_forwarding_attempts(self):
        import os
        for command in ['id','fumetaos-tm pause; id','/usr/bin/true','fumetaos-tm pause extra']:
            p=subprocess.run(['bash',str(ROOT/'config/macos/fumetaos-time-machine-ssh')],env=dict(os.environ,SSH_ORIGINAL_COMMAND=command),capture_output=True,text=True)
            self.assertEqual(p.returncode,64)


class TokenTests(unittest.TestCase):
    def test_token_not_present_in_curl_arguments_and_message_preserved(self):
        import os
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);config=base/'private';config.write_text('TELEGRAM_TOKEN=123:fake-token\nTELEGRAM_CHAT_ID=-456\n')
            script=base/'notify';script.write_text((ROOT/'bin/telegram-notify').read_text().replace('/opt/fumetaos/config/fumetaos.conf',str(config)))
            curl=base/'curl';curl.write_text('''#!/usr/bin/env python3
import os,sys,pathlib
p=pathlib.Path(os.environ['TEST_CAPTURE'])
p.joinpath('args').write_text(repr(sys.argv))
p.joinpath('config').write_text(sys.stdin.read())
p.joinpath('message').write_bytes(os.read(3,20000))
print('{"ok":true}')
''');curl.chmod(0o755)
            jq=base/'jq';jq.write_text('#!/bin/sh\ncat >/dev/null; exit 0\n');jq.chmod(0o755)
            result=subprocess.run(['bash',str(script)],input='Prueba 🌙\nSegunda línea\n',text=True,capture_output=True,env=dict(os.environ,PATH=str(base)+':'+os.environ['PATH'],TEST_CAPTURE=str(base)))
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertNotIn('fake-token',(base/'args').read_text())
            self.assertNotIn('Prueba',(base/'args').read_text())
            self.assertIn('123:fake-token',(base/'config').read_text())
            self.assertEqual((base/'message').read_text(),'Prueba 🌙\nSegunda línea\n')

class TokenDiagnosticsTests(unittest.TestCase):
    def test_curl_failure_has_diagnostics_without_credentials(self):
        import os
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder)
            config=base/'private';config.write_text('TELEGRAM_TOKEN=123:fake-token\nTELEGRAM_CHAT_ID=-456\n')
            script=base/'notify';script.write_text((ROOT/'bin/telegram-notify').read_text().replace('/opt/fumetaos/config/fumetaos.conf',str(config)))
            curl=base/'curl';curl.write_text('#!/bin/sh\ncat >/dev/null\necho "curl: (6) DNS failure https://api.telegram.org/bot123:fake-token/sendMessage chat=-456" >&2\nexit 6\n');curl.chmod(0o755)
            result=subprocess.run(['bash',str(script)],input='test',text=True,capture_output=True,env=dict(os.environ,PATH=str(base)+':'+os.environ['PATH']))
            self.assertEqual(result.returncode,1)
            self.assertIn('DNS failure',result.stderr)
            self.assertNotIn('fake-token',result.stderr+result.stdout)
            self.assertNotIn('-456',result.stderr+result.stdout)


class RuntimeProtectionTests(unittest.TestCase):
    def fixture(self):
        import os
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        base=Path(temporary.name)
        for name in ['bin','core','modules','apps','config','services','sudoers','install']:
            (base/name).mkdir();(base/name).chmod(0o755)
        (base/'bin/script').write_text('programa');(base/'bin/script').chmod(0o644)
        (base/'VERSION').write_text('2.4.90');(base/'VERSION').chmod(0o644)
        spec=importlib.util.spec_from_file_location('runtime',ROOT/'core/runtime-security.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        return base,module

    def test_writable_data_is_independent_from_executable_paths(self):
        import os
        base,m=self.fixture();(base/'data').mkdir();(base/'data').chmod(0o777)
        m.secure(base,owner=os.getuid())

    def test_writable_code_is_rejected(self):
        import os
        base,m=self.fixture();(base/'bin/script').chmod(0o666)
        with self.assertRaises(ValueError):m.secure(base,owner=os.getuid())

    def test_linked_code_is_rejected(self):
        import os
        base,m=self.fixture();(base/'bin/script').unlink();(base/'bin/script').symlink_to(base/'VERSION')
        with self.assertRaises(ValueError):m.secure(base,owner=os.getuid())

    def test_legacy_version_link_is_replaced_without_changing_project(self):
        import os
        base,m=self.fixture();original=base/'project-version';original.write_bytes(b'2.4.90\n')
        (base/'VERSION').unlink();(base/'VERSION').symlink_to(original)
        with self.assertRaises(ValueError):m.secure(base,owner=os.getuid())
        m.replace_metadata(base/'VERSION',b'2.4.90\n',uid=os.getuid(),gid=os.getgid())
        self.assertFalse((base/'VERSION').is_symlink())
        self.assertEqual(original.read_bytes(),b'2.4.90\n')
        m.secure(base,owner=os.getuid())

    def test_production_check_requires_root_ownership(self):
        import os
        if os.getuid()==0:self.skipTest('Needs unprivileged fixture')
        base,m=self.fixture()
        with self.assertRaises(ValueError):m.secure(base)


if __name__=='__main__':unittest.main()
