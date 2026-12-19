# Changelog

All notable changes to this project are documented in this file.

The format is [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Unreleased notes live in [`changelog.d/`](changelog.d/) and are assembled
by [towncrier](https://towncrier.readthedocs.io/).

<!-- towncrier release notes start -->

## [2.9.0] - 2026-12-19

### Added

- Updated `workflow/rgsafemath_proof.smk`, `config/rgsafemath_proof.yaml`, `workflow/production.smk`, `config/production.yaml`, `scripts/summarize_rgsafemath_proof.py`, `scripts/run_binding_abba.py`, and `scripts/zenodo_draft.py` to d-SEAMS `v2.18.8`, `rgsafemath` `v0.8.0`, and `dseams-plumed` `v0.5.5`. Archived the verified AMD Ryzen 9 9950X (Zen 5) EESSI 2026.06 stackhands campaign under `results/reference/zen5-rgsafemath-v080/` covering Part 1 (three-arm ABC-CBA `off` vs `v0.6.0` vs `v0.8.0` at 1T/8T, `test_ozaki`, `repro_stress`, and AVX-512F ASan+UBSan `smooth_cv_asan`) and Part 2 (paired ABBA across all 8 user interfaces with 100% label parity and clean `eb-local check`).


## [2.8.0] - 2026-12-19

### Added

- Added the pure EESSI 2026.06 + stackhands (`eb-local`) Snakemake proof workflow (`workflow/rgsafemath_proof.smk`, `workflow/common_rgsafemath.smk`, `workflow/tools.smk`, `config/rgsafemath_proof.yaml`, `config/stackhands-tools.yaml`, `config/eessi_no_host_cmake.ini`) with Slurm profiles (`profiles/terra`, `profiles/snellius`, `profiles/elja-slurm`) and worker scripts covering Part 1 (three-arm ABC-CBA `off` vs `rgsafemath v0.6.0` vs `v0.7.0` at 1T/8T, `test_ozaki`, `repro_stress`, and AVX-512F ASan+UBSan `verify_smooth_cv_asan`) and Part 2 (paired ABBA across all 8 bindings: `seams` CLI, `PydSEAMSlib` Python, `yodaStruct` Lua 5.4, `dseams-rs` Rust, `dseams-fortran` Fortran, `dseams-r` R, `dseams-plumed` PLUMED, and `Dseams.jl` Julia via EESSI 2025.06 `Julia/1.12.2`). Archived the verified Zen 5 reference campaign under `results/reference/zen5-rgsafemath-v070/` with exact parity, clean `eb-local check`, and positive `rgsafemath v0.7.0` speedups across every binding.


## [2.7.2] - 2026-12-17


### Added

- Archived the SURF Snellius AMD EPYC 9654 (Zen 4, genoa, Slurm job 30707801) three-arm interleaved ABC-CBA rgsafemath proof (OFF vs v0.6.0 vs post-0.6.0) under results/reference/snellius-genoa-30707801-rgsafemath/ and documented it in README.org.


## [2.7.1] - 2026-12-17

### Fixed

- pixi run test reads the interned committor campaign under results/reference/elja-production/, so it passes on a clean clone.


## [2.7.0] - 2026-09-04

### Added

- Elja ice/brine direct-coexistence campaign (24 finished BRINE
  files) and the seeding committor (216 ICE files) are interned
  with summary.txt, brine.tex and conditions. One Zenodo draft
  is staged from that tag.
- Rule genice_atlas (scripts/genice_atlas.py) labels Ice I, dense
  polymorphs, empty hydrate frameworks, porous ices and continuous
  random networks at rest and under positional noise.
- Rule ion_atlas (scripts/ion_atlas.py) places substitutional Na and Cl
  in ice Ih, Ic and the sI framework. The ions stay off the graph.
- Rule polymorph_library (scripts/polymorph_library.py) stores three-hop
  topology keys on the mutual four-nearest graph, with a two-hop
  fallback that records the depth that named each molecule.
- Snakemake emits pgfplots figures and a latex table from committor.txt
  and from the brine summary, so the Applications plots are campaign
  products rather than hand-edited coordinates.
- Snakemake products for cubicity, hydrate occupancy, Niu-pair
  features, frame-level ML labels, and dated notes when a shear,
  INP or brine dump is absent.
- The sota_sweep liquid null is the 512-molecule mW liquid at 215 K in
  data/mW_liquid_T215_512.data, reported as system=liquid in
  sota_compare.txt.
- scripts/elja_production.sh prep, submit and submit-brine drive the
  mW seeding campaign and the ice/brine direct-coexistence campaign
  on the production DAG.

### Changed

- CHANGELOG.md follows Keep a Changelog. Unreleased notes are
  changelog.d fragments assembled by towncrier.

### Fixed

- Elja production uses EasyBuild LAMMPS 23Jun2022 and ships genice2 in the
  production environment, so the seed and brine jobs run on glibc 2.28.
