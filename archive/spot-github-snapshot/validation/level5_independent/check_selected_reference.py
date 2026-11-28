#!/usr/bin/env python3
"""Read-only Level-5A comparison of two already sealed artifacts."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path, PurePosixPath
from typing import Any


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][-+]?\d+)?"
EXPECTED_SELECTION = {
    "method": "one-shot-galerkin-spod",
    "candidate_artifact":
        "validation/artifacts/level4-rank1-refinement-v2",
    "candidate_artifact_manifest_sha256":
        "a5ee0fd2a7e0531dad0d7b9c9f18f2b2d9b0f96c7ddb85bbd21ccadea9e9dbba",
    "candidate_input_manifest_sha256":
        "a1a030029b958f4f4ea97989085a586e153690f03ac75ddf43ff914886c7adf1",
    "candidate_summary_sha256":
        "83b0397464ce1cc7548d226a090bb09e823f8fc0e36b74be24117f5996e9726b",
    "candidate_case": "s3_e2_m40_s12_r1",
    "candidate_snapshot_set": "S3",
    "candidate_snapshot_count": "3",
    "candidate_rank": "1",
    "candidate_cells_per_macro_layer": "40",
    "candidate_sn_order": "12",
    "candidate_axial_epsilon": "5.0e-7",
    "reference_artifact":
        "validation/artifacts/level4-oneshot-v3-report",
    "reference_artifact_manifest_sha256":
        "bb0db085ff7402300c1ee325cc20857e1487e93a67a2087913e00e75d31d4f50",
    "reference_input_manifest_sha256":
        "5f2baa99d5b45a88103c46545d3dfdf7304aada3dd8ec061540ed6e0bca8c6f7",
    "reference_summary_sha256":
        "e25e8c6e804f3ed569d4c1717c88a5559b0a95b85d455c0ddfee243d19d94c24",
    "reference_statepoint_sha256":
        "97517e81043e15e39d15d5e9bdaa44f698a2f4cef2f021948623a2c3105d1b89",
    "reactivity_base_gate_pcm": "500.0",
    "monte_carlo_multiplier": "3.0",
    "maximum_openmc_sigma_pcm": "50.0",
}


class InvalidEvidence(ValueError):
    """Raised when the selected evidence cannot support a scientific result."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require_sha(path: Path, expected: str, label: str) -> None:
    if not path.exists() or not path.is_file():
        raise InvalidEvidence(f"missing {label}: {path}")
    actual = sha256(path)
    if actual != expected:
        raise InvalidEvidence(
            f"{label} hash mismatch: expected {expected}, found {actual}")


def read_selection(path: Path) -> dict[str, str]:
    raw = path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise InvalidEvidence("selection.tsv is not canonical LF text")
    lines = raw.decode("ascii").splitlines()
    if not lines or lines[0] != "key\tvalue":
        raise InvalidEvidence("selection.tsv header mismatch")
    result: dict[str, str] = {}
    for line in lines[1:]:
        fields = line.split("\t")
        if len(fields) != 2 or not all(fields):
            raise InvalidEvidence(f"malformed selection row: {line!r}")
        key, value = fields
        if key in result:
            raise InvalidEvidence(f"duplicate selection key: {key}")
        result[key] = value
    if result != EXPECTED_SELECTION:
        missing = sorted(set(EXPECTED_SELECTION) - set(result))
        extra = sorted(set(result) - set(EXPECTED_SELECTION))
        changed = sorted(
            key for key in set(result) & set(EXPECTED_SELECTION)
            if result[key] != EXPECTED_SELECTION[key])
        raise InvalidEvidence(
            "selection is not the frozen selection: "
            f"missing={missing}, extra={extra}, changed={changed}")
    return result


