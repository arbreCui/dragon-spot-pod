// Continuous-space, continuous-direction fixed-fission-source histories for D4-A.
// Fission is tallied without following its daughters. The Python source iteration
// applies these independent one-generation samples to the full fission spectra.
#include "d4a_3d_geometry.hpp"
#include "d4a_3d_action.hpp"
#include "d4a_3d_scatter_cv.hpp"
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <limits>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

constexpr int ng = 370, nm = 18;
constexpr double tau = 6.28318530717958647692528677;
using RNG = std::mt19937_64;
static double uniform(RNG &rng) {
    // Midpoints of 52-bit intervals, strictly inside (0,1).
    return ((rng() >> 12) + 0.5) * 0x1p-52;
}
static Vec moved(Vec p, Vec u, double d) {
    return {p.x+d*u.x, p.y+d*u.y, p.z+d*u.z};
}
static Vec rotate(Vec u, double mu, double phi) {
    const double perp = std::sqrt(std::max(0.0, 1.0-mu*mu));
    const double cx = perp*std::cos(phi), cy = perp*std::sin(phi);
    const double h = std::hypot(u.x, u.y);
    if (h < 1e-14) return {cx, cy, std::copysign(1.0,u.z)*mu};
    return {mu*u.x + (cx*u.z*u.x-cy*u.y)/h,
            mu*u.y + (cx*u.z*u.y+cy*u.x)/h, mu*u.z - cx*h};
}
static int draw_cdf(const double* start, double variate) {
    return std::min<int>(ng-1, std::upper_bound(start,start+ng,variate)-start);
}
static std::vector<double> load(std::ifstream &in, size_t n) {
    std::vector<double> data(n);
    if (!in.read(reinterpret_cast<char*>(data.data()),n*sizeof(double)))
        throw std::runtime_error("truncated material file");
    return data;
}

struct Physics {
    std::vector<double> total, s0, slope, nu_birth, nu_rate, qcdf, cdf, absolute, net;
    std::array<double,ng> major{};
    explicit Physics(std::ifstream &in) {
        total=load(in,nm*ng); s0=load(in,nm*ng*ng); slope=load(in,nm*ng*ng);
        nu_birth=load(in,nm*ng); nu_rate=load(in,nm*ng); qcdf=load(in,3*ng);
        if (in.peek()!=EOF) throw std::runtime_error("unexpected material data after birth proposal");
        cdf.resize(s0.size()); absolute.resize(nm*ng); net.resize(nm*ng);
        for (int i=0;i<nm*ng;++i) {
            major[i%ng]=std::max(major[i%ng],total[i]);
            double sum=0, signed_sum=0;
            for (int j=0;j<ng;++j) {
                const int k=i*ng+j;
                slope[k]*=3;
                const double a=std::abs(s0[k]), b=std::abs(slope[k]);
                sum += b>a ? 0.5*(b+a*a/b) : a;
                signed_sum += s0[k];
                cdf[k]=sum;
            }
            absolute[i]=sum; net[i]=1-signed_sum/total[i];
        }
        for (int z=0;z<3;++z) {
            double sum=0;
            for (int g=0;g<ng;++g) { sum+=qcdf[z*ng+g]; qcdf[z*ng+g]=sum; }
            if (std::abs(sum-1.0)>1e-12) throw std::runtime_error("birth proposal not normalized");
            qcdf[(z+1)*ng-1]=1.;
        }
    }
};

struct Record {
    uint16_t g0{}, g1{};
    uint8_t ring0{}, ring1{}, orbit0{}, orbit1{};
    float z0{}, z1{}, area0{}, area1{};
    double birth{}, leak_bottom{}, leak_top{}, rate[3]{}, removal{};
};
static_assert(sizeof(Record)==80);
struct Particle { Vec p, u; int g; double w; };

