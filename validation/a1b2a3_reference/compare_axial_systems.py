"""Compare the A1-B2-A3 native (SPOOPP64/PACK/RCON) and factory (ASM SPOD 1 FIXB) initial axial systems term by term.

Read-only. Prints, per record, how the two saved L_PIJ systems differ across the
370 groups, plus root records (removal diagnostics, ranks).
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "validation/d4_reference"))
sys.path.append(str(ROOT / "validation/axial_material"))
from d4a_3d_reference_xs import directories  # noqa: E402
from snapshot_control_preflight import _open_xsm  # noqa: E402

NATIVE = ROOT / "validation/artifacts/a1b2a3-gate-test-20261101/context/initial_system.xsm"
FACTORY = ROOT / "validation/artifacts/aba-picard-unqualified-20261126/bootstrap/initial_system.xsm"
DTYPES = {1: "<i4", 2: "<f4", 4: "<f8"}


def read(x, d, key):
    off, n, t = d[key]
    if t not in DTYPES:
        return None
    return np.frombuffer(x.read(off, n), DTYPES[t]).copy()     # n counts 32-bit words for every type


def load(path):
    with _open_xsm(path) as x:
        root = {k: read(x, x.root, k) for k in x.root if x.root[k][2] in DTYPES}
        groups = []
        for g in directories(x, x.root, "GROUP", 370):
            groups.append({k: read(x, g, k) for k in g if g[k][2] in DTYPES})
    return root, groups


def main():
    rn, gn = load(NATIVE)
    rf, gf = load(FACTORY)
    out = {"root": {}, "group": {}}
    for k in sorted(set(rn) | set(rf)):
        a, b = rn.get(k), rf.get(k)
        if a is None or b is None or a.shape != b.shape:
            out["root"][k] = dict(native=None if a is None else a.shape, factory=None if b is None else b.shape)
            continue
        out["root"][k] = dict(identical=bool(np.array_equal(a, b)),
                              max_abs=float(np.max(abs(a.astype(float) - b.astype(float)))) if a.size else 0.0)
    for k in sorted(set(gn[0]) | set(gf[0])):
        rows = []
        for g in range(370):
            a, b = gn[g].get(k), gf[g].get(k)
            if a is None or b is None or a.shape != b.shape:
                rows.append(None)
                continue
            a, b = a.astype(float), b.astype(float)
            rows.append(float(np.max(abs(a - b)) / max(np.max(abs(b)), 1e-300)))
        valid = [r for r in rows if r is not None]
        out["group"][k] = dict(groups_compared=len(valid), identical_groups=sum(r == 0 for r in valid),
                               max_rel=max(valid) if valid else None,
                               worst_group=int(np.argmax([r if r is not None else -1 for r in rows]) + 1) if valid else None,
                               shapes=[None if gn[0].get(k) is None else gn[0][k].shape,
                                       None if gf[0].get(k) is None else gf[0][k].shape])
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
