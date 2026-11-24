// Score-only driver for the archived AAA multigroup OpenMC model.
#include "openmc/boundary_condition.h"
#include "openmc/capi.h"
#include "openmc/message_passing.h"
#include "openmc/settings.h"
#include "openmc/simulation.h"
#include "openmc/surface.h"
#include "openmc/tallies/filter_sph_harm.h"
#include "openmc/tallies/tally.h"
#include "openmc/version.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>

namespace {
using namespace openmc;
constexpr int layers = 12;
constexpr int planes = layers + 1;
constexpr double dz = 12.5;
constexpr int y10 = 2; // R(1,0) = u.z in the native real-harmonic convention.
using Layer = std::array<double, layers>;
using Plane = std::array<double, planes>;

void require(bool valid, const std::string& problem)
{
  if (!valid) throw std::runtime_error(problem);
}

struct WallEvents {
  bool active = false;
  Layer before {}, after {};
  std::array<std::uint64_t, layers> hits {};
};

class MeasuredWhite : public BoundaryCondition {
public:
  MeasuredWhite(unique_ptr<BoundaryCondition> original, WallEvents& scores)
    : original_(std::move(original)), scores_(scores) {}

  std::string type() const override { return original_->type(); }

  void handle_particle(Particle& p, const Surface& s) const override
  {
    if (!scores_.active) {
      original_->handle_particle(p, s);
      return;
    }
    const double z = p.r().z;
    if (!(z >= -1.e-8 && z <= layers*dz + 1.e-8))
      throw std::runtime_error("White collision outside AAA axial span");
    const int layer = std::clamp(static_cast<int>(z/dz), 0, layers - 1);
    const double before = p.wgt()*p.u().z;
    original_->handle_particle(p, s);
    scores_.before[layer] += before;
    scores_.after[layer] += p.wgt()*p.u().z;
    ++scores_.hits[layer];
  }

private:
  unique_ptr<BoundaryCondition> original_;
  WallEvents& scores_;
};

void prepare_surfaces(WallEvents& wall)
{
  const Position origin {0,0,0};
  for (int id=8; id<=13; ++id) {
    auto& s = *model::surfaces.at(model::surface_map.at(id));
    require(s.id_ == id && dynamic_cast<WhiteBC*>(s.bc_.get()) &&
            !s.bc_->has_albedo() && s.normal(origin).z == 0.,
            "Unexpected vertical white surface " + std::to_string(id));
    s.bc_ = std::make_unique<MeasuredWhite>(std::move(s.bc_), wall);
  }
  for (int i=0; i<planes; ++i) {
    auto& s = *model::surfaces.at(model::surface_map.at(14+i));
    require(s.id_ == 14+i && dynamic_cast<SurfaceZPlane*>(&s) &&
            s.evaluate(Position{0, 0, dz*i}) == 0. && s.normal(origin).z == 1.,
            "Unexpected axial scoring plane");
    require((i == 0 || i == layers) ? bool(dynamic_cast<VacuumBC*>(s.bc_.get())) :
            !s.bc_, "Unexpected axial boundary condition");
  }
}

// Check native filter order, actual geometry bins and harmonic semantics before
// simulation initialization. Calling set_strides here neither tracks nor samples.
const Tally& checked_tally(int id, int filter_id, bool harmonics,
                           std::initializer_list<std::string> scores)
{
  auto& tally = *model::tallies.at(model::tally_map.at(id));
  tally.set_strides();
  const bool is_plane = filter_id == 3;
  const int bins = is_plane ? planes : layers;
  const auto& filters = tally.filters();
  require(tally.scores() == std::vector<std::string>(scores) &&
          filters.size() == (harmonics ? 2u : 1u) &&
          tally.n_filter_bins() == bins*(harmonics ? 4 : 1) &&
          tally.type_ == (is_plane ? TallyType::SURFACE : TallyType::VOLUME) &&
          tally.estimator_ == (is_plane ? TallyEstimator::ANALOG : TallyEstimator::TRACKLENGTH),
          "Tally shape or estimator mismatch for ID " + std::to_string(id));
  auto& spatial = *model::tally_filters.at(filters[0]);
  require(spatial.id() == filter_id && spatial.n_bins() == bins &&
          tally.strides(0) == (harmonics ? 4 : 1), "Wrong spatial scoring filter");
  for (int i=0; i<bins; ++i) {
    auto label = is_plane ? "Surface " + std::to_string(14+i) :
                            "Cell " + std::to_string(9*(i+1));
    require(spatial.text_label(i) == label, "Wrong spatial bin, expected " + label);
  }
  if (harmonics) {
    auto* angular = dynamic_cast<SphericalHarmonicsFilter*>(model::tally_filters.at(filters[1]).get());
    require(angular && angular->order() == 1 &&
            angular->cosine() == SphericalHarmonicsCosine::particle &&
            angular->text_label(y10) == "Spherical harmonic expansion, Y1,0" &&
            tally.strides(1) == 1, "Expected native particle-direction Y1,0 filter");
  }
  return tally;
}

double increment(const Tally& tally, int bin, int score, double& previous)
{
  const double cumulative = tally.results()(bin, score, TallyResult::SUM);
  const double delta = cumulative - previous;
  previous = cumulative;
  return delta;
}

void close_enough(double first, double second, const char* error)
{
  require(std::abs(first-second) < 1.e-8*(1. + std::abs(second)), error);
}

void run(const Tally& face, const Tally& material, const Tally& rates,
         const Tally& net, WallEvents& wall)
{
  // Exclusive create also rejects an accidental second invocation in this directory.
  std::unique_ptr<FILE, decltype(&fclose)> out(std::fopen("batches.tsv", "wx"), fclose);
  require(bool(out), "Cannot exclusively create batches.tsv");
  std::fprintf(out.get(), "#batch");
  auto header = [&](const char* name, int bins) {
    for (int i=0; i<bins; ++i) std::fprintf(out.get(), "\t%s%d", name, i);
  };
  header("K", planes); header("M", layers); header("Wbefore", layers);
  header("Wafter", layers); header("J", planes); header("Phi", layers);
  std::fprintf(out.get(), "\tnu"); header("Jvol", layers);
  std::fputc('\n', out.get());
  require(!std::ferror(out.get()) && std::fflush(out.get()) == 0, "Cannot write scoring header");
  require(openmc_simulation_init() == 0, "Failed to initialize OpenMC simulation");
  Plane old_k {}, old_j {}, old_face_y00 {};
  Layer old_m {}, old_phi {}, old_nu {}, old_jvol {}, old_volume_y00 {};
  const double histories = static_cast<double>(settings::n_particles)*settings::gen_per_batch;
  int status = STATUS_EXIT_NORMAL;
  for (int batch=1; batch<=settings::n_max_batches; ++batch) {
    wall = {};
    wall.active = batch > settings::n_inactive;
    require(openmc_next_batch(&status) == 0 && simulation::current_batch == batch,
            "Native batch failed or batch numbering changed");
    require(status == (batch == settings::n_max_batches ? STATUS_EXIT_MAX_BATCH : STATUS_EXIT_NORMAL),
            "Simulation exited before its scheduled final batch");
    if (!wall.active) continue;
    for (auto* tally : {&rates, &net, &face, &material})
      require(tally->n_realizations_ == batch-settings::n_inactive,
              "Incorrect number of active native tally batches");
    Plane k, j;
    Layer m, phi, jvol;
    double nu = 0.;
    for (int i=0; i<planes; ++i) {
      k[i] = increment(face, 4*i+y10, 0, old_k[i]);
      j[i] = increment(net, i, 0, old_j[i]);
      close_enough(increment(face, 4*i, 0, old_face_y00[i]), j[i],
                   "Y00 surface control disagrees with original current tally");
      require(k[i]>=0., "Negative second angular moment");
    }
    for (int i=0; i<layers; ++i) {
      m[i] = increment(material, 4*i+y10, 0, old_m[i]);
      jvol[i] = increment(material, 4*i+y10, 1, old_jvol[i]);
      phi[i] = increment(rates, i, 0, old_phi[i]);
      nu += increment(rates, i, 1, old_nu[i]);
      close_enough(increment(material, 4*i, 1, old_volume_y00[i]), phi[i],
                   "Y00 volume control disagrees with original layer flux");
      wall.before[i] /= histories;
      wall.after[i] /= histories;
      require(wall.hits[i] > 0 && phi[i] > 0., "Expected active layer scoring");
    }
    require(nu > 0., "Missing nu-fission production");
    std::fprintf(out.get(), "%d", batch);
    auto append = [&](const auto& bins) {
      for (double value : bins) {
        require(std::isfinite(value), "Nonfinite event or batch score");
        std::fprintf(out.get(), "\t%.17g", value);
      }
    };
    append(k); append(m); append(wall.before); append(wall.after); append(j);
    append(phi); append(std::array<double, 1>{nu}); append(jvol);
    std::fputc('\n', out.get());
    require(!std::ferror(out.get()) && std::fflush(out.get()) == 0, "Writing batch scores failed");
  }
  require(openmc_simulation_finalize() == 0, "Simulation finalization failed");
}
} // namespace

