"""Validate historical scientific evidence through the current read-only binding.

The caller must first run ``preflight_a1b2a3_local.check_manifest``. This module
rechecks the small evidence files and current identities; it never executes a
Host, solver or subprocess, and never translates pins inside sealed JSON.
New-Host source review, environment, dynamic resources and execution admission
belong to the owning Host, not to this historical-evidence result.
"""

from __future__ import annotations

import json
from pathlib import Path
import re

import preflight_a1b2a3_local as pf


PACK_ROOT_SCHEMA = "ROOT_CURRENT_A1_B2_A3_COMPLETE18_PACK_READONLY_FD_REPORT_V1"
PACK_ROOT_STATUS = "PASS_ACTUAL_A1_B2_A3_COMPLETE18_PACK_ONLY_NATIVE0_INDEPENDENT_READBACK0"
PACK_POST_SCHEMA = "A1_B2_A3_COMPLETE18_PACK_FD_ACTUAL_METADATA_POSTVERIFY_V1"
PACK_POST_STATUS = "PASS_ACTUAL_A1_B2_A3_COMPLETE18_PACK_ROOT0_CHILD0_ROOT_SCIENTIFIC_READBACK_RECORDED_METADATA_ONLY"
FIELDS = ("TRACK", "MICROLIB2", "SYSTEM", "FLUX", "RCONTRACT", "BOOT_BIND")
NEGATIVE_QUALIFICATIONS = (
    "GLOBAL_or_PROJECT_produced", "all_transitive_inputs_recertified",
    "new_B_formal13_compatible", "online_BOOT_qualified", "physics_qualified",
    "AAA_qualified", "ABA_admitted", "goal_complete",
)
FAILED_SUMMARY_REL = Path(
    "validation/artifacts/axial-material-current-A1-B2-A3-small-axial-engineering-context-20261016-v1/"
    "Root_actual_current_B_small_axial_engineering_context_summary.json"
)
FAILED_SUMMARY_SHA = "47cd609b836be7903bd23384f04e78cd6b5e4d9242380de5ae210bcf79ed39d7"


def _same(left, right, message):
    pf.need(pf.same_json(left, right), message)


def _zero(value, message):
    pf.need(type(value) is int and value == 0, message)


def _genuine(value, key, historical_pin, output_key):
    """Keep the original receipt's historical pin; bind its bytes separately."""
    pf.need(value["observed_closed"] is True, "historical tool session is not closed")
    _zero(value["original_integer_exit_code"], "historical top-level exit is not integer zero")
    tool = value[key]
    _zero(tool["exit_code"], "historical tool exit is not integer zero")
    pf.need(tool.get("session_id") is None, "historical tool is still a yielded session")
    output = tool["output"]
    pf.need(isinstance(output, str) and output.strip(), "historical tool output is missing")
    try:
        terminal = json.loads(output.strip().splitlines()[-1])
    except (ValueError, IndexError) as error:
        raise pf.Refusal("historical tool final line is not receipt JSON") from error
    pf.need(isinstance(terminal, dict) and output_key in terminal,
            "historical tool output has no expected artifact pin")
    _same(terminal[output_key], historical_pin, "historical tool output binds a different artifact")


