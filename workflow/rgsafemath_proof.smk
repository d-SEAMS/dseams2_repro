# Snakemake + stackhands (eb-local / EESSI 2026.06) DAG for the complete
# rgsafemath efficacy proof across seams-core C++ AND all d-SEAMS
# language bindings/CLI with zero conda-forge toolchain:
#
# Part 1 (seams-core C++ three-arm interleaved ABC-CBA):
#   - off:    seams-core with_rgsafemath=disabled (standalone C++20)
#   - v060:   seams-core with_rgsafemath=enabled  (rgsafemath v0.6.0)
#   - latest: seams-core with_rgsafemath=enabled  (rgsafemath v0.9.0)
#   Includes build_arm (with libseams/libseams_lang/libyodaLib/seams CLI install
#   + eb-local check), test_arm, bench_ozaki (1T & 8T), repro_stress, provenance,
#   and AVX-512F ASan+UBSan verify_smooth_cv_asan.
#
# Part 2 (Multi-repo binding & CLI paired ABBA: off vs latest):
#   - seams CLI, PydSEAMSlib (Python), yodaStruct (Lua 5.4), dseams-rs (Rust),
#     dseams-fortran (Fortran), dseams-r (R), dseams-plumed (PLUMED), and
#     Dseams.jl (Julia, conditional on EESSI/site Julia availability).
#
# Usage on rg.terra (cluster-generic Slurm executor, sacct disabled / MinJobAge=30s):
#   uv run --no-project --with snakemake --with snakemake-executor-plugin-cluster-generic --with pyyaml \
#     snakemake -s workflow/rgsafemath_proof.smk --profile profiles/terra
#
# Part 1 only:
#   uv run --no-project --with snakemake --with snakemake-executor-plugin-cluster-generic --with pyyaml \
#     snakemake -s workflow/rgsafemath_proof.smk --profile profiles/terra --config enable_bindings=false
#
# Usage on Snellius / Elja (slurmdbd enabled, executor: slurm):
#   uv run --no-project --with snakemake --with snakemake-executor-plugin-slurm --with pyyaml \
#     snakemake -s workflow/rgsafemath_proof.smk --profile profiles/snellius

import json
import os
import shlex

configfile: "config/rgsafemath_proof.yaml"

include: "tools.smk"
include: "common_rgsafemath.smk"

OUT = abs_cfg(config.get("out_dir", "results/rgsafemath-proof"))
BUILD = abs_cfg(config.get("build_dir", "build-rgsafemath-proof"))
CARGO_HOME_DIR = os.path.join(BUILD, ".cargo-home")
LOG = abs_cfg(config.get("log_dir", "logs/rgsafemath-proof"))
SEAMS_CORE = abs_cfg(config["seams_core_dir"])
RGSM_V060 = abs_cfg(config["rgsafemath_v060_dir"])
RGSM_LATEST = abs_cfg(config["rgsafemath_latest_dir"])
SEAMS_CORE_REPO = config.get("seams_core_repo", "https://github.com/d-SEAMS/seams-core.git")
SEAMS_CORE_REF = config["seams_core_ref"]
RGSM_REPO = config.get("rgsafemath_repo", "https://github.com/OmniPotentRPC/rgsafemath.git")
RGSM_V060_REF = config.get("rgsafemath_v060_ref", "v0.6.0")
RGSM_LATEST_REF = config.get("rgsafemath_latest_ref", "v0.9.0")
THREADS_LIST = [int(t) for t in config.get("threads", [1, 8])]
RUSTFLAGS = config.get("rustflags", "-C target-cpu=native")
CMAKE_IGNORE = config.get("cmake_ignore_prefix_path", "")

ENABLE_BINDINGS = str(config.get("enable_bindings", True)).lower() in ("1", "true", "yes")
ENABLE_JULIA = str(config.get("enable_julia", False)).lower() in ("1", "true", "yes")
JULIA_EESSI_STACK = str(config.get("julia_eessi_stack", "2025.06"))
JULIA_EESSI_VERSION = str(config.get("julia_eessi_version", "1.12.2"))
JULIA_DEPOT_DIR = os.path.join(BUILD, ".julia-depot")
JULIA_ENV_DIR = os.path.join(BUILD, ".julia-env")
BINDING_FIXTURE = config.get("binding_fixture", "input/traj/nucleation_three.lammpstrj")
BINDING_FIXTURE_FRAMES = int(config.get("binding_fixture_frames", 3))
BINDING_FIXTURE_TYPE = int(config.get("binding_fixture_type", 1))
PLUMED_FIXTURE = config.get("plumed_fixture", "input/traj/cubic-real-7.fixture.lammpstrj")
PLUMED_FIXTURE_FRAMES = int(config.get("plumed_fixture_frames", 3))
BINDING_REPS = int(config.get("binding_reps", 5))
BINDING_THREADS = int(config.get("binding_threads", 1))
BINDING_MODES = list(config.get("binding_modes", ["fp64", "dot2", "ozaki-i", "ozaki-ii"]))
BINDING_SUM_MODE = config.get("binding_sum_mode", "repro")
BINDINGS_CFG = config.get("bindings", {})

CORE_MODULES = list(config["eessi_modules"])
EB_DEV_CORE = eb_dev_snippet(EB_LOCAL, CORE_MODULES, CMAKE_IGNORE)
EB_DEV_PY = eb_dev_snippet(
    EB_LOCAL, CORE_MODULES + list(config.get("eessi_python_extra_modules", [])), CMAKE_IGNORE
)
EB_DEV_LUA = eb_dev_snippet(
    EB_LOCAL, CORE_MODULES + list(config.get("eessi_lua_extra_modules", [])), CMAKE_IGNORE
)
EB_DEV_R = eb_dev_snippet(
    EB_LOCAL, CORE_MODULES + list(config.get("eessi_r_extra_modules", [])), CMAKE_IGNORE
)
EB_DEV_PLUMED = eb_dev_snippet(
    EB_LOCAL, CORE_MODULES + list(config.get("eessi_plumed_extra_modules", [])), CMAKE_IGNORE
)
EB_DEV_JULIA = eb_dev_snippet(
    EB_LOCAL, CORE_MODULES + list(config.get("eessi_julia_extra_modules", [])), CMAKE_IGNORE
)

ARMS = ["off", "v060", "latest"]

COMMON_MESON = " ".join([
    "-Dwith_tests=true",
    "-Dwith_cli=true",
    "-Dwith_mpi=disabled",
    "-Dwith_gpulite=disabled",
    "-Dwith_lammps=disabled",
    "-Dwith_gromacs=disabled",
    "-Dwith_openmm=disabled",
    "-Dwith_plumed=disabled",
    "-Dwith_ira=disabled",
    "-Dwith_spglib=disabled",
    "-Dwith_sphericart=disabled",
    "-Dwith_nauty=disabled",
    "-Dwith_chemfiles=disabled",
    "-Dwith_readcon=enabled",
    "-Dwith_rgdesc=disabled",
    "-Dwith_openmp=enabled",
    "-Dwith_linkcell=enabled",
])

ASAN_MESON = " ".join([
    "-Dwith_tests=true",
    "-Dwith_cli=false",
    "-Dwith_mpi=disabled",
    "-Dwith_gpulite=disabled",
    "-Dwith_lammps=disabled",
    "-Dwith_gromacs=disabled",
    "-Dwith_openmm=disabled",
    "-Dwith_plumed=disabled",
    "-Dwith_ira=disabled",
    "-Dwith_spglib=disabled",
    "-Dwith_sphericart=disabled",
    "-Dwith_nauty=disabled",
    "-Dwith_chemfiles=disabled",
    "-Dwith_readcon=disabled",
    "-Dwith_rgdesc=disabled",
    "-Dwith_openmp=enabled",
    "-Dwith_linkcell=enabled",
])


localrules:
    all,
    part1,
    part2,
    prepare_sources,
    prepare_binding_sources,


rule all:
    input:
        f"{OUT}/summary.json",
        f"{OUT}/summary.txt",
        f"{OUT}/provenance.txt",
        expand(f"{OUT}/test_ozaki_{{arm}}.ok", arm=ARMS),
        expand(f"{OUT}/eb_check_{{arm}}.txt", arm=ARMS),
        f"{OUT}/smooth_cv_asan.ok",
        all_binding_targets(OUT, ENABLE_BINDINGS, ENABLE_JULIA),
        active_eb_check_bindings(OUT, ENABLE_BINDINGS, ENABLE_JULIA),


rule part1:
    input:
        f"{OUT}/summary.json",
        f"{OUT}/summary.txt",
        f"{OUT}/provenance.txt",
        expand(f"{OUT}/test_ozaki_{{arm}}.ok", arm=ARMS),
        expand(f"{OUT}/eb_check_{{arm}}.txt", arm=ARMS),
        f"{OUT}/smooth_cv_asan.ok",


rule part2:
    input:
        all_binding_targets(OUT, True, ENABLE_JULIA),
        active_eb_check_bindings(OUT, True, ENABLE_JULIA),


