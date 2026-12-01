"""Continue D4-A with the original Picard map and its white-wall P1 term.

The default radial mode is the original single-thread solver. After a CLOSED
step, `continue SERIES --radial-mode cached --radial-threads 8` uses native
response tables and up to eight threads for native track sweeps. The cached
matrix operations and axial solves always use one thread.
"""

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from d4a_map9_leakage import MAP, ROOT, digest, manifest_hash


RUNTIME = MAP / "runtime"
SINGLE_THREAD = dict(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
                     VECLIB_MAXIMUM_THREADS="1", BLIS_NUM_THREADS="1")
HOST_NAMES = ("prepare_r64_next_projected", "admit_candidate_radial",
              "close_r64_returned", "check_convergence_gate")


def host_tools(work):
    return work.parent / "host"


def bind_host(work):
    """Remap the old unused C++ dylib load on private copies of the native hosts."""
    host = host_tools(work)
    host.mkdir(parents=True, exist_ok=False)
    receipt = {}
    for name in HOST_NAMES:
        source = RUNTIME / name
        if digest(source) != manifest_hash(RUNTIME / "runtime.sha256", name):
            raise ValueError("Original host changed: " + name)
        imports = subprocess.check_output(["nm", "-m", "-u", source], text=True)
        libraries = subprocess.check_output(["otool", "-L", source], text=True)
        old = "/opt/homebrew/opt/gcc/lib/gcc/current/libstdc++.6.dylib"
        if "libstdc++" in imports or old not in libraries:
            raise ValueError("Cannot replace old C++ load: " + name)
        dest = host / name
        shutil.copy2(source, dest)
        subprocess.run(["install_name_tool", "-change", old, "/usr/lib/libc++.1.dylib", dest], check=True)
        subprocess.run(["codesign", "--force", "-s", "-", dest], check=True)
        subprocess.run(["codesign", "--verify", dest], check=True)
        receipt[name] = {"archived": digest(source), "local": digest(dest)}
    (host / "bindings.json").write_text(json.dumps(receipt, indent=2) + "\n")


def bound_host(work, name):
    path = host_tools(work) / name
    receipt = json.loads((path.parent / "bindings.json").read_text())
    if receipt[name]["archived"] != digest(RUNTIME / name) or receipt[name]["local"] != digest(path):
        raise ValueError("Changed lifecycle host: " + name)
    return path


def run(args, work, log, env=None, threads=1):
    libs = Path(os.environ.get("SPOT_TOOLS_ROOT", ROOT.parent / "_tools")) / "envs/fortran-build/lib"
    native_env = {**os.environ, **(env or {}), **SINGLE_THREAD, "DYLD_LIBRARY_PATH": str(libs.resolve()),
                  "OMP_NUM_THREADS": str(threads), "OMP_THREAD_LIMIT": str(threads),
                  "OMP_DYNAMIC": "FALSE", "OMP_MAX_ACTIVE_LEVELS": "1"}
    with (work / log).open("xb") as out:
        subprocess.run(args, cwd=work, env=native_env, stdout=out, stderr=subprocess.STDOUT, check=True)


def dragon(executable, work, stage, bound, env, threads=1):
    run([sys.executable, str(RUNTIME / "run_bounded_dragon.py"), str(executable),
         str(work / (stage + ".x2m")), str(work / (stage + ".log")), str(bound)],
        work, stage + ".runner.log", env, threads)
    completed_dragon_stage(work, stage)


def completed_dragon_stage(work, stage):
    marker = "D4A-PICARD-" + stage.upper() + "-COMPLETE"
    report = (work / (stage + ".log")).read_text(errors="replace")
    if (">|" + marker not in report or "normal end" not in report.lower() or
            "RAW-MOC-CAPTURE PROCESS PASS" not in (work / (stage + ".runner.log")).read_text()):
        raise ValueError(f"{stage} did not report a successful native termination")
    binding = work / "radial_bindings.json"
    if stage == "radial" and binding.exists() and json.loads(binding.read_text())["mode"] == "cached":
        planes = re.split(r"SPOR64_B2B-CENSUS: PLANE=(\d+)", report)
        if "D4A-CACHED-SWEEP ACTIVE:" not in report or planes[1::2] != ["1", "2", "3"]:
            raise ValueError("Cached radial sweep was not active on the three D4-A planes")
        for plane, block in zip(planes[1::2], planes[2::2]):
            counts = re.findall(r"D4A ORIGINAL RETIREMENT SWEEPS/GROUPS/REJECTIONS\s+(\d+)\s+(\d+)\s+(\d+)", block)
            if not any(int(sweeps) > 0 and int(groups) > 0 for sweeps, groups, _ in counts):
                raise ValueError(f"No original-sweep group residual checks recorded for plane {plane}")


