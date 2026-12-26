# Sum the call times of every build with every number of threads.
#
#   data=results/reference/zen5-rgsafemath-v090
#   jq -n -r -f scripts/thread_sums.jq "$data"/*_t{1,8}_r*.json | column -t
#
# One row per kernel, build and number of threads. The columns r1, r2, ... hold
# the sum over the trajectories of their median call times in that run, in
# milliseconds, and mean is the mean of these columns. A trajectory waits in a
# run when its median with several threads exceeds every one-thread median of
# the same build and kernel by more than 2 ms. The column waits counts them for
# each run.

def threshold_ms: 2;
def key: "\(.build) \(.kernel) \(.file)";
def digits($n): pow(10; $n) as $p | (. * $p | round) / $p;

[ inputs
  | (input_filename | capture("(?<build>[^/]+)_t[0-9]+_r(?<run>[0-9]+)\\.json$")) as $arm
  | .threads as $threads
  | .kernels[]
  | select(.median_ms != null)
  | {build: $arm.build, run: ($arm.run | tonumber), threads: $threads, file, kernel, ms: .median_ms}
] as $rows
| (reduce ($rows[] | select(.threads == 1)) as $row ({};
     ($row | key) as $k | .[$k] = ([.[$k], $row.ms] | max))) as $serial
| ([$rows[] | .run] | unique) as $runs
| ( ["kernel", "build", "threads", "trajectories"] + [$runs[] | "r\(.)"] + ["mean", "waits"] ),
  ( $rows
    | group_by([.kernel, .build, .threads])[]
    | . as $group
    | [$runs[] as $r | [$group[] | select(.run == $r) | .ms] | add] as $sums
    | [ $runs[] as $r
        | [ $group[]
            | select(.run == $r and .threads > 1)
            | select(.ms - $serial[key] > threshold_ms) ]
        | length ] as $waits
    | [.[0].kernel, .[0].build, .[0].threads, (map(.file) | unique | length)]
      + ($sums | map(digits(4)))
      + [($sums | add / length | digits(4)), ($waits | map(tostring) | join(","))] )
| @tsv
