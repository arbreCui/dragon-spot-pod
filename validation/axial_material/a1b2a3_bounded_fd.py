#!/usr/bin/env python3
"""Fixed bounded engineering launcher; hash read-only inputs then same-PID exec.

The predecessor launcher is immutable. Only its pure pin/FD helpers are reused;
this launcher has its own plan, output directory and tighter CPU limits.
"""
from __future__ import annotations
import argparse
import errno
import fcntl
import json
import os
from pathlib import Path
import pwd
import resource
import stat
import sys

import a1b2a3_rebuilt_fd as pins

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / 'validation/artifacts/a1b2a3-bounded-plan-20261021'
PLAN_PATH = BUNDLE / 'PLAN.json'
OUT = ROOT / 'validation/artifacts/a1b2a3-bounded-engineering-20261021'
CONTEXT = OUT / 'context'
PREDECESSOR = ROOT / 'validation/artifacts/a1b2a3-rebuilt-host-admission-20261021'
BINDINGS = ROOT / 'validation/artifacts/a1b2a3-rebuilt-preflight-20261021/local_bindings.json'
BINDING_SHA = 'c0075e482b0f9d12bda566b797167aecbd0fe60c1ac284710b6ea86d5e608e58'
PREDECESSOR_PLAN_SHA = '7de44804a61e430348a6d848a12cffbeabd1b56bf0988924cb663ec4e20a73d3'
PREDECESSOR_ADMISSION_SHA = 'd85f2c0d47da5492262796cb0ecb1e5e9cda3fa254435ea524ac28fea4a73205'
STAGE_CAPS = dict(train=60, rank=20, white_tracking=20, make_route_contract=20, initial=60, axial=20)
CPU_CAPS = {key: STAGE_CAPS[key] for key in ('train', 'rank', 'initial', 'axial')}
SCHEMA = 'A1B2A3_BOUNDED_FD_STAGE_V1'
ENVIRONMENT, FD_ROLES, STAGE_KEYS = pins.ENVIRONMENT, pins.FD_ROLES, pins.STAGE_KEYS
FDRefusal, need, same = pins.FDRefusal, pins.need, pins.same
clean_path, check_current, open_verified = pins.clean_path, pins.check_current, pins.open_verified
verify, read_metadata, identity, json_object = pins.verify, pins.read_metadata, pins.identity, pins.json_object


