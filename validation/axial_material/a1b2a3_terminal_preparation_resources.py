"""Approved terminal80 native/build/read-only ledger, retaining all old scopes.

The clean267 bridge is read before the explicit 282-source implementation is
used. All fifteen new Python files share the complete external1MiB reservation;
native16/4MiB contains generated files, evidence, document growth and temporaries.
This module starts no process and grants no transport permission.
"""
from __future__ import annotations
from copy import deepcopy
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tarfile
import time

import a1b2a3_terminal_resources as previous
import a1b2a3_gate_preparation_resources as binary

ROOT, DOC, OUT = previous.ROOT, previous.DOC, previous.OUT
MIB, GIB = 2**20, 2**30
need, integer, exact = previous.need, previous.integer, previous.exact
pin, verify, read, digest = previous.pin, previous.verify, previous.read, previous.digest
identity, gates, root_paths = previous.identity, previous.gates, previous.root_paths
historical = previous.previous.build
CAPS = PROPOSED = dict(fresh_bytes=67*2**27, source_bytes=518*MIB)
REFERENCE_CAPS = dict(previous.CAPS)
C = NATIVE = ROOT/'validation/artifacts/a1b2a3-terminal-native-preparation-20261102-01'
PATHS = dict(previous.PATHS)
RESOURCE_PATHS = dict(native=str(C), **PATHS)
PHYSICAL = dict(native=16*MIB, **previous.PHYSICAL)
SOURCE = dict(native=4*MIB, **previous.SOURCE)
PHYSICAL_POOL_BYTES, SOURCE_POOL_BYTES, EXTERNAL = 16*MIB, 4*MIB, MIB
POOL_BYTES = PHYSICAL_POOL_BYTES
LIMITS = dict(host_seconds=300, work_seconds=290, rss_bytes=512*MIB, threads=1,
              compiler_jobs=1, future_transport_seconds=20, future_transport_attempts_authorized=0)
FIELDS = previous.FIELDS
BASELINE = C/'CLEAN_267_BASELINE.json.gz'
BASELINE_TOOL = C/'CLEAN_267_TOOL_RETURN.json'
BASELINE_SHA = '0c108d4a709eb327e2cfb758b1de1166dfe50119521e1c474343fc9fa6af5669'
BASELINE_SCHEMA = 'SPOT_TERMINAL_PREPARATION_CLEAN_267_BRIDGE_V1'
BASELINE_STATUS = 'PASS_CLEAN_267_BRIDGE_APPROVED_NATIVE_BUILD_READONLY'
OLD_SOURCE_SHA = '113b8a07700d4ba2df63ad9d4426c2eb6fefcb529b4f0c7c11a317999ceac9c4'
DOC_BASE_BYTES = 619503
DOC_BASE_SHA = 'a5700425823c6fb91b5d1626b682e7c0d2ab2954070002c24c8bcb169eb1aa8b'
NEW_SOURCE_NAMES = (
    'runtime/a1b2a3/prefix_forward_terminal_native.py',
    'runtime/a1b2a3/test_prefix_forward_terminal_native.py',
    'validation/axial_material/a1b2a3_terminal_native_validation.py',
    'validation/axial_material/test_a1b2a3_terminal_native_validation.py',
    'validation/axial_material/a1b2a3_terminal_preparation_resources.py',
    'validation/axial_material/test_a1b2a3_terminal_preparation_resources.py',
    'runtime/a1b2a3/prefix_forward_terminal_supervisor.py',
    'runtime/a1b2a3/prefix_forward_terminal_worker.py',
    'runtime/a1b2a3/test_prefix_forward_terminal_entry.py',
    'validation/axial_material/a1b2a3_terminal_build_preparation.py',
    'validation/axial_material/test_a1b2a3_terminal_build_preparation.py',
    'validation/axial_material/a1b2a3_terminal_binding.py',
    'validation/axial_material/test_a1b2a3_terminal_binding.py',
    'validation/axial_material/a1b2a3_terminal_binding_resources.py',
    'validation/axial_material/test_a1b2a3_terminal_binding_resources.py',
)
STAGE_COUNTS = dict(native=6, build=11, complete=15)
SOURCE_COUNT = 282
NOT_ADMITTED = ('execution_admitted', 'transport_authorized', 'transport_started')
binary_header_kind, read_binary_header = binary.binary_header_kind, binary.read_binary_header
live_inventory = binary.live_inventory


