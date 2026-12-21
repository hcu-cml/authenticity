# Reference results, harness 1.0.1

Ten models under one single-call protocol ([../../PROTOCOL.md](../../PROTOCOL.md); machine, model versions, dates, and deviations in [RUN_RECORD.md](RUN_RECORD.md)): every model answers all 1,394 questions, one stateless call per question, with the same prompt, city schema and question. These are the numbers reported in the paper. The code and settings are in [../../eval_kit/](../../eval_kit/); the July runs in the parent folder are superseded.

All values are percentages.

## Main table

Test EX: execution accuracy on the 322 answerable held-out test questions, with a 95 % interval from resampling templates. Dev EX: the same on the development questions. Pooled: correct answers and correct refusals over all 1,394 questions. Err, O-ref and Inf-F1 are test values: execution-error rate, over-refusal rate on answerable questions, and F1 for detecting infeasible questions (two templates, 48 questions).

| Model | Weights | Test EX (95 % CI) | Dev EX | Pooled | Err | O-ref | Inf-F1 |
| --- | --- | --- | --: | --: | --: | --: | --: |
| Qwen2.5-Coder 14B | open | 38.8 (18.2 to 60.5) | 41.1 | 41.0 | 16.1 | 0.3 | 7.8 |
| Qwen2.5-Coder 32B | open | 32.3 (14.4 to 51.8) | 33.8 | 38.2 | 30.1 | 1.6 | 64.1 |
| gpt-oss 20B | open | 39.1 (18.2 to 61.4) | 44.6 | 45.8 | 18.6 | 1.6 | 80.9 |
| gpt-oss 120B | open | 49.1 (25.6 to 72.2) | 50.1 | 51.6 | 6.2 | 0.0 | 81.5 |
| Qwen3.8 27B \* | open | 50.6 (29.4 to 71.8) | 47.8 | 51.1 | 3.7 | 0.0 | 72.0 |
| Claude Sonnet 5 | commercial | 55.6 (33.6 to 76.0) | 63.4 | 62.8 | 0.3 | 0.0 | 66.7 |
| Claude Fable 5.1 \* | commercial | 55.0 (31.9 to 75.8) | 62.0 | 63.1 | 5.6 | 0.0 | 100.0 |
| Claude Opus 5.5 \* | commercial | 52.2 (28.2 to 76.0) | 63.9 | 64.1 | 0.0 | 0.0 | 100.0 |
| GPT-6.1 Sol \* | commercial | 48.4 (26.2 to 70.8) | 60.5 | 59.9 | 2.5 | 0.0 | 81.5 |
| GPT-6 Astra \* | commercial | 49.4 (26.0 to 72.2) | 60.3 | 60.0 | 1.6 | 0.0 | 81.5 |

\* Released after 27 July 2026.

The 322 answerable test questions come from 23 templates, so the intervals are wide and do not establish a ranking among the strongest models. All test numbers count every held-out template; `harness/report.py` shows them in its column `test EX (incl. leaked)` (the column name predates the finding that the whole test gold is public, see *Test-set exposure* below), and `harness/report_all_templates.py` writes all its tables this way ([../../eval_kit/README.md](../../eval_kit/README.md)).

**Test-set exposure.** The test gold of suite 1.0 has been public since 27 July 2026 (it remains in the git history of this repository). All models ran zero-shot. Except for Qwen3.8 27B (cutoff undisclosed), the training cutoffs of the models released after 27 July (April to June 2026) precede that date, which reduces but cannot exclude contamination. The next suite version replaces the test split and keeps its gold private.

## Paired comparison with Claude Sonnet 5

Pooled accuracy over all 1,394 questions, model minus Claude Sonnet 5 (62.8), in points. The 95 % interval and the two-sided p value come from a paired bootstrap that resamples the 84 templates 10,000 times (`harness/paired_bootstrap.py`, seed 0).

