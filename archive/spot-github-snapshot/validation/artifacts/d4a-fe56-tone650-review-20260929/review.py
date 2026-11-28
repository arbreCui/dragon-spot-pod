"""Read-only review of the failed one-shot run; starts no native executable."""
import hashlib
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
RUN = HERE.with_name('d4a-fe56-tone650-run-20260929')
api = runpy.run_path(str(RUN/'run_once.py'), run_name='review_import_only')
sha, verify = api['sha'], api['verify']
manifest = RUN/'result.sha256'
entries = {}
for line in manifest.read_text().splitlines():
    digest, name = line.split(maxsplit=1)
    entries[str(RUN/name)] = digest
verify(entries)
inputs = json.loads((RUN/'inputs.json').read_text())
staged = json.loads((RUN/'staged_inputs.json').read_text())
verify(inputs); verify(staged)
state = json.loads((RUN/'run_status.json').read_text())
assert state['status'] == 'FAILED_NO_RETRY' and state['returncode'] == 1
assert state['elapsed_s_including_cleanup'] < state['total_budget_seconds'] == 900
original = api['decode'](RUN/'import/tape29', True)
returned = api['decode'](RUN/'roundtrip/tape30', True)
api['equal_records'](original, returned)
log = (RUN/'material/material.log').read_text()
modules = re.findall(r'->@BEGIN MODULE\s*:\s*(\S+)', log)
assert modules == ['LIB:'], modules
assert "WRONG HEADER ON XSM FILE 'DLIB_FE56'" in log
assert not (RUN/'material_review.json').exists()
assert not any((RUN/'material'/n).exists() for n in
               ['macro.ascii','fe56_aim1.ascii','fe56_em10.ascii','metadata.ascii'])
binary = RUN/'material/DLIB_FE56'
with binary.open('rb') as f:
    candidate_header = f.read(4)
full = RUN/'material/DLIB8R1_370'
with full.open('rb') as f:
    original_header = f.read(4)
assert candidate_header == b'$xsm' and original_header == b'$XSM'
source_paths = [Path('${NJOY_ROOT}/src/xsmm.f90'),
    Path('${DRAGON_ROOT}/Ganlib/src/xsm_c.c'),
    Path('${DRAGLIB_ROOT}/shem370_endfb8r1_v5p1/a2b.x2m'),
    Path('${DRAGLIB_ROOT}/shem370_endfb8r1_v5p1/convert.sh')]
assert "header='$xsm'" in source_paths[0].read_text()
assert 'strcmp(hbuf,"$XSM")' in source_paths[1].read_text()
result = dict(status='VERIFIED_FORMAT_INTERFACE_FAILURE_BEFORE_TONE',
    run_manifest_sha256=sha(manifest), verified_run_files=len(entries),
    original_inputs_unchanged=True, staged_inputs_unchanged=True,
    exact_roundtrip_records=len(original), independent_readers=2,
    native_run_elapsed_s=state['elapsed_s_including_cleanup'],
    module_entries=modules, tone_invocations=0, radial_or_axial_solves=0,
    retries=0, empirical_parameters_added=0, production_library_replaced=False,
    actual_candidate_binary_header=candidate_header.decode(),
    required_Dragon_binary_header=original_header.decode(),
    finding='NJOY private XSM binary is not directly accepted by Ganlib; its internal roundtrip does not test this interface.',
    next_step='After new authorization, use the existing Dragon ASCII-to-XSM EQU import in a new private directory, verify all records, then one original material state.',
    forbidden_workarounds=['Do not patch the header bytes.', 'Do not bypass the reader.',
                          'Do not retry this failed attempt or replace its evidence.'],
    no_claims=['No self-shielded material result.', 'No new k or CE accuracy claim.'],
    source_identity={str(p):sha(p) for p in source_paths})
api['dump'](HERE/'review.json', result)
verify(entries); verify(inputs); verify(staged)
with (HERE/'result.sha256').open('x') as f:
    for p in (Path(__file__), HERE/'review.json'):
        f.write(f'{sha(p)}  {p.name}\n')
print(json.dumps(result, indent=2))
