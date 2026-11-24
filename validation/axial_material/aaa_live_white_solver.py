"""Fixed-other-group solve of the corrected AAA diamond-difference equation.

The native blocks contain implicit in-group scattering and radial terms. In the
measured mode only the original lateral matrix is removed. Its replacement is
the response to external forcing plus the regional feedback of the current
trial moments. Each application solves the white face/layer return equation.
"""
import csv
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import numpy as np
from scipy.linalg import lu_factor, lu_solve
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import LinearOperator, gmres, splu

from aaa_white_return_batch import ROOT
from aaa_white_return_binding import _assemble, assemble, native_blocks, read_group, relative_row_defect
from aaa_white_return_ports import _open_action, apply_white_ports
from aaa_white_return_replay import checked_action, frozen_drive, measured_group_grid


def qualified_kernel(number, requested_path, grid):
    with (ROOT / 'group_checks.csv').open(newline='') as records:
        matches = [row for row in csv.DictReader(records) if int(row['group']) == number]
    if len(matches) != 1 or matches[0]['group_signature'] != grid.group_signature:
        raise ValueError('No unique qualified AAA response for this group')
    record = matches[0]
    path = ROOT / record['response_path'] if requested_path is None else Path(requested_path)
    payload = path.read_bytes()
    digest = sha256(payload).hexdigest()
    if digest != record['response_sha256']:
        raise ValueError(f'Qualified response checksum mismatch for group {number}')
    return np.load(BytesIO(payload), allow_pickle=False), digest


def sparse_blocks(blocks):
    """Flatten the three native face blocks without changing their angular row convention."""
    na, nf = blocks.shape[1], blocks.shape[-1]
    rows, cols, values = [], [], []
    for offset, block in zip((-1, 0, 1), blocks, strict=True):
        i, j, z = np.nonzero(block)
        rows.append(i * nf + z)
        cols.append(j * nf + z + offset)
        values.append(block[i, j, z])
    return coo_matrix((np.concatenate(values), (np.concatenate(rows), np.concatenate(cols))),
                      shape=(na * nf, na * nf)).tocsc()


def regional_scatter_and_radial(field, modal_flux):
    """Regional P0–P2 scattering on current flux and the outgoing radial P0 term."""
    regional_flux = modal_flux[:, :, None] * field['basis'][:, 0].astype(float)
    scatter = field['sgas'][field['mat']].transpose(2, 0, 1) * regional_flux
    radial = field['radial2d'][:, field['mat1d'] - 1].T * regional_flux[0]
    return scatter, radial


def feedback_source(field, modal_flux):
    moments, radial = regional_scatter_and_radial(field, modal_flux)
    moments[0] -= radial
    return np.einsum('sl,lzr->srz', field['mn'], moments)


def cell_from(face):
    return 0.5 * (face[:, 1:] + face[:, :-1])


