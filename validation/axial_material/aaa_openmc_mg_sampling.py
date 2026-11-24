"""Measure OpenMC's default angular conversion on the raw AAA transfer and saved field."""
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import openmc

from aaa_helium_exchange_solver import digest
from aaa_live_white_observables import CORRECTED, reference
from aaa_openmc_mg_scattering import read_moments
from aaa_white_return_binding import read_group


OUT = CORRECTED.parents[1] / "aaa-openmc-mg-equivalence-20261119"


def interpolation_integrals(nodes):
    """Integrals of P0, P1 and P2 against each piecewise-linear nodal basis."""
    gl, weights = np.polynomial.legendre.leggauss(2)
    integrals = np.zeros((len(nodes), 3))
    for i, width in enumerate(np.diff(nodes)):
        x = nodes[i] + width*(1+gl)/2
        weighted = width/2*weights[:,None]*np.polynomial.legendre.legvander(x,2)
        integrals[i] += ((1-gl)/2) @ weighted
        integrals[i+1] += ((1+gl)/2) @ weighted
    return integrals


def installed_probe(data):
    """Read raw and converted conditional angular densities from the linked library."""
    prefix = Path(sys.prefix)
    source = Path(__file__).with_suffix(".cpp")
    with TemporaryDirectory() as tmp:
        exe = Path(tmp)/"angular"
        subprocess.run([os.environ.get("CXX","c++"),"-std=c++20","-I"+str(prefix/"include"),
                        str(source),"-L"+str(prefix/"lib"),"-lopenmc","-Wl,-rpath,"+str(prefix/"lib"),
                        "-o",str(exe)], check=True)
        stream = StringIO()
        np.savetxt(stream,data,fmt="%.17g")
        probe = subprocess.run([str(exe)],input=stream.getvalue(),capture_output=True,text=True,check=True)
    tables = np.loadtxt(StringIO(probe.stdout)).reshape(len(data),-1,3)
    return tables


def main():
    raw = read_moments()
    if raw.shape != (24,370,370,3):
        raise ValueError("Expected MACROLIB [mixture, incident, outgoing, Legendre moment]")
    _,_,_,_,material,_,volume,_ = reference()
    phi = np.stack([read_group(g).field["flux"][0].transpose(2,1,0) for g in range(1,371)])
    # Use the frozen 3.125-cm fields and the same 12.5-cm supports as the CE comparison.
    z = np.indices(material.shape)[1]
    masks = {"bottom_12p5":z<4,"top_12p5":z>=44,"whole":np.ones_like(z,dtype=bool)}
    gross = {name:np.zeros(3) for name in masks}
    change = {name:np.zeros(3) for name in masks}
    nodes = np.linspace(-1,1,33)
    basis = np.polynomial.legendre.legvander(nodes,2)*[.5,1.5,2.5]
    integration = interpolation_integrals(nodes)
    witness = None
    for m,transfer in enumerate(raw):
        cells = material==m
        source_moments = phi[:,cells,:]
        gin,gout = np.nonzero(transfer[:,:,0]>0)
        coeff = transfer[gin,gout]
        signed = coeff @ basis.T
        density = np.maximum(signed,0.)
        moments = density @ integration
        moments *= coeff[:, :1]/moments[:, :1]
        delta = np.zeros_like(transfer)
        delta[gin,gout] = moments-coeff
        np.testing.assert_allclose(delta[:,:,0],0.,atol=2e-15)
        if np.any(transfer[transfer[:,:,0]==0]):
            raise ValueError("A zero P0 transfer has nonzero higher moments")
        # Use an off-diagonal witness with positive source weight and impossible variance.
        # No modification of same-group transport corrections could repair this transition.
        mean = coeff[:,1]/coeff[:,0]
        variance = (1+2*coeff[:,2]/coeff[:,0])/3-mean**2
        energy_weight = (source_moments[:,:,0]*(volume[cells]*(masks["bottom_12p5"]|masks["top_12p5"])[cells])).sum(axis=1)
        candidates = np.flatnonzero((gin!=gout)&(variance < -1.e-4)&(energy_weight[gin]>0))
        if candidates.size:
            importance = coeff[candidates,0]*energy_weight[gin[candidates]]
            pos = int(np.argmax(importance))
            n = candidates[pos]
            if witness is None or importance[pos]>witness[0]:
                witness = (float(importance[pos]),m,int(gin[n]),int(gout[n]),coeff[n].copy())
        # Compare the material's full raw P0/P1/P2 scattering-source moments in
        # each receiving group; preserve signs before taking spatial/energy L1 norms.
        for ell in range(3):
            q = transfer[:,:,ell].T @ source_moments[:,:,ell]
            dq = delta[:,:,ell].T @ source_moments[:,:,ell]
            for name,mask in masks.items():
                measure = volume[cells]*mask[cells]
                gross[name][ell] += np.sum(abs(q) @ measure)
                change[name][ell] += np.sum(abs(dq) @ measure)
    if witness is None:
        raise ValueError("No off-diagonal negative-variance witness found")
    _,m,g,h,coeff = witness
    # Include isotropic and positive anisotropic controls before the physical witness.
    examples = np.array([[1.,0.,0.],[1.,.08,.02],coeff])
    tables = installed_probe(examples)
    for c,table in zip(examples,tables,strict=True):
        np.testing.assert_allclose(nodes, table[:,0],rtol=0,atol=1e-14)
        signed = basis @ c/c[0]
        np.testing.assert_allclose(signed,table[:,1],rtol=1e-13,atol=1e-14)
        pos = np.maximum(signed,0.)
        np.testing.assert_allclose(pos/(pos @ integration[:,0]),table[:,2],rtol=1e-13,atol=1e-14)
    t = tables[-1]
    sampled = t[:,2] @ integration
    if not (sampled[1]**2 <= (1+2*sampled[2])/3 and t[:,1].min()<0 and t[:,2].min()==0):
        raise ValueError("Native tabulation did not exhibit the predicted change")
    out = dict(openmc_version=openmc.__version__, macro_sha256=digest(CORRECTED/"macro.xsm"),
               openmc_shared_library_sha256=digest(Path(sys.prefix)/"lib/libopenmc.dylib"),
               default_mu_nodes=len(nodes), native_library_controls=2,
               witness=dict(material=m+1, group_in=g+1, group_out=h+1, raw_coefficients_cm_inv=coeff.tolist(),
                            raw_conditional_moments=(coeff/coeff[0]).tolist(),
                            raw_conditional_variance=float((1+2*coeff[2]/coeff[0])/3-(coeff[1]/coeff[0])**2),
                            native_tabulated_conditional_moments=sampled.tolist(),
                            native_min_on_mesh_before_after=[float(t[:,1].min()),float(t[:,2].min())]),
               source_action={key:dict(raw_absolute=gross[key].tolist(),difference_absolute=change[key].tolist(),
                                       difference_percent_by_moment=(100*change[key]/gross[key]).tolist()) for key in masks},
               scope="Raw MACROLIB scattering on the unchanged saved SPOT field against default OpenMC positive "
                     "tabulation. Volume-weighted absolute source difference per Legendre order, summed over "
                     "receiving groups and cells. It does not predict a change in the eigenvalue or in fission shares.")
    OUT.mkdir(exist_ok=True)
    (OUT/"sampling.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
