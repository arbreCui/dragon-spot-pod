"""Explicit, source-pinned derivation of the synthetic fixture generators.

No fixture or parser runs here. Original modules are never patched. The only
source_log changes are two explicit call targets and release of parsed after
its eager checks projection. Existing base_log transformations are preserved.
"""
import ast
import copy
import hashlib
import os
from pathlib import Path
import stat
import sys
import types

import a1b2a3_saved_readback_liveness as live

FIXTURES = live.CHAIN[:-2]
BASE, PARSE, PREVIOUS = ('_synthetic_fixture_base', '_synthetic_fixture_parse',
                         '_synthetic_fixture_previous')
RESERVED = {BASE, PARSE, PREVIOUS}
REFLECTION = {'eval', 'exec', 'locals', 'globals', 'vars'}


def _need(ok, reason):
    if not ok:
        raise ValueError(reason)


def _fixture_source(module, profile, pins):
    path = live.ROOT / ('test_a1b2a3_axial_' + profile + '.py')
    _need(isinstance(module, types.ModuleType) and
          Path(module.__file__).resolve() == path, 'fixed original fixture path')
    for part in (path, *path.parents):
        _need(not part.is_symlink(), 'fixture symlink')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        before = os.fstat(stream.fileno())
        data = stream.read(262145)
        _need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
              len(data) < 262144, 'fixture file type/size')
        actual = dict(path=str(path), size_bytes=len(data),
                      sha256=hashlib.sha256(data).hexdigest(),
                      identity=live._identity(before))
        _need(actual == pins[str(path)] and live._identity(before) ==
              live._identity(os.fstat(stream.fileno())) == live._identity(path.stat()),
              'original fixture pin changed')
    return ast.parse(data), actual


def _function(module, tree, name):
    found = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    value = module.__dict__.get(name)
    _need(len(found) == 1 and isinstance(value, types.FunctionType) and
          value.__globals__ is module.__dict__ and value.__module__ == module.__name__ and
          Path(value.__code__.co_filename).resolve() == Path(module.__file__).resolve()
          and value.__closure__ is None, 'original fixture function provenance')
    node = found[0]
    _need(not node.decorator_list and not RESERVED.intersection(module.__dict__),
          'decorator or private namespace collision')
    _need(not any((isinstance(n, ast.Name) and n.id in RESERVED | REFLECTION) or
                  (isinstance(n, ast.arg) and n.arg in RESERVED) or
                  isinstance(n, (ast.Global, ast.Nonlocal, ast.Yield, ast.YieldFrom,
                                 ast.Await)) for n in ast.walk(node)),
          'fixture reflection, suspension, or private name collision')
    return node


def _reference(module, expression):
    """Resolve only existing module attributes, without eval or descriptor calls."""
    if isinstance(expression, ast.Name):
        return module.__dict__[expression.id]
    _need(isinstance(expression, ast.Attribute), 'explicit module reference')
    parent = _reference(module, expression.value)
    _need(isinstance(parent, types.ModuleType), 'reference parent must be module')
    return parent.__dict__[expression.attr]


def _single_assignment(function, name):
    matches = [(i, n) for i, n in enumerate(function.body)
               if isinstance(n, ast.Assign) and len(n.targets) == 1 and
               isinstance(n.targets[0], ast.Name) and n.targets[0].id == name]
    _need(len(matches) == 1, 'one ' + name + ' assignment')
    return matches[0]


def _base_wrapper(module, tree):
    """Keep even the upstream fixed-coordinate rewrite, changing one callee."""
    original = _function(module, tree, 'base_log')
    calls = [n for n in ast.walk(original) if isinstance(n, ast.Call) and
             isinstance(n.func, ast.Attribute) and n.func.attr == 'source_log']
    _need(len(calls) == 1 and isinstance(calls[0].func.value, ast.Name),
          'one explicit base_log predecessor')
    derived = copy.deepcopy(original)
    changed = [n for n in ast.walk(derived) if isinstance(n, ast.Call) and
               isinstance(n.func, ast.Attribute) and n.func.attr == 'source_log'][0]
    changed.func = ast.Name(id=PREVIOUS, ctx=ast.Load())
    restored = copy.deepcopy(derived)
    replacement = [n for n in ast.walk(restored) if isinstance(n, ast.Call) and
                   isinstance(n.func, ast.Name) and n.func.id == PREVIOUS]
    _need(len(replacement) == 1, 'one base_log replacement')
    replacement[0].func = copy.deepcopy(calls[0].func)
    _need(ast.dump(restored) == ast.dump(original), 'base_log reverse AST differs')
    return derived, calls[0].func, hashlib.sha256(ast.dump(original).encode()).hexdigest()


def _compile(module, function, bindings):
    namespace = dict(module.__dict__)
    filename = str(Path(__file__).resolve())
    namespace.update(__file__=filename, __name__=__name__, **bindings)
    code = compile(ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[])),
                   filename, 'exec')
    exec(code, namespace)
    return namespace[function.name]


