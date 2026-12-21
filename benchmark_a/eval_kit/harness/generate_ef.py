#!/usr/bin/env python3
"""
generate_ef.py - execution-feedback track (the paper's Section 4.3 and Table 10):
the single-call answer plus up to three retries that show the model the error message.

    python harness/generate_ef.py --models qwen2.5-coder-14b,gpt-oss-20b --city helsinki
    python harness/generate_ef.py --models claude-sonnet-5 --city hamburg --limit 5

This is a SEPARATE leaderboard track. The single-call protocol (generate.py, runs/) is
untouched; this script only reads runs/<model>/generation/ and runs/<model>/scores/ and
writes to $AUTHENTICITY_RUNS_DIR (must not be runs/, e.g. runs_ef/).

Per question, with the city's graph live (read-only):
  attempt 0  = the model's stored single-call answer (runs/<model>/generation/), i.e. the
               answer scored in the paper's Table 5. Its execution outcome is taken from the protocol scoring
               run (runs/<model>/scores/, same timeout, read-only) where that row executed
               the query; otherwise (infeasible questions are never executed by score.py)
               it is executed here.
  stop       if the answer is a refusal (em.is_refusal) or the query executes without
               error (any number of rows, including zero).
  retry      if execution fails (syntax, unknown procedure, type error, timeout, ...):
               the conversation [prompt, previous answer, feedback] goes back to the same
               model with the same settings; feedback is FEEDBACK below with the Neo4j
               error message. At most MAX_RETRIES retries (4 calls per question).
The feedback never contains gold rows, correctness, or whether a question is feasible:
only what executing the model's own query on the graph returned as an error, which a
user with database access would see too. The final answer is scored later by the
unchanged harness/score.py.

Writes $RUNS/<model>/generation/<city>_<split>.json ({qid: final raw answer}, the format
score.py reads), $RUNS/<model>/generation/meta.json (attempt-0 per-question stats, so the
context audit still checks the fixed initial prompt, plus EF totals per question) and
$RUNS/<model>/ef/<city>_<split>.json (every attempt: answer, error, call stats).
Re-running resumes: questions already finished are skipped.
"""

import argparse
import concurrent.futures as cf
import hashlib
import json
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import generate as G  # noqa: E402  backends and settings of the single-call protocol, unchanged

em = C.em
KIT_RUNS = C.KIT / "runs"
MAX_RETRIES = 3
ERROR_CHARS = 800          # same cut as the error field of score.py
FEEDBACK = ("Running your query on the graph failed with this error:\n{error}\n\n"
            "Reply with a corrected query, following the same rules: ONLY the Cypher query, or exactly "
            "REFUSE if the requested information does not exist in this graph's schema.")
EF_VERSION = "1.0"


def feedback_sha():
    return hashlib.sha256((FEEDBACK + f"|{MAX_RETRIES}|{ERROR_CHARS}").encode("utf-8")).hexdigest()[:16]


# ------------------------------------------------------- multi-turn calls --
# messages: [user prompt, assistant answer, user feedback, ...]; the first user turn is
# the byte-identical single-call prompt. Same model settings as generate.py.

def call_ollama(b, messages, prefix):
    payload = {"model": b.model, "messages": messages, "stream": False, "keep_alive": b.keep_alive,
               "options": dict(b.options)}
    if b.think is not None:
        payload["think"] = b.think
    r = b._api("/api/chat", payload, timeout=b.timeout)
    msg = r.get("message") or {}
    ns = 1e-6
    eval_ms = (r.get("eval_duration") or 0) * ns
    stats = {"input_tokens": r.get("prompt_eval_count"), "output_tokens": r.get("eval_count"),
             "stop_reason": r.get("done_reason"), "eval_ms": round(eval_ms, 1),
             "total_ms": round((r.get("total_duration") or 0) * ns, 1)}
    return msg.get("content", ""), msg.get("thinking") or "", stats


def call_openai(b, messages, prefix):
    r = b.client.responses.create(input=messages, store=False, **b.kw)
    u = r.usage
    otd = getattr(u, "output_tokens_details", None) if u else None
    stop = r.status
    if getattr(r, "incomplete_details", None):
        stop = f"{r.status}:{getattr(r.incomplete_details, 'reason', '')}"
    stats = {"input_tokens": getattr(u, "input_tokens", None), "output_tokens": getattr(u, "output_tokens", None),
             "reasoning_tokens": getattr(otd, "reasoning_tokens", None), "stop_reason": stop,
             "response_model": getattr(r, "model", None)}
    return r.output_text or "", "", stats


