"""Locate before/after records without loading or changing an installation."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('maintenance_lookup',Path(__file__).with_name('patch_miniforge_trust.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class RecordLookupTests(unittest.TestCase):
 def test_finds_prior_mpi4py_and_distinguishes_absent_from_uncaptured(self):
  with tempfile.TemporaryDirectory() as directory:
   home=Path(directory).resolve()
   stage=home/'.cse-trust-reviews/host/review/stage';stage.mkdir(parents=True)
   before={'mpi4py':{'version':'3.1.6','build':'py312_old','url':'https://example.invalid/private-token'}}
   (stage/'source-packages.json').write_text(json.dumps(before))
   (stage/'candidate-packages.json').write_text('{}')
   (stage/'stage-summary.json').write_text(json.dumps({'source_base':'/shared/base','status':'ready-for-review'}))
   old=home/'.cse-trust-logs/old';old.mkdir(parents=True)
   (old/'000-before-packages.json').write_text(json.dumps(before))
   (old/'summary.json').write_text(json.dumps([{'prefix':'/shared/base','status':'failed'}]))
   # An environment/cache is never searched for historical maintenance records.
   trap=stage/'env';trap.mkdir();(trap/'source-packages.json').write_text('invalid')
   original={str(p):p.read_bytes() for p in home.rglob('*') if p.is_file()}
   with patch.object(m.Path,'home',return_value=home),patch.object(m,'find_base') as find,patch.object(m,'maintenance_gid') as group,patch.object(m.subprocess,'run') as run,contextlib.redirect_stdout(io.StringIO()) as output:
    self.assertEqual(m.main(['--find-records','mpi4py']),0)
   text=output.getvalue()
   self.assertIn('3.1.6=py312_old -> absent',text)
   self.assertIn('3.1.6=py312_old -> not captured',text)
   self.assertIn('private candidate',text);self.assertIn(str(stage/'source-packages.json'),text)
   self.assertNotIn('private-token',text)
   find.assert_not_called();group.assert_not_called();run.assert_not_called()
   self.assertEqual(original,{str(p):p.read_bytes() for p in home.rglob('*') if p.is_file()})

 def test_diagnostic_rejects_apply_before_access(self):
  with patch.object(m.Path,'home') as home,contextlib.redirect_stderr(io.StringIO()):
   with self.assertRaises(SystemExit):m.main(['--find-records','mpi4py','--apply'])
  home.assert_not_called()

 def test_custom_saved_location_can_be_filtered_without_accessing_base(self):
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory).resolve();home=root/'home';home.mkdir()
   custom=root/'custom-records';custom.mkdir()
   (custom/'000-before-packages.json').write_text(json.dumps({'mpi4py':{'version':'4.0','build':'saved'}}))
   (custom/'summary.json').write_text(json.dumps([{'prefix':'/shared/base','status':'incomplete'}]))
   other=home/'.cse-trust-logs/other';other.mkdir(parents=True)
   (other/'000-before-packages.json').write_text('{}')
   (other/'summary.json').write_text(json.dumps([{'prefix':'/another/base','status':'updated'}]))
   with patch.object(m.Path,'home',return_value=home),patch.object(m,'find_base') as find,contextlib.redirect_stdout(io.StringIO()) as output:
    self.assertEqual(m.main(['/shared/base','--find-records','mpi4py','--log-dir',str(custom)]),0)
   self.assertIn(str(custom),output.getvalue());self.assertNotIn('/another/base',output.getvalue())
   self.assertIn('4.0=saved -> not captured',output.getvalue());find.assert_not_called()

 def test_corrupt_inventory_is_reported_as_incomplete(self):
  with tempfile.TemporaryDirectory() as directory:
   home=Path(directory).resolve();run=home/'.cse-trust-logs/corrupt';run.mkdir(parents=True)
   (run/'000-before-packages.json').write_text('{incomplete')
   with patch.object(m.Path,'home',return_value=home),contextlib.redirect_stdout(io.StringIO()) as output:
    self.assertEqual(m.main(['--find-records','mpi4py']),2)
   self.assertIn('Lookup incomplete:',output.getvalue())

 def test_no_saved_records_is_reported_honestly(self):
  with tempfile.TemporaryDirectory() as directory,patch.object(m.Path,'home',return_value=Path(directory)),contextlib.redirect_stdout(io.StringIO()) as output:
   self.assertEqual(m.main(['--find-records','mpi4py']),0)
  self.assertIn('No saved package inventories found',output.getvalue())


if __name__=='__main__':unittest.main()
