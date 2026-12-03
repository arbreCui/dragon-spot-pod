#!/usr/bin/env python3
"""SPOT rank-m opt-in inputs for the IRENA axial case (2026-12-02).

  action  MACRO TRACKS BASIS OUT.txt   projected closed-white radial action A(n,a,m,b,zone,group) on BASIS
                                       (d4a_projected_action.py with the IRENA materials and tracks)
  wall    MACRO TRACKS BASIS SNAP OUT  group-coupled chain-matched wall-P1 factor per (zone, group) on BASIS
                                       (d4a_wall_chain_factor_coupled.py with the IRENA zones): writes OUT.npy (3, 370)
                                       and OUT.txt (SPOT_D4A_WALL_FACTOR format)

Wall factor sources per zone: q_g,r = sum_h S0_r(h->g) phi_h,r + (chi nu-sigma-f phi)_g,r / k_snap from the IRENA
macrolib and the snapshot flux (no axial leakage in these snapshots).  The plenum has no fission; its snapshot
flux comes from a 1e-6 MOX-trace lattice, so its q is the in-scatter plus a spatially uniform source per group
that closes the snapshot's own group balance (white walls).
"""
import os
for _n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_n, "6")
import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import irena_mg as im  # noqa: E402
from d4a_3d_reference_xs import directories, vector  # noqa: E402
from d4a_map9_leakage import _open_xsm, list_handles  # noqa: E402

NG, NR = im.NG, im.NR


def snapshot_flux(path):
    """(3, G, R) region fluxes and the three snapshot k of the IRENA archive."""
    ns = im.NSNAP
    out = np.empty((ns, NG, NR)); ks = []
    with _open_xsm(path) as x:
        tracks = directories(x, x.root, "TRACK", ns)
        fluxes = directories(x, x.root, "FLUX", ns)
        for s in range(ns):
            regions = vector(x, tracks[s], "KEYFLX$ANIS", 1)[:NR] - 1
            f = fluxes[s]
            ks.append(float(vector(x, f, "K-EFFECTIVE")[0]))
            for g, (loc, size, kind) in enumerate(list_handles(x, f, "FLUX", NG)):
                field = np.frombuffer(x.read(loc, size), "<f4" if kind == 2 else "<f8")
                out[s, g] = field[regions]
    return out, ks


def cmd_action(a):
    mg = im.IrenaMG(a.macro, a.tracks, basis=a.basis, load_tracks=False)
    base = mg.base
    na = len(base.mu)
    w = base.area / base.area.sum()
    nm = mg.basis.shape[2]
    P = np.zeros((NG, im.NSNAP, nm, na, nm, na))
    cons = []
    t0 = time.time()
    for g in range(NG):
        A = mg.action(g)
        trial = np.kron(np.eye(na), mg.basis[g])
        test = np.kron(np.eye(na), mg.basis[g].T * w)
        for z in range(im.NSNAP):
            M = test @ A[z] @ trial
            P[g, z] = M.reshape(na, nm, na, nm).transpose(3, 2, 1, 0)
            col = np.einsum("n,i,nimj->mj", base.dn[0], w, A[z].reshape(na, NR, na, NR))
            cons.append(float(np.abs(col).max() / max(np.abs(A[z]).max(), 1e-300)))
        if (g + 1) % 74 == 0:
            print(f"group {g + 1}, {time.time() - t0:.0f} s", flush=True)
    np.savetxt(a.out, P.ravel(), fmt="%.17e")
    Path(a.out).with_suffix(".json").write_text(json.dumps(dict(
        macro=str(a.macro), tracks=str(a.tracks), basis=str(a.basis), rank=nm, conservation_max_relative=max(cons),
        seconds=time.time() - t0, layout="A(n,a,m,b,zone,group), n fastest"), indent=1) + "\n")


def zone_sources(mg, flux, ks):
    """sig (G,R), q (G,R), s1 (R,H,G) per snapshot zone."""
    out = []
    for z in range(im.NSNAP):
        mats = 6 * z + mg.mix2d
        sig = mg.total[mats].T
        phi = flux[z]                                                   # (G, R)
        s0 = mg.scatter[mats, :, :, 0]                                  # (R, H, G)
        q = np.einsum("rhg,hr->gr", s0, phi)
        fis = mg.fission[mats]                                          # (R, H, G)
        fsrc = np.einsum("rhg,hr->gr", fis, phi) / ks[z]
        if fsrc.sum() > 1e-3 * (sig * phi).sum():                       # fuel zones (not the 1e-12 SPOLIB padding)
            q += fsrc
        else:
            a = mg.area
            deficit = (sig * phi - q) @ a / a.sum()                     # uniform source closing each group balance
            q += deficit[:, None]
        out.append((sig, q, mg.scatter[mats, :, :, 1], phi))
    return out


def write_factor(C, path):
    """SPOT_D4A_WALL_FACTOR text for any zone count: wall_factor(4, nzone, 370), one line per (group, zone),
    the same value at the four |mu| nodes (d4a_wall_gradient_model.write_factor is fixed to three zones)."""
    with open(path, "w") as f:
        for g in range(C.shape[1]):
            for z in range(C.shape[0]):
                f.write(" ".join([f"{C[z, g]:.12e}"] * 4) + "\n")


def cmd_wall(a):
    import d4a_wall_coupled as wc
    import d4a_wall_gradient_model as wgm
    t0 = time.time()
    full = a.basis == "full"                       # full-rank chain (the reference's own factor)
    mg = im.IrenaMG(a.macro, a.tracks, basis=None if full else a.basis, load_tracks=False)
    data = mg.base
    wpos = data.angle_weight[data.mu > 0]
    flux, ks = snapshot_flux(a.snap)
    C = np.full((im.NSNAP, NG), np.nan); info = {}
    for z, (sig, q, s1, phi) in enumerate(zone_sources(mg, flux, ks)):
        print(f"zone {z + 1}: true coupled sweep", flush=True)
        jt, a0, _, mu = wc.true_coupled(sig, q, s1, wpos)
        node = np.array([int(np.argmin(abs(mu - abs(v)))) for v in data.mu])
        j_true = np.array([float(np.sum(data.angle_weight * np.abs(data.mu) * jt[g][node])) for g in range(NG)])
        psi0 = np.stack([phi[g] * (a0[g].mean() / (mg.area @ phi[g] / mg.area.sum())) for g in range(NG)])
        C[z], d = wc.chain_coupled(lambda g, z=z: mg.action(g)[z], sig, psi0, s1, j_true, data, basis=None if full else mg.basis)
        info[z] = dict(last_dC=d, no_root=int(np.isnan(C[z]).sum()), seconds=time.time() - t0)
        print(f"zone {z + 1} done {time.time() - t0:.0f}s", flush=True)
    out = Path(a.out)
    np.save(out.with_suffix(".npy"), C)
    write_factor(np.where(np.isnan(C), 1.0, C), out.with_suffix(".txt"))
    out.with_suffix(".json").write_text(json.dumps(dict(snapshot_k=ks, zones=info, seconds=time.time() - t0), indent=1) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("action"); p.add_argument("macro"); p.add_argument("tracks"); p.add_argument("basis"); p.add_argument("out")
    p = sub.add_parser("wall"); p.add_argument("macro"); p.add_argument("tracks"); p.add_argument("basis"); p.add_argument("snap"); p.add_argument("out")
    a = ap.parse_args()
    {"action": cmd_action, "wall": cmd_wall}[a.cmd](a)


if __name__ == "__main__":
    main()
