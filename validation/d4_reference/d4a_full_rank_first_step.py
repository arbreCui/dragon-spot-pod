"""Check the outgoing group-1 equations of D4-A radial region 1 without a transport solve."""
import argparse
import json

import numpy as np

from d4a_3d_reference_xs import MACRO, directories, original_xs, vector
from d4a_frozen_sn_scores import track_arrays
from d4a_map9_leakage import ART, NG, NZ, _open_xsm, digest, list_handles, read_array, write_atomically


def face_matrix(mu, moment_to_angle, angle_to_moment, heights, material, total, self_scat, radial):
    """Use physical-column equations divided by the common positive modal mass."""
    n = len(mu)
    nface = len(heights) + 1
    matrix = np.zeros((nface*n, nface*n))
    streaming = np.diag(mu)
    for layer, (h, mix, response) in enumerate(zip(heights, material, radial, strict=True)):
        collision = (total[mix]*np.eye(n) - (moment_to_angle*self_scat[mix]) @ angle_to_moment
                     + response*np.outer(moment_to_angle[:, 0], angle_to_moment[0]))
        left = slice(layer*n, (layer+1)*n)
        right = slice((layer+1)*n, (layer+2)*n)
        matrix[left, left] = h*collision/2-streaming
        matrix[left, right] = h*collision/2+streaming
    # Eight vacuum rows fix one incident end-face value per direction.
    for angle, cosine in enumerate(mu):
        matrix[-n+angle, (0 if cosine > 0 else (nface-1)*n) + angle] = 1
    return matrix


