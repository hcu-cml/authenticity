#!/usr/bin/env python3
"""
generate.py - one answer per question, one call per question, for one configured model.

    python harness/generate.py --model qwen2.5-coder-14b                 # all cities, dev + test
    python harness/generate.py --model claude-sonnet-5 --cities hamburg --splits test
    python harness/generate.py --model gpt-6-astra --limit 2             # smoke test
    python harness/generate.py --model qwen2.5-coder-14b --probe         # 1 question per city, no outputs

Backends (the "backend" field in config/models.json):
    ollama              local Ollama server, /api/generate (open-weight models)
    openai              OpenAI Responses API (OPENAI_API_KEY)
    anthropic           Anthropic Messages API (ANTHROPIC_API_KEY)
    openai_compatible   any OpenAI-compatible server (vLLM, OpenLLM, LM Studio): chat completions

Every model gets the byte-identical prompt v1.0.1 (data/prompt_template.txt with
data/schema/<city>.txt and the question), no tools, no database access.

Context isolation (fixed context): each question is one fresh, stateless request.
No conversation history, no earlier questions or answers, and no query results or
errors ever reach the model: generation finishes before scoring starts, in another
process. Ollama's returned `context` tokens are never sent back; OpenAI calls use
store=False and never previous_response_id / conversation; Anthropic calls are
single-turn. Prompt caching (Ollama, OpenAI, Anthropic) only reuses computation for
a byte-identical prefix; it adds no information. Each answer records the SHA-256 of
the exact prompt sent, and harness/audit_context.py re-derives and checks them.

Writes runs/<model>/generation/<city>_<split>.json ({qid: raw answer}; qids repeat
across cities, hence per-city files), <city>_<split>.thinking.json when the model
returns reasoning, and meta.json (settings, versions, per-question latency and
token counts). Re-running resumes: answered questions are skipped.
"""

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import platform
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

# Real prompts run 3-4 characters per token; fewer than 1 token per 5 characters
# evaluated means the head of the prompt (the rules) was cut.
MIN_TOKENS_PER_CHAR = 1 / 5


# ------------------------------------------------------------------ backends --