rule prepare_sources:
    input:
        STACKHANDS_TOOLS_STAMP,
        checkout="scripts/proof_checkout.sh",
    output:
        f"{BUILD}/.sources.ready",
    log:
        f"{LOG}/prepare_sources.log",
    params:
        eb_dev=EB_DEV_CORE,
        build_dir=lambda wc, output: os.path.dirname(output[0]),
        cargo_home=CARGO_HOME_DIR,
        seams_core=SEAMS_CORE,
        seams_core_repo=SEAMS_CORE_REPO,
        seams_core_ref=SEAMS_CORE_REF,
        rgsm_repo=RGSM_REPO,
        rgsm_v060=RGSM_V060,
        rgsm_v060_ref=RGSM_V060_REF,
        rgsm_latest=RGSM_LATEST,
        rgsm_latest_ref=RGSM_LATEST_REF,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "{params.build_dir}" "{params.cargo_home}" "$(dirname "{params.seams_core}")"
        {{
          {params.eb_dev}
          export CARGO_HOME="{params.cargo_home}"
          unset CARGO_NET_OFFLINE

          source "{input.checkout}"

          sync_repo "{params.seams_core}" "{params.seams_core_repo}" "{params.seams_core_ref}"
          uv run --no-project python "{params.seams_core}/input/fetch.py" \
              mW_cubic.lammpstrj dump-l.lammpstrj dump-bcc.lammpstrj
          (cd "{params.seams_core}" && meson subprojects download vesin minimage linkcell gpulite backward-cpp rang cxxopts readcon-core readcon-db && meson subprojects update --reset vesin minimage linkcell gpulite backward-cpp rang cxxopts readcon-core readcon-db)
          for sub in linkcell minimage readcon-core readcon-db; do
              if [ -f "{params.seams_core}/subprojects/$sub/Cargo.lock" ]; then
                  (cd "{params.seams_core}/subprojects/$sub" && cargo fetch --locked)
              elif [ -f "{params.seams_core}/subprojects/$sub/Cargo.toml" ]; then
                  (cd "{params.seams_core}/subprojects/$sub" && cargo fetch)
              fi
          done

          sync_repo "{params.rgsm_v060}" "{params.rgsm_repo}" "{params.rgsm_v060_ref}"
          (cd "{params.rgsm_v060}" && cargo fetch --locked)

          sync_repo "{params.rgsm_latest}" "{params.rgsm_repo}" "{params.rgsm_latest_ref}"
          (cd "{params.rgsm_latest}" && cargo fetch --locked)

          {{
            echo "seams_core=$(git -C "{params.seams_core}" rev-parse HEAD)"
            echo "rgsafemath_v060=$(git -C "{params.rgsm_v060}" rev-parse HEAD)"
            echo "rgsafemath_latest=$(git -C "{params.rgsm_latest}" rev-parse HEAD)"
          }} > "{output}"
        }} > "{log}" 2>&1
        """


rule provenance:
    input:
        STACKHANDS_TOOLS_STAMP,
        f"{BUILD}/.sources.ready",
    output:
        f"{OUT}/provenance.txt",
    log:
        f"{LOG}/provenance.log",
    params:
        eb_dev=EB_DEV_CORE,
        eb_local=EB_LOCAL,
        out_dir=lambda wc, output: os.path.dirname(output[0]),
        seams_core=SEAMS_CORE,
        rgsm_v060=RGSM_V060,
        rgsm_latest=RGSM_LATEST,
        rgsm_v060_ref=RGSM_V060_REF,
        rgsm_latest_ref=RGSM_LATEST_REF,
    threads: 1
    resources:
        mem_mb=1024,
        runtime=5,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "{params.out_dir}"
        {{
          {params.eb_dev}
          {{
            echo "Host: $(hostname)"
            echo "SlurmJob: ${{SLURM_JOB_ID:-none}} Partition: ${{SLURM_JOB_PARTITION:-none}}"
            echo "Date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
            echo "Toolchain: stackhands ($({params.eb_local} --version)) + EESSI (${{EESSI_SOFTWARE_SUBDIR:-unknown}})"
            lscpu | grep -E 'Model name|Socket|Core|Thread|Flags' | head -n 6 || true
            echo "seams_core_sha: $(git -C "{params.seams_core}" rev-parse HEAD 2>/dev/null || echo unknown)"
            echo "rgsafemath_v060_ref: {params.rgsm_v060_ref} sha=$(git -C "{params.rgsm_v060}" rev-parse HEAD 2>/dev/null || echo unknown)"
            echo "rgsafemath_latest_ref: {params.rgsm_latest_ref} sha=$(git -C "{params.rgsm_latest}" rev-parse HEAD 2>/dev/null || echo unknown)"
            echo "CC: $(which gcc) ($(gcc --version | head -n 1))"
            echo "CXX: $(which g++) ($(g++ --version | head -n 1))"
            echo "FC: $(which gfortran) ($(gfortran --version | head -n 1))"
            echo "RUSTC: $(which rustc) ($(rustc --version))"
            echo "MESON: $(which meson) ($(meson --version))"
            echo "PKG_CONFIG: eigen3=$(pkg-config --modversion eigen3) mpfr=$(pkg-config --modversion mpfr) catch2=$(pkg-config --modversion catch2-with-main)"
          }} > "{output}"
        }} > "{log}" 2>&1
        """


rule build_arm:
    input:
        STACKHANDS_TOOLS_STAMP,
        f"{BUILD}/.sources.ready",
        stress_src="scripts/repro_stress.cpp",
        meson_native="config/eessi_no_host_cmake.ini",
    output:
        bench_bin=f"{BUILD}/{{arm}}/build/tests/bench_ozaki",
        test_bin=f"{BUILD}/{{arm}}/build/tests/test_ozaki",
        stress_bin=f"{BUILD}/{{arm}}/repro_stress",
        cli_bin=f"{BUILD}/{{arm}}/prefix/bin/seams",
        libseams=f"{BUILD}/{{arm}}/prefix/lib/libseams.so",
        libseams_lang=f"{BUILD}/{{arm}}/prefix/lib/libseams_lang.so",
        libyodalib=f"{BUILD}/{{arm}}/prefix/lib/libyodaLib.so",
        seams_pc=f"{BUILD}/{{arm}}/prefix/lib/pkgconfig/seams.pc",
        check_log=f"{OUT}/eb_check_{{arm}}.txt",
    log:
        f"{LOG}/build_arm_{{arm}}.log",
    params:
        eb_dev=EB_DEV_CORE,
        eb_local=EB_LOCAL,
        rustflags=RUSTFLAGS,
        cargo_home=CARGO_HOME_DIR,
        arm_dir=lambda wc, output: os.path.dirname(output.stress_bin),
        out_dir=lambda wc, output: os.path.dirname(output.check_log),
        seams_core=SEAMS_CORE,
        common_meson=COMMON_MESON,
        rgsm_dir=lambda wc: arm_rgsafemath_dir(wc.arm, RGSM_V060, RGSM_LATEST),
        rgsm_opt=lambda wc: arm_rgsafemath_opt(wc.arm),
        expected_math=lambda wc: {"off": "disabled", "v060": RGSM_V060_REF.lstrip("v"),
                                  "latest": RGSM_LATEST_REF.lstrip("v")}[wc.arm],
    threads: 4
    resources:
        mem_mb=4096,
        runtime=20,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "{params.arm_dir}" "{params.out_dir}"
        {{
          {params.eb_dev}
          export CARGO_HOME="{params.cargo_home}"
          export RUSTFLAGS="{params.rustflags}"
          export CARGO_BUILD_JOBS="{threads}"
          export CARGO_NET_OFFLINE=true

          ARM_SRC="{params.arm_dir}/src"
          ARM_BLD="{params.arm_dir}/build"
          ARM_PFX="{params.arm_dir}/prefix"
          rm -rf "$ARM_SRC" "$ARM_BLD" "$ARM_PFX"
          cp -a "{params.seams_core}" "$ARM_SRC"
          if [ -n "{params.rgsm_dir}" ]; then
              rm -rf "$ARM_SRC/subprojects/rgsafemath"
              ln -s "{params.rgsm_dir}" "$ARM_SRC/subprojects/rgsafemath"
          fi

          meson setup "$ARM_BLD" "$ARM_SRC" \
              --native-file "{input.meson_native}" \
              --prefix "$ARM_PFX" --libdir lib \
              -Dbuildtype=release {params.common_meson} \
              --force-fallback-for=rgsafemath \
              -Dwith_rgsafemath={params.rgsm_opt}

          ninja -j {threads} -C "$ARM_BLD" \
              src/libyodaLib.so src/libseams.so bindings/libseams_lang.so \
              seams brine_front science-front nucleation-pathway \
              tests/test_ozaki tests/bench_ozaki

          meson install -C "$ARM_BLD" --no-rebuild --skip-subprojects=backward-cpp

          math_version=$(PKG_CONFIG_PATH="$ARM_PFX/lib/pkgconfig" pkg-config --variable=rgsafemath_version seams)
          echo "Engine {wildcards.arm}: rgsafemath $math_version"
          test "$math_version" = "{params.expected_math}"
          for libpat in 'libreadcon_core.so*' 'libreadcon_db.so*' 'liblinkcell*.so*'; do
              if ! compgen -G "$ARM_PFX/lib/$libpat" >/dev/null 2>&1; then
                  find "$ARM_BLD/subprojects" -maxdepth 4 -name "$libpat" \
                      -exec cp -a {{}} "$ARM_PFX/lib/" \; || true
              fi
          done

          g++ -O3 -std=c++20 -fopenmp -ffp-contract=off \
              -I"$ARM_SRC/src/include/internal" -I"$ARM_SRC/src/include/external" \
              "{input.stress_src}" \
              -L"$ARM_PFX/lib" -lyodaLib -Wl,-rpath,"$ARM_PFX/lib" \
              -o "{output.stress_bin}"

          "{params.eb_local}" check \
              "{output.bench_bin}" "{output.test_bin}" "{output.stress_bin}" \
              "{output.cli_bin}" "{output.libseams}" "{output.libseams_lang}" "{output.libyodalib}" \
              > "{output.check_log}" 2>&1
        }} > "{log}" 2>&1
        """


rule test_arm:
    input:
        STACKHANDS_TOOLS_STAMP,
        test_bin=f"{BUILD}/{{arm}}/build/tests/test_ozaki",
    output:
        f"{OUT}/test_ozaki_{{arm}}.ok",
    log:
        f"{LOG}/test_ozaki_{{arm}}.log",
    params:
        eb_dev=EB_DEV_CORE,
        arm_src=lambda wc, input: os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(input.test_bin))), "src"
        ),
        out_dir=lambda wc, output: os.path.dirname(output[0]),
    threads: 4
    resources:
        mem_mb=2048,
        runtime=10,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "{params.out_dir}"
        {{
          {params.eb_dev}
          cd "{params.arm_src}"
          "{input.test_bin}" > "{params.out_dir}/test_ozaki_{wildcards.arm}.log"
          touch "{output}"
        }} > "{log}" 2>&1
        """


