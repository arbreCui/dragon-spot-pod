# Fe56 actual-temperature material attempt: run-check error, material not yet started

## Authorization and termination of this run

The user explicitly approved one material validation of 600 s total, including checks, no retry, no entry into Picard/CE.
Started at 2026-09-30 03:17:42.774559 Beijing time, stopped at 03:17:43.512326,
total 0.737762 s; status `FAILED_NO_RETRY`. The remaining budget was not used for a restart.

The only step actually executed was the library-format import: Dragon ended normally, the log contains only the EQU/UTL modules,
and an 11846248-byte private binary library was produced. The next step, the round-trip export, was not executed; there is no material directory,
and TONE, ASM, FLU, Picard and CE were not started. This run gives no material physics conclusion.

## The cause is a run check, not physics

The `staged` check added in this run wrongly treated the import working copy `EXPORT` as a permanently existing input.
The reused deck declares `SEQ_ASCII EXPORT ;`, which is a temporary object by default: after a successful import
CLE-2000 cleans up that file normally. When all copies were re-checked before the next step,
`FileNotFoundError: .../import/EXPORT` occurred and the controller stopped.

Source basis: the default `access=-1` and the `kdrcln` cleanup branch in `Ganlib/src/cle2000_c.c`;
`kdrdsa` in `Ganlib/src/kdrprm.c` sets `access` to 2 when an explicit FILE points to an existing file.
This is an implementation error in my new check not matching the file lifecycle, not a cross-section or convergence failure.

## Minimal fix, prepared only, no retry

New prepared directory:
`validation/artifacts/d4a-fe56-actual-temperature-material-retained-input-prepared-20260930/`.
Compared with the original input, only one declaration line of the import deck changes:

```text
SEQ_ASCII EXPORT :: FILE './EXPORT' ;
```

This explicitly retains the input copy, so the original file-hash check need not be relaxed. The material procedure, main material deck,
export deck and all physical data/algorithm settings are unchanged. Nothing was recompiled and no production program was changed.
3 short tests pass: the single declaration difference, the retained input passes the original check, and tampered/missing inputs are still rejected.
The static pre-check and the seven-item prepared file manifest pass. The tests did not call the native parser and cannot pass for an end-to-end
validation of the fix; end-to-end still requires a separate next authorization.

If approved explicitly again, the next run must use a new run directory and switch the PREP and prepared-manifest
hashes of the original one-shot driver to the new prepared directory; reuse the original controlled 600 s/120 s post-check logic, and do not append to the failed directory.
No physics model, empirical parameter or acceptance tolerance is added, and Picard/CE is not entered automatically.

## Retained evidence

Failed directory: `validation/artifacts/d4a-fe56-actual-temperature-material-run-20260930/`.
`result.sha256` hash:
`e1997f613b236195c4896ea7c7f9e16a5cfacaf20037db24cee68d79caf8bec0`.
All 13 sealed files and the original input/runtime hashes re-verified; supervisor and worker have both exited.
Hash of the imported binary:
`7657a137abf67a108157843a97114d1bd4193d045ce767f53b3e1fcb198dfbcb`.
It has not yet passed independent reopening/round-trip verification and must not be used for physics acceptance.

Hash of the fixed `prepared.sha256`:
`5fe9df89fe51c4c1e1cea308be08343160d9deb2f0639ca6afa0dda36d535a02`.

The earlier valid conclusion of the seven-temperature nuclear-data reference is unchanged; there is currently no new material state, new k or new accuracy conclusion.
