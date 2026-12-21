#!/usr/bin/env python3
"""
report.py - result tables from runs/: accuracy, categories, cities, languages,
runtime, paired model comparisons, error classes and completeness.

    python harness/report.py                               # every model with scores
    python harness/report.py --reference qwen2.5-coder-14b # paired tests against this model

Headline test numbers exclude the three held-out templates whose pre-release gold is
public (common.LEAKED_TEST_TEMPLATES); a second column includes them (the whole test gold
of suite 1.0 has been public since 27 July 2026; the paper's tables count all templates,
see report_all_templates.py). Intervals are
95 % bootstrap intervals that resample templates, not questions, because questions
generated from one template are correlated. Category, city and language tables pool
dev and test (all models are zero-shot, so the split matters only for the headline).

Outcomes on feasible questions sum to 100 %: EX (correct), Ex-wr (executed, wrong
answer), Err (execution failed) and O-ref (refused a feasible question). Inf-F1 is
the F1 of infeasibility detection, with over-refusals as false positives.

Writes runs/_report/report.md, one CSV per table and report.json.
"""

import argparse
import csv
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

CATEGORY_ORDER = ["aggregate", "filter_topk", "multihop", "spatial", "cross_source", "provenance",
                  "coverage", "lod3", "infeasible"]
CONVENTIONAL = {"aggregate", "filter_topk", "multihop"}
SPECIFIC = {"spatial", "cross_source", "provenance", "coverage", "lod3"}


# ------------------------------------------------------------------ stats --

def quantile(values, q):
    s = sorted(v for v in values if v is not None)
    if not s:
        return None
    pos = (len(s) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def boot_ci(rows, b=2000, seed=0):
    by_t = defaultdict(list)
    for r in rows:
        if r["feasible"]:
            by_t[r["template_id"]].append(1.0 if r["correct"] else 0.0)
    keys = list(by_t)
    if len(keys) < 2:
        return None, None
    rng, vals = random.Random(seed), []
    for _ in range(b):
        items = [x for k in (rng.choice(keys) for _ in keys) for x in by_t[k]]
        vals.append(sum(items) / len(items))
    return quantile(vals, 0.025), quantile(vals, 0.975)


def mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def wilcoxon(diffs):
    d = [x for x in diffs if x]
    n = len(d)
    if n < 10:
        return None
    order = sorted(range(n), key=lambda i: abs(d[i]))
    ranks, i = [0.0] * n, 0
    while i < n:                                  # average ranks over ties
        j = i
        while j + 1 < n and abs(d[order[j + 1]]) == abs(d[order[i]]):
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    w_plus = sum(r for r, x in zip(ranks, d) if x > 0)
    mean, sd = n * (n + 1) / 4, math.sqrt(n * (n + 1) * (2 * n + 1) / 24)
    z = (w_plus - mean) / sd
    return 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))


def metrics(rows):
    feas = [r for r in rows if r["feasible"]]
    inf = [r for r in rows if not r["feasible"]]
    n = len(feas)
    ex = sum(r["correct"] for r in feas)
    err = sum(1 for r in feas if r["error"])
    oref = sum(1 for r in feas if r["over_refusal"])
    tp = sum(r["correct"] for r in inf)
    prec = tp / (tp + oref) if tp + oref else None
    rec = tp / len(inf) if inf else None
    f1 = None if prec is None or rec is None else (0.0 if prec + rec == 0 else 2 * prec * rec / (prec + rec))
    pct = (lambda x: 100.0 * x / n) if n else (lambda x: None)
    return {"n_feasible": n, "n_infeasible": len(inf), "EX": pct(ex), "Ex_wr": pct(n - ex - err - oref),
            "Err": pct(err), "O_ref": pct(oref), "Inf_P": None if prec is None else 100 * prec,
            "Inf_R": None if rec is None else 100 * rec, "Inf_F1": None if f1 is None else 100 * f1}


def fmt(x, nd=1):
    return "n/a" if x is None else f"{x:.{nd}f}"


