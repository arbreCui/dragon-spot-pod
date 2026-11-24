"""Exact six-root, read-only historical disposition candidate.

The original402 qualification remains separate from this405-source reader.
This module never substitutes its evidence for the failed production gate.
"""
from __future__ import annotations
import time
STARTED=time.monotonic()
import gzip
import hashlib
import importlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import threading

HERE=Path(__file__).resolve().parent
C=HERE.parent;SOURCE=C/'SOURCE';ROOT=C.parents[6];ART=ROOT/'validation/artifacts'
PARENT=ART/'a1b2a3-terminal-churn-control-20261102-03'
BACKUP=ART/'a1b2a3-terminal-churn-backup-20261102-03'
DOC=ROOT/'INPUTS_AND_RESULTS.md'
MIB=2**20
CAPS=dict(fresh_bytes=77*2**27,source_bytes=688*MIB)
SCHEMA='SPOT_EXACT_SIX_ROOT_HISTORY_BRIDGE_CANDIDATE_V2'
STATUS='PASS_HISTORY_ONLY_READBACK_PRODUCTION_NOT_ADMITTED'
FORENSIC=C/'HISTORICAL_205_DRIFT_001.json.gz'
FORENSIC_SHA='ff65e061a55aa117e066bd771653b2c098c0308618116e284fcc2e96d154e3a6'
FORENSIC_TOOL=C/'HISTORICAL_205_DRIFT_001_TOOL_RETURN.json.gz'
FORENSIC_TOOL_SHA='b48754532ad2e49040dcdb19410c7a851d0be99493f4c62b0f28aeeb67e8c23c'
READER=C/'HISTORICAL_205_FORENSIC_READER_001.py'
READER_SHA='1599525ebb1c55ab9ed8ef45631263f843feb94e8a385c31937045fdd4dd7660'
BASELINE=ART/'a1b2a3-gate-plan-20261101/BUILD_RESOURCE_BASELINE.json.gz'
HOST=ART/'a1b2a3-gate-build-20261101-01/HOST_BINDING.json.gz'
HOST_SHA='036a9cf2c72454daaa10bc0277ed3d5df8d7328f644c6713c2c23e13034d6955'
NEW_NAMES=('historical_evidence_bridge.py','test_historical_evidence_bridge.py')
LOST={
 '/private/tmp/a1b2a3-active-build-20261031-01':(3244,79097977),
 '/private/tmp/a1b2a3-active-export-20261031-01':(1480,15205025),
 '/private/tmp/a1b2a3-prefix-forward-build-20261031-01':(3224,78564501),
 '/private/tmp/a1b2a3-prefix-forward-build-20261031-02':(3244,79149932),
 '/private/tmp/a1b2a3-prefix-forward-export-20261031-01':(1480,15195346),
 '/private/tmp/a1b2a3-prefix-forward-export-20261031-02':(1480,15195346),
}
LOSS_BYTES=282408127


class Refusal(RuntimeError):pass


def need(condition,message):
    if not condition:raise Refusal(message)


def raw(value):return json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def digest(value):return hashlib.sha256(raw(value)).hexdigest()
def same(a,b):return raw(a)==raw(b)
def integer(x):need(type(x) is int and x>=0,'nonnegative integer bytes');return x


def compact(row):
    return {k:v for k,v in row.items() if k!='symlinks'}|({'symlink_count':len(row['symlinks']),'symlinks_sha256':digest(row['symlinks'])} if 'symlinks' in row else {})


def validate_history(expected,current,forensic):
    need(type(expected) is dict and len(expected)==205 and type(current) is dict and set(current)==set(expected),'same full original205 roots')
    need(set(LOST)<=set(expected) and forensic['baseline_snapshot_sha256']==digest(expected) and
         forensic['observed_snapshot_sha256']==digest(current),'exact sealed old and observed forensic boundaries')
    changed={n for n in expected if not same(expected[n],current[n])}
    need(changed==set(LOST) and forensic['changed_roots']==sorted(LOST) and forensic['changed_root_count']==6 and
         forensic['unchanged_root_count']==199 and forensic['removed_file_count']==14152 and forensic['removed_payload_bytes']==LOSS_BYTES,
         'only the exact six reviewed historical temporary roots may differ')
    comparisons=forensic['root_comparison'];need(set(comparisons)==set(expected),'all205 comparison rows retained')
    for name,old in expected.items():
        row=comparisons[name]
        need(set(row)=={'expected','current','equal'} and same(row['expected'],compact(old)) and
             same(row['current'],compact(current[name])) and row['equal'] is (name not in LOST),'forensic row differs')
        if name in LOST:
            files,size=LOST[name];now=current[name]
            need(old['state']==now['state']=='PRESENT' and old['files']==files and old['bytes']==size and
                 type(now['files']) is int and type(now['bytes']) is int and now['files']==now['bytes']==0 and
                 old['symlinks']==now['symlinks']=={},'historical recorded payload is missing, never relabeled restored')
    return dict(old_root_count=205,unchanged_roots=199,historical_only_roots=sorted(LOST),
        old_snapshot_sha256=digest(expected),current_snapshot_sha256=digest(current),
        lost_payload_bytes=LOSS_BYTES,lost_files=14152,charged_payload_bytes_retained=LOSS_BYTES,refund_bytes=0,
        original_metadata_restored=False,production_admitted=False)


