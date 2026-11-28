"""Locate negative P0 in saved 59-isotope data; no native calculation."""
from pathlib import Path
import datetime as dt
import hashlib
import json
import runpy
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
RUN=HERE.with_name('d4a-fe56-actual-temperature-material-retained-input-run-20260930')
api=runpy.run_path(str(RUN/'review_material.py'),run_name='read_only')
decode,nr=api['decode'],api['nr']
scope=ROOT/'validation/d4_reference/audit_fe56_candidate_scope.py'
expand=runpy.run_path(str(scope),run_name='read_only')['expand']

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    state=json.loads((RUN/'run_status.json').read_text())
    assert state['status']=='COMPLETE_PENDING_INDEPENDENT_REVIEW'
    assert sha(RUN/'result.sha256')=='be6ad984d067033e31ba812fa1ffb52a2f54cb48074ada0ca36eece29823828d'
    pins={str(Path(__file__)):sha(__file__),str(scope):sha(scope)}
    for line in (RUN/'result.sha256').read_text().splitlines():
        digest,name=line.split(maxsplit=1);pins[str(RUN/name)]=digest
    pins.update(json.loads((RUN/'inputs.json').read_text()))
    for p,h in pins.items():assert sha(p)==h,p
    full=decode(RUN/'material/microlib.ascii')
    get=lambda key:nr.data(full,(key,))
    aliases=get('ISOTOPESUSED').ljust(59*12)
    dens=np.asarray(get('ISOTOPESDENS'),dtype='f4')
    mixes=get('ISOTOPESMIX');temps=np.asarray(get('ISOTOPESTEMP'),dtype='f4')
    reconstructed=np.zeros((6,370,370),dtype='f4')
    scalar=np.zeros((6,370),dtype='f4')
    rows=[]
    for i in range(1,60):
        prefix=('ISOTOPESLIST',i)
        a,omitted=expand(nr.data(full,prefix+('NJJS00',),1),nr.data(full,prefix+('IJJS00',),1),
                         nr.data(full,prefix+('SCAT00',),2),370)
        assert omitted==0
        a=a.astype('f4');m=int(mixes[i-1])-1;d=dens[i-1]
        assert 0<=m<6 and d>=0
        reconstructed[m]=np.add(reconstructed[m],np.multiply(a,d,dtype='f4'),dtype='f4')
        s=np.asarray(nr.data(full,prefix+('SIGS00',),2),dtype='f4')
        scalar[m]=np.add(scalar[m],np.multiply(s,d,dtype='f4'),dtype='f4')
        if np.any(a<0):
            worst=np.unravel_index(np.argmin(a),a.shape)
            rows.append(dict(index=i,alias=aliases[(i-1)*12:i*12].strip(),mix=m+1,
                temperature_K=float(temps[i-1]),density=float(d),negative_P0_entries=int(np.sum(a<0)),
                minimum=float(a.min()),worst_destination_group=int(worst[0])+1,
                worst_source_group=int(worst[1])+1,weighted_minimum=float(np.float32(a.min()*d))))
    parsed=nr.macro((RUN/'material/macro.ascii').read_bytes(),370,6)
    stored=nr.scatter(parsed,0).astype('f4');stored_scalar=nr.field(parsed,'SIGS00').astype('f4')
    per_mix=[]
    for m in range(6):
        per_mix.append(dict(mix=m+1,negative_P0_entries=int(np.sum(stored[m]<0)),
            reconstructed_negative_P0_entries=int(np.sum(reconstructed[m]<0)),
            sign_mask_exact=bool(np.array_equal(stored[m]<0,reconstructed[m]<0)),
            float32_matrix_mismatched_entries=int(np.sum(stored[m]!=reconstructed[m])),
            float32_scalar_mismatched_groups=int(np.sum(stored_scalar[m]!=scalar[m])),
            max_abs_matrix_replay_difference=float(np.max(abs(stored[m].astype(float)-reconstructed[m])))))
    for p,h in pins.items():assert sha(p)==h,p
    now=dt.datetime.now(dt.timezone.utc)
    assert now<dt.datetime.fromisoformat(state['deadline_utc']),'authorized time exceeded'
    result=dict(status='SAVED_P0_SOURCE_DIAGNOSIS_ONLY',native_calculations_started=0,
        finished_utc=now.isoformat(),negative_microscopic_rows=rows,macroscopic_replay=per_mix,
        method='Independent dense expansion; isotope order 1..59; separately rounded float32 multiply/add, no clipping or fitted tolerance.',
        limitations=['Density replay mismatches are reported, not silently accepted.',
                     'No new isotope library or temperature table has been generated.',
                     'No new coupled solve, eigenvalue, or production acceptance.'])
    for name,obj in [('review.json',result),('inputs.json',pins)]:
        with (HERE/name).open('x') as f:json.dump(obj,f,indent=2,allow_nan=False);f.write('\n')
    with (HERE/'result.sha256').open('x') as f:
        for p in sorted(HERE.iterdir()):
            if p.is_file() and p.name!='result.sha256':f.write(f'{sha(p)}  {p.name}\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