def score(work):
    # An individual witness suffices because every active scalar cell must be positive.
    region = 0
    group = 0
    wall_record = work.parent/'wall_p1.dat'
    bindings = json.loads((work/'axial_bindings.json').read_text())
    assert digest(wall_record) == bindings['wall']
    wall_region = int(wall_record.read_text().split()[0])
    assert wall_region == 127 and region+1 != wall_region
    track = work/'initial_axial_track.xsm'
    geom, mu, w, pl, _ = track_arrays(track, 8)
    assert digest(work/'initial_axial_macrolib.xsm') == digest(MACRO)
    materials = geom['MATCOD'][region]-1
    zones = geom['MAT1D']-1
    with _open_xsm(work/'closed_axial.xsm') as x:
        leak = read_array(x, x.root, 'SPOT-X-L', (3, NG), 4)[:, group]
        assert (read_array(x, x.root, 'SPOT-X-RANK', NG, 1) == 2).all()
        address, words, kind = list_handles(x, x.root, 'FLUX64', NG)[group]
        assert kind == 4
        seed_phi = np.frombuffer(x.read(address, words), '<f8')[geom['KEYFLX'][region]-1]
        assert np.all(seed_phi > 0)
    total, scatter, fission, _ = original_xs()
    # Every off-group coefficient into group 1 and every fission contribution is zero.
    other = np.arange(NG) != group
    plane_mixtures = np.unique(materials)
    assert plane_mixtures.size == 3
    assert not np.any(scatter[plane_mixtures][:, other, group, :])
    assert not np.any(fission[plane_mixtures])
    with _open_xsm(MACRO) as x:
        for row in directories(x, x.root, 'GROUP', NG):
            nu = vector(x, row, 'NUSIGF').reshape(32, 18)
            assert not nu[:, plane_mixtures].any()
        row = directories(x, x.root, 'GROUP', NG)[group]
        corr = vector(x, row, 'TRANC')
    tx, s0, radial_phi = [], [], []
    with _open_xsm(work/'closed_snapshots.xsm') as x:
        tracks, systems, libraries, fluxes = (directories(x, x.root, key, 3)
                                              for key in ('TRACK', 'SYSTEM', 'MICROLIB2', 'FLUX'))
        for zone, (rad_track, system, library, flux) in enumerate(zip(tracks, systems, libraries, fluxes, strict=True)):
            m = int(vector(x, rad_track, 'MATCOD', 1)[region])-1
            key = int(vector(x, rad_track, 'KEYFLX', 1)[region])-1
            authority = x.directory(flux['SPOT-R64'][0])
            address, words, kind = list_handles(x, authority, 'FLUX', NG)[group]
            assert kind == 4 and key >= 0
            value = np.frombuffer(x.read(address, words), '<f8')[key]
            assert value > 0
            radial_phi.append(float(value))
            axial_mix = 6*zone + m
            assert np.all(materials[zones == zone] == axial_mix)
            macro = x.directory(library['MACROLIB'][0])
            blocks = directories(x, macro, 'GROUP', NG)
            for row in blocks:
                assert not vector(x, row, 'NUSIGF').reshape(-1, 6)[:, m].any()
            row = blocks[group]
            count = int(vector(x, row, 'NJJS00', 1)[m])
            first = int(vector(x, row, 'IJJS00', 1)[m])-1
            offset = int(vector(x, row, 'IPOS00', 1)[m])-1
            donors = first - np.arange(count)
            coefficients = vector(x, row, 'SCAT00')[offset:offset+count]
            assert not np.any(coefficients[donors != group])
            radial_row = directories(x, system, 'GROUP', NG)[group]
            t = vector(x, radial_row, 'DRAGON-TXSC')[1+m]
            s = vector(x, radial_row, 'SPOT-S0-PHYS')[1+m]
            assert t == np.float32(total[axial_mix, group])-corr[axial_mix]
            assert s == np.float32(scatter[axial_mix,group,group,0])-corr[axial_mix]
            assert read_array(x, system, 'SPOT-L1-RAW', 1, 1).item() == 1
            tx.append(float(t))
            s0.append(float(s))
    # The nonzero returned radial flux cancels from q/u since q is exactly zero.
    # These are the leakages of the newly initialized next branch, not map 19.
    radial = -np.array(tx) + np.array(s0) - leak
    h = geom['VOL1D'].astype(float)
    mn = pl*(np.array([1., 3., 5.])/2)
    dn = pl.T*w
    matrix = face_matrix(mu, mn, dn, h, materials, total[:,group],
                         scatter[:,group,group,:], radial[zones])
    u, singular, vt = np.linalg.svd(matrix)
    reconstruction_error = np.linalg.norm(matrix-(u*singular)@vt, ord='fro')
    orthogonality = max(np.linalg.norm(q.T@q - np.eye(len(q)), ord='fro') for q in (u, vt.T))
    assert reconstruction_error < 1e-12 and orthogonality < 1e-12
    # Only the P0 response changes with L. The two-neighbour face-to-cell average
    # has spectral norm at most one. Weyl then gives a ball of regularity in L.
    lipschitz = np.max(h)*np.linalg.norm(mn[:,0])*np.linalg.norm(dn[0])
    report = dict(
        group_one_based=group+1, radial_region_one_based=region+1,
        wall_region_one_based=wall_region, axial_mixtures_one_based=(plane_mixtures+1).tolist(),
        source_evidence='Each local nu-fission component is zero. Every incoming off-group P0/P1/P2 transfer in the axial library and incoming off-group P0 transfer in the three original radial libraries is zero.',
        map20_rank2_axial_scalar_flux_by_layer=seed_phi.tolist(),
        map20_returned_radial_scalar_flux_by_zone=radial_phi,
        map20_leakage_per_cm=leak.tolist(), radial_total_per_cm=tx, radial_physical_self_P0_per_cm=s0,
        next_radial_response_per_cm=radial.tolist(), unknown_end_face_values=len(matrix),
        axial_layer_equations=8*NZ, incident_vacuum_equations=8,
        sigma_min=singular[-1], sigma_max=singular[0], condition_number_2=singular[0]/singular[-1],
        svd_frobenius_reconstruction_error=reconstruction_error, svd_orthogonality_defect=orthogonality,
        spectral_norm_bound_per_unit_change_in_leakage=lipschitz,
        nonsingular_for_leakage_supnorm_distance_below_per_cm=singular[-1]/lipschitz,
        outcome='For the first physical-full-rank Picard image of CLOSED/20, any admissible radial return gives the same response on this column. The source is zero and the axial face matrix is nonsingular. Its only solution has zero scalar flux in this active group/region in all 12 layers and fails the original strict positivity condition.',
        scope='This is a matrix assembly/SVD for one isolated group and column, not a transport run. The conclusion for a changed leakage only extends within the stated open ball holding the other coefficients fixed. No full-rank nonlinear fixed point or POD output error is calculated.',
        inputs_sha256={p.name:digest(p) for p in (work/'closed_axial.xsm',work/'closed_snapshots.xsm',
                      track,work/'initial_axial_macrolib.xsm',wall_record,work/'axial_bindings.json')})
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', action='store_true')
    args = parser.parse_args()
    work = ART/'d4a-wall-p1-20261121/map20'
    report = score(work)
    if args.save:
        write_atomically(work/'full_rank_first_step.json', json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps(report, indent=2, allow_nan=False))
