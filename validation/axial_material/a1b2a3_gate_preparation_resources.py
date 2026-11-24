"""Independent 16 MiB physical / 4 MiB source preparation pool; no run entry.

The old 1 MiB candidate pool, its 232 sources and artifacts stay frozen. Collect
the old full report before importing this layer; then validate the entire new
source union explicitly. Native temporary files and open-unlinked bytes belong
to this pool even when they are not retained. Full build figures are proposals.
"""
from __future__ import annotations

from copy import deepcopy
import gzip
import json
import os
from pathlib import Path
import stat
import struct
import sys

import a1b2a3_gate_resources as previous

ROOT, OUT, MIB, GIB = previous.ROOT, previous.OUT, previous.MIB, previous.GIB
need, integer, pin, digest = previous.need, previous.integer, previous.pin, previous.digest
CAPS, PROPOSED = dict(previous.CAPS), dict(previous.PROPOSED)
FIELDS, LIMITS = previous.FIELDS, dict(previous.LIMITS)
C = OUT/'GATE_PREPARATION_20261101'
OLD_C = previous.C
PHYSICAL_POOL_BYTES, SOURCE_POOL_BYTES = 16*MIB, 4*MIB
POOL_BYTES = PHYSICAL_POOL_BYTES
OLD_POOL_BYTES = MIB
DOC = previous.DOC
DOC_BASE_BYTES = 557608
DOC_BASE_SHA = '79fca8ea8fd0f3ae10151803c2716774a7b8b151caf2f0b73bf607ae15be3bd4'
RETENTION = OLD_C/'SOURCE_FORMAT_CLOSEOUT_RETENTION.json.gz'
RETENTION_SHA = 'ba3c668307f6f0a23545a292946d5c19129a98ba124efbc217a6641c5063a342'
OLD_SOURCE_SHA = '9867aa24ec38ba4e0b2f3c47c39121ba3e373978bf0c7d99f3278b2ce501f4dd'
OLD_SCOPE_SHA = 'da145ee6e32ae5c423bbdefec96319aac0565af948f90550256bb1636817586a'
OLD_SCOPE_BYTES, OLD_SCOPE_COUNT = 647980, 20
NEW_SOURCE_NAMES = (
    'runtime/a1b2a3/prefix_forward_gate_native.py',
    'runtime/a1b2a3/test_prefix_forward_gate_native.py',
    'runtime/a1b2a3/prefix_forward_gate_supervisor.py',
    'runtime/a1b2a3/prefix_forward_gate_worker.py',
    'runtime/a1b2a3/test_prefix_forward_gate_entry.py',
    'validation/axial_material/a1b2a3_gate_preparation_resources.py',
    'validation/axial_material/test_a1b2a3_gate_preparation_resources.py',
    'validation/axial_material/a1b2a3_gate_native_validation.py',
    'validation/axial_material/test_a1b2a3_gate_native_validation.py',
    'validation/axial_material/a1b2a3_gate_build_preparation.py',
    'validation/axial_material/test_a1b2a3_gate_build_preparation.py',
)
PATHS = dict(previous.PATHS)
NOT_ADMITTED = previous.NOT_ADMITTED


def inventory(directory, check=lambda: None, *, flat=False):
    """Ordinary single-link files only; never follows a directory symlink."""
    directory = Path(directory)
    if not os.path.lexists(directory):
        return {}
    need(stat.S_ISDIR(directory.lstat().st_mode), 'ordinary scope directory required')
    rows = {}
    for folder, dirs, files in os.walk(directory, followlinks=False):
        check()
        need(not flat or not dirs, 'frozen flat candidate scope acquired a directory')
        for name in dirs:
            need(stat.S_ISDIR((Path(folder)/name).lstat().st_mode),
                 'symlink or special directory refused')
        for name in files:
            path = Path(folder)/name
            rows[str(path)] = pin(path, check)
    return rows


def live_file(path, check=lambda: None):
    """Charge ordinary files while a compiler may write or atomically replace them.

    No content hash is taken for an unregistered product. Two metadata samples
    retain the greater length, including a file removed between samples; its
    open-unlinked lifetime remains independently charged by the process owner.
    """
    path, sizes = Path(path), []
    for _ in range(2):
        check()
        try:
            info = path.lstat()
        except FileNotFoundError:
            need(not os.path.lexists(path), 'disappeared live entry reappeared during confirmation')
            break
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
             'live product must remain an ordinary single-link file')
        sizes.append(info.st_size)
    return None if not sizes else dict(path=str(path), size_bytes=max(sizes))


