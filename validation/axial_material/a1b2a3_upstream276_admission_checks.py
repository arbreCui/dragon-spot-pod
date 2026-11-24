"""Read-only 276 content/alias admission, separate from historical identities.

This module has no CLI, writer, Host call, process launcher or transport entry.
The owning admission supplies its shared 300 s / 512 MiB checkpoint and installs
the process ban before importing project code. Historical reports are not edited.
"""
from __future__ import annotations

import ast
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import struct
import sys
import types
import zlib

import a1b2a3_identity_recertification as identity
import a1b2a3_axial_alias_contract as contract
import snapshot_control_preflight as xsm

ROOT = Path('${SPOT_ROOT}')
A = ROOT / 'validation/artifacts'
IDENTITY_CONTROL = A / 'a1b2a3-identity-recovery-20261026'
BINDINGS = IDENTITY_CONTROL / 'bindings/BINDINGS.json.gz'
BINDINGS_SHA = '1a9ac09ed0a1a42468967c5fc80cca5327bdfd2af488915c8d980574ea1e12fe'
RAW_BINDINGS = A / 'a1b2a3-rebuilt-preflight-20261021/local_bindings.json'
BOUNDED_RESULT = A / 'a1b2a3-bounded-engineering-20261021/RESULT.json'
BOUNDED_RESULT_SHA = 'af5c475796991876a61680bcb5a5caabf93621982716d6295229333479d84476'
RUNTIME = A / 'a1b2a3-axial-upstream276-runtime-20261024'
BUILDER = ROOT / 'runtime/a1b2a3/upstream276_build.py'
BASE_MANIFEST = ROOT / 'runtime/a1b2a3/source_manifest.json'
INPUT_NAMES = ('plane3_rcon.xsm', 'radial1.bin', 'radial2.bin', 'radial3.bin',
               'basis.xsm', 'axial_track_unmarked.xsm', 'axial_macro.xsm',
               'axial_track.xsm', 'global_rcon.xsm', 'initial_system.xsm')
PROFILE_SOURCES = tuple(ROOT / p for p in (
    'validation/axial_material/a1b2a3_axial_upstream276.py',
    'validation/axial_material/a1b2a3_axial_upstream276_fd.py',
    'validation/axial_material/a1b2a3_axial_upstream276_readback.py',
    'validation/axial_material/test_a1b2a3_axial_upstream276_host.py',
    'validation/axial_material/test_a1b2a3_axial_upstream276.py',
    'validation/axial_material/run_a1b2a3_upstream276_tests.py',
    'runtime/a1b2a3/upstream276_build.py', 'runtime/a1b2a3/upstream276_logger.f90',
    'runtime/a1b2a3/test_upstream276_build.py'))
TYPED_UNITS = ('identity', 'BoundedFDBytes', '_open_xsm', 'chars', 'read_record')
need = identity.need


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def read_bytes(pin, checkpoint, limit=16 * 2**20):
    """Read one bounded metadata/source file through its authenticated open FD."""
    identity._pin(pin)
    need(pin['size_bytes'] < limit, 'metadata/source size bound')
    path = Path(pin['path'])
    identity._no_links(path)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        need(identity._identity(os.fstat(stream.fileno())) == pin['identity'], 'opened identity changed')
        chunks, count, digest = [], 0, hashlib.sha256()
        while block := stream.read(2**20):
            checkpoint()
            count += len(block)
            need(count < limit and count <= pin['size_bytes'], 'read extent changed')
            chunks.append(block); digest.update(block)
        need(identity._identity(os.fstat(stream.fileno())) == pin['identity'], 'FD changed at EOF')
    identity._no_links(path)
    need(identity._identity(path.lstat()) == pin['identity'] and count == pin['size_bytes'] and
         digest.hexdigest() == pin['sha256'], 'pinned bytes changed')
    checkpoint()
    return b''.join(chunks)


