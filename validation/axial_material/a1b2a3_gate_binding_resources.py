"""Current Host-binding accounting within the already reserved 210-root scope.

The 243 build sources and historical build receipt are immutable. Four explicit
binding sources use the existing external 1 MiB envelope. Documentation is an
updatable record: old revisions are checked in their archives, never substituted
for a current runtime dependency. This module does not admit a build or transport.
"""
from __future__ import annotations

import gzip
import hashlib
import os
from pathlib import Path
import resource
import shutil
import sys
import tarfile
import threading
import time

import a1b2a3_gate_build_preparation as build

ROOT, C, BACKUP = build.ROOT, build.C, build.BACKUP
CAPS, LIMITS = dict(build.CAPS), dict(build.LIMITS)
P = build.proposal.C
DOC = build.proposal.DOC
MIB = 2**20
SCHEMA = 'SPOT_GATE_HOST_BINDING_RESOURCES_V1'
SOURCE_COUNT = 247
EXTERNAL_BYTES = MIB
FINAL_RESERVE_BYTES = 128*1024
NEW_SOURCE_NAMES = tuple('validation/axial_material/'+name+'.py' for name in (
    'a1b2a3_gate_binding', 'test_a1b2a3_gate_binding',
    'a1b2a3_gate_binding_resources', 'test_a1b2a3_gate_binding_resources'))
OLD_SOURCE_SHA = '4448a6ed2412a656738962ad37f2acb49386e82fd8fd3f3d143197524e0be6d7'
CLOSEOUT_SHA = 'b14c86843c2710b3baa7991969684e8630f3a2aa005e0b815d3cf19243a95eaf'
BASELINE_SHA = '07c1fd692fe10049cf445376d0deb8c1774993f373af1709d19d16af8493d88b'
P_FINAL_SHA = 'd2fe8bd755d6880a499710ba223d5cdc1eebd36703956bb1076eca86ff141f8c'
P_RETENTION_SHA = '224545c71465388726c2c22b53e803affdb759ad1c9948827454635536aba7d2'
need, exact, pin, read, verify = build.need, build.exact, build.pin, build.read, build.verify
digest, integer = build.digest, build.integer


def archive_document(archive_pin, expected, check=lambda: None):
    """Stream a single original document member, without filesystem extraction."""
    verify(archive_pin, check)
    wanted = str(DOC.relative_to(ROOT))
    matches, total = [], 0
    with tarfile.open(archive_pin['path'], mode='r|xz') as archive:
        for member in archive:
            check()
            total += member.size
            need(total < 128*MIB, 'bounded retained archive')
            if member.name not in (wanted, str(DOC), str(DOC).lstrip('/')):
                continue
            need(member.isfile() and member.size == expected['size_bytes'] < MIB,
                 'one ordinary bounded document member')
            h, size = hashlib.sha256(), 0
            with archive.extractfile(member) as stream:
                while chunk := stream.read(65536):
                    check(); h.update(chunk); size += len(chunk)
            matches.append(dict(size_bytes=size, sha256=h.hexdigest()))
    need(matches == [dict(size_bytes=expected['size_bytes'], sha256=expected['sha256'])],
         'archived document original bytes differ or are duplicated')
    verify(archive_pin, check)
    return matches[0]


def validate_source_shape(original, sources):
    added = {str(ROOT/name) for name in NEW_SOURCE_NAMES}
    need(len(original) == 243 and digest(original) == OLD_SOURCE_SHA and
         len(added) == 4 and not added.intersection(original) and
         set(sources) == set(original) | added and len(sources) == SOURCE_COUNT and
         all(exact(sources[name], row) for name, row in original.items()),
         'exact frozen 243 plus four explicit binding sources')
    need(all(name == row.get('path') for name, row in sources.items()) and
         all(Path(name).suffix == '.py' for name in added), 'source path/type differs')
    need(sum(integer(sources[name]['size_bytes']) for name in added) < EXTERNAL_BYTES,
         'existing external implementation envelope reached')
    return sources