int main(int argc, char** argv)
{
  try {
    require(argc == 2 && (std::string(argv[1]) == "--check" || std::string(argv[1]) == "--run"),
            "Usage: aaa_shared_momentum_native --check | --run");
    bool execute = std::string(argv[1]) == "--run";
    char program[] = "openmc", option[] = "-s", one[] = "1";
    char* args[] = {program, option, one, nullptr};
    require(openmc_init(3, args, nullptr) == 0, "OpenMC model initialization failed");
    require(mpi::n_procs == 1 && !settings::run_CE &&
            settings::run_mode == RunMode::EIGENVALUE && !settings::restart_run &&
            settings::n_particles > 0 && settings::gen_per_batch > 0 &&
            settings::n_max_batches > settings::n_inactive,
            "Expected a fresh single-rank multigroup eigenvalue run");
    WallEvents wall;
    prepare_surfaces(wall);
    const auto& rates = checked_tally(2, 2, false, {"flux", "nu-fission"});
    const auto& net = checked_tally(3, 3, false, {"current"});
    const auto& face = checked_tally(5, 3, true, {"current"});
    const auto& material = checked_tally(6, 2, true, {"total", "flux"});
    std::cout << "Verified six vertical white boundaries, 13 axial planes and 12 scoring layers"
              << " with native Y1,0. OpenMC headers " << VERSION_COMMIT_HASH << std::endl;
    if (execute) run(face, material, rates, net, wall);
    require(openmc_finalize() == 0, "OpenMC finalization failed");
    return 0;
  } catch (const std::exception& e) {
    std::cerr << "AAA momentum scoring: " << e.what() << std::endl;
    return 1;
  }
}