def verify_manifest(root: Path, manifest: Path) -> int:
    raw = manifest.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise InvalidEvidence(f"noncanonical manifest: {manifest}")
    lines = raw.decode("ascii").splitlines()
    if not lines:
        raise InvalidEvidence(f"empty manifest: {manifest}")
    seen: set[str] = set()
    for line in lines:
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if match is None:
            raise InvalidEvidence(f"malformed manifest row: {line!r}")
        expected, name = match.groups()
        normalized = name[2:] if name.startswith("./") else name
        pure = PurePosixPath(normalized)
        if (pure.is_absolute() or not pure.parts
                or any(part in {"", ".", ".."} for part in pure.parts)):
            raise InvalidEvidence(f"unsafe manifest path: {name!r}")
        if normalized in seen:
            raise InvalidEvidence(f"duplicate manifest path: {normalized}")
        seen.add(normalized)
        target = root.joinpath(*pure.parts)
        require_sha(target, expected, f"manifest member {normalized}")
    return len(lines)


def verify_protocol_bundle(selection_path: Path) -> None:
    directory = selection_path.parent
    manifest = directory / "protocol.sha256"
    raw = manifest.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw:
        raise InvalidEvidence("protocol.sha256 is not canonical")
    expected_names = {"protocol.md", "selection.tsv"}
    names: set[str] = set()
    for line in raw.decode("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (protocol\.md|selection\.tsv)",
                             line)
        if match is None:
            raise InvalidEvidence(f"malformed protocol hash row: {line!r}")
        expected, name = match.groups()
        if name in names:
            raise InvalidEvidence(f"duplicate protocol hash member: {name}")
        names.add(name)
        require_sha(directory / name, expected, f"frozen {name}")
    if names != expected_names:
        raise InvalidEvidence("protocol hash member census mismatch")


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidEvidence(f"cannot read JSON {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise InvalidEvidence(f"JSON root is not an object: {path}")
    return value


def require_finite_positive(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidEvidence(f"{label} is not numeric")
    result = float(value)
    if not math.isfinite(result) or result <= 0.0:
        raise InvalidEvidence(f"{label} must be finite and positive")
    return result


def require_fraction_vector(value: Any, label: str) -> list[float]:
    if not isinstance(value, list) or len(value) != 3:
        raise InvalidEvidence(f"{label} must have three entries")
    result = [require_finite_positive(item, f"{label}[{index}]")
              for index, item in enumerate(value)]
    if sum(result) != 1.0:
        raise InvalidEvidence(f"{label} is not globally normalized")
    return result


def verify_candidate_case(path: Path, selected: dict[str, str]) -> None:
    try:
        with path.open(newline="") as stream:
            rows = list(csv.DictReader(stream, delimiter="\t"))
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise InvalidEvidence(f"cannot read candidate cases: {exc}") from exc
    expected_header = [
        "case_no", "id", "nsnapshot", "rank", "split", "sn", "epsilon",
    ]
    if not rows or list(rows[0]) != expected_header:
        raise InvalidEvidence("candidate cases header mismatch")
    matching = [row for row in rows
                if row.get("id") == selected["candidate_case"]]
    if len(matching) != 1:
        raise InvalidEvidence("selected candidate case census mismatch")
    row = matching[0]
    expected = {
        "case_no": "7",
        "id": selected["candidate_case"],
        "nsnapshot": selected["candidate_snapshot_count"],
        "rank": selected["candidate_rank"],
        "split": selected["candidate_cells_per_macro_layer"],
        "sn": selected["candidate_sn_order"],
        "epsilon": "5.0E-7",
    }
    if row != expected:
        raise InvalidEvidence(
            f"selected candidate case mismatch: expected {expected}, found {row}")


def parse_candidate_log(text: str, expected_case_no: int = 7
                        ) -> tuple[float, list[float]]:
    if "OUTER-GATE=FAIL" in text or "XABORT" in text:
        raise InvalidEvidence("candidate log contains a failure marker")
    terminals = re.findall(
        rf"^[ \t]*FLU2DR-TERM[ \t]+OUTER-GATE=PASS[ \t]+"
        rf"[^\r\n]*\bKEFF=[ \t]*({NUMBER})"
        rf"[^\r\n]*$",
        text,
        flags=re.MULTILINE,
    )
    if len(terminals) != 1:
        raise InvalidEvidence(
            f"expected one strict outer terminal, found {len(terminals)}")
    source_markers = list(re.finditer(
        r"^[ \t]*>\|SPOD-FINAL-SOURCE-AUDIT[ \t]+1"
        r"[ \t]*\|>[0-9]+[ \t]*$",
        text,
        flags=re.MULTILINE,
    ))
    rates = list(re.finditer(
        rf"^SPORATE[ \t]+NU-FISSION-FRACTIONS[ \t]+"
        rf"({NUMBER})[ \t]+({NUMBER})[ \t]+({NUMBER})[ \t]*$",
        text,
        flags=re.MULTILINE,
    ))
    ends = list(re.finditer(
        rf"^[ \t]*>\|L4-ARM-END[ \t]+{expected_case_no}"
        rf"[ \t]*\|>[0-9]+[ \t]*$",
        text,
        flags=re.MULTILINE,
    ))
    if len(source_markers) != 1 or len(rates) != 1 or len(ends) != 1:
        raise InvalidEvidence(
            "candidate source/rate/end marker census mismatch")
    if not (source_markers[0].end() < rates[0].start() < ends[0].start()):
        raise InvalidEvidence("candidate source/rate/end markers are misordered")
    k = require_finite_positive(float(terminals[0]), "candidate log k")
    fractions = require_fraction_vector(
        [float(item) for item in rates[0].groups()],
        "candidate log fractions",
    )
    return k, fractions


def reactivity_difference_pcm(candidate: float, reference: float) -> float:
    return (1.0 / reference - 1.0 / candidate) * 1.0e5


def build_report(project_root: Path, selection_path: Path) -> dict[str, Any]:
    verify_protocol_bundle(selection_path)
    selected = read_selection(selection_path)

    candidate_root = project_root / selected["candidate_artifact"]
    candidate_manifest = candidate_root / "artifact_manifest.sha256"
    require_sha(
        candidate_manifest,
        selected["candidate_artifact_manifest_sha256"],
        "candidate artifact manifest",
    )
    candidate_artifact_members = verify_manifest(
        candidate_root, candidate_manifest)
    candidate_input_manifest = candidate_root / "input_manifest.sha256"
    require_sha(
        candidate_input_manifest,
        selected["candidate_input_manifest_sha256"],
        "candidate input manifest",
    )
    candidate_input_members = verify_manifest(
        candidate_root, candidate_input_manifest)
    candidate_summary_path = candidate_root / "summary.json"
    require_sha(
        candidate_summary_path,
        selected["candidate_summary_sha256"],
        "candidate summary",
    )
    candidate_summary = load_json(candidate_summary_path)
    verify_candidate_case(candidate_root / "cases.tsv", selected)

    case_id = selected["candidate_case"]
    if (candidate_summary.get("status") != "QUALIFIED-R1"
            or candidate_summary.get("fixed_rank") != 1
            or candidate_summary.get("rank_selection_performed") is not False
            or candidate_summary.get("all_arms_pass") is not True
            or candidate_summary.get("numerical_contraction_pass") is not True
            or candidate_summary.get("full_protocol_complete") is not True):
        raise InvalidEvidence("candidate Level-4 qualification mismatch")
    per_arm = candidate_summary.get("per_arm")
    if not isinstance(per_arm, dict) or case_id not in per_arm:
        raise InvalidEvidence("selected candidate arm is absent")
    arm = per_arm[case_id]
    if (not isinstance(arm, dict) or arm.get("passed") is not True
            or arm.get("terminal") != "PASS"
            or arm.get("actual_rank") != [1, 1]
            or arm.get("actual_snapshot_count") != 3
            or arm.get("equation_pass") is not True
            or arm.get("raw_positivity_pass") is not True
            or arm.get("nonpositive") != 0):
        raise InvalidEvidence("selected candidate arm contract mismatch")
    candidate_k = require_finite_positive(arm.get("k"), "candidate k")
    candidate_fractions = require_fraction_vector(
        arm.get("fission_fractions"), "candidate fractions")

    candidate_log_path = candidate_root / "arms" / case_id / "arm.log"
    log_k, log_fractions = parse_candidate_log(
        candidate_log_path.read_text(errors="strict"))
    if log_k != candidate_k or log_fractions != candidate_fractions:
        raise InvalidEvidence("candidate log and summary disagree")

    reference_root = project_root / selected["reference_artifact"]
    reference_manifest = reference_root / "artifact_manifest.sha256"
    require_sha(
        reference_manifest,
        selected["reference_artifact_manifest_sha256"],
        "reference artifact manifest",
    )
    reference_artifact_members = verify_manifest(
        reference_root, reference_manifest)
    reference_input_manifest = reference_root / "input_manifest.sha256"
    require_sha(
        reference_input_manifest,
        selected["reference_input_manifest_sha256"],
        "reference input manifest",
    )
    reference_input_members = verify_manifest(
        reference_root, reference_input_manifest)
    reference_summary_path = reference_root / "level4_summary.json"
    require_sha(
        reference_summary_path,
        selected["reference_summary_sha256"],
        "reference summary",
    )
    reference_summary = load_json(reference_summary_path)
    statepoint_path = reference_root / "statepoint.200.h5"
    require_sha(
        statepoint_path,
        selected["reference_statepoint_sha256"],
        "frozen OpenMC statepoint",
    )

    reference_gates = reference_summary.get("validation_gates")
    if (reference_summary.get("status") != "PASS"
            or reference_summary.get("all_validation_gates_passed") is not True
            or not isinstance(reference_gates, dict)
            or any(reference_gates.get(key) is not True for key in (
                "frozen_openmc_protocol_passed",
                "transfer_audit_passed",
                "openmc_statistics_passed",
                "rank1_reactivity_acceptance_passed",
            ))):
        raise InvalidEvidence("frozen OpenMC reference report is not passing")
    reference = reference_summary.get("openmc_reference")
    if not isinstance(reference, dict):
        raise InvalidEvidence("OpenMC reference payload missing")
    reference_k = require_finite_positive(reference.get("keff"), "OpenMC k")
    reference_sigma_k = require_finite_positive(
        reference.get("keff_standard_deviation"), "OpenMC sigma k")
    reference_fractions = require_fraction_vector(
        reference.get("floor_nu_fission_fractions"),
        "OpenMC fractions",
    )

    sigma_pcm = reference_sigma_k / reference_k**2 * 1.0e5
    stored_sigma_pcm = require_finite_positive(
        reference.get("reactivity_sigma_pcm"), "stored OpenMC sigma pcm")
    if sigma_pcm != stored_sigma_pcm:
        raise InvalidEvidence("OpenMC sigma arithmetic does not close")
    delta_pcm = reactivity_difference_pcm(candidate_k, reference_k)
    base_gate = float(selected["reactivity_base_gate_pcm"])
    multiplier = float(selected["monte_carlo_multiplier"])
    maximum_sigma = float(selected["maximum_openmc_sigma_pcm"])
    evaluated_limit = base_gate + multiplier * sigma_pcm
    statistics_pass = sigma_pcm <= maximum_sigma
    reactivity_pass = abs(delta_pcm) <= evaluated_limit

    fraction_difference = [
        candidate - reference_value
        for candidate, reference_value
        in zip(candidate_fractions, reference_fractions)
    ]
    fraction_relative_difference = [
        difference / reference_value
        for difference, reference_value
        in zip(fraction_difference, reference_fractions)
    ]

    passed = statistics_pass and reactivity_pass
    return {
        "format": "spot-level5a-selected-archived-reference-v1",
        "status": "PASS-L5A" if passed else "FAIL-L5A",
        "comparison_class": (
            "leakage-controlled evaluation following a Level-4 execution "
            "computationally isolated from OpenMC files; not newly blind"
        ),
        "method": {
            "name": "one-shot Galerkin-SPOD",
            "online_radial_transport": False,
            "axial_to_radial_feedback": False,
            "relaxation": False,
            "empirical_model_parameters": False,
        },
        "candidate": {
            "artifact": selected["candidate_artifact"],
            "case": case_id,
            "snapshot_set": selected["candidate_snapshot_set"],
            "snapshot_count": int(selected["candidate_snapshot_count"]),
            "rank": int(selected["candidate_rank"]),
            "cells_per_macro_layer": int(
                selected["candidate_cells_per_macro_layer"]),
            "sn_order": int(selected["candidate_sn_order"]),
            "axial_epsilon": float(selected["candidate_axial_epsilon"]),
            "keff": candidate_k,
            "floor_nu_fission_fractions": candidate_fractions,
        },
        "openmc_reference": {
            "artifact": selected["reference_artifact"],
            "keff": reference_k,
            "keff_standard_deviation": reference_sigma_k,
            "reactivity_sigma_pcm": sigma_pcm,
            "floor_nu_fission_fractions": reference_fractions,
        },
        "candidate_minus_openmc": {
            "reactivity_pcm": delta_pcm,
            "floor_fraction": fraction_difference,
            "floor_fraction_relative": fraction_relative_difference,
            "maximum_floor_fraction_absolute_difference": max(
                abs(value) for value in fraction_difference),
            "maximum_floor_fraction_relative_difference": max(
                abs(value) for value in fraction_relative_difference),
        },
        "validation_gates": {
            "provenance_passed": True,
            "level4_qualified_r1_passed": True,
            "frozen_openmc_reference_passed": True,
            "openmc_statistics_passed": statistics_pass,
            "reactivity_acceptance_passed": reactivity_pass,
        },
        "reactivity_validation_acceptance": {
            "inherited_base_limit_pcm": base_gate,
            "inherited_monte_carlo_multiplier": multiplier,
            "evaluated_limit_pcm": evaluated_limit,
            "role": (
                "validation decision rule only; not a SPOD coefficient, "
                "solver control, calibration parameter or correction"
            ),
        },
        "shape_observable_role": (
            "reported diagnostic; no post-hoc acceptance threshold"
        ),
        "scope": {
            "geometry_and_tested_states_only": True,
            "complete_multigroup_flux_validated": False,
            "statistical_leakage_validated": False,
            "universal_rank1_claim": False,
        },
        "provenance": {
            "candidate_artifact_manifest_members":
                candidate_artifact_members,
            "candidate_input_manifest_members": candidate_input_members,
            "reference_artifact_manifest_members":
                reference_artifact_members,
            "reference_input_manifest_members": reference_input_members,
            "candidate_artifact_manifest_sha256":
                selected["candidate_artifact_manifest_sha256"],
            "reference_artifact_manifest_sha256":
                selected["reference_artifact_manifest_sha256"],
            "reference_statepoint_sha256":
                selected["reference_statepoint_sha256"],
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
    )
    parser.add_argument(
        "--selection",
        type=Path,
        default=Path(__file__).resolve().with_name("selection.tsv"),
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    try:
        report = build_report(
            args.project_root.resolve(), args.selection.resolve())
    except InvalidEvidence as exc:
        raise SystemExit(f"LEVEL5A INVALID: {exc}") from exc

    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.write_text(rendered)
    print(
        f"LEVEL5A {report['status']}: "
        f"SPOD k={report['candidate']['keff']:.12f}; "
        f"OpenMC k={report['openmc_reference']['keff']:.12f} +/- "
        f"{report['openmc_reference']['keff_standard_deviation']:.12f}; "
        f"delta-rho="
        f"{report['candidate_minus_openmc']['reactivity_pcm']:.3f} pcm; "
        f"limit="
        f"{report['reactivity_validation_acceptance']['evaluated_limit_pcm']:.3f} "
        "pcm"
    )


if __name__ == "__main__":
    main()
