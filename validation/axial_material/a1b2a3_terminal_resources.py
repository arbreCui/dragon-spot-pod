"""Independent pure terminal-candidate pool; no build or transport entry.

The clean 261-source audit is immutable. All 215 roots remain charged, including
the output containing this extra pool. The full additional MiB is charged again
to disk, source and history: neither old reservations nor materialized bytes are
refunded. Only the six explicitly named Python sources extend the live closure.
"""
from __future__ import annotations

from copy import deepcopy
import os
from pathlib import Path
import shutil
import stat
import sys
import time

import a1b2a3_gate_execution_resources as previous
import a1b2a3_gate_resources as arithmetic

ROOT, OUT, DOC = previous.ROOT, previous.OUT, previous.DOC
OLD_C, OLD_BACKUP = previous.C, previous.BACKUP
C = OUT/'TERMINAL_OFFLINE_20261102'
MIB, GIB = 2**20, 2**30
POOL_BYTES, OUTPUT_BOUND = MIB, 128*MIB
CAPS = dict(fresh_bytes=8204058624, source_bytes=457179136)
LIMITS = dict(host_seconds=300, work_seconds=290, rss_bytes=512*MIB,
              threads=1, compiler_attempts_authorized=0,
              native_attempts_authorized=0, transport_attempts_authorized=0,
              future_transport_seconds=20)
DOC_BASE_BYTES = 608665
DOC_BASE_SHA = 'b2ea6bfa8b478e007f7fe775d8f96d4c004d4ff3525a91d4ee634ac96de9107b'
SOURCE_SHA = 'fc271276be89900989cf8ce43a696f6ace357862434086b17759fad817d81870'
CLEAN = C/'CLEAN_BASELINE.json.gz'
CLEAN_TOOL = C/'CLEAN_BASELINE_TOOL_RETURN.json'
BOUNDARY = C/'ROOT_BOUNDARY.json.gz'
BOUNDARY_TOOL = C/'ROOT_BOUNDARY_TOOL_RETURN.json'
ANCHOR_SHAS = {
    'clean_baseline': '5e0523199ed0f41490d25104d1044f49074aa781e3bae1d579dae4ed1c3a7afa',
    'clean_tool': '2cb47f2d48942dbc927d91c44fc27e38598c8049e28e8f835f053ddcadf5b579',
    'root_boundary': '20109c0d3225429e3d06fe36b1063328797967f5c991336dbc8061f59c191daa',
    'boundary_tool': 'ebf0ccbf95b874bfc26f7de4fd5450fb08c62926d7139b21892eb8aa5a9a4052',
}
NEW_SOURCE_NAMES = (
    'runtime/a1b2a3/prefix_forward_terminal_recipe.py',
    'runtime/a1b2a3/test_prefix_forward_terminal_recipe.py',
    'validation/axial_material/a1b2a3_terminal_readback.py',
    'validation/axial_material/test_a1b2a3_terminal_readback.py',
    'validation/axial_material/a1b2a3_terminal_resources.py',
    'validation/axial_material/test_a1b2a3_terminal_resources.py',
)
FIELDS = previous.FIELDS
need, integer, exact = previous.need, previous.integer, previous.exact
pin, read, verify, digest = previous.pin, previous.read, previous.verify, previous.digest
identity, root_paths, gates = arithmetic.identity, arithmetic.root_paths, arithmetic.gates
NOT_ADMITTED = ('authorization_verified', 'complete_build_admitted',
                'readonly_host_admitted', 'execution_admitted', 'transport_authorized',
                'compiler_started', 'native_started', 'transport_started')


