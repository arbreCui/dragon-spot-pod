"""Converge the archived rank-one AAA 2D/1D Picard map with a shared isotropic MACROLIB.

Use the previous corrected eigenfield solely to initialize the two coupled solvers.
All active radial systems are reassembled before feedback, and the original
fixed basis, geometry, inner and outer convergence rules remain in use.
"""
import argparse
import gzip
import hashlib
import json
import mmap
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
from tempfile import TemporaryDirectory

import numpy as np

from aaa_shared_mg_spot_assembly import verify_assembly
from qualified_snapshot_ingestion import list_handles
from snapshot_control_preflight import _XSM, _open_xsm


ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "validation/artifacts"
SOURCE = ART / "axial-material-production-qualified-AB-rank1-factor-cache-20261007"
SETUP = SOURCE / "AAA/bootstrap"
BASELINE = SOURCE / "AAA/map012"
OUT = ART / "aaa-shared-mg-20261119/spot"
MACRO = "initial_axial_macrolib.xsm"
HOST = ROOT.parent / "_tools/spot/bin"
EXPORT = ART / "axial-material-tools-20261003/export_observables"
MODIFIED = ("TRANC", "SCAT01", "SCAT02", "SIGW01", "SIGW02", "SIGS01", "SIGS02",
            "CHECK01", "CHECK02")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(output, name, data):
    target = output/name
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")
    temp.replace(target)


def shared_library(path, snapshots):
    """Edit owned copies; record the byte spans, then read back the exact live records."""
    with path.open("r+b") as stream, mmap.mmap(stream.fileno(),0) as data:
        x = _XSM(data)
        macros = [x.root]
        if snapshots:
            micros = [x.directory(h[0]) for h in list_handles(x,x.root,"MICROLIB2",3)]
            macros = [x.directory(micro["MACROLIB"][0]) for micro in micros]
        for macro in macros:
            off, size, typ = macro["STATE-VECTOR"]
            state = np.frombuffer(x.read(off,size),"<i4").copy()
            expected = 8 if snapshots else 24
            if tuple(state[:3]) != (370,expected,3) or state[5]!=2 or typ!=1:
                raise ValueError("Unexpected MACROLIB layout or transport correction")
            # The B2J projection contract admits type-2 libraries; zero TRANC gives the identity correction.
            for h in list_handles(x,macro,"GROUP",370):
                row=x.directory(h[0])
                for name in MODIFIED:
                    off, size, typ = row[name]
                    if typ!=2 or size<=0:
                        raise ValueError(f"Unexpected {name} record")
                    data[4*off:4*(off+size)] = bytes(4*size)
        data.flush()


def materials(path, snapshots):
    """Return normalized per-material hashes of transfer, total, fission and spectrum."""
    with _open_xsm(path) as x:
        macros=[x.root]
        if snapshots:
            micros=[x.directory(h[0]) for h in list_handles(x,x.root,"MICROLIB2",3)]
            macros=[x.directory(m["MACROLIB"][0]) for m in micros]
        signatures=[]
        for macro in macros:
            state = x.integers(macro["STATE-VECTOR"][0],6)
            ng,nm=state[:2]
            if state[5]!=2:
                raise ValueError("Unexpected archived transfer-layout flag")
            checks=[hashlib.sha256() for _ in range(nm)]
            for gout,h in enumerate(list_handles(x,macro,"GROUP",ng)):
                row=x.directory(h[0])
                if any(any(x.read(*row[key][:2])) for key in MODIFIED):
                    raise ValueError("Nonzero transport correction or higher-order material")
                n,hi,pos=[np.array(x.integers(row[key][0],nm)) for key in ("NJJS00","IJJS00","IPOS00")]
                s=np.frombuffer(x.read(*row["SCAT00"][:2]),"<f4")
                arrays=[np.frombuffer(x.read(*row[key][:2]),"<f4").reshape(-1,nm)
                        for key in ("NTOT0","SIGS00","SIGW00","NUSIGF","CHI")]
                for m in range(nm):
                    scatter=np.zeros(ng,dtype="<f4")
                    index=np.arange(n[m])
                    scatter[hi[m]-1-index]=s[pos[m]-1+index]
                    if np.any(scatter<0) or scatter[gout]!=arrays[2][0,m]:
                        raise ValueError("Negative P0 transfer or inconsistent self scatter")
                    for arr in arrays:
                        checks[m].update(arr[:,m].tobytes())
                    checks[m].update(scatter.tobytes())
            signatures.extend(h.hexdigest() for h in checks)
        return signatures


