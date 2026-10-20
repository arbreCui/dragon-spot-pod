#!/usr/bin/env python3
"""Short runtime checks; only synthetic input, no transport solve or library load."""
from __future__ import annotations

import importlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile


def run(argv: list[str], cwd: Path, *, data: str | None = None) -> str:
    proc = subprocess.Popen(
        argv, cwd=cwd, text=True, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
    )
    try:
        output, _ = proc.communicate(data, timeout=20)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise RuntimeError(f"20-second environment-check timeout: {argv[0]}") from None
    if proc.returncode:
        raise RuntimeError(f"exit {proc.returncode}: {argv}\n{output}")
    return output


def main() -> None:
    if sys.version_info < (3, 10):
        raise SystemExit("Python >=3.10 is required; use script/spot-env.sh")
    versions = {"python": sys.version.split()[0]}
    for name in ("numpy", "scipy", "h5py", "openmc"):
        versions[name] = importlib.import_module(name).__version__
    paths = {}
    for name in ("gfortran", "Dragon", "make_route_contract"):
        path = shutil.which(name)
        if path is None:
            raise SystemExit(f"Missing {name}; use script/spot-env.sh")
        paths[name] = path
    with tempfile.TemporaryDirectory(prefix="spot-environment-") as tmp:
        work = Path(tmp)
        versions["gfortran"] = run([paths["gfortran"], "--version"], work).splitlines()[0]
        (work / "smoke.f90").write_text(
            "program smoke\nuse iso_fortran_env, only: real64\n"
            "implicit none\nreal(real64) :: value\nvalue=sqrt(4.0_real64)\n"
            "if (value /= 2.0_real64) stop 1\n"
            "print '(A)', 'SPOT FORTRAN RUNTIME PASS'\nend program\n"
        )
        run([paths["gfortran"], "-O0", "-fcheck=all", "-ffp-contract=off",
             "smoke.f90", "-o", "smoke"], work)
        if "SPOT FORTRAN RUNTIME PASS" not in run([str(work / "smoke")], work).splitlines():
            raise RuntimeError("Fortran runtime marker missing")
        dragon_output = run(
            [paths["Dragon"]], work,
            data='MODULE END: ;\nECHO "SPOT-ENVIRONMENT-NO-TRANSPORT" ;\nEND: ;\nQUIT "LIST" .\n',
        )
        if "SPOT-ENVIRONMENT-NO-TRANSPORT" not in dragon_output or \
                "normal end of execution" not in dragon_output.lower():
            raise RuntimeError(f"Dragon parser smoke failed:\n{dragon_output}")
        contract_output = run([
            paths["make_route_contract"], "global_rcon.xsm", "ENV-SMOKE",
            "1e-7", "1e-7", "1e-7", "10", "10", "0", "0", "B0",
        ], work)
        if "ROUTE CONTRACT SEALED: global_rcon.xsm" not in contract_output.splitlines():
            raise RuntimeError(f"Route-contract full-line marker missing:\n{contract_output}")
        if not (work / "global_rcon.xsm").is_file() or not (work / "global_rcon.xsm").stat().st_size:
            raise RuntimeError("Route-contract XSM missing or empty")
    print(json.dumps({"versions": versions, "executables": paths}, indent=2))
    print("SPOT ENVIRONMENT PASS: imports, compile/link, Dragon parser, route-contract; no transport.")


if __name__ == "__main__":
    main()
