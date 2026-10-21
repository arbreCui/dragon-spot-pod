#!/usr/bin/env python3
"""Positive-only, sealed A1/B2/A3 read-only FD launcher; no command/test modes."""
from __future__ import annotations

import argparse
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pwd
import resource
import stat
import sys


ROOT = Path(__file__).resolve().parents[2]
HOST_BUNDLE = ROOT / 'validation/artifacts/a1b2a3-rebuilt-host-admission-20261021'
PLAN_PATH = HOST_BUNDLE / 'PLAN.json'
BINDINGS_PATH = ROOT / 'validation/artifacts/a1b2a3-rebuilt-preflight-20261021/local_bindings.json'
ENGINEERING_CONTEXT = ROOT / 'validation/artifacts/a1b2a3-engineering-rebuilt-next-local/context'
PROBE_CONTEXT = HOST_BUNDLE / 'smoke/context'
SCHEMA = 'A1B2A3_REBUILT_FD_STAGE_V1'
STAGE_KEYS = {'purpose', 'cwd', 'deck_pin', 'runtime_pin', 'readonly_fd_inputs',
              'exact_environment', 'receipt_path', 'cpu_seconds'}
SOURCE_ROLES = {'host', 'guard', 'fd', 'resources', 'admission', 'review'}
FD_ROLES = ((101, 'current_complete_PACK'), (102, 'original_plane1_RCON'),
            (103, 'original_plane2_RCON'))
ENVIRONMENT = {name: '1' for name in (
    'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
    'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS',
    'PYTHONNOUSERSITE', 'PYTHONDONTWRITEBYTECODE')}


class FDRefusal(RuntimeError):
    pass


def need(value, message):
    if value is not True:
        raise FDRefusal(message)


def same(left, right):
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False)


def identity(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns]


def clean_path(value):
    path = Path(value)
    need(path.is_absolute() and '..' not in path.parts, 'ABSOLUTE_CLEAN_PATH_REQUIRED')
    need(not any(item.is_symlink() for item in (path, *path.parents)), 'SYMLINK_REFUSED')
    return path


def check_current(pin, fd=None, *, allow_tool_hardlink=False):
    need(isinstance(pin, dict) and set(pin) == {'path', 'sha256', 'size_bytes', 'identity'},
         'EXACT_FULL_PIN_REQUIRED')
    need(type(pin['size_bytes']) is int and pin['size_bytes'] >= 0 and
         isinstance(pin['identity'], list) and len(pin['identity']) == 7 and
         all(type(value) is int for value in pin['identity']), 'INVALID_PIN_TYPES')
    need(isinstance(pin['sha256'], str) and len(pin['sha256']) == 64 and
         all(char in '0123456789abcdef' for char in pin['sha256']), 'INVALID_SHA256')
    path = clean_path(pin['path'])
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid(), 'OWNED_REGULAR_FILE_REQUIRED')
    need(info.st_nlink == 1 or (allow_tool_hardlink and info.st_nlink == 2), 'HARDLINK_REFUSED')
    need(identity(info) == pin['identity'] and info.st_size == pin['size_bytes'], 'CURRENT7_MISMATCH')
    if fd is not None:
        need(identity(os.fstat(fd)) == pin['identity'], 'OPEN_FD_CURRENT7_MISMATCH')
        need(fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY,
             'OPEN_FD_NOT_READONLY')
    return path


def open_verified(pin, *, allow_tool_hardlink=False):
    """Keep the same fully hashed read-only descriptor for subsequent dup/exec."""
    path = check_current(pin, allow_tool_hardlink=allow_tool_hardlink)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        check_current(pin, fd, allow_tool_hardlink=allow_tool_hardlink)
        digest, count = hashlib.sha256(), 0
        while block := os.read(fd, 2**20):
            digest.update(block)
            count += len(block)
        need(count == pin['size_bytes'] and digest.hexdigest() == pin['sha256'], 'COMPLETE_SHA_MISMATCH')
        check_current(pin, fd, allow_tool_hardlink=allow_tool_hardlink)
        os.lseek(fd, 0, os.SEEK_SET)
        return fd
    except BaseException:
        os.close(fd)
        raise


def verify(pin, *, allow_tool_hardlink=False):
    fd = open_verified(pin, allow_tool_hardlink=allow_tool_hardlink)
    os.close(fd)


def json_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'DUPLICATE_JSON_KEY')
        result[key] = value
    return result


