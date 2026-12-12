import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SHELL='/opt/homebrew/bin/bash' if Path('/opt/homebrew/bin/bash').exists() else '/bin/bash'
A='sha256:'+'a'*64
B='sha256:'+'b'*64

class ImageSecurityBaseTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix='fumetaos-image-security-')
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        (self.root/'bin').mkdir();(self.root/'core').mkdir();(self.root/'modules/monitor').mkdir(parents=True)
        shutil.copy(ROOT/'core/image-security-base.sh',self.root/'core')
        for n in ['jellyfin','filezilla']:
            shutil.copy(ROOT/f'modules/monitor/{n}-update.sh',self.root/'modules/monitor')
        docker='''#!/usr/bin/env python3
import os,sys
args=' '.join(sys.argv[1:])
if sys.argv[1]=='inspect': print('fumetaos/test:seguridad')
elif 'security.base-image' in args: print(os.environ.get('BASE',''))
elif 'security.overlay' in args: print(os.environ.get('OVERLAY',''))
elif 'RepoDigests' in args: print('')
else: print('version-prueba')
'''
        curl='''#!/usr/bin/env python3
import os,sys,json
if any('auth.docker.io' in x for x in sys.argv):print('{"token":"test"}')
elif '--head' in sys.argv:print('Docker-Content-Digest: '+os.environ['REMOTE']+'\\r')
else:print('{"manifests":[]}')
'''
        jq='''#!/usr/bin/env python3
import sys
s=sys.stdin.read()
if '.token' in ' '.join(sys.argv):print('test')
'''
        for n,s in [('docker',docker),('curl',curl),('jq',jq)]:
            p=self.root/'bin'/n;p.write_text(s);p.chmod(0o755)
        self.env=dict(os.environ,PATH=str(self.root/'bin')+':'+os.environ['PATH'],OVERLAY='20261212',REMOTE=A)

    def helper(self, base, overlay='20261212'):
        env=dict(self.env,BASE=base,OVERLAY=overlay)
        p=subprocess.run([SHELL,'-c','source "$1"; fumetaos_image_security_base "$2" "$3"',
                          'test',str(self.root/'core/image-security-base.sh'),'fumetaos/test:seguridad','linuxserver/jellyfin'],
                         env=env,capture_output=True,text=True,timeout=5)
        self.assertEqual(p.returncode,0,p.stderr)
        return p.stdout.strip()

    def test_only_exact_official_repository_and_digest_are_accepted(self):
        for base in ['other/jellyfin@'+A,'linuxserver/jellyfin@sha256:abc','linuxserver/jellyfin:latest']:
            with self.subTest(base=base):self.assertEqual(self.helper(base),'fumetaos/test:seguridad')
        self.assertEqual(self.helper('linuxserver/jellyfin@'+A),'linuxserver/jellyfin@'+A)

    def test_missing_overlay_does_not_override_original_image(self):
        self.assertEqual(self.helper('linuxserver/jellyfin@'+A,''),'fumetaos/test:seguridad')

    def run_monitor(self,name,remote):
        env=dict(self.env,BASE='linuxserver/'+name+'@'+A,REMOTE=remote)
        return subprocess.run([SHELL,str(self.root/f'modules/monitor/{name}-update.sh')],env=env,
                              capture_output=True,text=True,timeout=10)

    def test_corrected_image_reports_base_current_and_identifies_local_patch(self):
        for n in ['jellyfin','filezilla']:
            with self.subTest(app=n):
                p=self.run_monitor(n,A)
                self.assertEqual(p.returncode,0,p.stderr+p.stdout)
                self.assertIn('bibliotecas corregidas localmente',p.stdout)

    def test_new_official_base_remains_visible_as_update(self):
        for n in ['jellyfin','filezilla']:
            with self.subTest(app=n):
                p=self.run_monitor(n,B)
                self.assertEqual(p.returncode,10,p.stderr+p.stdout)
                self.assertIn('actualización disponible',p.stdout)
