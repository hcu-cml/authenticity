# Evaluation kit (harness 1.0.1)

The code and settings that produced the reference results in [../baselines/v1.0.1/](../baselines/v1.0.1/). The kit restores the graphs from Zenodo, checks that they reproduce every stored gold answer, generates one answer per question and model under the fixed protocol ([../PROTOCOL.md](../PROTOCOL.md)), scores the answers against the live graphs, and writes the result tables.

## Layout

| Path | Contents |
| --- | --- |
| `harness/` | `generate.py`, `gold_replay.py`, `score.py`, `audit_context.py`, `report.py`, `smoke_test.py`, the scorer `evaluate_model.py`, and `verify_restore.py`. Execution-feedback track: `generate_ef.py`, `score_ef_delta.py`, `ef_summary.py`. Free-form split: `report_freeform.py`. Paper tables: `report_all_templates.py`, `paired_bootstrap.py` |
| `config/` | `run.json` (query timeout, token limits, context window, Neo4j memory) and `models.json` (the ten models of the paper with the settings they ran with; its order is the scoring order) |
| `config_ef/` | the model list of the execution-feedback track |
| `scripts/` | numbered setup scripts and the phase scripts (`generate_all.sh`, `score_all.sh`, `ef_all.sh`, `freeform_all.sh`) |
| `docs/` | `FREEFORM.md`: the free-form split and how to run it |
| `neo4j/` | Dockerfile and configuration for Neo4j 2025.10.1; `plugins/SHA256SUMS` names the two plugin JARs the gold was verified with |
| `data/` | `prompt_template.txt` (prompt v1.0.1) and `MANIFEST.sha256`, which pins every benchmark-defining file |

## Before the first run

The kit expects all benchmark-defining files under `data/`. Two ship here; copy the others from this repository. They are the same bytes, and the manifest verifies that:

```bash
cd benchmark_a/eval_kit
mkdir -p data/questions data/schema data/counts
cp ../questions/dev.jsonl ../questions/test.jsonl ../questions/freeform.jsonl data/questions/
cp ../../schema/*.txt data/schema/
cp ../../dumps/counts/*_counts.txt data/counts/
(cd data && sha256sum -c MANIFEST.sha256)
```

Then place the two plugin JARs named in `neo4j/plugins/SHA256SUMS` into `neo4j/plugins/`.

Scoring the held-out test and free-form splits needs their gold, which is not in the kit's question files. The free-form gold has never been published; the test gold of suite 1.0 has been public in this repository's git history since 27 July 2026 ([../baselines/v1.0.1/README.md](../baselines/v1.0.1/README.md), *Test-set exposure*). The kit reads it from the directory named by `AUTHENTICITY_PRIVATE_DIR` and never writes gold into its outputs.

## Running

```bash
cp .env.example .env           # API keys and AUTHENTICITY_PRIVATE_DIR
make setup                     # Python environment
make env                       # records the environment and warns about RAM and disk
make image                     # Neo4j 2025.10.1 with APOC and Spatial (checks the JAR checksums)
make dumps                     # the five dumps from Zenodo, MD5-verified, resumable

for c in helsinki zurich hamburg nyc tokyo; do bash scripts/03_restore_city.sh $c; done

make start CITY=helsinki       # Neo4j on 127.0.0.1:7687, read-only
make verify CITY=helsinki      # restore counts and full gold replay
make smoke                     # data manifest, plugins, read-only mode, gold replay, context isolation

bash scripts/generate_all.sh must local     # open-weight models, one after another
bash scripts/generate_all.sh must api       # API models
bash scripts/score_all.sh                   # per city: start, verify, gold replay, score every model
```

Scoring ends with the context audit and the report under `runs/_report/`. The execution-feedback track runs with `bash scripts/ef_all.sh` after the single-call run. The free-form split runs with `bash scripts/freeform_all.sh` ([docs/FREEFORM.md](docs/FREEFORM.md)); scoring it needs the free-form gold in `AUTHENTICITY_PRIVATE_DIR`.

**The paper's tables.** `report.py` leaves the three held-out templates whose pre-release gold is public (`LEAKED_TEST_TEMPLATES` in `harness/common.py`) out of its headline test columns and intervals, and shows them only in the column `test EX (incl. leaked)`. That set predates the finding that the whole test gold of suite 1.0 has been public since 27 July 2026, so the headline without the three templates is not an unexposed number either. The paper counts all 322 answerable test questions in every table, with intervals over all 23 answerable test templates. `python harness/report_all_templates.py` runs `report.py` unchanged with that set emptied and writes the paper's tables to `runs/_report_all_templates/`, including the gap between common Cypher skills and the benchmark-specific categories; set `AUTHENTICITY_RUNS_DIR=runs_ef AUTHENTICITY_CONFIG_DIR=config_ef` for the execution-feedback track. `python harness/paired_bootstrap.py` compares every model with Claude Sonnet 5 by a paired bootstrap over templates (the paper's significance statement), from the score files alone.

About 205 GiB of disk are needed for all five cities (27 GiB of dumps, which can be deleted after the restore, and 177 GiB of restored stores, of which Tokyo alone is 99 GiB); restore and delete one city at a time if space is short.

## Rules that keep a comparison valid

1. Do not edit `data/`, the plugin JARs, or the scoring code. The scripts refuse to run on changed data files.
2. One question per call with a fixed context: the prompt template, the city schema and one question. No history, no feedback, no tools, no batches of questions.
3. A changed model setting gets a new name in `config/models.json`; the kit refuses to mix settings in one output folder.
4. Timed runs need the machine to themselves: no other GPU work during the generation of local models, and no model serving during scoring.
5. Neo4j stays read-only, so model queries cannot change the graph for the models scored after them.