| Model | Pooled | Difference | 95 % CI | p |
| --- | --: | --: | --- | --: |
| Qwen2.5-Coder 14B | 41.0 | -21.7 | -30.6 to -13.7 | < 0.0001 |
| Qwen2.5-Coder 32B | 38.2 | -24.6 | -34.1 to -15.3 | < 0.0001 |
| gpt-oss 20B | 45.8 | -17.0 | -23.6 to -10.1 | 0.0002 |
| gpt-oss 120B | 51.6 | -11.2 | -16.7 to -5.7 | 0.0002 |
| Qwen3.8 27B | 51.1 | -11.7 | -18.5 to -5.2 | 0.0002 |
| Claude Fable 5.1 | 63.1 | +0.3 | -4.5 to 5.7 | 0.95 |
| Claude Opus 5.5 | 64.1 | +1.3 | -3.8 to 6.7 | 0.64 |
| GPT-6.1 Sol | 59.9 | -2.9 | -7.3 to 1.1 | 0.18 |
| GPT-6 Astra | 60.0 | -2.8 | -7.6 to 1.5 | 0.22 |

All five open-weight models score significantly below Claude Sonnet 5; none of the four newer commercial models differs significantly from it.

## By category and by city

Development and test questions together. For infeasible questions the value is refusal recall. Column order as in the main table: Qwen2.5-Coder 14B, Qwen2.5-Coder 32B, gpt-oss 20B, gpt-oss 120B, Qwen3.8 27B, Claude Sonnet 5, Claude Fable 5.1, Claude Opus 5.5, GPT-6.1 Sol, GPT-6 Astra.

| Group | n | Q2.5C 14B | Q2.5C 32B | oss 20B | oss 120B | Q3.8 27B | Sonnet 5 | Fable 5.1 | Opus 5.5 | 6.1 Sol | 6 Astra |
| --- | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| Aggregation | 90 | 58.9 | 46.7 | 48.9 | 54.4 | 48.9 | 56.7 | 56.7 | 58.9 | 58.9 | 58.9 |
| Filter / top-k | 140 | 66.4 | 47.9 | 65.0 | 78.6 | 80.7 | 93.6 | 92.9 | 81.4 | 83.6 | 83.6 |
| Multi-hop | 105 | 46.7 | 51.4 | 57.1 | 55.2 | 61.0 | 75.2 | 57.1 | 74.3 | 59.0 | 56.2 |
| Spatial | 462 | 29.9 | 27.9 | 35.1 | 46.5 | 38.3 | 62.6 | 62.6 | 61.7 | 59.7 | 61.5 |
| Cross-source | 237 | 35.9 | 21.9 | 41.8 | 42.6 | 43.9 | 49.4 | 50.2 | 51.5 | 45.1 | 44.7 |
| Provenance | 162 | 41.4 | 32.7 | 39.5 | 41.4 | 50.6 | 47.5 | 50.0 | 51.2 | 48.8 | 47.5 |
| Coverage-aware | 24 | 12.5 | 16.7 | 20.8 | 25.0 | 25.0 | 25.0 | 20.8 | 25.0 | 25.0 | 20.8 |
| LoD3 | 21 | 71.4 | 66.7 | 52.4 | 57.1 | 57.1 | 57.1 | 57.1 | 66.7 | 57.1 | 57.1 |
| Infeasible (recall) | 153 | 45.1 | 76.5 | 66.7 | 66.0 | 71.9 | 73.9 | 86.3 | 90.2 | 80.4 | 80.4 |
| Common Cypher (aggregation, filter, multi-hop) | 335 | 58.2 | 48.7 | 58.2 | 64.8 | 66.0 | 77.9 | 71.9 | 73.1 | 69.3 | 68.4 |
| Benchmark-specific (spatial, cross-source, provenance, coverage, LoD3) | 906 | 34.0 | 27.8 | 37.6 | 44.3 | 42.1 | 55.3 | 55.8 | 56.3 | 53.0 | 53.4 |
| Hamburg | 319 | 42.6 | 33.5 | 44.5 | 49.5 | 51.1 | 60.5 | 61.1 | 59.9 | 58.0 | 57.1 |
| Helsinki | 286 | 37.4 | 33.6 | 40.2 | 50.7 | 50.3 | 60.8 | 58.4 | 59.4 | 54.9 | 55.2 |
| Zurich | 226 | 40.3 | 31.4 | 43.8 | 51.8 | 49.1 | 60.2 | 64.2 | 62.4 | 59.7 | 61.1 |
| New York | 146 | 37.0 | 37.7 | 49.3 | 52.1 | 50.7 | 63.0 | 57.5 | 69.2 | 65.1 | 64.4 |
| Tokyo | 264 | 43.6 | 32.6 | 40.9 | 46.2 | 41.7 | 63.3 | 59.1 | 57.6 | 53.0 | 53.4 |

