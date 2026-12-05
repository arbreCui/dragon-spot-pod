#!/usr/bin/env python3
"""Assembly-homogenized 33-group cross sections for the IRENA-30 3-D two-step comparison (2026-12-05).

Both sets come from the same DRAGON 370-group snapshot macrolibs (irena-axial-20261202/macro_c3int, macro_c3ext:
materials 6*snapshot + radial mixture, 132 regions) and differ only in the flux used to homogenize:

  conventional  the 2-D snapshot flux of each material (white radial wall, no axial leakage), one mixture per
                material: FIS_INT, FIS_EXT, FERT, PLEN
  spot          the SPOT rank-3 axial solution of the isolated column (spot_c3int / spot_c3ext _r3_dz2p5,
                fields.npz phi[g, r, z]), one mixture per 2.5 cm layer of the 245 cm column

Homogenization: Sigma_c = sum_{g in c} sum_r Sigma_{m(r),g} phi_{g,r} V_r / sum_{g in c} sum_r phi_{g,r} V_r for
total, scattering moments P0-P2 (flux weighted) and nu-fission; chi from the production spectrum.  The 33 coarse
edges are those of the group's compo33 (nested exactly in SHEM-370).  NFTOT is not carried by read_macro, so the
fission record is nu-fission / 2.9 (only used for power edits; comparisons use nu-fission).
"""
from __future__ import annotations

import os
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "irena_axial"))
sys.path.insert(0, str(HERE.parent / "d4_reference"))
sys.path.insert(0, str(HERE.parents[1].parent / "openmc2donjon/src"))
import irena_mg as im  # noqa: E402
from openmc2donjon.multicompo import MixtureXS  # noqa: E402

A = im.OUT
E33 = np.array([1.96403000E+07, 9.99998700E+06, 6.06529900E+06, 3.67879000E+06, 2.23129900E+06, 1.35335100E+06,
                8.20848875E+05, 4.97870000E+05, 3.01973406E+05, 1.83156203E+05, 1.11089797E+05, 6.73793828E+04,
                4.08676602E+04, 2.47874902E+04, 1.50343701E+04, 9.11880762E+03, 5.53083691E+03, 3.35462207E+03,
                2.03468103E+03, 1.23409595E+03, 7.48517273E+02, 4.53998688E+02, 3.04324402E+02, 1.48649994E+02,
                9.16607590E+01, 6.79039612E+01, 4.01689491E+01, 2.26032600E+01, 1.37095699E+01, 8.31527615E+00,
                4.00000000E+00, 5.39989471E-01, 9.99979526E-02, 1.10002700E-04])
NU_FOR_NFTOT = 2.9
BAD_LOG = []
# Below 67.9 eV (coarse groups 26-33, index >= 25) the rank-3 SPOT flux oscillates layer to layer (region-summed
# fine-group fluxes change sign, layer XS off by up to 30x).  The flux there is negligible in this fast core, so
# these groups always take the conventional rows.
LOW_GROUP = 25
SNAP_OF = {"PLEN": 2, "FERT": 1, "FIS_INT": 0, "FIS_EXT": 0}


def coarse_index(e370):
    idx = [int(np.argmin(np.abs(np.log(e370 / e)))) for e in E33]
    assert max(abs(e370[i] / e - 1) for i, e in zip(idx, E33)) < 1e-6
    cmap = np.empty(len(e370) - 1, int)
    for c in range(len(idx) - 1):
        cmap[idx[c]:idx[c + 1]] = c
    return cmap


def macro(fuel):
    from d4a_3d_reference_xs import vector
    from d4a_map9_leakage import _open_xsm
    path = A / f"macro_c3{fuel}/macro.xsm"
    with _open_xsm(path) as x:
        e370 = np.asarray(vector(x, x.root, "ENERGY"), float)
    total, scatter, fission, _ = im.read_macro(path)
    return total, scatter, fission, coarse_index(e370)


def region_area():
    from d4a_group1_fixed_source import load_group1
    from d4a_white_radial_response import SERIES
    return np.asarray(load_group1(SERIES / "map20").area, float)


