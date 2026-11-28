#!/usr/bin/env python3
"""No-Dragon tests for the frozen rank-trajectory static contract."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import check_self_consistent_rank_trajectory as target


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CHECKER = HERE / "check_self_consistent_rank_trajectory.py"
PROTOCOL = HERE / "self_consistent_rank_trajectory_protocol.md"
PROTOCOL_LOCK = HERE / "self_consistent_rank_trajectory_protocol.sha256"
DECK = HERE / "self_consistent_rank_trajectory.x2m"
SPOT_REF_FS = ROOT / "data" / "SpotRefFS.c2m"
SPOT_PLANE_FS = ROOT / "data" / "SpotPlaneFS.c2m"


def read_ascii(path: Path) -> str:
    return path.read_bytes().decode("ascii")


def write_ascii(path: Path, text: str) -> Path:
    path.write_bytes(text.encode("ascii"))
    return path


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise AssertionError(
            f"test fixture expected one occurrence of {old!r}, "
            f"found {text.count(old)}"
        )
    return text.replace(old, new, 1)


def remove_once(text: str, old: str) -> str:
    return replace_once(text, old, "")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class StaticTrajectoryContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.protocol_text = read_ascii(PROTOCOL)
        cls.lock_text = read_ascii(PROTOCOL_LOCK)
        cls.deck_text = read_ascii(DECK)
        cls.rank2_text = replace_once(
            cls.deck_text, target.CONTROL_LITERAL, target.TREATMENT_LITERAL
        )
        cls.ref_text = read_ascii(SPOT_REF_FS)
        cls.plane_text = read_ascii(SPOT_PLANE_FS)

    def make_args(self, root: Path) -> argparse.Namespace:
        protocol = write_ascii(root / "protocol.md", self.protocol_text)
        protocol_lock = write_ascii(root / "protocol.sha256", self.lock_text)
        deck = write_ascii(root / "template.x2m", self.deck_text)
        rank1 = write_ascii(root / "rank1.x2m", self.deck_text)
        rank2 = write_ascii(root / "rank2.x2m", self.rank2_text)
        ref = write_ascii(root / "SpotRefFS.c2m", self.ref_text)
        plane = write_ascii(root / "SpotPlaneFS.c2m", self.plane_text)
        return argparse.Namespace(
            static_only=True,
            protocol=protocol,
            protocol_lock=protocol_lock,
            deck=deck,
            rank1_deck=rank1,
            rank2_deck=rank2,
            spot_ref_fs=ref,
            spot_plane_fs=plane,
        )

    def assert_main_rejected(self, root: Path, text: str) -> None:
        path = write_ascii(root / "bad-main.x2m", text)
        with self.assertRaises(AssertionError):
            target.main_deck_contract(path, expected_rank=1)

    def assert_ref_rejected(self, root: Path, text: str) -> None:
        path = write_ascii(root / "bad-SpotRefFS.c2m", text)
        with self.assertRaises(AssertionError):
            target.spot_ref_fs_contract(path)

    def assert_plane_rejected(self, root: Path, text: str) -> None:
        path = write_ascii(root / "bad-SpotPlaneFS.c2m", text)
        with self.assertRaises(AssertionError):
            target.spot_plane_fs_contract(path)

    def test_complete_static_contract_passes_without_modifying_inputs(self) -> None:
        frozen = (PROTOCOL, PROTOCOL_LOCK, DECK, SPOT_REF_FS, SPOT_PLANE_FS)
        before = tuple(sha256(path) for path in frozen)
        with tempfile.TemporaryDirectory(prefix="spot-rank-static-") as temporary:
            target.static_contract(self.make_args(Path(temporary)))
        self.assertEqual(before, tuple(sha256(path) for path in frozen))

    def test_cli_static_only_passes_and_rejects_incomplete_modes(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-rank-cli-") as temporary:
            args = self.make_args(Path(temporary))
            command = [
                sys.executable,
                "-B",
                str(CHECKER),
                "--static-only",
                "--protocol",
                str(args.protocol),
                "--protocol-lock",
                str(args.protocol_lock),
                "--deck",
                str(args.deck),
                "--rank1-deck",
                str(args.rank1_deck),
                "--rank2-deck",
                str(args.rank2_deck),
                "--spot-ref-fs",
                str(args.spot_ref_fs),
                "--spot-plane-fs",
                str(args.spot_plane_fs),
            ]
            environment = dict(os.environ)
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
            completed = subprocess.run(
                command,
                check=False,
                capture_output=True,
                text=True,
                env=environment,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(
                completed.stdout,
                "SELF-CONSISTENT-RANK-TRAJECTORY-STATIC PASS\n",
            )
            self.assertEqual(completed.stderr, "")

            no_mode = subprocess.run(
                [sys.executable, "-B", str(CHECKER)],
                check=False,
                capture_output=True,
                text=True,
                env=environment,
            )
            self.assertNotEqual(no_mode.returncode, 0)
            self.assertIn("only --static-only is implemented", no_mode.stderr)

            missing = subprocess.run(
                [sys.executable, "-B", str(CHECKER), "--static-only"],
                check=False,
                capture_output=True,
                text=True,
                env=environment,
            )
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn("missing --static-only arguments", missing.stderr)

    def test_protocol_and_lock_are_both_frozen(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-rank-protocol-") as temporary:
            root = Path(temporary)
            protocol = write_ascii(root / "protocol.md", self.protocol_text)
            lock = write_ascii(root / "protocol.sha256", self.lock_text)
            target.protocol_contract(protocol, lock)

            write_ascii(protocol, self.protocol_text[:-1] + " \n")
            with self.assertRaisesRegex(AssertionError, "protocol hash differs"):
                target.protocol_contract(protocol, lock)

            write_ascii(protocol, self.protocol_text)
            write_ascii(lock, self.lock_text + "\n")
            with self.assertRaisesRegex(AssertionError, "lock grammar"):
                target.protocol_contract(protocol, lock)

    def test_rank2_is_exactly_the_single_literal_derivation(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-rank-pair-") as temporary:
            root = Path(temporary)
            template = write_ascii(root / "template.x2m", self.deck_text)
            rank1 = write_ascii(root / "rank1.x2m", self.deck_text)
            rank2 = write_ascii(root / "rank2.x2m", self.rank2_text)
            target.rank_pair_contract(template, rank1, rank2)

            write_ascii(rank2, self.rank2_text + "* extra byte is not permitted\n")
            with self.assertRaisesRegex(AssertionError, "more than the one rank literal"):
                target.rank_pair_contract(template, rank1, rank2)

            write_ascii(rank2, self.rank2_text)
            write_ascii(rank1, self.deck_text.replace("rank trajectory", "rank  trajectory", 1))
            with self.assertRaisesRegex(AssertionError, "rank-1 deck is not byte-identical"):
                target.rank_pair_contract(template, rank1, rank2)

    def test_both_spod_sites_use_the_only_rank_control(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-rank-control-") as temporary:
            root = Path(temporary)
            self.assertEqual(self.rank2_text.count("SPOD <<spod_rank>>"), 2)
            literal_spod = self.rank2_text.replace(
                "SPOD <<spod_rank>>", "SPOD 2", 1
            )
            path = write_ascii(root / "literal-spod.x2m", literal_spod)
            with self.assertRaises(AssertionError):
                target.main_deck_contract(path, expected_rank=2)

            extra_control = replace_once(
                self.deck_text,
                "REAL solver_eps := 5.0E-7 ;",
                "INTEGER radial_rank := 1 ;\nREAL solver_eps := 5.0E-7 ;",
            )
            path = write_ascii(root / "extra-rank.x2m", extra_control)
            with self.assertRaises(AssertionError):
                target.main_deck_contract(path, expected_rank=1)

    def test_cle_identifier_limit_covers_every_executable_source(self) -> None:
        sources = (
            (self.deck_text, "trajectory deck"),
            (self.ref_text, "SpotRefFS procedure"),
            (self.plane_text, "SpotPlaneFS procedure"),
        )
        for text, label in sources:
            with self.subTest(label=label):
                target.cle_source_grammar_contract(text, label)

        too_long = replace_once(
            self.deck_text,
            "REAL solver_eps := 5.0E-7 ;",
            "INTEGER too_long_name := 1 ;\nREAL solver_eps := 5.0E-7 ;",
        )
        with tempfile.TemporaryDirectory(prefix="spot-cle-word-") as temporary:
            root = Path(temporary)
            path = write_ascii(root / "too-long.x2m", too_long)
            with self.assertRaisesRegex(AssertionError, r"too_long_name \(13\)"):
                target.main_deck_contract(path, expected_rank=1)

            too_long_ref = replace_once(
                self.ref_text,
                "REAL keff flu_eps fs_l2 fs_rbal ;",
                "INTEGER too_long_name ;\nREAL keff flu_eps fs_l2 fs_rbal ;",
            )
            ref_path = write_ascii(root / "too-long-SpotRefFS.c2m", too_long_ref)
            with self.assertRaisesRegex(AssertionError, r"too_long_name \(13\)"):
                target.spot_ref_fs_contract(ref_path)

            too_long_plane = replace_once(
                self.plane_text,
                "REAL keff flu_eps ;",
                "INTEGER too_long_name ;\nREAL keff flu_eps ;",
            )
            plane_path = write_ascii(
                root / "too-long-SpotPlaneFS.c2m", too_long_plane
            )
            with self.assertRaisesRegex(AssertionError, r"too_long_name \(13\)"):
                target.spot_plane_fs_contract(plane_path)

        old_invalid_name = self.deck_text.replace("spod_rank", "selected_rank")
        with self.assertRaisesRegex(AssertionError, r"selected_rank \(13\)"):
            target.cle_identifier_length_contract(
                old_invalid_name, "revision-5 mutation"
            )

        comment_and_string_only = (
            "* selected_rank is comment text\n"
            "ECHO \"selected_rank is quoted text\" ; ! too_long_name\n"
            "INTEGER twelve_chars := 1 ;\n"
        )
        target.cle_identifier_length_contract(
            comment_and_string_only, "comment/string fixture"
        )

        with self.assertRaisesRegex(AssertionError, "indented CLE-2000"):
            target.cle_source_grammar_contract(
                "  * not a column-one comment\nINTEGER short_name := 1 ;\n",
                "indented-comment fixture",
            )
        with self.assertRaisesRegex(AssertionError, "beyond 120 columns"):
            target.cle_source_grammar_contract(
                'ECHO "' + "x" * 115 + '" ;\n', "long-record fixture"
            )
        with self.assertRaisesRegex(AssertionError, "nonprinting"):
            target.cle_source_grammar_contract(
                "INTEGER\tshort_name := 1 ;\n", "tab fixture"
            )

    def test_seed_bindings_and_file_roles_cannot_drift(self) -> None:
        mutations = {
            "wrong seed item": replace_once(
                self.deck_text,
                "SNAP := RECOVER: SNAP_SEED :: ITEM 1 ;",
                "SNAP := RECOVER: SNAP_SEED :: ITEM 2 ;",
            ),
            "wrong track item": replace_once(
                self.deck_text,
                "TRACK := RECOVER: SNAP :: ITEM 3 ;",
                "TRACK := RECOVER: SNAP :: ITEM 2 ;",
            ),
            "aliased output path": replace_once(
                self.deck_text,
                "./state9_complete.xsm",
                "./trajectory_trace.xsm",
            ),
            "seed write": replace_once(
                self.deck_text,
                "SNAP := RECOVER: SNAP_SEED :: ITEM 1 ;",
                "SNAP_SEED := BACKUP: SNAP :: LIST 1 ITEM 1 ;",
            ),
        }
        with tempfile.TemporaryDirectory(prefix="spot-rank-seed-") as temporary:
            root = Path(temporary)
            for label, mutation in mutations.items():
                with self.subTest(label=label):
                    self.assert_main_rejected(root, mutation)

    def test_fixed_x0_through_x9_window_has_no_early_stop(self) -> None:
        early_stop = replace_once(
            self.deck_text,
            "  EVALUATE iter := iter 1 + ;",
            "  IF res_rho solver_eps < THEN\n"
            "    EVALUATE iter := max_returns ;\n"
            "  ENDIF ;\n"
            "  EVALUATE iter := iter 1 + ;",
        )
        mutations = {
            "ten returns": replace_once(
                self.deck_text,
                "INTEGER iter max_returns := 0 9 ;",
                "INTEGER iter max_returns := 0 10 ;",
            ),
            "two-step increment": replace_once(
                self.deck_text,
                "EVALUATE iter := iter 1 + ;",
                "EVALUATE iter := iter 2 + ;",
            ),
            "residual early stop": early_stop,
            "break": replace_once(
                self.deck_text,
                "  ECHO \"LEVEL5-TRAJECTORY-STATE-BEGIN\" iter ;",
                "  ECHO \"LEVEL5-TRAJECTORY-STATE-BEGIN\" iter ;\n  BREAK ;",
            ),
        }
        with tempfile.TemporaryDirectory(prefix="spot-rank-window-") as temporary:
            root = Path(temporary)
            for label, mutation in mutations.items():
                with self.subTest(label=label):
                    self.assert_main_rejected(root, mutation)

    def test_direct_map_has_no_relaxation_or_online_radial_solve(self) -> None:
        self.assertEqual(
            self.deck_text.count(
                "SPOLEAK: SNAP AXFLUX TRACK_AX :: >>leak_error<< ;"
            ),
            2,
        )
        weighted_return = self.deck_text.replace(
            "SPOLEAK: SNAP AXFLUX TRACK_AX :: >>leak_error<< ;",
            "SPOLEAK: SNAP AXFLUX TRACK_AX :: 0.5 >>leak_error<< ;",
            1,
        )
        self.assertEqual(
            self.deck_text.count(
                "EDIT -3 TYPE K B1 SIGS EXTE 500 <<solver_eps>>"
            ),
            2,
        )
        radial_type_s = self.deck_text.replace(
            "EDIT -3 TYPE K B1 SIGS EXTE 500 <<solver_eps>>",
            "EDIT -3 TYPE S EXTE 500 <<solver_eps>>",
            1,
        )
        mutations = {
            "alpha": replace_once(
                self.deck_text,
                "REAL solver_eps := 5.0E-7 ;",
                "REAL alpha := 0.5 ;\nREAL solver_eps := 5.0E-7 ;",
            ),
            "weighted leakage return": weighted_return,
            "radial TYPE-S in main": radial_type_s,
            "seed rebuild": replace_once(
                self.deck_text,
                "ECHO \"LEVEL5-TRAJECTORY-BEGIN\" ;",
                "SNAP := SpotSnapBld SNAP :: ;\n"
                "ECHO \"LEVEL5-TRAJECTORY-BEGIN\" ;",
            ),
        }
        with tempfile.TemporaryDirectory(prefix="spot-rank-direct-") as temporary:
            root = Path(temporary)
            for label, mutation in mutations.items():
                with self.subTest(label=label):
                    self.assert_main_rejected(root, mutation)

    def test_x6_x7_x8_x9_and_trace_archives_have_fixed_phases(self) -> None:
        x6 = (
            "  IF iter 6 = THEN\n"
            "    STATE6_ARCH := BACKUP: SNAP :: LIST 1 ITEM 1 ;\n"
            "    ECHO \"LEVEL5-TRAJECTORY-X6-COMPLETE-SAVED\" ;\n"
            "  ENDIF ;\n"
        )
        conv = "  SNAP := SPOCONV: SNAP PREV_ARCH :: ;\n"
        x6_after_conv = remove_once(self.deck_text, x6)
        x6_after_conv = replace_once(x6_after_conv, conv, conv + x6)

        axial7 = (
            "  IF iter 7 = THEN\n"
            "    AX7_ARCH := AXFLUX ;\n"
            "    ECHO \"LEVEL5-TRAJECTORY-X7-AXIAL-SAVED\" ;\n"
            "  ENDIF ;\n"
        )
        leakage = "  SNAP := SPOLEAK: SNAP AXFLUX TRACK_AX :: >>leak_error<< ;\n"
        axial7_after_return = remove_once(self.deck_text, axial7)
        axial7_after_return = replace_once(
            axial7_after_return, leakage, leakage + axial7
        )

        pre8 = (
            "  IF iter 8 = THEN\n"
            "    S8PRE_ARCH := BACKUP: SNAP :: LIST 1 ITEM 1 ;\n"
            "    AX8_ARCH := AXFLUX ;\n"
            "    ECHO \"LEVEL5-TRAJECTORY-X8-PRE-RETURN-SAVED\" ;\n"
            "  ENDIF ;\n"
        )
        pre8_after_return = remove_once(self.deck_text, pre8)
        pre8_after_return = replace_once(
            pre8_after_return, leakage, leakage + pre8
        )

        pre9 = (
            "  IF iter 9 = THEN\n"
            "    S9PRE_ARCH := BACKUP: SNAP :: LIST 1 ITEM 1 ;\n"
            "    SYS9_ARCH := SYSTEM_AX ;\n"
            "    AX9_ARCH := AXFLUX ;\n"
            "    ECHO \"LEVEL5-TRAJECTORY-X9-PRE-RETURN-SAVED\" ;\n"
            "  ENDIF ;\n"
        )
        pre9_after_return = remove_once(self.deck_text, pre9)
        pre9_after_return = replace_once(
            pre9_after_return, leakage, leakage + pre9
        )

        trace = (
            "  TRACE_ARCH := BACKUP: TRACE_ARCH SNAP :: ITEM <<trace_item>> ;\n"
        )
        trace_before_conv = remove_once(self.deck_text, trace)
        trace_before_conv = replace_once(trace_before_conv, conv, trace + conv)

        mutations = {
            "x6 after SPOCONV": x6_after_conv,
            "x7 axial after SPOLEAK": axial7_after_return,
            "x8 pre-return after SPOLEAK": pre8_after_return,
            "x9 pre-return after SPOLEAK": pre9_after_return,
            "trace before SPOCONV": trace_before_conv,
        }
        with tempfile.TemporaryDirectory(prefix="spot-rank-phase-") as temporary:
            root = Path(temporary)
            for label, mutation in mutations.items():
                with self.subTest(label=label):
                    self.assert_main_rejected(root, mutation)

    def test_spot_ref_fs_is_a_dynamic_all_snapshot_fixed_source_dispatch(self) -> None:
        call = (
            "  SYSTEM FLUX := SpotPlaneFS SNAP MICROLIB2 TRACK TRACK_f FLUX_OLD ::\n"
            "    <<isnap>> <<keff>> <<flu_eps>> ;"
        )
        mutations = {
            "hard-coded three planes": replace_once(
                self.ref_text,
                "WHILE isnap nsnap < DO",
                "WHILE isnap 3 < DO",
            ),
            "missing LISTDIM": remove_once(
                self.ref_text,
                "GREP: SNAP :: GETVAL 'LISTDIM' 1 >>nsnap<< ;\n",
            ),
            "wrong old-flux argument": replace_once(
                self.ref_text,
                call,
                call.replace("TRACK_f FLUX_OLD", "TRACK_f FLUX"),
            ),
            "second plane solve": replace_once(
                self.ref_text,
                call,
                call + "\n" + call,
            ),
            "online eigen solve": replace_once(
                self.ref_text,
                "\nEND: ;\n",
                "\nFLUX := FLU: SYSTEM :: TYPE K ;\nEND: ;\n",
            ),
            "relaxation": replace_once(
                self.ref_text,
                "REAL keff flu_eps fs_l2 fs_rbal ;",
                "REAL keff flu_eps fs_l2 fs_rbal alpha ;",
            ),
        }
        with tempfile.TemporaryDirectory(prefix="spot-rank-ref-") as temporary:
            root = Path(temporary)
            for label, mutation in mutations.items():
                with self.subTest(label=label):
                    self.assert_ref_rejected(root, mutation)

    def test_spot_plane_fs_has_one_frozen_source_type_s_solve_and_audit(self) -> None:
        solve = (
            "FLUX := FLU: MACRO0 TRACK TRACK_f SYSTEM FSOURCE ::\n"
            "  EDIT 0 TYPE S EXTE 500 <<flu_eps>>\n"
            "  UNKT <<flu_eps>> THER <<flu_eps>> ;\n"
        )
        audit = "FLUX := SPOFCHK: FLUX FLUX_OLD TRACK SYSTEM FSOURCE :: ;\n"
        audit_before_solve = remove_once(self.plane_text, audit)
        audit_before_solve = replace_once(
            audit_before_solve, solve, audit + solve
        )
        mutations = {
            "TYPE K": replace_once(self.plane_text, "TYPE S", "TYPE K"),
            "missing audit": remove_once(self.plane_text, audit),
            "audit before solve": audit_before_solve,
            "live source": replace_once(
                self.plane_text,
                "MACRO0 FSOURCE := SPOFSRC: MICROLIB2 TRACK FLUX_OLD ::",
                "MACRO0 FSOURCE := SPOFSRC: MICROLIB2 TRACK FLUX ::",
            ),
            "rank-selected assembly": replace_once(
                self.plane_text,
                "EDIT 0 ARM LK1D <<isnap>> ;",
                "EDIT 0 SPOD 1 ;",
            ),
            "relaxation": replace_once(
                self.plane_text,
                "REAL keff flu_eps ;",
                "REAL keff flu_eps omega ;",
            ),
        }
        with tempfile.TemporaryDirectory(prefix="spot-rank-plane-") as temporary:
            root = Path(temporary)
            for label, mutation in mutations.items():
                with self.subTest(label=label):
                    self.assert_plane_rejected(root, mutation)

    def test_comment_text_is_not_mistaken_for_executable_physics(self) -> None:
        main = replace_once(
            self.deck_text,
            "* Level 5: direct self-consistent rank trajectory x0 through x9.*",
            "* alpha relaxation TYPE S BREAK SpotSnapBld SPOD 99 are comments.*",
        )
        ref = replace_once(
            self.ref_text,
            "* SpotRefFS.c2m -- frozen-fission update of every plane         *",
            "* alpha TYPE K SPOD SPOLEAK SpotSnapBld are comments only      *",
        )
        plane = replace_once(
            self.plane_text,
            "* SpotPlaneFS.c2m -- one global-k frozen-fission radial step    *",
            "* omega TYPE K SPOD SPOCONV SpotLibrary are comments only       *",
        )
        with tempfile.TemporaryDirectory(prefix="spot-rank-comments-") as temporary:
            root = Path(temporary)
            target.main_deck_contract(
                write_ascii(root / "main.x2m", main), expected_rank=1
            )
            target.spot_ref_fs_contract(write_ascii(root / "ref.c2m", ref))
            target.spot_plane_fs_contract(write_ascii(root / "plane.c2m", plane))


if __name__ == "__main__":
    unittest.main(verbosity=2)
