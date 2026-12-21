# Benchmark A: natural-language to Cypher

**1,394 questions, 84 schema-grounded templates, nine categories, five cities, three languages, over graphs where facts differ in source, confidence, and coverage.**

Given a natural-language question and the graph schema, a model must either produce an executable Cypher query whose result matches the gold answer, or explicitly declare the question infeasible. The second option is not a formality: 153 of the questions have no valid answer, each paired with a guard query that proves on that city's graph that the information is absent.

Five of the nine categories are the contribution, because no existing text-to-query benchmark can express them on a single-source schema:

| Category | What a model has to get right | Templates | Instances |
| --- | --- | --: | --: |
| `spatial` | window, proximity, nearest neighbor, geometric multi-hop, 3D structure, density, over R-tree indexed geometry in a metric CRS | 12 | 462 |
| `cross_source` | compare authoritative against crowd-sourced values in both directions, and report what the crowd layer knows where the authoritative source is silent | 13 | 237 |
| `provenance` | constrain by source or by match confidence, including traps ("using only authoritative data ...") where reading the crowd-sourced value gives a plausible but wrong answer | 12 | 162 |
| `coverage` | recognize that an aggregate over a partially covered attribute is meaningful only relative to the covered subset | 6 | 24 |
| `infeasible` | decline instead of fabricating a query | 8 | 153 |
| `aggregate`, `filter_topk`, `multihop`, `lod3` | conventional grounding, retrieval, ranking, traversal, plus reconstructed-facade structure | 33 | 356 |

Two devices multiply what those categories measure. **Feasibility is a property of the data**, so the same template is coverage-aware on Hamburg and infeasible elsewhere, with the question text unchanged. And **ten templates are additionally posed in German and Japanese** (95 instances), including three Tokyo templates whose gold queries filter on Japanese property keys.

Full generated inventory, per template: [template_inventory.md](template_inventory.md) and [template_inventory.csv](template_inventory.csv).

**Where the specification lives.** The authoritative specification of the suite is executable, not prose: [harness/templates.py](harness/templates.py) holds all 84 template definitions with their natural-language phrasings, gold queries (except for the 25 held-out templates), slot providers, and the per-template requirement gate; [harness/verify_questions.py](harness/verify_questions.py) implements the gates; [harness/split_dataset.py](harness/split_dataset.py) implements the split policy; and [eval_kit/harness/evaluate_model.py](eval_kit/harness/evaluate_model.py) implements the scoring rules described below (harness 1.0.1; the July scorer in [harness/evaluate_model.py](harness/evaluate_model.py) is kept to re-score the July baselines). The generated [template_inventory.md](template_inventory.md) is the readable index over all of it. Reading those four files tells you exactly what the benchmark is, with no risk of a prose document drifting from the shipped data.

---

## Files

```text
benchmark_a/
├── questions/
│   ├── dev.jsonl                 1,024 development questions, WITH gold Cypher and gold answers
│   ├── test.jsonl                  370 held-out questions, text only (gold withheld; see the exposure note below)
│   ├── freeform.jsonl               91 free-form questions, text only (gold held out; eval_kit/docs/FREEFORM.md)
│   ├── per_city/<city>_{dev,test}.jsonl   the same, split by city
│   └── split_assignment.json     which template went to which split, and why
├── template_inventory.{md,csv}   generated; every template with its category, split, cities, gold state
├── harness/                      generator, verifier, splitter, July evaluator and scorer, review sampler
├── PROTOCOL.md                   evaluation protocol of harness 1.0.1 (the paper's runs)
├── eval_kit/                     harness 1.0.1: settings, scripts, scorer, report, free-form split
├── verification/                 per-city G1-G4 reports for the released suite
├── baselines/v1.0.1/             reference results of the paper's ten models
├── baselines/                    superseded July runs: results, reports, raw outputs, exact prompts
└── human_review/                 the stratified >=20 % review sample
```

**The primary key of a question is the pair `(dataset, qid)`, not `qid` alone.** A cross-city template instantiates once per city under the same `qid`, so joining results by `qid` across cities will collide. Within one city, `qid` is unique.

