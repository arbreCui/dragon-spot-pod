#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>

// Five zero-mean scores on real scattering events. Call expected() before
// roulette even if the track dies; after a surviving signed transition call
// realized() on the total child weight, before splitting identical clones.
// For different outgoing child directions, call realized() once per child.
class D4ScatterCV {
public:
    using Scores = std::array<double,5>;

    explicit D4ScatterCV(const std::string& path) {
        std::ifstream in(path, std::ios::binary);
        std::array<std::int32_t,4> header{};
        in.read(reinterpret_cast<char*>(header.data()), sizeof header);
        if (!in || header != std::array<std::int32_t,4>{30,370,18,5})
            throw std::runtime_error("Invalid D4-A adjoint header");
        field.resize((layers+1)*groups*width);
        moment.resize((layers+1)*materials*groups*width);
        in.read(reinterpret_cast<char*>(field.data()), field.size()*sizeof(double));
        in.read(reinterpret_cast<char*>(moment.data()), moment.size()*sizeof(double));
        if (!in || in.peek()!=EOF)
            throw std::runtime_error("Incomplete or extended D4-A adjoint file");
    }

    void expected(Scores& control, double z, int incident_row, double mu, double parent_weight) const {
        apply(control, moment, materials*groups, incident_row, z, mu, parent_weight);
    }

    void realized(Scores& control, double z, int outgoing_group, double mu, double total_child_weight) const {
        apply(control, field, groups, outgoing_group, z, mu, -total_child_weight);
    }

private:
    static constexpr int groups=370, materials=18, layers=30, width=10;
    std::vector<double> field, moment;

    static void apply(Scores& control, const std::vector<double>& table, int rows,
                      int row, double z, double mu, double weight) {
        const double position=std::clamp(z*(layers/150.),0.,double(layers));
        const int lower=std::min(static_cast<int>(position),layers-1);
        const double fraction=position-lower;
        const double* a=table.data()+(lower*rows+row)*width;
        const double* b=a+rows*width;
        for (int j=0;j<5;++j) {
            const double left=a[j]+mu*a[5+j];
            const double right=b[j]+mu*b[5+j];
            control[j]+=weight*(left+fraction*(right-left));
        }
    }
};