def live_inventory(directory, binary_registry=None, check=lambda: None):
    """Stat unknown live files; exact-pin only previously registered binaries."""
    directory = Path(directory)
    registry = {} if binary_registry is None else binary_registry
    need(type(registry) is dict, 'explicit live binary registry required')
    if not os.path.lexists(directory):
        need(not registry, 'registered products disappeared with their scope')
        return {}
    need(stat.S_ISDIR(directory.lstat().st_mode), 'ordinary live scope directory required')
    rows = {}
    def walk_error(error):
        if isinstance(error, FileNotFoundError):
            need(not os.path.lexists(error.filename), 'missing live directory reappeared')
        else:
            raise error
    for folder, dirs, files in os.walk(directory, followlinks=False, onerror=walk_error):
        check()
        try:
            folder_info = Path(folder).lstat()
        except FileNotFoundError:
            need(not os.path.lexists(folder), 'missing live walk directory reappeared')
            dirs[:] = []
            continue
        need(stat.S_ISDIR(folder_info.st_mode), 'live walk directory changed type')
        for name in dirs[:]:
            path = Path(folder)/name
            try:
                info = path.lstat()
            except FileNotFoundError:
                need(not os.path.lexists(path), 'missing live directory reappeared')
                dirs.remove(name)
                continue
            need(stat.S_ISDIR(info.st_mode), 'live directory link or special file refused')
        for name in files:
            path = Path(folder)/name
            row = live_file(path, check)
            if row is not None:
                rows[str(path)] = row
    for name, record in registry.items():
        need(name in rows and type(record) is dict and set(record) == {'pin', 'kind'},
             'every registered native product must remain present')
        current = pin(name, check)
        need(current == record['pin'], 'registered binary changed during live accounting')
        rows[name] = current
    need(stat.S_ISDIR(directory.lstat().st_mode), 'live scope changed type')
    return rows


