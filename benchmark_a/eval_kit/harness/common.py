"""Shared paths, data loading and helpers for the Benchmark A rerun kit.

Everything benchmark-defining (prompt, schemas, questions, restore counts) lives in
data/ and is checked against data/MANIFEST.sha256 before any run. Scoring reuses
the official functions of harness/evaluate_model.py, so results stay comparable
with every earlier and later run of the suite.
"""

import hashlib
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
DATA = KIT / "data"
CONFIG = Path(os.environ.get("AUTHENTICITY_CONFIG_DIR", KIT / "config"))
RUNS = Path(os.environ.get("AUTHENTICITY_RUNS_DIR", KIT / "runs"))
# held-out test gold: kept OUTSIDE the kit so agents working in the kit never read it
PRIVATE = Path(os.environ.get("AUTHENTICITY_PRIVATE_DIR", Path.home() / "authenticity_private"))

CITIES = ("hamburg", "helsinki", "zurich", "nyc", "tokyo")
SPLITS = ("dev", "test")
# Kit v1.1: held-out splits are public questions without gold; their gold lives in PRIVATE as
# <city>_<split>_private_gold.jsonl. "freeform" is the split of questions written in their own words by
# people not involved in template design (docs/FREEFORM.md). It is run on its own, with --splits freeform and its own runs directory,
# so SPLITS above, and with it every dev/test table of report.py, stays exactly as in v1.0.1.
HELD_OUT_SPLITS = ("test", "freeform")
# Dataset.name on the live graph, which is also the `dataset` field of every question
DATASETS = {"hamburg": "hamburg_citygml2_lod2_2025.gml", "helsinki": "helsinki_citygml2_lod2_2019.gml",
            "zurich": "zurich", "nyc": "nyc", "tokyo": "tokyo"}
CITY_OF_DATASET = {v: k for k, v in DATASETS.items()}
# held-out templates whose pre-release gold is public (GitHub eval_subsets): headline
# test numbers exclude them; the report shows both. The whole test gold of suite 1.0 has
# been public since 27 July 2026; the paper counts all templates (report_all_templates.py)
LEAKED_TEST_TEMPLATES = frozenset({"spatial_bbox_count", "spatial_bbox_tallest", "spatial_isolated"})

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_model as em  # noqa: E402  official scorer (stdlib-only at import time)

_write_lock = threading.Lock()


def run_config():
    return json.loads((CONFIG / "run.json").read_text(encoding="utf-8"))


def model_configs():
    return json.loads((CONFIG / "models.json").read_text(encoding="utf-8"))["models"]


def model_config(name):
    for m in model_configs():
        if m["name"] == name:
            return m
    sys.exit(f"Model {name!r} is not in config/models.json; known: {[m['name'] for m in model_configs()]}")


def neo4j_settings():
    return (os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
            os.environ.get("NEO4J_USER", "neo4j"), os.environ.get("NEO4J_PASSWORD", "neo4jneo4j"))


def verify_manifest():
    """The prompt, schemas, questions and counts define the benchmark: refuse edited copies."""
    bad = []
    for line in (DATA / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel = line.split(None, 1)
        path = DATA / rel.strip()
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            bad.append(rel.strip())
    if bad:
        sys.exit(f"data/ differs from data/MANIFEST.sha256 (do not edit benchmark files): {bad}")


def load_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def load_json(path, default=None):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _write_lock:
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)


def write_jsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    tmp.replace(path)


def private_gold_path(city, split="test"):
    return PRIVATE / f"{city}_{split}_private_gold.jsonl"


