"""First-forward diagnostics: pure checks plus explicitly supervised fixtures.

Import/default unittest never compiles or runs a child. Native classes require
the parent's RUN_COMMAND and REGISTER_SOURCE callbacks. The full-size fixture
assigns angular states and NEVER invokes or certifies a transport solver.
"""
from fractions import Fraction
import math
import os
from pathlib import Path
import re
import shutil
import tempfile
import unittest

import test_equation_diagnostic as old

HERE = Path(__file__).resolve().parent
NATIVE_SOURCES = tuple(HERE / name for name in (
    "equation_kernel.f90", "equation_diagnostic.f90",
    "prefix_forward_kernel.f90", "prefix_forward_diagnostic.f90"))
RUN_COMMAND = None
REGISTER_SOURCE = None
METRICS = (
    "actual_solve_defect_inf", "mixed_assembly_gap_inf", "original_residual_inf",
    "mixed_identity_gap_inf", "old_assembly_descriptive_inf",
    "synchronous_source_change_inf", "mixed_source_change_inf",
    "physical_assembly_gap_inf", "projection_order_gap_inf", "mixed_source_inf",
    "original_residual_L1", "mixed_assembly_gap_L1")
REJECTION_CASES = {
    "duplicate_config": ("SPOT_EQUATION_V1", "PF duplicate configuration"),
    "missing_stage": ("SPOT_EQUATION_V1", "PF capture stage or order"),
    "early_loop": ("SPOT_EQUATION_V1", "PF first-sweep stage order"),
    "reverse": ("SPOT_EQUATION_V1", "PF nontriangular prefix edge"),
    "loopback": ("SPOT_EQUATION_V1", "PF nontriangular prefix edge"),
    "wrong_outer": ("SPOT_PREFIX_FORWARD_V1", "unsupported_outer_or_inner_iteration"),
    "wrong_jt": ("SPOT_PREFIX_FORWARD_V1", "unsupported_outer_or_inner_iteration"),
    "incomplete_outer_end": ("SPOT_PREFIX_FORWARD_V1", "invalid_or_incomplete_outer_end"),
}
TRACE_CAP_CASES = {1: "trace_limit_v1", 2: "trace_limit_forward"}


def run(command, cwd, input_text=None, expected_success=True):
    if not callable(RUN_COMMAND) or not callable(REGISTER_SOURCE):
        raise RuntimeError("explicit bounded execution and source registration required")
    return RUN_COMMAND(command, cwd, input_text=input_text,
                       expected_success=expected_success)


def source_file(directory, name, text):
    if not callable(REGISTER_SOURCE):
        raise RuntimeError("explicit source registration required")
    path = directory / name
    path.write_text(text)
    REGISTER_SOURCE(path, role="manufactured-diagnostic")
    return path


def capped_diagnostic(events):
    """Exercise the real fail-closed branches before any group capture/output."""
    if type(events) is not int or events not in TRACE_CAP_CASES:
        raise ValueError("only the two compact trace-limit branch fixtures")
    text = NATIVE_SOURCES[3].read_text()
    if text.count("MAX_EVENTS=4096") != 1:
        raise AssertionError("frozen diagnostic cap anchor changed")
    return text.replace("MAX_EVENTS=4096", "MAX_EVENTS="+str(events))


def error_record(stdout, expected_prefix, expected_reason):
    """Reject a wrong-cause refusal, a second error, or a mere XABORT echo."""
    errors = [line for line in stdout.splitlines() if " event=ERROR" in line]
    if len(errors) != 1:
        raise AssertionError("exactly one diagnostic error required")
    line = errors[0]
    if expected_prefix == "SPOT_EQUATION_V1":
        if line != expected_prefix+" event=ERROR reason="+expected_reason:
            raise AssertionError("wrong V1 refusal reason")
        return {"event": "ERROR", "reason": expected_reason}
    if not line.startswith(expected_prefix+" "):
        raise AssertionError("wrong refusal stream")
    record = fields(line)
    if set(record) != {"event", "seq", "it", "jt", "reason"} or record["reason"] != expected_reason:
        raise AssertionError("wrong forward refusal schema/reason")
    if record["event"] != "ERROR" or int(record["seq"]) < 1:
        raise AssertionError("invalid forward refusal identity")
    return record


def fields(line):
    parts = line.split()
    answer = {}
    index = 1
    while index < len(parts):
        key, value = parts[index].split("=", 1)
        if not value:
            index += 1
            value = parts[index]
        if key in answer:
            raise ValueError("duplicate diagnostic field")
        answer[key] = value
        index += 1
    return answer