def retained_registry_from_report(value, tool, report_pin, basis, basis_pin, check=lambda: None):
    """Reuse only byte-verified products, never a failed run's qualification.

    The eleven preparation sources may have been repaired since this historical
    run. Their old pins stay explicit; all 232 inherited pins remain immutable.
    """
    import a1b2a3_gate_build_preparation as evidence
    status = value.get('status')
    need(status in ('PASS_GATE_PREPARATION_NATIVE', 'STOPPED_GATE_PREPARATION') and
         value.get('schema') == 'SPOT_GATE_PREPARATION_VALIDATION_V1' and value.get('mode') == 'native',
         'retained native report required')
    run = Path(report_pin['path']).parent
    need(run.parent == C and run.name.startswith('NATIVE_') and run.name[7:].isdigit() and
         Path(report_pin['path']).name == 'RESULT.json.gz' and
         basis_pin['path'] == str(C/('BASIS_'+run.name+'.json.gz')), 'owned native report/basis paths')
    need(type(tool) is dict and type(tool.get('calls')) is list and bool(tool['calls']),
         'actual retained terminal calls required')
    for call in tool['calls'][:-1]:
        need(type(call) is dict and 'exit_code' not in call and type(call.get('session_id')) is int,
             'retained running terminal malformed')
    final = tool['calls'][-1]
    expected_exit = 0 if status == 'PASS_GATE_PREPARATION_NATIVE' else 1
    need(type(final.get('exit_code')) is int and final['exit_code'] == expected_exit and
         'session_id' not in final and type(final.get('output')) is str,
         'closed retained terminal must preserve success or failure')
    end = evidence.legacy.frozen.old.decode(final['output'].strip().encode())
    sources = value['source_pins']
    need(end.get('status') == status and end.get('report_pin') == report_pin and
         end.get('baseline_pin') == basis_pin and basis['source_pins'] == sources and
         end.get('source_closure_sha256') == value['source_closure_sha256'] ==
         basis['source_closure_sha256'] == digest(sources) and
         type(end.get('source_count')) is int and end['source_count'] == 243 and
         type(end.get('root_count')) is int and end['root_count'] == 205,
         'actual terminal, retained basis and source closure must agree')
    base = basis['clean_retained_resources']
    validate_source_union(base, sources)
    for name, expected in frozen_sources(base, check).items():
        need(pin(name, check) == expected, 'retained inherited source changed')
    need((value.get('failure') is None) is (expected_exit == 0) and
         end.get('failure') == value.get('failure') and value.get('limits') == LIMITS and
         all(value.get(k) is False for k in ('transport_started', 'initialization_started',
             'production_build_started', 'execution_admitted')) and
         all(end.get(k) is value[k] for k in ('compiler_started', 'native_fixture_started',
             'transport_started', 'execution_admitted')), 'retained failure/scope cannot be upgraded')
    evidence.legacy.validate_budget(end['budget'])
    need(evidence.finite(value['elapsed_seconds']) and 0 <= value['elapsed_seconds'] <=
         end['budget']['elapsed_seconds'] and 0 <= integer(value['sampled_tree_peak_bytes']) <=
         integer(value['conservative_tree_peak_bytes']) <= end['budget']['peak_rss_bytes'],
         'actual terminal covers retained native report')
    evidence.validate_bound_tools(value, check)
    work, registered = C/(run.name+'_WORK'), value['source_registrations']
    need(type(registered) is dict and bool(registered), 'retained generated source registrations')
    def verify_compact(expected):
        name = expected['path']
        need(Path(name).is_relative_to(work) and set(expected) in (
             {'path', 'size_bytes', 'sha256'}, {'path', 'size_bytes', 'sha256', 'identity'}),
             'retained original input/product must belong to its work directory')
        current = pin(name, check)
        need(all(current[key] == item for key, item in expected.items()), 'retained bytes or identity changed')
        return current
    for name, expected in registered.items():
        need(name == expected['path'], 'retained source registration path differs')
        verify_compact(expected)
    products, commands, result, owners = value['products'], value['commands'], {}, set()
    need(type(products) is dict and type(commands) is list, 'retained product/command inventory')
    for command in commands:
        if 'product_pin' not in command:
            continue
        expected = command['product_pin']; name = expected['path']
        need(name in products and products[name] == expected and name not in result and
             command.get('kind') == 'compiler' and type(command.get('returncode')) is int and
             command['returncode'] == 0 and command.get('failure') is None and
             type(command.get('launch_attempts')) is int and command['launch_attempts'] == 1 and
             command.get('exit_status_observed') is True and command.get('stdout_eof_observed') is True and
             command.get('saved_stdout_exact_readback') is True and not command.get('stream_finalization_errors') and
             not command.get('stdout_evidence_error') and command.get('raw_stdout_disk_bytes') == 0 and
             evidence.finite(command.get('elapsed_seconds')) and 0 <= command['elapsed_seconds'] < 20 and
             command.get('wall_cap_seconds') == command.get('cpu_cap_seconds') == 20,
             'only successful bounded registered compiler products qualify')
        owners.add(evidence.validate_native_cleanup(command))
        evidence.verify_command_output(command, check)
        argv = command['argv']
        need(type(argv) is list and all(type(arg) is str for arg in argv) and
             argv[0] == value['compiler_pin']['path'] and argv.count('-o') == 1 and
             argv[-2:] == ['-o', name], 'retained product must be exact compiler output')
        used = command['source_pins']
        need(type(used) is dict and bool(used), 'compiler original inputs required')
        for path, source in used.items():
            need(path == source['path'] and path in argv and
                 ((path in registered and registered[path] == source) or
                  (path in result and products[path] == source)), 'compiler input has no preceding registration')
            verify_compact(source)
        kind = 'object' if '-c' in argv else 'executable'
        need((kind == 'object' and argv.count('-c') == 1 and len(used) == 1 and
              Path(name).suffix == '.o') or
             (kind == 'executable' and all(path in result for path in used)),
             'object/link source chain differs')
        current = verify_compact(expected)
        need(binary_header_kind(read_binary_header(name), current['size_bytes']) == kind and
             pin(name, check) == current, 'retained native header/current full pin differs')
        result[name] = dict(pin=current, kind=kind)
    need(set(result) == set(products) and len(owners) <= 1, 'every retained product needs one successful owner')
    return result


def retained_binary_registry(check=lambda: None):
    """Load closed retained runs once before a new owner or during closeout."""
    import a1b2a3_gate_build_preparation as evidence
    result = {}
    for path in sorted(C.glob('NATIVE_*/RESULT.json.gz')):
        value, rp = evidence.read(path, check)
        tool, tp = evidence.read(C/(path.parent.name+'_TOOL_RETURN.json'), check)
        basis, bp = evidence.read(C/('BASIS_'+path.parent.name+'.json.gz'), check)
        rows = retained_registry_from_report(value, tool, rp, basis, bp, check)
        need(not set(rows).intersection(result), 'retained binary scopes overlap')
        result.update(rows)
        need(pin(path, check) == rp and pin(tp['path'], check) == tp and pin(bp['path'], check) == bp,
             'retained evidence changed during reconstruction')
    return result


