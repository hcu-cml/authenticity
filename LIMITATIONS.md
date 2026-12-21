# Limitations

Stated plainly, because a benchmark is only useful if its boundaries are known. Nothing here is a defect to be fixed before use; each item is a property of the dataset that changes how a result should be interpreted.

## Coverage and scope

**Five cities, three continents, one deep-fusion city.** All four provenance layers exist for Hamburg only. Helsinki, Zurich, New York, and Tokyo carry the authoritative layer plus whole-city OSM fusion. Findings may not transfer to regions with different cadastral traditions or different OpenStreetMap community density. The binding constraint on the ML-predicted layer is availability of inference imagery, not of code.

**Uneven attribute coverage across cities, by source design.** Roof type exists in two of five cities, cadastral building function in one, storey counts in three. New York's source model carries no authoritative height at all. A result reported only on the best-covered city would misrepresent the corpus, which is why per-city numbers are released rather than a single average.

**Release extents differ by more than an order of magnitude.** Helsinki is a single-district release (Kalasatama; 14 km² bounding box, 2,980 buildings); Hamburg's bounding box spans a federal state (7,117 km²); Zurich is a canton-wide tile scatter. Cross-city comparisons of absolute counts compare release boundaries as much as cities.

**Source vintages span 2016 to 2025 and are not harmonized.** Each city's graph reflects its own source date. Comparing building stock across cities compares differently dated snapshots.

**Tokyo is scoped to the PLATEAU B-core modules** (`bldg`, `tran`, `brid`, `frn`, `veg`, `wtr`) and is predominantly LoD1. Land use, terrain, underground structures, and the PLATEAU ADE extensions are excluded by design.

## Data properties that will surprise a naive query

**Source sentinels are preserved, not repaired.** Tokyo uses `-9999` for missing `measuredHeight` (36,071 buildings) and `9999` for storey counts (225,776 buildings, 11.3 % of the city, equal to the column maximum). Under the lossless-ingest principle these are stored verbatim. Any aggregate over height or storeys on Tokyo must exclude them; the benchmark's gold queries guard height aggregates with `> -999`, and the storey templates deliberately do not, with the caveat documented. A model that returns the sentinel as "the tallest building" is reproducing the data faithfully and failing the question.

**Upstream encoding damage is preserved.** The Helsinki export carries corrupted Finnish diacritics (1,490 Unicode replacement characters across 283 values). The integrity gates confirm we preserved them faithfully; we did not attempt to guess the intended characters.

**No materialized proximity edges.** Building-to-building proximity edges explode edge counts at city scale and slow both ingest and query, so they are opt-in in the pipeline and off in every released graph. Proximity must be answered at query time through the R-tree layers and centroid distances. This is deliberate and uniform across cities.

**Per-city coordinate reference systems.** There is no single global CRS. Every metric computation must use the city's own CRS, and the R-tree layers store Cartesian metres, which is not what a geographic-layer spatial procedure assumes. This exact mismatch produced a gold-query defect during construction (see [CHANGELOG.md](CHANGELOG.md)).

**Non-unique source identifiers were resolved, not erased.** Where a source repeats a `gml:id`, the graph either deduplicates (identical content) or splits onto a synthesized id with the original in `source_gml_id`. A query that assumes `Building.id` equals the published `gml:id` will be right almost everywhere and wrong for 61 Helsinki, 40 Zurich, and 468 Tokyo buildings.

## Benchmark A limitations

**Template-generated questions.** 1,394 instances come from 84 templates with three accepted paraphrases each and slot values read from the live graph. This buys grounding and verifiability at the cost of the phrasing diversity a hand-authored suite would have. Linguistic variety is documented rather than claimed: per-category, per-difficulty, and per-language counts ship with the suite. A free-form split of 91 questions, written in their own words by six people not involved in template design, shows the size of the gap: execution accuracy falls from 32.3 to 55.6 % on template test questions to 7.5 to 20.0 % ([benchmark_a/baselines/v1.0.1/freeform.md](benchmark_a/baselines/v1.0.1/freeform.md)). With 91 questions, 66 of them on Hamburg, its intervals overlap widely between models.

**Smaller than single-source text-to-query suites.** Comparable text-to-Cypher datasets have 10 k to 44 k questions (CypherBench, Mind the Query, and the Neo4j Text2Cypher dataset, many of whose questions are not grounded in an executable graph). The size here follows from the requirement that every question be verified against a real city-scale graph, with gold answers materialized and infeasibility guard-proven. The scaling path (more slot samples per template, more cities) needs no redesign.

**Multilingual variants are author-produced, not native-speaker certified.** German variants across all cities and Japanese variants on Tokyo (95 instances: 75 German, 20 Japanese) were authored and checked against the gold, but a native-fluency review is future work.