def json_bytes(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'duplicate metadata key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(identity.Refusal('nonfinite metadata')))


def read_bindings(checkpoint):
    pin = identity.stable_current_pin(BINDINGS, checkpoint=checkpoint)
    need(pin['sha256'] == BINDINGS_SHA, 'fixed current bindings changed')
    decoder = zlib.decompressobj(31)
    raw = decoder.decompress(read_bytes(pin, checkpoint), 64 * 2**20)
    need(len(raw) < 64 * 2**20 and decoder.eof and not decoder.unused_data and
         not decoder.unconsumed_tail, 'bindings gzip member/extent')
    return pin, json_bytes(raw)


class CurrentResolver:
    """A current reference never overwrites the authentic historical reference.

    This content gate deliberately does not relocate any missing path: all its
    required runtime/input/source objects must be present. The separate history
    gate handles the six exact durable recoveries and nine unresolved records.
    """
    def __init__(self, document, checkpoint):
        need(callable(checkpoint), 'shared checkpoint required')
        self.checkpoint, self.required, self.sources, self.rows = checkpoint, {}, {}, {}
        need(document['schema'] == 'A1B2A3_CURRENT_READONLY_BINDINGS_V1' and
             document['status'] == 'PASS_CURRENT_READONLY_BINDINGS', 'current binding schema/status')
        for key in ('old_host_verified', 'old_full_history_reproduced',
                    'scientific_acceptance', 'transport_authorized', 'original_files_written'):
            need(document[key] is False, 'binding qualification changed')
        for row in document['bindings']:
            old, current = row['historical_pin'], row['current_pin']
            tool = old['path'] in identity.APPROVED_SYSTEM_TOOLS
            identity._pin(old, allow_tool_hardlink=tool)
            identity._pin(current, allow_tool_hardlink=tool)
            need(old['path'] == current['path'] and old['sha256'] == current['sha256'] and
                 old['size_bytes'] == current['size_bytes'] and
                 old['identity'][1:] == current['identity'][1:], 'invalid same-path identity transition')
            need(row['kind'] == ('unchanged' if old == current else 'device_only_transition') and
                 row['historical_identity_rewritten'] is False and
                 row['original_host_verified'] is False and row['scientific_acceptance'] is False,
                 'invalid binding row')
            need(old['path'] not in self.rows, 'duplicate current binding')
            self.rows[old['path']] = row
        temporary = document['historical_temporary_recovery']
        need(temporary['status'] == 'PARTIAL' and temporary['historical_count'] == 15 and
             temporary['recovered_count'] == 6 and temporary['unresolved_count'] == 9 and
             len(temporary['rows']) == 15, 'historical gap scope changed')
        self.missing = {r['original_pin']['path'] for r in temporary['rows']}
        need(len(self.missing) == 15, 'duplicate historical gap')

    def add(self, path, *, source=False, content=None):
        name = str(path)
        need(name not in self.missing, 'missing historical object is required by admission')
        row = self.rows.get(name)
        tool = name in identity.APPROVED_SYSTEM_TOOLS
        current = identity.stable_current_pin(name, checkpoint=self.checkpoint, allow_tool_hardlink=tool)
        if row is not None:
            need(current == row['current_pin'], 'current binding changed; fresh recertification required')
        if content is not None:
            need(content['path'] == name and current['size_bytes'] == content['size_bytes'] and
                 current['sha256'] == content['sha256'], 'authenticated content changed')
        prior = self.required.setdefault(name, current)
        need(prior == current, 'file changed during evidence collection')
        if source:
            self.sources[name] = current
        return current

    def resolve(self, historical, *, source=False):
        name = historical['path']
        need(name in self.rows, 'historical pin is outside authenticated current bindings')
        old = self.rows[name]['historical_pin']
        identity._pin(historical, allow_tool_hardlink=name in identity.APPROVED_SYSTEM_TOOLS)
        need(old['sha256'] == historical['sha256'] and old['size_bytes'] == historical['size_bytes'] and
             old['identity'][1:] == historical['identity'][1:], 'historical identity/content conflict')
        return self.add(name, source=source)

    def document(self, path, sha=None):
        need(str(path) in self.rows, 'metadata not covered by current bindings')
        pin = self.add(path)
        need(sha is None or pin['sha256'] == sha, 'fixed metadata SHA changed')
        return json_bytes(read_bytes(pin, self.checkpoint))


def input_evidence(result, resolver):
    inputs = result['successful_output_pins']
    need(set(inputs) == set(INPUT_NAMES), 'exact ten reused inputs required')
    need(result['completed_stages'] == ['train', 'rank', 'white_tracking', 'make_route_contract', 'initial'] and
         result['status'] == 'STOPPED_NO_RETRY' and result['stopped_stage'] == 'axial',
         'completed predecessor initialization required')
    current = {}
    for name in INPUT_NAMES:
        resolver.checkpoint()
        historical = inputs[name]
        need(historical['path'] == str(BOUNDED_RESULT.parent / 'context' / name) and
             result['output_pins'][historical['path']] == historical, 'input role/output reference differs')
        current[name] = resolver.resolve(historical)
    return current


def typed_reader(source, source_pin, checkpoint):
    """Extract unchanged read-only definitions into a NEW explicit namespace.

    Never import the historical module (whose top level prepends ${HOME}),
    never assign its READ_CHECK, and never patch any existing function/global.
    The full source is pinned; each extracted AST node is unmodified.
    """
    need(hashlib.sha256(source).hexdigest() == source_pin['sha256'] and
         len(source) == source_pin['size_bytes'], 'typed reader source mismatch')
    tree = ast.parse(source, filename=source_pin['path'])
    selected = []
    for name in TYPED_UNITS:
        matches = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == name]
        need(len(matches) == 1, 'typed reader definition missing/duplicate: ' + name)
        selected.append(matches[0])
    namespace = dict(__name__='a1b2a3_admission_typed_reader', __file__=source_pin['path'],
        Path=Path, contextlib=contextlib, os=os, stat=stat, struct=struct,
        _XSM=xsm._XSM, MAX_READ_BYTES=2**20, READ_CHECK=checkpoint)
    extracted = ast.Module(body=selected, type_ignores=[])
    exec(compile(extracted, source_pin['path'], 'exec'), namespace)
    return types.SimpleNamespace(**namespace), dict(source_pin=source_pin,
        selected_definitions=list(TYPED_UNITS), definitions_unmodified=True,
        selected_ast_sha256=hashlib.sha256(ast.dump(extracted, include_attributes=False).encode()).hexdigest(),
        private_namespace=True, historical_module_imported=False, original_globals_modified=False)


