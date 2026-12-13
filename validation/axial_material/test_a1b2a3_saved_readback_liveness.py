"""Pure reader tests; no Host verification."""
import ast, copy, hashlib, json, sys, unittest
from pathlib import Path
from unittest import mock
import a1b2a3_saved_readback_liveness as live
import a1b2a3_axial_upstream279_readback as original
import test_a1b2a3_axial_upstream279 as fixture


def pin(path):
    data=path.read_bytes();s=path.stat()
    return dict(path=str(path),size_bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
        identity=[s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns])


class LivenessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules=[sys.modules['a1b2a3_axial_'+n+'_readback'] for n in live.CHAIN]
        cls.pins={str(Path(m.__file__)):pin(Path(m.__file__)) for m in cls.modules}
        cls.before=[dict(m.__dict__) for m in cls.modules]
        fn,cls.proof=live.derive_readers(original,cls.pins)
        cls.derived=staticmethod(fn)
        cls.text=fixture.source_log(fixture.fixture.continuing(2))

    def equal(self,text):
        def outcome(fn):
            try:return ('value',json.dumps(fn(text),sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')))
            except ValueError as e:return ('error',type(e),str(e))
        a=outcome(original.parse);b=outcome(self.derived)
        self.assertEqual(a,b)
        return a[0]

    def test_all_fields_and_scalar_types_match(self):
        self.assertEqual(self.equal(self.text),'value')

    def test_empty_unicode_crlf_and_cut_tail_match(self):
        for text in ('','\n','Unicode \u6ce8\u91ca\n',self.text.replace('\n','\r\n'),self.text[:-13]):
            with self.subTest(length=len(text)):self.equal(text)

    def test_bad_sequence_version_field_nonfinite(self):
        for old,new in [('SPOT_UPSTREAM279_V1 seq=1 ','SPOT_UPSTREAM279_V1 seq=2 '),
                        ('SPOT_UPSTREAM279_V1','SPOT_UPSTREAM279_V2'),
                        ('event=STATE ','event=STATE extra=1 '),
                        ('old=0.0000000000000000E+000','old=NaN')]:
            text=self.text.replace(old,new,1);self.assertNotEqual(text,self.text)
            with self.subTest(replacement=new):self.assertEqual(self.equal(text),'error')

    def test_original_bottom_refusal_is_preserved(self):
        self.assertEqual(self.equal(self.text.replace('SPOT_RESIDUAL_V1 seq=1 ','SPOT_RESIDUAL_V1 seq=2 ',1)),'error')

    def test_type_encoding_line_and_line_count_limits_match(self):
        for text in (None,b'', '\ud800','x'*4097,'\n'*100001):
            with self.subTest(kind=type(text).__name__):self.assertEqual(self.equal(text),'error')

    def test_all_reverse_proofs_and_private_namespaces(self):
        self.assertEqual(self.proof['transformed_layers'],14)
        self.assertTrue(self.proof['original_residual_unchanged'])
        self.assertTrue(all(x['reverse_ast_exact'] for x in self.proof['layers']))
        for m,before in zip(self.modules,self.before):
            self.assertEqual(set(m.__dict__),set(before))
            self.assertTrue(all(m.__dict__[k] is v for k,v in before.items()))
        fn=self.derived
        for m in self.modules[:-1]:
            self.assertIsNot(fn.__globals__,m.__dict__)
            self.assertEqual(Path(fn.__code__.co_filename),Path(live.__file__))
            fn=fn.__globals__[live.NEXT]
        self.assertIs(fn,self.modules[-1].parse)

    def test_bad_hash_identity_missing_pin_are_refused(self):
        key=str(Path(original.__file__))
        for field,value in [('sha256','0'*64),('identity',[0]*7),('path','/wrong')]:
            pins=copy.deepcopy(self.pins);pins[key][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):live.derive_readers(original,pins)
        pins=dict(self.pins);del pins[key]
        with self.assertRaises(KeyError):live.derive_readers(original,pins)

    def test_checkpoint_refusal_propagates(self):
        def stop():raise RuntimeError('budget refused')
        with self.assertRaisesRegex(RuntimeError,'budget refused'):live.derive_readers(original,self.pins,stop)

    def test_unsafe_derivations_refused(self):
        source=live._source
        for kind in ('load','reflection','duplicate','join'):
            def changed(module,name,pins):
                fn=source(module,name,pins)
                if name!=live.CHAIN[0]:return fn
                call=next(x for x in fn.body if isinstance(x,ast.Assign) and isinstance(x.value,ast.Call) and isinstance(x.value.func,ast.Attribute) and x.value.func.attr=='parse')
                if kind=='load':fn.body.append(ast.parse('text').body[0])
                elif kind=='reflection':fn.body.insert(0,ast.parse('locals()').body[0])
                elif kind=='duplicate':fn.body.append(copy.deepcopy(call))
                else:call.value.args[0].func.value.value='|'
                return fn
            with self.subTest(kind=kind),mock.patch.object(live,'_source',changed),self.assertRaises(ValueError):
                live.derive_readers(original,self.pins)


if __name__=='__main__':unittest.main()
