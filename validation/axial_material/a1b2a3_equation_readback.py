
"""Bounded streaming readback of SPOT_EQUATION_V1; never executes a solver.

A complete checkpoint needs its 370 ordered GROUP records, three checked BLOCK
records, and the matching END. A truncated next sweep cannot qualify itself or
erase already completed checkpoints. Numerical residual values are evidence,
not a convergence acceptance gate.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys

PREFIX = "SPOT_EQUATION_V1"
MAX_LOG_BYTES = 32 * 1024 * 1024
MAX_STREAM_BYTES = 4 * 1024 * 1024
MAX_EVENTS = 4096
MAX_LINE_BYTES = 16 * 1024
TARGETS = (1, 10, 20, 30)
BLOCKS = ((1, 370), (1, 278), (279, 370))
EPS = sys.float_info.epsilon
COMMON = {"event", "seq", "it", "jt"}
SOLVE_FIELDS = ("actual_solve_defect_inf", "rhs_assembly_gap_inf", "identity_gap_inf")
MAX_FIELDS = ("residual_inf", "current_defect_inf", *SOLVE_FIELDS, "source_change_inf",
              "prefix_to_loop_change_inf", "expanded_scaled_residual", "diamond_scaled",
              "boundary_scaled", "old_source_inf", "new_source_inf", "prefix_old_inf",
              "prefix_new_inf", "fixed_rhs_inf", "initial_cold_rhs_scale")
SUM_FIELDS = ("residual_L1", "source_change_L1", "prefix_to_loop_change_L1")
FLOAT_FIELDS = set(MAX_FIELDS) | set(SUM_FIELDS) | {
    "update_inf", "flux_inf", "max_group_relative_update", "whole_block_relative_update", "initial_scaled_residual"}
SENTINEL_FIELDS = set(SOLVE_FIELDS) | {
    "initial_scaled_residual", "max_group_relative_update", "whole_block_relative_update"}
ARGMAX_FIELDS = dict(residual_argmax_group="residual_inf",
                     current_defect_argmax_group="current_defect_inf",
                     actual_solve_defect_argmax_group="actual_solve_defect_inf",
                     source_change_argmax_group="source_change_inf",
                     prefix_change_argmax_group="prefix_to_loop_change_inf",
                     expanded_scaled_argmax_group="expanded_scaled_residual")
FIELDS = {
    "BEGIN": COMMON | {"begins", "ends", "active_from", "expected_captures"},
    "UPDATE": COMMON | {"first", "last", "groups", "solved", "frozen", "update_inf",
                        "update_argmax_group", "flux_inf", "flux_argmax_group",
                        "whole_block_relative_update", "max_group_relative_update",
                        "relative_update_argmax_group", "negative_P0", "zero_denominator_nonzero_update"},
    "GROUP": COMMON | {"group", "solved_this_sweep", "capture_it", "capture_jt",
                       "initial_scaled_residual", "zero_expanded_scale_nonzero_residual"}
             | set(MAX_FIELDS) | set(SUM_FIELDS),
    "BLOCK": COMMON | {"first", "last", "groups", "solved", "frozen", "zero_initial_scales",
                       "initial_scaled_residual", "zero_expanded_scale_nonzero_residual"}
             | set(MAX_FIELDS) | set(SUM_FIELDS) | set(ARGMAX_FIELDS),
    "END": COMMON | {"begins", "ends", "captured", "retained_frozen"},
}
TOKEN = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=\s*([^\s]+)")
INTEGER = re.compile(r"(?:0|[1-9][0-9]*)\Z")


class Refusal(ValueError):
    pass


def need(value, message):
    if not value:
        raise Refusal(message)


def close_ratio(actual, expected):
    if actual == expected:
        return True
    return abs(actual - expected) <= 4 * max(math.ulp(actual), math.ulp(expected))


def ratio(numerator, denominator):
    if denominator > 0:
        return numerator / denominator
    return 0.0 if numerator == 0 else -1.0


def sum_matches(actual, values):



    n = len(values)
    exact_sum = math.fsum(values)
    gamma = n * EPS / (1 - n * EPS)
    tolerance = gamma * math.fsum(abs(x) for x in values) + 2 * math.ulp(exact_sum)
    return abs(actual - exact_sum) <= tolerance


def parse_record(line):
    need(line.startswith(PREFIX + " "), "invalid equation prefix")
    rest = line[len(PREFIX):]
    fields = {}
    end = 0
    for match in TOKEN.finditer(rest):
        need(not rest[end:match.start()].strip(), "malformed equation field")
        key, value = match.groups()
        need(key not in fields, "duplicate field: " + key)
        fields[key] = value
        end = match.end()
    need(not rest[end:].strip(), "trailing unparsed equation text")
    event = fields.get("event")
    need(event in FIELDS, "unknown or error equation event")
    need(set(fields) == FIELDS[event], "wrong fields for " + event + ": " + str(sorted(set(fields) ^ FIELDS[event])))
    result = {"event": event}
    for key, value in fields.items():
        if key == "event":
            continue
        if key in FLOAT_FIELDS:
            try:
                parsed = float(value)
            except ValueError as exc:
                raise Refusal("bad floating field: " + key) from exc
            need(math.isfinite(parsed), "nonfinite field: " + key)
            need(parsed >= 0 or parsed == -1.0 and key in SENTINEL_FIELDS, "negative metric: " + key)
        else:
            need(INTEGER.fullmatch(value) is not None, "bad integer field: " + key)
            parsed = int(value)
        result[key] = parsed
    return result


class Reader:
    def __init__(self):
        self.events = 0
        self.starts = 0
        self.ends = 0
        self.current = None
        self.last = None
        self.phase = "BEGIN"
        self.group_rows = []
        self.blocks = []
        self.updates = []
        self.last_capture = [None] * 371
        self.checkpoints = []
        self.completed_iterations = []
        self.initial_scales = None

    def consume(self, r):
        self.events += 1
        need(self.events <= MAX_EVENTS, "equation event cap")
        need(r["seq"] == self.events, "equation seq gap or duplicate")
        need(r["event"] == self.phase, "event order: expected " + self.phase)
        if r["event"] == "BEGIN":
            self._begin(r)
            return
        need((r["it"], r["jt"]) == (self.current["it"], self.current["jt"]), "event iteration mismatch")
        getattr(self, "_" + r["event"].lower())(r)

    def _begin(self, r):
        need(1 <= r["active_from"] <= 371, "active range")
        if self.last is None:
            need((r["it"], r["jt"], r["active_from"]) == (1, 1, 1), "first cold sweep identity")
        else:
            prior = self.last
            same = r["it"] == prior["it"] and r["jt"] == prior["jt"] + 1
            outer = r["it"] == prior["it"] + 1 and r["jt"] == 1 and r["active_from"] == 1
            need(same or outer, "nonsequential BEGIN")
            if same:
                need(r["active_from"] >= prior["active_from"], "frozen prefix moved backwards")
        self.starts += 1
        need(r["begins"] == self.starts and r["ends"] == self.ends, "BEGIN lifecycle counters")
        need(r["expected_captures"] == 371 - r["active_from"], "BEGIN expected captures")
        self.current = r
        self.group_rows = []; self.blocks = []; self.updates = []
        self.phase = "UPDATE"

    def _block_identity(self, r, index):
        first, last = BLOCKS[index]
        need((r["first"], r["last"], r["groups"]) == (first, last, last - first + 1), "block identity/order")
        solved = max(0, last - max(first, self.current["active_from"]) + 1)
        need(r["solved"] == solved and r["frozen"] == last - first + 1 - solved, "block solved/frozen counts")

    def _update(self, r):
        self._block_identity(r, len(self.updates))
        for key in ("update_argmax_group", "flux_argmax_group", "relative_update_argmax_group"):
            need(r["first"] <= r[key] <= r["last"], "UPDATE argmax outside block")
        need(r["negative_P0"] <= 384 * r["groups"], "negative P0 count")
        invalid = r["zero_denominator_nonzero_update"]
        need(invalid <= r["groups"], "invalid update denominator count")
        need(close_ratio(r["whole_block_relative_update"], ratio(r["update_inf"], r["flux_inf"])),
             "whole block update ratio")
        need((r["max_group_relative_update"] == -1.0) == (invalid == r["groups"]), "unjustified update sentinel")
        if r["flux_inf"] == 0 and r["update_inf"] == 0:
            need(invalid == 0, "zero update has invalid denominator count")
        self.updates.append(r)
        if len(self.updates) == 3:
            whole, prefix, loop = self.updates
            for key in ("negative_P0", "zero_denominator_nonzero_update"):
                need(whole[key] == prefix[key] + loop[key], "UPDATE partition count: " + key)
            for key, arg in (("update_inf", "update_argmax_group"), ("flux_inf", "flux_argmax_group"),
                             ("max_group_relative_update", "relative_update_argmax_group")):
                winner = prefix if prefix[key] >= loop[key] else loop
                need(whole[key] == winner[key] and whole[arg] == winner[arg], "UPDATE partition max: " + key)
            checkpoint = self.current["it"] == 1 and self.current["jt"] in TARGETS
            self.phase = "GROUP" if checkpoint else "END"

    def _group(self, r):
        g = len(self.group_rows) + 1
        need(r["group"] == g, "GROUP order or duplicate")
        solved = g >= self.current["active_from"]
        need(r["solved_this_sweep"] == int(solved), "GROUP solved flag")
        expected = (self.current["it"], self.current["jt"]) if solved else self.last_capture[g]
        need(expected is not None and (r["capture_it"], r["capture_jt"]) == expected, "GROUP capture stamp")
        for key in SOLVE_FIELDS:
            need(r[key] >= 0 if solved else r[key] == -1.0, "GROUP missing/current solve witness: " + key)
        for key in MAX_FIELDS:
            if key not in SOLVE_FIELDS:
                need(r[key] >= 0, "negative GROUP metric: " + key)
        for key in SUM_FIELDS:
            need(r[key] >= 0, "negative GROUP sum")
        if g < 279:
            need(r["prefix_to_loop_change_inf"] == 0 and r["prefix_to_loop_change_L1"] == 0,
                 "prefix-to-loop metric on prefix recipient")
        need(r["zero_expanded_scale_nonzero_residual"] <= 4 * 384, "invalid expanded scale count")
        need(close_ratio(r["initial_scaled_residual"], ratio(r["residual_inf"], r["initial_cold_rhs_scale"])),
             "GROUP initial scale ratio")
        if self.initial_scales is not None:
            need(r["initial_cold_rhs_scale"] == self.initial_scales[g - 1], "initial scale changed")
        need(r["residual_L1"] >= r["residual_inf"] and r["source_change_L1"] >= r["source_change_inf"]
             and r["prefix_to_loop_change_L1"] >= r["prefix_to_loop_change_inf"], "L1 below infinity norm")
        self.group_rows.append(r)
        if g == 370:
            self.phase = "BLOCK"

    def _block(self, r):
        self._block_identity(r, len(self.blocks))
        rows = self.group_rows[r["first"] - 1:r["last"]]
        for key in MAX_FIELDS:
            need(r[key] == max(x[key] for x in rows), "BLOCK max mismatch: " + key)
        for key in SUM_FIELDS:
            need(sum_matches(r[key], [x[key] for x in rows]), "BLOCK sum mismatch: " + key)
        for key, metric in ARGMAX_FIELDS.items():
            winner = max(rows, key=lambda x: x[metric])
            need(r[key] == winner["group"], "BLOCK first argmax mismatch: " + key)
        need(r["zero_initial_scales"] == sum(x["initial_cold_rhs_scale"] == 0 for x in rows), "BLOCK zero initial scales")
        need(r["zero_expanded_scale_nonzero_residual"] == sum(x["zero_expanded_scale_nonzero_residual"] for x in rows),
             "BLOCK expanded zero scales")
        need(close_ratio(r["initial_scaled_residual"], ratio(r["residual_inf"], r["initial_cold_rhs_scale"])),
             "BLOCK initial ratio")
        self.blocks.append(r)
        if len(self.blocks) == 3:
            self.phase = "END"

    def _end(self, r):
        need(r["captured"] == self.current["expected_captures"] and r["retained_frozen"] == 370 - r["captured"],
             "END capture counts")
        self.ends += 1
        need(r["begins"] == self.starts and r["ends"] == self.ends, "END lifecycle counters")
        for g in range(self.current["active_from"], 371):
            self.last_capture[g] = (r["it"], r["jt"])
        if self.group_rows:
            need(len(self.group_rows) == 370 and len(self.blocks) == 3, "incomplete checkpoint END")
            if self.initial_scales is None:
                self.initial_scales = [x["initial_cold_rhs_scale"] for x in self.group_rows]
            self.checkpoints.append(dict(it=r["it"], jt=r["jt"], groups=370,
                                         solved=r["captured"], frozen=r["retained_frozen"], blocks=self.blocks))
        self.completed_iterations.append([r["it"], r["jt"]])
        self.last = self.current
        self.current = None
        self.phase = "BEGIN"

    def finish(self, *, truncated_line=False):
        complete = [x["jt"] for x in self.checkpoints]
        incomplete = self.current is not None or truncated_line
        if self.events == 0:
            status = "NO_DIAGNOSTIC_DATA"
        elif incomplete:
            status = "PARTIAL_WITH_COMPLETE_CHECKPOINTS" if complete else "INCOMPLETE_NO_CHECKPOINT"
        elif complete == list(TARGETS):
            status = "PASS_COMPLETE_DIAGNOSTIC_STREAM"
        else:
            status = "COMPLETE_PREFIX_CHECKPOINTS" if complete else "COMPLETE_WITHOUT_CHECKPOINT"
        return dict(schema="SPOT_EQUATION_READBACK_V1", status=status, events=self.events,
                    stream_complete_at_iteration_boundary=not incomplete,
                    trailing_partial_line=truncated_line,
                    pending=None if self.current is None else dict(it=self.current["it"], jt=self.current["jt"],
                        expected_event=self.phase, groups_received=len(self.group_rows), blocks_received=len(self.blocks)),
                    completed_iterations=self.completed_iterations, checkpoints=self.checkpoints,
                    qualified_full_group_checkpoints=complete,
                    not_reached_checkpoints=[jt for jt in TARGETS if jt not in complete],
                    entire_requested_sampling_complete=complete == list(TARGETS),
                    scientific_convergence_claimed=False, transport_executed_by_reader=False,
                    termination_cause="not inferred from log",
                    quantity="face-equation residual; expanded_scaled_residual uses expanded physical source columns, not an assembled full-system backward error",
                    numeric_comparison=dict(max_and_argmax="exact after ES24.16E3 binary64 round-trip",
                                            sum="gamma_n * sum(abs(values)) + 2 ulp(fsum)", ratio="4 ulp; no absolute floor"),
                    limits=dict(log_bytes=MAX_LOG_BYTES, stream_bytes=MAX_STREAM_BYTES, events=MAX_EVENTS, line_bytes=MAX_LINE_BYTES))


def read_stream(stream):
    reader = Reader()
    total = 0; eq_bytes = 0; digest = hashlib.sha256(); partial = False
    while True:
        raw = stream.readline(MAX_LINE_BYTES + 1)
        if not raw:
            break
        total += len(raw); digest.update(raw)
        need(total <= MAX_LOG_BYTES, "whole log byte cap")
        need(len(raw) <= MAX_LINE_BYTES, "line byte cap")
        stripped = raw.lstrip(b" \t")
        if not stripped.startswith(PREFIX.encode()):
            continue
        eq_bytes += len(raw)
        need(eq_bytes <= MAX_STREAM_BYTES, "equation stream byte cap")
        if not raw.endswith(b"\n"):
            partial = True
            continue
        try:
            line = stripped.decode("ascii").strip()
        except UnicodeDecodeError as exc:
            raise Refusal("non-ASCII equation record") from exc
        reader.consume(parse_record(line))
    result = reader.finish(truncated_line=partial)
    result.update(log_bytes=total, equation_stream_bytes=eq_bytes, log_sha256=digest.hexdigest())
    return result


def read_path(path):
    path = Path(path).absolute()
    need(not any(x.is_symlink() for x in [path, *path.parents]), "symlink log path")
    before = path.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "log must be single regular file")
    need(before.st_size <= MAX_LOG_BYTES, "whole log byte cap")
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(descriptor, "rb") as stream:
        opened = os.fstat(stream.fileno())
        need((opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns)
             == (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns),
             "log changed before open")
        result = read_stream(stream)
        after = os.fstat(stream.fileno())
    keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(tuple(getattr(before, k) for k in keys) == tuple(getattr(after, k) for k in keys)
         == tuple(getattr(path.stat(), k) for k in keys), "log changed during readback")
    result["log_path"] = str(path)
    return result


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("log", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = read_path(args.log)
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.output:
        with args.output.open("x") as stream:
            stream.write(text)
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# ---------------------------------------------------------------------------
# RECONSTRUCTED SOURCE. The original a1b2a3_equation_readback.py was untracked and was deleted
# in the 2026-11-24 cleanup of validation/axial_material/. It was rebuilt
# on 2026-11-25 by hand from __pycache__/a1b2a3_equation_readback.cpython-314.pyc
# (dated 2026-10-27). Compiling it with CPython 3.14 reproduces that file's
# bytecode, constants, names, exception tables and line-number tables exactly.
# Original comments and the layout inside multi-line expressions could not be
# recovered; former comment-only lines are left blank.