def derive_fixture(root_test_module, source_pins, checkpoint=lambda: None):
    """Return (derived source_log, derived top parse, reversible-AST proof).

    Required pins cover all 13 fixtures, the unchanged grouped fixture, and
    all 15 readers. Callers must keep original tests using mocks on originals;
    this derivation does not redirect their patch targets.
    """
    checkpoint()
    top, reader_proof = live.derive_readers(root_test_module.upstream279,
                                          source_pins, checkpoint)
    readers = {}
    current = top
    for index, profile in enumerate(live.CHAIN):
        readers[profile] = current
        if index + 1 < len(live.CHAIN):
            current = current.__globals__[live.NEXT]

    module = root_test_module
    layers = []
    for index, profile in enumerate(FIXTURES):
        checkpoint()
        tree, pin = _fixture_source(module, profile, source_pins)
        original = _function(module, tree, 'source_log')
        bi, base = _single_assignment(original, 'base')
        pi, parsed = _single_assignment(original, 'parsed')
        ci, checks = _single_assignment(original, 'checks')
        _need((bi, pi, ci) == (0, 1, 2) and isinstance(base.value, ast.Call) and
              isinstance(parsed.value, ast.Call) and isinstance(checks.value, ast.DictComp),
              'original eager base/parsed/checks sequence')
        _need(ast.dump(parsed.value.args[0]) == ast.dump(ast.Name(id='base', ctx=ast.Load()))
              and len(parsed.value.args) == 1 and not parsed.value.keywords,
              'original parser reads complete base')
        _need(not any(isinstance(n, ast.Name) and n.id == 'parsed'
                      for statement in original.body[ci + 1:] for n in ast.walk(statement)),
              'parsed referenced after checks')
        _need(not any(isinstance(n, (ast.Lambda, ast.GeneratorExp, ast.Yield, ast.YieldFrom))
                      for n in ast.walk(checks)), 'lazy checks capture')
        actual_parse = _reference(module, parsed.value.func)
        expected = live.ROOT / ('a1b2a3_axial_' + live.CHAIN[index + 1] + '_readback.py')
        _need(isinstance(actual_parse, types.FunctionType) and
              Path(actual_parse.__code__.co_filename).resolve() == expected and
              actual_parse is sys.modules[actual_parse.__module__].parse and
              actual_parse.__globals__ is sys.modules[actual_parse.__module__].__dict__,
              'correct original predecessor reader')

        wrapper, wrapper_sha = None, None
        predecessor = base.value.func
        if isinstance(predecessor, ast.Name):
            _need(predecessor.id == 'base_log', 'known base wrapper')
            wrapper, predecessor, wrapper_sha = _base_wrapper(module, tree)
        _need(isinstance(predecessor, ast.Attribute) and
              isinstance(predecessor.value, ast.Name), 'explicit predecessor fixture')
        child = _reference(module, predecessor.value)
        target = 'group_log' if index == len(FIXTURES) - 1 else 'source_log'
        _need(predecessor.attr == target, 'correct predecessor function')

        derived = copy.deepcopy(original)
        derived.body[bi].value.func = ast.Name(id=BASE, ctx=ast.Load())
        derived.body[pi].value.func = ast.Name(id=PARSE, ctx=ast.Load())
        derived.body.insert(ci + 1, ast.Delete(targets=[ast.Name(id='parsed', ctx=ast.Del())]))
        restored = copy.deepcopy(derived)
        _need(ast.dump(restored.body.pop(ci + 1)) ==
              ast.dump(ast.parse('del parsed').body[0]), 'one exact parsed release')
        restored.body[bi].value.func = copy.deepcopy(base.value.func)
        restored.body[pi].value.func = copy.deepcopy(parsed.value.func)
        _need(ast.dump(restored) == ast.dump(original), 'source_log reverse AST differs')
        layers.append((module, derived, wrapper, readers[live.CHAIN[index + 1]],
                       dict(profile=profile, source_pin=pin, reverse_ast_exact=True,
                            original_source_log_ast_sha256=hashlib.sha256(ast.dump(original).encode()).hexdigest(),
                            base_log_ast_sha256=wrapper_sha)))
        module = child

    grouped_tree, grouped_pin = _fixture_source(module, 'grouped', source_pins)
    _function(module, grouped_tree, 'group_log')
    source_log = module.group_log
    proof = []
    for module, function, wrapper, parser, item in reversed(layers):
        base = source_log if wrapper is None else _compile(module, wrapper, {PREVIOUS: source_log})
        source_log = _compile(module, function, {BASE: base, PARSE: parser})
        proof.insert(0, item)
    checkpoint()
    return source_log, top, dict(transformed_fixture_layers=len(proof), layers=proof,
        grouped_fixture_pin=grouped_pin, grouped_fixture_unchanged=True,
        original_modules_unmodified=True, derived_code_filename=str(Path(__file__).resolve()),
        reader_derivation=reader_proof)