def frozen_sources(base, check=lambda: None):
    """Read fixed provenance; do not invoke the old dynamic source checker."""
    previous.validate_base(base)
    rp = pin(RETENTION, check)
    need(rp['sha256'] == RETENTION_SHA, 'frozen candidate retention changed')
    saved = json.loads(gzip.decompress(RETENTION.read_bytes()))
    need(pin(RETENTION, check) == rp, 'retention changed during read')
    old6 = saved['new_source_pins']
    need(set(old6) == {str(ROOT/name) for name in previous.NEW_SOURCE_NAMES},
         'all six frozen candidate sources required')
    sources = {**base['source_pins'], **old6}
    need(len(sources) == 232 and digest(sources) == OLD_SOURCE_SHA ==
         saved['source_closure_sha256'], 'exact frozen mixed-language 232-source union')
    need(saved['doc_pin']['size_bytes'] == DOC_BASE_BYTES and
         saved['doc_pin']['sha256'] == DOC_BASE_SHA and
         saved['document_retained_in_previous_verified_archive'] is True,
         'frozen document baseline and archived revision required')
    return sources


def validate_source_union(base, sources, *, modules=None):
    inherited = frozen_sources(base)
    added = {str(ROOT/name) for name in NEW_SOURCE_NAMES}
    need(len(added) == len(NEW_SOURCE_NAMES) and not added.intersection(inherited)
         and set(sources) == set(inherited) | added and
         all(sources[name] == row for name, row in inherited.items()),
         'complete frozen 232 plus explicit preparation sources required')
    need(all(name == row.get('path') for name, row in sources.items()) and
         all(Path(name).suffix == '.py' for name in added), 'source pin path/type differs')
    for module in tuple(sys.modules.values()) if modules is None else modules:
        name = getattr(module, '__file__', None)
        if name:
            path = Path(name).absolute()
            if path.is_relative_to(ROOT) and path.suffix == '.py':
                need(str(path) in sources, 'undeclared dynamic project source: '+str(path))
    return sources


def current_sources(base, check=lambda: None):
    inherited = frozen_sources(base, check)
    for name, expected in inherited.items():
        need(pin(name, check) == expected, 'frozen source identity changed: '+name)
    old_rows = inventory(OLD_C, check, flat=True)
    need(len(old_rows) == OLD_SCOPE_COUNT and
         sum(row['size_bytes'] for row in old_rows.values()) == OLD_SCOPE_BYTES and
         digest(old_rows) == OLD_SCOPE_SHA, 'old candidate evidence scope changed')
    sources = dict(inherited)
    for name in NEW_SOURCE_NAMES:
        sources[str(ROOT/name)] = pin(ROOT/name, check)
    return validate_source_union(base, sources)


def binary_header_kind(header, file_size):
    """Recognize a native arm64 Mach-O object/executable header, not an archive.

    This is a resource classification only, never loader validity or permission
    to execute. Unknown/partial headers keep their full source/evidence charge.
    """
    need(type(header) is bytes and len(header) >= 32, 'complete Mach-O header required')
    magic, cpu, subtype, kind, commands, command_bytes, flags, reserved = struct.unpack('<8I', header[:32])
    need(magic == 0xfeedfacf and cpu == 0x0100000c and kind in (1, 2) and
         commands > 0 and command_bytes >= 8*commands and
         32+command_bytes <= integer(file_size), 'native arm64 object/executable header required')
    return 'object' if kind == 1 else 'executable'


def read_binary_header(path):
    with Path(path).open('rb') as stream:
        return stream.read(32)


def binary_exemptions(scope_inventory, binary_registry):
    """Only exact registered ordinary files with checked byte headers qualify."""
    need(type(binary_registry) is dict, 'explicit binary registry required')
    total = 0
    for name, record in binary_registry.items():
        need(name in scope_inventory and type(record) is dict and
             set(record) == {'pin', 'kind'} and record['pin'] == scope_inventory[name],
             'registered binary identity differs from current complete inventory')
        row = scope_inventory[name]
        kind = binary_header_kind(read_binary_header(name), row['size_bytes'])
        need(record['kind'] == kind and (kind != 'object' or Path(name).suffix == '.o'),
             'registered binary classification differs')
        need(pin(name) == row, 'registered native binary changed during classification')
        total += row['size_bytes']
    return total


