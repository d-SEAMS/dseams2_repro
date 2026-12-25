# Voronoi head-to-head for the d-SEAMS 2.0 paper.
#
# The engine is folded seams-core tip c4711fb6.
# Arms are that tip, develop e38a9c46, freud and OVITO.
# Each arm runs on one pinned core with one thread.
# The asv rule names the checked-out commit.
# The profile rule samples seams_voronoi_find on water_320,
# the monolayer and dump_bcc.
#
#   pixi run voronoi-h2h
#   pixi run voronoi-profile

rule voronoi_campaign:
    output:
        "results/reference/voronoi-h2h-c4711fb6/summary.md",
        "results/reference/voronoi-h2h-c4711fb6/samples.jsonl",
        "results/reference/voronoi-h2h-c4711fb6/asv.txt",
    shell:
        "bash scripts/run_voronoi_h2h.sh"


rule voronoi_profile:
    output:
        "results/reference/voronoi-profile-c4711fb6/profile.md",
    shell:
        "bash scripts/run_voronoi_profile.sh"