def call_anthropic(b, messages, prefix):
    msgs = [dict(m) for m in messages]
    if b.cache:   # same cache breakpoint as generate.py: rules + schema
        first = msgs[0]["content"]
        msgs[0]["content"] = [{"type": "text", "text": prefix, "cache_control": {"type": "ephemeral"}},
                              {"type": "text", "text": first[len(prefix):]}]
    with b.client.messages.stream(messages=msgs, **b.kw) as stream:
        r = stream.get_final_message()
    text = "".join(x.text for x in r.content if x.type == "text")
    thinking = "".join((getattr(x, "thinking", "") or "") for x in r.content if x.type == "thinking")
    u = r.usage
    stats = {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
             "cache_read_input_tokens": getattr(u, "cache_read_input_tokens", None),
             "cache_creation_input_tokens": getattr(u, "cache_creation_input_tokens", None),
             "stop_reason": r.stop_reason, "response_model": r.model}
    return text, thinking, stats


CALLS = {"ollama": call_ollama, "openai": call_openai, "anthropic": call_anthropic}


# ------------------------------------------------------------- execution --

def execute(sess, raw, timeout):
    """(cypher or None, refused, error or None, exec wall s)."""
    gen = em.clean_cypher(raw)
    if em.is_refusal(gen):
        return None, True, None, None
    try:
        _, timing = C.run_read(sess, gen, timeout)
        return gen, False, None, timing["wall_s"]
    except Exception as exc:  # noqa: BLE001  - this is the feedback
        return gen, False, f"{type(exc).__name__}: {exc}"[:ERROR_CHARS], None


