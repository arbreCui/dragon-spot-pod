"""Pure V5 tests: mocked recipes and synthetic byte fixtures only; no installed libraries or native commands."""
from contextlib import redirect_stdout
import copy
import base64
import hashlib
import gzip
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import prefix_control_build_v5 as worker
import test_prefix_control_build_v3 as fixtures


class RecipeTests(unittest.TestCase):
    setUp = fixtures.RecipeTests.setUp
    dependencies = fixtures.RecipeTests.dependencies

    def all_jobs(self):
        jobs = worker.metadata_jobs(self.tools, self.build)
        jobs += worker.compilation_jobs(self.manifest, self.tools, self.build, self.order, sys.executable)
        for index in range(7):
            jobs.append(worker.dependency_job(self.tools, self.build, index))
            jobs += worker.closure_jobs(self.tools, self.build, index, self.dependencies(index))
        return jobs

    def test_complete_117_job_projection_matches_executed_frozen_recipe_with_mock_tools(self):
        """Run the original Python recipe, replacing only tool execution with facts.

        Both recipe code paths really stage their fixture and parse dependencies;
        native binaries are neither compiled nor run. This catches order, flags,
        cwd, timeout, linking and rebinding drift in the new projection.
        """
        base = worker.frozen.load(worker.frozen.BASE_BUILDER, 'v4_recipe_equivalence_fixture')
        input_root = self.root/'input-root'
        input_root.mkdir()
        for row in self.manifest['sources']:
            source = input_root/row['path']
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text('! fixture\n')
            row['sha256'] = base.sha(source)
        dependency_script = input_root/'make_depend.py'
        dependency_script.write_text('def parse_file(name): return []\n'
            'def build_dep_graph(files): return ({}, {})\n'
            'def topo_sort(files, graph): return list(reversed(files))\n')
        self.manifest['sources'].append(dict(path='make_depend.py', destination='script/make_depend.py',
            role='build_script', sha256=base.sha(dependency_script)))
        manifest_path = input_root/'manifest.json'
        manifest_path.write_text(json.dumps(self.manifest))
        for alias in self.tools.values():
            path = Path(alias)
            path.parent.mkdir(exist_ok=True)
            path.write_text('fixture tool; never executed\n')
        libraries = self.root/'libraries'
        libraries.mkdir()
        for name in worker.frozen_worker.LIBRARIES:
            (libraries/name).write_bytes(b'\xcf\xfa\xed\xfe'+b'fixture\n')
        captured = []
        outer = self
        class Commands:
            def __init__(self, output, env):
                self.output, self.env, self.rows = output, env, []
            def run(self, label, argv, cwd=None, timeout=120, data=None, expected=None):
                outer.assertIsNone(data)
                outer.assertIsNone(expected)
                raw = dict(label=label, original_recipe_argv=[str(x) for x in argv],
                    cwd=str(cwd or self.output), timeout_seconds=timeout)
                captured.append(raw)
                self.rows.append(dict(raw, returncode=0, timed_out=False))
                if label.startswith('link-'):
                    (outer.build/'runtime'/label.removeprefix('link-')).write_bytes(b'\xcf\xfa\xed\xfefixture')
                if label.startswith('locate-'):
                    return str(libraries/label.removeprefix('locate-'))+'\n'
                if label.startswith('dependencies-'):
                    index = [Path(name).name for name in worker.frozen_worker.RUNTIME_ORDER].index(label.removeprefix('dependencies-'))
                    return outer.dependencies(index)
                if label.startswith('fc-') and not label.endswith('version'):
                    return outer.tools['fc']+'\n'
                if label == 'sdk-path':
                    return str(outer.root/'sdk')+'\n'
                return 'fixture metadata\n'
        base.ROOT, base.MANIFEST = input_root, manifest_path
        base.Commands = Commands
        base.check_sources = lambda: self.manifest
        base.executable = lambda value, search_path=None: Path(self.tools.get(str(value), str(value)))
        base.shutil = SimpleNamespace(which=lambda *a, **kw: None, copyfile=shutil.copyfile)
        base.platform = SimpleNamespace(system=lambda: 'Darwin', machine=lambda: 'arm64')
        with redirect_stdout(io.StringIO()):
            status = base.build(SimpleNamespace(output=str(self.build), fc=self.tools['fc'],
                cc=self.tools['cc'], cpp=self.tools['cpp'], jobs=1))
        self.assertEqual(status, 0)
        generated = self.all_jobs()
        self.assertEqual(len(captured), 117)
        self.assertEqual(len(generated), 117)
        self.assertEqual(captured, [{key: row[key] for key in
            ('label', 'original_recipe_argv', 'cwd', 'timeout_seconds')} for row in generated])
        for row in generated:
            self.assertEqual(row['argv'], worker.frozen.legacy().bounded_compiler_argv(row['label'], row['original_recipe_argv']))

    def test_all_117_only_gc_differs_from_v3(self):
        old = fixtures.RecipeTests.all_jobs(self)
        new = self.all_jobs()
        self.assertEqual(len(new), 117)
        self.assertEqual(len({row['label'] for row in new}), 117)
        for before, after in zip(old, new):
            self.assertEqual({k:v for k,v in before.items() if k != 'argv'},
                             {k:v for k,v in after.items() if k != 'argv'})
            self.assertEqual(after['argv'], [value.replace('--param=ggc-min-expand=0', '--param=ggc-min-expand=5')
                .replace('--param=ggc-min-heapsize=1024', '--param=ggc-min-heapsize=4096') for value in before['argv']])

    def test_original_optimization_fp_and_debug_preserved(self):
        for row in self.all_jobs():
            if row['label'].startswith('base-'):
                self.assertIn('-j1', row['argv'])
                self.assertIn('opt=-O2 -ffp-contract=off -fno-fast-math -g0', row['argv'])
                self.assertEqual(row['timeout_seconds'], 900)
                for field in ('FFLAGS=', 'FFLAG77='):
                    value = next(x for x in row['argv'] if x.startswith(field))
                    self.assertTrue(value.endswith(' '.join(worker.QUALIFIED_GC)))
            elif row['label'].startswith(('overlay-', 'compile-')):
                for flag in ('-O2', '-ffp-contract=off', '-fno-fast-math', '-g'):
                    self.assertIn(flag, row['argv'])
                self.assertEqual(row['argv'][-2:], list(worker.QUALIFIED_GC))
            else:
                self.assertEqual(row['argv'], row['original_recipe_argv'])

    def test_metadata_and_links_not_parameterized(self):
        for row in self.all_jobs():
            if not row['label'].startswith(('base-', 'overlay-', 'compile-')):
                self.assertFalse(any('ggc-' in arg for arg in row['argv']))
                self.assertEqual(row['argv'], row['original_recipe_argv'])

    def test_reject_missing_duplicate_or_unknown_gc(self):
        old = fixtures.RecipeTests.all_jobs(self)
        for row in [old[9], old[13]]:
            mutations = [row['argv']+['--param=ggc-min-expand=0'], row['argv']+['--param=unknown=1'],
                [x.replace('--param=ggc-min-expand=0', '--param=ggc-min-expand=1') for x in row['argv']],
                [x.replace('--param=ggc-min-expand=0', '') for x in row['argv']]]
            for argv in mutations:
                with self.subTest(label=row['label'], argv=argv), self.assertRaises(Exception):
                    worker.gc5_argv(row['label'], argv, row['original_recipe_argv'])

    def test_reject_second_conversion(self):
        row = self.all_jobs()[13]
        with self.assertRaises(Exception):
            worker.qualified_job(row)

    def test_reject_original_gc_injection(self):
        old = fixtures.RecipeTests.all_jobs(self)[13]
        for original in (old['original_recipe_argv']+['--param=ggc-min-expand=0'],
                         ['arbitrary --param=ggc-min-expand=5']+old['original_recipe_argv']):
            with self.assertRaises(Exception):
                worker.gc5_argv(old['label'], old['argv'], original)

    def test_reject_unknown_job_fields_and_types(self):
        row = fixtures.RecipeTests.all_jobs(self)[13]
        for value in (dict(row, gc_policy=worker.GC_POLICY), dict(row, argv=tuple(row['argv'])),
                      dict(row, argv=[None]), dict(row, label=None)):
            with self.assertRaises(Exception):
                worker.qualified_job(value)

    def test_reject_incomplete_overlay_closure(self):
        for order in (self.order[:-1], self.order+[self.order[0]], self.order[:-1]+['other']):
            with self.assertRaises(Exception):
                worker.compilation_jobs(self.manifest, self.tools, self.build, order, sys.executable)

    def test_closure_rejects_unknown_dependency(self):
        with self.assertRaises(Exception):
            worker.closure_jobs(self.tools, self.build, 0, 'header\n\t/tmp/unknown.dylib (1)\n')


class WorkerProtocolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.control = Path(self.temp.name).resolve()
        self.started = time.monotonic()-1
        self.paths = dict(worker.PATHS, control=str(self.control))
        self.addCleanup(patch.stopall)
        patch.object(worker, 'C', self.control).start()
        patch.object(worker, 'PATHS', self.paths).start()
        self.receipt = dict(copy_qualification_pin={'path':str(self.control/'COPY_QUALIFICATION.json.gz')}, operation='build', paths=self.paths, limits={'wall':300}, tool_aliases={}, tool_pins={},
            gc_qualification_pin={'path':str(self.control/'GC_QUALIFICATION.json.gz')})
        self.preppin = {'path':str(self.control/'PREPARATION_BUILD.json.gz')}
        self.claimpin = {'path':str(self.control/'BUILD_LAUNCH.json.gz')}
        self.request = dict(schema=worker.REQUEST_SCHEMA, stage='prepare', owner_start=self.started, paths=self.paths,
            tools=dict(aliases={}, pins={}), preparation_pin=self.preppin, build_claim_pin=self.claimpin,
            gc_qualification_pin=self.receipt['gc_qualification_pin'], copy_qualification_pin=self.receipt['copy_qualification_pin'], completed_commands_pin={'path':'completed'},
            state_pin=None, bundle_path=str(self.control/'bundle.json.gz'), state_path=str(self.control/'state.json.gz'))
        self.claim = dict(schema='SPOT_PREFIX_PACKAGING_BUILD_LAUNCH_V1', operation='build', owner_started=self.started,
            owner_pid=os.getppid(), preparation_pin=self.preppin, limits=self.receipt['limits'],
            paths=self.paths, transport_started=False)
        self.state = dict(schema='old', report={}, issued_jobs=[], stage_history=[], owner_start=self.started,
            next_stage='metadata', source_manifest_sha256='digest', env={})
        patch.object(worker.frozen_worker, 'read_pin', side_effect=self.read).start()
        patch.object(worker, 'validate_launch', return_value=self.claim).start()
        self.gate = Mock()
        patch.object(worker.frozen_worker, 'WriteGate', return_value=self.gate).start()
        self.qual = patch.object(worker, 'validate_qualification').start()
        self.manifest_pin = {'path':str(self.control/'INSTALLED_LIBRARIES.json.gz')}
        self.copyqual = patch.object(worker, 'validate_copy_lineage', return_value=(self.manifest_pin,{})).start()
        patch.object(worker, '_verify_loaded_sources').start()
        self.prepare = patch.object(worker.frozen_worker, 'prepare_state', return_value=(self.state, [])).start()
        self.published = []
        patch.object(worker.frozen_worker, '_write_json', side_effect=self.write).start()
        self.validator = Mock()

    def read(self, value):
        return self.receipt if value == self.preppin else []

    def write(self, gate, path, value):
        self.published.append((path, copy.deepcopy(value)))
        return {'path':str(path), 'sha256':'fixture', 'size_bytes':1}

    def invoke(self):
        return worker.run_worker(self.request, {'path':'request'}, validate_receipt=self.validator)

    def test_build_state_report_bundle_share_fixed_qualification(self):
        result = self.invoke()
        self.assertEqual(result['status'], worker.STATUS)
        self.validator.assert_called_once_with(self.receipt, self.gate.checkpoint)
        self.qual.assert_called_once()
        state, bundle = [row[1] for row in self.published]
        self.assertEqual(state['schema'], worker.STATE_SCHEMA)
        self.assertEqual(bundle['schema'], worker.BUNDLE_SCHEMA)
        for record in (state, state['report'], bundle, result):
            self.assertEqual(record['gc_qualification_pin'], self.receipt['gc_qualification_pin'])
            self.assertEqual(record['gc_policy'], worker.GC_POLICY)
            self.assertEqual(record['copy_qualification_pin'], self.receipt['copy_qualification_pin'])
            self.assertEqual(record['installed_libraries_pin'], self.manifest_pin)

    def test_unknown_request_parameter_refused_before_prepare(self):
        self.request['gc_policy'] = dict(worker.GC_POLICY)
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_unqualified_receipt_cannot_issue_jobs(self):
        self.validator.side_effect = RuntimeError('qualification not closed')
        with self.assertRaisesRegex(RuntimeError, 'qualification not closed'): self.invoke()
        self.prepare.assert_not_called()
        self.assertEqual(self.published, [])

    def test_probe_receipt_cannot_run_build(self):
        self.receipt['operation'] = 'probe'
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_historical_preparation_path_refused(self):
        self.preppin['path'] = str(self.control/'PREPARATION.json.gz')
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_clock_cannot_reset_or_expire(self):
        for value in (time.monotonic()-301, time.monotonic()+10, True):
            self.request['owner_start'] = value
            with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_probe_claim_cannot_run_build(self):
        self.claim['operation'] = 'probe'
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_unknown_claim_fields_cannot_run_build(self):
        self.claim['arbitrary'] = 'option'
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_foreign_paths_and_output_refused(self):
        self.request['bundle_path'] = '/tmp/not-authorized-bundle'
        with self.assertRaises(Exception): self.invoke()
        self.prepare.assert_not_called()

    def test_copy_qualification_refusal_stops_before_export(self):
        self.copyqual.side_effect = RuntimeError('copy not closed')
        with self.assertRaisesRegex(RuntimeError, 'copy not closed'): self.invoke()
        self.prepare.assert_not_called()

    def resume(self,stage):
        self.request.update(stage=stage,state_pin={'path':'saved-state'})
        self.state.update(schema=worker.STATE_SCHEMA,next_stage=stage,paths=self.paths,
            preparation_pin=self.preppin,build_claim_pin=self.claimpin,
            gc_qualification_pin=self.receipt['gc_qualification_pin'],
            copy_qualification_pin=self.receipt['copy_qualification_pin'],
            installed_libraries_pin=self.manifest_pin,gc_policy=worker.GC_POLICY)
        self.state['report'].update(gc_qualification_pin=self.receipt['gc_qualification_pin'],
            copy_qualification_pin=self.receipt['copy_qualification_pin'],
            installed_libraries_pin=self.manifest_pin,gc_policy=worker.GC_POLICY)
        patch.object(worker.frozen_worker,'read_pin',side_effect=lambda p:
            self.state if p==self.request['state_pin'] else self.read(p)).start()
        patch.object(worker.frozen_worker,'validate_completed',return_value={}).start()

    def test_library_stage_calls_new_copy_without_mutating_frozen_dispatch(self):
        self.resume('libraries')
        with patch.object(worker,'libraries_state',return_value=[]) as new,\
             patch.object(worker.frozen_worker,'libraries_state',side_effect=AssertionError('frozen copy called')):
            self.invoke()
        new.assert_called_once_with(self.state,self.receipt,{},self.gate,{})

    def test_final_rechecks_installed_input_before_frozen_finalization(self):
        self.resume('final');calls=[]
        with patch.object(worker,'recheck_library_inputs',side_effect=lambda *a:calls.append('recheck')),\
             patch.object(worker.frozen_worker,'finalize_state',side_effect=lambda *a:(calls.append('final'),{'path':'candidate'})[1]):
            self.invoke()
        self.assertEqual(calls,['recheck','final'])

    def test_final_library_identity_failure_prevents_candidate_staging(self):
        self.resume('final')
        with patch.object(worker,'recheck_library_inputs',side_effect=RuntimeError('library changed')),\
             patch.object(worker.frozen_worker,'finalize_state') as final:
            with self.assertRaisesRegex(RuntimeError,'library changed'):self.invoke()
        final.assert_not_called()

    def test_saved_copy_qualification_cannot_change_between_stages(self):
        self.resume('libraries');self.state['copy_qualification_pin']={'path':'wrong'}
        with patch.object(worker,'libraries_state') as copy_stage:
            with self.assertRaises(Exception):self.invoke()
        copy_stage.assert_not_called()


