# AuthentiCity

**A multi-source, provenance-aware 3D city knowledge graph spanning five cities across three continents, with two benchmark families built on it.**

[![Data DOI](https://img.shields.io/badge/data-10.5281%2Fzenodo.21547210-blue)](https://doi.org/10.5281/zenodo.21547210)
[![Code DOI](https://img.shields.io/badge/code%20%26%20benchmarks-10.5281%2Fzenodo.25390297-blue)](https://doi.org/10.5281/zenodo.25390297)
[![Docs license: CC BY 4.0](https://img.shields.io/badge/docs%20%26%20benchmark-CC%20BY%204.0-lightgrey)](LICENSE)
[![Code license: MIT](https://img.shields.io/badge/code-MIT-lightgrey)](LICENSE-CODE)
[![Graphs: CC BY 4.0, OSM content ODbL 1.0](https://img.shields.io/badge/graph%20dumps-CC%20BY%204.0%2C%20OSM%20content%20ODbL%201.0-lightgrey)](DATA_LICENSES.md)

This repository is the code-and-benchmark half of the AuthentiCity artifact. The five city graphs themselves are large binary databases and live in the Zenodo archive; everything needed to load them, verify them, query them, and reproduce both benchmarks is here.

AuthentiCity is **primarily a data contribution**: a unified representation of heterogeneous urban data whose facts differ in reliability, coverage, and semantics. It fuses **authoritative** 3D city models (CityGML, cadastral), **crowd-sourced** data (OpenStreetMap), **ML-predicted** attributes (roof materials), and **reconstructed** geometry (LoD3) into labeled property graphs in which every fact stays traceable to its origin and derived information never replaces authoritative values. Confidence-weighted edges retain many-to-many cross-source correspondences instead of collapsing them, so canonical urban entities can be constructed without discarding the contributing evidence.

Two benchmark families demonstrate what the representation enables: **natural-language-to-Cypher translation** and **graph representation learning**. Both target capabilities that existing text-to-query and urban-reasoning benchmarks do not measure: provenance-aware filtering, cross-source (dis)agreement, coverage-aware aggregation, infeasible-query detection, 3D spatial reasoning, and provenance-aware embeddings.

---

## Start here

| If you want to | Read |
| --- | --- |
| Download and restore a city graph, then run your first queries | [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md) |
| Understand the graph model before writing Cypher | [docs/GRAPH_SCHEMA.md](docs/GRAPH_SCHEMA.md) |
| Understand how provenance is represented and what the trust layers mean | [docs/PROVENANCE.md](docs/PROVENANCE.md) |
| Know exactly where every city's data came from and under which license | [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md), [DATA_LICENSES.md](DATA_LICENSES.md) |
| Evaluate a model on the NL-to-Cypher benchmark | [benchmark_a/README.md](benchmark_a/README.md) |
| Work on the representation-learning benchmark | [benchmark_b/README.md](benchmark_b/README.md) |
| Check how the released graphs were validated | [docs/QUALITY_GATES.md](docs/QUALITY_GATES.md), [quality/](quality/) |
| Reproduce a number from the paper | [docs/REPRODUCE.md](docs/REPRODUCE.md) |
| Report a result on either benchmark | [Reporting results](#reporting-results) |
| Read the dataset documentation in full (composition, collection, uses, distribution, maintenance) | [datasheet.md](datasheet.md) |
| Know what the dataset cannot do | [LIMITATIONS.md](LIMITATIONS.md), [ETHICS.md](ETHICS.md) |

---

## The five city graphs

| City | Buildings | Nodes | Edges | Store (GiB) | Dump (GiB) | Derived layers beyond CityGML + OSM |
| --- | --: | --: | --: | --: | --: | --- |
| Hamburg, DE (flagship) | 388,267 | 17.44 M | 26.30 M | 14.77 | 3.07 | ML roof materials, reconstructed LoD3 facades |
| Helsinki, FI | 2,980 | 0.41 M | 0.62 M | 0.28 | 0.15 | none |
| Zurich, CH | 102,668 | 41.51 M | 45.55 M | 30.21 | 5.57 | none |
| New York, US | 1,083,437 | 45.80 M | 54.21 M | 31.90 | 6.81 | none (97.5 % of buildings have an OSM height; **no authoritative height at all**) |
| Tokyo, JP | 2,005,762 | 74.41 M | 91.95 M | 99.18 | 11.32 | none (Japanese-keyed PLATEAU schema, predominantly LoD1) |
| **Total** | **3,583,114** | **179.57 M** | **218.62 M** | **176.3** | **26.9** | |

Store sizes are the Neo4j data store with write-ahead logs excluded, as measured additively after each ingestion stage ([quality/disk_footprint.md](quality/disk_footprint.md)); dumps are the compressed archives actually released.

Every city carries the authoritative CityGML layer plus whole-city OpenStreetMap fusion (9,490,346 OSM features in total, 2.95 M confidence-weighted `ENRICHED_BY` correspondence edges, 181,539 `HAS_POI` attachments). Node and relationship property records total 1.18 B. Exact per-city counts, as written at dump time, are in [dumps/counts/](dumps/counts/); they are also what [tools/verify_restore.py](tools/verify_restore.py) checks a restore against.

The graphs are released as offline **Neo4j 2025.10.1** database dumps, one per city, on Zenodo: **[10.5281/zenodo.21547210](https://doi.org/10.5281/zenodo.21547210)** (all versions; the DOI resolves to the latest). A dump loads only into the same or a newer Neo4j version.

---

## Provenance model

One binding principle: **every fact stays traceable to its source, and derived information never replaces authoritative data.** Four layers span the spectrum from surveyed to predicted.

| Layer | Source | Trust | Attached as |
| --- | --- | --- | --- |
| Authoritative | CityGML / cadastral city models | highest | native node properties |
| Crowd-sourced | OpenStreetMap | medium | `OsmFeature` nodes, `ENRICHED_BY` / `HAS_POI` edges, `osm_*` scalars |
| ML-predicted | roof-material classifier over aerial imagery | confidence-carrying | `predicted_roof_material_*` scalars (Hamburg) |
| Reconstructed | LoD3 facade reconstruction | derived | LoD3 geometry nodes behind `HAS_LOD3_FACADE` (Hamburg) |

Cross-source correspondences are **not collapsed into hard matches**. OSM and CityGML footprints are matched across the 1:1, 1:n, n:1, and n:m cases and retained as confidence-weighted `ENRICHED_BY` edges, each carrying its overlap ratio, Jaccard index, intersection area, correspondence case, and a primary-match flag, so a consumer can rethreshold or reweight matches without redoing the alignment. Authoritative and derived values (for example `measured_height` against `osm_height`) sit side by side under distinct namespaces and can be compared directly. Full rules: [docs/PROVENANCE.md](docs/PROVENANCE.md).

---

## Graph schema in one paragraph

A labeled property graph in Neo4j. Core node labels: `Dataset`, `City`, `District`, `Building`, `BuildingPart`, `BoundarySurface`, the `Geometry*` family (polygon, ring, solid, multi-surface, composite surface, line string), `BuildingFunction`, `RoofType`, and the shared `CityObject` label for non-building modules (bridge, tunnel, road, water body, vegetation, city furniture, land use). OSM adds `OsmFeature` with a dynamic `Osm*` sub-label and a canonical `osm_kind`. Geometry coordinates are stored **verbatim**, never rounded, which is what makes the authoritative layer round-trip CityGML 2.0 losslessly across all LoD 0 to 4 and all thematic modules. Spatial queries use per-layer Neo4j Spatial R-tree indexes (`features` for CityGML, `osm_features` for OSM, `lod3_features` for the Hamburg LoD3 layer), which are contained in the dumps and need no rebuild after a restore. The exact schema text that models were given, per city, is in [schema/](schema/); the annotated reference is [docs/GRAPH_SCHEMA.md](docs/GRAPH_SCHEMA.md).

---

## Benchmarks

### Task Family A: natural-language to Cypher

**1,394 questions, 84 schema-grounded templates, nine categories, five cities, three languages.** Split by template into a public **development set** (1,024 questions, gold Cypher and materialized gold answers included) and a **held-out test set** (370 questions, 25 unseen templates, gold not in the release files). The test gold of suite 1.0 has been public since 27 July 2026: it was removed from the current files on 5 October 2026 but remains in the git history. The next suite version replaces the test split and keeps its gold private. A third, **free-form split** (91 questions written in their own words by six people not involved in template design, with anonymous writer ids) ships as questions only; its gold is held out. Five categories are distinctive contributions: **spatial** (window, proximity, nearest neighbor, 3D structure, density), **cross-source** (authoritative against crowd-sourced agreement, and what the crowd layer reports where the authoritative source is silent), **provenance-filtered** (source and confidence constraints, including traps), **coverage-aware** (aggregates meaningful only over the covered subset), and **infeasible** (guard-verified questions with no valid answer). Feasibility is a property of the data, so the same template can flip category across cities.

Every question passed a five-stage machine gate (executes, deterministic across three runs, non-empty unless permitted, guard-verified for infeasible, re-materialized on every rebuild), and 282 questions (20.2 %) were additionally reviewed by the authors. Reference results cover ten models under one single-call protocol ([benchmark_a/PROTOCOL.md](benchmark_a/PROTOCOL.md)): five open-weight models (Qwen2.5-Coder 14B and 32B, gpt-oss 20B and 120B, Qwen3.8 27B) and five commercial ones (Claude Sonnet 5, Fable 5.1 and Opus 5.5, GPT-6.1 Sol, GPT-6 Astra). Each model answers all 1,394 questions, one stateless call per question, with the same prompt, city schema and question.

- **No model exceeds 55.6 % execution accuracy on the held-out test questions**; the best open-weight model reaches 50.6 %.
- Commercial models rarely produce a query that fails to execute (0.0 to 5.6 % of the test questions), so nearly all of their errors are *executed-but-wrong*, that is semantic rather than syntax failure. Open-weight models still lose 3.7 to 30.1 % to execution errors.
- Every model scores 15 to 24 points lower on the benchmark-specific categories (spatial, cross-source, provenance, coverage-aware, LoD3) than on common Cypher skills (aggregation, filtering, multi-hop).
- A separate execution-feedback track, with up to three retries given only the database error message, fixes 402 answers and breaks none, yet leaves that gap at 15 to 23 points: feedback repairs the Cypher interface, not the reasoning the benchmark targets.

Full tables: [benchmark_a/baselines/v1.0.1/](benchmark_a/baselines/v1.0.1/). The July reference runs (two models, earlier protocol) remain in [benchmark_a/baselines/](benchmark_a/baselines/) and are superseded. Details, file layout, scoring rules, and how to submit a run: [benchmark_a/README.md](benchmark_a/README.md).

### Task Family B: graph representation learning

Three tasks under fixed spatial-block (5-fold) and cross-city (leave-one-city-out) splits, each run in a **provenance-agnostic** protocol (the same source-typed graph with unit edge weights and no coverage features, i.e. relation-typed GraphSAGE) and a **provenance-aware** protocol (adds fusion-edge confidences as message-passing weights and coverage features):

- **Attribute imputation**: building height, and the ML roof-material class, trained and scored on the roughly 50 % of Hamburg buildings the external model labelled.
- **Node classification**: cadastral building-function and roof-type classes.
- **Link prediction**: held-out `ENRICHED_BY` correspondence edges, which casts OSM-to-CityGML footprint matching as a learning task.

The headline measurement is the difference between the two protocols. In distribution the aware encoder's advantage is statistically consistent but negligible (at most 0.010 absolute). Under leave-one-city-out height transfer it gains 0.033 R² on average over the agnostic encoder, which a component ablation attributes to the coverage features rather than to confidence weighting, and transfer stays hard for every model: the pooled no-graph probe is best on three of five cities. On matching, a footprint-distance rule remains strongest (ROC-AUC 0.95 to 0.996); learned encoders reach 0.79 to 0.87, mostly because the hold-out leaves test partners unlinked (a rule that only checks this reaches 0.72 to 0.84), and stay near chance (0.52 to 0.54) on the ambiguous subset (Hamburg buildings with more than one OSM match), where a height-versus-OSM-levels rule reaches 0.94. See [benchmark_b/README.md](benchmark_b/README.md) for the task definitions, protocols, reported numbers, and the code status.

**What each encoder component contributes** (T1 height, leave-one-city-out, mean over five held-out cities, 10 paired seeds):

| Component | Δ R² [95 % CI] | Verdict |
| --- | --- | --- |
| Full aware vs. agnostic | +0.033 [+0.018, +0.048] | gain |
| Coverage features | +0.026 [+0.009, +0.043] | gain in three cities, loss in New York |
| Confidence weights (source-typed) | +0.002 [−0.005, +0.008] | null |
| Confidence weights (shared matrix) | +0.033 [+0.024, +0.042] | gain in Zurich and Hamburg only |
| Source typing | +0.023 [+0.008, +0.038] | gain in Zurich only |

---

## Reporting results

These rules apply to every result reported on either benchmark family, whether in a paper or sent to us for test-split scoring ([benchmark_a/README.md](benchmark_a/README.md#the-held-out-test-split)). We list submitted results only when they follow them.

1. **Per task and per city.** Report every score per task and per city, with the number of questions or labelled buildings behind it: for Benchmark A per split and category, for Benchmark B per task, protocol, and split. Coverage differs between cities by construction (Benchmark A: the per-city question files in [benchmark_a/questions/per_city/](benchmark_a/questions/per_city/); Benchmark B: the label table in [benchmark_b/README.md](benchmark_b/README.md#tasks)), so a score without its cities cannot be interpreted.
2. **Cross-city summaries only over tasks present in all five cities.** A number that summarizes several cities is the unweighted mean of the per-city scores, computed only over tasks that exist in every city:
   - Benchmark A: execution accuracy on the answerable questions of the aggregation, multi-hop, spatial, cross-source, and provenance categories, and refusal recall on the infeasible questions, each computed per city first.
   - Benchmark B: T1 height (R², within-city and leave-one-city-out) and T3 correspondence prediction (ROC-AUC, Hits@1).

   Tasks missing in at least one city are reported on their own and never enter a cross-city mean: in Benchmark A the filter/top-k (no New York questions), coverage-aware (Hamburg only), and LoD3 (Hamburg and Tokyo) categories; in Benchmark B roof-material imputation (T1b) and building function (T2), both Hamburg only, and roof type (T2b, Hamburg and Helsinki). Execution accuracy pooled over all questions of a split is a suite-level number, not a cross-city summary; label it as such.
3. **Single-call and assisted runs are separate tracks.** In Benchmark A, results from one stateless call per question with the schema text only (see [Evaluating a model](benchmark_a/README.md#evaluating-a-model)) are reported apart from results with tools, database access, retrieval, execution feedback, or several turns. Numbers from different tracks are not compared or ranked together.
4. **Disclose the setup.** Name the model and its exact version (for open weights: checkpoint or tag and quantization), the context window, the decoding settings (temperature, answer-token limit, reasoning or thinking mode), whether several questions shared one call, any tools or feedback, and any fine-tuning, few-shot examples, or prompt tuning. Fine-tuning and examples may draw on development questions only; a result that used test questions in any form is not listed. For Benchmark B, also name the protocol (provenance-agnostic or provenance-aware), the split, the number of seeds, and the inputs removed against target leakage.
5. **Name the versions.** State the question-suite version, the harness version, and the graph version (Zenodo version DOI) that a result was produced against. Any change to a gold answer creates a new suite version with an entry in [CHANGELOG.md](CHANGELOG.md) (verification gate G5), and results on different suite versions are not compared.

---

## Repository layout

```text
authenticity/
├── README.md                  this file
├── datasheet.md               dataset documentation (Gebru et al. framework)
├── LIMITATIONS.md             what the dataset does not support
├── ETHICS.md                  privacy, bias, misuse, licensing ethics
├── DATA_LICENSES.md           per-source terms, attribution, redistribution
├── LICENSE / LICENSE-CODE     CC BY 4.0 (docs, annotations, benchmark) / MIT (code)
├── CITATION.cff               how to cite the dataset and the paper
├── CHANGELOG.md               dataset and question-suite versioning (gate G5)
├── croissant.json             machine-readable dataset metadata
├── requirements.txt           Python dependencies for the tools and harness
├── docs/                      getting started, schema, provenance, sources,
│                              quality gates, reproduction, environment
├── docker/                    Neo4j 2025.10.1 service matching the dumps
├── dumps/                     how to fetch the graphs + per-city count manifests
├── schema/                    per-city schema text given to the models
├── benchmark_a/               NL-to-Cypher: questions, splits, harness, protocol,
│                              evaluation kit, verification reports, baselines
├── benchmark_b/               representation learning: tasks, protocols, splits
├── quality/                   per-city verification and anomaly reports
├── stats/                     per-city content metrics (machine-readable)
└── tools/                     restore verification, backend-neutral export,
                               cross-source conflict analysis
```

Files under `benchmark_a/`, `quality/`, `stats/`, `schema/`, and `dumps/counts/` are staged from the construction repository by a script, so the release can be rebuilt after any pipeline re-run rather than hand-curated. That script also enforces the two release invariants: no held-out gold and no credentials or local paths leave the source repo. The first has held since 5 October 2026; the July pre-release still contained the suite-1.0 test gold, which therefore remains in the git history (see [CHANGELOG.md](CHANGELOG.md)).

---

## Construction pipeline

The graphs are built by **pykci**, an open standalone Python pipeline (CityGML to Neo4j ingest, OSM fusion, ML and LoD3 enrichment, CityGML and 3D Tiles export, per-city statistical gates, lossless round-trip census): <https://github.com/hcu-cml/pykci>, MIT licensed. This repository does not duplicate it; [docs/REPRODUCE.md](docs/REPRODUCE.md) gives the exact commands, in order, that produced each released graph.

The question suite is machine-generated from schema-grounded templates whose slot values are read from the released graph and whose gold answers are re-materialized against it, so it cannot drift from the data. The generator, verifier, splitter, and evaluation harness all ship here.

---

## Licenses in short

- **Graph dumps (the data):** CC BY 4.0, the license of the Zenodo record. The OpenStreetMap-derived content in them (the OSM feature nodes, the `osm_*` properties, and the correspondence edges) is not relicensed and remains under ODbL 1.0. Attribution to OpenStreetMap **and** to the respective authoritative provider is required for any use or redistribution.
- **Source layers:** each retains its own license: Hamburg dl-de/by-2-0, Helsinki CC BY 4.0, Zurich swisstopo open government data terms, New York NYC Open Data Terms of Use, Tokyo Public Data License (PDL) 1.0.
- **Our annotations, question suite, and documentation:** CC BY 4.0 ([LICENSE](LICENSE)).
- **Code in this repository:** MIT ([LICENSE-CODE](LICENSE-CODE)).

Full text, attribution strings, and per-source redistribution notes: [DATA_LICENSES.md](DATA_LICENSES.md).

---

## Citation

Please cite the paper, together with the archive you use: the graph dumps (10.5281/zenodo.21547210) or the benchmarks and code (10.5281/zenodo.25390297).

```bibtex
@dataset{nguyen_authenticity_data_2026,
  author    = {Nguyen, Huynh Duc An Son and Arzoumanidis, Lukas and Dehbi, Youness},
  title     = {{AuthentiCity}: Five Multi-Source, Provenance-Aware 3D City
               Knowledge Graphs (Neo4j Database Dumps)},
  year      = {2026},
  publisher = {Zenodo},
  version   = {1.0.0},
  doi       = {10.5281/zenodo.21547210},
  url       = {https://doi.org/10.5281/zenodo.21547210}
}
```

```bibtex
@software{nguyen_authenticity_code_2026,
  author    = {Nguyen, Huynh Duc An Son and Arzoumanidis, Lukas and Dehbi, Youness},
  title     = {{AuthentiCity}: Benchmarks, Code, and Documentation},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.25390297},
  url       = {https://doi.org/10.5281/zenodo.25390297}
}
```

```bibtex
@inproceedings{nguyen_authenticity_2027,
  title     = {{AuthentiCity}: A Multi-Source Provenance-Aware Knowledge Graph
               and Benchmark for 3D City Models},
  author    = {Nguyen, Huynh Duc An Son and Arzoumanidis, Lukas and Dehbi, Youness},
  booktitle = {Proceedings of the 33rd ACM SIGKDD Conference on Knowledge
               Discovery and Data Mining V.1},
  series    = {KDD '27},
  year      = {2027},
  location  = {San Jose, CA, USA},
  publisher = {Association for Computing Machinery},
  address   = {New York, NY, USA},
  isbn      = {979-8-4007-3134-1},
  doi       = {10.1145/3862868.3871564},
  url       = {https://doi.org/10.1145/3862868.3871564}
}
```

A preprint of the paper is on arXiv: [2607.25243](https://arxiv.org/abs/2607.25243).

The mapping pipeline is described in a companion system paper:

```bibtex
@inproceedings{nguyen_pykci_2026,
  title     = {{pykci}: A Compact Urban Knowledge Graph for Semantic and
               Spatial Queries using {LLMs}},
  author    = {Huynh Duc An Son Nguyen and Lukas Arzoumanidis and Youness Dehbi},
  booktitle = {Proceedings of the 34th ACM International Conference on Advances
               in Geographic Information Systems},
  series    = {SIGSPATIAL '26},
  year      = {2026},
  month     = {nov},
  location  = {Riverside, CA, USA},
  publisher = {Association for Computing Machinery},
  address   = {New York, NY, USA},
  isbn      = {979-8-4007-2950-8},
  doi       = {10.1145/3841645.3843314},
  url       = {https://doi.org/10.1145/3841645.3843314}
}
```

See [CITATION.cff](CITATION.cff) for the machine-readable form.

---

## Contact and maintenance

Corresponding author: Huynh Duc An Son Nguyen, <son.nguyen@hcu-hamburg.de>, HafenCity University Hamburg, Computational Methods.

Issues and questions: please open a GitHub issue on this repository. Versioning policy, planned extensions, and what a new dataset release does to the question suite are documented in [CHANGELOG.md](CHANGELOG.md) and in the maintenance section of [datasheet.md](datasheet.md).