def homogenize(name, w, mats, data, fallback=None, bad_ratio=0.01):
    """w[g, r] = flux x volume (fine groups), mats[r] material index -> MixtureXS (33 groups).

    fallback: MixtureXS of the same material (conventional weighting).  Coarse groups whose SPOT flux is not
    usable (net coarse flux <= 0, or negative fine-group integrals above bad_ratio of the positive ones; this
    happens only below ~70 eV, where the fast-reactor flux is negligible and the rank-3 solution oscillates)
    take their rows (total, scattering out of the group, nu-fission) from the fallback."""
    total, scatter, fission, cmap = data
    nc = cmap.max() + 1
    C = np.zeros((len(cmap), nc))
    C[np.arange(len(cmap)), cmap] = 1.0
    wg = w.sum(axis=1)
    phi_c = wg @ C
    neg_c = np.clip(-wg, 0, None) @ C
    pos_c = np.clip(wg, 0, None) @ C
    bad = (phi_c <= 0) | (neg_c > bad_ratio * pos_c)
    if fallback is not None:
        bad = bad | (np.arange(nc) >= LOW_GROUP)      # SPOT weighting only above 67.9 eV (see LOW_GROUP)
    if bad.any() and fallback is None:
        raise ValueError(f"{name}: non-positive coarse flux in groups {np.where(bad)[0].tolist()}")
    phi_c = np.where(bad, 1.0, phi_c)
    tot = (np.einsum("gr,rg->g", w, total[mats]) @ C) / phi_c
    scat = np.empty((3, nc, nc))
    for l in range(3):
        rate = np.einsum("gr,rgh->gh", w, scatter[mats, :, :, l])          # fine from -> fine to
        scat[l] = (C.T @ rate @ C) / phi_c[:, None]
    prod = np.einsum("gr,rgh->gh", w, fission[mats])                        # fine from -> fine to
    nusf = (prod.sum(axis=1) @ C) / phi_c
    prod_to = np.clip(prod[~bad[cmap]].sum(axis=0), 0, None)
    fiss = bool(prod.sum() > 0)
    chi = (prod_to @ C) / prod_to.sum() if fiss else np.zeros(nc)
    bad = bad | (tot <= 0) | (scat[0].sum(axis=1) < 0) | (nusf < 0)
    if bad.any() and fallback is None:
        raise ValueError(f"{name}: unusable coarse groups {np.where(bad)[0].tolist()}")
    BAD_LOG.append((name, np.where(bad)[0].tolist()))
    if bad.any():
        tot[bad] = fallback.total[bad]
        scat[:, bad, :] = fallback.scatter_matrix[:, bad, :]
        nusf[bad] = fallback.nu_fission[bad]
        phi_c = np.where(bad, 0.0, phi_c)
    if scat[0].min() < 0:
        scat[0] = np.where(scat[0] < 0, 0.0, scat[0])
    # absorption is only checked by the writer (not written); (n,2n) can make total - P0 out-scatter < 0
    return MixtureXS(name=name, total=tot, absorption=np.clip(tot - scat[0].sum(axis=1), 0, None),
                     fission=nusf / NU_FOR_NFTOT if fiss else np.zeros(nc), nu_fission=nusf if fiss else np.zeros(nc),
                     chi=chi, scatter_matrix=scat, fissionable=fiss, flux_weight=np.where(phi_c > 0, phi_c, 1e-30))


def conventional():
    from irena_inputs import snapshot_flux
    area = region_area()
    mix2d = im.d4a_mix2d()
    out = []
    for name, fuel in (("FIS_INT", "int"), ("FIS_EXT", "ext"), ("FERT", "int"), ("PLEN", "int")):
        data = macro(fuel)
        flux, _ = snapshot_flux(A / f"snapshots_padded_c3{fuel}.xsm")
        s = SNAP_OF[name]
        out.append(homogenize(name, flux[s] * area[None, :], 6 * s + mix2d, data))
    return out


COLUMNS = {"int": (("PLEN", 0, 90), ("FERT", 90, 120), ("FIS_INT", 120, 145), ("FERT", 145, 165),
                   ("FIS_INT", 165, 200), ("PLEN", 200, 245)),
           "ext": (("PLEN", 0, 90), ("FERT", 90, 120), ("FIS_EXT", 120, 210), ("PLEN", 210, 245))}


def spot_layers(fuel, label="r3_dz2p5", dz=2.5):
    data = macro(fuel)
    f = np.load(A / f"spot_c3{fuel}_{label}/fields.npz")
    phi = f["phi"]                                                           # (G, R, Z)
    nz = phi.shape[2]
    edges = [round(i * dz, 6) for i in range(nz + 1)]
    snap = np.empty(nz, int)
    for j in range(nz):
        zc = 0.5 * (edges[j] + edges[j + 1])
        snap[j] = [SNAP_OF[n] for n, a, b in COLUMNS[fuel] if a < zc < b][0]
    area = region_area()
    mix2d = im.d4a_mix2d()
    conv = {m.name: m for m in conventional()}
    name_of = {0: f"FIS_{fuel.upper()}", 1: "FERT", 2: "PLEN"}
    layers = [homogenize(f"{fuel.upper()}_L{j + 1:03d}", phi[:, :, j] * area[None, :], 6 * snap[j] + mix2d, data,
                         fallback=conv[name_of[snap[j]]])
              for j in range(nz)]
    return layers, edges
