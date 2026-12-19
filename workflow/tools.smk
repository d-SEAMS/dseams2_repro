# Local rule to materialize pinned stackhands static binaries (eb-local,
# eessi-arch-guard, eb-keep-logs, eb-staged-rebuild, eb-stack) into .tools/bin
# with SHA-256 verification. Follows stackhands/easybuild-workflow-template.
import os
from pathlib import Path

REPO_ROOT = Path(workflow.basedir).parent.resolve()
STACKHANDS_TOOLS_DIR = Path(
    os.environ.get("WORKFLOW_TOOLS") or (REPO_ROOT / ".tools" / "bin")
).resolve()
STACKHANDS_TOOLS_STAMP = str(STACKHANDS_TOOLS_DIR / ".pinned")
EB_LOCAL = str(STACKHANDS_TOOLS_DIR / "eb-local")


localrules:
    stackhands_tools,


rule stackhands_tools:
    input:
        pins=str(REPO_ROOT / "config" / "stackhands-tools.yaml"),
        script=str(REPO_ROOT / "scripts" / "fetch_stackhands_tools.py"),
    output:
        STACKHANDS_TOOLS_STAMP,
    log:
        str(REPO_ROOT / "logs" / "stackhands_tools.log"),
    params:
        tools_dir=lambda wc, output: os.path.dirname(output[0]),
    shell:
        r"""
        set -euo pipefail
        mkdir -p "$(dirname "{log}")"
        python3 "{input.script}" "{input.pins}" "{params.tools_dir}" "{output}" > "{log}" 2>&1
        """
