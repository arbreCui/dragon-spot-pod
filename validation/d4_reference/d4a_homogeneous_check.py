"""Manufactured check of the D4-A directional 2D/1D coupling on a homogeneous one-group hexagonal prism.

The same machinery as the multigroup reference (SAL track replay -> polar nodes ->
close_white -> solve_directional on 12.5 cm layers) is run on the actual D4-A radial
track geometry with one uniform cross section, a uniform isotropic fixed source,
white radial wall and vacuum ends. It is compared with an independent OpenMC
multigroup Monte Carlo calculation of the same hexagonal prism (same area, same
height, white side faces, vacuum ends). Variants isolate the polar mapping:
  sn8_native      SN8 nodes, wall/polar return weights w*sin(theta) (= native WZMU)
  sn8_snweight    SN8 nodes, polar return weights w (pure SN weights)
  sn8_no_wall_p1  native mapping without the axial P1 wall term
  sn16_native     SN16 nodes, track response recomputed at the SN16 polar cosines
  *_48            the same with 48 axial layers (removes most axial discretization error)
Writes only to validation/artifacts/d4a-reference-diagnosis-20261124/homogeneous/.
"""
import os

if __name__ == "__main__":
    for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[_name] = "8"

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace

import numpy as np

from d4a_group1_directional_axial import solve_directional
from d4a_group1_directional_exchange import close_white
from d4a_group1_directional_tracks import KERNEL, TRACK
from d4a_group1_fixed_source import load_group1
from d4a_reference_diagnosis import OUT as DIAG, exponential_weights, solve_with_weights, split_layers
from d4a_white_radial_response import N, NF, NR
from probe_directional_tracks_timing import setup

OUT = DIAG / "homogeneous"


def collapsed_xs(mg_moments=None):
    """Flux-volume weighted one-group total and P0 scattering of the saved CLOSED/20 field."""
    from d4a_multigroup_directional import Multigroup
    mg = Multigroup(load_all_tracks=False)
    phi = mg.saved_moments[:, 0]
    w = mg.volume * phi
    total = np.sum(mg.total[mg.materials, :].transpose(2, 0, 1) * w)
    scatter = np.sum(mg.scatter[mg.materials, :, :, 0].sum(axis=-1).transpose(2, 0, 1) * w)
    return float(total / w.sum()), float(scatter / w.sum())


def kernel_response(binary, geo, work, mu_positive, xs):
    """Replay the SAL tracks at each positive polar cosine with uniform xs; return normalized responses."""
    area, surface = geo["data"].area, geo["surface"]
    sin = np.sqrt(1 - mu_positive ** 2)
    out = [None] * len(mu_positive)

    def run(p):
        par = work / f"h{p}.input"
        path = work / f"h{p}"
        np.r_[1 / sin[p], np.full(NR, xs)].astype("<f8").tofile(par)
        subprocess.run([binary, TRACK, par, path, str(geo["skip"]), str(geo["count"])], check=True)
        with path.open("rb") as f:
            resp = np.fromfile(f, "<f8", N * N).reshape(N, N)
            ledgers = [np.fromfile(f, "<f8", NR * N).reshape(NR, N) for _ in range(4)]
        out[p] = (resp, ledgers)

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(run, range(len(mu_positive))))
    return out, sin


def trace_for(raw, sin, weights_positive, area, surface, wall_weight_mode):
    """Assemble the DirectionalTracks-like arrays for one homogeneous plane, repeated for 3 zones."""
    npol = len(sin)
    current_w = weights_positive * sin                       # native WZMU = w sin(theta)
    response = np.empty((npol, N, N))
    internal_in, internal_out = np.empty((npol, NR, N)), np.empty((npol, NR, N))
    for p, (resp, (inner_in, inner_out, _, _)) in enumerate(raw):
        response[p, :NR] = resp[:NR] * sin[p] / area[:, None]
        response[p, NR:] = resp[NR:] * current_w.sum() / surface[:, None]
        internal_in[p] = inner_in * sin[p] / area[:, None]
        internal_out[p] = inner_out * sin[p] / area[:, None]
    wall = current_w / current_w.sum() if wall_weight_mode == "native" else weights_positive / weights_positive.sum()
    rep = lambda a: np.repeat(a[None], 3, axis=0)  # noqa: E731
    return SimpleNamespace(response=rep(response), internal_in=rep(internal_in), internal_out=rep(internal_out),
                           mu_abs=None, wall_weight=wall)


