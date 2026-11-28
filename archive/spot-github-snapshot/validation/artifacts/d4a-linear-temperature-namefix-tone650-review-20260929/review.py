"""Read saved material evidence once, inside the approved shared deadline."""
import datetime as dt
import json
import math
from pathlib import Path
import re
import runpy
import numpy as np

H = Path(__file__).resolve().parent
R = H.with_name('d4a-linear-temperature-namefix-tone650-run-20260929')
a = runpy.run_path(str(R/'run_once.py'), run_name='read_only')
sha, decode, verify, nr = (a[k] for k in ('sha', 'decode', 'verify', 'nr'))
api = a['api']
state = json.loads((R/'run_status.json').read_text())
deadline = dt.datetime.fromisoformat(state['deadline_utc'])
assert dt.datetime.now(dt.timezone.utc) < deadline
assert state['status'] != 'RUNNING'

def manifest(folder):
    return {str(folder/s.split(maxsplit=1)[1]): s.split(maxsplit=1)[0]
            for s in (folder/'result.sha256').read_text().splitlines()}

old_failure = H.with_name('d4a-linear-temperature-tone650-run-20260929')
assert sha(old_failure/'result.sha256') == '065d97e991369d713d385e52967e2acff1decbc84270e3603258e9115e3ec667'
tables = [manifest(R), json.loads((R/'inputs.json').read_text()),
          json.loads((R/'staged_inputs.json').read_text()), manifest(old_failure)]
for table in tables:
    verify(table)
assert sha(R/'build/Dragon_scattering_probe') == a['DRAGON_SHA']
source = (a['ROOT']/'src/LIBDRA.f').read_bytes()
assert (R/'LIBDRA.f').read_bytes() == source.replace(b'NOTX=3)', b'NOTX=1)', 1)
assert sha(R/'material/DLIB_FE56') == '54a86e4a7b9dacfce6c94bf14c1ba506b6a8acaa6663b363c98ba5266e372bbe'

log = (R/'material/material.log').read_text()
terminal = re.findall(r'CONVERGENCE REACHED AT TONE ITERATION\s*=\s*(\d+)\s+ERROR\s*=\s*([\d.E+\-]+)', log)
assert len(terminal) == 1
iteration, error = int(terminal[0][0]), float(terminal[0][1])
assert iteration <= 20 and error <= 1e-5
assert 'D4A-FE56-MATERIAL650-COMPLETE' in log
assert 'normal end of execution for dragon' in log.lower()
modules = re.findall(r'->@BEGIN MODULE\s*:\s*(\S+)', log)
assert modules.count('TONE:') == 1
assert not set(modules).intersection({'ASM:', 'FLU:', 'MCCGT:'})
meta = decode(R/'material/metadata.ascii')
oldmeta = decode(api['OLD']/'meta1.ascii')
for key in ('ISOTOPESUSED', 'ISOTOPESMIX', 'ISOTOPESDENS', 'ISOTOPESTEMP', 'ENERGY'):
    api['equal_records']({(key,): meta[(key,)]}, {(key,): oldmeta[(key,)]})
data = lambda key: nr.data(meta, (key,))
assert tuple(data('ILIBRARYINDX')) == tuple(2 if i in (11, 34) else 1 for i in range(59))

micro = []
for idx, mix, name in ((12, 2, 'fe56_aim1.ascii'), (35, 6, 'fe56_em10.ascii')):
    records = decode(R/'material'/name)
    previous = decode(a['PREVIOUS']/'material'/name)
    f = {k[0]: v[1] for k, v in records.items() if len(k) == 1}
    pf = {k[0]: v[1] for k, v in previous.items() if len(k) == 1}
    dense = nr.cpo_scatter(f, 0, 370)
    pdense = nr.cpo_scatter(pf, 0, 370)
    columns = [[] for _ in range(370)]
    cursor = 0
    for count, top in zip(f['NJJS00'], f['IJJS00']):
        for offset in range(count):
            columns[top-offset-1].append(f['SCAT00'][cursor])
            cursor += 1
    assert cursor == len(f['SCAT00'])
    sums = [math.fsum(v) for v in columns]
    assert sums == [math.fsum(dense[:, g]) for g in range(370)]
    targets = []
    for group in (25, 26):
        g = group-1
        targets.append(dict(group=group, scalar=f['SIGS00'][g], total=f['NTOT0'][g],
            matrix_sum=sums[g], gap=sums[g]-f['SIGS00'][g],
            previous_gap=math.fsum(pdense[:, g])-pf['SIGS00'][g],
            scalar_below_total=f['SIGS00'][g] < f['NTOT0'][g]))
    micro.append(dict(index=idx, mix=mix, temperature_K=data('ISOTOPESTEMP')[idx-1],
        negative_count=int((dense < 0).sum()), previous_negative_count=int((pdense < 0).sum()),
        minimum=float(dense.min()), previous_minimum=float(pdense.min()),
        max_abs_change=float(abs(dense-pdense).max()), targets=targets))