def gate(log):
    text=log.read_text()
    residuals={key:float(re.search(r"^SPOT-GATE "+key+r"\s+([\d.Ee+\-]+)",text,re.M)[1])
               for key in ("RRHO","RLEAK","RA","THRESHOLD")}
    ok=all(residuals[k]<=5e-7 for k in ("RRHO","RLEAK","RA"))
    classification = "VALID_MET" if ok else "VALID_NOT_MET"
    if residuals["THRESHOLD"]!=5e-7 or not re.search("^CLASSIFICATION="+classification+"$",text,re.M):
        raise ValueError("Original convergence classification not reproduced")
    return dict(classification=classification,**residuals)


def keep_terminal_operator(output, directory, record):
    """Keep the final radial restart and assembled operator, with a decompression check."""
    system = directory / "candidate_system.xsm"
    radial = directory / "closed_snapshots.xsm"
    stored = output / "closed_snapshots.xsm.gz"
    shutil.copy2(system, output / "candidate_system.xsm")
    with radial.open("rb") as source, stored.open("wb") as target:
        with gzip.GzipFile(fileobj=target, mode="wb", compresslevel=4, mtime=0) as packed:
            shutil.copyfileobj(source, packed)
    with gzip.open(stored, "rb") as decoded:
        restored = hashlib.file_digest(decoded, "sha256").hexdigest()
    if restored != record["terminal_sha256"]["closed_snapshots.xsm"]:
        raise ValueError("Final compressed radial restart does not match the native state")
    record["terminal_operator"] = verify_assembly(output / MACRO, system, radial)
    record["restart_compressed_sha256"] = digest(stored)
    record["assembled_system_sha256"] = digest(output / "candidate_system.xsm")


def select_runtime(wall_trace):
    from aaa_shared_wall_native_build import DEFAULT, verify_runtime
    if wall_trace == "original":
        return dict(mode="original", executable=str(SOURCE/"runtime/Dragon"),
                    solver=digest(SOURCE/"runtime/Dragon"), output=str(OUT), seed_epoch=12)
    if wall_trace not in ("reconstructed", "rollback"):
        raise ValueError(f"Unknown AAA wall reconstruction {wall_trace}")
    built = verify_runtime(DEFAULT)
    reference = json.loads((OUT/"convergence.json").read_text())
    if reference["terminal_epoch"] != 25 or reference["maps"][-1]["classification"] != "VALID_MET":
        raise ValueError("The shared-model native continuation requires converged map025")
    for name, required in ((MACRO, reference["shared_axial_macro"]),
                           ("closed_axial.xsm", reference["terminal_sha256"]["closed_axial.xsm"]),
                           ("closed_snapshots.xsm.gz", reference["restart_compressed_sha256"]),
                           ("candidate_system.xsm", reference["assembled_system_sha256"])):
        if digest(OUT/name) != required:
            raise ValueError(f"Shared-model continuation input changed: {name}")
    with gzip.open(OUT/"closed_snapshots.xsm.gz", "rb") as restored:
        if hashlib.file_digest(restored, "sha256").hexdigest() != reference["terminal_sha256"]["closed_snapshots.xsm"]:
            raise ValueError("Map025 radial snapshot decompression mismatch")
    return dict(mode="original" if wall_trace == "rollback" else "reconstructed",
                executable=str(DEFAULT/"Dragon"), solver=built["products"]["Dragon"],
                build_record_sha256=digest(DEFAULT/"build.json"), seed_epoch=25,
                output=str(DEFAULT.parent/("rollback" if wall_trace == "rollback" else "coupled")),
                seed_sha256=reference["terminal_sha256"], seed_record_sha256=digest(OUT/"convergence.json"))


