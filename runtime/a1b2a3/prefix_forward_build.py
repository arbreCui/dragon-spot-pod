#!/usr/bin/env python3
"""Pure source derivation for a disabled-by-default first-prefix sweep.

This module deliberately has no export, compile, initialization or execution
entry point.  A source plan is not an admitted runtime or an execution PLAN.
Frozen V1 sources are retained verbatim and recovered by an exact inverse.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LEGACY = HERE / 'equation_build.py'
FLU = 'src/FLU2DR64.f'
SPOT = 'runtime/a1b2a3/overlay/SPOT1P64.f90'
MODES = ('disabled', 'first-forward-prefix')
SCHEMA = 'SPOT_A1B2A3_PREFIX_FORWARD_SOURCE_DERIVATION_V1'
STATUS = 'PASS_PREFIX_FORWARD_SOURCE_ONLY_NOT_ADMITTED'
NEW_SOURCES = ('prefix_forward_kernel.f90', 'prefix_forward_diagnostic.f90',
               'prefix_forward_step.f90')
V1_SHA256 = {
    FLU: '63489b57a8211652c853895a3ad86ce2a172d2f129d4f58742bc22abf1df7df1',
    SPOT: 'b202c337effe3824f700de6b27a3d067ab89dcb6b966b4d41b019c56382747f7',
}
QUALIFICATION = dict(transport_executed=False, initialization_executed=False,
    compilation_executed=False, execution_admitted=False, physics_qualified=False,
    native_equivalence_verified=False, original_sources_modified=False,
    historical_results_modified=False, source_inverse_is_not_runtime_equivalence=True)
LIMITS = dict(host_seconds=300, rss_bytes=512*2**20, threads=1,
              future_transport_wall_cpu_seconds=20, future_attempts_authorized=0)
BEGIN_ANCHOR = '      CALL SPOT_EQ_BEGIN(IPMACR,IT,JT,NGRP,NREG,NUNKNO,\n'
DISPATCH_ANCHOR = '      IF((.NOT.LSCAL).AND.(ILEAK.EQ.0)) THEN\n'
CONFIGURE = ('      IF((IT.EQ.1).AND.(JT.EQ.1)) THEN\n'
             '      CALL SPOT_PF_CONFIGURE()\n'
             '      ENDIF\n')
FORWARD = (
    '      IF((IT.EQ.1).AND.(JT.EQ.1)) THEN\n'
    '      CALL SPOT_PF_STAGE(IT,JT,1)\n'
    '      CALL SPOT_PF_FORWARD(IPMACR,JPSYS,IPTRK,IT,JT,\n'
    '     & CXDOOR,INSB,LSCAL,ITYPEC,ITPIJ,ILEAK,B2,NCPTM,\n'
    '     & NCTOT,LREBAL,IGDEB,NDIM,NANIS,NLF,NGRP,NMAT,NREG,\n'
    '     & NUNKNO,NLIN,NFUNL,IPRT,NMERG,MATCOD,VOL,KEYFLX,\n'
    '     & TITLE,IMERG,DIFHET,FLUX(1,1,2),FLUX(1,1,4),\n'
    '     & FLUX(1,1,6),FLUX(1,1,8),FLUX(1,1,7),NPSYS)\n'
    '      CALL SPOT_PF_STAGE(IT,JT,2)\n'
    '      ENDIF\n')
END_LABEL = '  280 IF(LREBAL) THEN\n'
END_FORWARD = '  280 CALL SPOT_PF_IT1_END(IT,JT)\n      IF(LREBAL) THEN\n'


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def legacy():
    spec = importlib.util.spec_from_file_location('prefix_forward_v1_builder', LEGACY)
    value = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = value
    spec.loader.exec_module(value)
    return value


def mode(value):
    need(type(value) is str and value in MODES, 'explicit known prefix-forward mode required')
    return value


def protocol(control='disabled'):
    return dict(mode=mode(control), default_enabled=False,
        intervention=dict(outer=1, inner=1, groups=[1, 278],
            all_old_rhs_completed_before_intervention=True,
            loop_rhs='original full old physical field, including old prefix',
            prefix_rhs='fixed q plus already updated lower physical donors',
            subsequent_sweeps='unmodified original Jacobi',
            extra_group_solves=0, extra_prefix_source_assemblies=1),
        original_stream='SPOT_EQUATION_V1', diagnostic_stream='SPOT_PREFIX_FORWARD_V1',
        original_v1_quantity_meanings_preserved=True,
        expected_loop_jt1_identity=['actual_rhs', 'operator', 'cells', 'faces', 'physical_flux'],
        loop_jt1_new_equation_residual_identity_required=False,
        diagnostic_last_inner=30, stop_is_physical_convergence=False,
        natural_early_exit='explicit incomplete-window outcome; never a forced scientific pass',
        equation_preservation='same discrete equations and fixed points; convergence and native floating-point behavior unverified',
        hold_prefix_injection_present=False, **LIMITS)


def reverse_forward(name, derived, control='disabled'):
    """Remove this layer only, leaving every V1 equation hook unchanged."""
    mode(control)
    need(name in V1_SHA256, 'unselected prefix-forward source')
    text = derived.decode('ascii')
    need('SPOT_PC_' not in text, 'hold-prefix control cannot coexist')
    if control == 'first-forward-prefix' and name == FLU:
        for block in (CONFIGURE, FORWARD, END_FORWARD):
            need(text.count(block) == 1, 'nonunique inverse prefix-forward block')
            text = text.replace(block, END_LABEL if block == END_FORWARD else '')
    need('SPOT_PF_' not in text, 'unexpected additional prefix-forward call')
    raw = text.encode('ascii')
    need(sha_bytes(raw) == V1_SHA256[name], 'inverse does not recover pinned V1 source')
    return raw


def derive_source(name, v1, control='disabled'):
    mode(control)
    need(name in V1_SHA256, 'unselected prefix-forward source')
    need(type(v1) is bytes, 'source bytes required')
    text = v1.decode('ascii')
    need('SPOT_PC_' not in text, 'hold-prefix control cannot coexist')
    need('SPOT_PF_' not in text, 'already prefix-forward instrumented')
    need(sha_bytes(v1) == V1_SHA256[name], 'pinned V1 source required')
    blocks = []
    if control == 'first-forward-prefix' and name == FLU:
        for anchor, block in ((BEGIN_ANCHOR, CONFIGURE), (DISPATCH_ANCHOR, FORWARD)):
            need(text.count(anchor) == 1, 'nonunique prefix-forward anchor')
            need(all(len(line) <= 72 for line in block.splitlines()), 'fixed-form width')
            text = text.replace(anchor, block+anchor)
            blocks.append(block)
        need(text.index('  140 CONTINUE\n') < text.index('JPSYS=LCMGID(IPSYS,\'GROUP\')') <
             text.index(FORWARD) < text.index(DISPATCH_ANCHOR), 'old RHS / system / dispatch ordering')
        need(text.count('CALL SPOT_EQ_BEGIN(') == text.count('CALL SPOT_EQ_END(') == 1,
             'original V1 hooks required')
        need(text.count(END_LABEL) == 1, 'unique IT1 completion label required')
        text = text.replace(END_LABEL, END_FORWARD)
        blocks.append(END_FORWARD)
    raw = text.encode('ascii')
    need(reverse_forward(name, raw, control) == v1, 'prefix-forward inverse failed')
    return raw, dict(mode=control, v1_sha256=sha_bytes(v1), derived_sha256=sha_bytes(raw),
        inserted_blocks=blocks, inverse_exact_v1=True, disabled_exact_v1=control == 'disabled',
        original_statements_replaced=False, original_v1_hooks_unchanged=True,
        label_280_target_preserved=name == FLU,
        additional_physical_calls_enabled=control == 'first-forward-prefix' and name == FLU)


def check_new_source(name, data):
    """Check the linked external ABI, never infer native behavior from text."""
    text = data.decode('ascii')
    need('SPOT_PC_' not in text.upper(), 'hold-prefix source forbidden')
    names = {
        'prefix_forward_diagnostic.f90': ('SPOT_EQ_BEGIN', 'SPOT_EQ_CAPTURE', 'SPOT_EQ_END',
            'SPOT_PF_CONFIGURE', 'SPOT_PF_STAGE', 'SPOT_PF_IT1_END'),
        'prefix_forward_step.f90': ('SPOT_PF_FORWARD',),
        'prefix_forward_kernel.f90': (),
    }
    need(name in names, 'unselected candidate source')
    for symbol in names[name]:
        need(len(re.findall(r'^subroutine\s+'+symbol+r'\(', text, re.IGNORECASE | re.MULTILINE)) == 1,
             'unique external candidate hook required: '+symbol)
    if name == 'prefix_forward_kernel.f90':
        need(len(re.findall(r'^module\s+SPOT_PREFIX_FORWARD_KERNEL_MOD\s*$', text,
                            re.IGNORECASE | re.MULTILINE)) == 1, 'unique prefix-forward kernel module required')


def source_plan(control='disabled'):
    """Read/hash the source closure; do not export it or invoke any program."""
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
        need(old.erase_insertions(reverse_forward(name, changed[name], control)) == (ROOT/name).read_bytes(),
             'complete source inverse failed')
    pins = {}
    if control == 'first-forward-prefix':
        for name in NEW_SOURCES:
            pins[name] = old.pin(HERE/name)
            data = (HERE/name).read_bytes()
            need(sha_bytes(data) == pins[name]['sha256'], 'new source raced')
            check_new_source(name, data)
            key = 'src/equation_diagnostic.f90' if name == 'prefix_forward_diagnostic.f90' else 'src/'+name
            rows = [r for r in manifest['sources'] if r['path'] == key]
            if name == 'prefix_forward_diagnostic.f90':
                need(len(rows) == 1, 'unique V1 diagnostic replacement required')
                rows[0].update(size_bytes=len(data), sha256=sha_bytes(data))
            else:
                need(not rows and not any(r['destination'] == key for r in manifest['sources']), 'duplicate prefix source')
                row = dict(path=key, destination=key, role='base_src',
                    size_bytes=len(data), sha256=sha_bytes(data))
                if name == 'prefix_forward_kernel.f90':
                    positions = [i for i,r in enumerate(manifest['sources']) if r['path'] == 'src/equation_diagnostic.f90']
                    need(len(positions) == 1, 'unique V1 diagnostic replacement required')
                    manifest['sources'].insert(positions[0], row)
                else:
                    manifest['sources'].append(row)
            changed[key] = data
        need(sum(r['destination'] == 'src/equation_diagnostic.f90' for r in manifest['sources']) == 1,
             'old and new diagnostics cannot both be linked')
    manifest['summary'].update(source_rows=len(manifest['sources']),
        unique_source_files=len({r['path'] for r in manifest['sources']}),
        source_bytes_counting_rows=sum(r['size_bytes'] for r in manifest['sources']),
        base_source_rows=sum(r['role'] == 'base_src' for r in manifest['sources']))
    manifest['historical_parent_v1_diagnostic_derivation'] = manifest.pop('diagnostic_derivation')
    manifest['prefix_forward_derivation'] = dict(schema=SCHEMA, builder=old.pin(Path(__file__)),
        legacy_builder=old.pin(LEGACY), new_sources=pins, parent_proof=parent_proof,
        proof=proof, protocol=protocol(control), qualification=QUALIFICATION)
    need(all(old.pin(HERE/name) == row for name, row in pins.items()), 'new source changed during derivation')
    return manifest, changed, proof


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=MODES, default='disabled')
    args = parser.parse_args(argv)
    manifest, changed, proof = source_plan(args.mode)
    print(json.dumps(dict(status=STATUS, source_summary=manifest['summary'],
        changed_source_count=len(changed), proof=proof, protocol=protocol(args.mode),
        qualification=QUALIFICATION), sort_keys=True, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