### Question record

| Field | Meaning |
| --- | --- |
| `qid` | question id, unique within a city; encodes the template and the phrasing (and the slot value where a template samples several) |
| `template_id` | the template it came from; **the split unit** |
| `category`, `tier`, `difficulty` | category as above; tier 2 marks the Hamburg-only deep-fusion categories; authored difficulty 1 to 5 |
| `feasible` | `false` for the infeasible category, where the expected behavior is a refusal |
| `lang` | `en`, `de`, or `ja` |
| `question` | the natural-language question given to the model |
| `gold_cypher` | the gold query (development split only) |
| `gold_answer`, `gold_answer_sha1` | the canonicalized materialized answer and its hash (development split only) |
| `guard` | for infeasible questions, the query that proves absence (development split only) |
| `slots` | the slot values read from the graph at generation time |
| `dataset` | which city graph this instance belongs to |
| `allow_empty` | whether an empty result is a legitimate gold answer |
| `verified` | passed gates G1 to G4 against the released graph |
| `ranked`, `writer`, `source` | free-form records only: row order is part of the answer; the writer's anonymous id; `freeform` |

Difficulty distribution over the 1,394 instances: 47 at level 1, 272 at 2, 714 at 3, 247 at 4, 114 at 5. Per-city: Hamburg 346, Helsinki 319, Tokyo 291, Zurich 259, New York 179.

---

## Evaluating a model

Restore the city graph first ([../docs/GETTING_STARTED.md](../docs/GETTING_STARTED.md)); scoring executes the model's query against the live graph.

For numbers comparable to the paper, use the evaluation kit in [eval_kit/](eval_kit/) under the protocol in [PROTOCOL.md](PROTOCOL.md): harness 1.0.1, prompt v1.0.1, one stateless call per question, a 60 s query timeout, and Neo4j read-only during scoring. The kit verifies the restored graphs, replays every gold answer, generates the answers, scores them, and writes the result tables.

The July scorer in `harness/` (harness 1.0.0) still runs one model on one question file:

```bash
python harness/evaluate_model.py \
  --in questions/per_city/hamburg_dev.jsonl \
  --backend ollama --model qwen2.5-coder:7b \
  --out /tmp/results_hamburg_mymodel.jsonl

python harness/summarize_results.py --results-dir /tmp --glob 'results_*.jsonl'
```

Backends: `ollama`, `anthropic`, or any label together with `--pregenerated <qid-to-output JSON>` for a model you ran elsewhere. Its prompt (v1.0.0) teaches a radius rule that returns almost no rows on the metric `features` layer, its query timeout is 20 s, and it compares ranked answers with the stored, order-insensitive gold; harness 1.0.1 fixes all three ([../CHANGELOG.md](../CHANGELOG.md)). Do not compare its numbers with the reference results.

**Context parity is mandatory and enforced.** Every backend receives byte-identical, schema-only text per city, from [../schema/](../schema/). No database access, no tool use, no retrieval, no example gold queries. If you give a model more than that, say so, and do not compare the number against the shipped baselines.

### Scoring

**Feasible questions** are scored by execution accuracy: the result set must match the gold answer after canonicalization. Canonicalization is order-insensitive over rows (except for ranked templates, below), **column-name insensitive** (a model calling its count `building_count` where gold calls it `n` is not wrong), and rounds floats. Return exactly the requested columns: scoring compares full value tuples per row, so an extra column, even a correct one, changes the row signature and fails. Ranked templates (top-k, k-nearest, weakest matches, roof complexity) are compared as sequences, in the row order the gold query returns on the live graph (harness 1.0.1); add a deterministic `ORDER BY ..., id ASC` tie-break to any ranked answer.

Every feasible question falls into exactly one of four outcomes, which sum to 100 %:

| Outcome | Meaning |
| --- | --- |
| **EX** | executed and result-correct |
| **executed-but-wrong** | valid Cypher, wrong result: a semantic failure |
| **errored** | the query did not execute (syntax, type, or timeout) |
| **over-refusal** | wrongly declined a feasible question |

