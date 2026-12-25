# Voronoi tip profile

Engine `5f4250dc6b16cc454c54a6129a6b8dabe4fc9b53`.
One pinned core and one thread.
The sampler is a signal every 1 ms of CPU time.
Each sample is the interrupted instruction.
`LD_LIBRARY_PATH` stays unset.
The find pass calls `seams_voronoi_find` only.
The weight pass also calls `voronoiFacetWeights` at 3.5.

## Water find

Samples 740.
Dropped 0.
Rep 0 took 1.348859400 s over 8 frames.
Rep 1 took 1.330439917 s over 8 frames.
The facet routine leads at 10.5 percent.
The cell clip is 9.1 percent.
The cap builder is 6.9 percent.
The pair gather is 6.4 percent.
Face measurement is 5.8 percent.
Plane application is 5.3 percent.
Compaction is 4.6 percent.
Vertex placement is 3.8 percent.
The eight-wide side test is 3.4 percent.

## Water weights

Samples 1523.
Dropped 0.
The weight pass repeats the find and then adds facet weights.

## Monolayer find

Samples 751.
Dropped 0.
Rep 0 took 1.396559029 s over 8 frames.
Rep 1 took 1.356994728 s over 8 frames.
The facet routine is 11.1 percent.
The cap builder is 7.6 percent.
The cell clip is 7.2 percent.
Plane application is 5.9 percent.
Face measurement is 5.6 percent.
The pair gather and the eight-wide side test are each 5.3 percent.

## Monolayer weights

Samples 1461.
Dropped 0.
Weights add the facet-weight call on these same frames.

## Bcc find

Samples 207.
Dropped 0.
Two repetitions took 0.201372248 s and 0.202685499 s.
The other two took 0.207001960 s and 0.199186023 s.
The pair walk is 17.9 percent.
The cap builder is 15.0 percent.
The cell clip is 11.1 percent.
The facet routine is 7.7 percent.
Plane application is 6.8 percent.
Face measurement is 6.3 percent.
The hull update is 5.8 percent.
Compaction is 5.3 percent.

## Bcc weights

Samples 398.
Dropped 0.
Weights follow the find and then score the facets.
