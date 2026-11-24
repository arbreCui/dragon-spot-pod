"""Score the physical-coordinate P0 equations on the saved rank-two D4-A field."""
import argparse
import json
import struct

import numpy as np

from d4a_3d_reference_xs import MACRO, directories, original_xs, vector
from d4a_frozen_sn_scores import track_arrays
from d4a_map9_leakage import ART, NG, NR, NZ, _open_xsm, digest, list_handles, read_array, write_atomically


def group_vectors(archive, directory, key, dtype):
    kind = 4 if dtype == '<f8' else 2
    vectors = []
    for address, words, actual in list_handles(archive, directory, key, NG):
        if actual != kind:
            raise ValueError(f'Unexpected {key} record type')
        vectors.append(np.frombuffer(archive.read(address, words), dtype))
    return np.stack(vectors)


def source(transfer, field, material):
    """Apply a local incident-by-outgoing energy matrix to each material."""
    result = np.empty_like(field)
    for mix in np.unique(material):
        cells = material == mix
        result[:, cells] = transfer[mix].T @ field[:, cells]
    return result


def radial_response(work, scatter, fission):
    # B2j reconstructs the old normalized plane flux before B2n forms QFISS.
    with _open_xsm(work/'parent_axial_closed.xsm') as x:
        basis = read_array(x, x.root, 'SPOT-X-BASIS', (NG,2,NR), 2).astype(float)
        coordinates = read_array(x, x.root, 'SPOT-X-A', (NG,3,2), 4)
        projected = np.einsum('gai,gsa->gsi', basis, coordinates)
        old_rho = read_array(x, x.root, 'SPOT-X-RHO', 1, 4).item()
        old_leak = read_array(x, x.root, 'SPOT-X-L', (3, NG), 4)
    result = np.empty((NG, NR, 3))
    with _open_xsm(work/'closed_snapshots.xsm') as x:
        tracks, systems, fluxes = (directories(x, x.root, key, 3) for key in ('TRACK','SYSTEM','FLUX'))
        for z, (track, system, flux) in enumerate(zip(tracks,systems,fluxes,strict=True)):
            cells = vector(x,track,'KEYFLX',1)-1
            mix = vector(x,track,'MATCOD',1)-1
            global_mix = 6*z+mix
            authority = x.directory(flux['SPOT-R64'][0])
            returned = group_vectors(x,authority,'FLUX','<f8')[:,cells]
            assert np.all(returned>0)
            np.testing.assert_array_equal(read_array(x,flux,'LEAK1D64',NG,4),old_leak[z])
            frozen = old_rho*source(fission, projected[:,z], global_mix)
            outer = struct.unpack('<i', x.record(flux,'SPOT-QFISS',1,10))[0]
            mirror = group_vectors(x,x.directory(outer),'***HANDLE***','<f4')[:,cells]
            np.testing.assert_array_equal(frozen.astype('f4'), mirror)
            fixed_source = frozen + source(scatter,returned,global_mix)
            rows = directories(x,system,'GROUP',NG)
            tx = np.stack([vector(x,row,'DRAGON-TXSC')[1:] for row in rows]).astype(float)
            self_s0 = np.stack([vector(x,row,'SPOT-S0-PHYS')[1:] for row in rows]).astype(float)
            result[:,:,z] = -tx[:,mix]+self_s0[:,mix]+fixed_source/returned-old_leak[z,:,None]
    return result


