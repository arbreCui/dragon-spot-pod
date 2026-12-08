#!/usr/bin/env python3
"""DONJON side of the IRENA-30 3-D two-step comparison (2026-12-05).

Mixtures are written as one single-state L_MULTICOMPO (openmc2donjon writer, 33 groups of the group's CPOs) and
read with NCR (MIX i USE).  Mixture order is always: 1 CSD rod, 2 DSDF follower, 3 PNL (from the group's
tone_pij compo33, extracted once through NCR into nonfuel/macro_nonfuel.txt), then the fuel-column mixtures of
the chosen XS set.

Geometry: HEXZ 91 positions (ring order of the group's decks: ring 1 DSDF at 0,2,4, ring 3 CSD at 0,3,...,
ring 4 EXT, ring 5 PNL), side 10.1036 cm, SPLITL 2, radial VOID; 3-D: 245 cm on a DZ mesh, vacuum ends, CSD
positions follower below 217.5 cm and rod above; 2-D: one 10 cm slab with reflective ends.

  python3 core3d_donjon.py run SET OUTDIR [--dz 2.5] [--sn 8] [--scat 2] [--2d] [--rods in|out]
     SET = group (timing test with the group's INT/EXT CPOs) | conv | spot
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT.parent / "openmc2donjon/src"))
from openmc2donjon.macrolib import read_macrolib_ascii  # noqa: E402
from openmc2donjon.multicompo import MixtureXS, write_multicompo  # noqa: E402

OUT = ROOT / "validation/artifacts/irena-core3d-20261205"
DONJON = ROOT.parent / "_tools/dragon-5.1/bin/Donjon"
HEIGHT, ROD_BOTTOM, SIDE = 245.0, 217.5, 10.1036
RINGS = [["INT"], ["DSDF", "INT"] * 3, ["INT"] * 12, ["CSD", "INT", "INT"] * 6, ["EXT"] * 24, ["PNL"] * 30]
POSITIONS = [k for ring in RINGS for k in ring]
COLUMN = {"INT": (("PLEN", 0, 90), ("FERT", 90, 120), ("FIS_INT", 120, 145), ("FERT", 145, 165),
                  ("FIS_INT", 165, 200), ("PLEN", 200, 245)),
          "EXT": (("PLEN", 0, 90), ("FERT", 90, 120), ("FIS_EXT", 120, 210), ("PLEN", 210, 245))}


def mixtures_from_macro(path, names):
    m = read_macrolib_ascii(path)
    out = []
    for i, name in enumerate(names):
        scat = np.stack([m.scatter[l][i] for l in sorted(m.scatter)])     # [moment, from, to]
        neg = scat[0] < 0                    # compo33 non-fuel: one -3e-9 thermal up-scatter entry; zero it
        if neg.any():
            assert -scat[0][neg].min() < 1e-6 * scat[0].max(), name
            scat[0][neg] = 0.0
        if not np.allclose(scat[0].sum(axis=1), m.sigs[0][i], rtol=1e-5, atol=1e-7):
            raise ValueError(f"{name}: scatter orientation check failed")
        fiss = bool((m.nusigf[i] > 0).any())
        out.append(MixtureXS(name=name, total=m.ntot0[i].copy(), absorption=m.ntot0[i] - scat[0].sum(axis=1),
                             fission=m.nusigf[i] / 2.9 if fiss else np.zeros(m.ngroups),
                             nu_fission=m.nusigf[i].copy(), chi=m.chi[i].copy() if fiss else np.zeros(m.ngroups),
                             scatter_matrix=scat, fissionable=fiss))
    return out, np.asarray(m.energy, float)


def nonfuel():
    nf, energy = mixtures_from_macro(OUT / "nonfuel/macro_nonfuel.txt", ["CSD", "DSDF", "PNL"])
    swap = [x for x in os.environ.get("CORE3D_NONFUEL_CE", "").split(",") if x]
    if swap:      # 2026-12-07 rod check: replace these non-fuel mixtures by the CE-homogenized ones
        import dataclasses
        ce = np.load(OUT / "ce2d_ari_mgxs/nonfuel_ce.npz")
        for i, m in enumerate(nf):
            if m.name in swap:
                lo = 25              # below 67.9 eV CE bins are noisy/empty (negligible flux): keep compo33 rows
                sc = np.zeros_like(m.scatter_matrix)
                sc[:2, :lo] = np.nan_to_num(ce[f"{m.name}_scatter"][:, :lo])
                sc[:, lo:] = m.scatter_matrix[:, lo:]
                sc[0] = np.clip(sc[0], 0, None)
                tot = m.total.copy(); tot[:lo] = ce[f"{m.name}_total"][:lo]
                nf[i] = dataclasses.replace(m, total=tot, scatter_matrix=sc,
                                            absorption=np.clip(tot - sc[0].sum(1), 0, None))
    return nf, energy


def mixture_set(name):
    """(mixtures after the 3 non-fuel ones, map position-kind -> list of (mixture number, z0, z1))."""
    nf, energy = nonfuel()
    if name == "group":
        fuel, _ = mixtures_from_macro(OUT / "nonfuel/macro_groupfuel.txt", ["FIS_INT", "FIS_EXT"])
        mixes = nf + fuel
        num = {"FIS_INT": 4, "FIS_EXT": 5, "FERT": 4, "PLEN": 2}       # timing test only
        cols = {k: [(num[n], z0, z1) for n, z0, z1 in v] for k, v in COLUMN.items()}
    elif name in ("conv", "convce"):
        from core3d_xs import conventional
        if name == "convce":          # 2026-12-06 FI-deficit study: conventional + CE-DRAGON delta
            sys.path.insert(0, str(HERE.parent / "irena_fi_deficit"))
            from corr import corrected_conventional as conventional
        fuel = conventional()
        mixes = nf + fuel
        num = {m.name: i + 1 for i, m in enumerate(mixes)}
        cols = {k: [(num[n], z0, z1) for n, z0, z1 in v] for k, v in COLUMN.items()}
    elif name == "spot":
        from core3d_xs import spot_layers
        cols, fuel = {}, []
        for kind, fuel_key in (("INT", "int"), ("EXT", "ext")):
            layers, edges = spot_layers(fuel_key)
            first = len(nf) + len(fuel) + 1
            cols[kind] = [(first + j, edges[j], edges[j + 1]) for j in range(len(layers))]
            fuel += layers
        mixes = nf + fuel
    else:
        raise ValueError(name)
    return mixes, cols, energy


def column_at(segments, z0, z1):
    zc = 0.5 * (z0 + z1)
    hits = [m for m, a, b in segments if a < zc < b]
    assert len(hits) == 1, (zc, segments)
    return hits[0]


def deck(cols, nmix, dz, sn, scat, two_d, rods, mco, edi, solver="sn"):
    """One macrolib mixture per (layer, position): id = 91*layer + position + 1, taken FROM its compo mixture, so
    that EDI MERG MIX gives the reaction rates of every assembly layer directly."""
    if two_d:
        mesh = [0.0, 10.0]
    else:
        n = int(round(HEIGHT / dz))
        mesh = [round(i * dz, 6) for i in range(n + 1)]
    layers = []
    for z0, z1 in zip(mesh[:-1], mesh[1:]):
        row = []
        for kind in POSITIONS:
            if kind in ("INT", "EXT"):
                row.append(column_at(cols[kind], 130.0, 140.0) if two_d else column_at(cols[kind], z0, z1))
            elif kind == "CSD":
                rod_in = (rods == "in") if two_d else (z0 >= float(os.environ.get("CORE3D_ROD_BOTTOM", ROD_BOTTOM)) - 1e-9)
                row.append(1 if rod_in else 2)
            else:
                row.append({"DSDF": 2, "PNL": 3}[kind])
        layers.append(row)
    npos = len(POSITIONS)
    ncell = npos * len(layers)
    bc = "Z- REFL Z+ REFL" if two_d else "Z- VOID Z+ VOID"
    lines = ["MODULE GEO: NCR: SNT: ASM: FLU: TRIVAT: TRIVAA: FLUD: EDI: GREP: END: ;",
             "LINKED_LIST CPO MACRO GEOM TRACK SYSTEM FLUX EDIRES ;",
             "REAL keff ;",
             f"SEQ_ASCII CPO_ASC :: FILE '{mco}' ;",
             f"SEQ_ASCII EDI_ASC :: FILE '{edi}edi.txt' ;",
             "CPO := CPO_ASC ;",
             f"MACRO := NCR: CPO :: EDIT 0 MACRO NMIX {ncell}",
             "  COMPO CPO CPO"]
    for j, row in enumerate(layers):
        for p, m in enumerate(row):
            lines.append(f"  MIX {j * npos + p + 1} FROM {m} ENDMIX")
    lines += [";", f"GEOM := GEO: :: HEXZ {npos} {len(layers)} EDIT 0", f"  {bc} HBC COMPLETE VOID",
              f"  SIDE {SIDE} SPLITL 2", "  MESHZ"]
    for i in range(0, len(mesh), 10):
        lines.append("   " + " ".join(f"{v:.4f}" for v in mesh[i:i + 10]))
    lines.append("  MIX")
    for j in range(len(layers)):
        ids = list(range(j * npos + 1, (j + 1) * npos + 1))
        for i in range(0, npos, 20):
            lines.append("   " + " ".join(str(v) for v in ids[i:i + 20]))
    lines.append(";")
    if solver == "sn":
        lines += [f"TRACK := SNT: GEOM :: EDIT 0 DIAM 1 SN {sn} SCAT {scat} ;",
                  "SYSTEM := ASM: MACRO TRACK :: ARM ;",
                  "FLUX := FLU: SYSTEM MACRO TRACK :: EDIT 1 TYPE K EXTE 500 1.0E-6 ;"]
    else:                                    # simplified PN (TRIVAC), as in the group's component full-core SPN deck
        lines += [f"TRACK := TRIVAT: GEOM :: EDIT 1 MAXR 2000000 DUAL 1 1 SPN {sn} SCAT {scat} ;",
                  "SYSTEM := TRIVAA: MACRO TRACK :: EDIT 0 ;",
                  "FLUX := FLUD: SYSTEM TRACK :: EDIT 1 ADI 5 EXTE 500 1.0E-6 ACCE 5 3 ;"]
    lines += ["GREP: FLUX :: GETVAL 'K-EFFECTIVE' 1 >>keff<< ;",
              "ECHO 'CORE3D-DONJON-KEFF' keff ;",
              "EDIRES := EDI: MACRO TRACK FLUX :: EDIT 0 MERG MIX COND SAVE ;",
              "EDI_ASC := EDIRES ;",
              "END: ;", 'QUIT "LIST" .']
    return "\n".join(lines) + "\n", mesh, layers


def read_lcm_records(path, names):
    """Minimal LCM ASCII reader (types 1 int, 2 real, 4 double): every record whose name is in `names`, in file
    order, as numpy arrays."""
    out = {n: [] for n in names}
    with open(path) as f:
        for line in f:
            if not line.startswith("->"):
                continue
            head = line[2:line.index("<-")].split()
            level, nlen, typ, count = (int(v) for v in head[:4])
            if count <= 0 or nlen <= 0:
                continue
            name = f.readline().rstrip("\n")[:nlen].strip()
            if typ in (1, 2, 4):
                vals = []
                while len(vals) < count:
                    vals += f.readline().split()
                if name in out:
                    out[name].append(np.array(vals, float if typ != 1 else int))
            elif typ == 3:
                nchar = 4 * count
                got = 0
                while got < nchar:
                    got += len(f.readline().rstrip("\n")) or 80
    return out


def edit_rates(edi_path, mixes, layers):
    """Per (layer, position): one-group flux volume integral and nu-fission rate, nu-fission rebuilt from the
    33-group compo data with the merged 33->1 flux spectrum not available: use the condensed EDI records."""
    rec = read_lcm_records(edi_path, ("FLUX-INTG", "NUSIGF", "VOLUME", "NTOT0"))
    flux = rec["FLUX-INTG"][-1]
    nusf = rec["NUSIGF"][-1] if rec["NUSIGF"] else np.zeros_like(flux)
    shape = (len(layers), len(POSITIONS))
    if flux.size != shape[0] * shape[1]:
        raise ValueError(f"EDI flux size {flux.size} != {shape}")
    return dict(flux=flux.reshape(shape), nufission_rate=(flux * nusf).reshape(shape),
                volume=rec["VOLUME"][-1].reshape(shape) if rec["VOLUME"] and rec["VOLUME"][-1].size == flux.size else np.zeros(shape))


def run(a):
    out = a.outdir
    out.mkdir(parents=True, exist_ok=True)
    mixes, cols, energy = mixture_set(a.set)
    # CLE-2000 limits file-name tokens: stage through a short directory
    io = Path(tempfile.mkdtemp(prefix="c3d_", dir="/tmp"))
    write_multicompo(mixes, energy[::-1], io / "c.txt", comment=f"IRENA-30 core3d {a.set}")
    text, mesh, layers = deck(cols, len(mixes), a.dz, a.sn, a.scat, a.two_d, a.rods, io / "c.txt", f"{io}/", a.solver)
    (out / "core3d.x2m").write_text(text)
    t0 = time.time()
    with (out / "core3d.x2m").open("rb") as stdin, (out / "donjon.log").open("wb") as log:
        code = subprocess.run([str(DONJON)], cwd=io, stdin=stdin, stdout=log, stderr=subprocess.STDOUT).returncode
    el = time.time() - t0
    for name in ("edi.txt", "c.txt"):
        if (io / name).exists():
            shutil.move(str(io / name), out / name)
    shutil.rmtree(io, ignore_errors=True)
    log = (out / "donjon.log").read_text(errors="replace")
    k = re.findall(r"CORE3D-DONJON-KEFF\s+([0-9.Ee+-]+)", log)
    res = dict(rod_bottom=float(os.environ.get("CORE3D_ROD_BOTTOM", ROD_BOTTOM)), set=a.set, solver=a.solver, two_d=a.two_d, rods=a.rods, dz=a.dz, sn=a.sn, scat=a.scat, exit=code, seconds=el,
               k=float(k[-1]) if k else None, mixtures=[m.name for m in mixes], layers=len(layers), mesh=mesh,
               cell_mixture=layers)
    if k:
        np.savez(out / "cell_rates.npz", **edit_rates(out / "edi.txt", mixes, layers))
    (out / "result.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({x: res[x] for x in ("set", "two_d", "exit", "seconds", "k")}))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("step", choices=("run",))
    ap.add_argument("set", choices=("group", "conv", "convce", "spot"))
    ap.add_argument("outdir", type=Path)
    ap.add_argument("--dz", type=float, default=2.5)
    ap.add_argument("--sn", type=int, default=8)
    ap.add_argument("--scat", type=int, default=2)
    ap.add_argument("--2d", dest="two_d", action="store_true")
    ap.add_argument("--rods", choices=("in", "out"), default="out")
    ap.add_argument("--solver", choices=("sn", "spn"), default="sn")
    run(ap.parse_args())


if __name__ == "__main__":
    main()
