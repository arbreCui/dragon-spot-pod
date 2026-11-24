"""Tiny exact manufactured models for an equation-preserving first sweep.

This module accepts at most eight groups with blocks of dimension at most
three. It reads no files and contains no transport, native solver, or launch
entry. Its algebraic results cannot establish real SPOT speed or convergence.

The system is D[g] x[g] = q[g] + sum(C[g][j] x[j], j != g).
Groups use zero-based indices; ``prefix`` is the number of leading groups.
Each C entry is None or a recipient-by-donor matrix. Nonzero prefix edges
must have donor < recipient. Nonzero self terms belong in D and are refused.
"""
from __future__ import annotations

from fractions import Fraction
import math

MAX_GROUPS = 8
MAX_DIMENSION = 3
MAX_SCALAR_BITS = 4096


class ModelError(ValueError):
    pass


def _need(condition, message):
    if not condition:
        raise ModelError(message)


def _scalar(value):
    _need(type(value) in (int, float, Fraction), 'exact scalar or finite binary64 required')
    if type(value) is float:
        _need(math.isfinite(value), 'nonfinite scalar refused')
    elif type(value) is int:
        _need(value.bit_length() <= MAX_SCALAR_BITS, 'manufactured scalar size limit')
    result = Fraction(value)
    _need(max(result.numerator.bit_length(), result.denominator.bit_length()) <= MAX_SCALAR_BITS,
          'manufactured scalar size limit')
    return result


def _sequence(value, length, label):
    _need(type(value) in (list, tuple) and len(value) == length, label+' shape mismatch')


def _vector(value, size, label):
    _sequence(value, size, label)
    return [_scalar(x) for x in value]


def _matrix(value, rows, columns, label):
    _sequence(value, rows, label)
    return [_vector(row, columns, label) for row in value]


def _solve(matrix, rhs):
    """Exact pivoted elimination: zero is tested exactly, without a floor."""
    size = len(rhs)
    work = [list(row)+[value] for row, value in zip(matrix, rhs)]
    for column in range(size):
        pivot = next((row for row in range(column, size) if work[row][column]), None)
        _need(pivot is not None, 'singular manufactured operator')
        work[column], work[pivot] = work[pivot], work[column]
        divisor = work[column][column]
        work[column] = [value/divisor for value in work[column]]
        for row in range(size):
            if row == column:
                continue
            factor = work[row][column]
            if factor:
                work[row] = [x-factor*y for x, y in zip(work[row], work[column])]
    return [row[-1] for row in work]


def validate(system):
    """Return an independent Fraction-only copy of a small admissible model."""
    _need(type(system) is dict and set(system) == {'prefix', 'D', 'q', 'C'},
          'only the explicit manufactured-system fields are accepted')
    diagonals = system['D']
    _need(type(diagonals) in (list, tuple) and 1 <= len(diagonals) <= MAX_GROUPS,
          'manufactured models require one to eight groups')
    count = len(diagonals)
    prefix = system['prefix']
    _need(type(prefix) is int and 1 <= prefix <= count, 'prefix must contain one to all groups')
    sizes = []
    for block in diagonals:
        _need(type(block) in (list, tuple) and 1 <= len(block) <= MAX_DIMENSION,
              'manufactured blocks require dimension one to three')
        sizes.append(len(block))
    d = [_matrix(block, size, size, 'D') for block, size in zip(diagonals, sizes)]
    for block, size in zip(d, sizes):
        _solve(block, [Fraction(0)]*size)
    _sequence(system['q'], count, 'q groups')
    q = [_vector(row, size, 'q') for row, size in zip(system['q'], sizes)]
    _sequence(system['C'], count, 'C recipients')
    c = []
    for g, row in enumerate(system['C']):
        _sequence(row, count, 'C donors')
        blocks = []
        for donor, value in enumerate(row):
            block = None if value is None else _matrix(value, sizes[g], sizes[donor], 'C block')
            if block is not None and not any(x for vector in block for x in vector):
                block = None
            if block is not None:
                _need(donor != g, 'self scattering must be assembled in D')
                if g < prefix:
                    _need(donor < g, 'prefix requires donor-before-recipient edges without loop feedback')
            blocks.append(block)
        c.append(blocks)
    return dict(prefix=prefix, D=d, q=q, C=c)


