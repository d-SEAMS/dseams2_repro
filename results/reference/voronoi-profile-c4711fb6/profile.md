# Voronoi tip profile

Engine `c4711fb686d990dddb3901b57099110e54bb35de`.
One pinned core and one thread.
The sampler is SIGPROF every 1 ms of CPU time.
Each sample is the interrupted instruction.
addr2line recovers the inlined calls at that instruction.
`LD_LIBRARY_PATH` stays unset.
The find pass calls `seams_voronoi_find` only.
The weight pass also calls `voronoiFacetWeights` at 3.5.

## water_320 find

Samples 798. Dropped 0.
`rep 0 frames 8 volumes_s 1.445497462 weights_s 0.000000000 volume_sum 9.749103777e+05`
`rep 1 frames 8 volumes_s 1.482685737 weights_s 0.000000000 volume_sum 9.749103777e+05`

Exclusive frames

| share | samples | frame |
| --- | --- | --- |
| 14.5 | 116 | voronoiFacets |
| 8.6 | 69 | EdgeCell::clip |
| 6.9 | 55 | EdgeCell::buildCap |
| 6.4 | 51 | linkcell::pairs::gather::finish_long_row |
| 6.1 | 49 | _dl_mcount_wrapper |
| 5.6 | 45 | operator |
| 5.3 | 42 | compactTopology |
| 5.1 | 41 | measureFaces |
| 4.8 | 38 | edgeSides8 |
| 4.0 | 32 | EdgeCell::applyPlanesScalar |
| 3.4 | 27 | place |
| 2.9 | 23 | edgeDead8 |

Inclusive frames

| share | samples | frame |
| --- | --- | --- |
| 16.3 | 130 | voronoiFacets |
| 12.4 | 99 | EdgeCell::applyPlanesScalar |
| 10.7 | 85 | EdgeCell::clip |
| 10.3 | 82 | EdgeCell::buildCap |
| 7.8 | 62 | compactTopology |
| 7.6 | 61 | operator |
| 6.4 | 51 | linkcell::pairs::gather::finish_long_row |
| 6.1 | 49 | _dl_mcount_wrapper |
| 5.3 | 42 | measureFaces |
| 4.8 | 38 | edgeSides8 |
| 4.6 | 37 | void OrthoGrid::emit<voronoiFacets |
| 3.4 | 27 | place |

Exclusive lines

| share | samples | frame |
| --- | --- | --- |
| 6.4 | 51 | linkcell::pairs::gather::finish_long_row linkcell.20847b26ebc... |
| 6.1 | 49 | _dl_mcount_wrapper ??:? |
| 2.4 | 19 | place voronoi_qlm.cpp:2318 |
| 1.9 | 15 | <linkcell::pairs::gather::Walker>::range_avx512::<false, fals... |
| 1.4 | 11 | core::slice::sort::unstable::quicksort::quicksort::<i32, <i32... |
| 1.3 | 10 | compactTopology voronoi_qlm.cpp:1807 (discriminator 1) |
| 1.1 | 9 | _ZNKSt8__detail10_Synth3wayclIddEEDaRKT_RKT0_QrqXltfL0p_fL0p0... |
| 1.0 | 8 | operator voronoi_qlm.cpp:1782 |
| 1.0 | 8 | EdgeCell::clip voronoi_qlm.cpp:1267 |
| 1.0 | 8 | EdgeCell::buildCap voronoi_qlm.cpp:2249 |
| 1.0 | 8 | compactTopology voronoi_qlm.cpp:1820 (discriminator 3) |
| 0.9 | 7 | operator voronoi_qlm.cpp:4411 |

## water_320 weights

Samples 1523. Dropped 0.
`rep 0 frames 8 volumes_s 1.423904003 weights_s 1.393666560 volume_sum 9.749103777e+05`
`rep 1 frames 8 volumes_s 1.403547448 weights_s 1.389824935 volume_sum 9.749103777e+05`

Exclusive frames

