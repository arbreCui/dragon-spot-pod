"""Static preparation only. Never launches or authorizes a native engine."""
import json
from pathlib import Path
import runpy
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
OLD=HERE.with_name('d4a-fe56-tone650-prepared-20260929')
GAN=HERE.with_name('d4a-fe56-ganlib-import-prepared-20260929')
REF=HERE.with_name('d4a-fe56-actual-temperature-run-20260929')
REVIEW=HERE.with_name('d4a-fe56-actual-temperature-review-20260929')
SAVED=HERE.with_name('d4a-fe56-ganlib-tone650-run-20260929')
api=runpy.run_path(str(SAVED/'run_once.py'),run_name='read_only')
sha,verify,decode,nr,dump=(api[k] for k in ('sha','verify','decode','nr','dump'))

def main():
    assert not (HERE/'preflight.json').exists(),'refuse overwriting a preparation receipt'
    pins={str(REF/'result.sha256'):'49c886b4e8c1e8c7f1b4dc34b90d8945b04c67b13e0cc08284f295efe44b9327',
          str(REVIEW/'result.sha256'):'f36fd2066ffeec239686a984b1da964ad3ad3ccb6d7760e842be22f456e96f26'}
    verify(pins)
    for line in (REVIEW/'result.sha256').read_text().splitlines():
        digest,name=line.split(maxsplit=1);pins[str(REVIEW/name)]=digest
    old=json.loads((OLD/'preflight.json').read_text())
    names=('Dragon','bounded_runner','full_library','rnr_cc.c2m','rnr_interpol.c2m','geometry.dat')
    assets={k:old['assets'][k] for k in names}
    assets['candidate_ascii']=dict(path=str(REF/'dragr/tape30'),sha256='75e1593937b74a01daed885efdf91a3b14ba2e68bf35952a7dd53b75f38a3e29')
    for value in assets.values():pins[value['path']]=value['sha256']
    pins[str(ROOT/'src/LIBDRA.f')]='2c91401ddc79f214954b041fec8dfcb1b2e74988c1a82f62b438f612c3c8a265'
    pins[str(ROOT/'src/LIBLEX.f')]='4e516c6c071f916f59b13df7df06bd87247845da429bee962b6a1cceb596deae'
    pins[str(OLD/'Fe56Tone650.c2m')]='ae2ecaf75734e0a9e9f3db48121d82ec0b1a66a9caf2d800a920233c6ace26f6'
    pins[str(OLD/'material.x2m')]='0299e1d973a63ef8ebcd2bea888b56fb906493ef30abc39ca3b473428e8af7b0'
    saved_manifest={line.split(maxsplit=1)[1]:line.split(maxsplit=1)[0] for line in (SAVED/'result.sha256').read_text().splitlines()}
    assert sha(SAVED/'result.sha256')=='26770010b089c335a791499e4353b7443c6c3c8b9ac5e5b70a53403e2e330b5f'
    for name in ('run_once.py','material/metadata.ascii'):pins[str(SAVED/name)]=saved_manifest[name]
    verify(pins)
    assert (HERE/'Fe56Tone650.c2m').read_bytes()==(OLD/'Fe56Tone650.c2m').read_bytes()
    for name in ('import.x2m','export.x2m'):
        assert (HERE/name).read_bytes()==(GAN/name).read_bytes()
        pins[str(GAN/name)]=sha(GAN/name)
    def active(path):
        return '\n'.join(x for x in path.read_text().splitlines() if not x.startswith('*'))
    new=active(HERE/'material.x2m')
    declaration="SEQ_ASCII MICRO :: FILE './microlib.ascii' ;\n"
    export='MICRO := MICROLIB2 ;\n'
    assert new.count(declaration)==new.count(export)==1
    assert new.replace(declaration,'').replace(export,'')==active(OLD/'material.x2m')
    assert new.index(export)<new.index('META := MICROLIB2')<new.index('DELETE: META MICROLIB2')
    assert 'NOTX=3' in (ROOT/'src/LIBDRA.f').read_text()
    lib=decode(Path(assets['candidate_ascii']['path']),True)
    meta=decode(SAVED/'material/metadata.ascii')
    table=nr.data(lib,('Fe56','TEMPERATURE'))
    sys.path.insert(0,str(ROOT/'validation/d4_reference'))
    from audit_fe56_temperature_interpolation import weights
    lookup=[]
    for index in (12,35):
        t=nr.data(meta,('ISOTOPESTEMP',))[index-1]
        w=weights(table,t,3)
        assert np.count_nonzero(w)==1 and max(w)==1
        j=int(np.argmax(w))
        assert np.float32(t).tobytes()==np.float32(table[j]).tobytes()
        lookup.append(dict(material_index=index,temperature_K=float(np.float32(t)),table_node_1based=j+1,exact_node_weight=1))
    verify(pins)
    dump(HERE/'preflight.json',dict(status='STATIC_PREPARATION_PASS_NOT_AUTHORIZED',engines_started=0,
        compiled=False,proposed_total_seconds=600,postcheck_reserve_seconds=120,retries=0,
        interpolation_order_unchanged=3,exact_temperature_lookup=lookup,assets=assets,protected=pins,
        change='Only Fe56 candidate table gains two actual-temperature nodes; material deck adds full MICROLIB export.',
        limitations=['No input parser execution or material convergence proof.',
                     'No TONE, transport, Picard, CE or production replacement authorized by this preparation.']))
    with (HERE/'prepared.sha256').open('x') as f:
        for p in sorted(HERE.iterdir()):
            if p.is_file() and p.name!='prepared.sha256':f.write(f'{sha(p)}  {p.name}\n')
    print('STATIC PREPARATION PASS; exact-node lookup:',lookup,'; native engines started: 0')

if __name__=='__main__':main()
