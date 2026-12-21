The binding revision comparison records both timing orders for the CLI
and six bindings, with per-frame CHILL+ hashes. Compare 2.19.1 with
2.18.8 for the four common products or with 2.19.0 for all five.
The reader also verifies the 2.18.8 and 2.19.0 archive. The Python
wheel comparison archives paired `abbabaab` timings and per-site values
for `pydseamslib==2.19.0` against standalone `pydseamslib==2.19.1` on
tetrahedral order and the local structure index across three periodic
inputs (1.16x to 2.99x faster, max absolute error `<= 4.00e-15`). Two
runs of the isolated Steinhardt calculation check the loaded libraries
and all local and neighbour-averaged values for orders 3 and 12, and
the `2.19.1` maintenance notes record the signed `v2.19.1` tag
provenance and release asset SHA-256 digests. The verification script
checks the inputs, time records, wheel comparison archive, and shared
output digest.
