#!/usr/bin/env python3
"""One explicit, non-resumable engineering trial with unchanged scientific decks.

Preparation and verification do not launch native programs. Only ``run`` may
execute the six fixed stages, once, under the original OwnRSS/SerialExecutor.
The axial workload has twenty seconds, without a retry or tolerance change.
"""
from __future__ import annotations
import argparse
import errno
import json
import math
import os
from pathlib import Path
import pwd
import resource
import stat
import sys
import time

import a1b2a3_rebuilt_preflight as pf
import a1b2a3_rebuilt_host as previous
import a1b2a3_bounded_readback as readback
import a1b2a3_local_guard as guard
from a1b2a3_local_resources import scan, within, OUTPUT_BOUND, SOURCE_BOUND

ROOT = pf.ROOT
BUNDLE = ROOT / 'validation/artifacts/a1b2a3-bounded-plan-20261021'
PLAN_PATH = BUNDLE / 'PLAN.json'
OUT = ROOT / 'validation/artifacts/a1b2a3-bounded-engineering-20261021'
CONTEXT = OUT / 'context'
RESULT = OUT / 'RESULT.json'
PREDECESSOR = previous.BUNDLE
STAGES = ['train', 'rank', 'white_tracking', 'make_route_contract', 'initial', 'axial']
STAGE_CAPS = dict(train=60, rank=20, white_tracking=20, make_route_contract=20, initial=60, axial=20)
FD_LABELS = ('train', 'rank', 'initial', 'axial')
WHOLE_SECONDS = 300
SCHEMA = 'A1B2A3_BOUNDED_ENGINEERING_PLAN_V1'
RESULT_SCHEMA = 'A1B2A3_BOUNDED_ENGINEERING_RESULT_V1'
SOURCE_FILES = {role: ROOT / ('validation/axial_material/a1b2a3_bounded_' + name + '.py')
                for role, name in (('driver', 'engineering'), ('fd', 'fd'), ('readback', 'readback'))}
ORIGINAL_SHA = {
    'PLAN.json': '7de44804a61e430348a6d848a12cffbeabd1b56bf0988924cb663ec4e20a73d3',
    'HOST_ADMISSION.json': 'd85f2c0d47da5492262796cb0ecb1e5e9cda3fa254435ea524ac28fea4a73205',
    'SOURCE_REVIEW.json': '2837b9f4671912b87a74dbd2b91f1e50ebd7dc1cd713f6744230747ef14d5900',
    'SOURCE_REVIEW_TOOLS.json': '0da03335ba847a4eef89e7cc73a602e7e33f13f75738e8c5a9b11d8e7d62ad99',
    'SMOKE_RESULT.json': '2b5aafaa8c574c9af31f24c275217a6739491ce946bda367e8faf11e8abd3d38',
}
# This is the independent, actually closed predecessor CLI recheck, not a new
# claim made by importing this module into the old sealed Host.
RECHECK_SHA = 'b8f6f792e17b5b0565df5220ad450d52a8bcaad4c8db709aa11b2065e8cd39e8'
QUALIFICATION = dict(previous.FALSE, complete_physics_equivalence=False,
    full_coupled_convergence_claimed=False, hard_memory_ceiling_proven=False)
OUTPUT_NAMES = {'train': ('basis.xsm', 'axial_track_unmarked.xsm', 'axial_macro.xsm'),
    'rank': (), 'white_tracking': ('axial_track.xsm',),
    'make_route_contract': ('global_rcon.xsm',), 'initial': ('initial_system.xsm',),
    'axial': ('ax_current.xsm',)}
LOCAL_INPUTS = ('plane3_rcon.xsm', 'radial1.bin', 'radial2.bin', 'radial3.bin')
RESOURCE_POLICY = dict(full='Original HostResources.check before and after every stage; history trees are checked only at these boundaries.',
    light='Original guard polls owner RSS/time, input/source current7, sealed control entries, old outputs absent, and live own-output growth against output/fresh/history bounds.',
    readback='Every read checks owner RSS and whole deadline; current7 and output growth checked at least every 0.5 seconds.',
    rss='Original 512 MiB own-child sampled RSS, 0.2-second loop; transient peaks and children are not a hard memory ceiling.',
    cleanup='Original owned process-group TERM grace is five seconds; no workload time extension or retry.')


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def future_absent():
    for path in (pf.OLD_OUT, previous.OUT):
        pf.no_symlinks(path)
        pf.need(not os.path.lexists(path), 'sealed predecessor future output must remain absent: ' + str(path))


def owner_budget(started):
    elapsed = time.monotonic() - started
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)
    pf.need(elapsed < WHOLE_SECONDS and peak < 512 * 2**20, 'bounded Host whole/RSS cap reached')
    return elapsed, peak


