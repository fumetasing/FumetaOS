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
            f'export PATH={self.folder}:/usr/sbin:/usr/bin:/sbin:/bin').replace('/usr/local/libexec/fumetaos/fumetaos-network', str(self.folder/'network')))
        network = self.folder/'network'
        network.write_text('#!/bin/bash\ncase "$1" in interface) echo br0 ;; tailscale_interface) echo tailscale0 ;; lan_ipv4) echo 192.168.1.0/24 ;; peer_port) echo 51413 ;; lan6) echo fe80::/10 ;; esac\n')
        network.chmod(0o755)
        for name, body in [('systemctl', 'exit 0'), ('ip', 'echo "1.1.1.1 dev br0 src 192.168.1.3"')]:
            p = self.folder / name
            p.write_text('#!/bin/bash\n' + body + '\n')
            p.chmod(0o755)
        for name in ['iptables', 'ip6tables']:
            p = self.folder / name
            p.write_text('''#!/bin/bash
if [[ "$*" == *"-S FORWARD"* ]]; then echo "-P FORWARD DROP"; echo "-A FORWARD -j DOCKER-USER"; exit 0; fi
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
if [[ "$0" != *ip6tables ]]; then echo '-A FUMETAOS-DOCKER -s 192.168.1.0/24 -i br0 -j RETURN'; else echo '-A FUMETAOS-DOCKER -s fe80::/10 -i br0 -j RETURN'; fi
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