def validate_stage(manifest_pin):
    manifest = read_metadata(manifest_pin)
    need(set(manifest) == {'schema', 'stage_label', 'bounded_plan_pin',
                          'predecessor_admission_pin', 'stage'} and manifest['schema'] == SCHEMA,
         'EXACT_BOUNDED_MANIFEST_REQUIRED')
    label = manifest['stage_label']
    need(label in CPU_CAPS, 'BOUNDED_STAGE_ALLOWLIST')
    need(Path(manifest_pin['path']) == CONTEXT / (label + '.FD_manifest.json'), 'FIXED_MANIFEST_PATH')
    plan_pin = manifest['bounded_plan_pin']
    need(Path(plan_pin['path']) == PLAN_PATH, 'FIXED_BOUNDED_PLAN_REQUIRED')
    plan = read_metadata(plan_pin)
    need(plan['schema'] == 'A1B2A3_BOUNDED_ENGINEERING_PLAN_V1' and
         same(plan['stage_caps'], STAGE_CAPS) and type(plan['whole_seconds']) is int and
         plan['whole_seconds'] == 300, 'EXACT_BOUNDED_POLICY')
    need(set(plan['source_pins']) == {'driver', 'fd', 'readback'} and
         plan['source_pins']['fd']['path'] == str(Path(__file__).resolve()) and
         plan['source_pins']['driver']['path'] == str(ROOT / 'validation/axial_material/a1b2a3_bounded_engineering.py') and
         plan['source_pins']['readback']['path'] == str(ROOT / 'validation/axial_material/a1b2a3_bounded_readback.py'),
         'EXACT_BOUNDED_SOURCE_ROLES')
    for value in [*plan['source_pins'].values(), *plan['support_pins'].values()]:
        verify(value)
    original_plan_pin, admission_pin = plan['predecessor_plan_pin'], plan['predecessor_admission_pin']
    need(original_plan_pin['path'] == str(PREDECESSOR / 'PLAN.json') and
         original_plan_pin['sha256'] == PREDECESSOR_PLAN_SHA and
         admission_pin['path'] == str(PREDECESSOR / 'HOST_ADMISSION.json') and
         admission_pin['sha256'] == PREDECESSOR_ADMISSION_SHA and
         same(manifest['predecessor_admission_pin'], admission_pin), 'SEALED_PREDECESSOR_REQUIRED')
    original_plan, admitted = read_metadata(original_plan_pin), read_metadata(admission_pin)
    recheck_pin, tools_pin = plan['predecessor_recheck_pin'], plan['predecessor_recheck_tools_pin']
    need(recheck_pin['path'] == str(BUNDLE / 'PREDECESSOR_ADMISSION.json') and
         tools_pin['path'] == str(BUNDLE / 'PREDECESSOR_ADMISSION_TOOLS.json'), 'FIXED_PREDECESSOR_RECHECK')
    recheck, tools = read_metadata(recheck_pin), read_metadata(tools_pin)
    for report in (admitted, recheck):
        need(report['schema'] == 'A1B2A3_REBUILT_ENGINEERING_HOST_ADMISSION_V1' and
             report['status'] == 'PASS_LOCAL_ENGINEERING_HOST_ADMISSION' and
             report['host_admission_complete'] is True and report['short_tests_completed'] is True and
             report['engineering_run_started'] is False and report['physics_qualified'] is False and
             same(report['plan_pin'], original_plan_pin) and
             same(report['source_pins'], original_plan['source_pins']), 'PREDECESSOR_ADMISSION_SCOPE')
    actual = tools['actual_terminal_return']
    need(tools['observed_closed'] is True and type(tools['original_integer_exit_code']) is int and
         tools['original_integer_exit_code'] == 0 and type(actual['exit_code']) is int and
         actual['exit_code'] == 0 and actual.get('session_id') is None and
         same(json.loads(actual['output'].strip().splitlines()[-1])['result_pin'], recheck_pin),
         'GENUINELY_CLOSED_PREDECESSOR_RECHECK')
    for value in original_plan['source_pins'].values():
        verify(value)
    binding_pin = plan['binding_manifest_pin']
    need(binding_pin['path'] == str(BINDINGS) and binding_pin['sha256'] == BINDING_SHA and
         same(binding_pin, original_plan['binding_manifest_pin']), 'SEALED_BINDING_REQUIRED')
    bindings = read_metadata(binding_pin)
    need(bindings['schema'] == 'A1_B2_A3_REBUILT_BINDINGS_PREFLIGHT_ONLY_V1', 'REBINDING_SCHEMA')
    python_pin = bindings['environment']['python']
    need(Path(sys.executable).resolve() == Path(python_pin['path']) and sys.flags.optimize == 0 and
         sys.dont_write_bytecode and sys.getprofile() is None, 'BOUND_UNOPTIMIZED_PYTHON')
    verify(python_pin, allow_tool_hardlink=True)
    stage = manifest['stage']
    need(set(plan['fd_stages']) == set(CPU_CAPS) and set(stage) == STAGE_KEYS and
         same(stage, plan['fd_stages'][label]), 'STAGE_NOT_IN_BOUNDED_PLAN')
    need(stage['purpose'] == 'bounded_engineering' and type(stage['cpu_seconds']) is int and
         stage['cpu_seconds'] == CPU_CAPS[label], 'EXACT_BOUNDED_CPU_CAP')
    cwd = clean_path(stage['cwd'])
    need(cwd == CONTEXT, 'FIXED_BOUNDED_CWD')
    info = cwd.lstat()
    need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid(), 'OWNED_STAGE_DIRECTORY')
    receipt = clean_path(stage['receipt_path'])
    need(receipt == CONTEXT / (label + '.FD_before_exec.json') and not receipt.exists(), 'FRESH_STAGE_RECEIPT')
    need(same(stage['runtime_pin'], bindings['runtime']['executable_roles']['Dragon']) and
         same(stage['readonly_fd_inputs'], bindings['inputs']['readonly_fd_inputs']) and
         same(stage['deck_pin'], bindings['prepared_inputs'][label + '.x2m']['prepared']),
         'ORIGINAL_INPUT_RUNTIME_AND_DECK_REQUIRED')
    need([(row['fd'], row['role']) for row in stage['readonly_fd_inputs']] == list(FD_ROLES) and
         all(set(row) == {'fd', 'role', 'pin'} and type(row['fd']) is int
             for row in stage['readonly_fd_inputs']), 'EXACT_READONLY_FD_ROLES')
    need(same(stage['exact_environment'], ENVIRONMENT) and
         all(os.environ.get(key) == value for key, value in ENVIRONMENT.items()), 'EXACT_SINGLE_THREAD_ENVIRONMENT')
    need(not any(key.startswith(('DYLD_', 'LD_')) and value for key, value in os.environ.items()) and
         not any(os.environ.get(key) for key in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP', 'PYTHONOPTIMIZE')),
         'LOADER_OR_PYTHON_OVERRIDE_REFUSED')
    for value in bindings['runtime']['files'].values():
        verify(value)
    verify(bindings['runtime']['seal'])
    return manifest, plan, bindings


def launch(manifest_pin):
    need(os.getpid() == os.getpgrp(), 'ISOLATED_CHILD_PROCESS_GROUP_REQUIRED')
    manifest, plan, bindings = validate_stage(manifest_pin)
    stage = manifest['stage']
    descriptors, targets, proof = [], [], []
    try:
        for target, _ in FD_ROLES:
            try:
                os.fstat(target)
            except OSError as error:
                need(error.errno == errno.EBADF, 'FD_SLOT_INSPECTION_ERROR')
            else:
                raise FDRefusal('FD_SLOT_ALREADY_OCCUPIED')
        seen = set()
        for row in stage['readonly_fd_inputs']:
            fd = open_verified(row['pin'])
            if fd in (101, 102, 103):
                moved = fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 104)
                os.close(fd)
                fd = moved
            descriptors.append(fd)
            inode = tuple(row['pin']['identity'][:2])
            need(inode not in seen, 'DUPLICATE_DEVICE_INODE')
            seen.add(inode)
            os.dup2(fd, row['fd'], inheritable=True)
            targets.append(row['fd'])
            check_current(row['pin'], row['fd'])
            need(os.get_inheritable(row['fd']), 'FIXED_FD_NOT_INHERITABLE')
            proof.append(dict(fd=row['fd'], role=row['role'], pin=row['pin'], readonly=True,
                              complete_SHA_verified=True, inheritable=True,
                              observed_identity=identity(os.fstat(row['fd']))))
        deck = open_verified(stage['deck_pin']); descriptors.append(deck)
        runtime = open_verified(stage['runtime_pin']); descriptors.append(runtime)
        need(bool(os.fstat(runtime).st_mode & 0o111), 'RUNTIME_NOT_EXECUTABLE')
        cwd = clean_path(stage['cwd']); directory = cwd.stat(); os.chdir(cwd)
        need((os.stat('.').st_dev, os.stat('.').st_ino) == (directory.st_dev, directory.st_ino), 'CWD_CHANGED')
        hard = resource.getrlimit(resource.RLIMIT_CPU)[1]
        cpu = stage['cpu_seconds'] if hard == resource.RLIM_INFINITY else min(stage['cpu_seconds'], hard)
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        environment = dict(ENVIRONMENT, PATH='/usr/bin:/bin', HOME=pwd.getpwuid(os.getuid()).pw_dir,
                           LANG='C', LC_ALL='C')
        os.dup2(deck, 0, inheritable=True); check_current(stage['deck_pin'], 0)
        receipt = dict(schema='A1B2A3_BOUNDED_FD_BEFORE_EXEC_V1', stage_label=manifest['stage_label'],
            purpose=stage['purpose'], manifest_pin=manifest_pin, bounded_plan_pin=manifest['bounded_plan_pin'],
            predecessor_admission_pin=manifest['predecessor_admission_pin'], PID=os.getpid(),
            process_group=os.getpgrp(), cwd=str(cwd), runtime_pin=stage['runtime_pin'],
            stdin_deck_pin=stage['deck_pin'], stdin_readonly_fd=0,
            stdin_observed_identity=identity(os.fstat(0)), fixed_fd_proofs=proof,
            exact_native_exec_argv=[stage['runtime_pin']['path']], native_environment=environment,
            cpu_soft_hard_seconds=[cpu, cpu], new_child_spawned=False, native_exec_observed=False,
            receipt_scope='before same-PID exec only; parent watchdog observes actual exit')
        destination = clean_path(stage['receipt_path'])
        with os.fdopen(os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'w') as stream:
            json.dump(receipt, stream, sort_keys=True, allow_nan=False); stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
        for row in stage['readonly_fd_inputs']:
            check_current(row['pin'], row['fd'])
        for value in [manifest_pin, manifest['bounded_plan_pin'], manifest['predecessor_admission_pin'],
                      plan['predecessor_recheck_pin'], plan['predecessor_recheck_tools_pin'], plan['binding_manifest_pin'],
                      *plan['source_pins'].values(), *plan['support_pins'].values(),
                      *bindings['runtime']['files'].values(), bindings['runtime']['seal']]:
            check_current(value)
        check_current(bindings['environment']['python'], allow_tool_hardlink=True)
        check_current(stage['deck_pin'], deck); check_current(stage['deck_pin'], 0)
        check_current(stage['runtime_pin'], runtime)
        for fd in descriptors: os.close(fd)
        descriptors.clear()
        os.execve(stage['runtime_pin']['path'], [stage['runtime_pin']['path']], environment)
        raise FDRefusal('EXEC_RETURNED_UNEXPECTEDLY')
    finally:
        for fd in descriptors + targets: os.close(fd)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--manifest-pin', required=True)
    args = parser.parse_args(argv)
    try:
        launch(json.loads(args.manifest_pin, object_pairs_hook=json_object))
    except (FDRefusal, OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps(dict(status='FD_REFUSED', reason=str(error))), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
