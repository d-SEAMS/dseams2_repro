# Count the scheduler waits in the multi-thread runs of the three-build comparison.
#
#   data=results/reference/zen5-rgsafemath-v090
#   jq -n -r -f scripts/thread_waits.jq "$data"/{off,v060,latest}_t{1,8}_r{1,2}.json
#
# A trajectory waits in a run when its median with several threads exceeds
# both one-thread medians of the same build and kernel by more than 2 ms.
# ratio_all divides the control time by the time with the newest rgsafemath
# over all trajectories. ratio_kept leaves out each trajectory that waits in
# any build or run. The kept times are sums over trajectories in milliseconds,
# averaged over the runs of a build.

def threshold_ms: 2;
def key: "\(.build) \(.kernel) \(.file)";
def digits($n): pow(10; $n) as $p | (. * $p | round) / $p;
def total($build; $runs): [.[] | select(.build == $build) | .ms] | (add // 0) / $runs;
def ratio($a; $b): if $b > 0 then $a / $b | digits(4) else "-" end;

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
| [ $rows[] | select(.threads > 1) | .waits = (.ms - $serial[key] > threshold_ms) ] as $team
| ([$team[].run] | unique) as $runs
| ( ["kernel", "trajectories"]
    + [$builds[] as $b | $runs[] as $r | "waits_\($b)_r\($r)"]
    + ["ratio_all", "kept", "off_ms", "v060_ms", "latest_ms", "ratio_kept"] ),
  ( $team
    | group_by(.kernel)[]
    | . as $all
    | ([.[] | select(.waits) | .file] | unique) as $waited
    | map(select(.file | IN($waited[]) | not)) as $kept
    | [$all[0].kernel, ([$all[].file] | unique | length)]
      + [ $builds[] as $b | $runs[] as $r
          | [$all[] | select(.build == $b and .run == $r and .waits)] | length ]
      + [ ratio($all | total("off"; $runs | length); $all | total("latest"; $runs | length)),
          ([$kept[].file] | unique | length) ]
      + [ $builds[] as $b | $kept | total($b; $runs | length) | digits(4) ]
      + [ ratio($kept | total("off"; $runs | length); $kept | total("latest"; $runs | length)) ] )
| @tsv
