# Head-to-head for tip 5f4250dc

Median seconds per pass over the kept frames.
Volumes time `seams_voronoi_find`.
Weights time `voronoiFacetWeights`.
Freud and the visualization tool report one value per pass.
Six rounds, core 0, every round kept.
The tip is `5f4250dc6b16cc454c54a6129a6b8dabe4fc9b53`.
The previous develop tip is `0a790ecb`.
The main arm is `4e0691d9`.

Volumes:

| system | tip vol | prev vol | main vol | freud vol | tool vol |
| --- | --- | --- | --- | --- | --- |
| nanotube_240 | 0.782255 | 0.782471 | 2.86748 | 2.14441 | 1.28793 |
| water_320 | 1.33894 | 1.31577 | 2.94648 | 2.49911 | 1.57979 |
| monolayer | 1.35394 | 1.34961 | 3.00152 | 2.48108 | 1.58693 |
| dump_bcc | 0.203236 | 0.203892 | 0.343679 | 0.418624 | 0.258009 |
| dump_l | 0.31505 | 0.315355 | 0.623068 | 0.683442 | 0.42882 |
| mW_cubic | 0.347868 | 0.350458 | 0.762508 | 0.863131 | 0.508643 |
| nucleation | 0.75112 | 0.753305 | 1.52284 | 1.7407 | 1.03836 |
| ice1h | 0.00108924 | 0.00108942 | 0.00226416 | 0.00311205 | 0.001876 |

Weights:

| system | tip w | prev w | main w | freud w | tool w |
| --- | --- | --- | --- | --- | --- |
| nanotube_240 | 0.760297 | 0.760727 | 2.78006 | 2.14441 | 1.28793 |
| water_320 | 1.30878 | 1.29616 | 2.73181 | 2.49911 | 1.57979 |
| monolayer | 1.30404 | 1.28722 | 2.75666 | 2.48108 | 1.58693 |
| dump_bcc | 0.193647 | 0.194968 | 0.317024 | 0.418624 | 0.258009 |
| dump_l | 0.310778 | 0.310086 | 0.580648 | 0.683442 | 0.42882 |
| mW_cubic | 0.311542 | 0.312734 | 0.626747 | 0.863131 | 0.508643 |
| nucleation | 0.676358 | 0.6781 | 1.25027 | 1.7407 | 1.03836 |
| ice1h | 0.00102213 | 0.00102228 | 0.00206918 | 0.00311205 | 0.001876 |

The tip and the previous develop tip are tied within noise.
Round by round, the tip-to-previous volume ratio falls on both sides of 1 on every system.
Volume sums of the tip and the previous tip agree.
The main arm agrees with those sums.
The visualization tool agrees as well.
Freud differs in the last printed digits.
The samples record volume sums and do not record cell hashes.
The full sample list is `samples.jsonl`.
The quartiles are `iqr.md`.
