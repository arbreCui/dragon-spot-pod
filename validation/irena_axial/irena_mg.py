"""IRENA axial case: the D4-A multigroup directional 2D/1D reference generalized to new materials and layers.

Same 132-region radial geometry, SN8 axial quadrature, closed-white directional radial action and white-wall
P1 term as the D4-A reference (d4a_multigroup_directional.py / d4a_group1_directional_axial.py), with
  - cross sections read from the IRENA SPOLIB macrolib (18 mixtures: 6 per snapshot, snapshot 1 fissile,
    2 fertile, 3 plenum);
  - the IRENA layering (zones LF/FI/IFP/FS/PL, uniform dz) and a per-layer material zone;
  - radial track responses rebuilt per group with the IRENA radial (transport-corrected) totals;
  - an optional per-(zone, group) wall-P1 factor (as the SPOT kernel uses it; D4-A's reference used the zone
    average) and an optional replacement Galerkin basis (G, R, m).
Full rank: basis None.  Rank m: Galerkin on the given basis (as SPOT).
"""
import os
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.linalg import solve

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "validation/d4_reference"))

from d4a_3d_reference_xs import directories, vector  # noqa: E402
from d4a_map9_leakage import _open_xsm  # noqa: E402

OUT = ROOT / "validation/artifacts/irena-axial-20261202"
NG, NR = 370, 132
ZONES = (("LF", 0.0, 30.0, 1), ("FI", 30.0, 55.0, 0), ("IFP", 55.0, 75.0, 1), ("FS", 75.0, 110.0, 0),
         ("PL", 110.0, 155.0, 2))        # (name, z0, z1, snapshot index: 0 fissile, 1 fertile, 2 plenum)
# 2026-12-03: IRENA_LAYOUT=trunc selects the case with the axial structures (6 snapshot zones: 0 fissile, 1 fertile,
# 2 plenum, 3 lower structure LS, 4 upper structure US, 5 upper neutron shield PNS); default the 5-zone core case.
LAYOUT = os.environ.get("IRENA_LAYOUT", "core")
if LAYOUT == "trunc":
    ZONES = (("LS", 0.0, 30.0, 3), ("LF", 30.0, 60.0, 1), ("FI", 60.0, 85.0, 0), ("IFP", 85.0, 105.0, 1),
             ("FS", 105.0, 140.0, 0), ("US", 140.0, 147.5, 4), ("PL", 147.5, 187.5, 2), ("PNS", 187.5, 217.5, 5))
# 2026-12-05: IRENA-30 3-D core columns (IGE-407 Fig. 50, z from the bellow bottom, 245 cm, vacuum ends); same
# three snapshot kinds, the fissile one from the core fuel (snapshots_padded_c3int / _c3ext.xsm).
elif LAYOUT == "c3int":
    ZONES = (("PLB", 0.0, 90.0, 2), ("LF", 90.0, 120.0, 1), ("FI", 120.0, 145.0, 0), ("IFP", 145.0, 165.0, 1),
             ("FS", 165.0, 200.0, 0), ("PL", 200.0, 245.0, 2))
elif LAYOUT == "c3ext":
    ZONES = (("PLB", 0.0, 90.0, 2), ("LF", 90.0, 120.0, 1), ("FE", 120.0, 210.0, 0), ("PL", 210.0, 245.0, 2))
SUFFIX = "" if LAYOUT == "core" else f"_{LAYOUT}"
NSNAP = max(z[3] for z in ZONES) + 1
HEIGHT = ZONES[-1][2]


def layering(dz, zones=ZONES):
    height = zones[-1][2]
    n = int(round(height / dz))
    if abs(n * dz - height) > 1e-9 or any(abs(round(z / dz) * dz - z) > 1e-9 for _, z0, z1, _ in zones for z in (z0, z1)):
        raise ValueError("dz must divide every zone boundary")
    zc = (np.arange(n) + 0.5) * dz
    snap = np.empty(n, int)
    axial = np.empty(n, int)
    for i, (_, z0, z1, s) in enumerate(zones):
        sel = (zc > z0) & (zc < z1)
        snap[sel], axial[sel] = s, i
    return np.full(n, dz), snap, axial, zc