def closed_epoch(work):
    match = re.search(r"^SPOT-R64 CLOSED/(\d+) COMPLETE NO-TRANSPORT$",
                      (work / "close.log").read_text(), flags=re.MULTILINE)
    if match is None or not all((work / f"closed_{field}.xsm").is_file()
                                for field in ("axial", "snapshots")):
        raise ValueError(f"Incomplete native CLOSED state in {work}")
    return int(match[1])


def radial_execution(series, mode, threads):
    if not 1 <= threads <= 8 or (mode == "original" and threads != 1):
        raise ValueError("The original radial solver requires one thread; optimized sweeps support 1–8")
    cpu_count = os.cpu_count()
    if cpu_count is not None and threads > cpu_count:
        raise ValueError(f"Requested {threads} sweep threads on a host with {cpu_count} logical CPUs")
    original = RUNTIME / "Dragon"
    baseline = digest(original)
    binding = {"mode": mode, "threads": threads, "baseline_sha256": baseline}
    if mode == "original":
        binding["runtime_sha256"] = baseline
        return original, {}, binding
    folder = {"cached": "radial_cached_groups" if threads > 1 else "radial_cached",
              "group-sweep": "radial_group_sweep"}[mode]
    binary = series / folder / "Dragon"
    manifest = binary.with_name("build.json")
    build = json.loads(manifest.read_text())
    if build["runtime_sha256"] != digest(binary) or build["baseline_sha256"] != baseline:
        raise ValueError(f"Unbound radial solver in {binary.parent}")
    binding.update(runtime_sha256=build["runtime_sha256"], build_sha256=digest(manifest))
    if "openmp_library" in build:
        omp = Path(build["openmp_library"])
        libs = Path(os.environ.get("SPOT_TOOLS_ROOT", ROOT.parent / "_tools")) / "envs/fortran-build/lib"
        if omp.resolve() != (libs / "libomp.dylib").resolve() or digest(omp) != build["openmp_library_sha256"]:
            raise ValueError("OpenMP runtime does not match the group-sweep build")
        binding["openmp_library_sha256"] = build["openmp_library_sha256"]
    if threads > 1:
        parity_path = series / "radial_group_sweep" / f"signed_subset_1_vs_{threads}.json"
        parity = json.loads(parity_path.read_text())
        binary_key = "cached_candidate_sha256" if mode == "cached" else "radial_binary_sha256"
        cases = ["original_1", "candidate_1", f"candidate_{threads}"]
        if (parity[binary_key] != binding["runtime_sha256"]
                or parity["compared_binary64_values_per_run"] != 370*144
                or any(parity["results"][case]["unequal_uint64"] != 0 for case in cases)
                or parity["results"][cases[-1]]["team_size"] != threads):
            raise ValueError("The signed sweep comparison does not qualify this binary/thread count")
        if mode == "cached" and parity["linked_object_sha256"] != build["openmp_object_sha256"]:
            raise ValueError("The cached solver links a different native sweep object")
        binding["parallel_holdout_sha256"] = digest(parity_path)
    if mode == "group-sweep":
        return binary, {}, binding

    tables = series / "radial_response_ready"
    if threads == 1 and not (tables / "ready.json").exists():
        tables = series / "radial_response"
    ready = tables / "ready.json"
    metadata = json.loads(ready.read_text())
    map10 = json.loads((series / "map10/axial_bindings.json").read_text())
    if (metadata["format"] != "D4TRAW01" or metadata["complete_native_tracks"] is not True
            or metadata["tracks"] != 91656 or not 1 <= metadata["threads"] <= 8
            or metadata.get("signed_native_holdout_threads", metadata["threads"]) != 1
            or metadata["track_sha256"] != manifest_hash(MAP / "result.sha256", "initial_radial_track.bin")
            or metadata["radial_input_sha256"] != map10["current_radial"]
            or metadata["native_signed_holdout_pass"] is not True):
        raise ValueError("Native radial response tables do not match the D4-A case")
    binding["ready_sha256"] = digest(ready)
    hashes = {}
    for i in range(1, 4):
        plane = metadata["planes"][str(i)]
        name = f"plane{i}.bin"
        hashes[name] = digest(tables / name)
        if (not 1 <= plane.get("threads", metadata["threads"]) <= 8 or hashes[name] != plane["sha256"] or
                not 0 <= plane["heldout_max_per_group_relative_inf"] <= metadata["heldout_relative_limit"] <= 5e-13):
            raise ValueError(f"Native radial response mismatch for {name}")
    binding["response_sha256"] = hashes
    return binary, {"SPOT_D4A_RESPONSE_DIR": str(tables.resolve())}, binding


