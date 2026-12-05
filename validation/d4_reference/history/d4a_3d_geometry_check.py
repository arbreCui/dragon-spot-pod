"""Check the independent D4-A geometry against the CE CSG and the map-9 TRACK."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import numpy as np
import openmc

from d4a_map9_leakage import CE, FINAL, MAP, _open_xsm, manifest_hash, read_array


HERE = Path(__file__).resolve().parents[1]  # moved to history/ on 2026-12-06; siblings stay in d4_reference
HEADER = HERE / "d4a_3d_geometry.hpp"
DRIVER = """#include "d4a_3d_geometry.hpp"
#include <iomanip>
#include <iostream>
int main() {
    std::cout << std::setprecision(17);
    Vec p{}, u{};
    while (std::cin >> p.x >> p.y >> p.z >> u.x >> u.y >> u.z) {
        const Hit h = next_face(p, u);
        const Vec n = outward(h.face);
        const int m = material(p);
        std::cout << m << ' ' << h.distance << ' ' << h.face
                  << ' ' << n.x << ' ' << n.y << ' ' << n.z;
        if (m >= 0 && m % 6 == 3) {
            std::cout << ' ' << pin_ring(p) << ' ' << pin_orbit(p) << ' '
                      << fuel_area01(p) << ' ' << fuel_azimuth01(p);
        } else std::cout << " -1 -1 -1 -1";
        std::cout << '\\n';
    }
    for (int pin=0; pin<217; ++pin) {
        for (double z : {0.15, 0.5, 0.85}) {
            const Vec birth = fuel_point(pin, 0.46, pin/217., z);
            std::cout << material(birth) << ' ' << birth.x << ' ' << birth.y << ' ' << birth.z << '\\n';
        }
    }
}
"""


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run():
    rng = np.random.default_rng(217370)
    contract = json.loads((CE/"model_contract.json").read_text())["geometry"]
    assert contract["axial_end_boundaries"] == "vacuum" and contract["radial_boundary"] == "white"
    gxml = ET.parse(CE/"geometry.xml")
    geom = openmc.Geometry.from_xml(CE/"geometry.xml", openmc.Materials.from_xml(CE/"materials.xml"))
    parts = ("COOLANT_Na", "CLAD_AIM1", "He_GAP", "FUEL_MOX", "He_HOLE", "BOX_EM10")
    by_name = {f"F{zone+1}_{part}": 6*zone+i for zone in range(3) for i,part in enumerate(parts)}

    def ce_material(point):
        path = geom.find(point)
        return by_name[path[-1].fill.name] if path else -1

    # Infer normalized outward half-spaces from XML coefficients and an interior point.
    faces = [gxml.find(f"surface[@id='{i}']") for i in (*range(2617,2624),2626)]
    interior = np.array([0.,0.,75.])
    normals, bounds = [], []
    for i,s in enumerate(faces):
        assert s.get("boundary") == ("white" if i<6 else "vacuum")
        values = [float(v) for v in s.get("coeffs").split()]
        n = np.array({"x-plane":[1.,0.,0.], "z-plane":[0.,0.,1.],
                      "plane":values[:3]}[s.get("type")])
        norm = np.linalg.norm(n)
        sign = 1 if n @ interior < values[-1] else -1
        normals.append(n * sign / norm)
        bounds.append(values[-1] * sign / norm)
    normals, bounds = np.array(normals), np.array(bounds)
    radii = np.array(contract["pin_radii_cm"])
    sections = np.array(contract["wrapper_and_outer_side_cm"])
    with (CE/"pin_map.csv").open() as f:
        centers = np.array([[float(row["x_cm"]),float(row["y_cm"])] for row in csv.DictReader(f)
                            if row["floor"] == "1"])
    assert centers.shape == (217,2)
    rods_to_wrapper = sections[0]*math.sqrt(0.75) - np.max(centers @ normals[:6,:2].T) - radii[-1]
    assert rods_to_wrapper > 0
    pts = []
    for z in (25.,75.,125.):
        for center in centers:
            for r in radii:
                angle = rng.uniform(0,2*math.pi)
                ray = np.array([math.cos(angle),math.sin(angle)])
                for eps in (-1e-6,1e-6):
                    xy = center + (r+eps)*ray
                    pts.append([*xy,z])
        for n in normals[:6,:2]:
            for side in sections:
                for eps in (-1e-6,1e-6):
                    pts.append([*(n*(side*math.sqrt(0.75)+eps)),z])
    pts.extend(rng.uniform([-9,-10,-2], [9,10,152], size=(2400,3)))
    for z in (0.,50.,100.,150.):
        for eps in (-1e-6,1e-6):
            pts.append([0.33,0,z+eps])
    # Probe each archived pin region and every rotation/reflection of its site.
    # Generic orbits have two distinguishable tangential source coordinates.
    crosswalk = MAP.parent/"d4a-mesh12-map9-pin-diagnostic-20260929/pin_crosswalk.csv"
    with crosswalk.open() as f:
        pins = list(csv.DictReader(f))
    orbit_start = len(pts)
    offset = np.array([0.193,0.261])
    for pin in pins:
        xy = np.array([float(pin["ce_x_cm"]),float(pin["ce_y_cm"])]) + offset
        for parity in (1,-1):
            for rotation in range(6):
                theta = rotation*math.pi/3
                c,s = math.cos(theta),math.sin(theta)
                pts.append([c*xy[0]-s*parity*xy[1],s*xy[0]+c*parity*xy[1],75.])
    pts = np.array(pts)
    direction = rng.normal(size=pts.shape)
    direction /= np.linalg.norm(direction,axis=1)[:,None]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp/"check.cpp").write_text(DRIVER)
        subprocess.run(["c++","-std=c++17","-O2","-I",str(HERE),str(tmp/"check.cpp"),
                        "-o",str(tmp/"check")], check=True, capture_output=True)
        values = "\n".join(" ".join(format(v,".17g") for v in row)
                            for row in np.hstack((pts,direction)))
        lines = subprocess.run([str(tmp/"check")], input=values, capture_output=True,
                               check=True,text=True).stdout.splitlines()
    result = np.array([[float(v) for v in row.split()] for row in lines[:len(pts)]])
    np.testing.assert_array_equal(result[:,0], [ce_material(p) for p in pts])
    inside = result[:,0]>=0
    speed = direction[inside] @ normals.T
    dt = np.divide(bounds-pts[inside] @ normals.T,speed,where=speed>0,
                   out=np.full_like(speed,np.inf))
    face = np.argmin(dt,axis=1)
    np.testing.assert_array_equal(np.unique(face),np.arange(8))
    distance = dt.min(axis=1)
    np.testing.assert_array_equal(face,result[inside,2])
    np.testing.assert_allclose(distance,result[inside,1],rtol=1e-12,atol=1e-12)
    np.testing.assert_allclose(normals[face],result[inside,3:6],rtol=0,atol=5e-16)
    orbits = result[orbit_start:].reshape(len(pins),12,-1)
    np.testing.assert_array_equal(orbits[:,:,0], np.full((len(pins),12),9))
    np.testing.assert_array_equal(orbits[:,:,6],
                                  np.tile([int(row["ring_from_center"]) for row in pins],(12,1)).T)
    np.testing.assert_allclose(orbits[:,:,6:],np.repeat(orbits[:,:1,6:],12,axis=1),rtol=0,atol=2e-12)
    expected_area = (offset@offset - radii[0]**2) / (radii[1]**2 - radii[0]**2)
    np.testing.assert_allclose(orbits[:,:,8],expected_area,rtol=0,atol=3e-10)
    native_orbits = orbits[:,0,7].astype(int)
    archive_regions = np.array([int(row["radial_region"]) for row in pins])
    unique_orbits = np.unique(native_orbits)
    np.testing.assert_array_equal(unique_orbits,np.arange(25))
    # Exact same pairwise equivalence relation as the archived SAL radial region IDs.
    np.testing.assert_array_equal(native_orbits[:,None] == native_orbits,
                                  archive_regions[:,None] == archive_regions)
    for row in lines[len(pts):]:
        m,*birth = (float(v) for v in row.split())
        assert int(m)%6 == 3 and ce_material(birth) == int(m)
    assert len(lines) - len(pts) == 651

    areas = np.empty(6)
    disks = np.pi*217*radii**2
    areas[4],areas[3],areas[2],areas[1] = disks[0], *np.diff(disks)
    hexareas = 1.5*math.sqrt(3)*sections**2
    areas[5] = hexareas[1]-hexareas[0]
    areas[0] = hexareas[2] - disks[3] - areas[5]
    track = FINAL/"initial_axial_track.xsm"
    assert sha(track) == manifest_hash(MAP/"input_manifest.sha256",track.name)
    with _open_xsm(track) as x:
        area = read_array(x,x.root,"AREA2D",132,2).astype(float)
        mat = read_array(x,x.root,"MATCOD",(132,12),1)
    original = np.array([[area[mat[:,j] == i+1+(j//4)*6].sum() for i in range(6)] for j in range(12)])
    np.testing.assert_allclose(original, np.tile(areas,(12,1)), rtol=1e-6,atol=0)
    max_rel = np.max(abs(original-areas)/areas)
    return dict(status="PASS",header_sha256=sha(HEADER),xml_sha256=sha(CE/"geometry.xml"),
                track_sha256=sha(track),point_material_checks=len(pts),face_distance_checks=int(inside.sum()),
                max_distance_error_cm=float(abs(result[inside,1]-distance).max()),
                fuel_birth_checks=651,faces_checked_per_index=np.bincount(face).tolist(),
                independent_symmetry_source_checks=len(pins)*12,
                pin_orbit_multiplicities=np.bincount(native_orbits).tolist(),
                pin_crosswalk_sha256=sha(crosswalk),
                nearest_rod_cladding_to_inner_wrapper_cm=float(rods_to_wrapper),
                axial_z_edges_cm=contract["z_edges_cm"], material_order=list(parts),
                analytic_area_cm2=areas.tolist(),map9_area_cm2=original[0].tolist(),
                maximum_material_area_relative_difference=float(max_rel),
                map9_comparison="All 12 axial cells; nominal CAD vs SAL rounded record areas.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    data = json.dumps(run(),indent=2,allow_nan=False)+"\n"
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(data)
    else:
        print(data,end="")