def read_macro(path):
    """total (M, G), scatter (M, G_from, G_to, 3) integral moments, fission (M, G_from, G_to), tranc (M, G)."""
    with _open_xsm(path) as x:
        state = vector(x, x.root, "STATE-VECTOR", 1)
        ng, nm, nl, nc = (int(v) for v in state[:4])
        if ng != NG or nl != 3:
            raise ValueError(f"unexpected macrolib dims {state[:4]}")
        total = np.empty((nm, ng)); tranc = np.zeros((nm, ng))
        scatter = np.zeros((nm, ng, ng, 3))
        nu = np.zeros((nm, ng, nc)); chi = np.zeros_like(nu)
        for dst, group in enumerate(directories(x, x.root, "GROUP", ng)):
            total[:, dst] = vector(x, group, "NTOT0")
            if "TRANC" in group:
                tranc[:, dst] = vector(x, group, "TRANC")
            if "NUSIGF" in group:
                nu[:, dst] = vector(x, group, "NUSIGF").reshape(nc, nm).T
                chi[:, dst] = vector(x, group, "CHI").reshape(nc, nm).T
            for ell in range(3):
                sfx = f"{ell:02}"
                packed = vector(x, group, "SCAT" + sfx)
                count, high, offset = [vector(x, group, k + sfx, 1) for k in ("NJJS", "IJJS", "IPOS")]
                for mix, (n, last, pos) in enumerate(zip(count, high, offset, strict=True)):
                    if n:
                        scatter[mix, last - n:last, dst, ell] = packed[pos - 1:pos - 1 + n][::-1]
    fission = nu @ chi.swapaxes(1, 2)
    if not (total > 0).all() or not np.isfinite(scatter).all() or not (fission >= 0).all():
        raise ValueError("invalid material data")
    return total, scatter, fission, tranc


def d4a_mix2d():
    from d4a_frozen_sn_scores import track_arrays
    from d4a_white_radial_response import SERIES
    geom = track_arrays(SERIES / "map20/initial_axial_track.xsm", expected_sn=8)[0]
    mat = geom["MATCOD"] - 1
    mix = mat[:, 0]
    np.testing.assert_array_equal(mat[:, 4], mix + 6)
    np.testing.assert_array_equal(mat[:, 8], mix + 12)
    return mix


def track_path(track_dir, g):
    return Path(track_dir) / f"group{g:03d}_directional_tracks.npz"


