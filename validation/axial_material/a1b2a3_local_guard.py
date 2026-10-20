"""Explicit new-machine loading of the original OwnRSS/SerialExecutor guard.

No Host, preparation, or numerical stage runs on import.  The original classes
are loaded from their pinned files, never copied, subclassed, or monkeypatched.
The caller supplies the resource contract and separately authorizes each stage.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import sys
import threading
import weakref

import preflight_a1b2a3_local as pf

ROOT = Path(__file__).resolve().parents[2]
AXIAL = ROOT / "validation/axial_material"
ART = ROOT / "validation/artifacts"
RECOVERED = AXIAL / "root64_epoch_recovery_20261011/streaming_full_ledger_serializer_min5_source_bundle_v1_20261013"
FULL = AXIAL / "qualify_refined_AAA_layered_full.py"
PARENT = RECOVERED / "runtime/production_runner.py"
HELPER = AXIAL / "prepare_qualified_AB_source_factor_production.py"
OLD_HELPER = RECOVERED / "prepare_qualified_AB_source_factor_production.py"
BOUNDED = ART / "axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/runtime/run_bounded_dragon.py"
EXPECTED = {
    FULL: "70516d764e05cffa6e82e780a991ff64e56b9c29bc99f3f1b18bcb0ff63195c6",
    PARENT: "b8418e994a3765540dd6e0f36970c80a166813d4d75c39943c7b7dbfb359176d",
    HELPER: "619ed1e3115e0f9f25fd20cc259d384891f2fff52d913acebd5d9ca8f39d5743",
    OLD_HELPER: "16e4b6f213689a01e6b957f93370c39692526f56fd1e613c4541e4b17e676e8d",
    BOUNDED: "bc4ff7a5dc82ed023b726f2304b6a298954f54d7891414925b7d6d68dd80cf09",
    AXIAL / "production_inputs.py": "92bf4e8955fda48e9547cc29afb7aad7cc262ba91ffbd536cb94df02d735346e",
}
THREAD_KEYS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS")
_RUNNERS = weakref.WeakKeyDictionary()
_EXECUTION_LOCK = threading.Lock()


def pin(path, expected=None):
    result = pf.stable_pin(Path(path).absolute())
    if expected and result["sha256"] != expected:
        raise ValueError("guard source changed: " + str(path))
    return result


def _load(path, name):
    original = pin(path, EXPECTED.get(path))
    if name in sys.modules:
        module = sys.modules[name]
        if Path(module.__file__).resolve() != path.resolve():
            raise ValueError("conflicting existing module: " + name)
    else:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            del sys.modules[name]
            raise
    if pin(path, EXPECTED.get(path)) != original:
        raise ValueError("source changed across import: " + name)
    return module


def _definition(path, name):
    source = path.read_text()
    nodes = [node for node in ast.parse(source).body
             if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name]
    if len(nodes) != 1:
        raise ValueError("unique original definition required: " + name)
    return ast.get_source_segment(source, nodes[0])


def load_guards():
    """Return (original_full_module, original_production_module, evidence).

    The current top-level helper computes its root from __file__. Its admission
    function is byte-identical to the historical hardcoded-path helper.  We do
    not invoke either helper's modules(), which would choose a different parent.
    """
    if sys.flags.optimize or os.environ.get("PYTHONOPTIMIZE") or sys.getprofile():
        raise ValueError("unoptimized, unprofiled guard interpreter required")
    if any(os.environ.get(key) != "1" for key in THREAD_KEYS):
        raise ValueError("all declared thread limits must equal 1 before guard imports")
    sys.dont_write_bytecode = True
    inputs = {str(path): pin(path, wanted) for path, wanted in EXPECTED.items()}
    original_admission = _definition(OLD_HELPER, "guard_admission")
    if original_admission != _definition(HELPER, "guard_admission"):
        raise ValueError("historical guard_admission function differs")
    # Preload the exact parent so dependent normal imports bind its real class.
    _load(AXIAL / "production_inputs.py", "production_inputs")
    production = _load(PARENT, "production_runner")
    for directory in (AXIAL, ROOT / "validation/iterative"):
        if str(directory) not in sys.path:
            sys.path.insert(0, str(directory))
    full = _load(FULL, "a1b2a3_original_full_guard")
    helper = _load(HELPER, "a1b2a3_original_guard_helper")
    if (full.OwnRSSSerialExecutor.__bases__ != (production.SerialExecutor,)
            or full.OwnRSSSerialExecutor.__init__ is not production.SerialExecutor.__init__
            or full.OwnRSSSerialExecutor.execute is not production.SerialExecutor.execute):
        raise ValueError("original guard class/MRO/method binding differs")
    historical_files = [pin(path) for path in helper.guard_admission(full)]
    # Capture the normally imported local dependency closure for caller pinning.
    dependency_paths = set()
    for module in list(sys.modules.values()):
        path = getattr(module, "__file__", None)
        if path:
            path = Path(path).resolve()
            if path.suffix == ".py" and path.is_relative_to(ROOT):
                dependency_paths.add(path)
    proof = dict(schema="A1B2A3_ORIGINAL_GUARD_NEW_MACHINE_BINDING_V1",
        sources=inputs, historical_live_guard_evidence=historical_files,
        original_classes_and_MRO_reused=True, class_text_sha256=hashlib.sha256(
            _definition(FULL, "OwnRSSSerialExecutor").encode()).hexdigest(),
        guard_admission_function_byte_identical=True,
        guard_admission_function_sha256=hashlib.sha256(original_admission.encode()).hexdigest(),
        helper_path_selection="Current original helper uses __file__ root; historical helper guard_admission text is unchanged. No helper globals were patched.",
        production_parent=str(PARENT), own_rss_source=str(FULL),
        bounded_source=inputs[str(BOUNDED)], python_executable=sys.executable,
        python_version=sys.version, local_import_dependencies=[pin(p) for p in sorted(dependency_paths)],
        historical_host_executed=False, historical_helpers_modules_invoked=False,
        original_host_full_admission_replayed=False,
        new_machine_guard_controls_completed=False,
        physics_qualified=False, production_execution_authorized=False)
    return full, production, proof


def create_runner(work, case, resources, total_seconds=1800):
    """Build the original runner in caller-owned fresh work, without a child.

    resources.check() must enforce the caller's own Host/disk contract.  The
    runner always retains the original 512 MiB own-child RSS and group watchdog.
    """
    if not math.isfinite(total_seconds) or not 0 < total_seconds <= 1800:
        raise ValueError("whole wall cap must be positive and at most 1800 seconds")
    if not isinstance(case, str) or Path(case).name != case or case in (".", ".."):
        raise ValueError("one plain case directory name required")
    if not callable(getattr(resources, "check", None)):
        raise ValueError("an explicit resource contract with check() is required")
    work = Path(work).absolute()
    if not work.is_dir() or any(p.is_symlink() for p in (work, *work.parents)):
        raise ValueError("existing ordinary caller-owned work directory required")
    full, production, proof = load_guards()
    resources.check()
    runtime = work / "runtime"
    runtime.mkdir(exist_ok=True)
    target = runtime / "run_bounded_dragon.py"
    if target.exists() or target.is_symlink():
        pin(target, EXPECTED[BOUNDED])
    else:
        with BOUNDED.open("rb") as source, target.open("xb") as destination:
            shutil.copyfileobj(source, destination)
        pin(target, EXPECTED[BOUNDED])
    (work / case).mkdir(exist_ok=True)
    if (work / case / "stages.json").exists():
        raise ValueError("fresh case required; previous stage records cannot be reused")
    runner = full.OwnRSSSerialExecutor(work, total_seconds, case, resources)
    if (type(runner) is not full.OwnRSSSerialExecutor or runner.resources is not resources
            or Path(runner.bounded.__file__).resolve() != target):
        raise ValueError("genuine runner/bounded binding required")
    runner.env["NUMEXPR_NUM_THREADS"] = "1"
    proof["work_bounded_copy"] = pin(target, EXPECTED[BOUNDED])
    _RUNNERS[runner] = dict(failed=False, used_labels=set(), proof=proof)
    return runner


def runner_proof(runner):
    return _RUNNERS[runner]["proof"]


def execute_short(runner, directory, label, command, cap=20, marker=None, deck=None):
    """One serial original-guard invocation; no retry or timeout relaxation.

    At most one supervised workload runs in this process. The original liveness
    watchdog and short /bin/ps observations are guard helpers, not workloads.
    Cleanup retains the original 5-second TERM grace. Future engineering stages
    are deliberately outside this short-test API.
    """
    if not math.isfinite(cap) or not 0 < cap <= 20:
        raise ValueError("short stage cap must be positive and at most 20 seconds")
    state = _RUNNERS.get(runner)
    if state is None or state["failed"]:
        raise ValueError("fresh registered runner required; failed families cannot continue")
    directory = Path(directory).absolute()
    if not directory.is_relative_to(runner.work) or any(p.is_symlink() for p in (directory, *directory.parents)):
        raise ValueError("ordinary stage directory within owned work required")
    if not isinstance(label, str) or Path(label).name != label or label in (".", ".."):
        raise ValueError("plain stage label required")
    if not isinstance(command, list) or not command or not all(isinstance(x, str) for x in command):
        raise ValueError("explicit command argv list required")
    if deck and (Path(deck).name != deck or (directory / deck).is_symlink()):
        raise ValueError("ordinary local deck filename required")
    key = (str(directory), label)
    if key in state["used_labels"]:
        raise ValueError("each short stage may run once only")
    if not _EXECUTION_LOCK.acquire(blocking=False):
        raise RuntimeError("single supervised workload budget already in use")
    state["used_labels"].add(key)
    try:
        try:
            return runner.execute(directory, label, command, cap, marker=marker, deck=deck)
        except BaseException:
            state["failed"] = True
            raise
    finally:
        try:
            watchdog = directory / (label + ".watchdog.json")
            if watchdog.exists():
                receipt = json.loads(watchdog.read_text())
                if runner.bounded.process_group_exists(receipt["pid"]):
                    state["failed"] = True
                    runner.bounded.terminate_process_group(receipt["pid"], runner.bounded.TERM_GRACE_SECONDS)
                    raise RuntimeError("own child group survived original guard cleanup")
        finally:
            _EXECUTION_LOCK.release()
