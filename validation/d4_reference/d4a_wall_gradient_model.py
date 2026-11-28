"""D4-A white-wall correction from a first-order axial-gradient model on the 2-D cross section (2026-11-28).

SPOT's D4-A white-wall P1 term removes the incident axial momentum at the side wall, estimated from the
outer-sodium (region 127) angular flux taken as uniform in azimuth.  Near a white wall the neutrons moving
outward carry the axial gradient information, while those just returned by the wall carry none (white return
has no odd part), so the region average under-estimates the outgoing odd flux at the wall.

Same model as validation/axial_material/wall_gradient_model.py (AAA / A1-B2-A3): psi = psi0 f(z) + f'(z) psi1,
sin(theta) d psi1/dt + sigma psi1 = -mu psi0, white walls (psi1 enters with zero).  psi0 is the 2-D plane
solution on the original SAL tracks with the archived CLOSED/20 plane source (external + within-group
scattering - axial leakage, transport-corrected total) and white walls.  For each plane z, group g and polar
node p the wall factor is

  C = (cos-weighted mean outgoing psi1 at the wall) / (region-127 mean psi1)

which is the factor by which SPOT's wall-P1 removal under-estimates the true incident momentum (C = 1 means
the outer-sodium average is exact).  Output: validation/artifacts/d4a-wall-gradient-20261128/wall_factor.json
and wall_factor.txt (Fortran order: per group 1..370, plane 1..3: four values, |mu| ascending).
"""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from d4a_3d_reference_xs import directories, vector  # noqa: E402
from d4a_group1_fixed_source import load_group1  # noqa: E402
from d4a_map9_leakage import ART, MAP, _open_xsm  # noqa: E402
from d4a_native_radial_table import rays  # noqa: E402
from d4a_white_radial_response import NF, NG, NR, SERIES, read_white_response  # noqa: E402

KERNEL = Path(__file__).with_name("d4a_wall_gradient_tracks.cpp")
TRACK = MAP / "initial_radial_track.bin"
OUT = ART / "d4a-wall-gradient-20261128"
WALL = 126   # zero-based region 127, the outer sodium that touches the twelve wall half-faces
DT = np.dtype([("Jsrc", "<f8", NF), ("M", "<f8", (NF, NF)), ("E1src", "<f8", NF), ("E1face", "<f8", (NF, NF)),
               ("R1src", "<f8"), ("R1face", "<f8", NF), ("R0src", "<f8"), ("R0face", "<f8", NF),
               ("exit_measure", "<f8", NF), ("region_measure", "<f8"),
               ("A1src", "<f8"), ("A1face", "<f8", NF), ("A0src", "<f8"), ("A0face", "<f8", NF), ("all_measure", "<f8")])