def inventory(root, exclude=()):
    """Small owned output/control inventory, with no symlinks or shared files."""
    root = Path(root)
    pf.no_symlinks(root)
    if not root.exists():
        return {}
    result, pending = {}, [root]
    while pending:
        path = pending.pop()
        if path in exclude:
            continue
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                with os.scandir(fd) as entries:
                    pending.extend(path / entry.name for entry in entries)
            finally:
                os.close(fd)
        else:
            pf.need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid(),
                    'owned ordinary single-link file required: ' + str(path))
            result[str(path)] = pf.identity(info)
    return result


def current(pin):
    path = Path(pin['path'])
    pf.no_symlinks(path)
    pf.need(pf.identity(path.lstat()) == pin['identity'], 'pinned input/source changed: ' + str(path))


def number(value, *, positive=False):
    return type(value) in (int, float) and math.isfinite(value) and (value > 0 if positive else value >= 0)


def predecessor_evidence():
    future_absent()
    pins = {name: pf.stable_pin(PREDECESSOR / name) for name in ORIGINAL_SHA}
    for name, expected in ORIGINAL_SHA.items():
        pf.need(pins[name]['sha256'] == expected, 'sealed predecessor changed: ' + name)
    old = pf.read_json(pins['PLAN.json'])
    bindings = previous.validate_plan(old)
    recheck_pin = pf.stable_pin(BUNDLE / 'PREDECESSOR_ADMISSION.json')
    pf.need(recheck_pin['sha256'] == RECHECK_SHA, 'actual independent recheck required')
    tool_pin = pf.stable_pin(BUNDLE / 'PREDECESSOR_ADMISSION_TOOLS.json')
    for report in (pf.read_json(pins['HOST_ADMISSION.json']), pf.read_json(recheck_pin)):
        pf.need(report['schema'] == 'A1B2A3_REBUILT_ENGINEERING_HOST_ADMISSION_V1' and
            report['status'] == 'PASS_LOCAL_ENGINEERING_HOST_ADMISSION' and
            report['host_admission_complete'] is True and report['short_tests_completed'] is True and
            report['engineering_run_started'] is False and report['physics_qualified'] is False and
            pf.same_json(report['plan_pin'], pins['PLAN.json']) and
            pf.same_json(report['source_pins'], old['source_pins']), 'predecessor admission scope')
    tools = pf.read_json(tool_pin)
    actual = tools['actual_terminal_return']
    expected_argv = [bindings['environment']['python']['path'], '-B', old['source_pins']['host']['path'], 'admit']
    for flag, name in (('plan-pin', 'PLAN.json'), ('review-pin', 'SOURCE_REVIEW.json'),
                       ('review-tools-pin', 'SOURCE_REVIEW_TOOLS.json'), ('smoke-pin', 'SMOKE_RESULT.json')):
        expected_argv += ['--' + flag, compact(pins[name])]
    expected_argv += ['--report', recheck_pin['path']]
    pf.need(tools['schema'] == 'A1B2A3_BOUNDED_PREDECESSOR_RECHECK_TOOLS_V1' and tools['argv'] == expected_argv and
        tools['observed_closed'] is True and type(tools['original_integer_exit_code']) is int and
        tools['original_integer_exit_code'] == 0 and type(actual['exit_code']) is int and actual['exit_code'] == 0 and
        actual.get('session_id') is None and pf.same_json(tools['actual_tool_returns'][-1], actual) and
        pf.same_json(json.loads(actual['output'].strip().splitlines()[-1])['result_pin'], recheck_pin),
        'real closed independent predecessor CLI evidence required')
    pf.verify_pins(pf.full_pins(old))
    return old, bindings, pins, recheck_pin, tool_pin


def expected_fd_stages(bindings):
    return {label: dict(purpose='bounded_engineering', cwd=str(CONTEXT),
        deck_pin=bindings['prepared_inputs'][label + '.x2m']['prepared'],
        runtime_pin=bindings['runtime']['executable_roles']['Dragon'],
        readonly_fd_inputs=bindings['inputs']['readonly_fd_inputs'], exact_environment=previous.ENV,
        receipt_path=str(CONTEXT / (label + '.FD_before_exec.json')), cpu_seconds=STAGE_CAPS[label])
        for label in FD_LABELS}