| share | samples | frame |
| --- | --- | --- |
| 12.8 | 195 | voronoiFacets |
| 8.1 | 123 | EdgeCell::buildCap |
| 8.0 | 122 | EdgeCell::clip |
| 6.6 | 100 | measureFaces |
| 6.2 | 94 | operator |
| 5.4 | 83 | compactTopology |
| 5.1 | 78 | linkcell::pairs::gather::finish_long_row |
| 5.1 | 77 | edgeSides8 |
| 4.2 | 64 | EdgeCell::applyPlanesScalar |
| 3.8 | 58 | _dl_mcount_wrapper |
| 2.9 | 44 | place |
| 2.7 | 41 | <linkcell::pairs::gather::Walker>::range_avx512::<false, false> |

Inclusive frames

| share | samples | frame |
| --- | --- | --- |
| 15.4 | 235 | voronoiFacets |
| 13.5 | 206 | EdgeCell::applyPlanesScalar |
| 11.0 | 168 | EdgeCell::buildCap |
| 9.8 | 150 | EdgeCell::clip |
| 7.9 | 120 | operator |
| 7.2 | 110 | compactTopology |
| 6.7 | 102 | measureFaces |
| 5.1 | 78 | linkcell::pairs::gather::finish_long_row |
| 5.1 | 77 | edgeSides8 |
| 4.5 | 69 | void OrthoGrid::emit<voronoiFacets |
| 3.8 | 58 | _dl_mcount_wrapper |
| 3.2 | 49 | IndexedCellClipper::measureFaces |

Exclusive lines

| share | samples | frame |
| --- | --- | --- |
| 5.1 | 78 | linkcell::pairs::gather::finish_long_row linkcell.20847b26ebc... |
| 3.8 | 58 | _dl_mcount_wrapper ??:? |
| 2.7 | 41 | <linkcell::pairs::gather::Walker>::range_avx512::<false, fals... |
| 2.6 | 40 | core::slice::sort::unstable::quicksort::quicksort::<i32, <i32... |
| 1.8 | 28 | place voronoi_qlm.cpp:2318 |
| 1.2 | 19 | compactTopology voronoi_qlm.cpp:1807 (discriminator 1) |
| 1.1 | 16 | EdgeCell::buildCap voronoi_qlm.cpp:2249 |
| 0.9 | 14 | edgeSides8 voronoi_qlm.cpp:428 (discriminator 1) |
| 0.9 | 14 | edgeSides8 voronoi_qlm.cpp:430 (discriminator 1) |
| 0.9 | 13 | EdgeCell::clip voronoi_qlm.cpp:1281 |
| 0.9 | 13 | measureFaces voronoi_qlm.cpp:1534 |
| 0.9 | 13 | EdgeCell::clip voronoi_qlm.cpp:1267 |

## monolayer find

Samples 811. Dropped 0.
`rep 0 frames 8 volumes_s 1.486038384 weights_s 0.000000000 volume_sum 9.725977349e+05`
`rep 1 frames 8 volumes_s 1.492482809 weights_s 0.000000000 volume_sum 9.725977349e+05`

Exclusive frames

| share | samples | frame |
| --- | --- | --- |
| 13.7 | 111 | voronoiFacets |
| 7.6 | 62 | EdgeCell::clip |
| 7.0 | 57 | _dl_mcount_wrapper |
| 7.0 | 57 | EdgeCell::buildCap |
| 6.3 | 51 | linkcell::pairs::gather::finish_long_row |
| 5.7 | 46 | measureFaces |
| 5.5 | 45 | compactTopology |
| 4.8 | 39 | operator |
| 4.2 | 34 | edgeSides8 |
| 3.7 | 30 | EdgeCell::applyPlanesScalar |
| 3.6 | 29 | place |
| 2.6 | 21 | edgeDead8 |

Inclusive frames

