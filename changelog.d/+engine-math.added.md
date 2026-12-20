A common C++ benchmark measures CHILL+ rows and compressed neighbour
graphs, Steinhardt order parameters, orientation products, matrix
multiplication and finite means across two engine builds. The paired
runner checks input digests, per-frame labels and repeated samples.
The Zen 5 reference includes four runs split between the 2.19.0 engine
and its baseline across 22 trajectories, plus two isolated kernel fixtures.
The binding workflow compares rgsafemath 0.9.0 with an explicit control
and checks the reproducible product in fresh processes. It compares the
CLI and six bindings atom by atom on a common published CHILL+ calculation.
Both summary commands accept `--check` to verify an archive in place.
The three-build report checks individual timings, matrix sizes, label
order, cancellation residuals, test records and loader logs.
The Zen 5 archive includes all twelve runs of the three builds at
one and eight threads, the eight interface reports, sanitizer logs
and the checksums for the individual records.
