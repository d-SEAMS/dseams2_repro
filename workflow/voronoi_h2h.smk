# Voronoi head-to-head for the d-SEAMS 2.0 paper.
#
# The engine is the folded seams-core v10 series plus the Qt loader fix.
# Arms are that tip, develop e38a9c46, freud and OVITO.
# Each arm runs on one pinned core with one thread.
#
#   pixi run voronoi-h2h

rule voronoi_campaign:
    output:
        "results/reference/voronoi-h2h-v10/summary.md",
        "results/reference/voronoi-h2h-v10/samples.jsonl",
        "results/reference/voronoi-h2h-v10/asv.txt",
    shell:
        "bash scripts/run_voronoi_h2h.sh"
