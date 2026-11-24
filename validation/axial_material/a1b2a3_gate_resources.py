"""Pure offline gate-candidate accounting; never grants build or run authority.

Collect the frozen execution report in a clean 226-source interpreter first.
Only then import the six candidate files and validate the explicit 232 union.
The extra 1 MiB pool is retained in full even though its artifact directory is
inside an already-reserved output root. No old reserve is refunded.
"""
from __future__ import annotations

from copy import deepcopy
import gzip
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

MIB, GIB = 2**20, 2**30
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'validation/artifacts/a1b2a3-active-test-20261031'
C = OUT/'GATE_OFFLINE_20261101'
DOC = ROOT/'INPUTS_AND_RESULTS.md'
DOC_BASE_BYTES = 551500
DOC_BASE_SHA = '722b9751db01ee1c4144df3cef345009a20e6da26aa5e35102c2ddefa6b26530'
ANCHOR = OUT/'OFFLINE_STOP_FINAL_READONLY_20261101.json.gz'
ANCHOR_SHA = 'dc26c8b0dd72946151a673c244a86f7009a51b07f2e9113866ea886c65293b16'
OLD_SOURCE_SHA = '0ee9e029eb497f2e6ea2152e795855c594c576c071363223f0e9ebbff73ba080'
CAPS = dict(fresh_bytes=55*2**27, source_bytes=348*MIB)
PROPOSED = dict(fresh_bytes=15*2**29, source_bytes=424*MIB)
POOL_BYTES = MIB
OUTPUT_BOUND = 128*MIB
FIELDS = ('projected_fresh_bytes', 'projected_source_bytes',
          'projected_history_bytes', 'projected_free_after_reserves_bytes')
LIMITS = dict(host_seconds=300, work_seconds=290, rss_bytes=512*MIB,
              threads=1, compiler_jobs=1, future_transport_seconds=20,
              future_transport_attempts_authorized=0)
NEW_SOURCE_NAMES = (
    'runtime/a1b2a3/prefix_forward_gate_recipe.py',
    'runtime/a1b2a3/test_prefix_forward_gate_recipe.py',
    'validation/axial_material/a1b2a3_gate_readback.py',
    'validation/axial_material/test_a1b2a3_gate_readback.py',
    'validation/axial_material/a1b2a3_gate_resources.py',
    'validation/axial_material/test_a1b2a3_gate_resources.py',
)
PHYSICAL = dict(export=32*MIB, build=512*MIB, candidate=96*MIB,
                control=5*MIB, backup=4*MIB)
SOURCE = dict(PHYSICAL, build=32*MIB, candidate=2*MIB)
EXTERNAL = MIB
PATHS = {role: '/private/tmp/a1b2a3-gate-'+role+'-20261101-01'
         for role in ('export', 'build')}
PATHS.update({role: str(ROOT/'validation/artifacts'/
                       ('a1b2a3-gate-'+name+'-20261101-01'))
              for role, name in (('candidate', 'runtime'), ('control', 'build'),
                                 ('backup', 'build-backup'))})
NOT_ADMITTED = ('authorization_verified', 'build_entry_ready',
                'complete_build_admitted', 'readonly_host_admitted',
                'production_build_started', 'transport_authorized',
                'transport_started')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def integer(value, label='byte count'):
    need(type(value) is int and value >= 0, label+' must be a nonnegative integer')
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(',', ':')).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def identity(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def pin(path, check=lambda: None):
    path = Path(path)
    check()
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         'ordinary single-link evidence/source file required')
    h = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024*1024):
            h.update(chunk)
            check()
    need(identity(before) == identity(path.lstat()), 'file changed while hashing')
    return dict(path=str(path), size_bytes=before.st_size,
                sha256=h.hexdigest(), identity=identity(before))


