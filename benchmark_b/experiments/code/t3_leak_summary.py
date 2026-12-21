"""Prints the T3 leak-check tables (benchmark_b/README.md, Matching (T3)) from results/t3_leak/."""
import json, glob, collections, os, numpy as np
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "t3_leak")
rows = []
for f in glob.glob(f"{D}/abl_*.jsonl") + glob.glob(f"{D}/attr_*.jsonl"):
    for l in open(f):
        l = l.strip()
        if l.startswith("{"):
            rows.append(json.loads(l))
rule = {}
for f in glob.glob(f"{D}/deg_*.json"):
    d = json.load(open(f)); rule[d["city"]] = np.mean([v["AUC_unlinked_rule"] for k, v in d.items() if k.startswith("seed")])
agg = collections.defaultdict(lambda: collections.defaultdict(list)); uniq = {}
for r in rows:
    key = (r["city"], r["kind"], r["seed"])
    if key in uniq: continue
    uniq[key] = 1
    agg[r["city"]][r["kind"]].append(r)
kinds = ["spatial", "attr", "sage", "aware", "aware_noprov", "aware_cleanprov", "sage_leakprov"]
for metric in ("AUC", "AUC_unlinked"):
    print(f"\n{metric}  (n seeds in brackets)" + ("   rule = 'candidate unlinked', no learning" if metric == "AUC" else ""))
    print("city      " + "".join(f"{k:>17s}" for k in kinds) + ("        rule" if metric == "AUC" else ""))
    for c in ["hamburg", "helsinki", "nyc", "tokyo", "zurich"]:
        cells = []
        for k in kinds:
            v = [r[metric] for r in agg[c][k]]
            cells.append(f"{np.mean(v):.3f} ({len(v)})" if v else "-")
        print(f"{c:9s} " + "".join(f"{x:>17s}" for x in cells) + (f"  {rule.get(c, float('nan')):10.3f}" if metric == "AUC" else ""))
print("\nPaired diff vs sage (AUC, per seed, mean):")
for c in ["hamburg", "helsinki", "nyc", "tokyo", "zurich"]:
    s = {r["seed"]: r["AUC"] for r in agg[c]["sage"]}
    out = []
    for k in ["aware", "aware_noprov", "aware_cleanprov", "sage_leakprov"]:
        d = [r["AUC"] - s[r["seed"]] for r in agg[c][k] if r["seed"] in s]
        out.append(f"{k} {np.mean(d):+.3f} [{min(d):+.3f},{max(d):+.3f}]" if d else f"{k} -")
    print(f"  {c:9s} " + " | ".join(out))