class LibraryFixture(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve();self.control=self.root/'control';self.control.mkdir()
        self.packaging=self.control/'packaging';self.packaging.mkdir()
        self.paths={name:str(self.root/name) for name in ('export','build','candidate')}
        self.paths['control']=str(self.control)
        self.addCleanup(patch.stopall)
        patch.object(worker,'C',self.packaging).start();patch.object(worker,'OLD_C',self.control).start()
        patch.object(worker,'PATHS',self.paths).start()
        self.installed=self.root/'installed';self.installed.mkdir()
        self.cache=self.root/'cache';self.cache.mkdir()
        self.aliases=self.root/'aliases';self.aliases.mkdir()
        self.rows={};entries=[]
        for index,name in enumerate(worker.LIBRARIES):
            source=self.installed/name
            source.write_bytes(b'\xcf\xfa\xed\xfe'+bytes([index+1])*300000)
            os.link(source,self.cache/name)
            alias=self.aliases/('link-'+name);alias.symlink_to(source)
            data=(str(alias)+'\n').encode()
            log=dict(path='/private/tmp/a1b2a3-prefix-build-20261029-09/logs/locate-'+name+'.log',
                     size_bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
            self.rows[name]=dict(locate_output=str(alias),source_pin=worker.installed_pin(source),locate_log_pin=log)
            entries.append(dict(pin=log,content_base64=base64.b64encode(data).decode()))
        self.archive=dict(schema='SPOT_PREFIX_GC_METADATA_ARCHIVE_V1',files={entry['pin']['path']:entry for entry in entries})
        self.archive_path=self.control/'FAILED_BUILD_METADATA.json.gz'
        self.archive_pin=self.save(self.archive_path,self.archive)
        self.manifest=dict(schema=worker.LIBRARY_SCHEMA,status=worker.LIBRARY_STATUS,
                           metadata_archive_pin=self.archive_pin,libraries=self.rows)
        self.manifest_path=self.packaging/'INSTALLED_LIBRARIES.json.gz'
        self.manifest_pin=self.save(self.manifest_path,self.manifest)
        self.gate=SimpleNamespace(started=time.monotonic(),paths={k:Path(v) for k,v in self.paths.items()},
                                  before_write=Mock(),checkpoint=Mock())

    def save(self,path,value):
        path.write_bytes(gzip.compress(worker.frozen_worker.encode(value),mtime=0))
        return worker.pin(path)

    def refresh_manifest(self):
        self.manifest_pin=self.save(self.manifest_path,self.manifest)

    def target(self,name=None,location='runtime/lib'):
        result=Path(self.paths['build'])/location/(name or worker.LIBRARIES[0])
        result.parent.mkdir(parents=True,exist_ok=True)
        return result


class InstalledIdentityTests(LibraryFixture):
    def test_hardlinked_installed_source_is_accepted_but_ordinary_pin_remains_strict(self):
        source=self.installed/worker.LIBRARIES[0]
        self.assertEqual(worker.installed_pin(source)['identity'][3],2)
        with self.assertRaises(Exception):worker.pin(source)
        with self.assertRaises(Exception):worker.installed_pin(source,single_link=True)

    def test_manifest_reads_archived_locate_without_reading_old_tmp(self):
        original=Path.open
        def opener(path,*args,**kwargs):
            self.assertFalse(str(path).startswith('/private/tmp/a1b2a3-prefix-build-20261029-09'))
            return original(path,*args,**kwargs)
        with patch.object(Path,'open',opener):
            self.assertEqual(worker.read_installed_manifest(self.manifest_pin),self.manifest)

    def test_missing_or_extra_library_refused(self):
        original=copy.deepcopy(self.manifest['libraries'])
        for rows in ({},dict(original,extra=original[worker.LIBRARIES[0]])):
            self.manifest['libraries']=rows;self.refresh_manifest()
            with self.assertRaises(Exception):worker.read_installed_manifest(self.manifest_pin)

    def test_manifest_status_schema_and_path_refused(self):
        for key,value in (('status','old'),('schema','old')):
            old=self.manifest[key];self.manifest[key]=value;self.refresh_manifest()
            with self.assertRaises(Exception):worker.read_installed_manifest(self.manifest_pin)
            self.manifest[key]=old
        with self.assertRaises(Exception):worker.read_installed_manifest(dict(self.manifest_pin,path='/foreign'))

    def test_archived_locate_changed_or_missing_refused(self):
        original=copy.deepcopy(self.archive['files']);key=next(iter(original))
        wrong=copy.deepcopy(original);wrong[key]['content_base64']=base64.b64encode(b'wrong').decode()
        missing=dict(original);missing.pop(key)
        for changed in (wrong,missing):
            archive=dict(self.archive,files=changed)
            self.manifest['metadata_archive_pin']=self.save(self.archive_path,archive);self.refresh_manifest()
            with self.assertRaises(Exception):worker.read_installed_manifest(self.manifest_pin)

    def test_archive_pin_change_refused(self):
        self.archive_path.write_bytes(b'changed')
        with self.assertRaises(Exception):worker.read_installed_manifest(self.manifest_pin)

    def test_alias_redirect_refused(self):
        name=worker.LIBRARIES[0];alias=Path(self.rows[name]['locate_output']);alias.unlink()
        alias.symlink_to(self.installed/worker.LIBRARIES[1])
        with self.assertRaises(Exception):worker.check_library_input(name,self.rows[name])

    def test_changed_source_bytes_or_link_count_refused(self):
        name=worker.LIBRARIES[0];source=self.installed/name
        os.link(source,self.cache/'extra')
        with self.assertRaises(Exception):worker.check_library_input(name,self.rows[name])
        (self.cache/'extra').unlink();source.write_bytes(b'changed')
        with self.assertRaises(Exception):worker.check_library_input(name,self.rows[name])

    def test_source_inode_replacement_with_identical_bytes_refused(self):
        name=worker.LIBRARIES[0];source=self.installed/name;data=source.read_bytes()
        source.unlink();source.write_bytes(data)
        with self.assertRaises(Exception):worker.check_library_input(name,self.rows[name])

    def test_installed_pin_refuses_symlink_and_directory(self):
        for path in (Path(self.rows[worker.LIBRARIES[0]]['locate_output']),self.installed):
            with self.assertRaises(Exception):worker.installed_pin(path)


class CopyTests(LibraryFixture):
    def copy(self,**kwargs):
        name=worker.LIBRARIES[0]
        return worker.copy_installed_library(self.gate,name,self.rows[name],self.output,**kwargs)

    def setUp(self):
        super().setUp();self.output=self.target()

    def test_only_installed_source_hardlink_is_accepted(self):
        result=self.copy()
        self.assertEqual(result['source_pin']['identity'][3],2)
        self.assertEqual(result['target_pin']['identity'][3],1)
        self.assertEqual(self.output.read_bytes(),(self.installed/worker.LIBRARIES[0]).read_bytes())
        self.assertEqual(result['source_pin']['sha256'],result['target_pin']['sha256'])
        self.assertEqual(self.output.stat().st_mode & 0o777,0o755)
        self.assertEqual(self.gate.before_write.call_args_list[0].args,(self.output,300004,'build'))
        self.assertGreater(self.gate.checkpoint.call_count,1)

    def test_existing_destination_not_overwritten(self):
        self.output.write_bytes(b'keep')
        with self.assertRaises(Exception):self.copy()
        self.assertEqual(self.output.read_bytes(),b'keep')

    def test_symlink_destination_refused(self):
        self.output.symlink_to(self.installed/worker.LIBRARIES[0])
        with self.assertRaises(Exception):self.copy()
        self.assertTrue(self.output.is_symlink())

    def test_foreign_destination_refused(self):
        self.output=self.root/'foreign.dylib'
        with self.assertRaises(Exception):self.copy()
        self.assertFalse(self.output.exists())

    def test_gate_refuses_before_destination_creation(self):
        self.gate.before_write.side_effect=RuntimeError('budget exceeded')
        with self.assertRaisesRegex(RuntimeError,'budget exceeded'):self.copy()
        self.assertFalse(self.output.exists())

    def test_copy_tracks_created_inode_for_independent_cleanup(self):
        made=[];result=self.copy(created=made)
        self.assertEqual(made,[dict(path=str(self.output),device=self.output.stat().st_dev,inode=self.output.stat().st_ino)])
        self.assertEqual(result['name'],worker.LIBRARIES[0])

    def test_source_change_during_copy_refused(self):
        mutated=False
        def checkpoint():
            nonlocal mutated
            if self.output.exists() and not mutated:
                mutated=True
                with (self.installed/worker.LIBRARIES[0]).open('ab') as stream:stream.write(b'x')
        self.gate.checkpoint.side_effect=checkpoint
        with self.assertRaises(Exception):self.copy()

    def test_source_open_race_refused(self):
        original=Path.open;source=self.installed/worker.LIBRARIES[0];opens=0
        def opener(path,*args,**kwargs):
            nonlocal opens
            if path==source and args and args[0]=='rb':
                opens+=1
                if opens==2:
                    data=source.read_bytes();source.unlink();source.write_bytes(data)
            return original(path,*args,**kwargs)
        with patch.object(Path,'open',opener),self.assertRaises(Exception):self.copy()

    def test_destination_hardlink_added_during_copy_refused(self):
        linked=False
        def checkpoint():
            nonlocal linked
            if self.output.exists() and not linked:
                linked=True;os.link(self.output,self.root/'not-authorized-link')
        self.gate.checkpoint.side_effect=checkpoint
        with self.assertRaises(Exception):self.copy()


class OfflineCopyCheckTests(LibraryFixture):
    def invoke(self):return worker.run_copy_check(self.manifest_pin,self.gate)

    def test_three_synthetic_inputs_copy_compare_and_exact_cleanup(self):
        report=self.invoke()
        self.assertEqual(report['status'],'PASS_INSTALLED_COPY_CHECK_NO_NATIVE')
        self.assertEqual([r['name'] for r in report['copies']],list(worker.LIBRARIES))
        self.assertTrue(all(r['bytes_equal'] for r in report['copies']))
        self.assertEqual(set(report['copies'][0]),{'name','source_pin','target_pin','locate_output','bytes_equal'})
        self.assertTrue(report['cleanup']['complete'])
        self.assertTrue(report['cleanup']['build_root_removed'])
        self.assertEqual(report['cleanup']['targets_removed'],[str(Path(self.paths['build'])/'copy-check'/name) for name in worker.LIBRARIES])
        self.assertFalse(Path(self.paths['build']).exists())
        self.assertEqual(report['native_commands_executed'],0)
        self.assertIsNone(report['failure'])

    def test_existing_build_role_is_never_removed(self):
        build=Path(self.paths['build']);build.mkdir();keep=build/'keep';keep.write_bytes(b'keep')
        with self.assertRaises(Exception):self.invoke()
        self.assertEqual(keep.read_bytes(),b'keep')

    def test_midcopy_failure_preserves_error_and_cleans_owned_partial_output(self):
        original=worker.copy_installed_library;calls=0
        def fail_second(*args,**kwargs):
            nonlocal calls
            calls+=1
            if calls==2:raise RuntimeError('synthetic second copy refusal')
            return original(*args,**kwargs)
        with patch.object(worker,'copy_installed_library',fail_second):report=self.invoke()
        self.assertEqual(report['status'],'FAIL_INSTALLED_COPY_CHECK_RETAINED')
        self.assertIn('synthetic second copy',report['failure']['message'])
        self.assertTrue(report['cleanup']['complete'])
        self.assertEqual(len(report['copies']),1)
        self.assertFalse(Path(self.paths['build']).exists())

    def test_unknown_file_blocks_cleanup_instead_of_deleting_it(self):
        original=worker.copy_installed_library
        def insert(*args,**kwargs):
            result=original(*args,**kwargs)
            (Path(self.paths['build'])/'foreign').write_bytes(b'keep')
            return result
        with patch.object(worker,'copy_installed_library',insert):report=self.invoke()
        self.assertEqual(report['status'],'FAIL_INSTALLED_COPY_CHECK_RETAINED')
        self.assertFalse(report['cleanup']['complete'])
        self.assertEqual((Path(self.paths['build'])/'foreign').read_bytes(),b'keep')

    def test_expired_or_different_owner_gate_refused(self):
        self.gate.started=time.monotonic()-301
        with self.assertRaises(Exception):self.invoke()
        self.gate.started=time.monotonic();self.gate.paths['build']=self.root/'other'
        with self.assertRaises(Exception):self.invoke()


class PackagingStagesTests(LibraryFixture):
    def setUp(self):
        super().setUp()
        (Path(self.paths['build'])/'runtime/lib').mkdir(parents=True)
        self.state=dict(report={},paths=self.paths)
        self.receipt={'tool_aliases':{'otool':'/tool/otool'}}
        self.completed={'locate-'+name:row for name,row in self.rows.items()}

    def invoke(self):
        with patch.object(worker.frozen_worker,'tool_output',side_effect=lambda row:row['locate_output']+'\n'):
            return worker.libraries_state(self.state,self.receipt,self.completed,self.gate,self.manifest)

    def test_exact_three_input_identities_and_original_next_job(self):
        jobs=self.invoke()
        self.assertEqual(jobs,[worker.frozen_worker.dependency_job(self.receipt['tool_aliases'],self.paths['build'],0)])
        self.assertEqual(self.state['report']['compiler_runtime_libraries'],{n:r['source_pin'] for n,r in self.rows.items()})
        self.assertEqual(self.state['report']['compiler_runtime_library_aliases'],{n:r['locate_output'] for n,r in self.rows.items()})
        worker.recheck_library_inputs(self.state,self.manifest,lambda:None)

    def test_new_compiler_locate_cannot_substitute_input(self):
        with patch.object(worker.frozen_worker,'tool_output',return_value='/other'),self.assertRaises(Exception):
            worker.libraries_state(self.state,self.receipt,self.completed,self.gate,self.manifest)
        self.assertEqual(list((Path(self.paths['build'])/'runtime/lib').iterdir()),[])

    def test_final_recheck_rejects_alias_or_identity_change(self):
        self.invoke();self.state['report']['compiler_runtime_library_aliases'][worker.LIBRARIES[0]]='/foreign'
        with self.assertRaises(Exception):worker.recheck_library_inputs(self.state,self.manifest,lambda:None)


class QualificationAndClockTests(LibraryFixture):
    def test_copy_lineage_requires_fixed_success_and_same_pin(self):
        path=self.packaging/'COPY_QUALIFICATION.json.gz'
        value=dict(schema=worker.COPY_SCHEMA,status=worker.COPY_STATUS,manifest_pin=self.manifest_pin)
        qp=self.save(path,value);request=receipt=dict(copy_qualification_pin=qp)
        self.assertEqual(worker.validate_copy_lineage(request,receipt,lambda:None),(self.manifest_pin,self.manifest))
        with self.assertRaises(Exception):worker.validate_copy_lineage(dict(copy_qualification_pin={}),receipt,lambda:None)
        value['status']='old';qp=self.save(path,value)
        with self.assertRaises(Exception):worker.validate_copy_lineage(dict(copy_qualification_pin=qp),dict(copy_qualification_pin=qp),lambda:None)

    def test_gc_qualification_stays_in_original_scope(self):
        value=dict(schema=worker.QUALIFICATION_SCHEMA,status=worker.QUALIFICATION_STATUS,
            gc_policy=worker.GC_POLICY,baseline_gc_policy=worker.BASELINE_POLICY,scope=str(self.control))
        qp=self.save(self.control/'GC_QUALIFICATION.json.gz',value)
        request=receipt=dict(gc_qualification_pin=qp)
        self.assertEqual(worker.validate_qualification(request,receipt,lambda:None),value)
        qp=self.save(self.packaging/'GC_QUALIFICATION.json.gz',value)
        with self.assertRaises(Exception):worker.validate_qualification(dict(gc_qualification_pin=qp),dict(gc_qualification_pin=qp),lambda:None)

    def test_packaging_launch_owner_clock_and_parent_control(self):
        started=time.monotonic();pp={'path':str(self.packaging/'PREPARATION_BUILD.json.gz')}
        value=dict(schema='SPOT_PREFIX_PACKAGING_BUILD_LAUNCH_V1',operation='build',owner_started=started,
            owner_pid=os.getppid(),preparation_pin=pp,limits={'host_seconds':300},paths=self.paths,transport_started=False)
        path=self.packaging/'BUILD_LAUNCH.json.gz';lp=self.save(path,value)
        request=dict(build_claim_pin=lp,owner_start=started,preparation_pin=pp)
        self.assertEqual(worker.validate_launch(request,dict(limits=value['limits'])),value)
        value['owner_pid']=os.getpid();request['build_claim_pin']=self.save(path,value)
        with self.assertRaises(Exception):worker.validate_launch(request,dict(limits=value['limits']))

    def test_source_count_is_111_without_changing_old_closure(self):
        for count in (95,103,110,112):
            with self.assertRaises(Exception):worker._verify_loaded_sources({'source_pins':{str(i):{} for i in range(count)}},lambda:None)

    def test_frozen_recipe_functions_reused_directly(self):
        for name in ('gc5_argv','qualified_job','metadata_jobs','compilation_jobs','dependency_job','closure_jobs'):
            self.assertIs(getattr(worker,name),getattr(worker.gc_worker,name))


if __name__ == '__main__':unittest.main()


