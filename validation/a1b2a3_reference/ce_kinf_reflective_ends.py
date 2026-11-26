"""CE k with reflective instead of vacuum axial ends (white sides kept): an axial-leakage-free k for A1-B2-A3.

Copies the production CE inputs, changes only the two z-plane boundaries, runs a
short OpenMC eigenvalue calculation and writes summary_kinf_reflective_ends.json.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "validation/artifacts/a1b2a3-ce-reference-20261126/production"
OUT = ROOT / "validation/artifacts/a1b2a3-ce-reference-20261126/kinf_reflective_ends"


def main(particles=50000, inactive=50, batches=150):
    OUT.mkdir(parents=False, exist_ok=False)
    for name in ("materials.xml", "tallies.xml"):
        shutil.copy2(SRC / name, OUT / name)
    geom = ET.parse(SRC / "geometry.xml")
    changed = 0
    for s in geom.getroot().iter("surface"):
        if s.get("type") == "z-plane" and s.get("boundary") == "vacuum":
            s.set("boundary", "reflective")
            changed += 1
    if changed != 2:
        raise RuntimeError(f"expected two vacuum z-planes, found {changed}")
    geom.write(OUT / "geometry.xml", xml_declaration=True, encoding="utf-8")
    st = ET.parse(SRC / "settings.xml")
    r = st.getroot()
    r.find("particles").text, r.find("inactive").text, r.find("batches").text = map(str, (particles, inactive, batches))
    r.find("state_point").find("batches").text = str(batches)
    st.write(OUT / "settings.xml", xml_declaration=True, encoding="utf-8")
    t0 = time.monotonic()
    with (OUT / "openmc.log").open("x") as log:
        subprocess.run(["openmc", "-s", "8"], cwd=OUT, stdout=log, stderr=subprocess.STDOUT, check=True,
                       env=dict(os.environ, OMP_NUM_THREADS="8"), timeout=1800)
    import openmc
    sp = openmc.StatePoint(OUT / f"statepoint.{batches}.h5")
    t = sp.get_tally(name="layer_rates").get_pandas_dataframe()
    nu = t[t["score"] == "nu-fission"]["mean"].to_numpy()
    planes = [nu[4 * i:4 * i + 4].sum() / nu.sum() * 100 for i in range(3)]
    res = dict(k_reflective_ends=sp.keff.nominal_value, k_sd=sp.keff.std_dev, plane_shares_percent=planes,
               seconds=time.monotonic() - t0, particles=particles, inactive=inactive, batches=batches)
    (OUT.parent / "summary_kinf_reflective_ends.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