def pool_usage(source_pins, scope_inventory, document_pin, *, temporary_bytes=0,
               open_unlinked_bytes=0, prospective_bytes=0, binary_registry=None):
    added = {str(ROOT/name) for name in NEW_SOURCE_NAMES}
    need(type(source_pins) is dict and set(source_pins) == added and
         all(name == row.get('path') for name, row in source_pins.items()),
         'complete preparation source inventory required')
    need(type(scope_inventory) is dict and all(name == row.get('path') and
         Path(name).is_relative_to(C) for name, row in scope_inventory.items()),
         'preparation artifacts must stay in their own scope')
    need(document_pin['path'] == str(DOC) and
         integer(document_pin['size_bytes']) >= DOC_BASE_BYTES,
         'old document allocation cannot shrink')
    source = sum(integer(row['size_bytes']) for row in source_pins.values())
    artifacts = sum(integer(row['size_bytes']) for row in scope_inventory.values())
    growth = document_pin['size_bytes'] - DOC_BASE_BYTES
    current = source + artifacts + growth + integer(temporary_bytes) + integer(open_unlinked_bytes)
    exempt = binary_exemptions(scope_inventory, {} if binary_registry is None else binary_registry)
    source_current = current-exempt
    projected = current + integer(prospective_bytes)
    source_projected = source_current+prospective_bytes
    need(projected < PHYSICAL_POOL_BYTES, 'complete new physical pool reaches 16 MiB')
    need(source_projected < SOURCE_POOL_BYTES, 'complete new source/evidence pool reaches 4 MiB')
    return dict(current_bytes=current, projected_bytes=projected,
                prospective_bytes=prospective_bytes, remaining_bytes=POOL_BYTES-projected,
                source_bytes=source, scope_bytes=artifacts, document_growth_bytes=growth,
                temporary_bytes=temporary_bytes, open_unlinked_bytes=open_unlinked_bytes,
                full_pool_bytes=PHYSICAL_POOL_BYTES, full_source_pool_bytes=SOURCE_POOL_BYTES,
                current_source_bytes=source_current, projected_source_bytes=source_projected,
                source_remaining_bytes=SOURCE_POOL_BYTES-source_projected,
                registered_native_binary_bytes=exempt,
                inherited_frozen_pool_bytes=OLD_POOL_BYTES, inherited_pool_reused_bytes=0,
                unknown_files_and_unlinked_fds_charged_as_source=True,
                old_document_revision_retained=True,
                temporary_scope='all linked external temps plus unique open-unlinked files')


def pool_check(prospective_bytes=0, check=lambda: None, *,
               temporary_bytes=0, open_unlinked_bytes=0, binary_registry=None):
    """Include C-linked native files once; caller adds only linked temps outside C.

    The owner must measure its complete process-tree open-unlinked bytes, counting
    each inode once, and provide both totals. This read-only helper does not run
    ps, lsof, a compiler or a probe and does not certify a guessed zero witness.
    """
    sources = {str(ROOT/name): pin(ROOT/name, check) for name in NEW_SOURCE_NAMES}
    return pool_usage(sources, live_inventory(C, binary_registry, check), pin(DOC, check),
                      temporary_bytes=temporary_bytes, open_unlinked_bytes=open_unlinked_bytes,
                      prospective_bytes=prospective_bytes, binary_registry=binary_registry)


def _add_pools(base, values, old_gates, actual_pool_bytes):
    need(integer(actual_pool_bytes) < POOL_BYTES, 'new pool bound')
    result = deepcopy(values)
    total = OLD_POOL_BYTES + PHYSICAL_POOL_BYTES
    source_total = OLD_POOL_BYTES + SOURCE_POOL_BYTES
    for key, delta in zip(FIELDS, (total, source_total, total, -total)):
        result[key] += delta
    passed = previous.gates(result, CAPS)
    passed.update(output=old_gates['output'] is True and
                  result['new_output_actual_bytes']+total < previous.OUTPUT_BOUND,
                  control=old_gates['control'] is True)
    if 'log' in old_gates:
        passed['log'] = old_gates['log'] is True
    return dict(schema='SPOT_GATE_PREPARATION_POOL_RESOURCES_V1',
                status='PREPARATION_MEASURED_NOT_ADMITTED',
                root_paths=list(base['root_paths']), charged_root_count=205,
                scope=str(C), inherited_frozen_scope=str(OLD_C),
                inherited_values=deepcopy(base['values']), values=result,
                gates=passed, budget_blocks=sorted(k for k, ok in passed.items() if not ok),
                reference_caps=dict(CAPS), limits=dict(LIMITS),
                independent_preparation_pool_bytes=PHYSICAL_POOL_BYTES,
                independent_preparation_source_pool_bytes=SOURCE_POOL_BYTES,
                inherited_frozen_pool_bytes=OLD_POOL_BYTES, actual_pool_bytes=actual_pool_bytes,
                inherited_pool_reused_bytes=0, additional_output_reserve_bytes=0,
                free_materialization_credit_for_pools_bytes=0,
                all_old_roots_and_reserves_retained=True,
                old_binding_and_232_source_closure_unchanged=True,
                **dict.fromkeys(NOT_ADMITTED, False))