struct Site {
    uint32_t history;
    uint16_t cell, group;
    double exact, sampled;
};
static_assert(sizeof(Site)==24);
// The source is accumulated at every fission collision in each cell. Only
// the difference of its energy spectrum from the known proposal is sampled.
struct Sites {
    std::array<double,2400> weight{}, absolute{};
    std::array<int,2400> signed_group{};
    std::vector<int> touched;
    void add(Vec p, int group, double prod, RNG &rng) {
        const int z=int(p.z/3.125);
        const int cell=(z*25+pin_orbit(p))*2+(fuel_area01(p)>=0.5);
        if (absolute[cell]==0) touched.push_back(cell);
        weight[cell]+=prod;
        absolute[cell]+=std::abs(prod);
        if (uniform(rng)*absolute[cell]<std::abs(prod))
            signed_group[cell]=prod>0 ? group+1 : -(group+1);
    }
    void write(std::ofstream &out,uint32_t history) {
        for (int cell:touched) {
            const int g=signed_group[cell];
            Site s{history,uint16_t(cell),uint16_t(std::abs(g)-1),weight[cell],
                   std::copysign(absolute[cell],double(g))};
            out.write(reinterpret_cast<const char*>(&s),sizeof(s));
            absolute[cell]=0; weight[cell]=0;
        }
        touched.clear();
    }
};

static float saved_height(double z) {
    const int bin=int(z/3.125);
    float f=float(z);
    if (int(f/3.125)!=bin) f=std::nextafter(f,0.0f);
    return f;
}
static float saved_area(double a) {
    float f=float(a);
    if (a<0.5 && f>=0.5) f=std::nextafter(0.5f,0.0f);
    return std::min(f,std::nextafter(1.f,0.f));
}
static Record history(const Physics &xs, RNG &rng, Sites &sites,
                      SourceActions *actions=nullptr, const D4ScatterCV *cv=nullptr) {
    Record rec{};
    const int pin=static_cast<int>(217*uniform(rng));
    const double area=uniform(rng), phi=uniform(rng), height=uniform(rng);
    const Vec source=fuel_point(pin,area,phi,height);
    const int zone=std::min(2,int(source.z/50));
    rec.g0=draw_cdf(xs.qcdf.data()+zone*ng,uniform(rng));
    rec.ring0=pin_ring(source); rec.orbit0=pin_orbit(source);
    rec.z0=saved_height(source.z); rec.area0=saved_area(area);
    if (actions) actions->start(source,rec.g0);
    D4ScatterCV::Scores control{};
    const double mu=2*uniform(rng)-1, azimuth=tau*uniform(rng);
    std::vector<Particle> live;
    live.push_back({source,rotate({0,0,1},mu,azimuth),rec.g0,1.0});
    double birth_abs=0;
    int selected_sign=0;
    uint64_t collisions=0;
    while (!live.empty()) {
        Particle neutron=live.back(); live.pop_back();
        auto &[p,u,g,w]=neutron;
        while (true) {
            const Hit hit=next_face(p,u);
            double distance_left=hit.distance;
            int row=-1;
            // Delta-tracking majorant includes every material and axial zone,
            // so the flight can cross internal material interfaces directly.
            while (true) {
                const double flight=-std::log(uniform(rng))/xs.major[g];
                if (flight>=distance_left) break;
                p=moved(p,u,flight); distance_left-=flight;
                const int mat=material(p);
                if (mat<0) throw std::runtime_error("interior flight left hexagon");
                if (uniform(rng)*xs.major[g] < xs.total[mat*ng+g]) {
                    row=mat*ng+g; break;
                }
            }
            if (row<0) {
                p=moved(p,u,distance_left);
                if (hit.face==6) {rec.leak_bottom+=w; break;}
                if (hit.face==7) {rec.leak_top+=w; break;}
                const Vec n=outward(hit.face);
                const double wm=std::sqrt(uniform(rng)), wp=tau*uniform(rng);
                u=rotate({-n.x,-n.y,0},wm,wp);
                continue;
            }
            if (++collisions>50000000) throw std::runtime_error("single-history variance runaway");
            rec.removal+=w*xs.net[row];
            const double production=w*xs.nu_birth[row]/xs.total[row];
            if (production!=0) {
                const int z=row/(6*ng);
                rec.rate[z]+=w*xs.nu_rate[row]/xs.total[row];
                if (actions) actions->collide(p,g,production);
                else sites.add(p,g,production,rng);
                // One weighted reservoir draw represents the entire signed birth
                // spectrum/position measure in expectation, without clipping signs.
                if (!actions) birth_abs+=std::abs(production);
                if (!actions && uniform(rng)*birth_abs<std::abs(production)) {
                    rec.g1=g; rec.ring1=pin_ring(p); rec.orbit1=pin_orbit(p);
                    rec.z1=saved_height(p.z); rec.area1=saved_area(fuel_area01(p));
                    selected_sign=production>0 ? 1 : -1;
                }
            }
            if (cv) cv->expected(control,p.z,row,u.z,w);
            w*=xs.absolute[row]/xs.total[row];
            if (std::abs(w)<0.4) {
                if (uniform(rng)>=std::abs(w)) break;
                w=std::copysign(1.0,w);
            }
            const int dest=draw_cdf(&xs.cdf[row*ng],uniform(rng)*xs.absolute[row]);
            const int k=row*ng+dest;
            const double a=xs.s0[k], b=xs.slope[k], envelope=std::abs(a)+std::abs(b);
            double cos_angle, value;
            do {
                cos_angle=2*uniform(rng)-1; value=a+b*cos_angle;
            } while (uniform(rng)*envelope>=std::abs(value));
            if (value<0) w=-w;
            u=rotate(u,cos_angle,tau*uniform(rng));
            g=dest;
            if (cv) cv->realized(control,p.z,g,u.z,w);
            if (std::abs(w)>2.0) {
                w*=0.5;
                live.push_back(neutron);
            }
        }
    }
    rec.birth=selected_sign*birth_abs;
    if (actions) actions->finish({rec.leak_bottom,rec.leak_top,rec.rate[0],rec.rate[1],
        rec.rate[2],rec.removal,control[0],control[1],control[2],control[3],control[4]});
    return rec;
}

