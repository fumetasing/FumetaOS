import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FirewallCheckerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.checker = self.folder / 'checker'
        self.checker.write_text((ROOT / 'bin/fumetaos-docker-firewall-status').read_text().replace(
            'export PATH=/usr/sbin:/usr/bin:/sbin:/bin',
            f'export PATH={self.folder}:/usr/sbin:/usr/bin:/sbin:/bin'))
        for name, body in [('systemctl', 'exit 0'), ('ip', 'echo "1.1.1.1 dev br0 src 192.168.1.3"')]:
            p = self.folder / name
            p.write_text('#!/bin/bash\n' + body + '\n')
            p.chmod(0o755)
        for name in ['iptables', 'ip6tables']:
            p = self.folder / name
            p.write_text('''#!/bin/bash
if [[ "$*" == *"-S FORWARD"* ]]; then echo "-P FORWARD DROP"; if [[ "${TAILSCALE_FIRST:-0}" == 1 ]]; then echo "-A FORWARD -j ts-forward"; fi; echo "-A FORWARD -j DOCKER-USER"; exit 0; fi
if [[ "$*" == *"-S DOCKER-USER"* ]]; then
 echo '-N DOCKER-USER'
 if [[ "${BAD_JUMP:-0}" == 1 ]]; then echo '-A DOCKER-USER -j RETURN'; fi
 echo '-A DOCKER-USER -j FUMETAOS-DOCKER'
 if [[ "${DUPLICATE:-0}" == 1 ]]; then echo '-A DOCKER-USER -j FUMETAOS-DOCKER'; fi
 exit 0
fi
echo '-N FUMETAOS-DOCKER'
if [[ "${EXTRA_IPV6:-0}" == 1 && "$0" == *ip6tables ]]; then echo '-A FUMETAOS-DOCKER -j RETURN'; fi
echo '-A FUMETAOS-DOCKER -m conntrack --ctstate RELATED,ESTABLISHED -j RETURN'
if [[ "$0" != *ip6tables ]]; then echo '-A FUMETAOS-DOCKER -s 192.168.1.0/24 -i br0 -j RETURN'; fi
echo '-A FUMETAOS-DOCKER -i tailscale0 -j RETURN'
echo '-A FUMETAOS-DOCKER -i br0 -p tcp -m tcp --dport 51413 -j RETURN'
echo '-A FUMETAOS-DOCKER -i br0 -p udp -m udp --dport 51413 -j RETURN'
echo '-A FUMETAOS-DOCKER -i br0 -j DROP'
echo '-A FUMETAOS-DOCKER -j RETURN'
''')
            p.chmod(0o755)

    def check(self, **env):
        return subprocess.run(['bash', str(self.checker)], env=dict(os.environ, **env),
                              capture_output=True, text=True)

    def test_accepts_expected_order_for_both_families(self):
        p = self.check()
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_detects_extra_ipv6_allow_rule(self):
        self.assertNotEqual(self.check(EXTRA_IPV6='1').returncode, 0)

    def test_detects_rule_before_our_jump(self):
        self.assertNotEqual(self.check(BAD_JUMP='1').returncode, 0)

    def test_detects_duplicate_jump(self):
        self.assertNotEqual(self.check(DUPLICATE='1').returncode, 0)

    def test_tailscale_reordering_is_not_silently_accepted(self):
        p = self.check(TAILSCALE_FIRST='1')
        self.assertEqual(p.returncode, 20)
        self.assertIn('ts-forward', p.stderr)

class FirewallEnsureTest(unittest.TestCase):
    def run_ensure(self, broken=False, repair_fails=False, docker_active=True):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder/'lock').mkdir()
            status = folder / 'status'
            status.write_text('#!/bin/bash\n' + (
                'exit 20\n' if repair_fails else
                f'[[ -f "{folder}/applied" ]]\n' if broken else 'exit 0\n'))
            status.chmod(0o755)
            stubs = {
                'id': 'echo 0',
                'systemctl': 'exit 0' if docker_active else 'exit 3',
                'ip': 'echo "1.1.1.1 dev br0 src 192.168.1.3"',
                'stat': 'echo 0:700',
                'flock': 'exit 0',
                'iptables-restore': f'cat >/dev/null; touch "{folder}/applied"',
                'ip6tables-restore': f'cat >/dev/null; touch "{folder}/applied"',
            }
            for tool in ('iptables', 'ip6tables'):
                stubs[tool] = '''case "$*" in
*"-C "*) exit 1 ;;
*"-S FUMETAOS-DOCKER"*)
 n=7; [[ "$0" == *ip6tables ]] && n=6
 for ((i=0;i<n;i++)); do echo '-A FUMETAOS-DOCKER -j RETURN'; done ;;
esac
exit 0'''
            for tool, body in stubs.items():
                p=folder/tool;p.write_text('#!/bin/bash\n'+body+'\n');p.chmod(0o755)
            script=(ROOT/'bin/fumetaos-docker-firewall').read_text().replace(
                'export PATH=/usr/sbin:/usr/bin:/sbin:/bin',
                f'export PATH={folder}:/usr/sbin:/usr/bin:/sbin:/bin').replace(
                '/usr/local/libexec/fumetaos/fumetaos-docker-firewall-status', str(status)).replace(
                'LOCK_DIRECTORY=/run/fumetaos-docker-firewall', f'LOCK_DIRECTORY={folder}/lock')
            p=folder/'firewall';p.write_text(script)
            r=subprocess.run(['bash',str(p),'ensure'],capture_output=True,text=True)
            return r,(folder/'applied').exists()

    def test_healthy_firewall_has_no_writes(self):
        result,applied=self.run_ensure()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertFalse(applied)

    def test_drift_is_repaired_and_checked(self):
        result,applied=self.run_ensure(broken=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue(applied)

    def test_failed_repair_stays_failed(self):
        result,applied=self.run_ensure(broken=True,repair_fails=True)
        self.assertNotEqual(result.returncode,0)
        self.assertTrue(applied)

    def test_stopped_docker_is_not_started(self):
        result,applied=self.run_ensure(docker_active=False)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertFalse(applied)
