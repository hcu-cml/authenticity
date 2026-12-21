# Run record, harness 1.0.1

How the reference results of the ten models were produced: machine, software, model versions, dates, checks, and every deviation from the protocol ([../../PROTOCOL.md](../../PROTOCOL.md)) that concerns these models. Taken from the logs of the runs; host names, accounts, and paths are left out.

## Machine and software

| | October 2026: single call and execution feedback | December 2026: free-form split |
| --- | --- | --- |
| Hardware | one workstation: Intel Core Ultra 9 285K (24 cores), 62 GiB RAM, NVIDIA RTX PRO 6000 Blackwell Workstation Edition (96 GB, driver 580.178.04), Linux kernel 7.1.10 | the same workstation |
| Docker | 29.7.2 | 29.7.2 |
| Neo4j | image built from [../../eval_kit/neo4j/](../../eval_kit/neo4j/): Neo4j 2025.10.1, APOC 2025.10.1, Spatial 2025.10.0 (plugin checksums verified); 8 GiB heap, 20 GiB page cache, read-only | the same image and settings |
| Ollama | 0.34.0, `OLLAMA_NUM_PARALLEL=2` (see the deviations) | 0.34.0, `OLLAMA_NUM_PARALLEL=1` |
| Python | 3.14.7 with neo4j 6.3.1, openai 3.24.0, anthropic 1.11.0 | the same environment |
| Settings | [../../eval_kit/config/](../../eval_kit/config/) | [../../eval_kit/config_ef/](../../eval_kit/config_ef/), the same model settings |

Open-weight models, by Ollama model id (the same ids in October and December):

| Model | Ollama tag | Model id |
| --- | --- | --- |
| Qwen2.5-Coder 14B | `qwen2.5-coder:14b` | `9ec8897f747e` |
| Qwen2.5-Coder 32B | `qwen2.5-coder:32b` | `b92d6a0bd47e` |
| gpt-oss 20B | `gpt-oss:20b` | `17052f91a42e` |
| gpt-oss 120B | `gpt-oss:120b` | `a951a23b46a1` |
| Qwen3.8 27B | `qwen3.8:27b` | `22130167c4c2` |

The commercial models were called through their vendor APIs by the model names in `config/models.json`.

## Dates

| Run | Generation | Scoring |
| --- | --- | --- |
| Single call, 1,394 questions | 4 to 5 October 2026 | 5 October 2026 |
| Execution feedback | 7 October 2026 | 7 October 2026 |
| Free-form split, 91 questions | 15 to 16 December 2026 | 16 December 2026 |

## Checks before and after scoring

- **Restore check and gold replay**, on every city before it was scored: every stored gold answer was reproduced on the restored graphs (Hamburg 346 of 346, Helsinki 319 of 319, Zurich 259 of 259, New York 179 of 179, Tokyo 291 of 291 in October and again for the execution-feedback track; 91 of 91 free-form gold answers in December).
- **Context audit**: all ten models passed in every run; every model received the same fixed context for every question.
- **Completeness**: every model has an answer and a score for every question (1,394 single call, 1,394 with execution feedback, 91 free-form).

## Deviations from the protocol

| Run | Deviation | Effect on results |
| --- | --- | --- |
| October | The shared Ollama service ran with `OLLAMA_NUM_PARALLEL=2` (1 is recommended). | The harness sent one request at a time. |
| October | Generation started before four of the five graphs were restored, because the dump downloads were slow. | None: generation does not use the graphs, and every graph was restored, checked, and gold-replayed before scoring. |
| October | gpt-6-astra generated in two sessions about an hour apart, after the API account ran out of credit; the second session answered the remaining questions. | None: one stateless call per question either way. |
| October | Answers cut at the token limit were kept, as the protocol says: gpt-oss 20B 9 (16,384 tokens; 5 of them empty). Qwen3.8 27B returned 7 empty answers although the calls ended normally (all development questions of one template); they were kept too. | Scored as given. |
| October | Execution feedback was scored as a delta: answers identical to the single-call answer keep their single-call score row, and the 946 changed answers (of 13,940) were scored with the unchanged scorer after a fresh gold replay. | Accuracy is the same as with a full re-score; execution timings of copied rows come from the single-call scoring. |
| December | The Tokyo graph was restored again from the same dump (same MD5) before scoring. | None: restore check and gold replay passed. |
| December | The two OpenAI models generated while open-weight models were generating on the GPU. | None: API calls do not use the GPU, and generation time is not a result. |

## Caveats for reading runtimes and reruns

- **Execution times depend on scoring order.** Neo4j reuses the plan of a query text that already ran in the same instance, so a model whose queries repeat texts of a model scored before it looks faster. Execution accuracy is not affected; compare runtimes only with this in mind.
- **Execution-feedback timings are not comparable with the single-call run**: Neo4j ran during generation on the same machine as the local models. The feedback budget is reported as calls per question.
- **Open-weight generation at temperature 0 is not fully repeatable on a GPU**: a repeat run of the same model can differ in a few answers.
