// D4-A first-order axial-gradient sweep, P1 variant (2026-11-29): per job an extra odd source mu*b_r in psi1,
// and region-wise psi1 integrals (all 132 regions) so that the caller can iterate an explicit P1 self-scattering.
// Input per job: sigma[132], q[132], b[132].
// (Base version: d4a_wall_gradient_tracks.cpp.)
//
// For one plane cross section, group and polar node (sin theta = 1/secant), solve along every
// track and both orientations
//   d psi0/ds + sigma psi0 = q                 (isotropic plane source, per steradian scale free)
//   d psi1/ds + sigma psi1 = -mu psi0          (first-order axial-gradient component)
// with white walls: psi1 enters with zero (white return has no odd part), psi0 enters with the
// face value psi_in(f), solved afterwards from the 12-face current balance.  Everything is linear
// in the 12 face values, so one pass stores the source part and the per-face coefficients.
//
// Input file: int32 njob, int32 npolar, double secant[npolar], double mu[npolar], then per job
//   double sigma[132], double q[132].
// Output per job and polar node (all doubles):
//   Jsrc[12], M[12][12]     outgoing w*psi0 at each exit face (source part / per unit psi_in(f'))
//   E1src[12], E1face[12][12]  outgoing w*psi1 at each exit face
//   R1src, R1face[12]        sum over wall-region segments of w*integral(psi1 ds) (3-D path length)
//   R0src, R0face[12]        same for psi0
//   exit_measure[12]         sum of w over exits at each face
//   region_measure           sum over wall-region segments of w*projected length
//   A1src, A1face[12], A0src, A0face[12], all_measure: the same over all regions (whole cross section)
// A unit psi1 entering at a face evolves exactly like a unit psi0 (M, R0face, A0face give its effect).
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

namespace {
constexpr int nr = 132, nf = 12;
struct Track { double w; int f0, f1; std::vector<int> reg; std::vector<double> len; };
int i32(const char *p) { int32_t x; std::memcpy(&x, p, 4); return x; }
double f64(const char *p) { double x; std::memcpy(&x, p, 8); return x; }
std::vector<char> record(FILE *f) {
    int32_t m, t;
    if (std::fread(&m, 4, 1, f) != 1 || m < 0 || m > 10000000) throw std::runtime_error("bad SAL record");
    std::vector<char> r(m);
    if (std::fread(r.data(), 1, m, f) != static_cast<size_t>(m) || std::fread(&t, 4, 1, f) != 1 || t != m)
        throw std::runtime_error("short SAL record");
    return r;
}
struct Out {
    double Jsrc[nf], M[nf][nf], E1src[nf], E1face[nf][nf], R1src, R1face[nf], R0src, R0face[nf];
    double exit_measure[nf], region_measure;
    double A1src, A1face[nf], A0src, A0face[nf], all_measure;   // all regions
    double G1src[nr], G1face[nr][nf], Gmeasure[nr];            // per region
};
// g1=(1-e^-t)/t, g2=(1-e^-t-t e^-t)/t^2, g4=(t-1+e^-t)/t^2, g3=(1/t-2(1-e^-t)/t^2+e^-t/t)
void coeffs(long double t, long double &E, long double &g1, long double &g2, long double &g3, long double &g4) {
    E = expl(-t);
    if (t < 1e-3L) {
        g1 = 1 - t/2 + t*t/6 - t*t*t/24;
        g2 = 0.5L - t/3 + t*t/8 - t*t*t/30;
        g4 = 0.5L - t/6 + t*t/24 - t*t*t/120;
        g3 = t/6 - t*t/12 + t*t*t/40;
    } else {
        long double em = -expm1l(-t);
        g1 = em/t;
        g2 = (em - t*E)/(t*t);
        g4 = (t - em)/(t*t);
        g3 = 1/t - 2*em/(t*t) + E/t;
    }
}
}