def reference_row(first, group, prefix, q, sold, snew, actual, dx, formed):
    """Independent binary64 operation reference, not a source-error threshold."""
    if group < 1 or prefix < 1 or not all(map(math.isfinite,
            (q, sold, snew, actual, dx, formed))):
        raise ValueError("invalid row")
    smix = snew if first and group <= prefix else sold
    d, e, r = dx - actual, actual - q - smix, q + snew - dx
    values = (d, e, r, r - ((snew-smix)-d-e), actual-q-sold,
              snew-sold, snew-smix, actual-formed, formed-q-smix, smix)
    if not all(map(math.isfinite, values)):
        raise ValueError("nonfinite arithmetic")
    return values


def exact_identity(q, smix, snew, actual, dx):
    q, smix, snew, actual, dx = map(Fraction, (q, smix, snew, actual, dx))
    d, e, r = dx-actual, actual-q-smix, q+snew-dx
    return r - ((snew-smix)-d-e)


def stdout_upper_bound():
    """Static format bound for the ONE-sweep enabled manufactured fixture.

    All emitted integer fields are nonnegative default integers; ten decimal
    places cover the whole positive int32 range. ES24 is exactly 24 columns.
    This bound concerns a successful fixture, not accumulated command logs.
    """
    lines = NATIVE_SOURCES[3].read_text().splitlines()
    records = {}
    for index, line in enumerate(lines):
        match = re.search(r"write\(line,'([^']+)'\) (.*)", line)
        if not match:
            continue
        fmt, body = match.groups()
        while lines[index].rstrip().endswith("&"):
            index += 1
            body += " " + lines[index]
        labels = re.findall(r"'([^']*)'", body)
        if not labels or not labels[0].startswith("SPOT_"):
            continue
        integers = sum(map(int, re.findall(r"(\d+)\(A,I0\)", fmt)))
        floats = sum(int(n)*int(width) for n, width in
                     re.findall(r"(\d+)\(A,ES(\d+)\.", fmt))
        records[labels[0]] = sum(map(len, labels)) + 10*integers + floats + 1
    v1, pf = "SPOT_EQUATION_V1 event=", "SPOT_PREFIX_FORWARD_V1 event="
    diagnostic = (records[v1+"BEGIN"] + 2*records[pf+"STAGE"] + 3*records[v1+"UPDATE"]
                  + 370*(records[v1+"GROUP"]+records[pf+"GROUP"])
                  + 3*(records[v1+"BLOCK"]+records[pf+"BLOCK"])
                  + records[v1+"END"] + records[pf+"EARLY_NATURAL_END"])
    observation = 92*(len("FIXTURE_LOOP ")+10+5*(1+25)+1)
    # ERROR includes a variable reason, so omit that unrelated record from
    # the proof rather than pretending its constant format is the full bound.
    records.pop(pf+"ERROR", None)
    return dict(record_upper_bytes=records, group_count=370, rows_per_group=1536,
                diagnostic_upper_bytes=diagnostic, fixture_observation_upper_bytes=observation,
                stdout_upper_bytes=diagnostic+observation, normal_stop_stderr_bytes=7)