def _state(system, state):
    _sequence(state, len(system['D']), 'state groups')
    return [_vector(row, len(block), 'state') for row, block in zip(state, system['D'])]


def _product(matrix, vector):
    return [sum((a*x for a, x in zip(row, vector)), Fraction(0)) for row in matrix]


def _step(system, old, *, forward):
    model = validate(system)
    previous = _state(model, old)
    result = []
    for g, diagonal in enumerate(model['D']):
        rhs = list(model['q'][g])
        for donor, block in enumerate(model['C'][g]):
            if block is None:
                continue
            # Crucially, every loop row reads the entire original snapshot,
            # including prefix values. Only prefix rows consume new values.
            state = result[donor] if forward and g < model['prefix'] else previous[donor]
            rhs = [a+b for a, b in zip(rhs, _product(block, state))]
        result.append(_solve(diagonal, rhs))
    return result


def jacobi(system, old):
    """One exact group-Jacobi sweep from a complete old snapshot."""
    return _step(system, old, forward=False)


def forward_first(system, old):
    """One prefix-forward sweep; loop updates remain precisely first Jacobi.

    The caller uses this only on its chosen first iteration and then calls
    jacobi. A changed outer source q defines a new system and requires a new
    first-sweep decision; there is no hidden persistent acceleration state.
    """
    return _step(system, old, forward=True)


def residual(system, state):
    """Exact residuals of the unchanged equations D x - q - C x."""
    model = validate(system)
    values = _state(model, state)
    answer = []
    for g, diagonal in enumerate(model['D']):
        row = [a-b for a, b in zip(_product(diagonal, values[g]), model['q'][g])]
        for donor, block in enumerate(model['C'][g]):
            if block is not None:
                row = [a-b for a, b in zip(row, _product(block, values[donor]))]
        answer.append(row)
    return answer


def dense_oracle(system):
    """Independent assembly and exact solve of the complete small equations."""
    model = validate(system)
    sizes = [len(block) for block in model['D']]
    offsets = [0]
    for size in sizes:
        offsets.append(offsets[-1]+size)
    total = offsets[-1]
    matrix = [[Fraction(0) for _ in range(total)] for _ in range(total)]
    rhs = [value for row in model['q'] for value in row]
    for g, diagonal in enumerate(model['D']):
        for i, row in enumerate(diagonal):
            for j, value in enumerate(row):
                matrix[offsets[g]+i][offsets[g]+j] = value
        for donor, block in enumerate(model['C'][g]):
            if block is not None:
                for i, row in enumerate(block):
                    for j, value in enumerate(row):
                        matrix[offsets[g]+i][offsets[donor]+j] = -value
    flat = _solve(matrix, rhs)
    return [flat[offsets[g]:offsets[g+1]] for g in range(len(sizes))]


def _cascade():
    return dict(prefix=3, D=[[[1]] for _ in range(4)], q=[[1],[0],[0],[2]],
        C=[[None,None,None,None], [[[10]],None,None,None],
           [None,[[10]],None,None], [None,None,[[Fraction(1,10)]],None]])


def _coupled():
    return dict(prefix=3, D=[[[i]] for i in (2,3,4,5,6)], q=[[2],[3],[-1],[4],[1]],
        C=[[None,None,None,None,None], [[[6]],None,None,None,None],
           [[[-1]],[[2]],None,None,None], [None,None,[[1]],None,[[Fraction(1,4)]]],
           [None,[[Fraction(-1,2)]],None,[[Fraction(1,5)]],None]])


def _moments():
    return dict(prefix=2,
        D=[[[2,1],[1,3]], [[3,-1],[1,2]], [[4,1],[-1,3]], [[3,1],[0,2]]],
        q=[[1,-2],[3,1],[-1,4],[2,1]],
        C=[[None,None,None,None], [[[1,-2],[3,1]],None,None,None],
           [[[1,0],[-1,2]],[[0,1],[1,0]],None,[[Fraction(1,5),0],[0,Fraction(-1,6)]]],
           [None,[[1,1],[0,2]],[[0,Fraction(1,7)],[Fraction(1,8),0]],None]])


