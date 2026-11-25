"""Run the frozen AB-source-factor factory's ABA case through its own decks and hosts, unqualified.

The production factory (axial-material-production-qualified-AB-source-factor-20261006)
admits ABA only after an independent AAA reference qualification (qualify_aba).
This separate driver does NOT call qualify_aba and does NOT modify the factory:
it reads the factory's sealed archives/training, decks and runtime, and writes
every output under validation/artifacts/aba-picard-unqualified-20261126/ with a
NOT_REFERENCE_QUALIFIED.txt marker. The stage sequence is the factory's own:

  case_setup -> white_tracking -> make_route_contract -> bootstrap_axial
  (FLU + SPOLEAK) -> bootstrap_radial (SPOPROJ FIXB + SpotRefR64) ->
  b2i_seal_bootstrap (CLOSED/0) -> maps: prepare_r64_next_projected ->
  picard_radial (SpotStepR64 + ASM SPOD 1 FIXB) -> admit_candidate_radial ->
  picard_axial (FLU/SPOGBAL/SPOSTATE/SPOXCONV/SPOLEAK) -> close_r64_returned ->
  checker_parent + check_one_map_xsm -> check_convergence_gate (5e-7 AND gate).

Hosts linked against the absent Homebrew libstdc++ are copied and rebound to
/usr/lib/libc++ exactly as d4a_wall_picard_step.bind_host does (they import no
libstdc++ symbols). Dragon runs with the restored gfortran runtime library path.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "validation/artifacts"
FACTORY = ART / "axial-material-production-qualified-AB-source-factor-20261006"
PREPARED_SHA = "d461ff6f7c7917674ca143c307ebe2a9e70337184e0429d061b156824dfaf761"
OUT = ART / "aba-picard-unqualified-20261126"
A1B2A3 = ART / "a1b2a3-gate-test-20261101/context"
OLD_ROOT = "${SPOT_ROOT}"
LIBS = Path(os.environ.get("SPOT_TOOLS_ROOT", ROOT.parent / "_tools")) / "envs/fortran-build/lib"
HOSTS = ("prepare_r64_next_projected", "admit_candidate_radial", "close_r64_returned", "check_one_map_xsm",
         "check_convergence_gate", "b2i_seal_bootstrap", "make_route_contract", "white_tracking")
RSS_CAP_BYTES = 4 * 2**30
WALL_CAP_SECONDS = 3 * 3600
MAX_MAPS = 30

sys.path.insert(0, str(FACTORY / "runtime"))
import production_runner as factory  # noqa: E402  (read-only use of the factory's own checks)
from production_inputs import ProductionConfig  # noqa: E402


def factory_module(name):
    """Load a module from the factory runtime by path, independent of sys.path order."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("factory_" + name, FACTORY / "runtime" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def local(path):
    return Path(str(path).replace(OLD_ROOT, str(ROOT), 1))


def sha(path):
    return factory.sha256(Path(path))