def prepare():
    pf.need(not os.path.lexists(PLAN_PATH) and not os.path.lexists(OUT), 'fresh plan and output required')
    pf.no_symlinks(BUNDLE)
    old, bindings, pins, recheck, tools = predecessor_evidence()
    preflight = pf.check_manifest(pf.BUNDLE / 'local_bindings.json', previous.BINDING_PIN_SHA)
    sources = {role: pf.stable_pin(path) for role, path in SOURCE_FILES.items()}
    support = dict(old['support_pins'])
    support.update({'predecessor_' + role: pin for role, pin in old['source_pins'].items()})
    # Preload the pinned parser and read-only helpers before closing imports.
    previous.source_module(support['parser'], 'snapshot_control_preflight')
    readback.module(bindings, readback.READBACK)
    readback.module(bindings, readback.DECKS)
    _, _, proof = guard.load_guards()
    support.update({'predecessor_receipt_' + str(i): pin for i, pin in enumerate(pins.values())})
    support.update(predecessor_recheck=recheck, predecessor_recheck_tools=tools)
    plan = dict(schema=SCHEMA, bundle=str(BUNDLE), engineering_output=str(OUT),
        predecessor_plan_pin=pins['PLAN.json'], predecessor_admission_pin=pins['HOST_ADMISSION.json'],
        predecessor_recheck_pin=recheck, predecessor_recheck_tools_pin=tools,
        binding_manifest_pin=preflight['manifest_pin'], source_pins=sources, support_pins=support,
        guard_dependency_pins=proof['local_import_dependencies'],
        guard_evidence_pins=proof['historical_live_guard_evidence'],
        guard_controls_pin=old['guard_controls_pin'], white_fixture_pin=old['white_fixture_pin'],
        caps=pf.CAPS, production_config=pf.CONFIG, stage_caps=STAGE_CAPS, whole_seconds=WHOLE_SECONDS,
        engineering_stages=STAGES, fd_stages=expected_fd_stages(bindings), qualification=QUALIFICATION,
        run_automatically=False, no_retry=True, workload_budget=1, resource_policy=RESOURCE_POLICY,
        original_guard_classes_unmodified=True, mathematical_decks_unchanged=True,
        readback_output_names={key: list(value) for key, value in OUTPUT_NAMES.items()})
    validate_policy(plan, bindings)
    resources = make_resources(plan, bindings, time.monotonic())
    resources.full('prepare')
    pf.write_new_json(PLAN_PATH, plan)
    return pf.stable_pin(PLAN_PATH)


def validate_policy(plan, bindings):
    pf.need(plan['schema'] == SCHEMA and plan['bundle'] == str(BUNDLE) and plan['engineering_output'] == str(OUT),
            'fixed bounded profile')
    pf.need(pf.same_json(plan['stage_caps'], STAGE_CAPS) and
        all(type(x) is int for x in plan['stage_caps'].values()) and
        type(plan['whole_seconds']) is int and plan['whole_seconds'] == WHOLE_SECONDS and
        plan['engineering_stages'] == STAGES, 'exact bounded order/caps')
    pf.need(pf.same_json(plan['caps'], pf.CAPS) and pf.same_json(plan['production_config'], pf.CONFIG) and
        pf.same_json(plan['qualification'], QUALIFICATION) and pf.same_json(plan['resource_policy'], RESOURCE_POLICY) and
        plan['run_automatically'] is False and plan['no_retry'] is True and type(plan['workload_budget']) is int and
        plan['workload_budget'] == 1 and plan['original_guard_classes_unmodified'] is True and
        plan['mathematical_decks_unchanged'] is True, 'unchanged scientific/resource declarations')
    pf.need(set(plan['source_pins']) == set(SOURCE_FILES) and all(
        plan['source_pins'][key]['path'] == str(path) for key, path in SOURCE_FILES.items()), 'exact source roles')
    pf.need(pf.same_json(plan['fd_stages'], expected_fd_stages(bindings)) and
        pf.same_json(plan['readback_output_names'], {k: list(v) for k, v in OUTPUT_NAMES.items()}), 'exact stage roles')


def validate_plan(plan_pin, *, fresh=False, full=True):
    pf.need(plan_pin['path'] == str(PLAN_PATH), 'fixed plan pin required')
    plan = pf.read_json(plan_pin)
    old, bindings, pins, recheck, tools = predecessor_evidence()
    for key, expected in dict(predecessor_plan_pin=pins['PLAN.json'],
        predecessor_admission_pin=pins['HOST_ADMISSION.json'], predecessor_recheck_pin=recheck,
        predecessor_recheck_tools_pin=tools, binding_manifest_pin=old['binding_manifest_pin'],
        white_fixture_pin=old['white_fixture_pin'], guard_controls_pin=old['guard_controls_pin']).items():
        pf.need(pf.same_json(plan[key], expected), 'predecessor binding changed: ' + key)
    validate_policy(plan, bindings)
    pf.verify_pins(pf.full_pins(plan))
    if full:
        checked = pf.check_manifest(pf.BUNDLE / 'local_bindings.json', previous.BINDING_PIN_SHA)
        pf.need(pf.same_json(checked['manifest_pin'], plan['binding_manifest_pin']), 'binding changed')
    previous.source_module(plan['support_pins']['parser'], 'snapshot_control_preflight')
    readback.module(bindings, readback.READBACK)
    readback.module(bindings, readback.DECKS)
    _, _, proof = guard.load_guards()
    # Runtime imports (e.g. bound-copy module) are permitted only when their
    # exact bytes are already declared. No arbitrary same-hash path substitution.
    declared = {p['path']: p for p in pf.full_pins(plan)}
    for pin in proof['local_import_dependencies']:
        pf.need(pin['path'] in declared and pf.same_json(pin, declared[pin['path']]), 'unadmitted local import')
    pf.need(pf.same_json(proof['historical_live_guard_evidence'], plan['guard_evidence_pins']), 'guard evidence changed')
    if fresh:
        pf.need(not os.path.lexists(OUT), 'one fresh output; no resume or retry')
    return plan, bindings