def validate_base(base):
    """Replay the saved accounting using its pure arithmetic, never its collector."""
    need(type(base) is dict and base.get('schema') == previous.SCHEMA and
         base.get('status') == 'MEASURED_NOT_ADMITTED' and
         base.get('phase') == 'output-present', 'clean saved output resource audit required')
    roots = root_paths(base['root_paths'], 215)
    need(all(str(p) in roots for p in (OLD_C, OLD_BACKUP, OUT)) and
         exact(base['proposed_caps'], CAPS), 'complete old roots and unchanged caps')
    sources = base['source_pins']
    need(type(sources) is dict and len(sources) == 261 and
         digest(sources) == SOURCE_SHA == base['source_closure_sha256'] and
         exact(base['new_source_pins'], sources), 'exact frozen mixed 261-source closure')
    v = base['values']
    for key in FIELDS:
        integer(v[key], key)
    replay = previous.forecast(base['original_collector'],
        control_bytes=v['admission_control_current_bytes'],
        backup_bytes=v['backup_current_bytes'], output_bytes=v['new_output_actual_bytes'],
        implementation_bytes=v['execution_implementation_actual_bytes'], phase='output-present')
    need(exact(replay['values'], v) and exact(replay['gates'], base['gates']) and
         exact(v, base['forecast']['values']) and
         exact(base['gates'], base['forecast']['gates']) and
         set(base['gates']) == {'fresh', 'source', 'history', 'free', 'output', 'control'} and
         all(ok is True for ok in base['gates'].values()) and base['budget_blocks'] == [],
         'complete conserved passing old ledger')
    need(all(gates(v, CAPS).values()), 'old numerical gates')
    policy = base['policy']
    required = dict(charged_root_count=215, inherited_root_count=213,
        immutable_root_count=212, all_historical_reservations_retained=True,
        dynamic_source_inventory_not_hidden=True, execution_added_output_reserve_bytes=0,
        existing_output_reserve_bytes=OUTPUT_BOUND, native_seconds=20,
        host_seconds=300, rss_bytes=512*MIB, threads=1, attempts=1, retries=0)
    need(all(exact(policy.get(k), v) for k, v in required.items()), 'old scope and full reserves')
    need(base['read_only'] is True and all(base[k] is False for k in
         ('proposed_caps_authorized', 'execution_admitted', 'transport_authorized',
          'native_started')), 'old audit supplies no new execution authority')
    previous.validate_budget(base['budget'])
    return base


def validate_terminal(report, report_pin, tool, status):
    end = previous.closed_terminal(tool)
    need(report.get('status') == end.get('status') == status and
         exact(end.get('report_pin'), report_pin), 'actual clean terminal and report identity')
    for item in (report, end):
        budget = item['budget']
        previous.legacy.validate_budget(budget)
        need(budget.get('work_seconds') == 290 and budget['elapsed_seconds'] < 290 and
             type(budget.get('shared_owner_started')) in (int, float), 'same bounded owner clock')
    need(report['budget']['shared_owner_started'] == end['budget']['shared_owner_started'],
         'actual report and publication owner differ')
    previous.legacy.terminal_covers_report(report['budget'], end['budget'])
    return end