# Independently rebuild each macro row from its explicit one-based IPOS.
parsed = nr.macro((R/'material/macro.ascii').read_bytes(), 370, 6)
decode(R/'material/macro.ascii')
previous = nr.macro((a['PREVIOUS']/'material/macro.ascii').read_bytes(), 370, 6)
macro = []
for order in (0, 1, 2):
    suffix = f'{order:02d}'
    independent = np.zeros((6, 370, 370))
    for target, row in parsed['rows'].items():
        for m in range(6):
            count, top, offset = (row[n+suffix][m] for n in ('NJJS', 'IJJS', 'IPOS'))
            if count:
                independent[m, target-1, top-count:top] = row['SCAT'+suffix][offset-1:offset-1+count][::-1]
    matrix = nr.scatter(parsed, order)
    assert np.array_equal(independent, matrix) and np.isfinite(matrix).all()
    scalar = nr.field(parsed, 'SIGS'+suffix)
    sums = np.array([[math.fsum(matrix[m, :, g]) for g in range(370)] for m in range(6)])
    diff = sums-scalar
    loc = np.unravel_index(np.argmax(abs(diff)), diff.shape)
    pmatrix = nr.scatter(previous, order)
    macro.append(dict(order=order, negative_count=int((matrix < 0).sum()),
        previous_negative_count=int((pmatrix < 0).sum()), minimum=float(matrix.min()),
        previous_minimum=float(pmatrix.min()), max_abs_gap=float(abs(diff).max()),
        worst_mix=int(loc[0])+1, worst_group=int(loc[1])+1,
        max_abs_change_from_cubic=float(abs(matrix-pmatrix).max()),
        scalar_at_worst=float(scalar[loc]), matrix_sum_at_worst=float(sums[loc]),
        acceptance='DESCRIPTIVE_ONLY_NO_ADDED_TOLERANCE'))

strict = None
strict_error = None
try:
    strict = api['material_review'](R/'material')
except ValueError as exc:
    strict_error = str(exc)
if state['status'] == 'COMPLETE_PENDING_INDEPENDENT_REVIEW':
    assert strict is not None and strict == json.loads((R/'material_review.json').read_text())
    assert json.loads((R/'completed.json').read_text())['production_accepted'] is False
for table in tables:
    verify(table)
assert dt.datetime.now(dt.timezone.utc) < deadline
result = dict(status='MATERIAL_COMPARISON_REVIEWED_NOT_PRODUCTION_ACCEPTED',
    controller_status_preserved=state['status'], run_manifest_sha256=sha(R/'result.sha256'),
    files_checked=sum(map(len, tables)), inputs_unchanged=True, old_failure_unchanged=True,
    reviewed_utc=dt.datetime.now(dt.timezone.utc).isoformat(), deadline_utc=state['deadline_utc'],
    elapsed_s=state['elapsed_s_including_cleanup'], tone_iteration=iteration, tone_error=error,
    original_tone_epsilon=1e-5, all_59_material_identities_match=True,
    control_reproduces_repaired_runtime=True, strict_fe56_check_passed=strict is not None,
    strict_check_error=strict_error, microscopic=micro, macroscopic=macro,
    actual_modules=modules, transport_solves=0, retries=0, production_accepted=False,
    limits=['One material state only; no new eigenvalue or CE accuracy result.',
            'First-order interpolation acts on all LIBDRA nuclides, not Fe56 alone.',
            'No clipping, fitted coefficient, threshold relaxation or production replacement.',
            'Interpolation accuracy and macro scalar/matrix consistency remain separate questions.'])
api['dump'](H/'review.json', result)
with (H/'result.sha256').open('x') as f:
    for p in (Path(__file__), H/'review.json'):
        f.write(f'{sha(p)}  {p.name}\n')
print(json.dumps(result, indent=2))
