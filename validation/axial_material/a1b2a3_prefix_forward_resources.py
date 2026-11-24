"""Explicit non-Python source accounting for the offline native candidate.

The frozen Python-only collector is preserved. Every new native source outside
the 182 roots is added once to physical, source and history payload. Work and
evidence live inside the already fully reserved 128 MiB output envelope.
This adapter never authorizes a full runtime build or a transport execution.
"""
from pathlib import Path
import stat

GENERATED_SOURCE_BOUND = 1024*1024
SOURCE_EVIDENCE_BOUND = 1536*1024
CANDIDATE_EVIDENCE_BOUND = SOURCE_EVIDENCE_BOUND
EVIDENCE_PREFIXES = ('PREFIX_FORWARD_NATIVE_', 'PREFIX_FORWARD_CANDIDATE_')


def envelope_usage(work=None, *, products=None, open_unlinked_bytes=0):
    from a1b2a3_prefix_execution_resources import OUT, need
    from a1b2a3_prefix_forward_runner import strict_bytes, strict_pin
    evidence = 0
    for path in OUT.iterdir():
        if path.name.startswith(EVIDENCE_PREFIXES) and not path.name.endswith('_WORK'):
            evidence += strict_bytes(path) if path.is_dir() else strict_pin(path)['size_bytes']
    generated = open_unlinked_bytes
    work_roots={p for p in OUT.iterdir() if p.name.startswith(EVIDENCE_PREFIXES) and p.name.endswith('_WORK')}
    if work is not None and Path(work).exists(): work_roots.add(Path(work))
    for work_root in work_roots:
        for path in work_root.rglob('*'):
            try: info=path.lstat()
            except FileNotFoundError: continue # owned compiler scratch; live unlinked observer covers open FDs
            if stat.S_ISDIR(info.st_mode): continue
            need(stat.S_ISREG(info.st_mode) and info.st_nlink==1, 'ordinary manufactured scratch required')
            if products is not None and path in products:
                expected=products[path]
                need(strict_pin(path)==expected, 'registered binary product changed')
                with path.open('rb') as stream: magic=stream.read(4)
                need(magic in (b'\xcf\xfa\xed\xfe',b'\xce\xfa\xed\xfe',b'\xca\xfe\xba\xbe',b'\x7fELF'),
                     'only verified compiler binary products are exempt from source allowance')
            else:
                generated += info.st_size
    need(evidence+generated < SOURCE_EVIDENCE_BOUND, 'combined candidate source/raw-log/evidence exceeds 1.5MiB')
    need(generated < GENERATED_SOURCE_BOUND, 'manufactured source/raw logs/modules exceed 1MiB source allowance')
    return dict(candidate_evidence_bytes=evidence, generated_source_bytes=generated)


def extend(base, native_pins, *, root):
    from a1b2a3_prefix_execution_resources import gates_for, need, exact, OUT, CONTROL
    need(base['implementation_source_inventory_complete'] is True, 'complete Python closure required')
    roots = [Path(p) for p in base['root_paths']]
    need(len(roots) == 182, 'all 182 historical roots required')
    original = base['new_source_pins']
    extra = {}
    for name, pin in native_pins.items():
        path = Path(name)
        need(name == pin['path'] and path.is_absolute() and path.is_relative_to(root),
             'explicit canonical project native source')
        need(path.suffix in ('.f', '.f90'), 'explicit Fortran input only')
        need(type(pin['size_bytes']) is int and pin['size_bytes'] > 0, 'nonempty source size')
        if name in original:
            need(exact(original[name], pin), 'inherited native source changed')
        else:
            need(not any(path == r or path.is_relative_to(r) for r in roots)
                 and not path.is_relative_to(OUT) and not path.is_relative_to(CONTROL),
                 'native source must be outside charged artifact envelopes')
            extra[name] = pin
    size = sum(p['size_bytes'] for p in extra.values())
    values = dict(base['values'])
    for field in ('projected_fresh_bytes', 'projected_source_bytes', 'projected_history_bytes'):
        values[field] += size
    # Those copies physically consume the reserved output, but also consume the
    # source/evidence allowance. Neither place nor compression makes them free.
    values['projected_source_bytes'] += SOURCE_EVIDENCE_BOUND
    gates = gates_for(values, 'output-present')
    return dict(schema='SPOT_PREFIX_FORWARD_OFFLINE_RESOURCES_V1',
        status='MEASURED_OFFLINE_ONLY', original_python_accounting=base,
        root_paths=base['root_paths'], source_pins={**original, **extra},
        native_input_pins=native_pins, additional_native_source_pins=extra,
        additional_native_source_bytes=size, values=values, gates=gates,
        work_cap_bytes=8*2**20, evidence_cap_bytes=2*2**20,
        generated_source_reserve_bytes=GENERATED_SOURCE_BOUND,
        combined_source_evidence_reserve_bytes=SOURCE_EVIDENCE_BOUND,
        work_source_and_persistent_evidence_share_one_peak_envelope=True,
        candidate_evidence_cap_bytes=CANDIDATE_EVIDENCE_BOUND,
        candidate_evidence_prefixes=list(EVIDENCE_PREFIXES),
        work_and_evidence_inside_existing_output=True,
        all_existing_reserves_retained=True, source_payload_added_once=True,
        existing_native_files_not_subtracted_again_from_measured_free=True,
        complete_runtime_build_budgeted=False, complete_runtime_build_admitted=False,
        future_build_lower_forecast=dict(
            full_export_build_candidate_reserve_bytes=(32+512+96)*2**20,
            full_additional_source_evidence_reserve_bytes=int((32+30.25+2)*2**20),
            fresh_bytes_at_least=values['projected_fresh_bytes']+(32+512+96)*2**20,
            source_bytes_at_least=values['projected_source_bytes']+int((32+30.25+2)*2**20),
            scope='lower forecast only; complete build ledger/new identity still required',
            old_retired_slots_reused=False, admitted=False),
        execution_admitted=False, transport_authorized=False)


def collect(check, *, owner_started, python_sources, native_sources):
    import a1b2a3_prefix_execution as host
    pins = {str(p): host.pin(p, check) for p in native_sources}
    base = host.accounting.collect_evidence(check, owner_started=owner_started,
        extra_sources=python_sources, phase='output-present')
    result = extend(base, pins, root=host.ROOT)
    result['current_candidate_envelopes']=envelope_usage()
    for pin in pins.values(): host.verify(pin, check)
    host.need(all(result['gates'].values()), 'complete offline native resource budget refused')
    return result
