"""Pure terminal permanent-binding proof tests; no collector or native run."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import a1b2a3_terminal_binding_resources as b
import test_a1b2a3_active_build_binding as oldtests

REFUSAL = (RuntimeError, ValueError)


def pin(name):
    return dict(path=str(b.C/name), size_bytes=1, sha256='a'*64)


def translated(value):
    """Rebind only manufactured values, never old modules or their globals."""
    if isinstance(value, dict):
        return {translated(k): translated(v) for k,v in value.items()}
    if isinstance(value, list): return [translated(v) for v in value]
    if isinstance(value, tuple): return tuple(translated(v) for v in value)
    if isinstance(value, str):
        for before,after in ((str(oldtests.b.CONTROL),str(b.C)),
                (oldtests.b.PATHS['build'],b.PATHS['build']),
                (oldtests.b.PATHS['export'],b.PATHS['export']),
                (oldtests.b.PATHS['candidate'],b.PATHS['candidate']),
                ('prefix_forward_active_worker.py','prefix_forward_terminal_worker.py'),
                ('SPOT_PREFIX_FORWARD_ACTIVE_', 'SPOT_PREFIX_FORWARD_TERMINAL_'),
                (oldtests.b.MODE,b.MODE)):
            value=value.replace(str(before),str(after))
        return value
    return value


def supervisor_fixture(rebind=True):
    gate,prep,manifest,jobs,workers,order=translated(oldtests.fixture(rebind))
    for row in (gate,prep):
        row.update(paths=dict(b.PATHS),limits=dict(b.LIMITS),resource_caps=dict(b.CAPS))
    prep['source_closure_sha256']=b.digest(prep['source_pins'])
    gate['source_closure_sha256']=prep['source_closure_sha256']
    return gate,prep,manifest,jobs,workers,order


class MemoryRegistry:
    def __init__(self, docs): self.docs=docs;self.pins={}
    def doc(self,path,expected=None):
        actual=pin(str(Path(path).relative_to(b.C)))
        if expected is not None: b.same_pin(expected,actual)
        self.pins[str(path)]=actual
        return deepcopy(self.docs[str(path)]),actual


def compiler_fixture(rebind=True):
    reg,gate,prep,pp,jobs,order=oldtests.chain_fixture(rebind)
    gate,prep,pp,jobs,order=translated((gate,prep,pp,jobs,order))
    for row in (gate,prep):
        row.update(paths=dict(b.PATHS),limits=dict(b.LIMITS),resource_caps=dict(b.CAPS))
    return MemoryRegistry(translated(reg.docs)),gate,prep,pp,jobs,order


def thin(kind=2,**changes):
    row=dict(magic=0xfeedfacf,cpu=0x0100000c,subtype=0,kind=kind,
             commands=1,command_bytes=8,flags=0,reserved=0)
    row.update(changes)
    return struct.pack('<8I',*row.values())+bytes(8)


def fat(payload,wide=False):
    offset=16384
    row=struct.pack('>IIQQII',0x0100000c,0,offset,len(payload),14,0) if wide else \
        struct.pack('>5I',0x0100000c,0,offset,len(payload),14)
    head=struct.pack('>II',0xcafebabf if wide else 0xcafebabe,1)+row
    return head+bytes(offset-len(head))+payload


def header(name,raw):
    return b.runtime_header_role(name,len(raw),lambda offset,count: raw[offset:offset+count])


def terminal_fixture():
    gate=dict(schema=b.GATE_SCHEMA,status=b.GATE_STATUS,owner_pid=123,
        owner_started=100.,elapsed_seconds=250.,finished_monotonic=350.,
        peak_process_tree_bytes=400*2**20,sampled_tree_peak_bytes=300*2**20,
        conservative_hwm_sum_bytes=400*2**20,supervisor_peak_rss_bytes=32*2**20)
    end=dict(gate,report_pin=pin('BUILD_GATE.json.gz'),publication_complete=True,
        finalization_error=None,transport_started=False,elapsed_seconds=251.,finished_monotonic=351.)
    tool=dict(calls=[dict(exit_code=0,output=json.dumps(end))])
    return tool,end['report_pin'],gate


def boundary_fixture():
    sources={f'/source/{i}.py':dict(path=f'/source/{i}.py',size_bytes=1,sha256='a'*64) for i in range(282)}
    anchors={p['path']:p for p in (pin('bridge.json.gz'),pin('bridge-tool.json'))}
    bridge=dict(old_basis=dict(root_paths=[f'/historical/{i}' for i in range(215)]))
    prep=dict(authorization_pin=pin('RESOURCE_AUTHORIZATION.json.gz'),
        tool_pins={'fc':pin('fc')},tool_aliases={'fc':'/alias/fc'},environment={'threads':1})
    baseline=dict(schema=b.preparation_module.BASELINE_SCHEMA,status=b.preparation_module.BASELINE_STATUS,
        transport_started=False,compiler_started=False,source_pins=sources,source_closure_sha256=b.digest(sources),
        bridge_pins=dict(zip(('bridge_pin','bridge_tool_pin'),anchors.values())),
        root_paths=bridge['old_basis']['root_paths'],native_inventory={'report':pin('report')},
        budget={},**prep)
    return baseline,sources,bridge,anchors,prep


def resource_fixture():
    sources=boundary_fixture()[1]
    roots=[f'/historical/{i}' for i in range(215)]+list(b.RESOURCE_PATHS.values())
    roles={k:dict(path=v,bytes=10,source_bytes=9) for k,v in b.proposal.PATHS.items()}
    expected=dict(values={'disk':1},gates={'disk':True,'source':True},root_count=221)
    value=dict(schema=b.SCHEMA,status=b.STATUS,source_count=282,root_count=221,
        source_pins=sources,source_closure_sha256=b.digest(sources),anchors={},
        root_paths=roots,physical_envelopes=dict(b.proposal.PHYSICAL),source_envelopes=dict(b.proposal.SOURCE),
        external_envelope_bytes=b.proposal.EXTERNAL,role_usage=roles,
        native_pool=dict(current_source_bytes=10,current_bytes=20,external_bytes=4),
        fd_observation={'bytes':3},filesystem_free_bytes=999,forecast=expected,budget={},
        **dict.fromkeys(b.proposal.NOT_ADMITTED,False))
    return value,expected


class RuntimeHeaderTests(unittest.TestCase):
    def test_all_seven_roles_accept_actual_arm64_kinds(self):
        for name in b.RUNTIME_NAMES:
            result=header(name,thin(6 if name.startswith('lib/') else 2))
            self.assertEqual(result['role'],'dylib' if name.startswith('lib/') else 'executable')
            self.assertEqual(result['architecture'],'arm64')

    def test_legal_archival_fat32_and_fat64_dylib(self):
        for wide in (False,True):
            result=header('lib/libgcc_s.1.1.dylib',fat(thin(6),wide))
            self.assertEqual(result['container'],'fat');self.assertEqual(result['slice_offset'],16384)

    def test_wrong_role_architecture_or_header_is_rejected(self):
        for key,value in [('magic',0),('cpu',0x01000007),('kind',1),('commands',0),
                          ('command_bytes',7),('command_bytes',16),('reserved',1)]:
            with self.subTest(field=key),self.assertRaises(REFUSAL):header('Dragon',thin(**{key:value}))
        with self.assertRaises(REFUSAL):header('lib/libgcc_s.1.1.dylib',thin(2))
        with self.assertRaises(REFUSAL):header('../Dragon',thin())
        with self.assertRaises(REFUSAL):header('Dragon',b'short')

    def test_fat_offsets_lengths_alignment_and_reserved_are_bounded(self):
        for offset,replacement in [(16,struct.pack('>I',0)),(20,struct.pack('>I',0xffffffff)),
                                   (24,struct.pack('>I',32)),(8,struct.pack('>I',0x01000007))]:
            raw=bytearray(fat(thin(6)));raw[offset:offset+4]=replacement
            with self.subTest(offset=offset),self.assertRaises(REFUSAL):header('lib/libgcc_s.1.1.dylib',bytes(raw))
        raw=bytearray(fat(thin(6),True));raw[36:40]=struct.pack('>I',1)
        with self.assertRaises(REFUSAL):header('lib/libgcc_s.1.1.dylib',bytes(raw))

    def test_fat_duplicate_or_overlapping_slices_refused(self):
        for cpu in (0x0100000c,0x01000007):
            row=struct.pack('>5I',cpu,0,16384,40,14)
            initial=struct.pack('>II',0xcafebabe,2)+struct.pack('>5I',0x0100000c,0,16384,40,14)+row
            raw=initial+bytes(16384-len(initial))+thin(6)
            with self.subTest(cpu=cpu),self.assertRaises(REFUSAL):header('lib/libgcc_s.1.1.dylib',raw)

    def test_short_read_cannot_pass_valid_file_size(self):
        with self.assertRaises(REFUSAL):b.runtime_header_role('Dragon',40,lambda offset,count:b'')


class BuildTerminalTests(unittest.TestCase):
    def test_actual_closed_zero_and_complete_publication(self):
        tool,rp,gate=terminal_fixture();result=b.validate_build_terminal(tool,rp,gate)
        self.assertTrue(result['publication_complete']);self.assertEqual(result['exit_code'],0)

    def test_boolean_nonzero_running_or_multiple_json_exit_rejected(self):
        for field,value in [('exit_code',True),('exit_code',1),('session_id',9)]:
            tool,rp,gate=terminal_fixture();tool['calls'][-1][field]=value
            with self.subTest(field=field,value=value),self.assertRaises(REFUSAL):b.validate_build_terminal(tool,rp,gate)
        tool,rp,gate=terminal_fixture();tool['calls'][-1]['output']='{}\n'+tool['calls'][-1]['output']
        with self.assertRaises(REFUSAL):b.validate_build_terminal(tool,rp,gate)

    def test_report_identity_original_clock_rss_and_nontransport_are_exact(self):
        for key,value in [('report_pin',pin('other.json.gz')),('owner_pid',124),('owner_started',101.),
                ('elapsed_seconds',300.),('peak_process_tree_bytes',512*2**20),('publication_complete',False),
                ('finalization_error','lost output'),('transport_started',True)]:
            tool,rp,gate=terminal_fixture();end=json.loads(tool['calls'][-1]['output']);end[key]=value
            tool['calls'][-1]['output']=json.dumps(end)
            with self.subTest(field=key),self.assertRaises(REFUSAL):b.validate_build_terminal(tool,rp,gate)


class CompleteBuildTests(unittest.TestCase):
    def test_complete_110_and_117_commands_keep_actual_reap_and_clock(self):
        for rebind,count in ((False,110),(True,117)):
            gate,prep,manifest,jobs,workers,order=supervisor_fixture(rebind)
            result=b.validate_supervisor(gate,prep,manifest,recipe_rows=jobs,expected_workers=workers,overlay_order=order)
            self.assertEqual(result['commands'],count);self.assertTrue(result['all_children_reaped'])
            self.assertEqual(result['shared_clock_seconds'],300)

    def test_old_schema_scope_raw_reap_or_timeout_cannot_migrate(self):
        for field,value in [('schema',oldtests.b.GATE_SCHEMA),('paths',dict(oldtests.b.PATHS)),
                ('resource_caps',dict(oldtests.b.CAPS)),('transport_started',True),('all_children_reaped',False)]:
            gate,prep,manifest,jobs,workers,order=supervisor_fixture();gate[field]=value
            with self.subTest(field=field),self.assertRaises(REFUSAL):
                b.validate_supervisor(gate,prep,manifest,recipe_rows=jobs,expected_workers=workers,overlay_order=order)
        gate,prep,manifest,jobs,workers,order=supervisor_fixture();gate['commands'][5]['raw_status']=256
        with self.assertRaises(REFUSAL):
            b.validate_supervisor(gate,prep,manifest,recipe_rows=jobs,expected_workers=workers,overlay_order=order)

    def test_all_eighteen_stages_consume_exact_request_and_command_prefix(self):
        for rebind in (False,True):
            reg,gate,prep,pp,jobs,order=compiler_fixture(rebind)
            rows,workers,proof,state=b.compiler_evidence(reg,gate,prep,pp,jobs=jobs,order=order)
            self.assertEqual(len(proof),18);self.assertEqual(len(workers),18);self.assertEqual(len(rows),len(jobs))
            self.assertEqual(state['runtime_index'],7)

    def test_old_worker_identity_missing_state_or_changed_command_refused(self):
        for case in ('schema','clock','prefix','gc'):
            reg,gate,prep,pp,jobs,order=compiler_fixture()
            request=reg.docs[str(b.C/'REQUEST_01.json.gz')]
            if case=='schema':request['schema']=oldtests.b.REQUEST_SCHEMA
            elif case=='clock':request['owner_start']+=1
            elif case=='prefix':reg.docs[str(b.C/'COMMANDS_01.json.gz')]=[]
            else:request['gc_qualification_pin']=pin('different-gc.json.gz')
            with self.subTest(case=case),self.assertRaises(REFUSAL):
                b.compiler_evidence(reg,gate,prep,pp,jobs=jobs,order=order)


class SourceBoundaryTests(unittest.TestCase):
    def test_complete282_and_explicit_path_keyed_bridge_anchors(self):
        sources=boundary_fixture()[1];roleanchors=dict(bridge_pin=pin('bridge'),bridge_tool_pin=pin('tool'))
        with patch.object(b.proposal,'frozen_basis',return_value=({},roleanchors)), \
                patch.object(b.proposal,'current_sources',return_value=sources):
            actual,anchors=b.current_sources()
        self.assertEqual(actual,sources);self.assertEqual(set(anchors),{p['path'] for p in roleanchors.values()})

    def test_missing_current_source_refused(self):
        sources=boundary_fixture()[1];sources.pop(next(iter(sources)))
        with patch.object(b.proposal,'frozen_basis',return_value=({},{})), \
                patch.object(b.proposal,'current_sources',return_value=sources),self.assertRaises(REFUSAL):b.current_sources()

    def test_frozen_boundary_keeps_doc_archival_and_binds_all_other_identity(self):
        args=boundary_fixture();args[0]['document_pin']=pin('HISTORICAL_DOC')
        with patch.object(b.preparation_module,'validate_budget'):
            self.assertEqual(b.validate_frozen_boundary(*args),args[0])
        for key,value in [('source_closure_sha256','b'*64),('root_paths',[]),('bridge_pins',{}),
                ('authorization_pin',pin('other')),('tool_aliases',{}),('environment',{}),
                ('native_inventory',{}),('transport_started',True),('compiler_started',True)]:
            args=boundary_fixture();args[0][key]=value
            with patch.object(b.preparation_module,'validate_budget'),self.subTest(field=key),self.assertRaises(REFUSAL):
                b.validate_frozen_boundary(*args)


class ResourceLedgerTests(unittest.TestCase):
    def check(self,value,expected):
        with patch.object(b.proposal,'frozen_basis',return_value=({},{})), \
                patch.object(b.proposal,'validate_source_union') as sources, \
                patch.object(b.proposal,'complete_roots',return_value=resource_fixture()[0]['root_paths']), \
                patch.object(b.proposal,'live_projected',return_value=expected) as forecast, \
                patch.object(b.preparation_module,'validate_budget'):
            result=b.validate_resources(value)
        return result,sources,forecast

    def test_complete221_native_backup_and_unlinked_bytes_counted(self):
        value,expected=resource_fixture();result,sources,forecast=self.check(value,expected)
        self.assertIs(result,value);sources.assert_called_once_with({},value['source_pins'])
        forecast.assert_called_once_with({},20,3,999,other_actual_bytes=50)

    def test_missing_root_native_backup_or_source_and_credit_refused(self):
        for field,replacement in [('root_count',220),('source_count',281),('root_paths',[]),
                ('anchors',{'changed':1}),('external_envelope_bytes',0),('physical_envelopes',{}),
                ('source_envelopes',{}),('forecast',{'gates':{'disk':True}})]:
            value,expected=resource_fixture();value[field]=replacement
            with self.subTest(field=field),self.assertRaises(REFUSAL):self.check(value,expected)
        for role in ('backup','build'):
            value,expected=resource_fixture();del value['role_usage'][role]
            with self.subTest(role=role),self.assertRaises(REFUSAL):self.check(value,expected)

    def test_every_actual_role_pool_and_cap_boundary_refused(self):
        for role in b.proposal.PATHS:
            for field,limit in [('bytes',b.proposal.PHYSICAL[role]),('source_bytes',b.proposal.SOURCE[role])]:
                value,expected=resource_fixture();value['role_usage'][role][field]=limit
                with self.subTest(role=role,field=field),self.assertRaises(REFUSAL):self.check(value,expected)
        for field,limit in [('current_bytes',b.proposal.PHYSICAL_POOL_BYTES),
                ('current_source_bytes',b.proposal.SOURCE_POOL_BYTES),('external_bytes',b.proposal.EXTERNAL)]:
            value,expected=resource_fixture();value['native_pool'][field]=limit
            with self.subTest(field=field),self.assertRaises(REFUSAL):self.check(value,expected)

    def test_no_new_execution_authority_and_all_gates_required(self):
        for field in b.proposal.NOT_ADMITTED:
            value,expected=resource_fixture();value[field]=True
            with self.subTest(field=field),self.assertRaises(REFUSAL):self.check(value,expected)
        value,expected=resource_fixture();expected['gates']['source']=False
        with self.assertRaises(REFUSAL):self.check(value,expected)

    def test_publication_only_uses_fixed_new_host_control(self):
        with patch.object(b.preparation_module,'publish',return_value={'saved':True}) as output:
            self.assertEqual(b.publish(b.C/'HOST_BINDING.json.gz',{}),{'saved':True})
            output.assert_called_once()
        for path in (b.C/'HOST_BINDINGevil.json.gz',b.C/'EXECUTION_PLAN.json.gz',b.C.parent/'HOST_BINDING.json.gz'):
            with patch.object(b.preparation_module,'publish') as output,self.subTest(path=path),self.assertRaises(REFUSAL):
                b.publish(path,{})
            output.assert_not_called()


if __name__ == '__main__': unittest.main()
