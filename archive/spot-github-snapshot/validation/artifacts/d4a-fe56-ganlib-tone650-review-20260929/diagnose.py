"""Saved-output diagnosis; keep the strict failed acceptance and all signs."""
import datetime as dt
import json
import math
from pathlib import Path
import re
import runpy
import numpy as np

H=Path(__file__).resolve().parent
R=H.with_name('d4a-fe56-ganlib-tone650-run-20260929')
a=runpy.run_path(str(R/'run_once.py'),run_name='read_only')
sha,decode,verify=a['sha'],a['decode'],a['verify']; nr=a['nr']
state=json.loads((R/'run_status.json').read_text()); deadline=dt.datetime.fromisoformat(state['deadline_utc'])
assert dt.datetime.now(dt.timezone.utc)<deadline
assert state['status']=='FAILED_NO_RETRY' and 'negative Fe56 P0 matrix' in (R/'controller.log').read_text()
def pins(folder):
    return {str(folder/s.split(maxsplit=1)[1]):s.split(maxsplit=1)[0]
            for s in (folder/'result.sha256').read_text().splitlines()}
tables=[pins(R),json.loads((R/'inputs.json').read_text()),json.loads((R/'staged_inputs.json').read_text())]
failed=H.with_name('d4a-fe56-tone650-run-20260929')
assert sha(failed/'result.sha256')=='d629d86d0c2cda13b8a7cce18b81c7a824fe30e8abe4f793f54b694bc9d17290'
tables.append(pins(failed))
for table in tables: verify(table)
candidate=json.loads((a['PREP']/'preflight.json').read_text())['assets']['candidate_ascii']['path']
original=decode(candidate,True); returned=decode(R/'roundtrip/roundtrip.ascii')
a['equal_records'](original,returned); assert len(original)==646
for name in ('import/DLIB_370_bin','roundtrip/DLIB_370_bin','material/DLIB_FE56'):
    with (R/name).open('rb') as f: assert f.read(4)==b'$XSM'
    assert sha(R/name)==sha(R/'import/DLIB_370_bin')
mods={}
for lane in ('import','roundtrip','material'):
    log=(R/lane/(lane+'.log')).read_text(); assert 'normal end of execution for dragon' in log.lower()
    mods[lane]=re.findall(r'->@BEGIN MODULE\s*:\s*(\S+)',log)
assert not any(m in {'LIB:','SALT:','TONE:','ASM:','FLU:'} for l in ('import','roundtrip') for m in mods[l])
assert mods['material'].count('TONE:')==1 and not set(mods['material'])&{'ASM:','FLU:','MCCGT:'}
term=re.findall(r'CONVERGENCE REACHED AT TONE ITERATION\s*=\s*(\d+)\s+ERROR\s*=\s*([\d.E+\-]+)',log)
assert len(term)==1 and int(term[0][0])<=20 and float(term[0][1])<=1e-5
assert 'D4A-FE56-MATERIAL650-COMPLETE' in log
meta=decode(R/'material/metadata.ascii'); oldmeta=decode(a['OLD']/'meta1.ascii')
for key in ('ISOTOPESUSED','ISOTOPESMIX','ISOTOPESDENS','ISOTOPESTEMP','ENERGY'):
    a['equal_records']({(key,):meta[(key,)]},{(key,):oldmeta[(key,)]})
