# D4-A archive/delete and spot-main push proposal (2026-12-02)

Prepared, **not executed**. Both actions need J's own typed approval in the project thread; the exact sentences
are at the end. Nothing in this proposal touches code (.py/.f90/.f/.c/.cpp/.sh/.c2m/.x2m/Makefile).

## 1. Delete regenerable D4-A data

The exact file list is `SPOT_doc/cleanup_records/D4A_ARCHIVE_CANDIDATES_20261202.txt` (paths relative to `validation/artifacts/`,
all git-ignored, no code files). Kept, i.e. not in the list: every result JSON, log and deck; the final eigen
states (full-rank 96 coupled and per-group, rank-3 96/192, rank-2 coupled and per-group); the converged frozen-source
fields used in the write-ups; the 370-group C = 1 start field and coupled-factor field; the rank-3 main-line
inputs, `runtime_rank3`, `basis_rank3_object.xsm`; the 3-D physics pack; the main-line probe directories; the
averaged 3-D sources and all 3-D chain logs and checkpoints.

| Group | Content | Entries | Size |
|---|---|---:|---:|
| A1 | older directional-reference eigen states (segments, side tests) | 15 | 3.40 GB |
| A2 | 370-group closed-white action cache (`action_g*.npy`, rebuilt by the few-group script) | 370 | 3.30 GB |
| A3 | few-group intermediate moment fields | 15 | 1.41 GB |
| A4 | few-group MC work directories and physics copies | 15 | 0.51 GB |
| A5 | frozen-source intermediate moment fields and MC work | 7 | 1.01 GB |
| A6 | probe XSM files of non-main-line probes (json/log/x2m kept; symlinks and the three probes kept by earlier decisions excluded) | 9 | 0.15 GB |
| **A total** | | | **9.79 GB** |
| B (optional) | per-generation 3-D source states of the fine-grid, continuation and bracketing chains (averaged sources and logs kept) | 38 | 4.43 GB |

Outside the repository there is nothing left to clean for this work: the session scratchpad was already wiped by the
system (the 3-D pack had been copied to `validation/artifacts/d4a-independent-3d-20261121/pack-20261129/` first).

Verification before approval (symlinks, hard links, code references, main-line read paths): see the end of the candidate list.

Procedure after approval: delete exactly the listed paths (group A, and group B only if named in the sentence),
verify that no listed path remains and that no non-listed file disappeared (before/after manifest of
`validation/artifacts`), report freed space, commit a deletion log in `SPOT_doc/`.

## 2. Push spot-main to arbreCui/dragon-spot-pod

Range: the commits on `spot/cleanup-20261124` after `2ea5555b` (= the last pushed spot-main tip `3dcfcfa8`
before path rewriting), up to the D4-A main-line commits of 2 December. Code and documentation only (all
artifacts are git-ignored).

Path cleaning (in a separate clone, `git filter-repo --refs <base>..spot-main`), with the existing rules
(`${SPOT_ROOT}` → `${SPOT_ROOT}`, `${HOME}/...` → `${SPOT_ROOT}`/`${DRAGON_ROOT}`/…,
`${HOME}` and `${HOME}` → `${HOME}`) plus two new rules:
- `${SPOT_SCRATCH}` → `${SPOT_SCRATCH}`
  (legacy fallback path in `d4a_3d_pack.py`, old scratch paths in commit messages);
- `${TMPDIR}/` → `${TMPDIR}/` (mktemp and work paths in older messages).
Authors through the existing mailmap: the two local host-name author e-mails → `arbreCui <arbreCui@users.noreply.github.com>`.
Excluded from the public push (as for the previous push): `SPOT_doc/STORAGE_AUDIT_*`, `SPOT_doc/STORAGE_CLEANUP_*`,
`SPOT_doc/CLEANUP_*`, `SPOT_doc/CODEX_FOLDERS_*` and `SPOT_doc/cleanup_records/D4A_ARCHIVE_CANDIDATES_20261202.txt` (local
folder/backup listings). Since 2026-12-06 these records live in `SPOT_doc/cleanup_records/`; exclude that whole folder.
Since 2026-12-10 also: no `validation/artifacts/a1b2a3-upstream279-synthetic-memory-20261024/EVIDENCE.tar.xz` (home paths inside
the archive), `REINSTALL_RESTORE.txt` only as a short stub, and the private backup repository and folder names in `archive/` →
`${SPOT_BACKUP_REPO}`, `${SPOT_BACKUP_ROOT}`. Text search does not see inside archives: unpack and scan every archive before a push.
Checks before pushing: no user-home or temporary-directory path, host name or unapproved e-mail in `git log -p` of the rewritten range; key scripts
import; the previous public history is unchanged (fast-forward push, no force).

## Proposed approval sentences (for J to type, verbatim or edited)

Deletion (group A only):
> 批准永久删除 SPOT_doc/cleanup_records/D4A_ARCHIVE_CANDIDATES_20261202.txt 中 A1—A6 组列出的可再生成数据（约 9.8 GB），只删非代码文件

Deletion including the optional group B:
> 批准永久删除 SPOT_doc/cleanup_records/D4A_ARCHIVE_CANDIDATES_20261202.txt 中 A1—A6 组和 B 组列出的可再生成数据（约 14.2 GB），只删非代码文件

Push:
> 准推送 spot-main 到公开仓库 arbreCui/dragon-spot-pod，按 SPOT_doc/D4A_ARCHIVE_AND_PUSH_PROPOSAL_20261202.md 第 2 节的路径清理规则，不推送其中列出的排除文件

## Done (2026-12-02)

- Deletion: group A only, per J's approval of 2026-12-01 23:48 UTC; record in `SPOT_doc/cleanup_records/D4A_CLEANUP_DONE_20261202.md`.
- Push: J's approval of 2026-12-01 23:48 UTC (and of the git-filter-repo reinstall, 2026-12-02 03:23 UTC).
  `arbreCui/dragon-spot-pod` `spot-main` fast-forwarded `3dcfcfa8 → 0f584222` (67 commits; `main` unchanged).
  Built in a separate clone: path rewrite of the commits after `2ea5555b` (existing rules plus `${SPOT_SCRATCH}`,
  `${TMPDIR}`, the two host e-mails and the literal user-home string), excluded files dropped, then a file-level replay
  onto the public tip (partial-range rewriting leaves unchanged files of the base untouched, so the commits were
  re-parented with their cleaned file contents instead of a patch rebase). Checks on the outgoing range: no user-home,
  temporary-directory or scratch path, host name or session id in added/removed lines or messages; all authors and
  committers `arbreCui <arbreCui@users.noreply.github.com>`; no excluded file; 169 changed Python files compile.
  The public tree already contained such strings in 2884 files from earlier pushes (unchanged by this push).
- `spot/cleanup-20261124` was not pushed.
