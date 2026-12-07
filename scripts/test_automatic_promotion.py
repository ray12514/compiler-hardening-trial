"""No-path promotion reviews must work on existing bases without old stage files."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import test_repeat_promotion as repeat_tests

spec=importlib.util.spec_from_file_location('maintenance_automatic',Path(__file__).with_name('patch_miniforge_trust.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class AutomaticPromotionTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name).resolve()
  self.base,stage,self.installed,self.curl,self.save,self.source,self.good=repeat_tests.RepeatPromotionTests().fixture(self.root)
  shutil.rmtree(stage)  # Teammate no longer has the old stage, or any maintenance marker.
  self.installed['python'].update(version='3.14.10',build='cp314')
  self.installed['numpy']['build']='py314'
  self.save(self.base,self.installed)
  self.home=self.root/'home';self.home.mkdir();self.calls=[];self.permission_checks=[];self.fail_preview=False
  self.changed_execution_hash=False
  self.target_series=m.DEFAULT_BASE_PYTHON
  self.incompatible_package=None
  self.stack=contextlib.ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch.object(m.Path,'home',return_value=self.home))
  self.stack.enter_context(patch.object(m,'maintenance_gid',return_value=os.getegid()))
  self.stack.enter_context(patch.object(m,'maintainable',return_value=True))
  self.stack.enter_context(patch.object(m,'find_base',return_value=self.base))
  self.stack.enter_context(patch.object(m,'system_bundle',return_value=self.source))
  self.stack.enter_context(patch.object(m,'public_permissions',side_effect=self.permissions))
  self.stack.enter_context(patch.object(m.subprocess,'run',side_effect=self.fake_cli))
  self.stage=self.stack.enter_context(patch.object(m,'stage_base',wraps=m.stage_base))

 def permissions(self,*args):
  self.permission_checks.append(m.blocked_pem_entries((self.base/'ssl/cacert.pem').read_text()));return []

 def fake_cli(self,argv,**kwargs):
  program=argv[4];values=argv[5:];self.calls.append((values,dict(kwargs['env'])))
  runtime=Path(argv[0]).parent.parent
  abi=self.target_series.replace('.','')
  candidate=dict(self.installed,curl=dict(self.curl),numpy=dict(self.installed['numpy'],version='2.1',build='py'+abi),
                 python=dict(self.installed['python'],version=m.BASE_PYTHON_MINIMUMS[self.target_series],build='cp'+abi))
  if any(value=='mpi4py' or value.startswith('mpi4py=') or '::mpi4py=' in value for value in values):
   candidate['mpi4py']=dict(self.installed['numpy'],name='mpi4py',version='4.1.0')
  if self.incompatible_package:
   candidate.pop(self.incompatible_package,None)
   candidate['numpy']['depends']=['python','libboost-python']
   candidate['libboost-python']=dict(self.installed['numpy'],name='libboost-python',version='1.88.0',build='py'+abi,depends=['python'])
   if 'mpi4py' in candidate:
    candidate['mpi4py']['depends']=['python']
  if program==m.CURL_PROBE:data={'version':'8.23.0','loaded_libcurl':'8.23.0','selected_on_path':str(runtime/'bin/curl')}
  elif program==m.CURL_HTTPS_PROBE:data={'http_status':'200'}
  elif program==m.AUDIT:data={'python':list(m.version(m.records(runtime)['python']['version'])),'packages':{'pip':m.MINIMUM['pip'],'certifi':m.MINIMUM['certifi']},'bundles':{}}
  elif values[:1]==['__cse_solver_probe__']:data={'solver':'libmamba','success':True}
  elif '--show' in values:data={}
  elif values[:1]==['search']:data={'conda':[{'version':m.CONDA_MINIMUM}]}
  elif '--explicit' in values:return subprocess.CompletedProcess(argv,0,'@EXPLICIT\n','')
  elif values[:1]==['info']:data={'platform':'linux-64'}
  elif '--dry-run' in values:
   if self.fail_preview:return subprocess.CompletedProcess(argv,1,'','review solve failed')
   if self.incompatible_package and values[:1]==['create'] and self.incompatible_package in values:
    detail={'success':False,'exception_name':'LibMambaUnsatisfiableError',
            'message':'Could not solve for the environment: '+self.incompatible_package+' requires Python 3.15'}
    return subprocess.CompletedProcess(argv,1,json.dumps(detail),'')
   data={'success':True,'actions':{'LINK':list(candidate.values()),'UNLINK':list(self.installed.values()) if values[:1]==['install'] else []}}
  elif values[:1]==['create']:
   target=Path(values[values.index('-p')+1]);self.save(target,candidate)
   (target/'bin').mkdir();(target/'bin/python').touch();(target/'bin/conda').touch()
   (target/'ssl').mkdir();(target/'ssl/cacert.pem').write_bytes(self.source.read_bytes())
   data={'success':True}
  elif values[:1]==['install']:
   self.assertIn('CSE_CONDA_APPROVED_PLAN',kwargs['env'])
   guard=json.loads(Path(kwargs['env']['CSE_CONDA_APPROVED_PLAN']).read_text())
   self.assertEqual(guard['packages']['curl']['sha256'],self.curl['sha256'])
   self.installed.clear();self.installed.update(candidate)
   if self.changed_execution_hash:self.installed['curl']['sha256']='a'*64
   self.save(self.base,self.installed);(self.base/'bin/curl').touch();data={'success':True}
  elif values[:1]==['config']:data={'success':True}
  else:raise AssertionError('Unexpected subprocess: '+str(values))
  return subprocess.CompletedProcess(argv,0,json.dumps(data),'')

 def command(self,*values):
  with contextlib.redirect_stdout(io.StringIO()) as output:result=m.main(list(values))
  return result,output.getvalue()

 def pointer(self):return m.approval_scope(self.base)/'latest.json'
 def review_root(self):return Path(json.loads(self.pointer().read_text())['directory'])

 def test_current_base_does_not_bypass_full_candidate_refresh(self):
  self.stage.side_effect=RuntimeError('full candidate refresh reached')
  result,output=self.command('--promote')
  self.stage.assert_called_once()
  self.assertEqual(result,2)
  self.assertIn('full candidate refresh reached',output)

 def test_missing_mpi4py_can_be_requested_reviewed_and_applied(self):
  self.assertNotIn('mpi4py',self.installed)
  result,output=self.command('--promote','--add-package','mpi4py')
  self.assertEqual(result,0,output)
  self.assertNotIn('mpi4py',self.installed)
  review=json.loads((self.review_root()/'review.json').read_text())
  self.assertEqual(review['options']['add_package'],['mpi4py'])
  self.assertTrue(any(values[:1]==['create'] and 'mpi4py' in values for values,env in self.calls))
  result,output=self.command('--promote','--apply')
  self.assertEqual(result,0,output)
  self.assertEqual(self.installed['mpi4py']['version'],'4.1.0')

 def test_teammate_can_review_full_refresh_then_apply_without_any_old_path(self):
  old=json.loads(json.dumps(self.installed));native=(self.base/'ssl/cacert.pem').read_bytes();source=self.source.read_bytes()
  result,output=self.command('--promote');self.assertEqual(result,0,output)
  root=self.review_root();self.assertIn(str(root),output);self.assertIn('no old stage needed',output)
  self.assertEqual(self.installed,old);self.assertEqual((self.base/'ssl/cacert.pem').read_bytes(),native);self.assertFalse(self.permission_checks)
  self.assertEqual(root.stat().st_mode&0o777,0o700);self.assertEqual((root/'review.json').stat().st_mode&0o777,0o600)
  review=json.loads((root/'review.json').read_text());self.assertEqual(review['kind'],'stage')
  self.assertTrue(any(values[:1]==['search'] for values,env in self.calls))
  self.assertFalse(any(values[:1]==['install'] and '--yes' in values for values,env in self.calls));self.calls.clear()
  result,output=self.command('--promote','--apply');self.assertEqual(result,0,output)
  self.assertFalse(any(values[:1] in (['create'],['search']) for values,env in self.calls))
  self.assertEqual((self.installed['numpy']['version'],self.installed['numpy']['build']),('2.1','py312'))
  self.assertEqual((self.installed['python']['version'],self.installed['python']['build']),('3.12.16','cp312'))
  migrated={'curl','numpy','python'}
  self.assertEqual({n:r for n,r in self.installed.items() if n not in migrated},{n:r for n,r in old.items() if n not in migrated})
  self.assertEqual(self.permission_checks,[{}]);self.assertFalse(m.blocked_pem_entries((self.base/'ssl/cacert.pem').read_text()))
  self.assertEqual(self.source.read_bytes(),source);self.assertEqual(json.loads(self.pointer().read_text())['status'],'applied')
  self.assertTrue((root/'review.json').is_file());self.stage.assert_called_once()

 def test_315_base_can_move_to_314_using_the_saved_review(self):
  self.target_series='3.14'
  self.installed['python'].update(version='3.15.2',build='cp315')
  self.installed['numpy']['build']='py315'
  self.save(self.base,self.installed)
  result,output=self.command('--promote','--python','3.14')
  self.assertEqual(result,0,output)
  self.assertEqual(self.installed['python']['version'],'3.15.2')
  review=json.loads((self.review_root()/'review.json').read_text())
  stage=json.loads((Path(review['stage'])/'stage-summary.json').read_text())
  self.assertEqual(review['options']['python_series'],'3.14')
  self.assertEqual(stage['python_request'],'python>=3.14.10,<3.15.0a0')
  self.assertTrue(any('python>=3.14.10,<3.15.0a0' in values for values,env in self.calls if '--dry-run' in values and values[0]=='create'))
  with self.assertRaisesRegex(RuntimeError,'Options differ'):
   self.command('--promote','--apply','--python','3.12')
  self.assertFalse(any(values[:1]==['install'] and '--yes' in values for values,env in self.calls))
  self.assertEqual(self.command('--promote','--apply')[0],0)
  self.assertEqual(self.installed['python']['version'],'3.14.10')
  self.assertEqual(self.installed['numpy']['build'],'py314')
  self.assertFalse(m.blocked_pem_entries((self.base/'ssl/cacert.pem').read_text()))

 def test_314_review_can_use_pre_315_package_set_and_drop_unneeded_dependencies(self):
  self.target_series='3.14'
  self.incompatible_package='python315-only-library'
  self.installed['python'].update(version='3.15.2',build='cp315')
  package_set=self.root/'before-315.json'
  baseline=dict(self.installed)
  baseline['python']=dict(baseline['python'],version='3.14.10',build='cp314')
  package_set.write_text(json.dumps(baseline))
  self.installed[self.incompatible_package]=dict(self.installed['numpy'],name=self.incompatible_package,version='1')
  self.save(self.base,self.installed)

  result,output=self.command('--promote','--python','3.14')
  self.assertEqual(result,2,output)
  self.assertIn('Could not solve for the environment',output)
  self.assertIn(self.incompatible_package,self.installed)
  _,report=self.command('--report',str(self.review_root()),'--verbose')
  self.assertIn('Complete solver output (stdout/stderr)',report)
  self.assertIn('Solver stdout:',report)
  self.assertIn(self.incompatible_package+' requires Python 3.15',report)

  result,output=self.command('--promote','--python','3.14','--package-set',str(package_set))
  self.assertEqual(result,0,output)
  review_dir=self.review_root()
  stage=json.loads((review_dir/'stage/stage-summary.json').read_text())
  self.assertIn(self.incompatible_package,stage['solver_managed_requests'])
  self.assertIn('numpy',stage['requested_roots'])
  review=(review_dir/'stage/review.md').read_text()
  self.assertIn('Packages removed from the shared base if applied',review)
  self.assertIn(self.incompatible_package,self.installed)
  package_set.unlink()  # Apply has an exact saved review and should not reread the file.
  result,output=self.command('--promote','--apply')
  self.assertEqual(result,0,output)
  self.assertEqual(self.installed['python']['version'],'3.14.10')
  self.assertNotIn(self.incompatible_package,self.installed)
  self.assertEqual(self.installed['libboost-python']['build'],'py314')

 def test_from_history_uses_installed_records_without_a_package_file(self):
  self.target_series='3.14'
  self.incompatible_package='python315-only-library'
  self.installed['python'].update(version='3.15.2',build='cp315')
  for name in (self.incompatible_package,'mpi4py'):
   self.installed[name]=dict(self.installed['numpy'],name=name,version='1')
  self.installed['numpy']['depends']=['python',self.incompatible_package,'mpi4py']
  self.save(self.base,self.installed)
  result,output=self.command('--promote','--python','3.14','--from-history')
  self.assertEqual(result,0,output)
  stage=json.loads((self.review_root()/'stage/stage-summary.json').read_text())
  self.assertIn(self.incompatible_package,stage['solver_managed_requests'])
  self.assertIn('numpy',stage['requested_roots'])
  self.assertIn('mpi4py',stage['requested_roots'])
  self.assertIn('pip',stage['requested_roots'])
  self.assertIn(self.incompatible_package,self.installed)
  self.assertEqual(self.command('--promote','--apply')[0],0)
  self.assertNotIn(self.incompatible_package,self.installed)
  self.assertIn('mpi4py',self.installed)

 def test_from_installed_can_solve_and_apply_with_empty_history_in_one_command(self):
  self.target_series='3.14'
  self.installed['python'].update(version='3.15.2',build='cp315')
  self.save(self.base,self.installed)
  (self.base/'conda-meta/history').write_text('')
  self.assertFalse(self.pointer().exists())
  result,output=self.command('--promote','--python','3.14','--from-installed','--apply')
  self.assertEqual(result,0,output)
  self.assertEqual(self.installed['python']['version'],'3.14.10')
  self.assertEqual(json.loads(self.pointer().read_text())['status'],'applied')
  self.assertEqual(len([v for v,env in self.calls if v[:1]==['install'] and '--dry-run' in v]),1)
  self.assertEqual(len([v for v,env in self.calls if v[:1]==['install'] and '--yes' in v]),1)

 def test_one_command_solve_failure_cannot_apply_an_older_ready_review(self):
  result,output=self.command('--promote')
  self.assertEqual(result,0,output)
  old=self.review_root()
  self.target_series='3.14'
  self.fail_preview=True
  result,output=self.command('--promote','--python','3.14','--from-installed','--apply')
  self.assertEqual(result,2,output)
  self.assertNotEqual(self.review_root(),old)
  self.assertEqual(json.loads(self.pointer().read_text())['status'],'failed')
  self.assertFalse(any(v[:1]==['install'] and '--yes' in v for v,env in self.calls))

 def test_python_315_requires_explicit_review_and_is_saved_for_apply(self):
  self.target_series='3.15'
  result,output=self.command('--promote')
  self.assertEqual(result,2,output)
  self.assertIn('stable 3.12',output)
  result,output=self.command('--promote','--python','3.15')
  self.assertEqual(result,0,output)
  self.assertTrue(any('python>=3.15.2,<3.16.0a0' in values for values,env in self.calls
                      if '--dry-run' in values and values[0]=='create'))
  result,output=self.command('--promote','--apply')
  self.assertEqual(result,0,output)
  self.assertIn('| Python 3.15',output)
  self.assertEqual(self.installed['python']['version'],'3.15.2')

 def test_saved_review_can_be_reported_without_module_access_or_network(self):
  self.assertEqual(self.command('--promote')[0],0);root=self.review_root();self.calls.clear()
  with patch.object(m,'find_base',side_effect=AssertionError('No module lookup')):
   result,output=self.command('--report',str(root))
  self.assertEqual(result,0);self.assertIn('SAVED AUTOMATIC REVIEW',output);self.assertFalse(self.calls)

 def test_every_review_is_new_and_existing_custom_file_or_directory_is_preserved(self):
  self.assertEqual(self.command('--promote')[0],0);first=self.review_root();original=(first/'review.json').read_bytes()
  self.assertEqual(self.command('--promote')[0],0);self.assertNotEqual(self.review_root(),first);self.assertEqual((first/'review.json').read_bytes(),original)
  custom=self.root/'named-review';custom.write_text('keep existing file')
  self.assertEqual(self.command('--approve','--log-dir',str(custom))[0],0)
  self.assertEqual(custom.read_text(),'keep existing file');self.assertNotEqual(self.review_root(),custom)
  existing=self.root/'existing-dir';existing.mkdir();(existing/'keep').write_text('keep existing directory')
  self.assertEqual(self.command('--promote','--log-dir',str(existing))[0],0)
  self.assertEqual((existing/'keep').read_text(),'keep existing directory');self.assertNotEqual(self.review_root(),existing)
  link=self.root/'dangling-review';link.symlink_to(self.root/'do-not-create')
  self.assertEqual(self.command('--promote','--log-dir',str(link))[0],0)
  self.assertTrue(link.is_symlink());self.assertFalse((self.root/'do-not-create').exists())

 def test_no_review_or_a_review_for_another_base_does_not_apply(self):
  with self.assertRaisesRegex(RuntimeError,'run --promote first'):self.command('--promote','--apply')
  self.assertEqual(self.command('--promote')[0],0)
  other=self.root/'other-base';other.mkdir()
  with patch.object(m,'find_base',return_value=other),self.assertRaisesRegex(RuntimeError,'run --promote first'):
   self.command('--promote','--apply')
  self.assertFalse(any(values[:1]==['install'] and '--yes' in values for values,env in self.calls))

 def test_base_or_os_source_changes_require_a_new_review(self):
  for change in ('package','system-ca'):
   with self.subTest(change=change):
    self.assertEqual(self.command('--promote')[0],0)
    if change=='package':self.installed['numpy']['version']='2.1';self.save(self.base,self.installed)
    else:self.source.write_text(self.source.read_text()+'\n')
    with self.assertRaisesRegex(RuntimeError,'changed since review'):self.command('--promote','--apply')
  self.assertFalse(any(values[:1]==['install'] and '--yes' in values for values,env in self.calls))

 def test_failed_new_review_does_not_fall_back_to_an_older_ready_review(self):
  self.assertEqual(self.command('--promote')[0],0);first=self.review_root();self.fail_preview=True
  result,output=self.command('--promote');self.assertEqual(result,2,output);self.assertNotEqual(first,self.review_root())
  with self.assertRaisesRegex(RuntimeError,'not ready'):self.command('--promote','--apply')

 def test_tampered_saved_review_and_options_are_rejected(self):
  self.assertEqual(self.command('--promote')[0],0)
  with self.assertRaisesRegex(RuntimeError,'Options differ'):self.command('--promote','--apply','--channel','another-channel')
  with self.assertRaisesRegex(RuntimeError,'Options differ'):self.command('--promote','--apply','--add-package','mpi4py')
  file=self.review_root()/'review.json';file.write_text(file.read_text()+'\n')
  with self.assertRaisesRegex(RuntimeError,'review changed'):self.command('--promote','--apply')

 def test_hash_mismatch_after_install_is_not_reported_as_complete(self):
  self.assertEqual(self.command('--promote')[0],0);self.changed_execution_hash=True
  result,output=self.command('--promote','--apply');self.assertEqual(result,2,output)
  self.assertIn('differ from reviewed checksums/platforms',output);self.assertFalse(self.permission_checks)

 def test_after_success_another_review_refreshes_the_complete_package_set(self):
  self.assertEqual(self.command('--promote')[0],0);self.assertEqual(self.command('--promote','--apply')[0],0)
  self.calls.clear();self.assertEqual(self.command('--promote')[0],0)
  self.assertEqual(self.command('--promote','--apply')[0],0)
  self.assertTrue(any(values[:1]==['search'] for values,env in self.calls))
  self.assertTrue(any(values[:1]==['create'] for values,env in self.calls))
  self.assertEqual(self.installed['numpy']['version'],'2.1')


class AutomaticInitialRolloutTests(unittest.TestCase):
 def test_missing_minimum_automatically_stages_and_previews_with_new_directories(self):
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory).resolve();home=root/'home';home.mkdir();base=root/'base';base.mkdir()
   args=['--promote']
   def fake_stage(args,selected,env):
    self.assertEqual(selected,base);self.assertFalse(args.stage.exists());args.stage.mkdir()
    for name in ('candidate-packages.json','candidate-plan.json','stage-summary.json'):(args.stage/name).write_text('{}')
    return 0
   # The existing stage_base and explicit promotion integration tests cover those
   # implementations; this exercises automatic orchestration without new flags.
   original=m.main
   nested=[]
   def dispatch(argv=None):
    if argv and '--log-dir' in argv:nested.append(argv);return 0
    return original(argv)
   with patch.object(m.Path,'home',return_value=home),patch.object(m,'find_base',return_value=base),patch.object(m,'maintenance_gid',return_value=os.getegid()),patch.object(m,'maintainable',return_value=True),patch.object(m,'records',return_value={}),patch.object(m,'approval_snapshot',return_value={'base_state':'unchanged'}),patch.object(m,'stage_base',side_effect=fake_stage) as stage,patch.object(m,'main',side_effect=dispatch),contextlib.redirect_stdout(io.StringIO()):
    self.assertEqual(original(args),0)
   stage.assert_called_once();self.assertEqual(len(nested),1);self.assertIn('--promote',nested[0]);self.assertNotIn('--apply',nested[0])

 def test_real_initial_staging_preview_and_apply_are_automatic(self):
  import test_promote_miniforge as promotion_tests
  import test_repeat_promotion as repeat_tests
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory).resolve();home=root/'home';home.mkdir()
   base,old_stage,before,after,summary,save=promotion_tests.PromotionTests().fixture(root)
   shutil.rmtree(old_stage);installed=dict(before);after['old-runtime']=dict(before['old-runtime'])
   bad=''.join(cert['pem'] for cert in repeat_tests.fixtures)
   good=next(m.ssl.DER_cert_to_PEM_cert(cert) for cert in m.ssl.create_default_context().get_ca_certs(binary_form=True)
             if not m.blocked_pem_entries(m.ssl.DER_cert_to_PEM_cert(cert)))
   (base/'ssl').mkdir();(base/'ssl/cacert.pem').write_text(good+bad)
   source=root/'os.pem';source.write_text(good+bad);source_before=source.read_bytes();calls=[]
   original={str(p.relative_to(base)):p.read_bytes() for p in base.rglob('*') if p.is_file()}
   def fake(argv,**kwargs):
    program=argv[4];values=argv[5:];calls.append(values)
    runtime=Path(argv[0]).parent.parent
    if program==m.CURL_PROBE:data={'version':'8.23.0','loaded_libcurl':'8.23.0'}
    elif program==m.AUDIT:
     meta=m.records(runtime)
     data={'python':list(m.version(meta['python']['version'])),'packages':{'pip':meta['pip']['version'],'certifi':meta['certifi']['version']},'bundles':{}}
    elif values[:1]==['__cse_solver_probe__']:data={'solver':'libmamba','success':True}
    elif '--show' in values:data={}
    elif values[:1]==['search']:data={'conda':[{'version':m.CONDA_MINIMUM}]}
    elif '--explicit' in values:return subprocess.CompletedProcess(argv,0,'@EXPLICIT\n','')
    elif values[:1]==['info']:data={'platform':'linux-64'}
    elif values[:1]==['create']:
     if '--dry-run' in values:data={'success':True,'actions':{'LINK':list(after.values())}}
     else:
      candidate=Path(values[values.index('-p')+1]);save(candidate,after)
      (candidate/'bin').mkdir();(candidate/'bin/python').touch();(candidate/'bin/conda').touch()
      (candidate/'ssl').mkdir();(candidate/'ssl/cacert.pem').write_text(good+bad)
      data={'success':True}
    elif values[:1]==['install']:
     if '--dry-run' in values:data={'success':True,'actions':{'LINK':list(after.values()),'UNLINK':list(before.values())}}
     else:installed.clear();installed.update(after);save(base,installed);(base/'bin/curl').touch();data={'success':True}
    else:data={'success':True}
    return subprocess.CompletedProcess(argv,0,json.dumps(data),'')
   with patch.object(m.Path,'home',return_value=home),patch.object(m,'find_base',return_value=base),patch.object(m,'maintenance_gid',return_value=os.getegid()),patch.object(m,'maintainable',return_value=True),patch.object(m,'system_bundle',return_value=source),patch.object(m,'public_permissions',return_value=[]),patch.object(m.subprocess,'run',side_effect=fake),contextlib.redirect_stdout(io.StringIO()) as output:
    self.assertEqual(m.main(['--promote']),0,output.getvalue())
    pointer=m.approval_scope(base)/'latest.json';review_dir=Path(json.loads(pointer.read_text())['directory'])
    review=json.loads((review_dir/'review.json').read_text());self.assertEqual(review['kind'],'stage')
    self.assertEqual(original,{str(p.relative_to(base)):p.read_bytes() for p in base.rglob('*') if p.is_file()})
    self.assertEqual(m.main(['--promote','--apply']),0,output.getvalue())
   self.assertEqual(installed,after);self.assertEqual(source.read_bytes(),source_before)
   self.assertFalse(m.blocked_pem_entries((base/'ssl/cacert.pem').read_text()))
   self.assertEqual(len([call for call in calls if call[:1]==['create']]),2)  # One dry run and one private install.



if __name__=='__main__':unittest.main()