def write_factor(C, mu, path):
    """Fortran order wall_factor(4, 3, 370): one line per (group, zone), group outer, |mu| ascending."""
    order = np.argsort(mu)
    with path.open("w") as f:
        for g in range(C.shape[1]):
            for z in range(3):
                f.write(" ".join(f"{v:.12e}" for v in C[z, g, order]) + "\n")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data = load_group1()
    _, skip, count, _ = rays(TRACK, None, False)
    with _open_xsm(SERIES / "map20" / "closed_snapshots.xsm") as x:
        t = directories(x, x.root, "TRACK", 3)[0]
        mu = -vector(x, t, "XMU$MCCG").astype(float)
        secant = vector(x, t, "ZMU$MCCG").astype(float)
    np.testing.assert_allclose(secant, 1/np.sqrt(1-mu**2), rtol=1e-6)
    w_axial = data.angle_weight[data.mu > 0]
    np.testing.assert_allclose(data.mu[data.mu > 0], mu, rtol=1e-6)
    t0 = time.time()
    sig = np.empty((3, NG, NR))
    src = np.empty((3, NG, NR))
    for z in range(3):
        for g in range(NG):
            r = read_white_response(z + 1, g + 1)
            sig[z, g], src[z, g] = r.total_xs, r.saved_source
    t_read = time.time() - t0
    with TemporaryDirectory() as d:
        d = Path(d)
        exe = d / "sweep"
        subprocess.run(["c++", "-O3", "-std=c++17", "-pthread", str(KERNEL), "-o", str(exe)], check=True)
        inp = d / "in.bin"
        with inp.open("wb") as f:
            np.array([6 * NG, len(mu)], "<i4").tofile(f)
            secant.astype("<f8").tofile(f)
            mu.astype("<f8").tofile(f)
            np.stack([sig, src], axis=2).reshape(3 * NG, 2 * NR).astype("<f8").tofile(f)
            unit = np.zeros_like(src)
            unit[:, :, WALL] = 1.0     # unit uniform source in region 127 (the wall-P1 removal shape)
            np.stack([sig, unit], axis=2).reshape(3 * NG, 2 * NR).astype("<f8").tofile(f)
        t1 = time.time()
        subprocess.run([str(exe), str(TRACK), str(inp), str(d / "out.bin"), str(skip), str(count), str(WALL)], check=True)
        t_sweep = time.time() - t1
        both = np.fromfile(d / "out.bin", DT).reshape(2, 3, NG, len(mu))
        res, res_unit = both[0], both[1]
    # white walls: psi_in(f) = sum_p W_p Jout_p(f) / sum_p W_p exit_measure_p(f), W_p = w_p sin(theta_p)
    W = w_axial * np.sqrt(1 - mu**2)
    C = np.empty((3, NG, len(mu)))
    C0 = np.empty_like(C)
    Cm = np.empty_like(C)
    Jratio = np.empty_like(C)
    albedo_check = []
    for z in range(3):
        for g in range(NG):
            o = res[z, g]
            F = np.einsum("p,pf->f", W, o["exit_measure"])
            A = np.einsum("p,pfk->fk", W, o["M"]) / F[:, None]
            b = np.einsum("p,pf->f", W, o["Jsrc"]) / F
            psi_in = np.linalg.solve(np.eye(NF) - A, b)
            albedo_check.append(float(np.abs(A.sum(1)).max()))
            for p in range(len(mu)):
                e1 = o["E1src"][p] + o["E1face"][p] @ psi_in
                r1 = o["R1src"][p] + o["R1face"][p] @ psi_in
                e0 = o["Jsrc"][p] + o["M"][p] @ psi_in
                r0 = o["R0src"][p] + o["R0face"][p] @ psi_in
                exit_mean1 = e1.sum() / o["exit_measure"][p].sum()
                # region integral uses the 3-D path; convert to projected-length (area) measure
                reg_mean1 = r1[()] / secant[p] / o["region_measure"][p]
                C[z, g, p] = exit_mean1 / reg_mean1
                C0[z, g, p] = (e0.sum() / o["exit_measure"][p].sum()) / (r0[()] / secant[p] / o["region_measure"][p])
                # SPOT-consistent variant: in-plane white return that keeps mu (as the closed-white radial action),
                # i.e. psi1 also returns isotropically in plane with its own outgoing current (per polar node)
                Fp = o["exit_measure"][p]
                b1 = (o["E1src"][p] + o["E1face"][p] @ psi_in) / Fp
                psi1_in = np.linalg.solve(np.eye(NF) - o["M"][p] / Fp[:, None], b1)
                r1m = r1 + o["R0face"][p] @ psi1_in
                a1t = o["A1src"][p] + o["A1face"][p] @ psi_in
                a1m = a1t + o["A0face"][p] @ psi1_in
                all_true = a1t / secant[p] / o["all_measure"][p]
                all_model = a1m / secant[p] / o["all_measure"][p]
                reg_model = r1m / secant[p] / o["region_measure"][p]
                # true wall momentum per section current, over the SPOT-model estimate per section current
                Cm[z, g, p] = (exit_mean1 / all_true) / (reg_model / all_model)
                Jratio[z, g, p] = all_true / all_model
    # Calibration in SPOT's own terms (as AAA matched T/J and E/T to SPOT): the 2-D model of SPOT is mu-preserving
    # in-plane white return plus the wall-P1 removal C*kappa*mu_n/sum(w mu^2) * sum_m w_m mu_m sin_m/pi X_m applied
    # uniformly in region 127 (X_m = region-127 mean psi1 at node m).  C is chosen so that the axial section
    # current sum_n w_n mu_n J_n equals the true white-wall value (psi1 returns with zero odd part).
    kappa = data.wall_perimeter_cm / data.area[WALL]
    wpos = w_axial
    sin = np.sqrt(1 - mu**2)
    mu2 = 2 * np.sum(wpos * mu**2)
    Ccal = np.empty((3, NG))
    J_model1 = np.empty((3, NG))
    for z in range(3):
        for g in range(NG):
            o, u = res[z, g], res_unit[z, g]
            F = np.einsum("p,pf->f", W, o["exit_measure"])
            psi_in = np.linalg.solve(np.eye(NF) - np.einsum("p,pfk->fk", W, o["M"]) / F[:, None],
                                     np.einsum("p,pf->f", W, o["Jsrc"]) / F)
            X0 = np.empty(len(mu)); J0 = np.empty(len(mu)); Jt = np.empty(len(mu))
            g127 = np.empty(len(mu)); gall = np.empty(len(mu))
            for p in range(len(mu)):
                Fp = o["exit_measure"][p]
                b1 = (o["E1src"][p] + o["E1face"][p] @ psi_in) / Fp
                psi1_in = np.linalg.solve(np.eye(NF) - o["M"][p] / Fp[:, None], b1)
                X0[p] = (o["R1src"][p] + o["R1face"][p] @ psi_in + o["R0face"][p] @ psi1_in) / secant[p] / o["region_measure"][p]
                J0[p] = (o["A1src"][p] + o["A1face"][p] @ psi_in + o["A0face"][p] @ psi1_in) / secant[p] / o["all_measure"][p]
                Jt[p] = (o["A1src"][p] + o["A1face"][p] @ psi_in) / secant[p] / o["all_measure"][p]
                ui = np.linalg.solve(np.eye(NF) - u["M"][p] / Fp[:, None], u["Jsrc"][p] / Fp)
                g127[p] = (u["R0src"][p] + u["R0face"][p] @ ui) / secant[p] / u["region_measure"][p]
                gall[p] = (u["A0src"][p] + u["A0face"][p] @ ui) / secant[p] / u["all_measure"][p]
            cvec = 2 * wpos * mu * sin / np.pi
            target = np.sum(wpos * mu * Jt)

            def current(Cv):
                Kmat = Cv * kappa * np.outer(g127 * mu, cvec) / mu2
                X = np.linalg.solve(np.eye(len(mu)) + Kmat, X0)
                S = -Cv * kappa * mu / mu2 * (cvec @ X)
                return np.sum(wpos * mu * (J0 + S * gall))
            J_model1[z, g] = current(1.0) / target
            lo, hi = 0.0, 20.0
            if not (current(lo) - target) * (current(hi) - target) < 0:
                Ccal[z, g] = np.nan
                continue
            for _ in range(80):
                mid = 0.5 * (lo + hi)
                if (current(mid) - target) * (current(lo) - target) > 0:
                    lo = mid
                else:
                    hi = mid
            Ccal[z, g] = 0.5 * (lo + hi)
    # flux-weighted summaries with the plane flux of region 127 and the SPOT wall weights
    phi127 = np.array([[read_white_response(z + 1, g + 1).saved_flux[WALL] for g in range(NG)] for z in range(3)])
    wall_w = w_axial * mu * np.sqrt(1 - mu**2)
    wavg = [float(np.einsum("g,gp,p->", phi127[z], C[z], wall_w) / (phi127[z].sum() * wall_w.sum())) for z in range(3)]
    wavg_m = [float(np.einsum("g,gp,p->", phi127[z], Cm[z], wall_w) / (phi127[z].sum() * wall_w.sum())) for z in range(3)]
    summary = dict(
        planes=3, groups=NG, polar_mu=mu.tolist(), secant=secant.tolist(),
        wall_factor_flux_weighted_by_plane=wavg,
        wall_factor_range=[float(C.min()), float(C.max())],
        model_consistent_factor_flux_weighted_by_plane=wavg_m,
        calibrated_factor_flux_weighted_by_plane=[float(np.nansum(phi127[z] * Ccal[z]) / phi127[z][~np.isnan(Ccal[z])].sum()) for z in range(3)],
        calibrated_factor_range=[float(np.nanmin(Ccal)), float(np.nanmax(Ccal))],
        calibrated_factor_median=float(np.nanmedian(Ccal)), calibrated_groups_without_root=int(np.isnan(Ccal).sum()),
        current_model_C1_over_true_flux_weighted=[float(np.sum(phi127[z] * J_model1[z]) / phi127[z].sum()) for z in range(3)],
        model_consistent_factor_range=[float(Cm.min()), float(Cm.max())],
        model_consistent_factor_median_by_mu=np.median(Cm, axis=(0, 1)).tolist(),
        section_current_true_over_model_median_by_mu=np.median(Jratio, axis=(0, 1)).tolist(),
        psi0_exit_over_region_range=[float(C0.min()), float(C0.max())],
        white_return_row_sum_max=max(albedo_check),
        read_s=t_read, sweep_s=t_sweep,
        model="psi1: sin(theta) dpsi1/dt + sigma psi1 = -mu psi0; white walls; psi0 from archived CLOSED/20 plane source",
    )
    np.save(OUT / "wall_factor.npy", C)
    np.save(OUT / "psi0_exit_over_region.npy", C0)
    write_factor(C, mu, OUT / "wall_factor.txt")
    np.save(OUT / "wall_factor_model.npy", Cm)
    np.save(OUT / "wall_factor_calibrated.npy", Ccal)
    Cfill = np.where(np.isnan(Ccal), 1.0, Ccal)
    write_factor(np.repeat(Cfill[:, :, None], len(mu), axis=2), mu, OUT / "wall_factor_calibrated.txt")
    write_factor(Cm, mu, OUT / "wall_factor_model.txt")
    (OUT / "wall_factor.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