def complete_roots(base):
    old = root_paths(base['old_basis']['root_paths'], 215)
    return root_paths([*old, *RESOURCE_PATHS.values()], 221)


def complete_values(base):
    """Pure full ledger: native16/4 + build649/75 + external1 + cap deltas."""
    values = deepcopy(base['clean_report']['forecast']['values'])
    physical, source = sum(PHYSICAL.values())+EXTERNAL, sum(SOURCE.values())+EXTERNAL
    sr, fr = CAPS['source_bytes']-REFERENCE_CAPS['source_bytes'], CAPS['fresh_bytes']-REFERENCE_CAPS['fresh_bytes']
    for key, delta in zip(FIELDS, (physical+sr, source, physical+sr+fr, -physical-sr-fr)):
        values[key] += delta
    return values


def validate_base(base):
    need(type(base) is dict and base.get('schema') == BASELINE_SCHEMA and
         base.get('status') == BASELINE_STATUS and base['compiler_started'] is False and
         base['transport_started'] is False, 'clean267 bridge without compilation or transport')
    sources = base['source_pins']
    need(type(sources) is dict and len(sources) == base['source_count'] == 267 and
         digest(sources) == base['source_closure_sha256'] == OLD_SOURCE_SHA and
         all(name == row['path'] for name, row in sources.items()), 'frozen267 full source identities')
    old = previous.validate_base(base['old_basis'])
    need(all(exact(sources[name], row) for name, row in old['source_pins'].items()) and
         set(sources)-set(old['source_pins']) == {str(ROOT/n) for n in previous.NEW_SOURCE_NAMES},
         'frozen261 plus exact terminal pure six')
    clean = base['clean_report']
    need(clean['status'] == 'PASS_INDEPENDENT_PURE_POOL_READONLY' and clean['source_count'] == 267 and
         clean['source_closure_sha256'] == OLD_SOURCE_SHA and
         exact(clean['new_source_pins'], {str(ROOT/n):sources[str(ROOT/n)] for n in previous.NEW_SOURCE_NAMES}) and
         clean['retained']['root_count'] == base['old_roots_retained'] == 215 and
         base['new_root_count'] == 216 and base['complete_root_count'] == 221 and
         all(v is True for v in clean['forecast']['gates'].values()), 'actual pure267 retained-root proof')
    complete_roots(base)
    need(exact(complete_values(base), base['complete_values']) and
         exact(gates(base['complete_values'], CAPS), base['complete_gates']) and
         all(base['complete_gates'].values()), 'full authorized conservative ledger')
    proposal, auth = base['proposal'], base['authorization']
    need(exact(proposal['paths'], RESOURCE_PATHS) and exact(proposal['new_sources'], list(NEW_SOURCE_NAMES)) and
         exact(proposal['physical_MiB'], dict((k,v//MIB) for k,v in {**PHYSICAL,'external':EXTERNAL}.items())) and
         exact(proposal['source_MiB'], dict((k,v//MIB) for k,v in {**SOURCE,'external':EXTERNAL}.items())) and
         exact(proposal['proposed_caps'], CAPS), 'all six roots and fifteen sources explicitly reserved')
    need(set(auth) == {'complete_build','fresh_bytes','native_preparation','new_identity_binding',
         'readonly_host','source_bytes','transport','user_text'} and auth['transport'] is False and
         all(auth[k] is True for k in ('complete_build','native_preparation','new_identity_binding','readonly_host')) and
         all(exact(auth[k],v) for k,v in CAPS.items()) and type(auth['user_text']) is str and auth['user_text'].strip(),
         'exact actual native/build/Host scope authorization; transport excluded')
    doc = base['document_pin']
    need(doc['path'] == str(DOC) and doc['size_bytes'] == DOC_BASE_BYTES and doc['sha256'] == DOC_BASE_SHA,
         'archived document accounting boundary')
    previous.previous.legacy.validate_budget(base['budget'])
    return base


def frozen_basis(check=lambda:None):
    base, bp = read(BASELINE, check); tool, tp = read(BASELINE_TOOL, check)
    need(bp['sha256'] == BASELINE_SHA, 'fixed actual clean267 bridge bytes')
    validate_base(base)
    end = previous.validate_terminal(base, bp, tool, BASELINE_STATUS)
    need(end['source_count'] == 267 and end['source_closure_sha256'] == OLD_SOURCE_SHA and
         end['root_count'] == 216 and end['complete_root_count'] == 221 and
         exact(end['complete_values'], base['complete_values']) and
         exact(end['complete_gates'], base['complete_gates']), 'complete actual bridge publication')
    return base, dict(bridge_pin=bp, bridge_tool_pin=tp)


def validate_source_union(base, sources, *, stage='complete', modules=None):
    validate_base(base)
    need(stage in STAGE_COUNTS, 'explicit source stage')
    old = base['source_pins']; names = {str(ROOT/n) for n in NEW_SOURCE_NAMES[:STAGE_COUNTS[stage]]}
    need(type(sources) is dict and len(sources) == 267+STAGE_COUNTS[stage] and
         set(sources) == set(old)|names and all(exact(sources[n],p) for n,p in old.items()),
         'explicit frozen267 source union; no hidden imports')
    need(all(n == p.get('path') for n,p in sources.items()) and
         all(Path(n).suffix == '.py' for n in names), 'complete old mixed sources plus new Python sources')
    for module in tuple(sys.modules.values()) if modules is None else modules:
        name = getattr(module, '__file__', None)
        if name:
            path = Path(name).absolute()
            if path.is_relative_to(ROOT) and path.suffix == '.py':
                need(str(path) in sources, 'undeclared dynamic project module: '+str(path))
    return sources


def implementation_inventory(check=lambda:None, *, require_all=True):
    rows = {}
    for name in NEW_SOURCE_NAMES:
        path = ROOT/name
        if os.path.lexists(path): rows[str(path)] = pin(path, check)
        else: need(not require_all, 'all fifteen implementation files must exist before validation')
    size = sum(integer(p['size_bytes']) for p in rows.values())
    need(size < EXTERNAL, 'all created fifteen-file implementation exceeds external1MiB')
    return rows


def current_sources(base, check=lambda:None, *, stage='complete'):
    validate_base(base)
    rows = implementation_inventory(check)
    sources = dict(base['source_pins'])
    for p in sources.values(): verify(p,check)
    sources.update({str(ROOT/n):rows[str(ROOT/n)] for n in NEW_SOURCE_NAMES[:STAGE_COUNTS[stage]]})
    return validate_source_union(base,sources,stage=stage)


def archive_member(archive_pin, name, check=lambda:None):
    verify(archive_pin,check); raw = None
    with tarfile.open(archive_pin['path'],mode='r|xz') as archive:
        for member in archive:
            check()
            if member.name == name:
                need(raw is None and member.isfile() and 0 <= member.size < 2*MIB, 'unique bounded archive member')
                raw = archive.extractfile(member).read(2*MIB)
                need(len(raw) == member.size, 'complete original archived bytes')
    need(raw is not None, 'archived document member missing'); verify(archive_pin,check)
    return raw


def archived_document(base,check=lambda:None):
    retained,rp = read(base['closeout_retention_pin']['path'],check)
    need(exact(rp,base['closeout_retention_pin']) and retained['document_reconstruction_exact'] is True and
         exact(retained['document_pin'],base['document_pin']), 'old document restore proof')
    delta_raw = archive_member(retained['archive_pin'],retained['document_delta_member'],check)
    expected = retained['members'][retained['document_delta_member']]
    need(len(delta_raw)==expected['size_bytes'] and hashlib.sha256(delta_raw).hexdigest()==expected['sha256'],
         'original insertion-delta bytes')
    delta = json.loads(delta_raw)
    need(delta['schema']=='SPOT_DOCUMENT_INSERTION_DELTA_V1' and
         exact(delta['base_archive_pin'],retained['base_archive_pin']), 'original document insertion format')
    original = archive_member(delta['base_archive_pin'],delta['base_member'],check)
    need(len(original)==delta['base_bytes'] and hashlib.sha256(original).hexdigest()==delta['base_sha256'],
         'original full document bytes')
    pieces=[];offset=0
    for item in delta['insertions']:
        at=integer(item['byte_offset']);need(offset<=at<=len(original) and type(item['insert_utf8']) is str,
                                           'ordered exact insertion offsets')
        pieces.extend((original[offset:at],item['insert_utf8'].encode('utf-8')));offset=at
    pieces.append(original[offset:]); restored=b''.join(pieces)
    need(len(restored)==delta['result_bytes']==DOC_BASE_BYTES and
         hashlib.sha256(restored).hexdigest()==delta['result_sha256']==DOC_BASE_SHA,
         'archived pre-native document reconstruction')
    return dict(document_pin=base['document_pin'],retention_pin=rp,
        archive_pin=retained['archive_pin'],base_archive_pin=retained['base_archive_pin'],
        all_original_bytes_verified=True)


def verify_retained(base,check=lambda:None):
    validate_base(base)
    retained=previous.verify_retained(base['old_basis'],base['anchors'],check)
    need(identity(previous.C.lstat())==base['pure_pool_directory_identity'], 'frozen pure-pool directory identity')
    previous.inventory(previous.C,check,expected=base['pure_pool_inventory'])
    need(identity(previous.C.lstat())==base['pure_pool_directory_identity'], 'pure-pool changed while scanning')
    for p in (base['scope_pin'],base['closeout_retention_pin'],base['closeout_tool_pin']): verify(p,check)
    for p in base['source_pins'].values(): verify(p,check)
    return dict(old_root_count=215,old267_source_sha256=OLD_SOURCE_SHA,
        retained_roots=retained,pure_pool_inventory_sha256=digest(base['pure_pool_inventory']),
        archived_document=archived_document(base,check),every_old_root_and_reserve_retained=True)


def tools_now(base,check=lambda:None):
    pins,aliases=base['actual_tool_pins'],base['actual_tool_aliases']
    need(set(pins)==set(aliases)=={'ar','cc','codesign','cpp','fc','install_name_tool','make','otool','ps','python','xcrun'},
         'all eleven actual build/Host tool identities')
    for role,p in pins.items():
        need(str(Path(aliases[role]).resolve(strict=True))==p['path'], 'tool alias changed: '+role)
        verify(p,check,tool=True)
    return pins,aliases


def validate_binary(path, expected=None, check=lambda:None):
    row=pin(path,check)
    if expected is not None: need(exact(row,expected),'registered binary current identity')
    kind=binary_header_kind(read_binary_header(path),row['size_bytes'])
    need(kind!='object' or Path(path).suffix=='.o','registered object path suffix')
    need(exact(pin(path,check),row),'registered binary changed during header verification')
    return dict(pin=row,kind=kind)


def binary_exemptions(rows,registry,check=lambda:None):
    need(type(registry) is dict,'explicit successfully registered products')
    total=0
    for name,record in registry.items():
        need(name in rows and set(record)=={'pin','kind'} and exact(record['pin'],rows[name]),
             'no unknown or replaced binary exemption')
        need(exact(validate_binary(name,record['pin'],check),record),'registered arm64 kind changed')
        total+=rows[name]['size_bytes']
    return total


def pool_usage(rows,document_pin,external_rows,*,temporary_bytes=0,open_unlinked_bytes=0,
               prospective_bytes=0,binary_registry=None,check=lambda:None):
    need(type(rows) is dict and all(n==p['path'] and Path(n).is_relative_to(C) for n,p in rows.items()),
         'native artifacts only in independent native root')
    need(set(external_rows)=={str(ROOT/n) for n in NEW_SOURCE_NAMES} and
         all(n==p['path'] for n,p in external_rows.items()),'all fifteen external sources charged')
    external=sum(integer(p['size_bytes']) for p in external_rows.values())
    need(external<EXTERNAL,'complete external implementation1MiB')
    need(document_pin['path']==str(DOC) and integer(document_pin['size_bytes'])>=DOC_BASE_BYTES,
         'old document allocation retained')
    growth=document_pin['size_bytes']-DOC_BASE_BYTES
    if growth==0: need(document_pin['sha256']==DOC_BASE_SHA,'unchanged-size document retains bytes')
    artifacts=sum(integer(p['size_bytes']) for p in rows.values())
    current=artifacts+growth+integer(temporary_bytes)+integer(open_unlinked_bytes)
    exempt=binary_exemptions(rows,{} if binary_registry is None else binary_registry,check)
    source=current-exempt;prospective=integer(prospective_bytes)
    need(current+prospective<PHYSICAL_POOL_BYTES and source+prospective<SOURCE_POOL_BYTES,
         'complete native16MiB physical /4MiB source pool')
    return dict(current_bytes=current,current_source_bytes=source,external_bytes=external,
        external_full_bytes=EXTERNAL,external_remaining_bytes=EXTERNAL-external,
        prospective_bytes=prospective,projected_bytes=current+prospective,
        projected_source_bytes=source+prospective,remaining_bytes=PHYSICAL_POOL_BYTES-current-prospective,
        source_remaining_bytes=SOURCE_POOL_BYTES-source-prospective,scope_bytes=artifacts,
        document_growth_bytes=growth,temporary_bytes=temporary_bytes,open_unlinked_bytes=open_unlinked_bytes,
        registered_native_binary_bytes=exempt,full_pool_bytes=PHYSICAL_POOL_BYTES,
        full_source_pool_bytes=SOURCE_POOL_BYTES,old_pool_reused_bytes=0,
        unknown_files_and_open_unlinked_charged_as_source=True)


def pool_check(prospective_bytes=0,check=lambda:None,*,open_unlinked_bytes=0,temporary_bytes=0,binary_registry=None):
    rows=live_inventory(C,binary_registry,check)
    return pool_usage(rows,pin(DOC,check),implementation_inventory(check),
        prospective_bytes=prospective_bytes,open_unlinked_bytes=open_unlinked_bytes,
        temporary_bytes=temporary_bytes,binary_registry=binary_registry,check=check)


def live_projected(base,actual_pool_bytes=0,open_unlinked_bytes=0,filesystem_free_bytes=None,*,other_actual_bytes=0):
    """Only algebra: the owner supplies its real complete FD/free observations."""
    integer(actual_pool_bytes);integer(other_actual_bytes);integer(open_unlinked_bytes)
    need(filesystem_free_bytes is not None,'actual filesystem-free observation required')
    values=deepcopy(base['complete_values']);origin=base['clean_report']['forecast']
    values[FIELDS[0]]+=open_unlinked_bytes-origin['current_open_unlinked_bytes']
    values[FIELDS[3]]+=integer(filesystem_free_bytes)-origin['filesystem_free_bytes']+actual_pool_bytes+other_actual_bytes
    passed=gates(values,CAPS)
    passed.update(output=base['old_basis']['gates']['output'] is True,
                  control=base['old_basis']['gates']['control'] is True,log=True)
    return dict(values=values,gates=passed,budget_blocks=sorted(k for k,v in passed.items() if not v),
        root_count=221,resource_caps=dict(CAPS),all_old_roots_and_reserves_retained=True,
        source_cap_delta_bytes=CAPS['source_bytes']-REFERENCE_CAPS['source_bytes'],
        fresh_cap_delta_bytes=CAPS['fresh_bytes']-REFERENCE_CAPS['fresh_bytes'],
        new_actual_materialization_bytes=actual_pool_bytes+other_actual_bytes,
        external_materialization_credit_bytes=0,historical_roots_rescanned=False,
        **dict.fromkeys(NOT_ADMITTED,False))


def scan_roles(check=lambda:None):
    """Original build-role accounting, separate from native product qualification.

    The exact old object/archive/runtime path whitelist and binary classifier
    match the owned supervisor. These counts never certify a runtime; the build
    finalizer and Host binding separately validate the full plan/copy/sign chain.
    """
    io=historical.historical.old.previous
    result={}
    for role,name in PATHS.items():
        root=Path(name);total=source=count=0
        if os.path.lexists(root):
            need(root.resolve()==root and stat.S_ISDIR(root.lstat().st_mode),'ordinary canonical new build role')
            def walk_error(error): raise error
            for folder,dirs,files in os.walk(root,followlinks=False,onerror=walk_error):
                check()
                for d in dirs: need(stat.S_ISDIR((Path(folder)/d).lstat().st_mode),'build directory alias refused')
                for n in files:
                    path=Path(folder)/n;info=path.lstat()
                    need(stat.S_ISREG(info.st_mode) and info.st_nlink==1,'ordinary single-link role artifact')
                    size=info.st_size;total+=size;source+=size;count+=1
                    rel=str(path.relative_to(root))
                    eligible=(role=='candidate' and rel in io.frozen.RUNTIME_NAMES) or (
                        role=='build' and (path.suffix in ('.o','.a') or
                        rel.startswith('runtime/') and rel[8:] in io.frozen.RUNTIME_NAMES))
                    if eligible and io.binary_content(path): source-=size
                    need(identity(path.lstat())==identity(info),'role artifact changed while classifying')
        need(total<PHYSICAL[role] and source<SOURCE[role],'full physical/source build-role bound: '+role)
        result[role]=dict(path=name,bytes=total,source_bytes=source,files=count)
    return result


def collect(check=lambda:None,*,owner_started=None,binary_registry=None):
    started=time.monotonic() if owner_started is None else owner_started
    base,anchors=frozen_basis(check);sources=current_sources(base,check)
    retained=verify_retained(base,check);tools,aliases=tools_now(base,check)
    fd=previous.previous.owned_open_unlinked([os.getpid()],check)
    if binary_registry is None: binary_registry=retained_binary_registry(check,base=base)
    pool=pool_check(check=check,open_unlinked_bytes=fd['bytes'],binary_registry=binary_registry)
    roles=scan_roles(check);other=sum(x['bytes'] for x in roles.values());free=shutil.disk_usage(ROOT).free
    forecast=live_projected(base,pool['current_bytes'],fd['bytes'],free,other_actual_bytes=other)
    need(all(v is True for v in forecast['gates'].values()),'all full native/build resource gates')
    return dict(schema='SPOT_TERMINAL_COMPLETE_RESOURCE_AUDIT_V1',status='PASS_COMPLETE_RESOURCES_READONLY',
        source_pins=sources,source_count=SOURCE_COUNT,source_closure_sha256=digest(sources),
        roots=complete_roots(base),root_paths=complete_roots(base),root_count=221,
        anchors=anchors,retained=retained,native_pool=pool,role_usage=roles,
        physical_envelopes=dict(PHYSICAL),source_envelopes=dict(SOURCE),external_envelope_bytes=EXTERNAL,
        forecast=forecast,filesystem_free_bytes=free,fd_observation=fd,
        tool_pins=tools,tool_aliases=aliases,document_pin=pin(DOC,check),
        owner_started=started,budget=historical.Budget(started).facts(),
        **dict.fromkeys(NOT_ADMITTED,False))


def verify_command_stdout(command,check=lambda:None):
    expected=command['saved_stdout_pin'];path=Path(expected['path'])
    need(path.is_relative_to(C) and set(expected) in (
         {'path','size_bytes','sha256'},{'path','size_bytes','sha256','identity'}),'owned stdout evidence pin')
    current=pin(path,check)
    need(all(exact(current[k],v) for k,v in expected.items()),'saved stdout bytes changed')
    size=0;h=hashlib.sha256()
    with gzip.open(path,'rb') as stream:
        while chunk:=stream.read(65536):
            check();size+=len(chunk);need(size<=8*MIB,'bounded raw native stdout');h.update(chunk)
    need(size==command['stdout_bytes'] and h.hexdigest()==command['stdout_sha256'] and
         exact(pin(path,check),current),'original raw stdout size, hash and identity')
    return current


def successful_products(value,work,check=lambda:None):
    registered=value['source_registrations'];products=value['products'];commands=value['commands']
    need(type(registered) is dict and type(products) is dict and type(commands) is list,
         'literal registered source/product/command inventories')
    def verify_compact(expected):
        name=expected['path']
        need(Path(name).is_relative_to(work) and set(expected) in (
             {'path','size_bytes','sha256'},{'path','size_bytes','sha256','identity'}),'owned original product/input')
        current=pin(name,check)
        need(all(exact(current[k],v) for k,v in expected.items()),'original product/input bytes changed')
        return current
    for name,p in registered.items():need(name==p['path'],'registered source key');verify_compact(p)
    result={};owners=set()
    for command in commands:
        if 'product_pin' not in command: continue
        expected=command['product_pin'];name=expected['path']
        need(name in products and exact(products[name],expected) and name not in result and
             command.get('kind')=='compiler' and type(command.get('returncode')) is int and
             command['returncode']==0 and command.get('failure') is None and
             type(command.get('launch_attempts')) is int and command['launch_attempts']==1 and
             command.get('exit_status_observed') is True and command.get('stdout_eof_observed') is True and
             command.get('saved_stdout_exact_readback') is True and not command.get('stream_finalization_errors') and
             not command.get('stdout_evidence_error') and command.get('raw_stdout_disk_bytes')==0 and
             historical.finite(command.get('elapsed_seconds')) and 0<=command['elapsed_seconds']<20 and
             command.get('wall_cap_seconds')==command.get('cpu_cap_seconds')==20,
             'one bounded fully reaped successful compiler product')
        owners.add(historical.validate_native_cleanup(command));verify_command_stdout(command,check)
        argv=command['argv']
        need(type(argv) is list and all(type(a) is str for a in argv) and
             argv[0]==value['compiler_pin']['path'] and argv.count('-o')==1 and argv[-2:]==['-o',name],
             'registered product is the exact compiler output')
        used=command['source_pins'];need(type(used) is dict and bool(used),'registered original compiler inputs')
        for path,p in used.items():
            need(path==p['path'] and path in argv and ((path in registered and exact(registered[path],p)) or
                 (path in result and exact(products[path],p))),'compiler input source/product lineage')
            verify_compact(p)
        kind='object' if '-c' in argv else 'executable'
        need((kind=='object' and argv.count('-c')==1 and len(used)==1 and Path(name).suffix=='.o') or
             (kind=='executable' and all(path in result for path in used)),'object/link command source chain')
        current=verify_compact(expected);record=validate_binary(name,current,check)
        need(record['kind']==kind,'command and actual arm64 product kind')
        result[name]=record
    need(set(result)==set(products) and len(owners)<=1,'every registered product proved by one owner')
    return result


def retained_binary_registry(check=lambda:None,*,base=None):
    """Retained failed operations remain failures; reuse only proved successful products."""
    if base is None: base,_=frozen_basis(check)
    registry={}
    for path in sorted(C.glob('NATIVE_*/RESULT.json.gz')):
        value,rp=read(path,check)
        # Each actual operation owns a fixed neighboring raw tool receipt.
        tool_path=C/(path.parent.name+'_TOOL_RETURN.json')
        need(tool_path.is_file(),'retained native product report requires its actual terminal')
        tool,tp=read(tool_path,check)
        need(type(tool.get('calls')) is list and tool['calls'],'actual retained terminal calls')
        last=tool['calls'][-1]
        need(type(last.get('exit_code')) is int and last['exit_code'] in (0,1) and 'session_id' not in last,
             'closed real retained native operation')
        for call in tool['calls'][:-1]:
            need(call.get('exit_code') is None and type(call.get('session_id')) is int,
                 'retained native tool continuation must be a real running session')
        end=previous.previous.legacy.frozen.old.decode(last['output'].strip().encode())
        expected_exit=0 if value.get('status')=='PASS_TERMINAL_PREPARATION_NATIVE' else 1
        need(value.get('status') in ('PASS_TERMINAL_PREPARATION_NATIVE','STOPPED_TERMINAL_PREPARATION') and
             last['exit_code']==expected_exit and (value.get('failure') is None)==(expected_exit==0) and
             exact(end.get('failure'),value.get('failure')) and exact(end.get('report_pin'),rp) and
             end.get('status')==value.get('status') and value['schema']=='SPOT_TERMINAL_PREPARATION_VALIDATION_V1'
             and value['mode']=='native',
             'actual retained report and native identity')
        old=value['source_pins']
        need(len(old)==SOURCE_COUNT and digest(old)==value['source_closure_sha256']==end['source_closure_sha256'] and
             set(old)==set(base['source_pins'])|{str(ROOT/n) for n in NEW_SOURCE_NAMES} and
             all(exact(old[n],p) for n,p in base['source_pins'].items()) and end['source_count']==SOURCE_COUNT and
             end['root_count']==216 and end['complete_root_count']==221,'retained explicit source/root boundary')
        basis,bp=read(C/('BASIS_'+path.parent.name+'.json.gz'),check)
        need(exact(bp,value['baseline_pin']) and exact(bp,end['baseline_pin']) and
             exact(basis['source_pins'],old) and basis['source_closure_sha256']==digest(old) and
             exact(basis['clean_bridge_pin'],value['bound_tools']['clean_bridge_pin']) and
             basis['clean_bridge_pin']['path']==str(BASELINE) and basis['clean_bridge_pin']['sha256']==BASELINE_SHA,
             'actual per-run source baseline')
        verify(basis['clean_bridge_pin'],check)
        saved=value['bound_tools']
        need(set(saved)=={'clean_bridge_pin','aliases','resolved_paths','tool_pins'} and
             all(set(saved[k])=={'fc','ps'} for k in ('aliases','resolved_paths','tool_pins')),
             'retained exact native tool roles')
        for role,field in (('fc','compiler_pin'),('ps','ps_pin')):
            expected=base['actual_tool_pins'][role]
            need(exact(saved['tool_pins'][role],expected) and saved['aliases'][role]==base['actual_tool_aliases'][role] and
                 saved['resolved_paths'][role]==expected['path']==str(Path(saved['aliases'][role]).resolve(strict=True)) and
                 exact(value[field],{k:expected[k] for k in ('path','size_bytes','sha256')}),'retained actual bound compiler/ps')
            verify(expected,check,tool=True)
        previous.previous.legacy.validate_budget(end['budget'])
        need(value['elapsed_seconds']<=end['budget']['elapsed_seconds'] and
             0<=value['sampled_tree_peak_bytes']<=value['conservative_tree_peak_bytes']<=end['budget']['peak_rss_bytes'] and
             all(value.get(k) is False and end.get(k) is False for k in ('transport_started','execution_admitted')),
             'failure preserved with actual terminal time/memory boundary')
        for name,proved in successful_products(value,C/(path.parent.name+'_WORK'),check).items():
            need(name not in registry or exact(registry[name],proved),'conflicting retained native product')
            registry[name]=proved
    return registry