def run(wall_trace="original"):
    selected = select_runtime(wall_trace)
    output = Path(selected["output"])
    output.mkdir(parents=True, exist_ok=(wall_trace == "original"))
    if (output/"convergence.json").exists():
        raise FileExistsError("A completed SPOT result already exists")
    original_info = json.loads((BASELINE/"result.json").read_text())["sha256"]
    seed_epoch = selected["seed_epoch"]
    dragon = Path(selected["executable"])
    record=dict(model="Raw NTOT0, unchanged SCAT00 transfer, all higher scattering and TRANC zero",
                basis=digest(SETUP/"basis_reference.xsm"), seed_epoch=seed_epoch,
                solver=selected["solver"], converged=False, maps=[],
                host_tools={name:digest(HOST/name) for name in ("prepare_r64_next_projected",
                            "admit_candidate_radial","close_r64_returned","check_one_map_xsm","check_convergence_gate")})
    if seed_epoch == 25:
        record["native_restart"] = selected
    macro = output/MACRO
    with TemporaryDirectory(dir=output,prefix="work-") as tmp:
        work=Path(tmp)
        parent=work/"start"
        parent.mkdir()
        parent_snap=parent/"closed_snapshots.xsm"
        if seed_epoch == 25:
            parent_flux=OUT/"closed_axial.xsm"
            with gzip.open(OUT/"closed_snapshots.xsm.gz","rb") as packed, parent_snap.open("wb") as radial:
                shutil.copyfileobj(packed,radial)
            if digest(parent_snap) != selected["seed_sha256"]["closed_snapshots.xsm"]:
                raise ValueError("Staged map025 restart differs from the selected state")
            shutil.copyfile(OUT/MACRO,macro)
        else:
            parent_flux=BASELINE/"closed_axial.xsm"
            for p,k in ((BASELINE/"closed_snapshots.xsm","closed_snapshots.xsm"),(parent_flux,"closed_axial.xsm"),(SETUP/MACRO,MACRO)):
                if digest(p)!=original_info[k]:
                    raise ValueError("Archive checksum mismatch for "+k)
            shutil.copyfile(SETUP/MACRO,macro)
            shutil.copyfile(BASELINE/"closed_snapshots.xsm",parent_snap)
            for p,is_snap in ((macro,False),(parent_snap,True)):
                shared_library(p,is_snap)
        sig=materials(macro,False)
        if sig!=materials(parent_snap,True):
            raise ValueError("Radial and axial material transfer, totals or fission differ")
        env=dict(os.environ,SPOT_AAA_WALL_TRACE=selected["mode"],OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",VECLIB_MAXIMUM_THREADS="1",
                 MKL_NUM_THREADS="1",DYLD_LIBRARY_PATH=str(ROOT.parent/"_tools/envs/fortran-build/lib"))
        record.update(original_axial_macro=original_info[MACRO],shared_axial_macro=digest(macro),
                      shared_material_sha256=sig,common_input_readback=True)
        save(output,"progress.json",record)
        for epoch in range(seed_epoch+1,seed_epoch+49):
            current=work/f"map{epoch:03}"
            current.mkdir()
            logs=output/f"map{epoch:03}"
            logs.mkdir(exist_ok=True)
            links={MACRO:macro,"parent_axial_closed.xsm":parent_flux,"parent_snapshots_closed.xsm":parent_snap}
            for name in ("initial_axial_track.xsm","basis_reference.xsm","route_contract.xsm","initial_radial_track.bin"):
                links[name]=SETUP/name
            for name,path in links.items():
                (current/name).symlink_to(path.resolve())
            shutil.copy2(SOURCE/"runtime/SpotStepR64.c2m",current)
            def stage(exe,args,marker,deck=None):
                text=SOURCE/"decks"/deck if deck else None
                stream=text.open("rb") if text else open(os.devnull,"rb")
                log=logs/((Path(deck).stem if deck else Path(exe).name)+".log")
                with stream, log.open("wb") as out:
                    result=subprocess.run([exe,*args],cwd=current,stdin=stream,stdout=out,stderr=subprocess.STDOUT,env=env,check=False)
                contents=log.read_text(errors="replace")
                if result.returncode or not marker in contents or (deck and "normal end of execution for dragon" not in contents):
                    raise RuntimeError(f"Failed stage {log}, exit {result.returncode}: {contents[-1100:]}")
                return log
            start=time.monotonic()
            stage(HOST/"prepare_r64_next_projected",["parent_axial_closed.xsm","parent_snapshots_closed.xsm","initial_axial_track.xsm","route_contract.xsm","projected_proposal.xsm"],"PROJECT PREPARATION COMPLETE")
            stage(dragon,[],"AXMAT-PICARD-RADIAL-COMPLETE","picard_radial.x2m")
            stage(HOST/"admit_candidate_radial",["candidate_radial.xsm","route_contract.xsm"],"RETURNED PRODUCTION-ADMISSION PASS")
            if epoch == seed_epoch+1:
                assembled = verify_assembly(macro, current/"candidate_system.xsm", current/"candidate_radial.xsm")
                save(output,"assembled_operators.json", assembled)
            axial_log = stage(dragon,[],"AXMAT-PICARD-AXIAL-COMPLETE","picard_axial.x2m")
            axial_output = axial_log.read_text()
            if "FLU2DR-TERM OUTER-GATE=PASS" not in axial_output:
                raise RuntimeError(f"Missing native eigenstate convergence in {axial_log}")
            marker_count = sum(line.strip() == "AAA-WALL-RECONSTRUCTED ACTIVE"
                               for line in axial_output.splitlines())
            if marker_count != int(selected["mode"] == "reconstructed"):
                raise RuntimeError(f"Axial solver wall selection mismatch in {axial_log}")
            stage(HOST/"close_r64_returned",["candidate_axial.xsm","candidate_snapshots.xsm","route_contract.xsm","closed_axial.xsm","closed_snapshots.xsm"],f"CLOSED/{epoch} COMPLETE")
            stage(dragon,[],"","checker_parent.x2m")
            stage(HOST/"check_one_map_xsm",["--continued","basis_reference.xsm","candidate_system.xsm","parent_for_checker.xsm","candidate_axial.xsm","candidate_snapshots.xsm"],"ONE-MAP-XSM COMPLETE")
            status=gate(stage(HOST/"check_convergence_gate",["closed_axial.xsm"],"SPOT-GATE COMPLETE"))
            record["maps"].append(dict(epoch=epoch,seconds=time.monotonic()-start,**status))
            save(output,"progress.json",record)
            print(json.dumps(record["maps"][-1]),flush=True)
            parent_flux=current/"closed_axial.xsm"
            parent_snap=current/"closed_snapshots.xsm"
            shutil.rmtree(parent)
            if status["classification"]=="VALID_MET":
                if materials(parent_snap,True)!=sig:
                    raise ValueError("Final radial material changed during the coupled solve")
                stage(EXPORT,["initial_axial_track.xsm","closed_axial.xsm",MACRO,"observables"],"AXMAT-OBSERVABLES-COMPLETE")
                for suffix in ("regions.csv","faces.csv","summary.txt"):
                    shutil.copy2(current/("observables."+suffix),output/("observables."+suffix))
                    if not (output/("observables."+suffix)).is_file():
                        raise ValueError("Native observable export incomplete")
                record.update(converged=True,terminal_epoch=epoch,terminal_sha256={p.name:digest(p) for p in (parent_flux,parent_snap)},
                              output_sha256={p.name:digest(p) for p in sorted(output.glob("observables.*"))})
                shutil.copy2(parent_flux,output/"closed_axial.xsm")
                keep_terminal_operator(output,current,record)
                save(output,"convergence.json",record)
                save(output,"progress.json",record)
                return
            for file in current.glob("*.xsm"):
                if file.name not in ("closed_axial.xsm","closed_snapshots.xsm"):
                    file.unlink()
            parent=current
        raise RuntimeError("Coupling failed to reach the original convergence threshold within 48 maps")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wall-trace", choices=("original","reconstructed","rollback"), default="original",
                        help="Original qualified run, or one of two native candidate continuations from map025.")
    parser.add_argument("--check-only", action="store_true",
                        help="Verify runtime and restart identities and print the selection without launching a deck.")
    options = parser.parse_args()
    if options.check_only:
        print(json.dumps(select_runtime(options.wall_trace),indent=2))
    else:
        run(options.wall_trace)