def validate_root_scope(roots,expected):
    need(type(roots) is list and len(roots)==len(set(roots))==228 and set(expected)<=set(roots),'all228 charged roots retained')
    parts=[]
    for name in roots:
        p=Path(name);need(type(name) is str and p.is_absolute() and '..' not in p.parts and str(p)==name,'canonical charged root')
        parts.append(p.parts)
    parts.sort();need(all(b[:len(a)]!=a for a,b in zip(parts,parts[1:])),'nonoverlapping original root ledger')
    later=sorted(set(roots)-set(expected));need(len(later)==23,'exact later23 roots')
    return later


def validate_live_path(path,*,resolved=None,tool=False):
    need(type(tool) is bool and type(path) is str,'explicit live dependency role')
    for name in (path,path if resolved is None else resolved):
        need(type(name) is str and Path(name).is_absolute() and '..' not in Path(name).parts,'canonical live target')
        p=Path(name);need(not any(p.is_relative_to(q) for q in LOST),'missing historical payload cannot be a live dependency')
        need(not p.is_relative_to('/private/tmp') and not p.is_relative_to('/tmp'),'temporary build payload cannot be a permanent live dependency')
        need(name!=str(DOC),'mutable document is an archival role, not runtime live identity')
    return path


def preserve_forecast(reference_values,*,current_free_delta=0,materialized_delta=0,loss_already_debited=0):
    need(type(current_free_delta) is int and type(materialized_delta) is int and type(loss_already_debited) is int and
         loss_already_debited in (0,LOSS_BYTES),'explicit signed current deltas and exactly-once loss debt')
    keys=('projected_fresh_bytes','projected_source_bytes','projected_history_bytes','projected_free_after_reserves_bytes')
    need(set(reference_values)==set(keys),'complete sealed reference values')
    values={k:integer(reference_values[k]) for k in keys}
    values['projected_free_after_reserves_bytes']+=current_free_delta+materialized_delta-(LOSS_BYTES-loss_already_debited)
    need(values['projected_free_after_reserves_bytes']>=0,'nonnegative conservative free capacity')
    return dict(values=values,loss_debt_bytes=LOSS_BYTES,loss_already_debited_bytes=loss_already_debited,
        refund_bytes=0,full_global_resource_recertified=False,production_admitted=False,
        interpretation='Arithmetic preservation only; original production gate remains FAIL_OLD205_BOUNDARY.')


def same_epoch_reference(old_values,proposal_values,physical_delta,source_delta):
    """Use the CLEAN392 epoch for all four terms; proposal only checks F/S/H."""
    p=integer(physical_delta);s=integer(source_delta)
    keys={'projected_fresh_bytes','projected_source_bytes','projected_history_bytes','projected_free_after_reserves_bytes'}
    need(type(old_values) is dict and keys<=set(old_values) and set(proposal_values)==keys,'complete four-term reference')
    reference={k:integer(old_values[k]) for k in keys}
    reference['projected_fresh_bytes']+=p
    reference['projected_source_bytes']+=s
    reference['projected_history_bytes']+=p
    reference['projected_free_after_reserves_bytes']-=p
    need(reference['projected_free_after_reserves_bytes']>=0 and all(reference[k]==proposal_values[k]
         for k in reference if k!='projected_free_after_reserves_bytes'),'same scope conserved F/S/H, same-epoch free')
    return reference


def strict_terminal(tool,report_pin,status):
    need(type(tool) is dict and type(tool.get('calls')) is list and tool['calls'],'actual tool sequence')
    for row in tool['calls'][:-1]:
        need(type(row) is dict and 'exit_code' not in row and type(row.get('session_id')) is int,'actual running tool row')
    last=tool['calls'][-1]
    need(type(last.get('exit_code')) is int and last['exit_code']==0 and 'session_id' not in last and type(last.get('output')) is str,'closed successful actual tool')
    def unique(pairs):
        value={}
        for key,item in pairs:
            need(key not in value,'duplicate terminal JSON key');value[key]=item
        return value
    def constant(value):raise Refusal('nonfinite terminal JSON constant: '+value)
    try:end=json.loads(last['output'].strip(),object_pairs_hook=unique,parse_constant=constant)
    except (ValueError,TypeError) as error:raise Refusal('one JSON terminal, no trailing output') from error
    need(type(end) is dict and end.get('status')==status and same(end.get('report_pin'),report_pin),'actual terminal pin/status')
    return end


