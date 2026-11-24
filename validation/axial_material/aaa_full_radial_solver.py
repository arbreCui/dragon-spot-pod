"""Compare rank-one and eight independent radial coordinates at frozen AAA group sources.

Run with sh script/spot-env.sh python3 validation/axial_material/aaa_full_radial_solver.py.
The standalone ABI links the within-group kernel and its original white-wall operator.
"""
import csv
import ctypes
import json
import os
import subprocess
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from aaa_live_white_native import BASE, LEGACY_WALL, PROJECT, pointers
from aaa_white_return_binding import ARCHIVE, capture, read_group
from aaa_white_spectrum import legacy_arrays, same_words


OUTPUT = ARCHIVE.parents[1] / "aaa-original-wall-full-radial-20261118"
FIXED = ("mat1d", "vol1d", "mat", "total", "sgas", "vol2d", "radial2d", "ncode",
         "zcode", "qext", "mu", "w", "pl", "white_row", "white_perimeter")
TYPES = ["i4", "f4", "i4", "f4", "f4", "f4", "f4", "f8", "i4", "f4", "f8", "f4", "f4", "f4"]
CAPTURE = """
module aaa_radial_faces
  use iso_c_binding
  implicit none
  real(c_double), save :: captured_face(32,8,49)
end module
"""
CALLER = """
subroutine aaa_radial_solve(group,rank,perimeter,mat1d,h,mat,total,sgas,basis,areas,radial, &
                          ncode,zcode,qext,mu,w,pl,flux,current,xnei,face) bind(c)
  use iso_c_binding
  use aaa_radial_faces
  use axmat_white_trace_mod
  use spot1p64_cache_mod
  implicit none
  integer(c_int), value :: group,rank
  real(c_double), value :: perimeter
  integer(c_int), intent(in) :: mat1d(48),mat(48,8),ncode(2)
  real(c_float), intent(in) :: h(48),total(0:24),sgas(0:24,3),basis(8,rank),areas(8),zcode(2),mu(32),w(32),pl(3,32)
  real(c_double), intent(in) :: radial(8,3),qext(1,3,48,8)
  real(c_double), intent(out) :: flux(1,3,48,8),current(49,8),xnei(32,8),face(32,rank,49)
  integer :: info
  call axmat_white_configure(.true.,[1,1,8,3],perimeter,8,48,3,32,3,1,info)
  if (info /= 0) error stop 'Invalid original AAA white wall'
  call spot1p64_cache_begin(370,.false.,rank==1)
  call spot1p64(group,8,48,1,24,3,rank,1,32,3,.false.,mat1d,h,mat,total,sgas,basis,areas, &
                radial,ncode,zcode,qext,mu,w,pl,flux,current,xnei)
  face=captured_face(:,1:rank,:)
  call spot1p64_cache_clear()
end subroutine
"""


def generated_kernel():
    original = BASE.read_bytes()
    if sha256(original).hexdigest() != capture.DEDUP_KERNEL_SHA:
        raise ValueError("Archived corrected native kernel identity mismatch")
    text = original.decode()
    # The separable block solver needs a diagonal white-mode matrix. Enforce B=I
    # for the full-space branch before widening the legacy rank-one admission.
    edits = (
        ("  use AXMAT_WHITE_TRACE_MOD, only: AXMAT_WHITE_ON,",
         "  use aaa_radial_faces, only: captured_face\n  use AXMAT_WHITE_TRACE_MOD, only: AXMAT_WHITE_ON,"),
        ("    if (nreg2d /= 8 .or. all(nfloor /= [12,24,48]) .or. nsnap /= 3 .or. &",
         """    if (nmode == 8) then
      if (nreg2d /= 8 .or. nfloor /= 48 .or. npq /= 32 .or. AXMAT_WHITE_ROW /= 1) &
        call XABORT('AAA FULL RADIAL: GRID OR WALL TRACE MISMATCH.')
      do a=1,nmode
        do i=1,nreg2d
          if (basis(i,a) /= merge(1.0,0.0,i==a)) call XABORT('AAA FULL RADIAL: EXPECTED IDENTITY BASIS.')
        enddo
      enddo
    endif
    if (nreg2d /= 8 .or. all(nfloor /= [12,24,48]) .or. nsnap /= 3 .or. &"""),
        ("        nmode /= 1 .or. all(npq /= [8,16,32])", "        all(nmode /= [1,8]) .or. all(npq /= [8,16,32])"),
        ("  modal_flux=0.0d0", "  captured_face(:,1:nmode,:)=face\n  modal_flux=0.0d0"),
    )
    for old, new in edits:
        if text.count(old) != 1:
            raise ValueError("Unexpected native source at radial diagnostic integration point")
        text = text.replace(old, new)
    return CAPTURE + text + CALLER


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


@contextmanager
def native_entry():
    with TemporaryDirectory(prefix="aaa-radial-native-") as tmp:
        folder = Path(tmp)
        src = folder / "SPOT1P64.f90"
        src.write_text(generated_kernel())
        output = folder / "libaaa_radial.dylib"
        other = [LEGACY_WALL, PROJECT/"Utilib/src/ALSBD.f", PROJECT/"Ganlib/lib/Darwin_arm64/libGanlib.a"]
        fc = os.environ.get("FC", "gfortran")
        flags = ["-O2", "-march=native", "-ffp-contract=off", "-fPIC", "-ffree-line-length-none", "-shared"]
        subprocess.run([fc, *flags, str(other[0]), str(src), str(other[1]), str(other[2]),
                        "-framework", "Accelerate", "-o", str(output)], cwd=folder, check=True)
        lib = ctypes.CDLL(str(output))
        solve = lib.aaa_radial_solve
        solve.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_double] + [ctypes.c_void_p]*18
        solve.restype = None
        inputs = [BASE, *other, Path(__file__).resolve()]
        identity = dict(sources={str(p.relative_to(PROJECT)): digest(p) for p in inputs},
                        generated_kernel_sha256=digest(src), compiler=fc,
                        compiler_version=subprocess.check_output([fc, "--version"], text=True).splitlines()[0],
                        compiler_flags=flags, link_framework="Accelerate")
        yield solve, identity


