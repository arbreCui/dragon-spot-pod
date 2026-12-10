# Backup and restore tools of the Oct 2026 reinstall backups

These 9 scripts were copied on 2026-11-28 from the local backup folders listed below. Before that, they existed in
no other place on this machine: not in this repository's history and not elsewhere on disk.
They are copies (checked by SHA-256) with the private repository and folder names replaced by placeholders.

| Script | Found in |
|---|---|
| `SPOTResetBackup-20261016/restore_spot.py`, `download_spot_backup.py`, `restore_git_history.py`, `restore_external_mo7.py` | `${SPOT_BACKUP_ROOT}/SPOTResetBackup-20261016/` (the same scripts were also next to the deleted `SPOT-GitHub` snapshot) |
| `SPOT-supplement/restore_git_recovery_supplement.py`, `download_recheck_supplement.py` | `${SPOT_BACKUP_ROOT}/GitHub/SPOT-supplement/` and `.../SPOT-priority/`; identical copies are inside `SPOT_REINSTALL_RECHECK_EVIDENCE_20261016.tar.gz` |
| `SPOT-supplement/upload_recheck_supplement.py` | inside `SPOT-supplement/SPOT_REINSTALL_RECHECK_EVIDENCE_20261016.tar.gz` (`reinstall_final_recheck_20261016T093605Z/`) |
| `SPOTSupplement-20261022/verify_restore.py`, `test_verify_restore.py` | `${SPOT_BACKUP_ROOT}/SPOTSupplement-20261022/` |

`restore_spot.py` and `download_spot_backup.py` restore the full SPOT snapshot from the GitHub release
`${SPOT_BACKUP_REPO}` / `spot-snapshot-20261016`. See `RESTORE_USAGE.txt` among that release's assets.
