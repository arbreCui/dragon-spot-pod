.PHONY: check build smoke test
.DEFAULT_GOAL := check
PYTHON ?= python3
JOBS ?= 2
check:
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -B build.py check
build:
	@test -n "$(OUT)" || { echo 'OUT=/absolute/fresh/external/path is required' >&2; exit 2; }
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -B build.py build --output "$(OUT)" --jobs $(JOBS)
smoke:
	@test -n "$(OUT)" || { echo 'OUT=/absolute/existing/build/path is required' >&2; exit 2; }
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -B build.py smoke --output "$(OUT)"
test:
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -B test_build.py
