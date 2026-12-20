# Reference results, free-form split

The ten models of [README.md](README.md) on the free-form split ([../../eval_kit/docs/FREEFORM.md](../../eval_kit/docs/FREEFORM.md)): questions written in their own words by six people who were not involved in template design, with gold queries written by the authors and held out. Same prompt, model settings, query timeout and scorer as the main run, one stateless call per question; run in December 2026 on the same workstation as the main run. These are the free-form numbers reported in the paper.

The tables below are the output of `harness/report_freeform.py`, unedited except that its table 5b (EX per writer) is left out. Model names are the entries of `config_ef/models.json`. Values are percentages of the answerable questions (EX; Ex-wr, a query that executes but returns a wrong answer; Err, an execution error; O-ref, a refusal) and to the infeasible questions (Inf recall, the share refused; Inf-F1, the F1 for detecting them); the n columns, `scored / expected` and table 6 are counts. EX, Ex-wr, Err and O-ref add up to 100, up to rounding.

Prompt v1.0.1, query timeout 60 s. 91 questions (80 answerable, 11 infeasible) by 6 writers; per city: hamburg 66, helsinki 5, zurich 6, nyc 8, tokyo 6.

## 1. Overall

| model | n answerable | EX | 95% CI (questions) | 95% CI (writers) | EX (writer mean) | Ex-wr | Err | O-ref | n infeasible | Inf recall | Inf-F1 | scored / expected |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen2.5-coder-14b | 80 | 8.8 | 3.8 to 15.0 | 1.6 to 19.5 | 9.2 | 63.8 | 23.8 | 3.8 | 11 | 36.4 | 44.4 | 91/91 |
| qwen2.5-coder-32b | 80 | 12.5 | 6.2 to 20.0 | 2.2 to 26.3 | 13.9 | 55.0 | 20.0 | 12.5 | 11 | 45.5 | 38.5 | 91/91 |
| gpt-oss-20b | 80 | 10.0 | 3.8 to 16.2 | 2.1 to 18.3 | 6.6 | 56.2 | 21.2 | 12.5 | 11 | 45.5 | 38.5 | 91/91 |
| gpt-oss-120b | 80 | 7.5 | 2.5 to 13.8 | 1.6 to 15.4 | 5.8 | 47.5 | 30.0 | 15.0 | 11 | 45.5 | 35.7 | 91/91 |
| qwen3.8-27b | 80 | 11.2 | 5.0 to 18.8 | 4.5 to 19.4 | 8.7 | 58.8 | 15.0 | 15.0 | 11 | 54.5 | 41.4 | 91/91 |
| claude-sonnet-5 | 80 | 13.8 | 6.2 to 21.2 | 2.1 to 19.5 | 8.4 | 65.0 | 2.5 | 18.8 | 11 | 90.9 | 55.6 | 91/91 |
| claude-fable-5-1 | 80 | 20.0 | 11.2 to 28.7 | 13.8 to 25.9 | 17.0 | 71.2 | 2.5 | 6.2 | 11 | 54.5 | 54.5 | 91/91 |
| claude-opus-5-5 | 80 | 16.2 | 8.8 to 25.0 | 4.2 to 23.5 | 10.7 | 76.2 | 1.2 | 6.2 | 11 | 36.4 | 40.0 | 91/91 |
| gpt-6.1-sol | 80 | 15.0 | 7.5 to 23.8 | 4.2 to 19.4 | 9.7 | 70.0 | 6.2 | 8.8 | 11 | 45.5 | 43.5 | 91/91 |
| gpt-6-astra | 80 | 15.0 | 7.5 to 23.8 | 4.2 to 19.4 | 9.7 | 68.8 | 6.2 | 10.0 | 11 | 54.5 | 48.0 | 91/91 |

EX pools all answerable questions. EX (writer mean) is the mean of the writers' EX, every writer weighted equally; a large gap between the two means the result depends on how many questions each writer contributed.

## 2. EX by category (infeasible row = refusal recall)

| group | n | qwen2.5-coder-14b | qwen2.5-coder-32b | gpt-oss-20b | gpt-oss-120b | qwen3.8-27b | claude-sonnet-5 | claude-fable-5-1 | claude-opus-5-5 | gpt-6.1-sol | gpt-6-astra |
|---|---|---|---|---|---|---|---|---|---|---|---|
| aggregate | 18 | 5.6 | 16.7 | 16.7 | 16.7 | 16.7 | 27.8 | 22.2 | 22.2 | 22.2 | 22.2 |
| filter_topk | 4 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| multihop | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| spatial | 23 | 8.7 | 4.3 | 8.7 | 4.3 | 8.7 | 8.7 | 17.4 | 13.0 | 17.4 | 17.4 |
| cross_source | 12 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 8.3 | 8.3 | 16.7 | 8.3 | 8.3 |
| coverage | 16 | 12.5 | 31.2 | 12.5 | 12.5 | 18.8 | 12.5 | 31.2 | 12.5 | 12.5 | 12.5 |
| lod3 | 6 | 33.3 | 16.7 | 16.7 | 0.0 | 16.7 | 16.7 | 33.3 | 33.3 | 16.7 | 16.7 |
| infeasible | 11 | 36.4 | 45.5 | 45.5 | 45.5 | 54.5 | 90.9 | 54.5 | 36.4 | 45.5 | 54.5 |