rule run_bench_ozaki_interleaved:
    input:
        STACKHANDS_TOOLS_STAMP,
        off_bin=f"{BUILD}/off/build/tests/bench_ozaki",
        v060_bin=f"{BUILD}/v060/build/tests/bench_ozaki",
        latest_bin=f"{BUILD}/latest/build/tests/bench_ozaki",
    output:
        off_r1=f"{OUT}/off_t{{t}}_r1.json",
        v060_r1=f"{OUT}/v060_t{{t}}_r1.json",
        latest_r1=f"{OUT}/latest_t{{t}}_r1.json",
        latest_r2=f"{OUT}/latest_t{{t}}_r2.json",
        v060_r2=f"{OUT}/v060_t{{t}}_r2.json",
        off_r2=f"{OUT}/off_t{{t}}_r2.json",
    log:
        f"{LOG}/bench_ozaki_t{{t}}.log",
    params:
        eb_dev=EB_DEV_CORE,
        build_dir=lambda wc, input: os.path.dirname(
            os.path.dirname(os.path.dirname(os.path.dirname(input.off_bin)))
        ),
        out_dir=lambda wc, output: os.path.dirname(output.off_r1),
    threads: lambda wc: max(int(wc.t), 1)
    resources:
        mem_mb=2048,
        runtime=20,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "{params.out_dir}"
        {{
          {params.eb_dev}
          run_oz() {{
              local arm="$1" bin="$2" out="$3"
              cd "{params.build_dir}/$arm/src"
              OMP_NUM_THREADS="{wildcards.t}" OMP_PROC_BIND=close OMP_PLACES=cores \
                  "$bin" "$out"
          }}
          run_oz off    "{input.off_bin}"    "{output.off_r1}"
          run_oz v060   "{input.v060_bin}"   "{output.v060_r1}"
          run_oz latest "{input.latest_bin}" "{output.latest_r1}"
          run_oz latest "{input.latest_bin}" "{output.latest_r2}"
          run_oz v060   "{input.v060_bin}"   "{output.v060_r2}"
          run_oz off    "{input.off_bin}"    "{output.off_r2}"
        }} > "{log}" 2>&1
        """


rule run_repro_stress_interleaved:
    input:
        STACKHANDS_TOOLS_STAMP,
        off_bin=f"{BUILD}/off/repro_stress",
        v060_bin=f"{BUILD}/v060/repro_stress",
        latest_bin=f"{BUILD}/latest/repro_stress",
    output:
        f"{OUT}/repro_stress.csv",
    log:
        f"{LOG}/repro_stress.log",
    params:
        eb_dev=EB_DEV_CORE,
        out_dir=lambda wc, output: os.path.dirname(output[0]),
    threads: 1
    resources:
        mem_mb=2048,
        runtime=15,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "{params.out_dir}"
        {{
          {params.eb_dev}
          echo "build,case,n,bits,val,abs_err,median_ms,rev_bit_same" > "{output}"
          for pair in \
              "off:{input.off_bin}" \
              "v060:{input.v060_bin}" \
              "latest:{input.latest_bin}" \
              "latest:{input.latest_bin}" \
              "v060:{input.v060_bin}" \
              "off:{input.off_bin}"; do
              name="${{pair%%:*}}"
              bin="${{pair#*:}}"
              "$bin" "$name" >> "{output}"
          done
        }} > "{log}" 2>&1
        """


rule fetch_published_frames:
    input:
        ready=f"{BUILD}/.sources.ready",
        fetch="scripts/figshare_demos.py",
    output:
        [f"{BUILD}/published/{name}.lammpstrj" for name in
         ("dump-l", "dump-bcc", "dump-320", "dump-6-320-310")],
    params:
        traj=f"{SEAMS_CORE}/input/traj",
        published=f"{BUILD}/published",
    log:
        f"{LOG}/fetch_published_frames.log",
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "{params.published}"
        {{
          cp "{params.traj}/dump-l.lammpstrj" "{params.traj}/dump-bcc.lammpstrj" "{params.published}/"
          uv run --no-project python "{input.fetch}" fetch "{params.published}" monolayer rdf2d
        }} > "{log}" 2>&1
        """


rule verify_smooth_cv_asan:
    input:
        STACKHANDS_TOOLS_STAMP,
        latest=f"{BUILD}/latest/prefix/lib/pkgconfig/seams.pc",
        published=rules.fetch_published_frames.output,
        meson_native="config/eessi_no_host_cmake.ini",
    output:
        f"{OUT}/smooth_cv_asan.ok",
    log:
        f"{LOG}/smooth_cv_asan.log",
    params:
        eb_dev=EB_DEV_CORE,
        rustflags=RUSTFLAGS,
        cargo_home=CARGO_HOME_DIR,
        build_dir=BUILD,
        out_dir=lambda wc, output: os.path.dirname(output[0]),
        seams_core=f"{BUILD}/latest/src",
        published=f"{BUILD}/published",
        asan_meson=ASAN_MESON,
    threads: 4
    resources:
        # The four published frames reach 13.7 GiB without sanitizer metadata.
        mem_mb=20480,
        runtime=90,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "{params.out_dir}"
        {{
          {params.eb_dev}
          export CFLAGS="${{CFLAGS:-}} -ffp-contract=off"
          export CXXFLAGS="${{CXXFLAGS:-}} -ffp-contract=off"
          export CARGO_HOME="{params.cargo_home}"
          export RUSTFLAGS="{params.rustflags}"
          export CARGO_BUILD_JOBS="{threads}"
          export CARGO_NET_OFFLINE=true
          ASAN_BLD="{params.build_dir}/smooth_cv_asan"
          meson setup --reconfigure "$ASAN_BLD" "{params.seams_core}" \
              --native-file "{input.meson_native}" {params.asan_meson} \
              -Dbuildtype=debugoptimized -Db_sanitize=address,undefined \
              --force-fallback-for=rgsafemath -Dwith_rgsafemath=enabled
          ninja -j {threads} -C "$ASAN_BLD" tests/test_smooth_cv
          (
              cd "{params.seams_core}/input"
              SEAMS_TEST_INPUTS_DIR="{params.published}" \
              LD_LIBRARY_PATH="$ASAN_BLD/src:${{LD_LIBRARY_PATH:-}}" \
              ASAN_OPTIONS="detect_leaks=0:abort_on_error=1" \
              UBSAN_OPTIONS="print_stacktrace=1:halt_on_error=1" \
                  "$ASAN_BLD/tests/test_smooth_cv" \
                  > "{params.out_dir}/smooth_cv_asan.log" 2>&1
          )
          touch "{output}"
        }} > "{log}" 2>&1
        """


# =============================================================================
# PART 2: Multi-Repo Binding & CLI Paired ABBA Efficacy Proof (off vs latest)
# =============================================================================

