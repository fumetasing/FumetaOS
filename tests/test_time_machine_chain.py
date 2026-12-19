import contextlib
from pathlib import Path
import runpy
import subprocess
import unittest
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[1]
M=runpy.run_path(str(ROOT/'bin/fumetaos-nightly-time-machine'))
G=M['whole_chain'].__globals__

class WholeChainTests(unittest.TestCase):
 def exercise(self,exitcode=0,wait=None,remote=None,**changes):
  process=Mock();process.poll.return_value=0
  if wait is None:process.wait.return_value=exitcode
  else:process.wait.side_effect=wait
  calls=remote or Mock(return_value=0);cleanup=Mock()
  values=dict(chain_session=contextlib.nullcontext,wait_for_mac=Mock(return_value=True),remote=calls,stop_copy=Mock())
  values.update(changes)
  with patch.dict(G,**values),patch.object(G['subprocess'],'Popen',return_value=process):
   result=M['whole_chain']({},cleanup=cleanup)
  return result,calls,cleanup,process
 def test_success_resumes_after_all_steps(self):
  result,calls,_,_=self.exercise(0)
  self.assertEqual(result,0);self.assertEqual([x.args[1] for x in calls.call_args_list],['prepare-smb-restart','renew','resume'])
 def test_waits_until_backup_finishes_before_starting(self):
  calls=Mock(side_effect=[75,75,0,0,0])
  with patch.object(G['time'],'sleep') as sleep:
   result,calls,_,process=self.exercise(0,remote=calls)
  self.assertEqual(result,0)
  self.assertEqual([x.args[1] for x in calls.call_args_list],['prepare-smb-restart']*3+['renew','resume'])
  self.assertEqual([x.args[0] for x in sleep.call_args_list],[30,30])
  process.wait.assert_called_once_with(timeout=30)
 def test_failed_chain_still_resumes_and_preserves_error(self):
  result,calls,_,_=self.exercise(20)
  self.assertEqual(result,20);self.assertEqual(calls.call_args.args[1],'resume')
 def test_renewal_spans_long_steps(self):
  result,calls,_,_=self.exercise(wait=[subprocess.TimeoutExpired('chain',30),0])
  self.assertEqual(result,0);self.assertEqual([x.args[1] for x in calls.call_args_list],['prepare-smb-restart','renew','renew','resume'])
 def test_lost_renewal_stops_copies_and_resumes(self):
  calls=Mock(side_effect=[0,0,1,0])
  result,_,cleanup,_=self.exercise(wait=[subprocess.TimeoutExpired('chain',30)],remote=calls)
  self.assertEqual(result,20);cleanup.assert_called_once();self.assertEqual(calls.call_args.args[1],'resume')
 def test_interruption_stops_copies_and_resumes(self):
  result,calls,cleanup,_=self.exercise(wait=[InterruptedError('SIGTERM')])
  self.assertEqual(result,20);cleanup.assert_called_once();self.assertEqual(calls.call_args.args[1],'resume')
 def test_unreachable_mac_does_not_start_chain(self):
  process=Mock()
  with patch.dict(G,chain_session=contextlib.nullcontext,wait_for_mac=Mock(return_value=False),remote=Mock(return_value=0)),patch.object(G['subprocess'],'Popen',process):
   self.assertEqual(M['whole_chain']({}),20);process.assert_not_called()
 def test_resume_failure_never_reports_success(self):
  result,_,_,_=self.exercise(remote=Mock(side_effect=[0,0,1]))
  self.assertEqual(result,20)
 def test_prepare_failure_never_starts_chain(self):
  with patch.dict(G,chain_session=contextlib.nullcontext,wait_for_mac=Mock(return_value=True),remote=Mock(side_effect=[1,0])),patch.object(G['subprocess'],'Popen') as start:
   self.assertEqual(M['whole_chain']({}),20);start.assert_not_called()
 def test_inner_copy_renews_without_resuming_outer_pause(self):
  calls=Mock(return_value=0)
  with patch.dict(G,chain_active=Mock(return_value=True),remote=calls),patch.object(G['subprocess'],'run',return_value=Mock(returncode=0)):
   self.assertEqual(M['guarded']({},'fumetaos-mac-backup.service'),0)
  self.assertEqual([x.args[1] for x in calls.call_args_list],['renew'])
 def test_recovery_does_not_resume_a_live_owner(self):
  calls=Mock()
  with patch.dict(G,read_chain=Mock(return_value={'pid':1}),chain_active=Mock(return_value=True),remote=calls):
   self.assertEqual(M['recover_chain']({}),20)
  calls.assert_not_called()
 def test_exec_stop_post_recovers_a_killed_owner(self):
  calls=Mock(return_value=0);state=Mock();cleanup=Mock()
  with patch.dict(G,read_chain=Mock(return_value={'pid':1}),chain_active=Mock(return_value=False),remote=calls,CHAIN_STATE=state,stop_chain_copies=cleanup):
   self.assertEqual(M['recover_chain']({}),0)
  cleanup.assert_called_once();state.unlink.assert_called_once();self.assertEqual(calls.call_args.args[1],'resume')

class LeaseOwnershipTests(unittest.TestCase):
 def test_global_pause_cannot_overlap_an_independent_lease(self):
  import tempfile
  with tempfile.TemporaryDirectory() as folder:
   with patch.dict(G,CHAIN_LOCK=Path(folder)/'lock',chain_active=Mock(return_value=False),read_chain=Mock(return_value=None)):
    with M['lease_session']():
     with self.assertRaises(BlockingIOError):
      with M['chain_session']():pass