This decomposition is the point. Aggregate accuracy hides the difference between a model that cannot emit valid Cypher and one that emits valid Cypher meaning the wrong thing, and the reference models fail in both ways: most misses of the commercial models are queries that execute but return a wrong answer, while open-weight models lose up to 30 % of the test questions to execution errors.

**Infeasible questions** are correct only if the model explicitly refuses. A query that executes and happens to return zero is a miss: the benchmark tests whether the model notices that the referent does not exist, not whether it accidentally computes zero. Reported as infeasibility precision, recall, and F1, with over-refusals as the false positives. A model that never refuses has recall 0 and undefined precision and F1, which is a sharper statement than a low score.

### The held-out test split

`test.jsonl` ships questions only. Gold queries, guards, and materialized answers for its 25 templates are withheld, and the released `harness/templates.py` has those 25 gold and guard literals replaced by a placeholder while everything else in the module is intact, so the development split regenerates end to end.

**Exposure.** The test gold of suite 1.0 has been public since 27 July 2026: it was removed from the current files on 5 October 2026 but remains in the git history. The next suite version replaces the test split and keeps its gold private.

To get a test-split score, send us your `results_*.jsonl` (the harness output, containing `qid`, `dataset`, and the generated Cypher per question) by email to <son.nguyen@hcu-hamburg.de> or as a pull request adding it under `baselines/community/`, and we will score it against the private gold and publish the numbers alongside a description of your setup, under the [reporting rules](../README.md#reporting-results). Report the development split as your primary number if you would rather not wait: it is 1,024 questions over 59 templates and is not a small evaluation.

Splitting by template rather than by instance means the test set contains **unseen query patterns**, not unseen paraphrases of seen ones. That is deliberate: the test split measures generalization to query patterns a model has not seen in the development split.

---

## Reference results

Ten models, five open-weight and five commercial, one stateless call per question with schema-only context (harness 1.0.1). Full tables: [baselines/v1.0.1/](baselines/v1.0.1/).

| Model | Weights | Test EX (95 % CI) | Dev EX |
| --- | --- | --- | --: |
| Qwen2.5-Coder 14B | open | 38.8 (18.2 to 60.5) | 41.1 |
| Qwen2.5-Coder 32B | open | 32.3 (14.4 to 51.8) | 33.8 |
| gpt-oss 20B | open | 39.1 (18.2 to 61.4) | 44.6 |
| gpt-oss 120B | open | 49.1 (25.6 to 72.2) | 50.1 |
| Qwen3.8 27B \* | open | 50.6 (29.4 to 71.8) | 47.8 |
| Claude Sonnet 5 | commercial | 55.6 (33.6 to 76.0) | 63.4 |
| Claude Fable 5.1 \* | commercial | 55.0 (31.9 to 75.8) | 62.0 |
| Claude Opus 5.5 \* | commercial | 52.2 (28.2 to 76.0) | 63.9 |
| GPT-6.1 Sol \* | commercial | 48.4 (26.2 to 70.8) | 60.5 |
| GPT-6 Astra \* | commercial | 49.4 (26.0 to 72.2) | 60.3 |

Execution accuracy in percent on the 322 answerable test questions (23 templates, so the intervals are wide and do not rank the strongest models) and on the development questions. \* Released after 27 July 2026, when the test gold became public (see the exposure note above).

- **Semantics, not syntax, for the strongest models.** Commercial models rarely produce a query that fails to execute (Err 0.0 to 5.6 %), so most of their failures execute but return a wrong answer. Open-weight models lose 3.7 to 30.1 % of the test questions to execution errors, mostly Cypher syntax errors.
- **Failures concentrate in the benchmark-specific categories.** Every model scores 15 to 24 points lower on spatial, cross-source, provenance, coverage-aware, and LoD3 questions than on aggregation, filtering, and multi-hop questions, and no model solves more than a quarter of the coverage-aware questions.
- **Execution feedback fixes validity, not reasoning.** With up to three retries that see only the database error message, 402 answers are fixed and none broken, and the gap between the two groups stays at 15 to 23 points.
- **Free-form questions are harder still.** On 91 questions written in their own words by six people not involved in template design, execution accuracy falls to 7.5 to 20.0 % ([baselines/v1.0.1/freeform.md](baselines/v1.0.1/freeform.md)).

The July 2026 runs of Claude Sonnet 5 and qwen2.5-coder:7b on 523 questions, with their per-question diagnosis, exact prompts, and raw responses, are kept in [baselines/](baselines/) for the record. They predate the spatial gold correction and harness 1.0.1; read [baselines/README.md](baselines/README.md) before using them, and do not mix their numbers with the ones above.

---

## Construction and verification

The suite is generated, not authored by hand, and every question is verified against the released graph.

**Grounded slots.** Every slot value (district ids, function names, materials, height thresholds from the city's own percentiles, buildings that actually host a POI, bounding-box windows drawn from the building-coordinate percentile box) is read from the live graph, so no question can reference data that does not exist. A provider that returns nothing disables its template with a warning rather than emitting a broken question.

**Declarative requirement gate.** Each feasible template declares the graph tokens its gold query reads (a property, a `CamelCase` label, or an `UPPER_SNAKE` edge type). The generator probes the live graph and instantiates the template only where those tokens exist. This is data-driven on measured presence, not a hardcoded per-city allowlist, so instantiation is deterministic on every rerun. It is also what makes the feasibility flip principled: the mirror-image infeasible templates check citywide *absence*, so refusal is tested exactly where a layer is missing.

**Five gates.** G1 the gold executes; G2 its canonicalized answer hash is identical across three runs; G3 the result is non-empty unless the template permits emptiness; G4 an infeasible question's guard proves absence (count zero) on that city; G5 every rebuild re-materializes all gold answers and any change bumps the suite version with a changelog entry. Result: **1,394 of 1,406 instantiated questions verified (99.1 %)**, each of the twelve non-verified being a deliberate feasibility flip. Per-city reports: [verification/](verification/).

**Human review.** 282 questions (20.2 %), stratified by category, difficulty, city, and language, reviewed by the authors. It found a defect the machine gates had passed, in the proximity and window gold of six spatial templates, and that defect was fixed before release. Details and the sample: [human_review/](human_review/) and [../docs/QUALITY_GATES.md](../docs/QUALITY_GATES.md).

Reproduce any of this: [../docs/REPRODUCE.md](../docs/REPRODUCE.md).

---

## Design choices worth knowing before you interpret a score

**Inlined literals.** Gold queries inline every value rather than using query parameters, so any query in this repository is copy-pasteable into the Neo4j Browser.

**Metric CRS and R-tree semantics.** All five graphs are in a projected metric CRS. The R-tree layers store Cartesian metres, while `spatial.withinDistance` interprets its radius in kilometres against a geographic layer. Proximity gold therefore uses an R-tree window in metres plus an exact `point.distance` recheck, or a plain top-k over `point.distance`. A model that reaches for `withinDistance` with a metre radius will silently get almost nothing, which is a fair test: the schema text states the procedures available, and the correct idiom follows from the CRS.

**No precomputed proximity edges.** Deliberately. The suite tests live spatial procedures rather than a materialized shortcut, uniformly across city sizes.

**Height sentinels.** Gold queries that aggregate height guard with `> -999`, because Tokyo stores `-9999` for missing heights. Storey templates deliberately do not filter the `9999` storey sentinel: the gold is correct with respect to the stored graph, and the sentinel is documented as a data property rather than repaired.

**One defensible answer shape per question.** Some questions admit more than one reasonable shape (a bare fraction against a count-plus-coverage triple). Gold fixes one. Where that cost a baseline a point it is stated per question in the baseline reports rather than quietly absorbed.

---

## License and citation

Questions, gold queries, gold answers, and reports are CC BY 4.0; the harness is MIT; question content quotes values from the released graphs, which are CC BY 4.0 with their OpenStreetMap-derived content under ODbL 1.0. See [../DATA_LICENSES.md](../DATA_LICENSES.md). Cite as in [../CITATION.cff](../CITATION.cff).
