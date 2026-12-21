"""No learning: how far does the held-out-edge protocol itself give the answer away?
Same split / hard negatives as t3_matching.run_matching (imported, not re-implemented).
Score of a candidate pair: 1 if its OSM building has no ENRICHED_BY edge in the evaluation graph.

  python t3_unlinked_rule.py hamburg 0,1,2 > ../results/t3_leak/deg_hamburg.json

Graphs: graph_<city>.pt in benchmark_b/ (as for t3_rerun.py), or the directory in $T3_GRAPHS.
"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__))
BDIR = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, BDIR)
import _setup_paths  # noqa: E402,F401  (adds shared/, t3_matching/, ... to sys.path)
import numpy as np, torch
import t3_matching as T3
from sklearn.metrics import roc_auc_score, average_precision_score
torch.set_num_threads(3)
city, seeds = sys.argv[1], [int(s) for s in sys.argv[2].split(",")]
g = torch.load(os.path.join(os.environ.get("T3_GRAPHS", BDIR), f"graph_{city}.pt"), weights_only=False)
pos = g[T3.EDGE].edge_index.numpy(); w = g[T3.EDGE].edge_weight.numpy(); n = pos.shape[1]
nb, no = g["Building"].num_nodes, g["OsmBuilding"].num_nodes
bpos, opos = g["Building"].pos.numpy(), g["OsmBuilding"].pos.numpy()
true = {}
for b, o in pos.T: true.setdefault(int(b), set()).add(int(o))
degB, degO = np.bincount(pos[0], minlength=nb), np.bincount(pos[1], minlength=no)
best = np.zeros(nb); np.maximum.at(best, pos[0], w)
names = list(g["Building"].prov_names); P = g["Building"].x_prov.numpy()
out = {"city": city, "n_pos": n, "prov_names": names,
       "corr(osm_match_count, full degree)": round(float(np.corrcoef(P[:, names.index("osm_match_count")], degB)[0, 1]), 4) if "osm_match_count" in names else None,
       "corr(osm_best_jaccard, best edge jaccard)": round(float(np.corrcoef(P[:, names.index("osm_best_jaccard")], best)[0, 1]), 4) if "osm_best_jaccard" in names else None}
for seed in seeds:
    perm = np.random.default_rng(seed).permutation(n); nt = max(1, int(round(.3 * n)))
    te, tr = perm[:nt], perm[nt:]
    tp = pos[:, te]; tn = T3._hard_negatives(bpos, opos, tp, 5, seed + 1, true)
    dO = np.bincount(pos[1, tr], minlength=no)
    sp, sn = -(dO[tp[1]] > 0).astype(float), -(dO[tn[1]] > 0).astype(float)
    y = np.r_[np.ones(nt), np.zeros(len(sn))]; s = np.r_[sp, sn]
    grp = sn.reshape(nt, 5)
    # random tie-breaking for Hits@1 (a strict > would make a binary rule look worse than it is)
    r = np.random.default_rng(0); hp = sp + 1e-3 * r.random(nt); hn = grp + 1e-3 * r.random(grp.shape)
    out[f"seed{seed}"] = {"AUC_unlinked_rule": round(roc_auc_score(y, s), 4), "AP": round(average_precision_score(y, s), 4),
        "Hits@1_tiebreak": round(float((hp > hn.max(1)).mean()), 4),
        "test_pos_osm_unlinked": round(float((sp == 0).mean()), 4), "neg_osm_unlinked": round(float((sn == 0).mean()), 4),
        "neg_osm_never_matched": round(float((degO[tn[1]] == 0).mean()), 4)}
print(json.dumps(out, indent=1))
