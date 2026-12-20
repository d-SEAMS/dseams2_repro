# Helper definitions for workflow/rgsafemath_proof.smk (separated from rules
# so `snakemake --lint` stays clean on modularization).
import os
import shlex


def abs_cfg(path_str):
    return os.path.abspath(path_str)


def eb_dev_snippet(eb_local_bin, modules, cmake_ignore):
    mods = " ".join(shlex.quote(m) for m in modules)
    return (
        f'export FPATH="${{FPATH:-}}"; '
        f'eval "$({shlex.quote(eb_local_bin)} dev --pure --strict {mods})"; '
        f'export PKG_CONFIG_LIBDIR="${{PKG_CONFIG_PATH:-}}"; '
        f'export CMAKE_IGNORE_PREFIX_PATH={shlex.quote(cmake_ignore)}'
    )


def arm_rgsafemath_dir(arm, v060_dir, latest_dir):
    if arm == "v060":
        return v060_dir
    if arm == "latest":
        return latest_dir
    return ""


def arm_rgsafemath_opt(arm):
    return "disabled" if arm == "off" else "enabled"


def all_binding_targets(out_dir, enable_bindings, enable_julia):
    if not enable_bindings:
        return []
    names = ["cli", "python", "lua", "rust", "fortran", "r", "plumed", "julia"]
    return [f"{out_dir}/bindings/{name}.json" for name in names]


def active_binding_names(enable_julia):
    names = ["cli", "python", "lua", "rust", "fortran", "r", "plumed"]
    if enable_julia:
        names.append("julia")
    return names


def active_eb_check_bindings(out_dir, enable_bindings, enable_julia):
    if not enable_bindings:
        return []
    return [f"{out_dir}/bindings/eb_check_{name}.txt" for name in active_binding_names(enable_julia)]
