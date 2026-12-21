"""T3 leak check: does the aware encoder's gain over GraphSAGE come from coverage features (x_prov)
that were computed on ALL ENRICHED_BY edges, including the held-out test edges?

Split, hard negatives, training and scoring are the published ones (t3_matching.run_matching /
train_encoder, protocol="disjoint"), imported, not re-implemented. Only the encoder input differs:

  sage            published GraphSAGE (no x_prov)
  aware           published aware encoder: Eq. 1 + x_prov as stored in the graph (from ALL edges)
  aware_noprov    Eq. 1 (typing + confidence), no x_prov
  aware_cleanprov Eq. 1 + x_prov recomputed from the edges in the graph the encoder actually sees
  sage_leakprov   GraphSAGE + stored x_prov (does the leak alone lift an agnostic encoder?)

Extra metric "AUC_unlinked": AUC restricted to pairs whose OSM candidate has no ENRICHED_BY edge in
the evaluation graph. Test positives are unlinked by construction while most hard negatives keep
their links, so "candidate is unlinked" alone is a strong score; this subset removes that shortcut.

The published no-graph encoder runs as kind "attr". One JSON line per run goes to stdout:

  python t3_leak_ablation.py hamburg > ../results/t3_leak/abl_hamburg.jsonl
  python t3_leak_ablation.py hamburg --kinds attr > ../results/t3_leak/attr_hamburg.jsonl
  python t3_leak_ablation.py tokyo --seeds 0 --device cpu > ../results/t3_leak/abl_tokyo.jsonl

Graphs: graph_<city>.pt in benchmark_b/ (as for t3_rerun.py), or --graphs <dir>.
"""
import sys, os, json, time, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
BDIR = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, BDIR)
import _setup_paths  # noqa: E402,F401  (adds shared/, t3_matching/, ... to sys.path)
import numpy as np, torch
import s5_train as S
import t3_matching as T3
from torch_geometric.nn import to_hetero
from sklearn.metrics import roc_auc_score

LEAKY = ("osm_match_count", "osm_best_jaccard", "osm_shared")   # derived from ENRICHED_BY


def _z(a):
    a = np.asarray(a, dtype=np.float32)
    return (a - a.mean()) / (a.std() + 1e-6)


def clean_prov(data_m):
    """x_prov with the three ENRICHED_BY-derived columns rebuilt from the edges present in data_m."""
    xp = data_m["Building"].x_prov.clone()
    names = list(data_m["Building"].prov_names)
    ei = data_m[T3.EDGE].edge_index.numpy(); w = data_m[T3.EDGE].edge_weight.numpy()
    nb, no = data_m["Building"].num_nodes, data_m["OsmBuilding"].num_nodes
    deg = np.bincount(ei[0], minlength=nb).astype(np.float32)
    best = np.zeros(nb, dtype=np.float32); np.maximum.at(best, ei[0], w)
    odeg = np.bincount(ei[1], minlength=no)
    shared = np.zeros(nb, dtype=np.float32); shared[ei[0][odeg[ei[1]] >= 2]] = 1.0
    new = {"osm_match_count": _z(deg), "osm_best_jaccard": _z(best), "osm_shared": shared}
    for k, v in new.items():
        if k in names:
            xp[:, names.index(k)] = torch.from_numpy(v)
    return xp