rule prepare_binding_sources:
    input:
        STACKHANDS_TOOLS_STAMP,
        f"{BUILD}/.sources.ready",
        checkout="scripts/proof_checkout.sh",
    output:
        f"{BUILD}/.binding_sources.ready",
    log:
        f"{LOG}/prepare_binding_sources.log",
    params:
        eb_dev_r=EB_DEV_R,
        cargo_home=CARGO_HOME_DIR,
        seams_core=SEAMS_CORE,
        py_dir=abs_cfg(BINDINGS_CFG["python"]["dir"]),
        py_repo=BINDINGS_CFG["python"]["repo"],
        py_ref=BINDINGS_CFG["python"]["ref"],
        lua_dir=abs_cfg(BINDINGS_CFG["lua"]["dir"]),
        lua_repo=BINDINGS_CFG["lua"]["repo"],
        lua_ref=BINDINGS_CFG["lua"]["ref"],
        rs_dir=abs_cfg(BINDINGS_CFG["rust"]["dir"]),
        rs_repo=BINDINGS_CFG["rust"]["repo"],
        rs_ref=BINDINGS_CFG["rust"]["ref"],
        f_dir=abs_cfg(BINDINGS_CFG["fortran"]["dir"]),
        f_repo=BINDINGS_CFG["fortran"]["repo"],
        f_ref=BINDINGS_CFG["fortran"]["ref"],
        r_dir=abs_cfg(BINDINGS_CFG["r"]["dir"]),
        rgsm_headers=RGSM_LATEST,
        r_repo=BINDINGS_CFG["r"]["repo"],
        r_ref=BINDINGS_CFG["r"]["ref"],
        plumed_dir=abs_cfg(BINDINGS_CFG["plumed"]["dir"]),
        plumed_repo=BINDINGS_CFG["plumed"]["repo"],
        plumed_ref=BINDINGS_CFG["plumed"]["ref"],
        jl_dir=abs_cfg(BINDINGS_CFG["julia"]["dir"]),
        jl_repo=BINDINGS_CFG["julia"]["repo"],
        jl_ref=BINDINGS_CFG["julia"]["ref"],
        enable_julia="1" if ENABLE_JULIA else "0",
        julia_stack=JULIA_EESSI_STACK,
        julia_ver=JULIA_EESSI_VERSION,
        julia_depot=JULIA_DEPOT_DIR,
        julia_env=JULIA_ENV_DIR,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")"
        {{
          {params.eb_dev_r}
          export CARGO_HOME="{params.cargo_home}"
          unset CARGO_NET_OFFLINE

          source "{input.checkout}"

          sync_repo "{params.py_dir}"     "{params.py_repo}"     "{params.py_ref}"
          sync_repo "{params.lua_dir}"    "{params.lua_repo}"    "{params.lua_ref}"
          sync_repo "{params.rs_dir}"     "{params.rs_repo}"     "{params.rs_ref}"
          sync_repo "{params.f_dir}"      "{params.f_repo}"      "{params.f_ref}"
          sync_repo "{params.r_dir}"      "{params.r_repo}"      "{params.r_ref}"
          sync_repo "{params.plumed_dir}" "{params.plumed_repo}" "{params.plumed_ref}"
          if [ "{params.enable_julia}" = "1" ]; then
              sync_repo "{params.jl_dir}" "{params.jl_repo}" "{params.jl_ref}"
              if ! command -v julia >/dev/null 2>&1; then
                  export EBROOTJULIA="${{EESSI_CVMFS_REPO:-/cvmfs/software.eessi.io}}/versions/{params.julia_stack}/software/${{EESSI_OS_TYPE:-linux}}/${{EESSI_SOFTWARE_SUBDIR}}/software/Julia/{params.julia_ver}"
                  export PATH="$EBROOTJULIA/bin:$PATH"
              fi
              mkdir -p "{params.julia_depot}" "{params.julia_env}"
              JULIA_DEPOT_PATH="{params.julia_depot}" julia --project="{params.julia_env}" -e \
                  'using Pkg; Pkg.add("Preferences"); Pkg.precompile()'
          fi

          # Stage Meson wraps and Cargo crates in the network-enabled preparation job.
          (cd "{params.py_dir}" && meson subprojects download nanobind robin-map && meson subprojects update --reset nanobind robin-map)
          (cd "{params.lua_dir}" && meson subprojects download lua && meson subprojects update --reset lua)
          (cd "{params.rs_dir}" && cargo fetch --locked)

          # Vendored files survive a checkout. Match the engine commit
          # and arithmetic headers even when all sentinels are present.
          (
              cd "{params.r_dir}"
              revision=$(git -C "{params.seams_core}" rev-parse HEAD)
              check_vendor() {{
                  sh tools/vendored-tree.sh &&
                  grep -Fqx "seams-core commit: $revision" src/seams/README &&
                  cmp "{params.rgsm_headers}/include/rgsafemath.h" src/readcon-core/include/rgsafemath.h &&
                  cmp "{params.rgsm_headers}/include/rgsafemath.hpp" src/readcon-core/include/rgsafemath.hpp
              }}
              if ! check_vendor >/dev/null 2>&1; then
                  RGSAFEMATH_SRC="{params.rgsm_headers}" \
                  SEAMS_CORE_SRC="{params.seams_core}" \
                  READCON_SRC="{params.seams_core}/subprojects/readcon-core" \
                  R_HOME="$(R RHOME)" \
                      sh tools/vendor.sh
                  check_vendor
              fi
          )

          {{
            echo "pydseamslib=$(git -C "{params.py_dir}" rev-parse HEAD)"
            echo "yodastruct=$(git -C "{params.lua_dir}" rev-parse HEAD)"
            echo "dseams_rs=$(git -C "{params.rs_dir}" rev-parse HEAD)"
            echo "dseams_fortran=$(git -C "{params.f_dir}" rev-parse HEAD)"
            echo "dseams_r=$(git -C "{params.r_dir}" rev-parse HEAD)"
            echo "dseams_plumed=$(git -C "{params.plumed_dir}" rev-parse HEAD)"
            if [ "{params.enable_julia}" = "1" ]; then
                echo "dseams_jl=$(git -C "{params.jl_dir}" rev-parse HEAD)"
            fi
          }} > "{output}"
        }} > "{log}" 2>&1
        """


rule bench_binding_cli:
    input:
        STACKHANDS_TOOLS_STAMP,
        off_cli=f"{BUILD}/off/prefix/bin/seams",
        latest_cli=f"{BUILD}/latest/prefix/bin/seams",
        harness="scripts/run_binding_abba.py",
        worker="scripts/worker_cli.py",
    output:
        json_out=f"{OUT}/bindings/cli.json",
        eb_check=f"{OUT}/bindings/eb_check_cli.txt",
    log:
        f"{LOG}/bench_binding_cli.log",
    params:
        eb_dev=EB_DEV_CORE,
        eb_local=EB_LOCAL,
        seams_core=SEAMS_CORE,
        fix1=BINDING_FIXTURE,
        n1=BINDING_FIXTURE_FRAMES,
        atom_type=BINDING_FIXTURE_TYPE,
        fix2=PLUMED_FIXTURE,
        n2=PLUMED_FIXTURE_FRAMES,
        reps=BINDING_REPS,
        threads=BINDING_THREADS,
        modes=" ".join(BINDING_MODES),
        sum_mode=BINDING_SUM_MODE,
    threads: 1
    resources:
        mem_mb=2048,
        runtime=8,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "$(dirname "{output.json_out}")"
        {{
          {params.eb_dev}
          "{params.eb_local}" check "{input.off_cli}" "{input.latest_cli}" \
              > "{output.eb_check}" 2>&1

          FIX1="{params.seams_core}/{params.fix1}"
          FIX2="{params.seams_core}/{params.fix2}"
          OFF_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              python3 "{input.worker}" "{input.off_cli}" off "$FIX1" "{params.n1}" "$FIX2" "{params.n2}" "{params.reps}" "{params.atom_type}")
          LAT_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              python3 "{input.worker}" "{input.latest_cli}" latest "$FIX1" "{params.n1}" "$FIX2" "{params.n2}" "{params.reps}" "{params.atom_type}")

          python3 "{input.harness}" \
              --binding cli --language "CLI (seams)" \
              --off-cmd "$OFF_CMD" --latest-cmd "$LAT_CMD" \
              --modes {params.modes} --check-repro --check-sums --sum-mode "{params.sum_mode}" \
              --threads "{params.threads}" --eb-check "{output.eb_check}" \
              --out "{output.json_out}"
        }} > "{log}" 2>&1
        """


