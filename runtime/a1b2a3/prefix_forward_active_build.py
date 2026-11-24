#!/usr/bin/env python3
"""Source-only correction of the first-forward candidate's active loop range.

This is a new candidate identity, not an update to the frozen runtime or PLAN.
It performs no export, compilation, initialization, transport or admission.
The disabled plan is byte-identical to the disabled parent source closure.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = HERE / 'prefix_forward_build.py'
FLU = 'src/FLU2DR64.f'
SPOT = 'runtime/a1b2a3/overlay/SPOT1P64.f90'
ACTIVE_MODE = 'first-forward-prefix-active-loop'
MODES = ('disabled', ACTIVE_MODE)
PARENT_MODES = {'disabled': 'disabled', ACTIVE_MODE: 'first-forward-prefix'}
SCHEMA = 'SPOT_A1B2A3_PREFIX_FORWARD_ACTIVE_SOURCE_DERIVATION_V1'
PROTOCOL = 'SPOT_A1B2A3_PREFIX_FORWARD_ACTIVE_PROTOCOL_V1'
STATUS = 'PASS_PREFIX_FORWARD_ACTIVE_SOURCE_ONLY_NOT_ADMITTED'
PARENT_FILE_SHA256 = {
    'prefix_forward_build.py':
        '6a1b6c712812ba6fcf7e602027bcaf77720b2289a8e36a3351963f87699a5556',
    'equation_build.py':
        '1677b202d592fda6d9bd22f2d61fa2e0763d1196710f77b8aed45ab6368cf559',
    'prefix_forward_kernel.f90':
        '550b9c8ba146db4d20f9192ccee26b2db358eb1baed1686bdba97db1ef17b273',
    'prefix_forward_diagnostic.f90':
        '2beccf8a5968567312269d869c9742576ecb9c7d1d5b83b4a46b793594e9c130',
    'prefix_forward_step.f90':
        '07d8e982527e281df2e122defd6707a52e66ab67edf2609e565106f390fa0ad4',
}
PARENT_SHA256 = {
    'disabled': {
        FLU: '63489b57a8211652c853895a3ad86ce2a172d2f129d4f58742bc22abf1df7df1',
        SPOT: 'b202c337effe3824f700de6b27a3d067ab89dcb6b966b4d41b019c56382747f7',
    },
    ACTIVE_MODE: {
        FLU: '0e02779c9fb6b0b57520e74beb95bcde19f2f7f647a32c7f9ebaac0d0ba20dff',
        SPOT: 'b202c337effe3824f700de6b27a3d067ab89dcb6b966b4d41b019c56382747f7',
    },
}
QUALIFICATION = dict(
    transport_executed=False, initialization_executed=False,
    compilation_executed=False, execution_admitted=False,
    physics_qualified=False, native_equivalence_verified=False,
    original_sources_modified=False, historical_results_modified=False,
    historical_plan_modified=False, historical_reader_modified=False,
    candidate_requires_new_build_identity_and_plan=True,
    source_inverse_is_not_runtime_equivalence=True,
)
LIMITS = dict(host_seconds=300, rss_bytes=512*2**20, threads=1,
              future_transport_wall_cpu_seconds=20, future_attempts_authorized=0)
INNER_ANCHOR = '      DO 270 JT=1,MAXINR\n'
BEGIN_ANCHOR = '      CALL SPOT_EQ_BEGIN(IPMACR,IT,JT,NGRP,NREG,NUNKNO,\n'
DISPATCH_ANCHOR = '      IF((.NOT.LSCAL).AND.(ILEAK.EQ.0)) THEN\n'
ENTRY_CAP = (
    '      IF((IT.EQ.1).AND.(JT.GE.1).AND.(JT.LE.30)) THEN\n'
    "         IF(NGRP.NE.370)\n"
    "     &   CALL XABORT('SPOT PF ACTIVE V1: GROUP COUNT')\n"
    '         IF((IGDEB.LT.1).OR.(IGDEB.GT.NGRP+1))\n'
    "     &   CALL XABORT('SPOT PF ACTIVE V1: INPUT ACTIVE RANGE')\n"
    '         IF(IGDEB.GT.279) IGDEB=279\n'
    '      ENDIF\n'
)
DISPATCH_ASSERT = (
    '      IF((IT.EQ.1).AND.(JT.GE.1).AND.(JT.LE.30)) THEN\n'
    '         IF((NGRP.NE.370).OR.(IGDEB.LT.1).OR.(IGDEB.GT.279))\n'
    "     &   CALL XABORT('SPOT PF ACTIVE V1: DISPATCH ACTIVE RANGE')\n"
    '         DO IG=279,370\n'
    '            IF(NPSYS(IG).NE.IG)\n'
    "     &      CALL XABORT('SPOT PF ACTIVE V1: LOOP DISPATCH MASK')\n"
    '         ENDDO\n'
    '      ENDIF\n'
)
FREEZE_IF_OLD = '      IF((GINN.LT.EPSINR).AND.(IGDEB.EQ.IG)) THEN\n'
FREEZE_IF_NEW = (
    '      IF((GINN.LT.EPSINR).AND.(IGDEB.EQ.IG).AND.\n'
    '     & ((IT.NE.1).OR.(JT.LT.1).OR.(JT.GT.30).OR.\n'
    '     & (IG.LT.279))) THEN\n'
)
NPSYS_BUILD = (
    '      NPSYS(:NGRP)=0\n'
    '      DO 150 IG=IGDEB,NGRP\n'
    '      NPSYS(IG)=IG\n'
    '  150 CONTINUE\n'
)
FIRST_LOOP_MASK = (
    '  npsys=0\n'
    '  do g=279,ngrp\n'
    '    npsys(g)=g\n'
    '  enddo\n'
    '  used=.true.\n'
)
MARKER = 'SPOT PF ACTIVE V1:'


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def mode(value):
    need(type(value) is str and value in MODES,
         'explicit known active-loop mode required')
    return value


def parent():
    """Load only the pinned historical source derivation, never its CLI."""
    for name, digest in PARENT_FILE_SHA256.items():
        need(sha_bytes((HERE/name).read_bytes()) == digest,
             'pinned parent file changed: '+name)
    spec = importlib.util.spec_from_file_location('prefix_forward_active_parent', PARENT)
    value = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = value
    spec.loader.exec_module(value)
    for name, digest in PARENT_FILE_SHA256.items():
        need(sha_bytes((HERE/name).read_bytes()) == digest,
             'parent file changed during import: '+name)
    return value


def protocol(control='disabled'):
    control = mode(control)
    return dict(
        schema=PROTOCOL, mode=control, parent_mode=PARENT_MODES[control],
        default_enabled=False, enabled=control == ACTIVE_MODE,
        groups=370, prefix=[1, 278], loop=[279, 370],
        active_window=dict(outer=1, inner_first=1, inner_last=30,
            entry='validate original range, then cap IGDEB at 279 before BEGIN and old-field snapshots',
            freeze='allow original sequential freezing only below 279 in window',
            dispatch='require every NPSYS(279:370) to equal its own group number after first-forward hook',
            loop_solve_count_per_completed_sweep=92,
            guard_scratch='no new persistent array; assertion loop leaves IG=371 as original DO 150'),
        prefix_forward=dict(outer=1, inner=1,
            loop_rhs='original full old physical field, including old prefix',
            prefix_rhs='fixed q plus already updated lower physical donors',
            extra_group_solves_relative_to_full_active_sweep=0,
            extra_prefix_source_assemblies=1),
        original_stream='SPOT_EQUATION_V1',
        diagnostic_stream='SPOT_PREFIX_FORWARD_V1',
        diagnostic_quantity_meanings_preserved=True,
        original_v1_hooks_preserved=True,
        parent_first_sweep_hooks_preserved=True,
        equation_and_floating_point_expressions_unchanged=True,
        physical_iteration_scheduling_changed=control == ACTIVE_MODE,
        window_loop_must_remain_active=control == ACTIVE_MODE,
        outside_window='new guards inert; original freeze predicate and dispatch behavior',
        disabled='exact disabled parent source closure, including no prefix-forward hooks',
        natural_early_exit='unchanged explicit incomplete-window outcome; never forced scientific pass',
        stop_is_physical_convergence=False,
        existing_native_failure_and_reader_rejection_preserved=True,
        native_behavior_unverified=True,
        **LIMITS,
    )


def check_schedule(text, step):
    """Assert the exact source chain from entry through actual SPOT dispatch."""
    need(text.count(NPSYS_BUILD) == 1, 'unique original NPSYS builder required')
    need(step.count(FIRST_LOOP_MASK) == 1, 'unique first-forward loop mask required')
    need(step.count('npsys=0; npsys(g)=g') == 1,
         'unique prefix one-group dispatch required')
    need(text.count('CALL SPOT_PF_FORWARD(') == 1,
         'unique first-forward call required')
    ordered = [INNER_ANCHOR, ENTRY_CAP, '      CALL SPOT_PF_CONFIGURE()\n',
        BEGIN_ANCHOR, '      FLUX(:NUNKNO,IGDEB:NGRP,7)=',
        '  140 CONTINUE\n', NPSYS_BUILD, "JPSYS=LCMGID(IPSYS,'GROUP')",
        '      CALL SPOT_PF_STAGE(IT,JT,1)\n',
        '      CALL SPOT_PF_FORWARD(', '      CALL SPOT_PF_STAGE(IT,JT,2)\n',
        DISPATCH_ASSERT, DISPATCH_ANCHOR,
        '      CALL SPOT_EQ_END(', FREEZE_IF_NEW, '  260 CONTINUE\n']
    positions = [text.index(value) for value in ordered]
    need(positions == sorted(positions), 'active-loop schedule ordering violated')
    need(DISPATCH_ASSERT+DISPATCH_ANCHOR in text,
         'assertion must immediately precede original branch dispatch')
    need(INNER_ANCHOR+ENTRY_CAP in text,
         'entry cap must precede first BEGIN and snapshots')
    for fragment in ('        IF(NPSYS(IG).NE.0) NGEFF=NGEFF+1\n',
        '          NGIND(JJ)=IG\n',
        '          KPSYS(JJ)=LCMGIL(JPSYS,NPSYS(IG))\n',
        '      CALL SPOF64(KPSYS,IPTRK,IMPX,NGEFF,NGIND,NREG,NMAT,NUN,MAT,\n'):
        need(text.count(fragment) == 1, 'original real dispatch mapping changed')


def reverse_active(name, derived, control='disabled'):
    """Remove only this layer; require exact bytes of the pinned parent."""
    mode(control)
    need(name in (FLU, SPOT), 'unselected active-loop source')
    need(type(derived) is bytes, 'source bytes required')
    text = derived.decode('ascii')
    if control == ACTIVE_MODE and name == FLU:
        for block in (ENTRY_CAP, DISPATCH_ASSERT, FREEZE_IF_NEW):
            need(text.count(block) == 1, 'nonunique inverse active-loop block')
        need(FREEZE_IF_OLD not in text, 'old and new freeze predicates coexist')
        text = text.replace(ENTRY_CAP, '').replace(DISPATCH_ASSERT, '')
        text = text.replace(FREEZE_IF_NEW, FREEZE_IF_OLD)
    need(MARKER not in text, 'unexpected additional active-loop assertion')
    raw = text.encode('ascii')
    need(sha_bytes(raw) == PARENT_SHA256[control][name],
         'inverse does not recover pinned parent source')
    return raw


def derive_source(name, original, control='disabled'):
    """Derive bytes in memory; reject drift before selecting unique anchors."""
    mode(control)
    need(name in (FLU, SPOT), 'unselected active-loop source')
    need(type(original) is bytes, 'source bytes required')
    text = original.decode('ascii')
    need(MARKER not in text, 'already active-loop instrumented')
    need(sha_bytes(original) == PARENT_SHA256[control][name],
         'pinned parent source required')
    blocks, replacements = [], []
    if control == ACTIVE_MODE and name == FLU:
        for anchor in (INNER_ANCHOR, DISPATCH_ANCHOR, FREEZE_IF_OLD):
            need(text.count(anchor) == 1, 'nonunique active-loop anchor')
        for block in (ENTRY_CAP, DISPATCH_ASSERT, FREEZE_IF_NEW):
            need(all(len(line) <= 72 for line in block.splitlines()),
                 'active-loop fixed-form width')
            need(block not in text, 'already contains active-loop block')
        text = text.replace(INNER_ANCHOR, INNER_ANCHOR+ENTRY_CAP)
        text = text.replace(DISPATCH_ANCHOR, DISPATCH_ASSERT+DISPATCH_ANCHOR)
        text = text.replace(FREEZE_IF_OLD, FREEZE_IF_NEW)
        blocks = [ENTRY_CAP, DISPATCH_ASSERT]
        replacements = [dict(original=FREEZE_IF_OLD, derived=FREEZE_IF_NEW)]
        step = (HERE/'prefix_forward_step.f90').read_bytes()
        need(sha_bytes(step) == PARENT_FILE_SHA256['prefix_forward_step.f90'],
             'pinned first-forward step required')
        check_schedule(text, step.decode('ascii'))
    raw = text.encode('ascii')
    need(reverse_active(name, raw, control) == original,
         'active-loop inverse failed')
    return raw, dict(mode=control, parent_mode=PARENT_MODES[control],
        parent_sha256=sha_bytes(original), derived_sha256=sha_bytes(raw),
        inserted_blocks=blocks, replaced_blocks=replacements,
        inverse_exact_parent=True, disabled_exact_parent=control == 'disabled',
        original_v1_hooks_unchanged=True, original_prefix_hooks_unchanged=True,
        scheduling_guard_enabled=control == ACTIVE_MODE and name == FLU,
        original_statements_replaced=bool(replacements),
        original_floating_point_expressions_changed=False,
        native_equivalence_verified=False)


def source_plan(control='disabled'):
    """Return a non-admitted manifest without exporting or running anything."""
    control = mode(control)
    old = parent()
    historical = old.legacy()
    before_pins = {name: historical.pin(HERE/name) for name in PARENT_FILE_SHA256}
    need(all(pin['sha256'] == PARENT_FILE_SHA256[name]
             for name, pin in before_pins.items()), 'parent closure drift')
    manifest, changed, parent_proof = old.source_plan(PARENT_MODES[control])
    manifest, changed = copy.deepcopy(manifest), dict(changed)
    before_rows = copy.deepcopy(manifest['sources'])
    proof = {}
    for name in (FLU, SPOT):
        changed[name], proof[name] = derive_source(name, changed[name], control)
        rows = [row for row in manifest['sources'] if row['path'] == name]
        need(len(rows) == 1, 'unique selected parent source row required')
        rows[0].update(size_bytes=len(changed[name]), sha256=sha_bytes(changed[name]))
        parent_bytes = reverse_active(name, changed[name], control)
        v1 = old.reverse_forward(name, parent_bytes, PARENT_MODES[control])
        need(historical.erase_insertions(v1) == (ROOT/name).read_bytes(),
             'complete inverse does not recover original source')
        proof[name]['inverse_exact_original'] = True
    need(len(before_rows) == len(manifest['sources']), 'candidate cannot add native sources')
    for before, after in zip(before_rows, manifest['sources']):
        if before['path'] != FLU:
            need(before == after, 'unselected native source row changed')
    manifest['summary'].update(
        source_rows=len(manifest['sources']),
        unique_source_files=len({r['path'] for r in manifest['sources']}),
        source_bytes_counting_rows=sum(r['size_bytes'] for r in manifest['sources']),
        base_source_rows=sum(r['role'] == 'base_src' for r in manifest['sources']))
    manifest['historical_parent_prefix_forward_derivation'] = manifest.pop('prefix_forward_derivation')
    manifest['prefix_forward_active_derivation'] = dict(
        schema=SCHEMA, builder=historical.pin(Path(__file__)),
        parent_builder=before_pins['prefix_forward_build.py'],
        parent_source_closure=before_pins,
        parent_proof=parent_proof, proof=proof,
        protocol=protocol(control), qualification=QUALIFICATION)
    need(all(historical.pin(HERE/name) == pin for name, pin in before_pins.items()),
         'parent source changed during derivation')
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
