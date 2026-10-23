"""Small fixture-factory regressions; no Host execution or large gap fixture."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import types
import unittest
from unittest import mock

import a1b2a3_synthetic_liveness as factory
import test_a1b2a3_axial_upstream279 as original


def pin(path):
    data = path.read_bytes()
    s = path.stat()
    return dict(path=str(path), size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                identity=[s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
                          s.st_mtime_ns, s.st_ctime_ns])


class SyntheticFactoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        names = ['test_a1b2a3_axial_'+p for p in (*factory.FIXTURES, 'grouped')]
        names += ['a1b2a3_axial_'+p+'_readback' for p in factory.live.CHAIN]
        cls.modules = [sys.modules[n] for n in names]
        cls.pins = {str(Path(m.__file__)): pin(Path(m.__file__)) for m in cls.modules}
        cls.before = [(m, dict(m.__dict__)) for m in cls.modules]
        log, parse, cls.proof = factory.derive_fixture(original, cls.pins)
        cls.log, cls.parse = staticmethod(log), staticmethod(parse)

    def test_small_fixture_bytes_and_full_readback_match(self):
        events = original.fixture.continuing(2)
        old, new = original.source_log(events), self.log(events)
        self.assertEqual(new, old)
        canonical = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False, allow_nan=False)
        self.assertEqual(canonical(self.parse(new)), canonical(original.upstream279.parse(old)))

    def test_frozen_fixture_bytes_match(self):
        events = (original.prefix()+[original.phase('OUTER_BEGIN', 1)] +
                  original.inner(1, 1, 1., begin=282, end=282))
        self.assertEqual(self.log(events), original.source_log(events))

    def test_mutation_and_original_refusal_match(self):
        def mutation(rows):
            original.point_change(rows, 2, 1., 1.)
        events = original.fixture.continuing(2)
        old, new = original.source_log(events, mutation), self.log(events, mutation)
        self.assertEqual(new, old)
        errors = []
        for parse in (original.upstream279.parse, self.parse):
            with self.assertRaises(original.upstream279.Upstream279Refusal) as caught:
                parse(new)
            errors.append((type(caught.exception), str(caught.exception)))
        self.assertEqual(errors[0], errors[1])
        self.assertIn('adjacent printed', errors[0][1])

    def test_all_inverse_proofs_and_private_namespaces(self):
        self.assertEqual(self.proof['transformed_fixture_layers'], 13)
        self.assertEqual([r['profile'] for r in self.proof['layers']], list(factory.FIXTURES))
        self.assertTrue(all(r['reverse_ast_exact'] for r in self.proof['layers']))
        self.assertEqual(self.proof['reader_derivation']['transformed_layers'], 14)
        self.assertTrue(self.proof['grouped_fixture_unchanged'])
        fn = self.log
        for profile in factory.FIXTURES:
            module = sys.modules['test_a1b2a3_axial_'+profile]
            self.assertIsNot(fn.__globals__, module.__dict__)
            self.assertEqual(Path(fn.__code__.co_filename), Path(factory.__file__))
            fn = fn.__globals__[factory.BASE]
            if factory.PREVIOUS in fn.__globals__:
                fn = fn.__globals__[factory.PREVIOUS]
        self.assertIs(fn, sys.modules['test_a1b2a3_axial_grouped'].group_log)
        for module, before in self.before:
            self.assertEqual(set(module.__dict__), set(before))
            self.assertTrue(all(module.__dict__[k] is v for k, v in before.items()))

    def test_bad_fixture_and_reader_pins_are_refused(self):
        for module in (original, original.upstream279):
            key = str(Path(module.__file__))
            for field, value in [('sha256', '0'*64), ('identity', [0]*7), ('path', '/wrong')]:
                pins = copy.deepcopy(self.pins); pins[key][field] = value
                with self.subTest(module=module.__name__, field=field), self.assertRaises(ValueError):
                    factory.derive_fixture(original, pins)
            pins = dict(self.pins); del pins[key]
            with self.assertRaises(KeyError): factory.derive_fixture(original, pins)

    def test_checkpoint_refusal_propagates(self):
        def stop(): raise RuntimeError('budget refused')
        with self.assertRaisesRegex(RuntimeError, 'budget refused'):
            factory.derive_fixture(original, self.pins, stop)

    def test_unsafe_fixture_ast_is_refused(self):
        source = factory._fixture_source
        for kind in ('later_load', 'lazy', 'duplicate', 'reflection', 'wrong_base'):
            def changed(module, profile, pins):
                tree, actual = source(module, profile, pins)
                if profile != factory.FIXTURES[0]: return tree, actual
                fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'source_log')
                if kind == 'later_load': fn.body.append(ast.parse('parsed').body[0])
                elif kind == 'lazy': fn.body[2].value.value = ast.parse('lambda: parsed', mode='eval').body
                elif kind == 'duplicate': fn.body.insert(2, copy.deepcopy(fn.body[1]))
                elif kind == 'reflection': fn.body.append(ast.parse('locals()').body[0])
                else: fn.body[0].value.func = ast.Name(id='unknown_base', ctx=ast.Load())
                return tree, actual
            with self.subTest(kind=kind), mock.patch.object(factory, '_fixture_source', changed):
                with self.assertRaises(ValueError): factory.derive_fixture(original, self.pins)

    def test_function_provenance_and_namespace_collision_are_refused(self):
        tree = ast.parse(Path(original.__file__).read_bytes())
        shadow = types.ModuleType(original.__name__)
        shadow.__dict__.update(original.__dict__)
        with self.assertRaises(ValueError): factory._function(shadow, tree, 'source_log')
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'source_log')
        fn.args.args.append(ast.arg(arg=factory.BASE))
        with self.assertRaises(ValueError): factory._function(original, tree, 'source_log')


if __name__ == '__main__': unittest.main()