rule bench_binding_python:
    input:
        STACKHANDS_TOOLS_STAMP,
        ready=f"{BUILD}/.binding_sources.ready",
        off_pc=f"{BUILD}/off/prefix/lib/pkgconfig/seams.pc",
        latest_pc=f"{BUILD}/latest/prefix/lib/pkgconfig/seams.pc",
        meson_native="config/eessi_no_host_cmake.ini",
        harness="scripts/run_binding_abba.py",
        worker="scripts/worker_python.py",
    output:
        json_out=f"{OUT}/bindings/python.json",
        eb_check=f"{OUT}/bindings/eb_check_python.txt",
    log:
        f"{LOG}/bench_binding_python.log",
    params:
        eb_dev=EB_DEV_PY,
        eb_local=EB_LOCAL,
        build_dir=lambda wc, input: os.path.dirname(input.ready),
        seams_core=SEAMS_CORE,
        py_src=abs_cfg(BINDINGS_CFG["python"]["dir"]),
        fixture=BINDING_FIXTURE,
        nframes=BINDING_FIXTURE_FRAMES,
        atom_type=BINDING_FIXTURE_TYPE,
        reps=BINDING_REPS,
        threads=BINDING_THREADS,
        modes=" ".join(BINDING_MODES),
        sum_mode=BINDING_SUM_MODE,
    threads: 4
    resources:
        mem_mb=3584,
        runtime=12,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "$(dirname "{output.json_out}")"
        {{
          {params.eb_dev}
          export CARGO_NET_OFFLINE=true
          BASE_PC_PATH="${{PKG_CONFIG_PATH:-}}"
          BASE_PC_LIBDIR="${{PKG_CONFIG_LIBDIR:-}}"
          ALL_SO=()

          for arm in off latest; do
              PFX="{params.build_dir}/$arm/prefix"
              rg_opt=enabled
              if [ "$arm" = off ]; then rg_opt=disabled; fi
              BLD="{params.build_dir}/bindings/python/$arm/build"
              SITE="{params.build_dir}/bindings/python/$arm/site"
              rm -rf "$BLD" "$SITE"
              mkdir -p "$SITE"
              PKG_CONFIG_PATH="$PFX/lib/pkgconfig:$BASE_PC_PATH" \
              PKG_CONFIG_LIBDIR="$PFX/lib/pkgconfig:$BASE_PC_LIBDIR" \
                  meson setup "$BLD" "{params.py_src}" \
                      --native-file "{input.meson_native}" \
                      --prefix "$SITE" \
                      -Dbuildtype=release \
                      -Dwith_chemfiles=disabled \
                      -Dwith_readcon=enabled \
                      -Dwith_rgsafemath="$rg_opt" \
                      -Dpython.platlibdir="$SITE" \
                      -Dpython.purelibdir="$SITE" \
                      -Dcpp_link_args="-Wl,-rpath,$PFX/lib"
              ninja -j {threads} -C "$BLD"
              meson install -C "$BLD" --no-rebuild
              while IFS= read -r -d '' so; do
                  ALL_SO+=("$so")
              done < <(find "$SITE/pydseams" -name '*.so' -print0)
          done

          "{params.eb_local}" check "${{ALL_SO[@]}}" > "{output.eb_check}" 2>&1

          FIX="{params.seams_core}/{params.fixture}"
          OFF_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              python3 "{input.worker}" "{params.build_dir}/bindings/python/off/site" \
              "$FIX" "{params.nframes}" "{params.atom_type}" "{params.reps}" "{params.threads}")
          LAT_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              python3 "{input.worker}" "{params.build_dir}/bindings/python/latest/site" \
              "$FIX" "{params.nframes}" "{params.atom_type}" "{params.reps}" "{params.threads}")

          python3 "{input.harness}" \
              --binding python --language "Python (PydSEAMSlib)" \
              --off-cmd "$OFF_CMD" --latest-cmd "$LAT_CMD" \
              --modes {params.modes} --check-repro --check-sums --sum-mode "{params.sum_mode}" \
              --threads "{params.threads}" --eb-check "{output.eb_check}" \
              --out "{output.json_out}"
        }} > "{log}" 2>&1
        """


rule bench_binding_lua:
    input:
        STACKHANDS_TOOLS_STAMP,
        ready=f"{BUILD}/.binding_sources.ready",
        off_lib=f"{BUILD}/off/prefix/lib/libyodaLib.so",
        latest_lib=f"{BUILD}/latest/prefix/lib/libyodaLib.so",
        meson_native="config/eessi_no_host_cmake.ini",
        harness="scripts/run_binding_abba.py",
        worker="scripts/worker_lua.lua",
    output:
        json_out=f"{OUT}/bindings/lua.json",
        eb_check=f"{OUT}/bindings/eb_check_lua.txt",
    log:
        f"{LOG}/bench_binding_lua.log",
    params:
        eb_dev=EB_DEV_LUA,
        eb_local=EB_LOCAL,
        rustflags=RUSTFLAGS,
        cargo_home=CARGO_HOME_DIR,
        build_dir=lambda wc, input: os.path.dirname(input.ready),
        seams_core=SEAMS_CORE,
        lua_src=abs_cfg(BINDINGS_CFG["lua"]["dir"]),
        fixture=BINDING_FIXTURE,
        nframes=BINDING_FIXTURE_FRAMES,
        atom_type=BINDING_FIXTURE_TYPE,
        reps=BINDING_REPS,
        threads=BINDING_THREADS,
        modes=" ".join(BINDING_MODES),
        sum_mode=BINDING_SUM_MODE,
    threads: 4
    resources:
        mem_mb=3584,
        runtime=12,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "$(dirname "{output.json_out}")"
        {{
          {params.eb_dev}
          export CARGO_HOME="{params.cargo_home}"
          export RUSTFLAGS="{params.rustflags}"
          export CARGO_BUILD_JOBS="{threads}"
          export CARGO_NET_OFFLINE=true

          # yodaStruct's vendored sol2 requires Lua 5.3/5.4 (EESSI 2026.06 ships Lua 5.5).
          # Build lua-5.4.4 from yodaStruct's own wrap using pure EESSI GCC/15.2.0 + RPATH.
          LUA54_SRC="{params.lua_src}/subprojects/lua-5.4.4"
          LUA54_BLD="{params.build_dir}/bindings/lua/lua54-build"
          LUA54_PFX="{params.build_dir}/bindings/lua/lua54-prefix"
          rm -rf "$LUA54_BLD" "$LUA54_PFX"
          mkdir -p "$LUA54_PFX/bin" "$LUA54_PFX/lib/pkgconfig" "$LUA54_PFX/include/lua5.4"
          meson setup "$LUA54_BLD" "$LUA54_SRC" \
              --native-file "{input.meson_native}" \
              --prefix "$LUA54_PFX" --libdir lib \
              -Dbuildtype=release -Ddefault_library=shared \
              -Dc_link_args="-Wl,-rpath,$LUA54_PFX/lib" \
              -Dinterpreter=true -Dloadlib=true -Dline_editing=false
          ninja -j {threads} -C "$LUA54_BLD"
          find "$LUA54_BLD" -maxdepth 1 -name 'liblua.so*' -exec cp -a {{}} "$LUA54_PFX/lib/" \;
          cp -a "$LUA54_BLD/lua" "$LUA54_PFX/bin/lua5.4"
          for hdr in lua.h luaconf.h lualib.h lauxlib.h; do
              cp -a "$LUA54_SRC/src/$hdr" "$LUA54_PFX/include/lua5.4/"
          done
          cat > "$LUA54_PFX/lib/pkgconfig/lua-5.4.pc" <<EOF
prefix=$LUA54_PFX
libdir=$LUA54_PFX/lib
includedir=$LUA54_PFX/include

Name: lua-5.4
Description: Lua 5.4.4 built with EESSI GCC/15.2.0 for yodaStruct
Version: 5.4.4
Libs: -L\${{libdir}} -Wl,-rpath,\${{libdir}} -llua -lm -ldl
Cflags: -I\${{includedir}}/lua5.4
EOF

          BASE_PC_PATH="${{PKG_CONFIG_PATH:-}}"
          BASE_PC_LIBDIR="${{PKG_CONFIG_LIBDIR:-}}"
          export PATH="$LUA54_PFX/bin:$PATH"
          export PKG_CONFIG_PATH="$LUA54_PFX/lib/pkgconfig:$BASE_PC_PATH"
          export PKG_CONFIG_LIBDIR="$LUA54_PFX/lib/pkgconfig:$BASE_PC_LIBDIR"

          for arm in off latest; do
              YS_SRC="{params.build_dir}/bindings/lua/$arm/src"
              YS_BLD="{params.build_dir}/bindings/lua/$arm/build"
              rm -rf "$YS_SRC" "$YS_BLD"
              mkdir -p "{params.build_dir}/bindings/lua/$arm"
              cp -a "{params.lua_src}" "$YS_SRC"
              rm -rf "$YS_SRC/subprojects/seams-core"
              ln -s "{params.build_dir}/$arm/src" "$YS_SRC/subprojects/seams-core"
              # Promote seams-core's nested subprojects (including pinned rgsafemath,
              # linkcell, minimage, vesin, gpulite) into yodaStruct's top-level subprojects/
              # so Meson resolves them 100% offline without touching network wraps.
              for sub_entry in "{params.build_dir}/$arm/src/subprojects/"*; do
                  sub_base=$(basename "$sub_entry")
                  case "$sub_base" in
                      lua|lua.*|lua-*|seams-core|seams-core.*|.wraplock) continue ;;
                  esac
                  rm -rf "$YS_SRC/subprojects/$sub_base"
                  ln -s "$sub_entry" "$YS_SRC/subprojects/$sub_base"
              done
              rg_opt="enabled"
              if [ "$arm" = "off" ]; then
                  rg_opt="disabled"
              fi
              meson setup "$YS_BLD" "$YS_SRC" \
                  --native-file "{input.meson_native}" \
                  -Dbuildtype=release \
                  -Dlua_version=5.4 \
                  -Dwith_chemfiles=disabled \
                  -Dwith_readcon=disabled \
                  --force-fallback-for=rgsafemath \
                  -Dwith_rgsafemath="$rg_opt" \
                  -Dseams-core:with_rgsafemath="$rg_opt" \
                  -Dseams-core:with_tests=false \
                  -Dseams-core:with_cli=false \
                  -Dseams-core:with_mpi=disabled \
                  -Dseams-core:with_gpulite=disabled \
                  -Dseams-core:with_lammps=disabled \
                  -Dseams-core:with_gromacs=disabled \
                  -Dseams-core:with_openmm=disabled \
                  -Dseams-core:with_plumed=disabled \
                  -Dseams-core:with_ira=disabled \
                  -Dseams-core:with_spglib=disabled \
                  -Dseams-core:with_sphericart=disabled \
                  -Dseams-core:with_nauty=disabled \
                  -Dseams-core:with_chemfiles=disabled \
                  -Dseams-core:with_readcon=disabled \
                  -Dseams-core:with_rgdesc=disabled \
                  -Dseams-core:with_openmp=enabled \
                  -Dseams-core:with_linkcell=enabled
              ninja -j {threads} -C "$YS_BLD" dseams_core.so
          done

          "{params.eb_local}" check \
              "$LUA54_PFX/bin/lua5.4" \
              "{params.build_dir}/bindings/lua/off/build/dseams_core.so" \
              "{params.build_dir}/bindings/lua/latest/build/dseams_core.so" \
              > "{output.eb_check}" 2>&1

          FIX="{params.seams_core}/{params.fixture}"
          OFF_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              "$LUA54_PFX/bin/lua5.4" "{input.worker}" "$FIX" "{params.nframes}" "{params.atom_type}" "{params.reps}")
          LAT_CMD="$OFF_CMD"
          OFF_ENV=$(python3 -c 'import json,sys; print(json.dumps({{"LUA_PATH": sys.argv[1], "LUA_CPATH": sys.argv[2]}}))' \
              "{params.lua_src}/lua/?.lua;;" "{params.build_dir}/bindings/lua/off/build/?.so;;")
          LAT_ENV=$(python3 -c 'import json,sys; print(json.dumps({{"LUA_PATH": sys.argv[1], "LUA_CPATH": sys.argv[2]}}))' \
              "{params.lua_src}/lua/?.lua;;" "{params.build_dir}/bindings/lua/latest/build/?.so;;")

          python3 "{input.harness}" \
              --binding lua --language "Lua (yodaStruct)" \
              --off-cmd "$OFF_CMD" --latest-cmd "$LAT_CMD" \
              --off-env "$OFF_ENV" --latest-env "$LAT_ENV" \
              --modes {params.modes} --check-repro --check-sums --sum-mode "{params.sum_mode}" \
              --threads "{params.threads}" --eb-check "{output.eb_check}" \
              --out "{output.json_out}"
        }} > "{log}" 2>&1
        """


