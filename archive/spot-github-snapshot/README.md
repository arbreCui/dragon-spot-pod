# Code recovered from the pre-reinstall SPOT snapshot (2026-10-16)

The 298 files here were taken on 2026-11-28 from the full SPOT snapshot that was taken before the reinstall
(`${SPOT_BACKUP_ROOT}/GitHub/SPOT-GitHub`, archive SHA-256 `2970052a…7386fa`, 411 parts all verified).
At that time this code existed nowhere else on this machine: it was not in any blob in this repository's
history and not on disk. Each file was checked against the SHA-256 recorded in the snapshot's `CONTENT_MANIFEST.jsonl`.
Paths below `archive/spot-github-snapshot/` are the original paths relative to the old checkout.
The files are byte-for-byte copies; they still contain the old `${HOME}/...` absolute paths.

- `validation/level3/`, `level4/`, `level5/`, `level5_independent/` (141 files): the old level-3 to level-5
  validation framework. The root `.gitignore` excludes these directories as "superseded local validation sources
  kept only as an unpublished archive"; this copy keeps them out of the public branch until J decides otherwise.
- `validation/artifacts/<run>/` (157 files in 76 run folders): input decks and run scripts of earlier D4-A,
  iterative-rank-2 and native-axial runs. 73 of these run folders are cited by name in the tracked result notes
  (`validation/iterative/*.md`, `validation/d4_reference/*.md`). The other three belong to cited series:
  `d4a-scattering-mesh12-picard-map8/9-control`, `d4a-flu650-diag-edit2`.

Classified obsolete and not copied (19 files, kept outside the repo in `~/spot-snapshot-extract-20261128`):
`disk-dedup-approved-20261003`, `gmres-activity-build`, `gmres-activity-census`, `iterative-radial-floor`,
`level4-rank3-adequacy-probe` (cleanup tooling and uncited probes).

Details: `SPOT_doc/cleanup_records/SPOT_GITHUB_SNAPSHOT_REVIEW_20261128.md`.
