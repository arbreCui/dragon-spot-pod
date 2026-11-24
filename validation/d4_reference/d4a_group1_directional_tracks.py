"""Directional D4-A group-1 radial flux and measured interface currents on the original SAL tracks."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from d4a_3d_reference_xs import directories, vector
from d4a_group1_fixed_source import load_group1
from d4a_map9_leakage import MAP, _open_xsm, digest
from d4a_native_radial_table import rays
from d4a_white_radial_response import N, NF, NR, SERIES, read_white_response

WORK = SERIES / 'map20'
CACHE = WORK / 'group1_directional_tracks.npz'
KERNEL = Path(__file__).with_suffix('.cpp')
TRACK = MAP / 'initial_radial_track.bin'


@dataclass
class DirectionalTracks:
    # Last axis is [132 direct region sources, 12 face incident angular fluxes].
    response: np.ndarray
    internal_in: np.ndarray
    internal_out: np.ndarray
    wall_in: np.ndarray
    wall_out: np.ndarray
    mu_abs: np.ndarray
    wall_weight: np.ndarray
    summary: dict


def load_directional_tracks():
    with np.load(CACHE, allow_pickle=False) as saved:
        result = DirectionalTracks(**{k: saved[k] for k in saved.files if k != 'summary'},
                                   summary=json.loads(saved['summary'].item()))
    if result.summary['inputs']['scorer_cpp'] != digest(KERNEL):
        raise ValueError('The saved directional geometry used a different scorer')
    return result


def build():
    data = load_group1()
    source_hash = digest(TRACK)
    ready = json.loads((SERIES/'radial_response_ready/ready.json').read_text())
    if source_hash != ready['track_sha256']:
        raise ValueError('D4-A geometric ray copy differs')
    _, skip, count, _ = rays(TRACK, None, False)
    with _open_xsm(WORK/'closed_snapshots.xsm') as x:
        tracks = directories(x, x.root, 'TRACK', 3)
        t = tracks[0]
        half = -vector(x, t, 'XMU$MCCG').astype(float)
        secant = vector(x, t, 'ZMU$MCCG').astype(float)
        native_w = vector(x, t, 'WZMU$MCCG').astype(float)
        surface = vector(x,t,'V$MCCG').astype(float)[NR:]
        for entry in tracks:
            for key, value in (('XMU$MCCG', -half), ('ZMU$MCCG', secant), ('WZMU$MCCG', native_w)):
                np.testing.assert_array_equal(vector(x,entry,key), value)
            np.testing.assert_array_equal(vector(x,entry,'BC-REFL+TRAN',1), np.arange(1,NF+1))
            np.testing.assert_array_equal(vector(x,entry,'ALBEDO'),np.ones(6))
            np.testing.assert_array_equal(vector(x,entry,'V$MCCG'),np.r_[data.area,surface])
    axial_weight = data.angle_weight[data.mu>0]
    np.testing.assert_array_equal(half, data.mu[data.mu>0])
    wall_weight = native_w / native_w.sum()
    regional_weight = native_w / axial_weight
    reference = [read_white_response(z+1,1) for z in range(3)]
    axes = (3,4)
    response = np.empty((*axes,N,N))
    ledgers = [np.empty((*axes,NR,N)) for _ in range(4)]
    area = np.empty((*axes,NR))
    faces = np.empty((*axes,NF))
    own_balance = np.empty((*axes,NR))
    with TemporaryDirectory() as directory:
        work = Path(directory)
        binary = work/'replay'
        subprocess.run(['c++','-O3','-std=c++17','-ffp-contract=off',str(KERNEL),'-o',str(binary)],check=True)

        def apply(index):
            z,p=index
            path=work/f'{z}-{p}'
            par=path.with_suffix('.input')
            np.r_[secant[p],reference[z].total_xs].astype('<f8').tofile(par)
            subprocess.run([binary,TRACK,par,path,str(skip),str(count)],check=True)
            with path.open('rb') as f:
                resp=np.fromfile(f,'<f8',N*N).reshape(N,N)
                response[z,p,:NR]=resp[:NR] * regional_weight[p] / data.area[:,None]
                response[z,p,NR:]=resp[NR:] * native_w.sum() / surface[:,None]
                for matrix in ledgers:
                    raw=np.fromfile(f,'<f8',NR*N).reshape(NR,N)
                    matrix[z,p]=raw * regional_weight[p] / data.area[:,None]
                area[z,p]=np.fromfile(f,'<f8',NR)
                own_balance[z,p]=np.fromfile(f,'<f8',NR) * regional_weight[p]/data.area
                faces[z,p]=np.fromfile(f,'<f8',NF)
                if f.read(1):
                    raise ValueError('Bad end of directional score')
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(apply,np.ndindex(axes)))

    # Independent original table includes its source-isolation correction and original white elimination.
    white_errors=[]
    for z in range(3):
        a=np.vstack((np.einsum('p,prc->rc',axial_weight,response[z,:,:NR]),
                     np.einsum('p,pfc->fc',wall_weight,response[z,:,NR:])))
        b=np.linalg.solve(np.eye(NF)-a[NR:,NR:],a[NR:,:NR])
        r=a[:NR,:NR]+a[:NR,NR:]@b
        white_errors.append(float(abs(r-reference[z].matrix).max()/abs(reference[z].matrix).max()))
    internal_in, internal_out, wall_in, wall_out = ledgers
    geometric_birth = secant[None,:,None] * regional_weight[None,:,None] * area/data.area
    defect = internal_out-internal_in+wall_out-wall_in + response[:,:,:NR]*np.stack(
        [r.total_xs for r in reference])[:,None,:,None]
    for r in range(NR):
        defect[:,:,r,r] -= geometric_birth[:,:,r]
    raw_resid=float(abs(defect).max())
    for r in range(NR):
        defect[:,:,r,r] -= own_balance[:,:,r]
    max_resid=float(abs(defect).max())
    summed=np.einsum('r,zprc->zpc',data.area,internal_out-internal_in)
    gross=np.einsum('r,zprc->zpc',data.area,internal_out+internal_in)
    balance=float(np.max(abs(summed)/np.maximum(np.finfo(float).tiny,gross)))
    if max(white_errors)>3e-6 or max_resid>1e-8 or balance>1e-9:
        raise ValueError(f'Original white table or direct crossing balance failed: {white_errors}, {max_resid}, {balance}')
    summary=dict(tracks=count,azimuths=48,inplane_orientations=2,axial_signs='independent source inputs, shared geometry',
                 inputs=dict(track=source_hash,scorer_cpp=digest(KERNEL),normalization_python=digest(Path(__file__)),
                             map20_parent=data.checks['inputs_sha256'],
                             radial_tables={str(z+1):ready['planes'][str(z+1)]['sha256'] for z in range(3)}),
                 volume_measure='WZMU / positive SN8 weight, divided by stored region area',
                 boundary_measure='WZMU summed across nodes and divided by stored radial surface measure',
                 conditional_angular_volume_over_stored_area=geometric_birth[0].tolist(),
                 measure_relative_to_stored_max=float(np.max(abs(geometric_birth-1))),
                 face_measure_relative_to_stored_max=float(np.max(abs(faces*native_w.sum()/surface-1))),
                 area_cm2=data.area.tolist(),face_native_measure=surface.tolist(),
                 face_unweighted_track_measure=faces[0,0].tolist(),
                 radial_total_xs=[r.total_xs.tolist() for r in reference],
                 native_secant=secant.tolist(),native_current_weight=native_w.tolist(),
                 positive_axial_quadrature_weight=axial_weight.tolist(),
                 max_absolute_unit_column_raw_local_balance=raw_resid,
                 max_absolute_unit_column_local_balance_after_native_self_source_defect=max_resid,max_relative_internal_cancellation=balance,
                 relative_peak_error_vs_archived_closed_white_response=white_errors)
    result=DirectionalTracks(response,*ledgers,half,wall_weight,summary)
    from d4a_3d_holdout import save_fields
    save_fields(CACHE,{k: (np.array(json.dumps(v)) if k=='summary' else v) for k,v in vars(result).items()})
    return result


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--build',action='store_true')
    result=build() if ap.parse_args().build else load_directional_tracks()
    print(json.dumps(result.summary,allow_nan=False))
