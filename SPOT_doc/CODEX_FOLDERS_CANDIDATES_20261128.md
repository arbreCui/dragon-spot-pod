# SPOT-related folders outside the repo (2026-11-28) — LIST ONLY, nothing deleted

Survey of folders left by earlier (Codex) work that relate to SPOT. Nothing here has been deleted or moved;
any deletion waits for J's confirmation.

**Method.** For every folder, each code file (`.py .f90 .f .F .c .cpp .h .sh .c2m .x2m .swift Makefile`,
also inside `.tar/.tar.gz` archives) was hashed (SHA-256) and compared with
(a) every blob in this repository's history (all local branches, 20,452 blobs) and
(b) every code file on disk in the working tree (including git-ignored local files).
For git databases and bundles, every commit and blob was checked for presence in this repository.
For the split archive `SPOT-GitHub/parts`, which cannot be read without reassembly, its
`CONTENT_MANIFEST.jsonl` (per-file SHA-256) was used. **Any code not found in (a) or (b) makes a folder not deletable.**

## Summary

| Path | Size | What it is | Code not in repo | Recommendation |
|---|---:|---|---|---|
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-{whitetrace,whiterefl,facediag,wallrecon,wallrecon2,wallrecon3}-build-20261126`, `…-{wallrecon4,wallrecon5}-build-20261127` (8 dirs) | 8 × 0.13 GB = 1.08 GB | `runtime/a1b2a3/build.py` build outputs of superseded runtimes | none (1,485–1,487 code files each, all in repo) | **Deletable** |
| `${SPOT_BUILD_ROOT}/spot-a1b2a3-wallrecon6-build-20261127` | 0.13 GB | build of the runtime used for the final A1-B2-A3/AAA results | none | Deletable (rebuildable; a copy of its `Dragon` is in `validation/artifacts/a1b2a3-wallrecon-20261126/runtime_wallrecon6`); keep if a ready binary is wanted |
| `${HOME}/Projects/_recovery/build/spot` | 0.13 GB | old post-reinstall SPOT/DRAGON build tree | none (1,412 code files) | **Deletable** |
| `${HOME}/Projects/_recovery/build/spot-iterative` | 0.17 GB | old iterative build: `history.git` + sources + work | none; all 321 commits and 17,668 blobs are in the repo | **Deletable** |
| `${HOME}/Projects/_recovery/restored/spot-git-recovery` | 2.75 GB | restored git history after the reinstall (`history.git`, 79 raw lost-found objects, receipts) | none; all 321 commits, 18,994 blobs and the 79 lost-found objects are in the repo | **Deletable** |
| `${HOME}/Projects/_recovery/backups/SPOTSupplement-20261026` | 0.24 GB | Oct 26 code/result supplement package (also in iCloud) | none (11,823 code files in its manifest, all present) | Deletable locally (the iCloud copy remains) |
| `${HOME}/Projects/_recovery/backups/GitHub/SPOT-source-controls` | 56 KB | three control scripts | none | Deletable (negligible) |
| `${HOME}/Projects/_recovery/backups/GitHub/SPOT-GitHub` | 48.7 GB | local download of the full pre-reinstall SPOT snapshot (231,611 files, 152 GB uncompressed; 411 transport parts). Its README states the same snapshot is a private GitHub release (`arbreCui/dragon-reset-backup-20261014`, tag `spot-snapshot-20261016`) and in iCloud — not re-verified here | **yes**: 317 code files in the archive are nowhere else (176 under old `validation/artifacts`, 112 `validation/level5`, 17 `level4`, 9 `level3`, 3 `level5_independent`; 134 .py, 60 .f90, 57 .x2m, 55 .sh, 7 .c2m, 4 .f) plus 26 backup/restore tool scripts | **Not deletable** (unless J accepts the cloud copy as the only record after verifying it) |
| `${HOME}/Projects/_recovery/backups/GitHub/SPOT-supplement` | 2.47 GB | git lost-found raw archive + reinstall recheck evidence | **yes**: 5 restore/upload tool scripts | Not deletable as is (could be after copying the scripts somewhere kept) |
| `${HOME}/Projects/_recovery/backups/GitHub/SPOT-priority` | 0.16 GB | `source-history.bundle` (all content present in the repo; one Codex turn-diff commit `8f1d98c6` is not, but every file in its tree is) + manifests | **yes**: 2 tool scripts | Not deletable as is |
| `${HOME}/Projects/_recovery/backups/SPOTResetBackup-20261016` | 0.14 GB | manifests of the Oct 16 reset backup (content is in SPOT-GitHub) | **yes**: 4 restore scripts | Not deletable (needed to restore SPOT-GitHub) |
| `${HOME}/Projects/_recovery/backups/SPOTSupplement-20261022` | 0.05 GB | Oct 22 supplement (`code.bundle`, payload) | **yes**: `verify_restore.py`, `test_verify_restore.py` | Not deletable as is |
| `${HOME}/Projects/_tools/spot` | 0.04 GB | installed SPOT runtime (`bin/Dragon` etc.) used by the `_tools/bin/spot-dragon` launcher | no source code | **Keep** (in use) |
| `~/.codex` | 3.8 GB | Codex app state: `auth.json`, databases, 2,149 session transcripts (57 mention `Projects/spot`, 2.3 GB `sessions`, 0.9 GB `thread_history_1.sqlite`). No worktrees | not applicable | **Keep**; manage from the Codex app, not by deleting files |
| `~/Library/Mobile Documents/com~apple~CloudDocs/SPOTResetBackup-20261016`, `SPOTSupplement-20261022`, `SPOTSupplement-20261026` | 0.49 GB | iCloud copies of the backups | — | **Keep** (offsite copy) |
| `${HOME}/spot-backups/spot-cleanup-20261124-6152c709.bundle` | 31 MB | today's bundle of `spot/cleanup-20261124` before the path rewrite | — | Keep until `spot-main` is pushed and accepted |
| `/private/tmp` | — | no SPOT scratch from earlier Codex work (only this session's scratchpad, cleaned automatically) | — | — |

**Deletable total: about 4.4 GB** (the 8 superseded build dirs 1.08 GB, optionally wallrecon6 0.13 GB,
`_recovery/build/spot` 0.13 GB, `_recovery/build/spot-iterative` 0.17 GB,
`_recovery/restored/spot-git-recovery` 2.75 GB, `SPOTSupplement-20261026` 0.24 GB, `SPOT-source-controls`).

**Not deletable: about 51.5 GB**, dominated by `SPOT-GitHub` (48.7 GB), because these folders hold code that exists nowhere else.
If space is needed later, the 317 + 39 unique scripts could first be extracted into a kept location (or the
cloud copy verified), after which the local copies could be reconsidered.

## Out of scope (not SPOT-specific, not surveyed for code)

- `${HOME}/Projects/_recovery/restored/dragon-full` (169 GB, DRAGON 5.1 tree), `restored/openmc-extra` (42 GB),
  `backups/DragonResetBackup-20261014` (22 GB), `backups/GitHub/Dragon-main` (35 GB), `restored/final-inputs`,
  `restored/source`, and other `_recovery` items (354 GB in total under `_recovery`): DRAGON / OpenMC / nuclear-data
  recovery material. A separate review would be needed.
- `~/Documents/Codex` (255 MB): Codex work folders by date; none mention SPOT.
