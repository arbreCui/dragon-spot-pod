// Apply the signed all-collision fission operator to one or more prescribed
// birth densities on the same random flights. Inputs are cell/group importance
// ratios against a uniform fuel-volume proposal. No reservoir or clipping.
#pragma once
#include "d4a_3d_geometry.hpp"
#include <array>
#include <cstdint>
#include <fstream>
#include <stdexcept>
#include <vector>
struct BirthGrid {
    int nz, nr, na, np;
    std::vector<double> importance, births;
    std::array<double,11> tallies{};
    double initial_weight=0;
    int cell(double z,int orbit,int ring,double area,double angle) const {
        const int iz=std::min(nz-1,int(z*nz/150.0));
        const int ia=std::min(na-1,int(area*na)), ip=std::min(np-1,int(angle*np));
        return ((iz*nr+(nr==25 ? orbit : nr==9 ? ring : 0))*na+ia)*np+ip;
    }
};
class SourceActions {
    std::vector<BirthGrid> grids;
    bool uses_angle=false;
public:
    explicit SourceActions(const char *name) {
        std::ifstream f(name,std::ios::binary);
        int32_t count;
        if (!f.read(reinterpret_cast<char*>(&count),4) || count<1 || count>24) throw std::runtime_error("bad grids");
        for (int i=0;i<count;++i) {
            std::array<int32_t,4> dims{};
            if (!f.read(reinterpret_cast<char*>(dims.data()),16)) throw std::runtime_error("truncated grid");
            const auto [nz,nr,na,np]=dims;
            if (nz<3 || nz%3 || nz>150 || (nr!=1 && nr!=9 && nr!=25) ||
                na<1 || na>8 || np<1 || np>12) throw std::runtime_error("unsupported source grid");
            const size_t size=size_t(nz)*nr*na*np*370;
            BirthGrid grid{nz,nr,na,np,std::vector<double>(size),std::vector<double>(size)};
            if (!f.read(reinterpret_cast<char*>(grid.importance.data()),size*8)) throw std::runtime_error("missing birth importance");
            for (double x:grid.importance) if (!std::isfinite(x)) throw std::runtime_error("nonfinite source");
            grids.push_back(std::move(grid));
            uses_angle|=np>1;
        }
        if (f.peek()!=EOF) throw std::runtime_error("extended birth grid");
    }
    void start(Vec p,int group) {
        const int orbit=pin_orbit(p), ring=pin_ring(p);
        const double area=fuel_area01(p), angle=uses_angle ? fuel_azimuth01(p) : 0;
        for (auto &grid:grids) grid.initial_weight=grid.importance[grid.cell(p.z,orbit,ring,area,angle)*370+group];
    }
    void collide(Vec p,int group,double value) {
        const int orbit=pin_orbit(p), ring=pin_ring(p);
        const double area=fuel_area01(p), angle=uses_angle ? fuel_azimuth01(p) : 0;
        for (auto &grid:grids) grid.births[grid.cell(p.z,orbit,ring,area,angle)*370+group]+=grid.initial_weight*value;
    }
    void finish(const std::array<double,11> &scores) {
        for (auto &grid:grids)
            for (int i=0;i<11;++i) grid.tallies[i]+=grid.initial_weight*scores[i];
    }
    void save(const char *name) {
        std::ofstream out(name,std::ios::binary);
        for (auto &grid:grids) {
            out.write(reinterpret_cast<const char*>(grid.births.data()),grid.births.size()*8);
            out.write(reinterpret_cast<const char*>(grid.tallies.data()),11*8);
        }
        out.close();
        if (!out) throw std::runtime_error("incomplete action output");
    }
};
