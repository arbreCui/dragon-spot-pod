# Review of the SPOT-GitHub snapshot (2026-11-28) — nothing deleted

Subject: `${HOME}/Projects/_recovery/backups/GitHub/SPOT-GitHub` (48.7 GB). This is the full SPOT working tree
from before the reinstall (taken 2026-10-16 from `${SPOT_ROOT}`): 231,611 files and 152.5 GB of logical
content, stored as a tar+zstd archive of content objects (51.7 GB) cut into 411 chunks of 128 MiB.
The archive SHA-256 is `2970052a0b6cdab79d6008099bed65a68fd9c17b73c4be32b67e37742d7386fa`.

## 1. Copies

| Copy | Where | State checked today | Verified? |
|---|---|---|---|
| Local | `_recovery/backups/GitHub/SPOT-GitHub/parts` (411 chunks) | All 411 chunks streamed. Every chunk's size and SHA-256 match `BACKUP_MANIFEST.json`, and so does the SHA-256 of the whole concatenated archive. The zstd stream and tar decoded to the end without error | **Yes** (this is the copy that would be deleted) |
| GitHub release | private repo `arbreCui/dragon-reset-backup-20261014`, release id 414113775, tag name `spot-snapshot-20261016` | The repo exists and the SSH key can read it (`git ls-remote` lists `main` and the tags `snapshot-20261014`, `njoy-openmc-20261015`, `nuclear-required-20261015`). There is **no `spot-snapshot-20261016` tag**, which fits the Oct 15 receipt (`REMOTE_VERIFICATION.json`): the release is a **draft** (`release_draft: true`, URL `…/releases/tag/untagged-aaf139ae41d7b34a87bf`), so it has no git tag. That receipt recorded 439/439 assets, server-verified. Listing the assets needs an authenticated GitHub API call: the unauthenticated API returns 404 (private), and the local `gh` (`${HOME}/Projects/_tools/gh/bin/gh`) is not logged in | **No, not today** (needs auth) |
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

**Not yet.** The snapshot's unique code is now in the repository (298 files committed; the 19 obsolete files are
extracted next to it), but **no independent copy has been verified today**. The rule ("two independent verified
copies, or the unique code in the repo plus one verified copy") is therefore not met.

Either of these would make it a **yes**:

1. **GitHub release check:** J logs in with `${HOME}/Projects/_tools/gh/bin/gh auth login` (or provides a
   token with read access to `arbreCui/dragon-reset-backup-20261014`). I then list the draft release's 439 assets
   and compare the name, size and server SHA-256 digest of each of the 411 chunks with `DELIVERY_MANIFEST.json`.
   Read-only.
2. **iCloud check:** J approves downloading the 28 iCloud parts (about 48 GB; about 279 GB is free) so I can hash
   them against the iCloud `BACKUP_MANIFEST.json`, and then evicting them again to cloud-only.

Also to weigh: besides code, the snapshot holds all old results (about 150 GB of logical content). Once the local
copy is gone, the cloud copies are the only source for those, and the GitHub copy is a *draft* release that has no
tag.
