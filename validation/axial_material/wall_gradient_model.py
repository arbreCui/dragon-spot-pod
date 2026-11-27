"""Deterministic (no Monte Carlo) wall-trace constants for the SPOT white-wall reconstruction.

Physics.  In the rank-one axial synthesis the angular flux at the white hexagonal wall is taken as
the outer-sodium average with uniform azimuth.  The true wall-incident flux has transverse angular
structure.  To first order in the axial gradient, the 3D flux of one pin cell is
    psi(x,y,z,Omega) = psi0(x,y,Omega) f(z) + f'(z) psi1(x,y,Omega),
    sin(theta) d psi1/dt + sigma psi1 = -mu psi0          (along each in-plane characteristic t),
where psi0 is the 2D pin-cell (white wall) solution.  With isotropic scattering (the shared
370-group model: raw NTOT0 and SCAT00, P0 only) psi1 is odd in mu and has no scattering source,
and the diffuse white return has no odd part, so psi1 enters every wall with zero and is a pure
attenuation integral of -mu psi0.  The ratios below are then independent of f'(z):
    T = wall integral of the incident signed P1 trace  int mu psi1 dOmega dl
    J = section integral of the axial current           int mu psi1 dOmega dA
    E = wall integral of the incident axial momentum    int mu (Omega.n) psi1 dOmega dl
    amplitude = (T/J) / (SPOT T/J),  SPOT T/J = 1.8690987202601526 (shared model; = P/(2A) x 0.99997)
    direction = (E/T) / (E/T for the same polar weights with uniform azimuth)  [= mean wall-normal
                cosine / (2/pi), the quantity behind AAA_WALL_DIRECTION]
Group values are pooled with weights J_g taken from a SPOT axial solution (outward-signed axial
current in the middle layers), computed from its own fluxes by the per-cell group balance.

The 2D eigenproblem is solved here with a response-matrix method built from characteristic sweeps
(8 annular regions in the hexagon, global white boundary with uniform isotropic return).

  python3 wall_gradient_model.py MACROLIB --mix 1-8 [--axial DIR --zone 1] [--json OUT]
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path += [str(ROOT / "validation/axial_material")]
import shared_mgxs_build as mg  # noqa: E402

APOTHEM = 0.5350000017035589
RADII = np.array([0.11, 0.308712, 0.381084, 0.412536, 0.4225, 0.435, 0.485])  # region 8 ... region 2 inner radii
SPOT_R = 1.8690987202601526
NG = mg.NG


# ----------------------------------------------------------------------------- geometry
HEX_N = np.array([[np.cos(np.pi / 6 + k * np.pi / 3), np.sin(np.pi / 6 + k * np.pi / 3)] for k in range(6)])
HEX_N = np.array([[0.0, 1.0], [np.sqrt(3) / 2, 0.5], [np.sqrt(3) / 2, -0.5], [0.0, -1.0], [-np.sqrt(3) / 2, -0.5],
                  [-np.sqrt(3) / 2, 0.5]])
PERIMETER = 6 * 2 * APOTHEM / np.sqrt(3)
AREA = 2 * np.sqrt(3) * APOTHEM ** 2
VOL = np.array([AREA - np.pi * RADII[-1] ** 2] + [np.pi * (RADII[k] ** 2 - RADII[k - 1] ** 2) for k in range(6, 0, -1)]
               + [np.pi * RADII[0] ** 2])           # regions 1 (outer sodium) ... 8 (central hole)


def region_of(r):
    """region index 0..7 (0 = outer sodium) for radius r"""
    k = np.searchsorted(RADII, r)        # 0 -> inside RADII[0] (region 8)
    return 7 - k


def hex_exit(p, d):
    """distance from p (inside) along d to the hexagon boundary"""
    best = np.inf
    for n in HEX_N:
        dn = n @ d
        if dn > 1e-14:
            best = min(best, (APOTHEM - n @ p) / dn)
    return best


def segments(p, d):
    """forward segments (region, length) from inside point p along unit d to the hexagon wall"""
    L = hex_exit(p, d)
    b = p @ d
    c0 = p @ p
    cuts = [0.0, L]
    for r in RADII:
        disc = b * b - (c0 - r * r)
        if disc > 0:
            s = np.sqrt(disc)
            for t in (-b - s, -b + s):
                if 1e-12 < t < L - 1e-12:
                    cuts.append(t)
    cuts = np.sort(cuts)
    out = []
    for a, e in zip(cuts[:-1], cuts[1:]):
        if e - a > 1e-13:
            m = p + 0.5 * (a + e) * d
            out.append((region_of(np.hypot(*m)), e - a))
    return out


def line_family(n_az, spacing):
    """parallel lines through the hexagon: for each azimuth in [0, pi), entry point and segments"""
    lines = []
    R = 2 * APOTHEM / np.sqrt(3)
    for ia in range(n_az):
        phi = (ia + 0.5) * np.pi / n_az
        d = np.array([np.cos(phi), np.sin(phi)])
        perp = np.array([-d[1], d[0]])
        offsets = np.arange(-R + spacing / 2, R, spacing)
        for o in offsets:
            base = o * perp
            # clip the infinite line base + t d against the six half-planes n.x <= a
            t0, t1 = -np.inf, np.inf
            for nrm in HEX_N:
                dn, c = nrm @ d, APOTHEM - nrm @ base
                if abs(dn) < 1e-14:
                    if c < 0:
                        t0, t1 = 1.0, 0.0
                elif dn > 0:
                    t1 = min(t1, c / dn)
                else:
                    t0 = max(t0, c / dn)
            if t1 - t0 <= 1e-12:
                continue
            start = base + (t0 + 1e-12) * d
            segs = segments(start, d)
            lines.append((ia, segs))
    return lines


def pad(lines):
    smax = max(len(s) for _, s in lines)
    reg = np.zeros((len(lines), smax), dtype=int)
    length = np.zeros((len(lines), smax))
    for i, (_, s) in enumerate(lines):
        for k, (rg, ln) in enumerate(s):
            reg[i, k] = rg
            length[i, k] = ln
    return reg, length


# ----------------------------------------------------------------------------- transport kernels
def polar(n):
    x, w = np.polynomial.legendre.leggauss(2 * n)
    keep = x > 0
    return x[keep], w[keep]          # mu in (0,1), weights summing to 1 (half range); symmetric part doubled


class Pin:
    def __init__(self, n_az=48, spacing=0.004, n_pol=12):
        self.lines = line_family(n_az, spacing)
        self.reg, self.len = pad(self.lines)
        self.n_az, self.spacing = n_az, spacing
        self.mu, self.wmu = polar(n_pol)
        self.s = np.sqrt(1 - self.mu ** 2)
        # angular weight of one (line, direction, polar point): azimuth pi/n_az per direction, polar 2*wmu (both mu signs)
        self.waz = np.pi / n_az
        # track-length volume check
        vol = np.zeros(8)
        np.add.at(vol, self.reg.ravel(), self.len.ravel() * spacing)
        self.vol_ratio = vol / (VOL * n_az)
        self.vol_ratio = np.where(self.vol_ratio > 0, self.vol_ratio, 1.0)
        # all balances use the track volumes, so the discrete transport is exactly conservative
        self.V = VOL * self.vol_ratio
        # incoming current carried by the tracks for a unit isotropic boundary angular flux (pi*P in the limit)
        self.c_in = 2 * len(self.lines) * self.spacing * self.waz * float(self.s @ (2 * self.wmu))

    def sweep(self, sigma, q, psi_in):
        """characteristic sweep in both directions of every line for all polar points.
        sigma (8,), q (8,) isotropic emission per sr per cm3, psi_in scalar boundary angular flux.
        returns region scalar flux (8,) and total outgoing current over the perimeter."""
        reg, ln = self.reg, self.len
        flux = np.zeros(8)
        jout = 0.0
        for direction in (0, 1):
            R = reg if direction == 0 else reg[:, ::-1]
            Lg = ln if direction == 0 else ln[:, ::-1]
            psi = np.full((R.shape[0], len(self.mu)), float(psi_in))
            for k in range(R.shape[1]):
                L = Lg[:, k][:, None]
                sg = sigma[R[:, k]][:, None]
                qq = (q[R[:, k]] / sigma[R[:, k]])[:, None]
                tau = sg * L / self.s[None, :]
                ex = np.exp(-tau)
                with np.errstate(invalid="ignore", divide="ignore"):
                    avg = np.where(L > 0, qq + (psi - qq) * np.where(tau > 1e-10, (1 - ex) / tau, 1.0), 0.0)
                contrib = (avg * (L / self.s[None, :]) * self.s[None, :]) @ (2 * self.wmu)  # path length L/s x weight; dA
                np.add.at(flux, R[:, k], contrib * self.spacing * self.waz)
                psi = np.where(L > 0, psi * ex + qq * (1 - ex), psi)
            jout += np.sum((psi * self.s[None, :]) @ (2 * self.wmu)) * self.spacing * self.waz
        return flux / self.V, jout          # track-volume normalisation

    def response(self, sigma):
        """M (8x8): region flux per unit isotropic emission density with the white return"""
        R = np.zeros((8, 8))
        S = np.zeros(8)
        for j in range(8):
            q = np.zeros(8)
            q[j] = 1 / (4 * np.pi)
            f, jo = self.sweep(sigma, q, 0.0)
            R[:, j] = f
            S[j] = jo
        fb, tb = self.sweep(sigma, np.zeros(8), 1.0)
        denom = self.c_in - tb
        M = R + np.outer(fb, S) / denom
        return M, dict(R=R, S=S, fb=fb, tb=tb, denom=denom)


def eigen(pin, lib, mix, tol=1e-9, maxit=400):
    idx = np.array(mix) - 1
    sig = lib["tot"][idx].T                       # (g, 8)
    S = lib["S"][idx]                             # (8, from, to)
    nuf = np.einsum("gfi,hfi->igh", lib["nus"][:, :, idx], lib["chi"][:, :, idx])   # (8, from, to)
    Ms = []
    for g in range(NG):
        M, _ = pin.response(sig[g])
        A = np.eye(8) - M * S[:, g, g][None, :]
        Ms.append(np.linalg.solve(A, M))
    phi = np.ones((NG, 8))
    k = 1.0
    up = [np.nonzero(np.tril(S[i], -1) > 0)[1] for i in range(len(idx))]
    up0 = min([u.min() for u in up if len(u)] + [NG])          # first group receiving upscatter
    for it in range(maxit):
        fis = np.einsum("igh,gi->hi", nuf, phi)   # (to, 8)
        old = phi.copy()
        for g in range(up0):
            src = np.einsum("ig,gi->i", S[:, :, g], phi) - S[:, g, g] * phi[g] + fis[g] / k
            phi[g] = Ms[g] @ src
        for inner in range(200):              # thermal/epithermal upscatter block: converge it inside each outer
            prev = phi[up0:].copy()
            for g in range(up0, NG):
                src = np.einsum("ig,gi->i", S[:, :, g], phi) - S[:, g, g] * phi[g] + fis[g] / k
                phi[g] = Ms[g] @ src
            if np.max(np.abs(phi[up0:] - prev) / np.maximum(np.abs(phi[up0:]), 1e-300)) < 1e-10:
                break
        fis_new = np.einsum("igh,gi->hi", nuf, phi)
        V = pin.V
        knew = k * np.sum(fis_new * V) / np.sum(fis * V)
        err = np.max(np.abs(fis_new / np.sum(fis_new * V) - fis / np.sum(fis * V))) * np.sum(V) / V.min()
        dk = abs(knew - k)
        k = knew
        if it > 20 and err < tol and dk < tol:
            break
    q = (np.einsum("igh,gi->hi", S, phi) + np.einsum("igh,gi->hi", nuf, phi) / k) / (4 * np.pi)   # (g, 8) incl. in-group
    return dict(k=k, phi=phi, q=q, sig=sig, iterations=it + 1)


def psi_b_of(pin, sigma, q):
    _, jo = pin.sweep(sigma, q, 0.0)
    _, tb = pin.sweep(sigma, np.zeros(8), 1.0)
    return jo / (pin.c_in - tb)


def wall_integrals(sigma, q, psib, n_pts=24, n_gam=48, n_pol=16):
    """T, E (wall, incident, from psi1) and uniform-azimuth E for the same polar weights, per unit f'(z),
    by backward characteristics from Gauss points on one face (x 6 faces by symmetry)."""
    face_len = 2 * APOTHEM / np.sqrt(3)
    xs, wx = np.polynomial.legendre.leggauss(n_pts)
    gs, wg = np.polynomial.legendre.leggauss(n_gam)
    gam = gs * np.pi / 2                        # in-plane angle to the outward normal, (-pi/2, pi/2)
    wgam = wg * np.pi / 2
    mu, wmu = polar(n_pol)
    s = np.sqrt(1 - mu ** 2)
    n = np.array([0.0, 1.0])                    # face y = a, outward normal +y
    t_dir = np.array([1.0, 0.0])
    T = E = Eu = U = 0.0
    for xi, wxi in zip(xs, wx):
        p = np.array([xi * face_len / 2, APOTHEM - 1e-12])
        for g_ang, wga in zip(gam, wgam):
            d = np.sin(g_ang) * t_dir + np.cos(g_ang) * n          # travel direction (toward the wall)
            segs = segments(p, -d)[::-1]                             # from the far wall entry to p
            psi0 = np.full(len(mu), psib)
            psi1 = np.zeros(len(mu))
            for rg, L in segs:
                a = sigma[rg] / s
                A = q[rg] / sigma[rg]
                B = psi0 - A
                ex = np.exp(-a * L)
                psi1 = psi1 * ex - (mu / s) * (A * (1 - ex) / a + B * L * ex)
                psi0 = psi0 * ex + A * (1 - ex)
            w = wxi * face_len / 2 * wga
            # mu psi1 is even in mu: factor 2 for both hemispheres
            T += w * 2 * np.sum(wmu * mu * psi1)
            E += w * 2 * np.sum(wmu * mu * psi1 * s) * np.cos(g_ang)
            Eu += w * 2 * np.sum(wmu * mu * psi1 * s)                 # cos(gamma) replaced by its uniform mean below
            U += w * 2 * np.sum(wmu * psi0)
    Eu *= 2 / np.pi
    return 6 * T, 6 * E, 6 * Eu, 6 * U


def section_current(pin, sigma, q, psib):
    """J = int mu psi1 dOmega dA over the section (track-length estimator)."""
    reg, ln = pin.reg, pin.len
    mu, s = pin.mu, pin.s
    J = 0.0
    for direction in (0, 1):
        R = reg if direction == 0 else reg[:, ::-1]
        Lg = ln if direction == 0 else ln[:, ::-1]
        psi0 = np.full((R.shape[0], len(mu)), psib)
        psi1 = np.zeros((R.shape[0], len(mu)))
        for k in range(R.shape[1]):
            L = Lg[:, k][:, None]          # in-plane length
            sg = sigma[R[:, k]][:, None]
            A = (q[R[:, k]] / sigma[R[:, k]])[:, None]
            B = psi0 - A
            a = sg / s[None, :]            # per in-plane length
            ex = np.exp(-a * L)
            E1 = np.where(L > 0, (1 - ex) / a, 0.0)
            E2 = np.where(L > 0, (1 - ex * (1 + a * L)) / a ** 2, 0.0)
            integral = psi1 * E1 - (mu / s)[None, :] * (A * (L - E1) / a + B * E2)   # int psi1 dt (in-plane)
            # track length in 3D = dt / s ; volume element from line spacing: dA = spacing * dt
            J += np.sum((integral * (mu / s)[None, :] * s[None, :]) @ (2 * pin.wmu)) * pin.spacing * pin.waz
            psi1 = np.where(L > 0, psi1 * ex - (mu / s)[None, :] * (A * (1 - ex) / a + B * L * ex), psi1)
            psi0 = np.where(L > 0, psi0 * ex + A * (1 - ex), psi0)
    return J


def group_currents(track, macro, axial, layers=(2, 10), nlayer=12):
    """Outward-signed axial current per group, summed over the middle layers (default 25-125 cm),
    from a SPOT axial solution by the per-cell group balance (no Monte Carlo):
      J_g(z_{c+1}) - J_g(z_c) = sum_g' S0(g'->g) phi_g' + chi_g F/k - NTOT0_g phi_g   (cell c)
    with J_g(75 cm) = 0 (A-B-A / AAA symmetry).  Transport corrections cancel in this balance."""
    sys.path += [str(ROOT / "validation/d4_reference")]
    from d4a_3d_reference_xs import vector
    from qualified_snapshot_ingestion import list_handles
    from snapshot_control_preflight import _open_xsm
    with _open_xsm(track) as t:
        mat = vector(t, t.root, "MATCOD", 1) - 1
        vol = vector(t, t.root, "VOLUME").astype(float)
        key = vector(t, t.root, "KEYFLX", 1) - 1
        nz = int(len(vol) // 8)
    lib = mg.read_macrolib(macro)
    with _open_xsm(axial) as x:
        k = float(np.frombuffer(x.read(x.root["SPOT-KEFF64"][0], 2), "<f8")[0])
        phi = np.array([np.frombuffer(x.read(a, w), "<f8")[key] for a, w, _ in list_handles(x, x.root, "FLUX64", NG)])
    rate = phi * vol                                          # (g, cells)
    S = lib["S"][mat]                                          # (cells, from, to)
    inscat = np.einsum("cgh,gc->hc", S, rate)
    fis = np.einsum("gfc,hfc,gc->hc", lib["nus"][:, :, mat], lib["chi"][:, :, mat], rate) / k
    net = inscat + fis - lib["tot"][mat].T * rate              # (g, cells) net outflow
    cell = net.reshape(NG, 8, nz).sum(1)                       # MATCOD order is region-major
    J = np.concatenate([np.zeros((NG, 1)), np.cumsum(cell, axis=1)], axis=1)
    J -= J[:, [nz // 2]]                                       # symmetry plane
    dz = 150.0 / nz
    per = nz // nlayer
    sign = np.where(np.arange(nlayer) < nlayer // 2, -1.0, 1.0)
    out = np.zeros(NG)
    for L in range(*layers):
        faces = J[:, L * per:(L + 1) * per + 1]
        out += sign[L] * 0.5 * (faces[:, :-1] + faces[:, 1:]).sum(1) * dz   # layer-integrated current
    return out, k


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("macrolib", type=Path)
    ap.add_argument("--mix", default="1-8", help="macrolib mixtures of regions 1..8")
    ap.add_argument("--weights", type=Path, help="json with per-group J weights (key 'J_group')")
    ap.add_argument("--axial", nargs=3, type=Path, metavar=("TRACK", "MACRO", "AXIAL"),
                    help="SPOT axial solution for the group pooling weights")
    ap.add_argument("--layers", default="2,10", help="12-layer index range [lo,hi) of the pooled middle layers")
    ap.add_argument("--fine", action="store_true", help="n_az 48, spacing 0.004, 12 polar (default 24/0.008/8)")
    ap.add_argument("--wall-quad", default="24,48,16", help="wall points, in-plane angles, polar points")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--groups", default=None, help="optional subset like 1-370:10 for a quick look")
    a = ap.parse_args()
    lib = mg.read_macrolib(a.macrolib)
    lo, hi = (int(x) for x in a.mix.split("-"))
    mix = list(range(lo, hi + 1))
    pin = Pin(48, 0.004, 12) if a.fine else Pin(24, 0.008, 8)
    eig = eigen(pin, lib, mix)
    npt, ngam, npol = (int(x) for x in a.wall_quad.split(","))
    groups = range(NG)
    if a.groups:
        rng, step = a.groups.split(":")
        g0, g1 = (int(x) for x in rng.split("-"))
        groups = range(g0 - 1, g1, int(step))
    rows = []
    for g in groups:
        sg, qg = eig["sig"][g], eig["q"][g]
        psib = psi_b_of(pin, sg, qg)
        T, E, Eu, U = wall_integrals(sg, qg, psib, npt, ngam, npol)
        J = section_current(pin, sg, qg, psib)
        rows.append(dict(group=g + 1, T=T, J=J, E=E, Eu=Eu, U=U, phi_mean=float(eig["phi"][g] @ VOL / AREA),
                         r=T / J, et=E / T, dir=E / Eu))
    res = dict(k2d=eig["k"], iterations=eig["iterations"], vol_ratio=pin.vol_ratio.tolist(), groups=rows,
               quadrature=dict(fine=a.fine, wall=a.wall_quad))
    w = None
    if a.axial:
        w, kax = group_currents(*a.axial, layers=tuple(int(x) for x in a.layers.split(",")))
        res["weights_source"] = [str(x) for x in a.axial]
        res["J_group"] = w.tolist()
    elif a.weights:
        w = np.array(json.loads(a.weights.read_text())["J_group"])
    if w is not None:
        sel = np.array([r["group"] - 1 for r in rows])
        Jw = w[sel]
        scale = Jw / np.array([r["J"] for r in rows])          # group currents scaled to the solution's J_g
        T = np.sum(scale * np.array([r["T"] for r in rows]))
        Jt = np.sum(Jw)
        E = np.sum(scale * np.array([r["E"] for r in rows]))
        Eu = np.sum(scale * np.array([r["Eu"] for r in rows]))
        res["pooled"] = dict(T_over_J=T / Jt, amplitude=T / Jt / SPOT_R, E_over_T=E / T, direction=E / Eu)
    text = json.dumps(res, indent=1)
    if a.json:
        a.json.write_text(text + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "groups"}, indent=1))
    for r in rows[:: max(1, len(rows) // 12)]:
        print(r["group"], round(r["r"], 4), round(r["r"] / SPOT_R, 4), round(r["et"], 4), round(r["dir"], 4))


if __name__ == "__main__":
    main()