def projected(base, actual_pool_bytes=0, filesystem_free=None):
    previous.validate_base(base)
    values = deepcopy(base['values'])
    if filesystem_free is not None:
        values[FIELDS[3]] += integer(filesystem_free)-integer(base['filesystem_free_bytes'])
    result = _add_pools(base, values, base['gates'], actual_pool_bytes)
    result.update(historical_roots_rescanned=False, source_pins_checked_here=False,
                  requires_clean_full_report=True)
    return result


def live_projected(base, *, output_bytes, control_bytes, backup_bytes,
                   filesystem_free_bytes, open_unlinked_bytes, log_bytes,
                   actual_pool_bytes=0):
    """Same mutable-role/FS/FD arithmetic as the frozen light collector.

    This is a live boundary adjustment, not a replacement for full root/source
    checks. The old output reserve pays materialization once; neither new pool
    receives another physical credit. Per-role limits remain unchanged.
    """
    previous.validate_base(base)
    for value in (output_bytes, control_bytes, backup_bytes, filesystem_free_bytes,
                  open_unlinked_bytes, log_bytes):
        integer(value)
    old = base['values']
    output_growth = output_bytes-old['future_output_bytes']
    control_growth = control_bytes-old['admission_control_current_bytes']
    backup_growth = backup_bytes-old['backup_current_bytes']
    values = deepcopy(old)
    values.update(future_output_bytes=output_bytes, new_output_actual_bytes=output_bytes,
                  admission_control_current_bytes=control_bytes, backup_current_bytes=backup_bytes)
    values[FIELDS[0]] += open_unlinked_bytes-base['baseline_open_unlinked_bytes']
    values[FIELDS[3]] += (filesystem_free_bytes-base['filesystem_free_bytes']+
                          output_growth+control_growth+backup_growth)
    old_gates = dict(base['gates'], output=output_bytes < previous.OUTPUT_BOUND,
                     control=control_bytes < 3*MIB and backup_bytes < 2*MIB,
                     log=log_bytes < 32*MIB)
    result = _add_pools(base, values, old_gates, actual_pool_bytes)
    result.update(mode='LIVE_OWN_OUTPUT_CONTROL_BACKUP_FD_AND_FREE_ONLY',
                  historical_roots_rescanned=False, source_pins_checked_here=False,
                  filesystem_free_bytes=filesystem_free_bytes, open_unlinked_bytes=open_unlinked_bytes,
                  log_bytes=log_bytes, output_growth_since_full_bytes=output_growth,
                  control_growth_since_full_bytes=control_growth,
                  backup_growth_since_full_bytes=backup_growth)
    return result


def future_build(base, paths=PATHS, caps=PROPOSED):
    """Retain both offline pools and all five complete future build envelopes."""
    current = projected(base)
    need(all(current['gates'].values()), 'preparation gates must pass')
    result = previous.future_build(base, paths=paths, caps=caps)
    result['schema'] = 'SPOT_GATE_PREPARATION_COMPLETE_BUILD_PROPOSAL_V1'
    for key, delta in zip(FIELDS, (PHYSICAL_POOL_BYTES, SOURCE_POOL_BYTES,
                                  PHYSICAL_POOL_BYTES, -PHYSICAL_POOL_BYTES)):
        result['values'][key] += delta
    result['independent_preparation_pool_bytes'] = PHYSICAL_POOL_BYTES
    result['independent_preparation_source_pool_bytes'] = SOURCE_POOL_BYTES
    result['inherited_pool_reused_bytes'] = 0
    result['readonly_host_binding_entry_ready'] = False
    result['proposed_gates'] = previous.gates(result['values'], caps)
    result['old_caps_for_full_build'] = previous.gates(result['values'], CAPS)
    return result


check_future_paths = previous.check_future_paths
