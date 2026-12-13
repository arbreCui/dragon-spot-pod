# upstream294 system-tool contract repair candidate

This is an unapplied repair code package, not a new execution profile, and it does not authorize a run.
The two failures of this round and their sealed sources, PLAN, RESULT, OUT and the original temporary/saved review records all remain unchanged.

The root cause of the original failure is that the newly added `rss_ps` points to the root-owned `/bin/ps`, while FD support files uniformly use the current-user ownership rule. The candidate adds an independent system-tool contract only for the exact `rss_ps` role and the exact `/bin/ps` path: owned by root, regular single link, not writable by group or other users, no symlink, read-only FD, complete SHA and current7 consistent before and after. Ordinary sources, scientific inputs and the runtime still follow the original ownership rules.

`candidate_sources.py` only generates the two candidate texts in memory. It strictly checks the SHA of the two sealed sources, the patch SHA, the context/line counts/positions of each unified hunk, and the SHA of the candidate results; it does not write to disk, apply the patch or start an API. The historical target paths of `UNAPPLIED.patch` are only used to determine the baseline; **do not apply this patch directly to the repository or overwrite sealed files**. If adopted in the future, a separately authorized new source/profile/PLAN must be created and re-admitted.

The saved-state dependencies on this machine are `validation/artifacts/a1b2a3-axial-upstream294-permission-{plan,test}-20261023` and their complete input dependencies. They are not replaced by this Git code package; when missing, the check fails and must not claim to have been verified. The tests also require a real non-root user, a root-owned `/bin/ps` and the original macOS environment.

Run the real OS / read-only FD regression from the project root (no subprocesses created):

```sh
sh script/spot-env.sh python3 -B validation/axial_material/repairs/upstream294_system_ps/test_contract.py
```

The complete offline stage check only reads the saved state; creating subprocesses or executing native is forbidden. `--report` must be given a not-yet-existing JSON under `/private/tmp`; the original proof must not be overwritten, for example:

```sh
sh script/spot-env.sh python3 -B validation/axial_material/repairs/upstream294_system_ps/prove_saved_stage.py --report /private/tmp/upstream294-repair-proof-NEW.json
```

The offline check explicitly uses the historical parent PID of the saved claim as a fixture, and **does not claim that the current process has that parent identity**. Only the system-tool support role verification is replaced; the files, read-only FD, complete hashes, scientific inputs, environment and claim gates of the rest of the original stage are actually executed. It does not call the launcher, create OUT or execute the claim, and cannot prove that a new engineering attempt succeeds.

The candidates and reports already saved in the original T/C remain bound to their original paths/original SHA. This code package is a later re-checkable version, with candidates generated in memory; new proofs are output separately and do not rewrite the old proof pins.
