"""Privately relink the D4-A map-9 radial executable with its linear sweep tables."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from d4a_wall_p1_build import BASE, CASE, LIBS, OVERRIDES, PROBE, ROOT, VERSION, digest


def build(output, group_sweep=False):
    expected = json.loads((PROBE / "input_identity.json").read_text())
    main = ROOT / "src/DRAGON.o"
    for path in (main, *LIBS):
        key = f"${SPOT_ROOT}/{path.relative_to(ROOT)}"
        if digest(path) != expected["protected"][key]:
            raise ValueError(f"Original link input changed: {path}")
    baseline = digest(BASE)
    if baseline != json.loads((PROBE / "experiment_status.json").read_text())["candidate_sha256"]:
        raise ValueError("Unexpected map-9 baseline")
    source_dir = Path(__file__).resolve().parent
    fc = os.environ.get("FC", str(ROOT.parent / "_tools/envs/fortran-build/bin/gfortran"))
    flags = ["-O2", "-march=native", "-ffp-contract=off", "-g", "-fPIC", "-frecord-marker=4"]
    includes = ["-I" + str(lib.parent / "modules") for lib in (LIBS[3], LIBS[0])]
    module = "d4a_cached_sweep.f90"
    core = "SPOR64_A8.f90"
    patch = source_dir / "d4a_cached_sweep.patch"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix="radial-build-") as scratch:
        directory = Path(scratch)
        for name in (*OVERRIDES, core):
            path = directory / name
            path.write_bytes(subprocess.check_output(["git", "show", f"{VERSION}:src/{name}"], cwd=ROOT))
            if name in OVERRIDES and digest(path) != expected["sources_inputs"][f"${SPOT_ROOT}/src/{name}"]:
                raise ValueError(f"Unexpected repaired source: {name}")
        pristine = digest(directory / core)
        with patch.open("rb") as changes:
            subprocess.run(["patch", "-p0"], cwd=directory, stdin=changes, check=True)
        shutil.copyfile(source_dir / module, directory / module)
        names = (*OVERRIDES, module, core)
        for name in names:
            subprocess.run([fc, *flags, *includes, "-c", name], cwd=directory, check=True)
        objects = [Path(name).with_suffix(".o") for name in names]
        link_flags = []
        parallel = {}
        if group_sweep:
            # Only the original track routine is compiled with OpenMP. The
            # matrix application, GMRES, and its convergence test stay serial.
            reference = json.loads((CASE / "radial_group_sweep/build.json").read_text())
            sweep = directory / "MCGFCF.f"
            sweep.write_bytes(subprocess.check_output(["git", "show", f"{VERSION}:src/MCGFCF.f"], cwd=ROOT))
            if (digest(sweep) != reference["source_sha256"][sweep.name] or
                    flags != reference["compile_flags"] or
                    subprocess.check_output([fc, "--version"], text=True).splitlines()[0] != reference["compiler_version"]):
                raise ValueError("OpenMP sweep build differs from the native group-sweep recipe")
            subprocess.run([fc, *flags, *includes, "-fopenmp", "-fdump-tree-omplower",
                            "-c", sweep.name, "-o", "MCGFCF.o"], cwd=directory, check=True)
            dump, = directory.glob("*omplower*")
            parallel_loops = [line.strip() for line in dump.read_text().splitlines() if "#pragma omp parallel" in line]
            if len(parallel_loops) != 5 or parallel_loops[1] != reference["lowered_2d_isotropic_loop"]:
                raise ValueError("Unexpected lowering of the original native group sweep")
            omp = Path(subprocess.check_output([fc, "-print-file-name=libgomp.dylib"], text=True).strip()).resolve(strict=True)
            if digest(omp) != reference["openmp_library_sha256"]:
                raise ValueError("Unexpected OpenMP library")
            objects.append(Path("MCGFCF.o"))
            link_flags.append("-fopenmp")
            parallel = {"openmp_object": "MCGFCF.o", "openmp_object_sha256": digest(sweep.with_suffix(".o")),
                        "openmp_source_sha256": digest(sweep), "openmp_library": str(omp),
                        "openmp_library_sha256": digest(omp), "maximum_radial_sweep_threads": 8,
                        "scope": "Only the native MCGFCF energy-group loop in the radial track sweep may use workers"}
        subprocess.run([fc, *flags, *link_flags, main, *objects, *LIBS, "-o", "Dragon"], cwd=directory, check=True)
        binary = directory / "Dragon"
        receipt = {"baseline_sha256": baseline, "source_commit": VERSION,
                   "original_radial_core_sha256": pristine, "radial_core_patch_sha256": digest(patch),
                   "sources": {name: digest(directory / name) for name in names},
                   "links": {str(p.relative_to(ROOT)): digest(p) for p in (main, *LIBS)},
                   "compiler_version": subprocess.check_output([fc, "--version"], text=True).splitlines()[0],
                   "compile_flags": flags, "runtime_sha256": digest(binary), "enable": "SPOT_D4A_RESPONSE_DIR",
                   "terminal": "original signed track sweep and original ACA true residual per retiring group"}
        if group_sweep:
            if "_GOMP_parallel" not in subprocess.check_output(["nm", "-u", binary], text=True):
                raise ValueError("Linked radial executable is missing its energy-group parallel loop")
            receipt.update(parallel)
            receipt["dynamic_libraries"] = subprocess.check_output(["otool", "-L", binary], text=True).splitlines()[1:]
        output.mkdir(exist_ok=False)
        binary.replace(output / "Dragon")
        if group_sweep:
            (directory / "MCGFCF.o").replace(output / "MCGFCF.o")
        (output / "build.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--group-sweep", action="store_true")
    args = parser.parse_args()
    output = args.output or CASE / ("radial_cached_groups" if args.group_sweep else "radial_cached")
    print(json.dumps(build(output, args.group_sweep), indent=2))
