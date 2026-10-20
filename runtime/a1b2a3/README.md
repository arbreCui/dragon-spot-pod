# A1/B2/A3 source build

This is the source build entry for the specialized A1/B2/A3 runtime. It creates
new `Dragon`, `white_tracking`, and `make_route_contract` executables in a fresh
external directory. It never replaces the binaries bound by the current Host,
rewrites a historical seal, or grants the new binaries Host admission.

The default action only verifies sources. On the restored macOS arm64 machine:

```sh
sh script/spot-env.sh python3 -B runtime/a1b2a3/build.py check
sh script/spot-env.sh python3 -B runtime/a1b2a3/test_build.py
sh script/spot-env.sh python3 -B runtime/a1b2a3/build.py build \
  --output /private/tmp/spot-a1b2a3-fresh-build --jobs 4
sh script/spot-env.sh python3 -B runtime/a1b2a3/build.py smoke \
  --output /private/tmp/spot-a1b2a3-fresh-build
```

Choose a new output name each time. Existing directories, symlink paths, and
paths inside the source checkout are rejected. `build` compiles and links only.
`smoke` is a separate, bounded action: a parser ECHO, an operand-count rejection
that proves `SPOOPP64:` registration, a synthetic route contract, and a synthetic
white-tracking copy with exact record checks. It does not load scientific inputs
or run transport. Each probe has a 15-second wall limit. No production-run
command is provided.

Equivalent Make entrypoints are `make -C runtime/a1b2a3 check`, `test`,
`build OUT=/absolute/fresh/path JOBS=4`, and `smoke OUT=/absolute/build/path`.
Run them through `script/spot-env.sh` on the restored machine. The Python entry
also accepts an explicit GNU Fortran compiler path with `build --fc /path/to/gfortran`.
Fortran preprocessing defaults to Darwin's `/usr/bin/cpp`, independently of
the activated PATH. An explicit `--cpp /path/to/cpp` must support the existing
Makefiles' `-P -W -traditional input output` interface. Tool invocation names
are preserved when they are symlinks; their resolved paths and target hashes
are recorded separately. This avoids accidentally invoking `clang` in place
of its `cpp` driver mode.
The current recipe supports Darwin arm64 with GNU Fortran, Clang and the macOS SDK,
Make, ar, cpp, otool, install_name_tool, and codesign. Python is only used for
orchestration and source dependency ordering. No NumPy or OpenMC is required.

## Source and provenance boundary

`source_manifest.json` is the complete build input list. Every row fixes the
repository-relative source path, size, SHA-256, staged destination, and role.
The builder stages only those files, then rebuilds Ganlib, Utilib, Trivac and
Dragon archives from source. No pre-existing `.o`, `.mod`, `.a`, private build
tree, or scientific payload is a build input. Five base sources that were
previously ignored are held explicitly in `base_extra/`. Historical overlay
sources are in `overlay/`; the nine overlay objects already supplied by tracked
`src/` files refer to those pinned files directly. White-tracking sources are
in `tools/`; the route-contract source remains in `validation/iterative/`.

The selected Dragon link order comes from the 2026-10-16 complete71 build:
67 explicit objects and four archives. All 67 selected overlay source hashes
match historical content pins. Each row records its original compile command
and the independent source-pin record/JSON pointer. These provenance paths are
informational: the build never opens the historical records. In particular,
`SPOOPP64`, the current `KDRDRV`, `APACKX64`, `B2PLNX64`, and the selected
streaming/BOOT variants are explicit inputs instead of guessed replacements.

The four archives are rebuilt from the **current pinned base sources**. Their
complete source identity at the historical binary's build time is not proven
by this manifest. Current GNU Fortran/SDK, flags, build paths, code signatures
and loader paths can also differ from the original Homebrew build. Therefore
source closure and successful reconstruction do not mean byte-identical or
numerically equivalent historical binaries. Short probes do not establish
physics validity. The existing Host continues to accept only its own sealed
runtime; using this new build there requires a separate review and binding.

`build_report.json` records source-manifest SHA, toolchain executable hashes,
versions, SDK settings, compiler runtime libraries, every real command/exit/log,
and the final executable/library hashes. The new runtime carries its GNU
runtime dylibs with relative loader paths. `smoke_report.json` records the
separate synthetic checks. Failed commands return failure and retain their
logs; no failure is converted into a historical success.

For a minimal export, copy `runtime/a1b2a3/` plus every unique `sources[].path`
from the manifest into a new source tree, preserving relative paths. Run
`build.py check` there and choose another fresh external output directory.
This export needs no historical artifacts, binary archives, Git object store,
or material libraries. The output directory contains a staged source copy,
objects, logs, and build results; it may be removed when no longer needed.
