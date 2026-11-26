"""Build the OpenMC multigroup library of the AAA "shared 370-group model" from a Dragon macrolib
(rewrite of the lost builder; definitions from validation/artifacts/aaa-shared-mg-20261119/openmc/prepared.json):

  root data : NTOT0 + raw SCAT00 with isotropic angular redistribution and the original fission
              birth matrix (sum over fission families of NUSIGF x CHI)
  event law : A = max(NFTOT+NG, T - rowsum(SCAT00)), zero replaced by 1e-10; scatter event rate T-A,
              outgoing probability SCAT00/rowsum, secondary weight multiplier rowsum/(T-A)

Each macrolib mixture i becomes material "<prefix>_mNN" at the temperature of the reference
materials.xml.  Mixture mapping: --map "1-24" (identity) or e.g. "9-16,9-16,9-16" (three planes
of B taken from an A1-B2-A3 macrolib).

  python3 shared_mgxs_build.py MACROLIB OUT.h5 [--map ...] [--prefix aaa] [--compare REF.h5]
Validation: the AAA factory macrolib (axial-material-production-qualified-AB-source-factor-20261006/
AAA/bootstrap/initial_axial_macrolib.xsm) must reproduce aaa-shared-mg-20261119/openmc/mgxs.h5.
"""
import argparse
from pathlib import Path
import sys

import h5py
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path += [str(ROOT / "validation/d4_reference"), str(ROOT / "validation/axial_material")]
from d4a_3d_reference_xs import directories, vector  # noqa: E402
from snapshot_control_preflight import _open_xsm  # noqa: E402

REF = ROOT / "validation/artifacts/aaa-shared-mg-20261119/openmc"
NG = 370


def parse_map(text, nmix):
    if text is None:
        return list(range(1, nmix + 1))
    out = []
    for part in text.split(","):
        a, b = (int(x) for x in part.split("-"))
        out += list(range(a, b + 1))
    return out


def read_macrolib(path):
    with _open_xsm(path) as m:
        sv = vector(m, m.root, "STATE-VECTOR", 1)
        nmix = int(sv[1])
        energy = vector(m, m.root, "ENERGY").astype(np.float64)
        groups = directories(m, m.root, "GROUP", NG)
        tot = np.zeros((nmix, NG))
        nftot = np.zeros((nmix, NG))
        ngam = np.zeros((nmix, NG))
        S = np.zeros((nmix, NG, NG))            # S[i, from, to]
        nus, chi = [], []
        for g, d in enumerate(groups):
            tot[:, g] = vector(m, d, "NTOT0")
            nftot[:, g] = vector(m, d, "NFTOT") if "NFTOT" in d else 0.0
            ngam[:, g] = vector(m, d, "NG") if "NG" in d else 0.0
            ijj = vector(m, d, "IJJS00", 1)
            njj = vector(m, d, "NJJS00", 1)
            ipos = vector(m, d, "IPOS00", 1)
            scat = vector(m, d, "SCAT00")
            for i in range(nmix):
                for k in range(njj[i]):
                    gp = ijj[i] - 1 - k                   # source group of the transfer into g
                    S[i, gp, g] += scat[ipos[i] - 1 + k]
            nus.append(vector(m, d, "NUSIGF").reshape(-1, nmix))
            chi.append(vector(m, d, "CHI").reshape(-1, nmix))
    nus = np.array(nus, dtype=np.float64)       # (g, family, mix)
    chi = np.array(chi, dtype=np.float64)
    return dict(nmix=nmix, energy=energy, tot=tot.astype(np.float64), nftot=nftot, ng=ngam, S=S, nus=nus, chi=chi)


def material(lib, i):
    T = lib["tot"][i]
    S = lib["S"][i]
    rowsum = S.sum(axis=1)
    A = np.maximum(lib["nftot"][i] + lib["ng"][i], T - rowsum)
    A[A == 0.0] = 1.0e-10
    event = T - A
    with np.errstate(divide="ignore", invalid="ignore"):
        prob = np.where(rowsum[:, None] > 0, S / rowsum[:, None], 0.0)
        mult = np.where(event > 0, rowsum / event, 1.0)
    nuf = np.einsum("gf,hf->gh", lib["nus"][:, :, i], lib["chi"][:, :, i])   # (from, to)
    fissionable = bool(np.any(lib["nus"][:, :, i] > 0))
    return dict(T=T, A=A, event=event, prob=prob, mult=mult, nuf=nuf, fission=lib["nftot"][i],
                fissionable=fissionable)