**Gold answers encode one defensible output shape.** Several questions admit more than one reasonable result shape (a bare fraction against a count-plus-coverage triple, for instance). Scoring compares rows as a multiset (in the gold query's order for ranked templates) and ignores column names, but a model returning extra columns or a differently rounded value scores wrong. Where this occurred in the baselines it is diagnosed per question in the baseline reports rather than silently absorbed.

**The July 2026 runs predate the spatial gold correction.** The released suite carries corrected proximity gold; the superseded July baseline runs were scored against the earlier version of those five templates. Affected questions and the effect on those numbers are enumerated in [benchmark_a/baselines/README.md](benchmark_a/baselines/README.md). The paper's reference results ([benchmark_a/baselines/v1.0.1/](benchmark_a/baselines/v1.0.1/)) were run on the corrected suite.

**Reference results are a reference point, not a survey of models.** The reference results of ten models ([benchmark_a/baselines/v1.0.1/](benchmark_a/baselines/v1.0.1/)) are closed-book runs with schema-only context. They show what the suite asks of current models, not how all models rank. Further results are listed only when they follow the [reporting policy](README.md#reporting-results), which keeps single-call and assisted runs apart.

**Test-set exposure.** The test gold of suite 1.0 has been public since 27 July 2026 (it remains in this repository's git history). All reference models ran zero-shot. Except for Qwen3.8 27B (cutoff undisclosed), the training cutoffs of the models released after 27 July (April to June 2026) precede that date, which reduces but cannot exclude contamination. The next suite version replaces the test split and keeps its gold private.

## Benchmark B limitations

**Matching as link prediction is intrinsically bounded.** An `ENRICHED_BY` edge is *defined* by footprint overlap, so the quantity that defines the label cannot be a decoder feature. A spatial-distance rule reaches 0.95 to 0.996 ROC-AUC on nearest-neighbor negatives, ahead of the learned encoders at 0.79 to 0.87. Those encoder scores rest mostly on a hold-out shortcut: the true partner of a held-out pair is unlinked in the message-passing graph, and a rule that only checks this reaches 0.72 to 0.84. The aware encoder's coverage features are computed over all correspondences, held-out ones included, so its reported T3 gain over GraphSAGE (up to +0.048) is inflated; without this leak it is at most +0.022. The informative regime is the ambiguous subset (Hamburg buildings with more than one OSM match), where distance falls to 0.75 rank-AUC, a trivial attribute rule still reaches 0.94, and the learned encoders stay near chance (0.52 to 0.54). Like roof-material imputation, whose labels come from an upstream model, matching scores measure how well a model recovers generated labels, not correctness against an independent ground truth.

**Roof-material circularity.** The roof-material classifier was trained using OpenStreetMap labels, so OSM-derived features can leak information about that target. Benchmark B therefore never uses the OSM `roof:material` attribute as an input, and the ML-versus-OSM agreement figure is not independent validation. On the released Hamburg graph only 3.5 % of labeled buildings have a matched OSM building with this tag, which limits but does not rule out leakage through other OSM features.

**Provenance-aware gains are small and come from the coverage features.** Within a single city the aware encoder improves on the agnostic baseline consistently but by at most 0.010 absolute. The agnostic baseline is already relation-typed, so that gap reflects coverage features and confidence rather than source typing, and removing the confidence weights changes every in-distribution task by at most 0.001. Under leave-one-city-out height transfer the aware encoder gains 0.033 R² on average, which the component ablation attributes to the coverage features; confidence weighting is null on average and in four of five cities, and a graph-free probe is best in three of five cities. Provenance-aware representation learning is posed as an open problem, not solved.

**Transductive shallow baselines were excluded** from the full-scale comparison because they cannot embed unseen entities, which the cross-city protocol requires.

## Engineering limitations

**Restoring the large graphs needs real hardware.** Tokyo's store is 99 GiB and wants a generous Neo4j page cache. Hamburg, the only city with all four provenance layers, is the right place to start; Helsinki is the quickest restore. Sizing guidance is in [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md).

**Neo4j version coupling.** The dumps are written by Neo4j 2025.10.1 and load only into that version or newer. Spatial questions additionally require the Neo4j Spatial plugin; without it the R-tree procedures are unavailable and the spatial category cannot be evaluated.

**Some spatial gold queries are expensive on the largest graphs.** Even correctly written R-tree queries can take tens of seconds over Tokyo's 2 M buildings, and a query shape that issues one spatial procedure call per row does not scale at all. Timeouts observed in the baselines on New York and Tokyo are a property of that scale, not of the question, and are reported as `errored` rather than hidden.