def validate_source_union(original, sources, *, modules=None):
    validate_source_shape(original, sources)
    for module in tuple(sys.modules.values()) if modules is None else modules:
        name = getattr(module, '__file__', None)
        if name:
            path = Path(name).absolute()
            if path.is_relative_to(ROOT) and path.suffix == '.py':
                need(str(path) in sources, 'undeclared current project import: '+str(path))
    return sources


def validate_closeout_terminal(tool, report, report_pin):
    """The actual build closeout uses three named pins, not report_pin."""
    end = build.legacy.terminal(tool)
    need(exact(end, build.legacy.frozen.old.decode(tool['calls'][-1]['output'].strip().encode())) and
         end.get('status') == report.get('status') ==
         'PASS_COMPLETE_BUILD_CANDIDATE_AND_BACKUP_NO_TRANSPORT' and
         exact(end.get('closeout_pin'), report_pin) and end.get('transport_started') is False,
         'actual closeout terminal identity differs')
    for key, path in (
        ('closeout_retention_pin', BACKUP/'CLOSEOUT_RETENTION.json.gz'),
        ('closeout_archive_pin', BACKUP/'CLOSEOUT_SUPPLEMENT_20261101.tar.xz')):
        need(type(end.get(key)) is dict and end[key].get('path') == str(path),
             'actual closeout retention/archive identity missing')
    build.validate_budget(end['budget']); build.validate_budget(report['budget'])
    need(end['budget']['elapsed_seconds'] >= report['budget']['elapsed_seconds'] and
         end['budget']['peak_rss_bytes'] >= report['budget']['peak_rss_bytes'],
         'closed terminal must cover closeout publication')
    return end