class LiveResources:
    """Explicit two-rate accounting; never presents a cached full scan as live."""
    def __init__(self, base):
        self.base, self.started = base, base.started
        self.full_records, self.light_count, self.latest = [], 0, None
        self.control = inventory(BUNDLE)
        self.baseline_output = 0
        self.last_full = None
        self.last_read_check = 0.0

    def full(self, label):
        future_absent()
        pf.need(inventory(BUNDLE) == self.control, 'sealed control source tree changed before full check')
        snapshot = self.base.check()
        pf.need(inventory(BUNDLE) == self.control, 'sealed control source tree changed during full check')
        self.last_full = snapshot
        self.baseline_output = snapshot['values']['own_output_bytes']
        self.full_records.append(dict(boundary=label, snapshot=snapshot))
        self.latest = dict(mode='full_original_resource_scan', boundary=label, snapshot=snapshot)
        return self.latest

    def check(self):
        elapsed, peak = owner_budget(self.started)
        future_absent()
        pf.need(self.last_full is not None, 'actual full boundary check required')
        pf.need(inventory(BUNDLE) == self.control, 'sealed control source tree changed during a stage')
        checked_paths = set()
        live_pins = {}
        def no_links_once(path):
            for part in (path, *path.parents):
                if part not in checked_paths:
                    pf.need(not part.is_symlink(), 'symlink in live pinned path')
                    checked_paths.add(part)
        for row in self.base.bindings['history']:
            path = Path(row['current_path'])
            no_links_once(path)
            if row['current'] is None:
                pf.need(not os.path.lexists(path), 'historical absent input appeared')
            else:
                live_pins[row['current']['path']] = row['current']
        pins = [*self.base.plan['source_pins'].values(), *self.base.dependencies,
                self.base.plan['binding_manifest_pin'], *self.base.bindings['runtime']['files'].values(),
                self.base.bindings['runtime']['seal']]
        for pin in pins:
            prior = live_pins.get(pin['path'])
            pf.need(prior is None or pf.same_json(prior, pin), 'conflicting live pin')
            live_pins[pin['path']] = pin
        for pin in live_pins.values():
            path = Path(pin['path'])
            no_links_once(path)
            pf.need(pf.identity(path.lstat()) == pin['identity'], 'live input/source current7 changed')
        entries = inventory(OUT)
        output_bytes = sum(row[4] for row in entries.values())
        growth = max(0, output_bytes - self.baseline_output)
        values = self.last_full['values']
        checks = dict(output=output_bytes < OUTPUT_BOUND,
            fresh=values['fresh_reserved_bytes'] + growth < pf.CAPS['fresh_bytes'],
            history=values['history_reserved_bytes'] + growth < pf.CAPS['history_bytes'],
            source=values['own_source_reserved_bytes'] < SOURCE_BOUND,
            free=values['free_after_reserves_bytes'] - growth >= pf.CAPS['free_floor_bytes'])
        pf.need(all(checks.values()), 'live own-output growth exceeded resource reserve')
        owner_budget(self.started)
        self.light_count += 1
        self.latest = dict(mode='live_owner_current7_and_output_growth_only', elapsed_seconds=elapsed,
            owner_peak_rss_bytes=peak, own_output_bytes=output_bytes, growth_since_full_bytes=growth,
            full_boundary_index=len(self.full_records)-1, checks=checks,
            historical_trees_rescanned=False, hard_memory_ceiling_proven=False)
        return self.latest

    def checkpoint(self):
        owner_budget(self.started)
        if time.monotonic() - self.last_read_check >= 0.5:
            self.check()
            self.last_read_check = time.monotonic()


def make_resources(plan, bindings, started):
    base = previous.resource_contract(plan, bindings, pf.read_json(bindings['historical_plan']),
        work=OUT, started=started, whole_seconds=WHOLE_SECONDS)
    base.extra_roots.append(PREDECESSOR)
    base.all_roots = base.roots + base.extra_roots
    pf.need(len(base.roots) == 87 and len(base.all_roots) == len(set(base.all_roots)) and
        not any(a != b and a in b.parents for a in base.all_roots for b in base.all_roots), 'distinct resource roots')
    base.external = {path for path in base.external if not within(path, base.all_roots)}
    return LiveResources(base)