def frozen_basis(check=lambda: None):
    """Return the full old report plus small, pinned origin references."""
    loaded = {}
    anchors = {}
    for key, path in (('clean_baseline', CLEAN), ('clean_tool', CLEAN_TOOL),
                      ('root_boundary', BOUNDARY), ('boundary_tool', BOUNDARY_TOOL)):
        value, row = read(path, check)
        need(row['sha256'] == ANCHOR_SHAS[key], 'fixed terminal-candidate origin differs: '+key)
        loaded[key], anchors[key] = value, row
    clean = loaded['clean_baseline']
    need(clean['schema'] == 'SPOT_TERMINAL_OFFLINE_CLEAN_261_BASELINE_V1' and
         clean['pure_only'] is True and clean['compiler_started'] is False and
         clean['transport_started'] is False and clean['new_pool_full_bytes'] == POOL_BYTES,
         'clean pure-only full-pool baseline')
    end = validate_terminal(clean, anchors['clean_baseline'], loaded['clean_tool'],
                            'PASS_CLEAN_SAVED_TRIAL_AND_INDEPENDENT_PURE_POOL')
    base = validate_base(clean['resource_report'])
    doc = clean['document_base_pin']
    need(doc['path'] == str(DOC) and doc['size_bytes'] == DOC_BASE_BYTES and
         doc['sha256'] == DOC_BASE_SHA and exact(end['document_base_pin'], doc),
         'fixed old document accounting boundary')
    projected_values = projected(base)['values']
    need(exact(projected_values, clean['projected_values']) and
         end['projected_fresh_bytes'] == projected_values[FIELDS[0]] and
         end['projected_source_bytes'] == projected_values[FIELDS[1]],
         'actual clean arithmetic and full extra pool')
    saved = clean['saved_trial_check']
    need(saved['status'] == 'PASS_SAVED_GATE_TRIAL_RECHECK_NO_TRANSPORT' and
         saved['execution_admitted'] is False and saved['new_transport_started'] is False and
         saved['transport_started'] is False and saved['original_initialization_unchanged'] is True and
         saved['native_attempt_authenticated'] is True and saved['saved_transport_authenticated'] is True and
         saved['scientific_acceptance'] == 'INDETERMINATE' and
         exact(saved['resources']['root_paths'], base['root_paths']) and
         exact(saved['resources']['source_pins'], base['source_pins']),
         'saved single trial is preserved without granting a new attempt')
    boundary = loaded['root_boundary']
    bend = validate_terminal(boundary, anchors['root_boundary'], loaded['boundary_tool'],
                             'PASS_FROZEN_215_ROOT_BOUNDARY')
    need(boundary['schema'] == 'SPOT_TERMINAL_OFFLINE_ROOT_BOUNDARY_V1' and
         exact(boundary['clean_baseline_pin'], anchors['clean_baseline']) and
         boundary['root_count'] == bend['root_count'] == 215 and bend['source_count'] == 261 and
         boundary['source_closure_sha256'] == SOURCE_SHA and boundary['transport_started'] is False and
         set(boundary['directories']) == {str(OLD_C), str(OLD_BACKUP), str(OUT)},
         'exact old three-role directory boundary')
    anchors['document_base_pin'] = doc
    return base, anchors


def validate_source_union(base, sources, *, modules=None):
    validate_base(base)
    old = base['source_pins']
    added = {str(ROOT/name) for name in NEW_SOURCE_NAMES}
    need(type(sources) is dict and not added.intersection(old) and
         set(sources) == set(old) | added and len(sources) == 267 and
         all(exact(sources[name], row) for name, row in old.items()),
         'explicit frozen261 plus new6 source union required')
    need(all(name == row.get('path') for name, row in sources.items()), 'source pin path mismatch')
    need(all(Path(name).suffix == '.py' for name in added), 'new six Python sources required')
    for module in tuple(sys.modules.values()) if modules is None else modules:
        value = getattr(module, '__file__', None)
        if value:
            path = Path(value).absolute()
            if path.is_relative_to(ROOT) and path.suffix == '.py':
                need(str(path) in sources, 'undeclared imported project module: '+str(path))
    return sources


def current_sources(base, check=lambda: None):
    validate_base(base)
    sources = dict(base['source_pins'])
    for name, row in sources.items():
        need(name == row['path'], 'old source path'); verify(row, check)
    for name in NEW_SOURCE_NAMES:
        sources[str(ROOT/name)] = pin(ROOT/name, check)
    return validate_source_union(base, sources)


