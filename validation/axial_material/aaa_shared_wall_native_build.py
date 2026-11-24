"""Relink the qualified AAA Dragon with the reconstructed white-wall operator."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ART = ROOT / "validation/artifacts"
CASE = ART / "aaa-shared-mg-20261119"
DEFAULT = CASE / "wall_native/runtime"
PREVIOUS = ART / "axial-material-rank1-factor-cache-build-20261007"
QUALIFIED = ART / "axial-material-qualified-AB-rank1-factor-cache-build-admission-20261007"
QUALIFIED_RUNTIME = ART / "axial-material-production-qualified-AB-rank1-factor-cache-20261007/runtime"
LINK = PREVIOUS / "build/build_02.watchdog.json"
PATCH = HERE / "aaa_wall_reconstruction.patch"
MODULE = HERE / "aaa_wall_reconstruction.f90"
BASE_WHITE = ART / "axial-material-AAA-white-trace-angular-convergence-20261005/build/axmat_white_trace_model.f90"
OLD_KERNEL = QUALIFIED / "SPOT1P64.f90"
FLIGHT = ART / "axial-material-AAA-compensated-flight-20261004/build"
# Use precisely the eight historical link overrides in their qualified order.
SOURCES = [ROOT / "src/DRAGON.o", FLIGHT / "SPOR64_A8.f90", FLIGHT / "AXMAT_MCGFCF_COMP.f",
           BASE_WHITE, OLD_KERNEL, ART / "axial-material-AAA-white-trace-cold-control-paths-20261004/build/SPOF64.f",
           QUALIFIED / "FLU2DR64.f", ART / "axial-material-qualified-AB-moment-order-build-admission-20261006/FLU.f"]
ARCHIVED_SOURCES = {
    "SPOR64_A8.f90": "5921b7b58fd30d1210c96af9febf5ea395fd8451dbe7276d19fc9f8aec1a5758",
    "AXMAT_MCGFCF_COMP.f": "20659b53a297fda33834dd862af348d61077373ce84c61edbeda7be8c5c08b4f",
    "axmat_white_trace_model.f90": "5ff57deb56ffec2ed74fd7efe023e5245432fbee6c42abc7ddba7dd9b7d01adc",
    "SPOT1P64.f90": "c017167b5c48bc922efb7353db8c11a91758add1c2c5a02c42bd2baaeba210a2",
    "SPOF64.f": "876eed542d97a368dd40e00ff92b1310cd106b03cbf766b618afda74f8566df2",
    "FLU2DR64.f": "bb901bfed9a4199a5b4c98c58c93bf3b3dda597fd2047bfed6d267c8dcadac81",
    "FLU.f": "603534618c5346f837ead4df9d453722671b677dc064694ca02d7e78f87d0ab7",
}
LIBRARIES = [ROOT / p for p in ("lib/Darwin_arm64/libDragon.a", "Trivac/lib/Darwin_arm64/libTrivac.a",
                                 "Utilib/lib/Darwin_arm64/libUtilib.a", "Ganlib/lib/Darwin_arm64/libGanlib.a")]
FLAGS = ["-O2", "-ffp-contract=off", "-fno-fast-math", "-fPIC", "-frecord-marker=4",
         "-ffixed-line-length-none", "-ffree-line-length-none"]
INCLUDES = [ROOT / "lib/Darwin_arm64/modules", ROOT / "Ganlib/lib/Darwin_arm64/modules"]
SCHEMA = "AAA_SHARED_WHITE_WALL_NATIVE_V1"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def relative(path):
    return str(path.relative_to(ROOT))


def inputs():
    old = json.loads((QUALIFIED_RUNTIME / "rank1_factor_cache_admission.json").read_text())["files"]
    files = {relative(path): digest(path) for path in [*SOURCES, *LIBRARIES, LINK, PATCH, MODULE]}
    for path in [SOURCES[0], *LIBRARIES]:
        if files[relative(path)] != old["${SPOT_ROOT}/" + relative(path)]:
            raise ValueError(f"Qualified static link input changed: {path}")
    seal = json.loads((PREVIOUS / "seal.json").read_text())
    if files[relative(LINK)] != seal["files"]["build/build_02.watchdog.json"]:
        raise ValueError("Qualified link recipe changed")
    previous = json.loads(LINK.read_text())["command"]
    order = [Path(arg).name for arg in previous if arg.endswith((".o", ".a"))]
    if order != [path.stem + ".o" for path in SOURCES] + [path.name for path in LIBRARIES]:
        raise ValueError("Candidate does not reproduce the original link order")
    for path in SOURCES[1:]:
        if files[relative(path)] != ARCHIVED_SOURCES[path.name]:
            raise ValueError(f"Historical source override changed: {path}")
    return files


def verify_runtime(output=DEFAULT):
    report = json.loads((output / "build.json").read_text())
    if report["schema"] != SCHEMA or report["inputs"] != inputs():
        raise ValueError("Rebuild the candidate from the current source inputs")
    for name, expected in report["products"].items():
        if digest(output / name) != expected:
            raise ValueError(f"Native product differs from the build record: {name}")
    baseline = json.loads((CASE / "spot/convergence.json").read_text())
    if report["qualified_dragon_sha256"] != baseline["solver"] or digest(QUALIFIED_RUNTIME / "Dragon") != baseline["solver"]:
        raise ValueError("Historical runtime no longer matches the shared-model reference")
    return report


def loader_smoke(binary, directory, mode="original"):
    """Exercise the real Mach-O loader and CLE reader, without a transport module."""
    library_dir = ROOT.parent / "_tools/envs/fortran-build/lib"
    env = {**os.environ, "DYLD_LIBRARY_PATH": str(library_dir), "SPOT_AAA_WALL_TRACE": mode}
    deck = 'MODULE END: ;\nECHO "AAA-LOADER-SMOKE" ;\nEND: ;\nQUIT "LIST" .\n'
    result = subprocess.run([binary], cwd=directory, env=env, input=deck, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
    if result.returncode or "AAA-LOADER-SMOKE" not in result.stdout or "normal end of execution for dragon" not in result.stdout:
        raise RuntimeError(f"Native Dragon load-only deck failed: {result.stdout[-1200:]}")
    return {"deck": deck, "returncode": result.returncode}


def build(output=DEFAULT, rebuild=False):
    output = output.resolve()
    if output.exists() and not rebuild:
        return verify_runtime(output)
    if output.exists():
        previous = json.loads((output / "build.json").read_text())
        if previous.get("schema") != SCHEMA:
            raise ValueError(f"Refusing to replace an unrelated output: {output}")
        owned = {"build.json", *previous["products"]}
        actual = {str(p.relative_to(output)) for p in output.rglob("*") if not p.is_dir()}
        if actual != owned or any(digest(output / p) != h for p,h in previous["products"].items()):
            raise ValueError(f"Previous runtime contains local changes: {output}")
    files = inputs()
    fc = Path(os.environ.get("FC") or ROOT.parent / "_tools/envs/fortran-build/bin/gfortran").resolve(strict=True)
    env = {**os.environ, "PATH": str(fc.parent) + os.pathsep + os.environ["PATH"]}
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="wall-build-", dir=output.parent) as temporary:
        work = Path(temporary)
        result = work / "runtime"
        objects = result / "objects"
        objects.mkdir(parents=True)
        kernel = work / OLD_KERNEL.name
        shutil.copyfile(OLD_KERNEL, kernel)
        subprocess.run(["/usr/bin/patch", "-F", "0", "-p0", "-i", str(PATCH)],
                       cwd=work, check=True, stdin=subprocess.DEVNULL)
        commands = []
        def command(arguments):
            commands.append([str(x).replace(str(work), "{work}") for x in arguments])
            subprocess.run(arguments, cwd=work, env=env, check=True)

        includes = ["-I" + str(path) for path in (objects, *INCLUDES)]
        for path in [MODULE, *SOURCES[1:]]:
            # gfortran embeds source names in I/O and allocation diagnostics;
            # pass stable basenames so separate build directories link identically.
            source = work / path.name
            if path != OLD_KERNEL:
                shutil.copyfile(path, source)
            command([str(fc), *FLAGS, *includes, "-J" + str(objects),
                     "-c", source.name,
                     "-o", str(objects / (path.stem + ".o"))])
        inherited = [SOURCES[0], *(objects / (p.stem + ".o") for p in SOURCES[1:])]
        command([str(fc), "-O2", "-ffp-contract=off", "-Wl,-map," + str(result / "Dragon.linkmap"),
                 *map(str, inherited), str(objects / (MODULE.stem + ".o")), *map(str, LIBRARIES),
                 "-o", str(result / "Dragon")])
        product = [result / "Dragon", result / "Dragon.linkmap", *sorted(objects.iterdir())]
        note = dict(schema=SCHEMA, inputs=files, qualified_dragon_sha256=digest(QUALIFIED_RUNTIME / "Dragon"),
                    patched_kernel_sha256=digest(kernel), compiler=str(fc), compiler_sha256=digest(fc),
                    compiler_version=subprocess.check_output([fc, "--version"], env=env, text=True).splitlines()[0],
                    commands=commands, products={str(p.relative_to(result)):digest(p) for p in product},
                    flags=FLAGS, loader_smoke=loader_smoke(result / "Dragon", work))
        (result / "build.json").write_text(json.dumps(note, indent=2) + "\n")
        verify_runtime(result)
        old = work / "previous"
        if output.exists():
            output.rename(old)
        try:
            result.rename(output)
        except BaseException:
            if old.exists():
                old.rename(output)
            raise
    return verify_runtime(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--verify-only", action="store_true")
    actions.add_argument("--rebuild", action="store_true",
                         help="Rebuild and replace only an intact earlier output from this builder.")
    args = parser.parse_args()
    record = verify_runtime(args.output) if args.verify_only else build(args.output, args.rebuild)
    print(record["products"]["Dragon"])
