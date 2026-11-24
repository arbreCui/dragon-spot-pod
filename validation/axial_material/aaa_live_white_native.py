"""Load qualified AAA responses and call the corrected native SPOT1P64 one group at a time."""
from contextlib import contextmanager
import csv
import ctypes
from hashlib import sha256
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from aaa_white_return_batch import ROOT
from aaa_white_return_binding import capture, read_group
from aaa_white_return_replay import measured_group_grid, target_grid
from aaa_live_white_solver import qualified_kernel

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BASE = capture.DEDUP_SOURCE / "SPOT1P64.f90"
LEGACY_WALL = ROOT.parent / "axial-material-AAA-white-trace-angular-convergence-20261005/build/axmat_white_trace_model.f90"


def verify_catalog():
    """Match every response to the physical grid, its group and its measured-file checksum."""
    grid = target_grid()
    catalog = ROOT / "group_checks.csv"
    with catalog.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    if [int(row["group"]) for row in rows] != list(range(1, 371)):
        raise ValueError("Expected all 370 distinct groups in energy order")
    for number, (row, signature) in enumerate(zip(rows, grid.group_signatures, strict=True), 1):
        path = ROOT / row["response_path"]
        if (sha256(path.read_bytes()).hexdigest() != row["response_sha256"] or
                row["group_signature"] != signature):
            raise ValueError(f"Unqualified response for group {number}")
        with np.load(path, allow_pickle=False) as data:
            if (data["group"].item() != number or data["group_signature"].item() != signature or
                    data["schema"].item() != "AAA-first-layer-directed-v1"):
                raise ValueError(f"Unexpected port convention or grid on group {number}")
    return dict(count=len(rows), grid_sha256=grid.signature, catalog_sha256=sha256(catalog.read_bytes()).hexdigest())


# A stable C ABI surrounds the original group routine. Its native fission/outer
# drivers are not linked by this local single-group entry.
CALLER = """
subroutine aaa_start(perimeter) bind(c)
  use iso_c_binding
  use axmat_white_trace_mod
  use spot1p64_cache_mod
  implicit none
  real(c_double), value :: perimeter
  integer :: info
  call axmat_white_configure(.true.,[1,1,8,3],perimeter,8,48,3,32,3,1,info)
  if (info/=0) error stop 'AAA white trace configuration failed'
  call spot1p64_cache_begin(370,.false.,.true.)
end subroutine

subroutine aaa_run_group(group,mat1d,h,mat,total,sgas,basis,areas,radial,ncode,zcode,qext,mu,w,pl,flux,current,xnei) bind(c)
  use iso_c_binding
  implicit none
  integer(c_int), value :: group
  integer(c_int), intent(in) :: mat1d(48),mat(48,8),ncode(2)
  real(c_float), intent(in) :: h(48),total(0:24),sgas(0:24,3),basis(8,1),areas(8),zcode(2),mu(32),w(32),pl(3,32)
  real(c_double), intent(in) :: radial(8,3),qext(1,3,48,8)
  real(c_double), intent(out) :: flux(1,3,48,8),current(49,8),xnei(32,8)
  call spot1p64(group,8,48,1,24,3,1,1,32,3,.false.,mat1d,h,mat,total,sgas,basis,areas, &
                radial,ncode,zcode,qext,mu,w,pl,flux,current,xnei)
end subroutine

subroutine aaa_finish() bind(c)
  use spot1p64_cache_mod
  call spot1p64_cache_clear()
end subroutine
"""


def patched_native_source():
    original = BASE.read_bytes()
    if sha256(original).hexdigest() != capture.DEDUP_KERNEL_SHA:
        raise ValueError("Corrected rank-one native kernel identity mismatch")
    text = original.decode()
    edits = (
        ("  use AXMAT_WHITE_TRACE_MOD, only: AXMAT_WHITE_ON,",
         "  use aaa_live_white, only: measured_group,solve_measured,save_face\n"
         "  use AXMAT_WHITE_TRACE_MOD, only: AXMAT_WHITE_ON,"),
        ("  call rank1_identity(1,rank1_identity_active)",
         "  rank1_identity_active=.false.\n"
         "  if (measured_group==0) call rank1_identity(1,rank1_identity_active)"),
        ("  if (.not.translation) then\n    ! Solve the two-point boundary-value problem directly.",
         "  if (measured_group/=0) then\n"
         "    call solve_measured(igroup,AXMAT_WHITE_ON,AXMAT_WHITE_ROW,mat1d,vol1d,mat,total,sgas,basis,vol2d, &\n"
         "      radial2d,ncode,zcode,qext,du,w,pl,mass_m,total_m,radial_m,scat_m,source_m,mn,dn,opposite,face,cell)\n"
         "  else if (.not.translation) then\n    ! Solve the two-point boundary-value problem directly."),
        ("  modal_flux=0.0d0", "  call save_face(face)\n  modal_flux=0.0d0"),
    )
    for old, new in edits:
        if text.count(old) != 1:
            raise ValueError("Expected a unique SPOT1P64 integration point")
        text = text.replace(old, new)
    return text


