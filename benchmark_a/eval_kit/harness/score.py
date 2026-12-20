#!/usr/bin/env python3
"""
score.py - score generated answers against the live city graph, with execution timing.

    python harness/score.py --city helsinki                          # every model with outputs
    python harness/score.py --city hamburg --models qwen2.5-coder-14b,claude-sonnet-5
    python harness/score.py --city tokyo --force                     # re-score existing results

Scoring is the official harness logic from harness/evaluate_model.py (clean_cypher,
is_refusal, canonical_signature, gold_rows_from_answer, RANKED_TEMPLATE_PREFIXES):
a feasible question is correct iff the generated query executes and returns the gold
rows; an infeasible one iff the model answered REFUSE. For ranked templates the rows
must also come in the gold query's order, taken from the city's gold replay
(harness/gold_replay.py must run first; evaluate_model.reference_rows does the same
by re-running the gold query). Queries run in READ
transactions with the fixed timeout from config/run.json, in the model order of
config/models.json, so timings are comparable across models.

Nothing from scoring is ever sent back to a model. Writes
runs/<model>/scores/<city>_<split>.jsonl.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

em = C.em


def score_one(sess, rec, raw, timeout, ranked_ref=None):
    gen = em.clean_cypher(raw)
    refused = em.is_refusal(gen)
    row = {"qid": rec["qid"], "template_id": rec["template_id"], "category": rec["category"],
           "difficulty": rec["difficulty"], "lang": rec.get("lang"), "feasible": rec["feasible"],
           "generated_cypher": None if refused else gen, "refused": refused,
           "correct": False, "over_refusal": False, "error": None, "error_class": None}
    if not rec["feasible"]:
        row["correct"] = refused            # design rule: executing and returning 0 is still a miss
        return row
    if refused:
        row["over_refusal"] = True
        return row
    try:
        rows, timing = C.run_read(sess, gen, timeout)
        row.update(timing, n_rows=len(rows))
        if C.ranked(rec):   # order is part of the answer: compare with the gold query's own order
            row["correct"] = C.signature_hash(em.canonical_signature(rows, True)) == ranked_ref
        else:
            gold = em.gold_rows_from_answer(rec["gold_answer"])
            row["correct"] = em.canonical_signature(rows) == em.canonical_signature(gold)
    except Exception as exc:  # noqa: BLE001  - scored as a wrong answer, reason kept
        msg = f"{type(exc).__name__}: {exc}"
        row["error"] = msg[:800]
        row["error_class"] = C.classify_error(msg)
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--city", required=True, choices=C.CITIES)
    ap.add_argument("--models", default=None, help="comma-separated names; default: every model with outputs")
    ap.add_argument("--splits", default="dev,test")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--force", action="store_true", help="re-score even if a complete score file exists")
    args = ap.parse_args()

    from neo4j import GraphDatabase, READ_ACCESS

    C.verify_manifest()
    run = C.run_config()
    timeout = run["query_timeout_s"]
    names = ([n.strip() for n in args.models.split(",")] if args.models
             else [m["name"] for m in C.model_configs()])
    splits = [s.strip() for s in args.splits.split(",") if s.strip()]
    uri, user, pw = C.neo4j_settings()
    driver = GraphDatabase.driver(uri, auth=(user, pw), notifications_min_severity="OFF")
    replay = C.RUNS / "_gold" / f"{args.city}.jsonl"
    if not replay.exists():
        sys.exit(f"{replay} not found: run harness/gold_replay.py --city {args.city} first "
                 "(it verifies the graph and provides the reference order for ranked questions)")
    ranked_refs = {(r["split"], r["qid"]): r.get("ranked_sha256") for r in C.load_jsonl(replay)}
    with driver.session(database="neo4j", default_access_mode=READ_ACCESS) as sess:
        C.require_city(sess, args.city)
        for name in names:
            for split in splits:
                gen_path = C.model_dir(name) / "generation" / f"{args.city}_{split}.json"
                outputs = C.load_json(gen_path)
                if not outputs:
                    continue
                recs = C.questions(args.city, split, with_gold=True)
                if args.limit:
                    recs = recs[: args.limit]
                answered = [r for r in recs if r["qid"] in outputs]
                out = C.model_dir(name) / "scores" / f"{args.city}_{split}.jsonl"
                if out.exists() and not args.force and len(C.load_jsonl(out)) == len(answered):
                    print(f"{name} {args.city}_{split}: already scored ({len(answered)}), use --force to redo")
                    continue
                need = [r["qid"] for r in answered if r["feasible"] and C.ranked(r)
                        and not ranked_refs.get((split, r["qid"]))]
                if need:
                    sys.exit(f"gold replay has no reference order for {len(need)} ranked {split} questions "
                             f"(e.g. {need[0]}); rerun harness/gold_replay.py --city {args.city}")
                rows, correct = [], 0
                for i, rec in enumerate(answered, 1):
                    row = score_one(sess, rec, outputs[rec["qid"]], timeout, ranked_refs.get((split, rec["qid"])))
                    row.update(model=name, city=args.city, split=split)
                    rows.append(row)
                    correct += row["correct"]
                    print(f"  {name} [{split} {i}/{len(answered)}] {rec['qid']}: "
                          f"{'OK' if row['correct'] else ('REFUSE' if row['refused'] else 'WRONG')}"
                          f"{'  ' + row['error_class'] if row['error_class'] else ''}", flush=True)
                C.write_jsonl(out, rows)
                missing = len(recs) - len(answered)
                print(f"{name} {args.city}_{split}: {correct}/{len(rows)} correct"
                      f"{f', {missing} questions without an answer' if missing else ''} -> {out}")
    driver.close()


if __name__ == "__main__":
    main()