def frozen_evidence(check=lambda: None):
    """Validate immutable build provenance with archived, not current, old DOC."""
    pins = {}
    def doc(path, expected=None, sha=None):
        value, observed = read(path, check)
        need(expected is None or exact(observed, expected), 'frozen evidence pin differs')
        need(sha is None or observed['sha256'] == sha, 'frozen evidence SHA differs')
        pins[observed['path']] = observed
        return value, observed
    closeout, closeout_pin = doc(C/'CLOSEOUT.json.gz', sha=CLOSEOUT_SHA)
    closed_tool, _ = doc(C/'CLOSEOUT_TOOL_RETURN.json')
    end = validate_closeout_terminal(closed_tool, closeout, closeout_pin)
    doc(end['closeout_retention_pin']['path'], end['closeout_retention_pin'])
    verify(end['closeout_archive_pin'], check)
    pins[end['closeout_archive_pin']['path']] = end['closeout_archive_pin']
    baseline, bp = doc(build.BASELINE, closeout['original_baseline_pin'], BASELINE_SHA)
    need(baseline['schema'] == build.BASELINE_SCHEMA and baseline['status'] == build.BASELINE_STATUS and
         baseline['source_closure_sha256'] == digest(baseline['source_pins']) == OLD_SOURCE_SHA and
         len(baseline['source_pins']) == 243 and
         baseline['full_report_sha256'] == digest(baseline['full_report']) and
         exact(baseline['root_paths'], baseline['full_report']['root_paths']) and
         set(baseline['root_snapshot']) == set(baseline['root_paths']) and len(baseline['root_paths']) == 205,
         'immutable complete build baseline')
    build.complete_roots(baseline['root_paths'])
    clean, cp = doc(C/'CLEAN_205_RESOURCES.json.gz', baseline['clean_report_pin'])
    clean_tool, _ = doc(C/'CLEAN_205_RESOURCES_TOOL_RETURN.json', baseline['clean_tool_pin'])
    need(exact(clean, baseline['full_report']), 'original clean-226 report bytes changed')
    build.validate_clean_audit(clean, cp, clean_tool, baseline['owner_started'])
    auth, _ = doc(C/'RESOURCE_AUTHORIZATION.json.gz', baseline['authorization_pin'])
    build.validate_authorization(auth)
    tools, aliases = build.tools_now(check)
    need(exact(tools, baseline['tool_pins']) and exact(aliases, baseline['tool_aliases']) and
         exact(build.environment(), baseline['environment']), 'original tools/Host changed')
    for expected in baseline['source_pins'].values():
        verify(expected, check)
    retained, _ = doc(BACKUP/'RETENTION.json.gz', closeout['backup_retention_pin'])
    update, up = doc(C/'DOCUMENT_UPDATE.json.gz', retained['document_update_pin'])
    update_tool, _ = doc(C/'DOCUMENT_UPDATE_TOOL_RETURN.json')
    document_end = build.strict_terminal(update_tool, up, 'PASS_DOCUMENT_UPDATED_AFTER_CANDIDATE_READONLY')
    build.validate_budget(update['budget']); build.validate_budget(document_end['budget'])
    old_doc, new_doc = baseline['document_pin'], update['document_pin']
    need(update.get('baseline_document_is_historical') is True and
         exact(old_doc, update['previous_document_pin']) and
         exact(old_doc, retained['historical_baseline_document_pin']) and
         exact(old_doc, closeout['historical_document_pin']) and
         exact(new_doc, retained['current_document_pin']) and
         exact(new_doc, closeout['current_document_pin']) and
         exact(document_end['document_pin'], new_doc) and
         update['document_growth_bytes'] == new_doc['size_bytes']-old_doc['size_bytes'] >= 0 and
         document_end['budget']['elapsed_seconds'] >= update['budget']['elapsed_seconds'] and
         document_end['budget']['peak_rss_bytes'] >= update['budget']['peak_rss_bytes'],
         'actual document transition and original archival identities')
    previous, _ = doc(P/'RETENTION.json.gz', sha=P_RETENTION_SHA)
    need(exact(previous['document_pin'], old_doc) and
         previous['status'] == 'PASS_FULL_ARCHIVE_BYTE_RESTORE' and
         retained['status'] == 'PASS_ALL_ORIGINAL_BYTES_RESTORED' and
         retained['all_original_bytes_verified'] is True and
         exact(retained['archive_pin'], closeout['main_archive_pin']), 'both restored document archives')
    archive_document(previous['archive_pin'], old_doc, check)
    archive_document(retained['archive_pin'], new_doc, check)
    for expected in (previous['archive_pin'], retained['archive_pin']):
        pins[expected['path']] = expected
    for field in ('actual_candidate_readonly_pin', 'actual_candidate_tool_pin'):
        doc(closeout[field]['path'], closeout[field])
    current_doc = pin(DOC, check)
    need(current_doc['size_bytes'] >= new_doc['size_bytes'], 'document reservation cannot shrink')
    return dict(baseline=baseline, baseline_pin=bp, original_source_pins=baseline['source_pins'],
                evidence_pins=pins, current_document_pin=current_doc,
                historical_document=dict(baseline_pin=old_doc, build_closeout_pin=new_doc,
                    baseline_archive_pin=previous['archive_pin'], closeout_archive_pin=retained['archive_pin'],
                    both_original_versions_verified=True, current_document_is_runtime_dependency=False))


def current_sources(check=lambda: None):
    frozen = frozen_evidence(check)
    original = frozen['original_source_pins']
    sources = dict(original)
    for name in NEW_SOURCE_NAMES:
        sources[str(ROOT/name)] = pin(ROOT/name, check)
    return validate_source_union(original, sources)