# --------------------------------------------------------------------------- dry run
def admission_dry_run():
    """Read-only: factory hashes, ABA archive slots, rank 1, plane materials vs A1-B2-A3."""
    # Append (never prepend): the factory runtime's own modules, e.g. its SN32
    # white_receiver_tracking, must keep precedence over same-named repository copies.
    sys.path.append(str(ROOT / "validation/d4_reference"))
    sys.path.append(str(ROOT / "validation/axial_material"))
    import numpy as np
    from d4a_3d_reference_xs import directories, vector
    from snapshot_control_preflight import _open_xsm
    out = {}
    prepared = FACTORY / "prepared.json"
    out["prepared_sha256_matches"] = sha(prepared) == PREPARED_SHA
    data = json.loads(prepared.read_text())
    out["local_files"] = {name: sha(FACTORY / name) == digest for name, digest in data["local_files"].items()}
    out["inputs"] = {}
    for key, item in data["inputs"].items():
        path = local(item["path"])
        out["inputs"][key] = dict(path=str(path), exists=path.exists(),
                                  sha256_matches=path.exists() and sha(path) == item["sha256"])
    for name in ("case_spec", "rank_addendum"):
        path = local(data[name]["path"])
        out[name + "_sha256_matches"] = path.exists() and sha(path) == data[name]["sha256"]
    for directory in ("archives", "training"):
        try:
            factory.verify_sealed_directory(FACTORY / directory)
            out[directory + "_seal"] = "PASS"
        except Exception as exc:                                    # report, do not hide
            out[directory + "_seal"] = f"FAIL: {exc}"
    with _open_xsm(FACTORY / "training/common_basis.xsm") as x:
        ranks = vector(x, x.root, "POD-RANK-G", 1)
        out["common_basis_groups"] = int(len(ranks))
        out["common_basis_rank_all_1"] = bool(len(ranks) == 370 and np.all(ranks == 1))
    out["aaa_status"] = json.loads((FACTORY / "AAA/run_status.json").read_text())["classification"]

    def plane_xs(path):
        with _open_xsm(path) as x:
            n = int(vector(x, x.root, "LISTDIM", 1)[0])
            libs = directories(x, x.root, "MICROLIB2", n)
            res = []
            for lib in libs:
                macro = x.directory(lib["MACROLIB"][0])            # MICROLIB2 item -> its MACROLIB
                groups = directories(x, macro, "GROUP", 370)
                res.append(np.array([vector(x, g, "NTOT0") for g in groups]))
            return n, res
    n_aba, aba = plane_xs(FACTORY / "archives/aba_snapshots.xsm")
    n_aaa, aaa = plane_xs(FACTORY / "archives/aaa_snapshots.xsm")
    out["aba_listdim"] = n_aba
    out["aba_mixtures_per_plane"] = [int(p.shape[1]) for p in aba]
    out["aba_vs_aaa_identical_by_plane"] = [bool(np.array_equal(a, b)) for a, b in zip(aba, aaa)]
    with _open_xsm(A1B2A3 / "axial_macro.xsm") as x:
        macro = np.array([vector(x, g, "NTOT0") for g in directories(x, x.root, "GROUP", 370)])
    per = aba[0].shape[1]
    out["a1b2a3_axial_mixtures"] = int(macro.shape[1])
    out["aba_plane_vs_a1b2a3_plane_NTOT0_identical"] = [
        bool(np.array_equal(aba[p].astype(macro.dtype), macro[:, p * per:(p + 1) * per])) for p in range(n_aba)]
    out["aba_plane_vs_a1b2a3_plane_NTOT0_max_rel"] = [
        float(np.max(abs(aba[p] - macro[:, p * per:(p + 1) * per]) / np.maximum(abs(macro[:, p * per:(p + 1) * per]), 1e-30)))
        for p in range(n_aba)]
    track = local(data["inputs"]["radial_track_A"]["path"])
    out["radial_track_sha256"] = sha(track)
    out["a1b2a3_radial_sha256"] = [sha(A1B2A3 / f"radial{i}.bin") for i in (1, 2, 3)]
    out["factory_would_refuse_aba"] = ("qualify_aba requires an AAA_REFERENCE_QUALIFIED receipt; AAA status is "
                                       + out["aaa_status"])
    return out


# --------------------------------------------------------------------------- execution
def bind_hosts(target):
    target.mkdir(parents=True, exist_ok=False)
    receipt = {}
    old = "/opt/homebrew/opt/gcc/lib/gcc/current/libstdc++.6.dylib"
    for name in HOSTS:
        source = FACTORY / "runtime" / name
        dest = target / name
        shutil.copy2(source, dest)
        libraries = subprocess.check_output(["otool", "-L", source], text=True)
        if old in libraries:
            imports = subprocess.check_output(["nm", "-m", "-u", source], text=True)
            if "libstdc++" in imports:
                raise RuntimeError("Host imports libstdc++ symbols; cannot rebind: " + name)
            subprocess.run(["install_name_tool", "-change", old, "/usr/lib/libc++.1.dylib", dest], check=True)
            subprocess.run(["codesign", "--force", "-s", "-", dest], check=True, capture_output=True)
        receipt[name] = {"factory": sha(source), "local": sha(dest), "rebound": old in libraries}
    (target / "bindings.json").write_text(json.dumps(receipt, indent=2) + "\n")


