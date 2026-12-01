"""Relink the D4-A map-9 runtime with the optional P1 white-wall feedback."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "validation/artifacts"
CASE = ART / "d4a-wall-p1-20261121"
VERSION = "cf469c8563494ce929ebae1f9f2459e66fce298f"
PROBE = ART / "d4a-scattering-fix-probe-20260923"
BASE = ART / "d4a-scattering-mesh12-picard-map9-20260928/runtime/Dragon"
OVERRIDES = ("SPOASM.f", "FLU.f", "FLU2DR.f", "FLU2DR64.f")
LIBS = [ROOT / name for name in (
    "lib/Darwin_arm64/libDragon.a", "Trivac/lib/Darwin_arm64/libTrivac.a",
    "Utilib/lib/Darwin_arm64/libUtilib.a", "Ganlib/lib/Darwin_arm64/libGanlib.a")]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(output, kernel=None, spoasm=None):
    expected = json.loads((PROBE / "input_identity.json").read_text())
    base_sha = digest(BASE)
    if base_sha != json.loads((PROBE / "experiment_status.json").read_text())["candidate_sha256"]:
        raise ValueError("The scattering-repair build is not the map-9 binary")
    main = ROOT / "src/DRAGON.o"
    kernel = Path(kernel) if kernel else ROOT / "src/SPOT1P64.f90"
    for path in [main, *LIBS]:
        if digest(path) != expected["protected"][f"${SPOT_ROOT}/{path.relative_to(ROOT)}"]:
            raise ValueError(f"Map-9 link input changed: {path}")
    fc = os.environ.get("FC", str(ROOT.parent / "_tools/envs/fortran-build/bin/gfortran"))
    flags = ["-O2", "-march=native", "-ffp-contract=off", "-g", "-fPIC", "-frecord-marker=4"]
    inc = ["-I" + str(p.parent / "modules") for p in [LIBS[3], LIBS[0]]]
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="d4a-wall-build-", dir=output.parent) as tmp:
        tmp = Path(tmp)
        obj = []
        source_hashes = {}
        for name in (*OVERRIDES, kernel.name):
            local = tmp / name
            if name == "SPOASM.f" and spoasm:          # 2026-12-01: alternative SPOASM.f (opt-in basis override)
                local.write_bytes(Path(spoasm).read_bytes())
            elif name in OVERRIDES:
                local.write_bytes(subprocess.check_output(
                    ["git", "show", f"{VERSION}:src/{name}"], cwd=ROOT))
                if digest(local) != expected["sources_inputs"][f"${SPOT_ROOT}/src/{name}"]:
                    raise ValueError(f"Map-9 source changed: {name}")
            else:
                local.write_bytes(kernel.read_bytes())
            source_hashes[name] = digest(local)
            obj.append(local.with_suffix(".o").name)
            subprocess.run([fc, *flags, *inc, "-c", name, "-o", obj[-1]], cwd=tmp, check=True)
        subprocess.run([fc, "-O2", "-ffp-contract=off", str(main), *obj, *LIBS,
                        "-o", "Dragon"], cwd=tmp, check=True)
        binary = tmp / "Dragon"
        note = {"baseline_sha256": base_sha, "map9_sources_commit": VERSION,
                "source_sha256": source_hashes, "compiler": fc,
                "compiler_version": subprocess.check_output([fc, "--version"], text=True).splitlines()[0],
                "compile_flags": flags, "links": {str(p.relative_to(ROOT)): digest(p) for p in [main,*LIBS]},
                "runtime_sha256": digest(binary), "enable": "SPOT_D4A_WALL_P1",
                "spoasm": str(spoasm) if spoasm else "map-9 commit"}
        output.mkdir(exist_ok=False)
        binary.replace(output / "Dragon")
        (output / "build.json").write_text(json.dumps(note, indent=2) + "\n")
    return note


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=CASE / "runtime")
    parser.add_argument("--kernel", type=Path, default=None, help="alternative SPOT1P64.f90 (default src/)")
    parser.add_argument("--spoasm", type=Path, default=None, help="alternative SPOASM.f (default: the map-9 commit's)")
    a = parser.parse_args()
    print(json.dumps(build(a.output, a.kernel, a.spoasm), indent=2))
