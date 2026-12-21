#!/usr/bin/env python3
"""
gold_replay.py - run every gold query of the live city, check that it reproduces its
stored answer, and record gold execution times (the runtime reference for scoring).

    python harness/gold_replay.py --city helsinki              # dev + test (test needs the private gold)
    python harness/gold_replay.py --city tokyo --splits dev --limit 20

Run it after every restore and before scoring any model. A mismatch means the graph,
Neo4j version, plugins or configuration differ from the ones the gold answers were
materialized on; no model score from this instance is valid until it is resolved.
It also warms the page cache, so timed scoring starts from a comparable state.

Infeasible questions run their guard query instead, which must return 0.
Stored gold answers are order-insensitive (the rows were sorted when materialized), so
they are compared as multisets; for ranked templates (top-k, nearest neighbours) the
replay records the gold query's own row order, which score.py uses as the reference.
Writes runs/_gold/<city>.jsonl; exit code 1 on any mismatch or error.
"""

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

em = C.em


def quantile(values, q):
    s = sorted(values)
    if not s:
        return None
    pos = (len(s) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--city", required=True, choices=C.CITIES)
    ap.add_argument("--splits", default="dev,test")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--timeout", type=float, default=None,
                    help="per-query limit for the replay (default: config gold_replay_timeout_s)")
    args = ap.parse_args()

    from neo4j import GraphDatabase, READ_ACCESS

    C.verify_manifest()
    run = C.run_config()
    timeout = args.timeout or run["gold_replay_timeout_s"]
    scoring_timeout = run["query_timeout_s"]
    uri, user, pw = C.neo4j_settings()
    driver = GraphDatabase.driver(uri, auth=(user, pw), notifications_min_severity="OFF")
    rows_out, bad = [], []
    with driver.session(database="neo4j", default_access_mode=READ_ACCESS) as sess:
        C.require_city(sess, args.city)
        for split in [s.strip() for s in args.splits.split(",") if s.strip()]:
            recs = C.questions(args.city, split, with_gold=True)
            if args.limit:
                recs = recs[: args.limit]
            for i, rec in enumerate(recs, 1):
                cypher = rec["gold_cypher"] if rec["feasible"] else rec["guard"]
                row = {"qid": rec["qid"], "split": split, "template_id": rec["template_id"],
                       "category": rec["category"], "feasible": rec["feasible"], "ok": False, "error": None}
                try:
                    result_rows, timing = C.run_read(sess, cypher, timeout)
                    row.update(timing, n_rows=len(result_rows))
                    if rec["feasible"]:
                        # stored gold is order-insensitive by construction, so compare as a multiset;
                        # for ranked templates keep the gold query's own order as the scoring reference
                        gold_rows = em.gold_rows_from_answer(rec["gold_answer"])
                        row["ok"] = em.canonical_signature(result_rows) == em.canonical_signature(gold_rows)
                        if C.ranked(rec):   # a hash only: runs/ must never hold (test) gold content
                            row["ranked_sha256"] = C.signature_hash(em.canonical_signature(result_rows, True))
                    else:
                        vals = [v for r in result_rows for v in r.values()]
                        row["ok"] = vals == [0]
                except Exception as exc:  # noqa: BLE001  - every failure is recorded and reported
                    row["error"] = f"{type(exc).__name__}: {exc}"[:500]
                rows_out.append(row)
                if not row["ok"]:
                    bad.append(row)
                print(f"  [{split} {i}/{len(recs)}] {rec['qid']}: {'OK' if row['ok'] else 'MISMATCH'}"
                      f"  {row.get('wall_s', 0):.2f} s", flush=True)
    driver.close()

    out = C.RUNS / "_gold" / f"{args.city}.jsonl"
    C.write_jsonl(out, rows_out)
    times = [r["wall_s"] for r in rows_out if r.get("wall_s") is not None]
    slow = [r for r in rows_out if (r.get("wall_s") or 0) > scoring_timeout]
    print(f"\ngold replay {args.city}: {len(rows_out) - len(bad)}/{len(rows_out)} reproduced "
          f"({len([r for r in bad if r['error']])} errors)")
    if times:
        print(f"gold execution time: median {statistics.median(times):.2f} s, p90 {quantile(times, 0.9):.2f} s, "
              f"max {max(times):.2f} s, total {sum(times) / 60:.1f} min")
    for r in sorted(rows_out, key=lambda r: -(r.get("wall_s") or 0))[:5]:
        print(f"  slowest: {r['qid']} {r.get('wall_s', 0):.2f} s")
    if slow:
        print(f"WARNING: {len(slow)} gold queries take longer than the {scoring_timeout:.0f} s scoring timeout on "
              f"this machine; a correct model query of the same shape would time out. Note them in the run log: "
              f"{[r['qid'] for r in slow][:10]}")
    for r in bad[:10]:
        print(f"  MISMATCH {r['qid']}: {r['error'] or 'answer differs from the stored gold'}")
    print(f"written: {out}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
