import contextlib
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import plistlib
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]

def load(name,path):
 loader=importlib.machinery.SourceFileLoader(name,str(path))
 spec=importlib.util.spec_from_loader(name,loader)
 module=importlib.util.module_from_spec(spec);loader.exec_module(module);return module

M=load('mac_smb',ROOT/'config/macos/fumetaos-time-machine-maintenance')
S=load('server_smb',ROOT/'core/smb-maintenance.py')

class MacMaintenanceTests(unittest.TestCase):
 def test_mount_selection_excludes_other_disks_hosts_and_shares(self):
  text='\n'.join(['//server@SERVER._smb._tcp.local./Time%20Machine%20WD on /Volumes/.timemachine/example/Time Machine WD (smbfs, nobrowse)',
  '//server@server/Multimedia on /Volumes/Multimedia (smbfs, nodev)',
  '//server@other/Time%20Machine%20WD on /Volumes/other (smbfs, nodev)',
  '/dev/disk5s1 on /Volumes/Copias (apfs, local)'])
  self.assertEqual(M.mounts(text,{'server','server._smb._tcp.local'},'Time Machine WD'),['/Volumes/.timemachine/example/Time Machine WD'])
 def test_images_select_only_target_bundle(self):
  info={'images':[{'image-path':'/target/Mac.sparsebundle','system-entities':[{'dev-entry':'/dev/disk4'}]},
                  {'image-path':'/other/disk.dmg','system-entities':[{'dev-entry':'/dev/disk6'}]}]}
  self.assertEqual(M.images_to_close(info,['/target']),['/dev/disk4'])
  with self.assertRaises(ValueError):M.images_to_close({'images':[{'image-path':'/target/wrong.dmg'}]},['/target'])
 def test_busy_image_never_forces_detach_and_always_resumes(self):
  calls=[]
  def run(args,timeout=30):
   calls.append(args)
   if args==['/sbin/mount']:return b'//u@server/Time%20Machine%20WD on /target (smbfs, nobrowse)'
   if args[1:]==['info','-plist']:return plistlib.dumps({'images':[{'image-path':'/target/a.sparsebundle','system-entities':[{'dev-entry':'/dev/disk4'}]}]})
   if 'detach' in args:raise subprocess.CalledProcessError(1,args)
   return b''
  with patch.object(M,'run',side_effect=run):
   with self.assertRaises(subprocess.CalledProcessError):M.prepare({'server_hosts':['server'],'share':'Time Machine WD'})
  self.assertEqual(calls[-1],[M.GUARD,'resume'])
  self.assertFalse(any('force' in str(a) for a in calls))
  self.assertFalse(any('unmount' in a for a in calls))
 def test_success_detaches_before_network_unmount_and_leaves_lease(self):
  calls=[];mounts=[b'//u@server/Time%20Machine%20WD on /target (smbfs, nobrowse)',b'']
  def run(args,timeout=30):
   calls.append(args)
   if args==['/sbin/mount']:return mounts.pop(0)
   if args[1:]==['info','-plist']:return plistlib.dumps({'images':[{'image-path':'/target/a.sparsebundle','system-entities':[{'dev-entry':'/dev/disk4'}]}]})
   return b''
  with patch.object(M,'run',side_effect=run):M.prepare({'server_hosts':['server'],'share':'Time Machine WD'})
  self.assertLess(next(i for i,a in enumerate(calls) if 'detach' in a),next(i for i,a in enumerate(calls) if 'unmount' in a))
  self.assertEqual(calls[-1],[M.GUARD,'renew'])
 def test_assertions_are_bounded_and_do_not_hold_display(self):
  guard=(ROOT/'config/macos/fumetaos-time-machine-guard').read_text()
  self.assertIn('AC Power',guard);self.assertIn('caffeinate -ims -t 90',guard)
  self.assertNotIn('caffeinate -d',guard)
  data=plistlib.loads((ROOT/'config/macos/com.fumetaos.timemachine-guard.plist').read_bytes())
  self.assertTrue(data['AbandonProcessGroup'])

class ServerMaintenanceTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.marker=Path(self.tmp.name)/'pending';self.marker.write_text('pending')
  self.coord=Mock();self.coord.CONFIG.exists.return_value=True;self.coord.remote.return_value=0;self.coord.chain_active.return_value=False;self.coord.lease_session.side_effect=contextlib.nullcontext
  self.coord.wait_for_mac.return_value=True
 def fixture(self):return patch.multiple(S,PENDING=self.marker,active_services=Mock(return_value=['smbd.service']),stale_libraries=Mock(return_value=False))
 def test_absent_mac_keeps_pending_and_does_not_restart(self):
  self.coord.wait_for_mac.return_value=False
  with self.fixture(),patch.object(S.subprocess,'run') as run:
   self.assertEqual(S.finish(self.coord),20);run.assert_not_called()
  self.assertTrue(self.marker.exists())
 def test_busy_destination_keeps_pending_and_resumes(self):
  self.coord.remote.side_effect=[20,0]
  with self.fixture(),patch.object(S.subprocess,'run') as run:
   self.assertEqual(S.finish(self.coord),20);run.assert_not_called()
  self.assertEqual(self.coord.remote.call_args.args[1],'resume');self.assertTrue(self.marker.exists())
 def test_success_restarts_only_active_services_and_clears_marker(self):
  with self.fixture(),patch.object(S.subprocess,'run') as run:
   self.assertEqual(S.finish(self.coord),0)
   run.assert_called_once_with(['/usr/bin/systemctl','restart','smbd.service'],check=True,timeout=60)
  self.assertFalse(self.marker.exists());self.assertEqual(self.coord.remote.call_args.args[1],'resume')
 def test_restart_failure_keeps_marker_and_resumes(self):
  with self.fixture(),patch.object(S.subprocess,'run',side_effect=subprocess.CalledProcessError(1,'restart')):
   with self.assertRaises(subprocess.CalledProcessError):S.finish(self.coord)
  self.assertTrue(self.marker.exists());self.assertEqual(self.coord.remote.call_args.args[1],'resume')
 def test_restart_error_is_preserved_even_if_resume_also_fails(self):
  self.coord.remote.side_effect=[0,0,1]
  with self.fixture(),patch.object(S.subprocess,'run',side_effect=subprocess.CalledProcessError(1,'restart')):
   with self.assertRaises(subprocess.CalledProcessError):S.finish(self.coord)
  self.assertTrue(self.marker.exists())
 def test_no_pending_update_does_not_contact_mac(self):
  self.marker.unlink()
  with self.fixture():self.assertEqual(S.finish(self.coord),0)
  self.coord.remote.assert_not_called();self.coord.wait_for_mac.assert_not_called()
 def test_smb_restart_does_not_resume_the_global_nightly_pause(self):
  self.coord.chain_active.return_value=True
  with self.fixture(),patch.object(S.subprocess,'run'):
   self.assertEqual(S.finish(self.coord),0)
  self.assertEqual([x.args[1] for x in self.coord.remote.call_args_list],['prepare-smb-restart','renew','renew'])
 def test_failed_resume_never_claims_success(self):
  self.coord.remote.side_effect=[0,0,1]
  with self.fixture(),patch.object(S.subprocess,'run'):
   self.assertEqual(S.finish(self.coord),20)