def group_absent(pid):
    pf.need(type(pid) is int and pid > 1 and pid != os.getpgrp(), 'own child group identity')
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return True
    except OSError as error:
        if error.errno == errno.ESRCH:
            return True
        raise
    return False


def stage_command(plan, bindings, plan_pin, label, *, create=False):
    if label in FD_LABELS:
        manifest = dict(schema='A1B2A3_BOUNDED_FD_STAGE_V1', stage_label=label,
            bounded_plan_pin=plan_pin, predecessor_admission_pin=plan['predecessor_admission_pin'],
            stage=plan['fd_stages'][label])
        destination = CONTEXT / (label + '.FD_manifest.json')
        if create:
            previous.copy_small(plan['fd_stages'][label]['deck_pin'], CONTEXT / (label + '.x2m'))
            pf.write_new_json(destination, manifest)
        manifest_pin = pf.stable_pin(destination)
        pf.need(pf.same_json(pf.read_json(manifest_pin), manifest), 'exact bounded FD manifest')
        return [bindings['environment']['python']['path'], '-B', plan['source_pins']['fd']['path'],
                '--manifest-pin', compact(manifest_pin)]
    args = ['axial_track_unmarked.xsm', 'axial_track.xsm'] if label == 'white_tracking' else previous.route_arguments(bindings)
    return [bindings['runtime']['executable_roles'][label]['path'], *args]


def stage_evidence(plan, bindings, plan_pin, label, record, *, success):
    command = stage_command(plan, bindings, plan_pin, label)
    watch_pin = pf.stable_pin(CONTEXT / (label + '.watchdog.json'))
    watch = pf.read_json(watch_pin)
    pf.need(all(number(watch[key], positive=key != 'sampled_peak_rss_mib')
                for key in ('wall_cap_seconds', 'elapsed_seconds', 'sampled_peak_rss_mib')) and
        number(record['wall_cap_seconds'], positive=True), 'finite numeric watchdog evidence')
    pf.need(record['label'] == 'context/' + label and record['command'] == watch['command'] == command and
        type(watch['returncode']) is int and watch['rss_cap_mib'] == 512 and
        watch['own_child_only'] is True and watch['liveness_group_cleanup'] is True and
        0 < watch['wall_cap_seconds'] <= record['wall_cap_seconds'] <= STAGE_CAPS[label] and
        watch['elapsed_seconds'] > 0 and watch['sampled_peak_rss_mib'] >= 0 and group_absent(watch['pid']),
        'original bounded watchdog/command/closed-group proof')
    text = (CONTEXT / (label + '.log')).read_text(errors='strict')
    if success:
        pf.need(record['status'] == 'PASS' and watch['returncode'] == 0 and watch['limit_failure'] is None and
            watch['sampled_peak_rss_mib'] < 512 and watch['elapsed_seconds'] < watch['wall_cap_seconds'],
            'successful bounded stage required')
        if label in FD_LABELS:
            _, production, _ = guard.load_guards()
            production.check_dragon_log(text, previous.MARKERS[label])
        else:
            pf.need(previous.MARKERS[label] in text.splitlines(), 'actual native completion marker')
    proof = dict(watch_pin=watch_pin, watch=watch, own_process_group_absent=True,
        hard_memory_ceiling_proven=False, sampling_observed=watch['sampled_peak_rss_mib'] > 0)
    receipt_path = CONTEXT / (label + '.FD_before_exec.json')
    if label in FD_LABELS and (success or receipt_path.exists()):
        receipt_pin = pf.stable_pin(receipt_path)
        receipt = pf.read_json(receipt_pin)
        stage = plan['fd_stages'][label]
        expected_environment = dict(previous.ENV, PATH='/usr/bin:/bin', HOME=pwd.getpwuid(os.getuid()).pw_dir,
                                    LANG='C', LC_ALL='C')
        pf.need(receipt['schema'] == 'A1B2A3_BOUNDED_FD_BEFORE_EXEC_V1' and receipt['stage_label'] == label and
            all(type(receipt[key]) is int for key in ('PID', 'process_group', 'stdin_readonly_fd')) and
            receipt['PID'] == receipt['process_group'] == watch['pid'] and receipt['new_child_spawned'] is False and
            pf.same_json(receipt['bounded_plan_pin'], plan_pin) and
            pf.same_json(receipt['predecessor_admission_pin'], plan['predecessor_admission_pin']) and
            pf.same_json(receipt['runtime_pin'], stage['runtime_pin']) and
            pf.same_json(receipt['stdin_deck_pin'], stage['deck_pin']) and receipt['stdin_readonly_fd'] == 0 and
            receipt['stdin_observed_identity'] == stage['deck_pin']['identity'] and
            pf.same_json(receipt['cpu_soft_hard_seconds'], [STAGE_CAPS[label]] * 2) and
            receipt['cwd'] == str(CONTEXT) and receipt['exact_native_exec_argv'] == [stage['runtime_pin']['path']],
            'same PID FD/deck/runtime/CPU proof')
        pf.need(receipt['manifest_pin'] == pf.stable_pin(CONTEXT / (label + '.FD_manifest.json')) and
            [(r['fd'], r['role'], r['pin']) for r in receipt['fixed_fd_proofs']] ==
            [(r['fd'], r['role'], r['pin']) for r in stage['readonly_fd_inputs']] and
            all(type(r['fd']) is int and r['readonly'] is True and r['complete_SHA_verified'] is True and r['inheritable'] is True and
                r['observed_identity'] == r['pin']['identity'] for r in receipt['fixed_fd_proofs']), 'full same-FD SHA proof')
        pf.need(pf.same_json(receipt['native_environment'], expected_environment), 'exact native minimal environment')
        proof['fd_receipt_pin'] = receipt_pin
    return proof, text