def run_model(name, city, splits, args, sess, sess_lock, run, timeout):
    cfg = C.model_config(name)
    backend = G.BACKENDS[cfg["backend"]](cfg, run)
    call = CALLS[cfg["backend"]]
    tmpl = C.template()
    schema = C.schema(city)
    src_dir = KIT_RUNS / C.slug(name)
    outdir = C.model_dir(name) / "generation"
    efdir = C.model_dir(name) / "ef"
    src_meta = C.load_json(src_dir / "generation" / "meta.json")
    if not src_meta:
        sys.exit(f"{name}: no single-call outputs in {src_dir}")
    fp = G.fingerprint(cfg)
    if src_meta.get("fingerprint") != fp:
        sys.exit(f"{name}: config/models.json settings differ from the single-call run (fingerprint)")
    meta_path = outdir / "meta.json"
    meta = C.load_json(meta_path, {}) or {}
    ef_cfg = {"version": EF_VERSION, "max_retries": MAX_RETRIES, "trigger": "execution error",
              "feedback_template": FEEDBACK, "feedback_sha": feedback_sha(), "query_timeout_s": timeout,
              "attempt0": "stored single-call answer from runs/<model>/generation"}
    if meta and (meta.get("fingerprint") != fp or meta.get("ef", {}).get("feedback_sha") != feedback_sha()):
        sys.exit(f"{meta_path} was written with other settings")
    meta.update(model=name, config=cfg, fingerprint=fp, prompt_version=run["prompt_version"],
                versions=backend.versions(), ef=ef_cfg)
    meta.setdefault("sessions", []).append({"started": datetime.now(timezone.utc).isoformat(),
                                            "environment": G.environment(), "cities": [city], "splits": splits})
    per_q = meta.setdefault("per_question", {})
    workers = 1 if backend.local else (args.workers or cfg.get("workers") or run["api_workers"])
    lock = threading.Lock()

    for split in splits:
        key = f"{city}_{split}"
        src_answers = C.load_json(src_dir / "generation" / f"{key}.json", {})
        src_stats = src_meta["per_question"].get(key, {})
        scored = {r["qid"]: r for r in C.load_jsonl(src_dir / "scores" / f"{key}.jsonl")} \
            if (src_dir / "scores" / f"{key}.jsonl").exists() else {}
        recs = C.questions(city, split)                     # public question text only, no gold
        if args.qids:
            recs = [r for r in recs if r["qid"] in args.qids]
        if args.limit:
            recs = recs[: args.limit]
        answers = C.load_json(outdir / f"{key}.json", {})
        log = C.load_json(efdir / f"{key}.json", {})
        stats_all = per_q.setdefault(key, {})
        todo = [r for r in recs if r["qid"] not in answers]
        missing = [r["qid"] for r in todo if r["qid"] not in src_answers]
        if missing:
            sys.exit(f"{name} {key}: {len(missing)} questions have no single-call answer (e.g. {missing[0]})")
        print(f"{name} {key}: {len(recs) - len(todo)} done, {len(todo)} to go", flush=True)

        def one(rec):
            qid = rec["qid"]
            prefix, suffix = C.split_prompt(tmpl, schema, rec["question"])
            prompt = prefix + suffix
            raw = src_answers[qid]
            st0 = dict(src_stats.get(qid, {}))
            attempts = []
            # attempt 0: reuse the protocol scoring run's execution where it executed this exact query
            row = scored.get(qid)
            gen = em.clean_cypher(raw)
            if em.is_refusal(gen):
                cyp, refused, err, wall = None, True, None, None
            elif row is not None and row.get("generated_cypher") == gen and (row.get("error") or "wall_s" in row):
                cyp, refused, err, wall = gen, False, row.get("error"), row.get("wall_s")
            else:
                with sess_lock:
                    cyp, refused, err, wall = execute(sess, raw, timeout)
            attempts.append({"attempt": 0, "raw": raw, "refused": refused, "error": err,
                             "error_class": C.classify_error(err), "exec_wall_s": wall,
                             "source": "single-call run", "gen_stats": st0})
            messages = [{"role": "user", "content": prompt}]
            while err and len(attempts) <= MAX_RETRIES:
                messages += [{"role": "assistant", "content": raw},
                             {"role": "user", "content": FEEDBACK.format(error=err)}]
                t0 = time.perf_counter()
                raw, thinking, gst = call(backend, messages, prefix)
                gst["latency_s"] = round(time.perf_counter() - t0, 3)
                gst["finished"] = datetime.now(timezone.utc).isoformat()
                with sess_lock:
                    cyp, refused, err, wall = execute(sess, raw, timeout)
                a = {"attempt": len(attempts), "raw": raw, "refused": refused, "error": err,
                     "error_class": C.classify_error(err), "exec_wall_s": wall, "gen_stats": gst}
                if thinking:
                    a["thinking"] = thinking
                attempts.append(a)
            calls = [a["gen_stats"] for a in attempts]
            st = dict(st0)        # attempt-0 stats keep the prompt hash for the context audit
            st.update(ef_calls=len(attempts), ef_retries=len(attempts) - 1,
                      ef_final_error=bool(err), ef_latency_s_total=round(sum(c.get("latency_s") or 0 for c in calls), 3),
                      ef_input_tokens_total=sum(sum(c.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens",
                                                                          "cache_creation_input_tokens")) for c in calls),
                      ef_output_tokens_total=sum(c.get("output_tokens") or 0 for c in calls))
            with lock:
                answers[qid] = raw
                log[qid] = attempts
                stats_all[qid] = st
                C.save_json(efdir / f"{key}.json", log)
                C.save_json(outdir / f"{key}.json", answers)
                C.save_json(meta_path, meta)
            return qid, len(attempts) - 1, err

        done = 0
        if workers == 1:
            it = (one(r) for r in todo)
        else:
            pool = cf.ThreadPoolExecutor(max_workers=workers)
            it = (f.result() for f in cf.as_completed([pool.submit(one, r) for r in todo]))
        for qid, n_retry, err in it:
            done += 1
            if n_retry:
                print(f"  [{done}/{len(todo)}] {qid}  retries {n_retry}  {'still failing' if err else 'runs now'}",
                      flush=True)
        if workers != 1:
            pool.shutdown()
        print(f"{name} {key}: finished ({len(answers)} answers)", flush=True)

    meta["sessions"][-1]["finished"] = datetime.now(timezone.utc).isoformat()
    C.save_json(meta_path, meta)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", required=True, help="comma-separated names from config/models.json")
    ap.add_argument("--city", required=True, choices=C.CITIES)
    ap.add_argument("--splits", default="dev,test")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=None, help="parallel questions (API backends only)")
    ap.add_argument("--qids", default=None, help="semicolon-separated qids only (testing)")
    args = ap.parse_args()
    args.qids = set(args.qids.split(";")) if args.qids else None

    if C.RUNS.resolve() == KIT_RUNS.resolve():
        sys.exit("Set AUTHENTICITY_RUNS_DIR to a separate folder (e.g. runs_ef): the EF track must not "
                 "write into the single-call runs/")
    from neo4j import GraphDatabase, READ_ACCESS

    C.verify_manifest()
    run = C.run_config()
    timeout = run["query_timeout_s"]
    splits = [s.strip() for s in args.splits.split(",") if s.strip()]
    uri, user, pw = C.neo4j_settings()
    driver = GraphDatabase.driver(uri, auth=(user, pw), notifications_min_severity="OFF")
    sess_lock = threading.Lock()      # one query at a time: comparable timeouts across models
    with driver.session(database="neo4j", default_access_mode=READ_ACCESS) as sess:
        C.require_city(sess, args.city)
        for name in [n.strip() for n in args.models.split(",") if n.strip()]:
            run_model(name, args.city, splits, args, sess, sess_lock, run, timeout)
    driver.close()


if __name__ == "__main__":
    main()