def validate_science(prior,gate):
    active=prior['consumed_active'];science=prior['saved_science']
    need(prior['live_dependencies']==2199 and prior['scientific_acceptance']==gate['scientific_acceptance']=='INDETERMINATE' and
         prior['old_claim_reusable'] is False and prior['old_authority_transferred'] is False,'prior Host proof transfers no authority or scientific success')
    need(tuple(len(science[k]) for k in ('original_input_pins','staged_input_pins','saved_output_pins'))==(10,10,14) and
         len(active['evidence_pins'])==7 and len(gate['evidence_pins'])==8 and len(gate['output_context_pins'])==12,'complete saved scientific and consumed-trial roles')
    for row in (active,gate):
        need(row['scientific_acceptance']=='INDETERMINATE' and row['old_claim_reusable'] is False and
             row['original_native_exit_code'] is None and row['original_native_exit_code_known'] is False,
             'unknown native exit and indeterminate science remain unknown/indeterminate')
    need(gate['new_transport_started'] is False and gate['new_attempts_authorized']==gate['remaining_attempts']==0 and
         gate['authenticated_gate_decision']['terminal_class']=='COMPLETE_JT60_INNER_NOT_PASSED','gate60 not passed and no new attempt')
    return dict(saved_inputs=10,saved_staged_inputs=10,saved_scientific_files=14,active_anchors=7,gate_anchors=8,
        final_gate_context_files=12,scientific_acceptance='INDETERMINATE',active_native_exit=None,gate_native_exit=None,
        native_exit_codes_known=False,production_admitted=False)


def peak():return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)*(1 if sys.platform=='darwin' else 1024)


def check():
    need(time.monotonic()-STARTED<20,'independent20second reader wall limit')
    need(peak()<512*MIB and threading.active_count()==1,'512MiB and one thread')


def budget():
    check();return dict(elapsed_seconds=time.monotonic()-STARTED,peak_rss_bytes=peak(),wall_cap_seconds=300,
        work_cap_seconds=290,worker_cap_seconds=20,worker_elapsed_seconds=time.monotonic()-STARTED,
        rss_cap_bytes=512*MIB,threads=1,finalization_only=False)


def no_process(event,args):
    if event.startswith(('subprocess.','os.spawn','os.posix_spawn','os.fork','os.exec')) or event=='os.system':raise Refusal('childless reader')


def checked_sha(path):
    p=Path(path);check();s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not p.is_symlink(),'ordinary source/evidence')
    h=hashlib.sha256()
    with p.open('rb') as stream:
        while True:
            data=stream.read(MIB)
            if not data:break
            h.update(data);check()
    ident=lambda x:[x.st_dev,x.st_ino,x.st_mode,x.st_nlink,x.st_size,x.st_mtime_ns,x.st_ctime_ns]
    need(ident(p.lstat())==ident(s),'file changed during verification')
    return dict(path=str(p),sha256=h.hexdigest(),size_bytes=s.st_size,identity=ident(s))


def reader():
    pin=checked_sha(READER);need(pin['sha256']==READER_SHA,'fixed reviewed forensic implementation')
    spec=importlib.util.spec_from_file_location('spot_historical205_forensic_reader',READER)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    return module,pin


def runtime_log_mapping(f,manifest_pin):
    manifest,mp=f.read_json(manifest_pin['path']);f.file_pin(mp['path'],manifest_pin)
    root=Path(mp['path']).parent;inventory=manifest['inventory']
    for name,p in inventory.items():
        need(not Path(name).is_absolute() and '..' not in Path(name).parts and p['path']==str(root/name),'permanent runtime member role')
        f.file_pin(p['path'],p);check()
    report,rp=f.read_json(root/'build_report.json')
    need('build_report.json' in inventory and rp['sha256']==inventory['build_report.json']['sha256'],'manifest seals original build report')
    log_names=set()
    for row in report['commands']:
        label=row['label'];need(type(label) is str and Path(label).name==label,'plain unique command label')
        old=row['log'];name='logs/'+label+'.log'
        need(name not in log_names and name in inventory and Path(old['path']).name==label+'.log','exact command/permanent log mapping')
        need(all(old[k]==inventory[name][k] for k in ('sha256','size_bytes')),'permanent log bytes equal original temporary receipt')
        log_names.add(name)
    need(log_names=={n for n in inventory if n.startswith('logs/')},'no unaccounted permanent logs')
    for name,p in report['runtime_files'].items():
        need(name in inventory and all(p[k]==inventory[name][k] for k in ('sha256','size_bytes')),'copied seven runtime byte correspondence')
    need(len(report['runtime_files'])==7 and report['transport_executed'] is False,'historical compile-only seven runtime roles')
    return dict(manifest_pin=mp,build_report_pin=rp,inventory_sha256=digest(inventory),files=len(inventory),
        mapped_logs=len(log_names),mapped_runtime_files=7,temporary_payload_read=False,original_temporary_paths_are_historical_only=True)