def preserved(pins):
    for pin in pins.values():
        pf.stable_pin(pin['path'], expected=pin)


def source_review(plan_pin, plan):
    """Require the separately executed review, never manufacture an approval."""
    review_pin = pf.stable_pin(BUNDLE / 'SOURCE_REVIEW.json')
    tools_pin = pf.stable_pin(BUNDLE / 'SOURCE_REVIEW_TOOLS.json')
    review, tools = pf.read_json(review_pin), pf.read_json(tools_pin)
    pf.need(review['schema'] == 'A1B2A3_BOUNDED_SOURCE_REVIEW_V1' and review['status'] == 'PASS_SOURCE_ONLY' and
        review['source_only'] is True and review['native_started'] is False and review['failure'] is None and
        pf.same_json(review['plan_pin'], plan_pin), 'independent source-only review required')
    for key in ('source_pins', 'caps', 'resource_policy', 'qualification'):
        pf.need(pf.same_json(review[key], plan[key]), 'source review scope changed: ' + key)
    actual = tools['actual_terminal_return']
    pf.need(tools['schema'] == 'A1B2A3_BOUNDED_SOURCE_REVIEW_TOOLS_V1' and tools['observed_closed'] is True and
        type(tools['original_integer_exit_code']) is int and tools['original_integer_exit_code'] == 0 and
        type(actual['exit_code']) is int and actual['exit_code'] == 0 and actual.get('session_id') is None and
        pf.same_json(json.loads(actual['output'].strip().splitlines()[-1])['review_pin'], review_pin),
        'actual closed independent review tools required')
    return review_pin, tools_pin


