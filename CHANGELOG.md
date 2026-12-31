# Changelog

All notable changes to this project are documented in this file.

The format is [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Unreleased notes live in [`changelog.d/`](changelog.d/) and are assembled
by [towncrier](https://towncrier.readthedocs.io/).

<!-- towncrier release notes start -->

## [2.13.0] - 2026-12-30

### Added

- Radical and ordinary Voronoi cells of d-SEAMS beside Voro++ 0.4.6 have a record
  under `results/reference/voronoi-radical-cd34d8a8/`: the agreement in 70 rows,
  the times on one, two and four threads, and a script that repeats the run.
- The Voronoi campaign pins landing tip `5102c25c`.
  That tip opens the Open Visualization Tool libraries by absolute path.
  The asv rule names the checked-out commit.
  A profile samples `seams_voronoi_find` on water_320, the monolayer and
  dump_bcc.
  Per-frame logs stay out of git.
- The eight-thread runs of releases 2.19.1 and 2.20.0 on Zen 5 have a record
  under `results/reference/zen5-rgsafemath-eight-threads/`, with core-use
  accounting, per-thread measurements showing what the calls waited for, and
  timings of the repair. `scripts/thread_sums.jq` adds up the times across the
  trajectories.
- The paired `rgsafemath` run on an Intel Xeon Gold 6248R has a record under
  `results/reference/elja-xeon-gold-2004653-rgsafemath/`: machine, toolchain,
  sources, thread binding, job script and both repeats of every timing.
- The paper times Voronoi volumes for the folded seams-core tip.
  The Open Visualization Tool arm loads Qt from the pixi prefix.
  Seams and freud leave the library path unset.
- The six-round Voronoi campaign and the profile of seams-core `5f4250dc`
  are recorded under `results/reference/voronoi-h2h-5f4250dc/` and
  `results/reference/voronoi-profile-5f4250dc/`.
- The three-arm `rgsafemath` run on the Intel Xeon 6767P (Granite Rapids) has a
  record under `results/reference/liza-graniterapids-280440-rgsafemath/`: machine,
  toolchain, job script, tables and stress rows.

### Fixed

- The Voronoi campaign fetches its base arm before the vendored series.
- The ice Ih medians in the six-round Voronoi table for seams-core `5f4250dc` now keep six significant digits.
- The six-round Voronoi table for seams-core `5f4250dc` now records the Freud and weight medians, and the previous-tip water volume median is `1.31577`.


## [2.12.0] - 2026-12-22

### Fixed

- The Zen 5 backend comparison states what its eight-thread sums measure.
  In every build some trajectories waited several milliseconds for a
  thread without a core. Over the runs without a wait, the control and
  `rgsafemath` 0.9.0 take about the same time for CHILL+ FP64 and Ozaki-I,
  and 0.9.0 is 2.11 times faster for Dot2 and 12.31 times for Ozaki-II.
  `scripts/thread_waits.jq` counts the waits and prints the ratios.


## [2.11.0] - 2026-12-21

### Added

- The arithmetic proof checks every product with each of the four sum
  modes on the enabled engine. The binding reports retain the ordered
  label digests and counts separately from the paired timings.
  `pixi run verify-arithmetic` checks the archived backend reports,
  paired engine results and both run orders for each binding.
- The binding revision comparison records both timing orders for the CLI
  and six bindings, with per-frame CHILL+ hashes. Compare 2.19.1 with
  2.18.8 for the four common products or with 2.19.0 for all five.
  The reader also verifies the 2.18.8 and 2.19.0 archive. The Python
  wheel comparison archives paired `abbabaab` timings and per-site values
  for `pydseamslib==2.19.0` against standalone `pydseamslib==2.19.1` on
  tetrahedral order and the local structure index across three periodic
  inputs (1.16x to 2.99x faster, max absolute error `<= 4.00e-15`). Two
  runs of the isolated Steinhardt calculation check the loaded libraries
  and all local and neighbour-averaged values for orders 3 and 12, and
  the `2.19.1` maintenance notes record the signed `v2.19.1` tag
  provenance and release asset SHA-256 digests. The verification script
  checks the inputs, time records, wheel comparison archive, and shared
  output digest.


## [2.10.0] - 2026-12-20

### Added

- A common C++ benchmark measures CHILL+ rows and compressed neighbour
  graphs, Steinhardt order parameters, orientation products, matrix
  multiplication and finite means across two engine builds. The paired
  runner checks input digests, per-frame labels and repeated samples.
  The Zen 5 reference includes four runs split between the 2.19.0 engine
  and its baseline across 22 trajectories, plus two isolated kernel fixtures.
  The binding workflow compares rgsafemath 0.9.0 with an explicit control
  and checks the reproducible product in fresh processes. It compares the
  CLI and six bindings atom by atom on a common published CHILL+ calculation.
  Both summary commands accept `--check` to verify an archive in place.
  The three-build report checks individual timings, matrix sizes, label
  order, cancellation residuals, test records and loader logs.
  The Zen 5 archive includes all twelve runs of the three builds at
  one and eight threads, the eight interface reports, sanitizer logs
  and the checksums for the individual records.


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
