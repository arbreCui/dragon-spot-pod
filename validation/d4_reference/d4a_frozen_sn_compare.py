"""Compare the two cold D4-A quadrature solves against each other, the replay and CE."""

import argparse
import json
from pathlib import Path
import re

import numpy as np

from d4a_frozen_sn_scores import ART, REFERENCE, digest, write_atomically


def difference(new, old):
    return dict(reactivity_pcm=1e5*(1/old["k"] - 1/new["k"]),
                end_current_pp={end: 100*(new["ends"][end]["normalized_outward_current"] -
                                         old["ends"][end]["normalized_outward_current"])
                                for end in ("bottom", "top")},
                total_leakage_pp=100*(new["total_outward_current"] - old["total_outward_current"]),
                zone_fission_share_pp=(100*(np.array(new["zone_fractions"]) - old["zone_fractions"])).tolist())


def checked_scores(directory, sn, stage, assembly, reference_digests):
    case = directory / f"sn{sn}"
    result = json.loads((case / f"{stage}_scores.json").read_text())
    receipt = json.loads((case / f"{stage}.json").read_text())
    if (result["sn"] != sn or receipt["sn"] != sn or receipt["stage"] != stage or
            (receipt["exit_code"], receipt["threads"]) != (0, 1) or
            receipt["runtime_sha256"] != assembly["runtime_sha256"] or
            receipt["outputs"][f"{stage}.xsm"] != result["inputs"]["flux"]["sha256"] or
            receipt["inputs"]["track.xsm"] != result["inputs"]["track"]["sha256"] or
            receipt["inputs"]["macro.xsm"] != result["inputs"]["macro"]["sha256"] or
            any(receipt["inputs"][name] != value for name, value in assembly["outputs"].items()) or
            result["reference_sha256"] != reference_digests):
        raise ValueError(f"SN{sn} {stage} score is inconsistent with its receipts")
    log = (case / f"{stage}.log").read_text()
    records = [line.split()[2:] for line in log.splitlines() if line.startswith("SPORATE NU-FISSION-FRACTIONS ")]
    kval = re.findall(r"^\s*FLU2DR-TERM OUTER-GATE=PASS[^\n]*?\bKEFF=\s*(\S+)", log, re.M)
    if len(records) != 1 or len(records[0]) != 3 or len(kval) != 1 or log.count("normal end of execution for dragon") != 1:
        raise ValueError(f"Missing or ambiguous native completion records for SN{sn} {stage}")
    native = np.array([float(v.replace("D", "E")) for v in records[0]])
    np.testing.assert_allclose(float(kval[0].replace("D", "E")), result["k"], rtol=2e-15, atol=0)
    np.testing.assert_allclose(native, result["zone_fractions"], rtol=0, atol=5.01e-10)
    np.testing.assert_allclose(sum(result["zone_fractions"]), 1., rtol=0, atol=1e-14)
    return result, native


def compare(directory):
    reference_files = ("comparison.json", "leakage.json")
    identities = {name: digest(REFERENCE/name) for name in reference_files}
    ce = json.loads((REFERENCE/"leakage.json").read_text())["ce"]
    allowance = json.loads((REFERENCE/"comparison.json").read_text())["balance"]["ce_allowance_pcm"]
    assemblies = [json.loads((directory/f"sn{sn}/assemble.json").read_text()) for sn in (8, 16)]
    if (assemblies[0]["inputs"] != assemblies[1]["inputs"] or
            assemblies[0]["runtime_sha256"] != assemblies[1]["runtime_sha256"] or
            (directory/"sn8/cold.x2m").read_bytes() != (directory/"sn16/cold.x2m").read_bytes() or
            (directory/"sn8/assemble.x2m").read_text().replace("DIAM 0 SN 8 ", "DIAM 0 SN 16 ") !=
            (directory/"sn16/assemble.x2m").read_text()):
        raise ValueError("Cold solves differ in inputs or deck beyond the intended quadrature change")
    replay, _ = checked_scores(directory, 8, "replay", assemblies[0], identities)
    cases, native_shares, gates = {}, {}, {}
    for sn, assembly in zip((8, 16), assemblies, strict=True):
        result, shares = checked_scores(directory, sn, "cold", assembly, identities)
        cases[sn] = result
        native_shares[sn] = shares
        rho = 1e5*(1/ce["k"] - 1/result["k"])
        margin = allowance - abs(rho)
        gates[f"sn{sn}"] = dict(reactivity_vs_ce_pcm=rho, pass_k_gate=margin >= 0,
                                shortfall_pcm=max(0., -margin),
                                total_leakage_error_pp=100*(result["total_outward_current"] - ce["total_leakage"]))
    delta = difference(cases[16], cases[8])
    native_delta = 100*(native_shares[16] - native_shares[8])
    np.testing.assert_allclose(delta["zone_fission_share_pp"], native_delta, atol=1.002e-7, rtol=0)
    old_error, new_error = (abs(gates[f"sn{sn}"]["total_leakage_error_pp"]) for sn in (8, 16))
    return dict(sn16_minus_sn8=delta, sn8_cold_minus_replay=difference(cases[8], replay),
                replay_minus_closed9=replay["vs_closed9"], ce_allowance_pcm=allowance, cold_vs_ce=gates,
                absolute_total_leakage_error_removed_percent=(100*(old_error-new_error)/old_error if old_error else None),
                native_sporate=dict(sn8=native_shares[8].tolist(), sn16=native_shares[16].tolist(),
                                    sn16_minus_sn8_pp=native_delta.tolist()),
                normalization="Cold SN16 minus cold SN8; currents per starting source, zone fractions of total "
                              "nu-fission. Error removed is 100*(|SN8-CE|-|SN16-CE|)/|SN8-CE|.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=ART/"d4a-map9-frozen-sn-20261121")
    parser.add_argument("--output", type=Path, help="Defaults to comparison.json in the case directory")
    args = parser.parse_args()
    write_atomically(args.output or args.directory/"comparison.json",
                     json.dumps(compare(args.directory), indent=2, allow_nan=False) + "\n")