def radial(work, parent=MAP, mode="original", threads=1, basis_object=None):
    """basis_object (2026-12-02, optional): FIXB basis object of another rank (e.g. the rank-3 D4-A main line);
    the radial deck then uses SPOD <rank> FIXB with it.  None: unchanged."""
    epoch = closed_epoch(parent) + 1
    for name in ("closed_axial.xsm", "closed_snapshots.xsm", "initial_radial_track.bin",
                 "basis_reference.xsm", "initial_axial_track.xsm", "initial_axial_macrolib.xsm",
                 "route_contract.xsm"):
        if digest(MAP / name) != manifest_hash(MAP / "result.sha256", name):
            raise ValueError("CLOSED/9 input changed: " + name)
    for row in (RUNTIME / "runtime.sha256").read_text().splitlines():
        expected, name = row.split()
        if digest(RUNTIME / name) != expected:
            raise ValueError("Original D4-A runtime changed: " + name)
    executable, env, binding = radial_execution(work.parent, mode, threads)
    work.mkdir(parents=True, exist_ok=False)
    (work / "radial_bindings.json").write_text(json.dumps(binding, indent=2) + "\n")
    for name in ("initial_radial_track.bin", "basis_reference.xsm", "initial_axial_track.xsm",
                 "initial_axial_macrolib.xsm", "route_contract.xsm"):
        src = Path(basis_object) if (basis_object and name == "basis_reference.xsm") else MAP / name
        (work / name).symlink_to(src.resolve(strict=True))
    for name in ("axial", "snapshots"):
        (work / f"parent_{name}_closed.xsm").symlink_to(parent / f"closed_{name}.xsm")
    shutil.copy(RUNTIME / "SpotStepR64.c2m", work / "SpotStepR64.c2m")
    for stage in ("radial", "axial"):
        shutil.copy(RUNTIME / ("d4a_rank2_picard_" + stage + ".x2m"), work / (stage + ".x2m"))
    if basis_object:
        deck = (work / "radial.x2m").read_text()
        if deck.count("SPOD 2 FIXB") != 1:
            raise ValueError("unexpected radial deck")
        (work / "radial.x2m").write_text(deck.replace("SPOD 2 FIXB", "SPOD 3 FIXB"))
    run([bound_host(work, "prepare_r64_next_projected"), "parent_axial_closed.xsm", "parent_snapshots_closed.xsm",
         "initial_axial_track.xsm", "route_contract.xsm", "projected_proposal.xsm"], work, "prepare.log")
    if f"SPOT-R64 B2J CLOSED/{epoch-1} -> PROJECTED/{epoch}" not in (work / "prepare.log").read_text().splitlines():
        raise ValueError("Unexpected starting epoch")
    dragon(executable, work, "radial", 10 * 3600, env, threads)
    admit_radial(work)


def admit_radial(work):
    if not (work / "admission.log").exists():
        completed_dragon_stage(work, "radial")
        run([bound_host(work, "admit_candidate_radial"), "candidate_radial.xsm", "route_contract.xsm"],
            work, "admission.log")
    if "H2-X2 R64 RETURNED PRODUCTION-ADMISSION PASS" not in (work / "admission.log").read_text():
        raise ValueError("The radial response must be complete")


def axial(work, executable, wall):
    admit_radial(work)
    if executable == (RUNTIME / "Dragon").resolve():
        raise ValueError("The original solver does not implement the D4-A wall change")
    env = {**os.environ, **SINGLE_THREAD, "SPOT_D4A_WALL_P1": str(wall)}
    bindings = {
        "parent": digest(work / "parent_axial_closed.xsm"),
        "current_radial": digest(work / "candidate_radial.xsm"),
        "system": digest(work / "candidate_system.xsm"),
        "axial_solver": digest(executable),
        "wall": digest(wall),
    }
    with (work / "axial_bindings.json").open("x") as out:
        json.dump(bindings, out, indent=2)
        out.write("\n")
    dragon(executable, work, "axial", 3600, env)
    finish_axial(work)


