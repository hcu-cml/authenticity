#!/usr/bin/env python3
"""
paired_bootstrap.py - every model against a reference model, with a paired bootstrap over templates.

    python harness/paired_bootstrap.py                                  # reference claude-sonnet-5
    python harness/paired_bootstrap.py --reference qwen2.5-coder-14b --b 10000

For every model: the difference to the reference in pooled accuracy, that is correct answers to
answerable questions plus correct refusals of infeasible ones, over all development and test
questions of all cities that both models were scored on (1,394 per model in the paper). Questions
from one template are correlated, so the bootstrap resamples templates, each with all its questions
in every city, and it is paired: both models are evaluated on the same resampled templates. Output:
the difference in points, its 95 % interval, and a two-sided bootstrap p value.

This is the test behind the paper's statement that all five open-weight models score significantly
below Claude Sonnet 5 on the pooled questions (p < 0.001), whereas none of the four newer
commercial models differs significantly from it (-2.9 to +1.3 points).

Reads <runs>/<model>/scores/*.jsonl only: no gold, no database. Every held-out template counts
(report.py's LEAKED_TEST_TEMPLATES are not left out). Writes <runs>/_report/paired_bootstrap.md
and paired_bootstrap.csv.
"""

import argparse
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import report as R  # noqa: E402  (formatting and quantile helpers only)

SPLITS = ("dev", "test")


def load(name):
    rows = {}
    for p in sorted((C.model_dir(name) / "scores").glob("*.jsonl")):
        for r in C.load_jsonl(p):
            if r.get("split") in SPLITS:
                rows[(r["city"], r["split"], r["qid"])] = r
    return rows


def paired(ref_rows, rows, b, seed):
    """Difference (model - reference) in pooled accuracy, in points, with its bootstrap distribution."""
    keys = sorted(set(ref_rows) & set(rows))
    by_t = defaultdict(lambda: [0, 0])          # template -> [sum of (model - reference), n]
    for k in keys:
        cell = by_t[ref_rows[k]["template_id"]]
        cell[0] += int(bool(rows[k]["correct"])) - int(bool(ref_rows[k]["correct"]))
        cell[1] += 1
    temps = list(by_t)
    diff = 100 * sum(by_t[t][0] for t in temps) / len(keys)
    rng, dist = random.Random(seed), []
    for _ in range(b):
        d = n = 0
        for t in (rng.choice(temps) for _ in temps):
            d += by_t[t][0]
            n += by_t[t][1]
        dist.append(100 * d / n)
    return len(keys), len(temps), diff, dist


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reference", default="claude-sonnet-5")
    ap.add_argument("--models", default=None, help="comma-separated subset (default: every model in the config)")
    ap.add_argument("--b", type=int, default=10000, help="bootstrap resamples (default 10000)")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    names = [n.strip() for n in args.models.split(",")] if args.models else [m["name"] for m in C.model_configs()]
    ref_rows = load(args.reference)
    if not ref_rows:
        sys.exit(f"no scores for the reference {args.reference} under {C.RUNS}")
    hdr = ["model", "paired questions", "templates", f"{args.reference} accuracy", "model accuracy",
           "difference", "95% CI", "p (two-sided)"]
    tab = []
    for name in names:
        if name == args.reference:
            continue
        rows = load(name)
        if not rows:
            continue
        n, n_t, diff, dist = paired(ref_rows, rows, args.b, args.seed)
        keys = set(ref_rows) & set(rows)
        acc_ref = 100 * sum(bool(ref_rows[k]["correct"]) for k in keys) / n
        acc = 100 * sum(bool(rows[k]["correct"]) for k in keys) / n
        tail = min(sum(1 for x in dist if x <= 0), sum(1 for x in dist if x >= 0))
        p = f"< {1 / args.b:.0e}" if tail == 0 else f"{min(1.0, 2 * tail / args.b):.3g}"
        tab.append([name, n, n_t, R.fmt(acc_ref), R.fmt(acc), R.fmt(diff),
                    f"{R.fmt(R.quantile(dist, 0.025))} to {R.fmt(R.quantile(dist, 0.975))}", p])

    md = [f"# Paired bootstrap against {args.reference}", "",
          f"Pooled accuracy (answerable: correct answer; infeasible: correct refusal) over the development and "
          f"test questions both models were scored on. Templates resampled with replacement, {args.b} times "
          f"(seed {args.seed}); difference = model - reference, in points.", "", R.md_table(hdr, tab), ""]
    outdir = C.RUNS / "_report"
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "paired_bootstrap.md").write_text("\n".join(md), encoding="utf-8")
    R.write_csv(outdir / "paired_bootstrap.csv", hdr, tab)
    print("\n".join(md))
    print(f"written: {outdir / 'paired_bootstrap.md'}")


if __name__ == "__main__":
    main()
