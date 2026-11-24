#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>

// Full physical D4-A in the orientation of the archived CE geometry.xml.
// Material indices are zero-based positions in the CLOSED/9 axial MACROLIB.
struct Vec { double x, y, z; };
struct Hit { double distance; int face; };

namespace d4geom {
constexpr double cos30 = 0.86602540378443864676;
constexpr double pitch = 1.07;
constexpr double hole = 0.11, fuel = 0.4225, gap = 0.435, clad = 0.485;
constexpr double inner = 9.2155980 * cos30;
constexpr double wrapper = 9.7352133 * cos30;
constexpr double outer = 9.9950209 * cos30;
constexpr double height = 150.0;
constexpr std::array<Vec, 8> normals = {{
    {1,0,0}, {-1,0,0}, {0.5,cos30,0}, {-0.5,cos30,0},
    {0.5,-cos30,0}, {-0.5,-cos30,0}, {0,0,-1}, {0,0,1}
}};

inline Vec pin_center(int q, int r) {
    return {pitch * cos30 * q, pitch * (0.5*q + r), 0};
}

struct Pin { int q, r; };

inline Pin nearest_pin(Vec p) {
    const double qf = p.x / (pitch*cos30), rf = p.y/pitch - 0.5*qf, sf = -qf-rf;
    int q = static_cast<int>(std::floor(qf+0.5)), r = static_cast<int>(std::floor(rf+0.5));
    const int s = static_cast<int>(std::floor(sf+0.5));
    const double qe = std::abs(q-qf), re = std::abs(r-rf), se = std::abs(s-sf);
    if (qe > re && qe > se) q = -r-s;
    else if (re > se) r = -q-s;
    return {q,r};
}

inline int ring(Pin p) {
    return std::max({std::abs(p.q), std::abs(p.r), std::abs(p.q+p.r)});
}

inline const std::array<Vec,217>& pin_centers() {
    static const auto centers = [] {
        std::array<Vec,217> result{};
        int n = 0;
        for (int q = -8; q <= 8; ++q)
            for (int r = std::max(-8, -8-q); r <= std::min(8, 8-q); ++r)
                result[n++] = pin_center(q,r);
        return result;
    }();
    return centers;
}
} // namespace d4geom

inline Vec outward(int face) { return d4geom::normals[face]; }

// These source-coordinate functions are called only inside fuel.
inline int pin_ring(Vec p) {
    return d4geom::ring(d4geom::nearest_pin(p));
}

inline int pin_orbit(Vec p) {
    const auto pin = d4geom::nearest_pin(p);
    const int ring = d4geom::ring(pin);
    const int minor = std::min({std::abs(pin.q),std::abs(pin.r),std::abs(pin.q+pin.r)});
    return (ring+1)*(ring+1)/4 + minor;
}

inline double fuel_area01(Vec p) {
    using namespace d4geom;
    const Pin pin = nearest_pin(p);
    const Vec c = pin_center(pin.q,pin.r);
    const double dx = p.x-c.x, dy = p.y-c.y;
    return (dx*dx + dy*dy - hole*hole) / (fuel*fuel-hole*hole);
}

// Canonical angular coordinate, uniform in [0,1) for a uniform area source.
// Equal coordinates on two symmetry-related rods denote the same orientation
// after the D6 transformation of the entire assembly. On a general orbit the
// two tangential directions remain distinct; mirror-axis rods have a half
// circle of distinct directions and the central rod has a 30-degree sector.
inline double fuel_azimuth01(Vec p) {
    using namespace d4geom;
    constexpr double pi = 3.14159265358979323846;
    const Pin pin = nearest_pin(p);
    const Vec c = pin_center(pin.q,pin.r);
    const double dx = p.x-c.x, dy = p.y-c.y;
    double value;
    if (pin.q == 0 && pin.r == 0) {
        value = std::abs(std::remainder(std::atan2(dy,dx), pi/3)) * (6/pi);
    } else {
        double beta = std::atan2(c.x*dy-c.y*dx, c.x*dx+c.y*dy);
        // sign(sin(6*center_azimuth)), evaluated exactly on the hex index.
        const int q = pin.q, d = q+2*pin.r;
        const int parity = q*d*(9*q*q-d*d)*(q*q-d*d);
        if (parity == 0) {
            value = std::abs(beta)/pi;
        } else {
            if (parity < 0) beta = -beta;
            value = beta/(2*pi);
            if (value < 0) value += 1;
        }
    }
    return std::min(value, std::nextafter(1.0,0.0));
}

inline int material(Vec p) {
    using namespace d4geom;
    const double radial = std::max(std::abs(p.x), 0.5*std::abs(p.x) + cos30*std::abs(p.y));
    if (p.z < 0 || p.z >= height || radial > outer) return -1;
    const int floor = (p.z < 50 ? 0 : (p.z < 100 ? 6 : 12));
    if (radial >= wrapper) return floor;       // outer sodium
    if (radial >= inner) return floor + 5;     // EM10

    // Round in cube coordinates to the Euclidean-nearest hex-lattice center.
    const Pin pin = nearest_pin(p);
    if (ring(pin) > 8) return floor;
    const Vec c = pin_center(pin.q,pin.r);
    const double dx = p.x-c.x, dy = p.y-c.y, rr = dx*dx+dy*dy;
    if (rr < hole*hole) return floor + 4;
    if (rr < fuel*fuel) return floor + 3;
    if (rr < gap*gap) return floor + 2;
    if (rr < clad*clad) return floor + 1;
    return floor;
}

inline Hit next_face(Vec p, Vec u) {
    using namespace d4geom;
    Hit hit{std::numeric_limits<double>::infinity(), -1};
    for (int face = 0; face < 8; ++face) {
        const Vec n = outward(face);
        const double speed = n.x*u.x + n.y*u.y + n.z*u.z;
        if (speed <= 0) continue;
        const double offset = face < 6 ? outer : (face == 6 ? 0.0 : height);
        const double distance = std::max(0.0, (offset - (n.x*p.x+n.y*p.y+n.z*p.z)) / speed);
        if (distance < hit.distance) hit = {distance, face};
    }
    return hit;
}

// Uniform pin index [0,217), area coordinate, azimuth and height variates in [0,1).
inline Vec fuel_point(int pin, double area01, double angle01, double z01) {
    using namespace d4geom;
    const Vec c = pin_centers()[pin];
    const double radius = std::sqrt(hole*hole + (fuel*fuel-hole*hole)*area01);
    const double phi = 6.2831853071795864769 * angle01;
    return {c.x+radius*std::cos(phi), c.y+radius*std::sin(phi), height*z01};
}
