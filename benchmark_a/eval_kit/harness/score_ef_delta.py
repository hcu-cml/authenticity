#!/usr/bin/env python3
"""
score_ef_delta.py - score the execution-feedback track, re-executing only changed answers.

    AUTHENTICITY_RUNS_DIR=runs_ef AUTHENTICITY_CONFIG_DIR=config_ef \
        python harness/score_ef_delta.py --city zurich

For every question whose final EF answer is byte-identical to the single-call answer
(no retry), the score row of the single-call run (runs/<model>/scores/) is copied: same
answer, same official scoring code, same graph, same timeout. Every other answer is
scored here with score.score_one (unchanged), against the live city. Copied rows carry
"scored_in": "single-call run", re-scored rows "scored_in": "ef".
Requires $RUNS/_gold/<city>.jsonl from harness/gold_replay.py (run it first).
Writes $RUNS/<model>/scores/<city>_<split>.jsonl, the format report.py reads.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import score as S  # noqa: E402  official scoring, unchanged

SINGLE = C.KIT / "runs"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--city", required=True, choices=C.CITIES)
    ap.add_argument("--models", default=None)
    ap.add_argument("--splits", default="dev,test")
    args = ap.parse_args()
    if C.RUNS.resolve() == SINGLE.resolve():
        sys.exit("set AUTHENTICITY_RUNS_DIR to the EF folder (runs_ef)")

    from neo4j import GraphDatabase, READ_ACCESS

    C.verify_manifest()
    timeout = C.run_config()["query_timeout_s"]
    names = ([n.strip() for n in args.models.split(",")] if args.models
             else [m["name"] for m in C.model_configs()])
    replay = C.RUNS / "_gold" / f"{args.city}.jsonl"
    if not replay.exists():
        sys.exit(f"{replay} not found: run harness/gold_replay.py --city {args.city} first")
    ranked_refs = {(r["split"], r["qid"]): r.get("ranked_sha256") for r in C.load_jsonl(replay)}
    uri, user, pw = C.neo4j_settings()
    driver = GraphDatabase.driver(uri, auth=(user, pw), notifications_min_severity="OFF")
    failed = False
    with driver.session(database="neo4j", default_access_mode=READ_ACCESS) as sess:
        C.require_city(sess, args.city)
        for name in names:
            for split in [s.strip() for s in args.splits.split(",") if s.strip()]:
                key = f"{args.city}_{split}"
                ef_ans = C.load_json(C.model_dir(name) / "generation" / f"{key}.json")
                if not ef_ans:
                    continue
                sc_ans = C.load_json(SINGLE / C.slug(name) / "generation" / f"{key}.json", {})
                sc_rows = {r["qid"]: r for r in C.load_jsonl(SINGLE / C.slug(name) / "scores" / f"{key}.jsonl")}
                recs = C.questions(args.city, split, with_gold=True)
                if len(ef_ans) != len(recs):
                    print(f"ERROR {name} {key}: {len(ef_ans)} EF answers for {len(recs)} questions")
                    failed = True
                    continue
                need = [r["qid"] for r in recs if r["feasible"] and C.ranked(r) and not ranked_refs.get((split, r["qid"]))]
                if need:
                    sys.exit(f"gold replay has no reference order for {len(need)} ranked {split} questions")
                rows, copied, rescored, correct = [], 0, 0, 0
                for rec in recs:
                    qid, raw = rec["qid"], ef_ans[rec["qid"]]
                    if raw == sc_ans.get(qid) and qid in sc_rows:
                        row = dict(sc_rows[qid], scored_in="single-call run")
                        copied += 1
                    else:
                        row = S.score_one(sess, rec, raw, timeout, ranked_refs.get((split, qid)))
                        row.update(model=name, city=args.city, split=split, scored_in="ef")
                        rescored += 1
                    rows.append(row)
                    correct += row["correct"]
                out = C.model_dir(name) / "scores" / f"{key}.jsonl"
                C.write_jsonl(out, rows)
                print(f"{name} {key}: {correct}/{len(rows)} correct ({rescored} re-scored, {copied} copied)",
                      flush=True)
    driver.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