def validate_declared_sources(original,new,modules):
    expected={str(READER),*(str(HERE/n) for n in NEW_NAMES)}
    need(type(original) is dict and len(original)==402 and set(new)==expected and not set(original)&expected,'frozen402 plus exact three reader sources')
    need(sum(integer(new[str(HERE/n)]['size_bytes']) for n in NEW_NAMES)<=64*1024,'two new sources64KiB')
    union=dict(original,**new)
    for name,p in union.items():need(name==p['path'],'source map key')
    for module in modules:
        name=getattr(module,'__file__',None)
        if not name:continue
        for path in {Path(name).absolute(),Path(name).resolve()}:
            if path.is_relative_to(ROOT) and path.suffix=='.py':need(str(path) in union,'undeclared project Python import: '+str(path))
    return union


def usage(root):
    total=count=0
    def error(e):raise e
    for folder,dirs,files in os.walk(root,followlinks=False,onerror=error):
        for name in dirs+files:
            p=Path(folder)/name;s=p.lstat();check()
            need(not stat.S_ISLNK(s.st_mode),'ordinary local accounting role')
            if stat.S_ISREG(s.st_mode):total+=s.st_size;count+=1
            else:need(stat.S_ISDIR(s.st_mode),'no special role file')
    return dict(bytes=total,files=count)


def execution_lifecycle(resources,state,check):
    need(state in ('unmaterialized','live-build'),'explicit lifecycle; no implicit production permission')
    r=resources
    need(r.PATHS['build']==str(Path(r.ACCOUNTING_PATHS['build'])/r.MUTABLE_RELATIVE) and
         r.PATHS['candidate']==r.ACCOUNTING_PATHS['candidate'],'only reserved execution work and candidate roles')
    result={}
    for role,key in (('build','current_execution_work_absent'),('candidate','candidate_currently_absent')):
        path=Path(r.PATHS[role]);absent=not os.path.lexists(path)
        if not absent:need(path.is_dir() and not path.is_symlink() and path.resolve()==path,'ordinary reserved execution role')
        result[key]=absent
    if state=='unmaterialized':need(all(result.values()),'unmaterialized candidate observation')
    check();return result