def sealed_binary_registry(check=lambda: None):
    """The closed 243-source audit authenticated these 64 old native products."""
    report, rp = read(P/'FINAL_READONLY_001.json.gz', check)
    need(rp['sha256'] == P_FINAL_SHA and report['source_closure_sha256'] == OLD_SOURCE_SHA,
         'sealed native product audit changed')
    tool, tp = read(P/'FINAL_READONLY_001_TOOL_RETURN.json', check)
    end = build.strict_terminal(tool, rp, 'PASS_GATE_NATIVE_AND_BUILD_CANDIDATE_READONLY')
    build.legacy.validate_budget(end['budget'])
    rows = report['retained_native_binary_registry']
    need(type(rows) is dict and len(rows) == 64, 'complete retained native registry')
    for name, row in rows.items():
        need(Path(name).is_relative_to(P) and set(row) == {'pin', 'kind'} and
             exact(pin(name, check), row['pin']) and
             build.proposal.binary_header_kind(build.proposal.read_binary_header(name),
                 row['pin']['size_bytes']) == row['kind'], 'sealed binary bytes/header changed')
    return rows, {rp['path']: rp, tp['path']: tp}


def forecast(baseline, usage, current_free, current_fd):
    build.validate_usage(usage)
    return build.project_budget(dict(baseline, current_free_bytes=integer(current_free),
        current_open_unlinked_bytes=integer(current_fd)), usage)


def full_resources(check=lambda: None, *, owner_started):
    """Childless fresh 210-root audit; no old dynamic source checker is called."""
    build.owner_clock(owner_started)
    frozen = frozen_evidence(check)
    baseline = frozen['baseline']
    original = frozen['original_source_pins']
    sources = dict(original)
    for name in NEW_SOURCE_NAMES:
        sources[str(ROOT/name)] = pin(ROOT/name, check)
    validate_source_union(original, sources)
    snapshot = build.scan_retained_roots(baseline['root_paths'], check)
    need(exact(snapshot, baseline['root_snapshot']), 'any historical 205-root mutation is refused')
    registry, native_pins = sealed_binary_registry(check)
    fd = build.execution.owned_open_unlinked([os.getpid()], check)
    need(type(fd) is dict and type(fd.get('bytes')) is int, 'actual complete own FD measurement')
    pool = build.proposal.pool_check(check=check, open_unlinked_bytes=fd['bytes'], binary_registry=registry)
    usage = build.scan_roles(check)
    free = shutil.disk_usage(ROOT).free
    projected = forecast(baseline, usage, free, fd['bytes'])
    need(all(projected['gates'].values()), 'complete current resource gates refused')
    for expected in sources.values():
        verify(expected, check)
    validate_source_union(original, sources)
    need(exact(usage, build.scan_roles(check)) and
         exact(pin(DOC, check), frozen['current_document_pin']), 'current boundary changed during read')
    need(exact(snapshot, build.scan_retained_roots(baseline['root_paths'], check)),
         'historical root boundary changed during read')
    check()
    factor = 1 if sys.platform == 'darwin' else 1024
    budget = dict(elapsed_seconds=time.monotonic()-owner_started,
        peak_rss_bytes=factor*(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss+
                              resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss),
        wall_cap_seconds=300, work_cap_seconds=290, rss_cap_bytes=512*MIB,
        threads=1, finalization_only=False)
    build.validate_budget(budget)
    need(threading.active_count() == 1, 'single-thread read-only resource audit')
    result = dict(schema=SCHEMA, status='PASS_GATE_BINDING_RESOURCES_READONLY', owner_started=owner_started,
        caps=dict(CAPS), limits=dict(LIMITS), baseline_pin=frozen['baseline_pin'],
        original_source_pins=original, source_pins=sources, source_closure_sha256=digest(sources),
        historical_root_paths=baseline['root_paths'], root_paths=build.complete_roots(baseline['root_paths']),
        historical_root_snapshot_sha256=digest(snapshot), baseline_full_report=baseline['full_report'],
        role_usage=usage, current_free_bytes=free, current_open_unlinked_bytes=fd['bytes'],
        fd_observation=fd, forecast=projected, gates=projected['gates'], preparation_pool=pool,
        current_document_pin=frozen['current_document_pin'], historical_document=frozen['historical_document'],
        evidence_pins={**frozen['evidence_pins'], **native_pins},
        external_source_bytes=sum(sources[str(ROOT/n)]['size_bytes'] for n in NEW_SOURCE_NAMES),
        external_reserved_bytes=EXTERNAL_BYTES, external_added_reserve_bytes=0,
        all_210_roots_scanned=True, all_existing_reserves_retained=True,
        new_root_count=0, transport_started=False, initialization_started=False,
        production_build_started=False, execution_admitted=False, budget=budget)
    return validate_resources(result, source_pins=sources)