class LiveWall:
    """Linear region-to-sidewall and sidewall-return action for a single bound group."""

    def __init__(self, group, response=None, saved_source=None):
        f = group.field
        if saved_source is None:
            saved_source, _ = frozen_drive(f)
        self.grid = measured_group_grid(group.number)
        grid = self.grid
        np.testing.assert_array_equal(grid.mu, f['mu'])
        np.testing.assert_array_equal(grid.w, f['w'])
        np.testing.assert_array_equal(f['total'][f['mat']], np.broadcast_to(grid.sigma, (48, 8)))
        self.opposite = f['opposite'] - 1
        np.testing.assert_array_equal(grid.mu[self.opposite], -grid.mu)
        self.side_basis = float(f['basis'][f['white_row'].item() - 1, 0])
        self.area = f['vol2d'].sum(dtype=float)
        self.dz = float(f['vol1d'][0])
        self.omega = grid.w.astype(float) / 2
        self.normalizer = grid.measure.sum(axis=0)
        self.args = (grid.measure, grid.mu, self.omega, self.side_basis, self.area, self.dz)
        data, self.digest = qualified_kernel(group.number, response, grid)
        with data:
            if (data['group'].item() != group.number or
                    data['group_signature'].item() != grid.group_signature or
                    data['schema'].item() != 'AAA-first-layer-directed-v1'):
                raise ValueError('White response identity mismatch')
            np.testing.assert_array_equal(data['measure'], grid.measure)
            self.kernel = data['kernel']
            reference = checked_action(self.kernel, saved_source, *self.args, data,
                                       volume_measure=grid.volume_measure)
        transfer = apply_white_ports(self.kernel, saved_source, *self.args)['transfer']
        self.factor = lu_factor(np.eye(transfer.shape[0]) - transfer)
        np.testing.assert_allclose(self.action(saved_source)['weak_wall'], reference, rtol=0,
                                   atol=5e-13 * abs(reference).max())

    def action(self, q):
        direct = _open_action(self.kernel[..., :8], q[..., None], self.opposite)[..., 0]
        drive = (direct.sum(axis=0) / self.normalizer).ravel()
        amplitude = lu_solve(self.factor, drive).reshape(self.normalizer.shape)
        amplitudes = np.broadcast_to(amplitude, self.grid.measure.shape)
        outgoing = direct + _open_action(self.kernel[..., 8:], amplitudes[..., None], self.opposite)[..., 0]
        incoming = self.grid.measure * amplitudes
        net = (outgoing - incoming).sum(axis=1)
        weak = self.side_basis * net / (self.omega[:, None] * self.area * self.dz)
        return dict(amplitude=amplitude, incoming=incoming, outgoing=outgoing, weak_wall=weak)


def wall_rows(field, weak):
    rows = np.zeros((32, 49))
    positive = field['mu'] > 0
    h = field['vol1d'].astype(float)
    rows[positive, 1:] = h * weak[positive]
    rows[~positive, :-1] = h * weak[~positive]
    return rows