class Executor:
    def __init__(self, ledger):
        self.start = time.monotonic()
        self.ledger = ledger
        self.records = []
        self.env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
                        VECLIB_MAXIMUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", DYLD_LIBRARY_PATH=str(LIBS))
        self.peak_rss = 0

    def run(self, directory, label, command, cap, marker=None, deck=None):
        remaining = WALL_CAP_SECONDS - (time.monotonic() - self.start)
        if remaining <= 0:
            raise RuntimeError("3 h wall-time limit reached; no next stage started")
        limit = min(cap, remaining)
        log = directory / f"{label}.log"
        t0 = time.monotonic()
        stdin = (directory / deck).open("rb") if deck else subprocess.DEVNULL
        with log.open("xb") as out:
            proc = subprocess.Popen(command, cwd=directory, stdin=stdin, stdout=out, stderr=subprocess.STDOUT,
                                    env=self.env, start_new_session=True)
            stage_peak = 0
            try:
                while True:
                    try:
                        code = proc.wait(timeout=2.0)
                        break
                    except subprocess.TimeoutExpired:
                        pass
                    rss = self.group_rss(proc.pid)
                    stage_peak = max(stage_peak, rss)
                    if rss > RSS_CAP_BYTES:
                        raise RuntimeError(f"RSS {rss / 2**30:.2f} GiB above the 4 GiB limit in {label}")
                    if time.monotonic() - t0 > limit:
                        raise RuntimeError(f"Stage {label} exceeded its wall limit {limit:.0f} s")
            except BaseException:
                os.killpg(proc.pid, signal.SIGTERM)
                time.sleep(2)
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGKILL)
                raise
            finally:
                if deck:
                    stdin.close()
        elapsed = time.monotonic() - t0
        self.peak_rss = max(self.peak_rss, stage_peak)
        text = log.read_text(errors="replace")
        record = dict(stage=str(directory.relative_to(OUT) / label), seconds=elapsed, exit=code,
                      peak_rss_mib=stage_peak / 2**20)
        self.records.append(record)
        self.ledger.write_text(json.dumps(self.records, indent=1) + "\n")
        if code:
            raise RuntimeError(f"{label} exited with status {code}")
        if deck:
            factory.check_dragon_log(text, marker or "")
        elif marker and marker not in text.splitlines():
            raise RuntimeError(f"Host marker missing in {label}: {marker}")
        return text

    @staticmethod
    def group_rss(pgid):
        out = subprocess.run(["ps", "-A", "-o", "pgid=,rss="], capture_output=True, text=True).stdout
        return 1024 * sum(int(r) for g, r in (line.split() for line in out.splitlines() if line.strip())
                          if int(g) == pgid)


def link(source, dest):
    if not Path(source).is_file():
        raise RuntimeError(f"Missing input {source}")
    os.symlink(Path(source).resolve(), dest)


def keff_of(log_text):
    m = re.findall(r"FLU2DR-TERM OUTER-GATE=(\w+) IEXTF=\s*(\d+).*?KEFF=\s*([0-9.Ee+-]+)", log_text)
    return dict(gate=m[-1][0], outers=int(m[-1][1]), keff=float(m[-1][2])) if m else None


def progress(message):
    print(time.strftime("%H:%M:%S"), message, flush=True)
    with (OUT / "progress.log").open("a") as f:
        f.write(time.strftime("%Y-%m-%dT%H:%M:%S ") + message + "\n")