rule bench_binding_rust:
    input:
        STACKHANDS_TOOLS_STAMP,
        ready=f"{BUILD}/.binding_sources.ready",
        off_lib=f"{BUILD}/off/prefix/lib/libseams.so",
        latest_lib=f"{BUILD}/latest/prefix/lib/libseams.so",
        harness="scripts/run_binding_abba.py",
        worker="scripts/worker_rust.rs",
    output:
        json_out=f"{OUT}/bindings/rust.json",
        eb_check=f"{OUT}/bindings/eb_check_rust.txt",
    log:
        f"{LOG}/bench_binding_rust.log",
    params:
        eb_dev=EB_DEV_CORE,
        eb_local=EB_LOCAL,
        rustflags=RUSTFLAGS,
        cargo_home=CARGO_HOME_DIR,
        build_dir=lambda wc, input: os.path.dirname(input.ready),
        seams_core=SEAMS_CORE,
        rs_src=abs_cfg(BINDINGS_CFG["rust"]["dir"]),
        fixture=BINDING_FIXTURE,
        nframes=BINDING_FIXTURE_FRAMES,
        atom_type=BINDING_FIXTURE_TYPE,
        reps=BINDING_REPS,
        threads=BINDING_THREADS,
        modes=" ".join(BINDING_MODES),
        sum_mode=BINDING_SUM_MODE,
    threads: 4
    resources:
        mem_mb=3584,
        runtime=20,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "$(dirname "{output.json_out}")"
        {{
          {params.eb_dev}
          export CARGO_HOME="{params.cargo_home}"
          export CARGO_BUILD_JOBS="{threads}"
          export CARGO_NET_OFFLINE=true

          for arm in off latest; do
              PFX="{params.build_dir}/$arm/prefix"
              WRK="{params.build_dir}/bindings/rust/$arm"
              rm -rf "$WRK"
              mkdir -p "$WRK"
              cp -a "{params.rs_src}" "$WRK/src"
              mkdir -p "$WRK/src/dseams/examples"
              cp "{input.worker}" "$WRK/src/dseams/examples/worker_rust.rs"
              (
                  cd "$WRK/src"
                  SEAMS_LIBDIR="$PFX/lib" \
                  SEAMS_INCLUDE="$PFX/include" \
                  RUSTFLAGS="{params.rustflags} -C link-arg=-Wl,-rpath,$PFX/lib" \
                      cargo build --release --offline --package dseams --example worker_rust
                  SEAMS_LIBDIR="$PFX/lib" \
                  SEAMS_INCLUDE="$PFX/include" \
                  RUSTFLAGS="{params.rustflags} -C link-arg=-Wl,-rpath,$PFX/lib" \
                      cargo test --offline --package dseams --test ice
              )
          done

          OFF_BIN="{params.build_dir}/bindings/rust/off/src/target/release/examples/worker_rust"
          LAT_BIN="{params.build_dir}/bindings/rust/latest/src/target/release/examples/worker_rust"
          "{params.eb_local}" check "$OFF_BIN" "$LAT_BIN" > "{output.eb_check}" 2>&1

          FIX="{params.seams_core}/{params.fixture}"
          OFF_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              "$OFF_BIN" "$FIX" "{params.nframes}" "{params.atom_type}" "{params.reps}" "{params.threads}")
          LAT_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              "$LAT_BIN" "$FIX" "{params.nframes}" "{params.atom_type}" "{params.reps}" "{params.threads}")

          python3 "{input.harness}" \
              --binding rust --language "Rust (dseams-rs)" \
              --off-cmd "$OFF_CMD" --latest-cmd "$LAT_CMD" \
              --modes {params.modes} --check-repro --check-sums --sum-mode "{params.sum_mode}" \
              --threads "{params.threads}" --eb-check "{output.eb_check}" \
              --out "{output.json_out}"
        }} > "{log}" 2>&1
        """


rule bench_binding_fortran:
    input:
        STACKHANDS_TOOLS_STAMP,
        ready=f"{BUILD}/.binding_sources.ready",
        off_pc=f"{BUILD}/off/prefix/lib/pkgconfig/seams.pc",
        latest_pc=f"{BUILD}/latest/prefix/lib/pkgconfig/seams.pc",
        meson_native="config/eessi_no_host_cmake.ini",
        harness="scripts/run_binding_abba.py",
        worker="scripts/worker_fortran.f90",
    output:
        json_out=f"{OUT}/bindings/fortran.json",
        eb_check=f"{OUT}/bindings/eb_check_fortran.txt",
    log:
        f"{LOG}/bench_binding_fortran.log",
    params:
        eb_dev=EB_DEV_CORE,
        eb_local=EB_LOCAL,
        build_dir=lambda wc, input: os.path.dirname(input.ready),
        seams_core=SEAMS_CORE,
        f_src=abs_cfg(BINDINGS_CFG["fortran"]["dir"]),
        fixture=BINDING_FIXTURE,
        nframes=BINDING_FIXTURE_FRAMES,
        atom_type=BINDING_FIXTURE_TYPE,
        reps=BINDING_REPS,
        threads=BINDING_THREADS,
        modes=" ".join(BINDING_MODES),
        sum_mode=BINDING_SUM_MODE,
    threads: 4
    resources:
        mem_mb=3584,
        runtime=20,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "$(dirname "{output.json_out}")"
        {{
          {params.eb_dev}
          BASE_PC_PATH="${{PKG_CONFIG_PATH:-}}"
          BASE_PC_LIBDIR="${{PKG_CONFIG_LIBDIR:-}}"

          for arm in off latest; do
              PFX="{params.build_dir}/$arm/prefix"
              rg_opt=enabled
              if [ "$arm" = off ]; then rg_opt=disabled; fi
              F_BLD="{params.build_dir}/bindings/fortran/$arm/build"
              rm -rf "$F_BLD"
              PKG_CONFIG_PATH="$PFX/lib/pkgconfig:$BASE_PC_PATH" \
              PKG_CONFIG_LIBDIR="$PFX/lib/pkgconfig:$BASE_PC_LIBDIR" \
                  meson setup "$F_BLD" "{params.f_src}" \
                      --native-file "{input.meson_native}" \
                      -Dbuildtype=release \
                      -Dwith_rgsafemath="$rg_opt" \
                      -Dfortran_link_args="-Wl,-rpath,$PFX/lib"
              ninja -j {threads} -C "$F_BLD"
              meson test -C "$F_BLD" fortran_capi fortran_check fortran_high
              MOD_DIR=$(dirname "$(find "$F_BLD" -name 'seams.mod' | head -n 1)")
              gfortran -O3 -I"$MOD_DIR" "{input.worker}" \
                  "$F_BLD/libdseams_fortran.a" "$F_BLD/libdseams_once.a" \
                  -L"$PFX/lib" -lseams -Wl,-rpath,"$PFX/lib" \
                  -o "{params.build_dir}/bindings/fortran/$arm/worker_fortran"
          done

          OFF_BIN="{params.build_dir}/bindings/fortran/off/worker_fortran"
          LAT_BIN="{params.build_dir}/bindings/fortran/latest/worker_fortran"
          "{params.eb_local}" check "$OFF_BIN" "$LAT_BIN" > "{output.eb_check}" 2>&1

          FIX="{params.seams_core}/{params.fixture}"
          OFF_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              "$OFF_BIN" "$FIX" "{params.nframes}" "{params.atom_type}" "{params.reps}" "{params.threads}")
          LAT_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              "$LAT_BIN" "$FIX" "{params.nframes}" "{params.atom_type}" "{params.reps}" "{params.threads}")

          python3 "{input.harness}" \
              --binding fortran --language "Fortran (dseams-fortran)" \
              --off-cmd "$OFF_CMD" --latest-cmd "$LAT_CMD" \
              --modes {params.modes} --check-repro --check-sums --sum-mode "{params.sum_mode}" \
              --threads "{params.threads}" --eb-check "{output.eb_check}" \
              --out "{output.json_out}"
        }} > "{log}" 2>&1
        """


