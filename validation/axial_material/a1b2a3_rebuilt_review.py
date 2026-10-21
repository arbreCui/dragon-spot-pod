#!/usr/bin/env python3
"""Independent, standard-library-only source review of the local A1/B2/A3 Host.

This command does not import the Host, guard, parser or scientific readback. It
checks reviewed source bytes and the sealed PLAN's explicit stage/data bindings.
It cannot start a child or authorize an engineering run. Reviewed hashes below
are deliberately fixed: any later source edit requires another source review.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys


ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / 'validation/artifacts/a1b2a3-rebuilt-host-admission-20261021'
PLAN_PATH = BUNDLE / 'PLAN.json'
BINDINGS_PATH = ROOT / 'validation/artifacts/a1b2a3-rebuilt-preflight-20261021/local_bindings.json'
BINDING_SHA = 'c0075e482b0f9d12bda566b797167aecbd0fe60c1ac284710b6ea86d5e608e58'
CONTROLS_SHA = '9a19e01383ea82b757bec318b4a7649035180a1999f477525db8b6c30e7af0ec'
WHITE_FIXTURE_SHA = 'e4e3f2de8dbb9eeda298a43a1ca6b5bea8bab529accfeb0fe43a9d2c3b5c7f1a'
OUT = ROOT / 'validation/artifacts/a1b2a3-engineering-rebuilt-next-local'
SOURCE_ROLES = ('host', 'guard', 'fd', 'resources', 'admission', 'review')
SUPPORT_ROLES = ('preflight', 'legacy_preflight', 'comparison', 'comparison_fd', 'parser', 'readback', 'deck_builder')
STAGES = ['train', 'rank', 'white_tracking', 'make_route_contract', 'initial', 'axial']
CAPS = dict(whole_seconds=1800, stage_seconds=600, rss_mib=512,
    fresh_bytes=2 * 2**30, history_bytes=96 * 2**30,
    cold_reserve_bytes=20971764748, metadata_reserve_bytes=64 * 2**20,
    free_floor_bytes=8 * 2**30, threads=1, children_at_once=1, retries=0)
CONFIG = dict(axial_acce_accel=0, axial_acce_free=3, cells_per_zone=16,
    eps_axial=5e-8, eps_mccg=2.5e-8, eps_radial=2.5e-7, maxinr=740,
    maxout=500, radial_acce_accel=3, radial_acce_free=3, rank=1, sn=32,
    zone_height_cm=50.0)
ENV = {key: '1' for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
    'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS',
    'PYTHONNOUSERSITE', 'PYTHONDONTWRITEBYTECODE')}
FALSE = {key: False for key in ('physics_qualified', 'AAA_qualified',
    'ABA_admitted', 'online_BOOT_qualified', 'GLOBAL_or_PROJECT_produced',
    'all_transitive_inputs_recertified')}

# Independently reviewed final source bytes. Unlisted or subsequently changed
# sources fail closed; a new PLAN cannot silently bless an implementation edit.
REVIEWED_SOURCE_SHA = {
    "runtime/a1b2a3/compare_runtime.py": "3f63051a65c11921a725e9c4459bfa4fe22f1de7da435c65eb49196213b99bfd",
    "validation/artifacts/axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/runtime/analyze_r64_snapshot.py": "e3e140a86a5d858fc22661c19eed35a61bf59a5f7497d10200d8584b97153978",
    "validation/artifacts/axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/runtime/analyze_r64_tracking_moments.py": "5af25744aad2b5c40113d249c3b0a13a56cdb9e5df63faeae5cd33317eaed93d",
    "validation/artifacts/axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/runtime/check_r64_audit_rejections.py": "c0e0bd68494eec2311f85867c7b50821d04982f40f658d4c99f36cf4ea7ff017",
    "validation/artifacts/axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/runtime/check_r64_normalization_rejections.py": "04a33e0f1bf99774c6f24f6cbf632f9de2c465755c2d81bc8d3ca09246659846",
    "validation/artifacts/axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/runtime/qualified_snapshot_ingestion.py": "4ea482a6f3536bdb61e0de2c0693a8f128893fd7e0ecdaa72b7bd424645f8658",
    "validation/artifacts/axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/runtime/snapshot_control_preflight.py": "f60309e54947de8dc43e7080fd19ca6255652d840493db23b37ff7003c6a0819",
    "validation/axial_material/a1b2a3_local_admission.py": "05f668ba305d3e65f4ff43b96aa0bc223074e8a1d324cffb256d2f4472c97028",
    "validation/axial_material/a1b2a3_local_fd.py": "5253abd8b3ab2972cdd81da487b6d7ccff9204047e9a78936731be8ceb61445d",
    "validation/axial_material/a1b2a3_local_guard.py": "0b3b85fcf1ee4529dcd4898d5a74323b375d96fb58d395bbeafbde8cbff524d6",
    "validation/axial_material/a1b2a3_local_host.py": "a2f2fd5809d6d3e5eac500e731326ad98c01494cac8346f2f5d8634679324df8",
    "validation/axial_material/a1b2a3_local_resources.py": "48b1042a249de1e15ee86333f828f971966d96899768a9b788c926a211303ca9",
    "validation/axial_material/a1b2a3_rebuilt_fd.py": "13171d5eebc76cf567d01524e0ad89eb5740398ccd36732b22db17e6f4e63129",
    "validation/axial_material/a1b2a3_rebuilt_host.py": "26a921a7c3e90e52619d4f7dd9cccb9ef2d1d92ff1bba777f5410981b7260c52",
    "validation/axial_material/a1b2a3_rebuilt_preflight.py": "0639189bfaacf5e799ea69ca971b47ec62a9184fac314a2c74c69f5295a2b410",
    "validation/axial_material/measure_refined_AAA_native_angular_response.py": "a4c28d6b26dcd79f53b65f8b44e9d1256ce392e5028423349fd842f40baf882e",
    "validation/axial_material/preflight_a1b2a3_local.py": "1e3856f808fcfcebee5b6eb187956cd97fb4de989ebd305354f6bf023750094d",
    "validation/axial_material/prepare_qualified_AB_source_factor_production.py": "619ed1e3115e0f9f25fd20cc259d384891f2fff52d913acebd5d9ca8f39d5743",
    "validation/axial_material/probe_refined_AAA_white_odd_response.py": "304a3111081e9ce5085eafb350716c5684e4bd4b19c2d9888604bbfc59e6d2bf",
    "validation/axial_material/production_inputs.py": "92bf4e8955fda48e9547cc29afb7aad7cc262ba91ffbd536cb94df02d735346e",
    "validation/axial_material/qualify_refined_AAA_layered_full.py": "70516d764e05cffa6e82e780a991ff64e56b9c29bc99f3f1b18bcb0ff63195c6",
    "validation/axial_material/qualify_refined_AAA_layered_input_pilot.py": "f0477135df43bbfaf02403f389c27b8ee2d47f79d85437a7b3c97eb829ea5061",
    "validation/axial_material/root64_epoch_recovery_20261011/streaming_full_ledger_serializer_min5_source_bundle_v1_20261013/runtime/production_runner.py": "b8418e994a3765540dd6e0f36970c80a166813d4d75c39943c7b7dbfb359176d",
    "validation/axial_material/small_axial_engineering_context_marker_fix/complete_B_engineering_context_readback.UNREADY.py": "607a2fda830598d26f9c8dca4002daa8a5fa8bd8ee7259784bed67cee6666549",
    "validation/axial_material/small_axial_engineering_context_marker_fix/small_B_engineering_decks.UNREADY.py": "2b787845deffce00c8ee1bdb8afb8ddb2a651ff08c954a2a458e64ab470485fe",
    "validation/axial_material/snapshot_control_preflight.py": "f60309e54947de8dc43e7080fd19ca6255652d840493db23b37ff7003c6a0819",
    "validation/axial_material/white_side_trace_kernel.py": "999b28a3f2b9ccc2adda075f421f85478b669efb22af4681881111883a69087b",
    "validation/iterative/native_layered_cached.py": "5f3dc64a87f37c053b17f780eeb857c86bcd8a34c2f6f0ad11094fa4934f611d",
    "validation/iterative/native_layered_reference.py": "abe05996b031f899c700b7aedfd75922e52f1cfef9966cea117342f19c9938ab",
    "validation/iterative/native_oblique_streaming.py": "dabb6dbd1373f8c12f27ccb02c4d60b22cc5ba6852ce8341664322faf7805f53"
}
GUARD_HISTORY = ROOT / 'validation/artifacts/axial-material-AAA-white-trace-refined-layered-full-20261005/preflight/live_guard'
GUARD_HISTORY_SHA = {
    'guard_controls.json': 'ae4d7e86423a187c29efd5bf87d54053081d7b7fcf18ac88cd9e49639cb07454',
    'tested_driver_source.py': 'c194e958d080585abb82a2affee4e6974c44d2d9e8527b599ed648dd49c52285',
    'positive.log': 'ec0afc5e197cabac3c13a56fc633dbb9c0cf59de42241ef0bc24b588aa29f822',
    'memorycap.watchdog.json': '0bf132372a4f7b54e7b0e1d22779676b022484a5183f1610eba29a277e5f0626',
    'positive.watchdog.json': 'f67da2d2b7e30f9be83bd0259c653126a438363ad34839195d5d8dd33b539f8e',
    'memorycap.log': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
}


class Refusal(RuntimeError):
    pass


def need(value, message):
    if not value:
        raise Refusal(message)


def same(left, right):
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False)


def identity(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns]


def clean(path):
    path = Path(path)
    need(path.is_absolute() and '..' not in path.parts, 'absolute clean path required')
    need(not any(p.is_symlink() for p in (path, *path.parents)), 'symlink refused')
    return path


def current(pin):
    need(isinstance(pin, dict) and set(pin) == {'path', 'sha256', 'size_bytes', 'identity'},
         'exact full pin required')
    need(type(pin['size_bytes']) is int and pin['size_bytes'] >= 0 and
         isinstance(pin['identity'], list) and len(pin['identity']) == 7 and
         all(type(n) is int for n in pin['identity']), 'invalid pin types')
    need(isinstance(pin['sha256'], str) and len(pin['sha256']) == 64 and
         all(c in '0123456789abcdef' for c in pin['sha256']), 'invalid SHA256')
    path = clean(pin['path'])
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid(),
         'owned ordinary file required')
    need(same(identity(info), pin['identity']) and info.st_size == pin['size_bytes'],
         'file current7 changed: ' + str(path))
    return path


def pinned_bytes(pin):
    path = current(pin)
    need(pin['size_bytes'] < 16 * 2**20, 'source/metadata exceeds 16 MiB')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        need(same(identity(os.fstat(stream.fileno())), pin['identity']), 'open current7 changed')
        raw = stream.read(pin['size_bytes'] + 1)
        need(same(identity(os.fstat(stream.fileno())), pin['identity']), 'EOF current7 changed')
    current(pin)
    need(len(raw) == pin['size_bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256'],
         'source/metadata SHA changed: ' + str(path))
    return raw


def object_pairs(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=object_pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(Refusal('nonfinite JSON')))


def pin_new(path):
    path = clean(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == os.getuid(),
         'owned ordinary new report required')
    provisional = dict(path=str(path), size_bytes=before.st_size, identity=identity(before),
                       sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    pinned_bytes(provisional)
    return provisional


def literal_assignment(tree, name):
    values = [node.value for node in tree.body if isinstance(node, ast.Assign)
              and any(isinstance(target, ast.Name) and target.id == name for target in node.targets)]
    need(len(values) == 1, 'unique source constant required: ' + name)
    try:
        return ast.literal_eval(values[0])
    except ValueError as error:
        raise Refusal('literal source constant required: ' + name) from error


def function(tree, name):
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
    need(len(nodes) == 1, 'unique source function required: ' + name)
    return nodes[0]


def call_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return call_name(node.value) + '.' + node.attr
    return ''


def static_boundaries(source_text):
    """Supplement fixed reviewed bytes with explicit non-execution assertions."""
    trees = {role: ast.parse(text) for role, text in source_text.items()}
    host = trees['host']
    need(same(literal_assignment(host, 'STAGES'), STAGES), 'Host engineering order changed')
    need(literal_assignment(host, 'MARKERS')['make_route_contract'] ==
         'ROUTE CONTRACT SEALED: global_rcon.xsm', 'full route success line required')
    main = function(host, 'main')
    subparsers = [node for node in ast.walk(main) if isinstance(node, ast.Call)
                 and call_name(node.func) == 'parser.add_subparsers']
    need(len(subparsers) == 1 and any(k.arg == 'required' and isinstance(k.value, ast.Constant)
         and k.value.value is True for k in subparsers[0].keywords), 'explicit command required; no default run')
    calls = [(fn.name, call) for fn in host.body if isinstance(fn, ast.FunctionDef)
             for call in ast.walk(fn) if isinstance(call, ast.Call)
             and call_name(call.func) == 'run_engineering']
    need(len(calls) == 1 and calls[0][0] == 'main', 'engineering callable is reachable outside explicit dispatch')
    smoke = function(host, 'run_smoke')
    smoke_calls = [node for node in ast.walk(smoke) if isinstance(node, ast.Call)]
    need(not any(call_name(node.func) in ('run_engineering', 'runner.execute', 'os.execve',
             'subprocess.run', 'subprocess.Popen') for node in smoke_calls), 'smoke bypasses short guard')
    fd_calls = [node for node in smoke_calls if call_name(node.func) == 'guarded_fd_stage']
    need(len(fd_calls) == 1 and len(fd_calls[0].args) == 5 and
         isinstance(fd_calls[0].args[4], ast.Constant) and fd_calls[0].args[4].value == 'readonly_probe'
         and any(k.arg == 'short' and isinstance(k.value, ast.Constant) and k.value.value is True
                 for k in fd_calls[0].keywords), 'only readonly FD probe belongs in smoke')
    short_calls = [node for node in smoke_calls if call_name(node.func) == 'guard.execute_short']
    need([ast.literal_eval(node.args[2]) for node in short_calls] == ['white_tracking', 'make_route_contract']
         and all(any(k.arg == 'cap' and isinstance(k.value, ast.Constant) and k.value.value == 20
                     for k in node.keywords) for node in short_calls), 'exact smoke tools/caps required')
    for role, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = call_name(node.func)
                need(name not in ('setattr', 'delattr', 'exec', 'eval') and
                     not name.startswith(('mock.', 'unittest.mock.')), 'runtime source replacement refused')
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Attribute):
                        name = call_name(target)
                        need(not name.startswith(('full.', 'production.', 'guard.', 'runner.bounded.')),
                             'original guard/class/implementation mutation refused')
                        if name.startswith('rb.'):
                            need(role == 'host' and name == 'rb.READ_CHECK', 'only declared readback budget hook allowed')
    need(not any(isinstance(node, ast.ClassDef) for node in trees['guard'].body),
         'guard adapter may not introduce replacement classes')
    for role in ('host', 'guard', 'fd', 'resources', 'admission'):
        for node in trees[role].body:
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                raise Refusal('top-level execution call in ' + role)
    return dict(explicit_required_subcommand=True, engineering_only_explicit_dispatch=True,
        smoke_allowlist=['readonly_probe', 'white_tracking', 'make_route_contract'],
        short_cap_seconds=20, original_guard_not_replaced=True,
        only_readback_READ_CHECK_budget_hook_assigned=True)


def expected_guard_dependencies(plan, controls):
    """Permit only the declared, byte-identical parser's observed import path."""
    control_script = ROOT / 'runtime/a1b2a3/run_guard_controls.py'
    expected = {pin['path']: pin for pin in controls['guard_binding']['local_import_dependencies']
                if Path(pin['path']) != control_script}
    historical_path = ROOT / 'validation/artifacts/axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/runtime/snapshot_control_preflight.py'
    current_path = ROOT / 'validation/axial_material/snapshot_control_preflight.py'
    need(str(historical_path) in expected, 'tested historical parser dependency absent')
    historical = expected[str(historical_path)]
    declared = plan['support_pins']['parser']
    need(declared['path'] == str(current_path), 'only the fixed declared parser path may differ')
    pinned_bytes(historical)
    pinned_bytes(declared)
    need(historical['sha256'] == REVIEWED_SOURCE_SHA[str(historical_path.relative_to(ROOT))] and
         historical['sha256'] == declared['sha256'] and historical['size_bytes'] == declared['size_bytes'],
         'historical and declared parser bytes differ')
    del expected[str(historical_path)]
    expected[declared['path']] = declared
    expected.update({pin['path']: pin for role, pin in plan['source_pins'].items()
                     if role in ('host', 'resources', 'admission')})
    expected.update({pin['path']: pin for role, pin in plan['support_pins'].items()
                     if role in ('preflight', 'legacy_preflight', 'comparison', 'comparison_fd')})
    proof = dict(tested_historical_parser_pin=historical, declared_current_parser_pin=declared,
        complete_bytes_identical=True, one_explicit_import_path_change=True,
        guard_classes_methods_and_other_dependencies_unchanged=True)
    return [expected[key] for key in sorted(expected)], proof


