"""Independent absolute-height detector quadratures on AAA group 98, layers 24 and 47."""

import argparse
import ctypes
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np

from aaa_white_return_grid import LAYERED, load_group_grid


def measure_holdouts(grid):
    idir = LAYERED / "inputs/inventory.npz"
    with np.load(idir, allow_pickle=False) as inventory:
        sizes = np.ascontiguousarray(inventory["nseg"], dtype=np.int32)
        widths = np.ascontiguousarray(inventory["planar_widths"], dtype=np.float64)
        labels = np.ascontiguousarray(inventory["nom"][:, 1:-1] - 1, dtype=np.int32)
        ent, ex = (np.ascontiguousarray(inventory[k], dtype=np.int32)
                   for k in ("entry_surface", "exit_surface"))
        weight = np.ascontiguousarray(inventory["wei"], dtype=np.float64)
    if (np.any(sizes < 3) or np.any(sizes > widths.shape[1] + 2)
            or widths.shape != labels.shape or not np.all(widths >= 0)
            or np.any((labels[widths > 0] < 0) | (labels[widths > 0] >= 8))
            or np.any((ent < 0) | (ent >= 6) | (ex < 0) | (ex >= 6))
            or np.any((widths > 0).sum(axis=1) != sizes - 2)):
        raise ValueError("Invalid track inventory")
    material = np.ascontiguousarray(grid.sigma, dtype=float)
    i_array = np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS")
    d_array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
    result = {"probe_layers": np.array([23, 46])}
    with tempfile.TemporaryDirectory() as directory:
        library = Path(directory) / "absolute-height.so"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-O3", "-fPIC",
                        "-shared", str(Path(__file__).with_suffix(".cpp")), "-o", str(library)], check=True)
        measure = ctypes.CDLL(str(library)).g98_holdout
        measure.argtypes = [ctypes.c_int, ctypes.c_int, i_array, d_array, i_array, i_array,
                            i_array, d_array, d_array, ctypes.c_double, ctypes.c_double,
                            ctypes.c_int, d_array, d_array, d_array]
        measure.restype = None
        for order in (16, 32):
            nodes, quad = np.polynomial.legendre.leggauss(order)
            scores = np.zeros((32, 2, 6, 48, 14))
            for s, (mu, w) in enumerate(zip(grid.mu, grid.w, strict=True)):
                measure(len(weight), widths.shape[1], sizes, widths, labels, ent, ex, weight,
                        material, float(mu), float(w) / 2, order, nodes, quad, scores[s])
            result[f"probe_outgoing_{order}"] = scores.transpose(1, 0, 2, 3, 4)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    grid = load_group_grid(98)
    scores = measure_holdouts(grid)
    for key in ("probe_outgoing_16", "probe_outgoing_32"):
        field = scores[key]
        if not np.isfinite(field).all() or field.min() < 0 or np.any(field.max(axis=(2, 3)) <= 0):
            raise ValueError(f"Incomplete physical holdout: {key}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        np.savez_compressed(stream, group=98, group_signature=grid.group_signature, **scores)
    print("Group 98 absolute-height open responses, orders 16 and 32, source layers 24 and 47")
