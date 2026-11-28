"""Independent saved-output review. Never starts a native calculation."""
from pathlib import Path
import datetime as dt
import hashlib
import json
import runpy
import numpy as np

HERE = Path(__file__).resolve().parent
RUN = HERE.with_name('d4a-fe56-actual-temperature-material-retained-input-run-20260930')
ROOT = HERE.parents[2]
api = runpy.run_path(str(RUN/'review_material.py'), run_name='read_only')
decode, nr = api['decode'], api['nr']
expand = runpy.run_path(str(ROOT/'validation/d4_reference/audit_fe56_candidate_scope.py'), run_name='read_only')['expand']

def sha(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def verify(pins):
    for p, digest in pins.items():
        assert sha(p) == digest, 'changed input/output: '+str(p)

def review():
    state = json.loads((RUN/'run_status.json').read_text())
    assert state['status'] == 'COMPLETE_PENDING_INDEPENDENT_REVIEW', state
    assert dt.datetime.now(dt.timezone.utc) < dt.datetime.fromisoformat(state['deadline_utc'])
    manifest = RUN/'result.sha256'
    frozen = {str(manifest): sha(manifest)}
    for line in manifest.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        frozen[str(RUN/name)] = digest
    for name in ('inputs.json', 'staged_inputs.json'):
        frozen.update(json.loads((RUN/name).read_text()))
    frozen[str(Path(__file__))] = sha(__file__)
    scope = ROOT/'validation/d4_reference/audit_fe56_candidate_scope.py'
    frozen[str(scope)] = sha(scope)
    verify(frozen)
    replay = api['analyze'](RUN/'material')
    assert replay == json.loads((RUN/'material_review.json').read_text()), 'checker replay changed'
    reference = decode(api['REF']/'dragr/tape30', True)
    full = decode(RUN/'material/microlib.ascii')
    temperatures = np.asarray(nr.data(reference, ('Fe56','TEMPERATURE')), dtype='f4')
    metadata = decode(RUN/'material/metadata.ascii')
    rows = []
    def matrix(records, prefix, order):
        s = f'{order:02d}'
        a, omitted = expand(nr.data(records,prefix+('NJJS'+s,),1),
                            nr.data(records,prefix+('IJJS'+s,),1),
                            nr.data(records,prefix+('SCAT'+s,),2),370)
        assert omitted == 0
        return a.astype('f4')
    for idx in (12,35):
        t = np.float32(nr.data(metadata,('ISOTOPESTEMP',))[idx-1])
        hit = np.flatnonzero(temperatures==t)
        assert len(hit)==1
        node = int(hit[0])+1
        for order in (0,1):
            a = matrix(full,('ISOTOPESLIST',idx),order)
            b = matrix(reference,('Fe56',f'SUBTMP{node:04d}'),order)
            exact = a[:,281:].tobytes()==b[:,281:].tobytes()
            if order==0:
                assert exact and np.min(a)>=0
            rows.append(dict(isotope_index=idx,temperature_K=float(t),node=node,
                             moment=order,thermal_float32_exact=exact,
                             all_group_negative_entries=int(np.sum(a<0)),
                             thermal_negative_entries=int(np.sum(a[:,281:]<0))))
    verify(frozen)
    now = dt.datetime.now(dt.timezone.utc)
    assert now < dt.datetime.fromisoformat(state['deadline_utc']), 'independent review exceeded authorization'
    result = dict(status='PASS_MATERIAL_STATE_ONLY',native_calculations_started=0,
                  finished_utc=now.isoformat(),frozen_files_verified=len(frozen),
                  original_result_manifest_sha256=sha(manifest),
                  original_checker_exact_replay=True,alternative_expander_comparison=rows,
                  material=replay,production_replaced=False,
                  limits=['No new coupled fixed point or eigenvalue has been calculated.',
                          'Signed P1/P2 are not clipped or treated as P0.',
                          'Residual scalar/matrix discrepancies remain diagnostic, not tolerance-adjusted.'])
    with (HERE/'review.json').open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    with (HERE/'inputs.json').open('x') as f:
        json.dump(frozen,f,indent=2);f.write('\n')
    with (HERE/'result.sha256').open('x') as f:
        for p in sorted(HERE.iterdir()):
            if p.is_file() and p.name!='result.sha256':
                f.write(f'{sha(p)}  {p.name}\n')
    print(json.dumps({k:v for k,v in result.items() if k!='material'},indent=2))

if __name__=='__main__':
    review()