def solve_directional_w(data, radial_action, basis=None, wall_scale=None):
    """d4a_group1_directional_axial.solve_directional with an optional per-layer wall-P1 scale (copy, otherwise identical)."""
    from d4a_group1_directional_axial import left_face_weights, test_basis_for
    nz, na, nr = len(data.height), len(data.mu), len(data.area)
    wleft = left_face_weights(data)
    modes = nr if basis is None else basis.shape[1]
    if basis is not None:
        trial = np.kron(np.eye(na), basis)
        test = np.kron(np.eye(na), test_basis_for(basis).T * (data.area / data.area.sum()))
    plus = np.repeat(data.mu > 0, modes)
    minus = ~plus
    nn, np_ = minus.sum(), plus.sum()
    bottom_emission = np.zeros(np_)
    bottom_reflection = np.zeros((np_, nn))
    saved = []
    region = np.arange(nr)
    diagonal = np.diag_indices(na * nr)
    streaming = np.repeat(data.mu, nr)
    wall = data.wall_region
    projected = {}
    for z, dz in enumerate(data.height):
        h = np.array(radial_action[data.zones[z]], dtype=float, copy=True)
        h[diagonal] += np.tile(data.total[:, z], na)
        h4 = h.reshape(na, nr, na, nr)
        scatter = np.einsum("al,lr,lb->arb", data.mn, data.self_scatter[:, :, z], data.dn)
        h4[:, region, :, region] -= scatter.transpose(1, 0, 2)
        ws = 1.0 if wall_scale is None else float(wall_scale[z])
        h4[:, wall, :, wall] += ws * (data.wall_perimeter_cm / data.area[wall]) * data.wall_angles
        low = h * wleft[z].ravel()
        high = h - low
        low[diagonal] -= streaming / dz
        high[diagonal] += streaming / dz
        source = (data.mn @ data.source[:, :, z]).ravel()
        if basis is not None:
            low = (test @ low) @ trial
            high = (test @ high) @ trial
            source = test @ source
        lp = low[:, plus]
        mat = np.column_stack((low[:, minus] + lp @ bottom_reflection, high[:, plus]))
        rhs = np.column_stack((source - lp @ bottom_emission, -high[:, minus]))
        response = solve(mat, rhs, assume_a="gen", check_finite=True)
        saved.append(response)
        bottom_emission = response[nn:, 0]
        bottom_reflection = response[nn:, 1:]
    modal = np.zeros((nz + 1, na * modes))
    for z in reversed(range(nz)):
        response = saved[z]
        outgoing = response[:, 0] + response[:, 1:] @ modal[z + 1, minus]
        modal[z, minus], modal[z + 1, plus] = outgoing[:nn], outgoing[nn:]
    faces = modal.reshape(nz + 1, na, modes)
    if basis is not None:
        faces = faces @ basis.T
    cells = wleft * faces[:-1] + (1 - wleft) * faces[1:]
    return faces, cells


