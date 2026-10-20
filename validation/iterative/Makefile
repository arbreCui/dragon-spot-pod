# Host tools for the SPOR64 iterative route.
#
# The lifecycle host programs link the current Dragon/Ganlib libraries, so any
# change under ../../src leaves them stale.  A stale tool does not produce
# a wrong answer -- the lifecycle boundaries are fail-closed and it will
# hard-reject the archive instead -- but it costs a run to find out.
# Rebuild them with `make -C validation/iterative` after every src build.
#
# The flags are the protocol's canonical set.  -O2 introduces FMA
# contraction and has been observed to shift recomputed defects by 1 ULP,
# which breaks the bitwise receipts, so these tools are always -O0 with
# -ffp-contract=off.
# The optional pin-tools are separate: Ganlib plus the read-only SPORATE
# source only, with no dependency on a Dragon solver build.

ARCH    := $(shell uname -s)_$(shell uname -m)
ROOT    := ../..
DRAGON  := $(ROOT)/lib/$(ARCH)
GANLIB  := $(ROOT)/Ganlib/lib/$(ARCH)

ifeq ($(origin FC),default)
FC      := gfortran
endif
CXXLIB  := $(if $(filter Darwin,$(shell uname -s)),-lc++,-lstdc++)
FFLAGS  := -std=f2008 -O0 -g -pedantic -Wall -Wextra -Werror \
           -Wno-compare-reals -fcheck=all -ffp-contract=off -fno-fast-math
INCLUDE := -I $(DRAGON)/modules -I $(GANLIB)/modules
LIBS    := $(DRAGON)/libDragon.a $(GANLIB)/libGanlib.a $(CXXLIB)

TOOLS   := admit_candidate_radial b2i_seal_bootstrap close_r64_returned \
           make_route_contract \
           check_convergence_gate check_one_map_xsm \
           prepare_r64_aa1_projected prepare_r64_next_projected
PIN_TOOLS := export_d4a_pin_geometry export_d4a_region_rates

.PHONY: all tools pin-tools b2c-runtime-dimensions a89-runtime-dimensions clean
all: tools
tools: $(TOOLS)
pin-tools: $(PIN_TOOLS)

b2c-runtime-dimensions:
	sh run_b2c_runtime_dimensions.sh

a89-runtime-dimensions:
	sh run_a89_runtime_geometry.sh

$(TOOLS): %: %.f90 $(DRAGON)/libDragon.a
	$(FC) $(FFLAGS) $(INCLUDE) $< $(LIBS) -o $@

# Optional read-only pin tools need no Dragon solver or full-product build.
# SPORATE keeps the CLE module signature, including the unused hentry dummy.
export_d4a_region_rates: export_d4a_region_rates.f90 $(ROOT)/src/SPORATE.f90 $(GANLIB)/libGanlib.a
	$(FC) $(FFLAGS) -Wno-unused-dummy-argument -I $(GANLIB)/modules $< $(ROOT)/src/SPORATE.f90 \
	$(GANLIB)/libGanlib.a $(CXXLIB) -o $@

export_d4a_pin_geometry: export_d4a_pin_geometry.f90 $(GANLIB)/libGanlib.a
	$(FC) $(FFLAGS) -I $(GANLIB)/modules $< $(GANLIB)/libGanlib.a $(CXXLIB) -o $@

clean:
	rm -f $(TOOLS) $(PIN_TOOLS)
