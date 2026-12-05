"""Test the actual history kernel using synthetic cross sections only."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parents[1]  # moved to history/ on 2026-12-06; siblings stay in d4_reference

HOOK = """
static int test_pre, test_dest;
static double test_weight, test_cos, rotation_error;
static Vec test_old;
"""

MAIN = r"""
int main(int argc,char** argv) {
    std::ifstream f(argv[1],std::ios::binary);
    Physics physics(f);
    RNG rng(7382194);
    Sites sites;
    SourceActions actions(argv[2]);
    std::cout.precision(17);
    const int n = std::stoi(argv[4]);
    // Batches retain the correlation of scores from the same source histories.
    for (int b=0;b<40;++b) {
        std::array<double,15> tally{};
        for (int i=0;i<n;++i) {
            test_pre=0; test_dest=-1;
            const auto r=history(physics,rng,sites,&actions,nullptr);
            tally[0]+=r.leak_bottom; tally[1]+=r.leak_top; tally[2]+=r.removal;
            tally[3]+=r.rate[0]+r.rate[1]+r.rate[2];
            tally[4]+=test_pre;
            if (test_dest>=0) {
                if (test_dest!=1 && test_dest!=2) return 12;
                const int j=5+(test_dest-1)*3;
                tally[j]+=test_weight;
                tally[j+1]+=test_weight*test_cos;
                tally[j+2]+=test_weight*(1.5*test_cos*test_cos-0.5);
            }
            tally[11]+=std::abs(r.removal+r.leak_bottom+r.leak_top-1);
        }
        for (double x:tally) std::cout<<x/n<<' ';
        std::cout<<rotation_error<<'\n';
    }
    actions.save(argv[3]);
}
"""


def mock_physics(path, mode):
    # The only active incident energy is g0. Two daughter energies are purely
    # absorbing. Tensor order is [matter,incident,outgoing].
    ng, nm = 370, 18
    total = np.full((nm,ng), .04)
    scatter = np.zeros((nm,ng,ng))
    slope = np.zeros_like(scatter)
    emitting = np.zeros_like(total)
    scoring = np.zeros_like(total)
    q = np.zeros((3,ng))
    q[:,0] = 1.
    if mode == "stratified":
        total *= np.repeat([.35,1.0,2.5],6)[:,None]
    if mode == "layered":
        # Actual MFP alternates over the pin materials and the physical floors.
        total *= np.tile([.15,.7,.3,1.,.05,.8],3)[:,None]
        total *= np.repeat([.6,.9,1.4],6)[:,None]
    if mode in ("roulette", "split"):
        gain = .30 if mode == "roulette" else 3.0
        scatter[:,0,1] = -.4 * gain * total[:,0]
        slope[:,0,1] = .37 * gain * total[:,0]
        scatter[:,0,2] = .4 * gain * total[:,0]
        slope[:,0,2] = -.13 * gain * total[:,0]
    emitting[3::6] = 2.3*total[3::6]
    scoring[3::6] = 1.15*total[3::6]
    with path.open("wb") as f:
        for a in (total, scatter, slope, emitting, scoring, q):
            a.astype("<f8", copy=False).tofile(f)


def independent_leakage(n, batches, xs_by_floor):
    """Analytically integrate absorption along independently sampled white-wall paths."""
    rng = np.random.default_rng(26172626)
    # Use a direct hexagon halfspace intersection and disk rejection for white reflection.
    angle = np.arange(6)*np.pi/3
    nx, ny = np.cos(angle), np.sin(angle)
    apothem = np.sqrt(.75)*9.9950209
    pin = np.array([(q,r) for q in range(-8,9) for r in range(-8,9) if abs(q+r)<=8])
    # Integrated optical thickness from z=0. A characteristic across one or
    # both internal material interfaces is integrated in closed form.
    sig = np.asarray(xs_by_floor)
    def primitive(q):
        return sig[0]*q + (sig[1]-sig[0])*np.maximum(q-50,0) + (sig[2]-sig[1])*np.maximum(q-100,0)
    estimates = []
    for _ in range(batches):
        ids = rng.integers(len(pin),size=n)
        qr = pin[ids]
        phi = rng.uniform(0,2*np.pi,n)
        rr = np.sqrt(rng.uniform(.11**2,.4225**2,n))
        x = qr[:,0]*1.07*np.sqrt(.75) + rr*np.cos(phi)
        y = (qr[:,0]/2 + qr[:,1])*1.07 + rr*np.sin(phi)
        z = rng.uniform(0,150,n)
        phi = rng.uniform(0,2*np.pi,n)
        w = rng.uniform(-1,1,n)
        u,v = np.cos(phi)*np.sqrt(1-w*w),np.sin(phi)*np.sqrt(1-w*w)
        surv = np.ones(n)
        score = np.zeros(2)
        while len(x):
            speed = u[:,None]*nx + v[:,None]*ny
            wall = np.divide(apothem - x[:,None]*nx-y[:,None]*ny, speed, where=speed>0,
                             out=np.full_like(speed,np.inf))
            face = np.argmin(wall,axis=1)
            dw = wall[np.arange(len(face)),face]
            dz = np.where(w>0, (150-z)/w,-z/w)
            end = dz<dw
            length = np.minimum(dw,dz)
            dz_seg = w*length
            tau = np.divide(primitive(z+dz_seg)-primitive(z), w,
                            out=sig[np.minimum((z/50).astype(int),2)]*length,
                            where=np.abs(w)>1e-11)
            surv *= np.exp(-tau)
            score += [surv[end&(w<0)].sum(),surv[end&(w>0)].sum()]
            # Discarding a remaining path below 1e-14 bounds the absolute
            # leakage error in either end score per source by 1e-14.
            take = ~end & (surv>1e-14)
            x,y,z = (x+u*dw)[take], (y+v*dw)[take], (z+w*dw)[take]
            surv = surv[take]
            face = face[take]
            # Uniform disk gives a cosine-law hemisphere on the inward normal.
            r = np.sqrt(rng.uniform(size=len(x)))
            p = rng.uniform(0,2*np.pi,len(x))
            inward = np.sqrt(1-r*r)
            tang = r*np.cos(p)
            u,v = -inward*nx[face]-tang*ny[face], -inward*ny[face]+tang*nx[face]
            w = r*np.sin(p)
        estimates.append(score/n)
    return np.array(estimates)


def perform(tmp):
    original = (HERE/"d4a_3d_histories.cpp").read_text()
    # Instrument temporary source at two sampling points without modifying the
    # production kernel, its control flow, or its random draws.
    def replace_once(s, old, new):
        if s.count(old)!=1:
            raise ValueError("Unexpected production-kernel layout")
        return s.replace(old,new)
    source = replace_once(original,"struct Physics {",HOOK+"\nstruct Physics {")
    source = replace_once(source,"w*=xs.absolute[row]", "if (g==0) { ++test_pre; test_old=u; }\n            w*=xs.absolute[row]")
    source = replace_once(source,"g=dest;", """if (g==0) {
                test_dest=dest; test_weight=w; test_cos=u.x*test_old.x+u.y*test_old.y+u.z*test_old.z;
                rotation_error=std::max(rotation_error,std::abs(test_cos-cos_angle));
            }
            g=dest;""")
    source = replace_once(source,"int main(int argc, char **argv)", "int unused_test_entry(int argc, char **argv)")
    (tmp/"test.cpp").write_text(source+"\n"+MAIN)
    subprocess.run(["c++","-O2","-std=c++17","-I",str(HERE),str(tmp/"test.cpp"),"-o",str(tmp/"test")],
                   check=True,capture_output=True)
    grid= (3,25,2,4)
    with (tmp/"law").open("wb") as f:
        np.array([2],"<i4").tofile(f)
        for i in range(2):
            np.array(grid,"<i4").tofile(f)
            data=np.ones((*grid,370),dtype="<f8")
            if i:
                # Equal probability in the canonical angular coordinate, at
                # every radial orbit and in each floor. Strong sign variation.
                data[:]=np.array([-.5,.5,1.5,2.5])[None,None,None,:,None]
            data.tofile(f)
    report = {}
    independent = {key: independent_leakage(2000,40,sig) for key,sig in
                   (("absorb",[.04]*3),("stratified",[.014,.04,.1]))}
    for mode in ("absorb","layered","stratified","roulette","split"):
        mock_physics(tmp/"xs", mode)
        args=[str(tmp/"test"),str(tmp/"xs"),str(tmp/"law"),str(tmp/"out"),"3500"]
        s=np.loadtxt(io.StringIO(subprocess.run(args,text=True,capture_output=True,check=True).stdout))
        mean=s.mean(axis=0)
        stder=lambda a: np.asarray(a).std(axis=0,ddof=1)/np.sqrt(len(a))
        assert mean[15] < 2e-13
        entry={"histories":140000,"bottom_top":mean[:2].tolist(),"removal":mean[2],
               "net_balance":float(mean[:3].sum()-1),"max_direction_cosine_error":s[:,15].max()}
        if mode in ("absorb","layered","stratified"):
            assert mean[11]==0, "Each particle must either leak or be absorbed exactly once"
            entry["max_abs_per_history_leak_plus_absorb_minus_one"]=0.
        if mode in independent:
            reference=independent[mode]
            difference=mean[:2]-reference.mean(axis=0)
            se=np.hypot(stder(s[:,:2]),stder(reference))
            assert (np.abs(difference)<5*se).all()
            entry.update(independent_analytic_flight_leakage=reference.mean(axis=0).tolist(),
                         standard_errors_of_difference=se.tolist(),difference_z_scores=(difference/se).tolist())
        if mode in ("roulette","split"):
            gain = .30 if mode=="roulette" else 3.
            exact = gain*np.array([-.4,.37,0,.4,-.13,0])
            residual = s[:,5:11]-s[:,4,None]*exact
            sig = residual.mean(axis=0)/stder(residual)
            assert abs(sig).max()<5
            entry.update(analytic_scatter_P0_P1_P2=exact.tolist(),observed=(mean[5:11]/mean[4]).tolist(),
                         residual_z_scores=sig.tolist(),mean_balance_standard_error=float(stder(s[:,:3].sum(axis=1))))
        with (tmp/"out").open("rb") as f:
            for i in range(2):
                births=np.fromfile(f,"<f8",np.prod(grid)*370).reshape(*grid,370).sum(axis=(1,2,3,4))
                tallies=np.fromfile(f,"<f8",11)
                np.testing.assert_allclose(births,2*tallies[2:5],rtol=3e-12,atol=1e-10)
                if i==1 and mode in ("absorb","layered","stratified"):
                    avg=(tallies[0]+tallies[1]+tallies[5])/140000
                    assert abs(avg-1)<5*np.sqrt(1.25/140000)
                    entry["mean_signed_source_importance"]=avg
            assert not f.read(1)
        report[mode]=entry
    report["kernel_sha256"]=hashlib.sha256(original.encode()).hexdigest()
    report["scope"]="Synthetic non-D4 kernels; real collision, boundary, source actions and signed tally implementation."
    return report


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output",type=Path)
    args=ap.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        result=json.dumps(perform(Path(directory)),indent=2,allow_nan=False)+"\n"
    if args.output:
        args.output.write_text(result)
    else:
        print(result,end="")
