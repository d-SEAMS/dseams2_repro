# Voronoi head-to-head for the d-SEAMS 2.0 paper.
#
# The engine is seams-core landing tip 5102c25c.
# Arms are that tip, main 4e0691d9, freud and OVITO.
# Each arm runs on one pinned core with one thread.
# The asv rule names the checked-out commit.
# The profile rule samples seams_voronoi_find on water_320,
# the monolayer and dump_bcc.
#
#   pixi run voronoi-h2h
#   pixi run voronoi-profile

rule voronoi_campaign:
    output:
        "results/reference/voronoi-h2h-5102c25c/summary.md",
        "results/reference/voronoi-h2h-5102c25c/samples.jsonl",
        "results/reference/voronoi-h2h-5102c25c/asv.txt",
    shell:
        "bash scripts/run_voronoi_h2h.sh"


rule voronoi_profile:
    output:
        "results/reference/voronoi-profile-5102c25c/profile.md",
    shell:
        "bash scripts/run_voronoi_profile.sh"
