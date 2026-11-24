"""Prepare a coarse slab adjoint to reduce variance of exact 3-D scattering scores.

The slab modifies only a test function. Its post-scatter conditional expectation
is integrated with each original heterogeneous material, not the slab material.
"""

import argparse
import json
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile

import numpy as np
from scipy.sparse import csr_matrix

from d4a_3d_prepare import OUT, SCRATCH, save_json
from d4a_3d_reference_xs import file_hash, fission_rates, original_xs


NZ, NG, NS = 30, 370, 5
HEIGHT = 150.
MU = 1./np.sqrt(3.)


def simple_adjoint(total, scatter, rates, areas):
    """First-generation expected scores, S2 ordinates, piecewise constant sources."""
    fractions = areas / areas.sum()
    total_1d = np.einsum("m,zmg->zg", fractions, total.reshape(3,6,NG))
    rates_1d = np.einsum("m,zmg->zg", fractions, rates.reshape(3,6,NG))
    s0, s1 = [[csr_matrix(np.einsum("m,mij->ij", fractions, scatter[z*6:z*6+6,:,:,ell]))
               for z in range(3)] for ell in (0,1)]
    # An isotropic field strikes a sidewall P/(4A) times per unit path.
    # This approximate scalar return improves the longitudinal first moment.
    # Actual 3-D histories still use the actual hexagonal white surfaces.
    perimeter = 6*np.sqrt(2*areas.sum()/(3*np.sqrt(3)))
    side_rate = perimeter/(4*areas.sum())
    t = np.repeat(total_1d, NZ//3, axis=0)+side_rate
    half = np.exp(-0.5*t*(HEIGHT/NZ)/MU)[...,None]
    one_minus_half = -np.expm1(-0.5*t*(HEIGHT/NZ)/MU)[...,None]
    h = np.zeros((2, NZ, NG, NS))
    face = np.zeros((2, NZ+1, NG, NS))
    # The forward flight at negative cosine reaches the bottom with reward 1.
    face[0,0,:,0] = 1.
    face[1,-1,:,1] = 1.
    sources = np.zeros((NZ,NG,NS))
    for zone in range(3):
        sources[zone*(NZ//3):(zone+1)*(NZ//3),:,zone+2] = rates_1d[zone]
    for iteration in range(1,1201):
        old = h.copy()
        average = (old[1]+old[0])/2
        odd = (old[1]-old[0])/2
        scalar = sources+side_rate*average
        polar = np.empty_like(scalar)
        for zone in range(3):
            region = slice(zone*(NZ//3), (zone+1)*(NZ//3))
            for matrix, initial, out, add in ((s0[zone], average, scalar, True),
                                               (s1[zone], odd, polar, False)):
                values = initial[region].transpose(1,0,2).reshape(NG,-1)
                product = (matrix @ values).reshape(NG,NZ//3,NS).transpose(1,0,2)
                if add:
                    out[region] += product
                else:
                    out[region] = product
        for d, sign in enumerate((-1,1)):
            eq = (scalar+sign*polar)/t[...,None]
            cells = range(NZ) if d==0 else range(NZ-1,-1,-1)
            for j in cells:
                downstream = face[d,j+d]
                h[d,j] = downstream*half[j] + eq[j]*one_minus_half[j]
                face[d,j+1-d] = h[d,j]*half[j] + eq[j]*one_minus_half[j]
        residual = np.max(np.abs(h-old))
        if residual < 1.e-9:
            break
    else:
        raise ValueError(f"Slab adjoint did not converge: {residual}")
    # h(mu_z) = h0 + mu_z*h1. Nodes include both boundary faces.
    nodal = np.stack([(face[1]+face[0])/2, (face[1]-face[0])/(2*MU)], axis=2)
    return nodal, dict(slab_cells=NZ, area_fractions=fractions.tolist(),
                       isotropic_side_return_per_cm=float(side_rate), fixed_source_iterations=iteration,
                       last_absolute_update=float(residual), max_abs_h=float(np.max(abs(nodal))))


def conditional_tables(nodal, total, scatter):
    # First harmonic of an axially symmetric scattering law applied to a
    # linear function of the outgoing axial cosine is S1 * incoming_cosine.
    expected = np.empty((NZ+1,18,NG,2,NS))
    for material in range(18):
        for order in range(2):
            values = nodal[:,:,order].transpose(1,0,2).reshape(NG,-1)
            product = csr_matrix(scatter[material,:,:,order]) @ values
            expected[:,material,:,order] = (product/total[material,:,None]).reshape(
                NG,NZ+1,NS).transpose(1,0,2)
    return np.ascontiguousarray(nodal, dtype="<f8"), expected


def independent_expectation(nodal, expected, total, scatter):
    # Direct GL polar / equidistant azimuth integration of the original signed
    # kernel after 3-D rotation; includes grazing, asymmetric and negative rows.
    mu, weight = np.polynomial.legendre.leggauss(5)
    azimuth = np.arange(8)*(2*np.pi/8)
    max_error = 0.
    for material in range(18):
        for g in (0,1,25,79,276,353,369):
            for node, f, old_mu in ((0,.43,-.97),(12,.75,.16),(NZ-1,.81,.85)):
                av = (1-f)*nodal[node] + f*nodal[node+1]
                es = (1-f)*expected[node,material,g] + f*expected[node+1,material,g]
                direct = np.zeros(NS)
                for v, w in zip(mu,weight):
                    law = scatter[material,g,:,0]+3*v*scatter[material,g,:,1]
                    new_mu = old_mu*v + np.sqrt((1-old_mu**2)*(1-v**2))*np.cos(azimuth)
                    for u in new_mu:
                        direct += w/(2*len(azimuth)) * (law @ (av[:,0]+u*av[:,1]))
                error = np.max(np.abs(direct/total[material,g] - es[0] - old_mu*es[1]))
                max_error = max(max_error, float(error))
    if max_error > 2e-13:
        raise ValueError(f"Incorrect discrete expectation: {max_error}")
    return max_error


def prepare(scratch, evidence):
    t, s, _, identity = original_xs()
    geometry = json.loads((evidence/"geometry.json").read_text())
    nodal, report = simple_adjoint(t, s, fission_rates(), np.asarray(geometry["analytic_area_cm2"]))
    nodal, expected = conditional_tables(nodal, t, s)
    err = independent_expectation(nodal, expected, t, s)
    scratch.mkdir(parents=True, exist_ok=True)
    path = scratch/"adjoint.bin"
    with NamedTemporaryFile(dir=scratch, delete=False) as stream:
        tmp = Path(stream.name)
        stream.write(struct.pack("<4i", NZ, NG, 18, NS))
        nodal.tofile(stream)
        expected.astype("<f8",copy=False).tofile(stream)
    tmp.replace(path)
    report.update(macro_sha256=identity["macro_sha256"], binary_sha256=file_hash(path),
                  scores=["bottom_leak", "top_leak", "lower_nu", "middle_nu", "upper_nu"],
                  direct_polar_azimuth_checks=18*7*3,
                  max_abs_error_direct_vs_precomputed=err)
    save_json(evidence/"scatter_cv.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch", type=Path, default=SCRATCH)
    parser.add_argument("--evidence", type=Path, default=OUT)
    args = parser.parse_args()
    print(json.dumps(prepare(args.scratch, args.evidence), indent=2))