class PolicyTests(unittest.TestCase):
 def test_scoped_policy_blocks_only_samba_during_managed_apt(self):
  with tempfile.TemporaryDirectory() as folder:
   marker=Path(folder)/'pending';policy=Path(folder)/'policy'
   policy.write_text((ROOT/'config/apt/policy-rc.d').read_text().replace('/var/lib/fumetaos/smb-restart-pending',str(marker)))
   for args,managed,expected in [(['smbd','restart'],False,0),(['smbd','restart'],True,101),(['--quiet','nmbd.service','stop'],True,101),(['ssh','restart'],True,0),(['smbd','status'],True,0)]:
    p=subprocess.run(['/bin/sh',str(policy),*args],env=dict(os.environ,FUMETAOS_MANAGED_UPGRADE='1' if managed else '0'))
    self.assertEqual(p.returncode,expected)
   self.assertTrue(marker.exists())
 def test_needrestart_scope(self):
  code=r'''our %nrconf;do $ARGV[0];die $@ if $@;my @m=grep {'smbd.service'=~$_} keys %{$nrconf{override_rc}};die 'scope' unless @m==1 && $nrconf{override_rc}->{$m[0]}==0;'''
  subprocess.run(['perl','-e',code,str(ROOT/'config/needrestart/99-fumetaos-nightly.conf')],env=dict(os.environ,FUMETAOS_MANAGED_UPGRADE='1'),check=True)
 def test_reports_are_manual_and_watch_is_enabled(self):
  for rel in ('core/services.conf','install/install.sh','install/update.sh'):
   script=(ROOT/rel).read_text()
   self.assertNotIn('\nfumetaos-report.timer\n',script)
   self.assertIn('\nfumetaos-watch.timer\n',script)
   if rel.startswith('install/'):
    self.assertIn('systemctl disable --now fumetaos-report.timer',script)
  service=(ROOT/'services/fumetaos-report.service').read_text()
  self.assertIn('ExecStart=/opt/fumetaos/bin/fumetaos-report\n',service)

class SleepProtectionTests(unittest.TestCase):
 def exercise(self,ac,running,recent=False,lease=False):
  import time
  with tempfile.TemporaryDirectory() as folder:
   base=Path(folder);capture=base/'assertion';state=base/'pause';awake=base/'active'
   if lease:state.write_text('1 '+str(int(time.time())+180)+'\n')
   if recent:awake.write_text(str(int(time.time()))+'\n')
   cmds={
    '/usr/bin/pmset':f"#!/bin/sh\necho \"Now drawing from '{'AC Power' if ac else 'Battery Power'}'\"\n",
    '/usr/bin/tmutil':f'#!/bin/sh\necho "Running = {int(running)};"\n',
    '/usr/bin/caffeinate':f'#!/bin/sh\nprintf "%s\\n" "$*" > "{capture}"\n',
   }
   text=(ROOT/'config/macos/fumetaos-time-machine-guard').read_text()
   text=text.replace('STATE=/var/db/fumetaos-time-machine-pause','STATE='+str(state)).replace('LOCK=/var/run/fumetaos-time-machine.lock','LOCK='+str(base/'lock')).replace('awake=/var/db/fumetaos-time-machine-active','awake='+str(awake))
   for idx,(path,body) in enumerate(cmds.items()):
    dest=base/str(idx);dest.write_text(body);dest.chmod(0o755);text=text.replace(path,str(dest))
   script=base/'guard';script.write_text(text)
   subprocess.run(['bash',str(script),'watchdog'],check=True)
   for _ in range(50):
    if capture.exists():break
    time.sleep(.005)
   return capture.read_text() if capture.exists() else None
 def test_running_backup_on_ac_prevents_sleep_with_expiry(self):self.assertEqual(self.exercise(True,True),'-ims -t 90\n')
 def test_no_assertion_on_battery(self):self.assertIsNone(self.exercise(False,True))
 def test_idle_without_recent_backup_does_not_prevent_sleep(self):self.assertIsNone(self.exercise(True,False))
 def test_recent_completed_backup_gets_closeout_grace(self):self.assertIsNotNone(self.exercise(True,False,recent=True))
 def test_maintenance_lease_gets_protection(self):self.assertIsNotNone(self.exercise(True,False,lease=True))
