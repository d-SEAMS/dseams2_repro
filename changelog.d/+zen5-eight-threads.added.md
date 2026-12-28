The eight-thread runs of releases 2.19.1 and 2.20.0 on Zen 5 have a record
under `results/reference/zen5-rgsafemath-eight-threads/`, with core-use
accounting, per-thread measurements showing what the calls waited for, and
timings of the repair. `scripts/thread_sums.jq` adds up the times across the
trajectories.
