import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class VirtualMachinesTests(unittest.TestCase):
    def check_agent(self, state, expected_call, expected_ip=False):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            log = base / 'calls'
            stub = base / 'virsh'
            stub.write_text('''#!/usr/bin/env python3
import os, sys
from pathlib import Path
args = sys.argv[3:]
with Path(os.environ['CALLS']).open('a') as log:
    log.write(' '.join(args) + '\\n')
if args[0] == 'list': print('Debian')
elif args[0] == 'domstate': print('running')
elif args[0] == 'dumpxml': print(os.environ['VM_XML'])
elif args[0] == 'domifaddr':
    print('vnet0 00:11:22:33:44:55 ipv4 192.168.1.50/24')
else: sys.exit(99)
''')
            stub.chmod(0o755)
            xml = ('<domain><devices><channel><target name="org.qemu.guest_agent.0" '
                   f'state="{state}"/></channel></devices></domain>')
            if state == 'missing':
                xml = '<domain><devices/></domain>'
            if state == 'invalid':
                xml = 'not XML'
            env = dict(os.environ, PATH=str(base) + ':' + os.environ['PATH'],
                       CALLS=str(log), VM_XML=xml)
            shell = '/opt/homebrew/bin/bash' if Path('/opt/homebrew/bin/bash').exists() else '/bin/bash'
            result = subprocess.run([shell, str(ROOT / 'modules/monitor/virtual-machines.sh')],
                                    env=env, text=True, capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual('domifaddr' in log.read_text(), expected_call)
            self.assertEqual('IP: 192.168.1.50' in result.stdout, expected_ip)
            self.assertIn('Problemas: 0', result.stdout)

    def test_disconnected_agent_is_not_contacted(self):
        self.check_agent('disconnected', False)

    def test_connected_agent_provides_ip(self):
        self.check_agent('connected', True, True)

    def test_missing_agent_is_not_contacted(self):
        self.check_agent('missing', False)

    def test_unavailable_xml_does_not_trigger_agent_call(self):
        self.check_agent('invalid', False)
