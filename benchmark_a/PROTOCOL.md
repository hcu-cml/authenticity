# Benchmark A evaluation protocol (harness 1.0.1)

This is the protocol behind the reference results in [baselines/v1.0.1/](baselines/v1.0.1/) and in the paper. The code that implements it is in [eval_kit/](eval_kit/). What changed relative to the July reference runs is listed in [../CHANGELOG.md](../CHANGELOG.md).

## Fixed inputs

| Input | Version |
| --- | --- |
| Question suite | v1.0: 1,394 questions (development 1,024, held-out test 370) from 84 templates in nine categories |
| Prompt | v1.0.1, [eval_kit/data/prompt_template.txt](eval_kit/data/prompt_template.txt): rules, the city schema, the question |
| Schemas | [../schema/](../schema/), the byte-identical text every model sees |
| Graphs | the five dumps of the Zenodo record, MD5-verified after download |
| Database | Neo4j 2025.10.1, APOC 2025.10.1 core, Neo4j Spatial 2025.10.0, started read-only |

`eval_kit/data/MANIFEST.sha256` pins every benchmark-defining file; the scripts refuse to run on changed copies.

## Context isolation

Each question is answered in one fresh, stateless request containing exactly the prompt template, the city schema and that question.

- No conversation history, earlier questions, earlier answers, tool calls or database access. Generation finishes before scoring starts, in a separate process, and no execution result or error is ever sent to a model.
- Ollama: `/api/generate` without the returned `context` tokens. OpenAI: Responses API with `store=false`, never `previous_response_id` or `conversation`. Anthropic: single-turn Messages API. OpenAI-compatible servers: one user message.
- Prompt caching reuses computation for a byte-identical prefix (rules and schema) and adds no information.
- Agents and chat sessions are not models under test here: their context accumulates across questions.

Verification: every answer records the SHA-256 of the exact prompt sent. `eval_kit/harness/audit_context.py` re-derives each prompt from the pinned data, compares the hashes, and checks that input tokens per prompt character stay flat over the run (a rising trend would mean carried-over context). The smoke test also asks the same questions in reverse order in fresh processes: a deterministic local model must give identical answers.

## Decoding

| Backend | Settings |
| --- | --- |
| Ollama | temperature 0, `num_ctx` 32768, `num_predict` 4096 (16384 for reasoning models), `think` level for reasoning models |
| OpenAI | Responses API, `reasoning.effort` high, `max_output_tokens` 16000, `store=false` |
| Anthropic | Messages API, streaming, `output_config.effort` high where supported, `max_tokens` 32000; temperature 0 only for models that still accept it; no server-side model fallbacks |
| OpenAI-compatible | chat completions, temperature 0, `max_tokens` 4096 |

Settings live in `eval_kit/config/models.json` and are recorded with each model's outputs. Changing one requires a new model name, so every output folder has one setting.

## Scoring

Scoring logic is in `eval_kit/harness/evaluate_model.py`, applied by `eval_kit/harness/score.py`, which passes the 60 s query timeout of `config/run.json` (run standalone, `evaluate_model.py` defaults to 20 s).

- A feasible question is correct if and only if the generated query executes (read transaction, 60 s timeout) and returns the gold rows: column names ignored, floats rounded to two decimals, rows as a multiset. For ranked templates the order must match the gold query's order on the live graph.
- An infeasible question is correct if and only if the answer is `REFUSE`. A query that runs and returns nothing is still a miss.
- Feasible outcomes sum to 100 %: EX (correct), Ex-wr (ran, wrong), Err (failed), O-ref (refused). Inf-F1 is the F1 of infeasibility detection with over-refusals as false positives.
- Gold replay (`eval_kit/harness/gold_replay.py`) must reproduce every stored gold answer on the scoring machine before any model is scored.

## Statistics in the report

- 95 % intervals are bootstrap intervals that resample templates, not questions, since the questions of one template are correlated.
- Paired comparisons use the same questions for both models: exact McNemar test on correctness, Wilcoxon signed-rank test on per-question latency, and median per-question ratios for latency and execution time.
- The paper's model comparison is a paired bootstrap over templates (`eval_kit/harness/paired_bootstrap.py`, 10,000 resamples, seed 0): every model against Claude Sonnet 5 in pooled accuracy (correct answers plus correct refusals) over all 1,394 questions, resampling templates with all their questions in every city, with a 95 % interval and a two-sided bootstrap p value.

## Runtime measurement

- Generation runs with Neo4j stopped; scoring runs with no model loaded. Local models run one at a time.
- Per call: wall-clock latency and input and output tokens. API latency includes the network and the provider's queue, so compare API models with each other, not with local models.
- Per generated query: client wall time plus Neo4j's `result_available_after` and `result_consumed_after`. The gold replay runs first on each city and records every gold query's time, so the report can give each model's execution time relative to the gold query of the same question.
- Neo4j heap 8 GiB, page cache 20 GiB, identical for every model.

## Execution-feedback track

A separate track with its own interaction budget; the single-call protocol above stays the main table.

| Item | Setting |
| --- | --- |
| First attempt | the stored single-call answer |
| Trigger | the query fails to execute on the live graph (syntax error, unknown procedure, type error, 60 s timeout). A refusal, or a query that runs with any rows including none, ends the loop |
| Feedback | a follow-up turn with the Neo4j error message (first 800 characters) and a request for a corrected query or `REFUSE` |
| Budget | at most three retries (four calls) per question |
| Never sent | gold rows, correctness, feasibility, result rows |
| Model settings | identical to the single-call run; earlier reasoning is not passed back |
| Scoring | answers identical to the single-call answer keep their single-call score; every changed answer is scored with the unchanged scorer after a fresh gold replay (`eval_kit/harness/score_ef_delta.py`) |

Generation and execution share the machine in this track, so its latencies are not comparable with the single-call timings; the track reports calls and tokens as its budget.
