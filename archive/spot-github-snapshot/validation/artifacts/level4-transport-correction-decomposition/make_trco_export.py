#!/usr/bin/env python3
"""Produce a transport-corrected P0 variant of an MGXEXP export.

DIAGNOSTIC ONLY.  The frozen Level-4 reference uses the raw export --
NTOT0 and the P2 scattering matrix -- while the DRAGON solve uses the
transport-corrected data (NTOT0 - TRANC, SIGW00 - TRANC, P0).  Feeding
the corrected data to OpenMC makes the Monte Carlo solve *the same
approximate problem* the deterministic route solves, so the difference
between the two OpenMC results isolates the transport-correction
modelling choice.  Nothing here is a better reference than the frozen
one; it is a decomposition of a known modelling difference.

Correction applied, mirroring ASMDRV:
    TOTAL(g)        -= TRANC(mix,g)
    SCATTER_SUM(g)  -= TRANC(mix,g)
    SCATTER0(g->g)  -= TRANC(mix,g)
    SCATTER1, SCATTER2 dropped; DIM nleg 3 -> 1
ABSORPTION is unchanged, since TOTAL and SCATTER_SUM move together.
"""
import sys
from pathlib import Path

src, tranc_path, dst = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])

tr = {}
with tranc_path.open() as fh:
    header = fh.readline().split()
    nmix, ngrp = int(header[1]), int(header[2])
    for line in fh:
        im, ig, v = line.split()
        tr[(int(im), int(ig))] = float(v)

out, mix = [], None
lines = src.read_text().splitlines()
i, n = 0, len(lines)
while i < n:
    line = lines[i]
    tok = line.split()
    if tok and tok[0] == "DIM":
        out.append(f"DIM  {tok[1]:>7} {tok[2]:>7} {1:>7} {tok[4]:>7}")
        i += 1; continue
    if tok and tok[0] == "MATERIAL":
        mix = int(tok[1]); out.append(line); i += 1; continue
    if tok and tok[0] in ("TOTAL", "SCATTER_SUM"):
        out.append(line); i += 1
        vals, want = [], ngrp
        while len(vals) < want:
            vals.extend(float(x) for x in lines[i].split()); i += 1
        vals = [v - tr[(mix, g + 1)] for g, v in enumerate(vals)]
        for j in range(0, want, 4):
            out.append("".join(f"{v:24.16E}" for v in vals[j:j + 4]))
        continue
    if tok and tok[0] == "SCATTER":
        order = int(tok[1])
        if order == 0:
            out.append(line); i += 1
            while lines[i].strip() != "END_SCATTER":
                s, d, v = lines[i].split()
                s, d, v = int(s), int(d), float(v)
                if s == d:
                    v -= tr[(mix, d)]
                out.append(f"{s:8d}{d:8d}{v:24.16E}")
                i += 1
            out.append(lines[i]); i += 1
        else:                       # drop the P1 and P2 blocks entirely
            while lines[i].strip() != "END_SCATTER":
                i += 1
            i += 1
        continue
    out.append(line); i += 1

dst.write_text("\n".join(out) + "\n")
print(f"  wrote {dst} ({len(out)} lines) from {src.name}")
