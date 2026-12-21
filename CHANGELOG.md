# Changelog

Two things are versioned here: the **graphs** (the Zenodo dumps) and the **question suite**. They are coupled, because gold answers are materialized against a specific graph. The coupling rule is verification gate G5: *any dataset rebuild re-materializes every gold answer, and any change to a gold answer bumps the suite version with an entry in this file.* Gold can therefore never silently drift from the released data.

Versioning is `MAJOR.MINOR.PATCH`:

- **MAJOR**: a category, task, or protocol changes; results across versions are not comparable.
- **MINOR**: new templates, new cities, or new source layers; existing results remain valid for the questions that did not change.
- **PATCH**: gold answers re-materialized after a graph rebuild, or a corrected gold query; the question text and split are unchanged.

Published Zenodo versions are immutable. A correction is always a new version, never an edit of an existing archive.

**Releases of this repository** are numbered separately, because the repository (documentation, benchmark material, harness, reference results) changes more often than the dumps. Every GitHub release is archived on Zenodo as a version of the repository's own record, separate from the record of the dumps. Each release entry below names the graph, question-suite, and harness versions it ships with.

---

## Pre-release (2026-07-27)

First public state of this repository, published together with graphs 1.0.0 and question suite 1.0. It was not archived as a release.

**Graphs 1.0.0.** Five city dumps written by Neo4j 2025.10.1, 26.9 GiB total, DOI [10.5281/zenodo.21547211](https://doi.org/10.5281/zenodo.21547211).

| City | Dump | Nodes | Relationships | Buildings |
| --- | --- | --: | --: | --: |
| Hamburg | `neo4j_hamburg_lod2_roofmats_lod3_osm_20260717.dump` | 17,440,924 | 26,299,391 | 388,267 |
| Helsinki | `neo4j_helsinki_lod2_osm_20260716.dump` | 414,459 | 619,964 | 2,980 |
| Zurich | `neo4j_zurich_lod2_osm_20260716.dump` | 41,508,371 | 45,548,405 | 102,668 |
| New York | `neo4j_nyc_lod2_osm_20260716.dump` | 45,797,985 | 54,207,134 | 1,083,437 |
| Tokyo | `neo4j_tokyo_bcore_osm_20260717.dump` | 74,409,400 | 91,949,234 | 2,005,762 |

All five passed the OSM ingestion completeness census with zero missing and zero extra features, and none lost a building (distinct source ids equal graph building nodes). Layer composition per city, including which derived layers exist, is in [README.md](README.md) and [datasheet.md](datasheet.md).

**Question suite v1.0.** 84 templates, 1,394 verified question instances out of 1,406 instantiated (99.1 %; every non-verified instance is a deliberate per-city feasibility flip). Split by template: 1,024 development questions over 59 templates (gold public) and 370 held-out test questions over 25 templates (gold not in the question files; it was nevertheless public through this pre-release's test-split baseline material, see 0.9.0). 282 questions (20.2 %) additionally reviewed by the authors.

**Baseline results.** Claude Sonnet 5 (closed book, schema only) and qwen2.5-coder:7b (Ollama Q4_K_M) on all five cities, development and held-out test splits, with cached generated Cypher, per-question outcomes, exact prompts, and raw responses.

### Construction history of graphs 1.0.0

Recorded because it affects how the numbers should be read.

- **Identity resolution for non-unique source ids** (before this release). Helsinki and Zurich ship repeated `gml:id`s and Tokyo's ward packages repeat whole tiles. Earlier internal graphs collapsed such features into a single node, losing 61 buildings on Helsinki and 45 on Zurich. Ingest now distinguishes a genuine duplicate from two distinct features sharing an id by content and geometry hashes, deduplicating the former and splitting the latter onto synthesized ids with `source_gml_id` preserved. All five released graphs are built with this resolution in place.
- **Metric CRS at ingest** (before this release). New York (US survey feet) and Tokyo (geographic degrees) are reprojected once at ingest, without which every distance, area, and proximity result on those cities would be wrong.
- **Spatial gold correction** (2026-07-23, before freeze). The authors' review of the spatial category found that `spatial.withinDistance` interprets its radius as kilometres against a geographic layer, while the R-tree stores Cartesian metres, so five proximity templates returned near-empty results. The machine gates had passed them (a `count` gold always returns one row, and ranked golds carried `allow_empty`). All five were rewritten to a metre-correct form (R-tree window plus exact `point.distance` recheck, or a true top-k over `point.distance`), two degenerate window providers were replaced, and the whole suite was regenerated and re-verified live against all five city graphs. Template and instance counts are unchanged. **The cached baseline results predate this correction**; see [benchmark_a/baselines/README.md](benchmark_a/baselines/README.md) for exactly which questions are affected and what that means for the reported numbers.

---

## License statement of the dumps (November 2026)

No data changed. This repository now states the license of the dumps the way the Zenodo record does: CC BY 4.0, with the OpenStreetMap-derived content under ODbL 1.0 and each source layer under its provider's license. Before, it described the dumps as ODbL 1.0 as a whole. Full terms: [DATA_LICENSES.md](DATA_LICENSES.md).

---

## 0.9.0 (2026-12-19)

First release of this repository, and the first one archived on Zenodo. Ships with graphs 1.0.0 (unchanged), question suite 1.0 (no gold answer changed), and harness 1.0.0. Changes since the pre-release:

- **Benchmark B corrected (October 2026).** Review exposed four errors in the July code and results; the code, results, and figures under `benchmark_b/` were replaced. Every affected number is listed in [benchmark_b/README.md](benchmark_b/README.md).
- **Test-split material removed (5 October 2026).** The cached test-split material of the July baselines (evaluation subsets, model outputs, prompts, reports, and results) was removed from the current files. It remains in the git history (added on 27 July 2026), so the held-out test gold of suite 1.0 has been public since 27 July and stays retrievable. The next suite version replaces the test split and keeps its gold private.
- **Documentation (November and December 2026).** Finished README and license files (see the November entry above); a [reporting policy](README.md#reporting-results) for results on both benchmarks; [LIMITATIONS.md](LIMITATIONS.md) and the README's Benchmark B summary carry the corrected results; links and citations use the concept DOI of the dumps record, 10.5281/zenodo.21547210, which always resolves to its latest version; the Benchmark B code is now explicitly MIT-licensed (it was named in neither license file); Zenodo metadata for the repository record (`.zenodo.json`).

Release 1.0.0 will complete the repository for the paper: evaluation harness 1.0.1 with the reference results of the paper's ten models, and the remaining Benchmark B material.

---

## 1.0.0 (2026-12-21)

Completes the repository for the KDD '27 paper. Ships with graphs 1.0.0 (unchanged), question suite 1.0 (no gold answer changed), and evaluation harness 1.0.1.

### Evaluation harness 1.0.1 (frozen 2026-10-05)

Graphs and question suite are unchanged: the same five dumps and the same 1,394 questions with the same gold. What changed is how answers are generated and scored, so results under harness 1.0.1 must not be mixed with the July reference runs. The full protocol is in [benchmark_a/PROTOCOL.md](benchmark_a/PROTOCOL.md), the code in [benchmark_a/eval_kit/](benchmark_a/eval_kit/).

| Change | Why |
| --- | --- |
| Reference runs cover all 1,394 questions | The July runs used 523 instances per model, one phrasing per template per city, drawn before the spatial gold correction of 2026-07-23. |
| Prompt v1.0.1: the radius rule teaches `spatial.intersects` on a metre box plus `point.distance` on `location` | Prompt v1.0.0 taught `spatial.withinDistance` with a kilometre radius, which returns about zero rows on the metric `features` layer; this is the defect the spatial gold correction removed from the gold queries. |
| Explicit 32,768-token context for locally served models | Without it the server fell back to a 4,096-token default and silently cut the prompt, dropping the rules. The July open-weight baseline ran this way. |
| Ranked templates are compared in the gold query's own row order | The stored gold is order-insensitive, but ranked answers were compared as sequences, so correct top-k answers failed (0 of 62 ranked questions correct for both July baselines). |
| One question per call for every model | The July commercial run answered batches of about 25 questions in one context. |
| Query timeout 60 s (was 20 s) | The slowest gold query takes 22 s. |
| Neo4j read-only during scoring | Model-generated writes cannot change the graph for later models. |

**Reference results.** Ten models, five open-weight and five commercial, under the single-call protocol: [benchmark_a/baselines/v1.0.1/](benchmark_a/baselines/v1.0.1/). No model exceeds 55.6 % execution accuracy on the held-out test questions.

**Execution-feedback track** (2026-10-07). A separate track with up to three retries per question, each given only the database error message. It fixes 402 answers and breaks none; tables in the same folder.

**Free-form split** (December 2026). 91 questions written in their own words by six people not involved in template design, with gold held out, run under the same protocol. The questions ship without gold in `benchmark_a/questions/freeform.jsonl`, each with the anonymous id of its writer. The kit gains the held-out split `freeform`, `harness/report_freeform.py`, and `scripts/freeform_all.sh` ([benchmark_a/eval_kit/docs/FREEFORM.md](benchmark_a/eval_kit/docs/FREEFORM.md)); development and test scoring are unchanged. Execution accuracy falls to 7.5 to 20.0 %: [benchmark_a/baselines/v1.0.1/freeform.md](benchmark_a/baselines/v1.0.1/freeform.md).

**The paper's tables and statistics.** `harness/report_all_templates.py` writes the report with every held-out template counted, as in the paper; `harness/paired_bootstrap.py` compares every model with Claude Sonnet 5 by a paired bootstrap over templates. Machine, model versions, dates, checks, and deviations of the runs: [benchmark_a/baselines/v1.0.1/RUN_RECORD.md](benchmark_a/baselines/v1.0.1/RUN_RECORD.md).

### Known issue: T3 matching

- **Coverage-feature leak.** The aware encoder's coverage features are computed over all `ENRICHED_BY` edges, including the held-out test pairs, so its reported gain over GraphSAGE (+0.004 to +0.048) is inflated; without the leak it is at most +0.022 (paper, Section 5.3).
- **Hold-out shortcut.** The learned encoders' ROC-AUC of 0.79 to 0.87 rests mostly on held-out partners being unlinked in the message-passing graph; a rule that only checks this reaches 0.72 to 0.84.
- Details in [benchmark_b/README.md](benchmark_b/README.md#matching-t3-distance-stays-strongest-and-the-encoder-scores-rest-mostly-on-a-hold-out-shortcut). The rerun behind both numbers, with code and per-run results, is in `benchmark_b/experiments/` (`code/t3_leak_ablation.py`, `code/t3_unlinked_rule.py`, `results/t3_leak/`).

### Benchmark B: remaining result files

- The files behind the remaining Benchmark B numbers of the paper are in `benchmark_b/experiments/results/`: `results_fullscale.json` (the single-city part of the July full-scale run: Table 7, the "own" row of Table 8, and roof-material imputation), `missing_cells.json` (three Table 7 cells), and `paired_singlecity.json` and `paired_ablation_singlecity.json` (the 10-seed single-city comparison and confidence ablation of Section 5.3).
- `benchmark_b/experiments/release/seeds.json` lists the seeds of every run, and the section *Runs outside reproduce.py* of [benchmark_b/README.md](benchmark_b/README.md) gives the command for each run without a `reproduce.py` entry. Spatial folds are not shipped; `b5_package.py` regenerates them.

### Documentation made consistent with the paper

- **OSM correspondence cases.** 1:n is one OSM feature covering several buildings and n:1 one building overlapping several OSM features, as in the pykci code and the paper; the two were swapped in [docs/PROVENANCE.md](docs/PROVENANCE.md) and [docs/GRAPH_SCHEMA.md](docs/GRAPH_SCHEMA.md).
- **OSM match threshold.** The criterion is an overlap coefficient of at least τ, and τ = 0.3 is the result of the city-scale sweep over all five cities; the sweep reports are now in [quality/](quality/) (`osm_tau_sweep_*`).
- **OSM-enrichment share.** [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) gives the paper's share (buildings in a building correspondence component, Hamburg 84.9 %) next to the share with any `ENRICHED_BY` edge.
- **Source terms.** Hamburg's product is the 3D-Gebäudemodell LoD2-DE (CityGML 1.0 tiles merged into one 2.0 file), Zurich's model is LoD2, New York's terms are the NYC Open Data Terms of Use, and Tokyo's license is the Public Data License (PDL) 1.0.
- **Citation.** The KDD '27 paper is the preferred citation, pykci is cited as its SIGSPATIAL '26 paper, and this repository's archive is cited by its concept DOI, 10.5281/zenodo.25390297 (README, LICENSE, datasheet, CITATION.cff).
- **Test-split exposure.** The suite-1.0 test gold has been public since 27 July 2026 (README, datasheet, croissant.json, Benchmark A pages); the models released after that date are marked in the result tables.
- **Smaller corrections.** The Zurich duplicate-id record notes that the ingest deduplicated all five geometry-less duplicates; the stats README documents the keys the JSON files carry; the disk-footprint report lists the released dump sizes; the guard-query gate is G4; Hamburg is the only city with all four provenance layers and Helsinki the single-district Kalasatama release; the OSM matched share is per city object.
- **Benchmark A pages.** The README, LIMITATIONS.md, docs/ENVIRONMENT.md, and docs/REPRODUCE.md describe harness 1.0.1 (template counts per category, ranked-answer scoring, 60 s query timeout, the GPU used for the open-weight models) and mark the July runs as superseded.
- **Final paper (December 2026).** Affiliation "HafenCity University Hamburg, Computational Methods". The provenance-agnostic baseline is described as in Section 5.1: the same source-typed graph with unit edge weights and no coverage features. Benchmark B follows the paper's table numbering, T3 negatives, per-target confidence normalization, and ambiguous-subset protocol. Roof-material leakage, the duplicate-id counts, and the free-form screening are described as in the paper.

---

## Planned

Not commitments with dates, but the direction, so that consumers can judge stability:

- Further cities, prioritizing regions with different cadastral traditions.
- A sensed layer (street-level or LiDAR-derived) as inference data becomes available, following the same provenance contract: own node label, own R-tree layer, namespaced scalars, confidence on every derived fact.
- Additional registry and socio-economic layers, which would add real-valued targets to the representation-learning family and would flip some currently infeasible questions to feasible. Any such addition re-runs the guard queries (gate G4), because an infeasible question is only infeasible with respect to a specific graph version.
- Gold queries for a relational backend, which would let the same questions be posed over a table-based CityGML store. Out of scope in v1.0 by design: the benchmark's cross-source, provenance, and coverage categories read fusion structures that a relational CityGML schema has no column for.