def pointers(arrays):
    return [a.ctypes.data_as(ctypes.c_void_p) for a in arrays]


class NativeSolver:
    def __init__(self, library):
        self.lib = library
        self.cache_group = None
        for name, scalar_args, n_ptr in (
            ("aaa_start", [ctypes.c_double], 0), ("aaa_finish", [], 0),
            ("aaa_bind_response", [ctypes.c_int], 8), ("aaa_set_wall_mode", [ctypes.c_int], 0),
            ("aaa_capture", [ctypes.c_int], 0), ("aaa_read_wall_state", [], 2),
            ("aaa_run_group", [ctypes.c_int], 17),
        ):
            fn = getattr(library, name)
            fn.argtypes = scalar_args + [ctypes.c_void_p]*n_ptr
            fn.restype = None

    def solve(self, number, mode, response_path=None):
        if mode not in ("legacy", "geometric"):
            raise ValueError("Expected legacy or geometric AAA wall")
        if mode == "legacy" and response_path is not None:
            raise ValueError("The original wall does not take a measured response")
        f = read_group(number).field
        if self.cache_group != number:
            # Factors are reused for the switch back within this group only.
            self.lib.aaa_start(f["white_perimeter"].item())
            self.cache_group = number
        if mode == "geometric":
            grid = measured_group_grid(number)
            response, _ = qualified_kernel(number, response_path, grid)
            with response as data:
                if (data["schema"].item() != "AAA-first-layer-directed-v1" or data["group"].item() != number or
                        data["group_signature"].item() != grid.group_signature):
                    raise ValueError("Wrong AAA response identity")
                kernel = data["kernel"]
                np.testing.assert_array_equal(data["measure"], grid.measure)
            if kernel.shape != (32,6,48,14) or kernel.dtype != np.float64 or not np.isfinite(kernel).all() or kernel.min()<0:
                raise ValueError("Invalid measured sidewall ports")
            binding = [np.asfortranarray(a) for a in (
                kernel, grid.measure, grid.sigma, f["basis"], grid.mu, grid.w, f["vol2d"], f["pl"])]
            if [a.dtype for a in binding] != [np.dtype("f8")]*2+[np.dtype("f4")]*6:
                raise ValueError("White port input types differ from the native ABI")
            self.lib.aaa_bind_response(number, *pointers(binding))
        self.lib.aaa_set_wall_mode(number if mode == "geometric" else 0)
        keys = ("mat1d", "vol1d", "mat", "total", "sgas", "basis", "vol2d", "radial2d", "ncode", "zcode",
                "qext", "mu", "w", "pl")
        fields = [np.asfortranarray(f[k]) for k in keys]
        flux, current, xnei, face, amp = [np.empty(shape, order="F") for shape in
                                          ((1,3,48,8), (49,8), (32,8), (32,49), (6,48))]
        self.lib.aaa_run_group(number, *pointers(fields+[flux,current,xnei]))
        self.lib.aaa_read_wall_state(*pointers([face,amp]))
        result = dict(face=face,cell=0.5*(face[:,:-1]+face[:,1:]),flux=flux,current=current,xnei=xnei)
        if mode == "geometric":
            result["amplitude"] = amp
        return result


@contextmanager
def native_solver():
    with TemporaryDirectory(prefix="aaa-white-group-") as temp:
        folder = Path(temp)
        src = folder / "SPOT1P64.f90"
        src.write_text(patched_native_source()+CALLER)
        output = folder / "libaaa_group.dylib"
        subprocess.run([os.environ.get("FC", "gfortran"), "-O2", "-march=native", "-ffp-contract=off", "-fPIC",
                        "-ffree-line-length-none", "-shared", str(LEGACY_WALL), str(HERE/"aaa_live_white_native.f90"),
                        str(src), str(PROJECT/"Utilib/src/ALSBD.f"), str(PROJECT/"Ganlib/lib/Darwin_arm64/libGanlib.a"),
                        "-framework", "Accelerate", "-o", str(output)], cwd=folder, check=True)
        native = NativeSolver(ctypes.CDLL(str(output)))
        native.lib.aaa_capture(1)
        try:
            yield native
        finally:
            native.lib.aaa_set_wall_mode(0)
            native.lib.aaa_capture(0)
            native.lib.aaa_finish()
