"""Aitken (vector) extrapolation of the axial leakage coefficients of a slowly converging D4-A Picard
sequence, written into a copy of the last CLOSED state (originals are never modified).

The sealed CLOSED state carries the newly returned axial leakage L_n in two places that must stay
consistent: closed_axial.xsm SPOT-X-L (REAL64, 3 x 370) and, for each plane, closed_snapshots.xsm
FLUX/SPOT-LEAK1D (its REAL32 rounding).  FLUX/LEAK1D64 (the preceding radial L_{n-1}, audit) and the
SYSTEM records are left unchanged.  With d_n = L_n - L_{n-1}, the dominant ratio r = <d_n,d_{n-1}>/<d_{n-1},d_{n-1}>
and L* = L_n + r/(1-r) d_n.  Only L changes; the next Picard map recomputes everything else from it.

  python3 d4a_leak_aitken.py PREV2 PREV1 LAST OUT     (directories with closed_axial.xsm; OUT is created)
  python3 d4a_leak_aitken.py --rre D0 D1 ... Dk OUT  (reduced-rank extrapolation over several iterates)
"""
import json
from pathlib import Path
import shutil
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path += [str(ROOT / "validation/axial_material"), str(ROOT / "validation/d4_reference")]
from d4a_3d_reference_xs import directories  # noqa: E402
from snapshot_control_preflight import _open_xsm  # noqa: E402


def leak(d):
    with _open_xsm(Path(d) / "closed_axial.xsm") as x:
        o, c, t = x.root["SPOT-X-L"]
        return np.frombuffer(x.read(o, c), "<f8").reshape(3, 370).copy(), o


def rre(dirs):
    """Reduced-rank extrapolation from iterates x_0..x_k (k = len(dirs)-2): gamma minimizes
    ||sum gamma_i u_i|| with sum gamma = 1, u_i = x_{i+1} - x_i; returns sum gamma_i x_i."""
    xs = [leak(d)[0].ravel() for d in dirs]
    U = np.stack([xs[i + 1] - xs[i] for i in range(len(xs) - 1)], axis=1)
    G = U.T @ U
    ones = np.ones(G.shape[0])
    y = np.linalg.solve(G, ones)
    gamma = y / y.sum()
    x = sum(g * xi for g, xi in zip(gamma, xs[:-1]))
    return x.reshape(3, 370), gamma


def main(*args):
    if args[0] == "--rre":
        dirs, out = args[1:-1], args[-1]
        L0, off_axial = leak(dirs[-1])
        Lx, gamma = rre(dirs)
        r, cos = float("nan"), float("nan")
        last = Path(dirs[-1])
        extra = dict(method="RRE", gamma=gamma.tolist())
    else:
        p2, p1, last, out = args
        L2, _ = leak(p2)
        L1, _ = leak(p1)
        L0, off_axial = leak(last)
        d1, d0 = L1 - L2, L0 - L1
        r = float((d0 * d1).sum() / (d1 * d1).sum())
        cos = float((d0 * d1).sum() / np.linalg.norm(d0) / np.linalg.norm(d1))
        if not (0.0 < r < 0.995) or cos < float(__import__("os").environ.get("AITKEN_MIN_COS", "0.95")):
            raise SystemExit(f"no single dominant slow mode (r={r}, cos={cos}); not extrapolating")
        Lx = L0 + r / (1 - r) * d0
        extra = dict(method="Aitken")
    out = Path(out)
    out.mkdir(parents=False, exist_ok=False)
    last = Path(last)
    for name in ("closed_axial.xsm", "closed_snapshots.xsm", "close.log", "gate.log", "axial_bindings.json",
                 "initial_axial_track.xsm", "initial_axial_macrolib.xsm", "basis_reference.xsm", "route_contract.xsm",
                 "initial_radial_track.bin"):
        src = last / name
        if src.exists():
            shutil.copy2(src.resolve(), out / name)
    ax = bytearray((out / "closed_axial.xsm").read_bytes())
    ax[4 * off_axial:4 * off_axial + 8 * Lx.size] = Lx.astype("<f8").tobytes()
    (out / "closed_axial.xsm").write_bytes(bytes(ax))
    snap = bytearray((out / "closed_snapshots.xsm").read_bytes())
    with _open_xsm(last / "closed_snapshots.xsm") as x:
        for z, f in enumerate(directories(x, x.root, "FLUX", 3)):
            o, c, t = f["SPOT-LEAK1D"]
            if (t, c) != (2, 370) or not np.array_equal(np.frombuffer(x.read(o, c), "<f4"), L0[z].astype("<f4")):
                raise SystemExit("unexpected SPOT-LEAK1D layout")
            snap[4 * o:4 * o + 4 * c] = Lx[z].astype("<f4").tobytes()
    (out / "closed_snapshots.xsm").write_bytes(bytes(snap))
    res = dict(inputs=[str(a) for a in args], ratio=r, cos=cos, factor=(r / (1 - r) if r == r else None), **extra,
               max_shift=float(np.abs(Lx - L0).max()), max_shift_relative=float(np.abs(Lx - L0).max() / np.abs(L0).max()))
    (out / "aitken.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res))


if __name__ == "__main__":
    main(*sys.argv[1:])