def root_paths(values, expected):
    need(type(values) is list and len(values) == len(set(values)) == expected,
         'complete unique root inventory required')
    parts = []
    for value in values:
        need(type(value) is str, 'literal root required')
        path = Path(value)
        need(path.is_absolute() and str(path) == value and '..' not in path.parts
             and not value.startswith('//'), 'canonical absolute root required')
        parts.append(path.parts)
    parts.sort()
    need(all(b[:len(a)] != a for a, b in zip(parts, parts[1:])),
         'overlapping roots refused')
    return values


def gates(values, caps):
    return dict(fresh=values[FIELDS[0]] < caps['fresh_bytes'],
                source=values[FIELDS[1]] < caps['source_bytes'],
                history=values[FIELDS[2]] < 96*GIB,
                free=values[FIELDS[3]] >= 8*GIB)


def validate_base(base):
    """Structural check of the clean, independently collected old report."""
    need(type(base) is dict and base.get('schema') ==
         'A1B2A3_ACTIVE_EXECUTION_RESOURCE_AUDIT_V1' and
         base.get('status') == 'MEASURED_NOT_ADMITTED' and
         base.get('phase') == 'output-present', 'clean output-present report required')
    roots = root_paths(base['root_paths'], 205)
    need(str(OUT) in roots and base['proposed_caps'] == CAPS, 'old roots/caps differ')
    old = base['source_pins']
    need(type(old) is dict and len(old) == 226 and
         digest(old) == OLD_SOURCE_SHA == base['source_closure_sha256'] and
         base['new_source_pins'] == old, 'exact frozen 226-source closure required')
    need(base['values'] == base['forecast']['values'] and
         base['gates'] == base['forecast']['gates'] and
         set(base['gates']) == {'fresh', 'source', 'history', 'free', 'output', 'control'}
         and all(v is True for v in base['gates'].values()) and
         base['budget_blocks'] == [], 'complete passing baseline ledger required')
    for key in FIELDS:
        integer(base['values'][key], key)
    need(all(gates(base['values'], CAPS).values()), 'old numeric gates differ')
    policy = base['policy']
    need(policy['charged_root_count'] == 205 and
         policy['all_historical_reservations_retained'] is True and
         policy['dynamic_source_inventory_not_hidden'] is True and
         policy['execution_added_output_reserve_bytes'] == 0 and
         policy['existing_output_reserve_bytes'] == OUTPUT_BOUND,
         'old reserve policy differs')
    need(policy['native_seconds'] == 20 and policy['host_seconds'] == 300 and
         policy['rss_bytes'] == 512*MIB and policy['threads'] == 1 and
         policy['attempts'] == 1 and policy['retries'] == 0, 'old limits differ')
    need(base['read_only'] is True and all(base[k] is False for k in
         ('proposed_caps_authorized', 'execution_admitted', 'transport_authorized',
          'native_started')), 'resource report cannot grant new authority')
    integer(base['values']['new_output_actual_bytes'], 'old output')
    return base


def validate_source_union(base, sources, *, modules=None):
    validate_base(base)
    old = base['source_pins']
    added = {str(ROOT/name) for name in NEW_SOURCE_NAMES}
    need(not added.intersection(old) and type(sources) is dict and
         set(sources) == set(old) | added and len(sources) == 232 and
         all(sources[name] == value for name, value in old.items()),
         'explicit 226 plus six source union required')
    need(all(name == row.get('path') for name, row in sources.items()),
         'source pin path differs')
    need(all(Path(name).suffix == '.py' for name in added),
         'six new candidate files must be Python sources')
    for module in tuple(sys.modules.values()) if modules is None else modules:
        value = getattr(module, '__file__', None)
        if value:
            path = Path(value).absolute()
            if path.is_relative_to(ROOT) and path.suffix == '.py':
                need(str(path) in sources, 'undeclared dynamic project source: '+str(path))
    return sources