KERNEL_DRIVER = r'''program manufactured_forward_kernel
  use SPOT_PREFIX_FORWARD_KERNEL_MOD
  use, intrinsic :: ieee_arithmetic
  implicit none
  type(PF_STATE) :: s
  integer :: info,g,checks
  double precision :: row(10),source,combined,nan,inf
  checks=0
  if(s%enabled) stop 11
  call PF_BEGIN_STATE(s,1,1,4,2,info); call check(info==0.and..not.s%begun)
  call PF_STAGE_STATE(s,1,1,1,info); call check(info/=0)
  call PF_CONFIGURE_STATE(s,info); call check(info==0)
  call PF_IT1_END_STATE(s,1,1,info); call check(info/=0)
  call PF_CONFIGURE_STATE(s,info); call check(info/=0)
  call PF_CAPTURE_STATE(s,1,info); call check(info/=0)
  call PF_BEGIN_STATE(s,1,2,4,2,info); call check(info/=0)
  call PF_BEGIN_STATE(s,1,1,4,2,info); call check(info==0)
  call PF_IT1_END_STATE(s,1,1,info); call check(info/=0)
  call PF_BEGIN_STATE(s,1,1,4,2,info); call check(info/=0)
  call PF_CAPTURE_STATE(s,1,info); call check(info/=0)
  call PF_STAGE_STATE(s,1,1,2,info); call check(info/=0)
  call PF_STAGE_STATE(s,2,1,1,info); call check(info/=0)
  call PF_STAGE_STATE(s,1,1,1,info); call check(info==0)
  call PF_STAGE_STATE(s,1,1,1,info); call check(info/=0)
  call PF_CAPTURE_STATE(s,2,info); call check(info/=0)
  call PF_CAPTURE_STATE(s,1,info); call check(info==0)
  call PF_STAGE_STATE(s,1,1,2,info); call check(info/=0)
  call PF_CAPTURE_STATE(s,2,info); call check(info==0)
  call PF_CAPTURE_STATE(s,3,info); call check(info/=0)
  call PF_END_STATE(s,info); call check(info/=0)
  call PF_STAGE_STATE(s,1,1,2,info); call check(info==0)
  call PF_STAGE_STATE(s,1,1,2,info); call check(info/=0)
  do g=3,4
    call PF_CAPTURE_STATE(s,g,info); call check(info==0)
  enddo
  call PF_END_STATE(s,info); call check(info==0.and.s%first_done)
  call PF_IT1_END_STATE(s,1,1,info); call check(info==0)
  call PF_IT1_END_STATE(s,2,1,info); call check(info/=0)
  call PF_IT1_END_STATE(s,1,2,info); call check(info/=0)
  call PF_END_STATE(s,info); call check(info/=0)
  call PF_BEGIN_STATE(s,1,3,4,2,info); call check(info/=0)
  call PF_BEGIN_STATE(s,1,2,4,2,info); call check(info==0)
  call PF_STAGE_STATE(s,1,2,1,info); call check(info/=0)
  call PF_CAPTURE_STATE(s,3,info); call check(info==0)
  call PF_END_STATE(s,info); call check(info==0)
  do g=3,30
    call PF_BEGIN_STATE(s,1,g,4,2,info); call check(info==0)
    call PF_END_STATE(s,info); call check(info==0)
  enddo
  call PF_IT1_END_STATE(s,1,30,info); call check(info==0)
  call PF_BEGIN_STATE(s,1,31,4,2,info); call check(info/=0)
  call PF_BEGIN_STATE(s,2,1,4,2,info); call check(info/=0)
  call check(PF_EDGE_VALID(2,1,2,4,-0.25d0))
  call check(PF_EDGE_VALID(2,2,2,4,3.0d0))
  call check(PF_EDGE_VALID(2,3,2,4,0.0d0))
  call check(.not.PF_EDGE_VALID(2,3,2,4,tiny(1.0d0)))
  call check(.not.PF_EDGE_VALID(1,2,2,4,0.5d0))
  call check(PF_EDGE_VALID(3,4,2,4,-0.25d0))
  call check(.not.PF_EDGE_VALID(0,1,2,4,0.0d0))
  call check(.not.PF_EDGE_VALID(2,5,2,4,0.0d0))
  source=0.0d0; combined=5.0d0
  call PF_SOURCE_TERM(.true.,2,1,2,4,-0.5d0,8.0d0,2.0d0,source,combined,info)
  call check(info==0.and.source==-1.0d0.and.combined==4.0d0)
  call PF_SOURCE_TERM(.true.,2,2,2,4,9.0d0,8.0d0,2.0d0,source,combined,info)
  call check(info==0.and.source==-1.0d0.and.combined==4.0d0)
  source=0.0d0; combined=5.0d0
  call PF_SOURCE_TERM(.true.,3,1,2,4,-0.5d0,8.0d0,2.0d0,source,combined,info)
  call check(info==0.and.source==-4.0d0.and.combined==1.0d0)
  source=0.0d0; combined=5.0d0
  call PF_SOURCE_TERM(.false.,2,1,2,4,-0.5d0,8.0d0,2.0d0,source,combined,info)
  call check(info==0.and.source==-4.0d0.and.combined==1.0d0)
  source=0.0d0; combined=2.0d0**53
  call PF_SOURCE_TERM(.true.,2,1,2,4,1.0d0,1.0d0,1.0d0,source,combined,info)
  call PF_SOURCE_TERM(.true.,2,1,2,4,1.0d0,1.0d0,1.0d0,source,combined,info)
  call check(info==0.and.source==2.0d0.and.combined==2.0d0**53)
  call PF_DUAL_ROW(.true.,2,2,2.0d0**53,2.0d0,2.0d0,combined,combined,combined,row,info)
  call check(info==0.and.row(2)==-2.0d0.and.row(8)==0.0d0.and.row(9)==-2.0d0)
  write(*,'(A,10(1X,ES25.17E3))') 'ROUNDING',row
  call PF_DUAL_ROW(.true.,2,2,1.0d0,4.0d0,2.0d0,3.0d0,3.5d0,3.0d0,row,info)
  call check(info==0.and.row(2)==0.0d0.and.row(5)==-2.0d0.and.row(4)==0.0d0)
  write(*,'(A,10(1X,ES25.17E3))') 'PREFIX',row
  call PF_DUAL_ROW(.true.,3,2,1.0d0,4.0d0,2.0d0,5.0d0,5.5d0,5.0d0,row,info)
  call check(info==0.and.row(2)==0.0d0.and.row(7)==-2.0d0)
  write(*,'(A,10(1X,ES25.17E3))') 'LOOP',row
  call PF_DUAL_ROW(.false.,2,2,1.0d0,4.0d0,2.0d0,5.0d0,5.5d0,5.0d0,row,info)
  call check(info==0.and.row(2)==0.0d0.and.row(10)==4.0d0)
  write(*,'(A,10(1X,ES25.17E3))') 'LATER',row
  nan=ieee_value(1.0d0,ieee_quiet_nan); inf=ieee_value(1.0d0,ieee_positive_inf)
  call check(.not.PF_EDGE_VALID(2,1,2,4,nan))
  call PF_DUAL_ROW(.true.,2,2,nan,1.0d0,1.0d0,1.0d0,1.0d0,1.0d0,row,info)
  call check(info/=0)
  call PF_DUAL_ROW(.true.,2,2,1.0d0,inf,1.0d0,1.0d0,1.0d0,1.0d0,row,info)
  call check(info/=0)
  call PF_DUAL_ROW(.true.,2,2,huge(1.0d0),1.0d0,huge(1.0d0),1.0d0,1.0d0,1.0d0,row,info)
  call check(info/=0)
  write(*,'(A,I0)') 'KERNEL_CHECKS=',checks
contains
  subroutine check(ok)
    logical,intent(in) :: ok
    checks=checks+1
    if(.not.ok) then
      write(*,'(A,I0)') 'FAILED_CHECK=',checks
      stop 99
    endif
  end subroutine
end program
'''