| share | samples | frame |
| --- | --- | --- |
| 15.4 | 125 | voronoiFacets |
| 13.3 | 108 | EdgeCell::applyPlanesScalar |
| 10.7 | 87 | EdgeCell::buildCap |
| 9.9 | 80 | EdgeCell::clip |
| 7.3 | 59 | compactTopology |
| 7.0 | 57 | _dl_mcount_wrapper |
| 6.8 | 55 | operator |
| 6.3 | 51 | linkcell::pairs::gather::finish_long_row |
| 5.9 | 48 | measureFaces |
| 4.2 | 34 | edgeSides8 |
| 3.6 | 29 | place |
| 3.5 | 28 | void OrthoGrid::emit<voronoiFacets |

Exclusive lines

| share | samples | frame |
| --- | --- | --- |
| 7.0 | 57 | _dl_mcount_wrapper ??:? |
| 6.3 | 51 | linkcell::pairs::gather::finish_long_row linkcell.20847b26ebc... |
| 2.7 | 22 | place voronoi_qlm.cpp:2318 |
| 2.3 | 19 | core::slice::sort::unstable::quicksort::quicksort::<i32, <i32... |
| 1.4 | 11 | EdgeCell::clip voronoi_qlm.cpp:1254 |
| 1.4 | 11 | compactTopology voronoi_qlm.cpp:1807 (discriminator 1) |
| 1.2 | 10 | <linkcell::pairs::gather::Walker>::range_avx512::<false, fals... |
| 1.2 | 10 | voronoiFacets voronoi_qlm.cpp:4561 (discriminator 1) |
| 1.1 | 9 | operator voronoi_qlm.cpp:1299 |
| 1.0 | 8 | __default_morecore ??:? |
| 1.0 | 8 | compactTopology voronoi_qlm.cpp:1820 (discriminator 3) |
| 1.0 | 8 | EdgeCell::buildCap voronoi_qlm.cpp:2244 |

## monolayer weights

Samples 1568. Dropped 0.
`rep 0 frames 8 volumes_s 1.469895997 weights_s 1.421609189 volume_sum 9.725977349e+05`
`rep 1 frames 8 volumes_s 1.459945754 weights_s 1.446486454 volume_sum 9.725977349e+05`

Exclusive frames

| share | samples | frame |
| --- | --- | --- |
| 12.9 | 203 | voronoiFacets |
| 8.8 | 138 | EdgeCell::clip |
| 7.7 | 120 | EdgeCell::buildCap |
| 6.6 | 103 | measureFaces |
| 5.4 | 85 | compactTopology |
| 5.4 | 85 | operator |
| 5.1 | 80 | linkcell::pairs::gather::finish_long_row |
| 4.6 | 72 | EdgeCell::applyPlanesScalar |
| 4.5 | 70 | edgeSides8 |
| 4.1 | 64 | _dl_mcount_wrapper |
| 2.7 | 43 | core::slice::sort::unstable::quicksort::quicksort::<i32, <i32... |
| 2.7 | 42 | place |

Inclusive frames

| share | samples | frame |
| --- | --- | --- |
| 14.8 | 232 | voronoiFacets |
| 14.5 | 228 | EdgeCell::applyPlanesScalar |
| 10.7 | 167 | EdgeCell::clip |
| 10.3 | 162 | EdgeCell::buildCap |
| 7.4 | 116 | compactTopology |
| 6.9 | 108 | IndexedCellClipper::measureFaces |
| 6.6 | 104 | measureFaces |
| 6.2 | 98 | operator |
| 5.1 | 80 | linkcell::pairs::gather::finish_long_row |
| 4.5 | 70 | edgeSides8 |
| 4.1 | 64 | _dl_mcount_wrapper |
| 3.8 | 60 | void OrthoGrid::emit<voronoiFacets |

Exclusive lines