def questions(city, split, with_gold=False):
    """Questions of one city and split, sorted by qid. Held-out gold comes from PRIVATE."""
    ds = DATASETS[city]
    if split == "dev":
        recs = load_jsonl(DATA / "questions" / "dev.jsonl")          # public, carries gold
    elif split not in HELD_OUT_SPLITS:
        sys.exit(f"unknown split {split!r}; known: dev, {', '.join(HELD_OUT_SPLITS)}")
    elif with_gold:
        p = private_gold_path(city, split)
        if not p.exists():
            sys.exit(f"Gold of the {split} split not found: {p}. Put the private gold files outside the "
                     "kit and set AUTHENTICITY_PRIVATE_DIR (see README, 'Private test gold').")
        recs = load_jsonl(p)
    else:
        recs = load_jsonl(DATA / "questions" / f"{split}.jsonl")     # public, no gold
    return sorted((r for r in recs if r["dataset"] == ds), key=lambda r: r["qid"])


def template():
    return (DATA / "prompt_template.txt").read_text(encoding="utf-8")


def schema(city):
    name = re.sub(r"[^A-Za-z0-9_.-]", "_", DATASETS[city]) + ".txt"   # same naming as get_cached_schema
    return (DATA / "schema" / name).read_text(encoding="utf-8")


def build_prompt(tmpl, schema_text, question):
    return tmpl.format(schema=schema_text, question=question)


def split_prompt(tmpl, schema_text, question):
    """(cacheable prefix, per-question suffix); prefix + suffix == build_prompt(...)."""
    pre, post = tmpl.split("{question}")
    prefix, suffix = pre.format(schema=schema_text), question + post
    assert prefix + suffix == build_prompt(tmpl, schema_text, question)
    return prefix, suffix


def slug(name):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name)


def model_dir(name):
    return RUNS / slug(name)


def live_dataset(session):
    rec = session.run("MATCH (d:Dataset) RETURN d.name AS name").single()
    return rec["name"] if rec else None


def require_city(session, city):
    live = live_dataset(session)
    if live != DATASETS[city]:
        sys.exit(f"Live graph is {live!r}, not {city} ({DATASETS[city]!r}). Start it with "
                 f"scripts/04_start_city.sh {city}")


def ranked(rec):
    # Template questions: rankedness follows from the template (unchanged from v1.0.1).
    # Free-form questions have no template, so their records state it in a "ranked" field.
    if "ranked" in rec:
        return bool(rec["ranked"])
    return rec["template_id"].startswith(em.RANKED_TEMPLATE_PREFIXES)


def signature_hash(signature):
    """Ranked references are stored as hashes, so runs/ (which is shared back) holds no gold rows."""
    return hashlib.sha256(signature.encode("utf-8")).hexdigest()


def run_read(session, cypher, timeout_s):
    """Execute one query in a read transaction; returns (rows, timing dict).

    The transaction is never committed, the session is opened in READ mode, and the
    kit starts Neo4j with the database read-only, so model-generated Cypher cannot
    change the graph for the models scored after it."""
    t0 = time.perf_counter()
    with session.begin_transaction(timeout=timeout_s) as tx:
        result = tx.run(cypher)
        rows = [dict(r) for r in result]
        summary = result.consume()
    wall = time.perf_counter() - t0
    return rows, {"wall_s": round(wall, 4),
                  "server_available_ms": summary.result_available_after,
                  "server_consumed_ms": summary.result_consumed_after}


def classify_error(message):
    """Coarse error classes for the interface-vs-semantics breakdown."""
    m = (message or "").lower()
    if not m:
        return None
    if "timeout" in m or "timed out" in m or ("terminated" in m and "time" in m):
        return "timeout"
    if "syntaxerror" in m or "invalid input" in m or "syntax error" in m:
        return "syntax"
    if "unknown function" in m or "procedurenotfound" in m or "no procedure with the name" in m \
            or "no function with the name" in m or "unknown procedure" in m:
        return "unknown_function"
    if "access mode" in m or "read only" in m or "read-only" in m or "writing in read" in m:
        return "write_attempt"
    if "memory" in m and ("limit" in m or "pool" in m):
        return "memory_limit"
    if "type mismatch" in m or "typeerror" in m or "cannot be converted" in m:
        return "type_error"
    if "variable" in m and "not defined" in m:
        return "undefined_variable"
    return "other"
