"""Compare angular allocations of the same G80 radial action, without clipping.

The directional lift uses the measured scalar C as a sensitivity control on each SN
ordinate. It keeps the native P0 exchange for every trial field; it does not identify
the angular response of the four-polar planar tracks or imply a positive generator.
"""
from hashlib import file_digest
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.linalg import expm, lu_factor, lu_solve

from aaa_helium_currents import INVENTORY
from aaa_helium_exchange_solver import OUTPUT as PREVIOUS
from aaa_white_return_binding import NA, NZ, read_group
from aaa_g80_spatial_control import characteristic_left_weight


NR = 8
SIZE = NA * NR
OUTPUT = PREVIOUS.parent / 'aaa-g080-negative-endfaces-20261118'


def kinetic_matrix(f, z, radial, direction_wise):
    # Matrix order is angle-major with eight physical regions per direction.
    eye_angle, eye_region = np.eye(NA), np.eye(NR)
    mats = f['mat'][z]
    total = np.diag(f['total'][mats].astype(float))
    k = np.kron(eye_angle, total)
    for ell in range(3):
        k -= np.kron(np.outer(f['mn'][:, ell], f['dn'][ell]), np.diag(f['sgas'][mats, ell]))
    wall = np.zeros(NR)
    rwall = int(f['white_row'].item())-1
    wall[rwall] = 1 / f['weight'][rwall]
    k += np.kron(f['white_angle'], np.diag(wall))
    p0 = np.outer(f['mn'][:, 0], f['dn'][0])
    # Stored single-precision weights integrate one to 1.9999999906867743.
    lift = eye_angle*(f['dn'][0] @ f['mn'][:, 0]) if direction_wise else p0
    return k + np.kron(lift, radial)


def solve(f, radial, scheme, direction_wise):
    """Solve the conservative 48-layer angular matrix using block elimination."""
    left_weight = characteristic_left_weight(f, scheme)
    if left_weight.shape != (NA, NZ, NR):
        raise ValueError("Unexpected angular mean weights")
    h = f['vol1d'].astype(float)
    mu = f['mu'].astype(float)
    streaming = np.diag(np.repeat(mu, NR))
    q = np.einsum('al,lzr->zar', f['mn'], f['qext'][0])
    # The three 16-layer planes have fixed materials and radial matrices.
    matrices = {}
    def layer_blocks(z):
        key = int(f['mat1d'][z])
        if key not in matrices:
            k = kinetic_matrix(f, z, radial[z], direction_wise)
            weights = left_weight[:, z].reshape(SIZE)
            matrices[key] = (h[z]*k*weights - streaming, h[z]*k*(1.-weights) + streaming)
        return matrices[key]

    pos = np.repeat(mu > 0, NR)
    ids = np.arange(SIZE)
    transfer = np.empty((NZ, SIZE, SIZE))
    offsets = np.empty((NZ+1, SIZE))
    for face in range(NZ+1):
        diag = np.zeros((SIZE, SIZE))
        upper = np.zeros_like(diag)
        b = np.zeros(SIZE)
        if face == 0:
            diag[ids[pos], ids[pos]] = 1.
        else:
            low, right = layer_blocks(face-1)
            diag[pos] = right[pos] - low[pos] @ transfer[face-1]
            b[pos] = (h[face-1]*q[face-1].ravel()[pos] -
                      low[pos] @ offsets[face-1])
        if face == NZ:
            diag[ids[~pos], ids[~pos]] = 1.
        else:
            low, right = layer_blocks(face)
            diag[~pos] = low[~pos]
            upper[~pos] = right[~pos]
            b[~pos] = h[face]*q[face].ravel()[~pos]
        # Eliminate the prescribed vacuum data from the endpoints before LU.
        # This enforces the zero incident boundary condition algebraically.
        free = ~pos if face == 0 else pos if face == NZ else np.ones(SIZE, dtype=bool)
        lu = lu_factor(diag[np.ix_(free, free)])
        offsets[face] = 0.
        offsets[face, free] = lu_solve(lu, b[free])
        if face < NZ:
            transfer[face] = 0.
            transfer[face, free] = lu_solve(lu, upper[free])
    x = offsets.copy()
    for face in range(NZ-1, -1, -1):
        x[face] -= transfer[face] @ x[face+1]
    faces = x.reshape(NZ+1, NA, NR).transpose(1, 0, 2)
    cell = left_weight*faces[:, :-1]+(1.-left_weight)*faces[:, 1:]
    p0 = np.einsum('a,azr->zr', f['dn'][0], cell)
    return faces, cell, p0