| share | samples | frame |
| --- | --- | --- |
| 5.1 | 80 | linkcell::pairs::gather::finish_long_row linkcell.20847b26ebc... |
| 4.1 | 64 | _dl_mcount_wrapper ??:? |
| 2.7 | 43 | core::slice::sort::unstable::quicksort::quicksort::<i32, <i32... |
| 2.0 | 31 | place voronoi_qlm.cpp:2318 |
| 1.8 | 28 | <linkcell::pairs::gather::Walker>::range_avx512::<false, fals... |
| 1.4 | 22 | EdgeCell::buildCap voronoi_qlm.cpp:2244 |
| 1.0 | 16 | <linkcell::pairs::gather::Gathered>::write::{closure#1} linkc... |
| 1.0 | 16 | voronoiFacets voronoi_qlm.cpp:4561 (discriminator 1) |
| 1.0 | 16 | EdgeCell::buildCap voronoi_qlm.cpp:2249 |
| 0.9 | 14 | __default_morecore ??:? |
| 0.9 | 14 | voronoiFacets voronoi_qlm.cpp:2561 |
| 0.8 | 13 | EdgeCell::clip voronoi_qlm.cpp:1254 |

## dump_bcc find

Samples 224. Dropped 0.
`rep 0 frames 60 volumes_s 0.230643790 weights_s 0.000000000 volume_sum 2.478971182e+04`
`rep 1 frames 60 volumes_s 0.215947142 weights_s 0.000000000 volume_sum 2.478971182e+04`
`rep 2 frames 60 volumes_s 0.215972749 weights_s 0.000000000 volume_sum 2.478971182e+04`
`rep 3 frames 60 volumes_s 0.215875827 weights_s 0.000000000 volume_sum 2.478971182e+04`

Exclusive frames

| share | samples | frame |
| --- | --- | --- |
| 14.7 | 33 | voronoiFacets |
| 14.3 | 32 | <linkcell::pairs::gather::Walker>::range_avx512::<false, false> |
| 11.2 | 25 | EdgeCell::buildCap |
| 9.8 | 22 | compactTopology |
| 9.4 | 21 | clip |
| 4.0 | 9 | operator |
| 4.0 | 9 | edgeHull8 |
| 4.0 | 9 | measureFaces |
| 3.6 | 8 | edgeSides8 |
| 3.1 | 7 | _ZNSt4pairIdiEaSEOS0_Qcl13_S_assignableIT_T0_EE |
| 3.1 | 7 | EdgeCell::applyPlanesScalar |
| 2.7 | 6 | _dl_mcount_wrapper |

Inclusive frames

| share | samples | frame |
| --- | --- | --- |
| 14.7 | 33 | voronoiFacets |
| 14.3 | 32 | compactTopology |
| 14.3 | 32 | <linkcell::pairs::gather::Walker>::range_avx512::<false, false> |
| 13.8 | 31 | applyPlanesScalar |
| 13.4 | 30 | EdgeCell::buildCap |
| 10.3 | 23 | __gnu_cxx::__normal_iterator<std::pair<double, int>*, std::ve... |
| 10.3 | 23 | clip |
| 9.4 | 21 | void std::__introselect<__gnu_cxx::__normal_iterator<std::pai... |
| 9.4 | 21 | void std::nth_element<__gnu_cxx::__normal_iterator<std::pair<... |
| 4.9 | 11 | IndexedCellClipper::measureFaces |
| 4.9 | 11 | measureFaces |
| 4.5 | 10 | operator |

Exclusive lines

| share | samples | frame |
| --- | --- | --- |
| 14.3 | 32 | <linkcell::pairs::gather::Walker>::range_avx512::<false, fals... |
| 8.0 | 18 | clip voronoi_qlm.cpp:1267 |
| 2.7 | 6 | operator voronoi_qlm.cpp:1782 |
| 2.7 | 6 | compactTopology voronoi_qlm.cpp:1804 |
| 2.7 | 6 | _dl_mcount_wrapper ??:? |
| 2.2 | 5 | _ZNSt4pairIdiEaSEOS0_Qcl13_S_assignableIT_T0_EE stl_pair.h:606 |
| 2.2 | 5 | place voronoi_qlm.cpp:2318 |
| 1.8 | 4 | voronoiFacets voronoi_qlm.cpp:5258 (discriminator 2) |
| 1.8 | 4 | compactTopology voronoi_qlm.cpp:1807 (discriminator 1) |
| 1.8 | 4 | EdgeCell::buildCap voronoi_qlm.cpp:2249 |
| 1.8 | 4 | EdgeCell::buildCap voronoi_qlm.cpp:2244 |
| 1.3 | 3 | voronoiFacets voronoi_qlm.cpp:4570 |

## dump_bcc weights

Samples 434. Dropped 0.
`rep 0 frames 60 volumes_s 0.219459969 weights_s 0.211648780 volume_sum 2.478971182e+04`
`rep 1 frames 60 volumes_s 0.217899932 weights_s 0.209670237 volume_sum 2.478971182e+04`
`rep 2 frames 60 volumes_s 0.216533227 weights_s 0.207862484 volume_sum 2.478971182e+04`
`rep 3 frames 60 volumes_s 0.216373681 weights_s 0.208637040 volume_sum 2.478971182e+04`

Exclusive frames

| share | samples | frame |
| --- | --- | --- |
| 17.5 | 76 | <linkcell::pairs::gather::Walker>::range_avx512::<false, false> |
| 15.4 | 67 | voronoiFacets |
| 10.1 | 44 | clip |
| 8.8 | 38 | EdgeCell::buildCap |
| 7.1 | 31 | place |
| 6.5 | 28 | compactTopology |
| 6.0 | 26 | measureFaces |
| 3.5 | 15 | edgeHull8 |
| 3.2 | 14 | EdgeCell::applyPlanesScalar |
| 2.5 | 11 | operator |
| 2.3 | 10 | edgeDead8 |
| 2.3 | 10 | edgeSides8 |

Inclusive frames

| share | samples | frame |
| --- | --- | --- |
| 17.5 | 76 | <linkcell::pairs::gather::Walker>::range_avx512::<false, false> |
| 15.9 | 69 | EdgeCell::buildCap |
| 15.4 | 67 | voronoiFacets |
| 13.1 | 57 | EdgeCell::applyPlanesScalar |
| 10.8 | 47 | clip |
| 10.8 | 47 | __gnu_cxx::__normal_iterator<std::pair<double, int>*, std::ve... |
| 10.1 | 44 | void std::__introselect<__gnu_cxx::__normal_iterator<std::pai... |
| 10.1 | 44 | void std::nth_element<__gnu_cxx::__normal_iterator<std::pair<... |
| 9.7 | 42 | compactTopology |
| 7.1 | 31 | place |
| 6.7 | 29 | measureFaces |
| 5.3 | 23 | _ZNKSt8__detail10_Synth3wayclIddEEDaRKT_RKT0_QrqXltfL0p_fL0p0... |

Exclusive lines

| share | samples | frame |
| --- | --- | --- |
| 17.5 | 76 | <linkcell::pairs::gather::Walker>::range_avx512::<false, fals... |
| 9.4 | 41 | clip voronoi_qlm.cpp:1267 |
| 6.0 | 26 | place voronoi_qlm.cpp:2318 |
| 1.6 | 7 | EdgeCell::buildCap voronoi_qlm.cpp:2244 |
| 1.6 | 7 | operator voronoi_qlm.cpp:1782 |
| 1.6 | 7 | voronoiFacets voronoi_qlm.cpp:4561 (discriminator 1) |
| 1.4 | 6 | compactTopology voronoi_qlm.cpp:1807 (discriminator 1) |
| 1.4 | 6 | EdgeCell::buildCap voronoi_qlm.cpp:2249 |
| 1.2 | 5 | void std::__unguarded_insertion_sort<__gnu_cxx::__normal_iter... |
| 1.2 | 5 | voronoiFacets voronoi_qlm.cpp:5230 |
| 0.9 | 4 | _dl_mcount_wrapper ??:? |
| 0.9 | 4 | malloc ??:? |
