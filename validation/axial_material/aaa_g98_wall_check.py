"""Measure the G98 non-symmetric positive source at its imposed white inflow.

Use direct particle birth-to-first-exit probabilities in the finite prism.
The measured seed supplies the imposed white amplitude. A separate forward
integration scores the outgoing currents, collisions and vacuum exits.
"""

import argparse
import ctypes
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np

from aaa_white_return_grid import ART, LAYERED, load_group_grid
from aaa_white_return_ports import apply_white_ports

OUT = ART / 'aaa-g98-white-sidewall-20261118'


def positive_source(mu):
    z, r = np.arange(48)[None, None, :], np.arange(8)[None, :, None]
    # All cells remain positive, with enhanced upper-layer emission, an interior
    # dip and a signed angular component that distinguishes opposite ordinates.
    return (0.5 + (1 + r) / 12 + (z + 0.25) / 65 + 0.19 * mu[:, None, None]
            + 0.45 * (z == 45) * (1 + r / 8) - 0.29 * (z == 14)
            + 0.19 * (z == 29) * mu[:, None, None])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default_kernel = OUT / "kernel.npz"
    if not default_kernel.is_file():
        default_kernel = OUT / "response.npz"
    parser.add_argument("--kernel", type=Path, default=default_kernel,
                        help="measured G98 kernel or combined response NPZ")
    parser.add_argument("--output-dir", type=Path, default=OUT,
                        help="directory for the independent NPZ and JSON")
    args_cli = parser.parse_args()
    grid = load_group_grid(98)
    q = np.ascontiguousarray(positive_source(grid.mu), dtype=np.float64)
    omega = grid.w.astype(float)/2
    with np.load(args_cli.kernel, allow_pickle=False) as save:
        if save['group'].item() != 98 or save['group_signature'].item() != grid.group_signature:
            raise ValueError('G98 kernel differs from target grid')
        modeled = apply_white_ports(save['kernel'], q, grid.measure, grid.mu,
                                    omega, 1., 1., 3.125)
    amplitude = np.ascontiguousarray(modeled['amplitude'])
    inflow = grid.measure * amplitude
    normalizer = inflow.sum(axis=0)
    independent_birth = np.sum(grid.volume_measure*q)
    with np.load(LAYERED/'inputs/inventory.npz') as inv:
        tracks = (inv['nseg']-2, inv['nom'][:, 1:-1]-1, inv['planar_widths'],
                  inv['wei'], inv['entry_surface'], inv['exit_surface'])
    nrays = len(tracks[0])
    if nrays!=11364:
        raise ValueError('Expected complete AAA track set')
    file = Path(__file__).with_suffix('.cpp')
    reports = {}
    previous = None
    with tempfile.TemporaryDirectory() as temp:
        lib = Path(temp)/'g98check.dylib'
        subprocess.run(['c++','-std=c++17','-O3','-ffp-contract=off','-shared','-fPIC',str(file),'-o',str(lib)],
                       check=True)
        native = ctypes.CDLL(str(lib)).g98_check
        i = np.ctypeslib.ndpointer(dtype=np.int32, flags='C_CONTIGUOUS')
        d = np.ctypeslib.ndpointer(dtype=np.float64, flags='C_CONTIGUOUS')
        native.argtypes = [ctypes.c_int,i,i,d,d,i,i,d,d,d,d,d,ctypes.c_int,d,d,d,d]
        native.restype = ctypes.c_int
        args = [np.ascontiguousarray(v, dtype=dtype) for v,dtype in
                zip((*tracks,grid.mu,omega,grid.sigma,q,amplitude),
                    (np.int32,np.int32,float,float,np.int32,np.int32,float,float,float,float,float),
                    strict=True)]
        for order in (16,32):
            gn,gw = np.polynomial.legendre.leggauss(order)
            outgoing = np.zeros((32,6,48))
            ray_tallies = np.zeros((32,nrays,5))
            ret = native(nrays,*args,order,gn,gw,outgoing,ray_tallies)
            if ret:
                raise RuntimeError(f'G98 first-exit scorer failed with code {ret}')
            birth,side_in,collision,bottom,top = np.ascontiguousarray(ray_tallies.reshape(-1,5).T).sum(axis=1)
            angular = np.max(abs(outgoing-modeled['outgoing']).max(axis=0)/outgoing.max(axis=0))
            balance = np.max(abs(outgoing.sum(axis=0)-normalizer)/(outgoing.sum(axis=0)+normalizer))
            birth_err = abs(birth-independent_birth)/independent_birth
            inflow_err = abs(side_in-inflow.sum())/side_in
            physical = abs(birth-collision-bottom-top)/birth
            gross = abs(birth+side_in-collision-outgoing.sum()-bottom-top)/(birth+side_in)
            reports[order] = dict(directional_outgoing_relative=float(angular), face_layer_relative=float(balance),
                                  global_relative=float(physical), open_global_relative=float(gross),
                                  birth_relative=float(birth_err), side_in_relative=float(inflow_err),
                                  birth=float(birth), collision=float(collision), bottom=float(bottom), top=float(top))
            if previous is not None:
                last_out,last_scores = previous
                reports[order]['outgoing_order_difference'] = float(np.max(abs(outgoing-last_out).max(axis=0)/outgoing.max(axis=0)))
                totals = np.array([birth,collision,bottom,top])
                reports[order]['tally_order_difference'] = float(np.max(abs(totals-last_scores)/totals))
            previous=(outgoing,np.array([birth,collision,bottom,top]))
            print(f'G98 emitter integration order {order}: {reports[order]}',flush=True)
    if (min(outgoing.min(),birth,collision,bottom,top)<=0 or
            max(angular,balance,birth_err,inflow_err,reports[32]['outgoing_order_difference'],
                reports[32]['tally_order_difference'])>=5e-12 or max(gross,physical)>=1e-10):
        raise ValueError('G98 independent positive-source checks failed')
    args_cli.output_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args_cli.output_dir/'independent.npz',group=98,group_signature=grid.group_signature,check_q=q,check_outgoing=outgoing,check_birth=birth,
                        check_collision=collision,check_escape=np.array([bottom,top]),
                        check_amplitude=amplitude,check_incoming=inflow)
    (args_cli.output_dir/'independent.json').write_text(json.dumps(reports,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