def run():
    data = json.loads((FACTORY / "prepared.json").read_text())
    if sha(FACTORY / "prepared.json") != PREPARED_SHA:
        raise RuntimeError("Factory prepared.json changed")
    factory.verify_sealed_directory(FACTORY / "archives")
    factory.verify_sealed_directory(FACTORY / "training")
    config = ProductionConfig(**data["production_config"])
    budget = data["budgets"]
    OUT.mkdir(parents=False, exist_ok=False)
    (OUT / "NOT_REFERENCE_QUALIFIED.txt").write_text(
        "NOT REFERENCE-QUALIFIED.\n"
        "This ABA (A1-B2-A3) coupled run uses the frozen factory\n"
        f"{FACTORY.name} decks, hosts and sealed archives,\n"
        "but bypasses the factory's qualify_aba rule (which requires an independent CE\n"
        "AAA_REFERENCE_QUALIFIED receipt; the AAA case status is WAITING_REFERENCE).\n"
        "Chosen by J on 2026-11-26. Its numbers are a SPOT numerical fixed point only,\n"
        "with no independent accuracy qualification.\n")
    (OUT / "dry_run.json").write_text(json.dumps(admission_dry_run(), indent=2) + "\n")
    bind_hosts(OUT / "host")
    runtime, decks, host = FACTORY / "runtime", FACTORY / "decks", OUT / "host"
    ex = Executor(OUT / "stages.json")
    status = dict(classification="RUNNING", started_unix=time.time(), maps=[], qualification="NOT_REFERENCE_QUALIFIED")

    def save():
        (OUT / "run_status.json").write_text(json.dumps(status, indent=2) + "\n")

    def deck(directory, name, cap, marker):
        shutil.copy2(decks / name, directory / name)
        return ex.run(directory, Path(name).stem, [str(runtime / "Dragon")], cap, marker, name)

    def hostrun(directory, name, args, marker=None):
        return ex.run(directory, name, [str(host / name), *args], budget["host_seconds"], marker)

    save()
    try:
        setup = OUT / "bootstrap"
        setup.mkdir()
        link(FACTORY / "archives/aba_snapshots.xsm", setup / "case_snapshots.xsm")
        link(local(data["inputs"]["radial_track_A"]["path"]), setup / "initial_radial_track.bin")
        shutil.copy2(FACTORY / "training/common_basis.xsm", setup / "basis_reference.xsm")
        for name in ("SpotRefR64.c2m", "SpotPlaneR64.c2m"):
            shutil.copy2(runtime / name, setup / name)
        deck(setup, "case_setup.x2m", budget["setup_seconds"], "AXMAT-CASE-SETUP-COMPLETE")
        (setup / "initial_axial_track.xsm").rename(setup / "initial_axial_track_unmarked.xsm")
        hostrun(setup, "white_tracking", ["initial_axial_track_unmarked.xsm", "initial_axial_track.xsm"],
                "AXMAT-WHITE-TRACKING-COMPLETE")
        verify_white_tracking_copy = factory_module("white_receiver_tracking").verify_white_tracking_copy
        (setup / "white_tracking_admission.json").write_text(json.dumps(
            verify_white_tracking_copy(setup / "initial_axial_track_unmarked.xsm", setup / "initial_axial_track.xsm"),
            indent=2) + "\n")
        hostrun(setup, "make_route_contract", config.contract_arguments("ABA"))
        text = deck(setup, "bootstrap_axial.x2m", budget["bootstrap_axial_seconds"], "AXMAT-BOOTSTRAP-AXIAL-COMPLETE")
        status["bootstrap_axial"] = keff_of(text)
        deck(setup, "bootstrap_radial.x2m", budget["bootstrap_radial_seconds"], "AXMAT-BOOTSTRAP-RADIAL-COMPLETE")
        hostrun(setup, "b2i_seal_bootstrap", ["seed_axial.xsm", "initial_axial_track.xsm", "refreshed_snapshots.xsm",
                "route_contract.xsm", "closed_axial.xsm", "closed_snapshots.xsm"],
                "SPOT-R64 B2I BOOTSTRAP COMMITTED CLOSED/0")
        save()
        progress(f"BOOTSTRAP complete: {json.dumps(status['bootstrap_axial'])}; "
                 f"elapsed {time.monotonic() - ex.start:.0f} s")
        parent = setup
        for epoch in range(1, MAX_MAPS + 1):
            cur = OUT / f"map{epoch:03d}"
            cur.mkdir()
            for name in ("initial_axial_track.xsm", "initial_axial_macrolib.xsm", "basis_reference.xsm",
                         "initial_radial_track.bin", "route_contract.xsm"):
                link(setup / name, cur / name)
            shutil.copy2(runtime / "SpotStepR64.c2m", cur / "SpotStepR64.c2m")
            link(parent / "closed_axial.xsm", cur / "parent_axial_closed.xsm")
            link(parent / "closed_snapshots.xsm", cur / "parent_snapshots_closed.xsm")
            t0 = time.monotonic()
            hostrun(cur, "prepare_r64_next_projected", ["parent_axial_closed.xsm", "parent_snapshots_closed.xsm",
                    "initial_axial_track.xsm", "route_contract.xsm", "projected_proposal.xsm"],
                    "SPOT-R64 B2J PROJECT PREPARATION COMPLETE NO-TRANSPORT")
            deck(cur, "picard_radial.x2m", budget["radial_seconds"], "AXMAT-PICARD-RADIAL-COMPLETE")
            hostrun(cur, "admit_candidate_radial", ["candidate_radial.xsm", "route_contract.xsm"])
            axial_text = deck(cur, "picard_axial.x2m", budget["axial_seconds"], "AXMAT-PICARD-AXIAL-COMPLETE")
            hostrun(cur, "close_r64_returned", ["candidate_axial.xsm", "candidate_snapshots.xsm", "route_contract.xsm",
                    "closed_axial.xsm", "closed_snapshots.xsm"], f"SPOT-R64 CLOSED/{epoch} COMPLETE NO-TRANSPORT")
            deck(cur, "checker_parent.x2m", budget["host_seconds"], "")
            hostrun(cur, "check_one_map_xsm", ["--reencoded" if epoch == 1 else "--continued", "basis_reference.xsm",
                    "candidate_system.xsm", "parent_for_checker.xsm", "candidate_axial.xsm",
                    "candidate_snapshots.xsm"], "ONE-MAP-XSM COMPLETE")
            gate = factory.parse_gate(hostrun(cur, "check_convergence_gate", ["closed_axial.xsm"], "SPOT-GATE COMPLETE"))
            leak = re.findall(r"AXMAT-PICARD-AXIAL-COMPLETE\s+([0-9.Ee+-]+)", axial_text)
            entry = dict(epoch=epoch, **gate, axial=keff_of(axial_text), leak_change=float(leak[-1]) if leak else None,
                         map_seconds=time.monotonic() - t0)
            status["maps"].append(entry)
            save()
            if epoch % 5 == 0 or gate["classification"] == "VALID_MET":
                progress(f"map {epoch}: k={entry['axial']['keff'] if entry['axial'] else None} "
                         f"defects={gate['defects']} {gate['classification']}")
            if gate["classification"] == "VALID_MET":
                status["classification"] = "VALID_MET_NOT_REFERENCE_QUALIFIED"
                break
            parent = cur
        else:
            status["classification"] = "MAP_CAP_NOT_MET"
    except BaseException as exc:
        status["classification"] = "STOPPED"
        status["error"] = str(exc)
        raise
    finally:
        status["finished_unix"] = time.time()
        status["wall_seconds"] = time.monotonic() - ex.start
        status["peak_rss_mib"] = ex.peak_rss / 2**20
        save()
    return status


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage", choices=["dry-run", "run"])
    args = ap.parse_args()
    if args.stage == "dry-run":
        print(json.dumps(admission_dry_run(), indent=2))
    else:
        print(json.dumps(run(), indent=2))


if __name__ == "__main__":
    main()
