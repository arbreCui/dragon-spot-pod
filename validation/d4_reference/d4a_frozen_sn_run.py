"""Reassemble the CLOSED/9 frozen-radial axial problem and run an isolated solve."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

import numpy as np

from d4a_map9_leakage import MAP, ROOT, _open_xsm, list_handles, manifest_hash, read_array


OUT = ROOT / "validation/artifacts/d4a-map9-frozen-sn-20261121"
ARCHIVE = MAP / "result.sha256"
DRAGON = MAP / "runtime/Dragon"
ASSEMBLY = """XSM_FILE SNAP :: FILE './radial.xsm' ;
XSM_FILE BASIS :: FILE './basis.xsm' ;
XSM_FILE MAC :: FILE './macro.xsm' ;
XSM_FILE SYS_OUT :: FILE './system.xsm' ;
XSM_FILE TRK_OUT :: FILE './track.xsm' ;
LINKED_LIST GEOM TRK SYS ;
MODULE GEO: SPOT: ASM: END: ;
GEOM := GEO: :: CAR1D 12
  X- VOID X+ VOID
  MESHX 0.0 12.5 25.0 37.5 50.0 62.5 75.0 87.5 100.0 112.5 125.0 137.5 150.0
  MIX 1 1 1 1 2 2 2 2 3 3 3 3 ;
TRK := SPOT: GEOM SNAP ::
  EDIT 1 MAXR 2500 TITL 'D4-A isolated axial mesh probe'
  ALLG DIAM 0 SN {sn} SCAT 3 ;
SYS := ASM: MAC TRK SNAP BASIS :: EDIT 0 SPOD 2 FIXB ;
SYS_OUT := SYS ;
TRK_OUT := TRK ;
ECHO "D4A-FROZEN-ASSEMBLED" ;
END: ;
QUIT "LIST" .
"""
SOLVE = """XSM_FILE SYS :: FILE './system.xsm' ;
XSM_FILE TRK :: FILE './track.xsm' ;
XSM_FILE MAC :: FILE './macro.xsm' ;
XSM_FILE AX_OUT :: FILE './axial.xsm' ;
{parent}LINKED_LIST AX ;
MODULE FLU: SPOGBAL: SPOSTATE: SPORATE: UTL: END: ;
REAL solver_eps := {epsilon} ;
{initial}AX := FLU: {guess}MAC TRK SYS ::
  EDIT -3 TYPE K EXTE 500 <<solver_eps>> REBA OFF ACCE 3 3
  UNKT <<solver_eps>> THER <<solver_eps>> ;
