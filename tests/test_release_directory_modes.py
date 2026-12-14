from pathlib import Path
import runpy
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import os

M=runpy.run_path(str(Path(__file__).resolve().parents[1]/'bin/fumetaos-release-sync'))
G=M['trusted_directory'].__globals__

class DirectoryModes(unittest.TestCase):
 def check(self,private):
  with tempfile.TemporaryDirectory() as name:
   target=Path(name)/'new'
   fake=SimpleNamespace(st_mode=stat.S_IFDIR|0o755,st_uid=0)
   previous=os.umask(0o077)
   try:
    with patch.object(Path,'exists',lambda p:p!=target),patch.object(Path,'is_symlink',return_value=False),patch.object(Path,'lstat',return_value=fake),patch.dict(G,STATE=target if private else Path('/elsewhere')):
     M['trusted_directory'](target)
   finally:os.umask(previous)
   self.assertEqual(stat.S_IMODE(target.stat().st_mode),0o700 if private else 0o755)
 def test_public_directory_readable_despite_umask(self):self.check(False)
 def test_state_directory_remains_private(self):self.check(True)

if __name__=='__main__':unittest.main()