def quadrature(order):
    mu, w = np.polynomial.legendre.leggauss(order)
    pl = np.polynomial.legendre.legvander(mu, 2)
    mn = pl * (np.array([1., 3., 5.]) / 2.)
    dn = pl.T * w
    wall_angles = np.outer(mu / np.sum(w * mu ** 2), w * mu * np.sqrt(1. - mu ** 2)) / np.pi
    return mu, w, mn, dn, wall_angles


def homogeneous_data(base, order, total, scatter, source=1.0, wall_p1=True):
    if order == 8:
        mu, w, mn, dn, wall_angles = base.mu, base.angle_weight, base.mn, base.dn, base.wall_angles
    else:
        mu, w, mn, dn, wall_angles = quadrature(order)
    shape = base.total.shape
    return replace(base, mu=mu, angle_weight=w, mn=mn, dn=dn, wall_angles=wall_angles,
                   wall_perimeter_cm=base.wall_perimeter_cm if wall_p1 else 0.0,
                   total=np.full(shape, total), self_scatter=np.stack([np.full(shape, scatter), np.zeros(shape), np.zeros(shape)]),
                   source=np.stack([np.full(shape, source), np.zeros(shape), np.zeros(shape)]))


def leakage(data, faces, cells):
    current = np.einsum("a,far->fr", data.angle_weight * data.mu, faces)
    volume = data.area[:, None] * data.height[None, :]
    q = np.sum(volume * data.source[0])
    phi = np.einsum("a,zar->rz", data.angle_weight, cells)
    bottom, top = -data.area @ current[0], data.area @ current[-1]
    return dict(leakage_fraction=float((bottom + top) / q), bottom=float(bottom / q), top=float(top / q),
                flux_per_source=float(np.sum(volume * phi) / q),
                radial_flatness=float(phi[:, 5].std() / phi[:, 5].mean()),
                negative_outgoing=int((np.r_[faces[0, data.mu < 0].ravel(), faces[-1, data.mu > 0].ravel()] < 0).sum()))


def directional_cases(total, scatter):
    base = load_group1()
    geo, _ = setup()
    area, surface = geo["data"].area, geo["surface"]
    results = {}
    with TemporaryDirectory() as directory:
        work = Path(directory)
        binary = work / "replay"
        subprocess.run(["c++", "-O3", "-std=c++17", "-ffp-contract=off", str(KERNEL), "-o", str(binary)], check=True)
        for order in (8, 16):
            data8 = homogeneous_data(base, order, total, scatter)
            mu_pos = data8.mu[data8.mu > 0]
            w_pos = data8.angle_weight[data8.mu > 0]
            raw, sin = kernel_response(binary, geo, work, mu_pos, total)
            modes = [("native", True), ("snweight", True), ("native", False)] if order == 8 else [("native", True), ("native", False)]
            for mode, wall_p1 in modes:
                data = homogeneous_data(base, order, total, scatter, wall_p1=wall_p1)
                trace = trace_for(raw, sin, w_pos, area, surface, mode)
                trace.mu_abs = mu_pos
                action = close_white(data, trace).action
                name = f"sn{order}_{'native' if mode == 'native' else 'snweight'}" + ("" if wall_p1 else "_no_wall_p1")
                results[name] = leakage(data, *solve_directional(data, action, None))
                fine = split_layers(data, 4)
                results[name + "_48"] = leakage(fine, *solve_with_weights(fine, action, exponential_weights(fine)))
                print(name, json.dumps(results[name]), json.dumps(results[name + "_48"]), flush=True)
    return results