int main(int argc, char **argv) {
    if (argc != 7) { std::fprintf(stderr, "usage: track input output skip count wall_region0\n"); return 1; }
    const int skip = std::stoi(argv[4]), count = std::stoi(argv[5]), wall = std::stoi(argv[6]);
    std::vector<Track> tracks;
    {
        FILE *ray = std::fopen(argv[1], "rb");
        if (!ray) return 2;
        for (int i = 0; i < skip; ++i) record(ray);
        tracks.reserve(count);
        for (int t = 0; t < count; ++t) {
            auto line = record(ray);
            int ns = i32(line.data() + 4);
            if (i32(line.data()) != 1 || ns < 3 || line.size() != 52 + 12U*ns) return 4;
            Track tr;
            tr.w = f64(line.data() + 8);
            const char *reg = line.data() + 20, *length = reg + 4*ns;
            tr.f0 = -1 - i32(reg); tr.f1 = -1 - i32(reg + 4*(ns-1));
            if (tr.f0 < 0 || tr.f1 < 0 || tr.f0 >= nf || tr.f1 >= nf || !(tr.w > 0)) return 5;
            for (int j = 1; j < ns-1; ++j) {
                int r = i32(reg + 4*j) - 1;
                if (r < 0 || r >= nr) return 6;
                tr.reg.push_back(r); tr.len.push_back(f64(length + 8*j));
            }
            if (tr.reg.front() != wall || tr.reg.back() != wall) return 11;
            tracks.push_back(std::move(tr));
        }
        if (std::fgetc(ray) != EOF) return 8;
        std::fclose(ray);
    }
    FILE *in = std::fopen(argv[2], "rb");
    if (!in) return 3;
    int32_t njob, np;
    if (std::fread(&njob, 4, 1, in) != 1 || std::fread(&np, 4, 1, in) != 1) return 3;
    std::vector<double> secant(np), mu(np), data(static_cast<size_t>(njob)*3*nr);
    if (std::fread(secant.data(), 8, np, in) != static_cast<size_t>(np) || std::fread(mu.data(), 8, np, in) != static_cast<size_t>(np) ||
        std::fread(data.data(), 8, data.size(), in) != data.size()) return 3;
    std::fclose(in);
    std::vector<Out> out(static_cast<size_t>(njob)*np);
    auto work = [&](int jb) {
        const double *sigma = &data[static_cast<size_t>(jb)*3*nr], *q = sigma + nr, *bb = q + nr;
        for (int p = 0; p < np; ++p) {
            Out &o = out[static_cast<size_t>(jb)*np + p];
            std::memset(&o, 0, sizeof(Out));
            const long double sec = secant[p], m = mu[p];
            for (const Track &tr : tracks) {
                const int ns = static_cast<int>(tr.reg.size());
                for (int side = 0; side < 2; ++side) {
                    const int fin = side ? tr.f1 : tr.f0, fout = side ? tr.f0 : tr.f1;
                    // psi0 = a0 + b0*psi_in(fin); psi1 = a1 + b1*psi_in(fin)
                    long double a0 = 0, b0 = 1, a1 = 0, b1 = 0;
                    for (int jj = 0; jj < ns; ++jj) {
                        const int j = side ? ns-1-jj : jj, r = tr.reg[j];
                        const long double h = sec*tr.len[j], s = sigma[r], t = s*h, qq = q[r], b = bb[r];
                        long double E, g1, g2, g3, g4;
                        coeffs(t, E, g1, g2, g3, g4);
                        {
                            long double I0b = b0*h*g1;
                            long double I1a = a1*h*g1 - m*(a0*h*h*g2 + qq*h*h*h*(t > 0 ? g3/t : 1.0L/6)) + m*b*h*h*g4,
                                        I1b = b1*h*g1 - m*(b0*h*h*g2);
                            o.G1src[r] += tr.w*static_cast<double>(I1a); o.G1face[r][fin] += tr.w*static_cast<double>(I1b);
                            o.Gmeasure[r] += tr.w*tr.len[j];
                            o.A1src += tr.w*static_cast<double>(I1a); o.A1face[fin] += tr.w*static_cast<double>(I1b);
                            o.A0src += tr.w*static_cast<double>(a0*h*g1 + qq*h*h*g4); o.A0face[fin] += tr.w*static_cast<double>(I0b);
                            o.all_measure += tr.w*tr.len[j];
                        }
                        if (r == wall) {
                            // integrals over the segment
                            long double I0a = a0*h*g1 + qq*h*h*g4, I0b = b0*h*g1;
                            long double I1a = a1*h*g1 - m*(a0*h*h*g2 + qq*h*h*h*(t > 0 ? g3/t : 1.0L/6)) + m*b*h*h*g4,
                                        I1b = b1*h*g1 - m*(b0*h*h*g2);
                            o.R0src += tr.w*static_cast<double>(I0a); o.R0face[fin] += tr.w*static_cast<double>(I0b);
                            o.R1src += tr.w*static_cast<double>(I1a); o.R1face[fin] += tr.w*static_cast<double>(I1b);
                            o.region_measure += tr.w*tr.len[j];
                        }
                        long double n1a = a1*E - m*(a0*h*E + qq*h*h*g2) + m*b*h*g1, n1b = b1*E - m*(b0*h*E);
                        long double n0a = a0*E + qq*h*g1, n0b = b0*E;
                        a0 = n0a; b0 = n0b; a1 = n1a; b1 = n1b;
                    }
                    o.Jsrc[fout] += tr.w*static_cast<double>(a0);
                    o.M[fout][fin] += tr.w*static_cast<double>(b0);
                    o.E1src[fout] += tr.w*static_cast<double>(a1);
                    o.E1face[fout][fin] += tr.w*static_cast<double>(b1);
                    o.exit_measure[fout] += tr.w;
                }
            }
        }
    };
    unsigned nt = std::max(1u, std::min(8u, std::thread::hardware_concurrency()));
    std::vector<std::thread> pool;
    for (unsigned k = 0; k < nt; ++k)
        pool.emplace_back([&, k] { for (int jb = static_cast<int>(k); jb < njob; jb += static_cast<int>(nt)) work(jb); });
    for (auto &th : pool) th.join();
    FILE *f = std::fopen(argv[3], "wb");
    if (!f) return 9;
    if (std::fwrite(out.data(), sizeof(Out), out.size(), f) != out.size()) return 10;
    return std::fclose(f) != 0;
}