AX := SPOGBAL: AX TRK SYS MAC :: ;
AX := SPOSTATE: AX TRK SYS MAC :: ;
SPORATE: AX TRK MAC ;
AX_OUT := AX ;
ECHO "D4A-FROZEN-SOLVED" ;
END: ;
QUIT "LIST" .
"""


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def warm_check(path):
    original = MAP / "closed_axial.xsm"
    if sha(original) != manifest_hash(ARCHIVE, original.name):
        raise ValueError("CLOSED/9 identity mismatch")
    with _open_xsm(original) as a, _open_xsm(path) as b:
        k = [read_array(x, x.root, "SPOT-KEFF64", 1, 4).item() for x in (a, b)]
        delta = 0.
        magnitude = 0.
        for (o,n,t), (p,m,s) in zip(list_handles(a, a.root, "FLUX64", 370),
                                    list_handles(b, b.root, "FLUX64", 370), strict=True):
            if (n,t) != (m,s) or t != 4:
                raise ValueError("Replay FLUX64 layout mismatch")
            orig = np.frombuffer(a.read(o,n), "<f8")
            new = np.frombuffer(b.read(p,m), "<f8")
            delta = max(delta, float(np.abs(new-orig).max()))
            magnitude = max(magnitude, float(np.abs(orig).max()))
        pcm = 1e5*(1/k[0]-1/k[1])
        if abs(pcm) > 0.01 or delta/magnitude > 1e-6:
            raise ValueError(f"CLOSED/9 replay differs: {pcm} pcm, field {delta/magnitude}")
        return dict(archive_k=k[0], replay_k=k[1], reactivity_difference_pcm=pcm,
                    max_abs_flux64_difference=delta, flux64_relative_to_peak=delta/magnitude)


def execute(stage, sn, output):
    case = output / f"sn{sn}"
    case.mkdir(parents=True, exist_ok=True)
    if stage == "replay" and sn != 8:
        raise ValueError("The archived warm parent uses SN8")
    if stage == "cold" and not (output/"sn8/replay.json").is_file():
        raise ValueError("Reproduce the archived state first")
    if sn == 16 and not (output/"sn8/cold.json").is_file():
        raise ValueError("Complete the SN8 control first")
    archive = {"macro.xsm": "initial_axial_macrolib.xsm"}
    assembled = {}
    if stage == "assemble":
        archive.update({"radial.xsm":"candidate_radial.xsm", "basis.xsm":"basis_reference.xsm"})
        deck = ASSEMBLY.format(sn=sn)
        outputs = {"track.xsm":"track.xsm", "system.xsm":"system.xsm"}
    else:
        assembled = json.loads((case/"assemble.json").read_text())["outputs"]
        warm = stage == "replay"
        if warm:
            archive["parent.xsm"] = "parent_axial_closed.xsm"
        deck = SOLVE.format(epsilon="2.0E-6" if warm else "2.0E-7",
                            parent="XSM_FILE PREV :: FILE './parent.xsm' ;\n" if warm else "",
                            initial=("AX := PREV ;\nAX := UTL: AX :: EDIT 0 DEL 'SPOT-X-STATE' "
                                     "DEL 'SPOT-X-EPOCH' ;\n") if warm else "",
                            guess="AX " if warm else "")
        outputs = {"axial.xsm": f"{stage}.xsm"}
    receipt = case / f"{stage}.json"
    log = case / f"{stage}.log"
    if receipt.exists() or log.exists() or any((case/v).exists() for v in outputs.values()):
        raise FileExistsError(f"Use a fresh output directory to repeat {case.name}/{stage}")
    inputs = {name:(MAP/old, manifest_hash(ARCHIVE, old)) for name,old in archive.items()}
    inputs.update({name:(case/name, digest) for name,digest in assembled.items()})
    runtime_sha = sha(DRAGON)
    if runtime_sha != manifest_hash(ARCHIVE, "runtime/Dragon"):
        raise ValueError("Unrecognized runtime")
    libs = (Path(os.environ.get("SPOT_TOOLS_ROOT", ROOT.parent/"_tools"))/"envs/fortran-build/lib").resolve()
    env = dict(os.environ, DYLD_LIBRARY_PATH=str(libs))
    for name in ["OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
                 "VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS"]:
        env[name] = "1"
    deck_path = case / f"{stage}.x2m"
    deck_path.write_text(deck)
    with tempfile.TemporaryDirectory(prefix="d4-frozen-") as tmp:
        work = Path(tmp)
        for name,(path, digest) in inputs.items():
            shutil.copyfile(path, work/name)
            if sha(work/name) != digest:
                raise ValueError(f"Input identity mismatch: {path}")
        start = time.monotonic()
        with deck_path.open("rb") as src, log.open("xb") as dest:
            job = subprocess.run([str(DRAGON)], cwd=work, env=env, stdin=src, stdout=dest,
                                 stderr=subprocess.STDOUT, timeout=1200)
        elapsed = time.monotonic()-start
        msg = log.read_text(errors="replace")
        end_marker = "ASSEMBLED" if stage == "assemble" else "SOLVED"
        if job.returncode or "normal end of execution for dragon" not in msg.lower() or not re.search(
                rf"^>\|D4A-FROZEN-{end_marker}\b", msg, re.M):
            raise RuntimeError(f"Native {stage} failed, inspect {log}")
        record = dict(sn=sn, stage=stage, runtime_sha256=runtime_sha, seconds=elapsed,
                      exit_code=job.returncode, threads=1, library_directory=str(libs),
                      inputs={name:value[1] for name,value in inputs.items()})
        if stage != "assemble":
            if "OUTER-GATE=PASS" not in msg or not re.search(r"INNER-TERMINAL[^\n]+STATE=1", msg):
                raise ValueError("Native FLU convergence gate failed")
            record["termination"] = [s.strip() for s in msg.splitlines() if s.startswith(" FLU2DR-TERM")]
        if stage == "replay":
            record["vs_closed9"] = warm_check(work/"axial.xsm")
        for name,dest in outputs.items():
            shutil.move(work/name, case/dest)
        record["outputs"] = {dest:sha(case/dest) for dest in outputs.values()}
    receipt.write_text(json.dumps(record, indent=2)+"\n")
    print(receipt, elapsed, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["assemble","replay","cold"])
    parser.add_argument("sn", type=int, choices=[8,16])
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    execute(args.stage, args.sn, args.output.resolve())