def solve_group(number, response=None, mode='geometric', *, initial_face=None):
    """Solve one energy group at its unmodified final native external source.

    face and cell use (signed ordinate, axial face/cell). modal_flux and
    regional_flux retain the saved native moment and basis normalization.
    """
    if mode not in ('geometric', 'legacy'):
        raise ValueError('Expected geometric or legacy group wall')
    if mode == 'legacy' and response is not None:
        raise ValueError('The original wall does not take a measured response')
    group = read_group(number)
    field = group.field
    if np.any(field['mat'] <= 0):
        raise ValueError('Expected the eight active AAA regional flight sources in every layer')
    legacy, rhs = assemble(group)
    np.testing.assert_array_equal(legacy.view('u8'), native_blocks(number).view('u8'))
    legacy_matrix = sparse_blocks(legacy)
    external = np.einsum('sl,lzr->srz', field['mn'], field['qext'][0])
    saved_source, projection_defects = frozen_drive(field)
    saved_modal = field['dn'] @ cell_from(field['face'][:, 0])
    rebuilt_source = external + feedback_source(field, saved_modal)
    np.testing.assert_allclose(rebuilt_source, saved_source, rtol=0.,
                               atol=5e-15 * abs(saved_source).max())
    x0 = np.zeros(rhs.shape) if initial_face is None else np.asarray(initial_face, dtype=float)
    if x0.shape != rhs.shape or not np.isfinite(x0).all():
        raise ValueError('Initial angular face field must be finite on the native mesh')
    initial = x0.ravel()
    diagnostics = dict(group=number, mode=mode, field_sha256=group.field_sha256,
                       fixed_qext_sha256=sha256(field['qext'].tobytes()).hexdigest(),
                       saved_external_scatter_radial_projection_defects=projection_defects.tolist())
    if mode == 'legacy':
        lu = splu(legacy_matrix)
        # Also permits a real switch back, starting from the geometric solution.
        x = initial + lu.solve(rhs.ravel() - legacy_matrix @ initial)
        face = x.reshape(rhs.shape)
        initial_wall = (field['white_mode'].item() * field['white_angle']) @ cell_from(x0)
        blocks, final_rhs = legacy, rhs
    else:
        wall = LiveWall(group, response, saved_source)
        bulk, bulk_rhs = _assemble(field, np.zeros((32, 48)))
        np.testing.assert_array_equal(rhs, bulk_rhs)
        bulk_matrix = sparse_blocks(bulk)
        lu = splu(bulk_matrix)
        b = rhs.ravel() - wall_rows(field, wall.action(external)['weak_wall']).ravel()

        def matvec(x):
            modal = field['dn'] @ cell_from(x.reshape(rhs.shape))
            weak = wall.action(feedback_source(field, modal))['weak_wall']
            return bulk_matrix @ x + wall_rows(field, weak).ravel()

        op = LinearOperator(bulk_matrix.shape, matvec=matvec, dtype=float)
        preconditioner = LinearOperator(op.shape, matvec=lu.solve, dtype=float)
        residual_history = []
        x, info = gmres(op, b, x0=initial, M=preconditioner, rtol=2e-14, atol=0.,
                        restart=48, maxiter=20, callback=residual_history.append, callback_type='pr_norm')
        if info != 0 or not np.isfinite(x).all():
            raise ValueError(f'Self-consistent single-group solve failed (GMRES info {info})')
        face = x.reshape(rhs.shape)
        initial_response = wall.action(external + feedback_source(field, field['dn'] @ cell_from(x0)))
        initial_wall = initial_response['weak_wall']
        diagnostics.update(response_sha256=wall.digest, gmres_iterations=len(residual_history),
                           gmres_relative_residual=float(np.linalg.norm(matvec(x)-b)/np.linalg.norm(b)))

    # The incoming trace is prescribed vacuum. A direct solve may return exact signed zero
    # or tiny roundoff on these rows. Check the unmodified results before setting it exactly.
    positive = field['mu'] > 0
    vacuum = max(abs(face[positive, 0]).max(), abs(face[~positive, -1]).max())
    if vacuum > 2e-13*abs(face).max():
        raise ValueError('Single-group solution violates incoming vacuum data')
    face[positive, 0] = 0.
    face[~positive, -1] = 0.
    cell = cell_from(face)
    modal = field['dn'] @ cell
    q = external + feedback_source(field, modal)
    regional = modal[:, :, None] * field['basis'][:, 0].astype(float)
    result = dict(face=face, cell=cell, modal_flux=modal, regional_flux=regional, q=q)
    if mode == 'geometric':
        result.update(wall.action(q))
        diagnostics['max_updated_amplitude_absolute'] = float(
            abs(result['amplitude'] - initial_response['amplitude']).max())
        # Compare feedback terms independently before cancellation, including
        # the saved test-function sign in each material projection.
        scatter, radial = regional_scatter_and_radial(field, modal)
        test = field['weight'] * field['basis'][:, 0].astype(float)
        for name, regional_term, projected in (
            ('scatter', scatter, field['scat_projected'][0, 0] * modal),
            ('radial', radial, field['radial_projected'][0, 0] * modal[0]),
        ):
            scale = (abs(regional_term) @ abs(test)).max()
            error = abs(regional_term @ test - projected).max()
            if error > 5e-15 * scale:
                raise ValueError(f'Updated {name} does not project to the native group operator')
            diagnostics[f'updated_{name}_projection_defect'] = float(error / scale) if scale else 0.
        # Re-evaluate on the final, updated source with the pilot's independent
        # public assembly and face-current closure checks.
        independent = apply_white_ports(wall.kernel, q, *wall.args)
        for key in ('amplitude', 'outgoing', 'incoming', 'weak_wall'):
            ref = independent[key]
            np.testing.assert_allclose(result[key], ref, rtol=0., atol=5e-13*abs(ref).max())
        blocks, final_rhs = _assemble(field, result['weak_wall'])
        diagnostics['max_face_layer_balance'] = independent['balance_relative']
    else:
        result['weak_wall'] = (field['white_mode'].item() * field['white_angle']) @ cell

    row_defect = relative_row_defect(blocks, final_rhs, face)
    if not np.isfinite(row_defect) or row_defect > 5e-12:
        raise ValueError(f'Final nonlinear residual too large on a native row: {row_defect:g}')
    diagnostics.update(max_native_row_residual=row_defect,
                       preconstraint_max_vacuum=float(vacuum),
                       max_updated_weak_wall_absolute=float(abs(result['weak_wall']-initial_wall).max()))
    result['diagnostics'] = diagnostics
    return result