def audit(f, radial, fields, direction_wise):
    """Reconstruct signed cell and angular budgets without using the solver matrix."""
    face, cell, phi = fields
    m, d = f['mn'], f['dn']
    h, mu = f['vol1d'].astype(float), f['mu'].astype(float)
    moment = np.einsum('la,azr->lzr', d, cell)
    fixed = np.einsum('al,lzr->azr', m, f['qext'][0])
    scatter = np.einsum('al,zrl,lzr->azr', m, f['sgas'][f['mat']].astype(float), moment)
    absorb = cell*f['total'][f['mat']].astype(float)
    stream = mu[:, None, None]*np.diff(face, axis=1)/h[None, :, None]
    wall = np.zeros_like(cell)
    rwall = f['white_row'].item()-1
    wall[:, :, rwall] = (f['white_angle'] @ cell[:, :, rwall])/f['weight'][rwall]
    factor = d[0] @ m[:, 0]
    exchange0 = np.einsum('zrs,zs->zr', radial, phi)
    if direction_wise:
        exchange = factor*np.einsum('zrs,azs->azr', radial, cell)
    else:
        exchange = m[:, 0, None, None]*exchange0
    resid = stream + absorb + wall + exchange - fixed - scatter
    peak = abs(fixed).max()
    projection = (np.einsum('a,azr->zr', d[0], exchange) - factor*exchange0)
    balance = np.einsum('r,a,azr->z', f['vol2d'].astype(float), d[0], resid)
    source = np.einsum('r,a,azr->z', f['vol2d'].astype(float), d[0], fixed)
    radial_net = np.einsum('r,a,azr->z', f['vol2d'].astype(float), d[0], exchange)
    checks = dict(max_angular_equation_error_over_peak_source=float(abs(resid).max()/peak),
                  max_scalar_exchange_moment_error_over_peak_source=float(abs(projection).max()/peak),
                  max_abs_layer_balance_relative=float(np.max(abs(balance/source))),
                  vacuum_max=float(max(np.abs(face[mu>0,0]).max(), np.abs(face[mu<0,-1]).max())),
                  negative_face_count=int((face<0).sum()), negative_cell_angle_count=int((cell<0).sum()),
                  minimum_face=float(face.min()), minimum_cell_angle=float(cell.min()),
                  minimum_cell_scalar=float(phi.min()))
    if max(checks[k] for k in list(checks)[:4]) > 2e-9 or not np.isfinite(face).all():
        raise ValueError(f"Angular/control equation check failed: {checks}")
    # The native white-wall scalar C has a finite quadrature/rounding deficit.
    # Retain it in the physical ledger; do not redistribute it among angles.
    checks['max_abs_all_region_radial_net_over_external_source'] = float(np.max(abs(radial_net/source)))
    ends = []
    for sign, z in ((-1,0), (1,-1)):
        take = sign*mu > 0
        out = face[take, z]
        measure = d[0, take, None]*f['vol2d'][None, :]
        signed = float((measure*out).sum())
        ends.append(dict(net_strength=signed, negative_count=int((out<0).sum()),
                         negative_strength=float((measure*np.minimum(out,0)).sum()), minimum=float(out.min())))
    checks['ends'] = ends
    return checks


def main():
    previous = PREVIOUS / 'exchange_fields.npz'
    with previous.open('rb') as stream:
        digest = file_digest(stream, 'sha256').hexdigest()
    if digest != json.loads((PREVIOUS/'exchange_solver.json').read_text())['exchange_fields_sha256']:
        raise ValueError("Incorrect original radial field")
    f = read_group(80).field
    d = f['radial2d'][:, f['mat1d']-1].T
    radial = {'frozen': np.eye(NR)[None, :, :]*d[:, :, None]}
    with np.load(previous, allow_pickle=False) as saved:
        radial['updated'] = np.broadcast_to(saved['radial_C'], (NZ, NR, NR))
        archived = {arm: saved[arm+'_face'] for arm in radial}
    with np.load(INVENTORY, allow_pickle=False) as raw:
        polar_secants = raw['zmu'].tolist()
    report = dict(previous_fields_sha256=digest, radial_planar_polar_secants=polar_secants,
                  native_scalar_quadrature_weight_sum=float(f['dn'][0].sum()),
                  sensitivity_closure="On each angle use (0.5 sum w) C psi, so its weighted sum matches the archived P0 radial term for every trial field.",
                  cases={})
    # A positive off-diagonal H provides a negative response to a sufficiently
    # short positive path for at least one positive unit incoming direction.
    H = radial['updated'][0] + np.diag(f['total'][f['mat'][0]])
    off = H.copy()
    np.fill_diagonal(off, 0.)
    i, j = np.unravel_index(np.argmax(off), off.shape)
    ds = 1e-5
    report['short_path_witness'] = dict(receiver_region=int(i+1), source_region=int(j+1),
        positive_H_off_diagonal=float(H[i,j]), path_cm=ds,
        exp_minus_path_H_entry=float(expm(-ds*H)[i,j]))
    arrays = {}
    for scheme in ('diamond', 'characteristic'):
        for arm, op in radial.items():
            key = scheme+'_'+arm
            fields = solve(f, op, scheme, True)
            report['cases'][key] = audit(f, op, fields, True)
            arrays.update({key+'_'+name:field for name,field in zip(('face','cell','scalar'),fields,strict=True)})
            if scheme == 'diamond':
                p0 = solve(f, op, scheme, False)
                check = float(abs(p0[0]-archived[arm]).max() / abs(archived[arm]).max())
                if check > 2e-10:
                    raise ValueError(f"Original P0 replay failed: {check}")
                report['cases'][key]['p0_rollback_relative'] = check
    OUTPUT.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT) as tmp:
        root = Path(tmp)
        np.savez_compressed(root/'angular_fields.npz', group=80, **arrays)
        with (root/'angular_fields.npz').open('rb') as stream:
            report['fields_sha256'] = file_digest(stream,'sha256').hexdigest()
        (root/'angular.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
        for name in ('angular_fields.npz','angular.json'):
            (root/name).replace(OUTPUT/name)


if __name__ == '__main__':
    main()
