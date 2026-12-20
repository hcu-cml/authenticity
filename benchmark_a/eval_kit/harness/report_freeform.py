#!/usr/bin/env python3
"""
report_freeform.py - result tables for the free-form split (kit v1.1, docs/FREEFORM.md).

    AUTHENTICITY_RUNS_DIR=runs_freeform AUTHENTICITY_CONFIG_DIR=config_ef \
        python harness/report_freeform.py

Reads <runs>/<model>/scores/<city>_freeform.jsonl and the public free-form questions
(data/questions/freeform.jsonl). Metrics are the functions of report.py, unchanged, so EX,
Ex-wr, Err, O-ref and Inf-F1 mean exactly what they mean in the main report.

Free-form questions have no templates. Two 95 % bootstrap intervals are given: one resamples
written questions, the other resamples writers, because the questions of one writer are
correlated in the way the questions of one template are. With few writers the second one is
wide; report it as such rather than dropping it. A question that is asked in several cities has
one record per city (qid <id>_<city>, template_id <id>); the first interval resamples such
records together, by template_id.

Writes <runs>/_report/freeform.md, freeform.json and one CSV per table.
"""

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import report as R  # noqa: E402  (metric functions only; its main() is not run)

SPLIT = "freeform"


def boot_ci(rows, key, b=2000, seed=0):
    """95 % interval of EX over answerable rows, resampling whole groups given by key(row)."""
    groups = defaultdict(list)
    for r in rows:
        if r["feasible"]:
            groups[key(r)].append(1.0 if r["correct"] else 0.0)
    keys = list(groups)
    if len(keys) < 2:
        return None, None
    rng, vals = random.Random(seed), []
    for _ in range(b):
        items = [x for k in (rng.choice(keys) for _ in keys) for x in groups[k]]
        vals.append(sum(items) / len(items))
    return R.quantile(vals, 0.025), R.quantile(vals, 0.975)


def ci_text(lo, hi):
    return "n/a" if lo is None else f"{R.fmt(100 * lo)} to {R.fmt(100 * hi)}"