def full_driver(candidate):
    """Derive only a manufactured instrumentation fixture from frozen test data."""
    text = old.DRIVER
    text = text.replace("  integer :: g,l,z,i,r,n,jt,steps,first,ncptm,top,j,d",
                        "  integer :: g,l,z,i,r,n,jt,steps,first,ncptm,top,j,d\n"
                        "  logical :: candidate_enabled")
    text = text.replace("  call get_command_argument(1,mode); fixture_mode=mode",
                        "  call get_command_argument(1,mode); fixture_mode=mode\n"
                        "  candidate_enabled=mode/='disabled'")
    # A lossless compact fixture observation: every source axial slice equals
    # slice 1, cell/face are constant by construction, radial fields follow the
    # displayed modal and basis values. This is not a real solver comparison.
    text = text.replace("      if(mode=='nan_source'.and.g==370)",
                        "      if(g>=279) then\n"
                        "        do z=1,nz\n"
                        "          if(any(source(:,z,1)/=source(:,1,1))) stop 94\n"
                        "        enddo\n"
                        "        write(*,'(A,I0,5(1X,ES25.17E3))') 'FIXTURE_LOOP ',g,source(:,1,1),value,modal(1)\n"
                        "      endif\n"
                        "      if(mode=='nan_source'.and.g==370)")
    if not candidate:
        return text
    text = text.replace("    call equation_begin(c_null_ptr,1,jt,ng,nr,nun,24,1,nl,key,mat,first,1,.false.,3,1,3, &",
                        "    call equation_begin(c_null_ptr,merge(2,1,mode=='wrong_outer'),merge(31,jt,mode=='wrong_jt'), &\n"
                        "      ng,nr,nun,24,1,nl,key,mat,first,1,.false.,3,1,3, &", 1)
    text = text.replace("  do jt=1,steps", "  if(candidate_enabled) call forward_configure()\n"
                        "  if(mode=='duplicate_config') call forward_configure()\n  do jt=1,steps", 1)
    text = text.replace("    new=old", "    if(candidate_enabled.and.jt==1.and.mode/='missing_stage') call forward_stage(1,1,1)\n"
                        "    if(mode=='early_loop') call forward_stage(1,1,2)\n"
                        "    if(mode=='incomplete_outer_end') call forward_it1_end(1,1)\n    new=old", 1)
    text = text.replace("    do g=first,ng", "    do g=first,ng\n"
                        "      if(candidate_enabled.and.jt==1.and.g==279) call forward_stage(1,1,2)", 1)
    text = text.replace("      cell=value; face=value", "      if(candidate_enabled.and.jt==1.and.g<=278) value=1.25d0*value\n"
                        "      cell=value; face=value", 1)
    old_line = "              source_value=source_value+dble(0.01*real(l))*old(key(r,1,l),d)"
    if text.count(old_line) != 1:
        raise AssertionError("frozen source fixture anchor changed")
    text = text.replace(old_line,
                        "              if(candidate_enabled.and.jt==1.and.g<=278) then\n"
                        "                source_value=source_value+dble(0.01*real(l))*new(key(r,1,l),d)\n"
                        "              else\n" + old_line + "\n              endif")
    text = text.replace("    call equation_end(nun,ng,new)",
                        "    call equation_end(nun,ng,new)\n"
                        "    if(candidate_enabled) call forward_it1_end(1,jt)", 1)
    return text