def inventory(root, check=lambda: None, *, exclude=None, expected=None):
    """Do not follow aliases or omit empty additions to a frozen directory tree."""
    root = Path(root)
    need(root.is_absolute() and root.resolve() == root and
         stat.S_ISDIR(root.lstat().st_mode), 'ordinary canonical inventory root')
    if exclude is not None:
        need(root == OUT and exclude == C and C.parent == OUT and C.resolve() == C and
             stat.S_ISDIR(C.lstat().st_mode), 'only the new top-level pure pool may be excluded')
    before = identity(root.lstat())
    expected_dirs = {root}
    if expected is not None:
        for name in expected:
            path = Path(name)
            need(path.is_relative_to(root) and path != root, 'frozen inventory path')
            expected_dirs.update(p for p in path.parents if p.is_relative_to(root))
    rows = {}
    observed_dirs = {root}
    def walk_error(error):
        raise error
    for folder, dirs, files in os.walk(root, followlinks=False, onerror=walk_error):
        check()
        for name in tuple(dirs):
            path = Path(folder)/name
            need(stat.S_ISDIR(path.lstat().st_mode), 'directory symlink or special entry refused')
            if path == exclude:
                dirs.remove(name)
            else:
                observed_dirs.add(path)
        for name in files:
            path = Path(folder)/name
            rows[str(path)] = pin(path, check)
    need(identity(root.lstat()) == before, 'directory changed during inventory')
    if expected is not None:
        need(exact(rows, expected) and observed_dirs == expected_dirs,
             'retained files, identities or directories changed')
    return rows


def verify_retained(base, anchors, check=lambda: None):
    """Independently rescan 212 old roots plus C/B/OUT; never call the old collector."""
    validate_base(base)
    boundary, bp = read(BOUNDARY, check)
    need(exact(bp, anchors['root_boundary']), 'directory origin changed')
    directories = boundary['directories']
    for name, expected in directories.items():
        need(identity(Path(name).lstat()) == expected, 'frozen role directory identity changed')
    old212 = previous.retained_snapshot(check)
    need(exact(old212, base['original_collector']['root_snapshot']), 'retained212 metadata changed')
    for role, path in (('control', OLD_C), ('backup', OLD_BACKUP), ('output', OUT)):
        inventory(path, check, exclude=C if role == 'output' else None,
                  expected=base[role+'_inventory'])
    for name, expected in directories.items():
        need(identity(Path(name).lstat()) == expected, 'frozen role changed during full scan')
    return dict(root_count=215, frozen_old212_sha256=digest(old212),
        frozen_control_sha256=digest(base['control_inventory']),
        frozen_backup_sha256=digest(base['backup_inventory']),
        frozen_output_excluding_only_pool_sha256=digest(base['output_inventory']),
        excluded_new_pool=str(C), every_old_root_scanned=True, old_context_unchanged=True,
        root_boundary_pin=bp)


def pool_usage(source_pins, scope_inventory, document_pin, *, temporary_bytes=0,
               open_unlinked_bytes=0, prospective_bytes=0):
    expected = {str(ROOT/name) for name in NEW_SOURCE_NAMES}
    need(type(source_pins) is dict and set(source_pins) == expected and
         all(name == row.get('path') for name, row in source_pins.items()), 'all six new sources charged')
    need(type(scope_inventory) is dict and all(name == row.get('path') and
         Path(name).is_relative_to(C) and Path(name) != C for name, row in scope_inventory.items()),
         'all artifacts belong to the independent pool')
    need(document_pin['path'] == str(DOC) and integer(document_pin['size_bytes']) >= DOC_BASE_BYTES,
         'old document allocation cannot shrink')
    if document_pin['size_bytes'] == DOC_BASE_BYTES:
        need(document_pin['sha256'] == DOC_BASE_SHA, 'unchanged-size document must retain original bytes')
    source = sum(integer(row['size_bytes']) for row in source_pins.values())
    artifacts = sum(integer(row['size_bytes']) for row in scope_inventory.values())
    growth = document_pin['size_bytes']-DOC_BASE_BYTES
    temporary = integer(temporary_bytes)+integer(open_unlinked_bytes)
    current = source+artifacts+growth+temporary
    projected_bytes = current+integer(prospective_bytes)
    need(projected_bytes < POOL_BYTES, 'complete independent pure pool reaches 1 MiB')
    return dict(current_bytes=current, prospective_bytes=prospective_bytes,
        projected_bytes=projected_bytes, remaining_bytes=POOL_BYTES-projected_bytes,
        full_pool_bytes=POOL_BYTES, source_bytes=source, scope_bytes=artifacts,
        document_growth_bytes=growth, temporary_bytes=temporary_bytes,
        open_unlinked_bytes=open_unlinked_bytes, all_bytes_also_charged_as_source=True,
        backup_and_actual_tool_receipts_included=True, old_document_allocation_retained=True)