rule bench_binding_r:
    input:
        STACKHANDS_TOOLS_STAMP,
        ready=f"{BUILD}/.binding_sources.ready",
        off_pc=f"{BUILD}/off/prefix/lib/pkgconfig/seams.pc",
        latest_pc=f"{BUILD}/latest/prefix/lib/pkgconfig/seams.pc",
        harness="scripts/run_binding_abba.py",
        worker="scripts/worker_r.R",
    output:
        json_out=f"{OUT}/bindings/r.json",
        eb_check=f"{OUT}/bindings/eb_check_r.txt",
    log:
        f"{LOG}/bench_binding_r.log",
    params:
        eb_dev=EB_DEV_R,
        eb_local=EB_LOCAL,
        build_dir=lambda wc, input: os.path.dirname(input.ready),
        seams_core=SEAMS_CORE,
        r_src=abs_cfg(BINDINGS_CFG["r"]["dir"]),
        fixture=BINDING_FIXTURE,
        nframes=BINDING_FIXTURE_FRAMES,
        atom_type=BINDING_FIXTURE_TYPE,
        reps=BINDING_REPS,
        threads=BINDING_THREADS,
        modes=" ".join(BINDING_MODES),
        sum_mode=BINDING_SUM_MODE,
    threads: 4
    resources:
        mem_mb=3584,
        runtime=8,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "$(dirname "{output.json_out}")"
        {{
          {params.eb_dev}
          BASE_PC_PATH="${{PKG_CONFIG_PATH:-}}"
          BASE_PC_LIBDIR="${{PKG_CONFIG_LIBDIR:-}}"
          ALL_SO=()

          for arm in off latest; do
              PFX="{params.build_dir}/$arm/prefix"
              WRK="{params.build_dir}/bindings/r/$arm"
              RLIB="$WRK/rlib"
              rm -rf "$WRK"
              mkdir -p "$RLIB"
              cp -a "{params.r_src}" "$WRK/src"
              PKG_VER=$(sed -n 's/^Version:[[:space:]]*//p' "$WRK/src/DESCRIPTION")
              ENG_VER=$(PKG_CONFIG_PATH="$PFX/lib/pkgconfig:$BASE_PC_PATH" \
                        PKG_CONFIG_LIBDIR="$PFX/lib/pkgconfig:$BASE_PC_LIBDIR" \
                        pkg-config --modversion seams)
              if [ "$ENG_VER" = "$PKG_VER" ]; then
                  rg_opt=enabled
                  if [ "$arm" = off ]; then rg_opt=disabled; fi
                  DSEAMS_WITH_RGSAFEMATH="$rg_opt" \
                  DSEAMS_SYSTEM_ENGINE=1 \
                  DSEAMS_NO_DOWNLOAD=1 \
                  SEAMS_READCON_LIBDIR="$PFX/lib" \
                  PKG_CONFIG_PATH="$PFX/lib/pkgconfig:$BASE_PC_PATH" \
                  PKG_CONFIG_LIBDIR="$PFX/lib/pkgconfig:$BASE_PC_LIBDIR" \
                      R CMD INSTALL --no-multiarch -l "$RLIB" "$WRK/src"
              else
                  SO_DIR="$WRK/so_dir"
                  mkdir -p "$SO_DIR"
                  ln -sf "$PFX/lib/libseams.so" "$SO_DIR/libseams.so"
                  ln -sf "$PFX/include/seams_version.h" "$SO_DIR/seams_version.h"
                  SEAMS_LIBDIR="$PFX/lib" \
                  SEAMS_INCLUDE="$PFX/include/seams" \
                  SEAMS_H_DIR="$PFX/include" \
                  SEAMS_SO_DIR="$SO_DIR" \
                  DSEAMS_NO_DOWNLOAD=1 \
                  SEAMS_READCON_LIBDIR="$PFX/lib" \
                      R CMD INSTALL --no-multiarch -l "$RLIB" "$WRK/src"
              fi
              while IFS= read -r -d '' so; do
                  ALL_SO+=("$so")
              done < <(find "$RLIB/dseams/libs" -name '*.so' -print0)
          done

          "{params.eb_local}" check "${{ALL_SO[@]}}" > "{output.eb_check}" 2>&1

          FIX="{params.seams_core}/{params.fixture}"
          OFF_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              Rscript "{input.worker}" "{params.build_dir}/bindings/r/off/rlib" \
              "$FIX" "{params.nframes}" "{params.atom_type}" "{params.reps}" "{params.threads}")
          LAT_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              Rscript "{input.worker}" "{params.build_dir}/bindings/r/latest/rlib" \
              "$FIX" "{params.nframes}" "{params.atom_type}" "{params.reps}" "{params.threads}")

          python3 "{input.harness}" \
              --binding r --language "R (dseams-r)" \
              --off-cmd "$OFF_CMD" --latest-cmd "$LAT_CMD" \
              --modes {params.modes} --check-repro --check-sums --sum-mode "{params.sum_mode}" \
              --threads "{params.threads}" --eb-check "{output.eb_check}" \
              --out "{output.json_out}"
        }} > "{log}" 2>&1
        """


rule bench_binding_plumed:
    input:
        STACKHANDS_TOOLS_STAMP,
        ready=f"{BUILD}/.binding_sources.ready",
        off_pc=f"{BUILD}/off/prefix/lib/pkgconfig/seams.pc",
        latest_pc=f"{BUILD}/latest/prefix/lib/pkgconfig/seams.pc",
        meson_native="config/eessi_no_host_cmake.ini",
        harness="scripts/run_binding_abba.py",
        worker="scripts/worker_plumed.py",
    output:
        json_out=f"{OUT}/bindings/plumed.json",
        eb_check=f"{OUT}/bindings/eb_check_plumed.txt",
    log:
        f"{LOG}/bench_binding_plumed.log",
    params:
        eb_dev=EB_DEV_PLUMED,
        eb_local=EB_LOCAL,
        build_dir=lambda wc, input: os.path.dirname(input.ready),
        seams_core=SEAMS_CORE,
        plumed_src=abs_cfg(BINDINGS_CFG["plumed"]["dir"]),
        fixture=PLUMED_FIXTURE,
        nframes=PLUMED_FIXTURE_FRAMES,
        reps=BINDING_REPS,
        threads=BINDING_THREADS,
        modes=" ".join(BINDING_MODES),
        sum_mode=BINDING_SUM_MODE,
    threads: 4
    resources:
        mem_mb=3584,
        runtime=8,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")" "$(dirname "{output.json_out}")"
        {{
          {params.eb_dev}
          BASE_PC_PATH="${{PKG_CONFIG_PATH:-}}"
          BASE_PC_LIBDIR="${{PKG_CONFIG_LIBDIR:-}}"
          PLUMED_BIN=$(which plumed)

          for arm in off latest; do
              PFX="{params.build_dir}/$arm/prefix"
              P_BLD="{params.build_dir}/bindings/plumed/$arm/build"
              rm -rf "$P_BLD"
              # Put $PFX/bin on PATH so dseams-plumed's find_program('seams') resolves the
              # installed arm CLI instead of falling back to subproject('seams-core') online.
              PATH="$PFX/bin:$PATH" \
              PKG_CONFIG_PATH="$PFX/lib/pkgconfig:$BASE_PC_PATH" \
              PKG_CONFIG_LIBDIR="$PFX/lib/pkgconfig:$BASE_PC_LIBDIR" \
                  meson setup "$P_BLD" "{params.plumed_src}" \
                      --native-file "{input.meson_native}" \
                      -Dbuildtype=release \
                      -Dcpp_link_args="-Wl,-rpath,$PFX/lib"
              ninja -j {threads} -C "$P_BLD" libdseams_plumed.so
          done

          OFF_SO="{params.build_dir}/bindings/plumed/off/build/libdseams_plumed.so"
          LAT_SO="{params.build_dir}/bindings/plumed/latest/build/libdseams_plumed.so"
          "{params.eb_local}" check "$OFF_SO" "$LAT_SO" > "{output.eb_check}" 2>&1

          FIX="{params.seams_core}/{params.fixture}"
          OFF_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              python3 "{input.worker}" "$PLUMED_BIN" "$OFF_SO" "$FIX" "{params.nframes}" "{params.reps}")
          LAT_CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
              python3 "{input.worker}" "$PLUMED_BIN" "$LAT_SO" "$FIX" "{params.nframes}" "{params.reps}")

          python3 "{input.harness}" \
              --binding plumed --language "PLUMED (dseams-plumed)" \
              --off-cmd "$OFF_CMD" --latest-cmd "$LAT_CMD" \
              --modes {params.modes} --check-repro --check-sums --sum-mode "{params.sum_mode}" \
              --threads "{params.threads}" --eb-check "{output.eb_check}" \
              --out "{output.json_out}"
        }} > "{log}" 2>&1
        """