def verify_later23(binding, resources, effective, check, *, original_basis=None, execution_state='unmaterialized'):
    """Component proof only. Caller supplies validated CLEAN392/exact-six proof,
    explicit sources, full228 fences and final source/tool checks.
    """
    r = resources
    need(binding.preparation.proposal is r, 'same declared resource implementation')
    check()
    # Immutable loaders only; never call recursive retained-scan wrappers.
    original = r.load_original_basis(effective, check) if original_basis is None else original_basis
    pending, frontier = r.retained, r.retained.retained
    topology, churn = frontier.retained, r.old
    b390 = original
    b376 = b390['original_basis']
    b362 = b376['original_basis']
    b348 = b362['original_basis']
    need(b348['source_closure_sha256'] == digest(b348['source_pins']) and
         len(b348['source_pins']) == 348, 'fixed last non-nested scope')
    retry, lib = churn.inherited, churn.old
    terminal_prep = lib.old
    terminal = terminal_prep.previous
    execution, plan = terminal.previous, terminal.previous.previous
    build = plan.build
    anchors, rules = {}, []

    def anchor(label, item):
        r.verify(item, check)
        anchors[label] = item

    def record(label, expected, actual, roots):
        need(same(expected, actual), 'later-root original rule differs: '+label)
        rules.append(dict(rule=label, roots=sorted(map(str, roots)),
                          expected_sha256=digest(expected),
                          observed_sha256=digest(actual), passed=True))

    # 205 -> 210: five build roles, excluding old205 scan.
    p210, pp, pt = plan.load_baseline(check)
    anchor('gate_plan_baseline', pp); anchor('gate_plan_baseline_tool', pt)
    snap210 = p210['snapshot']
    historical205 = snap210['old205']
    roots = effective['old_resources']['root_paths']
    later = validate_root_scope(roots, historical205)
    need(digest(historical205) == p210['clean_report']['historical_root_snapshot_sha256'] and
         set(historical205) == set(p210['clean_report']['historical_root_paths']),
         'original205 remains sealed historical data')
    ident = build.historical.old.previous.identity._identity
    observed5 = {}
    for role, name in build.RESOURCE_PATHS.items():
        root = build.historical.old.previous.safe(name)
        need(root.is_dir(), 'completed gate role remains present')
        h, count, size = hashlib.sha256(), 0, 0
        for child in [root, *sorted(root.rglob('*'))]:
            check(); info = child.lstat()
            need(not stat.S_ISLNK(info.st_mode), 'completed role symlink refused')
            if stat.S_ISREG(info.st_mode):
                need(info.st_nlink == 1, 'completed role hardlink refused')
                count += 1; size += info.st_size
            else:
                need(stat.S_ISDIR(info.st_mode), 'completed role special file refused')
            h.update(build.raw_json([str(child.relative_to(root)), *ident(info)]))
            h.update(b'\n')
            need(ident(child.lstat()) == ident(info), 'completed role scan raced a write')
        observed5[role] = dict(path=name, files=count, bytes=size,
                               metadata_sha256=h.hexdigest())
    record('gate_completed_build5', snap210['build5'], observed5, build.RESOURCE_PATHS.values())
    measured5 = build.scan_roles(check)
    need(same(snap210['build_role_usage'], p210['clean_report']['role_usage']),
         'same saved completed role accounting')
    record('gate_completed_build5_usage', snap210['build_role_usage'], measured5,
           build.RESOURCE_PATHS.values())

    # Formal C/B and execution C/B/output.
    base215, terminal_anchors = terminal.frozen_basis(check)
    for name, item in terminal_anchors.items():
        if name != 'document_base_pin': anchor('terminal_'+name, item)
    old212 = base215['original_collector']['root_snapshot']
    need(same(old212['old210'], snap210) and old212['immutable_root_count'] == 212 and
         old212['mutable_reserved_output'] == str(execution.OUT),
         '212 record references exact sealed210 and reserved output')
    formal = {}
    for role, path, bound in (('control', plan.C, plan.CONTROL_BOUND),
                              ('backup', plan.BACKUP, plan.BACKUP_BOUND)):
        files = plan.inventory(path, bound, check); info = path.lstat()
        need(stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode),
             'frozen ordinary formal role')
        formal[role] = dict(path=str(path), root_identity=list(ident(info)), files=files)
    record('formal_plan_control_backup', old212['formal_roles'], formal,
           (plan.C, plan.BACKUP))
    boundary, boundary_pin = terminal.read(terminal.BOUNDARY, check)
    need(same(boundary_pin, terminal_anchors['root_boundary']), 'fixed215 directory origin')
    directories = boundary['directories']
    need(set(directories) == {str(terminal.OLD_C), str(terminal.OLD_BACKUP), str(terminal.OUT)},
         'exact three215 directory identities')
    for name, expected in directories.items():
        need(terminal.identity(Path(name).lstat()) == expected, '215 root identity changed')
    inventories = {}
    for role, path in (('control', terminal.OLD_C), ('backup', terminal.OLD_BACKUP),
                       ('output', terminal.OUT)):
        inventories[role] = terminal.inventory(path, check,
            exclude=terminal.C if role == 'output' else None,
            expected=base215[role+'_inventory'])
        record('saved_execution_'+role, base215[role+'_inventory'], inventories[role], (path,))
    for name, expected in directories.items():
        need(terminal.identity(Path(name).lstat()) == expected, '215 root changed during scan')

    # Terminal pure/native/build history.
    base267, a267 = terminal_prep.frozen_basis(check)
    for name, item in a267.items(): anchor('terminal267_'+name, item)
    need(same(base267['old_basis'], base215) and same(base267['anchors'], terminal_anchors),
         '267 bridge references exact215 records')
    need(terminal_prep.identity(terminal.C.lstat()) == base267['pure_pool_directory_identity'],
         'frozen terminal pure-pool directory')
    pool = terminal.inventory(terminal.C, check, expected=base267['pure_pool_inventory'])
    need(terminal_prep.identity(terminal.C.lstat()) == base267['pure_pool_directory_identity'],
         'terminal pure pool changed during inventory')
    record('terminal_pure_pool', base267['pure_pool_inventory'], pool, (terminal.C,))
    for name in ('scope_pin', 'closeout_retention_pin', 'closeout_tool_pin'):
        anchor('terminal267_'+name, base267[name])
    for item in base267['source_pins'].values(): terminal_prep.verify(item, check)
    archived_doc = terminal_prep.archived_document(base267, check)

    libbase, alib = lib.frozen_basis(check)
    for name, item in alib.items(): anchor('libproc_'+name, item)
    kept215 = libbase['retained']       # Historical record only; never a current PASS.
    need(kept215['old_root_count'] == 215 and
         same(kept215['archived_document'], archived_doc) and
         kept215['pure_pool_inventory_sha256'] == digest(pool) and
         kept215['retained_roots']['frozen_old212_sha256'] == digest(old212) and
         kept215['retained_roots']['frozen_control_sha256'] == digest(inventories['control']) and
         kept215['retained_roots']['frozen_backup_sha256'] == digest(inventories['backup']) and
         kept215['retained_roots']['frozen_output_excluding_only_pool_sha256'] == digest(inventories['output']),
         'sealed old215 record remains linked without asserting its current acceptance')
    for name, expected in libbase['retained_roots'].items():
        record('terminal_native_or_failed_tree:'+name, expected, lib.tree(name, check), (name,))
    for item in libbase['backup_inventory'].values(): lib.verify(item, check)
    control, dirs = lib.control_files(check)
    record('terminal_control_files', libbase['control_inventory'], control, (lib.OLD_C,))
    record('terminal_control_directories', libbase['control_directories'], dirs, (lib.OLD_C,))
    terminal_prep.binary_exemptions(libbase['native_inventory'], libbase['native_binary_registry'], check)
    rules.append(dict(rule='terminal_backup_append_only_and_native_binary_fullpins',
        roots=[str(lib.OLD_BACKUP), str(terminal_prep.C)], passed=True,
        expected_sha256=digest([libbase['backup_inventory'],libbase['native_binary_registry']]),
        observed_sha256=digest([libbase['backup_inventory'],libbase['native_binary_registry']])))

    # Original failure boundaries, including directories.
    clean338 = b348['clean_report']; b334 = clean338['old_frozen_basis']
    old221 = b334['clean_report']['resources']['retained']
    need(same(old221['old215'], kept215) and old221['old_root_count'] == 221 and
         old221['retained_metadata_sha256'] == digest(libbase['retained_roots']) and
         old221['old_control_inventory_sha256'] == digest(libbase['control_inventory']),
         'sealed221 record anchors the independent native/build/control proofs')
    need(set(b334['boundaries']) == {'export','build','control','backup'},
         'all four original225 failure boundaries')
    for role, expected in b334['boundaries'].items():
        actual = retry.snapshot(expected['root'], check,
            mutable_children=expected['mutable_children'], append_only=expected['append_only'])
        retry.validate_snapshot(expected, actual)
        rules.append(dict(rule='libproc_failure_'+role, roots=[expected['root']], passed=True,
            expected_sha256=digest(expected), observed_sha256=digest(actual),
            append_only=expected['append_only'], mutable_children=expected['mutable_children']))
    # Clean338 freezes the complete four trees.
    for role, expected in churn.validate_snapshots_shape(clean338['retained_snapshots']).items():
        actual = churn.snapshot(expected['root'], check)
        churn.validate_snapshot(expected, actual)
        record('churn_inherited225_'+role, expected, actual, (expected['root'],))

    # Nested exclusions, stable ancestors, full pins and binary eligibility.
    for module, clean in ((topology,b362['clean_report']), (frontier,b376['clean_report']),
                           (pending,b390['clean_report']), (r,effective)):
        actual = module.verify_outside(clean['retained_snapshots'], clean['outside_binary_pins'], check)
        record('outside:'+module.__name__, clean['outside_usage'], actual,
               (row['root'] for row in clean['retained_snapshots'].values()))
    coverage = set(build.RESOURCE_PATHS.values()) | set(plan.PATHS.values())
    coverage |= {str(execution.C), str(execution.BACKUP)}
    coverage |= set(terminal_prep.RESOURCE_PATHS.values()) | set(lib.RESOURCE_PATHS.values())
    coverage |= set(churn.NEW_RESOURCE_PATHS.values())
    need(coverage == set(later) and len(coverage) == 23, 'all and only later23 billing roots covered')
    roles = r.scan_accounting_roles(check); r.validate_roles(roles)
    lifecycle=execution_lifecycle(r,execution_state,check)
    check()
    return dict(schema='SPOT_LATER23_ORIGINAL_RULES_READONLY_V1',
        status='PASS_LATER23_COMPONENT_RULES_NOT_PRODUCTION_ADMISSION',
        later_root_count=23, later_root_paths=sorted(coverage), root_count=228,
        anchors=anchors, rules=rules, parent_role_usage=roles,
        original205_record_sha256=digest(historical205),
        original205_record_is_historical_only=True,
        old205_gate_evaluated_here=False, old205_acceptance_recreated=False,
        global_admission='FAIL_OLD205_BOUNDARY',
        candidate_currently_absent=lifecycle['candidate_currently_absent'], candidate_reservation_reused=False,
        current_execution_work_absent=lifecycle['current_execution_work_absent'],execution_state=execution_state,
        all_current_files_retained=False,
        historical_charges_and_reserves_refunded_bytes=0,
        full_global_budget_recertified=False, production_admitted=False,
        compiler_started=False, native_started=False, initialization_started=False,
        transport_started=False)


