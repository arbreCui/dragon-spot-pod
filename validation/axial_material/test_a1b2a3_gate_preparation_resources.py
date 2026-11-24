"""Pure two-envelope, provenance and live-accounting tests; no native fixtures."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import stat
import struct
from types import SimpleNamespace
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import a1b2a3_gate_preparation_resources as m


def fp(path, size=101):
    return dict(path=str(path), size_bytes=size, sha256='a'*64,
                identity=[1, 2, 33188, 1, size, 3, 4])


def new_sources():
    return {str(m.ROOT/name): fp(m.ROOT/name) for name in m.NEW_SOURCE_NAMES}


def header(kind=1, cpu=0x0100000c, magic=0xfeedfacf, commands=1, command_bytes=8):
    return struct.pack('<8I', magic, cpu, 0, kind, commands, command_bytes, 0, 0)


class SavedCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = json.loads(gzip.decompress(m.previous.ANCHOR.read_bytes()))['full_resources']

    def setUp(self):
        self.base = deepcopy(self.saved)


class AccountingTests(SavedCase):
    def test_two_pools_retained_with_distinct_physical_and_source_envelopes(self):
        old = deepcopy(self.base)
        result = m.projected(self.base, 1000)
        for key, delta in zip(m.FIELDS, (17, 5, 17, -17)):
            self.assertEqual(result['values'][key], old['values'][key]+delta*m.MIB)
        self.assertEqual(result['values'][m.FIELDS[0]], 7277215962)
        self.assertEqual(result['values'][m.FIELDS[1]], 364904074)
        self.assertEqual(m.CAPS['source_bytes']-result['values'][m.FIELDS[1]], 374)
        self.assertEqual(self.base, old)
        self.assertEqual(result['charged_root_count'], 205)
        self.assertEqual(result['root_paths'], old['root_paths'])
        self.assertEqual(result['inherited_pool_reused_bytes'], 0)
        self.assertEqual(result['additional_output_reserve_bytes'], 0)
        self.assertTrue(all(result['gates'].values()))

    def test_full_future_build_has_both_pools_and_five_complete_roots(self):
        result = m.future_build(self.base)
        for key, delta in zip(m.FIELDS, (743, 81, 1383, -1383)):
            self.assertEqual(result['values'][key], self.base['values'][key]+delta*m.MIB)
        self.assertEqual(result['values'][m.FIELDS[0]], 8038482138)
        self.assertEqual(result['values'][m.FIELDS[1]], 444595850)
        self.assertEqual(m.PROPOSED['source_bytes']-result['values'][m.FIELDS[1]], 374)
        self.assertEqual(result['root_paths'][:205], self.base['root_paths'])
        self.assertEqual(len(result['root_paths']), 210)
        self.assertEqual(result['physical_envelopes'], m.previous.PHYSICAL)
        self.assertEqual(result['source_envelopes'], m.previous.SOURCE)
        self.assertTrue(all(result['proposed_gates'].values()))

    def test_no_authority_and_no_old_full_build_capacity(self):
        for result in (m.projected(self.base), m.future_build(self.base)):
            for name in m.NOT_ADMITTED:
                self.assertIs(result[name], False)
        result = m.future_build(self.base, caps=m.CAPS)
        self.assertFalse(result['proposed_gates']['fresh'])
        self.assertFalse(result['proposed_gates']['source'])

    def test_materialization_does_not_refund_either_pool(self):
        self.assertEqual(m.projected(self.base)['values'],
                         m.projected(self.base, m.PHYSICAL_POOL_BYTES-1)['values'])

    def test_live_adjustment_matches_mutable_role_and_fd_arithmetic(self):
        v = self.base['values']
        result = m.live_projected(self.base,
            output_bytes=v['future_output_bytes']+100,
            control_bytes=v['admission_control_current_bytes']+200,
            backup_bytes=v['backup_current_bytes']+300,
            filesystem_free_bytes=self.base['filesystem_free_bytes']-600,
            open_unlinked_bytes=self.base['baseline_open_unlinked_bytes']+70,
            log_bytes=1000, actual_pool_bytes=50)
        reference = m.projected(self.base)
        self.assertEqual(result['values'][m.FIELDS[3]], reference['values'][m.FIELDS[3]])
        self.assertEqual(result['values'][m.FIELDS[0]], reference['values'][m.FIELDS[0]]+70)
        self.assertFalse(result['historical_roots_rescanned'])
        self.assertFalse(result['source_pins_checked_here'])
        self.assertEqual(result['free_materialization_credit_for_pools_bytes'], 0)

    def test_live_role_log_and_pool_boundaries_remain_strict(self):
        v = self.base['values']
        args = dict(output_bytes=v['future_output_bytes'],
                    control_bytes=v['admission_control_current_bytes'],
                    backup_bytes=v['backup_current_bytes'],
                    filesystem_free_bytes=self.base['filesystem_free_bytes'],
                    open_unlinked_bytes=0, log_bytes=0)
        for key, value, gate in (('output_bytes', 128*m.MIB, 'output'),
                                 ('control_bytes', 3*m.MIB, 'control'),
                                 ('backup_bytes', 2*m.MIB, 'control'),
                                 ('log_bytes', 32*m.MIB, 'log')):
            with self.subTest(key=key):
                self.assertFalse(m.live_projected(self.base, **dict(args, **{key: value}))['gates'][gate])
        for value in (True, -1, m.PHYSICAL_POOL_BYTES):
            with self.assertRaises(ValueError):
                m.projected(self.base, value)

    def test_optional_measured_free_can_only_adjust_free_field(self):
        old = m.projected(self.base)
        current = m.projected(self.base, filesystem_free=self.base['filesystem_free_bytes']-100)
        for key in m.FIELDS[:3]:
            self.assertEqual(current['values'][key], old['values'][key])
        self.assertEqual(current['values'][m.FIELDS[3]], old['values'][m.FIELDS[3]]-100)


class SourceTests(SavedCase):
    def test_all_232_mixed_sources_plus_exact_11(self):
        old = m.frozen_sources(self.base)
        self.assertEqual(len(old), 232)
        self.assertEqual(len(m.NEW_SOURCE_NAMES), 11)
        self.assertTrue(any(Path(name).suffix != '.py' for name in old))
        result = {**old, **new_sources()}
        self.assertEqual(len(m.validate_source_union(self.base, result, modules=[])), 243)

    def test_frozen_old6_and_old226_cannot_change(self):
        old = m.frozen_sources(self.base)
        names = [next(iter(self.base['source_pins'])), str(m.ROOT/m.previous.NEW_SOURCE_NAMES[0])]
        for name in names:
            bad = {**deepcopy(old), **new_sources()}
            bad[name]['identity'][1] += 1
            with self.subTest(name=name), self.assertRaises(ValueError):
                m.validate_source_union(self.base, bad, modules=[])

    def test_missing_new_source_or_extra_import_refused(self):
        sources = {**m.frozen_sources(self.base), **new_sources()}
        bad = dict(sources)
        del bad[next(iter(new_sources()))]
        with self.assertRaises(ValueError):
            m.validate_source_union(self.base, bad, modules=[])
        with self.assertRaises(ValueError):
            m.validate_source_union(self.base, sources,
                modules=[SimpleNamespace(__file__=str(m.ROOT/'hidden.py'))])
        m.validate_source_union(self.base, sources,
            modules=[SimpleNamespace(__file__=next(iter(new_sources())))])


class PoolTests(unittest.TestCase):
    def setUp(self):
        self.sources = new_sources()
        self.doc = fp(m.DOC, m.DOC_BASE_BYTES+123)
        self.rows = {str(m.C/'receipt.json'): fp(m.C/'receipt.json', 2345)}

    def call(self, **kw):
        return m.pool_usage(self.sources, self.rows, self.doc, **kw)

    def test_all_unknown_files_fd_sources_backups_and_doc_growth_count(self):
        result = self.call(temporary_bytes=400, open_unlinked_bytes=500, prospective_bytes=600)
        total = 11*101+123+2345+400+500
        self.assertEqual(result['current_bytes'], total)
        self.assertEqual(result['current_source_bytes'], total)
        self.assertEqual(result['projected_source_bytes'], total+600)
        self.assertEqual(result['inherited_pool_reused_bytes'], 0)

    def test_strict_source_pool_boundary_even_with_physical_headroom(self):
        remaining = m.SOURCE_POOL_BYTES-self.call()['current_source_bytes']
        self.assertEqual(self.call(prospective_bytes=remaining-1)['source_remaining_bytes'], 1)
        with self.assertRaises(ValueError):
            self.call(prospective_bytes=remaining)

    def test_new_doc_growth_starts_after_frozen_revision_only(self):
        self.assertEqual(self.call()['document_growth_bytes'], 123)
        self.doc['size_bytes'] = m.DOC_BASE_BYTES
        self.assertEqual(self.call()['document_growth_bytes'], 0)
        self.doc['size_bytes'] -= 1
        with self.assertRaises(ValueError):
            self.call()

    def test_no_missing_source_outside_artifact_or_invalid_integer(self):
        for key in ('temporary_bytes', 'open_unlinked_bytes', 'prospective_bytes'):
            for value in (-1, True, 1.2):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    self.call(**{key: value})
        self.rows = {str(m.OLD_C/'new'): fp(m.OLD_C/'new')}
        with self.assertRaises(ValueError):
            self.call()
        self.rows = {}
        del self.sources[next(iter(self.sources))]
        with self.assertRaises(ValueError):
            self.call()

    def test_verified_registered_object_exempts_only_source(self):
        path = str(m.C/'native.o')
        row = fp(path, 5*m.MIB)
        self.rows[path] = row
        registry = {path: dict(pin=row, kind='object')}
        with patch.object(m, 'read_binary_header', return_value=header()), \
             patch.object(m, 'pin', return_value=row):
            result = self.call(binary_registry=registry)
        self.assertEqual(result['registered_native_binary_bytes'], 5*m.MIB)
        self.assertEqual(result['current_bytes']-result['current_source_bytes'], 5*m.MIB)
        with self.assertRaises(ValueError):
            self.call()

    def test_registered_binary_never_exempts_physical_bytes(self):
        path = str(m.C/'native.o')
        row = fp(path, 16*m.MIB)
        self.rows[path] = row
        with patch.object(m, 'read_binary_header', return_value=header()), \
             patch.object(m, 'pin', return_value=row):
            with self.assertRaises(ValueError):
                self.call(binary_registry={path: dict(pin=row, kind='object')})

    def test_registration_identity_and_recheck_must_match(self):
        path = str(m.C/'native.o')
        row = fp(path, 4096)
        self.rows[path] = row
        wrong = deepcopy(row)
        wrong['identity'][1] += 1
        with self.assertRaises(ValueError):
            self.call(binary_registry={path: dict(pin=wrong, kind='object')})
        with patch.object(m, 'read_binary_header', return_value=header()), \
             patch.object(m, 'pin', return_value=wrong):
            with self.assertRaises(ValueError):
                self.call(binary_registry={path: dict(pin=row, kind='object')})

    def test_unknown_headers_mod_files_and_type_mismatch_cannot_exempt(self):
        path = str(m.C/'native.mod')
        row = fp(path, 4096)
        self.rows[path] = row
        with patch.object(m, 'read_binary_header', return_value=header()), \
             patch.object(m, 'pin', return_value=row):
            with self.assertRaises(ValueError):
                self.call(binary_registry={path: dict(pin=row, kind='object')})
        for raw in (b'not a native header', header(cpu=7), header(magic=0),
                    header(kind=6), header(commands=0), header(command_bytes=7)):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                m.binary_header_kind(raw, 4096)
        self.assertEqual(m.binary_header_kind(header(kind=2), 4096), 'executable')
        with self.assertRaises(ValueError):
            m.binary_header_kind(header(), 39)


class LiveInventoryTests(unittest.TestCase):
    @staticmethod
    def info(size, mode=stat.S_IFREG | 0o600, links=1):
        return SimpleNamespace(st_mode=mode, st_nlink=links, st_size=size)

    def test_growing_and_atomically_replaced_unknown_files_are_fully_charged(self):
        path = m.C/'compiling.o'
        for sizes in ((100, 300), (300, 100)):
            with patch.object(Path, 'lstat', side_effect=[self.info(n) for n in sizes]), \
                 patch.object(m, 'pin', side_effect=AssertionError('live unknown bytes must not be hashed')):
                row = m.live_file(path)
            self.assertEqual(row, dict(path=str(path), size_bytes=300))
            usage = m.pool_usage(new_sources(), {str(path): row}, fp(m.DOC, m.DOC_BASE_BYTES))
            self.assertEqual(usage['scope_bytes'], 300)
            self.assertEqual(usage['registered_native_binary_bytes'], 0)
            self.assertEqual(usage['current_bytes'], usage['current_source_bytes'])

    def test_removed_file_keeps_sampled_bytes_and_requires_independent_absence(self):
        path = m.C/'temporary.mod'
        with patch.object(Path, 'lstat', side_effect=[self.info(321), FileNotFoundError()]), \
             patch.object(m.os.path, 'lexists', return_value=False) as exists:
            self.assertEqual(m.live_file(path)['size_bytes'], 321)
            exists.assert_called_once_with(path)
        with patch.object(Path, 'lstat', side_effect=FileNotFoundError()), \
             patch.object(m.os.path, 'lexists', return_value=False):
            self.assertIsNone(m.live_file(path))
        with patch.object(Path, 'lstat', side_effect=FileNotFoundError()), \
             patch.object(m.os.path, 'lexists', return_value=True):
            with self.assertRaises(ValueError):
                m.live_file(path)

    def test_live_symlink_special_or_hardlink_transition_is_rejected(self):
        for changed in (self.info(10, stat.S_IFLNK | 0o777),
                        self.info(10, stat.S_IFIFO | 0o600), self.info(10, links=2)):
            with patch.object(Path, 'lstat', side_effect=[self.info(10), changed]):
                with self.assertRaises(ValueError):
                    m.live_file(m.C/'changing')

    def test_registered_binary_still_requires_exact_full_current_pin(self):
        path = str(m.C/'ready.o')
        saved = fp(path, 256)
        registry = {path: dict(pin=saved, kind='object')}
        directory = self.info(0, stat.S_IFDIR | 0o700)
        with patch.object(m.os.path, 'lexists', return_value=True), \
             patch.object(Path, 'lstat', return_value=directory), \
             patch.object(m.os, 'walk', return_value=[(str(m.C), [], ['ready.o'])]) as walk, \
             patch.object(m, 'live_file', return_value=dict(path=path, size_bytes=256)), \
             patch.object(m, 'pin', return_value=saved) as pinned:
            self.assertEqual(m.live_inventory(m.C, registry), {path: saved})
            self.assertIs(walk.call_args.kwargs['followlinks'], False)
            pinned.assert_called_once()
            changed = deepcopy(saved); changed['identity'][1] += 1
            pinned.return_value = changed
            with self.assertRaises(ValueError):
                m.live_inventory(m.C, registry)

    def test_directory_links_and_disappeared_registered_products_are_rejected(self):
        directory = self.info(0, stat.S_IFDIR | 0o700)
        with patch.object(m.os.path, 'lexists', return_value=True), \
             patch.object(Path, 'lstat', side_effect=[directory, directory, self.info(0, stat.S_IFLNK)]), \
             patch.object(m.os, 'walk', return_value=[(str(m.C), ['alias'], [])]):
            with self.assertRaises(ValueError):
                m.live_inventory(m.C)
        with patch.object(m.os.path, 'lexists', return_value=False):
            with self.assertRaises(ValueError):
                m.live_inventory(m.C, {str(m.C/'gone.o'): dict(pin={}, kind='object')})


class RetainedBinaryTests(unittest.TestCase):
    """Only successful child products from a closed failed run are reusable."""
    def setUp(self):
        import a1b2a3_gate_build_preparation as evidence
        self.evidence = evidence
        work = m.C/'NATIVE_001_WORK'
        self.src, self.obj, self.exe = map(str, (work/'input.f90', work/'input.o', work/'fixture'))
        self.pins = {name: fp(name, 512) for name in (self.src, self.obj, self.exe)}
        compact = lambda name: {key: self.pins[name][key] for key in ('path', 'size_bytes', 'sha256')}
        sources = {**new_sources(), **{str(m.ROOT/('old'+str(i)+'.f')):
                   fp(m.ROOT/('old'+str(i)+'.f')) for i in range(232)}}
        failure = dict(type='RuntimeError', message='retained local work limit', errno=None)
        commands = []
        for index, (source, output, compile_only) in enumerate(((self.src, self.obj, True), (self.obj, self.exe, False))):
            pid = 20+index
            child = dict(pid=pid, owner_pid=10, state='REAPED', reaped=True,
                ownership_valid=False, exit_status_observed=True, returncode=0, raw_status=0, events_dropped=0)
            cleanup = dict(schema='A1B2A3_HOST_REAPING_V1', cleanup_complete=True,
                exit_status_observed=True, deadline_exceeded=False, events_dropped=0,
                watcher=None, native=child, group_observations=dict(native=dict(state='ABSENT')))
            commands.append(dict(kind='compiler', argv=['/compiler']+(['-c'] if compile_only else [])+
                [source, '-o', output], source_pins={source: compact(source)}, product_pin=compact(output),
                pid=pid, returncode=0, raw_status=0, cleanup=cleanup, failure=None,
                launch_attempts=1, exit_status_observed=True, stdout_eof_observed=True,
                saved_stdout_exact_readback=True, raw_stdout_disk_bytes=0,
                elapsed_seconds=.1, wall_cap_seconds=20, cpu_cap_seconds=20))
        self.value = dict(schema='SPOT_GATE_PREPARATION_VALIDATION_V1',
            status='STOPPED_GATE_PREPARATION', mode='native', source_pins=sources,
            source_closure_sha256=m.digest(sources), failure=failure, limits=dict(m.LIMITS),
            transport_started=False, initialization_started=False, production_build_started=False,
            execution_admitted=False, compiler_started=True, native_fixture_started=False,
            elapsed_seconds=2., sampled_tree_peak_bytes=1000, conservative_tree_peak_bytes=2000,
            compiler_pin=dict(path='/compiler'), source_registrations={self.src: compact(self.src)},
            products={name: compact(name) for name in (self.obj, self.exe)}, commands=commands)
        self.rp = fp(m.C/'NATIVE_001/RESULT.json.gz')
        self.bp = fp(m.C/'BASIS_NATIVE_001.json.gz')
        self.basis = dict(source_pins=sources, source_closure_sha256=m.digest(sources), clean_retained_resources={})
        self.end = dict(status=self.value['status'], report_pin=self.rp, baseline_pin=self.bp,
            source_closure_sha256=m.digest(sources), source_count=243, root_count=205,
            failure=failure, compiler_started=True, native_fixture_started=False,
            transport_started=False, execution_admitted=False,
            budget=dict(elapsed_seconds=3., peak_rss_bytes=3000, host_seconds=300, rss_bytes=512*m.MIB, threads=1))
        self.tool = dict(calls=[dict(exit_code=1, output=json.dumps(self.end))])

    def collect(self):
        with ExitStack() as stack:
            stack.enter_context(patch.object(m, 'validate_source_union', return_value=self.value['source_pins']))
            stack.enter_context(patch.object(m, 'frozen_sources', return_value={}))
            stack.enter_context(patch.object(m, 'pin', side_effect=lambda name, *args: self.pins[str(name)]))
            stack.enter_context(patch.object(m, 'read_binary_header',
                side_effect=lambda name: header(kind=1 if str(name).endswith('.o') else 2)))
            stack.enter_context(patch.object(self.evidence, 'validate_bound_tools', return_value={}))
            stack.enter_context(patch.object(self.evidence, 'verify_command_output', return_value={}))
            return m.retained_registry_from_report(self.value, self.tool, self.rp, self.basis, self.bp)

    def test_failed_owner_exit_one_preserves_successful_object_and_executable(self):
        saved = deepcopy(self.value)
        result = self.collect()
        self.assertEqual(result, {self.obj: dict(pin=self.pins[self.obj], kind='object'),
                                  self.exe: dict(pin=self.pins[self.exe], kind='executable')})
        self.assertEqual(self.value, saved)
        self.assertEqual(self.value['status'], 'STOPPED_GATE_PREPARATION')

    def test_wrong_running_or_boolean_terminal_and_duplicate_json_are_refused(self):
        original = deepcopy(self.tool)
        for changes in (dict(exit_code=0), dict(exit_code=False), dict(session_id=2),
                        dict(output='{}\n'+original['calls'][0]['output'])):
            self.tool = deepcopy(original); self.tool['calls'][0].update(changes)
            with self.assertRaises((ValueError, RuntimeError)):
                self.collect()

    def test_report_pin_basis_or_historical_source_digest_mismatch_is_refused(self):
        original = deepcopy(self.end)
        for changes in (dict(report_pin={}), dict(baseline_pin={}),
                        dict(source_closure_sha256='0'*64), dict(source_count=232)):
            self.end = dict(original, **changes)
            self.tool['calls'][0]['output'] = json.dumps(self.end)
            with self.assertRaises((ValueError, RuntimeError)):
                self.collect()

    def test_unregistered_failed_or_unreaped_product_is_refused(self):
        original = deepcopy(self.value)
        mutations = (lambda v: v['commands'][0].update(returncode=1),
            lambda v: v['commands'][0].update(raw_status=True),
            lambda v: v['commands'][0]['cleanup']['native'].update(reaped=False),
            lambda v: v['commands'][0].update(saved_stdout_exact_readback=False),
            lambda v: v['commands'][0].update(launch_attempts=2),
            lambda v: v['commands'].pop(),
            lambda v: v['commands'].reverse())
        for mutate in mutations:
            self.value = deepcopy(original); mutate(self.value)
            with self.assertRaises((ValueError, RuntimeError)):
                self.collect()

    def test_current_product_bytes_and_compiler_output_path_must_match(self):
        self.pins[self.obj]['sha256'] = '0'*64
        with self.assertRaises((ValueError, RuntimeError)):
            self.collect()
        self.pins[self.obj]['sha256'] = 'a'*64
        self.value['commands'][0]['argv'][-1] = self.exe
        with self.assertRaises((ValueError, RuntimeError)):
            self.collect()


if __name__ == '__main__':
    unittest.main()