## 3. Common Cypher skills vs this benchmark's categories

| group | n | qwen2.5-coder-14b | qwen2.5-coder-32b | gpt-oss-20b | gpt-oss-120b | qwen3.8-27b | claude-sonnet-5 | claude-fable-5-1 | claude-opus-5-5 | gpt-6.1-sol | gpt-6-astra |
|---|---|---|---|---|---|---|---|---|---|---|---|
| common (aggregate, filter, multi-hop) | 23 | 4.3 | 13.0 | 13.0 | 13.0 | 13.0 | 21.7 | 17.4 | 17.4 | 17.4 | 17.4 |
| benchmark-specific (spatial, cross-source, provenance, coverage, LoD3) | 57 | 10.5 | 12.3 | 8.8 | 5.3 | 10.5 | 10.5 | 21.1 | 15.8 | 14.0 | 14.0 |
| infeasible | 11 | 36.4 | 45.5 | 45.5 | 45.5 | 54.5 | 90.9 | 54.5 | 36.4 | 45.5 | 54.5 |

## 4. EX by city

| group | n | qwen2.5-coder-14b | qwen2.5-coder-32b | gpt-oss-20b | gpt-oss-120b | qwen3.8-27b | claude-sonnet-5 | claude-fable-5-1 | claude-opus-5-5 | gpt-6.1-sol | gpt-6-astra |
|---|---|---|---|---|---|---|---|---|---|---|---|
| hamburg | 57 | 7.0 | 12.3 | 7.0 | 3.5 | 8.8 | 8.8 | 15.8 | 14.0 | 8.8 | 8.8 |
| helsinki | 5 | 40.0 | 60.0 | 60.0 | 60.0 | 60.0 | 60.0 | 60.0 | 60.0 | 60.0 | 60.0 |
| zurich | 6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 33.3 | 0.0 | 16.7 | 16.7 |
| nyc | 6 | 16.7 | 0.0 | 0.0 | 0.0 | 0.0 | 16.7 | 16.7 | 0.0 | 33.3 | 33.3 |
| tokyo | 6 | 0.0 | 0.0 | 16.7 | 16.7 | 16.7 | 33.3 | 16.7 | 33.3 | 16.7 | 16.7 |

## 5. EX by question language

| group | n | qwen2.5-coder-14b | qwen2.5-coder-32b | gpt-oss-20b | gpt-oss-120b | qwen3.8-27b | claude-sonnet-5 | claude-fable-5-1 | claude-opus-5-5 | gpt-6.1-sol | gpt-6-astra |
|---|---|---|---|---|---|---|---|---|---|---|---|
| en | 78 | 9.0 | 12.8 | 10.3 | 7.7 | 11.5 | 14.1 | 20.5 | 16.7 | 15.4 | 15.4 |
| de | 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

## 6. Failure classes (counts)

| model | memory_limit | other | syntax | timeout | type_error | refused answerable | answered infeasible |
|---|---|---|---|---|---|---|---|
| qwen2.5-coder-14b | 0 | 3 | 16 | 0 | 0 | 3 | 7 |
| qwen2.5-coder-32b | 0 | 1 | 13 | 1 | 1 | 10 | 6 |
| gpt-oss-20b | 0 | 1 | 16 | 0 | 0 | 10 | 6 |
| gpt-oss-120b | 0 | 1 | 20 | 3 | 0 | 12 | 6 |
| qwen3.8-27b | 0 | 0 | 11 | 1 | 0 | 12 | 5 |
| claude-sonnet-5 | 0 | 0 | 1 | 1 | 0 | 15 | 1 |
| claude-fable-5-1 | 0 | 0 | 2 | 0 | 0 | 5 | 5 |
| claude-opus-5-5 | 0 | 0 | 0 | 1 | 0 | 5 | 7 |
| gpt-6.1-sol | 0 | 0 | 2 | 3 | 0 | 7 | 6 |
| gpt-6-astra | 1 | 0 | 2 | 2 | 0 | 8 | 5 |