def read_metadata(pin):
    need(isinstance(pin, dict) and type(pin.get('size_bytes')) is int and
         0 <= pin['size_bytes'] < 16 * 2**20,
         'METADATA_SIZE_LIMIT')
    fd = open_verified(pin)
    try:
        chunks, remaining = [], pin['size_bytes']
        while remaining:
            block = os.read(fd, min(2**20, remaining))
            need(bool(block), 'SHORT_METADATA_READ')
            chunks.append(block)
            remaining -= len(block)
        raw = b''.join(chunks)
        check_current(pin, fd)
        need(hashlib.sha256(raw).hexdigest() == pin['sha256'], 'METADATA_SHA_CHANGED')
        return json.loads(raw, object_pairs_hook=json_object,
                          parse_constant=lambda value: (_ for _ in ()).throw(FDRefusal('NONFINITE_JSON')))
    finally:
        os.close(fd)


def validate_stage(manifest_pin):
    manifest = read_metadata(manifest_pin)
    need(set(manifest) == {'schema', 'stage_label', 'host_plan_pin', 'host_admission_pin', 'stage'} and
         manifest['schema'] == SCHEMA, 'EXACT_STAGE_MANIFEST_REQUIRED')
    plan_pin = manifest['host_plan_pin']
    need(Path(plan_pin['path']) == PLAN_PATH, 'FIXED_HOST_PLAN_REQUIRED')
    plan = read_metadata(plan_pin)
    need(plan['schema'] == 'A1B2A3_REBUILT_HOST_PLAN_V1', 'HOST_PLAN_SCHEMA')
    need(set(plan['source_pins']) == SOURCE_ROLES, 'EXACT_HOST_SOURCE_ROLES')
    need(Path(plan['source_pins']['fd']['path']) == Path(__file__).resolve(), 'OWN_LAUNCHER_SOURCE_REQUIRED')
    for pin in plan['source_pins'].values():
        verify(pin)
    admission_pin = manifest['host_admission_pin']
    need(Path(admission_pin['path']).parent == HOST_BUNDLE, 'HOST_ADMISSION_LOCATION')
    admission = read_metadata(admission_pin)
    admission_status = ('PASS_LOCAL_HOST_SOURCE_ADMISSION_SHORT_ONLY'
                        if manifest['stage_label'] == 'readonly_probe'
                        else 'PASS_LOCAL_ENGINEERING_HOST_ADMISSION')
    expected_admission_schema = ('A1B2A3_REBUILT_HOST_SOURCE_ADMISSION_V1'
        if manifest['stage_label'] == 'readonly_probe' else 'A1B2A3_REBUILT_ENGINEERING_HOST_ADMISSION_V1')
    need(admission.get('schema') == expected_admission_schema and admission['status'] == admission_status and
         same(admission['plan_pin'], plan_pin) and same(admission['source_pins'], plan['source_pins']) and
         admission['engineering_run_started'] is False, 'HOST_ADMISSION_NOT_BOUND')
    binding_pin = plan['binding_manifest_pin']
    need(Path(binding_pin['path']) == BINDINGS_PATH, 'FIXED_BINDING_MANIFEST_REQUIRED')
    bindings = read_metadata(binding_pin)
    need(bindings['schema'] == 'A1_B2_A3_REBUILT_BINDINGS_PREFLIGHT_ONLY_V1', 'LOCAL_BINDING_SCHEMA')
    python_pin = bindings['environment']['python']
    need(Path(sys.executable).resolve() == Path(python_pin['path']) and
         sys.flags.optimize == 0 and sys.dont_write_bytecode and sys.getprofile() is None,
         'BOUND_UNOPTIMIZED_PYTHON_REQUIRED')
    verify(python_pin, allow_tool_hardlink=True)
    label, stage = manifest['stage_label'], manifest['stage']
    need(label in ('readonly_probe', 'train', 'rank', 'initial', 'axial') and
         set(stage) == STAGE_KEYS and same(stage, plan['fd_stages'][label]), 'STAGE_NOT_IN_HOST_PLAN')
    probe = label == 'readonly_probe'
    need(stage['purpose'] == ('readonly_probe' if probe else 'engineering') and
         type(stage['cpu_seconds']) is int and stage['cpu_seconds'] == (20 if probe else 600),
         'EXACT_STAGE_PURPOSE_AND_CPU_CAP')
    cwd = clean_path(stage['cwd'])
    need(cwd == (PROBE_CONTEXT if probe else ENGINEERING_CONTEXT), 'FIXED_STAGE_CWD_REQUIRED')
    info = cwd.lstat()
    need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid(), 'OWNED_STAGE_DIRECTORY_REQUIRED')
    receipt = clean_path(stage['receipt_path'])
    need(receipt == cwd / (label + '.FD_before_exec.json') and not receipt.exists(), 'FRESH_EXACT_RECEIPT_REQUIRED')
    need(same(stage['runtime_pin'], bindings['runtime']['executable_roles']['Dragon']) and
         same(stage['readonly_fd_inputs'], bindings['inputs']['readonly_fd_inputs']), 'BOUND_RUNTIME_AND_INPUTS_REQUIRED')
    need([(row['fd'], row['role']) for row in stage['readonly_fd_inputs']] == list(FD_ROLES) and
         all(set(row) == {'fd', 'role', 'pin'} and type(row['fd']) is int
             for row in stage['readonly_fd_inputs']), 'EXACT_FD_ROLES_REQUIRED')
    if probe:
        need(Path(stage['deck_pin']['path']) == HOST_BUNDLE / 'decks/readonly_probe.x2m', 'FIXED_PROBE_DECK_REQUIRED')
    else:
        need(same(stage['deck_pin'], bindings['prepared_inputs'][label + '.x2m']['prepared']), 'ORIGINAL_ENGINEERING_DECK_REQUIRED')
    need(same(stage['exact_environment'], ENVIRONMENT) and
         all(os.environ.get(key) == value for key, value in ENVIRONMENT.items()), 'EXACT_SINGLE_THREAD_ENVIRONMENT')
    need(not any(key.startswith('DYLD_') and value for key, value in os.environ.items()) and
         not any(os.environ.get(key) for key in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP', 'PYTHONOPTIMIZE')),
         'LOADER_OR_PYTHON_OVERRIDE_REFUSED')
    for pin in bindings['runtime']['files'].values():
        verify(pin)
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
                # An inherited dense FD table must not make a newly opened
                # source descriptor collide with one of the published slots.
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
            proof.append(dict(fd=row['fd'], role=row['role'], pin=row['pin'],
                              readonly=True, complete_SHA_verified=True,
                              inheritable=os.get_inheritable(row['fd']),
                              observed_identity=identity(os.fstat(row['fd']))))
        deck = open_verified(stage['deck_pin'])
        descriptors.append(deck)
        runtime = open_verified(stage['runtime_pin'])
        descriptors.append(runtime)
        need(bool(os.fstat(runtime).st_mode & 0o111), 'RUNTIME_NOT_EXECUTABLE')
        cwd = clean_path(stage['cwd'])
        directory = cwd.stat()
        os.chdir(cwd)
        need((os.stat('.').st_dev, os.stat('.').st_ino) == (directory.st_dev, directory.st_ino), 'CWD_CHANGED')
        hard = resource.getrlimit(resource.RLIMIT_CPU)[1]
        cpu = stage['cpu_seconds'] if hard == resource.RLIM_INFINITY else min(stage['cpu_seconds'], hard)
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        environment = dict(ENVIRONMENT, PATH='/usr/bin:/bin',
                           HOME=pwd.getpwuid(os.getuid()).pw_dir, LANG='C', LC_ALL='C')
        os.dup2(deck, 0, inheritable=True)
        check_current(stage['deck_pin'], 0)
        receipt = dict(schema='A1B2A3_REBUILT_FD_BEFORE_EXEC_V1', stage_label=manifest['stage_label'],
                       purpose=stage['purpose'], manifest_pin=manifest_pin,
                       host_plan_pin=manifest['host_plan_pin'], host_admission_pin=manifest['host_admission_pin'],
                       PID=os.getpid(), process_group=os.getpgrp(), cwd=str(cwd),
                       runtime_pin=stage['runtime_pin'], stdin_deck_pin=stage['deck_pin'],
                       stdin_readonly_fd=0, stdin_observed_identity=identity(os.fstat(0)),
                       fixed_fd_proofs=proof, exact_native_exec_argv=[stage['runtime_pin']['path']],
                       native_environment=environment, cpu_soft_hard_seconds=[cpu, cpu],
                       new_child_spawned=False, native_exec_observed=False,
                       receipt_scope='before same-PID exec only; parent watchdog observes actual exit')
        destination = clean_path(stage['receipt_path'])
        with os.fdopen(os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'w') as output:
            json.dump(receipt, output, sort_keys=True, allow_nan=False)
            output.write('\n')
            output.flush()
            os.fsync(output.fileno())
        for row in stage['readonly_fd_inputs']:
            check_current(row['pin'], row['fd'])
        check_current(stage['deck_pin'], deck)
        check_current(stage['runtime_pin'], runtime)
        check_current(manifest_pin)
        check_current(manifest['host_plan_pin'])
        check_current(manifest['host_admission_pin'])
        check_current(plan['binding_manifest_pin'])
        for pin in plan['source_pins'].values():
            check_current(pin)
        for pin in bindings['runtime']['files'].values():
            check_current(pin)
        check_current(bindings['runtime']['seal'])
        check_current(bindings['environment']['python'], allow_tool_hardlink=True)
        check_current(stage['deck_pin'], 0)
        for fd in descriptors:
            os.close(fd)
        descriptors.clear()
        os.execve(stage['runtime_pin']['path'], [stage['runtime_pin']['path']], environment)
        raise FDRefusal('EXEC_RETURNED_UNEXPECTEDLY')
    finally:
        for fd in descriptors + targets:
            os.close(fd)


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
