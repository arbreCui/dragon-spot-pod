# Review of the SPOT-GitHub snapshot (2026-11-28) — nothing deleted

Subject: `${HOME}/Projects/_recovery/backups/GitHub/SPOT-GitHub` (48.7 GB). This is the full SPOT working tree
from before the reinstall (taken 2026-10-16 from `${SPOT_ROOT}`): 231,611 files and 152.5 GB of logical
content, stored as a tar+zstd archive of content objects (51.7 GB) cut into 411 chunks of 128 MiB.
The archive SHA-256 is `2970052a0b6cdab79d6008099bed65a68fd9c17b73c4be32b67e37742d7386fa`.

## 1. Copies

| Copy | Where | State checked today | Verified? |
|---|---|---|---|
| Local | `_recovery/backups/GitHub/SPOT-GitHub/parts` (411 chunks) | All 411 chunks streamed. Every chunk's size and SHA-256 match `BACKUP_MANIFEST.json`, and so does the SHA-256 of the whole concatenated archive. The zstd stream and tar decoded to the end without error | **Yes** (this is the copy that would be deleted) |
| GitHub release | private repo `arbreCui/dragon-reset-backup-20261014`, release id 414113775, tag `spot-snapshot-20261016` | Checked 2026-11-28 13:05 UTC through the authenticated GitHub API (J logged `gh` in as arbreCui). The release is **published** (not a draft; published 2026-10-15 23:41 UTC; the tag `refs/tags/spot-snapshot-20261016` exists). It has 506 assets, all in state `uploaded`. **All 438 files of `DELIVERY_MANIFEST.json` (the 411 archive chunks plus 27 manifests and restore tools) are present, and each one's size and server-computed SHA-256 digest match the manifest; none are missing or mismatched.** The other 68 assets are later receipts and supplements | **Yes** |
| iCloud | `~/Library/Mobile Documents/com~apple~CloudDocs/SPOTResetBackup-20261016` (the v1 layout of 28 parts) | All 28 parts present, sizes match its `BACKUP_MANIFEST.json` (51,731,644,981 bytes in total). The archive SHA-256 in that manifest is the same as above, and `CONTENT_MANIFEST.jsonl` is byte-identical to the local one. The parts and 3 of the 4 assets are **dataless placeholders** (cloud-only, 0 blocks on disk). That they appear as placeholders on the reinstalled machine shows the items exist on the iCloud server, but their contents were not read. The Oct 16 receipt (`ICLOUD_POST_PUBLICATION_STATUS.json`) still reported `cloud_upload_complete: false` at that time | **No** (hashing needs the 48 GB downloaded) |

## 2. Unique code

Of the snapshot's 25,875 code files (`.py .f90 .f .c .cpp .h .sh .c2m .x2m .swift Makefile`, outside `.git/`),
21,782 are in this repository's history and 3,776 are on disk only (untracked local files). **317 paths (299 distinct
contents) existed nowhere else.** All 299 objects were extracted from the verified archive and checked against
their SHA-256 values. No credentials and no hostnames were found, and the only `@` matches are numpy `@` expressions.
75 lines contain `${HOME}/...` paths.

| Class | Files | Decision |
|---|---:|---|
| `validation/level3/`, `level4/`, `level5/`, `level5_independent/`: the old validation framework. The root `.gitignore` excludes these directories as "superseded… unpublished archive", and they are not on disk any more | 141 | **Useful**, committed under `archive/spot-github-snapshot/` |
| Input decks and run scripts of earlier runs in 76 artifact folders. 73 are cited by name in tracked result notes (`validation/iterative/*.md`, `validation/d4_reference/*.md`); 3 belong to cited series | 157 | **Useful** (provenance of documented results), committed under `archive/spot-github-snapshot/` |
| `disk-dedup-approved-20261003`, `gmres-activity-build`, `gmres-activity-census`, `iterative-radial-floor`, `level4-rank3-adequacy-probe`: cleanup tooling and uncited probes | 19 | Obsolete. Not committed; kept outside the repo in `~/spot-snapshot-extract-20261128` |

The commit is local on `spot/cleanup-20261124` and not pushed. Because of the `.gitignore` intent and the old
absolute paths, it should not go to the public `spot-main` without J's decision.

The 26 backup and restore tool scripts that sit next to the archive in `SPOT-GitHub/` (`restore_spot.py`,
`download_spot_backup.py`, …) are also in the iCloud folder. They are needed to use either cloud copy.

## 3. Can the snapshot be deleted?

**Yes, by the agreed rule:** its unique code is now in the repository (298 files committed under
`archive/spot-github-snapshot/`), and one independent copy is verified: the GitHub release, where all 411 chunks and
all 27 manifest and tool files match by size and by server SHA-256. The local copy is verified as well, so the
GitHub copy has been checked against a known-good original.

Caveats:
- The 19 obsolete code files are not in the repository. They remain in the GitHub copy and in
  `~/spot-snapshot-extract-20261128`.
- The iCloud copy is still unverified (cloud-only placeholders). After deletion, the GitHub release is the only
  verified full copy of the old results (about 150 GB of logical content).
- Restoring from GitHub needs `download_spot_backup.py` / `restore_spot.py` (included in the release assets) plus
  `zstd`. The `gh` login on this Mac (account arbreCui, keyring) stays until J runs `gh auth logout` or revokes it on GitHub.
- Nothing has been deleted; deleting `_recovery/backups/GitHub/SPOT-GitHub` (48.7 GB) needs J's confirmation.