def validate(plan_pin):
    need(Path(plan_pin['path']) == PLAN_PATH, 'fixed local Host PLAN required')
    plan = decode(pinned_bytes(plan_pin))
    need(plan['schema'] == 'A1B2A3_REBUILT_HOST_PLAN_V1' and plan['bundle'] == str(BUNDLE), 'Host PLAN schema/path')
    binding_pin = plan['binding_manifest_pin']
    need(Path(binding_pin['path']) == BINDINGS_PATH and binding_pin['sha256'] == BINDING_SHA,
         'exact current binding manifest required')
    bindings = decode(pinned_bytes(binding_pin))
    need(bindings['schema'] == 'A1_B2_A3_REBUILT_BINDINGS_PREFLIGHT_ONLY_V1' and
         bindings['historical_reports_rewritten'] is False and
         all(value is False for value in bindings['execution'].values()), 'preflight qualifications changed')
    need(set(plan['source_pins']) == set(SOURCE_ROLES) and
         set(plan['support_pins']) == set(SUPPORT_ROLES), 'exact source/support roles required')
    for role, pin in plan['source_pins'].items():
        need(Path(pin['path']) == ROOT / ('validation/axial_material/a1b2a3_' + ('rebuilt' if role in ('host', 'fd', 'review') else 'local') + '_' + role + '.py'), 'Host source path replaced')
    support_paths = dict(preflight=ROOT / 'validation/axial_material/a1b2a3_rebuilt_preflight.py',
        legacy_preflight=ROOT / 'validation/axial_material/preflight_a1b2a3_local.py',
        comparison=ROOT / 'runtime/a1b2a3/compare_runtime.py',
        comparison_fd=ROOT / 'validation/axial_material/a1b2a3_local_fd.py',
        parser=ROOT / 'validation/axial_material/snapshot_control_preflight.py',
        readback=Path(bindings['successor_source']['complete_B_engineering_context_readback.UNREADY.py']['path']),
        deck_builder=Path(bindings['successor_source']['small_B_engineering_decks.UNREADY.py']['path']))
    for role, pin in plan['support_pins'].items():
        need(Path(pin['path']) == support_paths[role], 'support source path replaced')
    for role, name in [('readback', 'complete_B_engineering_context_readback.UNREADY.py'),
                       ('deck_builder', 'small_B_engineering_decks.UNREADY.py')]:
        need(same(plan['support_pins'][role], bindings['successor_source'][name]), 'original support-source binding changed')
    all_sources = [*plan['source_pins'].values(), *plan['support_pins'].values(), *plan['guard_dependency_pins']]
    verified = {}
    texts = {}
    for pin in all_sources:
        path = Path(pin['path'])
        need(path.is_relative_to(ROOT) and path.suffix == '.py', 'local Python source required')
        if pin['path'] in verified:
            need(same(pin, verified[pin['path']]), 'conflicting source role pins')
            continue
        text = pinned_bytes(pin).decode('utf-8')
        relative = str(path.relative_to(ROOT))
        if path != Path(__file__).resolve():
            need(relative in REVIEWED_SOURCE_SHA and pin['sha256'] == REVIEWED_SOURCE_SHA[relative],
                 'source has not passed independent fixed-byte review: ' + relative)
        ast.parse(text)
        verified[pin['path']] = pin
        texts[pin['path']] = text
    dependency_paths = [pin['path'] for pin in plan['guard_dependency_pins']]
    need(dependency_paths == sorted(set(dependency_paths)), 'guard dependencies must be unique and sorted')
    boundary = static_boundaries({role: texts[pin['path']] for role, pin in plan['source_pins'].items() if role != 'review'})
    need(same(plan['caps'], CAPS) and same(plan['production_config'], CONFIG), 'original limits/math changed')
    need(same(plan['engineering_stages'], STAGES) and same(plan['expected_engineering_exit_codes'], [None] * 6),
         'future stages promoted or reordered')
    need(type(plan['short_cap_seconds']) is int and plan['short_cap_seconds'] == 20 and
         type(plan['whole_smoke_seconds']) is int and plan['whole_smoke_seconds'] == 300,
         'short caps changed')
    need(plan['engineering_output'] == str(OUT) and
         plan['run_engineering_after_admission_automatically'] is False and same(plan['qualification'], FALSE),
         'execution scope/qualifications changed')
    need(not os.path.lexists(ROOT / 'validation/artifacts/a1b2a3-engineering-next-local') and not os.path.lexists(OUT), 'engineering output already exists; source-only admission is no longer fresh')
    current_inputs = {}
    need(set(plan['fd_stages']) == {'readonly_probe', 'train', 'rank', 'initial', 'axial'}, 'FD stage set changed')
    probe_pin = plan['fd_stages']['readonly_probe']['deck_pin']
    need(Path(probe_pin['path']) == BUNDLE / 'decks/readonly_probe.x2m', 'fixed readonly probe deck required')
    probe = pinned_bytes(probe_pin).decode('utf-8')
    host_tree = ast.parse(texts[plan['source_pins']['host']['path']])
    need(probe == literal_assignment(host_tree, 'PROBE_DECK'), 'probe differs from reviewed nontransport deck')
    for label, stage in plan['fd_stages'].items():
        is_probe = label == 'readonly_probe'
        context = BUNDLE / 'smoke/context' if is_probe else OUT / 'context'
        expected = dict(purpose='readonly_probe' if is_probe else 'engineering', cwd=str(context),
            deck_pin=probe_pin if is_probe else bindings['prepared_inputs'][label + '.x2m']['prepared'],
            runtime_pin=bindings['runtime']['executable_roles']['Dragon'],
            readonly_fd_inputs=bindings['inputs']['readonly_fd_inputs'], exact_environment=ENV,
            receipt_path=str(context / (label + '.FD_before_exec.json')), cpu_seconds=20 if is_probe else 600)
        need(same(stage, expected), 'FD stage differs from sealed inputs/environment: ' + label)
        for pin in [stage['deck_pin'], stage['runtime_pin'], *[row['pin'] for row in stage['readonly_fd_inputs']]]:
            current(pin)
            current_inputs[pin['path']] = pin
    # These remain historical receipts; they do not grant new-machine admission.
    need([pin['path'] for pin in plan['guard_evidence_pins']] ==
         [str(GUARD_HISTORY / name) for name in GUARD_HISTORY_SHA], 'original guard evidence inventory changed')
    for pin in plan['guard_evidence_pins']:
        need(pin['sha256'] == GUARD_HISTORY_SHA[Path(pin['path']).name], 'original guard evidence content changed')
        pinned_bytes(pin)
    controls_pin = plan['guard_controls_pin']
    need(Path(controls_pin['path']) == BUNDLE / 'smoke_guard_controls_verified/guard_controls_result.json',
         'fixed actual guard control report required')
    need(controls_pin['sha256'] == CONTROLS_SHA, 'independently observed guard controls changed')
    controls = decode(pinned_bytes(controls_pin))
    need(controls['status'] == 'PASS' and controls['original_guard_class_and_MRO_unchanged'] is True,
         'actual original-guard controls are not closed')
    need(same(controls['guard_binding']['historical_live_guard_evidence'], plan['guard_evidence_pins']),
         'controls used different historical guard evidence')
    expected_dependencies, parser_import_binding = expected_guard_dependencies(plan, controls)
    need(same(plan['guard_dependency_pins'], expected_dependencies),
         'Host guard dependency closure differs from the tested guard plus the Host modules')
    white_pin = plan['white_fixture_pin']
    need(Path(white_pin['path']) == BUNDLE / 'fixtures/white_input.xsm', 'fixed synthetic white fixture required')
    need(white_pin['sha256'] == WHITE_FIXTURE_SHA, 'reviewed synthetic white fixture changed')
    pinned_bytes(white_pin)
    for pin in [plan_pin, binding_pin, *verified.values(), *current_inputs.values(),
                *plan['guard_evidence_pins'], controls_pin, white_pin,
                parser_import_binding['tested_historical_parser_pin'],
                parser_import_binding['declared_current_parser_pin']]:
        current(pin)
    need(bindings['runtime_rebinding']['historical_runtime_replaced'] is False and
         bindings['runtime_rebinding']['complete_physics_equivalence'] is False,
         'rebuilt interface evidence cannot promote physical equivalence')
    return dict(schema='A1B2A3_REBUILT_HOST_SOURCE_REVIEW_V1',
        status='PASS_SOURCE_REVIEW_LOCAL_ENGINEERING_HOST', plan_pin=plan_pin,
        source_pins=plan['source_pins'], support_pins=plan['support_pins'],
        guard_dependency_pins=plan['guard_dependency_pins'], binding_manifest_pin=binding_pin,
        reviewed_source_count=len(verified), static_boundaries=boundary,
        parser_import_binding=parser_import_binding,
        exact_math_and_original_caps_preserved=True, future_engineering_output_absent=True,
        input_scope='Source and metadata fully hashed; scientific/runtime input roles match the sealed manifest and current7. The Host independently reruns complete preflight before admission.',
        historical_FAILED_not_promoted=True, failure=None, source_only=True,
        engineering_run_started=False, native_process_started=False,
        production_execution_authorized=False, **FALSE)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--plan-pin', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        output = clean(args.output)
        need(output.parent == BUNDLE and not os.path.lexists(output), 'fresh review JSON in new Host bundle required')
        report = validate(decode(args.plan_pin))
        with os.fdopen(os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'w') as stream:
            json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps(dict(review_pin=pin_new(output)), allow_nan=False))
    except (Refusal, OSError, ValueError, KeyError, TypeError, SyntaxError) as error:
        print(json.dumps(dict(status='REFUSED', error=str(error))), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
