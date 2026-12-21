#!/usr/bin/env python3
"""
ef_summary.py - single call (runs/) vs execution feedback (runs_ef/), in the columns of
the paper's Table 5, plus the interaction budget of the feedback track.

    AUTHENTICITY_RUNS_DIR=runs_ef AUTHENTICITY_CONFIG_DIR=config_ef python harness/ef_summary.py

Test = all 322 answerable held-out questions (incl. the leaked templates, as in the paper).
Metrics come from report.py unchanged. Delta: paired template bootstrap (EF - single,
same questions), exact McNemar on the discordant questions.
Writes $RUNS/_report/ef_summary.md and .csv.
"""

import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import report as R  # noqa: E402

SINGLE = C.KIT / "runs"


def load(base, name):
    rows = []
    for p in sorted((base / C.slug(name) / "scores").glob("*.jsonl")):
        rows.extend(C.load_jsonl(p))
    return {(r["city"], r["split"], r["qid"]): r for r in rows}


def ci_all(rows):
    lo, hi = R.boot_ci(rows)
    return "n/a" if lo is None else f"{100 * lo:.1f} to {100 * hi:.1f}"


def paired_delta(single, ef, keys, b=2000, seed=0):
    by_t = defaultdict(list)
    for k in keys:
        by_t[single[k]["template_id"]].append(int(ef[k]["correct"]) - int(single[k]["correct"]))
    ts, rng, vals = list(by_t), random.Random(seed), []
    for _ in range(b):
        items = [x for t in (rng.choice(ts) for _ in ts) for x in by_t[t]]
        vals.append(100 * sum(items) / len(items))
    d = 100 * sum(x for v in by_t.values() for x in v) / len(keys)
    return d, R.quantile(vals, 0.025), R.quantile(vals, 0.975)


def main():
    if C.RUNS.resolve() == SINGLE.resolve():
        sys.exit("set AUTHENTICITY_RUNS_DIR to the EF folder (runs_ef)")
    names = [m["name"] for m in C.model_configs()]
    hdr = ["model", "track", "test EX", "95% CI", "dev EX", "pooled", "Err", "O-ref", "Inf-F1"]
    tab, dtab, btab = [], [], []
    for n in names:
        s, e = load(SINGLE, n), load(C.RUNS, n)
        if not e:
            continue
        keys = sorted(set(s) & set(e))
        if len(keys) != len(e) or len(keys) != len(s):
            print(f"WARNING {n}: single {len(s)}, EF {len(e)}, common {len(keys)} scored questions")
        for track, src in (("single call", s), ("EF (<=3 retries)", e)):
            rows = [src[k] for k in keys]
            test = [r for r in rows if r["split"] == "test"]
            mt, md = R.metrics(test), R.metrics([r for r in rows if r["split"] == "dev"])
            pooled = 100 * sum(r["correct"] for r in rows) / len(rows)
            tab.append([n, track, R.fmt(mt["EX"]), ci_all(test), R.fmt(md["EX"]), R.fmt(pooled),
                        R.fmt(mt["Err"]), R.fmt(mt["O_ref"]), R.fmt(mt["Inf_F1"])])
        for split in ("test", "dev+test"):
            ks = [k for k in keys if s[k]["feasible"] and (split != "test" or k[1] == "test")]
            if not ks:
                continue
            d, lo, hi = paired_delta(s, e, ks)
            b_ = sum(1 for k in ks if s[k]["correct"] and not e[k]["correct"])
            c_ = sum(1 for k in ks if e[k]["correct"] and not s[k]["correct"])
            dtab.append([n, split, len(ks), f"{d:+.1f}", f"{lo:+.1f} to {hi:+.1f}", c_, b_,
                         f"{R.mcnemar_exact(b_, c_):.3g}"])
        meta = C.load_json(C.model_dir(n) / "generation" / "meta.json") or {}
        st = [x for d in meta.get("per_question", {}).values() for x in d.values()]
        retried = [x for x in st if x.get("ef_retries")]
        fixed = [x for x in retried if not x.get("ef_final_error")]
        calls = sum(x.get("ef_calls", 1) for x in st)
        tok0 = sum((x.get("ef_input_tokens_total") or 0) + (x.get("ef_output_tokens_total") or 0) for x in st)
        btab.append([n, len(st), len(retried), f"{100 * len(retried) / max(1, len(st)):.1f}",
                     f"{calls / max(1, len(st)):.3f}", sum(x.get("ef_retries", 0) for x in st),
                     f"{100 * len(fixed) / len(retried):.1f}" if retried else "n/a",
                     sum(1 for x in st if x.get("ef_final_error")), f"{tok0:,}"])

    out = C.RUNS / "_report"
    out.mkdir(parents=True, exist_ok=True)
    R.write_csv(out / "ef_summary.csv", hdr, tab)
    dh = ["model", "questions", "n feasible", "Δ EX (EF − single)", "95% CI (templates)", "fixed", "broken",
          "McNemar p"]
    bh = ["model", "questions", "retried", "retried %", "calls / question", "retry calls",
          "now executes %", "still failing"  , "tokens (all calls)"]
    md = ["# Execution-feedback track vs single call", "",
          "Attempt 0 is the stored single-call answer; up to 3 retries with the Neo4j error message when the "
          "query fails to execute. Test = all 322 answerable held-out questions (as in the paper).", "",
          "## Main-table columns", "", R.md_table(hdr, tab), "",
          "## Paired effect of feedback (feasible questions)", "", R.md_table(dh, dtab), "",
          "## Interaction budget", "", R.md_table(bh, btab), ""]
    (out / "ef_summary.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
