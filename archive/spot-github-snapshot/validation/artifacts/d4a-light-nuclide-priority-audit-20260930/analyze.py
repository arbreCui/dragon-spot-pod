"""Quantify saved negative-P0 sources; no new nuclear-data or transport run."""
from pathlib import Path
import hashlib
import json
import math
import runpy
import time
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUN = HERE.with_name('d4a-fe56-actual-temperature-material-retained-input-run-20260930')
PRIOR = HERE.with_name('d4a-fe56-actual-temperature-negative-p0-review-20260930')
SELECTED = {'Na23', 'O16', 'He4'}
api = runpy.run_path(str(RUN/'review_material.py'), run_name='read_only')
nr, decode = api['nr'], api['decode']
EXPAND = ROOT/'validation/d4_reference/audit_fe56_candidate_scope.py'
expand = runpy.run_path(str(EXPAND), run_name='read_only')['expand']


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    start = time.monotonic()
    pins = {str(Path(__file__)): sha(Path(__file__)), str(EXPAND): sha(EXPAND)}
    for folder, expected in [
        (RUN, 'be6ad984d067033e31ba812fa1ffb52a2f54cb48074ada0ca36eece29823828d'),
        (PRIOR, '08004d9a2fa6e26fa20ac96a43243206125fc7972115e3cb2b8b939997ffae11'),
    ]:
        manifest = folder/'result.sha256'
        assert sha(manifest) == expected
        pins[str(manifest)] = expected
        for line in manifest.read_text().splitlines():
            digest, name = line.split(maxsplit=1)
            pins[str(folder/name)] = digest
    pins.update(json.loads((RUN/'inputs.json').read_text()))
    for name, digest in pins.items():
        assert sha(Path(name)) == digest, name

    full = decode(RUN/'material/microlib.ascii')
    refs = nr.data(full, ('ISOTOPERNAME',)).ljust(59*12)
    densities = np.asarray(nr.data(full, ('ISOTOPESDENS',)), dtype='f4')
    temperatures = np.asarray(nr.data(full, ('ISOTOPESTEMP',)), dtype='f4')
    mixes = nr.data(full, ('ISOTOPESMIX',))
    macro = nr.macro((RUN/'material/macro.ascii').read_bytes(), 370, 6)
    stored = nr.scatter(macro, 0).astype('f4')
    reconstructed = np.zeros_like(stored)
    selected_mask = np.zeros(stored.shape, dtype=bool)
    other_mask = np.zeros(stored.shape, dtype=bool)
    all_positive = np.zeros(stored.shape, dtype='f8')
    all_negative = np.zeros(stored.shape, dtype='f8')
    selected_negative = np.zeros(stored.shape, dtype='f8')
    rows = []
    by_ref = {}
    for i in range(1, 60):
        ref = refs[(i-1)*12:i*12].strip()
        p = ('ISOTOPESLIST', i)
        fields = {k[2]: v[1] for k, v in full.items() if len(k) == 3 and k[:2] == p}
        a = nr.cpo_scatter(fields, 0, 370).astype('f4')
        b, omitted = expand(fields['NJJS00'], fields['IJJS00'], fields['SCAT00'], 370)
        assert omitted == 0 and a.tobytes() == b.astype('f4').tobytes()
        m = int(mixes[i-1])-1
        d = densities[i-1]
        assert np.isfinite(a).all() and np.isfinite(d) and d >= 0
        w = np.multiply(a, d, dtype='f4')
        reconstructed[m] = np.add(reconstructed[m], w, dtype='f4')
        neg = np.where(w < 0, -w.astype('f8'), 0.)
        pos = np.where(w > 0, w.astype('f8'), 0.)
        all_negative[m] += neg
        all_positive[m] += pos
        (selected_mask if ref in SELECTED else other_mask)[m] |= w < 0
        if ref in SELECTED:
            selected_negative[m] += neg
        if not np.any(a < 0):
            continue
        assert not np.any(a[:, :281] < 0), (ref, 'unexpected nonthermal negative P0')
        row = dict(index=i, nuclide=ref, mix=m+1, temperature_K=float(temperatures[i-1]),
                   density=float(d), micro_negative_entries=int((a < 0).sum()),
                   density_weighted_negative_L1=math.fsum(neg.flat),
                   negative_L1_on_stored_macro_negative_cells=math.fsum(neg[stored[m] < 0]),
                   selected_for_proposed_batch=ref in SELECTED)
        rows.append(row)
        group = by_ref.setdefault(ref, dict(nuclide=ref, material_entries=0,
            micro_negative_entries=0, density_weighted_negative_L1=0.,
            negative_L1_on_stored_macro_negative_cells=0., selected_for_proposed_batch=ref in SELECTED))
        group['material_entries'] += 1
        for key in ('micro_negative_entries', 'density_weighted_negative_L1',
                    'negative_L1_on_stored_macro_negative_cells'):
            group[key] += row[key]
    assert np.array_equal(reconstructed, stored)
    prior = json.loads((PRIOR/'review.json').read_text())['negative_microscopic_rows']
    assert [(r['index'], r['micro_negative_entries']) for r in rows] == [
        (r['index'], r['negative_P0_entries']) for r in prior]
    per_mix = []
    for m in range(6):
        mask = stored[m] < 0
        per_mix.append(dict(mix=m+1, macro_negative_entries=int(mask.sum()),
            macro_negative_L1=math.fsum(-stored[m][mask].astype('f8')),
            cells_with_selected_negative_source=int((mask & selected_mask[m]).sum()),
            cells_with_other_negative_source=int((mask & other_mask[m]).sum()),
            cells_with_both=int((mask & selected_mask[m] & other_mask[m]).sum()),
            all_micro_negative_L1_on_these_cells=math.fsum(all_negative[m][mask]),
            selected_negative_L1_on_these_cells=math.fsum(selected_negative[m][mask]),
            positive_cancellation_L1_on_these_cells=math.fsum(all_positive[m][mask])))
    total = math.fsum(r['density_weighted_negative_L1'] for r in rows)
    chosen = math.fsum(r['density_weighted_negative_L1'] for r in rows if r['selected_for_proposed_batch'])
    result = dict(status='SAVED_SOURCE_PRIORITY_DIAGNOSIS_NOT_ACCEPTANCE',
        native_engines_started=0, elapsed_seconds=time.monotonic()-start,
        negative_material_entries=len(rows), affected_nuclides=len(by_ref),
        selected_material_entries=sum(r['selected_for_proposed_batch'] for r in rows),
        all_density_weighted_micro_negative_L1=total,
        selected_density_weighted_micro_negative_L1=chosen,
        selected_fraction_of_micro_negative_L1=chosen/total,
        macro_numeric_replay_exact=True, two_dense_expanders_exact=True,
        by_nuclide=sorted(by_ref.values(), key=lambda r: -r['density_weighted_negative_L1']),
        by_material=per_mix, microscopic_rows=rows,
        limits=['Unweighted matrix sums have no flux, volume or adjoint weighting; not an error in reaction rate, power or k.',
                'Micro negative-L1 includes terms canceled by positive terms; it is not macro negative-L1.',
                'A covered macro cell is not a prediction that its value becomes nonnegative after new processing.',
                'Only the saved 650 C fuel material state is quantified; no later-plane solution or new library.',
                'No clipping, threshold relaxation, production replacement, TONE, Picard or CE run.'])
    for name, digest in pins.items():
        assert sha(Path(name)) == digest, name
    for name, data in [('inputs.json', pins), ('review.json', result)]:
        with (HERE/name).open('x') as f:
            json.dump(data, f, indent=2, allow_nan=False)
            f.write('\n')
    with (HERE/'result.sha256').open('x') as f:
        for p in sorted(HERE.iterdir()):
            if p.is_file() and p.name != 'result.sha256':
                f.write(f'{sha(p)}  {p.name}\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('microscopic_rows',)}, indent=2))


if __name__ == '__main__':
    main()
