#!/usr/bin/env python3
"""Bind the frozen A1/B2/A3 evidence on this machine; never execute a solver.

Historical receipts are immutable evidence, not current-machine admission.
Only ``prepare`` and ``check`` exist. Even a PASS cannot launch the old Host,
whose execution claim and transitive resource guard require separate admission.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import stat
import sys
import time


ROOT = Path(__file__).resolve().parents[2]
SOURCE_REL = Path('validation/axial_material/root64_epoch_recovery_20261011/current_full370_real_operator_control_source_v1_20261015/current_A1_B2_A3_small_axial_engineering_context_source_v1_UNREADY')
PLAN_SHA = '598a7942d690afdd34b7dbcfa631747c24b1609c6655611645eff7a48961ddeb'
BUNDLE = ROOT / 'validation/artifacts/a1b2a3-local-preflight-20261020'
SUCCESSOR = ROOT / 'validation/axial_material/small_axial_engineering_context_marker_fix'
SCHEMA = 'A1_B2_A3_LOCAL_BINDINGS_PREFLIGHT_ONLY_V1'
CONFIG = {'axial_acce_accel': 0, 'axial_acce_free': 3, 'cells_per_zone': 16,
          'eps_axial': 5e-8, 'eps_mccg': 2.5e-8, 'eps_radial': 2.5e-7,
          'maxinr': 740, 'maxout': 500, 'radial_acce_accel': 3,
          'radial_acce_free': 3, 'rank': 1, 'sn': 32, 'zone_height_cm': 50.0}
CAPS = {'whole_seconds': 1800, 'stage_seconds': 600, 'rss_mib': 512,
        'fresh_bytes': 2 * 2**30, 'history_bytes': 96 * 2**30,
        'cold_reserve_bytes': 20971764748, 'metadata_reserve_bytes': 64 * 2**20,
        'free_floor_bytes': 8 * 2**30, 'threads': 1, 'children_at_once': 1, 'retries': 0}
THREAD_ENV = {k: '1' for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
    'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')}
NO_EXECUTION = {k: False for k in ('production_execution_admitted',
    'original_host_admission_replayed', 'complete_historical_graph_recertified',
    'native_transport_started', 'new_basis_computed', 'physics_qualified',
    'online_BOOT_qualified', 'AAA_qualified', 'ABA_admitted')}
OLD_COMPILER = '/opt/homebrew/Cellar/gcc/15.2.0_1/bin/gfortran-15'
RECOVERED_SOURCES = {'PyNjoy.py', 'endfb8r1_shem370_v5p1.py'}
RUNTIME_SEAL_SHA = '10c3fcd35b926d1a630035f24c93f0f7a3a222669cc93dee9b18c95750f0957d'
SEMANTIC_SHA = '3890c5985accc8b53e1f8d471692db12938d817c15d4e92a1f8a8819b9fb1385'
DECK_SHA = {
    'train': 'f51c4ec8fef414f5046183a431e8f2b352a963b05076086b6c8bb272fb3dc9c7',
    'rank': 'e772fe36155f43ed6874222e02bdd9256e7e5ab1d2cf074938f8b8a63bc56557',
    'initial': 'd2b61141cf0f3af9f5110a3cddd8ed80a289c79623e2f952717b410b89e2f0b9',
    'axial': '22f6d143e4c41e445aef0ff05d92a7e4229297ecca7d93110d7d14185297b527'}


class Refusal(RuntimeError):
    pass


def need(condition, message):
    if not condition:
        raise Refusal(message)


def same_json(left, right):
    # Python equality alone accepts True as the integer 1.
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(right, sort_keys=True, allow_nan=False)


def identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns]


def no_symlinks(path):
    path = Path(path)
    need(path.is_absolute() and '..' not in path.parts, f'not an absolute clean path: {path}')
    need(not any(p.is_symlink() for p in (path, *path.parents)), f'symlink: {path}')


def stable_pin(path, *, allow_tool_hardlink=False, expected=None):
    """Hash to EOF, binding both the open FD and pathname before and after."""
    path = Path(path)
    no_symlinks(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode), f'not regular: {path}')
    need(before.st_uid in (os.getuid(), 0), f'foreign owner: {path}')
    need(before.st_nlink == 1 or (allow_tool_hardlink and before.st_nlink == 2),
         f'hardlink: {path}')
    digest = hashlib.sha256()
    total = 0
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        need(identity(before) == identity(os.fstat(stream.fileno())), f'open race: {path}')
        while block := stream.read(2**20):
            total += len(block)
            digest.update(block)
        need(identity(before) == identity(os.fstat(stream.fileno())), f'EOF race: {path}')
    no_symlinks(path)
    need(identity(before) == identity(path.lstat()) and total == before.st_size,
         f'path changed during hash: {path}')
    result = dict(path=str(path), sha256=digest.hexdigest(), size_bytes=total,
                  identity=identity(before))
    if expected is not None:
        need(same_json(result, expected), f'current file identity/content changed: {path}')
    return result


def read_pinned_bytes(pin):
    """The caller has already streamed the bytes; guard the small reread too."""
    path = Path(pin['path'])
    need(pin['size_bytes'] < 16 * 2**20, f'metadata too large: {path}')
    no_symlinks(path)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        need(identity(os.fstat(stream.fileno())) == pin['identity'], 'metadata open changed')
        raw = stream.read(pin['size_bytes'] + 1)
        need(identity(os.fstat(stream.fileno())) == pin['identity'], 'metadata EOF changed')
    need(hashlib.sha256(raw).hexdigest() == pin['sha256'] and
         identity(path.lstat()) == pin['identity'], 'metadata changed')
    return raw


def read_json(pin):
    return json.loads(read_pinned_bytes(pin))


def collect_roles(value, pointer=''):
    result = defaultdict(list)
    def walk(v, where):
        if isinstance(v, dict):
            if isinstance(v.get('path'), str) and ('sha256' in v or 'identity' in v):
                result[v['path']].append({'json_pointer': where, 'pin': v})
            for key, child in v.items():
                walk(child, where + '/' + key.replace('~', '~0').replace('/', '~1'))
        elif isinstance(v, list):
            for index, child in enumerate(v):
                walk(child, where + '/' + str(index))
    walk(value, pointer)
    return dict(sorted(result.items()))


def map_historical(path, root=ROOT):
    """Only known prefix migrations; the historical Python/GCC are not aliases."""
    old = Path(path)
    need(old.is_absolute() and '..' not in old.parts, f'invalid historical path: {path}')
    if path == OLD_COMPILER:
        return (root.parent / '_tools/envs/fortran-build/bin/gfortran').resolve(), 'toolchain_replacement'
    if old.parent == Path('${PYNJOY_ROOT}') and old.name in RECOVERED_SOURCES:
        return root.parent / '_recovery/restored/source/PyNJOY' / old.name, 'original_source_recovered'
    if old.is_relative_to('${SPOT_ROOT}'):
        return root / old.relative_to('${SPOT_ROOT}'), 'relocated_identical_bytes'
    if old.is_relative_to('${HOME}'):
        return root.parent / old.relative_to('${HOME}'), 'relocated_identical_bytes'
    if old.is_relative_to('/Library/Developer/CommandLineTools/SDKs'):
        return old, 'unchanged_system_path'
    raise Refusal(f'unmapped historical path: {path}')


def validate_policy(plan):
    need(same_json(plan['production_config'], CONFIG) and same_json(plan['original_caps'], CAPS),
         'configuration or resource thresholds changed')
    need(plan['one_shared_basis_training_order'] == ['A1', 'B2', 'A3'] and
         plan['global_case_name'] == 'PIN-ABA', 'A1/B2/A3 order changed')
    need(same_json([(p['plane'], p['material'], p['expected_case']) for p in plan['producers']],
         [(1, 'A', 'R64WARM-A-V1 '), (2, 'B', 'R64WARM-B-V1 '), (3, 'A', 'R64-A3-WARM1 ')]),
         'producer roles changed')
    need(plan['fixed_readonly_fd_numbers'] == [101, 102, 103] and
         plan['exact_ordered_FD_roles'] == ['current_complete_PACK', 'original_plane1_RCON', 'original_plane2_RCON'],
         'readonly FD roles changed')
    need(plan['exact_native_stage_labels'] == ['train', 'rank', 'white_tracking', 'make_route_contract', 'initial', 'axial']
         and plan['expected_stage_exit_codes'] == [None] * 6, 'future stages promoted to success')


def history_bindings(plan, root=ROOT, expected=None):
    roles = collect_roles(plan)
    absent = {p['path'] for p in plan['exact59_historical_absent_pins']}
    need(len(absent) == 59, 'historical absent inventory changed')
    if expected is not None:
        need([p['historical_path'] for p in expected] == list(roles), 'missing/reordered historical roles')
    rows = []
    for index, (old, refs) in enumerate(roles.items()):
        path, kind = map_historical(old, root)
        current = None
        if old in absent:
            no_symlinks(path)
            need(not path.exists(), f'historical absent role reappeared: {path}')
            kind = 'historically_absent_not_recreated'
        else:
            current = stable_pin(path, allow_tool_hardlink=kind == 'toolchain_replacement')
            if kind != 'toolchain_replacement':
                for ref in refs:
                    pin = ref['pin']
                    if 'sha256' in pin:
                        need(current['sha256'] == pin['sha256'], f'historical SHA mismatch: {path}')
                    if 'size_bytes' in pin:
                        need(current['size_bytes'] == pin['size_bytes'], f'historical size mismatch: {path}')
                if not any('sha256' in r['pin'] for r in refs):
                    kind = 'historical_metadata_only_new_content_baseline'
        row = dict(historical_path=old, historical_references=refs,
                   binding_kind=kind, current=current, current_path=str(path))
        if expected is not None:
            need(same_json(row, expected[index]), f'binding/current7 changed: {old}')
        rows.append(row)
    return rows


def runtime_bindings(bundle, plan):
    runtime = bundle / 'runtime'
    manifest = stable_pin(runtime / 'runtime.sha256')
    need(manifest['sha256'] == RUNTIME_SEAL_SHA, 'unreviewed runtime seal')
    files = {}
    for line in read_pinned_bytes(manifest).decode().splitlines():
        digest, name = line.split('  ', 1)
        need(not Path(name).is_absolute() and '..' not in Path(name).parts and name not in files,
             'unsafe/duplicate runtime manifest entry')
        pin = stable_pin(runtime / name)
        need(pin['sha256'] == digest, f'runtime SHA mismatch: {name}')
        files[name] = pin
    need(len(files) == 39, 'runtime inventory changed')
    report = read_json(files['derivation_report.json'])
    need(report['status'] == 'PASS_LOCAL_LOADER_AND_PARSER_ONLY' and
         report['transport_executed'] is False and
         report['pack_training_initial_axial_full_host_executed'] is False and
         report['originals_unchanged'] is True, 'runtime derivation not closed')
    for name, row in report['files'].items():
        need(files[name]['sha256'] == row['derived_sha256'], 'derived executable/library changed')
    need(report['files']['Dragon']['source_sha256'] == plan['runtime_pin']['sha256'],
         'wrong specialized Dragon lineage')
    need(report['files']['white_tracking']['source_sha256'] ==
         plan['small_tool_saved_SHA_and_current7_candidate_roles']['white_tracking']['sha256'],
         'wrong white_tracking lineage')
    return dict(seal=manifest, files=files,
                executable_roles={k: files[k] for k in ('Dragon', 'white_tracking', 'make_route_contract')})


def environment_binding(root=ROOT):
    expected_python = (root.parent / '_tools/envs/openmc-dev/bin/python3.12').resolve()
    need(Path(sys.executable).resolve() == expected_python and sys.version_info[:2] == (3, 12),
         'use the restored openmc-dev Python 3.12 via script/spot-env.sh')
    need(sys.flags.optimize == 0 and sys.dont_write_bytecode and
         sys.flags.no_user_site == 1 and os.environ.get('PYTHONNOUSERSITE') == '1',
         'Python optimization/site/bytecode environment changed')
    need(not os.environ.get('PYTHONPATH') and not os.environ.get('PYTHONHOME') and
         sys.getprofile() is None and sys.gettrace() is None, 'Python import/debug override present')
    need(all(os.environ.get(k) == v for k, v in THREAD_ENV.items()), 'thread limits changed')
    need(not any(k.startswith('DYLD_') and v for k, v in os.environ.items()),
         'external DYLD override present')
    return dict(python=stable_pin(expected_python, allow_tool_hardlink=True),
                python_version=platform.python_version(), platform=platform.platform(),
                machine=platform.machine(), threads=THREAD_ENV, optimize=0,
                no_user_site=True, no_bytecode=True,
                compiler=stable_pin((root.parent / '_tools/envs/fortran-build/bin/gfortran').resolve(),
                                    allow_tool_hardlink=True))


def input_roles(plan, history):
    by_old = {r['historical_path']: r['current'] for r in history}
    ordered = [plan['PACK_full_pin'], *plan['ordered_three_plane_RCON_pins'][:2]]
    return dict(readonly_fd_inputs=[dict(fd=n, role=role, pin=by_old[p['path']])
                for n, role, p in zip([101, 102, 103], plan['exact_ordered_FD_roles'], ordered)],
                plane3_rcon=by_old[plan['ordered_three_plane_RCON_pins'][2]['path']],
                producers=[dict(plane=p['plane'], material=p['material'], expected_case=p['expected_case'],
                                archive=by_old[p['archive']['path']],
                                radial_binary_track=by_old[p['radial_binary_track']['path']])
                           for p in plan['producers']])


def source_bindings():
    # These are source/provenance pins. The legacy Host is never imported.
    result = {p.name: stable_pin(p) for p in sorted(SUCCESSOR.glob('*.py'))} | {
        'SOURCE_ONLY_PATCH.json': stable_pin(SUCCESSOR / 'SOURCE_ONLY_PATCH.json'),
        'preflight_a1b2a3_local.py': stable_pin(Path(__file__).resolve()),
        'spot-env.sh': stable_pin(ROOT / 'script/spot-env.sh')}
    patch = read_json(result['SOURCE_ONLY_PATCH.json'])
    expected_names = {'complete_B_engineering_context_readback.UNREADY.py',
                      'open_exact_PACK_and_RCONs_then_same_PID_exec.UNREADY.py',
                      'run_current_B_small_axial_engineering_context_Root_only.UNREADY.py',
                      'small_B_engineering_context_contract.UNREADY.py', 'small_B_engineering_decks.UNREADY.py'}
    need(len(patch['files']) == 5 and {r['name'] for r in patch['files']} == expected_names and
         {p.name for p in SUCCESSOR.glob('*.py')} == expected_names, 'successor source inventory changed')
    for row in patch['files']:
        current = result[row['name']]
        need(current['sha256'] == row['successor_sha256'] and current['size_bytes'] == row['successor_size_bytes'],
             'successor source differs from marker-only patch')
        original = stable_pin(ROOT / row['historical_path'])
        need(row['historical_path'] == str(SOURCE_REL / row['name']) and
             original['sha256'] == row['historical_sha256'], 'marker patch historical source changed')
        if row['name'] != patch['host']:
            need(current['sha256'] == original['sha256'], 'unexpected companion source change')
    host = read_pinned_bytes(result[patch['host']]).decode()
    original_host = read_pinned_bytes(stable_pin(ROOT / SOURCE_REL / patch['host'])).decode()
    old_call, new_call = patch['change']['old_call'], patch['change']['new_call']
    need(original_host.count(old_call) == 1 and host == original_host.replace(old_call, new_call),
         'successor change exceeds the exact route marker correction')
    return result


def prepared_assets(plan, history, bundle, *, prepare=False):
    """Prepare only four tiny decks and the four allowed small input copies."""
    by_old = {r['historical_path']: r['current'] for r in history}
    originals = {'plane3_rcon.xsm': by_old[plan['ordered_three_plane_RCON_pins'][2]['path']]}
    originals.update({f'radial{p["plane"]}.bin': by_old[p['radial_binary_track']['path']] for p in plan['producers']})
    old_context = ROOT / 'validation/artifacts/axial-material-current-A1-B2-A3-small-axial-engineering-context-20261016-v1/context'
    for label, digest in DECK_SHA.items():
        pin = stable_pin(old_context / (label + '.x2m'))
        need(pin['sha256'] == digest, 'deck differs from the original pure builder output')
        originals[label + '.x2m'] = pin
    folder = bundle / 'prepared_inputs'
    no_symlinks(folder)
    if prepare:
        folder.mkdir(exist_ok=True)
    result = {}
    for name, source in originals.items():
        dest = folder / name
        no_symlinks(dest)
        if prepare and not dest.exists():
            need(source['size_bytes'] < 3 * 2**20, 'large scientific copy forbidden')
            with os.fdopen(os.open(source['path'], os.O_RDONLY | os.O_NOFOLLOW), 'rb') as src, dest.open('xb') as out:
                need(identity(os.fstat(src.fileno())) == source['identity'], 'copy source identity changed')
                shutil.copyfileobj(src, out, 2**20)
                out.flush()
                os.fsync(out.fileno())
                need(identity(os.fstat(src.fileno())) == source['identity'], 'copy source EOF changed')
        pin = stable_pin(dest)
        need(pin['sha256'] == source['sha256'] and pin['size_bytes'] == source['size_bytes'], 'prepared input changed')
        need(pin['identity'][:2] != source['identity'][:2], 'prepared input must be a distinct small copy')
        result[name] = dict(source=source, prepared=pin)
    return result


def write_new_json(path, value):
    no_symlinks(path)
    with Path(path).open('x') as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def revalidate_current_graph(result):
    """Close the whole scan: an early file must still have its checked current7."""
    current = [row['current'] for row in result['history'] if row['current']]
    for key in ('historical_plan', 'inputs', 'runtime', 'environment', 'successor_source',
                'semantic_preflight', 'semantic_support', 'prepared_inputs'):
        current.extend(ref['pin'] for refs in collect_roles(result[key]).values() for ref in refs)
    seen = set()
    for pin in current:
        path = Path(pin['path'])
        stamp = (str(path), tuple(pin['identity']))
        if stamp in seen:
            continue
        seen.add(stamp)
        no_symlinks(path)
        need(identity(path.lstat()) == pin['identity'], f'file changed before preflight closure: {path}')
    for row in result['history']:
        if row['current'] is None:
            path = Path(row['current_path'])
            no_symlinks(path)
            need(not path.exists(), f'absent path appeared before closure: {path}')
    need(not Path(result['future_output_root']).exists(), 'future output appeared before closure')


def build_bindings(bundle=BUNDLE, expected=None, *, prepare=False):
    started = time.monotonic()
    plan_pin = stable_pin(ROOT / SOURCE_REL / 'PLAN.json')
    need(plan_pin['sha256'] == PLAN_SHA, 'frozen PLAN changed')
    plan = read_json(plan_pin)
    validate_policy(plan)
    history = history_bindings(plan, expected=None if expected is None else expected['history'])
    future_output = ROOT / 'validation/artifacts/a1b2a3-engineering-next-local'
    no_symlinks(future_output)
    need(not future_output.exists(), 'future engineering output must remain absent')
    semantic = stable_pin(bundle / 'input_semantic_preflight.json')
    need(semantic['sha256'] == SEMANTIC_SHA, 'unreviewed semantic report')
    semantic_report = read_json(semantic)
    need(semantic_report.get('status') == 'PASS_CURRENT_AT_REST_HEADERS_AND_RCON_WITH_HISTORICAL_CONTENT_BINDING',
         'input semantic preflight missing/failed')
    need(semantic_report['historical_plan']['sha256'] == plan_pin['sha256'] and
         semantic_report['native_executed'] is False and semantic_report['physics_qualified'] is False and
         semantic_report['current_complete18_tree_recomputed'] is False and
         semantic_report['online_chain_qualified'] is False and
         all(v is True for v in semantic_report['historical_relationships'].values()), 'invalid semantic scope/relationships')
    inputs = input_roles(plan, history)
    observed = semantic_report['current_PACK_and_RCON_SHA_observations']
    expected_inputs = [row['pin'] for row in inputs['readonly_fd_inputs']] + [inputs['plane3_rcon']]
    need([r['role'] for r in observed] == ['PACK_full_pin', 'plane1_RCON', 'plane2_RCON', 'plane3_RCON'],
         'semantic input inventory changed')
    historical_inputs = [plan['PACK_full_pin'], *plan['ordered_three_plane_RCON_pins']]
    for row, pin, old in zip(observed, expected_inputs, historical_inputs):
        need(same_json(row['historical_pin'], old) and row['bytes_read'] == pin['size_bytes'] and
             row['sha256_matches'] is True and row['identity_stable'] is True, 'semantic historical input binding changed')
        need(same_json(dict(path=row['current_path'], sha256=row['current_sha256'],
                            size_bytes=row['historical_pin']['size_bytes'], identity=row['current_identity']), pin),
             'semantic observation does not bind current PACK/RCON input')
    semantic_support = {name: stable_pin(bundle / name) for name in
                        ('input_hash_observations.json', 'run_input_semantic_preflight.py')}
    need(semantic_support['input_hash_observations.json']['sha256'] ==
         semantic_report['complete_SHA_observation_source']['sha256'], 'semantic observation source changed')
    result = dict(schema=SCHEMA, scope='new-machine bindings and input preflight only',
                  historical_plan=plan_pin, history=history, inputs=inputs,
                  runtime=runtime_bindings(bundle, plan), environment=environment_binding(),
                  successor_source=source_bindings(), semantic_preflight=semantic,
                  semantic_support=semantic_support,
                  prepared_inputs=prepared_assets(plan, history, bundle, prepare=prepare),
                  production_config=CONFIG, original_caps=CAPS,
                  future_output_root=str(future_output),
                  stages=plan['exact_native_stage_labels'], expected_stage_exit_codes=[None] * 6,
                  route_success_marker='ROUTE CONTRACT SEALED: global_rcon.xsm',
                  execution=NO_EXECUTION,
                  historical_reports_rewritten=False,
                  execution_note='The old Host and its transitive guard are not admitted by this binding. No launch command is provided.')
    if expected is not None:
        need(same_json(result, expected), 'local binding policy, input roles, source, environment or runtime changed')
    revalidate_current_graph(result)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)
    need(peak < CAPS['rss_mib'] * 2**20 and time.monotonic() - started < CAPS['stage_seconds'],
         'preflight resource limit exceeded')
    free = shutil.disk_usage(bundle).free
    need(free >= CAPS['free_floor_bytes'] + CAPS['fresh_bytes'], 'free space below preflight floor/reserve')
    return result


def check_manifest(path, expected_sha256):
    pin = stable_pin(path)
    need(pin['sha256'] == expected_sha256, 'binding manifest SHA mismatch')
    manifest = read_json(pin)
    need(manifest['schema'] == SCHEMA, 'wrong local binding schema')
    result = build_bindings(Path(path).parent, expected=manifest)
    counts = defaultdict(int)
    for row in result['history']:
        counts[row['binding_kind']] += 1
    return dict(schema='A1_B2_A3_LOCAL_PREFLIGHT_RESULT_V1',
                status='PASS_CURRENT_BINDINGS_AND_INPUT_PREFLIGHT_NO_EXECUTION',
                manifest_pin=pin, unique_historical_paths=len(result['history']),
                historical_pin_occurrences=sum(len(r['historical_references']) for r in result['history']),
                binding_counts=dict(counts),
                hashed_current_bytes=sum(r['current']['size_bytes'] for r in result['history'] if r['current']),
                execution=NO_EXECUTION, current_free_bytes=shutil.disk_usage(Path(path).parent).free)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='command', required=True)
    prepare = commands.add_parser('prepare', allow_abbrev=False)
    prepare.add_argument('--bundle', type=Path, default=BUNDLE)
    check = commands.add_parser('check', allow_abbrev=False)
    check.add_argument('--manifest', type=Path, default=BUNDLE / 'local_bindings.json')
    check.add_argument('--sha256', required=True)
    check.add_argument('--report', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'prepare':
            result = build_bindings(args.bundle, prepare=True)
            dest = args.bundle / 'local_bindings.json'
            write_new_json(dest, result)
            print(json.dumps(dict(status='PREPARED_PREFLIGHT_ONLY', manifest=stable_pin(dest))))
        else:
            started = time.monotonic()
            result = check_manifest(args.manifest, args.sha256)
            result['elapsed_seconds'] = time.monotonic() - started
            if args.report:
                write_new_json(args.report, result)
            print(json.dumps(result, sort_keys=True))
    except (Refusal, OSError, ValueError, KeyError) as error:
        print(json.dumps(dict(status='REFUSED', reason=str(error))), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