def run(plan_pin):
    started = time.monotonic()
    plan, bindings = validate_plan(plan_pin, fresh=True)
    review_pin, tools_pin = source_review(plan_pin, plan)
    owner_budget(started)
    OUT.mkdir()
    runner = resources = None
    error, stopped = None, None
    completed, readbacks, evidence, saved = [], {}, {}, {}
    cleanup_errors = []
    try:
        pf.write_new_json(OUT / 'EXECUTION_CLAIM.json', dict(plan_pin=plan_pin,
            predecessor_admission_pin=plan['predecessor_admission_pin'], PID=os.getpid(),
            no_retry=True, whole_seconds=WHOLE_SECONDS, started_unix=time.time()))
        CONTEXT.mkdir()
        resources = make_resources(plan, bindings, started)
        resources.full('before_runner')
        runner = guard.create_runner(OUT, 'BOUNDED_ENGINEERING_ONLY', resources,
            total_seconds=WHOLE_SECONDS-(time.monotonic()-started))
        for name in LOCAL_INPUTS:
            saved[name] = previous.copy_small(bindings['prepared_inputs'][name]['prepared'], CONTEXT / name)
        for label in STAGES:
            stopped = label
            resources.full('before_' + label)
            preserved(saved)
            command = stage_command(plan, bindings, plan_pin, label, create=True)
            # The original runner is called directly for this distinct profile;
            # no guard class, method, globals, or production deck is patched.
            try:
                text = runner.execute(CONTEXT, label, command, STAGE_CAPS[label], marker=previous.MARKERS[label],
                    deck=label + '.x2m' if label in FD_LABELS else None)
            finally:
                watch_path = CONTEXT / (label + '.watchdog.json')
                if watch_path.exists():
                    watch = pf.read_json(pf.stable_pin(watch_path))
                    if not group_absent(watch['pid']):
                        runner.bounded.terminate_process_group(watch['pid'], runner.bounded.TERM_GRACE_SECONDS)
                    pf.need(group_absent(watch['pid']), 'own group cleanup failed')
                resources.full('after_' + label)
            preserved(saved)
            stage_proof, text = stage_evidence(plan, bindings, plan_pin, label, runner.records[-1], success=True)
            stage_readback = readback.verify_stage(label, CONTEXT, bindings, text, resources.checkpoint)
            preserved(saved)
            new_pins = {name: pf.stable_pin(CONTEXT / name) for name in OUTPUT_NAMES[label]}
            resources.full('after_readback_' + label)
            evidence[label], readbacks[label] = stage_proof, stage_readback
            saved.update(new_pins)
            completed.append(label)
        stopped = None
    except BaseException as exc:
        error = exc
    finally:
        if runner:
            for record in runner.records:
                label = record['label'].split('/')[-1]
                watch_path = CONTEXT / (label + '.watchdog.json')
                if watch_path.exists():
                    try:
                        watch = pf.read_json(pf.stable_pin(watch_path))
                        if not group_absent(watch['pid']):
                            runner.bounded.terminate_process_group(watch['pid'], runner.bounded.TERM_GRACE_SECONDS)
                        pf.need(group_absent(watch['pid']), 'surviving own process group')
                    except BaseException as exc:
                        cleanup_errors.append(repr(exc))
                        error = error or exc
        try:
            preserved(saved)
            entries = inventory(OUT, exclude=(RESULT,))
            pf.need(sum(x[4] for x in entries.values()) < OUTPUT_BOUND, 'final output cap')
            output_pins = {path: pf.stable_pin(path) for path in sorted(entries)}
            owner_budget(started)
        except BaseException as exc:
            error = error or exc
            output_pins = {}
            cleanup_errors.append('final output/preserved inventory: ' + repr(exc))
        report = dict(schema=RESULT_SCHEMA,
            status='PASS_BOUNDED_ENGINEERING_SIX_STAGES' if error is None else 'STOPPED_NO_RETRY',
            failure=None if error is None else repr(error), plan_pin=plan_pin,
            source_review_pin=review_pin, source_review_tools_pin=tools_pin,
            predecessor_admission_pin=plan['predecessor_admission_pin'], completed_stages=completed,
            stopped_stage=stopped, actual_stages=[] if runner is None else runner.records,
            stage_evidence=evidence, scientific_readbacks=readbacks, successful_output_pins=saved,
            output_pins=output_pins, partial_outputs_are_not_scientific_checkpoints=error is not None,
            elapsed_seconds=time.monotonic()-started, cleanup_errors=cleanup_errors,
            whole_seconds=WHOLE_SECONDS, stage_caps=STAGE_CAPS, no_retry=True,
            guard_proof=None if runner is None else guard.runner_proof(runner),
            resource_policy=RESOURCE_POLICY, full_resource_checks=[] if resources is None else resources.full_records,
            light_resource_check_count=0 if resources is None else resources.light_count,
            final_resource_observation=None if resources is None else resources.latest, **QUALIFICATION)
        pf.write_new_json(RESULT, report)
    return pf.stable_pin(RESULT)


def validate_completed_prefix(report):
    completed = report['completed_stages']
    pf.need(completed == STAGES[:len(completed)] and len(completed) <= len(STAGES), 'successful stages must be a prefix')
    pf.need(set(report['stage_evidence']) == set(report['scientific_readbacks']) == set(completed),
            'scientific evidence may only describe completed stages')
    pf.need(report['partial_outputs_are_not_scientific_checkpoints'] is
            (report['status'] != 'PASS_BOUNDED_ENGINEERING_SIX_STAGES'), 'partial output scope')
    pf.need(number(report['elapsed_seconds']), 'finite nonnegative actual elapsed time')
    pf.need(report['no_retry'] is True and pf.same_json(report['stage_caps'], STAGE_CAPS) and
        report['whole_seconds'] == WHOLE_SECONDS and all(report[key] is value for key, value in QUALIFICATION.items()),
        'result limits/qualification')
    records = report['actual_stages']
    pf.need(len(records) <= 6 and [r['label'] for r in records] == ['context/' + s for s in STAGES[:len(records)]] and
        len(completed) <= len(records) <= len(completed)+1, 'one attempt and immediate stop')
    if report['status'] == 'PASS_BOUNDED_ENGINEERING_SIX_STAGES':
        pf.need(completed == STAGES and report['failure'] is None and report['stopped_stage'] is None and
            report['elapsed_seconds'] < WHOLE_SECONDS and not report['cleanup_errors'], 'complete bounded success')
    else:
        pf.need(report['status'] == 'STOPPED_NO_RETRY' and bool(report['failure']) and
            report['stopped_stage'] in (STAGES[len(completed):len(completed)+1] + [None]), 'honest stopped result')