def typed_links(reader, system_path):
    with reader._open_xsm(system_path) as data:
        reader.chars(data, data.root, 'SIGNATURE', 'L_PIJ')
        reader.chars(data, data.root, 'SPOT-BTYPE', 'POD-FIXED')
        links = {}
        for name in contract.LINKS:
            need(data.root[name][1:] == (3, 3), 'typed twelve-character system link: ' + name)
            raw = reader.read_record(data, data.root, name)
            text = raw.decode('ascii').rstrip(' ')
            need(raw == text.ljust(12).encode('ascii'), 'canonical padded system link')
            links[name] = text
    return links


def alias_evidence(raw_bindings, inputs, resolver):
    original = resolver.resolve(raw_bindings['prepared_inputs']['axial.x2m']['prepared'])
    initial = resolver.resolve(raw_bindings['prepared_inputs']['initial.x2m']['prepared'])
    need(initial['sha256'] == contract.ORIGINAL_INITIAL_SHA, 'sealed initial deck changed')
    corrected = contract.derive_bytes(read_bytes(original, resolver.checkpoint))
    old_reader = raw_bindings['successor_source']['complete_B_engineering_context_readback.UNREADY.py']
    reader_pin = resolver.resolve(old_reader, source=True)
    reader, proof = typed_reader(read_bytes(reader_pin, resolver.checkpoint), reader_pin, resolver.checkpoint)
    system = inputs['initial_system.xsm']
    links = typed_links(reader, system['path'])
    names = contract.parse_contract(read_bytes(initial, resolver.checkpoint).decode('ascii'),
                                    corrected.decode('ascii'), links)
    need(resolver.add(system['path']) == system, 'initial system changed during typed traversal')
    return dict(status='PASS_CURRENT_ALIAS_CONTENT_CONTRACT', original_deck_pin=original,
        initial_deck_pin=initial, initial_system_pin=system, corrected_deck_ascii=corrected.decode('ascii'),
        corrected_deck_sha256=hashlib.sha256(corrected).hexdigest(), identifier_changes=8,
        numerical_parameters_and_paths_unchanged=True, cross_stage_names=names, typed_reader=proof,
        raw_bindings_rewritten=False, old_contract_validate_called=False, native_started=False)


