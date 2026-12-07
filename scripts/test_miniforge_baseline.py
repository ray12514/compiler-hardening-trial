"""Compare historical inventories without mistaking dependencies for intent."""
import contextlib
import importlib.util
import io
import json
import builtins
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('maintenance_baseline',Path(__file__).with_name('patch_miniforge_trust.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class BaselineTests(unittest.TestCase):
 def test_original_yaml_install_spec_is_sufficient_without_an_old_inventory(self):
  original=self.root/'original-environment.yml'
  original.write_text('name: original-base\nchannels: [conda-forge]\nprefix: /old/installation\ndependencies:\n  - python=3.12\n  - "mpi4py>=3" # originally requested\n')
  with patch.object(m,'find_base') as find,patch.object(m.subprocess,'run') as run,contextlib.redirect_stdout(io.StringIO()):
   result=m.main(['--compare-spec',str(original),'--current-inventory',str(self.current_file),'--comparison-output',str(self.root/'spec-report')])
  self.assertEqual(result,1);find.assert_not_called();run.assert_not_called()
  report=json.loads((self.root/'spec-report/comparison.json').read_text())
  self.assertEqual(report['missing_required_requests'],['mpi4py'])
  rows={row['package']:row for row in report['packages']}
  self.assertEqual(rows['mpi4py']['role'],'required')
  self.assertEqual(rows['python']['status'],'changed-version')
  self.assertEqual(rows['suite']['status'],'not-listed')
  self.assertEqual(report['source_kind'],'installation-specification')
  self.assertNotIn('old-runtime',rows)

 def test_original_text_install_spec_alone_marks_its_names_required(self):
  original=self.root/'original-packages.txt';original.write_text('# requested applications\npython\nmpi4py # retain this application\n')
  with contextlib.redirect_stdout(io.StringIO()) as output:
   result=m.main(['--compare-spec',str(original),'--current-inventory',str(self.current_file)])
  self.assertEqual(result,1);self.assertIn('mpi4py | required | missing-required',output.getvalue())

 def test_yaml_safe_loader_rejects_executable_tags(self):
  original=self.root/'unsafe.yml'
  original.write_text('dependencies: !!python/object/apply:os.system ["touch should-not-exist"]\n')
  with patch.object(m.subprocess,'run') as run,self.assertRaisesRegex(RuntimeError,'Invalid YAML'):
   m.load_package_baseline(original,required=True)
  run.assert_not_called()

 def test_missing_local_yaml_library_uses_only_the_selected_conda_parser(self):
  original=self.root/'original.yml';text='dependencies: [python, mpi4py]\n';original.write_text(text)
  native=Path('/selected/miniforge');real_import=builtins.__import__
  def no_local_yaml(name,*args,**kwargs):
   if name in ('yaml','ruamel.yaml'):raise ImportError(name)
   return real_import(name,*args,**kwargs)
  result=subprocess.CompletedProcess([],0,json.dumps({'dependencies':['python','mpi4py']}),'')
  previous=m.sys.dont_write_bytecode
  with patch('builtins.__import__',side_effect=no_local_yaml),patch.object(m.subprocess,'run',return_value=result) as run,patch.object(m,'find_base') as find:
   packages,info=m.load_package_baseline(original,required=True,yaml_prefix=native)
  self.assertEqual(set(packages),{'python','mpi4py'});find.assert_not_called()
  argv=run.call_args.args[0]
  self.assertEqual(argv[:4],['/selected/miniforge/bin/python','-I','-B','-c'])
  self.assertIn("typ='safe'",argv[4]);self.assertEqual(run.call_args.kwargs['input'],text)
  self.assertEqual(run.call_args.kwargs['env']['PYTHONDONTWRITEBYTECODE'],'1')
  self.assertEqual(m.sys.dont_write_bytecode,previous)

 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.root=Path(self.temp.name).resolve()
  self.before={'suite':{'version':'1','build':'old','depends':['mpi4py','old-runtime']},
               'mpi4py':{'version':'3.1.6','build':'py312_0','depends':['python']},
               'python':{'version':'3.12','build':'old'},'old-runtime':{'version':'1','build':'old'}}
  self.current={'suite':{'version':'2','build':'new','depends':['python']},'python':{'version':'3.14','build':'new'}}
  self.baseline=self.save('source-packages.json',self.before)
  self.current_file=self.save('current.json',self.current)
  self.required=self.save('required.json',{'dependencies':['suite','mpi4py']})

 def save(self,name,data):
  path=self.root/name;path.write_text(json.dumps(data));return path

 def compare(self,*extra):
  args=['--compare-baseline',str(self.baseline),'--current-inventory',str(self.current_file),*map(str,extra)]
  with patch.object(m,'find_base') as find,patch.object(m,'maintenance_gid') as group,patch.object(m.subprocess,'run') as run,contextlib.redirect_stdout(io.StringIO()) as output:
   result=m.main(args)
  find.assert_not_called();group.assert_not_called();run.assert_not_called()
  return result,output.getvalue()

 def test_required_mpi4py_remains_required_even_if_also_an_old_dependency(self):
  result,output=self.compare('--required-packages',self.required,'--comparison-output',self.root/'report')
  self.assertEqual(result,1)
  report=json.loads((self.root/'report/comparison.json').read_text())
  row=next(r for r in report['packages'] if r['package']=='mpi4py')
  self.assertEqual(row['status'],'missing-required');self.assertEqual(row['required_by'],['suite'])
  self.assertEqual(row['availability'],'not-tested');self.assertIn('mpi4py',output)
  self.assertEqual(report['missing_required_requests'],['mpi4py'])
  self.assertIn('--promote --add-package mpi4py',report['review_command'])

 def test_inventory_alone_does_not_prove_requested_or_dependency_roles(self):
  result,output=self.compare('--comparison-output',self.root/'unknown')
  self.assertEqual(result,1)
  report=json.loads((self.root/'unknown/comparison.json').read_text())
  row=next(r for r in report['packages'] if r['package']=='mpi4py')
  self.assertEqual(row['role'],'unknown');self.assertEqual(row['status'],'missing-unclassified')
  self.assertIn('does not establish package unavailability',output)

 def test_other_baseline_packages_can_change_when_required_names_are_present(self):
  self.current['mpi4py']={'version':'4.1','build':'new'}
  self.current_file.write_text(json.dumps(self.current))
  result,output=self.compare('--required-packages',self.required,'--comparison-output',self.root/'compatible')
  self.assertEqual(result,0)
  report=json.loads((self.root/'compatible/comparison.json').read_text())
  rows={row['package']:row for row in report['packages']}
  self.assertEqual(rows['old-runtime']['status'],'missing-not-required')
  self.assertEqual(rows['mpi4py']['status'],'changed-version')
  self.assertEqual(rows['mpi4py']['role'],'required')

 def test_explicit_urls_are_an_inventory_and_do_not_leak_channel_credentials(self):
  self.baseline=self.root/'original-explicit.txt'
  self.baseline.write_text('@EXPLICIT\nhttps://user:private-token@example.invalid/t/private-token/channel/linux-64/mpi4py-3.1.6-py312_0.conda#abc\n')
  result,output=self.compare('--comparison-output',self.root/'explicit')
  self.assertEqual(result,1)
  data=(self.root/'explicit/comparison.json').read_text()
  self.assertNotIn('private-token',data+output)
  row=next(r for r in json.loads(data)['packages'] if r['package']=='mpi4py')
  self.assertEqual(row['before_version'],'3.1.6');self.assertEqual(row['role'],'unknown')

 def test_live_prefix_comparison_reads_only_its_package_metadata(self):
  base=self.root/'base';meta=base/'conda-meta';meta.mkdir(parents=True)
  for name,record in self.current.items():(meta/(name+'.json')).write_text(json.dumps(dict(record,name=name)))
  original={str(p):p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
  with patch.object(m,'find_base') as find,patch.object(m.subprocess,'run') as run,contextlib.redirect_stdout(io.StringIO()):
   self.assertEqual(m.main([str(base),'--compare-baseline',str(self.baseline)]),1)
  find.assert_not_called();run.assert_not_called()
  self.assertEqual(original,{str(p):p.read_bytes() for p in self.root.rglob('*') if p.is_file()})

 def test_apply_is_rejected_before_any_read_or_write(self):
  with patch.object(m,'find_base') as find,contextlib.redirect_stderr(io.StringIO()):
   with self.assertRaises(SystemExit):m.main(['--compare-baseline','missing.json','--apply'])
  find.assert_not_called()

 def test_output_cannot_be_placed_inside_the_current_environment(self):
  base=self.root/'base';(base/'conda-meta').mkdir(parents=True)
  with contextlib.redirect_stdout(io.StringIO()),self.assertRaisesRegex(RuntimeError,'outside'):
   m.main([str(base),'--compare-baseline',str(self.baseline),'--comparison-output',str(base/'report')])
  self.assertFalse((base/'report').exists())

 def test_conda_list_json_and_environment_json_are_supported(self):
  for data in ([{'name':'mpi4py','version':'3.1.6','build_string':'py312_0','channel':'conda-forge'}],{'dependencies':['mpi4py=3.1.6=py312_0']}):
   with self.subTest(data=data):
    self.baseline.write_text(json.dumps(data))
    result,output=self.compare()
    self.assertEqual(result,1);self.assertIn('mpi4py | unknown | missing-unclassified',output)

 def test_full_inventory_cannot_masquerade_as_required_application_intent(self):
  with self.assertRaisesRegex(RuntimeError,'intent|Unsupported'):
   self.compare('--required-packages',self.baseline)
  explicit=self.root/'all-explicit.txt';explicit.write_text('@EXPLICIT\n')
  with self.assertRaisesRegex(RuntimeError,'not a required-application'):
   self.compare('--required-packages',explicit)

 def test_pip_records_and_sections_are_reported_as_unsupported(self):
  for data in ([{'name':'mpi4py','version':'3.1.6','build_string':'pypi_0','channel':'pypi'}],{'dependencies':['python',{'pip':['mpi4py']}]}):
   with self.subTest(data=data):
    self.baseline.write_text(json.dumps(data))
    with self.assertRaisesRegex(RuntimeError,'[Pp]ip'):self.compare()

 def test_existing_or_dangling_output_is_not_overwritten(self):
  existing=self.root/'keep';existing.mkdir();(existing/'marker').write_text('keep')
  with self.assertRaisesRegex(RuntimeError,'not overwritten'):self.compare('--comparison-output',existing)
  link=self.root/'link';link.symlink_to(self.root/'do-not-create')
  with self.assertRaisesRegex(RuntimeError,'not overwritten'):self.compare('--comparison-output',link)
  self.assertTrue(link.is_symlink());self.assertFalse((self.root/'do-not-create').exists())
  self.assertEqual((existing/'marker').read_text(),'keep')


if __name__=='__main__':unittest.main()