def validate_outputs(result, entries):
    pins = result['output_pins']
    pf.need(set(entries) == set(pins), 'entire output inventory changed')
    for path, pin in pins.items():
        pf.need(pin['path'] == path and pf.same_json(pin['identity'], entries[path]), 'output key/path/current7 role')
    saved = result['successful_output_pins']
    local = set(saved) & set(LOCAL_INPUTS)
    pf.need(local == set(LOCAL_INPUTS[:len(local)]) and
        (not result['actual_stages'] or local == set(LOCAL_INPUTS)), 'copied input prefix')
    expected = local | {name for label in result['completed_stages'] for name in OUTPUT_NAMES[label]}
    pf.need(set(saved) == expected, 'exact successful input/output roles')
    for name, pin in saved.items():
        pf.need(pin['path'] == str(CONTEXT / name) and pf.same_json(pin, pins[pin['path']]),
                'successful output pin differs from complete inventory')


def verify(plan_pin, result_pin):
    started = time.monotonic()
    plan, bindings = validate_plan(plan_pin)
    pf.need(result_pin['path'] == str(RESULT), 'fixed result path')
    result = pf.read_json(result_pin)
    review_pin, tools_pin = source_review(plan_pin, plan)
    pf.need(result['schema'] == RESULT_SCHEMA and pf.same_json(result['plan_pin'], plan_pin) and
        pf.same_json(result['source_review_pin'], review_pin) and
        pf.same_json(result['source_review_tools_pin'], tools_pin) and
        pf.same_json(result['predecessor_admission_pin'], plan['predecessor_admission_pin']) and
        pf.same_json(result['resource_policy'], RESOURCE_POLICY), 'result binding')
    validate_completed_prefix(result)
    entries = inventory(OUT, exclude=(RESULT,))
    validate_outputs(result, entries)
    pf.verify_pins(list(result['output_pins'].values()))
    preserved(result['successful_output_pins'])
    stages_path = OUT / 'BOUNDED_ENGINEERING_ONLY/stages.json'
    if result['actual_stages']:
        pf.need(pf.same_json(pf.read_json(result['output_pins'][str(stages_path)])['stages'], result['actual_stages']),
                'actual runner record differs from result')
    resources = make_resources(plan, bindings, started)
    resources.full('readonly_verification')
    verified = []
    for record in result['actual_stages']:
        label = record['label'].split('/')[-1]
        watch_path = CONTEXT / (label + '.watchdog.json')
        if not watch_path.exists():
            pf.need(label not in result['completed_stages'] and record['status'] != 'PASS', 'completed child lacks watchdog')
            continue
        proof, text = stage_evidence(plan, bindings, plan_pin, label, record, success=label in result['completed_stages'])
        if label in result['completed_stages']:
            pf.need(pf.same_json(proof, result['stage_evidence'][label]), 'saved stage evidence differs')
            actual = readback.verify_stage(label, CONTEXT, bindings, text, resources.checkpoint)
            pf.need(pf.same_json(actual, result['scientific_readbacks'][label]), 'completed scientific checkpoint differs')
        verified.append(label)
    resources.full('after_readonly_verification')
    owner_budget(started)
    pf.stable_pin(result_pin['path'], expected=result_pin)
    return dict(schema='A1B2A3_BOUNDED_ENGINEERING_VERIFICATION_V1',
        status='PASS_SAVED_BOUNDED_EVIDENCE', execution_status=result['status'], result_pin=result_pin,
        plan_pin=plan_pin, completed_stages=result['completed_stages'], verified_watchdogs=verified,
        stopped_stage=result['stopped_stage'], new_native_process_started=False, **QUALIFICATION)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('prepare', allow_abbrev=False)
    for name in ('run', 'verify'):
        command = commands.add_parser(name, allow_abbrev=False)
        command.add_argument('--plan-pin', required=True)
        if name == 'verify':
            command.add_argument('--result-pin', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'prepare':
            value = dict(status='PASS_PREPARED_ONLY', plan_pin=prepare(), native_started=False)
        elif args.command == 'run':
            pin = run(json.loads(args.plan_pin))
            result = pf.read_json(pin)
            value = dict(status=result['status'], result_pin=pin, completed_stages=result['completed_stages'],
                         stopped_stage=result['stopped_stage'])
            print(json.dumps(value, allow_nan=False))
            return 0 if result['status'] == 'PASS_BOUNDED_ENGINEERING_SIX_STAGES' else 2
        else:
            value = verify(json.loads(args.plan_pin), json.loads(args.result_pin))
        print(json.dumps(value, allow_nan=False))
        return 0
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(dict(status='REFUSED', reason=repr(error))), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