def write(lib, mapping, out, prefix, temperatures):
    with h5py.File(out, "x") as f:
        ref = h5py.File(REF / "mgxs.h5", "r")
        for key, value in ref.attrs.items():
            f.attrs[key] = value
        for n, mix in enumerate(mapping, start=1):
            mat = material(lib, mix - 1)
            name = f"{prefix}_m{n:02d}"
            kT = temperatures[n - 1]
            g = f.create_group(name)
            g.attrs["fissionable"] = np.bool_(mat["fissionable"])
            g.attrs["order"] = np.int64(2)
            g.attrs["representation"] = np.bytes_(b"isotropic")
            g.attrs["scatter_format"] = np.bytes_(b"tabular")
            g.attrs["scatter_shape"] = np.bytes_(b"[G][G'][Order]")
            kts = f.require_group("kTs") if False else g.create_group("kTs")
            label = f"{int(round(kT))}K"
            ref_kt = ref[f"aaa_m{n:02d}/kTs"]
            kts[label] = ref_kt[list(ref_kt.keys())[0]][()]
            t = g.create_group(label)
            t["total"] = mat["T"]
            t["absorption"] = mat["A"]
            if mat["fissionable"]:
                t["fission"] = mat["fission"]
                t["nu-fission"] = mat["nuf"]
            sd = t.create_group("scatter_data")
            gmin, gmax, smat, mmat = [], [], [], []
            for gi in range(NG):
                nz = np.nonzero(mat["prob"][gi])[0]
                lo, hi = (nz.min(), nz.max()) if len(nz) else (gi, gi)
                gmin.append(lo + 1)
                gmax.append(hi + 1)
                for gj in range(lo, hi + 1):
                    # tabular isotropic angular table of order 2: half the raw SCAT00
                    # production transfer at each of the two cosine points
                    v = 0.5 * mat["event"][gi] * mat["prob"][gi, gj] * mat["mult"][gi]
                    smat += [v, v]
                    mmat.append(mat["mult"][gi])
            sd["g_min"] = np.array(gmin, dtype=np.int64)
            sd["g_max"] = np.array(gmax, dtype=np.int64)
            sd["scatter_matrix"] = np.array(smat)
            sd["multiplicity_matrix"] = np.array(mmat)


def compare(a, b):
    worst = 0.0
    report = []
    with h5py.File(a) as x, h5py.File(b) as y:
        for name in y:
            gx, gy = x[name], y[name]
            for path in ("total", "absorption", "fission", "nu-fission", "scatter_data/g_min",
                         "scatter_data/g_max", "scatter_data/scatter_matrix", "scatter_data/multiplicity_matrix"):
                kx = [k for k in gx if k != "kTs"][0]
                ky = [k for k in gy if k != "kTs"][0]
                if path not in gy[ky]:
                    continue
                u, v = np.asarray(gx[kx][path]), np.asarray(gy[ky][path])
                if u.shape != v.shape:
                    report.append((name, path, "shape", u.shape, v.shape))
                    worst = np.inf
                    continue
                d = float(np.max(np.abs(u - v) / np.maximum(np.abs(v), 1e-300))) if u.size else 0.0
                worst = max(worst, d)
                if d > 0:
                    report.append((name, path, d))
    return worst, report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("macrolib", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--map")
    ap.add_argument("--prefix", default="aaa")
    ap.add_argument("--compare", type=Path)
    a = ap.parse_args()
    import xml.etree.ElementTree as ET
    temps = [float(m.get("temperature")) for m in ET.parse(REF / "materials.xml").getroot().iter("material")]
    lib = read_macrolib(a.macrolib)
    mapping = parse_map(a.map, lib["nmix"])
    if len(mapping) != 24:
        raise SystemExit("expected 24 materials")
    write(lib, mapping, a.out, a.prefix, temps)
    if a.compare:
        worst, report = compare(a.out, a.compare)
        print("max relative difference", worst)
        for r in report[:20]:
            print(r)


if __name__ == "__main__":
    main()
