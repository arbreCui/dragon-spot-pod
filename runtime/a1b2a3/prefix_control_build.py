#!/usr/bin/env python3
"""Derive and compile the prefix-feed control; never execute a built program.

The default candidate has the intervention disabled.  An enabled candidate is
an explicitly different experiment, not a qualified runtime or an execution
PLAN.  Source checks and export do not invoke a compiler or any runtime.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LEGACY = HERE / 'equation_build.py'
BASE_BUILDER = HERE / 'build.py'
BASE_MANIFEST = HERE / 'source_manifest.json'
DESIGN = ROOT / 'validation/artifacts/a1b2a3-equation-admission-20261028/prefix-mechanism-20261029/DESIGN_NOT_EXECUTABLE.json'
REAPING = ROOT / 'validation/axial_material/a1b2a3_host_reaping.py'
CONTROL_MODES = ('disabled', 'hold-prefix')
SCHEMA = 'SPOT_A1B2A3_PREFIX_CONTROL_CANDIDATE_V1'
STATUS = 'PASS_PREFIX_CONTROL_COMPILE_ONLY_NOT_ADMITTED'
NEW_SOURCES = ('prefix_control_kernel.f90', 'prefix_control_diagnostic.f90')
RUNTIME_NAMES = ('Dragon', 'white_tracking', 'make_route_contract', 'white_fixture',
                 'lib/libgfortran.5.dylib', 'lib/libquadmath.0.dylib', 'lib/libgcc_s.1.1.dylib')
QUALIFICATION = dict(transport_executed=False, initialization_executed=False,
    execution_admitted=False, physics_qualified=False, numerical_equivalence_claimed=False,
    original_sources_modified=False, historical_results_modified=False,
    source_reversibility_is_not_runtime_equivalence=True)
LIMITS = dict(host_seconds=300, rss_bytes=512*2**20, threads=1, compilation_jobs=1,
              future_transport_wall_cpu_seconds=20, future_attempts_authorized=0)
PREPARATION_SCHEMA = 'SPOT_PREFIX_CONTROL_PREPARATION_RECEIPT_V1'
FLU = 'src/FLU2DR64.f'
SPOT = 'runtime/a1b2a3/overlay/SPOT1P64.f90'
INJECT_ANCHOR = '  ! The boundary and local systems split by radial mode exactly whenever\n'
INJECT = '  call SPOT_PC_INJECT(igroup,nreg2d,nfloor,nmode,nsct,source_m)\n'
CONFIGURE = ('      IF((IT.EQ.1).AND.(JT.EQ.1)) THEN\n'
             '      CALL SPOT_PC_CONFIGURE(.TRUE.)\n'
             '      ENDIF\n')
FINISH = '      CALL SPOT_PC_FINISH()\n'
END_LABEL = '  280 IF(LREBAL) THEN\n'
END_CONTROL = '  280 CALL SPOT_PC_IT1_END(IT,JT)\n      IF(LREBAL) THEN\n'


def need(value, message):
    if not value:
        raise RuntimeError(message)


def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()


def pin(path):
    path = Path(path).absolute()
    need(not any(p.is_symlink() for p in (path, *path.parents)), 'symlink path')
    before = path.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'single-link ordinary file required')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            digest.update(block)
    after = path.stat()
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(key(before) == key(after), 'file changed during hash')
    return dict(path=str(path), size_bytes=before.st_size, sha256=digest.hexdigest())


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def legacy():
    return load(LEGACY, 'prefix_control_legacy_builder')


def mode(value):
    need(type(value) is str and value in CONTROL_MODES, 'explicit known control mode required')
    return value


def protocol(control):
    return dict(control=mode(control), prefix='SPOT_PREFIX_CONTROL_V1',
        original_stream='SPOT_EQUATION_V1', source_group_range=[1,278], target_group_range=[279,370],
        anchor='END IT1 JT10 new physical field', first_injected_sweep=11,
        earliest_loop_state_difference=12, diagnostic_last_inner=30,
        stop_is_physical_convergence=False, only_native_write='SPOT_PC_INJECT source_m',
        replacement='native_source_m + (C10 - P_old)',
        original_equation_diagnostic_semantics_preserved=True, **LIMITS)


def design_pin():
    row = pin(DESIGN)
    value = json.loads(DESIGN.read_bytes())
    need(value['schema'] == 'SPOT_PREFIX_CONTROL_DESIGN_V1' and
         value['status'] == 'DESIGN_ONLY_NOT_EXECUTABLE', 'frozen design status')
    need(value['intervention']['first_injected_sweep'] == 11 and
         value['intervention']['earliest_loop_solve_difference'] == 12 and
         value['decision']['new_attempts_authorized'] == 0, 'design timing or authorization changed')
    need(pin(DESIGN) == row, 'design raced')
    return row


def reverse_control(name, derived, control):
    """Exact inverse of this layer only; the V1 EQ hooks remain present."""
    mode(control)
    text = derived.decode('ascii')
    blocks = [INJECT] if name == SPOT else [FINISH, END_CONTROL]
    if name == FLU and control == 'hold-prefix':
        blocks.append(CONFIGURE)
    need(name in (FLU, SPOT), 'unselected control source')
    for block in blocks:
        need(text.count(block) == 1, 'nonunique inverse control block')
        text = text.replace(block, END_LABEL if block == END_CONTROL else '')
    need('SPOT_PC_' not in text, 'unexpected additional control call')
    return text.encode('ascii')


def derive_source(name, v1, control='disabled'):
    mode(control)
    text = v1.decode('ascii')
    need('SPOT_PC_' not in text, 'already control instrumented')
    blocks = []

    def insert(anchor, block, *, after=False):
        nonlocal text
        need(text.count(anchor) == 1, 'nonunique control anchor: '+anchor.strip())
        text = text.replace(anchor, anchor+block if after else block+anchor)
        blocks.append(block)

    if name == SPOT:
        need(text.count('call SPOT_EQ_CAPTURE(') == 1, 'original V1 capture required')
        insert(INJECT_ANCHOR, INJECT)
        at = text.index(INJECT)
        # Both original projection branches finish before the unique hook.
        for assignment in ('source_m(l,ifloor,i)=', 'source_m(l,ifloor,a)='):
            need(text.count(assignment) == 1 and text.index(assignment) < at, 'complete projected source required')
        need(at < text.index('call boundary_solve(') < text.index('call SPOT_EQ_CAPTURE('),
             'inject must precede solve; capture must follow solve')
    elif name == FLU:
        need(text.count('CALL SPOT_EQ_BEGIN(') == text.count('CALL SPOT_EQ_END(') == 1,
             'original V1 begin/end required')
        if control == 'hold-prefix':
            insert('      CALL SPOT_EQ_BEGIN(IPMACR,IT,JT,NGRP,NREG,NUNKNO,\n', CONFIGURE)
        insert('      CALL SPOT_EQ_END(NUNKNO,NGRP,FLUX(1,1,7))\n', FINISH, after=True)
        need(text.count(END_LABEL) == 1, 'nonunique IT1 end label')
        text = text.replace(END_LABEL, END_CONTROL)
        blocks.append(END_CONTROL)
        need(all(len(line) <= 72 for block in blocks for line in block.splitlines()), 'fixed-form width')
    else:
        raise RuntimeError('unselected control source')
    raw = text.encode('ascii')
    need(reverse_control(name, raw, control) == v1, 'original V1 mathematical statements changed')
    return raw, dict(v1_sha256=sha_bytes(v1), derived_sha256=sha_bytes(raw),
        inserted_blocks=blocks, inverse_exact_v1=True, label_280_target_preserved=name == FLU,
        mathematical_statements_changed=False, control_mode=control)


def source_plan(control='disabled'):
    mode(control)
    old = legacy()
    manifest, changed, parent_proof = old.source_plan()
    manifest, changed = copy.deepcopy(manifest), dict(changed)
    proof = {}
    for name in (FLU, SPOT):
        changed[name], proof[name] = derive_source(name, changed[name], control)
        rows = [r for r in manifest['sources'] if r['path'] == name]
        need(len(rows) == 1, 'unique V1 source row required')
        rows[0].update(size_bytes=len(changed[name]), sha256=sha_bytes(changed[name]))
        need(old.erase_insertions(reverse_control(name, changed[name], control)) == (ROOT/name).read_bytes(),
             'complete inverse does not recover original solver')
    replacement = 'src/equation_diagnostic.f90'
    new_pins = {name: pin(HERE/name) for name in NEW_SOURCES}
    data = (HERE/NEW_SOURCES[1]).read_bytes()
    need(sha_bytes(data) == new_pins[NEW_SOURCES[1]]['sha256'], 'controller source raced')
    rows = [r for r in manifest['sources'] if r['path'] == replacement]
    need(len(rows) == 1, 'unique controller replacement required')
    rows[0].update(size_bytes=len(data), sha256=sha_bytes(data))
    changed[replacement] = data
    extra = 'src/'+NEW_SOURCES[0]
    need(not any(r['path'] == extra or r['destination'] == extra for r in manifest['sources']), 'duplicate kernel')
    changed[extra] = (HERE/NEW_SOURCES[0]).read_bytes()
    need(sha_bytes(changed[extra]) == new_pins[NEW_SOURCES[0]]['sha256'], 'control kernel source raced')
    manifest['sources'].append(dict(path=extra, destination=extra, role='base_src',
        size_bytes=len(changed[extra]), sha256=sha_bytes(changed[extra])))
    need(sum(r['destination'] == replacement for r in manifest['sources']) == 1,
         'old and new controller cannot both be linked')
    manifest['summary'].update(source_rows=len(manifest['sources']),
        unique_source_files=len({r['path'] for r in manifest['sources']}),
        source_bytes_counting_rows=sum(r['size_bytes'] for r in manifest['sources']),
        base_source_rows=sum(r['role'] == 'base_src' for r in manifest['sources']))
    manifest['historical_parent_v1_diagnostic_derivation'] = manifest.pop('diagnostic_derivation')
    manifest['prefix_control_derivation'] = dict(schema='SPOT_PREFIX_CONTROL_SOURCE_DERIVATION_V1',
        builder=pin(Path(__file__)), legacy_builder=pin(LEGACY), design=design_pin(),
        controller_original=pin(HERE/'equation_diagnostic.f90'),
        controller_replacement=new_pins[NEW_SOURCES[1]], kernel=new_pins[NEW_SOURCES[0]],
        parent_proof=parent_proof, proof=proof, protocol=protocol(control),
        qualifications=QUALIFICATION,
        disabled_controller_equivalence_requires_separate_synthetic_test_evidence=True)
    need(all(pin(HERE/name) == row for name, row in new_pins.items()), 'new source changed during derivation')
    return manifest, changed, proof


def fresh_external(path):
    return legacy().base().fresh_output(str(path))


def export_source(output, control='disabled'):
    output = fresh_external(output)
    manifest, changed, proof = source_plan(control)
    output.mkdir()
    for row in manifest['sources']:
        target = output/row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        data = changed.get(row['path'])
        if data is None:
            data = (ROOT/row['path']).read_bytes()
        need(len(data) == row['size_bytes'] and sha_bytes(data) == row['sha256'], 'source raced during export')
        if target.exists():
            need(target.read_bytes() == data, 'duplicate exported source differs')
        else:
            with target.open('xb') as stream:
                stream.write(data)
    builder = output/'runtime/a1b2a3/build.py'
    builder.parent.mkdir(parents=True, exist_ok=True)
    with builder.open('xb') as stream:
        stream.write(BASE_BUILDER.read_bytes())
    with (builder.parent/'source_manifest.json').open('xb') as stream:
        stream.write(json_bytes(manifest))
    legacy().base().check_sources(output, builder.parent/'source_manifest.json')
    return builder


def manifest_sizes(manifest):
    unique = {}
    for row in manifest['sources']:
        if row['path'] in unique:
            need(unique[row['path']] == row['size_bytes'], 'duplicate source size mismatch')
        unique[row['path']] = row['size_bytes']
    return dict(source_rows=len(manifest['sources']), source_unique_files=len(unique),
        export_payload_bytes=sum(unique.values())+pin(BASE_BUILDER)['size_bytes']+len(json_bytes(manifest)),
        staged_source_payload_bytes=sum(r['size_bytes'] for r in manifest['sources']),
        manifest_bytes=len(json_bytes(manifest)),
        derived_payload_bytes=sum(r['size_bytes'] for r in manifest['sources']
            if r['path'] in (FLU, SPOT, 'src/equation_diagnostic.f90', 'src/equation_kernel.f90', 'src/prefix_control_kernel.f90')))


def disk_design(manifest, *, old_projected_bytes=None, new_source_bytes=None):
    """A proposal, not a fresh resource measurement or an authorization.

    Build is a whole-tree envelope, inclusive of its second source copy,
    objects, archives, modules, runtime, tool logs and compiler TMPDIR. Export
    and durable candidate coexist and are charged separately. A future gate
    must enforce each envelope; no current historical root/reserve is freed.
    """
    sizes = manifest_sizes(manifest)
    export = max(32*2**20, ((sizes['export_payload_bytes']+2**20-1)//2**20)*2**20)
    envelopes = dict(export_bytes=export, build_tree_bytes=512*2**20,
        candidate_bytes=96*2**20, control_evidence_bytes=2*2**20)
    need(sizes['staged_source_payload_bytes'] < envelopes['build_tree_bytes'], 'source exceeds proposed build envelope')
    for name, value in (('old_projected_bytes', old_projected_bytes), ('new_source_bytes', new_source_bytes)):
        need(value is None or type(value) is int and value >= 0, 'nonnegative optional measured bytes: '+name)
    delta = sum(envelopes.values())+(new_source_bytes or 0)
    return dict(status='DESIGN_ENVELOPES_NOT_MEASURED_OR_ADMITTED', sizes=sizes,
        envelopes=envelopes, additional_bytes_including_known_new_sources=delta,
        projected_total_bytes=None if old_projected_bytes is None else old_projected_bytes+delta,
        inherited_charged_roots=162, inherited_roots_and_unconditional_reserves_retained=True,
        historical_caps_are_reference_only=True, execution_admitted=False,
        new_source_bytes=new_source_bytes,
        scope='One candidate/control mode; second disabled build would need separately charged fresh roots',
        caveat='512 MiB build tree is a proposed hard envelope, not a guaranteed compiler footprint; complete current roots, free-space reserves and open-unlinked files require the owning resource gate')


def runtime_forbidden(argv):
    need(argv and all(isinstance(v, (str, Path)) for v in argv), 'nonempty command required')
    need(Path(str(argv[0])).name not in ('Dragon', 'white_tracking', 'make_route_contract', 'white_fixture'),
         'built program execution is forbidden in this entry')


def validate_paths(args):
    roots = [Path(args.export), Path(args.output), Path(args.candidate)]
    need(len(set(roots)) == 3 and all(p.is_absolute() for p in roots), 'distinct absolute fresh build roots required')
    need(not any(a in b.parents for a in roots for b in roots if a != b), 'build roots must not overlap')
    for path in roots[:2]:
        fresh_external(path)
    candidate = roots[2]
    need('..' not in candidate.parts and not any(c.isspace() for c in str(candidate)), 'clean candidate path required')
    need(candidate != ROOT and candidate not in ROOT.parents, 'candidate cannot replace source root or ancestor')
    need(not any(p.is_symlink() for p in (candidate, *candidate.parents)), 'symlink candidate path')
    need(candidate.parent.is_dir() and not os.path.lexists(candidate), 'fresh candidate and existing parent required')
    return roots


def dependency_pins():
    return {str(p): pin(p) for p in (Path(__file__), HERE/'test_prefix_control_build.py', LEGACY,
        BASE_BUILDER, BASE_MANIFEST, DESIGN, REAPING, HERE/'equation_kernel.f90',
        HERE/'equation_diagnostic.f90', *(HERE/n for n in NEW_SOURCES))}


def read_receipt(path):
    path = Path(path)
    row = pin(path)
    need(row['size_bytes'] <= 2*2**20, 'preparation receipt exceeds 2 MiB')

    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'duplicate preparation receipt field')
            result[key] = value
        return result

    def invalid(value):
        raise RuntimeError('nonfinite preparation receipt number')

    value = json.loads(path.read_bytes(), object_pairs_hook=pairs, parse_constant=invalid)
    need(pin(path) == row, 'preparation receipt raced')
    return value, row


def validate_preparation_receipt(args, receipt):
    """Authenticate a separate preparation decision; never infer permission."""
    required = {'schema', 'status', 'control', 'source_manifest_sha256', 'source_pins', 'paths',
        'limits', 'envelopes', 'resource_caps', 'measured', 'resource_report_pin', 'authorization_pin',
        'transport_authorized', 'initialization_authorized', 'execution_admitted'}
    need(type(receipt) is dict and set(receipt) == required, 'exact preparation receipt fields required')
    need(receipt['schema'] == PREPARATION_SCHEMA and receipt['status'] == 'PASS_PREPARATION_ONLY',
         'explicit preparation-only receipt required')
    need(receipt['transport_authorized'] is False and receipt['initialization_authorized'] is False and
         receipt['execution_admitted'] is False, 'preparation cannot grant execution')
    need(receipt['control'] == mode(args.control) and json_bytes(receipt['limits']) == json_bytes(LIMITS),
         'preparation mode/limits differ')
    paths = dict(export=str(Path(args.export)), build=str(Path(args.output)), candidate=str(Path(args.candidate)))
    need(receipt['paths'] == paths and all(Path(p).is_absolute() and '..' not in Path(p).parts
         for p in paths.values()), 'preparation output roots differ')
    manifest, _, _ = source_plan(args.control)
    need(receipt['source_manifest_sha256'] == sha_bytes(json_bytes(manifest)), 'preparation source plan changed')
    required_pins = dependency_pins()
    need(type(receipt['source_pins']) is dict and set(required_pins) <= set(receipt['source_pins']),
         'preparation source closure incomplete')
    for path, row in receipt['source_pins'].items():
        need(Path(path).is_absolute() and row['path'] == path and pin(path) == row, 'preparation source changed')
    need(all(receipt['source_pins'][p] == r for p, r in required_pins.items()), 'preparation dependencies differ')
    need(receipt['envelopes'] == disk_design(manifest)['envelopes'], 'complete proposed envelopes required')
    caps, measured = receipt['resource_caps'], receipt['measured']
    need(type(caps) is dict and set(caps) == {'fresh_bytes', 'source_bytes'}, 'preparation resource caps required')
    need(type(measured) is dict and set(measured) == {'projected_fresh_bytes', 'projected_source_bytes',
        'inherited_root_count', 'inherited_reserves_retained', 'complete_current_measurement'},
        'complete preparation resource measurement required')
    need(type(measured['inherited_root_count']) is int and measured['inherited_root_count'] == 162 and
         measured['inherited_reserves_retained'] is True and measured['complete_current_measurement'] is True,
         'old 162 roots and reserves cannot be omitted')
    for cap_key, measured_key in (('fresh_bytes', 'projected_fresh_bytes'), ('source_bytes', 'projected_source_bytes')):
        need(type(caps[cap_key]) is int and type(measured[measured_key]) is int and
             0 <= measured[measured_key] < caps[cap_key], 'preparation resource cap exceeded or invalid')
    for name in ('resource_report_pin', 'authorization_pin'):
        need(pin(receipt[name]['path']) == receipt[name], 'preparation evidence changed')
    return manifest


def run_build(args, *, checkpoint, resource_receipt):
    """Compile under an owning resource gate; this function creates no gate."""
    need(callable(checkpoint), 'an external full-resource checkpoint is required')
    need(type(args.jobs) is int and args.jobs == 1, 'one compilation job required')
    mode(args.control)
    started = time.monotonic()
    need(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0), 'existing owner timer cannot be replaced')

    def expired(*_):
        raise TimeoutError('300 s preparation bound: reserving the final two seconds for independent cleanup')

    previous = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, 298)
    try:
        return _run_build(args, checkpoint, resource_receipt, started)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _run_build(args, checkpoint, resource_receipt, started):
    validate_preparation_receipt(args, resource_receipt)
    old = legacy()
    reaping = load(REAPING, 'prefix_control_owned_reaping')
    roots = validate_paths(args)
    checkpoint()
    source_plan(args.control)
    before = dependency_pins()
    builder = export_source(roots[0], args.control)
    module = load(builder, 'prefix_control_exported_builder')
    peak = 0
    commands_base = module.Commands

    def guard():
        nonlocal peak
        need(time.monotonic()-started < LIMITS['host_seconds']-2, '300 s compilation deadline including cleanup')
        checkpoint()
        peak = max(peak, old.process_rss())
        need(peak < LIMITS['rss_bytes'], '512 MiB complete compilation process-tree RSS cap')
        need(time.monotonic()-started < LIMITS['host_seconds']-2, '300 s compilation deadline including cleanup')

    class BoundedCommands(commands_base):
        def run(self, label, argv, cwd=None, timeout=120, data=None, expected=None):
            requested = list(map(str, argv))
            argv = old.bounded_compiler_argv(label, argv)
            runtime_forbidden(argv)
            need(data is None and expected is None, 'compile-only commands cannot supply a runtime deck')
            guard()
            log = self.output/'logs'/(label+'.log')
            then = time.monotonic()
            child = None
            cleanup = None
            error = None
            with log.open('xb') as stream:
                try:
                    proc = subprocess.Popen(list(map(str, argv)), cwd=cwd or self.output, env=self.env,
                        stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
                    child = reaping.OwnedChild(proc, 'compiler')
                    need(child.ownership_valid, 'new compiler process isolation unverified')
                    while child.poll('compiler')['state'] == 'RUNNING':
                        guard()
                        need(time.monotonic()-then < min(timeout, 298), 'individual compiler command deadline')
                        time.sleep(0.05)
                    need(child.reaped and child.returncode == 0, 'compiler raw exit status is not zero')
                except BaseException as failure:
                    error = failure
                finally:
                    if child is not None:
                        # Independent raw reaping still runs when a signal or
                        # ownership probe fails; absence never manufactures 0.
                        deadline = min(time.monotonic()+2, started+300)
                        try:
                            cleanup = reaping.cleanup_owned(child, None, deadline=deadline,
                                close_pipe=lambda: None,
                                observe_group=lambda pgid: observe_compiler_group(pgid, deadline))
                            need(cleanup['cleanup_complete'], 'compiler cleanup or independent group observation incomplete')
                        except BaseException as failure:
                            cleanup = cleanup or dict(cleanup_complete=False,
                                error=type(failure).__name__+': '+str(failure))
                            if error is None:
                                error = failure
                    self.rows.append(dict(label=label, argv=list(map(str, argv)), original_recipe_argv=requested,
                        cwd=str(cwd or self.output), returncode=None if child is None else child.returncode,
                        raw_child=None if child is None else child.snapshot(), cleanup=cleanup,
                        timed_out=isinstance(error, TimeoutError), seconds=time.monotonic()-then,
                        timeout_seconds=min(timeout, 298), sampled_preparation_process_tree_peak_bytes=peak,
                        error=None if error is None else type(error).__name__+': '+str(error), log=pin(log)))
            if error is not None:
                raise error
            guard()
            return log.read_text(errors='replace')

    module.Commands = BoundedCommands
    guard()
    code = module.build(argparse.Namespace(output=str(roots[1]), fc=args.fc, cc=args.cc, cpp=args.cpp, jobs=1))
    need(code == 0, 'full compile failed')
    for p, row in before.items():
        need(pin(p) == row, 'build dependency changed')
    stage(roots[1], roots[2], args.control)
    guard()
    return dict(status=STATUS, elapsed_seconds=time.monotonic()-started,
        sampled_process_tree_peak_bytes=peak, source_pins=before, limits=LIMITS,
        candidate_manifest=pin(roots[2]/'candidate_manifest.json'), qualification=QUALIFICATION)


def observe_compiler_group(pgid, deadline):
    remaining = deadline-time.monotonic()
    if remaining <= 0:
        return dict(state='UNKNOWN', reason='DEADLINE')
    try:
        observed = subprocess.run(['/bin/ps', '-axo', 'pid=,pgid='], capture_output=True, text=True,
            check=True, timeout=min(remaining, 0.2))
        rows = [tuple(map(int, line.split())) for line in observed.stdout.splitlines()]
        need(all(len(row) == 2 for row in rows), 'malformed process group table')
        return dict(state='PRESENT' if any(group == pgid for pid, group in rows) else 'ABSENT')
    except Exception as error:
        return dict(state='UNKNOWN', error=type(error).__name__+': '+str(error))


def stage(output, destination, control='disabled'):
    destination = Path(destination)
    need(destination.is_absolute() and not os.path.lexists(destination), 'fresh absolute candidate required')
    need(not any(p.is_symlink() for p in destination.parents), 'symlink candidate parent')
    report = json.loads((output/'build_report.json').read_bytes())
    manifest, changed, proof = source_plan(control)
    need(report['status'] == 'PASS_SOURCE_BUILD_NO_TRANSPORT' and report['transport_executed'] is False,
         'successful compile-only report required')
    need(report['source_manifest']['sha256'] == sha_bytes(json_bytes(manifest)), 'wrong build manifest')
    need(set(report['runtime_files']) == set(RUNTIME_NAMES), 'exact runtime closure required')
    destination.mkdir()
    for name, row in report['runtime_files'].items():
        source = output/'runtime'/name
        need(pin(source) == row, 'built runtime changed')
        target = destination/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        target.chmod(0o755)
    (destination/'build_report.json').write_bytes((output/'build_report.json').read_bytes())
    (destination/'derived_manifest.json').write_bytes(json_bytes(manifest))
    for name, data in changed.items():
        target = destination/'derived_sources'/Path(name).name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(data)
    for command in report['commands']:
        need(command['returncode'] == 0 and command['timed_out'] is False and command.get('error') is None,
             'unsuccessful compilation command')
        source = Path(command['log']['path'])
        need(pin(source) == command['log'], 'build log changed')
        target = destination/'logs'/source.name
        target.parent.mkdir(exist_ok=True)
        need(not target.exists(), 'duplicate build log destination')
        shutil.copyfile(source, target)
    inventory = {str(p.relative_to(destination)): pin(p) for p in sorted(destination.rglob('*')) if p.is_file()}
    candidate = dict(schema=SCHEMA, status=STATUS, protocol=protocol(control), qualification=QUALIFICATION,
        inventory=inventory, source_derivation=proof,
        provenance_pins=dependency_pins(),
        build_report_temporary_paths_are_historical_only=True, temporary_build_tree_required=False)
    (destination/'candidate_manifest.json').write_bytes(json_bytes(candidate))
    validate_candidate(destination)


def validate_candidate(path):
    directory = Path(path)
    need(not any(p.is_symlink() for p in (directory, *directory.parents)), 'symlink candidate')
    need(not any(p.is_symlink() for p in directory.rglob('*')), 'symlink candidate member')
    candidate = json.loads((directory/'candidate_manifest.json').read_bytes())
    need(candidate.get('schema') == SCHEMA and candidate.get('status') == STATUS, 'wrong candidate schema/status')
    control = candidate['protocol']['control']
    need(json_bytes(candidate['protocol']) == json_bytes(protocol(control)) and
         json_bytes(candidate['qualification']) == json_bytes(QUALIFICATION),
         'candidate qualification changed')
    inventory = candidate['inventory']
    need(set(RUNTIME_NAMES) <= set(inventory), 'missing runtime closure')
    need({str(p.relative_to(directory)) for p in directory.rglob('*') if p.is_file()} ==
         set(inventory)|{'candidate_manifest.json'}, 'candidate inventory changed')
    for name, row in inventory.items():
        need(not Path(name).is_absolute() and '..' not in Path(name).parts, 'unsafe candidate member')
        need(pin(directory/name) == row, 'candidate content changed')
    for path, row in candidate['provenance_pins'].items():
        need(pin(path) == row, 'candidate provenance changed')
    need(candidate['provenance_pins'] == dependency_pins(), 'candidate provenance closure changed')
    manifest, changed, proof = source_plan(control)
    need(json_bytes(candidate['source_derivation']) == json_bytes(proof), 'candidate hook proof changed')
    need((directory/'derived_manifest.json').read_bytes() == json_bytes(manifest), 'candidate manifest changed')
    for name, raw in changed.items():
        need((directory/'derived_sources'/Path(name).name).read_bytes() == raw, 'candidate derived source changed')
    report = json.loads((directory/'build_report.json').read_bytes())
    need(report['status'] == 'PASS_SOURCE_BUILD_NO_TRANSPORT' and report['transport_executed'] is False,
         'candidate is not compile-only')
    need(report['source_manifest']['sha256'] == sha_bytes(json_bytes(manifest)), 'candidate build manifest differs')
    need(report['builder']['sha256'] == pin(BASE_BUILDER)['sha256'], 'candidate base builder differs')
    need(set(report['runtime_files']) == set(RUNTIME_NAMES), 'build runtime closure differs')
    for name, row in report['runtime_files'].items():
        need(all(inventory[name][k] == row[k] for k in ('size_bytes', 'sha256')), 'candidate runtime differs')
    for row in report['commands']:
        need(row['returncode'] == 0 and row['timed_out'] is False and row.get('error') is None, 'bad command receipt')
        saved = inventory['logs/'+Path(row['log']['path']).name]
        need(all(saved[k] == row['log'][k] for k in ('size_bytes', 'sha256')), 'saved build log differs')
    return candidate


def main(argv=None, *, checkpoint=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest='action', required=True)
    for name in ('check', 'source-plan', 'export', 'build'):
        item = sub.add_parser(name, allow_abbrev=False)
        item.add_argument('--control', choices=CONTROL_MODES, default='disabled')
        if name in ('export', 'build'):
            item.add_argument('--export', required=True)
        if name == 'build':
            item.add_argument('--output', required=True)
            item.add_argument('--candidate', required=True)
            item.add_argument('--fc', default='gfortran')
            item.add_argument('--cc', default='cc')
            item.add_argument('--cpp', default='/usr/bin/cpp')
            item.add_argument('--jobs', type=int, choices=[1], default=1)
            item.add_argument('--preparation-receipt', required=True)
    verify = sub.add_parser('verify', allow_abbrev=False)
    verify.add_argument('path')
    args = parser.parse_args(argv)
    if args.action in ('check', 'source-plan'):
        manifest, changed, proof = source_plan(args.control)
        result = manifest if args.action == 'source-plan' else dict(status='PASS_PREFIX_CONTROL_SOURCE_DERIVATION',
            proof=proof, manifest_sha256=sha_bytes(json_bytes(manifest)), sizes=manifest_sizes(manifest),
            disk_design=disk_design(manifest), protocol=protocol(args.control), qualification=QUALIFICATION)
    elif args.action == 'export':
        result = dict(status='EXPORTED_SOURCE_ONLY_NOT_ADMITTED', builder=str(export_source(args.export, args.control)),
                      qualification=QUALIFICATION)
    elif args.action == 'build':
        need(callable(checkpoint), 'build requires owning full-resource checkpoint; standalone CLI never manufactures one')
        receipt, receipt_pin = read_receipt(args.preparation_receipt)
        result = run_build(args, checkpoint=checkpoint, resource_receipt=receipt)
        need(pin(args.preparation_receipt) == receipt_pin, 'preparation receipt changed')
    else:
        result = dict(status=validate_candidate(args.path)['status'], qualification=QUALIFICATION)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