def current_sources(base, check=lambda: None):
    """Verify frozen bytes and new files without re-entering the old collector."""
    validate_base(base)
    anchor = pin(ANCHOR, check)
    need(anchor['sha256'] == ANCHOR_SHA, 'fixed offline closeout anchor differs')
    saved = json.loads(gzip.decompress(ANCHOR.read_bytes()))
    need(saved['full_resources']['source_pins'] == base['source_pins'] and
         saved['doc_pin']['sha256'] == DOC_BASE_SHA and
         saved['doc_pin']['size_bytes'] == DOC_BASE_BYTES,
         'frozen source/doc origin differs')
    sources = dict(base['source_pins'])
    for path, expected in sources.items():
        need(pin(path, check) == expected, 'frozen source identity changed: '+path)
    for name in NEW_SOURCE_NAMES:
        sources[str(ROOT/name)] = pin(ROOT/name, check)
    return validate_source_union(base, sources)


def pool_usage(source_pins, scope_inventory, document_pin, *,
               temporary_bytes=0, open_unlinked_bytes=0, prospective_bytes=0):
    expected = {str(ROOT/name) for name in NEW_SOURCE_NAMES}
    need(type(source_pins) is dict and set(source_pins) == expected,
         'all six new sources must be charged')
    need(type(scope_inventory) is dict and all(
        name == row.get('path') and Path(name).is_relative_to(C)
        for name, row in scope_inventory.items()), 'offline scope inventory differs')
    need(document_pin['path'] == str(DOC) and
         integer(document_pin['size_bytes']) >= DOC_BASE_BYTES,
         'old document allocation cannot shrink')
    source = sum(integer(row['size_bytes']) for row in source_pins.values())
    artifacts = sum(integer(row['size_bytes']) for row in scope_inventory.values())
    growth = document_pin['size_bytes'] - DOC_BASE_BYTES
    temporary = integer(temporary_bytes) + integer(open_unlinked_bytes)
    current = source + artifacts + growth + temporary
    projected = current + integer(prospective_bytes)
    need(projected < POOL_BYTES, 'complete independent offline pool reaches 1 MiB')
    return dict(current_bytes=current, prospective_bytes=prospective_bytes,
                projected_bytes=projected, remaining_bytes=POOL_BYTES-projected,
                full_pool_bytes=POOL_BYTES, source_bytes=source,
                scope_bytes=artifacts, document_growth_bytes=growth,
                temporary_bytes=temporary_bytes, open_unlinked_bytes=open_unlinked_bytes,
                old_document_revision_retained=True,
                backups_and_tool_receipts_in_scope=True)


def pool_check(prospective_bytes=0, check=lambda: None, *,
               temporary_bytes=0, open_unlinked_bytes=0):
    """Read only: charge all new source, retained artifacts, doc growth and temps.

    The owner supplies its complete linked temporary and open-unlinked totals;
    this function neither starts a process nor manufactures a zero-FD witness.
    """
    sources = {str(ROOT/name): pin(ROOT/name, check) for name in NEW_SOURCE_NAMES}
    rows = {}
    if os.path.lexists(C):
        need(stat.S_ISDIR(C.lstat().st_mode), 'ordinary offline scope directory required')
        for folder, dirs, files in os.walk(C, followlinks=False):
            check()
            for name in dirs:
                need(stat.S_ISDIR((Path(folder)/name).lstat().st_mode),
                     'symlink/special offline directory refused')
            for name in files:
                path = Path(folder)/name
                rows[str(path)] = pin(path, check)
    return pool_usage(sources, rows, pin(DOC, check), temporary_bytes=temporary_bytes,
                      open_unlinked_bytes=open_unlinked_bytes,
                      prospective_bytes=prospective_bytes)