def _tree_shape(tree):
    pf.need(set(tree) == {"sha256", "leaves", "bytes", "directories", "list_items"},
            "historical complete-tree proof schema changed")
    pf.need(isinstance(tree["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", tree["sha256"]),
            "historical tree digest is invalid")
    for key in ("leaves", "bytes", "directories", "list_items"):
        pf.need(type(tree[key]) is int and tree[key] >= 0, "invalid historical tree count")
    pf.need(tree["directories"] > 0 and tree["leaves"] > 0, "empty historical scientific proof")


def validate_evidence(bindings, historical_plan):
    """Return evidence facts only, after the caller's full current preflight.

    Large scientific files are not rehashed here. Their mapped SHA/current7 were
    checked by the caller; all identities touched here are rechecked at closure.
    """
    pf.need(bindings["schema"] == pf.SCHEMA, "wrong current binding schema")
    _same(bindings["execution"], pf.NO_EXECUTION, "preflight execution qualifications changed")
    pf.need(bindings["historical_reports_rewritten"] is False, "rewritten history is not evidence")
    plan_pin = bindings["historical_plan"]
    pf.need(plan_pin["sha256"] == pf.PLAN_SHA and
            Path(plan_pin["path"]) == pf.ROOT / pf.SOURCE_REL / "PLAN.json",
            "wrong frozen small-context PLAN")
    _same(pf.read_json(plan_pin), historical_plan, "supplied PLAN differs from its current pinned bytes")
    plan = historical_plan
    pf.validate_policy(plan)
    _same(plan["original_caps"], pf.CAPS, "original resource declarations changed")
    pf.need(plan["schema"] == "CURRENT_A1_B2_A3_SMALL_B_AXIAL_ENGINEERING_CONTEXT_PLAN_V1" and
            plan["actual_PACK_Root0_and_independent_post0_closed"] is True and
            type(plan["bounded_new_output_reservation_bytes"]) is int and
            plan["bounded_new_output_reservation_bytes"] == 128 * 2**20 and
            type(plan["bounded_own_Source_metadata_receipts_bytes"]) is int and
            plan["bounded_own_Source_metadata_receipts_bytes"] == 8 * 2**20,
            "historical small-context admission scope or reservation changed")

    history = bindings["history"]
    by_old = {row["historical_path"]: row for row in history}
    pf.need(len(by_old) == len(history), "duplicate current historical-path binding")
    expected_roles = pf.collect_roles(plan)
    pf.need(list(by_old) == list(expected_roles), "historical PLAN dependency inventory changed")
    for old, row in by_old.items():
        _same(row["historical_references"], expected_roles[old], "historical PF reference rewritten")
    touched = {plan_pin["path"]: plan_pin}

    def current(old_pin):
        pf.need(isinstance(old_pin, dict) and "path" in old_pin and "sha256" in old_pin,
                "evidence requires a historical content pin")
        row = by_old.get(old_pin["path"])
        pf.need(row is not None and row["current"] is not None and row["binding_kind"] in
                ("relocated_identical_bytes", "original_source_recovered", "unchanged_system_path"),
                "historical evidence has no identical-byte current binding")
        pf.need(any(pf.same_json(ref["pin"], old_pin) for ref in row["historical_references"]),
                "historical evidence pin is not an original PLAN role")
        pin = row["current"]
        pf.need(pin["path"] == row["current_path"] and pin["sha256"] == old_pin["sha256"],
                "current evidence content differs from historical pin")
        if "size_bytes" in old_pin:
            pf.need(type(old_pin["size_bytes"]) is int and pin["size_bytes"] == old_pin["size_bytes"],
                    "current evidence length differs")
        path = Path(pin["path"])
        pf.no_symlinks(path)
        _same(pf.identity(path.lstat()), pin["identity"], "current evidence identity changed")
        if pin["path"] in touched:
            _same(touched[pin["path"]], pin, "conflicting current evidence pins")
        touched[pin["path"]] = pin
        return pin

    def read_role(role):
        return pf.read_json(current(plan[role]))

    four_roles = ("PACK_Root_report_pin", "PACK_Root_tools_pin", "PACK_actual_post_pin", "PACK_actual_post_tools_pin")
    four = [plan[role] for role in four_roles]
    pf.need(all(isinstance(pin, dict) for pin in four), "PACK four closure pins must exist")
    root, root_tools, post, post_tools = (read_role(role) for role in four_roles)
    _genuine(root_tools, "actual_terminal_return", four[0], "report_pin")
    _genuine(post_tools, "actual_review_return", four[2], "review_pin")
    pf.need(root["schema"] == PACK_ROOT_SCHEMA and root["status"] == PACK_ROOT_STATUS and
            root["failure"] is None and root["final_report_resource_check_passed"] is True,
            "historical PACK Root was not closed successfully")
    pf.need(post["schema"] == PACK_POST_SCHEMA and post["status"] == PACK_POST_STATUS and
            post["metadata_only"] is True and post["failure"] is None and
            post["Root_recorded_full18_and_three_RCON_and_strict_plane_readback_verified"] is True and
            post["actual_final_report_resource_check_passed"] is True,
            "historical PACK independent post was not closed successfully")
    _same(post["actual_Host_report_pin"], four[0], "post names a different Root report")
    _same(post["actual_Root_tools_pin"], four[1], "post names different Root tool evidence")
    _zero(post["actual_Root_integer_exit_code"], "historical Root exit is not integer zero")
    _zero(post["actual_child_integer_exit_code"], "historical child exit is not integer zero")
    # The frozen PLAN predates the explicit transitive-recertification field;
    # both actual closure reports contain it and must keep it false.
    plan_negative = tuple(key for key in NEGATIVE_QUALIFICATIONS
                          if key != "all_transitive_inputs_recertified")
    pf.need(all(plan[key] is False for key in plan_negative),
            "historical PLAN illegally promotes engineering or physics qualifications")
    for report in (root, post):
        pf.need(all(report[key] is False for key in NEGATIVE_QUALIFICATIONS),
                "historical evidence illegally promotes engineering or physics qualifications")

    for key, proof_key in (("PACK_full_pin", "actual_complete_PACK_pin"),
                           ("ordered_three_plane_RCON_pins", "actual_ordered_three_RCON_pins")):
        _same(plan[key], root[proof_key], "Root PACK/RCON pins differ from original PLAN")
        _same(plan[key], post[proof_key], "post PACK/RCON pins differ from original PLAN")
    scientific_inputs = [current(plan["PACK_full_pin"])] + [current(pin) for pin in plan["ordered_three_plane_RCON_pins"]]
    _same(scientific_inputs, [row["pin"] for row in bindings["inputs"]["readonly_fd_inputs"]]
          + [bindings["inputs"]["plane3_rcon"]], "current PACK/RCON execution roles differ")
    proof_names = ("actual_independent_complete18_tree_proofs", "actual_independent_three_RCON_tree_proofs",
                   "actual_independent_strict_plane_case_epoch_type4_keff_proofs")
    for name in proof_names:
        _same(root[name], post[name], "Root/post scientific proof arrays differ")
    trees, rcons, planes = (post[name] for name in proof_names)
    _same([(row["plane"], row["field"]) for row in trees],
          [(p, field) for p in (1, 2, 3) for field in FIELDS], "complete18 proof order/coverage changed")
    for row in trees:
        _tree_shape(row["complete_tree"])
    _same([row["plane"] for row in rcons], [1, 2, 3], "three-RCON proof order changed")
    for row in rcons:
        _tree_shape(row["complete_RCON_tree"])
    pf.need(len(planes) == 3, "strict plane proof count changed")
    for proof, producer in zip(planes, plan["producers"]):
        _same({key: proof[key] for key in ("plane", "material", "expected_case")},
              {key: producer[key] for key in ("plane", "material", "expected_case")}, "strict plane case mapping changed")
        _same([proof[key] for key in ("epoch", "groups", "unknowns", "verified_full_type4_group_records")],
              [0, 370, 14, 1110], "strict native plane dimensions/types changed")
        pf.need(proof["native64_seal64_equal"] is True and proof["native32_mirror_equal"] is True and
                re.fullmatch(r"[0-9a-f]{16}", proof["native_keff64_raw_bytes"]) is not None,
                "strict native keff proof changed")
    _same(root["actual_stage_records"], post["actual_stage_records"], "historical stage records differ")
    _same(root["actual_watchdog"], post["actual_watchdog"], "historical watchdog records differ")
    stages, watch = root["actual_stage_records"], root["actual_watchdog"]
    pf.need(type(root["actual_production_child_count"]) is int and root["actual_production_child_count"] == 1 and
            len(stages) == 1 and stages[0]["status"] == "PASS" and
            stages[0]["label"] == "pack/produce_complete18_PACK_only", "historical PACK stage count/status changed")
    _zero(watch["returncode"], "historical watchdog child exit is not integer zero")
    _same(stages[0]["command"], watch["command"], "historical stage/watchdog command mismatch")
    pf.need(watch["limit_failure"] is None and watch["own_child_only"] is True and
            watch["liveness_group_cleanup"] is True and watch["rss_cap_mib"] == 512 and
            0 <= watch["sampled_peak_rss_mib"] < 512 and
            0 < watch["elapsed_seconds"] < watch["wall_cap_seconds"] <= 600,
            "historical PACK resource/cleanup qualification changed")

    roots = plan["complete_joint_roots"]
    _same(roots, root["complete_joint_roots"] + [plan["planned_actual_output_root"]],
          "original complete87 resource roots were dropped/replaced")
    pf.need(len(roots) == len(set(roots)) == 87 and all(Path(p).is_absolute() and ".." not in Path(p).parts for p in roots)
            and not any(a != b and Path(a).is_relative_to(Path(b)) for a in roots for b in roots),
            "original complete87 roots overlap or are invalid")

    formal = read_role("formal_prepared_current_epoch_full_pin")
    deck = read_role("formal_deck_inputs_current_epoch_full_pin")
    spec = read_role("formal_case_spec_current_epoch_full_pin")
    for config in (formal["production_config"], deck["config"], plan["production_config"]):
        _same(config, pf.CONFIG, "formal/frozen production configuration changed")
    pf.need(deck["shared_basis_required"] is True and spec["basis"]["fixed_once_for_both_cases"] is True,
            "fixed shared basis requirement changed")
    _same(deck["training_slots"], ["A", "B", "A"], "formal deck training slots changed")
    _same(spec["basis"]["training_slots"], ["A", "B", "A"], "formal case training slots changed")
    _same(spec["basis"]["requested_rank"], 1, "formal basis rank changed")
    pf.need(plan["old_allA_basis_or_context_reused"] is False and
            plan["small_tools_current_epoch_EOF_proof_not_yet_executed"] is True,
            "historical future small-tool/input declarations were promoted")
    _same(formal["runtime_sources"], plan["small_tool_SHA_authority"], "formal original code/runtime SHA authority changed")
    for pin in formal["runtime_sources"].values():
        current(pin)
    for name in ("white_tracking", "make_route_contract"):
        pin = plan["small_tool_saved_SHA_and_current7_candidate_roles"][name]
        _same({key: pin[key] for key in ("path", "sha256")}, formal["runtime_sources"][name],
              "historical small-tool source authority differs")
        current(pin)
    source_roles = [key for key in plan if key.startswith("original_") and key.endswith("Source_pin")]
    for key in source_roles:
        current(plan[key])
    for pin in plan["complete_source_file_pins"] + plan["old_code_Source_reference_full_pins"]:
        current(pin)

    # The earlier engineering failure is immutable and must not inherit this PASS.
    failed_pin = pf.stable_pin(pf.ROOT / FAILED_SUMMARY_REL)
    pf.need(failed_pin["sha256"] == FAILED_SUMMARY_SHA, "original engineering failure report changed")
    failed = pf.read_json(failed_pin)
    pf.need(failed["status"] == "FAILED_CURRENT_B_SMALL_AXIAL_ENGINEERING_CONTEXT_NO_RETRY" and
            failed["failure"] == "Refusal('host marker missing: ROUTE CONTRACT SEALED:')",
            "original engineering failure was promoted or changed")
    _same(failed["source_pin"], plan["host_source_pin"], "original failed Host source pin changed")
    pf.need(failed["plan_pin"]["sha256"] == pf.PLAN_SHA, "original failed Host PLAN changed")
    _same(failed["actual_child_integer_exit_codes"], [0, 0, 0, 0], "original four child exits changed")
    _same([row["status"] for row in failed["original_stage_records"]],
          ["PASS", "PASS", "PASS", "FAILED"], "original failed stage status changed")
    pf.need(all(failed[key] is False for key in NEGATIVE_QUALIFICATIONS), "failed Host inherited qualifications")
    touched[failed_pin["path"]] = failed_pin
    for pin in touched.values():
        path = Path(pin["path"])
        pf.no_symlinks(path)
        _same(pf.identity(path.lstat()), pin["identity"], "evidence changed before validation closure")

    return {
        "schema": "A1B2A3_LOCAL_HISTORICAL_EVIDENCE_ADMISSION_V1",
        "status": "PASS_HISTORICAL_EVIDENCE_THROUGH_CURRENT_BINDINGS_ONLY",
        "scope": "Historical PACK closures and formal scientific inputs only. The caller must separately validate the new Host/PLAN/source peer review, current runtime/environment and dynamic resources. No old Host PASS, native readback or physics qualification is inherited.",
        "current_four_PACK_closure_pins": [current(pin) for pin in four],
        "current_PACK_and_three_RCON_pins": scientific_inputs,
        "historical_complete18_proofs_preserved": True,
        "historical_three_RCON_and_strict_plane_proofs_preserved": True,
        "formal_shared_basis_and_original_math_configuration_preserved": True,
        "original_complete87_roots_preserved": roots,
        "new_execution_root_extension_checked_here": False,
        "original_failed_engineering_report_pin": failed_pin,
        "original_failed_engineering_status_preserved": failed["status"],
        "current_evidence_file_pins": list(touched.values()),
        "new_source_peer_review_validated_here": False,
        "native_executed": False,
        "production_execution_admitted": False,
        "physics_qualified": False,
        "historical_reports_rewritten": False,
    }