if ENABLE_JULIA:
    rule bench_binding_julia:
        input:
            STACKHANDS_TOOLS_STAMP,
            f"{BUILD}/.binding_sources.ready",
            off_lib=f"{BUILD}/off/prefix/lib/libseams.so",
            latest_lib=f"{BUILD}/latest/prefix/lib/libseams.so",
            off_lang=f"{BUILD}/off/prefix/lib/libseams_lang.so",
            latest_lang=f"{BUILD}/latest/prefix/lib/libseams_lang.so",
            harness="scripts/run_binding_abba.py",
            worker="scripts/worker_julia.jl",
        output:
            json_out=f"{OUT}/bindings/julia.json",
            eb_check=f"{OUT}/bindings/eb_check_julia.txt",
        log:
            f"{LOG}/bench_binding_julia.log",
        params:
            eb_dev=EB_DEV_JULIA,
            eb_local=EB_LOCAL,
            seams_core=SEAMS_CORE,
            jl_src=abs_cfg(BINDINGS_CFG["julia"]["dir"]),
            julia_stack=JULIA_EESSI_STACK,
            julia_ver=JULIA_EESSI_VERSION,
            julia_depot=JULIA_DEPOT_DIR,
            julia_env=JULIA_ENV_DIR,
            fixture=BINDING_FIXTURE,
            nframes=BINDING_FIXTURE_FRAMES,
            atom_type=BINDING_FIXTURE_TYPE,
            reps=BINDING_REPS,
            threads=BINDING_THREADS,
            modes=" ".join(BINDING_MODES),
            sum_mode=BINDING_SUM_MODE,
        threads: 1
        resources:
            mem_mb=2048,
            runtime=20,
        shell:
            r"""
            set -euo pipefail
            mkdir -p "$(dirname "{log}")" "$(dirname "{output.json_out}")"
            {{
              {params.eb_dev}
              if ! command -v julia >/dev/null 2>&1; then
                  export EBROOTJULIA="${{EESSI_CVMFS_REPO:-/cvmfs/software.eessi.io}}/versions/{params.julia_stack}/software/${{EESSI_OS_TYPE:-linux}}/${{EESSI_SOFTWARE_SUBDIR}}/software/Julia/{params.julia_ver}"
                  export PATH="$EBROOTJULIA/bin:$PATH"
              fi
              export JULIA_DEPOT_PATH="{params.julia_depot}"
              export JULIA_PKG_OFFLINE=true

              "{params.eb_local}" check "{input.off_lib}" "{input.latest_lib}" \
                  "{input.off_lang}" "{input.latest_lang}" > "{output.eb_check}" 2>&1

              FIX="{params.seams_core}/{params.fixture}"
              STDCPP_PRELOAD=""
              if [ -n "${{EBROOTGCCCORE:-}}" ] && [ -f "${{EBROOTGCCCORE}}/lib64/libstdc++.so.6" ]; then
                  STDCPP_PRELOAD="${{EBROOTGCCCORE}}/lib64/libstdc++.so.6"
              fi
              CMD=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' \
                  julia --project="{params.julia_env}" "{input.worker}" "{params.jl_src}" \
                  "$FIX" "{params.nframes}" "{params.atom_type}" "{params.reps}")
              OFF_ENV=$(python3 -c 'import json,sys; d={{"SEAMS_LIB": sys.argv[1], "SEAMS_LANG_LIB": sys.argv[2]}}; (d.__setitem__("LD_PRELOAD", sys.argv[3]) if sys.argv[3] else None); print(json.dumps(d))' \
                  "{input.off_lib}" "{input.off_lang}" "$STDCPP_PRELOAD")
              LAT_ENV=$(python3 -c 'import json,sys; d={{"SEAMS_LIB": sys.argv[1], "SEAMS_LANG_LIB": sys.argv[2]}}; (d.__setitem__("LD_PRELOAD", sys.argv[3]) if sys.argv[3] else None); print(json.dumps(d))' \
                  "{input.latest_lib}" "{input.latest_lang}" "$STDCPP_PRELOAD")

              python3 "{input.harness}" \
                  --binding julia --language "Julia (Dseams.jl)" \
                  --off-cmd "$CMD" --latest-cmd "$CMD" \
                  --off-env "$OFF_ENV" --latest-env "$LAT_ENV" \
                  --modes {params.modes} --check-repro --check-sums --sum-mode "{params.sum_mode}" \
                  --threads "{params.threads}" --eb-check "{output.eb_check}" \
                  --out "{output.json_out}"
            }} > "{log}" 2>&1
            """
else:
    localrules:
        bench_binding_julia_skip,

    rule bench_binding_julia_skip:
        output:
            json_out=f"{OUT}/bindings/julia.json",
        log:
            f"{LOG}/bench_binding_julia_skip.log",
        params:
            payload_q=shlex.quote(
                json.dumps(
                    {
                        "binding": "julia",
                        "language": "Julia (Dseams.jl)",
                        "status": "skipped_no_eessi_module",
                        "reason": "EESSI 2026.06 on host ships no Julia module (enable_julia=false)",
                    },
                    indent=2,
                )
            ),
        shell:
            r"""
            set -euo pipefail
            mkdir -p "$(dirname "{log}")" "$(dirname "{output.json_out}")"
            printf '%s\n' {params.payload_q} > "{output.json_out}"
            echo "Julia binding skipped (enable_julia=false; no EESSI 2026.06 Julia module)" > "{log}"
            """


rule summarize_proof:
    input:
        STACKHANDS_TOOLS_STAMP,
        ozaki=expand(
            f"{OUT}/{{arm}}_t{{t}}_r{{r}}.json",
            arm=ARMS,
            t=THREADS_LIST,
            r=[1, 2],
        ),
        stress=f"{OUT}/repro_stress.csv",
        tests=expand(f"{OUT}/test_ozaki_{{arm}}.ok", arm=ARMS),
        eb_checks=expand(f"{OUT}/eb_check_{{arm}}.txt", arm=ARMS),
        asan=f"{OUT}/smooth_cv_asan.ok",
        bindings=all_binding_targets(OUT, ENABLE_BINDINGS, ENABLE_JULIA),
        binding_checks=active_eb_check_bindings(OUT, ENABLE_BINDINGS, ENABLE_JULIA),
        script="scripts/summarize_rgsafemath_proof.py",
        validation="scripts/summarize_engine_math.py",
        harness="scripts/run_binding_abba.py",
    output:
        json_out=f"{OUT}/summary.json",
        txt_out=f"{OUT}/summary.txt",
    log:
        f"{LOG}/summarize_proof.log",
    params:
        eb_dev=EB_DEV_CORE,
        out_dir=lambda wc, output: os.path.dirname(output.json_out),
        threads_arg=" ".join(str(t) for t in THREADS_LIST),
        bindings_dir=lambda wc, output: os.path.join(os.path.dirname(output.json_out), "bindings"),
        latest_ref=RGSM_LATEST_REF,
        binding_flags=(
            f"--expected-modes {' '.join(BINDING_MODES)} "
            f"--expected-bindings {' '.join(active_binding_names(ENABLE_JULIA))} "
            f"--require-repro --require-sums --published-frames {BINDING_FIXTURE_FRAMES} "
            "--compare-published cli python lua rust fortran r"
            + (" julia" if ENABLE_JULIA else "")
        ) if ENABLE_BINDINGS else "--no-bindings",
    threads: 1
    resources:
        mem_mb=1024,
        runtime=5,
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")"
        {{
          {params.eb_dev}
          python3 "{input.script}" "{params.out_dir}" {params.threads_arg} \
              --bindings-dir "{params.bindings_dir}" {params.binding_flags} \
              --latest-label "{params.latest_ref}" | tee "{output.txt_out}"
        }} > "{log}" 2>&1
        """