def projected(base, actual_pool_bytes=0):
    validate_base(base)
    need(integer(actual_pool_bytes) < POOL_BYTES, 'offline pool bound')
    values = deepcopy(base['values'])
    for key, delta in zip(FIELDS, (POOL_BYTES, POOL_BYTES, POOL_BYTES, -POOL_BYTES)):
        values[key] += delta
    passed = gates(values, CAPS)
    passed.update(control=base['gates']['control'],
                  output=base['values']['new_output_actual_bytes']+POOL_BYTES < OUTPUT_BOUND)
    return dict(schema='SPOT_GATE_OFFLINE_RESOURCE_PROPOSAL_V1',
                status='OFFLINE_POOL_MEASURED_NOT_ADMITTED',
                root_paths=list(base['root_paths']), charged_root_count=205,
                scope=str(C), scope_is_subdirectory_of_existing_output=True,
                inherited_values=deepcopy(base['values']), values=values,
                gates=passed, budget_blocks=sorted(k for k, v in passed.items() if not v),
                reference_caps=dict(CAPS), limits=dict(LIMITS),
                complete_offline_pool_bytes=POOL_BYTES, actual_pool_bytes=actual_pool_bytes,
                additional_output_reserve_bytes=0, free_materialization_credit_bytes=0,
                all_old_roots_and_reserves_retained=True,
                old_binding_and_226_source_closure_unchanged=True,
                **dict.fromkeys(NOT_ADMITTED, False))


def check_future_paths(paths=PATHS):
    need(type(paths) is dict and set(paths) == set(PHYSICAL), 'five future roles required')
    need(all(not os.path.lexists(path) for path in paths.values()),
         'future build slots must all be absent')
    return dict(paths)


def future_build(base, paths=PATHS, caps=PROPOSED):
    """Conservative full build forecast only; path existence is a separate check."""
    offline = projected(base)
    need(all(offline['gates'].values()), 'offline gates must pass before future proposal')
    need(type(paths) is dict and set(paths) == set(PHYSICAL), 'five new build roles required')
    roots = root_paths([*base['root_paths'], *(paths[k] for k in PHYSICAL)], 210)
    need(type(caps) is dict and set(caps) == set(CAPS), 'exact cap fields required')
    for key in caps:
        need(integer(caps[key]) >= CAPS[key], 'historical caps cannot decrease')
    physical = sum(PHYSICAL.values()) + EXTERNAL
    source = sum(SOURCE.values()) + EXTERNAL
    sr, fr = caps['source_bytes']-CAPS['source_bytes'], caps['fresh_bytes']-CAPS['fresh_bytes']
    values = deepcopy(offline['values'])
    for key, delta in zip(FIELDS, (physical+sr, source, physical+sr+fr, -physical-sr-fr)):
        values[key] += delta
    return dict(schema='SPOT_GATE_COMPLETE_BUILD_PROPOSAL_V1',
                status='DRAFT_COMPLETE_BUILD_NOT_AUTHORIZED',
                root_paths=roots, charged_root_count=210, new_paths=dict(paths),
                inherited_values=deepcopy(base['values']), values=values,
                reference_caps=dict(CAPS), proposed_caps=dict(caps),
                proposed_gates=gates(values, caps), old_caps_for_full_build=gates(values, CAPS),
                physical_envelopes=dict(PHYSICAL), source_envelopes=dict(SOURCE),
                independent_offline_pool_bytes=POOL_BYTES,
                external_implementation_and_tests_bytes=EXTERNAL,
                additional_source_cap_disk_reserve_bytes=sr,
                additional_fresh_cap_history_free_reserve_bytes=fr,
                original_initialization_reused_without_copy=True,
                all_old_roots_and_reserves_retained=True,
                future_plan_and_transport_output_not_in_build_proposal=True,
                limits=dict(LIMITS), required_before_build=[
                    'exact new scoped authorization', 'new bounded build entry and source closure',
                    'five absent independent roots', 'fresh full resource audit',
                    'raw-byte backup restore', 'new runtime identity and read-only binding'],
                **dict.fromkeys(NOT_ADMITTED, False))