def pool_check(prospective_bytes=0, check=lambda: None, *, temporary_bytes=0,
               open_unlinked_bytes=None):
    """Linked temps inside C are inventoried; temporary_bytes covers only outside temps.

    With no children allowed, the default observes this owner's open-unlinked
    descriptors. An enclosing owner may instead supply its complete observed sum.
    """
    sources = {str(ROOT/name): pin(ROOT/name, check) for name in NEW_SOURCE_NAMES}
    rows = inventory(C, check)
    if open_unlinked_bytes is None:
        open_unlinked_bytes = previous.owned_open_unlinked([os.getpid()], check)['bytes']
    return pool_usage(sources, rows, pin(DOC, check), temporary_bytes=temporary_bytes,
                      open_unlinked_bytes=open_unlinked_bytes, prospective_bytes=prospective_bytes)


def projected(base, actual_pool_bytes=0):
    validate_base(base)
    need(integer(actual_pool_bytes) < POOL_BYTES, 'full independent pure pool')
    values = deepcopy(base['values'])
    for key, delta in zip(FIELDS, (POOL_BYTES, POOL_BYTES, POOL_BYTES, -POOL_BYTES)):
        values[key] += delta
    passed = gates(values, CAPS)
    passed.update(control=base['gates']['control'],
        output=base['values']['new_output_actual_bytes']+POOL_BYTES < OUTPUT_BOUND)
    return dict(schema='SPOT_TERMINAL_OFFLINE_RESOURCE_PROPOSAL_V1',
        status='OFFLINE_POOL_MEASURED_NOT_ADMITTED', values=values, gates=passed,
        budget_blocks=sorted(k for k, v in passed.items() if not v), reference_caps=dict(CAPS),
        charged_root_count=215, root_paths=list(base['root_paths']), limits=dict(LIMITS),
        complete_offline_pool_bytes=POOL_BYTES, actual_pool_bytes=actual_pool_bytes,
        additional_output_reserve_bytes=0, free_materialization_credit_bytes=0,
        all_old_roots_and_reserves_retained=True, old261_identity_unchanged=True,
        **dict.fromkeys(NOT_ADMITTED, False))


def live_projected(base, pool, *, filesystem_free_bytes, open_unlinked_bytes):
    """Live free/FD observation without refunding this pool's full reservation.

    Old OUT materialization follows its existing ledger once; new source and DOC
    allocation receive no additional free-space credit. The entire new MiB is
    still reserved on top, even where it overlaps the old output reservation.
    """
    integer(filesystem_free_bytes); integer(open_unlinked_bytes)
    report = projected(base, pool['current_bytes'])
    v = report['values']
    v[FIELDS[0]] += open_unlinked_bytes-base['baseline_open_unlinked_bytes']
    v[FIELDS[3]] += filesystem_free_bytes-base['filesystem_free_bytes']+pool['scope_bytes']
    report['gates'].update(gates(v, CAPS))
    report['budget_blocks'] = sorted(k for k, passed in report['gates'].items() if not passed)
    report.update(filesystem_free_bytes=filesystem_free_bytes, current_open_unlinked_bytes=open_unlinked_bytes,
        old_output_materialization_credit_bytes=pool['scope_bytes'], new_pool_materialization_credit_bytes=0)
    return report


