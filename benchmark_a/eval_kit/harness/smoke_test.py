#!/usr/bin/env python3
"""
smoke_test.py - check the whole chain on the live city in a few minutes, before any
real run. Nothing is written to runs/ except runs/_smoke/.

    python harness/smoke_test.py                              # uses qwen2.5-coder-14b via Ollama
    python harness/smoke_test.py --model claude-sonnet-5      # any configured model

Steps: data manifest, Python packages, Neo4j + Spatial plugin + read-only mode,
restore counts, gold replay (10 questions), generation (3 questions), context
isolation (the same questions in reverse order must give the same answers for a
deterministic local model), scoring, context audit, report.
"""

import argparse
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

HARNESS = Path(__file__).resolve().parent
results = []


def step(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}{'  ' + detail if detail else ''}", flush=True)
    return ok


def sub(args, runs_dir):
    env = dict(os.environ, AUTHENTICITY_RUNS_DIR=str(runs_dir), PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable] + args, capture_output=True, text=True, encoding="utf-8", env=env)
    return p.returncode == 0, (p.stdout + p.stderr).strip().splitlines()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="qwen2.5-coder-14b")
    ap.add_argument("--n", type=int, default=3, help="questions to generate and score")
    args = ap.parse_args()
    smoke = C.RUNS / "_smoke"

    try:
        C.verify_manifest()
        step("data manifest", True, "prompt, schemas, questions and counts unchanged")
    except SystemExit as exc:
        step("data manifest", False, str(exc))
        return finish()

    cfg = C.model_config(args.model)
    needed = ["neo4j"] + {"openai": ["openai"], "openai_compatible": ["openai"], "anthropic": ["anthropic"]}.get(cfg["backend"], [])
    missing = [m for m in needed if importlib.util.find_spec(m) is None]
    step("python packages", not missing, f"missing: {missing}" if missing else ", ".join(needed))

    from neo4j import GraphDatabase
    uri, user, pw = C.neo4j_settings()
    city = None
    try:
        driver = GraphDatabase.driver(uri, auth=(user, pw), notifications_min_severity="OFF")
        with driver.session(database="neo4j") as s:
            live = C.live_dataset(s)
            city = C.CITY_OF_DATASET.get(live)
            step("neo4j reachable", city is not None, f"{uri}, live dataset {live!r}")
            try:
                layers = sorted(r["name"] for r in s.run("CALL spatial.layers() YIELD name RETURN name"))
                step("spatial plugin", "features" in layers, f"layers {layers}")
            except Exception as exc:  # noqa: BLE001
                step("spatial plugin", False, f"{type(exc).__name__}: spatial.* procedures unavailable")
        with driver.session(database="system") as s:
            access = s.run("SHOW DATABASE neo4j YIELD access").single()["access"]
            step("database read-only", access == "read-only", f"access={access} (the kit starts it read-only)")
        driver.close()
    except Exception as exc:  # noqa: BLE001
        step("neo4j reachable", False, f"{type(exc).__name__}: {exc}")
    if not city:
        return finish()

    ok, out = sub([str(HARNESS / "verify_restore.py"), "--city", city], smoke)
    step("restore counts", ok, out[-1] if out else "")
    ok, out = sub([str(HARNESS / "gold_replay.py"), "--city", city, "--splits", "dev", "--limit", "10"], smoke)
    step("gold replay (10 dev questions)", ok, next((l for l in out if l.startswith("gold replay")), out[-1] if out else ""))

    gen = [str(HARNESS / "generate.py"), "--model", args.model, "--cities", city, "--splits", "dev", "--limit", str(args.n)]
    ok, out = sub(gen, smoke)
    step(f"generation ({args.model}, {args.n} questions)", ok, out[-1] if out else "")
    if ok and cfg["backend"] == "ollama" and cfg.get("temperature", C.run_config()["ollama"]["temperature"]) == 0:
        first = C.load_json(smoke / C.slug(args.model) / "generation" / f"{city}_dev.json", {})
        rev_dir = smoke / "_reversed"
        recs = C.questions(city, "dev")[: args.n]
        answers = {}
        # fresh process per question, newest first: nothing earlier can leak into a later answer
        for rec in reversed(recs):
            env = dict(os.environ, AUTHENTICITY_RUNS_DIR=str(rev_dir), PYTHONIOENCODING="utf-8")
            code = ("import sys; sys.path.insert(0, r'%s'); import common as C, generate as G; "
                    "cfg=C.model_config('%s'); b=G.OllamaBackend(cfg, C.run_config()); "
                    "q=[r for r in C.questions('%s','dev') if r['qid']=='%s'][0]; "
                    "p,s=C.split_prompt(C.template(), C.schema('%s'), q['question']); "
                    "print(b.generate(p+s,p,s)[0], end='')") % (HARNESS, args.model, city, rec["qid"], city)
            p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", env=env)
            answers[rec["qid"]] = p.stdout
        same = sum(answers[q] == first.get(q) for q in answers)
        step("context isolation (reverse order)", same == len(answers),
             f"{same}/{len(answers)} answers identical when asked in reverse order in fresh calls")
    ok, out = sub([str(HARNESS / "score.py"), "--city", city, "--models", args.model, "--splits", "dev",
                   "--limit", str(args.n), "--force"], smoke)
    step("scoring", ok, out[-1] if out else "")
    ok, out = sub([str(HARNESS / "audit_context.py"), "--model", args.model], smoke)
    step("context audit (prompt hashes)", ok, out[1].strip() if len(out) > 1 else "")
    ok, out = sub([str(HARNESS / "report.py"), "--models", args.model], smoke)
    step("report", ok, out[-1] if out else "")
    return finish()


def finish():
    failed = [r for r in results if not r[1]]
    print(f"\nsmoke test: {len(results) - len(failed)}/{len(results)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
