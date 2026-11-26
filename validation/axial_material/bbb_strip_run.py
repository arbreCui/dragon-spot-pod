"""Run the archived AAA thin-strip tool (aaa_shared_wall_strip_native binary; its C++ source is lost)
on the BBB shared-model library: same geometry, tallies and settings structure as
validation/artifacts/aaa-shared-mg-20261119/wall_strip_run, materials taken from the BBB mgxs.h5
(built by shared_mgxs_build.py with --map 9-16,9-16,9-16; material names kept as aaa_mNN so that
materials.xml and the tool's archived tally checks are unchanged).

  python3 bbb_strip_run.py LABEL --seed S [--particles 10000 --inactive 30 --batches 150] [--cap 3600]
Output: validation/artifacts/bbb-wall-calibration-20261127/<LABEL>/strips.tsv (+ run.json).
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
AAA = ROOT / "validation/artifacts/aaa-shared-mg-20261119/wall_strip_run"
OUT = ROOT / "validation/artifacts/bbb-wall-calibration-20261127"
TOOL = AAA / "strip_native"


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("label")
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--particles", type=int, default=10000)
    ap.add_argument("--inactive", type=int, default=30)
    ap.add_argument("--batches", type=int, default=150)
    ap.add_argument("--cap", type=float, default=3600)
    ap.add_argument("--rss-cap-gib", type=float, default=2.0)
    ap.add_argument("--mgxs", type=Path, default=OUT / "openmc/mgxs.h5")
    a = ap.parse_args()
    work = OUT / a.label
    work.mkdir(parents=True, exist_ok=False)
    for name in ("geometry.xml", "materials.xml", "tallies.xml"):
        shutil.copy2(AAA / name, work / name)          # follows the archived symlinks
    shutil.copy2(a.mgxs, work / "mgxs.h5")
    st = ET.parse(AAA / "settings.xml")
    r = st.getroot()
    for tag, val in (("particles", a.particles), ("batches", a.batches), ("inactive", a.inactive), ("seed", a.seed)):
        r.find(tag).text = str(val)
    r.find("state_point").find("batches").text = str(a.batches)
    st.write(work / "settings.xml", xml_declaration=True, encoding="utf-8")
    env = dict(os.environ, OMP_NUM_THREADS="1")
    t0, peak = time.monotonic(), 0
    with (work / "openmc.log").open("x") as log:
        proc = subprocess.Popen([str(TOOL), "--run"], cwd=work, stdout=log, stderr=subprocess.STDOUT, env=env,
                                start_new_session=True)
        while True:
            try:
                code = proc.wait(timeout=5)
                break
            except subprocess.TimeoutExpired:
                rss = subprocess.run(["ps", "-o", "rss=", "-p", str(proc.pid)], capture_output=True, text=True).stdout
                peak = max(peak, 1024 * int(rss.strip() or 0))
                if time.monotonic() - t0 > a.cap or peak > a.rss_cap_gib * 2**30:
                    os.killpg(proc.pid, 15)
                    proc.wait()
                    code = "killed"
                    break
    res = dict(label=a.label, seed=a.seed, particles=a.particles, inactive=a.inactive, batches=a.batches,
               exit=code, seconds=time.monotonic() - t0, peak_rss_mib=peak / 2**20,
               tool_sha256=sha(TOOL), mgxs_sha256=sha(work / "mgxs.h5"),
               strips_rows=(sum(1 for _ in open(work / "strips.tsv")) - 1) if (work / "strips.tsv").exists() else 0)
    (work / "run.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
