The Zen 5 backend comparison states what its eight-thread sums measure.
In every build some trajectories waited several milliseconds for a
thread without a core. Over the runs without a wait, the control and
`rgsafemath` 0.9.0 take about the same time for CHILL+ FP64 and Ozaki-I,
and 0.9.0 is 2.11 times faster for Dot2 and 12.31 times for Ozaki-II.
`scripts/thread_waits.jq` counts the waits and prints the ratios.
