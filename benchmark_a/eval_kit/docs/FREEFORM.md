# Free-form split

A third set of questions next to `dev` and `test`. Six people who were not involved in template design wrote 220 questions in their own words; after screening, 91 remain (80 answerable, 11 infeasible; 66 of them in Hamburg; see *Screening and edits* below). The gold queries were written by the authors and verified by the same gate as the template questions, and they are held out. Unlike the test gold of suite 1.0, which has been public since 27 July 2026, the free-form gold has never been published. The split is run with the same prompt, model settings and scorer as the main run, but on its own, with its own output folder. Its reference results are in [../../baselines/v1.0.1/freeform.md](../../baselines/v1.0.1/freeform.md).

## Screening and edits

As described in the paper's Appendix B:

- The writers, who are anonymous, read a brief on the graphs. Where a question named no city, the authors assigned one.
- Before any model run, the authors removed 124 questions (mostly opinions or vague questions; 2 for an empty gold answer) and capped each writer at 40 % of the split (raised from 30 % after the first gold queries) by a seeded draw, which set 5 aside. Of the 220 questions written, 91 remain.
- The 91 questions (85 English, 6 German) comprise 57 benchmark-specific, 23 common-Cypher and 11 infeasible ones. A multi-part question is infeasible if any part needs absent data.
- All 91 questions pass the five-stage gate; a joint review by two authors accepted 86 as built and corrected 5.
- The writers' wording is unchanged, except that seven list questions with huge answers were narrowed to counts and 50 carry an appended line stating the expected answer form, since scoring is exact.

## What the split adds to harness 1.0.1

In the code these additions are called kit v1.1.

| File | Change |
|---|---|
| `harness/common.py` | Held-out splits are named in `HELD_OUT_SPLITS = ("test", "freeform")`. Public questions of a held-out split come from `data/questions/<split>.jsonl`, its gold from `$AUTHENTICITY_PRIVATE_DIR/<city>_<split>_private_gold.jsonl`. `ranked()` reads the `ranked` field of a record when it has one (free-form records do), and otherwise decides from the template id exactly as before. `SPLITS` is unchanged. |
| `harness/report_freeform.py` | New. Result tables for the free-form split, using the metric functions of `report.py`. |
| `scripts/freeform_all.sh` | New. Generation and scoring for `--splits freeform`. |

Not changed: the prompt, the schemas, the development and test questions, `evaluate_model.py`, `score.py`, `gold_replay.py`, `generate.py`, `report.py`. Development and test records have no `ranked` field, so their scores and tables are the same as with harness 1.0.1.

## Files the split needs

| File | Contents |
|---|---|
| `data/questions/freeform.jsonl` | the public free-form questions, without gold: a copy of [../../questions/freeform.jsonl](../../questions/freeform.jsonl), made with the other question files ([../README.md](../README.md), "Before the first run") |
| its line in `data/MANIFEST.sha256` | the SHA-256 of that file; shipped |
| `<city>_freeform_private_gold.jsonl` in `$AUTHENTICITY_PRIVATE_DIR` | the held-out gold; never inside the kit |

A free-form record has the fields of a test record plus `ranked` (true when the order of the rows is part of the answer), `writer` (an anonymous id) and `source` (`freeform`). There is no template: `template_id` is the id of the written question. Where a question named no place, the authors assigned it one city, so the released split has one record per question and `qid` equals `template_id`. The format would allow one record per city (`qid` `<id>_<city>`, same `template_id`), but no released question uses it.

## Running it

The graphs must be restored as for the main run ([../README.md](../README.md), "Running").

```bash
bash scripts/freeform_all.sh generate     # the ten models, one stateless call per question
bash scripts/freeform_all.sh score        # per city: start, restore check, gold replay, scoring
bash scripts/freeform_all.sh              # both
```

- Models: the ten of `config_ef/models.json`, the same entries as in the main run.
- Outputs: `runs_freeform/`. Nothing under `runs/` or `runs_ef/` is read or written.
- Cities without free-form questions are skipped.
- The gold replay must reproduce every free-form gold answer before a city is scored. A mismatch is a stop condition, as in the main run.
- Result tables: `runs_freeform/_report/freeform.md` and the CSV files next to it.

## Reading the report

Free-form questions have no templates, so the intervals cannot resample templates. Two 95 % bootstrap intervals are given: one resamples written questions (the records of a question asked in several cities stay together), one resamples writers. Questions of one writer are correlated, so the second is the cautious one; with six writers it is wide.

`EX` pools all answerable questions. `EX (writer mean)` is the mean of the writers' EX, every writer weighted equally. If the two differ much, the result depends on how many questions each writer contributed. Table 5b gives EX per writer (anonymous ids); each writer contributed few questions, so these numbers are rough.

`runs_freeform/` holds answers, scores and timings, and for ranked questions only a hash of the reference order. It holds no gold.