class OllamaBackend:
    local = True

    def __init__(self, cfg, run):
        self.host = cfg.get("host") or os.environ.get("OLLAMA_HOST_URL", "http://127.0.0.1:11434")
        self.model = cfg["model"]
        o = run["ollama"]
        self.options = {"temperature": cfg.get("temperature", o["temperature"]),
                        "num_ctx": cfg.get("num_ctx", o["num_ctx"]),
                        "num_predict": cfg.get("num_predict", o["num_predict"])}
        self.think = cfg.get("think")
        self.keep_alive = cfg.get("keep_alive", o["keep_alive"])
        self.timeout = cfg.get("timeout_s", 3600)

    def _api(self, path, payload=None, timeout=60):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(self.host + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Ollama {path} HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')[:400]}")

    def versions(self):
        try:
            ver = self._api("/api/version")["version"]
            tags = self._api("/api/tags")["models"]
        except (urllib.error.URLError, OSError) as exc:
            sys.exit(f"Cannot reach Ollama at {self.host}: {exc}")
        digest = next((m.get("digest") for m in tags if self.model in (m.get("name"), m.get("model"))), None)
        if digest is None:
            sys.exit(f"{self.model} is not pulled on {self.host} (run: ollama pull {self.model})")
        return {"ollama_version": ver, "model_digest": digest}

    def _call(self, prompt, num_predict):
        # stateless: the response's `context` token array is never passed back in
        payload = {"model": self.model, "prompt": prompt, "stream": False, "keep_alive": self.keep_alive,
                   "options": dict(self.options, num_predict=num_predict)}
        if self.think is not None:
            payload["think"] = self.think
        return self._api("/api/generate", payload, timeout=self.timeout)

    def preflight(self, prompt):
        """Reset the prompt cache, then evaluate one full prompt: a cut prompt stops the run."""
        self._call("Reply with OK.", 1)
        n = self._call(prompt, 1).get("prompt_eval_count") or 0
        return n, n >= len(prompt) * MIN_TOKENS_PER_CHAR

    def generate(self, prompt, prefix, suffix):
        r = self._call(prompt, self.options["num_predict"])
        ns = 1e-6
        eval_ms = (r.get("eval_duration") or 0) * ns
        stats = {"input_tokens": r.get("prompt_eval_count"), "output_tokens": r.get("eval_count"),
                 "stop_reason": r.get("done_reason"),
                 "load_ms": round((r.get("load_duration") or 0) * ns, 1),
                 "prompt_eval_ms": round((r.get("prompt_eval_duration") or 0) * ns, 1),
                 "eval_ms": round(eval_ms, 1), "total_ms": round((r.get("total_duration") or 0) * ns, 1),
                 "tokens_per_s": round(r["eval_count"] / (eval_ms / 1000), 2) if eval_ms and r.get("eval_count") else None}
        return r.get("response", ""), r.get("thinking") or "", stats


class OpenAIBackend:
    local = False

    def __init__(self, cfg, run):
        from openai import OpenAI
        self.client = OpenAI(max_retries=5, timeout=cfg.get("timeout_s", 1800))
        self.kw = {"model": cfg["model"], "max_output_tokens": cfg.get("max_output_tokens", run["api_max_tokens"])}
        if cfg.get("reasoning_effort"):
            self.kw["reasoning"] = {"effort": cfg["reasoning_effort"]}
        if cfg.get("temperature") is not None:
            self.kw["temperature"] = cfg["temperature"]

    def versions(self):
        import openai
        return {"openai_sdk": openai.__version__}

    def generate(self, prompt, prefix, suffix):
        # stateless: nothing stored server side, no previous_response_id / conversation
        r = self.client.responses.create(input=prompt, store=False, **self.kw)
        u = r.usage
        itd = getattr(u, "input_tokens_details", None) if u else None
        otd = getattr(u, "output_tokens_details", None) if u else None
        stop = r.status
        if getattr(r, "incomplete_details", None):
            stop = f"{r.status}:{getattr(r.incomplete_details, 'reason', '')}"
        stats = {"input_tokens": getattr(u, "input_tokens", None), "output_tokens": getattr(u, "output_tokens", None),
                 "cached_input_tokens": getattr(itd, "cached_tokens", None),
                 "reasoning_tokens": getattr(otd, "reasoning_tokens", None),
                 "stop_reason": stop, "response_model": getattr(r, "model", None)}
        return r.output_text or "", "", stats


class AnthropicBackend:
    local = False

    def __init__(self, cfg, run):
        import anthropic
        self.client = anthropic.Anthropic(max_retries=5, timeout=cfg.get("timeout_s", 1800))
        self.kw = {"model": cfg["model"], "max_tokens": cfg.get("max_tokens", run["api_max_tokens"])}
        if cfg.get("effort"):
            self.kw["output_config"] = {"effort": cfg["effort"]}
        if cfg.get("thinking"):
            self.kw["thinking"] = cfg["thinking"]
        if cfg.get("temperature") is not None:          # only models that still accept sampling params
            self.kw["extra_body"] = {"temperature": cfg["temperature"]}
        self.cache = cfg.get("prompt_cache", run["anthropic_prompt_cache"])

    def versions(self):
        import anthropic
        return {"anthropic_sdk": anthropic.__version__}

    def generate(self, prompt, prefix, suffix):
        if self.cache:   # rules + schema cached per city; the question comes after the breakpoint
            content = [{"type": "text", "text": prefix, "cache_control": {"type": "ephemeral"}},
                       {"type": "text", "text": suffix}]
        else:
            content = prompt
        with self.client.messages.stream(messages=[{"role": "user", "content": content}], **self.kw) as stream:
            r = stream.get_final_message()
        text = "".join(b.text for b in r.content if b.type == "text")
        thinking = "".join((getattr(b, "thinking", "") or "") for b in r.content if b.type == "thinking")
        u = r.usage
        stats = {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                 "cache_read_input_tokens": getattr(u, "cache_read_input_tokens", None),
                 "cache_creation_input_tokens": getattr(u, "cache_creation_input_tokens", None),
                 "stop_reason": r.stop_reason, "response_model": r.model}
        return text, thinking, stats


class OpenAICompatibleBackend:
    local = True   # vLLM / OpenLLM on this machine: timed sequentially like Ollama

    def __init__(self, cfg, run):
        from openai import OpenAI
        self.client = OpenAI(base_url=cfg["base_url"], max_retries=3, timeout=cfg.get("timeout_s", 3600),
                             api_key=os.environ.get(cfg.get("api_key_env", "OPENAI_COMPATIBLE_API_KEY"), "EMPTY"))
        self.kw = {"model": cfg["model"], "max_tokens": cfg.get("max_tokens", run["ollama"]["num_predict"]),
                   "temperature": cfg.get("temperature", 0)}
        if cfg.get("extra_body"):
            self.kw["extra_body"] = cfg["extra_body"]
        self.local = cfg.get("local", True)

    def versions(self):
        import openai
        try:
            served = [m.id for m in self.client.models.list().data]
        except Exception as exc:  # noqa: BLE001  - reported, not fatal
            served = [f"unavailable: {exc.__class__.__name__}"]
        return {"openai_sdk": openai.__version__, "served_models": served}

    def generate(self, prompt, prefix, suffix):
        r = self.client.chat.completions.create(messages=[{"role": "user", "content": prompt}], **self.kw)
        ch = r.choices[0]
        reasoning = getattr(ch.message, "reasoning_content", None) or getattr(ch.message, "reasoning", None) or ""
        stats = {"input_tokens": getattr(r.usage, "prompt_tokens", None),
                 "output_tokens": getattr(r.usage, "completion_tokens", None), "stop_reason": ch.finish_reason}
        return ch.message.content or "", reasoning, stats


BACKENDS = {"ollama": OllamaBackend, "openai": OpenAIBackend, "anthropic": AnthropicBackend,
            "openai_compatible": OpenAICompatibleBackend}


# --------------------------------------------------------------------- run --

def environment():
    env = {"host": platform.node(), "os": platform.platform(), "python": platform.python_version()}
    try:
        gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                              "--format=csv,noheader"], capture_output=True, text=True, timeout=20)
        env["gpu"] = gpu.stdout.strip().splitlines()
    except (OSError, subprocess.SubprocessError):
        env["gpu"] = None
    return env