def embed_fn(kind, data_m, device, c, model=None):
    base = "aware" if kind.startswith("aware") else "sage"
    posn = T3._shared_pos_norm(data_m)
    xd = {}
    for nt in data_m.node_types:
        x = data_m[nt].x
        if nt == "Building" and kind in ("aware", "sage_leakprov"):
            x = torch.cat([x, data_m["Building"].x_prov], 1)            # stored = from all edges
        elif nt == "Building" and kind == "aware_cleanprov":
            x = torch.cat([x, clean_prov(data_m)], 1)
        if nt in posn:
            x = torch.cat([x, posn[nt]], 1)
        xd[nt] = x.to(device)
    ed = {et: data_m[et].edge_index.to(device) for et in data_m.edge_types}
    meta = data_m.metadata()
    if kind == "attr":                                                # published no-graph encoder
        if model is None:
            model = T3.AttrEncoder(c["hidden"], meta[0]).to(device)
        return model, (lambda: model(xd, ed))
    if base == "aware":
        ewd = S._norm_edge_weight_dict(data_m, device)
        if model is None:
            model = to_hetero(S.ProvGNN(c["hidden"], c["hidden"], c["dropout"]), meta, aggr="sum").to(device)
        return model, (lambda: model(xd, ed, ewd))
    if model is None:
        model = to_hetero(S.HeteroGNN(c["hidden"], c["hidden"], "sage", c["heads"], c["dropout"]),
                          meta, aggr="sum").to(device)
    return model, (lambda: model(xd, ed))


T3._embed_fn = embed_fn          # train_encoder looks it up at call time


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("city"); ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--kinds", default="sage,aware,aware_noprov,aware_cleanprov,sage_leakprov")
    ap.add_argument("--device", default="cuda"); ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--graphs", default=BDIR, help="directory with graph_<city>.pt")
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    dev = torch.device(a.device); c = dict(S.CFG)
    g = torch.load(os.path.join(a.graphs, f"graph_{a.city}.pt"), weights_only=False)
    pos = g[T3.EDGE].edge_index.numpy(); n = pos.shape[1]; no = g["OsmBuilding"].num_nodes
    bpos, opos = g["Building"].pos.numpy(), g["OsmBuilding"].pos.numpy()
    true_of_b = {}
    for b, o in pos.T:
        true_of_b.setdefault(int(b), set()).add(int(o))
    for seed in [int(s) for s in a.seeds.split(",")]:
        # identical to run_matching
        S.set_seed(seed)
        perm = np.random.default_rng(seed).permutation(n); nt = max(1, int(round(0.3 * n)))
        te, tr = perm[:nt], perm[nt:]
        tp = pos[:, te]; tn = T3._hard_negatives(bpos, opos, tp, 5, seed + 1, true_of_b)
        linked = np.bincount(pos[1, tr], minlength=no) > 0          # OSM node linked in eval graph
        pair_unl = np.r_[~linked[tp[1]], ~linked[tn[1]]]
        y = np.r_[np.ones(nt), np.zeros(tn.shape[1])]
        dist = np.r_[T3._score_nonlearned("spatial", g, tp), T3._score_nonlearned("spatial", g, tn)]
        base = {"city": a.city, "seed": seed, "n_test": nt,
                "share_pos_unlinked": round(float((~linked[tp[1]]).mean()), 4),
                "share_neg_unlinked": round(float((~linked[tn[1]]).mean()), 4)}
        print(json.dumps({**base, "kind": "spatial", "AUC": roc_auc_score(y, dist),
                          "AUC_unlinked": roc_auc_score(y[pair_unl], dist[pair_unl])}), flush=True)
        for kind in a.kinds.split(","):
            t0 = time.time()
            embed = T3.train_encoder(g, tr, kind, seed, 5, true_of_b, dev, c, protocol="disjoint")
            with torch.no_grad():
                z = embed()
                s = np.r_[T3._score(z, torch.tensor(tp, device=dev)).cpu().numpy(),
                          T3._score(z, torch.tensor(tn, device=dev)).cpu().numpy()]
            sp, sn = s[:nt], s[nt:].reshape(nt, 5)
            print(json.dumps({**base, "kind": kind, "AUC": roc_auc_score(y, s),
                              "AUC_unlinked": roc_auc_score(y[pair_unl], s[pair_unl]),
                              "Hits@1": float((sp > sn.max(1)).mean()),
                              "runtime_s": round(time.time() - t0, 1)}), flush=True)
            del embed, z
            if dev.type == "cuda":
                torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