def candidate_evidence(resolver):
    candidate = resolver.document(RUNTIME / 'candidate_manifest.json')
    provenance = candidate['provenance_pins']
    expected = dict(upstream276_builder=BUILDER, base_builder=BUILDER.with_name('build.py'),
        base_manifest=BASE_MANIFEST, logger=BUILDER.with_name('upstream276_logger.f90'),
        previous_logger=BUILDER.with_name('upstream279_logger.f90'),
        previous_builder=BUILDER.with_name('upstream279_build.py'))
    need(set(provenance) == set(expected), 'candidate provenance roles changed')
    for role, path in expected.items():
        resolver.add(path, source=path.suffix in ('.py', '.f90'), content=provenance[role])
    manifest = json_bytes(read_bytes(resolver.add(BASE_MANIFEST), resolver.checkpoint))
    need(len(manifest['sources']) == 1483 and len(manifest['dragon_link_order']) == 71,
         'complete original build closure required')
    for row in manifest['sources']:
        resolver.checkpoint()
        relative = Path(row['path'])
        need(not relative.is_absolute() and '..' not in relative.parts, 'unsafe manifest source')
        resolver.add(ROOT / relative, source=True,
                     content=dict(path=str(ROOT / relative), sha256=row['sha256'], size_bytes=row['size_bytes']))
    need(len({r['path'] for r in manifest['sources']}) == 1474, 'unique build source scope changed')
    expected_files = set(candidate['runtime_files']) | set(candidate['evidence_files']) | {'candidate_manifest.json'}
    need(len(expected_files) == 133, '133 candidate files required')
    runtime_pins = {}
    for relative in sorted(expected_files):
        resolver.checkpoint()
        rel = Path(relative)
        need(not rel.is_absolute() and '..' not in rel.parts, 'unsafe candidate path')
        row = candidate['runtime_files'].get(relative, candidate['evidence_files'].get(relative))
        runtime_pins[relative] = resolver.add(RUNTIME / rel, content=row)
    # The retained builder performs its entire original validation, including
    # all 1483 source rows, link order, source erasure and all 117 build receipts.
    spec = importlib.util.spec_from_file_location('a1b2a3_admission276_builder', BUILDER)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    resolver.checkpoint()
    validated = builder.validate_candidate(RUNTIME)
    resolver.checkpoint()
    need(validated == candidate, 'candidate changed during original validation')
    proof = candidate['source_derivation']
    need(len(proof) == 5 and sum(row['inserted_calls'] for row in proof.values()) == 153 and
         all(row['erased_insertions_exact_original'] is True and
             row['erased_new_insertions_exact_previous'] is True for row in proof.values()),
         '153 CALL / five-source original and predecessor erasure proof')
    old_logger = read_bytes(resolver.add(expected['previous_logger'], source=True), resolver.checkpoint)
    logger = read_bytes(resolver.add(expected['logger'], source=True), resolver.checkpoint)
    need(logger.startswith(old_logger), 'old fifteen-stream byte prefix changed')
    report = resolver.document(RUNTIME / 'build_report.json')
    need(len(report['commands']) == 117, '117 build command closure required')
    return dict(status='PASS_RETAINED_CANDIDATE_CONTENT', runtime_pins=runtime_pins,
        source_rows=1483, unique_source_files=1474, candidate_files=133, commands=117,
        inserted_calls=153, changed_sources=5, original_builder_validate_candidate_called=True,
        preceding_fifteen_stream_byte_prefix_exact=True, all_erasure_proofs=True,
        source_derivation_sha256=hashlib.sha256(canonical(proof)).hexdigest(), native_started=False)


def collect_evidence(checkpoint):
    """Return deterministic facts/pins; never write C or perform Host admission."""
    need(callable(checkpoint), 'owning shared budget checkpoint required')
    checkpoint()
    binding_pin, document = read_bindings(checkpoint)
    resolver = CurrentResolver(document, checkpoint)
    resolver.required[binding_pin['path']] = binding_pin
    raw_bindings = resolver.document(RAW_BINDINGS, contract.BINDING_SHA)
    raw_digest = hashlib.sha256(canonical(raw_bindings)).hexdigest()
    result = resolver.document(BOUNDED_RESULT, BOUNDED_RESULT_SHA)
    inputs = input_evidence(result, resolver)
    del result
    alias = alias_evidence(raw_bindings, inputs, resolver)
    need(hashlib.sha256(canonical(raw_bindings)).hexdigest() == raw_digest, 'raw bindings were modified')
    candidate = candidate_evidence(resolver)
    for path in PROFILE_SOURCES:
        resolver.add(path, source=True)
    # Explicitly account the imported code closure without importing any Host.
    paths = {Path(__file__), Path(identity.__file__), Path(contract.__file__), Path(xsm.__file__)}
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if path and Path(path).is_relative_to(ROOT) and Path(path).suffix == '.py':
            paths.add(Path(path))
    for path in sorted(paths):
        resolver.add(path, source=True)
    for name, pin in sorted(resolver.required.items()):
        checkpoint()
        need(resolver.add(name) == pin, 'required file changed before completion')
    need(not (set(resolver.required) & resolver.missing), 'unresolved history required by current admission')
    return dict(schema='A1B2A3_UPSTREAM276_CURRENT_CONTENT_CHECKS_V1',
        status='PASS_CURRENT_INPUT_CANDIDATE_ALIAS_CONTENT', current_bindings_pin=binding_pin,
        required_pins=dict(sorted(resolver.required.items())), source_pins=dict(sorted(resolver.sources.items())),
        input_pins=inputs, alias_contract=alias, candidate=candidate,
        raw_bindings_sha256=contract.BINDING_SHA, raw_bindings_rewritten=False,
        historical_gap_count=9, historical_recovered_count=6, missing_paths_required=False,
        old_full_history_reproduced=False, old_host_verified=False,
        transport_authorized=False, scientific_acceptance=False, native_started=False)