def solve_basis(native, n, f, basis):
    rank = basis.shape[1]
    keys = (*FIXED[:5], "basis", *FIXED[5:13])
    args = [np.asfortranarray(basis if k == "basis" else f[k]) for k in keys]
    if [a.dtype for a in args] != [np.dtype(t) for t in TYPES] or basis.shape not in ((8,1), (8,8)):
        raise ValueError("Captured inputs differ from the native group ABI")
    flux, current, xnei, face = [np.empty(s, order="F") for s in
                                 ((1,3,48,8), (49,8), (32,8), (32,rank,49))]
    native(n, rank, f["white_perimeter"].item(), *pointers(args + [flux, current, xnei, face]))
    if rank == 1:
        modal = face[:, 0, :]
        return dict(flux=flux, current=current, xnei=xnei, face=modal, cell=(modal[:,1:]+modal[:,:-1])/2)
    return dict(flux=flux, current=current, xnei=xnei, face=face.transpose(0,2,1))


def check_full_publication(full, f):
    face = full["face"]
    cell = (face[:,1:,:]+face[:,:-1,:])/2
    moments = np.zeros((3,48,8))
    current = np.zeros((49,8))
    for n in range(32):
        moments += f["dn"][:,n,None,None]*cell[n]
        current += float(f["w"][n])*float(f["mu"][n])*face[n]
    if not np.isfinite(face).all():
        raise ValueError("Nonfinite regional angular face")
    return (same_words(full["flux"][0], 0.+moments) + same_words(full["current"], 0.+current)
            + same_words(full["xnei"], 0.+face[:,0,:]))


def measure(output):
    faces = np.empty((370,32,49,8))
    scalar = np.empty((370,48,8))
    identity_basis = np.eye(8, dtype=np.float32, order="F")
    rows = []
    with native_entry() as (native, identity):
        for n in range(1,371):
            group = read_group(n)
            f = group.field
            reference = legacy_arrays(f)
            def baseline_words():
                actual = solve_basis(native,n,f,f["basis"])
                return sum(same_words(actual[k], v) for k,v in reference.items())
            old_words = baseline_words()
            full = solve_basis(native,n,f,identity_basis)
            reconstruction = check_full_publication(full,f)
            rollback_words = baseline_words()
            faces[n-1], scalar[n-1] = full["face"], full["flux"][0,0]
            fixed_digest = sha256()
            for key in FIXED:
                fixed_digest.update(f[key].tobytes())
            rows.append(dict(group=n, field_sha256=group.field_sha256, qext_sha256=sha256(f["qext"].tobytes()).hexdigest(),
                             fixed_input_sha256=fixed_digest.hexdigest(), rank1_identical_words=old_words,
                             rollback_identical_words=rollback_words, full_reconstruction_words=reconstruction))
            if n%50 == 0:
                print(f"Original wall, fixed source, rank one/eight/one through {n}/370", flush=True)
    with (output/"group_inputs.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    np.savez_compressed(output/"fields.npz", group=np.arange(1,371), full_face=faces, full_scalar=scalar)
    identity.update(group_count=370, fixed_digest_fields=FIXED,
                    rank_one_words_per_pass=sum(r["rank1_identical_words"] for r in rows),
                    rollback_words=sum(r["rollback_identical_words"] for r in rows),
                    full_reconstruction_words=sum(r["full_reconstruction_words"] for r in rows),
                    archive_index=str((ARCHIVE/"angular_capture.bin").relative_to(PROJECT)),
                    archive_index_sha256=digest(ARCHIVE/"angular_capture.bin"),
                    full_basis="8x8 float32 identity, original physical regional coordinates",
                    white_operator="original trace on region 1, same angular kernel and area/perimeter",
                    radial_coefficients="archived regional radial2d, no transverse field recalculation",
                    native_group_entry="SPOT1P64 only; independent frozen qext per group",
                    full_block_factorizations=370*8*49, shape_face=list(faces.shape), shape_scalar=list(scalar.shape),
                    negative_cell_scalars=int((scalar<0).sum()), negative_scalar_groups=(np.nonzero(np.any(scalar<0,axis=(1,2)))[0]+1).tolist(),
                    min_scalar=float(scalar.min()), max_scalar=float(scalar.max()),
                    outputs={k:digest(output/k) for k in ("group_inputs.csv","fields.npz")})
    (output/"native.json").write_text(json.dumps(identity, indent=2, allow_nan=False)+"\n")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    names = ("fields.npz", "group_inputs.csv", "native.json")
    if any((OUTPUT/name).exists() for name in names):
        raise FileExistsError(f"Existing radial comparison at {OUTPUT}")
    with TemporaryDirectory(prefix=".native-",dir=OUTPUT) as tmp:
        stage = Path(tmp)
        measure(stage)
        for name in names:
            (stage/name).replace(OUTPUT/name)


if __name__ == "__main__":
    main()
