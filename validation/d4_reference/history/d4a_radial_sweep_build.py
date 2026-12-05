"""Link the original D4-A radial runtime with its native OpenMP group sweep."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from d4a_wall_p1_build import BASE, CASE, LIBS, OVERRIDES, PROBE, ROOT, VERSION, digest


def capture(args, cwd):
    return subprocess.check_output(args, cwd=cwd, text=True)


def build(output):
    identity = json.loads((PROBE / "input_identity.json").read_text())
    baseline = json.loads((PROBE / "experiment_status.json").read_text())["candidate_sha256"]
    if digest(BASE) != baseline:
        raise ValueError("Original map-9 radial runtime changed")
    main = ROOT / "src/DRAGON.o"
    inputs = {str(p.relative_to(ROOT)): digest(p) for p in (main, *LIBS)}
    for name, sha in inputs.items():
        if sha != identity["protected"]["${SPOT_ROOT}/" + name]:
            raise ValueError("Map-9 object or library changed: " + name)
    fc = os.environ.get("FC", str(ROOT.parent / "_tools/envs/fortran-build/bin/gfortran"))
    flags = ["-O2", "-march=native", "-ffp-contract=off", "-g", "-fPIC", "-frecord-marker=4"]
    inc = ["-I" + str(p.parent / "modules") for p in (LIBS[3], LIBS[0])]
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix="radial-sweep-build-") as scratch:
        work = Path(scratch)
        objects = []
        sources = {}
        for name in (*OVERRIDES, "MCGFCF.f"):
            src = work / name
            src.write_bytes(subprocess.check_output(["git", "show", f"{VERSION}:src/{name}"], cwd=ROOT))
            sources[name] = digest(src)
            if name in OVERRIDES and sources[name] != identity["sources_inputs"]["${SPOT_ROOT}/src/" + name]:
                raise ValueError("Original scattering-correction source changed: " + name)
            extra = ["-fopenmp", "-fdump-tree-omplower"] if name == "MCGFCF.f" else []
            obj = src.with_suffix(".o").name
            subprocess.run([fc, *flags, *inc, *extra, "-c", name, "-o", obj], cwd=work, check=True)
            objects.append(obj)
        # GCC's lowered tree binds the *actual* fixed-form directives to this loop.
        dump, = work.glob("*omplower*")
        omp_lines = [x.strip() for x in dump.read_text().splitlines() if "#pragma omp parallel" in x]
        if len(omp_lines) != 5 or not all(word in omp_lines[1] for word in
                                           ("private(il1)", "private(flux)", "private(imu)",
                                            "private(iline)", "private(b)")):
            raise ValueError("Missing 2-D isotropic OpenMP construct or thread-private work arrays")
        subprocess.run([fc, "-fopenmp", "-O2", "-ffp-contract=off", main, *objects,
                        *LIBS, "-o", "Dragon"], cwd=work, check=True)
        imports = capture(["nm", "-u", "Dragon"], work)
        if "_GOMP_parallel" not in imports:
            raise ValueError("Linked radial runtime has no OpenMP parallel entry")
        dependencies = capture(["otool", "-L", "Dragon"], work).splitlines()[1:]
        omp_library = Path(capture([fc, "-print-file-name=libgomp.dylib"], work).strip()).resolve(strict=True)
        note = {
            "baseline_sha256": baseline, "archived_sources_commit": VERSION,
            "compiler": fc, "compiler_version": capture([fc, "--version"], work).splitlines()[0],
            "compile_flags": flags, "openmp_object": "MCGFCF.o",
            "openmp_object_sha256": digest(work / "MCGFCF.o"),
            "source_sha256": sources, "map9_link_inputs_sha256": inputs,
            "openmp_library": str(omp_library), "openmp_library_sha256": digest(omp_library),
            "dynamic_libraries": [line.strip() for line in dependencies],
            "lowered_2d_isotropic_loop": omp_lines[1],
            "runtime_sha256": digest(work / "Dragon"),
        }
        output.mkdir()
        (work / "Dragon").replace(output / "Dragon")
        (output / "build.json").write_text(json.dumps(note, indent=2) + "\n")
    return note


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=CASE / "radial_group_sweep")
    result = build(parser.parse_args().output.resolve())
    print(result["runtime_sha256"])