def collect():
    f,reader_pin=reader();e,ep=f.read_json(FORENSIC,FORENSIC_SHA)
    tool,tp=f.read_json(FORENSIC_TOOL,FORENSIC_TOOL_SHA)
    strict_terminal(tool,ep,'PASS_FORENSIC_READBACK_GLOBAL_ADMISSION_FAILED')
    baseline,bp=f.read_json(BASELINE,e['baseline_pin']['sha256']);expected=baseline['snapshot']['old205']
    clean,cp=f.read_json(e['clean392_pin']['path'],e['clean392_pin']['sha256'])
    roots=clean['old_resources']['root_paths'];later=validate_root_scope(roots,expected)
    before,_=f.metadata_snapshot(roots);history=validate_history(expected,{n:before[n] for n in expected},e);check()
    original=f.pin_set(e['sources']['source_pins']);need(digest(original)==e['sources']['source_closure_sha256'],'original402 exact unchanged source identity')
    new={str(READER):reader_pin,**{str(HERE/n):f.file_pin(HERE/n) for n in NEW_NAMES}}
    sys.path.insert(0,str(SOURCE))
    binding=importlib.import_module('a1b2a3_terminal_audit_binding')
    union=validate_declared_sources(original,new,tuple(sys.modules.values()))
    registry=binding.Registry(check,forbidden_roots=tuple(LOST))
    host,hp=registry.doc(HOST);need(hp['sha256']==HOST_SHA,'fixed permanent Host closure')
    tool_pins={p['path']:p for p in host['complete_build_toolchain']['pins'].values()}
    for p in host['tool_pins'].values():
        need(p['path'] not in tool_pins or same(tool_pins[p['path']],p),'consistent installed tool role');tool_pins[p['path']]=p
    aliases=list(host['complete_build_toolchain']['alias_resolutions'])
    aliases += [dict(recorded_path=name,resolved_path=host['tool_pins'][role]['path'],role=role) for role,name in host['tool_aliases'].items()]
    need(len(host['live_dependency_pins'])==2199,'complete2199 live proof')
    for name,p in host['live_dependency_pins'].items():
        validate_live_path(name,resolved=str(Path(name).resolve(strict=True)),tool=name in tool_pins)
        if not Path(name).is_relative_to(ROOT):need(name in tool_pins,'external pin must have explicit installed-tool role')
    for row in aliases:
        need(str(Path(row['recorded_path']).resolve(strict=True))==row['resolved_path'] and row['resolved_path'] in tool_pins,'exact installed alias target')
        validate_live_path(row['recorded_path'],resolved=row['resolved_path'],tool=True)
    prior=binding.prior_binding_closure(registry)
    gate=binding.consumed_gate_closure(registry)
    science=validate_science(prior,gate);check()
    for name,p in registry.pins.items():
        validate_live_path(name,resolved=str(Path(name).resolve(strict=True)),tool=name in registry.tools)
        if not Path(name).is_relative_to(ROOT):need(name in tool_pins,'all newly read external pins have fixed tool roles')
    runtime_maps=[runtime_log_mapping(f,row['manifest_pin']) for row in e['permanent_runtimes']]
    gate_manifest,gate_mp=registry.doc(binding.old.CANDIDATE/'candidate_manifest.json')
    runtime_maps.append(runtime_log_mapping(f,gate_mp))
    # Current hashes are kept separate from historical SHA proofs.
    targets={};links=0
    for root,row in expected.items():
        for relative,link in row.get('symlinks',{}).items():
            links+=1;target=link['target_path'];p=Path(root)/relative
            need(str(p.resolve(strict=True))==target and os.readlink(p)==link['readlink'],'same explicit old alias and target')
            validate_live_path(target,resolved=str(Path(target).resolve(strict=True)))
            if target not in targets:
                now=f.file_pin(target);need(now['identity']==link['target_identity'],'historical target metadata unchanged')
                old_pin=registry.pins.get(target)
                if old_pin:need(same(now,old_pin),'historical live target bytes')
                targets[target]=dict(current_pin=now,historical_metadata_equal=True,historical_sha_verified=old_pin is not None)
    need(links==114 and len(targets)==23,'complete114 aliases and23 unique targets')
    export_base,_=f.read_json(e['current_export']['baseline_pin']['path'],e['current_export']['baseline_pin']['sha256'])
    export=export_base['retained_snapshots']['export'];export_pins={}
    for name,p in export['files'].items():export_pins[p['path']]=f.file_pin(p['path'],p)
    need(len(export_pins)==1480 and digest(export_pins)==e['current_export']['full_pin_map_sha256'],'current readonly export intact')
    resources=importlib.import_module('a1b2a3_terminal_audit_resources')
    effective,_,_,original_basis=resources.load_clean(check)
    outside=resources.verify_outside(effective['retained_snapshots'],effective['outside_binary_pins'],check)
    need(same(outside,effective['outside_usage']),'original402 outside-parent byte/identity rules hold')
    later_component=verify_later23(binding,resources,effective,check,original_basis=original_basis)
    for name in (resources.PATHS['build'],resources.PATHS['candidate']):need(not os.path.lexists(name),'new work and candidate absent')
    validate_declared_sources(original,new,tuple(sys.modules.values()))
    for p in union.values():f.file_pin(p['path'],p)
    registry.recheck()
    for row in aliases:need(str(Path(row['recorded_path']).resolve(strict=True))==row['resolved_path'],'tool alias stable at end')
    after,_=f.metadata_snapshot(roots);need(same(before,after),'all228 current roots stable during read')
    for p in tuple(f.SEEN.values()):need(f.identity(Path(p['path']).lstat())==p['identity'],'end forensic file identity')
    roles=dict(control=usage(PARENT),backup=usage(BACKUP))
    need(roles['control']['bytes']+224*1024<25*MIB and roles['backup']['bytes']+64*1024<7*MIB,'bounded candidate evidence and backup local capacity')
    proposal,_=f.read_json(C.parent/'NEXT_BUILD_SCOPE_002.json.gz')
    free_now=__import__('shutil').disk_usage(ROOT).free
    old_resources=clean['old_resources'];free_then=old_resources['filesystem_free_bytes']
    reference=same_epoch_reference(old_resources['forecast']['values'],proposal['complete_values'],
        resources.ADDED_PHYSICAL_BYTES+resources.SOURCE_CAP_DELTA_BYTES,resources.ADDED_SOURCE_BYTES)
    preserved=preserve_forecast(reference,current_free_delta=free_now-free_then,materialized_delta=0,loss_already_debited=0)
    preserved['reference_epoch']='CLEAN392 old_resources.forecast.values and filesystem_free_bytes'
    preserved['reference_values']=reference;preserved['reference_filesystem_free_bytes']=free_then
    preserved['current_filesystem_free_bytes']=free_now
    preserved['old_proposal_free_not_used']=proposal['complete_values']['projected_free_after_reserves_bytes']
    return dict(schema=SCHEMA,status=STATUS,forensic_pin=ep,forensic_tool_pin=tp,baseline_pin=bp,clean392_pin=cp,
        source_identity=dict(frozen402_pure_pin=e['sources']['pure402_pin'],frozen402_closure_sha256=digest(original),
            frozen402_pure_tests=1097,reader_entry_source_pins=new,declared_execution_source_count=405,
            declared_execution_union_sha256=digest(union),original402_modified=False),
        history=history,root_count=228,current_before_after_root_digest=digest(after),root_scope_sha256=digest(roots),
        later23_root_paths=later,later23_current_snapshot_sha256=digest({n:after[n] for n in later}),
        later23_component_rules=later_component,later23_old_recursive_acceptance_migrated=False,
        later23_original_rules_independently_rechecked=True,outside_parent_rules_rechecked=True,outside_parent_usage=outside,
        live_dependency_summary=dict(prior2199_rechecked=True,all_checked_pins=len(registry.pins),all_checked_pins_sha256=digest(registry.pins),
            fixed_host_pin=hp,prior_closure_sha256=digest(prior),gate_closure_sha256=digest(gate),
            gate_evidence_pins=gate['evidence_pins'],scientific_acceptance='INDETERMINATE'),
        science=science,tools=dict(unique_targets=len(tool_pins),alias_rows=len(aliases),pins_sha256=digest(tool_pins),aliases_sha256=digest(aliases)),
        permanent_runtime_mappings=runtime_maps,alias_targets=targets,alias_count=114,current_export_files=1480,
        local_role_usage=roles,conservative_arithmetic=preserved,approved_caps=CAPS,
        global_admission='FAIL_OLD205_BOUNDARY',production_gate_migrated=False,full_global_budget_recertified=False,
        new_plan_created=False,native_started=False,compiler_started=False,initialization_started=False,transport_started=False,
        old_claims_reusable=False,new_host_admitted=False,budget=budget())


def main():
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site,'fixed Python -B -s -S')
    need(len(sys.argv)==1,'fixed readonly output, no execution arguments')
    sys.addaudithook(no_process)
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('20s history readback limit')))
    signal.setitimer(signal.ITIMER_REAL,max(.001,20-(time.monotonic()-STARTED)))
    out=HERE/'READONLY_004.json.gz';need(not os.path.lexists(out),'exclusive readonly receipt')
    try:
        value=collect();data=gzip.compress(raw(value),mtime=0);need(len(data)<80*1024,'readonly report80KiB plus actual tool16KiB')
        check()
        with out.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
        print(json.dumps(dict(status=value['status'],report_pin=checked_sha(out),global_admission=value['global_admission'],
            scientific_acceptance=value['science']['scientific_acceptance'],budget=budget())),flush=True)
    finally:signal.setitimer(signal.ITIMER_REAL,0)


if __name__=='__main__':main()
