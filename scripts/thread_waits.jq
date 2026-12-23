# Count the scheduler waits in the multi-thread runs of the three-build comparison.
#
#   data=results/reference/zen5-rgsafemath-v090
#   jq -n -r -f scripts/thread_waits.jq "$data"/{off,v060,latest}_t{1,8}_r{1,2}.json
#
# A trajectory waits in a run when its median with several threads exceeds
# both one-thread medians of the same build and kernel by more than 2 ms.
# ratio_all divides the control time by the time with the newest rgsafemath
# over all runs. The columns after it use only the runs without a wait. A
# trajectory is kept when every build has such a run, and its time is the mean
# over those runs. The times are sums over the kept trajectories in
# milliseconds. ratio_kept compares them, and ratio_one compares the
# one-thread times of the same trajectories.

def threshold_ms: 2;
def key: "\(.build) \(.kernel) \(.file)";
def digits($n): pow(10; $n) as $p | (. * $p | round) / $p;
def total($build):
  map(select(.build == $build)) | group_by(.file) | map(map(.ms) | add / length) | add // 0;
def ratio: total("latest") as $new | if $new > 0 then total("off") / $new | digits(4) else "-" end;

["off", "v060", "latest"] as $builds
| [ inputs
    | (input_filename | capture("(?<build>off|v060|latest)_t[0-9]+_r(?<run>[0-9]+)\\.json$")) as $arm
    | .threads as $threads
    | .kernels[]
    | select(.median_ms != null)
    | {build: $arm.build, run: $arm.run, threads: $threads, file, kernel, ms: .median_ms}
  ] as $rows
| (reduce ($rows[] | select(.threads == 1)) as $row ({};
     ($row | key) as $k | .[$k] = ([.[$k], $row.ms] | max))) as $serial
| ([$rows[] | select(.threads > 1) | .run] | unique) as $runs
| ( ["kernel", "trajectories"]
    + [$builds[] as $b | $runs[] as $r | "waits_\($b)_r\($r)"]
    + ["ratio_all", "kept", "off_ms", "v060_ms", "latest_ms", "ratio_kept", "ratio_one"] ),
  ( $rows
    | group_by(.kernel)[]
    | map(select(.threads == 1)) as $one
    | map(select(.threads > 1) | .waits = (.ms - $serial[key] > threshold_ms)) as $team
    | ($team | map(select(.waits | not))) as $clean
    | ($clean | group_by(.file)
       | map(select((map(.build) | unique | length) == ($builds | length)) | .[0].file)) as $kept
    | ($clean | map(select(.file | IN($kept[])))) as $clean
    | [$team[0].kernel, ($team | map(.file) | unique | length)]
      + [ $builds[] as $b | $runs[] as $r
          | [$team[] | select(.build == $b and .run == $r and .waits)] | length ]
      + [($team | ratio), ($kept | length)]
      + [$builds[] as $b | $clean | total($b) | digits(4)]
      + [($clean | ratio), ($one | map(select(.file | IN($kept[]))) | ratio)] )
| @tsv