# Settings that may change between sessions without invalidating earlier answers:
# bookkeeping, parallelism, and the token limit (raised to re-run cut answers with
# --redo-cut; each answer records the limit it was generated under).
NOT_FINGERPRINTED = ("workers", "notes", "priority", "enabled", "timeout_s",
                     "num_predict", "max_tokens", "max_output_tokens")


def token_limit(backend):
    if isinstance(backend, OllamaBackend):
        return backend.options["num_predict"]
    return backend.kw.get("max_output_tokens", backend.kw.get("max_tokens"))


def fingerprint(cfg):
    keep = {k: v for k, v in cfg.items() if k not in NOT_FINGERPRINTED}
    blob = json.dumps(keep, sort_keys=True) + C.template()
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True, help="a name from config/models.json")
    ap.add_argument("--cities", default=",".join(C.CITIES))
    ap.add_argument("--splits", default="dev,test")
    ap.add_argument("--limit", type=int, default=None, help="first N questions per city and split")
    ap.add_argument("--workers", type=int, default=None, help="parallel requests (API backends only)")
    ap.add_argument("--probe", action="store_true", help="one question per city, print the answer, write nothing")
    ap.add_argument("--redo-cut", action="store_true", help="re-generate answers that hit the token limit")
    args = ap.parse_args()

    C.verify_manifest()
    run = C.run_config()
    cfg = C.model_config(args.model)
    backend = BACKENDS[cfg["backend"]](cfg, run)
    cities = [c.strip() for c in args.cities.split(",") if c.strip()]
    splits = [s.strip() for s in args.splits.split(",") if s.strip()]
    for c in cities:
        if c not in C.CITIES:
            sys.exit(f"unknown city {c!r}")
    tmpl = C.template()
    workers = 1 if backend.local else (args.workers or cfg.get("workers") or run["api_workers"])

    versions = backend.versions()
    if isinstance(backend, OllamaBackend):     # truncation guard + warm-up, once per city
        for city in cities:
            q = C.questions(city, splits[0])[0]
            prompt = C.build_prompt(tmpl, C.schema(city), q["question"])
            n, ok = backend.preflight(prompt)
            print(f"preflight {city}: {len(prompt)} prompt characters, {n} prompt tokens evaluated")
            if not ok:
                sys.exit(f"The {city} prompt looks truncated; raise num_ctx or check the model's context length.")

    if args.probe:
        for city in cities:
            q = C.questions(city, splits[0])[0]
            prefix, suffix = C.split_prompt(tmpl, C.schema(city), q["question"])
            t0 = time.perf_counter()
            text, thinking, stats = backend.generate(prefix + suffix, prefix, suffix)
            print(f"\n[{city}] {q['qid']}  {time.perf_counter() - t0:.1f} s  {stats}\n  -> {text[:300]!r}")
        return

    outdir = C.model_dir(args.model) / "generation"
    meta_path = outdir / "meta.json"
    meta = C.load_json(meta_path, {}) or {}
    fp = fingerprint(cfg)
    if meta and meta.get("fingerprint") != fp:
        sys.exit(f"{meta_path} was written with other settings or another prompt. Move it away or add the "
                 "model under a new name in config/models.json.")
    meta.update(model=args.model, config=cfg, fingerprint=fp, prompt_version=run["prompt_version"],
                versions=versions, workers=workers)
    meta.setdefault("sessions", []).append({"started": datetime.now(timezone.utc).isoformat(),
                                            "environment": environment(), "cities": cities, "splits": splits})
    per_q = meta.setdefault("per_question", {})
    lock = threading.Lock()

    for split in splits:
        for city in cities:
            recs = C.questions(city, split)
            if args.limit:
                recs = recs[: args.limit]
            key = f"{city}_{split}"
            out_path, trace_path = outdir / f"{key}.json", outdir / f"{key}.thinking.json"
            answers, traces = C.load_json(out_path, {}), C.load_json(trace_path, {})
            stats_all = per_q.setdefault(key, {})
            schema = C.schema(city)
            todo = [r for r in recs if r["qid"] not in answers or (
                args.redo_cut and str(stats_all.get(r["qid"], {}).get("stop_reason")) in ("length", "max_tokens", "incomplete:max_output_tokens"))]
            print(f"{args.model} {key}: {len(recs) - len(todo)} already answered, {len(todo)} to go", flush=True)

            def one(rec):
                prefix, suffix = C.split_prompt(tmpl, schema, rec["question"])
                t0 = time.perf_counter()
                text, thinking, stats = backend.generate(prefix + suffix, prefix, suffix)
                stats["latency_s"] = round(time.perf_counter() - t0, 3)
                stats["prompt_chars"] = len(prefix) + len(suffix)
                stats["prompt_sha256"] = hashlib.sha256((prefix + suffix).encode("utf-8")).hexdigest()
                stats["token_limit"] = token_limit(backend)
                stats["finished"] = datetime.now(timezone.utc).isoformat()
                with lock:
                    answers[rec["qid"]] = text
                    if thinking:
                        traces[rec["qid"]] = thinking
                    stats_all[rec["qid"]] = stats
                    C.save_json(out_path, answers)
                    if traces:
                        C.save_json(trace_path, traces)
                    C.save_json(meta_path, meta)
                return rec["qid"], stats

            done = 0
            if workers == 1:
                for rec in todo:
                    qid, st = one(rec)
                    done += 1
                    print(f"  [{done}/{len(todo)}] {qid}  {st['latency_s']} s", flush=True)
            else:
                with cf.ThreadPoolExecutor(max_workers=workers) as pool:
                    for fut in cf.as_completed([pool.submit(one, r) for r in todo]):
                        qid, st = fut.result()
                        done += 1
                        print(f"  [{done}/{len(todo)}] {qid}  {st['latency_s']} s", flush=True)

    meta["sessions"][-1]["finished"] = datetime.now(timezone.utc).isoformat()
    cut = sorted(f"{k}/{q}" for k, d in per_q.items() for q, s in d.items()
                 if str(s.get("stop_reason")) in ("length", "max_tokens", "incomplete:max_output_tokens"))
    short = sorted(f"{k}/{q}" for k, d in per_q.items() for q, s in d.items()
                   if cfg["backend"] == "ollama" and (s.get("input_tokens") or 0) < s["prompt_chars"] * MIN_TOKENS_PER_CHAR)
    meta["answers_cut_at_token_limit"], meta["suspected_prompt_truncation"] = cut, short
    C.save_json(meta_path, meta)
    if cut:
        print(f"WARNING: {len(cut)} answers hit the token limit; raise it for this model in "
              f"config/models.json and rerun with --redo-cut. First: {cut[:5]}")
    if short:
        print(f"WARNING: {len(short)} prompts evaluated too few tokens; check the Ollama log. First: {short[:5]}")
    print(f"done: {meta_path}")


if __name__ == "__main__":
    main()