def _infinity(rows):
    return max((abs(value) for row in rows for value in row), default=Fraction(0))


def manufactured_report():
    """JSON-safe finite manufactured evidence, with no real-model inference."""
    checks = dict(prefix_exact_after_one=True, prefix_matches_dense_fixed_point=True,
        loop_first_sweep_exactly_jacobi=True, unchanged_dense_fixed_point=True,
        natural_prefix_exact_by_topological_depth=True, forward_then_jacobi_keeps_prefix_exact=True,
        outer_source_change_requires_new_first_sweep=False,
        natural_prefix_residual_can_initially_increase=False)
    cases = []
    for name, system in (('amplifying_scalar_chain',_cascade()),('signed_scalar_cycle',_coupled()),
                         ('coupled_two_moment_blocks',_moments())):
        model = validate(system); p = model['prefix']; oracle = dense_oracle(model)
        initial_states = [[[Fraction(0) for _ in block] for block in model['D']],
            [[Fraction(g+i+1) for i in range(len(block))] for g,block in enumerate(model['D'])],
            [[Fraction((-1)**(g+i)*(g+2),i+2) for i in range(len(block))] for g,block in enumerate(model['D'])]]
        checks['unchanged_dense_fixed_point'] &= jacobi(model,oracle)==oracle and forward_first(model,oracle)==oracle
        for old in initial_states:
            first = forward_first(model,old)
            checks['prefix_exact_after_one'] &= _infinity(residual(model,first)[:p])==0
            checks['prefix_matches_dense_fixed_point'] &= first[:p]==oracle[:p]
            checks['loop_first_sweep_exactly_jacobi'] &= first[p:]==jacobi(model,old)[p:]
            natural = old
            for _ in range(p): natural = jacobi(model,natural)
            checks['natural_prefix_exact_by_topological_depth'] &= natural[:p]==oracle[:p]
            checks['forward_then_jacobi_keeps_prefix_exact'] &= jacobi(model,first)[:p]==oracle[:p]
        cases.append(dict(name=name,groups=len(model['D']),prefix=p,
            dimensions=[len(block) for block in model['D']],initial_states=len(initial_states)))
    cascade = _cascade(); state = [[Fraction(0)] for _ in cascade['D']]
    norms = []
    for step in range(4):
        norms.append(_infinity(residual(cascade,state)[:3]));state=jacobi(cascade,state)
    checks['natural_prefix_residual_can_initially_increase'] = norms==list(map(Fraction,(1,10,100,0)))
    changed = validate(cascade); old_fixed = dense_oracle(changed); changed['q'][0][0] += 1
    changed_fixed = dense_oracle(changed)
    checks['outer_source_change_requires_new_first_sweep'] = (
        jacobi(changed,old_fixed)[:3]!=changed_fixed[:3] and
        forward_first(changed,old_fixed)[:3]==changed_fixed[:3])
    _need(all(checks.values()), 'manufactured exact property failed')
    return dict(schema='SPOT_PREFIX_FORWARD_EXACT_MANUFACTURED_V1',
        status='PASS_EXACT_MANUFACTURED_PROPERTIES_ONLY',checks=checks,cases=cases,
        systems=len(cases),initial_state_cases=sum(case['initial_states'] for case in cases),
        natural_prefix_residual_example=[str(value) for value in norms],
        limits=dict(groups=MAX_GROUPS,block_dimension=MAX_DIMENSION,scalar_bits=MAX_SCALAR_BITS),
        method='One forward prefix sweep, then original Jacobi; loop JT1 reads the entire old snapshot.',
        qualification=dict(real_operator_loaded=False,transport_started=False,native_compilation_started=False,
            real_spot_convergence_proven=False,real_spot_speedup_proven=False,
            physical_acceptance=False,scope='exact arithmetic on bounded manufactured systems only'))
