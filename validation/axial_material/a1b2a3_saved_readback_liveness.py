"""Explicit saved-only parse derivation; old modules and gates stay unchanged.

Only dead input buffers are released before each existing child parse call.
Compiled filenames and private namespaces identify this real factory file.
"""
import ast
import copy
import hashlib
import os
from pathlib import Path
import stat

CHAIN = ('upstream279','upstream282','upstream285','upstream288','upstream291',
         'upstream294','upstream297','upstream300','upstream303','upstream306',
         'upstream','donorflow','sourceterm','grouped','residual')
ROOT = Path('${SPOT_ROOT}/validation/axial_material')
HOLDER, NEXT = '_recovery_input_holder', '_recovery_next_parse'


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def _identity(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]


def _source(module, name, pins):
    path = ROOT / ('a1b2a3_axial_'+name+'_readback.py')
    need(Path(module.__file__).resolve() == path, 'fixed original reader path')
    pin = pins[str(path)]
    for part in (path,*path.parents):
        need(not part.is_symlink(), 'reader symlink')
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:
        before=os.fstat(f.fileno());data=f.read(262145)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and len(data)<262144,
             'original reader file type/size')
        actual=dict(path=str(path),size_bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),identity=_identity(before))
        need(actual==pin and _identity(before)==_identity(os.fstat(f.fileno()))==_identity(path.stat()),'original reader pin changed')
    fns=[n for n in ast.parse(data).body if isinstance(n,ast.FunctionDef) and n.name=='parse']
    need(len(fns)==1 and module.parse.__globals__ is module.__dict__ and
         module.parse.__module__==module.__name__ and Path(module.parse.__code__.co_filename).resolve()==path,
         'original parse provenance')
    return fns[0]


def derive_readers(root_module, source_pins, checkpoint=lambda:None):
    """Return (derived top parse, proof); no parse is executed by this factory."""
    layers=[];module=root_module
    for i,name in enumerate(CHAIN):
        checkpoint();fn=_source(module,name,source_pins)
        if i==len(CHAIN)-1:
            bottom=module.parse
            break
        calls=[(j,n) for j,n in enumerate(fn.body) if isinstance(n,ast.Assign) and
               isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Attribute) and n.value.func.attr=='parse']
        need(len(calls)==1,'one original delegation')
        j,original=calls[0];call=original.value
        need(isinstance(call.func.value,ast.Name) and len(call.args)==1 and not call.keywords,'delegation shape')
        join=call.args[0]
        need(isinstance(join,ast.Call) and isinstance(join.func,ast.Attribute) and
             isinstance(join.func.value,ast.Constant) and join.func.value.value=='\n' and
             join.func.attr=='join' and len(join.args)==1 and isinstance(join.args[0],ast.Name) and not join.keywords,'exact join')
        buffer=join.args[0].id;dead={'text','lines',buffer}
        need(buffer in {'base_lines','phase_lines'},'known filtered buffer')
        need(not any(isinstance(n,ast.Name) and n.id in dead and isinstance(n.ctx,ast.Load)
                     for s in fn.body[j+1:] for n in ast.walk(s)),'dead buffers used after delegation')
        need(not any(isinstance(n,ast.Name) and n.id in {HOLDER,NEXT,'eval','exec','locals','globals','vars'}
                     for n in ast.walk(fn)),'new local collision or reflective access')
        before=ast.dump(fn);derived=copy.deepcopy(fn)
        nodes=ast.parse(f"{HOLDER} = [0]\ndel text, lines, {buffer}\nx = {NEXT}({HOLDER}.pop())\ndel {HOLDER}").body
        nodes[0].value.elts[0]=copy.deepcopy(join)
        nodes[2].targets=copy.deepcopy(original.targets)
        derived.body[j:j+1]=nodes
        restored=copy.deepcopy(derived);restored.body[j:j+4]=[copy.deepcopy(original)]
        need(ast.dump(restored)==before,'reverse derivation differs from original AST')
        layers.append((module,derived,dict(profile=name,source_pin=source_pins[str(ROOT/('a1b2a3_axial_'+name+'_readback.py'))],
            original_parse_ast_sha256=hashlib.sha256(before.encode()).hexdigest(),reverse_ast_exact=True)))
        module=getattr(module,call.func.value.id)
    parse=bottom;proof=[]
    for module,fn,item in reversed(layers):
        namespace=dict(module.__dict__)
        namespace.update(__file__=str(Path(__file__).resolve()),__name__=__name__)
        namespace[NEXT]=parse
        code=compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(Path(__file__).resolve()),'exec')
        exec(code,namespace)
        parse=namespace['parse'];proof.insert(0,item)
    checkpoint()
    return parse,dict(transformed_layers=len(proof),original_residual_unchanged=True,
        original_modules_unmodified=True,derived_code_filename=str(Path(__file__).resolve()),layers=proof)