def validate_resources(report, source_pins=None):
    """Pure arithmetic/structure verification of a saved full audit."""
    need(report.get('schema') == SCHEMA and report.get('status') == 'PASS_GATE_BINDING_RESOURCES_READONLY' and
         exact(report.get('caps'), CAPS) and exact(report.get('limits'), LIMITS), 'current binding resource scope')
    sources = report['source_pins']; original = report['original_source_pins']
    # The report is self-contained; dynamic imports are checked by the live collector.
    validate_source_shape(original, sources)
    need(source_pins is None or exact(sources, source_pins), 'binding and resource sources differ')
    need(report['source_closure_sha256'] == digest(sources) and
         report['baseline_pin']['sha256'] == BASELINE_SHA and
         exact(report['historical_root_paths'], report['baseline_full_report']['root_paths']) and
         exact(report['root_paths'], build.complete_roots(report['historical_root_paths'])) and
         report['all_210_roots_scanned'] is True and report['all_existing_reserves_retained'] is True and
         type(report['new_root_count']) is int and report['new_root_count'] == 0,
         'complete conserved root/source declaration')
    need(type(report['fd_observation']) is dict and
         type(report['fd_observation'].get('bytes')) is int and
         report['fd_observation']['bytes'] == integer(report['current_open_unlinked_bytes']),
         'actual FD measurement and forecast differ')
    expected = forecast(dict(full_report=report['baseline_full_report']), report['role_usage'],
                        report['current_free_bytes'], report['current_open_unlinked_bytes'])
    need(exact(report['forecast'], expected) and exact(report['gates'], expected['gates']) and
         all(expected['gates'].values()), 'complete forecast differs or refuses')
    added = sum(sources[str(ROOT/n)]['size_bytes'] for n in NEW_SOURCE_NAMES)
    need(report['external_source_bytes'] == added < EXTERNAL_BYTES and
         report['external_reserved_bytes'] == EXTERNAL_BYTES and report['external_added_reserve_bytes'] == 0,
         'new sources consume only the original external envelope')
    pool = report['preparation_pool']
    need(pool['full_pool_bytes'] == 16*MIB and pool['full_source_pool_bytes'] == 4*MIB and
         0 <= integer(pool['current_source_bytes']) <= integer(pool['current_bytes']) < 16*MIB and
         pool['current_source_bytes'] < 4*MIB and
         pool['current_bytes']-pool['registered_native_binary_bytes'] == pool['current_source_bytes'] and
         pool['document_growth_bytes'] == report['current_document_pin']['size_bytes']-build.proposal.DOC_BASE_BYTES,
         'complete preparation pool and current document growth')
    need(report['historical_document']['both_original_versions_verified'] is True and
         report['historical_document']['current_document_is_runtime_dependency'] is False and
         report['current_document_pin']['path'] == str(DOC) and
         report['current_document_pin']['size_bytes'] >=
         report['historical_document']['build_closeout_pin']['size_bytes'],
         'archived document versions must not become runtime live dependencies')
    need(all(report.get(k) is False for k in ('transport_started', 'initialization_started',
         'production_build_started', 'execution_admitted')), 'read-only binding accounting only')
    build.validate_budget(report['budget'])
    return report


def publish(path, value, check=lambda: None):
    path = Path(path)
    need(path.parent == C and (path.name == 'HOST_BINDING.json.gz' or
         path.name.startswith('HOST_BINDING_')), 'flat new Host-binding evidence only')
    return build.publish(path, value, check)