def finish_axial(work):
    epoch = closed_epoch((work / "parent_axial_closed.xsm").resolve().parent) + 1
    completed_dragon_stage(work, "axial")
    axial_log = (work / "axial.log").read_text(errors="replace")
    if "D4A-WALL-P1 ACTIVE" not in axial_log:
        raise ValueError("The axial solver did not confirm the white-wall first-moment term")
    if "FLU2DR-TERM OUTER-GATE=PASS" not in axial_log:
        raise ValueError("The native axial eigenvalue solve did not converge")
    if not (work / "close.log").exists():
        run([bound_host(work, "close_r64_returned"), "candidate_axial.xsm", "candidate_snapshots.xsm",
             "route_contract.xsm", "closed_axial.xsm", "closed_snapshots.xsm"], work, "close.log")
    if closed_epoch(work) != epoch:
        raise ValueError(f"The native map did not close epoch {epoch}")
    if not (work / "gate.log").exists():
        run([bound_host(work, "check_convergence_gate"), "closed_axial.xsm"], work, "gate.log")
    gate_status(work)


def gate_status(work):
    lines = (work / "gate.log").read_text().splitlines()
    status, = [s.removeprefix("CLASSIFICATION=") for s in lines if s.startswith("CLASSIFICATION=")]
    if "SPOT-GATE COMPLETE" not in lines or status not in ("VALID_MET", "VALID_NOT_MET"):
        raise ValueError(f"Incomplete original convergence gate in {work}")
    return status


def remove_returned_copies(work):
    """Keep CLOSED inputs for the next map and release this step's staging copies."""
    if closed_epoch(work) < 11:
        return
    gate_status(work)
    for name in ("projected_proposal.xsm", "candidate_system.xsm", "candidate_radial.xsm",
                 "candidate_axial.xsm", "candidate_snapshots.xsm"):
        (work / name).unlink(missing_ok=True)


def continue_to_gate(root, radial_mode="original", radial_threads=1):
    executable, wall = root / "runtime/Dragon", root / "wall_p1.dat"
    anchor = root / "map10"
    expected = json.loads((anchor / "axial_bindings.json").read_text())
    if digest(executable) != expected["axial_solver"] or digest(wall) != expected["wall"]:
        raise ValueError("Axial solver or wall input differs from the actual map 10 run")
    with (root / ".continued-picard.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        work = anchor
        while True:
            epoch = closed_epoch(work)
            if work.name != f"map{epoch}":
                raise ValueError(f"Unexpected CLOSED/{epoch} in {work}")
            binding = json.loads((work / "axial_bindings.json").read_text())
            if any(binding[key] != expected[key] for key in ("wall", "axial_solver")):
                raise ValueError(f"Different wall operator in {work}")
            status = gate_status(work)
            remove_returned_copies(work)
            print(f"CLOSED/{epoch} {status}", flush=True)
            if status == "VALID_MET":
                return
            parent, work = work, root / f"map{epoch+1}"
            if not work.exists():
                radial(work, parent, radial_mode, radial_threads)
            if (work / "parent_axial_closed.xsm").resolve(strict=True) != parent / "closed_axial.xsm" or (
                    work / "parent_snapshots_closed.xsm").resolve(strict=True) != parent / "closed_snapshots.xsm":
                raise ValueError(f"Different parent in {work}")
            if not (work / "gate.log").exists():
                if (work / "axial.log").exists():
                    finish_axial(work)
                else:
                    axial(work, executable, wall)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["host", "radial", "axial", "continue"])
    p.add_argument("work", type=Path)
    p.add_argument("--executable", type=Path)
    p.add_argument("--wall", type=Path)
    p.add_argument("--parent", type=Path, default=MAP)
    p.add_argument("--radial-mode", choices=["original", "cached", "group-sweep"], default="original")
    p.add_argument("--radial-threads", type=int, default=1)
    args = p.parse_args()
    if not 1 <= args.radial_threads <= 8 or (args.radial_mode == "original" and args.radial_threads != 1):
        p.error("Use one thread for original or 1–8 threads for cached/group-sweep")
    if args.stage not in ("radial", "continue") and args.radial_mode != "original":
        p.error("--radial-mode is only used in radial and continue stages")
    start = time.monotonic()
    work = args.work.resolve()
    if args.stage == "host":
        bind_host(work)
    elif args.stage == "radial":
        radial(work, args.parent.resolve(strict=True), args.radial_mode, args.radial_threads)
    elif args.stage == "continue":
        continue_to_gate(work, args.radial_mode, args.radial_threads)
    else:
        if args.executable is None or args.wall is None:
            p.error("axial requires --executable and --wall")
        axial(work, args.executable.resolve(strict=True), args.wall.resolve(strict=True))
    print(json.dumps({"stage": args.stage, "seconds": time.monotonic()-start}, allow_nan=False))


if __name__ == "__main__":
    main()