def openmc_reference(total, scatter, particles, batches, threads=8, wall="white"):
    import openmc
    work = OUT / f"openmc_{wall}"
    work.mkdir(parents=True, exist_ok=True)
    groups = openmc.mgxs.EnergyGroups([0.0, 2e7])
    xs = openmc.XSdata("homog", groups)
    xs.order = 0
    xs.set_total([total])
    xs.set_absorption([total - scatter])
    xs.set_scatter_matrix(np.array([[[scatter]]]))
    lib = openmc.MGXSLibrary(groups)
    lib.add_xsdata(xs)
    lib.export_to_hdf5(str(work / "mgxs.h5"))
    mat = openmc.Material(name="homog")
    mat.set_density("macro", 1.0)
    mat.add_macroscopic("homog")
    materials = openmc.Materials([mat])
    materials.cross_sections = str(work / "mgxs.h5")
    edge = float(np.sqrt(259.5489634089172 / (1.5 * np.sqrt(3))))
    hexagon = openmc.model.HexagonalPrism(edge_length=edge, orientation="y", boundary_type=wall)
    bottom, top = openmc.ZPlane(0.0, boundary_type="vacuum"), openmc.ZPlane(150.0, boundary_type="vacuum")
    cell = openmc.Cell(fill=mat, region=-hexagon & +bottom & -top)
    geometry = openmc.Geometry([cell])
    settings = openmc.Settings()
    settings.run_mode = "fixed source"
    settings.energy_mode = "multi-group"
    settings.particles, settings.batches = particles, batches
    settings.source = openmc.IndependentSource(space=openmc.stats.Box([-edge, -edge, 0.0], [edge, edge, 150.0]),
                                               angle=openmc.stats.Isotropic(), constraints={"domains": [cell]})
    settings.output = {"tallies": False}
    tally_abs = openmc.Tally(name="absorption")
    tally_abs.scores = ["absorption", "flux"]
    tally_cur = openmc.Tally(name="current")
    tally_cur.filters = [openmc.SurfaceFilter([bottom, top])]
    tally_cur.scores = ["current"]
    model = openmc.Model(geometry, materials, settings, openmc.Tallies([tally_abs, tally_cur]))
    t0 = time.perf_counter()
    statepoint = model.run(cwd=str(work), threads=threads, output=False)
    with openmc.StatePoint(statepoint) as sp:
        absorption = sp.get_tally(name="absorption")
        cur = sp.get_tally(name="current")
        a_mean, a_sd = absorption.mean.ravel(), absorption.std_dev.ravel()
        c_mean, c_sd = cur.mean.ravel(), cur.std_dev.ravel()
    volume = 259.5489634089172 * 150.0
    return dict(absorption_per_source=float(a_mean[0]), absorption_sd=float(a_sd[0]),
                leakage_fraction_from_absorption=float(1 - a_mean[0]), leakage_sd=float(a_sd[0]),
                end_current=[float(c) for c in c_mean], end_current_sd=[float(s) for s in c_sd],
                leakage_fraction_from_current=float(abs(c_mean[0]) + abs(c_mean[1])),
                flux_per_source=float(a_mean[1]), wall_s=time.perf_counter() - t0, histories=particles * batches)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--particles", type=int, default=200000)
    ap.add_argument("--batches", type=int, default=50)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    total, scatter = collapsed_xs()
    report = dict(case=dict(total=total, scatter=scatter, c=scatter / total, mean_free_path_cm=1 / total,
                            height_cm=150.0, area_cm2=259.5489634089172, source="uniform isotropic, one group"))
    print(json.dumps(report["case"]), flush=True)
    report["directional"] = directional_cases(total, scatter)
    for wall in ("white", "reflective"):
        report[f"openmc_3d_{wall}"] = openmc_reference(total, scatter, args.particles, args.batches, wall=wall)
        print(wall, json.dumps(report[f"openmc_3d_{wall}"]), flush=True)
    report["total_wall_s"] = time.perf_counter() - t0
    path = OUT / f"homogeneous_{time.strftime('%Y%m%dT%H%M%S')}.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print("report", path)


if __name__ == "__main__":
    main()
