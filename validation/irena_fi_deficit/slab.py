#!/usr/bin/env python3
"""1-D slab S_N proxy (33 groups, P_L scattering, step characteristics, vacuum ends) for the single-assembly
IRENA axial case, used to find what lowers the FI share in every deterministic solution (2026-12-06).

Cross sections are given per 2.5 cm layer (62 layers, z = 0..155):
  ce        CE layer XS (ce_mgxs, actual 3-D flux of the assembly, white radial wall)
  spot      DRAGON 370-group macro homogenized with the SPOT rank-3 flux of each layer (spot_r3_d4abasis_dz2p5)
  conv      DRAGON 370-group macro homogenized with each snapshot's 2-D flux (one set per material)
Scattering moments are integral moments (no 2l+1), the convention of both DRAGON and OpenMC.
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "irena_core3d"))
ROOT = HERE.parents[1]
FD = ROOT / "validation/artifacts/irena-fi-deficit-20261206"
DZ, NL = 2.5, 62
ZONES = (("LF", 0, 30), ("FI", 30, 55), ("IFP", 55, 75), ("FS", 75, 110), ("PL", 110, 155))
ZC = (np.arange(NL) + 0.5) * DZ
SNAP_OF_ZONE = {"LF": 1, "FI": 0, "IFP": 1, "FS": 0, "PL": 2}


def zone_of_layer():
    return np.array([[n for n, a, b in ZONES if a < z < b][0] for z in ZC])


def ce_xs(path=FD / "ce_mgxs/mg_layers.npz"):
    c = np.load(path)
    f = c["flux"]
    print("ce_xs: zero-flux (layer, group) bins:", int((f <= 0).sum()), file=sys.stderr)
    f = np.where(f > 0, f, np.inf)                         # empty bins -> zero XS (total floored below)
    tot = np.maximum(c["total"] / f, 1e-6)
    nf = c["nufission"] / f
    m = c["nufission_matrix"].sum(axis=1)
    chi = np.where(m.sum(1, keepdims=True) > 0, m / np.maximum(m.sum(1, keepdims=True), 1e-300), 0)
    sc = c["scatter"] / f[:, None, :, None]
    return dict(total=tot, nusf=nf, chi=chi, scatter=sc, flux=f, absorption=c["absorption"] / f)


def _dragon_data():
    import core3d_xs as cx
    import irena_mg as im
    from d4a_3d_reference_xs import vector
    from d4a_map9_leakage import _open_xsm
    p = cx.A / "macro/macro.xsm"
    with _open_xsm(p) as x:
        e = np.asarray(vector(x, x.root, "ENERGY"), float)
    t, s, fi, _ = im.read_macro(p)
    return cx, im, (t, s, fi, cx.coarse_index(e))


def _pack(mixes):
    tot = np.array([m.total for m in mixes]); nf = np.array([m.nu_fission for m in mixes])
    chi = np.array([m.chi for m in mixes]); sc = np.array([m.scatter_matrix for m in mixes])
    fl = np.array([m.flux_weight for m in mixes])
    return dict(total=tot, nusf=nf, chi=chi, scatter=sc, flux=fl, absorption=np.array([m.absorption for m in mixes]))


def conv_xs():
    _dragon_data()
    from irena_inputs import snapshot_flux
    cx, im, data = _dragon_data()
    flux, _ = snapshot_flux(cx.A / "snapshots_padded.xsm")
    area, mix = cx.region_area(), im.d4a_mix2d()
    per = {s: cx.homogenize(f"S{s}", flux[s] * area[None, :], 6 * s + mix, data) for s in (0, 1, 2)}
    return _pack([per[SNAP_OF_ZONE[z]] for z in zone_of_layer()])


def spot_xs(label="spot_r3_d4abasis_dz2p5"):
    _dragon_data()
    from irena_inputs import snapshot_flux
    cx, im, data = _dragon_data()
    flux, _ = snapshot_flux(cx.A / "snapshots_padded.xsm")
    area, mix = cx.region_area(), im.d4a_mix2d()
    per = {s: cx.homogenize(f"S{s}", flux[s] * area[None, :], 6 * s + mix, data) for s in (0, 1, 2)}
    phi = np.load(cx.A / label / "fields.npz")["phi"]
    assert phi.shape[2] == NL, phi.shape
    zl = zone_of_layer()
    out = []
    for j in range(NL):
        s = SNAP_OF_ZONE[zl[j]]
        out.append(cx.homogenize(f"L{j}", phi[:, :, j] * area[None, :], 6 * s + mix, data, fallback=per[s]))
    return _pack(out)


WHITE_KAPPA = 6.0 / (np.pi * 1.5 * np.sqrt(3.0) * 9.9950209)   # perimeter / (pi area) of the CE white hexagon


def solve(xs, order=1, h=0.25, nmu=32, tol=1e-7, maxit=20000, verbose=False, white=0.0):
    """k and nu-fission per 2.5 cm layer.  xs arrays per layer: total (L,G), nusf (L,G), chi (L,G),
    scatter (L, >=order+1, G, G).
    white: rate of radial white-wall crossings per unit in-plane path (cm^-1; WHITE_KAPPA for the CE hexagon).
    The wall removes a neutron of direction mu at kappa*sqrt(1-mu^2) and re-emits it with the Lambert law, whose
    distribution in mu is the semicircle (2/pi) sqrt(1-mu^2); 0 = infinite lattice (specular / periodic)."""
    sub = int(round(DZ / h))
    nc = NL * sub
    lay = np.repeat(np.arange(NL), sub)
    st = xs["total"][lay]                                   # (C, G)
    nus = xs["nusf"][lay]; chi = xs["chi"][lay]
    S = xs["scatter"][lay, :order + 1]                     # (C, L, G, G)
    G = st.shape[1]
    mu, w = np.polynomial.legendre.leggauss(nmu)
    pos = mu > 0
    mup, wp = mu[pos], w[pos]
    P = np.array([np.polynomial.legendre.Legendre.basis(l)(mu) for l in range(order + 1)])   # (L, N)
    ell = (2 * np.arange(order + 1) + 1)[:, None]
    phi_l = np.zeros((nc, order + 1, G)); phi_l[:, 0] = 1.0
    k = 1.0
    fis = (nus * phi_l[:, 0]).sum(1)
    sw = white * np.sqrt(1 - mup ** 2)                     # (Np,) wall removal by |mu|
    pw = (2 / np.pi) * np.sqrt(1 - mup ** 2)               # Lambert re-emission density in mu
    stn = st[:, :, None] + sw[None, None, :]               # (C, G, Np)
    tau = stn * h / mup[None, None, :]
    ex = np.exp(-tau)
    one = (1 - ex)
    rw = np.zeros((nc, G))                                 # wall crossing rate per cell / group
    for it in range(maxit):
        q_l = np.einsum("clgh,clg->clh", S, phi_l)          # (C, L, G) moments of scattering source
        qf = chi * (fis / k)[:, None]
        # angular source q(mu) = 1/2 sum_l (2l+1) q_l P_l(mu) + qf/2
        qang = 0.5 * np.einsum("ln,clg->cgn", ell * P, q_l) + 0.5 * qf[:, :, None]   # (C, G, N)
        qang = qang + (rw[:, :, None] * np.concatenate([pw[::-1], pw]))[:, :, :] if white else qang
        new = np.zeros_like(phi_l)
        rw_new = np.zeros_like(rw)
        for d, idx in ((+1, np.where(pos)[0]), (-1, np.where(~pos)[0])):
            # directions with sign d; map to |mu| ordering of mup
            m_abs = np.abs(mu[idx]); order_ix = np.argsort(m_abs)
            idx = idx[order_ix]
            psi = np.zeros((G, len(idx)))
            cells = range(nc) if d > 0 else range(nc - 1, -1, -1)
            for c in cells:
                qs = qang[c][:, idx] / stn[c]
                out = psi * ex[c] + qs * one[c]
                avg = qs + (psi - out) / tau[c]
                new[c] += np.einsum("gn,ln->lg", avg * w[idx], P[:, idx])
                rw_new[c] += (avg * w[idx] * sw).sum(1)
                psi = out
        phi_l, rw = new, rw_new
        fis_new = (nus * phi_l[:, 0]).sum(1)
        k_new = k * fis_new.sum() / fis.sum()
        dk = abs(k_new - k)
        rel = np.abs(fis_new / fis_new.sum() - fis / fis.sum()).max() * nc
        k, fis = k_new, fis_new
        if verbose and it % 50 == 0:
            print(it, k, dk, rel, flush=True)
        if it > 20 and dk < tol and rel < 1e-5:
            break
    layer = fis.reshape(NL, sub).sum(1)
    return k, layer / layer.sum(), it


def zone_shares(layer):
    return {n: float(layer[(ZC > a) & (ZC < b)].sum()) for n, a, b in ZONES}
