"""Build D4-A's fixed, raw SAL action from the original single-thread native sweep."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import time

import numpy as np

from d4a_3d_reference_xs import directories, vector
from d4a_map9_leakage import ART, ROOT, MAP, _open_xsm, digest, manifest_hash


SERIES = ART / "d4a-wall-p1-20261121"
DRIVER = Path(__file__).with_suffix(".f90")
NG, NR, NM, N = 370, 132, 6, 144
HOLDOUT_LIMIT = 5e-13


def record(stream):
    header = stream.read(4)
    size, = struct.unpack("<i", header)
    if size <= 0:
        raise ValueError("Invalid ray-record length")
    payload = stream.read(size)
    if len(payload) != size or stream.read(4) != header:
        raise ValueError("Incomplete ray record")
    return payload


def rays(source, out, pilot):
    with source.open("rb") as stream:
        marker, comments, count, kind = struct.unpack("<4s3i", record(stream))
        if (marker, count, kind) != (b"$TRK", 91656, 1):
            raise ValueError("Unexpected D4-A SAL track")
        for _ in range(comments):
            record(stream)
        dim, _, nr, nb, _, ncor, nang, _, nmax = struct.unpack("<9i", record(stream))
        if (dim, nr, nb, ncor, nang, nmax) != (2, NR, 12, 1, 48, 144):
            raise ValueError("Unexpected D4-A ray geometry")
        for _ in range(4):
            record(stream)
        cosines = np.frombuffer(record(stream), "<f8").reshape(nang, 2)
        record(stream)
        if not pilot:
            return source, comments + 8, count, cosines
        # Two complete native batches sampling the entire angular/impact sequence.
        select = set(np.linspace(0, count-1, 200, dtype=int))
        subset = out / "sampled_rays.bin"
        with subset.open("wb") as sample:
            for idx in range(count):
                data = record(stream)
                if idx in select:
                    size = struct.pack("<i", len(data))
                    sample.write(size + data + size)
        return subset, 0, len(select), cosines


def inputs(file, archive, plane, count, cosines, skip):
    with _open_xsm(archive) as x:
        tr = directories(x, x.root, "TRACK", 3)[plane-1]
        sy = directories(x, x.root, "SYSTEM", 3)[plane-1]
        state = vector(x, tr, "STATE-VECTOR", 1)
        mc = vector(x, tr, "MCCG-STATE", 1)
        np.testing.assert_array_equal(state[[0,1,3,4,5,8,18,19,26]],[132,144,6,12,1,0,91656,48,100])
        np.testing.assert_array_equal(mc[[1,4,14,15,19]], [4,144,1,1,1])
        np.testing.assert_array_equal(vector(x, tr, "ICODE", 1), -np.arange(1,7))
        albedo = vector(x, tr, "ALBEDO")
        np.testing.assert_array_equal(albedo, np.ones(6))
        array = {name:vector(x, tr, name, typ) for name, typ in [
            ("KEYFLX$ANIS", 1), ("KEYCUR$MCCG", 1), ("NZON$MCCG", 1),
            ("XMU$MCCG", 2), ("ZMU$MCCG", 2), ("WZMU$MCCG", 2)]}
        array.update(CAZ1=cosines[:,0], CAZ2=cosines[:,1])
        totals = np.stack([vector(x,g,"DRAGON-TXSC") for g in directories(x,sy,"GROUP",NG)])
        if totals.shape != (NG, NM+1):
            raise ValueError("Invalid transport cross sections")
        array["SIGAL"] = np.column_stack((np.tile(albedo[::-1],(NG,1)), totals))
    with file.open("wb") as stream:
        stream.write(struct.pack("<11i",plane,NG,N,NR,NM,int(mc[1]),count,int(mc[4]),int(state[26]),48,skip))
        for a in array.values():
            stream.write(a.tobytes(order="C"))
    return {name:hashlib.sha256(a.tobytes()).hexdigest() for name,a in array.items()}


def verify(table, proof, plane, tracks):
    with table.open("rb") as stream:
        if stream.read(8) != b"D4TRAW01":
            raise ValueError("Invalid table header")
        if struct.unpack("<9i", stream.read(36)) != (plane,NG,N,NR,NM,4,tracks,144,100):
            raise ValueError("Inconsistent table dimensions")
        stream.read((NM+7)*NG*4)
        matrix = np.fromfile(stream, "<f8").reshape(NG,N,N).transpose(0,2,1)
    source, direct = np.fromfile(proof, "<f8").reshape(2,NG,N)
    predicted = (matrix @ source[:,:,None])[:,:,0]
    delta = abs(predicted-direct)
    norms = abs(direct).max(axis=1)
    if not np.all(np.isfinite(delta)) or not np.all(norms>0):
        raise ValueError("Invalid held-out response")
    relative = float((delta.max(axis=1)/norms).max())
    if relative > HOLDOUT_LIMIT:
        raise ValueError(f"Raw table disagrees with independent native sweep: {relative}")
    return {"sha256":digest(table), "proof_sha256":digest(proof),
            "heldout_max_absolute":float(delta.max()), "heldout_max_per_group_relative_inf":relative}


def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--pilot", action="store_true", help="200 original tracks, first plane, all sources/groups")
    arg.add_argument("--output", type=Path)
    arg.add_argument("--threads", type=int, choices=range(1,9), default=1)
    arg.add_argument("--planes", type=int, choices=(1,2,3), nargs="+")
    arg.add_argument("--combine-plane-dirs", type=Path, nargs=3, metavar=("FIRST","SECOND","THIRD"),
                     help="Assemble full tables in a fresh output, rechecking native holdouts and input bytes.")
    args=arg.parse_args()
    out=(args.output or SERIES/("radial_response_pilot" if args.pilot else "radial_response")).resolve()
    out.mkdir(parents=True, exist_ok=True)
    original=SERIES/"map10/candidate_radial.xsm"
    binding=json.loads((SERIES/"map10/axial_bindings.json").read_text())
    raysfile=MAP/"initial_radial_track.bin"
    archive_hash=digest(original)
    ray_hash=digest(raysfile)
    if archive_hash!=binding["current_radial"] or ray_hash!=manifest_hash(MAP/"result.sha256","initial_radial_track.bin"):
        raise ValueError("Radial system or trajectory changed")
    libraries=json.loads((SERIES/"runtime/build.json").read_text())["links"]
    libs=[ROOT/p for p in libraries if p.endswith(".a")]
    if any(digest(p)!=libraries[str(p.relative_to(ROOT))] for p in libs):
        raise ValueError("Local archive libraries differ from map10")
    planes=args.planes or ([1] if args.pilot else [1,2,3])
    if (len(set(planes))!=len(planes) or (args.pilot and planes!=[1]) or
            (args.combine_plane_dirs and (args.pilot or args.planes))):
        arg.error("Use distinct production planes, a one-plane pilot, or combine three source directories")
    env={**os.environ,"OMP_NUM_THREADS":str(args.threads),"OMP_THREAD_LIMIT":str(args.threads),
         "OPENBLAS_NUM_THREADS":"1","VECLIB_MAXIMUM_THREADS":"1",
         "MKL_NUM_THREADS":"1","OMP_DYNAMIC":"FALSE","BLIS_NUM_THREADS":"1"}
    binary=out/"generator"
    if not args.combine_plane_dirs:
        cmd=[os.environ["FC"],"-O2","-fopenmp","-ffp-contract=off","-frecord-marker=4",DRIVER,*libs,"-lc++","-o",binary]
        subprocess.run(cmd,check=True,env=env)
    track,skip,count,cos=rays(raysfile,out,args.pilot)
    provenance={"format":"D4TRAW01","complete_native_tracks":not args.pilot,"tracks":count,
                "radial_input_sha256":archive_hash,"track_sha256":ray_hash,
                "sources":{f.name:digest(f) for f in (DRIVER,Path(__file__))},"libraries":libraries,
                "threads":args.threads,"signed_native_holdout_threads":1,"planes":{}}
    if not args.combine_plane_dirs:
        provenance["generator_sha256"]=digest(binary)
    for plane in planes:
        file=out/f"plane{plane}.input"
        arrays=inputs(file,original,plane,count,cos,skip)
        table=out/f"plane{plane}.bin"
        proof=out/f"plane{plane}.check"
        temp=out/f"plane{plane}.partial"
        if table.exists() or temp.exists():
            raise FileExistsError(table if table.exists() else temp)
        if args.combine_plane_dirs:
            origin=args.combine_plane_dirs[plane-1].resolve()
            if origin==out or digest(origin/file.name)!=digest(file):
                raise ValueError(f"Wrong input or non-fresh destination for plane {plane}")
            original_table=origin/table.name
            original_proof=origin/proof.name
            stats=verify(original_table,original_proof,plane,count)
            receipt=origin/f"plane{plane}.json"
            if receipt.exists():
                old=json.loads(receipt.read_text())
                if (old["sha256"]!=stats["sha256"] or old["proof_sha256"]!=stats["proof_sha256"]
                        or old["input_sha256"]!=digest(file) or old["generator_sha256"]!=digest(origin/"generator")):
                    raise ValueError(f"Invalid prior plane receipt: {origin}")
                stats.update(threads=old["threads"],generator_sha256=old["generator_sha256"],
                             seconds=old["seconds"])
            elif plane==1 and origin==(SERIES/"radial_response").resolve():
                # The first (single-thread) generator predates per-plane JSON receipts.
                stats.update(threads=1,generator_sha256=digest(origin/"generator"))
            else:
                raise ValueError(f"No source receipt for plane {plane}")
            for before,after in ((original_table,table),(original_proof,proof)):
                try:
                    os.link(before,after)
                except OSError:
                    shutil.copyfile(before,after)
            stats["source_directory"]=str(origin)
        else:
            start=time.monotonic()
            subprocess.run([binary,file,track,temp,proof],check=True,env=env)
            stats=verify(temp,proof,plane,count)
            temp.replace(table)
            stats.update(seconds=time.monotonic()-start,threads=args.threads,generator_sha256=digest(binary))
        provenance["planes"][str(plane)]={**stats,"input_arrays":arrays,"input_sha256":digest(file)}
        (out/f"plane{plane}.json").write_text(json.dumps(provenance["planes"][str(plane)],indent=2)+"\n")
        print(json.dumps(provenance["planes"][str(plane)]),flush=True)
    provenance["threads"]=max(p["threads"] for p in provenance["planes"].values())
    provenance.update(heldout_relative_limit=HOLDOUT_LIMIT, native_signed_holdout_pass=True)
    ready=out/("ready.json" if args.pilot or set(planes)=={1,2,3} else "partial.json")
    staged=out/"ready.partial"
    staged.write_text(json.dumps(provenance,indent=2)+"\n")
    staged.replace(ready)


if __name__=="__main__":
    main()