# ------------------------------------------------------------------- load --

def load_all(names):
    scores, gen = {}, {}
    for name in names:
        rows = []
        for p in sorted((C.model_dir(name) / "scores").glob("*.jsonl")):
            rows.extend(C.load_jsonl(p))
        meta = C.load_json(C.model_dir(name) / "generation" / "meta.json")
        if rows:
            scores[name] = rows
            gen[name] = meta or {}
    gold = {}
    for city in C.CITIES:
        p = C.RUNS / "_gold" / f"{city}.jsonl"
        if p.exists():
            for r in C.load_jsonl(p):
                gold[(city, r["split"], r["qid"])] = r
    return scores, gen, gold


def headline(rows):
    return [r for r in rows if not (r["split"] == "test" and r["template_id"] in C.LEAKED_TEST_TEMPLATES)]


# ----------------------------------------------------------------- tables --

def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def md_table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reference", default=None, help="model for paired comparisons (default: first with scores)")
    ap.add_argument("--models", default=None, help="comma-separated subset")
    args = ap.parse_args()

    C.verify_manifest()
    names = [n.strip() for n in args.models.split(",")] if args.models else [m["name"] for m in C.model_configs()]
    scores, gen, gold = load_all(names)
    if not scores:
        sys.exit("no scores under runs/; run harness/score.py first")
    names = [n for n in names if n in scores]
    ref = args.reference or names[0]
    audit = {r["model"]: r["verdict"] for r in (C.load_json(C.RUNS / "_audit" / "context_audit.json", []) or [])}
    outdir = C.RUNS / "_report"
    outdir.mkdir(parents=True, exist_ok=True)
    md, js = ["# Benchmark A rerun: results", "",
              f"Prompt v{C.run_config()['prompt_version']}, query timeout {C.run_config()['query_timeout_s']} s. "
              f"Headline test numbers exclude the leaked held-out templates "
              f"({', '.join(sorted(C.LEAKED_TEST_TEMPLATES))}).", ""], {}

    # 1. overall
    hdr = ["model", "test n", "test EX", "95% CI", "test EX (incl. leaked)", "dev EX", "Ex-wr", "Err", "O-ref",
           "Inf-F1", "context audit"]
    tab = []
    for n in names:
        rows = scores[n]
        test = [r for r in rows if r["split"] == "test"]
        test_h = headline(test)
        mt, mt_all = metrics(test_h), metrics(test)
        md_dev = metrics([r for r in rows if r["split"] == "dev"])
        lo, hi = boot_ci(test_h)
        tab.append([n, mt["n_feasible"], fmt(mt["EX"]), f"{fmt(None if lo is None else 100 * lo)} to "
                    f"{fmt(None if hi is None else 100 * hi)}", fmt(mt_all["EX"]), fmt(md_dev["EX"]), fmt(mt["Ex_wr"]),
                    fmt(mt["Err"]), fmt(mt["O_ref"]), fmt(mt["Inf_F1"]), audit.get(n, "not run")])
    md += ["## 1. Overall (test = held-out templates)", "", md_table(hdr, tab), ""]
    write_csv(outdir / "overall.csv", hdr, tab)
    js["overall"] = [dict(zip(hdr, r)) for r in tab]

    # 2. categories, 3. cities, 4. languages, 5. capability groups  (dev + test pooled, headline rows)
    def pooled_table(title, fname, key_fn, keys):
        hdr2 = ["group", "n"] + names
        rows_ = []
        for k in keys:
            n_q = None
            cells = []
            for n in names:
                sel = [r for r in headline(scores[n]) if key_fn(r) == k]
                if k == "infeasible":
                    val = metrics(sel)["Inf_R"]
                    n_q = len([r for r in sel if not r["feasible"]]) if n_q is None else n_q
                else:
                    val = metrics(sel)["EX"]
                    n_q = len([r for r in sel if r["feasible"]]) if n_q is None else n_q
                cells.append(fmt(val))
            if n_q:
                rows_.append([k, n_q] + cells)
        md.extend([f"## {title}", "", md_table(hdr2, rows_), ""])
        write_csv(outdir / fname, hdr2, rows_)
        js[fname[:-4]] = [dict(zip(hdr2, r)) for r in rows_]

    cats = CATEGORY_ORDER + sorted({r["category"] for v in scores.values() for r in v} - set(CATEGORY_ORDER))
    pooled_table("2. EX by category (dev + test; infeasible row = refusal recall)", "categories.csv",
                 lambda r: r["category"], cats)
    pooled_table("3. EX by city (dev + test)", "cities.csv", lambda r: r["city"], list(C.CITIES))
    pooled_table("4. EX by question language (dev + test)", "languages.csv", lambda r: r.get("lang") or "en",
                 ["en", "de", "ja"])
    pooled_table("5. Common Cypher skills vs this benchmark's categories (dev + test)", "capabilities.csv",
                 lambda r: ("common (aggregate, filter, multi-hop)" if r["category"] in CONVENTIONAL else
                            "benchmark-specific (spatial, cross-source, provenance, coverage, LoD3)"
                            if r["category"] in SPECIFIC else r["category"]),
                 ["common (aggregate, filter, multi-hop)",
                  "benchmark-specific (spatial, cross-source, provenance, coverage, LoD3)", "infeasible"])

    # 6. runtime
    hdr = ["model", "gen latency median s", "gen latency p90 s", "output tokens median", "tokens/s median",
           "gen total h", "exec median s", "exec p90 s", "timeouts", "exec / gold median"]
    tab = []
    for n in names:
        st = [s for d in gen[n].get("per_question", {}).values() for s in d.values()]
        lat = [s.get("latency_s") for s in st]
        tps = [s.get("tokens_per_s") or ((s.get("output_tokens") or 0) / s["latency_s"] if s.get("latency_s") else None)
               for s in st]
        ex_rows = [r for r in scores[n] if r.get("wall_s") is not None]
        ratios = [r["wall_s"] / gold[(r["city"], r["split"], r["qid"])]["wall_s"] for r in ex_rows
                  if gold.get((r["city"], r["split"], r["qid"]), {}).get("wall_s")]
        tab.append([n, fmt(quantile(lat, 0.5), 2), fmt(quantile(lat, 0.9), 2),
                    fmt(quantile([s.get("output_tokens") for s in st], 0.5), 0), fmt(quantile(tps, 0.5), 1),
                    fmt(sum(x for x in lat if x) / 3600, 2), fmt(quantile([r["wall_s"] for r in ex_rows], 0.5), 3),
                    fmt(quantile([r["wall_s"] for r in ex_rows], 0.9), 3),
                    sum(1 for r in scores[n] if r.get("error_class") == "timeout"), fmt(quantile(ratios, 0.5), 2)])
    md += ["## 6. Runtime (same machine for every model)", "",
           "Generation latency is per call; 'gen total' sums calls, so it exceeds wall clock when API calls ran in "
           "parallel. Execution times are for the generated queries on the live graph; 'exec / gold' compares each "
           "with the gold query's time for the same question (from gold_replay).", "", md_table(hdr, tab), ""]
    write_csv(outdir / "runtime.csv", hdr, tab)
    js["runtime"] = [dict(zip(hdr, r)) for r in tab]

    # 7. paired comparisons against the reference
    hdr = ["model", "paired n", f"{ref} EX", "model EX", "difference", "McNemar p", "latency ratio (model/ref)",
           "latency Wilcoxon p", "exec time ratio"]
    tab = []
    base = {(r["city"], r["split"], r["qid"]): r for r in headline(scores[ref])}
    base_lat = {(k.rsplit('_', 1)[0], k.rsplit('_', 1)[1], q): s.get("latency_s")
                for k, d in gen[ref].get("per_question", {}).items() for q, s in d.items()}
    for n in names:
        if n == ref:
            continue
        other = {(r["city"], r["split"], r["qid"]): r for r in headline(scores[n])}
        keys = sorted(set(base) & set(other))
        if not keys:
            continue
        b = sum(1 for k in keys if base[k]["correct"] and not other[k]["correct"])
        c = sum(1 for k in keys if other[k]["correct"] and not base[k]["correct"])
        acc_r = 100 * sum(base[k]["correct"] for k in keys) / len(keys)
        acc_o = 100 * sum(other[k]["correct"] for k in keys) / len(keys)
        lat_o = {(k.rsplit('_', 1)[0], k.rsplit('_', 1)[1], q): s.get("latency_s")
                 for k, d in gen[n].get("per_question", {}).items() for q, s in d.items()}
        pairs = [(lat_o[k], base_lat[k]) for k in keys if lat_o.get(k) and base_lat.get(k)]
        ex_pairs = [(other[k]["wall_s"], base[k]["wall_s"]) for k in keys
                    if other[k].get("wall_s") and base[k].get("wall_s")]
        tab.append([n, len(keys), fmt(acc_r), fmt(acc_o), fmt(acc_o - acc_r), f"{mcnemar_exact(b, c):.3g}",
                    fmt(quantile([a / b_ for a, b_ in pairs], 0.5), 2),
                    fmt(wilcoxon([a - b_ for a, b_ in pairs]), 3),
                    fmt(quantile([a / b_ for a, b_ in ex_pairs], 0.5), 2)])
    md += [f"## 7. Paired comparison with {ref} (same questions, all cities, dev + test)", "",
           "Accuracy difference in points with an exact McNemar test on the discordant pairs; latency and "
           "execution ratios are medians of per-question ratios, with a Wilcoxon signed-rank test on latency.",
           "", md_table(hdr, tab), ""]
    write_csv(outdir / "paired.csv", hdr, tab)
    js["paired"] = [dict(zip(hdr, r)) for r in tab]

    # 8. error classes
    classes = sorted({r.get("error_class") for v in scores.values() for r in v if r.get("error_class")})
    hdr = ["model"] + classes + ["refused feasible", "answered infeasible"]
    tab = []
    for n in names:
        cnt = Counter(r.get("error_class") for r in scores[n] if r.get("error_class"))
        tab.append([n] + [cnt.get(c, 0) for c in classes]
                   + [sum(1 for r in scores[n] if r["over_refusal"]),
                      sum(1 for r in scores[n] if not r["feasible"] and not r["correct"])])
    md += ["## 8. Failure classes (counts; execution errors by class, then abstention errors)", "",
           md_table(hdr, tab), ""]
    write_csv(outdir / "errors.csv", hdr, tab)
    js["errors"] = [dict(zip(hdr, r)) for r in tab]

    # 9. completeness
    hdr = ["model"] + [f"{c} {s}" for c in C.CITIES for s in C.SPLITS]
    expected = {(c, s): len(C.questions(c, s)) for c in C.CITIES for s in C.SPLITS}
    tab = []
    for n in names:
        got = Counter((r["city"], r["split"]) for r in scores[n])
        tab.append([n] + [f"{got.get((c, s), 0)}/{expected[(c, s)]}" for c in C.CITIES for s in C.SPLITS])
    md += ["## 9. Completeness (scored / expected questions)", "", md_table(hdr, tab), ""]
    write_csv(outdir / "completeness.csv", hdr, tab)
    js["completeness"] = [dict(zip(hdr, r)) for r in tab]

    gold_note = []
    for city in C.CITIES:
        rows = [r for k, r in gold.items() if k[0] == city]
        if rows:
            gold_note.append(f"{city}: {sum(r['ok'] for r in rows)}/{len(rows)} gold answers reproduced")
    if gold_note:
        md += ["## Gold replay on this machine", "", "; ".join(gold_note) + ".", ""]

    (outdir / "report.md").write_text("\n".join(md), encoding="utf-8")
    (outdir / "report.json").write_text(json.dumps(js, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(md))
    print(f"\nwritten: {outdir / 'report.md'}")


if __name__ == "__main__":
    main()
