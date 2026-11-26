"""CE k-infinity of one A1-B2-A3 plane material: all 12 layers filled with plane A (or B), reflective z ends.

Copies the production CE inputs (white hexagonal sides kept), maps every cell's
material to the chosen plane's material of the same radial role, makes both
z-plane boundaries reflective and runs a short OpenMC eigenvalue calculation.
Compare with the deterministic 2D 370-group MOC k-infinity of the factory
training snapshots (archives/snapshot_A.xsm, snapshot_B.xsm; option B0).

  python3 ce_plane_kinf.py A|B [--particles 50000 --inactive 50 --batches 150]
Writes validation/artifacts/a1b2a3-residual-20261126/ce_kinf_<plane>/ and ce_kinf_<plane>.json.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "validation/artifacts/a1b2a3-ce-reference-20261126/production"
OUT = ROOT / "validation/artifacts/a1b2a3-residual-20261126"
# radial role -> material id per plane (production materials.xml)
ROLES = {"fuel": ("7", "13"), "he_hole": ("8", "14"), "he_gap": ("9", "15"), "clad": ("10", "16"), "coolant": ("12", "18")}
THREADS = 8


def build(work, plane, particles, inactive, batches):
    work.mkdir(parents=True, exist_ok=False)
    for name in ("materials.xml", "tallies.xml"):
        shutil.copy2(SRC / name, work / name)
    col = 0 if plane == "A" else 1
    remap = {ids[1 - col]: ids[col] for ids in ROLES.values()}
    geom = ET.parse(SRC / "geometry.xml")
    changed = ends = 0
    for c in geom.getroot().iter("cell"):
        if c.get("material") in remap:
            c.set("material", remap[c.get("material")])
            changed += 1
    for s in geom.getroot().iter("surface"):
        if s.get("type") == "z-plane" and s.get("boundary") == "vacuum":
            s.set("boundary", "reflective")
            ends += 1
    if ends != 2 or changed != (32 if plane == "A" else 64):
        raise RuntimeError(f"unexpected model edit: {ends} ends, {changed} cells remapped")
    geom.write(work / "geometry.xml", xml_declaration=True, encoding="utf-8")
    st = ET.parse(SRC / "settings.xml")
    r = st.getroot()
    r.find("particles").text, r.find("inactive").text, r.find("batches").text = map(str, (particles, inactive, batches))
    r.find("state_point").find("batches").text = str(batches)
    st.write(work / "settings.xml", xml_declaration=True, encoding="utf-8")
    return changed


def execute(work, wall_cap=1800, rss_cap=2 * 2**30):
    t0, peak = time.monotonic(), 0
    with (work / "openmc.log").open("x") as log:
        proc = subprocess.Popen(["openmc", "-s", str(THREADS)], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                                env=dict(os.environ, OMP_NUM_THREADS=str(THREADS)), start_new_session=True)
        while True:
            try:
                code = proc.wait(timeout=5)
                break
            except subprocess.TimeoutExpired:
                pass
            out = subprocess.run(["ps", "-o", "rss=", "-p", str(proc.pid)], capture_output=True, text=True).stdout
            peak = max(peak, 1024 * int(out.strip() or 0))
            if time.monotonic() - t0 > wall_cap or peak > rss_cap:
                os.killpg(proc.pid, 15)
                proc.wait()
                return dict(exit="killed", reason="wall" if peak <= rss_cap else "rss",
                            seconds=time.monotonic() - t0, peak_rss_mib=peak / 2**20)
    return dict(exit=code, seconds=time.monotonic() - t0, peak_rss_mib=peak / 2**20)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plane", choices=["A", "B"])
    ap.add_argument("--particles", type=int, default=50000)
    ap.add_argument("--inactive", type=int, default=50)
    ap.add_argument("--batches", type=int, default=150)
    ap.add_argument("--label", default="", help="suffix of the output directory and json")
    a = ap.parse_args()
    name = f"ce_kinf_{a.plane}{a.label}"
    work = OUT / name
    res = dict(plane=a.plane, cells_remapped=build(work, a.plane, a.particles, a.inactive, a.batches),
               settings=dict(particles=a.particles, inactive=a.inactive, batches=a.batches, threads=THREADS))
    res["execution"] = execute(work)
    if res["execution"]["exit"] == 0:
        import openmc
        sp = openmc.StatePoint(work / f"statepoint.{a.batches}.h5")
        res.update(k=float(sp.keff.nominal_value), k_sd=float(sp.keff.std_dev))
    (OUT / f"{name}.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