City rows count answerable questions only. Every model scores 15 to 24 points lower on the benchmark-specific categories than on common Cypher skills.

## Execution-feedback track

Each model may retry up to three times, receiving only the database error message of its failed query (protocol in [../../PROTOCOL.md](../../PROTOCOL.md)). Test EX on the same 322 questions; fixed and broken answers over the 1,241 answerable development and test questions.

| Model | Test EX, single call | Test EX, with feedback | Err, single call | Err, with feedback | Fixed / broken | Questions retried | Calls per question |
| --- | --: | --: | --: | --: | --: | --: | --: |
| Qwen2.5-Coder 14B | 38.8 | 39.4 | 16.1 | 5.3 | 28 / 0 | 15.8 | 1.329 |
| Qwen2.5-Coder 32B | 32.3 | 35.1 | 30.1 | 7.5 | 51 / 0 | 18.8 | 1.288 |
| gpt-oss 20B | 39.1 | 47.5 | 18.6 | 0.9 | 131 / 0 | 16.1 | 1.204 |
| gpt-oss 120B | 49.1 | 51.2 | 6.2 | 0.0 | 68 / 0 | 9.9 | 1.112 |
| Qwen3.8 27B | 50.6 | 52.5 | 3.7 | 0.6 | 98 / 0 | 10.0 | 1.131 |
| Claude Sonnet 5 | 55.6 | 55.6 | 0.3 | 0.0 | 3 / 0 | 0.4 | 1.004 |
| Claude Fable 5.1 | 55.0 | 58.4 | 5.6 | 0.0 | 14 / 0 | 1.6 | 1.016 |
| Claude Opus 5.5 | 52.2 | 52.2 | 0.0 | 0.0 | 0 / 0 | 0.0 | 1.000 |
| GPT-6.1 Sol | 48.4 | 50.6 | 2.5 | 0.0 | 7 / 0 | 0.6 | 1.008 |
| GPT-6 Astra | 49.4 | 50.0 | 1.6 | 0.0 | 2 / 0 | 0.4 | 1.004 |

Feedback fixes 402 answers and breaks none. It helps mainly the open-weight models; the commercial models rarely produce a query that does not execute, and their remaining errors are queries that run but return the wrong answer, which feedback on execution errors cannot reach.

With feedback, development and test questions together (same column order as above):

| Group | n | Q2.5C 14B | Q2.5C 32B | oss 20B | oss 120B | Q3.8 27B | Sonnet 5 | Fable 5.1 | Opus 5.5 | 6.1 Sol | 6 Astra |
| --- | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| Common Cypher (aggregation, filter, multi-hop) | 335 | 58.2 | 53.7 | 67.2 | 69.0 | 68.7 | 78.5 | 75.2 | 73.1 | 69.6 | 68.4 |
| Benchmark-specific (spatial, cross-source, provenance, coverage, LoD3) | 906 | 37.1 | 31.6 | 48.8 | 50.2 | 51.9 | 55.4 | 56.2 | 56.3 | 53.6 | 53.6 |
| Infeasible (recall) | 153 | 45.1 | 77.8 | 66.7 | 66.0 | 71.9 | 73.9 | 86.3 | 90.2 | 80.4 | 80.4 |

The gap between the two groups stays at 15 to 23 points: feedback mainly improves query validity, not the reasoning the benchmark-specific categories test.

## Free-form split

Ninety-one questions written in their own words by six people who were not involved in template design, run under the same protocol in December 2026. Execution accuracy falls to 7.5 to 20.0 % (mean over writers 5.8 to 17.0 %). Tables: [freeform.md](freeform.md); the questions, without gold: [../../questions/freeform.jsonl](../../questions/freeform.jsonl); how the split is run: [../../eval_kit/docs/FREEFORM.md](../../eval_kit/docs/FREEFORM.md).

## What is not here yet

Per-question outputs and scores for the development split are not included in this folder yet. Per-question files for the held-out test and free-form splits are not published, to keep the free-form split usable and not to add to the exposure of the test split, whose gold has been public since 27 July 2026.
