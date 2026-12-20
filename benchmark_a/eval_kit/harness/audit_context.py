#!/usr/bin/env python3
"""
audit_context.py - prove that every model saw the same fixed context for every question.

    python harness/audit_context.py                      # every model with outputs
    python harness/audit_context.py --model qwen2.5-coder-14b

Two checks per model:

1. Prompt identity. For every answered question the expected prompt is re-derived
   from data/ (prompt template + city schema + question) and its SHA-256 compared
   with the hash recorded at generation time. Any difference means the model was
   sent something other than the fixed context.
2. No context growth. A stateless call's input size depends only on the question,
   so input tokens per prompt character stay flat across a run. If the last fifth
   of a city's questions (in the order they were answered) uses clearly more input
   tokens per character than the first fifth, context was carried over.

Writes runs/_audit/context_audit.json; exit code 1 if any model fails.
"""

import argparse
import hashlib
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

GROWTH_LIMIT = 1.05   # tokens-per-character ratio, last fifth vs first fifth


def total_input_tokens(stats, backend):
    if backend == "anthropic":   # uncached + cache reads + cache writes = the whole prompt
        parts = [stats.get("input_tokens"), stats.get("cache_read_input_tokens"), stats.get("cache_creation_input_tokens")]
        return sum(p or 0 for p in parts) if stats.get("input_tokens") is not None else None
    return stats.get("input_tokens")


def audit_model(name):
    meta = C.load_json(C.model_dir(name) / "generation" / "meta.json")
    if not meta:
        return None
    backend = meta["config"]["backend"]
    tmpl = C.template()
    res = {"model": name, "backend": backend, "answers": 0, "hash_ok": 0, "hash_mismatch": [], "unverifiable": 0,
           "growth": {}, "verdict": "PASS"}
    for key, per_q in meta.get("per_question", {}).items():
        city, split = key.rsplit("_", 1)
        qtext = {r["qid"]: r["question"] for r in C.questions(city, split)}
        schema = C.schema(city)
        ordered = sorted(per_q.items(), key=lambda kv: kv[1].get("finished", ""))
        ratios = []
        for qid, st in ordered:
            res["answers"] += 1
            want = hashlib.sha256(C.build_prompt(tmpl, schema, qtext[qid]).encode("utf-8")).hexdigest()
            got = st.get("prompt_sha256")
            if got is None:
                res["unverifiable"] += 1
            elif got == want:
                res["hash_ok"] += 1
            else:
                res["hash_mismatch"].append(f"{key}/{qid}")
            tok = total_input_tokens(st, backend)
            if tok and st.get("prompt_chars"):
                ratios.append(tok / st["prompt_chars"])
        if len(ratios) >= 10:
            k = max(2, len(ratios) // 5)
            first, last = statistics.median(ratios[:k]), statistics.median(ratios[-k:])
            res["growth"][key] = round(last / first, 4)
    if res["hash_mismatch"] or any(g > GROWTH_LIMIT for g in res["growth"].values()):
        res["verdict"] = "FAIL"
    elif res["unverifiable"]:
        res["verdict"] = "INCOMPLETE"
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=None)
    args = ap.parse_args()
    C.verify_manifest()
    names = [args.model] if args.model else [m["name"] for m in C.model_configs()]
    results = [r for r in (audit_model(n) for n in names) if r]
    if not results:
        sys.exit("no generation outputs found under runs/")
    print(f"{'model':28} {'answers':>8} {'hash ok':>8} {'mismatch':>9} {'max growth':>11}  verdict")
    for r in results:
        g = max(r["growth"].values()) if r["growth"] else None
        print(f"{r['model']:28} {r['answers']:>8} {r['hash_ok']:>8} {len(r['hash_mismatch']):>9} "
              f"{(f'{g:.3f}' if g else 'n/a'):>11}  {r['verdict']}")
        for m in r["hash_mismatch"][:5]:
            print(f"    prompt differs from the fixed context: {m}")
    C.save_json(C.RUNS / "_audit" / "context_audit.json", results)
    sys.exit(1 if any(r["verdict"] == "FAIL" for r in results) else 0)


if __name__ == "__main__":
    main()