class PureTests(unittest.TestCase):
    def test_prefix_new_mixed_gap_not_old_gap(self):
        row = reference_row(True, 2, 2, 1., 4., 2., 3., 3.5, 3.)
        self.assertEqual(row, (.5, 0., -.5, 0., -2., -2., 0., 0., 0., 2.))

    def test_loop_preserves_old_rhs_but_synchronous_residual_changes(self):
        a = reference_row(True, 3, 2, 1., 4., 2., 5., 5.5, 5.)
        b = reference_row(True, 3, 2, 1., 4., 7., 5., 5.5, 5.)
        self.assertEqual(a[:2], b[:2])
        self.assertEqual(a[7:], b[7:])
        self.assertNotEqual(a[2], b[2])
        self.assertNotEqual(a[5], b[5])

    def test_after_first_sweep_reverts_old_reference(self):
        row = reference_row(False, 2, 2, 1., 4., 2., 5., 5.5, 5.)
        self.assertEqual(row[1], 0.)
        self.assertEqual(row[9], 4.)

    def test_physical_accumulation_roundoff_is_not_hidden(self):
        q = float(2**53)
        formed = (q+1.)+1.
        row = reference_row(True, 2, 2, q, 2., 2., formed, formed, formed)
        self.assertEqual(row[1], -2.)
        self.assertEqual(row[7], 0.)
        self.assertEqual(row[8], -2.)
        self.assertNotEqual(formed, q+2.)

    def test_exact_identity_signed_nonzero_source(self):
        for first in (False, True):
            for g in (1, 2, 3, 4):
                q, sold, snew, actual, dx = (-.375, .3125, -.5, 3.125, -2.25)
                smix = snew if first and g <= 2 else sold
                self.assertEqual(exact_identity(q, smix, snew, actual, dx), 0)

    def test_zero_is_not_floored(self):
        self.assertEqual(reference_row(True, 1, 2, 0., 0., 0., 0., 0., 0.), (0.,)*10)

    def test_nan_and_infinity_rejected_in_each_input(self):
        for index in range(6):
            for bad in (math.nan, math.inf, -math.inf):
                with self.subTest(index=index, bad=bad):
                    values = [1.]*6
                    values[index] = bad
                    with self.assertRaises(ValueError):
                        reference_row(True, 1, 2, *values)

    def test_nonfinite_arithmetic_rejected(self):
        with self.assertRaises(ValueError):
            reference_row(True, 1, 2, 1e308, 1., 1e308, 1., 1., 1.)

    def test_invalid_group_rejected(self):
        with self.assertRaises(ValueError):
            reference_row(True, 0, 2, *([1.]*6))

    def test_default_kernel_state_disabled(self):
        text = (HERE/"prefix_forward_kernel.f90").read_text()
        self.assertIn("enabled=.false.", text)
        self.assertIn("if(s%enabled.or.s%begun.or.s%first_done) return", text)

    def test_original_project_sources_unchanged(self):
        def block(text):
            return text.split("  subroutine equation_project_sources(", 1)[1].split("  end subroutine", 1)[0]
        self.assertEqual(block(NATIVE_SOURCES[1].read_text()), block(NATIVE_SOURCES[3].read_text()))

    def test_original_v1_equation_operations_unchanged(self):
        original = NATIVE_SOURCES[1].read_text()
        candidate = NATIVE_SOURCES[3].read_text()
        for line in original.splitlines():
            if "delta=dx(" in line or "identity=residual-" in line or "initial_scale(g)=cold_rhs_inf(g)" in line:
                self.assertIn(line, candidate)

    def test_new_stream_labels_old_gap_descriptive(self):
        text = NATIVE_SOURCES[3].read_text()
        self.assertIn("SPOT_PREFIX_FORWARD_V1", text)
        self.assertIn("old_assembly_gate=0", text)
        for metric in METRICS:
            self.assertIn(metric+"=", text)

    def test_trace_budget_is_combined_without_changing_v1_sequence(self):
        text = NATIVE_SOURCES[3].read_text()
        self.assertEqual(text.count("sequence+pf_sequence>=MAX_EVENTS-1"), 2)
        self.assertEqual(text.count("byte_count+pf_bytes+len_trim(line)+1+256>MAX_BYTES"), 2)
        self.assertIn("' seq=',sequence+1", text)
        self.assertIn("' seq=',pf_sequence+1", text)

    def test_callbacks_required_before_any_child(self):
        if RUN_COMMAND is None or REGISTER_SOURCE is None:
            with self.assertRaises(RuntimeError):
                run(["must-not-execute"], HERE)

    def test_fixture_is_manufactured_only(self):
        for candidate in (False, True):
            text = full_driver(candidate)
            for forbidden in ("call FLUSP64", "call SPOT1P64", "call system", "execute_command_line"):
                self.assertNotIn(forbidden.lower(), text.lower())
            self.assertIn("cell=value; face=value", text)
        self.assertIn("call PF_DUAL_ROW", KERNEL_DRIVER)
        self.assertIn("call PF_SOURCE_TERM", KERNEL_DRIVER)

    def test_frozen_driver_unmodified_by_derivation(self):
        original = old.DRIVER
        full_driver(True)
        self.assertEqual(old.DRIVER, original)

    def test_metric_schema_unique(self):
        self.assertEqual(len(METRICS), 12)
        self.assertEqual(len(set(METRICS)), 12)

    def test_enabled_outer_guard_precedes_legacy_window_bypass(self):
        text = NATIVE_SOURCES[3].read_text().split("  subroutine equation_begin(", 1)[1]
        self.assertLess(text.index("unsupported_outer_or_inner_iteration"),
                        text.index("if(it>1.or.jt>30)"))

    def test_enabled_trace_limits_fail_closed(self):
        text = NATIVE_SOURCES[3].read_text()
        emit = text.split("  subroutine emit(line)", 1)[1].split("  end subroutine", 1)[0]
        forward = text.split("  subroutine forward_emit(line)", 1)[1].split("  end subroutine", 1)[0]
        self.assertLess(emit.index("forward_fail('trace_limit_v1')"), emit.index("diagnostics_enabled=.false."))
        self.assertLess(forward.index("forward_fail('trace_limit_forward')"), forward.index("diagnostics_enabled=.false."))

    def test_window_completion_stops_and_early_exit_is_not_admission(self):
        text = NATIVE_SOURCES[3].read_text()
        complete = text.split("'SPOT_PREFIX_FORWARD_V1 event=WINDOW_END'", 1)[1]
        self.assertIn("window_complete=1 scientific_admitted=0", complete)
        self.assertLess(complete.index("stop 0"), complete.index("diagnostics_enabled=.false."))
        early = text.split("  subroutine forward_it1_end(it,jt)", 1)[1].split("  end subroutine", 1)[0]
        self.assertIn("window_complete=0 scientific_admitted=0", early)
        self.assertIn("stop 0", early)
        self.assertIn("subroutine SPOT_PF_IT1_END(it,jt)", text)

    def test_static_one_sweep_stdout_budget_preserves_full_coverage(self):
        bound = stdout_upper_bound()
        self.assertEqual(bound["group_count"], 370)
        self.assertEqual(bound["rows_per_group"], 1536)
        self.assertLess(bound["stdout_upper_bytes"], 900*1024)
        self.assertGreater(bound["stdout_upper_bytes"], 370*(1000+700))

    def test_refusal_checks_reject_wrong_reason_and_duplicate_errors(self):
        correct = "SPOT_PREFIX_FORWARD_V1 event=ERROR seq=1 it=0 jt=0 reason=unsupported_outer_or_inner_iteration"
        self.assertEqual(error_record(correct, "SPOT_PREFIX_FORWARD_V1",
                                     "unsupported_outer_or_inner_iteration")["it"], "0")
        for malformed in (correct.replace("unsupported_outer_or_inner_iteration", "trace_limit_v1"),
                          correct+"\n"+correct,
                          correct.replace("SPOT_PREFIX_FORWARD_V1", "SPOT_EQUATION_V1"),
                          correct+" unexpected=1"):
            with self.subTest(malformed=malformed):
                with self.assertRaises(AssertionError):
                    error_record(malformed, "SPOT_PREFIX_FORWARD_V1", "unsupported_outer_or_inner_iteration")
        with self.assertRaises(AssertionError):
            error_record("SPOT_EQUATION_V1 event=ERROR reason=PF capture stage or order",
                         "SPOT_EQUATION_V1", "PF nontriangular prefix edge")

    def test_trace_fixtures_only_change_event_cap(self):
        original = NATIVE_SOURCES[3].read_text()
        for events in TRACE_CAP_CASES:
            self.assertEqual(capped_diagnostic(events).replace("MAX_EVENTS="+str(events), "MAX_EVENTS=4096"),
                             original)
        for events in (0, 3, 30, True, "1"):
            with self.subTest(events=events):
                with self.assertRaises(ValueError):
                    capped_diagnostic(events)


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not callable(RUN_COMMAND) or not callable(REGISTER_SOURCE):
            raise unittest.SkipTest("native fixtures require parent resource gate")
        cls.tmp = tempfile.TemporaryDirectory(prefix="spot-forward-diagnostic-")
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.directory = Path(cls.tmp.name)
        fc = os.environ.get("FC") or shutil.which("gfortran")
        if not fc:
            raise RuntimeError("registered Fortran compiler required")
        flags = [fc, "-O2", "-ffp-contract=off", "-fno-fast-math", "-fcheck=all", "-ffree-line-length-none"]
        # Copy new sources to the admitted workspace; register every dynamic
        # compiler input before the bounded callback is allowed to run.
        kernel = source_file(cls.directory, "prefix_forward_kernel.f90", NATIVE_SOURCES[2].read_text())
        diag = source_file(cls.directory, "prefix_forward_diagnostic.f90", NATIVE_SOURCES[3].read_text())
        kd = source_file(cls.directory, "kernel_driver.f90", KERNEL_DRIVER)
        kexe = cls.directory/"manufactured_forward_kernel"
        run(flags+[str(kernel), str(kd), "-o", str(kexe)], cls.directory)
        cls.kernel_output = run([str(kexe)], cls.directory).stdout
        if old.STUB.count("    k=fixture_group") != 1:
            raise AssertionError("frozen scatter fixture anchor changed")
        stub_text = old.STUB.replace("    k=fixture_group", "    k=fixture_group\n"
            "    if(fixture_mode=='reverse'.and.fixture_group==1) k=2")
        stub = source_file(cls.directory, "ganlib_fixture.f90", stub_text)
        baseline_driver = source_file(cls.directory, "baseline_driver.f90", full_driver(False))
        candidate_driver = source_file(cls.directory, "candidate_driver.f90", full_driver(True))
        cls.baseline = cls.directory/"manufactured_baseline"
        cls.exe = cls.directory/"manufactured_forward_diagnostic"
        run(flags+[str(stub), str(NATIVE_SOURCES[0]), str(NATIVE_SOURCES[1]), str(baseline_driver),
                   "-o", str(cls.baseline)], cls.directory)
        run(flags+[str(stub), str(NATIVE_SOURCES[0]), str(kernel), str(diag), str(candidate_driver),
                   "-o", str(cls.exe)], cls.directory)
        cls.baseline_output = run([str(cls.baseline), "disabled"], cls.directory).stdout
        cls.disabled_output = run([str(cls.exe), "disabled"], cls.directory).stdout
        cls.enabled_result = run([str(cls.exe), "on"], cls.directory)
        cls.enabled_output = cls.enabled_result.stdout
        cls.pf = [fields(line) for line in cls.enabled_output.splitlines()
                  if line.startswith("SPOT_PREFIX_FORWARD_V1 ")]
        cls.v1 = [fields(line) for line in cls.enabled_output.splitlines()
                  if line.startswith("SPOT_EQUATION_V1 ")]
        cls.trace_executables = {}
        for events in TRACE_CAP_CASES:
            capped = source_file(cls.directory, "cap_"+str(events)+"_diagnostic.f90", capped_diagnostic(events))
            exe = cls.directory/("manufactured_trace_cap_"+str(events))
            run(flags+[str(stub), str(NATIVE_SOURCES[0]), str(kernel), str(capped), str(candidate_driver),
                       "-o", str(exe)], cls.directory)
            cls.trace_executables[events] = exe

    def test_shared_kernel_driver_and_exact_reference_rows(self):
        output = self.kernel_output.splitlines()
        checks = next(int(line.split("=")[1]) for line in output if line.startswith("KERNEL_CHECKS="))
        self.assertGreaterEqual(checks, 45)
        expected = {
            "PREFIX": reference_row(True, 2, 2, 1., 4., 2., 3., 3.5, 3.),
            "LOOP": reference_row(True, 3, 2, 1., 4., 2., 5., 5.5, 5.),
            "LATER": reference_row(False, 2, 2, 1., 4., 2., 5., 5.5, 5.),
            "ROUNDING": reference_row(True, 2, 2, float(2**53), 2., 2., float(2**53), float(2**53), float(2**53))}
        for line in output:
            items = line.split()
            if items[0] in expected:
                self.assertEqual(tuple(map(float, items[1:])), expected.pop(items[0]))
        self.assertFalse(expected)

    def test_disabled_output_byte_for_byte_matches_frozen_v1(self):
        self.assertEqual(self.disabled_output, self.baseline_output)
        self.assertNotIn("SPOT_PREFIX_FORWARD", self.disabled_output)

    def test_first_sweep_stages_and_all_370_mixed_rows(self):
        self.assertEqual([int(r["seq"]) for r in self.pf], list(range(1, len(self.pf)+1)))
        self.assertEqual([int(r["stage"]) for r in self.pf if r["event"] == "STAGE"], [1, 2])
        groups = [r for r in self.pf if r["event"] == "GROUP"]
        self.assertEqual([int(r["group"]) for r in groups], list(range(1, 371)))
        self.assertEqual({int(r["rows"]) for r in groups}, {1536})
        for record in groups:
            self.assertEqual(record["first_forward"], str(int(int(record["group"]) <= 278)))
            self.assertEqual(record["old_assembly_gate"], "0")
            self.assertTrue(all(math.isfinite(float(record[name])) for name in METRICS))

    def test_early_natural_exit_stops_without_full_window_admission(self):
        end = [r for r in self.pf if r["event"] == "EARLY_NATURAL_END"]
        self.assertEqual(len(end), 1)
        self.assertEqual(end[0]["window_complete"], "0")
        self.assertEqual(end[0]["scientific_admitted"], "0")
        self.assertEqual(end[0]["it"], "1")
        self.assertEqual(end[0]["jt"], "1")
        self.assertEqual(end[0]["reason"], "natural_IT1_exit")
        self.assertEqual(self.enabled_result.returncode, 0)
        self.assertEqual(self.enabled_result.stderr.splitlines(), ["STOP 0"])
        self.assertEqual(fields(self.enabled_output.splitlines()[-1]), end[0])
        self.assertFalse(any(r["event"] == "WINDOW_END" for r in self.pf))
        self.assertNotIn("MANUFACTURED_STATE_CHECKSUM", self.enabled_output)

    def test_v1_original_residuals_and_l1_preserved(self):
        v1 = {int(r["group"]): r for r in self.v1 if r["event"] == "GROUP"}
        for r in self.pf:
            if r["event"] == "GROUP":
                frozen = v1[int(r["group"])]
                self.assertEqual(r["original_residual_inf"], frozen["residual_inf"])
                self.assertEqual(r["original_residual_L1"], frozen["residual_L1"])
                self.assertEqual(r["old_assembly_descriptive_inf"], frozen["rhs_assembly_gap_inf"])

    def test_loop_jt1_old_rhs_and_assigned_state_exactly_unchanged(self):
        def observations(output):
            return [line for line in output.splitlines() if line.startswith("FIXTURE_LOOP ")]
        baseline = observations(self.baseline_output)
        self.assertEqual(len(baseline), 92)
        self.assertEqual(observations(self.enabled_output), baseline)
        baseline_v1 = {int(r["group"]): r for line in self.baseline_output.splitlines()
            if line.startswith("SPOT_EQUATION_V1 ") and (r := fields(line))["event"] == "GROUP"}
        changed = []
        for r in self.v1:
            if r["event"] == "GROUP" and int(r["group"]) >= 279:
                b = baseline_v1[int(r["group"])]
                self.assertEqual(r["actual_solve_defect_inf"], b["actual_solve_defect_inf"])
                changed.append(r["residual_inf"] != b["residual_inf"])
        self.assertTrue(any(changed))

    def test_mixed_gap_separates_timing_from_formation_roundoff(self):
        groups = [r for r in self.pf if r["event"] == "GROUP" and 2 <= int(r["group"]) <= 278]
        self.assertTrue(any(float(r["old_assembly_descriptive_inf"]) > 1e-4 for r in groups))
        # This manufactured fixture reuses exactly the same source operation
        # order; no tolerance gate on a real runtime is inferred from this.
        self.assertEqual(max(float(r["physical_assembly_gap_inf"]) for r in groups), 0.)
        self.assertEqual(max(float(r["mixed_source_change_inf"]) for r in groups), 0.)

    def test_bad_stage_and_nontriangular_edges_rejected(self):
        for mode, (prefix, reason) in REJECTION_CASES.items():
            with self.subTest(mode=mode):
                result = run([str(self.exe), mode], self.directory, expected_success=False)
                self.assertEqual(result.returncode, 91)  # registered GANLIB XABORT fixture's exact exit
                self.assertEqual(result.stderr.splitlines(), ["STOP 91"])
                record = error_record(result.stdout, prefix, reason)
                self.assertNotIn(" event=GROUP", result.stdout)
                self.assertNotIn(" event=EARLY_NATURAL_END", result.stdout)
                if mode in ("wrong_outer", "wrong_jt"):
                    self.assertEqual((record["it"], record["jt"]), ("0", "0"))
                    self.assertNotIn(" event=BEGIN", result.stdout)
                elif mode == "incomplete_outer_end":
                    self.assertEqual((record["it"], record["jt"]), ("1", "1"))

    def test_both_trace_limit_branches_stop_with_exact_reason(self):
        for events, reason in TRACE_CAP_CASES.items():
            with self.subTest(events=events, reason=reason):
                result = run([str(self.trace_executables[events]), "on"], self.directory, expected_success=False)
                self.assertEqual(result.returncode, 91)
                self.assertEqual(result.stderr.splitlines(), ["STOP 91"])
                record = error_record(result.stdout, "SPOT_PREFIX_FORWARD_V1", reason)
                self.assertEqual((record["it"], record["jt"]), ("1", "1"))
                self.assertEqual(" event=BEGIN" in result.stdout, events == 2)
                self.assertNotIn(" event=GROUP", result.stdout)
                self.assertNotIn(" event=EARLY_NATURAL_END", result.stdout)
                self.assertNotIn(" event=WINDOW_END", result.stdout)
                self.assertLess(len(result.stdout.encode()), 1024)


if __name__ == "__main__":
    unittest.main(verbosity=2)