def summarize(phi, currents, k, basis, radial, total, self_s0, scatter, fission, geom, mirror):
    mat = geom['MATCOD']-1
    zones = geom['MAT1D']-1
    volume = geom['VOLUME'].astype(float)
    area = geom['AREA2D'].astype(float)[None,:,None]
    q = source(fission,phi,mat)/k + source(scatter,phi,mat)
    if mirror:
        q = q.astype('f4').astype(float)
    t = total.T[:,mat]*phi
    s = self_s0.T[:,mat]*phi
    d = radial[:,:,zones]*phi
    residual = volume*(t-s+d-q) + area*np.diff(currents,axis=2)
    cell_scale = volume*(abs(t)+abs(s)+abs(d)+abs(q))
    scale = cell_scale + area*(abs(currents[:,:,:-1])+abs(currents[:,:,1:]))
    if not (np.isfinite(residual).all() and (scale>0).all()):
        raise ValueError('Invalid P0 balance')
    local = abs(residual)/scale
    modal_residual = basis@residual
    modal = abs(modal_residual)/(abs(basis)@scale)
    radial_end = (area[:,:,0]*(currents[:,:,-1]-currents[:,:,0])).sum(axis=1)
    group_res = residual.sum(axis=(1,2))
    group_scale = cell_scale.sum(axis=(1,2))+abs(radial_end)
    qloc = np.unravel_index(local.argmax(),local.shape)
    mloc = np.unravel_index(modal.argmax(),modal.shape)
    metrics = dict(global_spogbal=abs(group_res.sum())/group_scale.sum(),
                   max_group_spogbal=max(abs(group_res)/group_scale),
                   max_modal=modal[mloc], max_modal_group_mode_layer=[int(i)+1 for i in mloc])
    if not mirror:
        fis_region = np.any(fission.sum(axis=(1,2))[mat] > 0,axis=1)
        nz = ~fis_region
        metrics.update(
            cell_count=int(local.size), max_physical=local[qloc],
            max_physical_group_region_layer=[int(i)+1 for i in qloc],
            l1_physical=abs(residual).sum()/scale.sum(),
            l1_modal=abs(modal_residual).sum()/(abs(basis)@scale).sum(),
            l1_physical_fissile=abs(residual[:,fis_region,:]).sum()/scale[:,fis_region,:].sum(),
            l1_physical_nonfissile=abs(residual[:,nz,:]).sum()/scale[:,nz,:].sum(),
            l1_by_layer=(abs(residual).sum(axis=(0,1))/scale.sum(axis=(0,1))).tolist(),
            l1_by_region_and_layer=(abs(residual).sum(axis=0)/scale.sum(axis=0)).tolist(),
            max_modal_by_mode_and_layer=modal.max(axis=0).tolist())
    return metrics


def score(work):
    track=work/'initial_axial_track.xsm'
    geom,_,_,_,_=track_arrays(track,8)
    assert digest(work/'initial_axial_macrolib.xsm')==digest(MACRO)
    total,scatter,fission,_ = original_xs()
    scatter = scatter[:,:,:,0].copy()
    self_s0 = scatter[:,np.arange(NG),np.arange(NG)].copy()
    scatter[:,np.arange(NG),np.arange(NG)] = 0
    radial = radial_response(work,scatter,fission)
    with _open_xsm(work/'closed_axial.xsm') as x:
        rank = read_array(x,x.root,'SPOT-X-RANK',NG,1)
        np.testing.assert_array_equal(rank,np.full(NG,2))
        basis = read_array(x,x.root,'SPOT-X-BASIS',(NG,2,NR),2).astype(float)
        stored = {key:read_array(x,x.root,name,1,2).item() for key,name in
                  [('global_spogbal','SPOT-GBAL'),('max_group_spogbal','SPOT-GBAL-MA'),('max_modal','SPOT-MBAL')]}
        results = {}
        for mirror in (False,True):
            if mirror:
                field = group_vectors(x,x.root,'FLUX','<f4').astype(float)
                k = read_array(x,x.root,'K-EFFECTIVE',1,2).item()
                radial_field = radial.astype('f4').astype(float)
            else:
                field = group_vectors(x,x.root,'FLUX64','<f8')
                k = read_array(x,x.root,'SPOT-KEFF64',1,4).item()
                radial_field = radial
            phi = field[:,geom['KEYFLX']-1]
            first = 3*NZ*NR
            face = field[:,first:first+NR*(NZ+1)].reshape(NG,NR,NZ+1)
            results['legacy_replay' if mirror else 'real64'] = summarize(
                phi,face,k,basis,radial_field,total,self_s0,scatter,fission,geom,mirror)
    for key,value in stored.items():
        np.testing.assert_allclose(results['legacy_replay'][key],value,rtol=1e-6,atol=1e-13)
    results.update(saved_legacy_records=stored,
        scope='P0 equation defect evaluated on the lifted rank-two field. The wall acts only on P1. No full-rank solution or eigenvalue error bound.',
        scale='Cell denominator = V*(|total*phi|+|self*phi|+|radial*phi|+|offgroup plus fission source|)+area*(|Jleft|+|Jright|). L1 is sum of absolute residuals divided by sum of denominators. Modal projection uses sum of B_i times cell residual and sum of |B_i| times cell scale.',
        inputs_sha256={name:digest(work/name) for name in ['closed_snapshots.xsm','closed_axial.xsm','parent_axial_closed.xsm','initial_axial_macrolib.xsm','initial_axial_track.xsm']})
    return results


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save',action='store_true')
    args = parser.parse_args()
    work = ART/'d4a-wall-p1-20261121/map20'
    result = score(work)
    if args.save:
        write_atomically(work/'p0_balance.json',json.dumps(result,indent=2,allow_nan=False)+'\n')
    print({k:v for k,v in result['real64'].items() if 'by_' not in k})
    print(result['legacy_replay'],result['saved_legacy_records'])
