#!/usr/bin/env python3
"""Stage a verified source build as a fresh Host candidate; never execute it."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

import build

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'validation/axial_material'))
import preflight_a1b2a3_local as pf

RUNTIME_NAMES = {'Dragon', 'white_tracking', 'make_route_contract', 'white_fixture',
                 'lib/libgfortran.5.dylib', 'lib/libquadmath.0.dylib', 'lib/libgcc_s.1.1.dylib'}
OLD_BINDINGS = ROOT / 'validation/artifacts/a1b2a3-local-preflight-20261020/local_bindings.json'
OLD_BINDING_SHA = '892900410f7d2661e2aecbcc5d123945ceb5ca3729bc66ffe8e95b9516d47c0c'


def copy_verified(source, destination, expected):
    original = pf.stable_pin(source)
    pf.need(all(original[k] == expected[k] for k in ('sha256', 'size_bytes')), 'build file changed')
    pf.no_symlinks(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Path(source).open('rb') as src, destination.open('xb') as dst:
        for block in iter(lambda: src.read(2**20), b''):
            dst.write(block)
        dst.flush()
        os.fsync(dst.fileno())
    destination.chmod(Path(source).stat().st_mode & 0o777)
    current = pf.stable_pin(destination)
    pf.need(all(current[k] == original[k] for k in ('sha256', 'size_bytes')), 'candidate copy differs')
    pf.stable_pin(source, expected=original)
    return current


def stage(source, destination):
    source, destination = Path(source), Path(destination)
    pf.no_symlinks(source)
    pf.no_symlinks(destination)
    pf.need(source.is_dir() and destination.parent.is_dir() and not destination.exists(),
            'existing build and absent candidate destination required')
    pf.need(destination not in source.parents and source not in destination.parents,
            'build and candidate must be separate trees')
    build.check_sources()
    report_pin = pf.stable_pin(source / 'build_report.json')
    report = pf.read_json(report_pin)
    pf.need(report['schema'] == 'SPOT_A1B2A3_SOURCE_BUILD_RESULT_V1' and
            report['status'] == 'PASS_SOURCE_BUILD_NO_TRANSPORT' and report['output'] == str(source) and
            report['transport_executed'] is False and report['host_binding_changed'] is False and
            set(report['runtime_files']) == RUNTIME_NAMES, 'successful exact source build required')
    builder = pf.stable_pin(ROOT / 'runtime/a1b2a3/build.py')
    manifest = pf.stable_pin(ROOT / 'runtime/a1b2a3/source_manifest.json')
    for value, previous in ((builder, report['builder']), (manifest, report['source_manifest'])):
        pf.need(all(value[k] == previous[k] for k in ('sha256', 'size_bytes')), 'build source differs')
    old = pf.stable_pin(OLD_BINDINGS)
    pf.need(old['sha256'] == OLD_BINDING_SHA, 'predecessor bindings changed')
    # Validate every source before creating any destination.
    for name, expected in report['runtime_files'].items():
        actual = pf.stable_pin(source / 'runtime' / name)
        pf.need(all(actual[k] == expected[k] for k in ('sha256', 'size_bytes')), 'runtime content changed')
    destination.mkdir()
    files = {name: copy_verified(source / 'runtime' / name, destination / name, expected)
             for name, expected in sorted(report['runtime_files'].items())}
    copied_report = copy_verified(source / 'build_report.json', destination / 'build_report.json', report_pin)
    candidate = dict(schema='A1B2A3_REBUILT_RUNTIME_CANDIDATE_V1', status='PASS_SOURCE_BUILD_CANDIDATE',
        runtime_files=files, build_report_pin=copied_report, builder_pin=builder,
        source_manifest_pin=manifest, old_binding_manifest_pin=old,
        staging_source_pin=pf.stable_pin(Path(__file__).resolve()),
        historical_runtime_replaced=False, transport_executed=False, physics_equivalence_claimed=False,
        host_admitted=False)
    pf.write_new_json(destination / 'candidate_manifest.json', candidate)
    sealed = dict(files, **{'build_report.json': copied_report,
                           'candidate_manifest.json': pf.stable_pin(destination / 'candidate_manifest.json')})
    with (destination / 'runtime.sha256').open('x') as stream:
        stream.write(''.join(f"{row['sha256']}  {name}\n" for name, row in sorted(sealed.items())))
        stream.flush()
        os.fsync(stream.fileno())
    for row in [*sealed.values(), builder, manifest, old, report_pin]:
        pf.stable_pin(row['path'], expected=row)
    return pf.stable_pin(destination / 'candidate_manifest.json')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--build-output', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = stage(args.build_output, args.destination)
    except (OSError, ValueError, KeyError, pf.Refusal, build.Refusal) as error:
        print(json.dumps(dict(status='REFUSED', error=str(error))), file=sys.stderr)
        return 1
    print(json.dumps(dict(status='PASS_SOURCE_BUILD_CANDIDATE', candidate_pin=result)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