class IrenaMG:
    """Geometry/quadrature of D4-A; materials, layers and tracks of the IRENA axial case."""

    def __init__(self, macro, track_dir, dz=2.5, basis=None, wall_factor=None, load_tracks=True, zones=ZONES):
        from d4a_group1_fixed_source import load_group1
        from d4a_white_radial_response import SERIES
        base0 = load_group1(SERIES / "map20")
        self.zones_def = zones
        self.height, self.snap, self.axial, self.zc = layering(dz, zones)
        nz = len(self.height)
        self.total, self.scatter, self.fission, self.tranc = read_macro(macro)
        self.mix2d = d4a_mix2d()
        self.materials = 6 * self.snap[None, :] + self.mix2d[:, None]
        self.area = base0.area
        self.volume = self.area[:, None] * self.height[None, :]
        self.mixes = [(m, self.materials == m) for m in np.unique(self.materials)]
        if basis is None:
            from d4a_multigroup_directional import WORK
            from d4a_map9_leakage import read_array, NG as _NG
            with _open_xsm(WORK / "closed_axial.xsm") as x:
                basis = read_array(x, x.root, "SPOT-X-BASIS", (NG, 2, NR), 2).transpose(0, 2, 1).astype(float)
            self.basis = basis
        else:
            self.basis = np.load(basis).astype(float) if isinstance(basis, (str, Path)) else np.asarray(basis, float)
        z3 = np.zeros((3, NR, nz))
        self.base = replace(base0, zones=self.snap, height=self.height, source=z3, total=np.zeros((NR, nz)),
                            self_scatter=z3, basis=self.basis[0], seed_moments=z3,
                            seed_current=np.zeros((NR, nz + 1)), k=1.0)
        self.wall_factor = None if wall_factor is None else np.nan_to_num(   # no-root groups keep 1, as in SPOT
            np.load(wall_factor) if isinstance(wall_factor, (str, Path)) else np.asarray(wall_factor), nan=1.0)
        self.track_dir = Path(track_dir)
        self.tracks = {}
        if load_tracks:
            for g in range(1, NG + 1):
                self.tracks[g] = self._load(g)

    # ---------------------------------------------------------------- operators
    def _load(self, g):
        from probe_directional_tracks_timing import FIELDS
        with np.load(track_path(self.track_dir, g), allow_pickle=False) as s:
            return {k: s[k] for k in FIELDS}

    def action(self, g):
        from d4a_group1_directional_exchange import close_white
        t = self.tracks.get(g + 1) or self._load(g + 1)
        trace = SimpleNamespace(response=t["response"], internal_in=t["internal_in"], internal_out=t["internal_out"],
                                mu_abs=t["mu_abs"], wall_weight=t["wall_weight"])
        return close_white(self.base, trace).action

    def radial_total(self, g):
        """Transport-corrected radial totals per (snapshot zone, region) for the track build."""
        sig = (self.total[:, g].astype(np.float32) - self.tranc[:, g].astype(np.float32)).astype(float)
        return np.stack([sig[6 * z + self.mix2d] for z in range(NSNAP)])

    def source(self, g, scatter_moments, fission_moments, k):
        src = np.zeros((3, NR, len(self.height)))
        scalar = fission_moments[:, 0]
        for mix, cells in self.mixes:
            if self.fission[mix].any():
                src[0, cells] = (self.fission[mix, :, g] @ scalar[:, cells]) / k
            transfer = self.scatter[mix, :, g, :].copy()
            transfer[g] = 0
            if np.any(transfer):
                src[:, cells] += np.einsum("gl,glc->lc", transfer, scatter_moments[:, :, cells])
        return src

    def load_group(self, g, scatter_moments, fission_moments, k):
        return replace(self.base, source=self.source(g, scatter_moments, fission_moments, k),
                       total=self.total[self.materials, g],
                       self_scatter=self.scatter[self.materials, g, g, :].transpose(2, 0, 1), basis=self.basis[g])

    def wall_scale(self, g):
        if self.wall_factor is None:
            return None
        return self.wall_factor[self.snap, g]

    def production(self, moments):
        out = np.zeros(self.materials.shape)
        scalar = moments[:, 0]
        for mix, cells in self.mixes:
            out[cells] = self.fission[mix].sum(axis=1) @ scalar[:, cells]
        return out

    def moments_of(self, cells):
        return np.einsum("la,zar->lrz", self.base.dn, cells)

    # ---------------------------------------------------------------- iteration
    def sweep(self, moments, fission_moments, k, reduced):
        new = moments.copy()
        for g in range(NG):
            data = self.load_group(g, new, fission_moments, k)
            faces, cells = solve_directional_w(data, self.action(g), data.basis if reduced else None, self.wall_scale(g))
            new[g] = self.moments_of(cells)
        return new

    def flat_start(self):
        m = np.zeros((NG, 3, NR, len(self.height)))
        H = self.zones_def[-1][2]
        shape = np.sin(np.pi * (self.zc + 10.0) / (H + 20.0))
        m[:, 0] = shape[None, None, :]
        return m

    def shares(self, moments):
        p = self.volume * self.production(moments)
        tot = p.sum()
        layer = p.sum(axis=0) / tot
        zone = {name: float(layer[self.axial == i].sum()) for i, (name, *_r) in enumerate(self.zones_def)}
        return dict(layer=layer, zone=zone, region_layer=p / tot)

    def end_leakage(self, moments, k, reduced):
        """One consistent sweep: end leakage and absorption per unit production."""
        prod = float(np.sum(self.volume * self.production(moments)))
        leak = absorption = 0.0
        for g in range(NG):
            data = self.load_group(g, moments, moments, k)
            faces, cells = solve_directional_w(data, self.action(g), data.basis if reduced else None, self.wall_scale(g))
            current = np.einsum("a,far->fr", data.angle_weight * data.mu, faces)
            leak += float(-data.area @ current[0] + data.area @ current[-1])
            out_total = self.scatter[self.materials, g, :, 0].sum(axis=-1)
            phi = np.einsum("a,zar->rz", data.angle_weight, cells)
            absorption += float(np.sum(self.volume * (self.total[self.materials, g] - out_total) * phi))
        return dict(end_leakage_over_production=leak / prod, absorption_over_production=absorption / prod)