data=lambda key:nr.data(meta,(key,))
libs=data('ILIBRARYNAME')
assert [libs[i:i+64].strip() for i in range(0,len(libs),64)]==['DLIB8R1_370','DLIB_FE56']
assert tuple(data('ILIBRARYINDX'))==tuple(2 if i in (11,34) else 1 for i in range(59))
obs=[]; targets=[]
for idx,mix,name in ((12,2,'fe56_aim1.ascii'),(35,6,'fe56_em10.ascii')):
    records=decode(R/'material'/name); old=decode(a['OLD']/f'p1m{mix}.ascii')
    fields=lambda x:{k[0]:v[1] for k,v in x.items() if len(k)==1}
    f,of=fields(records),fields(old)
    mat=nr.cpo_scatter(f,0,370); omat=nr.cpo_scatter(of,0,370)
    neg=np.argwhere(mat<0); oneg=np.argwhere(omat<0)
    alias=data('ISOTOPESUSED').ljust(12*59)[(idx-1)*12:idx*12].strip()
    assert alias.startswith('Fe56') and data('ISOTOPESMIX')[idx-1]==mix
    columns={25:[],26:[]}; cursor=0
    for count,top in zip(f['NJJS00'],f['IJJS00']):
        for offset in range(count):
            source=top-offset
            if source in columns:columns[source].append(f['SCAT00'][cursor])
            cursor+=1
    assert cursor==len(f['SCAT00'])
    sums={g:math.fsum(v) for g,v in columns.items()}
    for g in (25,26):
        assert sums[g]==math.fsum(mat[:,g-1])
        targets.append(dict(mix=mix,group=g,total=f['NTOT0'][g-1],scalar=f['SIGS00'][g-1],
            matrix_sum=sums[g],gap=sums[g]-f['SIGS00'][g-1],
            old_gap=math.fsum(omat[:,g-1])-of['SIGS00'][g-1],
            scalar_below_total=bool(f['SIGS00'][g-1]<f['NTOT0'][g-1])))
    obs.append(dict(index=idx,mix=mix,alias=alias,temperature_K=data('ISOTOPESTEMP')[idx-1],
        negative_count=len(neg),old_negative_count=len(oneg),minimum=float(mat.min()),old_minimum=float(omat.min()),
        identical_negative_locations=bool(np.array_equal(neg,oneg)),
        identical_negative_values=bool(np.array_equal(mat[mat<0],omat[mat<0])),
        primary_group_range=[int(neg[:,1].min()+1),int(neg[:,1].max()+1)],
        negative_entries=[dict(destination=int(t)+1,source=int(s)+1,value=float(mat[t,s]),old_value=float(omat[t,s])) for t,s in neg]))
parsed=nr.macro((R/'material/macro.ascii').read_bytes(),370,6); decode(R/'material/macro.ascii'); macro=[]
for order in (0,1,2):
    mat=nr.scatter(parsed,order); scalar=nr.field(parsed,f'SIGS{order:02d}')
    diff=mat.sum(axis=1)-scalar; loc=np.unravel_index(np.argmax(abs(diff)),diff.shape)
    macro.append(dict(order=order,negative_count=int((mat<0).sum()),minimum=float(mat.min()),
        max_abs_gap=float(abs(diff).max()),worst_mix=int(loc[0])+1,worst_group=int(loc[1])+1))
for table in tables:verify(table)
assert dt.datetime.now(dt.timezone.utc)<deadline
result=dict(status='NATIVE_MATERIAL_CONVERGED_STRICT_DATA_ACCEPTANCE_BLOCKED',
    controller_status_preserved=state['status'],manifest_sha256=sha(R/'result.sha256'),run_files_checked=len(tables[0]),
    exact_roundtrip_records=646,all_59_material_identities_match=True,candidate_library_indices=[12,35],
    tone_iteration=int(term[0][0]),tone_error=float(term[0][1]),tone_epsilon=1e-5,
    elapsed_s=state['elapsed_s_including_cleanup'],reviewed_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
    shared_deadline_utc=deadline.isoformat(),inputs_unchanged=True,previous_attempt_untouched=True,
    microscopic=obs,target_groups=targets,macroscopic=macro,actual_modules=mods,
    transport_solves=0,retries=0,production_accepted=False,
    limits=['Negative P0 entries retained; no tolerance relaxation or clipping.',
            'Inheritance is proven, not physical acceptability or root cause.',
            'One material state; no new k, Picard, CE or full-core claim.'])
a['dump'](H/'diagnosis.json',result)
with (H/'result.sha256').open('x') as f:
    for p in (Path(__file__),H/'diagnosis.json'):f.write(f'{sha(p)}  {p.name}\n')
print(json.dumps({k:v for k,v in result.items() if k not in ('microscopic','actual_modules')},indent=2))
for row in obs:print(json.dumps({k:v for k,v in row.items() if k!='negative_entries'}))