int main(int argc, char **argv) {
    if (argc==8 && std::string(argv[1])=="--action") {
        if (std::ifstream(argv[7]).good()) throw std::runtime_error("output already exists");
        std::ifstream in(argv[2],std::ios::binary);
        Physics xs(in);
        D4ScatterCV cv(argv[3]);
        RNG rng(std::stoull(argv[4]));
        const size_t n=std::stoull(argv[5]);
        if (!n) throw std::runtime_error("empty action");
        SourceActions actions(argv[6]);
        Sites sites;
        for (size_t i=0;i<n;++i) history(xs,rng,sites,&actions,&cv);
        actions.save(argv[7]);
        return 0;
    }
    if (argc!=5) {std::cerr<<"usage: histories physics.bin seed count output.bin\n"; return 2;}
    std::ifstream in(argv[1],std::ios::binary);
    Physics xs(in);
    RNG rng(std::stoull(argv[2]));
    const size_t count=std::stoull(argv[3]);
    std::string path=argv[4];
    if (path.size()<4 || path.substr(path.size()-4)!=".bin") throw std::runtime_error("use .bin output");
    const std::string side=path.substr(0,path.size()-4)+".sites";
    if (!count || count>UINT32_MAX || std::ifstream(path).good() || std::ifstream(side).good())
        throw std::runtime_error("invalid count or existing outputs");
    std::ofstream out(argv[4],std::ios::binary);
    std::ofstream side_out(side,std::ios::binary);
    Sites sites;
    for (size_t i=0;i<count;++i) {
        const Record record=history(xs,rng,sites);
        out.write(reinterpret_cast<const char*>(&record),sizeof(record));
        sites.write(side_out,i);
    }
    out.close(); side_out.close();
    if (!out || !side_out) throw std::runtime_error("incomplete write");
}