def group_mean(rows, key):
    """EX in percent with every group given by key(row) weighted equally: the mean of the groups' EX."""
    groups = defaultdict(list)
    for r in rows:
        if r["feasible"]:
            groups[key(r)].append(1.0 if r["correct"] else 0.0)
    if not groups:
        return None
    return 100 * sum(sum(v) / len(v) for v in groups.values()) / len(groups)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", default=None, help="comma-separated subset")
    args = ap.parse_args()

    C.verify_manifest()
    if not (C.DATA / "questions" / f"{SPLIT}.jsonl").exists():
        sys.exit(f"data/questions/{SPLIT}.jsonl not found (see docs/FREEFORM.md)")
    public = {(city, q["qid"]): q for city in C.CITIES for q in C.questions(city, SPLIT)}
    if not public:
        sys.exit(f"data/questions/{SPLIT}.jsonl holds no questions for the five cities")

    names = [n.strip() for n in args.models.split(",")] if args.models else [m["name"] for m in C.model_configs()]
    scores = {}
    for name in names:
        rows = []
        for p in sorted((C.model_dir(name) / "scores").glob(f"*_{SPLIT}.jsonl")):
            rows.extend(r for r in C.load_jsonl(p) if r.get("split") == SPLIT)
        if rows:
            scores[name] = rows
    if not scores:
        sys.exit(f"no {SPLIT} scores under {C.RUNS}; run scripts/freeform_all.sh first")
    names = [n for n in names if n in scores]

    def writer(r):
        return public.get((r["city"], r["qid"]), {}).get("writer") or "unknown"

    expected = Counter(city for city, _ in public)
    n_feasible = sum(1 for q in public.values() if q["feasible"])
    n_writers = len({q.get("writer") or "unknown" for q in public.values()})
    n_written = len({q.get("template_id") or key for key, q in public.items()})
    outdir = C.RUNS / "_report"
    outdir.mkdir(parents=True, exist_ok=True)
    run = C.run_config()
    md = ["# Benchmark A: free-form split", "",
          f"Prompt v{run['prompt_version']}, query timeout {run['query_timeout_s']} s. "
          f"{len(public)} questions ({n_feasible} answerable, {len(public) - n_feasible} infeasible) "
          f"by {n_writers} writers; per city: "
          + ", ".join(f"{c} {expected[c]}" for c in C.CITIES if expected[c]) + "."
          + (f" {n_written} written questions; one asked in several cities counts once per city."
             if n_written != len(public) else ""), ""]
    js = {"questions": len(public), "written_questions": n_written, "answerable": n_feasible, "writers": n_writers}

    # 1. overall
    hdr = ["model", "n answerable", "EX", "95% CI (questions)", "95% CI (writers)", "EX (writer mean)",
           "Ex-wr", "Err", "O-ref", "n infeasible", "Inf recall", "Inf-F1", "scored / expected"]
    tab = []
    for n in names:
        rows = scores[n]
        m = R.metrics(rows)
        wm = group_mean(rows, writer)
        tab.append([n, m["n_feasible"], R.fmt(m["EX"]),
                    ci_text(*boot_ci(rows, lambda r: r.get("template_id") or (r["city"], r["qid"]))),
                    ci_text(*boot_ci(rows, writer)), "n/a" if wm is None else R.fmt(wm),
                    R.fmt(m["Ex_wr"]), R.fmt(m["Err"]), R.fmt(m["O_ref"]), m["n_infeasible"],
                    R.fmt(m["Inf_R"]), R.fmt(m["Inf_F1"]), f"{len(rows)}/{len(public)}"])
    md += ["## 1. Overall", "", R.md_table(hdr, tab), "",
           "EX pools all answerable questions. EX (writer mean) is the mean of the writers' EX, every writer "
           "weighted equally; a large gap between the two means the result depends on how many questions each "
           "writer contributed.", ""]
    R.write_csv(outdir / "freeform_overall.csv", hdr, tab)
    js["overall"] = [dict(zip(hdr, r)) for r in tab]

    # 2. categories, 3. capability groups, 4. cities, 5. languages
    def grouped(title, fname, key_fn, keys):
        hdr2 = ["group", "n"] + names
        out = []
        for k in keys:
            n_q, cells = None, []
            for n in names:
                sel = [r for r in scores[n] if key_fn(r) == k]
                if k == "infeasible":
                    val, cnt = R.metrics(sel)["Inf_R"], len([r for r in sel if not r["feasible"]])
                else:
                    val, cnt = R.metrics(sel)["EX"], len([r for r in sel if r["feasible"]])
                n_q = cnt if n_q is None else n_q
                cells.append(R.fmt(val))
            if n_q:
                out.append([k, n_q] + cells)
        md.extend([f"## {title}", "", R.md_table(hdr2, out), ""])
        R.write_csv(outdir / fname, hdr2, out)
        js[fname[:-4]] = [dict(zip(hdr2, r)) for r in out]

    cats = R.CATEGORY_ORDER + sorted({r["category"] for v in scores.values() for r in v} - set(R.CATEGORY_ORDER))
    grouped("2. EX by category (infeasible row = refusal recall)", "freeform_categories.csv",
            lambda r: r["category"], cats)
    common, specific = "common (aggregate, filter, multi-hop)", \
        "benchmark-specific (spatial, cross-source, provenance, coverage, LoD3)"
    grouped("3. Common Cypher skills vs this benchmark's categories", "freeform_capabilities.csv",
            lambda r: (common if r["category"] in R.CONVENTIONAL else
                       specific if r["category"] in R.SPECIFIC else r["category"]),
            [common, specific, "infeasible"])
    grouped("4. EX by city", "freeform_cities.csv", lambda r: r["city"], list(C.CITIES))
    grouped("5. EX by question language", "freeform_languages.csv", lambda r: r.get("lang") or "en",
            ["en", "de", "ja"])
    grouped("5b. EX by writer (anonymous id; few questions each, read with care)", "freeform_writers.csv",
            writer, sorted({q.get("writer") or "unknown" for q in public.values()}))

    # 6. failure classes
    classes = sorted({r.get("error_class") for v in scores.values() for r in v if r.get("error_class")})
    hdr = ["model"] + classes + ["refused answerable", "answered infeasible"]
    tab = []
    for n in names:
        cnt = Counter(r.get("error_class") for r in scores[n] if r.get("error_class"))
        tab.append([n] + [cnt.get(c, 0) for c in classes]
                   + [sum(1 for r in scores[n] if r["over_refusal"]),
                      sum(1 for r in scores[n] if not r["feasible"] and not r["correct"])])
    md += ["## 6. Failure classes (counts)", "", R.md_table(hdr, tab), ""]
    R.write_csv(outdir / "freeform_errors.csv", hdr, tab)
    js["errors"] = [dict(zip(hdr, r)) for r in tab]

    (outdir / "freeform.md").write_text("\n".join(md), encoding="utf-8")
    (outdir / "freeform.json").write_text(json.dumps(js, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(md))
    print(f"\nwritten: {outdir / 'freeform.md'}")


if __name__ == "__main__":
    main()
