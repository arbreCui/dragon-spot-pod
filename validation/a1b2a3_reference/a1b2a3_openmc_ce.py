"""Independent continuous-energy OpenMC reference for the A1-B2-A3 (ABA) case.

Reuses the already prepared and audited ABA CE physical model of
axial-material-ce-qualified-AB-compensated-20261004/ABA (geometry.xml,
materials.xml, tallies.xml; built with the same conventions as the executed AAA
CE reference): one hexagonal pin cell with eight annular regions, six white side
surfaces, vacuum ends at z = 0 and 150 cm, planes A (0-50), B (50-100), A
(100-150), ENDF/B-VIII.1 HDF5 at the stated temperatures with interpolation.
Only the sampling settings, thread count and the local cross_sections path change.

Subcommands:
  check       read-only: library hashes and nuclide densities/temperatures against the
              deterministic ABA snapshot archive (which equals A1-B2-A3 plane by plane)
  smoke       short run for lost particles and throughput
  production  bounded run (wall cap) and comparison with both SPOT lineages
Outputs only under validation/artifacts/a1b2a3-ce-reference-20261126/.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "validation/artifacts"
SOURCE = ART / "axial-material-ce-qualified-AB-compensated-20261004/ABA"
SNAPSHOTS = ART / "axial-material-production-qualified-AB-source-factor-20261006/archives/aba_snapshots.xsm"
OUT = ART / "a1b2a3-ce-reference-20261126"
LIBRARY = Path(os.environ.get("OPENMC_CROSS_SECTIONS",
                              ROOT.parent / "openmc-workspace/data/endfb-viii.1-hdf5/cross_sections.xml"))
LINEAGES = {
    "standalone_SPOOPP64_native": dict(k=1.4244091858, shares=[22.618, 54.765, 22.618],
                                       source="validation/artifacts/a1b2a3-full-run-20261124"),
    "factory_ASM_SPOD_coupled": dict(k=1.4841483319, shares=[18.188, 63.624, 18.188],
                                     source="validation/artifacts/aba-picard-unqualified-20261126"),
}
THREADS = 8


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


# --------------------------------------------------------------------------- check
NAME_MAP = {"U5": "U235", "U8": "U238", "U34": "U234", "U35": "U235", "U36": "U236", "U38": "U238", "Pu38": "Pu238", "Pu39": "Pu239",
            "Pu40": "Pu240", "Pu41": "Pu241", "Pu42": "Pu242", "Am": "Am241", "O": "O16", "Si": "Si28",
            "Ti": "Ti48", "He4int": "He4", "He4ext": "He4", "Na": "Na23", "Na23": "Na23"}


def ce_materials():
    root = ET.parse(SOURCE / "materials.xml").getroot()
    out = {}
    for m in root.iter("material"):
        out[m.get("name")] = dict(temperature=float(m.get("temperature")),
                                  nuclides={n.get("name"): float(n.get("ao")) for n in m.iter("nuclide")})
    return out


def deterministic_mixtures():
    sys.path.append(str(ROOT / "validation/d4_reference"))
    sys.path.append(str(ROOT / "validation/axial_material"))
    import numpy as np
    from d4a_3d_reference_xs import directories, vector
    from snapshot_control_preflight import _open_xsm
    planes = []
    with _open_xsm(SNAPSHOTS) as x:
        for lib in directories(x, x.root, "MICROLIB2", 3):
            n = lib["ISOTOPESMIX"][1]
            names = np.frombuffer(x.read(lib["ISOTOPESUSED"][0], lib["ISOTOPESUSED"][1]), "<i4").tobytes().decode("ascii")
            mix, dens, temp = (vector(x, lib, "ISOTOPESMIX", 1), vector(x, lib, "ISOTOPESDENS"),
                               vector(x, lib, "ISOTOPESTEMP"))
            mixtures = {}
            for i in range(n):
                raw = names[i * 12:(i + 1) * 12].strip()
                base = re.split(r"_AI|\s", raw)[0]
                nuc = NAME_MAP.get(base, base)
                entry = mixtures.setdefault(int(mix[i]), dict(temperature=float(temp[i]), nuclides={}))
                entry["nuclides"][nuc] = entry["nuclides"].get(nuc, 0.0) + float(dens[i])
            planes.append(mixtures)
    return planes


def check():
    ce = ce_materials()
    planes = deterministic_mixtures()
    report = dict(library=str(LIBRARY), library_exists=LIBRARY.exists())
    executed = json.loads((SOURCE / "execution.json").read_text())
    lib_ok, n = True, 0
    for path, digest in executed["files"].items():
        if "endfb-viii.1-hdf5" in path:
            local = Path(str(path).replace("${HOME}/", str(ROOT.parent) + "/"))
            n += 1
            lib_ok &= local.exists() and sha(local) == digest
    report["library_files_checked"] = n
    report["library_identical_to_prepared_ABA_inputs"] = bool(lib_ok)
    matches = []
    for p, letter in zip(range(3), "ABA"):
        for mix, det in sorted(planes[p].items()):
            best = None
            for name, m in ce.items():
                if not name.startswith(f"AXMAT_{letter}_") or set(m["nuclides"]) != set(det["nuclides"]):
                    continue
                rel = max(abs(m["nuclides"][k] / det["nuclides"][k] - 1) for k in det["nuclides"])
                if best is None or rel < best[1]:
                    best = (name, rel, m["temperature"] - det["temperature"])
            matches.append(dict(plane=p + 1, mixture=mix, ce_material=best and best[0],
                                max_rel_density_diff=best and best[1], temperature_diff_K=best and best[2]))
    report["material_matches"] = matches
    report["all_materials_match_1e-6"] = all(m["ce_material"] and m["max_rel_density_diff"] < 1e-6
                                             and abs(m["temperature_diff_K"]) < 0.01 for m in matches)  # float32 storage
    return report


# --------------------------------------------------------------------------- run
def stage(work, particles, inactive, batches, seed=310033):
    work.mkdir(parents=True, exist_ok=False)
    for name in ("geometry.xml", "tallies.xml"):
        shutil.copy2(SOURCE / name, work / name)
    mats = ET.parse(SOURCE / "materials.xml")
    mats.getroot().find("cross_sections").text = str(LIBRARY)
    mats.write(work / "materials.xml", xml_declaration=True, encoding="utf-8")
    settings = ET.parse(SOURCE / "settings.xml")
    r = settings.getroot()
    r.find("particles").text = str(particles)
    r.find("batches").text = str(batches)
    r.find("inactive").text = str(inactive)
    r.find("seed").text = str(seed)
    r.find("state_point").find("batches").text = str(batches)      # final statepoint only
    settings.write(work / "settings.xml", xml_declaration=True, encoding="utf-8")


def execute(work, wall_cap, rss_cap=8 * 2**30):
    env = dict(os.environ, OMP_NUM_THREADS=str(THREADS), OPENMC_CROSS_SECTIONS=str(LIBRARY))
    t0 = time.monotonic()
    peak = 0
    with (work / "openmc.log").open("x") as log:
        proc = subprocess.Popen(["openmc", "-s", str(THREADS)], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                                env=env, start_new_session=True)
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


def results(work, batches):
    import numpy as np
    import openmc
    sp = openmc.StatePoint(work / f"statepoint.{batches}.h5")
    k = sp.keff
    t = sp.get_tally(name="layer_rates")
    df = t.get_pandas_dataframe()
    nu = df[df["score"] == "nu-fission"]
    mean, sd = nu["mean"].to_numpy(), nu["std. dev."].to_numpy()
    plane_mean = np.array([mean[4 * i:4 * i + 4].sum() for i in range(3)])
    plane_var = np.array([(sd[4 * i:4 * i + 4] ** 2).sum() for i in range(3)])
    total = plane_mean.sum()
    shares = plane_mean / total
    # Delta method, bins treated as independent (no covariance in the tally output): conservative.
    share_sd = np.sqrt(((1 - shares) ** 2 * plane_var + shares ** 2 * (plane_var.sum() - plane_var)) / total ** 2)
    region = sp.get_tally(name="region_layer_rates").get_pandas_dataframe()
    rnu = region[region["score"] == "nu-fission"]["mean"].to_numpy().reshape(12, 8)
    lost = int(re.findall(r"(\d+)\s+lost", (work / "openmc.log").read_text())[-1]) if re.search(
        r"\d+\s+lost", (work / "openmc.log").read_text()) else 0
    return dict(k=float(k.nominal_value), k_sd=float(k.std_dev), k_pcm_sd=1e5 * float(k.std_dev),
                plane_nufission_share_percent=(100 * shares).tolist(), plane_share_sd_points=(100 * share_sd).tolist(),
                layer_nufission_share_percent=(100 * mean / total).tolist(),
                region_nufission_share_by_plane_percent=[(100 * rnu[4 * i:4 * i + 4].sum(axis=0) / total).tolist()
                                                         for i in range(3)],
                n_batches=int(sp.n_batches), n_inactive=int(sp.n_inactive), particles=int(sp.n_particles),
                lost_particles_reported=lost, runtime=dict(sp.runtime))


def compare(res):
    kref = res["k"]
    out = {}
    for name, l in LINEAGES.items():
        rho = 1e5 * (1 / kref - 1 / l["k"])
        out[name] = dict(k=l["k"], reactivity_minus_ce_pcm=rho,
                         reactivity_sd_pcm=1e5 * res["k_sd"] / kref ** 2,
                         share_minus_ce_points=[a - b for a, b in zip(l["shares"], res["plane_nufission_share_percent"])],
                         source=l["source"])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage", choices=["check", "smoke", "production"])
    ap.add_argument("--particles", type=int, default=20000)
    ap.add_argument("--inactive", type=int, default=20)
    ap.add_argument("--batches", type=int, default=40)
    ap.add_argument("--wall-cap", type=float, default=3 * 3600)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.stage == "check":
        rep = check()
        (OUT / "input_check.json").write_text(json.dumps(rep, indent=2) + "\n")
        print(json.dumps({k: v for k, v in rep.items() if k != "material_matches"}, indent=2))
        return
    work = OUT / args.stage
    stage(work, args.particles, args.inactive, args.batches)
    run = execute(work, args.wall_cap)
    summary = dict(stage=args.stage, settings=dict(particles=args.particles, inactive=args.inactive,
                   batches=args.batches, threads=THREADS, wall_cap_s=args.wall_cap), execution=run,
                   model_source=str(SOURCE), library=str(LIBRARY))
    if run["exit"] == 0:
        summary["result"] = results(work, args.batches)
        summary["comparison"] = compare(summary["result"])
    (OUT / f"summary_{args.stage}.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