def collect(check=lambda: None, *, owner_started=None, temporary_bytes=0, open_unlinked_bytes=None):
    started = time.monotonic() if owner_started is None else owner_started
    base, anchors = frozen_basis(check)
    sources = current_sources(base, check)
    retained = verify_retained(base, anchors, check)
    pool = pool_check(check=check, temporary_bytes=temporary_bytes, open_unlinked_bytes=open_unlinked_bytes)
    forecast = live_projected(base, pool, filesystem_free_bytes=shutil.disk_usage(ROOT).free,
                              open_unlinked_bytes=pool['open_unlinked_bytes'])
    need(all(v is True for v in forecast['gates'].values()), 'complete independent pure resource gates')
    for row in sources.values():
        verify(row, check)
    return dict(schema='SPOT_TERMINAL_OFFLINE_RESOURCE_AUDIT_V1',
        status='PASS_INDEPENDENT_PURE_POOL_READONLY', anchors=anchors,
        source_count=267, source_closure_sha256=digest(sources), frozen_source_closure_sha256=SOURCE_SHA,
        new_source_pins={str(ROOT/n): sources[str(ROOT/n)] for n in NEW_SOURCE_NAMES},
        retained=retained, pool=pool, forecast=forecast, document_pin=pin(DOC, check),
        pure_only=True, owner_started=started, budget=previous.build.Budget(started).facts(),
        **dict.fromkeys(NOT_ADMITTED, False))


PHYSICAL = dict(export=32*MIB, build=512*MIB, candidate=96*MIB, control=5*MIB, backup=4*MIB)
SOURCE = dict(PHYSICAL, build=32*MIB, candidate=2*MIB)
EXTERNAL = MIB
PROPOSED = dict(fresh_bytes=67*2**27, source_bytes=518*MIB)
PATHS = {role: '/private/tmp/a1b2a3-terminal-'+role+'-20261102-01' for role in ('export', 'build')}
PATHS.update({role: str(ROOT/'validation/artifacts'/('a1b2a3-terminal-'+name+'-20261102-01'))
              for role, name in (('candidate', 'runtime'), ('control', 'build'), ('backup', 'build-backup'))})


def future_build(base, paths=PATHS, caps=PROPOSED):
    """Unmeasured conservative template, including a separate native16/source4 pool.

    No native fixture, compiler, new roots, build entry or Host binding is admitted.
    The 16/4 MiB allowances are proposals, not measured requirements or approval.
    """
    offline = projected(base)
    need(all(offline['gates'].values()), 'passing pure scope before future proposal')
    need(type(paths) is dict and set(paths) == set(PHYSICAL), 'five independent future build roles')
    roots = root_paths([*base['root_paths'], *paths.values()], 220)
    need(type(caps) is dict and set(caps) == set(CAPS) and
         all(integer(caps[k]) >= CAPS[k] for k in CAPS), 'future caps cannot refund history')
    physical = sum(PHYSICAL.values())+EXTERNAL+16*MIB
    source = sum(SOURCE.values())+EXTERNAL+4*MIB
    sr, fr = caps['source_bytes']-CAPS['source_bytes'], caps['fresh_bytes']-CAPS['fresh_bytes']
    values = deepcopy(offline['values'])
    for key, delta in zip(FIELDS, (physical+sr, source, physical+sr+fr, -physical-sr-fr)):
        values[key] += delta
    return dict(schema='SPOT_TERMINAL_COMPLETE_BUILD_DRAFT_V1',
        status='UNMEASURED_FUTURE_TEMPLATE_NOT_AUTHORIZED', root_paths=roots, charged_root_count=220,
        new_paths=dict(paths), values=values, proposed_caps=dict(caps), proposed_gates=gates(values, caps),
        physical_envelopes=dict(PHYSICAL), source_envelopes=dict(SOURCE),
        separate_native_preparation_physical_proposal_bytes=16*MIB,
        separate_native_preparation_source_proposal_bytes=4*MIB, native_allowances_measured=False,
        external_implementation_bytes=EXTERNAL, additional_source_cap_disk_reserve_bytes=sr,
        additional_fresh_cap_history_free_reserve_bytes=fr, all_old_roots_and_reserves_retained=True,
        new_roots_admitted=False, build_entry_ready=False, readonly_host_binding_entry_ready=False,
        future_plan_and_transport_output_not_in_build_proposal=True,
        original_initialization_reused_without_copy=True, **dict.fromkeys(NOT_ADMITTED, False))
